# Board execution boundary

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
Confirm the board's operating clock independently. The board Python
3.6 syntax and six host protocol cases were exercised locally.

The runtime targets the [PYNQ 2.5.1 DMA API](https://pynq.readthedocs.io/en/v2.5.1/_modules/pynq/lib/dma.html).
On DMA error, the board job is invalid. The runner holds buffers until
both channels are halted. If a halt cannot be confirmed, preserve the
process and have the authorized operator recover the board. No board has
been loaded or tested by this workspace. The connected board responds to
SSH, and its `xilinx` public-key login is under diagnosis.
