"""Run explicit golden jobs consecutively on a single verified overlay."""

import argparse
import json
from pathlib import Path

import doctor
from run import open_runtime, run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorize-overlay", action="store_true", required=True)
    parser.add_argument("--timeout", type=float, default=10)
    args = parser.parse_args()
    manifest = json.loads(Path("suite.json").read_text(encoding="utf-8"))
    profile = manifest["profile"]
    jobs = manifest["jobs"]
    doctor.main()
    runtime = open_runtime(Path("."), profile)
    for index, job in enumerate(jobs):
        record = run(Path("job-{:02d}".format(index)), dict(profile, **job), args.timeout, runtime=runtime)
        print(json.dumps(dict(record, job=index, case=job["case"])), flush=True)
    print(json.dumps({"passed_jobs":len(jobs), "total_events":sum(job["events"] for job in jobs)}), flush=True)


if __name__ == "__main__":
    main()
