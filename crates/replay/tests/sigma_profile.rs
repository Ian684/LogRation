use logration_ir::{Event, Provenance, Value};
use logration_replay::{
    predicate::{Truth, evaluate},
    sigma, yaml,
};
use std::collections::BTreeMap;

fn sample() -> Event {
    let string = |text: &str| Value::String(text.into());
    Event {
        schema_version: 1,
        event_id: 1,
        ts_ms: 0,
        source: "windows_security".into(),
        event_type: "logon_failed".into(),
        fields: BTreeMap::from([
            ("event_id_native".into(), Value::I64(4625)),
            ("User".into(), string("ALIce")),
            ("Group".into(), string("west*1")),
            ("Évent".into(), string("Étage")),
            (
                "List".into(),
                Value::List(vec![string("one"), string("TWO")]),
            ),
            ("Null".into(), Value::Null),
        ]),
        provenance: Provenance {
            dataset_id: "test".into(),
            source_file_sha256: "a".repeat(64),
            record_index: 0,
            raw_len_bytes: 1,
            mapping_version: "v1".into(),
        },
    }
}

fn compile(detection: &str) -> Result<sigma::Compiled, logration_replay::ReplayError> {
    sigma::compile(&format!(
        "title: Test rule\nlogsource:\n  product: windows\n  service: security\ndetection:\n{detection}\n"
    ))
}

macro_rules! query {
    ($name:ident, $text:literal, $answer:ident) => {
        #[test]
        fn $name() {
            let rule = compile($text).expect("supported Sigma");
            assert_eq!(evaluate(&rule.rule.predicate, &sample()), Truth::$answer);
        }
    };
}

query!(
    event_id,
    "  selection:\n    EventID: 4625\n  condition: selection",
    True
);
query!(
    type_sensitive,
    "  selection:\n    EventID: '4625'\n  condition: selection",
    False
);
query!(
    ascii_fold,
    "  selection:\n    User: alice\n  condition: selection",
    True
);
query!(
    unicode_fold_boundary,
    "  selection:\n    Évent: étage\n  condition: selection",
    False
);
query!(
    contains,
    "  s:\n    User|contains: LI\n  condition: s",
    True
);
query!(
    starts_with,
    "  s:\n    User|startswith: aL\n  condition: s",
    True
);
query!(
    ends_with,
    "  s:\n    User|endswith: ICE\n  condition: s",
    True
);
query!(
    escaped_glob,
    "  s:\n    Group: 'west\\*?'\n  condition: s",
    True
);
query!(
    wildcard_prefix,
    "  s:\n    Group: 'wes*'\n  condition: s",
    True
);
query!(
    glob_negative,
    "  s:\n    Group: 'east*'\n  condition: s",
    False
);
query!(list_match, "  s:\n    List: two\n  condition: s", True);
query!(
    list_any,
    "  s:\n    User: [frank, alice]\n  condition: s",
    True
);
query!(
    list_all,
    "  s:\n    User|contains|all:\n      - AL\n      - ce\n  condition: s",
    True
);
query!(
    list_all_fails,
    "  s:\n    User|contains|all: [AL, z]\n  condition: s",
    False
);
query!(
    list_of_maps,
    "  s:\n    - User: alice\n      EventID: 4625\n    - User: tom\n  condition: s",
    True
);
query!(
    exists_missing,
    "  s:\n    Absent|exists: false\n  condition: s",
    True
);
query!(
    exists_null,
    "  s:\n    'Null|exists': true\n  condition: s",
    True
);
query!(null_match, "  s:\n    'Null': null\n  condition: s", True);
query!(
    not_missing,
    "  s:\n    Missing: a\n  condition: not s",
    Unknown
);
query!(
    false_and_unknown,
    "  s:\n    Missing: a\n    User: tom\n  condition: s",
    False
);
query!(
    true_or_unknown,
    "  a:\n    Missing: a\n  b:\n    User: alice\n  condition: a or b",
    True
);
query!(
    group_not,
    "  a:\n    User: alice\n  b:\n    User: tom\n  condition: not (a and b)",
    True
);
query!(
    one_of,
    "  sel_a:\n    User: alice\n  sel_b:\n    User: tom\n  condition: 1 of sel_*",
    True
);
query!(
    all_of,
    "  sel_a:\n    User: alice\n  sel_b:\n    User: tom\n  condition: all of sel_*",
    False
);

macro_rules! rejected {
    ($name:ident, $text:literal) => {
        #[test]
        fn $name() {
            assert!(compile($text).is_err());
        }
    };
}
rejected!(regex, "  s:\n    User|re: alice\n  condition: s");
rejected!(base64, "  s:\n    User|base64: alice\n  condition: s");
rejected!(cidr, "  s:\n    Ip|cidr: 192.0.2.0/24\n  condition: s");
rejected!(fieldref, "  s:\n    User|fieldref: Name\n  condition: s");
rejected!(unqualified, "  s: [alice, bob]\n  condition: s");
rejected!(
    unknown_selection,
    "  s:\n    User: alice\n  condition: missing"
);
rejected!(
    unfinished_condition,
    "  s:\n    User: alice\n  condition: s and"
);
rejected!(parenthesis, "  s:\n    User: alice\n  condition: (s");
rejected!(
    trailing_condition,
    "  s:\n    User: alice\n  condition: s s"
);
rejected!(unknown_of, "  s:\n    User: alice\n  condition: 1 of no*");
rejected!(empty_list, "  s:\n    User: []\n  condition: s");
rejected!(numeric_text, "  s:\n    User|contains: 12\n  condition: s");
rejected!(
    exists_bool_only,
    "  s:\n    User|exists: yes\n  condition: s"
);
rejected!(
    no_wildcards_with_contains,
    "  s:\n    User|contains: 'a*'\n  condition: s"
);
rejected!(
    ambiguous_modifier_combination,
    "  s:\n    User|startswith|endswith: a\n  condition: s"
);
rejected!(
    unknown_count_condition,
    "  s:\n    User: alice\n  condition: 2 of them"
);
rejected!(
    legacy_timeframe,
    "  s:\n    User: alice\n  condition: s\n  timeframe: 5m"
);
rejected!(
    constructor_tag,
    "  s:\n    User: !external alice\n  condition: s"
);
rejected!(yaml_alias, "  s:\n    User: *item\n  condition: s");
rejected!(yaml_anchor, "  s:\n    User: &item alice\n  condition: s");
rejected!(yaml_merge_key, "  s:\n    <<: alice\n  condition: s");
rejected!(
    yaml_duplicate_key,
    "  s:\n    User: alice\n    User: dan\n  condition: s"
);
rejected!(
    yaml_new_document,
    "  s:\n    User: alice\n  condition: s\n---"
);

#[test]
fn unknown_logsource() {
    assert!(
        sigma::compile("title: test\nlogsource:\n  product: linux\ndetection:\n  condition: s")
            .is_err()
    );
}
#[test]
fn oversized_document() {
    assert!(yaml::parse(&"x".repeat(512 * 1024 + 1)).is_err());
}
#[test]
fn mapped_fields() {
    let rule = compile("  s:\n    EventID: 4625\n    Computer: aa\n  condition: s").unwrap();
    assert_eq!(
        rule.depends_on.into_iter().collect::<Vec<_>>(),
        ["fields.event_id_native", "fields.host"]
    );
}
