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
| G06 | Two independent public sources, frozen experiments | LANL documentation preview and verified tiny Splunk capture replayed. Larger representative and held-out experiments remain incomplete. 20261202T093737.756787Z-5f590c935d74 | IN_PROGRESS |
| G07 | CPU variants, profiling and fair benchmark | 1,620 prepared-input samples plus a full synthetic CLI pipeline profile at two sizes. Representative and ARM profiles pending. `20261202T084548.030766Z-18cbd1d453e2`, `20261202T090451.027770Z-72a99c403bc4` | IN_PROGRESS |
| G08 | ABI, vectors and partitions | `20261202T080714.291706Z-a5a0c77e917a`; 1,607 records, 32 seeds, 8 negative cases | PASS |
| G09 | Complete HDL simulation across four profiles | Vivado parser worked, end-to-end native simulation blocked by vendor GCC. `20261202T081355.307264Z-f05e11453f31` | BLOCKED |
| G10 | 100k RTL events, mutation and bounded proof/cover | Vivado analyzed three temporary mutations and both formal harnesses. Behavioral baseline failed during elaboration. SBY/Yosys/Z3 unavailable. `20261202T091410.990099Z-5c9298212601`, `20261202T091410.989098Z-b73d36901799`, `20261202T091635.330140Z-77a5ad17f4ee`, `20261202T091513.417488Z-2205be59725e` | BLOCKED |
| G11 | Full overlay, measured timing and capacity | Vivado 2022.2 version runs. Initialization of librdi_tcltasks.dll fails before device enumeration. `20261202T092004.442572Z-503d0967840e` | BLOCKED |
| G12 | Authorized physical smoke run | Host protocol checks run. No authorized dedicated board programming session. `20261202T092004.443572Z-dea8545e61fa` | BLOCKED |
| G13a | Same-board ≥1M event stress, exact results | Depends on G12 | BLOCKED |
| G13b | Same-board ARM/FPGA kernel and E2E comparisons | Depends on G12/G13a; no hardware timings | NOT_RUN |
| G14 | Actual CLI/API/Studio and browser end-to-end | Actual localhost HTTP passed. Ten Edge scenarios passed with API/run-ID comparisons, witness reproduction and screenshot. Remaining product screen and scenario scope requires review. 20261202T094640.495837Z-9adc38b4872d | IN_PROGRESS |
| G15 | CI, security, licensing and clean reproduction | Windows detached worktree of `6b0030e` passed the offline software regression, CPU demo, Studio build and evidence checks with the existing npm cache. Hosted CI, RTL and licensing remain open. `20261202T091836.076723Z-e88f1fbab932` | BLOCKED |
| G16 | Claim ledger, reproducibility and release audit | Scope and evidence reconciled in FINAL_REPORT.md and CLAIMS.md. Remaining gates prevent release candidate acceptance. | BLOCKED |
