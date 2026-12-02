"""Measure warm FPGA jobs on the same prepared wire inputs as the CPU runner."""

import argparse
import csv
import json
from pathlib import Path
import random
import subprocess
import sys

from run import open_runtime, prepare_job, run


def cpu_command(directory, profile, job, batches):
    input_path = directory / "wire.bin"
    expected_path = directory / "reference.bin"
    with input_path.open("xb") as source, expected_path.open("xb") as expected:
        for wire, _, output in batches:
            source.write(wire)
            expected.write(output)
    return [str(Path("board_cpu_bench").resolve()), *map(str, (
        profile["policies"], profile["groups"], job["threshold"], job["window_ms"],
        job["active_mask"], input_path, expected_path))]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorize-overlay", action="store_true", required=True)
    args = parser.parse_args()
    suite = json.loads(Path("suite.json").read_text(encoding="utf-8"))
    profile = suite["profile"]
    runtime = open_runtime(Path("."), profile)
    order = random.Random(242024)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("iteration", "case", "backend", "boundary", "events", "policies", "clock_mhz",
                     "build_id", "passes", "cycles_total", "elapsed_ns"))
    for index, job in enumerate(suite["jobs"]):
        directory = Path("job-{:02d}".format(index))
        configuration = dict(profile, **job)
        batches = prepare_job(directory, configuration)
        cpu = cpu_command(directory, profile, job, batches)
        policies = bin(job["active_mask"]).count("1")

        def measure_fpga(repetition):
            measured = run(directory, configuration, 10, runtime=runtime, batches=batches, retain_actual=False)
            cycles = measured["batches"][-1]["cycles_total"]
            clock = measured["clock_mhz"]
            return [(repetition, job["case"], "fpga", boundary, measured["events"], policies, clock,
                     measured["build_id"], 1, cycles, elapsed)
                    for boundary, elapsed in (("kernel", round(cycles * 1000 / clock)),
                                              ("prepared_wire", measured["prepared_wire_ns"]))]

        def measure_cpu(repetition):
            raw = subprocess.check_output(cpu + [str(repetition)], universal_newlines=True, timeout=120)
            records = list(csv.DictReader(raw.splitlines()))
            if len(records) != 6 or any(int(row["iteration"]) != repetition or int(row["threads"]) != 1
                                       or int(row["events"]) != job["events"] or int(row["policies"]) != policies
                                       for row in records):
                raise ValueError("CPU benchmark samples disagree with the frozen case")
            return [(repetition, job["case"], row["backend"], row["boundary"], job["events"], policies,
                     "", "", 1, "", int(row["elapsed_ns"])) for row in records]

        for repetition in range(33):
            paths = [measure_fpga, measure_cpu]
            order.shuffle(paths)
            for measure in paths:
                rows = measure(repetition)
                if repetition >= 3:
                    writer.writerows((row[0] - 3, *row[1:]) for row in rows)
                    sys.stdout.flush()


if __name__ == "__main__":
    main()
