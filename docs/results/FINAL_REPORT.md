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

The Windows network sandbox denied socket connections to the local
HTTP server. The in-app browser timed out. The same Rust router was
verified in-process against the same CLI subprocess and a persisted
run. Browser visual QA, screenshots and browser E2E remain pending.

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
