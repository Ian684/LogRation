use logration_ir::{Value, canonical, validate_version};

macro_rules! json_value {
    ($name:ident, $wire:literal, $expected:expr) => {
        #[test]
        fn $name() {
            let parsed: Value = serde_json::from_str($wire).expect("valid typed value");
            assert_eq!(parsed, $expected);
            let encoded = canonical(&parsed).expect("serializable typed value");
            assert_eq!(serde_json::from_slice::<Value>(&encoded).unwrap(), parsed);
        }
    };
}

json_value!(null, "null", Value::Null);
json_value!(true_value, "true", Value::Bool(true));
json_value!(false_value, "false", Value::Bool(false));
json_value!(signed_minimum, "-9223372036854775808", Value::I64(i64::MIN));
json_value!(signed_maximum, "9223372036854775807", Value::I64(i64::MAX));
json_value!(unsigned, "9223372036854775808", Value::U64(1 << 63));
json_value!(
    unsigned_maximum,
    "18446744073709551615",
    Value::U64(u64::MAX)
);
json_value!(integer_zero, "0", Value::I64(0));
json_value!(decimal_one, "1.0", Value::Float(1.0.try_into().unwrap()));
json_value!(
    decimal_negative_zero,
    "-0.0",
    Value::Float(0.0.try_into().unwrap())
);
json_value!(unicode, r#""台灣😀""#, Value::String("台灣😀".into()));
json_value!(
    nested_list,
    "[null,[true,2]]",
    Value::List(vec![
        Value::Null,
        Value::List(vec![Value::Bool(true), Value::I64(2)])
    ])
);

#[test]
fn object_rejected() {
    assert!(serde_json::from_str::<Value>(r#"{"nested":"object"}"#).is_err());
}
#[test]
fn positive_integer_overflow_rejected() {
    assert!(serde_json::from_str::<Value>("18446744073709551616").is_err());
}
#[test]
fn negative_integer_overflow_rejected() {
    assert!(serde_json::from_str::<Value>("-9223372036854775809").is_err());
}
#[test]
fn infinite_decimal_rejected() {
    assert!(serde_json::from_str::<Value>("1e400").is_err());
}
#[test]
fn wrong_version_rejected() {
    assert!(validate_version(0).is_err());
    assert!(validate_version(2).is_err());
    assert_eq!(validate_version(1), Ok(()));
}
