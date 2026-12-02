# Environment

Run the inventory as `python scripts/doctor.py --json` from the repository root.
The doctor performs local compile checks and public network diagnostics.
Board access requires an explicitly configured, authorized host. The doctor never connects to a board.

The Windows inventory is recorded in evidence run
`20261202T074156.210972Z-01f11e627f2e`. Python and Node syntax checks passed.
Rust compiled and ran a local executable. Both package registry DNS probes
failed from the shell. Prefer cached dependencies with locked offline builds
while outside network access is unavailable.

The installed Vivado 2022.2 batch wrapper fails with access denied and missing
helper commands. Direct Vivado and xvlog startup returned Windows loader status
`0xC0000135`. The xc7z020clg400-1 check could not reach device enumeration.
Use a working vendor installation in an authorized session and rerun the same
doctor command. WSL reports `Wsl/E_ACCESSDENIED`; open-source RTL/formal tools
were not found in PATH. Configure trusted existing executable paths in
`configs/local.toml` when available.
