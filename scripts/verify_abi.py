"""Verify ABI encodings and replay masks with an independent byte-level reference."""

import json
import os
import random
import struct
import subprocess
import sys

from evidence import ROOT


def input_bytes(event):
    key, timestamp, group, match, retain = event
    return struct.pack("<QQIB3xI4x", key, timestamp, group, match, retain).hex()


def output_bytes(key, mask, status=0):
    return struct.pack("<QIH2x", key, mask, status).hex()


def masks(events, policies, k, w):
    result = []
    for index, (key, timestamp, group, match, mask) in enumerate(events):
        outcome = 0
        if match:
            for lane in range(policies):
                bit = 1 << lane
                if mask & bit and sum(
                    a_group == group and a_match and a_mask & bit != 0 and timestamp - a_ts <= w
                    for _, a_ts, a_group, a_match, a_mask in events[:index + 1]
                ) >= k:
                    outcome |= bit
        result.append(outcome)
    return result


def rust(binary, events, p, g, k, w, active, outputs=(), raw=None, success=True):
    payload = [input_bytes(event) for event in events] if raw is None else raw
    response = subprocess.run([binary, *map(str, (p, g, k, w, active))], capture_output=True, text=True,
                              input="\n".join([*payload, *("output " + row for row in outputs)]) + "\n")
    if success:
        assert response.returncode == 0, response.stderr
    else:
        assert response.returncode != 0, "ABI rejected no malformed input"
        return response.stderr.strip()
    records = [line.split() for line in response.stdout.splitlines()]
    assert [value for kind, value in records if kind == "roundtrip-input"] == payload
    assert [value for kind, value in records if kind == "roundtrip-output"] == list(outputs)
    result = [value for kind, value in records if kind == "result"]
    assert len(result) == len(events)
    return result


def main():
    subprocess.run([sys.executable, "scripts/generate_abi.py", "--check"], cwd=ROOT, check=True)
    subprocess.run(["cargo", "build", "--offline", "--locked", "-p", "logration-hw-protocol", "--example", "abi_check"],
                   cwd=ROOT, check=True)
    binary = ROOT / "target" / "debug" / "examples" / ("abi_check.exe" if os.name == "nt" else "abi_check")
    golden = [(1,0,0,1,7),(2,500,1,1,7),(3,1000,0,1,3),(4,1000,0,0,7),
              (5,1001,0,1,5),(6,1001,0,1,7),(7,1500,1,1,7)]
    expected = [0,0,3,0,1,7,7]
    expected_bytes = [output_bytes(record[0], mask) for record, mask in zip(golden, expected)]
    fixture = ROOT / "fpga" / "pynq-z2" / "golden"
    assert (fixture / "appendix_b.input.bin").read_bytes() == bytes.fromhex("".join(map(input_bytes, golden)))
    assert (fixture / "appendix_b.output.bin").read_bytes() == bytes.fromhex("".join(expected_bytes))
    assert masks(golden, 3, 2, 1000) == expected
    assert rust(binary, golden, 3, 2, 2, 1000, 7, expected_bytes) == expected_bytes
    print(json.dumps({"case":"appendix_b", "inputs":list(map(input_bytes, golden)), "expected":expected_bytes}))
    compared = len(golden)
    for seed in range(32):
        rng = random.Random(seed)
        width = (4, 8, 16, 32)[seed % 4]
        k = seed % 8 + 1
        w = (0, 7, 1000)[seed % 3]
        active = (1 << width) - 1
        ts = (1 << 64) - 150 if seed == 31 else 0
        data = []
        for i in range(50):
            ts += rng.randrange(3)
            data.append((i + 1, ts, rng.randrange(6), rng.randrange(2), rng.randrange(active + 1) | 1))
        expected = masks(data, width, k, w)
        expected_bytes = [output_bytes(record[0], mask) for record, mask in zip(data, expected)]
        actual = rust(binary, data, width, 6, k, w, active, expected_bytes)
        assert actual == expected_bytes, seed
        # Independently remap two group partitions and recreate baseline within every tile.
        merged = {event[0]: 0 for event in data}
        for group_partition in (0, 1):
            group_rows = [e for e in data if e[2] // 3 == group_partition]
            for first in range(1, width, 7):
                count = min(7, width - first)
                mask = (1 << count) - 1
                tile = [(event_id, ts, group % 3, match, 1 | ((retain >> first) & mask) << 1)
                        for event_id, ts, group, match, retain in group_rows]
                results = rust(binary, tile, count + 1, 3, k, w, (mask << 1) | 1)
                for wire, event in zip(results, tile):
                    _, bits, status = struct.unpack("<QIH2x", bytes.fromhex(wire))
                    assert status == 0
                    merged[event[0]] |= (bits & 1) | ((bits >> 1) << first)
        assert list(merged.values()) == expected, seed
        compared += len(data)
        print(json.dumps({"seed":seed,"records":len(data),"policies":width,"partition_match":True}))
    case = input_bytes((1,0,0,1,1))
    negatives = [
        ([case[:-2]], (1,1,1,0,1), "BadLength"),
        ([case[:-2] + "80"], (1,1,1,0,1), "BadReserved"),
        ([input_bytes((1,0,1,1,1))], (1,1,1,0,1), "BadGroup"),
        ([input_bytes((1,0,0,1,0))], (1,1,1,0,1), "BadMask"),
        ([input_bytes((1,2,0,1,1)),input_bytes((2,1,0,1,1))], (1,1,1,0,1), "BadTime"),
        ([case], (1,1,0,0,1), "BadConfiguration"),
        ([case,case], (1,1,1,0,1), "DuplicateIdentity"),
        (["output " + output_bytes(1,0,9)], (1,1,1,0,1), "BadStatus"),
    ]
    for records, shape, failure in negatives:
        assert failure in rust(binary, [], *shape, raw=records, success=False)
    print(json.dumps({"cross_language_records":compared,"random_seeds":32,"negative_cases":len(negatives),"mismatch":0}))


if __name__ == "__main__":
    main()
