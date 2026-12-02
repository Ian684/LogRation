# LogRation status

- Last update (UTC): 2026-12-02T08:47:00Z.
- Branch: `log-ration`, isolated local worktree. Run `git log -1 --oneline` for current HEAD.
- G00: PASS. Doctor completed on Windows AMD64 with Python 3.12.10, Rust 1.100.0, Node 26.13.1 and npm 11.20.0.
- Last successful acceptance: `python scripts/run.py phase P00`, five runner tests, evidence `20261202T074158.193167Z-393e3c3cdb3c`.
- Last failed diagnostics: native Vivado and xvlog both exited `0xC0000135` (DLL unavailable), evidence `20261202T074242.099327Z-8f2d65db8ae0` and `20261202T074242.722212Z-94522adc4427`. The Vivado batch wrapper and WSL also failed in the current session.
- Verilator, Yosys, SBY and Z3 were absent from PATH. Crates.io and npm host DNS resolution failed from the local shell. The browser research path remains available. No authorized LogRation board profile was supplied.
- G01: PASS. Eight sourced comparisons, five specifications and four registered hypotheses, evidence `20261202T075142.612992Z-2ee028010941`. Browser inspection provided the primary documents. The separate OpenAlex shell lookup was blocked by DNS.
- G02: BLOCKED on a second real source. The synthetic gate and the three public LANL documentation rows passed, with 41 Rust parser/IR tests and independent Python comparisons. Earlier Windows path-resolution failure `20261202T075303.149139Z-6e0622b5031f` was rerun after a source path repair, passing in `20261202T075346.715837Z-3ed4e87ee2f2`.
- G04 and G08: PASS. Latest complete offline software regression `20261202T083807.869337Z-9854498cd6fa` includes parser, replay, exact search, witness, API route and ABI checks.
- P03: pinned public Sigma rule suite and outside parser comparison pending. P05/P06: representative real data and optimizer experiment blocked. P07: 1,620 timings across three sizes and six policy counts; representative end-to-end profiling and ARM comparison pending.
- G09: BLOCKED. All four Vivado simulator profiles reached elaboration; native GCC fails Windows start with error 623. A separate syntax-only check passed (`20261202T083326.884762Z-4afcab03d479`). G10 formal tool check blocked on SBY/Yosys/Z3. G11 Vivado part probe could not load `librdi_tcltasks.dll`. G12/G13 require a verified overlay, authorized hardware and frozen workloads.
- G14: BLOCKED on browser verification. HTTP from the sandbox returned WinError 10013, and the in-app browser timed out. Axum routes through the actual CLI, including a real persisted replay/witness, passed in process.
- Clean detached Windows checkout `80ee091` rebuilt the Studio and software, reproduced the CPU demo and verified evidence in `20261202T084132.868887Z-361577b699e7`. The ordinary local clone initially failed to start the Git POSIX shell. The detached Git worktree avoids that dependency. Clippy remains blocked on access to `CARGO_MANIFEST_DIR` (`20261202T084323.584532Z-8bb33bdb7f45`).
- Next: verify the packaged local preview, then rerun public-data, RTL/formal and browser gates when their environment prerequisites are available. Full requirements and remaining issues are in `docs/spec/REQUIREMENTS_TRACEABILITY.md`.
