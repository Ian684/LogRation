"""Summarize the complete paired CPU kernel samples without dropping any observations."""

import argparse
from collections import defaultdict
import csv
import json
from math import ceil
from pathlib import Path
import random
from statistics import median, fmean, stdev


def quantile(values, rank):
    return sorted(values)[ceil(rank * len(values)) - 1]


def summarize(path):
    cells = defaultdict(lambda: defaultdict(dict))
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["mismatch"] != "0" or row["threads"] != "1":
                raise ValueError("benchmark run contains a mismatch or differs in thread count")
            cell = cells[int(row["events"]), int(row["policies"])][row["backend"]]
            iteration = int(row["iteration"])
            if iteration in cell:
                raise ValueError("duplicate benchmark iteration")
            cell[iteration] = int(row["elapsed_ns"])
    if len(cells) not in (8, 18):
        raise ValueError("benchmark expected the eight-cell or eighteen-cell matrix")
    rng = random.Random(132024)
    for (events, policies), cell in sorted(cells.items()):
        if set(cell) != {"cpu_scalar", "cpu_shared", "cpu_optimized"}:
            raise ValueError("incomplete variants")
        scalar = cell["cpu_scalar"]
        for variant, raw in sorted(cell.items()):
            if set(raw) != set(scalar) or len(raw) != 30 or min(raw.values()) <= 0:
                raise ValueError("missing or invalid paired measurement")
            values = list(raw.values())
            ci = []
            indices = sorted(raw)
            for _ in range(2000):
                sample = rng.choices(indices, k=len(indices))
                ci.append(median(scalar[i] for i in sample) / median(raw[i] for i in sample))
            yield {"events":events,"policies":policies,"backend":variant,"n":len(raw),
                   "mean_ns":round(fmean(values),1),"sd_ns":round(stdev(values),1),
                   "p50_ns":median(values),"p95_ns":quantile(values,.95),"p99_ns":quantile(values,.99),
                   "iqr_ns":quantile(values,.75)-quantile(values,.25),
                   "events_per_second":round(events/(median(values)*1e-9)),
                   "scalar_over_variant":round(median(scalar.values())/median(values),3),
                   "paired_bootstrap_95pct": [round(quantile(ci,.025),3),round(quantile(ci,.975),3)]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    for row in summarize(args.csv):
        print(json.dumps(row))
