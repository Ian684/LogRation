use crate::{Impact, ReplayError, baseline, impact, replay};
use logration_ir::{Action, AlertKey, Event, Filter, Policy, Predicate, Rule, Value, canonical};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use std::time::{Duration, Instant};

#[derive(Clone, Debug, Deserialize, PartialEq, Eq, PartialOrd, Ord)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum Candidate {
    DropSource { value: String },
    DropEventType { value: String },
    RemoveField { value: String },
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Search {
    pub actions: Vec<Candidate>,
    pub min_retention_bps: u32,
    #[serde(default)]
    pub protected_rule_bps: BTreeMap<String, u32>,
    #[serde(default)]
    pub max_new: Option<usize>,
    #[serde(default)]
    pub max_hot_bytes: Option<u64>,
    #[serde(default)]
    pub protections: Vec<logration_ir::Protection>,
    pub max_evaluations: usize,
    pub timeout_ms: u64,
    #[serde(default)]
    pub heuristic: bool,
    #[serde(default = "default_beam_width")]
    pub beam_width: usize,
}

fn default_beam_width() -> usize {
    8
}

#[derive(Clone, Debug, Serialize)]
pub struct Plan {
    pub mask: u64,
    pub retained: usize,
    pub new_alerts: usize,
    pub hot_bytes: u64,
    pub policy: Policy,
}

#[derive(Debug, Serialize)]
pub struct SearchResult {
    pub algorithm: &'static str,
    pub evaluated: usize,
    pub constraint_failures: BTreeMap<&'static str, usize>,
    pub baseline: usize,
    pub unexamined: u64,
    pub optimum_proven: bool,
    pub timed_out: bool,
    pub budget_exhausted: bool,
    pub outcome: &'static str,
    pub pareto: Vec<Plan>,
}

fn candidate(search: &Search, mask: u64) -> Policy {
    let mut policy = baseline();
    policy.policy_id = format!("candidate-{mask:x}");
    policy.protected_constraints = search.protections.clone();
    for (index, action) in search.actions.iter().enumerate() {
        if mask & (1u64 << index) == 0 {
            continue;
        }
        let (field, value) = match action {
            Candidate::DropSource { value } => ("source", value),
            Candidate::DropEventType { value } => ("event_type", value),
            Candidate::RemoveField { value } => {
                policy.projection.remove_fields.insert(value.clone());
                continue;
            }
        };
        policy.filters.push(Filter {
            action: Action::Drop,
            when: Predicate::Eq(field.into(), Value::String(value.clone())),
        });
    }
    policy
}

fn dominates(left: &Plan, right: &Plan) -> bool {
    let no_worse = left.hot_bytes <= right.hot_bytes
        && left.retained >= right.retained
        && left.new_alerts <= right.new_alerts;
    no_worse
        && (left.hot_bytes < right.hot_bytes
            || left.retained > right.retained
            || left.new_alerts < right.new_alerts)
}

fn ratio(result: &Impact, minimum: u32) -> bool {
    (result.baseline != 0 || minimum == 0)
        && (result.retained as u128) * 10_000 >= (result.baseline as u128) * u128::from(minimum)
}

pub fn optimize(
    events: &[Event],
    rules: &[Rule],
    search: &Search,
) -> Result<SearchResult, ReplayError> {
    if search.actions.len() > 63
        || search.actions.iter().collect::<BTreeSet<_>>().len() != search.actions.len()
        || !(1..=64).contains(&search.beam_width)
        || search.min_retention_bps > 10_000
        || search.protected_rule_bps.values().any(|&value| value > 10_000)
        || search.max_evaluations == 0 || search.timeout_ms == 0
        || search.actions.iter().any(|action| {
            matches!(action, Candidate::RemoveField { value } if !value.starts_with("fields.") || value.len() <= 7)
        })
    {
        return Err(ReplayError("invalid search bounds or projection action".into()));
    }
    let baseline = replay(events, rules, &[baseline()], false, 1024, "optimize")?.remove(0);
    let mut before_by_rule = BTreeMap::new();
    for rule_id in search.protected_rule_bps.keys() {
        if !rules.iter().any(|rule| &rule.rule_id == rule_id) {
            return Err(ReplayError(format!("unknown protected rule: {rule_id}")));
        }
        before_by_rule.insert(
            rule_id.as_str(),
            baseline
                .alerts
                .iter()
                .filter(|alert| &alert.key.rule_id == rule_id)
                .cloned()
                .collect::<Vec<_>>(),
        );
    }
    let exact = search.actions.len() <= 12 && !search.heuristic;
    let space = 1u64 << search.actions.len();
    let start = Instant::now();
    let timeout = Duration::from_millis(search.timeout_ms);
    let mut seen = BTreeSet::new();
    let mut pareto: Vec<Plan> = Vec::new();
    let mut constraint_failures = BTreeMap::new();
    let mut evaluate = |mask| -> Result<Option<Plan>, ReplayError> {
        if seen.contains(&mask)
            || seen.len() == search.max_evaluations
            || start.elapsed() >= timeout
        {
            return Ok(None);
        }
        seen.insert(mask);
        let policy = candidate(search, mask);
        let conflict = search.protections.iter().any(|constraint| {
            matches!(constraint, logration_ir::Protection::Field { field }
                     if policy.projection.remove_fields.contains(field))
        });
        if conflict {
            *constraint_failures.entry("protected_field").or_default() += 1;
            return Ok(None);
        }
        let execution = replay(
            events,
            rules,
            std::slice::from_ref(&policy),
            true,
            1024,
            "optimize",
        )?
        .remove(0);
        let diff = impact(&baseline.alerts, &execution.alerts)?;
        let mut failure = None;
        if !ratio(&diff, search.min_retention_bps) {
            failure = Some(if diff.baseline == 0 {
                "unknown_baseline"
            } else {
                "minimum_retention"
            });
        }
        if search.max_new.is_some_and(|limit| diff.new.len() > limit) {
            failure = Some("max_new");
        }
        if search
            .max_hot_bytes
            .is_some_and(|limit| execution.hot_bytes > limit)
        {
            failure = Some("max_hot_bytes");
        }
        for (name, &minimum) in &search.protected_rule_bps {
            let before = &before_by_rule[name.as_str()];
            let after: Vec<_> = execution
                .alerts
                .iter()
                .filter(|alert| &alert.key.rule_id == name)
                .cloned()
                .collect();
            if before.is_empty() || !ratio(&impact(before, &after)?, minimum) {
                failure = Some(if before.is_empty() {
                    "unknown_protected_rule_retention"
                } else {
                    "protected_rule_retention"
                });
            }
        }
        if let Some(reason) = failure {
            *constraint_failures.entry(reason).or_default() += 1;
            return Ok(None);
        }
        let plan = Plan {
            mask,
            retained: diff.retained,
            new_alerts: diff.new.len(),
            hot_bytes: execution.hot_bytes,
            policy,
        };
        if !pareto.iter().any(|other| dominates(other, &plan)) {
            pareto.retain(|other| !dominates(&plan, other));
            pareto.push(plan.clone());
        }
        Ok(Some(plan))
    };
    if exact {
        for mask in 0..space.min(search.max_evaluations as u64) {
            if start.elapsed() >= timeout {
                break;
            }
            evaluate(mask)?;
        }
    } else {
        evaluate(0)?;
        let mut roots = vec![0];
        for _ in 0..search.actions.len() {
            if roots.is_empty() || start.elapsed() >= timeout {
                break;
            }
            let mut next = Vec::new();
            for root in roots {
                for action in 0..search.actions.len() {
                    let child = root | 1u64 << action;
                    if child != root {
                        if let Some(plan) = evaluate(child)? {
                            next.push(plan);
                        }
                    }
                }
            }
            next.sort_by_key(|plan| {
                (
                    plan.hot_bytes,
                    std::cmp::Reverse(plan.retained),
                    plan.new_alerts,
                    plan.mask,
                )
            });
            roots = next
                .into_iter()
                .take(search.beam_width)
                .map(|plan| plan.mask)
                .collect();
        }
    }
    let unexamined = space - seen.len() as u64;
    let optimum_proven = unexamined == 0;
    pareto.sort_by_key(|plan| {
        (
            plan.hot_bytes,
            std::cmp::Reverse(plan.retained),
            plan.new_alerts,
            plan.mask,
        )
    });
    let outcome = match (pareto.is_empty(), optimum_proven) {
        (true, true) => "proved_infeasible",
        (true, false) => "none_found",
        (false, true) => "exact",
        (false, false) => "feasible_unproven",
    };
    Ok(SearchResult {
        algorithm: if exact {
            "enumeration"
        } else if search.beam_width == 1 {
            "greedy"
        } else {
            "beam"
        },
        evaluated: seen.len(),
        constraint_failures,
        baseline: baseline.alerts.len(),
        unexamined,
        optimum_proven,
        timed_out: unexamined != 0 && start.elapsed() >= timeout,
        budget_exhausted: unexamined != 0 && seen.len() == search.max_evaluations,
        outcome,
        pareto,
    })
}

#[derive(Debug, Serialize, Deserialize)]
pub struct Witness {
    pub schema_version: u32,
    pub key: AlertKey,
    pub events: Vec<Event>,
    pub rules: Vec<Rule>,
    pub policy: Policy,
    pub baseline_witness_ids: Vec<u64>,
    pub one_minimal: bool,
    pub global_minimal: bool,
    pub evaluations: usize,
}

fn lost(
    events: &[Event],
    rules: &[Rule],
    policy: &Policy,
    key: &[u8],
) -> Result<Option<Vec<u64>>, ReplayError> {
    let original = baseline();
    let policies = [original, policy.clone()];
    let outputs = replay(events, rules, &policies, false, 1024, "witness")?;
    let mut before = None;
    for alert in &outputs[0].alerts {
        if canonical(&alert.key)? == key {
            before = Some(alert.witness_ids.clone());
            break;
        }
    }
    for alert in &outputs[1].alerts {
        if canonical(&alert.key)? == key {
            return Ok(None);
        }
    }
    Ok(before)
}

pub fn reproduce(witness: &Witness) -> Result<bool, ReplayError> {
    let actual = lost(
        &witness.events,
        &witness.rules,
        &witness.policy,
        &canonical(&witness.key)?,
    )?;
    Ok(actual == Some(witness.baseline_witness_ids.clone()))
}

pub fn explain(
    events: &[Event],
    rules: &[Rule],
    policy: &Policy,
    key: AlertKey,
    budget: usize,
) -> Result<Witness, ReplayError> {
    let trigger = events
        .iter()
        .find(|event| event.event_id == key.trigger_event_id)
        .ok_or_else(|| ReplayError("unknown trigger event".into()))?;
    let rule = rules
        .iter()
        .find(|rule| rule.rule_id == key.rule_id)
        .ok_or_else(|| ReplayError("unknown witness rule".into()))?;
    let window = match rule.correlation {
        Some(
            logration_ir::Correlation::EventCount { window_ms, .. }
            | logration_ir::Correlation::TemporalOrdered { window_ms, .. },
        ) => window_ms,
        None => 0,
    };
    let canonical_key = canonical(&key)?;
    // Projection and group checks can change membership, so keep every event in the time slice.
    let slice: Vec<_> = events
        .iter()
        .filter(|event| {
            event.order() <= trigger.order() && trigger.ts_ms.abs_diff(event.ts_ms) <= window
        })
        .cloned()
        .collect();
    let mut best = slice.clone();
    let mut evaluations = 1;
    let mut witness_ids = lost(&best, rules, policy, &canonical_key)?
        .ok_or_else(|| ReplayError("alert key is not lost under the candidate policy".into()))?;
    let (mut one_minimal, mut global_minimal) = (false, false);
    let mut tested = 0;
    while evaluations < budget && tested < best.len() {
        if best[tested].event_id == key.trigger_event_id {
            tested += 1;
            continue;
        }
        let mut trial = best.clone();
        trial.remove(tested);
        evaluations += 1;
        if let Some(found) = lost(&trial, rules, policy, &canonical_key)? {
            best = trial;
            witness_ids = found;
            tested = 0;
        } else {
            tested += 1;
        }
    }
    one_minimal |= tested == best.len();
    if slice.len() <= 12 {
        let non_trigger: Vec<_> = slice
            .iter()
            .filter(|event| event.event_id != key.trigger_event_id)
            .collect();
        let mut complete = true;
        'sizes: for size in 0..best.len() - 1 {
            for mask in 0..1u64 << non_trigger.len() {
                if mask.count_ones() as usize != size {
                    continue;
                }
                if evaluations >= budget {
                    complete = false;
                    break 'sizes;
                }
                let mut trial = vec![trigger.clone()];
                trial.extend(
                    non_trigger
                        .iter()
                        .enumerate()
                        .filter(|(i, _)| mask & (1 << i) != 0)
                        .map(|(_, event)| (*event).clone()),
                );
                evaluations += 1;
                if let Some(found) = lost(&trial, rules, policy, &canonical_key)? {
                    best = trial;
                    witness_ids = found;
                    break 'sizes;
                }
            }
        }
        global_minimal = complete;
        one_minimal |= complete;
    }
    best.sort_unstable_by_key(Event::order);
    Ok(Witness {
        schema_version: 1,
        key,
        events: best,
        rules: rules.to_vec(),
        policy: policy.clone(),
        baseline_witness_ids: witness_ids,
        one_minimal,
        global_minimal,
        evaluations,
    })
}
