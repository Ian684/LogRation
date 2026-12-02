use super::Mapping;
use logration_ir::Value;
use serde_json::Value as Json;
use std::collections::BTreeMap;

type Mapped = (i64, &'static str, String, BTreeMap<String, Value>);

pub(super) fn parse(mapping: Mapping, raw: &[u8]) -> Result<Mapped, &'static str> {
    let text = std::str::from_utf8(raw).map_err(|_| "invalid UTF-8")?;
    match mapping {
        Mapping::WindowsJsonV1 => windows(text),
        Mapping::LanlAuthV1 => lanl(text),
    }
}

fn windows(text: &str) -> Result<Mapped, &'static str> {
    let json: Json = serde_json::from_str(text).map_err(|_| "invalid JSON record")?;
    let system = json.as_object().ok_or("expected a JSON object")?;
    let channel = system
        .get("Channel")
        .ok_or("missing Channel")?
        .as_str()
        .ok_or("invalid Channel")?;
    let source = match channel {
        "Security" => "windows_security",
        "Microsoft-Windows-Sysmon/Operational" => "windows_sysmon",
        _ => return Err("unsupported Windows channel"),
    };
    let code = system.get("EventID").ok_or("missing EventID")?;
    let code = code
        .as_u64()
        .or_else(|| code.as_str()?.parse().ok())
        .filter(|&id| id > 0 && id <= u32::MAX.into())
        .ok_or("invalid EventID")?;
    let time = system
        .get("TimeCreated")
        .ok_or("missing TimeCreated")?
        .as_str()
        .ok_or("invalid TimeCreated")?;
    let ts_ms = timestamp(time).ok_or("invalid RFC3339 timestamp or missing offset")?;
    let host = system
        .get("Computer")
        .ok_or("missing Computer")?
        .as_str()
        .filter(|str| !str.is_empty())
        .ok_or("invalid Computer")?;
    let mut fields = BTreeMap::new();
    if let Some(data) = system.get("EventData") {
        for (name, value) in data.as_object().ok_or("invalid EventData map")? {
            fields.insert(
                name.clone(),
                Value::from_json(value.clone()).map_err(|_| "invalid field value")?,
            );
        }
    }
    if let Some(user) = fields.get("TargetUserName").or_else(|| fields.get("User")) {
        fields.insert("user".into(), user.clone());
    }
    fields.insert("host".into(), Value::String(host.into()));
    fields.insert("event_id_native".into(), Value::I64(code as i64));
    let event_type = match (source, code) {
        ("windows_security", 4624) => "logon_success".into(),
        ("windows_security", 4625) => "logon_failed".into(),
        ("windows_sysmon", 1) => "process_create".into(),
        _ => format!("event_{code}"),
    };
    Ok((ts_ms, source, event_type, fields))
}

fn timestamp(text: &str) -> Option<i64> {
    if !text.is_ascii() || text.len() < 20 {
        return None;
    }
    let digits = |value: &str| -> Option<i64> {
        if value.bytes().all(|byte| byte.is_ascii_digit()) {
            value.parse().ok()
        } else {
            None
        }
    };
    let separators = [
        text.as_bytes()[4],
        text.as_bytes()[7],
        text.as_bytes()[10],
        text.as_bytes()[13],
        text.as_bytes()[16],
    ];
    if &separators != b"--T::" {
        return None;
    }
    let year = digits(&text[..4])?;
    let month = usize::try_from(digits(&text[5..7])?).ok()?;
    let day = digits(&text[8..10])?;
    let hour = digits(&text[11..13])?;
    let minute = digits(&text[14..16])?;
    let second = digits(&text[17..19])?;
    if year < 1 || !(1..=12).contains(&month) || day < 1 || hour > 23 || minute > 59 || second > 59
    {
        return None;
    }
    let leap = |year: i64| year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
    let months = [
        31,
        if leap(year) { 29 } else { 28 },
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ];
    if day > months[month - 1] {
        return None;
    }
    let before_year = |year: i64| {
        let previous = year - 1;
        previous * 365 + previous / 4 - previous / 100 + previous / 400
    };
    let days =
        before_year(year) - before_year(1970) + months[..month - 1].iter().sum::<i64>() + day - 1;
    let mut tail = &text[19..];
    let mut ms = 0;
    if let Some(fraction) = tail.strip_prefix('.') {
        let count = fraction.bytes().take_while(u8::is_ascii_digit).count();
        if count == 0 {
            return None;
        }
        for (index, byte) in fraction.bytes().take(count.min(3)).enumerate() {
            ms += i64::from(byte - b'0') * [100, 10, 1][index];
        }
        tail = &fraction[count..];
    }
    let offset = match tail.as_bytes() {
        b"Z" => 0,
        [sign @ (b'+' | b'-'), _, _, b':', _, _] => {
            let hours = digits(&tail[1..3])?;
            let minutes = digits(&tail[4..6])?;
            if hours > 23 || minutes > 59 || (*sign == b'-' && hours == 0 && minutes == 0) {
                return None;
            }
            let seconds = hours * 3600 + minutes * 60;
            if *sign == b'-' { -seconds } else { seconds }
        }
        _ => return None,
    };
    Some((days * 86400 + hour * 3600 + minute * 60 + second - offset) * 1000 + ms)
}

fn csv_record(mut input: &str) -> Result<Vec<String>, &'static str> {
    let mut fields = Vec::new();
    loop {
        let mut field = String::new();
        if let Some(quoted) = input.strip_prefix('"') {
            input = quoted;
            loop {
                let end = input.find('"').ok_or("unclosed CSV quote")?;
                field.push_str(&input[..end]);
                input = &input[end + 1..];
                if let Some(rest) = input.strip_prefix('"') {
                    field.push('"');
                    input = rest;
                } else {
                    break;
                }
            }
        } else {
            let end = input.find(',').unwrap_or(input.len());
            let unquoted = &input[..end];
            if unquoted.contains('"') {
                return Err("quote in unquoted CSV field");
            }
            field.push_str(unquoted);
            input = &input[end..];
        }
        fields.push(field);
        if input.is_empty() {
            return Ok(fields);
        }
        input = input
            .strip_prefix(',')
            .ok_or("unexpected text after CSV quote")?;
    }
}

fn lanl(text: &str) -> Result<Mapped, &'static str> {
    let parts = csv_record(text)?;
    let [
        time,
        origin_user,
        user,
        origin_host,
        host,
        auth,
        logon,
        orientation,
        outcome,
    ] = parts.as_slice()
    else {
        return Err("expected nine LANL authentication columns");
    };
    let ts_ms = time
        .parse::<i64>()
        .ok()
        .filter(|&value| value >= 1)
        .and_then(|value| value.checked_mul(1000))
        .ok_or("invalid LANL relative seconds")?;
    let event_type = match outcome.as_str() {
        "Success" => "logon_success",
        "Fail" => "logon_failed",
        "?" => "logon_unknown",
        _ => return Err("invalid LANL authentication outcome"),
    };
    let fields = [
        ("source_user", origin_user),
        ("user", user),
        ("source_host", origin_host),
        ("host", host),
        ("authentication_type", auth),
        ("logon_type", logon),
        ("orientation", orientation),
        ("outcome", outcome),
    ]
    .into_iter()
    .filter(|(_, value)| value.as_str() != "?" && !value.is_empty())
    .map(|(name, value)| (name.into(), Value::String(value.clone())))
    .collect();
    Ok((ts_ms, "lanl_auth", event_type.into(), fields))
}

#[cfg(test)]
mod tests {
    use super::{csv_record, parse, timestamp};
    use crate::Mapping;
    use logration_ir::Value;

    macro_rules! datetime {
        ($name:ident, $text:literal, $result:expr) => {
            #[test]
            fn $name() {
                assert_eq!(timestamp($text), $result);
            }
        };
    }
    datetime!(epoch, "1970-01-01T00:00:00Z", Some(0));
    datetime!(negative_epoch, "1969-12-31T23:59:59.999Z", Some(-1));
    datetime!(positive_zone, "1970-01-01T08:00:00+08:00", Some(0));
    datetime!(negative_zone, "1969-12-31T19:00:00-05:00", Some(0));
    datetime!(sub_ms, "1970-01-01T00:00:00.1234567Z", Some(123));
    datetime!(one_fractional_digit, "1970-01-01T00:00:00.1Z", Some(100));
    datetime!(leap_day, "2000-02-29T00:00:00Z", Some(951_782_400_000));
    datetime!(invalid_leap_day, "1900-02-29T00:00:00Z", None);
    datetime!(invalid_month, "2026-14-30T00:00:00Z", None);
    datetime!(invalid_date, "2026-04-31T00:00:00Z", None);
    datetime!(invalid_clock, "2026-04-30T24:00:00Z", None);
    datetime!(missing_zone, "2026-04-30T12:00:00", None);
    datetime!(unknown_zone, "2026-04-30T12:00:00-00:00", None);
    datetime!(invalid_zone, "2026-04-30T12:00:00+00:99", None);
    datetime!(non_ascii_date, "2026-04-30T🚀:00:00Z", None);

    #[test]
    fn escaped_csv_fields() {
        assert_eq!(
            csv_record(r#"a,"b,c","d""e","#).unwrap(),
            ["a", "b,c", "d\"e", ""]
        );
    }
    #[test]
    fn unclosed_csv() {
        assert!(csv_record("a,\"b").is_err());
    }
    #[test]
    fn invalid_csv_quote_placement() {
        assert!(csv_record("a,b\"c").is_err());
    }
    #[test]
    fn text_after_csv_quote() {
        assert!(csv_record("a,\"b\"c").is_err());
    }
    #[test]
    fn invalid_utf8() {
        assert_eq!(
            parse(Mapping::WindowsJsonV1, &[0xff]).unwrap_err(),
            "invalid UTF-8"
        );
    }
    #[test]
    fn source_schema_rejects_unknown_channel() {
        assert_eq!(
            parse(Mapping::WindowsJsonV1, br#"{"Channel":"Unsupported"}"#).unwrap_err(),
            "unsupported Windows channel"
        );
    }
    #[test]
    fn source_schema_reports_missing_field() {
        assert_eq!(
            parse(Mapping::WindowsJsonV1, br#"{"Channel":"Security"}"#).unwrap_err(),
            "missing EventID"
        );
    }
    #[test]
    fn invalid_lanl_timestamp() {
        for input in [
            b"0,a,b,c,d,e,f,g,Fail".as_slice(),
            b"9223372036854775807,a,b,c,d,e,f,g,Fail",
        ] {
            assert_eq!(
                parse(Mapping::LanlAuthV1, input).unwrap_err(),
                "invalid LANL relative seconds"
            );
        }
    }
    #[test]
    fn lanl_unknown_is_not_null() {
        let (_, _, _, fields) = parse(Mapping::LanlAuthV1, b"1,a,?,c,d,e,f,g,Success").unwrap();
        assert_eq!(fields.get("user"), None);
        assert_eq!(fields.get("host"), Some(&Value::String("d".into())));
    }
}
