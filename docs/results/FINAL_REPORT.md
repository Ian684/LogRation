# LogRation local preview report

The implementation estimates the effects of offline telemetry retention
by keeping event identity, evaluation semantics and raw provenance
stable across candidate policies. Keep-all replay is the reference.
The alert key contains the rule, typed group and triggering event.
Witness changes are separate from lost, retained and newly emitted keys.

The Rust workspace covers data normalization, safe restricted Sigma
compilation, sliding event_count and ordered correlation, shared CPU
replay, projection-aware impact, bounded Pareto search and witness
reproduction. Python reference programs independently enumerate event
windows and small optimization problems. React Studio uses local API
results. The HTTP catalog exposes the checked-in demo and datasets
imported locally with bounded Windows JSONL or LANL CSV input. Completed
runs can be exported as JSON, CSV or Markdown.

Bare-log acquisition, board access and simulator results remain distinct
from software correctness. The data report describes the LANL
documentation sample separately from authored fixtures. The CPU
benchmark contains prepared-input and full CLI timings from the
development host on synthetic workloads.
Timing of a full overlay, hardware counters, physical power and FPGA
acceleration remain unmeasured.

## Verified boundaries

See [CLAIMS.md](CLAIMS.md) and
[the traceability matrix](../spec/REQUIREMENTS_TRACEABILITY.md) for run IDs.
The hardware design uses fixed-format stream records and per-policy
timestamp rings. Vivado syntax analysis ran locally. The bundled
C compiler failed during simulation elaboration. Vivado's batch
initialization failed on a separate Tcl library dependency. Formal
executables were unavailable. Vivado analyzed the pack and two-lane engine
formal harnesses and three temporary RTL mutations. The behavioral test
could not elaborate the baseline, so none of the mutations has a detection
receipt. The local board profile is unconfigured.

Approved localhost access allowed the actual HTTP suite to pass.
Ten real Edge scenarios then verified local import, malformed input,
actual replay IDs and matching UI/API counts, witness download and CLI
reproduction, CSV export, infeasible optimization, invalid budgets,
hardware blocking and zero-baseline display. A screenshot is retained
in docs/demo/studio-impact.png. Remaining screen and scenario scope
requires further review. Evidence 20261202T094640.495837Z-9adc38b4872d.

The pinned Splunk capture supplied eight XML events, with six Security
events selected and two unsupported PowerShell-channel events counted.
Independent per-record normalization and repeated bytes matched.
Exploratory replay produced four baseline keys and two reproduced
witnesses. The source is too small for representative held-out claims.
The external pySigma 2.2.0 check covered 20 pinned public rules, with
13 supported IDs and field sets matching. Seven were explicitly unsupported.

The Windows preview archive from source `1d141cc5` contains the compiled
CLI, source and built Studio assets. Archive CRC and 147 file hashes
were checked. The extracted CLI ran the synthetic demo and emitted
21 baseline alerts across the two rules. Evidence
`20261202T092145.091463Z-005a8ae92fe4`. The extracted CLI also verified
the local demo inputs and Studio assets, wrote a replay profile and
exported JSON and CSV. Raw receipts are retained in the local repository.

## Release labels

| Label | State |
|---|---|
| SOFTWARE_READY | BLOCKED: representative data, browser acceptance and release checks pending |
| RTL_VERIFIED | BLOCKED: end-to-end RTL simulation and bounded formal checks pending |
| IMPLEMENTED | BLOCKED: complete overlay and timing receipt unavailable |
| BOARD_CORRECT | BLOCKED: verified overlay and authorized board session unavailable |
| ACCELERATION_DEMONSTRATED | NOT_RUN |
| RELEASE_CANDIDATE | BLOCKED: acceptance gates and original-code licensing unresolved |
