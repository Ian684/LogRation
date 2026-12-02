use clap::ValueEnum;
use serde::Deserialize;
use serde_json::{Value, json};
use std::{collections::BTreeMap, error::Error, fs::File, io::Read, path::Path};

#[derive(Clone, Copy, ValueEnum)]
pub enum Format {
    Json,
    Csv,
    Markdown,
}

#[derive(Deserialize)]
struct Impacts {
    policies: Vec<PolicyImpact>,
}

#[derive(Deserialize)]
struct PolicyImpact {
    policy_id: String,
    backend_actual: String,
    impact: Impact,
}

#[derive(Deserialize)]
struct Impact {
    baseline: u64,
    retained: u64,
    retention: Option<f64>,
    lost: Vec<Value>,
    new: Vec<Value>,
    witness_drift: Vec<Value>,
}

pub fn export_value(run: &Path) -> Result<Value, Box<dyn Error>> {
    fn read(path: &Path) -> Result<Value, Box<dyn Error>> {
        const LIMIT: u64 = 128 << 20;
        let mut bytes = Vec::new();
        File::open(path)?.take(LIMIT + 1).read_to_end(&mut bytes)?;
        if bytes.len() as u64 > LIMIT {
            return Err("report file exceeds byte limit".into());
        }
        Ok(serde_json::from_slice(&bytes)?)
    }
    if run.join("pareto.json").is_file() {
        return read(&run.join("pareto.json"));
    }
    let receipt = read(&run.join("run.json"))?;
    let impacts = read(&run.join("impacts.json"))?;
    let cost = read(&run.join("policy-cost.json"))?;
    if receipt.get("run_id").and_then(Value::as_str).is_none()
        || impacts.get("run") != Some(&receipt)
        || cost.get("run") != Some(&receipt)
    {
        return Err("report components disagree with the run receipt".into());
    }
    Ok(json!({"impacts":impacts,"cost":cost}))
}

pub fn render(value: Value, format: Format) -> Result<String, Box<dyn Error>> {
    if matches!(format, Format::Json) {
        return Ok(format!("{}\n", serde_json::to_string_pretty(&value)?));
    }
    let (columns, rows) = if let Some(impacts) = value.get("impacts") {
        let impact: Impacts = serde_json::from_value(impacts.clone())?;
        let costs = value["cost"]["policies"]
            .as_array()
            .ok_or("missing policy costs")?;
        let mut hot = BTreeMap::new();
        for item in costs {
            let id = item["policy_id"].as_str().ok_or("missing cost policy ID")?;
            let bytes = item["hot_bytes"].as_u64().ok_or("missing hot bytes")?;
            if hot.insert(id, bytes).is_some() {
                return Err("duplicate cost policy ID".into());
            }
        }
        let rows = impact
            .policies
            .into_iter()
            .map(|row| {
                let bytes = hot
                    .remove(row.policy_id.as_str())
                    .ok_or("missing cost for policy")?;
                Ok::<_, Box<dyn Error>>(vec![
                    row.policy_id,
                    row.backend_actual,
                    row.impact.baseline.to_string(),
                    row.impact.retained.to_string(),
                    row.impact
                        .retention
                        .map_or_else(|| "N/A".into(), |value| format!("{:.2}%", value * 100.0)),
                    row.impact.lost.len().to_string(),
                    row.impact.new.len().to_string(),
                    row.impact.witness_drift.len().to_string(),
                    bytes.to_string(),
                ])
            })
            .collect::<Result<Vec<_>, _>>()?;
        if !hot.is_empty() {
            return Err("cost report contains an unmatched policy".into());
        }
        (
            vec![
                "policy",
                "backend",
                "baseline",
                "retained",
                "retention",
                "lost",
                "new",
                "witness_changes",
                "hot_bytes",
            ],
            rows,
        )
    } else {
        let outcome = value["result"]["outcome"]
            .as_str()
            .ok_or("missing search outcome")?;
        let plans = value["result"]["pareto"]
            .as_array()
            .ok_or("missing Pareto candidates")?;
        let rows = if plans.is_empty() {
            vec![vec![
                outcome.into(),
                "N/A".into(),
                "N/A".into(),
                "N/A".into(),
                "N/A".into(),
            ]]
        } else {
            plans
                .iter()
                .map(|plan| {
                    let mut row = vec![outcome.to_owned()];
                    for key in ["mask", "retained", "new_alerts", "hot_bytes"] {
                        row.push(
                            plan[key]
                                .as_u64()
                                .ok_or("incomplete Pareto candidate")?
                                .to_string(),
                        );
                    }
                    Ok::<_, Box<dyn Error>>(row)
                })
                .collect::<Result<Vec<_>, _>>()?
        };
        (
            vec!["outcome", "mask", "retained", "new_alerts", "hot_bytes"],
            rows,
        )
    };
    let mut output = String::new();
    let mut table = vec![columns.into_iter().map(str::to_owned).collect::<Vec<_>>()];
    if matches!(format, Format::Markdown) {
        table.push(vec!["---".into(); table[0].len()]);
    }
    table.extend(rows);
    for row in table {
        match format {
            Format::Csv => {
                let cells = row
                    .iter()
                    .map(|cell| {
                        let escaped = cell.replace('"', "\"\"");
                        let formula = cell.trim_start().starts_with(['=', '+', '-', '@'])
                            || cell.starts_with(['\r', '\n', '\t']);
                        format!("\"{}{}\"", if formula { "'" } else { "" }, escaped)
                    })
                    .collect::<Vec<_>>();
                output.push_str(&cells.join(","));
            }
            Format::Markdown => {
                let cells = row
                    .iter()
                    .map(|cell| {
                        cell.replace('&', "&amp;")
                            .replace('<', "&lt;")
                            .replace('>', "&gt;")
                            .replace('\\', "\\\\")
                            .replace('|', "\\|")
                            .replace(['\r', '\n'], " ")
                            .replace('[', "\\[")
                            .replace(']', "\\]")
                    })
                    .collect::<Vec<_>>();
                output.push_str(&format!("| {} |", cells.join(" | ")));
            }
            Format::Json => unreachable!("JSON format returned above"),
        }
        output.push('\n');
    }
    Ok(output)
}
