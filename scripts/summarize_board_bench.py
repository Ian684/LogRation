"""Verify paired FPGA/ARM samples and summarize each measured boundary."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import random
import re
from statistics import median, quantiles
from zipfile import ZipFile

from evidence import digest
from verify_board_receipt import require, verify_receipt

BACKENDS = ("cpu_scalar", "cpu_shared", "cpu_optimized", "fpga")
BOUNDARIES = ("kernel", "prepared_wire")
ITERATIONS = 30


def summarize(arm, fpga):
    rng = random.Random(132024)
    count = len(arm)
    ratios = []
    for _ in range(2000):
        indices = rng.choices(range(count), k=count)
        ratios.append(median(arm[i] for i in indices) / median(fpga[i] for i in indices))
    interval = quantiles(ratios, n=40, method="inclusive")
    return {"speedup":median(arm) / median(fpga), "paired_bootstrap_95":[interval[0], interval[-1]]}


def describe(times, events):
    ordered = sorted(times)
    q1, _, q3 = quantiles(times, n=4, method="inclusive")
    return {"median_ns":median(times), "p95_ns":ordered[ceil(len(times) * 0.95) - 1],
            "p99_ns":ordered[ceil(len(times) * 0.99) - 1], "iqr_ns":q3 - q1,
            "events_per_second":events * 1e9 / median(times)}


def summarize_e2e(raw, job, build_id, optimizer=False, iterations=ITERATIONS):
    backends = ("cpu_optimizer", "fpga") if optimizer else ("cpu_scalar", "cpu_mixed", "fpga")
    series = {name: {} for name in backends}
    hashes = set()
    for row in csv.DictReader(raw.splitlines()):
        repetition, duration = int(row["iteration"]), int(row["elapsed_ns"])
        group = series[row["backend"]]
        require(repetition not in group and duration > 0, "duplicate or invalid end-to-end sample")
        require(re.fullmatch(r"[0-9a-f]{64}", row["report_sha256"]), "invalid replay report hash")
        hashes.add(row["report_sha256"])
        group[repetition] = duration
    require(len(hashes) == 1, "the end-to-end reports differ across trials")
    for group in series.values():
        require(set(group) == set(range(iterations)), "missing or unpaired end-to-end samples")
    samples = {name: [group[i] for i in range(iterations)] for name, group in series.items()}
    fastest = min(backends[:-1], key=lambda backend: median(samples[backend]))
    result = {"case":job["case"], "boundary":"exact_optimizer" if optimizer else "canonical_to_report",
              "fastest_arm":fastest,
              "measurements":iterations, "report_sha256":hashes.pop(),
              "timings":{name:describe(times, job["events"]) for name, times in samples.items()},
              **summarize(samples[fastest], samples["fpga"])}
    return {"raw_csv_sha256":sha256(raw.encode()).hexdigest(), "samples":sum(map(len, series.values())),
            "build_id":build_id, "results":[result]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--end-to-end", action="store_true")
    args = parser.parse_args()
    verified = verify_receipt(args.bundle, args.receipt)
    report = json.loads(args.receipt.read_bytes())
    require(report["exit_code"] == report["benchmark_exit_code"] == 0, "board or benchmark driver failed")
    require(digest(args.bundle) == report["archive_sha256"], "benchmark bundle hash mismatch")
    with ZipFile(args.bundle) as archive:
        suite = json.loads(archive.read("suite.json"))
    profile = suite["profile"]
    provenance = suite.get("provenance", {})
    if provenance.get("wide_benchmark"):
        workloads = {provenance["case"]: {"events":provenance["logical_events"],
                                          "policies":provenance["logical_policies"],
                                          "passes":len(provenance["tiles"])}}
    else:
        workloads = {job["case"]: dict(job, policies=job["active_mask"].bit_count(), passes=1)
                     for job in suite["jobs"]}
    raw = report["benchmark_stdout"]
    if args.end_to_end:
        job, = workloads.values()
        iterations = provenance.get("canonical_measurements", ITERATIONS)
        optimizer = provenance.get("optimizer", False)
        require(iterations == ITERATIONS or (iterations == 10 and job["events"] >= 100000 and not optimizer),
                "unexpected end-to-end repetition budget")
        result = summarize_e2e(raw, job, profile["build_id"], optimizer, iterations=iterations)
        print(json.dumps(dict(result, verified_records=verified["verified_records"],
                              receipt_sha256=verified["raw_sha256"])))
        return
    series = defaultdict(dict)
    iterations = provenance.get("measurements", ITERATIONS)
    require(iterations == ITERATIONS or (iterations == 10 and provenance.get("wide_benchmark")
                                         and provenance["logical_events"] == 1_000_000),
            "unexpected number of measured trials")
    for row in csv.DictReader(raw.splitlines()):
        case, backend, boundary = (row[name] for name in ("case", "backend", "boundary"))
        require(backend in BACKENDS and boundary in BOUNDARIES, "unexpected benchmark arm or boundary")
        job = workloads[case]
        require(int(row["events"]) == job["events"] and int(row["policies"]) == job["policies"],
                "measurement shape differs from the frozen workload")
        require(int(row["passes"]) == job["passes"], "unexpected number of physical policy passes")
        repetition, duration = int(row["iteration"]), int(row["elapsed_ns"])
        group = series[case, backend, boundary]
        require(repetition not in group and duration > 0, "duplicate sample or nonpositive duration")
        if backend == "fpga":
            clock, cycles = float(row["clock_mhz"]), int(row["cycles_total"])
            require(abs(clock - profile["clock_mhz"]) <= 0.5 and cycles > 0
                    and row["build_id"] == profile["build_id"], "invalid FPGA measurement identity")
            if boundary == "kernel":
                require(duration == round(cycles * 1000 / clock), "kernel duration disagrees with FPGA cycles")
        group[repetition] = duration
    summaries = []
    breakdown = []
    for case, job in workloads.items():
        for boundary in BOUNDARIES:
            samples = {}
            for backend in BACKENDS:
                group = series[case, backend, boundary]
                require(set(group) == set(range(iterations)), "missing or unpaired benchmark samples")
                samples[backend] = [group[i] for i in range(iterations)]
            fastest = min(BACKENDS[:-1], key=lambda backend: median(samples[backend]))
            summaries.append({"case":case, "boundary":boundary, "fastest_arm":fastest, "measurements":iterations,
                              "timings":{name:describe(times, job["events"]) for name, times in samples.items()},
                              **summarize(samples[fastest], samples["fpga"])})
        kernel = series[case, "fpga", "kernel"]
        wire = series[case, "fpga", "prepared_wire"]
        require(all(0 < kernel[i] <= wire[i] for i in range(iterations)), "FPGA boundaries do not nest")
        breakdown.append({"case":case, "outside_batch_median_ns":median(wire[i] - kernel[i] for i in range(iterations)),
                          "batch_fraction_median":median(kernel[i] / wire[i] for i in range(iterations))})
    print(json.dumps({"raw_csv_sha256":sha256(raw.encode()).hexdigest(), "samples":sum(map(len, series.values())),
                      "verified_records":verified["verified_records"], "receipt_sha256":verified["raw_sha256"],
                      "build_id":profile["build_id"], "results":summaries, "fpga_breakdown":breakdown}))


if __name__ == "__main__":
    main()
