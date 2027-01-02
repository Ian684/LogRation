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
OpenSSH tuning strategy retained all 1,851 held-out baseline alerts at 666,741 hot
bytes, compared with 3,649,624 bytes in keep-all. Three OpenSSH and six
Splunk held-out loss witnesses reproduced. The external pySigma check
reported 13 supported and seven unsupported pinned public rules. The
results apply to these inputs and rules. See [the evidence ledger](CLAIMS.md)
and [the requirements traceability matrix](../spec/REQUIREMENTS_TRACEABILITY.md).

The x86-64 benchmark includes 1,620 prepared-input kernel durations, a
two-size synthetic replay profile and 20 timed release-mode measurements on
the frozen OpenSSH inputs. The scalar and mixed CPU paths produced identical
alert streams throughout the public release profile. ARMv7 release binaries
passed 51 tests in Cortex-A9 emulation. Paired Cortex-A9 and FPGA measurements
on the Z2 cover the boundaries and workloads in [the benchmark results](benchmark.md). See also
[the ARMv7 job](https://github.com/Ian684/LogRation/actions/runs/46874148768/job/143435805009).

In Linux Verilator, Rust and Python matched 100,104 prepared RTL vectors
across four profiles, and three deliberate mutants produced actual mask
or event ID differences. The AXI simulation passed 1/7/64/1024-record
batches with seeded input gaps and backpressure. Verilator reported 66/70
covered points for each engine profile and 321/350 for the top testbench.
ABC BMC and Z3 cover passed at depth 64 for both
the engine and stream packer. Seven covers reached their targets in the
expanded harnesses. The bounds apply to the modeled configurations. See
[the full vector and mutation job](https://github.com/Ian684/LogRation/actions/runs/46875789541/job/143441476332)
and [the expanded formal job](https://github.com/Ian684/LogRation/actions/runs/46874148768/job/143435804700).
The locally retained logs, coverage files and waveforms are hashed in
`20261202T115738.265716Z-565243d7675f`.

The P32/G64/K8 overlay routed at 100 MHz. Setup WNS was +0.108 ns and
hold WHS was +0.021 ns, with zero failing timing endpoints. The matching
bitstream and HWH and their digests are in [the Vivado results](fpga.md).
The physical Z2 loaded that overlay from an authorized Jupyter console.
Windows compared all 1,096 returned records with the independent reference
buffers byte for byte. The hardware build ID, ABI and counters matched.
Follow-up runs confirmed a live 100.0 MHz clock and 20 consecutive golden
jobs with 1,160 matching outputs (`20261202T130633.535847Z-2d1e708f190d`).
Thirty stress jobs matched 1,020,000 physical events
(`20261202T130905.954839Z-61aa2899ee45`). The separate held-out workload
and merged 128-policy case matched all masks. A second 30-job stress run
recorded cold startup, per-job memory and exact output hashes
(`20261202T140831.268301Z-fd5493fd87b4`). Unattended SSH remains blocked.

Seventeen real Edge scenarios passed, including local import, selected
rules, UTC timeline, local CPU and archived physical FPGA measurements,
cancellation and witness reproduction.
The witness inspector verified the exact maximum 64-bit unsigned value.
The latest isolated Windows checkout rebuilt Studio, replayed the demo,
passed the software suite and verified the evidence inventory. OSV, npm
and Gitleaks checked the documented versions and history without reporting
findings. See `20261202T162624.020749Z-1bfa5748c974` and
`20261202T115055.802121Z-8a31f3f5ca76`.

## Local engineering preview

The 5827d751 Windows engineering preview is
`build/deliverables/LogRation-0.1.0-windows-preview-5827d751.zip`.
It includes the verified P32 bitstream and HWH, their manifest, the
Windows CLI, project source and built Studio assets. ZIP and member
checks verified 187 manifest-listed files. The extracted CLI returned 21
baseline alerts and verified JSON and CSV exports. The extracted Studio
also displayed the verified archived board measurements in Edge. Package
SHA-256 `44541499c9b0f51bdf15fc0236c77a486c5f02b683edd57db84bef4b6e4aeb3f`
is recorded in `20261202T163549.762571Z-be310621a936` and
`20261202T163606.776138Z-520d8cbfe779`.

`build/deliverables/LogRation-0.1.0-windows-preview-63c46cbc.zip` contains
the compiled Windows CLI, source and built Studio assets from `63c46cbc`.
The ZIP CRC and 165 member hashes passed. The extracted CLI verified the
demo inputs and assets, replayed 21 baseline alerts, wrote a benchmark
profile and exported JSON and CSV. The bundle SHA-256 is
`e314a56de99d522dda58a9f713909d6df65a639d3d36229b796d4a30cf796499`.
See `20261202T115429.124539Z-b760ca4bb72b` for the package receipt.
The packaged executable also served its included Studio assets in Edge,
replayed 40 fixture events and produced 21 baseline alerts with a CPU
timing profile (`20261202T120047.528648Z-6c23fdcbfa1d`).

## Release labels

| Label | State |
|---|---|
| SOFTWARE_READY | PASS: CPU gates verified and MIT original-code license recorded |
| RTL_VERIFIED | PASS: simulation, mutation and 64-cycle formal verification |
| IMPLEMENTED | PASS: routed P32/G64/K8 at 100 MHz with bitstream and HWH |
| BOARD_CORRECT | PASS: Z2 golden, stress, held-out and 128-policy masks match; ZU and Z2 both loaded P32 overlays and matched the independent one-event DMA golden |
| ACCELERATION_DEMONSTRATED | PARTIAL_SPEEDUP. Primary kernel ratios range from 1.34× to 17.63×. Prepared-wire ratios range from 0.26× to 0.71×. Full-pipeline ratios were 0.188× for OpenSSH and 0.501× for synthetic input. The 1.5× E2E target was not met. |
| RELEASE_CANDIDATE | PASS for the local 0.1.0 Windows release candidate with an experimental P32 overlay. The board tests ran through the authorized console. Unattended SSH is blocked and power was not measured. |

The final synthetic result covers 100,000 canonical events and eight
policies. All 30 measurements had the same full report hash and the
100,000 raw physical masks matched the reference. The workload used
the streamed-report CPU build after the original ARM CLI twice timed
out in warmup. These revisions and the separate OpenSSH experiment
are documented in [the benchmark report](benchmark.md).

The final Windows archive includes a manifest with its source commit and
per-file SHA-256 hashes. The companion `.zip.sha256` file verifies the
whole archive.

The final candidate is
`build/deliverables/LogRation-0.1.0-windows-preview-099a0d75.zip`
from commit `099a0d75`. All 193 manifest-listed files were checked and
the packaged CLI and Studio passed the extracted smoke tests. SHA-256 is
`78157ddd71487837dae12f600573499508d0a8d1c08cc66bd0d8bc2e280460b4`.
See `20261202T183701.610439Z-2638dd891085` and
`20261202T183728.598614Z-874f606cb6f2`.
