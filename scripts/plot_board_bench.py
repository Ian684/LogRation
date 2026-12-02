"""Plot verified paired median ratios and their bootstrap intervals."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter


def case_label(case):
    if case == "loghub-openssh-v8-held-out":
        return "OpenSSH held-out · 10,000 events · 9 policies"
    _, shape, count, width = case.split("-")
    return f"Synthetic {shape} · {int(count):,} events · {width[1:]} policies"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("summaries", type=Path, nargs="+")
    args = parser.parse_args()
    entries = [entry for summary in args.summaries for entry in json.loads(summary.read_bytes())["results"]]
    cases = list(dict.fromkeys(row["case"] for row in entries))
    labels = {"kernel":("FPGA kernel cycles", "#005a87", "o"),
              "prepared_wire":("Prepared wire, including DMA", "#a25017", "s"),
              "canonical_to_report":("Canonical input to report", "#375f38", "D")}
    if len({(row["case"], row["boundary"]) for row in entries}) != len(entries):
        raise ValueError("duplicate plotted case and boundary")
    figure, axes = plt.subplots(figsize=(8.8, 2.05 + 0.52 * len(cases)), layout="constrained")
    axes.axvline(1, color="#394953", linewidth=1, linestyle="--")
    for (boundary, (label, color, marker)), offset in zip(labels.items(), (-0.15, 0.02, 0.19)):
        selected = [entry for entry in entries if entry["boundary"] == boundary]
        if not selected:
            continue
        positions = [cases.index(row["case"]) + offset for row in selected]
        estimates = [row["speedup"] for row in selected]
        lows, highs = zip(*(row["paired_bootstrap_95"] for row in selected))
        for position, low, high in zip(positions, lows, highs):
            axes.hlines(position, low, high, color=color, linewidth=1.6)
        axes.scatter(estimates, positions, color=color, marker=marker, s=37, label=label, zorder=3)
    axes.set_yticks(range(len(cases)), [case_label(case) for case in cases])
    axes.invert_yaxis()
    axes.set_xscale("log")
    left, right = axes.get_xlim()
    axes.set_xticks([tick for tick in (0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 50) if left <= tick <= right])
    axes.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}×"))
    axes.set_xlabel("Fastest ARM median time / FPGA median time")
    axes.set_title("PYNQ-Z2 paired replay timings", loc="left", fontweight="bold")
    axes.grid(axis="x", alpha=0.18)
    axes.spines[["top", "right", "left"]].set_visible(False)
    axes.legend(loc="upper center", bbox_to_anchor=(0.5, -0.25), ncols=2, frameon=False)
    figure.savefig(args.out, dpi=180)


if __name__ == "__main__":
    main()
