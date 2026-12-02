"""Freeze P12 golden cases and independently verify their expected board output."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import random
from zipfile import ZIP_DEFLATED, ZipFile

from board_transfer import BOARD_SOURCE, prepare
from evidence import ROOT, digest
from verify_abi import input_bytes, masks, output_bytes, rust


def golden_jobs(p, g, kmax):
    all_lanes = (1 << p) - 1
    yield "single-k1", 1, 0, all_lanes, (1,), [(1, 0, 0, 1, all_lanes)]
    boundary = [(1, 0, 0, 1, 7), (2, 500, 1, 1, 7), (3, 1000, 0, 1, 3),
                (4, 1000, 0, 0, 7), (5, 1001, 0, 1, 5), (6, 1001, 0, 1, 7), (7, 1500, 1, 1, 7)]
    yield "appendix-b", 2, 1000, 7, (3, 4), boundary
    for index in range(18):
        seed = 242024 + index
        rng = random.Random(seed)
        active = (1 << min(p, (8, 16, 32)[index % 3])) - 1
        threshold = 1 + index % kmax
        window = (0, 7, 1000)[index % 3]
        timestamp = (1 << 64) - 256 if index == 17 else 0
        events = []
        for tag in range(1, 65):
            timestamp += rng.randrange(3)
            group = g - 1 if tag % 2 else rng.randrange(g)
            events.append((tag, timestamp, group, int(rng.randrange(5) != 0), rng.randrange(active + 1) | 1))
        yield "seed-{}".format(seed), threshold, window, active, (1, 7, 56), events


def stress_jobs(p, g, kmax):
    for index in range(30):
        seed = 242100 + index
        rng = random.Random(seed)
        active = (1 << min(p, (8, 16, 32)[index % 3])) - 1
        threshold = 1 + index % kmax
        window = (0, 7, 1000, 65535)[index % 4]
        timestamp = (1 << 64) - 100000 if index == 29 else 0
        size = 34000
        shape = (1024, 4096, 8192)[index % 3]
        full, tail = divmod(size, shape)
        batches = (shape,) * full + ((tail,) if tail else ())
        events = []
        for tag in range(1, size + 1):
            timestamp += rng.randrange(3)
            group = g - 1 if index % 2 and tag % 2 else rng.randrange(g)
            events.append((tag, timestamp, group, int(rng.randrange(5) != 0), rng.randrange(active + 1) | 1))
        yield f"stress-seed-{seed}", threshold, window, active, batches, events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overlay", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stress", action="store_true", help="Freeze 30 jobs and 1,020,000 prepared events instead of the golden matrix")
    args = parser.parse_args()
    _, configuration, payload = prepare(args.overlay)
    fields = ("policies", "groups", "kmax", "clock_mhz", "build_id", "hashes", "addresses", "dma_length_width")
    profile = {field: configuration[field] for field in fields}
    p, g, kmax = (profile[field] for field in ("policies", "groups", "kmax"))
    rust_binary = ROOT / "target/debug/examples" / ("abi_check.exe" if os.name == "nt" else "abi_check")
    jobs = []
    with ZipFile(args.out, "x", compression=ZIP_DEFLATED) as bundle:
        for name in ("logration.bit", "logration.hwh", "run.py", "protocol.py", "abi.py"):
            bundle.write(payload[name], name)
        for name in ("run_suite.py", "doctor.py"):
            bundle.write(BOARD_SOURCE / name, name)
        cases = stress_jobs(p, g, kmax) if args.stress else golden_jobs(p, g, kmax)
        for index, (case, k, window, active, sizes, events) in enumerate(cases):
            expected = rust(rust_binary, events, p, g, k, window, active)
            oracle_events = events[:128] if args.stress else events
            oracle = [output_bytes(row[0], mask) for row, mask in zip(
                oracle_events, masks(oracle_events, p, k, window), strict=True)]
            if expected[:len(oracle)] != oracle:
                raise ValueError(f"Rust and the independent oracle disagree for {case}")
            if case == "appendix-b" and bytes.fromhex("".join(expected)) != (
                BOARD_SOURCE.parent / "golden/appendix_b.output.bin"
            ).read_bytes():
                raise ValueError("Appendix B expected bytes differ from the existing golden file")
            batches = []
            offset = 0
            for batch, size in enumerate(sizes):
                end = offset + size
                source = bytes.fromhex("".join(map(input_bytes, events[offset:end])))
                output = bytes.fromhex("".join(expected[offset:end]))
                bundle.writestr(f"job-{index:02d}/batch-{batch}.bin", source)
                bundle.writestr(f"job-{index:02d}/expected-{batch}.bin", output)
                batches.append({"events":size, "sha256":sha256(source).hexdigest(),
                                "expected_sha256":sha256(output).hexdigest()})
                offset = end
            if offset != len(events):
                raise ValueError("board batch schedule did not cover its input")
            jobs.append({"case":case, "threshold":k, "window_ms":window,
                         "active_mask":active, "events":offset, "batches":batches})
        bundle.writestr("suite.json", json.dumps({"profile":profile, "jobs":jobs,
                                                 "reference": "rust-abi-checked/prefix-128-oracle" if args.stress
                                                 else "rust-abi-checked/full-python-oracle"}))
    print(json.dumps({"bundle":args.out.as_posix(), "sha256":digest(args.out), "jobs":len(jobs),
                      "events":sum(job["events"] for job in jobs)}))


if __name__ == "__main__":
    main()
