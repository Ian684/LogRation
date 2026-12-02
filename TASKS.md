# Task ledger

| Task | Dependencies | Status | Artifact | Evidence | Next action |
|---|---|---|---|---|---|
| P00.1 | — | PASS | Local worktree, ledger, config template and authorized origin/log-ration tracking | Git `409b521`; first remote push `47641d2` | `git worktree list` |
| P00.2 | P00.1 | PASS | Environment doctor and part probe | `20261202T074156.210972Z-01f11e627f2e` | `python scripts/doctor.py --json` |
| P00.3 | P00.2 | PASS | Command runner, evidence verifier and Windows batch refusal receipts | `20261202T091301.806434Z-ca69a16702c5`; `20261202T091301.563619Z-1018fce2a5c8` | `python scripts/run.py phase P00` |
| P01.1 | P00 | PASS | Eight primary-source comparisons and three SOC scenarios | `20261202T075142.612992Z-2ee028010941` | See RELATED_WORK.md |
| P01.2 | P00, P01.1 | PASS | Five spec documents and H1–H4 registration | `20261202T075142.612992Z-2ee028010941` | `python scripts/run.py phase P01` |
| P02.1 | P00/P01 | PASS | Rust workspace, lockfile and v1 schemas | `20261202T075142.983444Z-f6e1e76ed4b4` | `cargo test --workspace --locked --offline` |
| P02.2 | P00/P01, P02.1 | PASS | Windows JSONL, LANL CSV, strict/quarantine CLI | `20261202T075346.715837Z-3ed4e87ee2f2` | `python scripts/run.py phase P02` |
| P02.3 | P00/P01, P02.2 | PASS | 40 authored records, 3 LANL documentation records and 6 real Splunk Security records match independent normalization | 20261202T093737.756787Z-5f590c935d74 | Preserve tiny-capture and selection limits |
| P03.1 | P02 | PASS | 50 profile tests plus 20 pinned public rules checked with pySigma 2.2.0; 13 supported identities and field sets match, 7 explicit unsupported | 20261202T094144.202780Z-039aadef0430 | Reproduce with scripts/verify_public_sigma.py |
| P03.2 | P02, P03.1 | PASS | Native event_count and temporal_ordered with typed groups | 20261202T080153.365601Z-c48b5109605f | python scripts/run.py phase P03 |
| P03.3 | P02, P03.2 | PASS | Independent Python oracle, handwritten Appendix B, 100 seeds | 20261202T080153.365601Z-c48b5109605f | python scripts/run.py phase P03 |
| P04.1 | P02/P03 | PASS | Offline typed keep, drop, protection and field projection | 20261202T080200.363128Z-018e11f76ed7 | python scripts/run.py phase P04 |
| P04.2 | P02/P03, P04.1 | PASS | Rust scalar/shared and Python differential; 200 seeds plus golden | 20261202T080200.363128Z-018e11f76ed7 | python scripts/run.py phase P04 |
| P04.3 | P02/P03, P04.2 | PASS | Actual canonical/hot bytes, coverage, per-rule/source/severity and impact exports | 20261202T083807.869337Z-9854498cd6fa | python scripts/run.py verify --tier software |
| P05.1 | P04 | PASS | Witness output and independently verified 1-minimal/global checks | 20261202T080452.794721Z-4129f90a79b8 | python scripts/run.py phase P05 |
| P05.2 | P04, P05.1 | PASS | Bounded exact and heuristic optimization with hard constraints | 20261202T080452.794721Z-4129f90a79b8 | python scripts/run.py phase P05 |
| P05.3 | P04, P05.2 | PASS | 50 exact cases, 20 synthetic witnesses, 4 larger cases and independent public-capture Pareto and witness checks | 20261202T110550.821185Z-f3abccf197a1; 20261202T110525.173080Z-76d84124dcb7 | Extend representative workload coverage under P06 |
| P06.1 | P02/P03; P05 for P06.3 | PASS | Verified Splunk captures and independent LOGPAI OpenSSH archive with licenses and pinned digests | 20261202T111140.477164Z-0aaf6cf74ca6; 20261202T112057.845382Z-42308f573812 | Keep raw data in local cache |
| P06.2 | P02/P03; P05 for P06.3, P06.1 | PASS | Frozen scenario and calendar splits total 555 Splunk events and 20,000 OpenSSH records | 20261202T111344.419601Z-9898ad1817c9; 20261202T112422.967816Z-8943ef666b26 | Preserve sampling boundaries |
| P06.3 | P02/P03; P05 for P06.3, P06.2 | PASS | Both independent sources ran keep-all and eight policies per split, exact optimization and independent witness checks | 20261202T111344.419601Z-9898ad1817c9; 20261202T112422.967816Z-8943ef666b26 | Reproduce the frozen inputs without retuning |
| P07.1 | P04; P06 for real workloads | IN_PROGRESS | Three prepared CPU kernels plus CLI profiling; ARMv7 target missing | 20261202T080857.809230Z-f5b3bb4f525d; 20261202T091709.552058Z-543d865f0797; 20261202T091915.350478Z-b0a10b5890d1 | Validate ARM build and representative replay |
| P07.2 | P04; P06 for real workloads, P07.1 | IN_PROGRESS | 1,620 prepared-input measurements and full synthetic replay measurements at 10k and 100k events | 20261202T084548.030766Z-18cbd1d453e2; 20261202T090451.027770Z-72a99c403bc4 | Measure representative and ARM workloads |
| P08.1 | P03/P04/P07.1 | PASS | Validated event_count subset and partition merge equivalence | 20261202T080714.291706Z-a5a0c77e917a | python scripts/run.py phase P08 |
| P08.2 | P03/P04/P07.1, P08.1 | PASS | Generated ABI constants, 1607 binary cases and 8 malformed checks | 20261202T080714.291706Z-a5a0c77e917a | python scripts/run.py phase P08 |
| P08.3 | P03/P04/P07.1, P08.2 | PASS | Architecture and resource bounds, hazard and ABI ADR | 20261202T080714.291706Z-a5a0c77e917a | See docs/spec/HARDWARE.md |
| P09.1 | P08 | PASS | Lane and bank behavior passed generated and directed vectors across four profiles | GitHub Actions 46868453100 / 143415970711 | Continue P10 formal checks |
| P09.2 | P08, P09.1 | PASS | P32 AXI top testbench passed, including invalid combined control, backpressure, bad frame and reset isolation | GitHub Actions 46868453100 / 143415970711 | Continue P10 stress and coverage |
| P09.3 | P08, P09.2 | PASS | Four Verilator profiles and AXI top completed with no lint error | GitHub Actions 46868453100 / 143415970711 | Reproduce with python scripts/run_rtl.py --full |
| P10.1 | P09 | IN_PROGRESS | Verilator matched 100,020 per-event outputs including 100 random seeds; shared Rust/Python vectors and additional AXI and metamorphic cases prepared for hosted rerun | 20261202T111717.435727Z-7d45bfc3c339 | Confirm three-way and directed checks in hosted CI |
| P10.2 | P09, P10.1 | IN_PROGRESS | ABC and Z3 passed 64-cycle checks in both existing harnesses; review complete property and cover scope | GitHub Actions 46869939111 / 143421134879 | Add remaining formal coverage and verify |
| P10.3 | P09, P10.2 | BLOCKED | Verilator detected all three injected mutations; formal job still running | GitHub Actions 46868453100 / 143415970711 | Check formal result and coverage |
| P11.1 | P09/P10 | BLOCKED | Vivado reports librdi_tcltasks.dll load failure even with approved access; DLL is present | 20261202T111550.465589Z-c253674b0953 | python scripts/build_fpga.py --probe |
| P11.2 | P09/P10, P11.1 | BLOCKED | Profiles and report outputs defined; no timing, resources or bitstream | 20261202T082252.851263Z-0667d69fbe51 | Run original hardware design matrix |
| P11.3 | P09/P10, P11.2 | BLOCKED | Python launcher and build-ID/hash receipts; complete build unverified | 20261202T082252.851263Z-0667d69fbe51 | python scripts/run.py fpga-build --profile p32_g64_k8_100mhz |
| P12.1 | P11 | BLOCKED | Board doctor source; no approved LogRation host/profile | 20261202T092004.443572Z-dea8545e61fa | Supply an authorized local profile and dedicated board |
| P12.2 | P11, P12.1 | BLOCKED | DMA and ABI runtime drafts; six host protocol checks only | 20261202T082602.378953Z-34508178464f | Validate real driver, clock and DMA configuration |
| P12.3 | P11, P12.2 | BLOCKED | Board prerequisites require matched .bit/.hwh and authorization | 20261202T082454.422642Z-95342e6a65d3 | Run real board smoke jobs |
| P13.1 | P06/P07/P12 | BLOCKED | Board correctness and ≥1M-event stress pending | — | Complete P12 |
| P13.2 | P06/P07/P12, P13.1 | BLOCKED | Same-board ARM/FPGA measurement unavailable | — | Complete P12 and freeze P06 workload |
| P13.3 | P06/P07/P12, P13.2 | BLOCKED | Device timings, resources and hardware throughput unavailable | — | Complete P11/P12 |
| P14.1 | P04/P05 | IN_PROGRESS | Analysis CLI, doctor, benchmark, and JSON/CSV/Markdown report exports | 20261202T090753.560713Z-26249df06543; 20261202T092145.091463Z-005a8ae92fe4 | Verify public and hardware demos when enabled |
| P14.2 | P04/P05, P14.1 | IN_PROGRESS | Axum bounded import, stable catalog pagination, immutable run output, witness persistence and report formats | 20261202T090753.560713Z-26249df06543 | Verify live HTTP |
| P14.3 | P04/P05, P14.2 | IN_PROGRESS | Real Edge import/replay/impact/witness/export verified, screenshot retained; remaining UI scope incomplete | 20261202T092052.697133Z-652d029e453b; 20261202T082451.585347Z-7ca33769d648 | Open local Studio where loopback is permitted |
| P14.4 | P04/P05, P14.3 | IN_PROGRESS | 13 real Edge scenarios passed, including rule selection, unknown rule rejection and persisted witness | 20261202T090753.560713Z-26249df06543; 20261202T112130.855097Z-8e6a0b23ea03 | Verify remaining Studio screens and job cancellation |
| P15.1 | Relevant module gates | BLOCKED | Hosted Linux and Windows software pass; RTL cycle fixed and formal asset digest pinned; hosted hardware reruns required | GitHub Actions 46862040505; 20261202T110909.763909Z-eb8cb106e641 | Verify hosted RTL and formal outcomes |
| P15.2 | Relevant module gates, P15.1 | BLOCKED | Local validation and product security docs; owner license and external audit pending | 20261202T082731.330466Z-e0182da0fbb9 | Confirm license and run enabled security tools |
| P15.3 | Relevant module gates, P15.2 | BLOCKED | Clean committed Windows software, Studio build, demo and integrity checks passed with existing npm cache; clean RTL pending | 20261202T091836.076723Z-e88f1fbab932 | Verify RTL when the simulator can execute |
| P16.1 | P00–P15 | IN_PROGRESS | Claim ledger and traceability with original gate disposition | 20261202T084653.448041Z-e00e9780f9a6 | Complete release-gate checks when prerequisites are available |
| P16.2 | P00–P15, P16.1 | IN_PROGRESS | Verified Windows engineering preview with 147 files and extracted CLI doctor, benchmark, and reporting; formal release pending | 20261202T092145.091463Z-005a8ae92fe4 | See STATUS.md, README and FINAL_REPORT.md |
| P16.3 | P00–P15, P16.2 | BLOCKED | Original gates and release licensing pending | — | See STATUS.md and FINAL_REPORT.md |
