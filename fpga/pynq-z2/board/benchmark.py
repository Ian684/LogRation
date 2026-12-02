"""Measure warm FPGA jobs on the same prepared wire inputs as the CPU runner."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import random
import subprocess
import sys
import time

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


def measure_trials(writer, order, paths, measurements=30):
    for repetition in range(measurements + 3):
        order.shuffle(paths)
        for measure in paths:
            rows = measure(repetition)
            if repetition >= 3:
                writer.writerows((row[0] - 3, *row[1:]) for row in rows)
                sys.stdout.flush()


def check_cpu_output(raw, repetition, case, events, policies, passes):
    records = list(csv.DictReader(raw.splitlines()))
    if len(records) != 6 or any(int(row["iteration"]) != repetition or int(row["threads"]) != 1
                               or int(row["events"]) != events or int(row["policies"]) != policies
                               for row in records):
        raise ValueError("CPU benchmark samples disagree with the frozen case")
    return [(repetition, case, row["backend"], row["boundary"], events, policies, "", "", passes, "",
             int(row["elapsed_ns"])) for row in records]


def merge_tile(merged, raw, start_lane):
    import numpy as np
    cursor = 0
    for wire in raw:
        records = np.frombuffer(wire, dtype="<u8").reshape((-1, 2))
        selected = merged[cursor:cursor + len(records)]
        cursor += len(records)
        tags, mask = records[:, 0], records[:, 1]
        baseline, bits = mask & np.uint64(1), mask >> np.uint64(1)
        if start_lane == 1:
            selected[:, 0] = tags
            selected[:, 1] = baseline
        elif not np.array_equal(selected[:, 0], tags) or not np.array_equal(selected[:, 1] & np.uint64(1), baseline):
            raise ValueError("FPGA tile disagrees on IDs or baseline")
        if start_lane < 64:
            selected[:, 1] |= bits << np.uint64(start_lane)
            selected[:, 2] |= bits >> np.uint64(64 - start_lane)
        else:
            selected[:, 2] |= bits << np.uint64(start_lane - 64)
    if cursor != len(merged):
        raise ValueError("FPGA tile has an incomplete output stream")


def measure_wide(suite, runtime, writer, order):
    import numpy as np
    profile, provenance = suite["profile"], suite["provenance"]
    case, count = provenance["case"], provenance["logical_events"]
    policies = provenance["logical_policies"]
    tile_specs = provenance["tiles"]
    passes = len(tile_specs)
    cpu = [str(Path("board_cpu_bench").resolve()), "wide", str(profile["groups"]),
           str(suite["jobs"][0]["threshold"]), str(suite["jobs"][0]["window_ms"])]
    parts, files = [], []
    for index, (job, tile) in enumerate(zip(suite["jobs"], tile_specs)):
        directory = Path("job-{:02d}".format(index))
        config = dict(profile, **job)
        parts.append((directory, config, tile["first"]))
        command = cpu_command(directory, profile, job, prepare_job(directory, config))
        files.extend([str(tile["first"]), str(tile["count"]), *command[-2:]])

    def measure_fpga(repetition):
        merged = np.zeros((count, 3), dtype="<u8")
        cycles, elapsed = 0, 0
        for directory, config, first in parts:
            output = []
            measurement = run(directory, config, 10, runtime=runtime, retain_actual=False, output_buffers=output)
            clock = measurement["clock_mhz"]
            cycles += measurement["batches"][-1]["cycles_total"]
            elapsed += measurement["prepared_wire_ns"]
            started = time.perf_counter()
            merge_tile(merged, output, first)
            elapsed += round((time.perf_counter() - started) * 1e9)
        if sha256(memoryview(merged)).hexdigest() != provenance["merged_sha256"]:
            raise ValueError("merged FPGA benchmark output differs from the frozen masks")
        return [(repetition, case, "fpga", boundary, count, policies, clock, profile["build_id"], passes, cycles, ns)
                for boundary, ns in (("kernel", round(cycles * 1000 / clock)), ("prepared_wire", elapsed))]

    def measure_cpu(repetition):
        raw = subprocess.check_output(cpu + [str(repetition)] + files, universal_newlines=True, timeout=600)
        return check_cpu_output(raw, repetition, case, count, policies, passes)

    measure_trials(writer, order, [measure_fpga, measure_cpu], provenance.get("measurements", 30))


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
    if suite.get("provenance", {}).get("wide_benchmark"):
        measure_wide(suite, runtime, writer, order)
        return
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
            return check_cpu_output(raw, repetition, job["case"], job["events"], policies, 1)

        measure_trials(writer, order, [measure_fpga, measure_cpu])


if __name__ == "__main__":
    main()
