"""Prepare synthetic board smoke bytes and check the expected masks on the host."""

import argparse
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

from evidence import ROOT, digest, write_json
from verify_abi import input_bytes, masks, output_bytes, rust


def main():
    fpga = ROOT / "fpga" / "pynq-z2"
    profiles = json.loads((fpga / "profiles.json").read_bytes())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=profiles, default="p32_g64_k8_100mhz")
    args = parser.parse_args()
    shape = profiles[args.profile]
    p, g, k = (shape[name] for name in ("policies", "groups", "kmax"))
    seed, window, active = 242024, 1000, (1 << p) - 1
    sizes = (1, 7, 64, 1024)
    rng = random.Random(seed)
    stamp = 0
    events = []
    for tag in range(1, sum(sizes) + 1):
        stamp += rng.randrange(8)
        group = 0 if tag % 2 else rng.randrange(g)
        match = int(rng.randrange(4) != 0)
        retain = active if tag % 3 == 0 else rng.randrange(active + 1) | 1
        events.append((tag, stamp, group, match, retain))
    expected = [output_bytes(row[0], mask) for row, mask in zip(events, masks(events, p, k, window), strict=True)]
    subprocess.run(["cargo", "build", "--offline", "--locked", "-p", "logration-hw-protocol",
                    "--example", "abi_check"], cwd=ROOT, check=True)
    binary = ROOT / "target/debug/examples" / ("abi_check.exe" if os.name == "nt" else "abi_check")
    if rust(binary, events, p, g, k, window, active) != expected:
        raise RuntimeError("CPU and independent board smoke expectations differ")
    output_root = ROOT / "build" / "board-smoke"
    output_root.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix=args.profile + "-", dir=output_root))
    offset, batches = 0, []
    for index, size in enumerate(sizes):
        source = output / f"batch-{index}.bin"
        result = output / f"expected-{index}.bin"
        end = offset + size
        source.write_bytes(bytes.fromhex("".join(map(input_bytes, events[offset:end]))))
        result.write_bytes(bytes.fromhex("".join(expected[offset:end])))
        batches.append({"events": size, "sha256": digest(source), "expected_sha256": digest(result)})
        offset = end
    receipt = {"backend_actual": "cpu_reference", "board_status": "not_run", "profile": args.profile,
               **shape, "input_kind": "synthetic", "threshold": k, "seed": seed, "window_ms": window,
               "active_mask": active, "events": offset, "batches": batches}
    write_json(output / "smoke-inputs.json", receipt)
    print(json.dumps(dict(receipt, directory=output.relative_to(ROOT).as_posix())))


if __name__ == "__main__":
    main()
