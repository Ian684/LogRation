# Board execution boundary

The board package supports both PYNQ-Z2 and PYNQ-ZU overlays. PYNQ-Z2 is
`xc7z020clg400-1` and PYNQ-ZU is `xczu5eg-sfvc784-1-e` / Pynq-ZU board preset.
Use `--board z2` or `--board zu` with the FPGA build and board commands.

Configure a private local profile using configs/local.example.toml once
the board host, key, independently verified host key, and dedicated
workspace are authorized. The board test entry validates the build receipt,
stages the known smoke inputs and runs the driver in a private board directory
when explicit reprogramming permission is enabled.

Run the read-only board doctor before considering an overlay load. It uses
the configured key, checks the independently verified host key and reports
the platform, runtime versions and available memory without reprogramming
the board.

```powershell
python scripts/run.py board-test --profile local --doctor-only
```

Build a verified overlay with the actual PYNQ-Z2 preset:

```powershell
python scripts/build_fpga.py --probe
python scripts/run.py fpga-build --profile p32_g64_k8_100mhz
```

Prepare the synthetic smoke input independently of board access:

```powershell
python scripts/prepare_board_smoke.py --profile p32_g64_k8_100mhz
```

The receipt under `build/board-smoke/` identifies 1,096 records across
four batches, with input and expected-output hashes. The host verifies
each expected mask through independent Python and Rust implementations.

After authorizing the dedicated board and confirming the host key, supply
the verified build directory to the same entry point:

```powershell
python scripts/run.py board-test --profile local --confirm-board --overlay build/fpga/p32_g64_k8_100mhz-npcngcdv
```

Use same-build .bit/.hwh files and retain the implementation reports
before enabling board reprogramming. The Python board runner requires
known MMIO addresses, build ID, P/G/KMAX, DMA length width, hashes and
explicitly generated input/expected masks. It checks register identity,
DMA byte ranges, event IDs, engine counters and exact returned bytes.
The board driver reads live FCLK0 and checks it against the verified
profile. The Python 3.6 syntax, negative input checks and finite timeout
have automated host coverage.

For an already authorized board console, prepare the full acceptance
suite on the host. Transfer the ZIP through the authorized board
connection and check its reported SHA-256 before extraction into a new
directory. Run the suite from that directory on the Z2.

```powershell
python scripts/prepare_board_suite.py --overlay build/fpga/p32_g64_k8_100mhz-npcngcdv --out build/deliverables/LogRation-P32-golden-suite.zip
```

```bash
python3 run_suite.py --authorize-overlay
```

Keep the command output and each `job-*/actual-*.bin` file. The Windows
receipt checker compares the complete returned bytes with independently
verified expected masks. The 20-job acceptance run, 100.0 MHz clock and
per-batch counters are recorded in `20261202T130633.535847Z-2d1e708f190d`.
The board console worked while unattended SSH rejected the configured key.

The runtime targets the [PYNQ 2.5.1 DMA API](https://pynq.readthedocs.io/en/v2.5.1/_modules/pynq/lib/dma.html).
On DMA error, the board job is invalid. The runner holds buffers until
both channels are halted. If a halt cannot be confirmed, preserve the
process and have the authorized operator recover the board.
