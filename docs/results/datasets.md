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
recall estimate. The separate frozen capture and background experiments
below provide the G06 evidence.

```powershell
python scripts/fetch_datasets.py datasets/manifests/splunk-auth-candidate.json --max-bytes 65536
python scripts/verify_public_capture.py
```

## Frozen authentication captures

The authentication manifest pins four complete XML captures to a Splunk
repository commit and records the SHA-256 of each object. The invalid-user
captures form the tuning group. The valid-user captures form the held-out
group. Both groups include Kerberos and NTLM. The experiment uses the same
registered host-grouped rule, two failed logons in 60 seconds, in every
capture.

| Capture | Group | Events | Keep-all alert keys |
|---|---|---:|---:|
| Invalid users, Kerberos | Tuning | 137 | 49 |
| Invalid users, NTLM | Tuning | 137 | 49 |
| Valid users, Kerberos | Held-out | 145 | 52 |
| Valid users, NTLM | Held-out | 136 | 49 |

The independent oracle matched alert keys, witness IDs and hot bytes for
all nine replay policies in each capture. Each optimizer run examined
eight combinations. Three lost keys from each held-out capture passed
single-event witness removal checks and CLI reproduction. The evidence
records CLI timings, policy metrics and optimizer results. The four
captures share one provider and contain no representative background.

Run `python scripts/verify_auth_splits.py` after fetching the pinned
entries in `datasets/manifests/splunk-auth-split.json`. See evidence
`20261202T111302.495340Z-10b23998df23` for the observed results.

## Independent OpenSSH background

The LOGPAI Loghub OpenSSH v8 archive is available for research or academic
use under the attribution requirements in the Zenodo record. The locked
manifest records the upstream MD5, locally verified SHA-256, byte size and
sampling rule. Raw logs and derived rows stay in the local cache and build
directories. See [Loghub](https://github.com/logpai/loghub) and the
[Loghub dataset and paper citation](https://doi.org/10.5281/zenodo.8196385).

The experiment took the first 10,000 December and January records as
separate tuning and held-out slices. The source has no year or timezone.
A synthetic calendar preserves the within-slice offsets. The rule matches
the third and subsequent failed authentications within 60 seconds on
the same host. Raw message bodies are omitted from the normalized data.

| Split | Events | Baseline alerts | Baseline hot bytes | Optimized hot bytes |
|---|---:|---:|---:|---:|
| December tuning | 10,000 | 2,709 | 3,616,878 | 946,453 |
| January held-out | 10,000 | 1,851 | 3,649,624 | 666,741 |

All 18 replay policy results matched independent alert keys, witness IDs
and bytes. Independent enumeration verified all eight combinations per
split and the resulting Pareto points. The tuning split selected removal
of non-authentication SSH messages and projection of the process ID. The
same frozen strategy retained every baseline alert in both splits. Three held-out loss
witnesses passed independent minimality checks and CLI reproduction.
The source provides background server activity without attack or benign
ground-truth labels. The Splunk capture and OpenSSH background are
measured separately.

```powershell
curl.exe --fail --show-error --silent --max-filesize 8388608 --output datasets/cache/loghub-ssh-v8.tar.gz https://zenodo.org/records/8196385/files/SSH.tar.gz
python scripts/verify_openssh_background.py
```

Evidence `20261202T115525.041332Z-bb3c9a2ca42b` includes all policy metrics,
the fixed tuning policy result and replay profiles.
