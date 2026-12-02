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
| P06.1 | P02/P03; P05 for P06.3 | BLOCKED | LANL documentation preview and verified Splunk capture acquired; larger-source intake pending | 20261202T091009.768020Z-2a3064917205; 20261202T093512.055678Z-8f2be6bf5e89 | Acquire additional representative public sources |
| P06.2 | P02/P03; P05 for P06.3, P06.1 | IN_PROGRESS | Registered splits and synthetic/reference datasets; held-out manifests pending | 20261202T082449.853106Z-a5445dfc2edc | Pin complete eligible source partitions |
| P06.3 | P02/P03; P05 for P06.3, P06.2 | BLOCKED | LANL preview plus 8 candidates on 6-event Splunk capture, exact optimization and 2 reproduced witnesses; representative runs pending | 20261202T093737.756787Z-5f590c935d74 | Freeze larger-source held-out experiments |
| P07.1 | P04; P06 for real workloads | IN_PROGRESS | Three prepared CPU kernels plus CLI profiling; ARMv7 target missing | 20261202T080857.809230Z-f5b3bb4f525d; 20261202T091709.552058Z-543d865f0797; 20261202T091915.350478Z-b0a10b5890d1 | Validate ARM build and representative replay |
| P07.2 | P04; P06 for real workloads, P07.1 | IN_PROGRESS | 1,620 prepared-input measurements and full synthetic replay measurements at 10k and 100k events | 20261202T084548.030766Z-18cbd1d453e2; 20261202T090451.027770Z-72a99c403bc4 | Measure representative and ARM workloads |
| P08.1 | P03/P04/P07.1 | PASS | Validated event_count subset and partition merge equivalence | 20261202T080714.291706Z-a5a0c77e917a | python scripts/run.py phase P08 |
| P08.2 | P03/P04/P07.1, P08.1 | PASS | Generated ABI constants, 1607 binary cases and 8 malformed checks | 20261202T080714.291706Z-a5a0c77e917a | python scripts/run.py phase P08 |
| P08.3 | P03/P04/P07.1, P08.2 | PASS | Architecture and resource bounds, hazard and ABI ADR | 20261202T080714.291706Z-a5a0c77e917a | See docs/spec/HARDWARE.md |
| P09.1 | P08 | BLOCKED | RTL lane and state bank elaborated; snapshot links with approved tools; xsim simulator feature unavailable | 20261202T094259.271156Z-f710ea21eab4 | Diagnose xsim simulator feature or use Verilator |
| P09.2 | P08, P09.1 | BLOCKED | Dispatcher, AXI framing/control and directed testbench syntax analyzed | 20261202T083326.884762Z-4afcab03d479 | Run AXI testbench with working simulator |
| P09.3 | P08, P09.2 | BLOCKED | Four profiles syntax checked; four simulation attempts blocked during C compile | 20261202T083318.274935Z-16e0a2e9edb1 | python scripts/run.py phase P09 |
| P10.1 | P09 | BLOCKED | Seeded vectors and RTL engine harness prepared; no simulated comparisons | 20261202T083318.274935Z-16e0a2e9edb1 | Install or configure a usable simulator |
| P10.2 | P09, P10.1 | BLOCKED | Pack and fixed K=2 two-lane engine harnesses analyzed by xvlog; SBY/Yosys/Z3 unavailable | 20261202T091635.330140Z-77a5ad17f4ee; 20261202T091513.417488Z-2205be59725e | Verify formal harness on installed tools |
| P10.3 | P09, P10.2 | BLOCKED | Directed window, retain and event ID mutations compiled; behavioral baseline failed to elaborate | 20261202T091410.990099Z-5c9298212601; 20261202T091410.989098Z-b73d36901799 | python scripts/run.py verify --tier rtl --full |
| P11.1 | P09/P10 | BLOCKED | Overlay Tcl written; Vivado fails loading librdi_tcltasks.dll | 20261202T092004.442572Z-503d0967840e | python scripts/build_fpga.py --probe |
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
| P14.4 | P04/P05, P14.3 | IN_PROGRESS | Actual HTTP and 11 real Edge scenarios pass, including witness command clipboard verification; review remaining required scenarios | 20261202T090753.560713Z-26249df06543; 20261202T110727.859152Z-9cb54e40789d | Extend browser coverage to remaining scenarios |
| P15.1 | Relevant module gates | BLOCKED | Hosted Linux and Windows software pass; RTL cycle fixed and formal asset digest pinned; hosted hardware reruns required | GitHub Actions 46862040505; 20261202T110909.763909Z-eb8cb106e641 | Verify hosted RTL and formal outcomes |
| P15.2 | Relevant module gates, P15.1 | BLOCKED | Local validation and product security docs; owner license and external audit pending | 20261202T082731.330466Z-e0182da0fbb9 | Confirm license and run enabled security tools |
| P15.3 | Relevant module gates, P15.2 | BLOCKED | Clean committed Windows software, Studio build, demo and integrity checks passed with existing npm cache; clean RTL pending | 20261202T091836.076723Z-e88f1fbab932 | Verify RTL when the simulator can execute |
| P16.1 | P00–P15 | IN_PROGRESS | Claim ledger and traceability with original gate disposition | 20261202T084653.448041Z-e00e9780f9a6 | Complete release-gate checks when prerequisites are available |
| P16.2 | P00–P15, P16.1 | IN_PROGRESS | Verified Windows engineering preview with 147 files and extracted CLI doctor, benchmark, and reporting; formal release pending | 20261202T092145.091463Z-005a8ae92fe4 | See STATUS.md, README and FINAL_REPORT.md |
| P16.3 | P00–P15, P16.2 | BLOCKED | Original gates and release licensing pending | — | See STATUS.md and FINAL_REPORT.md |
