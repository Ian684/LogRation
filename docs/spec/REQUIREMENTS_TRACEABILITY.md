# Requirement traceability

The acceptance definitions remain in EXECUTION_PLAN.md. Each row covers
the phase gate with its evidence boundary. TASKS.md carries subsection status.

| Gate | Requirements | Evidence / verification | Status |
|---|---|---|---|
| G00 | Environment doctor, workspace, failure/timeout evidence | `20261202T074156.210972Z-01f11e627f2e`, `20261202T074158.193167Z-393e3c3cdb3c` | PASS |
| G01 | Primary-source comparison, specs, preregistration | `20261202T075142.612992Z-2ee028010941`, RELATED_WORK.md | PASS |
| G02 | Rust IR, deterministic normalization, two real sources | 41 parser/IR tests, 40 synthetic records, 3 LANL documentation rows and 6 real Windows capture records. Independent per-record normalization and repeat bytes match. `20261202T093737.756787Z-5f590c935d74` | PASS |
| G03 | Sigma subset, reference semantics and public comparisons | 50 profile cases, 100 seeded differential cases, and 20 pinned public rules parsed with pySigma 2.2.0. 13 supported rule identities and fields agree; 7 explicitly unsupported. `20261202T094144.202780Z-039aadef0430` | PASS |
| G04 | Replay, impact, cost, scalar/shared/oracle comparison | 200 seeds plus hand-calculated fixture, matching keys and witnesses. Per-rule, source, severity, coverage and byte exports. `20261202T083807.869337Z-9854498cd6fa` | PASS |
| G05 | Exact Pareto, verified witnesses and public-data experiment | 50 exact instances, 20 synthetic witnesses, 4 larger comparisons, and independent enumeration of all 8 candidates with 4 distinct witnesses on the tiny public capture. `20261202T110550.821185Z-f3abccf197a1`, `20261202T110525.173080Z-76d84124dcb7` | PASS |
| G06 | Two independent public sources, frozen experiments | 555 frozen Splunk events and 20,000 Loghub OpenSSH records, separately verified tuning and held-out results with reproduced witnesses. 20261202T111344.419601Z-9898ad1817c9 and 20261202T112422.967816Z-8943ef666b26 | PASS |
| G07 | CPU variants, profiling and fair benchmark | 1,620 x86-64 kernel timings across 3 sizes and 6 policy counts, synthetic CLI pipeline at two sizes, and 20 timed release samples on frozen OpenSSH. Same-board ARM belongs to G13. `20261202T084548.030766Z-18cbd1d453e2`, `20261202T090451.027770Z-72a99c403bc4`, `20261202T113944.231948Z-2904f27be30e` | PASS |
| G08 | ABI, vectors and partitions | `20261202T080714.291706Z-a5a0c77e917a`; 1,607 records, 32 seeds, 8 negative cases | PASS |
| G09 | Complete HDL simulation across four profiles | Hosted Verilator passed four profiles and the P32 AXI top testbench. [GitHub Actions job](https://github.com/Ian684/LogRation/actions/runs/46868453100/job/143415970711) | PASS |
| G10 | 100k RTL events, mutation and bounded proof/cover | Hosted Rust, Python and Verilator matched 100,104 outputs. Four seeded AXI batch sizes and all three mutations passed. Both 64-cycle BMC harnesses and seven covers passed. Raw coverage and ten waveforms verified locally. `20261202T115738.265716Z-565243d7675f` | PASS |
| G11 | Full overlay, measured timing and capacity | P32/G64/K8 routed at 100 MHz and emitted matching bitstream and HWH. Setup +0.108 ns, hold +0.021 ns, zero failing endpoints or DRC critical warnings. `20261202T122048.878688Z-e7537be72046` | PASS |
| G12 | Authorized physical smoke run | The physical P32 Z2 console run returned 1,096 exact records and verified the hardware identity and counters. SSH automation, live clock and consecutive-job coverage remain open. `20261202T124856.901010Z-efe7a467c451` | IN_PROGRESS |
| G13a | Same-board ≥1M event stress, exact results | Depends on G12 | BLOCKED |
| G13b | Same-board ARM/FPGA kernel and E2E comparisons | Depends on G12/G13a; no hardware timings | NOT_RUN |
| G14 | Actual CLI/API/Studio and browser end-to-end | Actual localhost HTTP and 16 Edge scenarios passed with API/run-ID comparisons, real alert timeline, measured CPU throughput, cancellation, witness reproduction and screenshot. FPGA display remains blocked pending G12. `20261202T113548.548765Z-2e9994a68a3f`, `20261202T114110.383160Z-2711e1674055` | PASS |
| G15 | CI, security, licensing and clean reproduction | Windows detached source build and hosted Linux/Windows/ARMv7/RTL/formal passed at recorded revisions. OSV, npm and Gitleaks scans returned zero findings. The owner selected MIT for original code. `20261202T115055.802121Z-8a31f3f5ca76`, `20261202T115413.790521Z-6df72e91c947`; LICENSE | PASS |
| G16 | Claim ledger, reproducibility and release audit | Scope and evidence reconciled in FINAL_REPORT.md and CLAIMS.md. Remaining gates prevent release candidate acceptance. | BLOCKED |
