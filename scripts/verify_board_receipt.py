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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    receipt = json.loads(args.receipt.read_bytes())
    require(receipt["exit_code"] == 0, "board command failed")
    require(digest(args.bundle) == receipt["archive_sha256"], "receipt bundle hash mismatch")
    measured = json.loads(receipt["stdout"].strip().splitlines()[-1])
    with ZipFile(args.bundle) as bundle:
        job = json.loads(bundle.read("job.json"))
        expected_counts = [entry["events"] for entry in job["batches"]]
        actual_counts = [entry["events"] for entry in measured["batches"]]
        require(measured["backend_actual"] == "fpga" and measured["build_id"] == job["build_id"],
                "FPGA backend or build ID mismatch")
        require(actual_counts == expected_counts and measured["events"] == sum(expected_counts),
                "board event counts disagree with the job")
        require([row["index"] for row in measured["batches"]] == list(range(len(expected_counts))),
                "board batch order mismatch")
        require(len(receipt["files"]) == len(expected_counts), "board output file count mismatch")
        for i, count in enumerate(expected_counts):
            actual = base64.b64decode(receipt["files"][f"actual-{i}.bin"], validate=True)
            require(len(actual) == count * 16 and actual == bundle.read(f"expected-{i}.bin"),
                    f"FPGA output mismatch in batch {i}")
    print(json.dumps({"measurement": measured, "verified_records": sum(expected_counts),
                      "mismatches": 0, "raw_sha256": digest(args.receipt),
                      "archive_sha256": receipt["archive_sha256"]}))


if __name__ == "__main__":
    main()
