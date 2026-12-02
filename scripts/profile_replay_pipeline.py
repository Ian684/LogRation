"""Measure the synthetic CPU replay pipeline using real CLI output."""

import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from time import perf_counter_ns

from evidence import ROOT


def main():
    subprocess.run(["cargo", "build", "--release", "--locked", "--offline", "-p", "logration"],
                   cwd=ROOT, check=True)
    binary = ROOT / "target/release" / ("logration.exe" if os.name == "nt" else "logration")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, prefix="pipeline-") as folder:
        work = Path(folder)
        for size in (10_000, 100_000):
            start = datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc)
            raw = work / "events.jsonl"
            with raw.open("wb") as out:
                for i in range(size):
                    row = {"Channel":"Security", "EventID":4625 if i % 3 else 4624,
                           "Computer":f"host-{i % 64}",
                           "TimeCreated":(start + datetime.timedelta(milliseconds=i * 20)).isoformat(),
                           "EventData":{"TargetUserName":f"user-{i % 64}", "IpAddress":"192.0.2.1"}}
                    out.write(json.dumps(row, separators=(",", ":")).encode() + b"\n")
            with raw.open("rb") as source:
                digest = hashlib.file_digest(source, "sha256").hexdigest()
            manifest = work / "manifest.json"
            manifest.write_text(json.dumps({"schema_version":1,"dataset_id":f"pipeline-synthetic-{size}",
                "files":[{"path":raw.name,"mapping":"windows_json_v1","sha256":digest}]}), encoding="utf-8")
            reference = None
            for repetition in range(4):
                for scalar in (False, True) if repetition % 2 else (True, False):
                    output = work / f"{size}-{repetition}-{scalar}"
                    argv = [binary,"replay","--dataset",manifest,"--rules","rules/examples/demo.json",
                            "--policies","policies/examples/demo.json","--out",output,"--profile"]
                    if scalar:
                        argv.append("--scalar")
                    before = perf_counter_ns()
                    subprocess.run(argv, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
                    elapsed = perf_counter_ns() - before
                    profile = json.loads((output / "replay-profile.json").read_text(encoding="utf-8"))
                    dig = hashlib.sha256()
                    with (output / "alerts.jsonl").open(encoding="utf-8") as records:
                        for line in records:
                            record = json.loads(line)
                            record["alert"].pop("backend")
                            record["alert"].pop("run_id")
                            dig.update(json.dumps(record, sort_keys=True).encode() + b"\n")
                    observed = dig.hexdigest()
                    if reference is None:
                        reference = observed
                    if observed != reference or profile["events"] != size:
                        raise AssertionError("CPU replay alerts diverged across run or backend")
                    print(json.dumps(dict(profile, scenario="synthetic", repetition=repetition,
                                          warmup=(repetition == 0), scalar=scalar, process_wall_ns=elapsed,
                                          source_sha256=digest, canonical_alert_stream_sha256=observed)), flush=True)


if __name__ == "__main__":
    main()
