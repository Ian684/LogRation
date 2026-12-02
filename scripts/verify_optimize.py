"""Check exact Pareto sets and minimized witnesses against brute force."""

from hashlib import sha256
from itertools import combinations, product
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile
from time import perf_counter_ns

from evidence import ROOT
from verify_replay import dump, event, generated, golden, policy
import oracle


def key(alert):
    return dump(alert["key"])


def write(path, value):
    path.write_text(dump(value), encoding="utf-8")


def invoke(binary, command, **args):
    argv = [str(binary), command]
    for name, value in args.items():
        argv.extend(["--" + name.replace("_", "-"), str(value)])
    finished = subprocess.run(argv, capture_output=True, check=False)
    if finished.returncode:
        raise RuntimeError(f"{command} exit {finished.returncode}: {finished.stderr.decode(errors='replace')}")
    return json.loads(finished.stdout)


def canonical_bytes(events):
    fields = ("schema_version", "event_id", "ts_ms", "source", "event_type", "fields", "provenance")
    provenance = ("dataset_id", "source_file_sha256", "record_index", "raw_len_bytes", "mapping_version")
    total = 0
    for event in events:
        wire = {name: event[name] for name in fields}
        wire["fields"] = dict(sorted(wire["fields"].items()))
        wire["provenance"] = {name: wire["provenance"][name] for name in provenance}
        total += len(json.dumps(wire, separators=(",", ":"), ensure_ascii=False).encode("utf-8")) + 1
    return total


def exact(binary, folder, seed):
    events, rules, _ = generated(seed + 1000)
    arguments = {
        "actions": [{"type": "remove_field", "value": field}
                    for field in ("fields.host", "fields.group", "fields.match")]
                   + [{"type": "drop_event_type", "value": "synthetic_event"}],
        "min_retention_bps": [0, 5000, 9000, 10000][seed % 4],
        "max_new": [0, 3, 40][seed % 3], "max_evaluations": 32, "timeout_ms": 15000,
    }
    paths = prepare(folder, events, rules)
    search = folder / "search.json"
    write(search, arguments)
    actual = invoke(binary, "optimize", **paths, search=search, out=folder / "exact")["result"]
    base = {key(item) for item in oracle.replay(events, rules, policy("keep_all"))}
    points = []
    for bits in product((0, 1), repeat=4):
        mask = sum(bit << at for at, bit in enumerate(bits))
        compiled = policy("candidate", projection={"remove_fields": [
            item["value"] for bit, item in zip(bits[:3], arguments["actions"]) if bit]},
            filters=[{"action": "drop", "when": {"eq": ["event_type", "synthetic_event"]}}] if bits[3] else [])
        actual_keys = {key(item) for item in oracle.replay(events, rules, compiled)}
        retained = len(base & actual_keys)
        new = len(actual_keys - base)
        minimum = arguments["min_retention_bps"]
        if (base or not minimum) and retained * 10000 >= len(base) * minimum and new <= arguments["max_new"]:
            size = canonical_bytes(oracle.apply_policy(events, compiled))
            points.append((mask, size, -retained, new))
    expected = {point for point in points if not any(
        all(a <= b for a, b in zip(other[1:], point[1:])) and other[1:] != point[1:] for other in points)}
    observed = {(p["mask"], p["hot_bytes"], -p["retained"], p["new_alerts"]) for p in actual["pareto"]}
    if observed != expected or not actual["optimum_proven"] or actual["evaluated"] != 16:
        print(dump({"seed": seed, "expected": sorted(expected), "actual": actual, "events": events, "rules": rules}))
        raise AssertionError(f"Pareto mismatch at seed {seed}")
    print(dump({"seed": seed, "evaluations": actual["evaluated"], "pareto": sorted(observed)}))


def prepare(folder, events, rules):
    folder.mkdir()
    data = folder / "events.jsonl"
    data.write_text("".join(dump(item) + "\n" for item in events), encoding="utf-8")
    rule_path = folder / "rules.json"
    write(rule_path, rules)
    return {"dataset": data, "rules": rule_path}


def minimal(binary, folder, seed):
    events, rules, policies, _ = golden()
    events += [event(i, 200 + seed, "other", match=False, a=True, b=True) for i in range(8, 11)]
    events = [dict(item, ts_ms=item["ts_ms"] + seed * 2000) for item in events]
    chosen = policies[seed % 2]
    desired_key = {"rule_id": "logon", "group_key": ["u1"], "trigger_event_id": 5 if seed % 2 == 0 else 3}
    paths = prepare(folder, events, rules)
    policy_path = folder / "policy.json"
    write(policy_path, chosen)
    out = folder / "witness"
    invoke(binary, "explain", **paths, policy=policy_path, rule="logon", alert_key=dump(desired_key), out=out)
    receipt = out / "witness.json"
    document = json.loads(receipt.read_text())
    source = document["events"]

    def lost(rows):
        before = {key(item) for item in oracle.replay(rows, rules, policy("keep_all"))}
        after = {key(item) for item in oracle.replay(rows, rules, chosen)}
        return dump(desired_key) in before - after

    assert document["one_minimal"] and document["global_minimal"] and lost(source)
    assert all(not lost(source[:i] + source[i + 1:]) for i in range(len(source)))
    assert all(not lost(rows) for size in range(len(source)) for rows in combinations(events, size))
    assert invoke(binary, "reproduce", witness=receipt)["reproduced"]
    print(dump({"witness_seed": seed, "ids": [item["event_id"] for item in source],
                "witness_sha256": sha256(receipt.read_bytes()).hexdigest(), "independent_minimal": True}))


def larger(binary, folder, seed):
    control = random.Random(seed)
    names = ["group", "match", *[f"detail_{i}" for i in range(14)]]
    events, rules, _ = generated(seed + 2000)
    for index, item in enumerate(events):
        for field, name in enumerate(names[2:]):
            if (index + field + 1) % (2 + field % 3):
                item["fields"][name] = "x" * (1 + control.randrange(120))
    paths = prepare(folder, events, rules)
    actions = [{"type":"remove_field","value":f"fields.{name}"} for name in names]
    def rank(i):
        return -sum(len(dump(item["fields"][names[i]])) for item in events if names[i] in item["fields"])

    budget = 64
    base = {key(item) for item in oracle.replay(events, rules, policy("keep_all"))}
    baseline_bytes = canonical_bytes(events)
    def score(mask):
        candidate = policy("baseline-harness", projection={"remove_fields": [
            actions[index]["value"] for index in range(len(names)) if mask & 1 << index]})
        after = {key(item) for item in oracle.replay(events, rules, candidate)}
        holds = base <= after and len(after - base) == 0
        return {"mask":mask,"hot_bytes":canonical_bytes(oracle.apply_policy(events, candidate)),
                "retained":len(base & after),"new":len(after - base),"feasible":holds}

    frequent = sorted(range(len(names)), key=rank)
    independent = sorted(range(len(names)), key=lambda index:(index < 2, index))
    def greedy_rank(order):
        prefixes = [0]
        for index in order:
            prefixes.append(prefixes[-1] | 1 << index)
        expanded = dict.fromkeys([*prefixes, *(mask ^ 1 << index for mask in prefixes for index in order)])
        return list(expanded)[:budget]

    streams = {"random":control.sample(range(1 << len(names)), budget),
               "frequency":greedy_rank(frequent), "dependency":greedy_rank(independent)}
    for label, masks in streams.items():
        start = perf_counter_ns()
        evaluated = [score(mask) for mask in masks]
        best = min((item["hot_bytes"] for item in evaluated if item["feasible"]), default=None)
        print(dump({"larger_seed":seed,"backend":label,"budget":budget,"evaluations":evaluated,
                    "best_hot_bytes":best,"baseline_hot_bytes":baseline_bytes,
                    "elapsed_ns":perf_counter_ns()-start,"runtime_scope":"Python reference harness"}))
    for width in (1,8):
        search = folder / f"search-{width}.json"
        write(search, {"actions":actions,"min_retention_bps":10000,"max_new":0,
                       "max_evaluations":budget,"timeout_ms":15000,"beam_width":width})
        start = perf_counter_ns()
        result = invoke(binary,"optimize",**paths,search=search,out=folder/f"width-{width}")["result"]
        elapsed = perf_counter_ns()-start
        assert not result["optimum_proven"] and result["evaluated"] <= budget
        assert all(score(plan["mask"])["feasible"] for plan in result["pareto"])
        print(dump({"larger_seed":seed,"backend":result["algorithm"],"budget":budget,
                    "baseline_hot_bytes":baseline_bytes,"result":result,"elapsed_ns":elapsed,
                    "runtime_scope":"Rust CLI including startup and outputs"}))


def main():
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    subprocess.run(["cargo", "build", "--locked", "--offline", "-p", "logration"], cwd=ROOT, check=True)
    binary = ROOT / "target" / "debug" / ("logration.exe" if os.name == "nt" else "logration")
    with tempfile.TemporaryDirectory(prefix="optimize-", dir=build) as temp:
        scratch = Path(temp)
        for seed in range(50):
            exact(binary, scratch / f"exact-{seed}", seed)
        for seed in range(20):
            minimal(binary, scratch / f"minimal-{seed}", seed)
        for seed in range(4):
            larger(binary, scratch / f"larger-{seed}", seed)
    print(dump({"exact_cases":50,"witness_cases":20,"larger_cases":4,"mismatches":0}))


if __name__ == "__main__":
    main()
