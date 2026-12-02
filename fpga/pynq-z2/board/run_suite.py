"""Run explicit golden jobs consecutively on a single verified overlay."""

import argparse
import json
from pathlib import Path
import resource
import time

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
    overlay_started = time.monotonic()
    runtime = open_runtime(Path("."), profile)
    overlay_load_ns = int((time.monotonic() - overlay_started) * 1e9)
    started = time.monotonic()
    for index, job in enumerate(jobs):
        record = run(Path("job-{:02d}".format(index)), dict(profile, **job), args.timeout, runtime=runtime)
        print(json.dumps(dict(record, job=index, case=job["case"],
                              overlay_load_ns=overlay_load_ns,
                              suite_elapsed_ns=int((time.monotonic() - started) * 1e9),
                              peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                              memory_available_bytes=doctor.available_memory())), flush=True)
    print(json.dumps({"passed_jobs":len(jobs), "total_events":sum(job["events"] for job in jobs)}), flush=True)


if __name__ == "__main__":
    main()
