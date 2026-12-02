"""Verify a physical console run against the expected masks in its smoke bundle."""

import argparse
import base64
import json
from pathlib import Path
from zipfile import ZipFile

from evidence import digest


def require(condition, message):
    if not condition:
        raise ValueError(message)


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
        actual = base64.b64decode(receipt["files"][name], validate=True)
        require(len(actual) == count * 16 and actual == bundle.read(f"{prefix}expected-{i}.bin"),
                f"FPGA output mismatch in {prefix}batch {i}")
        names.add(name)
    return sum(expected_counts), names


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    receipt = json.loads(args.receipt.read_bytes())
    require(receipt["exit_code"] == 0, "board command failed")
    require(digest(args.bundle) == receipt["archive_sha256"], "receipt bundle hash mismatch")
    records = [json.loads(line) for line in receipt["stdout"].strip().splitlines()]
    with ZipFile(args.bundle) as bundle:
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
        else:
            measurement = records[-1]
            total, names = verify_job(bundle, receipt, json.loads(bundle.read("job.json")), measurement)
        require(set(receipt["files"]) == names, "board output file set mismatch")
    print(json.dumps({"measurement": measurement, "verified_records": total,
                      "mismatches": 0, "raw_sha256": digest(args.receipt),
                      "archive_sha256": receipt["archive_sha256"]}))


if __name__ == "__main__":
    main()
