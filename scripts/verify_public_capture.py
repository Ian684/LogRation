"""Check the pinned Splunk capture against an independent normalizer and replay it."""

import json
import os
from pathlib import Path
import subprocess
import tempfile

from convert_windows_xml import convert
from evidence import ROOT
import oracle
from verify_ingest import expected
from verify_optimize import canonical_bytes, key
from verify_replay import policy as make_policy


def main():
    source = ROOT / "datasets/cache/windows-xml.log"
    entry = json.loads((ROOT / "datasets/manifests/splunk-auth-candidate.json").read_text(encoding="utf-8"))
    wire, conversion = convert(source.read_bytes())
    assert conversion["source_sha256"] == entry["expected_sha256"]
    subprocess.run(["cargo", "build", "--locked", "--offline", "-p", "logration"], cwd=ROOT, check=True)
    binary = ROOT / "target/debug" / ("logration.exe" if os.name == "nt" else "logration")
    work = Path(tempfile.mkdtemp(prefix="public-capture-", dir=ROOT / "build"))
    print(json.dumps({"local_artifacts": work.relative_to(ROOT).as_posix(), "conversion": conversion}))

    def write(name, value):
        path = work / name
        path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
        return path

    def cli(*args):
        result = subprocess.run([binary, *map(str, args)], cwd=ROOT, capture_output=True, check=True)
        return json.loads(result.stdout)

    (work / "events.jsonl").write_bytes(wire)
    manifest = write("manifest.json", {"schema_version": 1, "dataset_id": "splunk-account-lockout-v1",
        "files": [{"path": "events.jsonl", "mapping": "windows_json_v1", "sha256": conversion["output_sha256"]}]})
    normalized = work / "normalized.jsonl"
    report = cli("normalize", manifest, "--out", normalized)
    reference, raw_bytes = expected(manifest)
    assert [json.loads(line) for line in normalized.read_bytes().splitlines()] == reference
    assert report["stats"]["raw_bytes"] == raw_bytes
    assert report["stats"]["accepted"] == conversion["selected_events"]
    repeat = work / "repeat.jsonl"
    cli("normalize", manifest, "--out", repeat)
    assert repeat.read_bytes() == normalized.read_bytes()
    rule_set = [{"schema_version": 1, "rule_id": "domain_policy_change_count", "version": 1,
        "source_scope": "windows_security", "predicate": {"eq": ["event_type", "event_4739"]},
        "group_by": ["fields.host"],
        "correlation": {"type": "event_count", "threshold": 2, "window_ms": 86400000, "comparator": "gte"}}]
    rules = write("rules.json", rule_set)
    policies = [{"schema_version": 1, "policy_id": name, "projection": {"remove_fields": fields}}
        for name, fields in (("copy", []), ("project-subject", ["fields.SubjectUserName"]),
                            ("project-host", ["fields.host"]), ("project-domain", ["fields.DomainName"]))]
    drop = {"action": "drop", "when": {"eq": ["event_type", "event_4739"]}}
    policies.extend([
        {"schema_version": 1, "policy_id": "drop-policy-changes", "filters": [drop]},
        {"schema_version": 1, "policy_id": "drop-logons", "filters": [{"action": "drop", "when": {"eq": ["event_type", "logon_failed"]}}]},
        {"schema_version": 1, "policy_id": "protect-policy-changes", "filters": [drop],
         "protected_constraints": [{"type": "event", "when": drop["when"]}]},
        {"schema_version": 1, "policy_id": "project-privileges", "projection": {"remove_fields": ["fields.PrivilegeList"]}},
    ])
    policy_file = write("policies.json", policies)
    run = work / "replay"
    cli("replay", "--dataset", manifest, "--rules", rules, "--policies", policy_file, "--out", run)
    impact = json.loads((run / "impacts.json").read_text(encoding="utf-8"))
    cost = json.loads((run / "policy-cost.json").read_text(encoding="utf-8"))
    alerts = [json.loads(line) for line in (run / "alerts.jsonl").read_bytes().splitlines()]
    baseline = make_policy("keep_all")

    def alert_keys(events, policy):
        return {key(alert) for alert in oracle.replay(events, rule_set, policy)}

    for candidate, size in zip([baseline, *policies], cost["policies"], strict=True):
        name = candidate["policy_id"]
        expected_alerts = {key(alert): alert["witness_ids"]
                           for alert in oracle.replay(reference, rule_set, candidate)}
        actual_alerts = {key(row["alert"]): row["alert"]["witness_ids"]
                         for row in alerts if row["policy_id"] == name}
        assert actual_alerts == expected_alerts, name
        assert size["policy_id"] == name
        assert size["hot_bytes"] == canonical_bytes(oracle.apply_policy(reference, candidate)), name

    candidates = ["fields.SubjectUserName", "fields.host"]
    search = write("search.json", {"actions": [{"type": "remove_field", "value": "fields.SubjectUserName"},
        {"type": "remove_field", "value": "fields.host"}, {"type": "drop_event_type", "value": "event_4739"}],
        "min_retention_bps": 10000, "max_new": 0, "max_evaluations": 8, "timeout_ms": 10000})
    optimization = cli("optimize", "--dataset", manifest, "--rules", rules, "--search", search,
                       "--out", work / "optimize")["result"]
    baseline_keys = alert_keys(reference, baseline)
    assert baseline_keys
    feasible = {}
    for mask in range(8):
        candidate = make_policy("reference", projection={"remove_fields": [
            field for index, field in enumerate(candidates) if mask & (1 << index)
        ]}, filters=[drop] if mask & 4 else [])
        if alert_keys(reference, candidate) == baseline_keys:
            feasible[mask] = canonical_bytes(oracle.apply_policy(reference, candidate))
    best_bytes = min(feasible.values())
    expected_front = {(mask, size, len(baseline_keys), 0)
                      for mask, size in feasible.items() if size == best_bytes}
    actual_front = {(plan["mask"], plan["hot_bytes"], plan["retained"], plan["new_alerts"])
                    for plan in optimization["pareto"]}
    assert optimization["evaluated"] == 8 and optimization["optimum_proven"]
    assert actual_front == expected_front

    witnesses = 0
    checked_losses = set()
    for row in impact["policies"]:
        for loss in row["impact"]["lost"]:
            wanted = key({"key": loss})
            if wanted in checked_losses:
                continue
            policy = next(p for p in policies if p["policy_id"] == row["policy_id"])
            policy_path = write("witness-policy.json", policy)
            directory = work / ("witness-" + str(witnesses))
            cli("explain", "--dataset", manifest, "--rules", rules, "--policy", policy_path,
                "--rule", loss["rule_id"], "--alert-key", json.dumps(loss), "--out", directory)
            receipt = directory / "witness.json"
            witness = json.loads(receipt.read_bytes())
            events = witness["events"]
            assert witness["one_minimal"]
            assert wanted in alert_keys(events, baseline) - alert_keys(events, policy)
            for index in range(len(events)):
                reduced = events[:index] + events[index + 1:]
                assert wanted not in alert_keys(reduced, baseline) - alert_keys(reduced, policy)
            assert cli("reproduce", "--witness", receipt)["reproduced"]
            checked_losses.add(wanted)
            witnesses += 1
    summary = {"kind": "public_attack_capture_exploratory", "normalization": report,
               "independent_records_equal": True, "repeat_bytes_equal": True,
               "source_sha256": conversion["source_sha256"],
               "policies": [{"policy_id": r["policy_id"],
                   "baseline": r["impact"]["baseline"], "retained": r["impact"]["retained"],
                   "lost": len(r["impact"]["lost"]), "new": len(r["impact"]["new"]),
                   "hot_bytes": c["hot_bytes"]} for r, c in zip(impact["policies"], cost["policies"], strict=True)],
               "optimizer_outcome": optimization["outcome"], "independent_pareto_equal": True,
               "optimizer_evaluations": optimization["evaluated"], "optimizer_front": sorted(actual_front),
               "independent_replays_equal": len(policies) + 1, "witnesses_reproduced": witnesses,
               "limitations": "8 source events, 6 supported-channel events. Exploratory whole-capture check, no held-out split or attack recall estimate."}
    write("summary.json", summary)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
