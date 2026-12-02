//! A restricted data-only YAML profile for plain maps and scalar lists.

use crate::ReplayError;
use serde_json::{Map, Value};

pub fn parse(source: &str) -> Result<Value, ReplayError> {
    if source.len() > 512 * 1024 {
        return Err(ReplayError("rule or policy file exceeds 512 KiB".into()));
    }
    if let Ok(value) = serde_json::from_str(source) {
        return Ok(value);
    }
    let mut lines = Vec::new();
    for (index, line) in source.lines().enumerate() {
        let indent = line.bytes().take_while(|byte| *byte == b' ').count();
        let tail = strip_comment(&line[indent..])?;
        if tail.trim().is_empty() || (lines.is_empty() && tail == "---") {
            continue;
        }
        if tail.starts_with('\t') || tail == "---" || tail == "..." {
            return Err(ReplayError(format!(
                "unsupported YAML syntax at line {}",
                index + 1
            )));
        }
        lines.push((indent, tail.trim_end(), index + 1));
    }
    let mut index = 0;
    let root = lines.first().map_or(0, |line| line.0);
    let parsed = block(&lines, &mut index, root, 0)?;
    if index != lines.len() {
        return Err(ReplayError("invalid YAML trailing block".into()));
    }
    Ok(parsed)
}

fn strip_comment(line: &str) -> Result<&str, ReplayError> {
    let mut quote = None;
    let mut escaped = false;
    let mut blank = true;
    for (index, c) in line.char_indices() {
        if escaped {
            escaped = false;
            continue;
        }
        if let Some(current) = quote {
            if current == '"' && c == '\\' {
                escaped = true;
            } else if c == current {
                quote = None;
            }
        } else if (blank || line[..index].ends_with(['[', ',', ':'])) && matches!(c, '\'' | '"') {
            quote = Some(c);
        } else if blank && c == '#' {
            return Ok(&line[..index]);
        }
        blank = c.is_whitespace();
    }
    if quote.is_some() {
        return Err(ReplayError("unterminated YAML quote".into()));
    }
    Ok(line)
}

fn split_map(line: &str) -> Option<(&str, &str)> {
    line.match_indices(':').find_map(|(i, _)| {
        let rest = &line[i + 1..];
        (rest.is_empty() || rest.starts_with(' ')).then(|| (line[..i].trim(), rest.trim()))
    })
}

fn block(
    lines: &[(usize, &str, usize)],
    index: &mut usize,
    indent: usize,
    depth: usize,
) -> Result<Value, ReplayError> {
    if depth >= 32 {
        return Err(ReplayError("exceeded YAML depth 32".into()));
    }
    let Some(&(_, first, _)) = lines.get(*index) else {
        return Ok(Value::Null);
    };
    let is_list = first == "-" || first.starts_with("- ");
    let mut array = Vec::new();
    let mut map = Map::new();
    while let Some(&(level, content, line)) = lines.get(*index) {
        if level < indent {
            break;
        }
        if level > indent {
            return Err(ReplayError(format!(
                "unexpected indentation at line {line}"
            )));
        }
        *index += 1;
        let parse_value = |index: &mut usize, text: &str| {
            if text.is_empty() && lines.get(*index).is_some_and(|next| next.0 > indent) {
                block(lines, index, lines[*index].0, depth + 1)
            } else {
                scalar(text, depth + 1)
            }
        };
        if is_list {
            let item = content
                .strip_prefix('-')
                .filter(|value| value.is_empty() || value.starts_with(' '))
                .ok_or_else(|| ReplayError(format!("expected YAML list item at line {line}")))?
                .trim();
            if split_map(item).is_some() {
                let start = *index;
                while lines.get(*index).is_some_and(|next| next.0 > indent) {
                    *index += 1;
                }
                let nested_indent = indent + 2;
                let mut nested = vec![(nested_indent, item, line)];
                nested.extend_from_slice(&lines[start..*index]);
                let mut parsed = 0;
                array.push(block(&nested, &mut parsed, nested_indent, depth + 1)?);
                if parsed != nested.len() {
                    return Err(ReplayError("incomplete YAML list map".into()));
                }
            } else {
                array.push(parse_value(index, item)?);
            }
        } else {
            let (key, value) = split_map(content)
                .ok_or_else(|| ReplayError(format!("expected YAML map at line {line}")))?;
            let key = if key.starts_with(['\'', '"']) {
                scalar(key, depth + 1)?
                    .as_str()
                    .ok_or_else(|| ReplayError("non-string YAML key".into()))?
                    .to_owned()
            } else {
                key.to_owned()
            };
            if key.is_empty() || key == "<<" || key.starts_with(['!', '&', '*', '{', '[', '?']) {
                return Err(ReplayError("unsupported YAML key, tag or alias".into()));
            }
            if map.insert(key, parse_value(index, value)?).is_some() {
                return Err(ReplayError(format!("duplicate YAML key at line {line}")));
            }
        }
    }
    Ok(if is_list {
        Value::Array(array)
    } else {
        Value::Object(map)
    })
}

fn scalar(text: &str, depth: usize) -> Result<Value, ReplayError> {
    if depth >= 32 {
        return Err(ReplayError("exceeded YAML depth 32".into()));
    }
    if text.is_empty() || text == "~" {
        return Ok(Value::Null);
    }
    if let Ok(value) = serde_json::from_str(text) {
        return Ok(value);
    }
    if let Some(rest) = text.strip_prefix('\'') {
        return rest
            .strip_suffix('\'')
            .map(|str| Value::String(str.replace("''", "'")))
            .ok_or_else(|| ReplayError("invalid single-quoted YAML scalar".into()));
    }
    if let Some(inner) = text
        .strip_prefix('[')
        .and_then(|text| text.strip_suffix(']'))
    {
        let mut values = Vec::new();
        for item in inner.split(',') {
            if item.contains(['[', ']', '"', '\'']) || item.trim().is_empty() {
                return Err(ReplayError(
                    "use block lists for nested or quoted non-JSON YAML values".into(),
                ));
            }
            values.push(scalar(item.trim(), depth + 1)?);
        }
        return Ok(Value::Array(values));
    }
    if text.starts_with(['!', '&', '*', '|', '>', '{', '"', '[', '%', '@', '`'])
        || split_map(text).is_some()
    {
        return Err(ReplayError(
            "unsupported YAML tag, alias, scalar or flow syntax".into(),
        ));
    }
    Ok(Value::String(text.into()))
}
