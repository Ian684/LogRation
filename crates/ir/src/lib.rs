use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use std::fmt;

pub const SCHEMA_VERSION: u32 = 1;

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(untagged)]
pub enum Value {
    Null,
    Bool(bool),
    I64(i64),
    U64(u64),
    Float(Finite),
    String(String),
    List(Vec<Value>),
}

impl<'de> Deserialize<'de> for Value {
    fn deserialize<D: serde::Deserializer<'de>>(decoder: D) -> Result<Self, D::Error> {
        Self::from_json(serde_json::Value::deserialize(decoder)?).map_err(serde::de::Error::custom)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(try_from = "f64", into = "f64")]
pub struct Finite(f64);

impl TryFrom<f64> for Finite {
    type Error = &'static str;
    fn try_from(value: f64) -> Result<Self, Self::Error> {
        if !value.is_finite() {
            return Err("expected a finite floating-point number");
        }
        Ok(Self(if value == 0.0 { 0.0 } else { value }))
    }
}

impl From<Finite> for f64 {
    fn from(value: Finite) -> Self {
        value.0
    }
}

impl Value {
    pub fn from_json(value: serde_json::Value) -> Result<Self, IrError> {
        match value {
            serde_json::Value::Null => Ok(Self::Null),
            serde_json::Value::Bool(value) => Ok(Self::Bool(value)),
            serde_json::Value::String(value) => Ok(Self::String(value)),
            serde_json::Value::Array(items) => items
                .into_iter()
                .map(Self::from_json)
                .collect::<Result<_, _>>()
                .map(Self::List),
            serde_json::Value::Number(number) => {
                if let Some(value) = number.as_i64() {
                    Ok(Self::I64(value))
                } else if let Some(value) = number.as_u64() {
                    Ok(Self::U64(value))
                } else {
                    if !number.to_string().contains(['.', 'e', 'E']) {
                        return Err(IrError::Invalid("integer outside 64-bit range"));
                    }
                    number
                        .as_f64()
                        .and_then(|value| Finite::try_from(value).ok())
                        .map(Self::Float)
                        .ok_or(IrError::Invalid("nonfinite number"))
                }
            }
            serde_json::Value::Object(_) => Err(IrError::Invalid("object in typed field value")),
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Provenance {
    pub dataset_id: String,
    pub source_file_sha256: String,
    pub record_index: u64,
    pub raw_len_bytes: u64,
    pub mapping_version: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Event {
    pub schema_version: u32,
    pub event_id: u64,
    pub ts_ms: i64,
    pub source: String,
    pub event_type: String,
    pub fields: BTreeMap<String, Value>,
    pub provenance: Provenance,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Predicate {
    Always(bool),
    Eq(String, Value),
    In(String, Vec<Value>),
    Contains(String, String),
    Startswith(String, String),
    Endswith(String, String),
    Glob(String, String),
    Exists(String, bool),
    And(Vec<Predicate>),
    Or(Vec<Predicate>),
    Not(Box<Predicate>),
    AsciiFold(Box<Predicate>),
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum Correlation {
    EventCount {
        window_ms: u64,
        threshold: usize,
        comparator: Comparator,
    },
    TemporalOrdered {
        window_ms: u64,
        rule_ids: Vec<String>,
    },
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Comparator {
    Gte,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Rule {
    pub schema_version: u32,
    pub rule_id: String,
    pub version: u32,
    #[serde(default)]
    pub severity: Option<String>,
    #[serde(default)]
    pub source_scope: Option<String>,
    pub predicate: Predicate,
    #[serde(default)]
    pub correlation: Option<Correlation>,
    #[serde(default)]
    pub group_by: Vec<String>,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Action {
    Keep,
    Drop,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Filter {
    pub action: Action,
    pub when: Predicate,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Projection {
    #[serde(default)]
    pub remove_fields: BTreeSet<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum Protection {
    Event { when: Predicate },
    Field { field: String },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CostModel {
    pub currency: String,
    pub period: String,
    pub unit: ByteUnit,
    pub per_unit: Finite,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum ByteUnit {
    GB,
    GiB,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Policy {
    pub schema_version: u32,
    pub policy_id: String,
    #[serde(default)]
    pub filters: Vec<Filter>,
    #[serde(default)]
    pub projection: Projection,
    #[serde(default)]
    pub cost_model: Option<CostModel>,
    #[serde(default)]
    pub protected_constraints: Vec<Protection>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AlertKey {
    pub rule_id: String,
    pub group_key: Vec<Value>,
    pub trigger_event_id: u64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Alert {
    pub schema_version: u32,
    pub key: AlertKey,
    pub witness_ids: Vec<u64>,
    pub rule_version: u32,
    pub backend: String,
    pub run_id: String,
}

#[derive(Debug, PartialEq)]
pub enum IrError {
    Schema(u32),
    Invalid(&'static str),
}

impl fmt::Display for IrError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Schema(version) => write!(output, "unsupported schema version {version}"),
            Self::Invalid(reason) => output.write_str(reason),
        }
    }
}

impl std::error::Error for IrError {}

pub fn validate_version(version: u32) -> Result<(), IrError> {
    if version == SCHEMA_VERSION {
        Ok(())
    } else {
        Err(IrError::Schema(version))
    }
}

impl Event {
    pub fn validate(&self) -> Result<(), IrError> {
        validate_version(self.schema_version)?;
        let provenance = &self.provenance;
        if self.event_id == 0
            || self.source.is_empty()
            || self.event_type.is_empty()
            || provenance.dataset_id.is_empty()
            || provenance.mapping_version.is_empty()
            || provenance.raw_len_bytes == 0
            || provenance.source_file_sha256.len() != 64
            || !provenance
                .source_file_sha256
                .bytes()
                .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
        {
            return Err(IrError::Invalid("invalid event identity or provenance"));
        }
        Ok(())
    }

    pub fn order(&self) -> (i64, u64) {
        (self.ts_ms, self.event_id)
    }
}

pub fn canonical<T: Serialize>(value: &T) -> Result<Vec<u8>, serde_json::Error> {
    serde_json::to_vec(value)
}
