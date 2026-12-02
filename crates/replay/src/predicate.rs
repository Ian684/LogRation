use logration_ir::{Event, Predicate, Value};
use std::borrow::Cow;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Truth {
    True,
    False,
    Unknown,
}

impl From<bool> for Truth {
    fn from(value: bool) -> Self {
        if value { Self::True } else { Self::False }
    }
}

pub fn field<'a>(event: &'a Event, path: &str) -> Option<Cow<'a, Value>> {
    match path {
        "event_type" => Some(Cow::Owned(Value::String(event.event_type.clone()))),
        "source" => Some(Cow::Owned(Value::String(event.source.clone()))),
        "event_id" => Some(Cow::Owned(
            i64::try_from(event.event_id).map_or(Value::U64(event.event_id), Value::I64),
        )),
        "ts_ms" => Some(Cow::Owned(Value::I64(event.ts_ms))),
        _ => event
            .fields
            .get(path.strip_prefix("fields.")?)
            .map(Cow::Borrowed),
    }
}

pub fn evaluate(predicate: &Predicate, event: &Event) -> Truth {
    eval(predicate, event, false)
}

fn eval(predicate: &Predicate, event: &Event, ascii_fold: bool) -> Truth {
    use Predicate::*;
    use Truth::*;
    match predicate {
        Always(value) => (*value).into(),
        Eq(path, rhs) => get(event, path, |value| equals(value, rhs, ascii_fold)),
        In(path, values) => get(event, path, |value| {
            values.iter().any(|rhs| equals(value, rhs, ascii_fold))
        }),
        Contains(path, needle) => text(event, path, needle, ascii_fold, |text, needle| {
            text.contains(needle)
        }),
        Startswith(path, needle) => text(event, path, needle, ascii_fold, |text, needle| {
            text.starts_with(needle)
        }),
        Endswith(path, needle) => text(event, path, needle, ascii_fold, |text, needle| {
            text.ends_with(needle)
        }),
        Glob(path, needle) => text(event, path, needle, ascii_fold, glob),
        Exists(path, expected) => (field(event, path).is_some() == *expected).into(),
        AsciiFold(inner) => eval(inner, event, true),
        Not(inner) => match eval(inner, event, ascii_fold) {
            True => False,
            False => True,
            Unknown => Unknown,
        },
        And(items) => {
            let mut answer = True;
            for item in items {
                match eval(item, event, ascii_fold) {
                    False => return False,
                    Unknown => answer = Unknown,
                    True => {}
                }
            }
            answer
        }
        Or(items) => {
            let mut answer = False;
            for item in items {
                match eval(item, event, ascii_fold) {
                    True => return True,
                    Unknown => answer = Unknown,
                    False => {}
                }
            }
            answer
        }
    }
}

fn get(event: &Event, path: &str, check: impl FnOnce(&Value) -> bool) -> Truth {
    field(event, path).map_or(Truth::Unknown, |value| check(&value).into())
}

fn equals(left: &Value, right: &Value, fold: bool) -> bool {
    match (left, right) {
        (Value::String(left), Value::String(right)) if fold => left.eq_ignore_ascii_case(right),
        (Value::List(left), Value::List(right)) if fold => {
            left.len() == right.len()
                && left
                    .iter()
                    .zip(right)
                    .all(|(left, right)| equals(left, right, fold))
        }
        (Value::List(values), _) if fold => values.iter().any(|value| equals(value, right, fold)),
        _ => left == right,
    }
}

fn text(
    event: &Event,
    path: &str,
    needle: &str,
    fold: bool,
    check: fn(&str, &str) -> bool,
) -> Truth {
    fn matches(value: &Value, needle: &str, fold: bool, check: fn(&str, &str) -> bool) -> bool {
        match value {
            Value::String(value) if fold => check(&value.to_ascii_lowercase(), needle),
            Value::String(value) => check(value, needle),
            Value::List(values) if fold => values.iter().any(|v| matches(v, needle, fold, check)),
            _ => false,
        }
    }
    let needle = if fold {
        Cow::Owned(needle.to_ascii_lowercase())
    } else {
        Cow::Borrowed(needle)
    };
    get(event, path, |value| matches(value, &needle, fold, check))
}

#[derive(Clone, Copy, PartialEq)]
enum Token {
    Star,
    Any,
    Literal(char),
}

fn glob(value: &str, pattern: &str) -> bool {
    let mut tokens = Vec::new();
    let mut chars = pattern.chars().peekable();
    while let Some(next) = chars.next() {
        let token = match next {
            '*' => Token::Star,
            '?' => Token::Any,
            '\\' if matches!(chars.peek(), Some('*' | '?' | '\\')) => {
                Token::Literal(chars.next().unwrap_or('\\'))
            }
            other => Token::Literal(other),
        };
        if token != Token::Star || tokens.last() != Some(&Token::Star) {
            tokens.push(token);
        }
    }
    let chars: Vec<_> = value.chars().collect();
    let (mut at, mut token, mut star) = (0, 0, None);
    while at < chars.len() {
        match tokens.get(token) {
            Some(Token::Any) => {
                at += 1;
                token += 1;
            }
            Some(Token::Literal(want)) if chars[at] == *want => {
                at += 1;
                token += 1;
            }
            Some(Token::Star) => {
                star = Some((token, at));
                token += 1;
            }
            _ => {
                let Some((resume, used)) = star else {
                    return false;
                };
                at = used + 1;
                token = resume + 1;
                star = Some((resume, at));
            }
        }
    }
    tokens[token..].iter().all(|item| *item == Token::Star)
}
