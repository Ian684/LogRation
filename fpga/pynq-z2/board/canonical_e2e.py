"""Measure a frozen single-rule event_count replay on the Z2."""

import argparse
from collections import defaultdict, deque
import csv
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time

from oracle import apply_policy, predicate
import protocol
from run import digest, open_runtime, prepare_job, run


def compact(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, sort_keys=True).encode("utf-8")


def canonical_rows(path):
    with path.open(encoding="utf-8") as data:
        return sorted(map(json.loads, data), key=lambda row: (row["ts_ms"], row["event_id"]))


def replay_fpga(output, suite, runtime, reference_batches, search=None):
    data = Path(suite["provenance"].get("canonical_input", "held_out.jsonl"))
    rows = canonical_rows(data)
    rule, = json.loads(Path("rules.json").read_text(encoding="utf-8"))
    policies = [{"policy_id":"keep_all"}] + json.loads(Path("policies.json").read_text(encoding="utf-8"))
    job, = suite["jobs"]
    profile = suite["profile"]
    correlation = rule["correlation"]
    window, threshold = job["window_ms"], job["threshold"]
    if correlation["type"] != "event_count" or rule["group_by"] != ["fields.host"]:
        raise ValueError("benchmark requires a single event_count rule grouped by fields.host")
    if (correlation["window_ms"], correlation["threshold"], correlation["comparator"]) != (window, threshold, "gte"):
        raise ValueError("canonical rule does not match the frozen board job")
    groups = {key: index for index, key in enumerate(sorted({row["fields"]["host"] for row in rows}))}
    retained, costs = {}, {}
    bytes_by_projection = defaultdict(dict)
    matches = {row["event_id"]: (row["source"] == rule["source_scope"] and predicate(rule["predicate"], row) is True)
               for row in rows}
    for lane, policy in enumerate(policies):
        selected = apply_policy(rows, policy)
        projection = tuple(sorted(policy.get("projection", {}).get("remove_fields", [])))
        encoded_sizes = bytes_by_projection[projection]
        hot_bytes = 0
        for row in selected:
            tag, group = row["event_id"], row["fields"].get("host")
            try:
                hot_bytes += encoded_sizes[tag]
            except KeyError:
                size = len(compact(row)) + 1
                encoded_sizes[tag] = size
                hot_bytes += size
            if group is not None:
                matched = (row["source"] == rule["source_scope"] and predicate(rule["predicate"], row) is True
                           if projection else matches[tag])
                if matched != matches[tag]:
                    raise ValueError("the policy changes the hardware predicate")
                retained[tag] = retained.get(tag, 0) | 1 << lane
        costs[policy["policy_id"]] = [len(selected), hot_bytes]

    batches = []
    offset = 0
    previous, seen = None, set()
    for index, batch in enumerate(job["batches"]):
        selected = rows[offset:offset + batch["events"]]
        offset += len(selected)
        wire = b"".join(protocol.INPUT.pack(
            row["event_id"], row["ts_ms"], groups[row["fields"]["host"]] | int(matches[row["event_id"]]) << 32,
            retained[row["event_id"]]) for row in selected)
        wire_size, output_size = protocol.transfer_bounds(len(selected), profile["dma_length_width"])
        if len(wire) != wire_size or hashlib.sha256(wire).hexdigest() != batch["sha256"]:
            raise ValueError("canonical preprocessing differs from the frozen benchmark wire input")
        tags, previous = protocol.input_records(wire, profile["policies"], profile["groups"], job["active_mask"],
                                                previous, seen)
        expected = reference_batches[index][2]
        if len(expected) != output_size:
            raise ValueError("incorrect expected output length for canonical replay")
        batches.append((wire, tags, expected))
    if offset != len(rows):
        raise ValueError("the batch map did not cover the canonical input")
    actual = []
    run(Path("job-00"), dict(profile, **job), 10, runtime=runtime, batches=batches,
        retain_actual=False, output_buffers=actual)

    histories = defaultdict(lambda: deque(maxlen=threshold))
    alerts = {item["policy_id"]: {} for item in policies}
    masks = (record for block in actual for record in protocol.OUTPUT.iter_unpack(block))
    for row, (tag, hit_mask) in zip(rows, masks):
        if not matches[tag]:
            continue
        host, ts = row["fields"]["host"], row["ts_ms"]
        for lane, policy in enumerate(policies):
            if retained[tag] & (1 << lane):
                queue = histories[lane, host]
                queue.append((ts, tag))
                if hit_mask & (1 << lane):
                    if len(queue) != threshold or ts - queue[0][0] > window:
                        raise ValueError("FPGA hit has no valid host-side witness")
                    key = (rule["rule_id"], host, tag)
                    alerts[policy["policy_id"]][key] = [entry[1] for entry in queue]
    if search is None:
        write_report(output, alerts, costs)
    else:
        output.write_bytes(compact(pareto_from_alerts(alerts, costs, search)))


def pareto_from_alerts(alerts, costs, search):
    baseline = alerts["keep_all"].keys()
    points = []
    for mask in range(1 << len(search["actions"])):
        candidate = "candidate-{}".format(mask)
        kept = alerts[candidate].keys()
        retained, new = len(kept & baseline), len(kept - baseline)
        if retained * 10000 >= len(baseline) * search["min_retention_bps"] and new <= search["max_new"]:
            points.append((mask, costs[candidate][1], -retained, new))
    front = []
    for point in points:
        if any(other[1:] != point[1:] and all(a <= b for a, b in zip(other[1:], point[1:])) for other in points):
            continue
        mask, hot_bytes, negative_retained, new = point
        front.append([mask, hot_bytes, -negative_retained, new])
    return {"baseline":len(baseline), "evaluated":1 << len(search["actions"]), "pareto":sorted(front)}


def cpu_optimizer_report(directory, output):
    result = json.loads((directory / "pareto.json").read_text(encoding="utf-8"))["result"]
    if not result["optimum_proven"] or result["timed_out"]:
        raise ValueError("CPU optimizer did not finish exact enumeration")
    result = {"baseline":result["baseline"], "evaluated":result["evaluated"],
              "pareto":sorted([point["mask"], point["hot_bytes"], point["retained"], point["new_alerts"]]
                              for point in result["pareto"])}
    output.write_bytes(compact(result))


def write_report(out, alerts, costs):
    baseline = alerts["keep_all"]
    with out.open("xb") as stream:
        stream.write(b"{")
        for index, policy in enumerate(sorted(alerts)):
            selected = alerts[policy]
            shared = baseline.keys() & selected.keys()
            report = {"baseline":len(baseline), "retained":len(shared),
                      "lost":sorted(baseline.keys() - selected.keys()),
                      "new":sorted(selected.keys() - baseline.keys()),
                      "witness_drift":sorted(key for key in shared if baseline[key] != selected[key]),
                      "cost":costs[policy], "alerts":sorted(selected.items())}
            if index:
                stream.write(b",")
            stream.write(compact(policy) + b":")
            stream.write(compact(report))
        stream.write(b"}")


def cpu_report(directory, output):
    alerts = defaultdict(dict)
    with (directory / "alerts.jsonl").open(encoding="utf-8") as data:
        for row in map(json.loads, data):
            alert = row["alert"]
            key = alert["key"]
            identity = (key["rule_id"], key["group_key"][0], key["trigger_event_id"])
            if identity in alerts[row["policy_id"]]:
                raise ValueError("repeated CPU alert identity")
            alerts[row["policy_id"]][identity] = alert["witness_ids"]
    reports = json.loads((directory / "policy-cost.json").read_text(encoding="utf-8"))
    costs = {}
    for row in reports["policies"]:
        alerts.setdefault(row["policy_id"], {})
        costs[row["policy_id"]] = [row["kept_events"], row["hot_bytes"]]
    write_report(output, alerts, costs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorize-overlay", action="store_true", required=True)
    parser.add_argument("--cpu-timeout", type=int, default=120, help="Maximum wall seconds for one ARM replay")
    parser.add_argument("--show-progress", action="store_true", help="Write the active arm and round to stderr")
    args = parser.parse_args()
    if not 0 < args.cpu_timeout <= 3600:
        parser.error("--cpu-timeout must be between 1 and 3600 seconds")
    suite = json.loads(Path("suite.json").read_text(encoding="utf-8"))
    for entry, checksum in suite["provenance"]["input_sha256"].items():
        if digest(Path(entry)) != checksum:
            raise ValueError("canonical benchmark input differs from the frozen case")
    runtime = open_runtime(Path("."), suite["profile"])
    job, = suite["jobs"]
    reference_batches = prepare_job(Path("job-00"), dict(suite["profile"], **job))
    binary = str(Path("logration").resolve())
    dataset = suite["provenance"].get("canonical_input", "held_out.jsonl")
    search = None
    if suite["provenance"].get("optimizer", False):
        search = json.loads(Path("search.json").read_text(encoding="utf-8"))
    base = [binary, "optimize", "--dataset", dataset, "--rules", "rules.json", "--search", "search.json"] if search else [
        binary, "replay", "--dataset", dataset, "--rules", "rules.json", "--policies", "policies.json"]
    reference = None
    order = random.Random(242024)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("iteration", "backend", "elapsed_ns", "report_sha256"))
    work = Path(tempfile.mkdtemp(prefix="logration-e2e-", dir="."))
    measurements = suite["provenance"].get("canonical_measurements", 30)
    if measurements != 30 and not (measurements == 10 and job["events"] >= 100000 and search is None):
        raise ValueError("unexpected end-to-end repetition budget")
    for trial in range(measurements + 3):
        paths = ["cpu_optimizer", "fpga"] if search else ["cpu_scalar", "cpu_mixed", "fpga"]
        order.shuffle(paths)
        for backend in paths:
            directory = work / "{}-{}".format(trial, backend)
            output = directory.with_suffix(".json")
            if args.show_progress:
                print("trial {}/{} {}".format(trial + 1, measurements + 3, backend), file=sys.stderr, flush=True)
            start = time.perf_counter()
            if backend == "fpga":
                replay_fpga(output, suite, runtime, reference_batches, search=search)
                elapsed = time.perf_counter() - start
            else:
                flags = ["--scalar"] if backend == "cpu_scalar" else []
                subprocess.run(base + ["--out", str(directory)] + flags, check=True,
                               stdout=subprocess.DEVNULL, timeout=args.cpu_timeout)
                elapsed = time.perf_counter() - start
                if search:
                    cpu_optimizer_report(directory, output)
                else:
                    cpu_report(directory, output)
            checksum = digest(output)
            reference = checksum if reference is None else reference
            if checksum != reference:
                raise ValueError("full report differs between CPU and FPGA paths")
            if trial:
                output.unlink()
                if backend != "fpga":
                    shutil.rmtree(str(directory))
            if trial >= 3:
                writer.writerow((trial - 3, backend, int(elapsed * 1e9), checksum))
                sys.stdout.flush()


if __name__ == "__main__":
    main()
