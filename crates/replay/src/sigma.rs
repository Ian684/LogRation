use crate::{ReplayError, yaml};
use logration_ir::{Predicate as P, Rule, SCHEMA_VERSION, Value};
use serde_json::{Map, Value as Json};
use std::collections::{BTreeMap, BTreeSet};

pub struct Compiled {
    pub rule: Rule,
    pub depends_on: BTreeSet<String>,
}

fn unsupported(reason: impl std::fmt::Display) -> ReplayError {
    ReplayError(format!("unsupported Sigma input: {reason}"))
}

fn invalid(reason: impl std::fmt::Display) -> ReplayError {
    ReplayError(format!("invalid Sigma input: {reason}"))
}

pub fn compile(source: &str) -> Result<Compiled, ReplayError> {
    let input = yaml::parse(source)?;
    let root = input
        .as_object()
        .ok_or_else(|| invalid("expected a rule map"))?;
    if root.contains_key("correlation")
        || root.contains_key("filter")
        || root.contains_key("taxonomy")
    {
        return Err(unsupported(
            "use native IR for correlation; filter and taxonomy documents are unsupported",
        ));
    }
    let rule_id = root
        .get("id")
        .or_else(|| root.get("title"))
        .and_then(Json::as_str)
        .filter(|text| !text.is_empty())
        .ok_or_else(|| invalid("expected title or id"))?;
    let logsource = root
        .get("logsource")
        .and_then(Json::as_object)
        .ok_or_else(|| invalid("expected logsource map"))?;
    if logsource.get("product").and_then(Json::as_str) != Some("windows")
        || logsource.keys().any(|key| {
            !matches!(
                key.as_str(),
                "product" | "service" | "category" | "definition"
            )
        })
    {
        return Err(unsupported("logsource mapping"));
    }
    let source = match (
        logsource.get("service").and_then(Json::as_str),
        logsource.get("category").and_then(Json::as_str),
    ) {
        (Some("security"), None) => "windows_security",
        (Some("sysmon"), None) | (None, Some("process_creation")) => "windows_sysmon",
        _ => return Err(unsupported("logsource service/category")),
    };
    let detection = root
        .get("detection")
        .and_then(Json::as_object)
        .ok_or_else(|| invalid("expected detection map"))?;
    let cond = detection
        .get("condition")
        .and_then(Json::as_str)
        .ok_or_else(|| invalid("expected condition string"))?;
    let mut depends_on = BTreeSet::new();
    let mut selects = BTreeMap::new();
    for (key, item) in detection {
        if key == "condition" {
            continue;
        }
        if key == "timeframe" {
            return Err(unsupported("legacy timeframe"));
        }
        selects.insert(key.clone(), selection(item, &mut depends_on)?);
    }
    let tokens: Vec<_> = cond
        .split(|ch: char| ch.is_whitespace() || matches!(ch, '(' | ')'))
        .collect();
    if tokens.len() > 256 || cond.len() > 4096 {
        return Err(invalid("condition exceeds token or byte limit"));
    }
    let spaced = cond.replace('(', " ( ").replace(')', " ) ");
    let tokens: Vec<_> = spaced.split_whitespace().collect();
    let mut condition = Condition {
        tokens: &tokens,
        next: 0,
        selectors: &selects,
    };
    let predicate = condition.expression(0)?;
    if condition.next != tokens.len() {
        return Err(invalid("unexpected trailing condition tokens"));
    }
    Ok(Compiled {
        rule: Rule {
            schema_version: SCHEMA_VERSION,
            rule_id: rule_id.into(),
            version: 1,
            severity: root
                .get("level")
                .and_then(Json::as_str)
                .filter(|value| {
                    matches!(
                        *value,
                        "informational" | "low" | "medium" | "high" | "critical"
                    )
                })
                .map(str::to_owned),
            source_scope: Some(source.into()),
            predicate: P::AsciiFold(Box::new(predicate)),
            correlation: None,
            group_by: Vec::new(),
        },
        depends_on,
    })
}

fn selection(value: &Json, depends_on: &mut BTreeSet<String>) -> Result<P, ReplayError> {
    fn map(items: &Map<String, Json>, depends_on: &mut BTreeSet<String>) -> Result<P, ReplayError> {
        if items.is_empty() {
            return Err(invalid("empty selection"));
        }
        items
            .iter()
            .map(|(key, value)| atom(key, value, depends_on))
            .collect::<Result<_, _>>()
            .map(P::And)
    }
    match value {
        Json::Object(items) => map(items, depends_on),
        Json::Array(items) if !items.is_empty() => items
            .iter()
            .map(|item| {
                item.as_object()
                    .ok_or_else(|| unsupported("unqualified keyword selection"))
                    .and_then(|item| map(item, depends_on))
            })
            .collect::<Result<_, _>>()
            .map(P::Or),
        _ => Err(unsupported("selection shape")),
    }
}

fn atom(key: &str, value: &Json, depends: &mut BTreeSet<String>) -> Result<P, ReplayError> {
    let mut pieces = key.split('|');
    let name = pieces
        .next()
        .filter(|name| !name.is_empty())
        .ok_or_else(|| invalid("empty field"))?;
    let path = match name {
        "EventID" => "fields.event_id_native".into(),
        "Computer" => "fields.host".into(),
        _ => format!("fields.{name}"),
    };
    depends.insert(path.clone());
    let mut kind = "";
    let mut all = false;
    for modifier in pieces {
        match modifier {
            "all" if !all => all = true,
            "contains" | "startswith" | "endswith" | "exists" if kind.is_empty() => kind = modifier,
            _ => return Err(unsupported(format!("modifier {modifier}"))),
        }
    }
    if kind == "exists" {
        if all {
            return Err(unsupported("exists|all"));
        }
        return value
            .as_bool()
            .map(|yes| P::Exists(path, yes))
            .ok_or_else(|| invalid("exists requires a boolean"));
    }
    let values = value
        .as_array()
        .map(Vec::as_slice)
        .unwrap_or_else(|| std::slice::from_ref(value));
    if values.is_empty() {
        return Err(invalid("empty selection values"));
    }
    let words = values
        .iter()
        .map(|item| {
            if item.is_object() || item.is_array() {
                return Err(unsupported("non-scalar selection value"));
            }
            if kind.is_empty() {
                if let Some(text) = item.as_str() {
                    if text.contains(['*', '?', '\\']) {
                        return Ok(P::Glob(path.clone(), text.to_owned()));
                    }
                }
                return Value::from_json(item.clone())
                    .map(|item| P::Eq(path.clone(), item))
                    .map_err(|error| invalid(error));
            }
            let text = item
                .as_str()
                .ok_or_else(|| invalid("text modifier requires a string"))?;
            if text.contains(['*', '?']) {
                return Err(unsupported("wildcards with text modifier"));
            }
            Ok(match kind {
                "contains" => P::Contains(path.clone(), text.into()),
                "startswith" => P::Startswith(path.clone(), text.into()),
                _ => P::Endswith(path.clone(), text.into()),
            })
        })
        .collect::<Result<_, _>>()?;
    Ok(if all { P::And(words) } else { P::Or(words) })
}

struct Condition<'a> {
    tokens: &'a [&'a str],
    next: usize,
    selectors: &'a BTreeMap<String, P>,
}

impl<'a> Condition<'a> {
    fn pop(&mut self) -> Option<&'a str> {
        let value = self.tokens.get(self.next).copied();
        self.next += usize::from(value.is_some());
        value
    }
    fn take(&mut self, expected: &str) -> bool {
        if self
            .tokens
            .get(self.next)
            .is_some_and(|token| *token == expected)
        {
            self.next += 1;
            true
        } else {
            false
        }
    }
    fn expression(&mut self, depth: usize) -> Result<P, ReplayError> {
        let mut terms = vec![self.conjunction(depth)?];
        while self.take("or") {
            terms.push(self.conjunction(depth)?);
        }
        Ok(P::Or(terms))
    }
    fn conjunction(&mut self, depth: usize) -> Result<P, ReplayError> {
        let mut terms = vec![self.term(depth)?];
        while self.take("and") {
            terms.push(self.term(depth)?);
        }
        Ok(P::And(terms))
    }
    fn term(&mut self, depth: usize) -> Result<P, ReplayError> {
        if depth > 32 {
            return Err(invalid("condition nesting exceeds 32"));
        }
        if self.take("not") {
            return Ok(P::Not(Box::new(self.term(depth + 1)?)));
        }
        if self.take("(") {
            let inner = self.expression(depth + 1)?;
            if !self.take(")") {
                return Err(invalid("unclosed condition parenthesis"));
            }
            return Ok(inner);
        }
        let name = self.pop().ok_or_else(|| invalid("missing selector"))?;
        if matches!(name, "all" | "1") && self.take("of") {
            let pattern = self
                .pop()
                .ok_or_else(|| invalid("missing selector prefix"))?;
            let matches: Vec<_> = self
                .selectors
                .iter()
                .filter(|(key, _)| {
                    pattern == "them"
                        || pattern
                            .strip_suffix('*')
                            .map_or(key.as_str() == pattern, |prefix| key.starts_with(prefix))
                })
                .map(|(_, pred)| pred.clone())
                .collect();
            if matches.is_empty() {
                return Err(invalid("selector glob matched nothing"));
            }
            return Ok(if name == "all" {
                P::And(matches)
            } else {
                P::Or(matches)
            });
        }
        self.selectors
            .get(name)
            .cloned()
            .ok_or_else(|| invalid(format!("unknown selector {name}")))
    }
}
