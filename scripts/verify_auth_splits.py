"""Replay the frozen public authentication splits with an independent oracle."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
from time import perf_counter_ns

from convert_windows_xml import convert
from evidence import ROOT
import oracle
from verify_ingest import expected
from verify_optimize import canonical_bytes, invoke, key, write
from verify_replay import policy


def main():
    registration = ROOT / "datasets/manifests/splunk-auth-split.json"
    experiment = json.loads(registration.read_bytes())
    settings = experiment["experiment"]
    rule = {"schema_version": 1, "rule_id": "failed_windows_logons_by_host", "version": 1,
            **{field: settings[field] for field in ("source_scope", "group_by", "predicate")},
            "correlation": {"type": "event_count", "window_ms": settings["window_ms"],
                            "threshold": settings["threshold"], "comparator": "gte"}}
    failed = settings["predicate"]
    drop_failures = {"action": "drop", "when": failed}
    candidates = [
        policy("copy"),
        policy("project-subject", projection={"remove_fields": ["fields.SubjectUserName"]}),
        policy("project-host", projection={"remove_fields": ["fields.host"]}),
        policy("project-domain", projection={"remove_fields": ["fields.TargetDomainName"]}),
        policy("drop-logons", filters=[drop_failures]),
        policy("drop-logoff", filters=[{"action": "drop", "when": {"eq": ["event_type", "event_4634"]}}]),
        policy("protect-failures", filters=[drop_failures],
               protected_constraints=[{"type": "event", "when": failed}]),
        policy("project-ip", projection={"remove_fields": ["fields.IpAddress"]}),
    ]
    assert [item["policy_id"] for item in candidates] == settings["policies"]
    subprocess.run(["cargo", "build", "--locked", "--offline", "-p", "logration"], cwd=ROOT, check=True)
    binary = ROOT / "target/debug" / ("logration.exe" if os.name == "nt" else "logration")
    run = Path(tempfile.mkdtemp(prefix="auth-splits-", dir=ROOT / "build"))
    print(json.dumps({"registration_sha256": sha256(registration.read_bytes()).hexdigest(),
                      "local_artifacts": run.relative_to(ROOT).as_posix()}))
    rule_path, policy_path = run / "rules.json", run / "policies.json"
    write(rule_path, [rule])
    write(policy_path, candidates)
    search = run / "search.json"
    write(search, {"actions": settings["optimizer_actions"], "min_retention_bps": settings["minimum_retention_bps"],
                   "max_new": settings["max_new"], "max_evaluations": settings["optimizer_evaluations"],
                   "timeout_ms": 10000})
    for capture in experiment["capture_files"]:
        folder = run / Path(capture["file"]).stem
        folder.mkdir()
        wire, receipt = convert((ROOT / "datasets/cache" / capture["file"]).read_bytes())
        assert receipt["source_sha256"] == capture["expected_sha256"]
        assert receipt["source_bytes"] == capture["bytes"]
        (folder / "events.jsonl").write_bytes(wire)
        manifest = folder / "manifest.json"
        write(manifest, {"schema_version": 1, "dataset_id": folder.name, "files": [
            {"path": "events.jsonl", "mapping": "windows_json_v1", "sha256": receipt["output_sha256"]}]})
        normalized = folder / "normalized.jsonl"
        command = [binary, "normalize", manifest, "--out", normalized]
        report = json.loads(subprocess.check_output(command, cwd=ROOT))
        reference, _ = expected(manifest)
        assert [json.loads(line) for line in normalized.read_bytes().splitlines()] == reference
        result = folder / "replay"
        start = perf_counter_ns()
        invoke(binary, "replay", dataset=manifest, rules=rule_path, policies=policy_path, out=result)
        replay_ns = perf_counter_ns() - start
        alerts = [json.loads(line) for line in (result / "alerts.jsonl").read_bytes().splitlines()]
        costs = json.loads((result / "policy-cost.json").read_bytes())["policies"]
        impacts = json.loads((result / "impacts.json").read_bytes())["policies"]
        outcomes = []
        for candidate, cost, impact in zip([policy("keep_all"), *candidates], costs, impacts, strict=True):
            name = candidate["policy_id"]
            observed = {key(row["alert"]): row["alert"]["witness_ids"]
                        for row in alerts if row["policy_id"] == name}
            wanted = {key(alert): alert["witness_ids"] for alert in oracle.replay(reference, [rule], candidate)}
            assert observed == wanted, name
            assert cost["policy_id"] == impact["policy_id"] == name
            assert cost["hot_bytes"] == canonical_bytes(oracle.apply_policy(reference, candidate)), name
            metrics = impact["impact"]
            outcomes.append({"policy_id": name, "baseline": metrics["baseline"], "retained": metrics["retained"],
                             "lost": len(metrics["lost"]), "new": len(metrics["new"]),
                             "retention": metrics["retention"], "hot_bytes": cost["hot_bytes"]})
        start = perf_counter_ns()
        optimizer = invoke(binary, "optimize", dataset=manifest, rules=rule_path, search=search,
                           out=folder / "optimizer")["result"]
        optimizer_ns = perf_counter_ns() - start
        assert optimizer["evaluated"] == settings["optimizer_evaluations"]
        assert optimizer["optimum_proven"]
        minimized = 0
        if capture["split"] == "held_out":
            candidate = next(item for item in candidates if item["policy_id"] == "drop-logons")
            drop_impact = next(row for row in impacts if row["policy_id"] == candidate["policy_id"])
            witness_policy = folder / "witness-policy.json"
            write(witness_policy, candidate)
            for index, lost in enumerate(drop_impact["impact"]["lost"][:3]):
                out = folder / f"witness-{index}"
                invoke(binary, "explain", dataset=manifest, rules=rule_path, policy=witness_policy,
                       rule=lost["rule_id"], alert_key=json.dumps(lost), out=out)
                document = out / "witness.json"
                witness = json.loads(document.read_bytes())
                wanted = key({"key": lost})

                def is_lost(events):
                    baseline = {key(alert) for alert in oracle.replay(events, [rule], policy("keep_all"))}
                    counterfactual = {key(alert) for alert in oracle.replay(events, [rule], candidate)}
                    return wanted in baseline - counterfactual

                events = witness["events"]
                assert witness["one_minimal"] and is_lost(events)
                assert all(not is_lost(events[:i] + events[i + 1:]) for i in range(len(events)))
                assert invoke(binary, "reproduce", witness=document)["reproduced"]
                minimized += 1
        print(json.dumps({"capture": capture["file"], "split": capture["split"], "conversion": receipt,
                          "event_type_counts": report["stats"]["event_type_counts"], "policies": outcomes,
                          "replay_cli_ns": replay_ns, "optimizer_cli_ns": optimizer_ns,
                          "witnesses_reproduced": minimized,
                          "optimizer": {"outcome": optimizer["outcome"], "evaluated": optimizer["evaluated"],
                                        "pareto_masks": [plan["mask"] for plan in optimizer["pareto"]]}}))


if __name__ == "__main__":
    main()
