# Dataset evidence

The Windows and LANL mapping adapters were independently checked against
40 authored records with timestamp ties, duplicates, Unicode, typed values
and seven rejected inputs in a separate negative fixture. A repeat
normalization produced byte-identical canonical output. Evidence
`20261202T075346.715837Z-3ed4e87ee2f2`.

The official LANL documentation provides three authentication rows,
which are separately identified and hashed in the project. Replaying
those rows and the synthetic fixture produced a keep-all run and eight
candidate policy results for each fixture separately. Evidence
`20261202T082449.853106Z-a5445dfc2edc`. This is a format and semantics
preview. It has no representative held-out performance result or
attack-recall label.

The LANL authentication archive is published as 7.2G and requires the
source's usage form. No form was submitted. The package also identifies
a Splunk Attack Data account-lockout capture. Approved network access
retrieved its 34,521 bytes and verified SHA-256
`35b70e753d2c0eb3a0dc4bea2abfbc5bfdc78b7249f86ed4898a9cec965c6a28`.
The upstream source and Apache-2.0 license links are in its manifest.

The XML contains eight events. Conversion selects all six Security
events and explicitly excludes two PowerShell-channel events. Every
selected record retains the original capture hash and zero-based event
position in `LogRationXmlOrigin`. Raw XML and derived JSONL remain in the
ignored local cache. Normalizer raw bytes describe the derived 4,688-byte
JSONL. The original XML byte boundary is recorded separately.

The independent Python parser matched every normalized record. Repeated
normalization was byte-identical. An exploratory native event-count rule
for EventID 4739, grouped by host with K=2 and a one-day window, produced
four baseline alerts. Eight candidate policies exercised projection,
drop and protection. Removing the host or dropping policy-change events
lost all four keys. A drop-logons policy retained all four keys with no
byte reduction. The independent oracle matched alert keys, witness IDs
and hot bytes for all nine policies. It enumerated all eight optimizer
candidates and matched the exact Pareto front. Removing SubjectUserName
kept all four keys with zero new alerts and reduced hot bytes from 6,220
to 6,037. Four distinct lost keys yielded witnesses that passed independent
single-event removal checks and CLI reproduction.
Evidence `20261202T110525.173080Z-76d84124dcb7`.

This whole-capture experiment has no held-out split. The source is a tiny
attack scenario and provides no representative background or attack
recall estimate. G06 still requires representative frozen experiments.

```powershell
python scripts/fetch_datasets.py datasets/manifests/splunk-auth-candidate.json --max-bytes 65536
python scripts/verify_public_capture.py
```
