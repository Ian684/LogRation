# LogRation status

- Last update (UTC): 2026-12-02T07:54:00Z.
- Branch: `log-ration`, initial repository commit `409b521`. Run `git log -1 --oneline` for current HEAD.
- G00: PASS. Doctor completed on Windows AMD64 with Python 3.12.10, Rust 1.100.0, Node 26.13.1 and npm 11.20.0.
- Last successful acceptance: `python scripts/run.py phase P00`, five runner tests, evidence `20261202T074158.193167Z-393e3c3cdb3c`.
- Last failed diagnostics: native Vivado and xvlog both exited `0xC0000135` (DLL unavailable), evidence `20261202T074242.099327Z-8f2d65db8ae0` and `20261202T074242.722212Z-94522adc4427`. The Vivado batch wrapper and WSL also failed in the current session.
- Verilator, Yosys, SBY and Z3 were absent from PATH. Crates.io and npm host DNS resolution failed from the local shell. The browser research path remains available. No authorized LogRation board profile was supplied.
- G01: PASS. Eight sourced comparisons, five specifications and four registered hypotheses, evidence `20261202T075142.612992Z-2ee028010941`. Browser inspection provided the primary documents. The separate OpenAlex shell lookup was blocked by DNS.
- G02: BLOCKED on a second real source. The synthetic gate and the three public LANL documentation rows passed, with 41 Rust parser/IR tests and independent Python comparisons. Earlier Windows path-resolution failure `20261202T075303.149139Z-6e0622b5031f` was rerun after a source path repair, passing in `20261202T075346.715837Z-3ed4e87ee2f2`.
- Next: P03, develop and validate the rules engine against synthetic inputs. P06 source download probes returned DNS errors (`20261202T074502.207436Z-c497265106fa`, `20261202T074502.473155Z-fc1de84d226b`). G03–G16: NOT_RUN.
