# Requirement traceability

The acceptance definitions remain in EXECUTION_PLAN.md. Each row covers
the phase gate with its evidence boundary. TASKS.md carries subsection status.

| Gate | Requirements | Evidence / verification | Status |
|---|---|---|---|
| G00 | Environment doctor, workspace, failure/timeout evidence | `20261202T074156.210972Z-01f11e627f2e`, `20261202T074158.193167Z-393e3c3cdb3c` | PASS |
| G01 | Primary-source comparison, specs, preregistration | `20261202T075142.612992Z-2ee028010941`, RELATED_WORK.md | PASS |
| G02 | Rust IR, deterministic normalization, two real sources | 41 parser/IR tests, 40 synthetic records, 3 LANL preview rows. `20261202T075346.715837Z-3ed4e87ee2f2` | BLOCKED |
| G03 | Sigma subset, reference semantics and public comparisons | 50 restricted-profile compiler cases and 100 seeded differential replay cases. Full public rule cross-check incomplete. `20261202T080153.365601Z-c48b5109605f` | IN_PROGRESS |
| G04 | Replay, impact, cost, scalar/shared/oracle comparison | 200 seeds plus hand-calculated fixture, matching keys and witnesses. Per-rule, source, severity, coverage and byte exports. `20261202T083807.869337Z-9854498cd6fa` | PASS |
| G05 | Exact Pareto, verified witnesses and representative experiment | 50 exact instances and 20 witnesses under independent enumeration. Public-data optimization pending. `20261202T080452.794721Z-4129f90a79b8` | BLOCKED |
| G06 | Two independent public sources, frozen experiments | LANL documentation preview only. Workspace DNS fails for official endpoints. `20261202T082449.853106Z-a5445dfc2edc` | BLOCKED |
| G07 | CPU variants, profiling and fair benchmark | 720 synthetic prepared-input timings, 2 sizes, 4 policy counts. Actual representative pipeline profiling incomplete. `20261202T080857.809230Z-f5b3bb4f525d` | IN_PROGRESS |
| G08 | ABI, vectors and partitions | `20261202T080714.291706Z-a5a0c77e917a`; 1,607 records, 32 seeds, 8 negative cases | PASS |
| G09 | Complete HDL simulation across four profiles | Vivado parser worked, end-to-end native simulation blocked by vendor GCC. `20261202T081355.307264Z-f05e11453f31` | BLOCKED |
| G10 | 100k RTL events, mutation and bounded proof/cover | Native simulator tool error plus missing SBY/Yosys/Z3, pack harness present. `20261202T082255.304110Z-fab0c9496327` | BLOCKED |
| G11 | Full overlay, measured timing and capacity | Vivado 2022.2 version runs. Initialization of librdi_tcltasks.dll fails before device enumeration. `20261202T082252.851263Z-0667d69fbe51` | BLOCKED |
| G12 | Authorized physical smoke run | Host protocol checks run, no authorized board overlay session. `20261202T082454.422642Z-95342e6a65d3` | BLOCKED |
| G13a | Same-board ≥1M event stress, exact results | Depends on G12 | BLOCKED |
| G13b | Same-board ARM/FPGA kernel and E2E comparisons | Depends on G12/G13a; no hardware timings | NOT_RUN |
| G14 | Actual CLI/API/Studio and browser end-to-end | Rust route integration exercised actual CLI subprocess. Loopback HTTP was denied by Windows and in-app browser timed out. `20261202T082731.330466Z-e0182da0fbb9`, `20261202T082451.585347Z-7ca33769d648` | BLOCKED |
| G15 | CI, security, licensing and clean reproduction | Windows clean worktree of `80ee091` passed software build/regression, CPU demo, Studio build and integrity checks. Hosted CI, RTL and licensing remain open. `20261202T084132.868887Z-361577b699e7` | BLOCKED |
| G16 | Claim ledger, reproducibility and release audit | Scope and evidence reconciled in FINAL_REPORT.md and CLAIMS.md. Remaining gates prevent release candidate acceptance. | BLOCKED |
