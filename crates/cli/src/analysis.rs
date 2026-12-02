use clap::{Args, Subcommand, ValueEnum};
use logration_ingest::{Limits, normalize};
use logration_ir::{Event, Policy, Rule};
use logration_replay::optimize::{Search, Witness};
use logration_replay::{
    Diagnostics, Impact, baseline, impact, replay as execute, sigma, validate_rules, yaml,
};
use serde::Serialize;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::fs::{self, File, OpenOptions};
use std::io::{BufRead, BufReader, BufWriter, Read, Write};
use std::path::{Path, PathBuf};
use std::process::ExitCode;
use std::time::Instant;

#[derive(Subcommand)]
pub enum RuleCommand {
    Compile {
        #[arg(required = true)]
        inputs: Vec<PathBuf>,
    },
}

pub fn rules(command: RuleCommand) -> Result<ExitCode, Box<dyn Error>> {
    let RuleCommand::Compile { inputs } = command;
    let mut entries = Vec::new();
    let mut counts = BTreeMap::from([("supported", 0), ("unsupported", 0), ("invalid", 0)]);
    for input in inputs {
        let text = read_text(&input, 512 * 1024)?;
        match sigma::compile(&text) {
            Ok(compiled) => {
                *counts.entry("supported").or_default() += 1;
                entries.push(json!({"status":"supported","rule":compiled.rule,"depends_on":compiled.depends_on}));
            }
            Err(error) => {
                let message = error.to_string();
                let status = if message.starts_with("unsupported Sigma")
                    || message.starts_with("unsupported YAML")
                {
                    "unsupported"
                } else {
                    "invalid"
                };
                *counts.entry(status).or_default() += 1;
                entries.push(json!({"status":status,"diagnostic":message}));
            }
        }
    }
    println!(
        "{}",
        serde_json::to_string_pretty(&json!({
            "total":entries.len(),"counts":counts,"entries":entries
        }))?
    );
    Ok(if counts["unsupported"] + counts["invalid"] == 0 {
        ExitCode::SUCCESS
    } else {
        ExitCode::from(2)
    })
}

#[derive(Clone, Copy, ValueEnum)]
enum Backend {
    Cpu,
    Fpga,
    Auto,
}

#[derive(Serialize)]
struct PolicyImpact<'a> {
    backend_actual: &'static str,
    diagnostics: &'a Diagnostics,
    impact: Impact,
    per_rule: BTreeMap<&'a String, Impact>,
    per_severity: BTreeMap<&'a str, Value>,
    per_source: BTreeMap<&'a str, Value>,
    policy_id: &'a str,
}

#[derive(Args)]
pub struct ReplayArgs {
    #[arg(long)]
    dataset: PathBuf,
    #[arg(long)]
    rules: PathBuf,
    #[arg(long)]
    policies: PathBuf,
    #[arg(long)]
    out: PathBuf,
    #[arg(long, value_enum, default_value = "cpu")]
    backend: Backend,
    #[arg(long)]
    require_fpga: bool,
    #[arg(long)]
    scalar: bool,
    #[arg(long, default_value_t = 1024)]
    chunk_size: usize,
    /// Record wall-clock timings in replay-profile.json.
    #[arg(long)]
    profile: bool,
}

fn read_text(path: &Path, limit: u64) -> Result<String, Box<dyn Error>> {
    let mut buf = String::new();
    File::open(path)?.take(limit + 1).read_to_string(&mut buf)?;
    if buf.len() as u64 > limit {
        return Err("input file exceeds byte limit".into());
    }
    Ok(buf)
}

fn open_new(path: &Path) -> Result<BufWriter<File>, Box<dyn Error>> {
    Ok(BufWriter::new(
        OpenOptions::new().create_new(true).write(true).open(path)?,
    ))
}

fn save(path: &Path, value: &Value) -> Result<(), Box<dyn Error>> {
    let mut writer = open_new(path)?;
    serde_json::to_writer_pretty(&mut writer, value)?;
    writeln!(writer)?;
    writer.flush()?;
    Ok(())
}

fn events(path: &Path) -> Result<(Vec<Event>, String, u64, u64), Box<dyn Error>> {
    if path.extension().is_some_and(|suffix| suffix == "json") {
        let result = normalize(path, Limits::default())?;
        if !result.quarantine.is_empty() {
            return Err("dataset has quarantined rows; inspect it before replay".into());
        }
        return Ok((
            result.events,
            result.manifest_sha256,
            result.report.raw_bytes,
            result.report.canonical_bytes,
        ));
    }
    let mut file = BufReader::new(File::open(path)?);
    let mut hash = Sha256::new();
    let mut events = Vec::new();
    let mut raw = 0u64;
    let mut bytes = 0;
    let mut line = Vec::new();
    loop {
        line.clear();
        let length = (&mut file)
            .take((1 << 20) + 1)
            .read_until(b'\n', &mut line)?;
        if length == 0 {
            break;
        }
        if length > (1 << 20) || bytes + length > 128 << 20 || events.len() >= 250_000 {
            return Err("normalized input exceeds record or dataset limits".into());
        }
        bytes += length;
        hash.update(&line);
        let event: Event = serde_json::from_slice(&line)?;
        raw = raw
            .checked_add(event.provenance.raw_len_bytes)
            .ok_or("raw byte sum overflow")?;
        events.push(event);
    }
    Ok((events, format!("{:x}", hash.finalize()), raw, bytes as u64))
}

#[derive(Args)]
pub struct OptimizeArgs {
    #[arg(long)]
    dataset: PathBuf,
    #[arg(long)]
    rules: PathBuf,
    #[arg(long)]
    search: PathBuf,
    #[arg(long)]
    out: PathBuf,
}

#[derive(Args)]
pub struct ExplainArgs {
    #[arg(long)]
    dataset: PathBuf,
    #[arg(long)]
    rules: PathBuf,
    #[arg(long)]
    policy: PathBuf,
    #[arg(long)]
    rule: String,
    #[arg(long)]
    alert_key: String,
    #[arg(long)]
    out: PathBuf,
    #[arg(long, default_value_t = 4096)]
    budget: usize,
}

fn document<T: serde::de::DeserializeOwned>(path: &Path) -> Result<T, Box<dyn Error>> {
    let content = read_text(path, 512 * 1024)?;
    Ok(serde_json::from_value(yaml::parse(&content)?)?)
}

pub fn optimize(args: OptimizeArgs) -> Result<ExitCode, Box<dyn Error>> {
    let (events, sha256, _, _) = events(&args.dataset)?;
    let rules: Vec<Rule> = document(&args.rules)?;
    let search: Search = document(&args.search)?;
    let result = logration_replay::optimize::optimize(&events, &rules, &search)?;
    fs::create_dir(&args.out)?;
    let mut csv = open_new(&args.out.join("pareto.csv"))?;
    writeln!(csv, "action_mask,hot_bytes,retained,new_alerts")?;
    for plan in &result.pareto {
        writeln!(
            csv,
            "{},{},{},{}",
            plan.mask, plan.hot_bytes, plan.retained, plan.new_alerts
        )?;
    }
    csv.flush()?;
    let report = json!({"schema_version":1,"dataset_sha256":sha256,"result":result});
    save(&args.out.join("pareto.json"), &report)?;
    println!("{}", serde_json::to_string(&report)?);
    Ok(ExitCode::SUCCESS)
}

pub fn explain(args: ExplainArgs) -> Result<ExitCode, Box<dyn Error>> {
    let (events, _, _, _) = events(&args.dataset)?;
    let rules: Vec<Rule> = document(&args.rules)?;
    let policy: Policy = document(&args.policy)?;
    let key: logration_ir::AlertKey = serde_json::from_str(&args.alert_key)?;
    if args.rule != key.rule_id || args.budget == 0 {
        return Err("invalid rule/key or witness budget".into());
    }
    let witness = logration_replay::optimize::explain(&events, &rules, &policy, key, args.budget)?;
    fs::create_dir(&args.out)?;
    save(
        &args.out.join("expected-diff.json"),
        &json!({
            "key":witness.key,"baseline_alert_present":true,"candidate_alert_present":false
        }),
    )?;
    let mut command = open_new(&args.out.join("replay-command.txt"))?;
    writeln!(command, "Run from the witness directory:")?;
    writeln!(command, "logration reproduce --witness witness.json")?;
    command.flush()?;
    save(
        &args.out.join("witness.json"),
        &serde_json::to_value(&witness)?,
    )?;
    println!(
        "{}",
        serde_json::to_string(&json!({
            "events":witness.events.len(),"evaluations":witness.evaluations,
            "one_minimal":witness.one_minimal,"global_minimal":witness.global_minimal
        }))?
    );
    Ok(ExitCode::SUCCESS)
}

pub fn reproduce(path: &Path) -> Result<ExitCode, Box<dyn Error>> {
    let witness: Witness = document(path)?;
    logration_ir::validate_version(witness.schema_version)?;
    let verified = logration_replay::optimize::reproduce(&witness)?;
    println!("{}", json!({"key":witness.key,"reproduced":verified}));
    Ok(if verified {
        ExitCode::SUCCESS
    } else {
        ExitCode::from(2)
    })
}

pub fn benchmark(mut args: ReplayArgs) -> Result<ExitCode, Box<dyn Error>> {
    args.profile = true;
    replay(args)
}

pub fn replay(args: ReplayArgs) -> Result<ExitCode, Box<dyn Error>> {
    let started = Instant::now();
    if args.require_fpga {
        return Err("FPGA required but no verified overlay/runtime is configured".into());
    }
    let (events, dataset_sha256, raw_bytes, canonical_bytes) = events(&args.dataset)?;
    let input_ready = Instant::now();
    let rule_bytes = read_text(&args.rules, 512 * 1024)?;
    let catalog = yaml::parse(&rule_bytes)?;
    let mut unsupported = Vec::new();
    let mut invalid = Vec::new();
    let rules: Vec<Rule> = if catalog.is_array() {
        serde_json::from_value(catalog)?
    } else {
        let entries = catalog
            .get("entries")
            .and_then(Value::as_array)
            .ok_or("expected native rules or a compiler report")?;
        let mut rules = Vec::new();
        for entry in entries {
            match entry["status"].as_str() {
                Some("supported") => rules.push(serde_json::from_value(entry["rule"].clone())?),
                Some("unsupported") => unsupported.push(entry["diagnostic"].clone()),
                Some("invalid") => invalid.push(entry["diagnostic"].clone()),
                _ => return Err("unexpected rule compiler status".into()),
            }
        }
        rules
    };
    validate_rules(&rules)?;
    let policy_bytes = read_text(&args.policies, 512 * 1024)?;
    let mut policies: Vec<Policy> = serde_json::from_value(yaml::parse(&policy_bytes)?)?;
    policies.insert(0, baseline());
    let rules_sha256 = format!("{:x}", Sha256::digest(rule_bytes.as_bytes()));
    let policies_sha256 = format!("{:x}", Sha256::digest(policy_bytes.as_bytes()));
    let run_id = args
        .out
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or("invalid output run ID")?;
    let backend_requested = match args.backend {
        Backend::Cpu => "cpu",
        Backend::Fpga => "fpga",
        Backend::Auto => "auto",
    };
    let fallback_reason = (!matches!(args.backend, Backend::Cpu))
        .then_some("verified FPGA overlay/runtime unavailable");
    let config_ready = Instant::now();
    let results = execute(
        &events,
        &rules,
        &policies,
        !args.scalar,
        args.chunk_size,
        run_id,
    )?;
    let replay_ready = Instant::now();
    let Some(base) = results.first() else {
        return Err("baseline replay is missing".into());
    };
    let mut cost_reports = Vec::new();
    let mut backends = BTreeSet::new();
    let event_by_id: BTreeMap<_, _> = events.iter().map(|event| (event.event_id, event)).collect();
    let severities: BTreeMap<_, _> = rules
        .iter()
        .map(|rule| {
            (
                rule.rule_id.as_str(),
                rule.severity.as_deref().unwrap_or("unspecified"),
            )
        })
        .collect();
    fs::create_dir(&args.out)?;
    let mut alert_output = open_new(&args.out.join("alerts.jsonl"))?;
    let mut impact_output = open_new(&args.out.join("impacts.json"))?;
    write!(impact_output, "{{\"policies\":[")?;
    for (index, (policy, result)) in policies.iter().zip(&results).enumerate() {
        let backend = if args.scalar || !policy.projection.remove_fields.is_empty() {
            "cpu_scalar"
        } else {
            "cpu_shared"
        };
        backends.insert(backend);
        for alert in &result.alerts {
            let trigger = event_by_id.get(&alert.key.trigger_event_id);
            serde_json::to_writer(
                &mut alert_output,
                &json!({"policy_id":policy.policy_id,"alert":alert,
                        "trigger_ts_ms":trigger.map(|event| event.ts_ms),
                        "source":trigger.map(|event| event.source.as_str())}),
            )?;
            writeln!(alert_output)?;
        }
        let total = impact(&base.alerts, &result.alerts)?;
        let per_source = breakdown(&base.alerts, &total, |key| {
            event_by_id
                .get(&key.trigger_event_id)
                .map(|event| event.source.as_str())
                .unwrap_or("unknown")
        });
        let per_severity = breakdown(&base.alerts, &total, |key| {
            severities
                .get(key.rule_id.as_str())
                .copied()
                .unwrap_or("unspecified")
        });
        let mut per_rule = BTreeMap::new();
        for rule in &rules {
            let only = |alerts: &[logration_ir::Alert]| {
                alerts
                    .iter()
                    .filter(|alert| alert.key.rule_id == rule.rule_id)
                    .cloned()
                    .collect::<Vec<_>>()
            };
            per_rule.insert(
                &rule.rule_id,
                impact(&only(&base.alerts), &only(&result.alerts))?,
            );
        }
        if index > 0 {
            writeln!(impact_output, ",")?;
        }
        serde_json::to_writer(
            &mut impact_output,
            &PolicyImpact {
                backend_actual: backend,
                diagnostics: &result.diagnostics,
                impact: total,
                per_rule,
                per_severity,
                per_source,
                policy_id: &policy.policy_id,
            },
        )?;
        let quote = policy.cost_model.as_ref().map(|model| {
            let scale = match model.unit { logration_ir::ByteUnit::GB => 1e9, logration_ir::ByteUnit::GiB => (1u64 << 30) as f64 };
            json!({"model":model,"estimated_hot_cost":result.hot_bytes as f64 / scale * f64::from(model.per_unit)})
        });
        cost_reports.push(json!({"policy_id":policy.policy_id,"raw_bytes": raw_bytes,"canonical_bytes":canonical_bytes,
                                 "hot_bytes":result.hot_bytes,"kept_events":result.kept_events,"estimate":quote}));
    }
    alert_output.flush()?;
    let metadata = json!({"schema_version":1,"run_id":run_id,"dataset_sha256":dataset_sha256,
                          "rules_sha256":rules_sha256,"policies_sha256":policies_sha256,
                          "backend_requested":backend_requested,"backend_actual":backends,"fallback_reason":fallback_reason,
                          "rule_coverage":{"total":rules.len()+unsupported.len()+invalid.len(),
                              "supported":rules.len(),"unsupported":unsupported,"invalid":invalid}});
    write!(impact_output, "],\"run\":")?;
    serde_json::to_writer(&mut impact_output, &metadata)?;
    writeln!(impact_output, "}}")?;
    impact_output.flush()?;
    save(
        &args.out.join("policy-cost.json"),
        &json!({"run":metadata,"policies":cost_reports}),
    )?;
    save(&args.out.join("run.json"), &metadata)?;
    if args.profile {
        let written = Instant::now();
        save(
            &args.out.join("replay-profile.json"),
            &json!({
                "schema_version":1, "run_id":run_id, "events":events.len(), "policies":policies.len(),
                "dataset_sha256":dataset_sha256,"rules_sha256":rules_sha256,"policies_sha256":policies_sha256,
                "backend_actual":backends,"batch_events":args.chunk_size,
                "read_and_normalize_ns":(input_ready - started).as_nanos(),
                "configuration_ns":(config_ready - input_ready).as_nanos(),
                "evaluation_ns":(replay_ready - config_ready).as_nanos(),
                "aggregate_and_export_ns":(written - replay_ready).as_nanos(),
                "wall_ns":(written - started).as_nanos()
            }),
        )?;
    }
    println!("{}", serde_json::to_string(&metadata)?);
    Ok(ExitCode::SUCCESS)
}

fn breakdown<'a>(
    baseline: &[logration_ir::Alert],
    diff: &logration_replay::Impact,
    category: impl Fn(&logration_ir::AlertKey) -> &'a str,
) -> BTreeMap<&'a str, Value> {
    let mut counts = BTreeMap::new();
    for alert in baseline {
        counts.entry(category(&alert.key)).or_insert([0u64; 4])[0] += 1;
    }
    for key in &diff.lost {
        counts.entry(category(key)).or_insert([0; 4])[1] += 1;
    }
    for key in &diff.new {
        counts.entry(category(key)).or_insert([0; 4])[2] += 1;
    }
    for change in &diff.witness_drift {
        counts.entry(category(&change.key)).or_insert([0; 4])[3] += 1;
    }
    counts.into_iter().map(|(name, [baseline,lost,new,drift])| {
        let retained = baseline - lost;
        (name,json!({"baseline":baseline,"retained":retained,"lost":lost,"new":new,"witness_drift":drift,
                     "retention":(baseline > 0).then(|| retained as f64 / baseline as f64)}))
    }).collect()
}
