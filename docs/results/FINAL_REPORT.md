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

## Evidence

The frozen public experiments cover 555 Windows events from Splunk and
20,000 OpenSSH events from Loghub on separate tuning and held-out inputs.
Independent oracles compared alert keys, witness IDs and hot bytes. The
OpenSSH held-out sample retained all 1,851 baseline alerts at 666,741 hot
bytes, compared with 3,649,624 bytes in keep-all. Three OpenSSH and six
Splunk held-out loss witnesses reproduced. The external pySigma check
reported 13 supported and seven unsupported pinned public rules. The
results apply to these inputs and rules. See [the evidence ledger](CLAIMS.md)
and [the requirements traceability matrix](../spec/REQUIREMENTS_TRACEABILITY.md).

The x86-64 benchmark includes 1,620 prepared-input kernel durations, a
two-size synthetic replay profile and 20 timed release-mode measurements on
the frozen OpenSSH inputs. The scalar and mixed CPU paths produced identical
alert streams throughout the public release profile. ARMv7 release binaries
passed 51 tests in Cortex-A9 emulation. Same-board ARM and FPGA performance
remain unmeasured. See [the benchmark results](benchmark.md) and
[the ARMv7 job](https://github.com/Ian684/LogRation/actions/runs/46874148768/job/143435805009).

In Linux Verilator, Rust and Python matched 100,104 prepared RTL vectors
across four profiles, and three deliberate mutants produced actual mask
or event ID differences. ABC BMC and Z3 cover passed at depth 64 for both
the engine and stream packer. Seven covers reached their targets in the
expanded harnesses. The bounds apply to the modeled configurations. See
[the full vector and mutation run](https://github.com/Ian684/LogRation/actions/runs/46871830304)
and [the expanded formal job](https://github.com/Ian684/LogRation/actions/runs/46874148768/job/143435804700).

The complete Vivado batch flow still fails while loading
`librdi_tcltasks.dll`. No full overlay, timing report or physical device
result exists. Rust and Python prepared 1,096 matching input and expected
output records for a future authorized PYNQ-Z2 smoke run. This receipt
covers host preparation. See `20261202T111550.465589Z-c253674b0953` and
`20261202T114721.821570Z-e4770df4538c`.

Sixteen real Edge scenarios passed, including local import, selected
rules, UTC timeline, CPU measurement, cancellation and witness reproduction.
The witness inspector verified the exact maximum 64-bit unsigned value.
The latest isolated Windows checkout rebuilt Studio, replayed the demo,
passed the software suite and verified the evidence inventory. OSV, npm
and Gitleaks checked the documented versions and history without reporting
findings. See `20261202T114831.181379Z-ce7e951084e8` and
`20261202T115055.802121Z-8a31f3f5ca76`.

## Local engineering preview

`build/deliverables/LogRation-0.1.0-windows-preview-08d02585.zip` contains
the compiled Windows CLI, source and built Studio assets from `08d02585`.
The ZIP CRC and 165 member hashes passed. The extracted CLI verified the
demo inputs and assets, replayed 21 baseline alerts, wrote a benchmark
profile and exported JSON and CSV. The bundle SHA-256 is
`c756367a906be1def6a9caa125986005c21821463d0222209c2855c1e8212bf4`.
See `20261202T115113.318773Z-d6e72f751d55` for the package receipt.

## Release labels

| Label | State |
|---|---|
| SOFTWARE_READY | BLOCKED: original-code licensing and final release checks pending |
| RTL_VERIFIED | IN_PROGRESS: expanded AXI run and coverage artifact verification pending |
| IMPLEMENTED | BLOCKED: complete overlay and timing receipt unavailable |
| BOARD_CORRECT | BLOCKED: verified overlay and authorized board session unavailable |
| ACCELERATION_DEMONSTRATED | NOT_RUN |
| RELEASE_CANDIDATE | BLOCKED: acceptance gates and original-code licensing unresolved |
