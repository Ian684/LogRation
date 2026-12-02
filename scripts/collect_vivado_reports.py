"""Read available Vivado report values while keeping unknown fields explicit."""

import argparse
import json
from pathlib import Path
import re


def collect(directory):
    out = dict.fromkeys(("setup_wns_ns", "hold_whs_ns", "tns_ns", "ths_ns",
                         "setup_failing_endpoints", "hold_failing_endpoints",
                         "lut", "ff", "bram_tiles", "dsp", "critical_drc", "error_drc",
                         "unconstrained_endpoints", "no_clock_pins"))
    def read(name):
        path = directory / name
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    for line in read("timing_summary.tsv").splitlines():
        fields = line.split("\t")
        if len(fields) == 2 and fields[0] in {"setup_wns_ns", "hold_whs_ns"}:
            out[fields[0]] = float(fields[1])
    lines = read("timing.rpt").splitlines()
    checks = {"unconstrained_internal_endpoints":"unconstrained_endpoints", "no_clock":"no_clock_pins"}
    for i, header in enumerate(lines):
        checked = re.fullmatch(r"\s*\d+\. checking ([a-z_]+) \((\d+)\)\s*", header)
        if checked and checked[1] in checks:
            out[checks[checked[1]]] = int(checked[2])
        if "WNS(ns)" in header and "WHS(ns)" in header and "Failing Endpoints" in header:
            for line in lines[i+1:i+5]:
                cells = line.split()
                if len(cells) >= 8 and all(re.fullmatch(r"-?\d+(?:\.\d+)?", cell) for cell in cells[:8]):
                    out.update(setup_wns_ns=float(cells[0]), tns_ns=float(cells[1]),
                               setup_failing_endpoints=int(cells[2]), hold_whs_ns=float(cells[4]),
                               ths_ns=float(cells[5]), hold_failing_endpoints=int(cells[6]))
                    break
    names = {"Slice LUTs":"lut", "Slice Registers":"ff", "Block RAM Tile":"bram_tiles", "DSPs":"dsp"}
    utilization = read("utilization.rpt")
    titles = None
    for line in utilization.splitlines():
        columns = [cell.strip() for cell in line.split("|")[1:-1]]
        if "Module" in columns and "Total LUTs" in columns:
            titles = columns
        if titles and len(columns) == len(titles) and columns[titles.index("Module")] == "(top)":
            numeric = {name:int(value) for name, cell in zip(titles, columns)
                       if (value := cell.replace(",", "")).isascii() and value.isdecimal()}
            out.update(lut=numeric.get("Total LUTs"), ff=numeric.get("FFs"), dsp=numeric.get("DSP Blocks"))
            if "RAMB36" in numeric and "RAMB18" in numeric:
                out["bram_tiles"] = numeric["RAMB36"] + numeric["RAMB18"] / 2
        if len(columns) >= 2 and columns[0].rstrip("*") in names:
            try:
                out[names[columns[0].rstrip("*")]] = float(columns[1].replace(",", ""))
            except ValueError:
                pass
    report = read("drc.rpt")
    totals = re.search(r"Critical Warnings\s*:\s*(\d+)", report, re.I)
    if totals:
        out["critical_drc"] = int(totals.group(1))
    summary = re.search(r"Violations found:\s*(\d+)", report, re.I)
    rows = re.findall(r"(?m)^\|\s*[^|]+\|\s*(Critical Warning|Error|Warning|Advisory)\s*\|[^|]+\|\s*(\d+)\s*\|$", report)
    if summary and int(summary[1]) == sum(int(count) for _, count in rows):
        for field, severity in (("critical_drc", "Critical Warning"), ("error_drc", "Error")):
            out[field] = sum(int(count) for level, count in rows if level == severity)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(collect(parser.parse_args().directory), indent=2))
