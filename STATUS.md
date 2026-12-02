# LogRation status

- Last update (UTC): 2026-12-02T07:43:00Z.
- Branch: `log-ration`, initial repository commit `409b521`. Run `git log -1 --oneline` for current HEAD.
- G00: PASS. Doctor completed on Windows AMD64 with Python 3.12.10, Rust 1.100.0, Node 26.13.1 and npm 11.20.0.
- Last successful acceptance: `python scripts/run.py phase P00`, five runner tests, evidence `20261202T074158.193167Z-393e3c3cdb3c`.
- Last failed diagnostics: native Vivado and xvlog both exited `0xC0000135` (DLL unavailable), evidence `20261202T074242.099327Z-8f2d65db8ae0` and `20261202T074242.722212Z-94522adc4427`. The Vivado batch wrapper and WSL also failed in the current session.
- Verilator, Yosys, SBY and Z3 were absent from PATH. Crates.io and npm host DNS resolution failed from the local shell. The browser research path remains available. No authorized LogRation board profile was supplied.
- Next: P01.1, verify the source matrix against primary documents. G01–G16: NOT_RUN.
