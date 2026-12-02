mod mappings;

use logration_ir::{Event, Provenance, SCHEMA_VERSION, canonical};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, HashSet};
use std::fmt;
use std::fs::File;
use std::io::{self, BufRead, BufReader};
use std::path::{Component, Path, PathBuf};

const MAX_MANIFEST_BYTES: u64 = 1 << 20;
const MAX_MEMORY_BYTES: u64 = 128 << 20;

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Manifest {
    pub schema_version: u32,
    pub dataset_id: String,
    pub files: Vec<Input>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Input {
    pub path: PathBuf,
    pub mapping: Mapping,
    pub sha256: String,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Mapping {
    WindowsJsonV1,
    LanlAuthV1,
}

impl Mapping {
    pub fn name(self) -> &'static str {
        match self {
            Self::WindowsJsonV1 => "windows_json_v1",
            Self::LanlAuthV1 => "lanl_auth_v1",
        }
    }
}

#[derive(Debug)]
pub enum IngestError {
    Io(io::Error),
    Json(serde_json::Error),
    Invalid(&'static str),
    HashMismatch(usize),
}

impl fmt::Display for IngestError {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Io(error) => error.fmt(out),
            Self::Json(error) => error.fmt(out),
            Self::Invalid(error) => out.write_str(error),
            Self::HashMismatch(file) => {
                write!(out, "input digest mismatch at manifest file index {file}")
            }
        }
    }
}

impl std::error::Error for IngestError {}
impl From<io::Error> for IngestError {
    fn from(error: io::Error) -> Self {
        Self::Io(error)
    }
}
impl From<serde_json::Error> for IngestError {
    fn from(error: serde_json::Error) -> Self {
        Self::Json(error)
    }
}

#[derive(Clone, Copy)]
pub struct Limits {
    pub max_record_bytes: usize,
    pub max_events: usize,
}

impl Default for Limits {
    fn default() -> Self {
        Self {
            max_record_bytes: 1 << 20,
            max_events: 250_000,
        }
    }
}

#[derive(Debug, Serialize)]
pub struct Quarantine {
    pub file_index: usize,
    pub line: u64,
    pub event_id: u64,
    pub sha256: String,
    pub reason: &'static str,
}

#[derive(Debug, Default, Serialize)]
pub struct Report {
    pub read: u64,
    pub accepted: usize,
    pub rejected: usize,
    pub duplicate_contents: u64,
    pub missing_required: usize,
    pub source_counts: BTreeMap<String, u64>,
    pub event_type_counts: BTreeMap<String, u64>,
    pub earliest_ts_ms: Option<i64>,
    pub latest_ts_ms: Option<i64>,
    pub raw_bytes: u64,
    pub canonical_bytes: u64,
}

pub struct Normalized {
    pub manifest_sha256: String,
    pub events: Vec<Event>,
    pub quarantine: Vec<Quarantine>,
    pub report: Report,
}

struct RawRecord {
    bytes: Vec<u8>,
    len: u64,
    digest: String,
}

fn read_record(
    reader: &mut impl BufRead,
    file_hash: &mut Sha256,
    limit: usize,
) -> io::Result<Option<RawRecord>> {
    let mut bytes = Vec::new();
    let mut hash = Sha256::new();
    let mut len = 0u64;
    loop {
        let available = reader.fill_buf()?;
        if available.is_empty() {
            break;
        }
        let end = available.iter().position(|&byte| byte == b'\n');
        let width = end.map_or(available.len(), |position| position + 1);
        let chunk = &available[..width];
        file_hash.update(chunk);
        hash.update(chunk);
        len = len
            .checked_add(width as u64)
            .ok_or(io::ErrorKind::InvalidData)?;
        if len <= limit as u64 {
            bytes.extend_from_slice(chunk);
        }
        reader.consume(width);
        if end.is_some() {
            break;
        }
    }
    Ok((len != 0).then(|| RawRecord {
        bytes,
        len,
        digest: format!("{:x}", hash.finalize()),
    }))
}

fn is_digest(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

fn source_path(root: &Path, relative: &Path) -> Result<PathBuf, IngestError> {
    let mut path = root.to_owned();
    for component in relative.components() {
        path.push(component);
        let metadata = path.symlink_metadata()?;
        #[cfg(windows)]
        let indirect = {
            use std::os::windows::fs::MetadataExt;
            metadata.file_attributes() & 0x400 != 0
        };
        #[cfg(not(windows))]
        let indirect = metadata.file_type().is_symlink();
        if indirect {
            return Err(IngestError::Invalid(
                "links are not allowed in source paths",
            ));
        }
    }
    if !path.is_file() {
        return Err(IngestError::Invalid("source path is not a regular file"));
    }
    Ok(path)
}

pub fn normalize(manifest_path: &Path, limits: Limits) -> Result<Normalized, IngestError> {
    if limits.max_record_bytes == 0
        || limits.max_record_bytes > 16 * (1 << 20)
        || limits.max_events == 0
    {
        return Err(IngestError::Invalid("invalid record/event limit"));
    }
    use std::io::Read;
    let mut manifest_raw = Vec::new();
    File::open(manifest_path)?
        .take(MAX_MANIFEST_BYTES + 1)
        .read_to_end(&mut manifest_raw)?;
    if manifest_raw.len() as u64 > MAX_MANIFEST_BYTES {
        return Err(IngestError::Invalid("manifest exceeds 1 MiB"));
    }
    let manifest: Manifest = serde_json::from_slice(&manifest_raw)?;
    logration_ir::validate_version(manifest.schema_version)
        .map_err(|_| IngestError::Invalid("unsupported manifest schema"))?;
    if manifest.dataset_id.is_empty()
        || manifest.dataset_id.len() > 128
        || manifest.files.is_empty()
    {
        return Err(IngestError::Invalid("invalid dataset ID or empty manifest"));
    }
    let manifest_path = std::path::absolute(manifest_path)?;
    let root = manifest_path
        .parent()
        .ok_or(IngestError::Invalid("manifest has no directory"))?;
    let mut normalized = Normalized {
        manifest_sha256: format!("{:x}", Sha256::digest(&manifest_raw)),
        events: Vec::new(),
        quarantine: Vec::new(),
        report: Report::default(),
    };
    let mut seen_files = HashSet::new();
    let mut seen_records = HashSet::new();
    for (file_index, input) in manifest.files.iter().enumerate() {
        if !is_digest(&input.sha256)
            || input.path.as_os_str().is_empty()
            || input
                .path
                .components()
                .any(|part| !matches!(part, Component::Normal(_)))
        {
            return Err(IngestError::Invalid(
                "invalid source path or expected SHA256",
            ));
        }
        let path = source_path(root, &input.path)?;
        #[cfg(windows)]
        let source_key = path.as_os_str().to_string_lossy().to_lowercase();
        #[cfg(not(windows))]
        let source_key = path.clone();
        if !seen_files.insert(source_key) {
            return Err(IngestError::Invalid("duplicate source path"));
        }
        let mut file_hash = Sha256::new();
        let mut reader = BufReader::new(File::open(path)?);
        let mut record_index = 0u64;
        while let Some(record) = read_record(&mut reader, &mut file_hash, limits.max_record_bytes)?
        {
            let report = &mut normalized.report;
            report.read = report
                .read
                .checked_add(1)
                .ok_or(IngestError::Invalid("event ID overflow"))?;
            report.raw_bytes = report
                .raw_bytes
                .checked_add(record.len)
                .ok_or(IngestError::Invalid("raw byte sum overflow"))?;
            if report.read > limits.max_events as u64 || report.raw_bytes > MAX_MEMORY_BYTES {
                return Err(IngestError::Invalid(
                    "bounded sort limit exceeded; create an explicit smaller manifest slice",
                ));
            }
            let map = if record.len > limits.max_record_bytes as u64 {
                Err("record exceeds byte limit")
            } else {
                let body = record.bytes.strip_suffix(b"\n").unwrap_or(&record.bytes);
                let body = body.strip_suffix(b"\r").unwrap_or(body);
                if !seen_records.insert(Sha256::digest(body)) {
                    report.duplicate_contents += 1;
                }
                mappings::parse(input.mapping, body)
            };
            match map {
                Ok((ts_ms, source, event_type, fields)) => {
                    let event = Event {
                        schema_version: SCHEMA_VERSION,
                        event_id: report.read,
                        ts_ms,
                        source: source.into(),
                        event_type,
                        fields,
                        provenance: Provenance {
                            dataset_id: manifest.dataset_id.clone(),
                            source_file_sha256: input.sha256.clone(),
                            record_index,
                            raw_len_bytes: record.len,
                            mapping_version: input.mapping.name().into(),
                        },
                    };
                    let serialized = canonical(&event)?.len() as u64 + 1;
                    report.canonical_bytes = report
                        .canonical_bytes
                        .checked_add(serialized)
                        .ok_or(IngestError::Invalid("canonical byte sum overflow"))?;
                    if report.canonical_bytes > MAX_MEMORY_BYTES {
                        return Err(IngestError::Invalid(
                            "canonical sort memory budget exceeded",
                        ));
                    }
                    *report
                        .source_counts
                        .entry(event.source.clone())
                        .or_default() += 1;
                    *report
                        .event_type_counts
                        .entry(event.event_type.clone())
                        .or_default() += 1;
                    normalized.events.push(event);
                }
                Err(reason) => {
                    if reason.starts_with("missing ") {
                        report.missing_required += 1;
                    }
                    normalized.quarantine.push(Quarantine {
                        file_index,
                        line: record_index + 1,
                        event_id: report.read,
                        sha256: record.digest,
                        reason,
                    });
                }
            }
            record_index = record_index
                .checked_add(1)
                .ok_or(IngestError::Invalid("record index overflow"))?;
        }
        if format!("{:x}", file_hash.finalize()) != input.sha256 {
            return Err(IngestError::HashMismatch(file_index));
        }
    }
    normalized.events.sort_unstable_by_key(Event::order);
    normalized.report.accepted = normalized.events.len();
    normalized.report.rejected = normalized.quarantine.len();
    normalized.report.earliest_ts_ms = normalized.events.first().map(|event| event.ts_ms);
    normalized.report.latest_ts_ms = normalized.events.last().map(|event| event.ts_ms);
    Ok(normalized)
}
