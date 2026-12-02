pub mod optimize;
pub mod predicate;
pub mod sigma;
pub mod yaml;

use logration_ir::{
    Action, Alert, AlertKey, Correlation, Event, Policy, Protection, Rule, SCHEMA_VERSION, Value,
    canonical, validate_version,
};
use predicate::{Truth, evaluate, field};
use serde::Serialize;
use std::borrow::Cow;
use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet, VecDeque};
use std::fmt;

#[derive(Debug)]
pub struct ReplayError(pub String);

impl fmt::Display for ReplayError {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        out.write_str(&self.0)
    }
}

impl std::error::Error for ReplayError {}
impl From<serde_json::Error> for ReplayError {
    fn from(error: serde_json::Error) -> Self {
        Self(error.to_string())
    }
}

#[derive(Debug, Default, Serialize)]
pub struct Diagnostics {
    pub unknown_filters: u64,
    pub unknown_predicates: u64,
    pub missing_group_fields: u64,
}

#[derive(Debug, Serialize)]
pub struct Replay {
    pub alerts: Vec<Alert>,
    pub diagnostics: Diagnostics,
    pub kept_events: usize,
    pub hot_bytes: u64,
}

#[derive(Debug, Serialize)]
pub struct Impact {
    pub baseline: usize,
    pub retained: usize,
    pub retention: Option<f64>,
    pub lost: Vec<AlertKey>,
    pub new: Vec<AlertKey>,
    pub witness_drift: Vec<WitnessDrift>,
}

#[derive(Debug, Serialize)]
pub struct WitnessDrift {
    pub key: AlertKey,
    pub baseline: Vec<u64>,
    pub candidate: Vec<u64>,
}

type RuleIndex<'a> = BTreeMap<&'a str, usize>;

pub fn validate_rules(rules: &[Rule]) -> Result<(), ReplayError> {
    let mut registry = BTreeMap::new();
    for rule in rules {
        if validate_version(rule.schema_version).is_err()
            || rule.rule_id.is_empty()
            || rule.version == 0
            || registry.insert(rule.rule_id.as_str(), rule).is_some()
        {
            return Err(ReplayError(format!(
                "empty, duplicate or unsupported rule: {}",
                rule.rule_id
            )));
        }
        if let Some(Correlation::EventCount { threshold: 0, .. }) = rule.correlation {
            return Err(ReplayError(format!(
                "rule {} requires threshold >= 1",
                rule.rule_id
            )));
        }
    }
    for rule in rules {
        if let Some(Correlation::TemporalOrdered { rule_ids, .. }) = &rule.correlation {
            let unique: HashSet<_> = rule_ids.iter().collect();
            if !(2..=4).contains(&rule_ids.len())
                || unique.len() != rule_ids.len()
                || rule_ids.iter().any(|id| {
                    registry
                        .get(id.as_str())
                        .is_none_or(|r| r.correlation.is_some())
                })
            {
                return Err(ReplayError(format!(
                    "invalid base rules for ordered rule {}",
                    rule.rule_id
                )));
            }
        }
    }
    Ok(())
}

fn validate_policy(policy: &Policy) -> Result<(), ReplayError> {
    if validate_version(policy.schema_version).is_err() || policy.policy_id.is_empty() {
        return Err(ReplayError("invalid policy identity or schema".into()));
    }
    for field in &policy.projection.remove_fields {
        if !field.starts_with("fields.") || field.len() == 7 {
            return Err(ReplayError(
                "projection must name an event field with the fields. prefix".into(),
            ));
        }
    }
    if policy.protected_constraints.iter().any(|item| {
        matches!(item, Protection::Field { field } if policy.projection.remove_fields.contains(field))
    }) {
        return Err(ReplayError("projection conflicts with protected fields".into()));
    }
    if policy
        .cost_model
        .as_ref()
        .is_some_and(|model| Into::<f64>::into(model.per_unit) < 0.0)
    {
        return Err(ReplayError("negative cost rate".into()));
    }
    Ok(())
}

fn keep(policy: &Policy, event: &Event, diagnostics: &mut Diagnostics) -> bool {
    for constraint in &policy.protected_constraints {
        if let Protection::Event { when } = constraint {
            match evaluate(when, event) {
                Truth::True => return true,
                Truth::Unknown => {
                    diagnostics.unknown_filters += 1;
                    return true;
                }
                Truth::False => {}
            }
        }
    }
    for filter in &policy.filters {
        match evaluate(&filter.when, event) {
            Truth::True => return filter.action == Action::Keep,
            Truth::Unknown => {
                diagnostics.unknown_filters += 1;
                return true;
            }
            Truth::False => {}
        }
    }
    true
}

pub fn baseline() -> Policy {
    Policy {
        schema_version: SCHEMA_VERSION,
        policy_id: "keep_all".into(),
        filters: Vec::new(),
        projection: Default::default(),
        cost_model: None,
        protected_constraints: Vec::new(),
    }
}

fn match_rule(rule: &Rule, event: &Event) -> Truth {
    if rule
        .source_scope
        .as_ref()
        .is_some_and(|source| source != &event.source)
    {
        Truth::False
    } else {
        evaluate(&rule.predicate, event)
    }
}

#[derive(Default)]
struct Group {
    recent: VecDeque<(i64, u64)>,
    ordered: Vec<VecDeque<(i64, u64)>>,
}

struct Evaluation {
    states: Vec<HashMap<Vec<u8>, Group>>,
    output: Replay,
}

impl Evaluation {
    fn new(rule_count: usize) -> Self {
        Self {
            states: (0..rule_count).map(|_| HashMap::new()).collect(),
            output: Replay {
                alerts: Vec::new(),
                diagnostics: Diagnostics::default(),
                kept_events: 0,
                hot_bytes: 0,
            },
        }
    }

    fn process(
        &mut self,
        event: &Event,
        rules: &[Rule],
        indices: &RuleIndex<'_>,
        matches: &[Truth],
        run_id: &str,
        backend: &str,
    ) -> Result<(), ReplayError> {
        self.output.kept_events += 1;
        self.output.hot_bytes = self
            .output
            .hot_bytes
            .checked_add(canonical(event)?.len() as u64 + 1)
            .ok_or_else(|| ReplayError("canonical byte count overflow".into()))?;
        for (index, rule) in rules.iter().enumerate() {
            let ordered = match &rule.correlation {
                Some(Correlation::TemporalOrdered { rule_ids, .. }) => Some(rule_ids),
                _ => None,
            };
            if matches[index] == Truth::Unknown {
                self.output.diagnostics.unknown_predicates += 1;
            }
            if matches[index] != Truth::True && ordered.is_none() {
                continue;
            }
            let group: Option<Vec<Value>> = rule
                .group_by
                .iter()
                .map(|name| field(event, name).map(Cow::into_owned))
                .collect();
            let Some(group) = group else {
                self.output.diagnostics.missing_group_fields += 1;
                continue;
            };
            let witness = match &rule.correlation {
                None => Some(vec![event.event_id]),
                Some(Correlation::EventCount {
                    window_ms,
                    threshold,
                    ..
                }) => {
                    let state = self.states[index].entry(canonical(&group)?).or_default();
                    state.recent.push_back(event.order());
                    if state.recent.len() > *threshold {
                        state.recent.pop_front();
                    }
                    let oldest = state.recent.front().map(|entry| entry.0);
                    if state.recent.len() == *threshold
                        && oldest.is_some_and(|t| event.ts_ms.abs_diff(t) <= *window_ms)
                    {
                        Some(state.recent.iter().map(|entry| entry.1).collect())
                    } else {
                        None
                    }
                }
                Some(Correlation::TemporalOrdered {
                    window_ms,
                    rule_ids,
                }) => {
                    let state = self.states[index]
                        .entry(canonical(&group)?)
                        .or_insert_with(|| Group {
                            ordered: (1..rule_ids.len()).map(|_| VecDeque::new()).collect(),
                            ..Default::default()
                        });
                    for queue in &mut state.ordered {
                        while queue
                            .front()
                            .is_some_and(|entry| event.ts_ms.abs_diff(entry.0) > *window_ms)
                        {
                            queue.pop_front();
                        }
                    }
                    let mut found = None;
                    if matches[index] == Truth::True
                        && matches[indices[rule_ids.last().map(String::as_str).unwrap_or_default()]]
                            == Truth::True
                    {
                        let mut previous = None;
                        let mut selected = Vec::new();
                        for queue in &state.ordered {
                            if let Some(&entry) = queue
                                .iter()
                                .find(|&&entry| previous.is_none_or(|p| entry > p))
                            {
                                previous = Some(entry);
                                selected.push(entry.1);
                            } else {
                                break;
                            }
                        }
                        if selected.len() == state.ordered.len() {
                            selected.push(event.event_id);
                            found = Some(selected);
                        }
                    }
                    for (queue, id) in state.ordered.iter_mut().zip(rule_ids) {
                        if matches[indices[id.as_str()]] == Truth::True {
                            queue.push_back(event.order());
                        }
                    }
                    found
                }
            };
            if let Some(witness_ids) = witness {
                self.output.alerts.push(Alert {
                    schema_version: SCHEMA_VERSION,
                    key: AlertKey {
                        rule_id: rule.rule_id.clone(),
                        group_key: group,
                        trigger_event_id: event.event_id,
                    },
                    witness_ids,
                    rule_version: rule.version,
                    backend: backend.into(),
                    run_id: run_id.into(),
                });
            }
        }
        Ok(())
    }
}

pub fn replay(
    events: &[Event],
    rules: &[Rule],
    policies: &[Policy],
    shared: bool,
    chunk_size: usize,
    run_id: &str,
) -> Result<Vec<Replay>, ReplayError> {
    validate_rules(rules)?;
    if chunk_size == 0 {
        return Err(ReplayError("chunk size must be positive".into()));
    }
    let mut ids = HashSet::new();
    let mut sorted: Vec<_> = events.iter().collect();
    for event in &sorted {
        event
            .validate()
            .map_err(|error| ReplayError(error.to_string()))?;
        if !ids.insert(event.event_id) {
            return Err(ReplayError("duplicate event ID".into()));
        }
    }
    sorted.sort_unstable_by_key(|event| event.order());
    let indices = rules
        .iter()
        .enumerate()
        .map(|(index, rule)| (rule.rule_id.as_str(), index))
        .collect();
    let mut states: Vec<_> = policies
        .iter()
        .map(|_| Evaluation::new(rules.len()))
        .collect();
    let mut policy_ids = BTreeSet::new();
    for policy in policies {
        validate_policy(policy)?;
        if !policy_ids.insert(&policy.policy_id) {
            return Err(ReplayError("duplicate policy ID".into()));
        }
    }
    let pure_shared = shared
        && policies
            .iter()
            .any(|p| p.projection.remove_fields.is_empty());
    let mut retained = vec![0u64; policies.len().div_ceil(64)];
    for chunk in sorted.chunks(chunk_size) {
        for &event in chunk {
            retained.fill(0);
            for (i, (policy, state)) in policies.iter().zip(&mut states).enumerate() {
                if keep(policy, event, &mut state.output.diagnostics) {
                    retained[i / 64] |= 1 << (i % 64);
                }
            }
            let shared_matches: Vec<_> = if pure_shared {
                rules.iter().map(|rule| match_rule(rule, event)).collect()
            } else {
                Vec::new()
            };
            for (i, (policy, state)) in policies.iter().zip(&mut states).enumerate() {
                if retained[i / 64] & (1 << (i % 64)) == 0 {
                    continue;
                }
                let (projected, backend) = if policy.projection.remove_fields.is_empty() {
                    (
                        Cow::Borrowed(event),
                        if shared { "cpu_shared" } else { "cpu_scalar" },
                    )
                } else {
                    let mut copy = event.clone();
                    for path in &policy.projection.remove_fields {
                        if let Some(key) = path.strip_prefix("fields.") {
                            copy.fields.remove(key);
                        }
                    }
                    (Cow::Owned(copy), "cpu_scalar")
                };
                let local_matches;
                let matches = if pure_shared && policy.projection.remove_fields.is_empty() {
                    &shared_matches
                } else {
                    local_matches = rules
                        .iter()
                        .map(|rule| match_rule(rule, &projected))
                        .collect();
                    &local_matches
                };
                state.process(&projected, rules, &indices, matches, run_id, backend)?;
            }
        }
    }
    Ok(states.into_iter().map(|state| state.output).collect())
}

pub fn impact(baseline: &[Alert], candidate: &[Alert]) -> Result<Impact, ReplayError> {
    fn index(alerts: &[Alert]) -> Result<BTreeMap<Vec<u8>, &Alert>, ReplayError> {
        let mut map = BTreeMap::new();
        for alert in alerts {
            if map.insert(canonical(&alert.key)?, alert).is_some() {
                return Err(ReplayError("duplicate alert key".into()));
            }
        }
        Ok(map)
    }
    let left = index(baseline)?;
    let right = index(candidate)?;
    let mut result = Impact {
        baseline: left.len(),
        retained: 0,
        retention: None,
        lost: Vec::new(),
        new: Vec::new(),
        witness_drift: Vec::new(),
    };
    for (key, alert) in &left {
        if let Some(other) = right.get(key) {
            result.retained += 1;
            if alert.witness_ids != other.witness_ids {
                result.witness_drift.push(WitnessDrift {
                    key: alert.key.clone(),
                    baseline: alert.witness_ids.clone(),
                    candidate: other.witness_ids.clone(),
                });
            }
        } else {
            result.lost.push(alert.key.clone());
        }
    }
    for (key, alert) in right {
        if !left.contains_key(&key) {
            result.new.push(alert.key.clone());
        }
    }
    if result.baseline != 0 {
        result.retention = Some(result.retained as f64 / result.baseline as f64);
    }
    Ok(result)
}
