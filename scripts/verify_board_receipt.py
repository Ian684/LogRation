"""Verify a physical console run against the expected masks in its smoke bundle."""

import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import struct
from zipfile import ZipFile
import zlib

from evidence import digest


def require(condition, message):
    if not condition:
        raise ValueError(message)


def raw_output(receipt, name, size):
    encoded = base64.b64decode(receipt["files"][name], validate=True)
    encoding = receipt.get("file_encoding", "base64")
    if encoding == "base64":
        return encoded
    require(encoding == "zlib-base64", "unsupported board receipt file encoding")
    stream = zlib.decompressobj()
    output = stream.decompress(encoded, size + 1)
    require(stream.eof and not stream.unused_data and len(output) == size, "invalid compressed board output")
    return output


def verify_job(bundle, receipt, job, measured, prefix=""):
    expected_counts = [entry["events"] for entry in job["batches"]]
    actual_counts = [entry["events"] for entry in measured["batches"]]
    require(measured["backend_actual"] == "fpga" and measured["build_id"] == job["build_id"],
            "FPGA backend or build ID mismatch")
    require(actual_counts == expected_counts and measured["events"] == sum(expected_counts),
            "board event counts disagree with the job")
    require([row["index"] for row in measured["batches"]] == list(range(len(expected_counts))),
            "board batch order mismatch")
    names = set()
    for i, count in enumerate(expected_counts):
        name = f"{prefix}actual-{i}.bin"
        actual = raw_output(receipt, name, count * 16)
        require(len(actual) == count * 16 and actual == bundle.read(f"{prefix}expected-{i}.bin"),
                f"FPGA output mismatch in {prefix}batch {i}")
        names.add(name)
    return sum(expected_counts), names


def verify_merge(receipt, jobs, provenance):
    merged, baselines, partitions = {}, {}, {}
    for index, (job, tile) in enumerate(zip(jobs, provenance["tiles"], strict=True)):
        tag_set = set()
        for batch, shape in enumerate(job["batches"]):
            wire = raw_output(receipt, f"job-{index:02d}/actual-{batch}.bin", shape["events"] * 16)
            for tag, mask, status in struct.iter_unpack("<QIH2x", wire):
                require(status == 0 and tag not in tag_set, "invalid or duplicate tile output")
                tag_set.add(tag)
                baseline = mask & 1
                require(baselines.setdefault(tag, baseline) == baseline, "baseline differs across tile passes")
                merged[tag] = merged.get(tag, baseline) | (mask >> 1) << tile["first"]
        require(partitions.setdefault(tile["partition"], tag_set) == tag_set, "tile tag set differs within partition")
    require(sum(map(len, partitions.values())) == len(merged) == provenance["logical_events"],
            "incomplete or overlapping group partitions")
    checksum = sha256()
    mask_bytes = (provenance["logical_policies"] + 7) // 8
    for tag, mask in sorted(merged.items()):
        checksum.update(tag.to_bytes(8, "little") + mask.to_bytes(mask_bytes, "little"))
    require(checksum.hexdigest() == provenance["merged_sha256"], "merged wide-policy masks differ from oracle")
    return {"logical_events":len(merged), "logical_policies":provenance["logical_policies"],
            "merged_sha256":checksum.hexdigest()}


def verify_receipt(bundle_path, receipt_path):
    receipt = json.loads(receipt_path.read_bytes())
    require(receipt["exit_code"] == 0, "board command failed")
    require(digest(bundle_path) == receipt["archive_sha256"], "receipt bundle hash mismatch")
    records = [json.loads(line) for line in receipt["stdout"].strip().splitlines()]
    with ZipFile(bundle_path) as bundle:
        if "suite.json" in bundle.namelist():
            suite = json.loads(bundle.read("suite.json"))
            profile = suite["profile"]
            jobs = suite["jobs"]
            require(len(records) == len(jobs) + 2 and records[0]["allocate_available"], "incomplete board suite")
            total, names = 0, set()
            for index, job in enumerate(jobs):
                measured = records[index + 1]
                require(measured["job"] == index and measured["case"] == job["case"], "board job order mismatch")
                require(abs(measured["clock_mhz"] - profile["clock_mhz"]) <= 0.5, "board clock mismatch")
                count, files = verify_job(bundle, receipt, dict(profile, **job), measured, f"job-{index:02d}/")
                total += count
                names.update(files)
            require(records[-1] == {"passed_jobs": len(jobs), "total_events": total}, "board summary mismatch")
            measurement = {"runtime": records[0], "jobs": records[1:-1], **records[-1]}
            if "peak_rss_bytes" in records[1]:
                elapsed = [row["suite_elapsed_ns"] for row in records[1:-1]]
                memory = [row["memory_available_bytes"] for row in records[1:-1]]
                rss = [row["peak_rss_bytes"] for row in records[1:-1]]
                require(0 < elapsed[0] and all(a < b for a, b in zip(elapsed, elapsed[1:])),
                        "non-monotonic board suite elapsed time")
                require(min(memory) > 0 and min(rss) > 0 and rss == sorted(rss), "invalid board memory samples")
                measurement["suite_elapsed_ns"] = elapsed[-1]
                measurement["peak_rss_bytes"] = max(rss)
                measurement["min_available_memory_bytes"] = min(memory)
            if "overlay_load_ns" in records[1]:
                startup = {row["overlay_load_ns"] for row in records[1:-1]}
                require(len(startup) == 1 and min(startup) > 0, "invalid cold overlay timer")
                measurement["overlay_load_ns"] = startup.pop()
            provenance = suite.get("provenance", {})
            if "tiles" in provenance:
                measurement["merge"] = verify_merge(receipt, jobs, provenance)
        else:
            measurement = records[-1]
            total, names = verify_job(bundle, receipt, json.loads(bundle.read("job.json")), measurement)
        require(set(receipt["files"]) == names, "board output file set mismatch")
    return {"measurement":measurement, "verified_records":total, "mismatches":0,
            "raw_sha256":digest(receipt_path), "archive_sha256":receipt["archive_sha256"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify_receipt(args.bundle, args.receipt)))


if __name__ == "__main__":
    main()
