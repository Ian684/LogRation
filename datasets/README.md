# Dataset adapters

`windows_json_v1` reads one UTF-8 JSON object per line, using the Windows
event export fields `TimeCreated`, `Computer`, `Channel`, `EventID` and
optionally `EventData`. Microsoft documents the corresponding
[security event fields](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-4625)
and [Sysmon IDs](https://learn.microsoft.com/en-us/sysinternals/downloads/sysmon).
Timestamps must carry a known UTC offset. Submillisecond precision is
truncated. The mapping treats a `TargetUserName` (Security) or `User`
(Sysmon) entry as the normalized user. Vendor-specific wrappers, EVTX
and XML interpretation require a separate conversion step.

`lanl_auth_v1` reads the headerless, nine-column [LANL cyber1
authentication format](https://csr.lanl.gov/data/cyber1/) with one row per
physical line. Quoted same-line CSV fields are supported. Relative seconds
are represented as milliseconds from Unix epoch as a synthetic time
origin. No UTC collection date is inferred. A question mark maps to a
missing field, not an empty or null group value.

The manifest fixes file order and SHA256 of exact input bytes. The tool
assigns the next sequential ID to every physical row before validation.
Quarantine includes file index, line, ID, raw SHA256 and rejection
reason. Strict mode returns exit 2 and avoids writing a normalized file
if any row was rejected. Partial mode reports `complete: false`.
Limits bound the sort by rows and both raw and canonical bytes. Larger
data needs explicit slices or an external-sort implementation.

`fixtures/synthetic` is authored data for cross-language regression.
`fixtures/lanl-doc` contains the three authentication rows published by
LANL in its format documentation. That preview gives no evidence about
dataset-scale replay or representative workload performance.
