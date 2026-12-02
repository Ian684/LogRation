"""Independent per-alert and per-witness differential verification."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

from evidence import ROOT
import oracle


def dump(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True, allow_nan=False)


def event(event_id, timestamp, group, **fields):
    return {"schema_version": 1, "event_id": event_id, "ts_ms": timestamp, "source": "sample",
            "event_type": "synthetic_event", "fields": dict(fields, group=group),
            "provenance": {"dataset_id": "synthetic-replay", "source_file_sha256": "a" * 64,
                           "record_index": event_id - 1, "raw_len_bytes": 23, "mapping_version": "v1"}}


def rule(name, predicate, **attrs):
    return dict(attrs, schema_version=1, rule_id=name, version=1, predicate=predicate)


def count(window, threshold):
    return {"type": "event_count", "window_ms": window, "threshold": threshold, "comparator": "gte"}


def policy(name, **attrs):
    return dict(attrs, schema_version=1, policy_id=name)


def generated(seed):
    rng = random.Random(seed)
    events = []
    ts = -5
    for key in range(1, rng.randint(6, 17)):
        ts += rng.choice((0, 1, 2, 3, 10))
        events.append(event(key, ts, rng.choice(("x", "y", 1, "1", None)),
                            match=rng.choice(("A", "B", "C")), host=rng.choice(("h0", "h1"))))
    rng.shuffle(events)
    rules = [
        rule("a", {"eq": ["fields.match", "A"]}),
        rule("b", {"eq": ["fields.match", "B"]}),
        rule("c", {"eq": ["fields.match", "C"]}),
        rule("count", {"in": ["fields.match", ["A", "B"]]}, group_by=["fields.group"],
             correlation=count(rng.choice((0, 2, 10, 30)), rng.choice((1, 2, 3, 8)))),
        rule("ordered", {"always": True}, group_by=["fields.group"],
             correlation={"type": "temporal_ordered", "window_ms": rng.choice((0, 4, 20, 30)),
                          "rule_ids": rng.choice((["a", "b"], ["a", "b", "c"]))}),
        rule("absence", {"exists": ["fields.host", False]}),
    ]
    policies = [
        policy("drop", filters=[{"action": "drop", "when": {"eq": ["fields.host", "h0"]}}]),
        policy("projection", projection={"remove_fields": rng.choice((["fields.host"], ["fields.group"],
                                                                       ["fields.match"]))}),
        policy("protected", filters=[{"action": "drop", "when": {"always": True}}],
               protected_constraints=[{"type": "event", "when": {"eq": ["fields.match", "B"]}}]),
        policy("unknown", filters=[{"action": "drop", "when": {"not": {"eq": ["fields.absent", 0]}}},
                                  {"action": "drop", "when": {"always": True}}]),
    ]
    return events, rules, policies


def check(binary, directory, case_id, events, rules, policies, expected=None):
    directory.mkdir()
    data_path, rule_path, policy_path = (directory / name for name in ("events.jsonl", "rules.json", "policies.json"))
    data_path.write_text("".join(dump(event) + "\n" for event in events), encoding="utf-8", newline="\n")
    rule_path.write_text(dump(rules), encoding="utf-8")
    policy_path.write_text(dump(policies), encoding="utf-8")
    baseline = policy("keep_all")
    case = {"case": case_id, "events": len(events), "rules": len(rules),
            "policy_count": len(policies) + 1, "input_sha256": sha256(data_path.read_bytes()).hexdigest()}
    outcomes = {}
    for item in [baseline, *policies]:
        outcomes[item["policy_id"]] = oracle.replay(events, rules, item)
    if expected is not None:
        observed = {key: [(item["key"]["trigger_event_id"], item["witness_ids"]) for item in result]
                    for key, result in outcomes.items()}
        if observed != expected:
            raise AssertionError(f"case {case_id}: independent oracle differs from hand calculation {observed}")
    for mode, nonce in (("scalar", str(len(events) or 1)), ("shared", "1")):
        out = directory / mode
        options = ["--scalar"] if mode == "scalar" else []
        command = [binary, "replay", "--dataset", data_path, "--rules", rule_path, "--policies",
                   policy_path, "--out", out, "--chunk-size", nonce, *options]
        finished = subprocess.run(command, capture_output=True, check=False)
        if finished.returncode:
            print(dump({"case": case, "input": [events, rules, policies],
                        "stderr": finished.stderr.decode(errors="replace")}))
            raise RuntimeError(f"case {case_id}: {mode} replay exit {finished.returncode}")
        actual = {name: [] for name in outcomes}
        for line in (out / "alerts.jsonl").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            alert = row["alert"]
            actual[row["policy_id"]].append({"key": alert["key"], "witness_ids": alert["witness_ids"]})
        if actual != outcomes:
            print(dump({"case": case, "mode": mode, "expected": outcomes, "actual": actual,
                        "input": [events, rules, policies]}))
            raise AssertionError(f"case {case_id}: per-alert or per-witness mismatch ({mode})")
        report = json.loads((out / "impacts.json").read_text(encoding="utf-8"))
        for item in report["policies"]:
            name = item["policy_id"]
            expected_keys = {dump(alert["key"]): alert["witness_ids"] for alert in outcomes[name]}
            baseline_keys = {dump(alert["key"]): alert["witness_ids"] for alert in outcomes["keep_all"]}
            observed = item["impact"]
            retained = baseline_keys.keys() & expected_keys.keys()
            assert observed["retained"] == len(retained)
            assert observed["retention"] == (len(retained) / len(baseline_keys) if baseline_keys else None)
            assert {dump(key) for key in observed["lost"]} == baseline_keys.keys() - expected_keys.keys()
            assert {dump(key) for key in observed["new"]} == expected_keys.keys() - baseline_keys.keys()
            assert {dump(item["key"]) for item in observed["witness_drift"]} == {
                key for key in retained if baseline_keys[key] != expected_keys[key]}
    print(dump(dict(case, mismatch=0, alert_counts={key: len(value) for key, value in outcomes.items()})))


def golden():
    events = [event(key, ts, group, match=match, a=a, b=b) for key, (ts, group, match, a, b) in enumerate(
        ((0, "u1", True, True, True), (500, "u2", True, True, True),
         (1000, "u1", True, True, False), (1000, "u1", False, True, True),
         (1001, "u1", True, False, True), (1001, "u1", True, True, True),
         (1500, "u2", True, True, True)), 1)]
    rules = [rule("logon", {"eq": ["fields.match", True]}, group_by=["fields.group"],
                  correlation=count(1000, 2))]
    policies = [policy(name, filters=[{"action": "drop", "when": {"eq": ["fields." + name, False]}}])
                for name in ("a", "b")]
    expected = {"keep_all": [(3, [1, 3]), (5, [3, 5]), (6, [5, 6]), (7, [2, 7])],
                "a": [(3, [1, 3]), (6, [3, 6]), (7, [2, 7])],
                "b": [(6, [5, 6]), (7, [2, 7])]}
    return events, rules, policies, expected


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=int, default=200)
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    subprocess.run(["cargo", "build", "--locked", "--offline", "-p", "logration"], cwd=ROOT, check=True)
    binary = ROOT / "target" / "debug" / ("logration.exe" if os.name == "nt" else "logration")
    with tempfile.TemporaryDirectory(prefix="replay-", dir=build) as temp:
        scratch = Path(temp)
        check(binary, scratch / "gold", "appendix-b", *golden())
        for seed in range(args.cases):
            check(binary, scratch / str(seed), seed, *generated(seed))
    print(dump({"seeded_cases": args.cases, "golden_cases": 1, "mismatches": 0}))


if __name__ == "__main__":
    main()
