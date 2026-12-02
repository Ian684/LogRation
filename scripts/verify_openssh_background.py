"""Map and replay the frozen Loghub OpenSSH samples without exporting raw logs."""

import argparse
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
from time import perf_counter_ns

from evidence import ROOT
import oracle
from verify_optimize import canonical_bytes, invoke, write
from verify_replay import dump, policy

HEADER = re.compile(rb"(Dec|Jan) +([0-9]{1,2}) ([0-9]{2}:[0-9]{2}:[0-9]{2}) (\S+) sshd\[([0-9]+)\]: (.*)")


def record(raw, index, manifest):
    match = HEADER.fullmatch(raw.rstrip(b"\r\n"))
    if not match:
        raise ValueError(f"invalid OpenSSH header in source row {index + 1}")
    month, day, time, host, pid, message = match.groups()
    year, number = (2000, 12) if month == b"Dec" else (2001, 1)
    clock = [int(part) for part in time.split(b":")]
    timestamp = datetime(year, number, int(day), *clock, tzinfo=timezone.utc)
    kind = "logon_failed" if message.startswith(b"Failed ") else (
        "logon_success" if message.startswith(b"Accepted ") else "sshd_other"
    )
    return {"schema_version": 1, "event_id": index + 1, "ts_ms": int(timestamp.timestamp()) * 1000,
            "source": "openssh", "event_type": kind,
            "fields": {"host": host.decode("ascii"), "process_id": int(pid)},
            "provenance": {"dataset_id": "loghub-openssh-v8", "source_file_sha256": manifest["sha256"],
                           "record_index": index, "raw_len_bytes": len(raw),
                           "mapping_version": manifest["mapping_version"]}}


def expected(events, candidate, settings):
    history = defaultdict(deque)
    alerts = {}
    for row in oracle.apply_policy(events, candidate):
        host = row["fields"].get(settings["group"].removeprefix("fields."))
        if host is None or row["event_type"] != "logon_failed":
            continue
        queue = history[host]
        timestamp = row["ts_ms"]
        while queue and timestamp - queue[0][0] > settings["window_ms"]:
            queue.popleft()
        queue.append((timestamp, row["event_id"]))
        if len(queue) >= settings["threshold"]:
            tail = list(queue)[-settings["threshold"]:]
            alerts[(row["event_id"], host)] = [tag for _, tag in tail]
    return alerts


def exact_front(events, baseline, settings, actions):
    points = []
    for mask in range(1 << len(actions)):
        selected = [item for bit, item in enumerate(actions) if mask & (1 << bit)]
        candidate = policy("enumerated", projection={"remove_fields": [
            item["value"] for item in selected if item["type"] == "remove_field"]},
            filters=[{"action": "drop", "when": {"eq": ["event_type", item["value"]]}}
                     for item in selected if item["type"] == "drop_event_type"])
        keys = expected(events, candidate, settings).keys()
        retained = len(keys & baseline)
        new = len(keys - baseline)
        if retained * 10000 >= len(baseline) * settings["minimum_retention_bps"] and new <= settings["max_new"]:
            points.append((mask, canonical_bytes(oracle.apply_policy(events, candidate)), -retained, new))
    return {point for point in points if not any(
        all(a <= b for a, b in zip(other[1:], point[1:])) and other[1:] != point[1:] for other in points)}


def profile_runs(binary, work, name, dataset, rules, policies):
    reference = None
    for repetition in range(6):
        for scalar in (True, False) if repetition % 2 == 0 else (False, True):
            backend = "scalar" if scalar else "mixed"
            output = work / f"{name}-profile-{repetition}-{backend}"
            argv = [binary, "benchmark", "--dataset", dataset, "--rules", rules,
                    "--policies", policies, "--out", output]
            if scalar:
                argv.append("--scalar")
            started = perf_counter_ns()
            subprocess.run(argv, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
            elapsed = perf_counter_ns() - started
            profile = json.loads((output / "replay-profile.json").read_bytes())
            digest = sha256()
            with (output / "alerts.jsonl").open(encoding="utf-8") as stream:
                for line in stream:
                    row = json.loads(line)
                    row["alert"].pop("backend")
                    row["alert"].pop("run_id")
                    digest.update(json.dumps(row, sort_keys=True).encode() + b"\n")
            checksum = digest.hexdigest()
            if reference is None:
                reference = checksum
            if checksum != reference:
                raise AssertionError("alert sequence differs across CPU paths or repetitions")
            print(json.dumps({"split": name, "backend": backend, "sample": repetition,
                              "warmup": repetition == 0, "build": "release", "process_wall_ns": elapsed,
                              "canonical_alert_stream_sha256": checksum, "profile": profile}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile-release", action="store_true",
                        help="Also record one warmup and five release-mode measurements per split and CPU path")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "datasets/manifests/loghub-openssh-v8.json").read_bytes())
    archive = ROOT / "datasets/cache" / manifest["file"]
    with archive.open("rb") as stream:
        if archive.stat().st_size != manifest["archive_bytes"] or file_digest(stream, "sha256").hexdigest() != manifest["sha256"]:
            raise ValueError("OpenSSH archive does not match the registration")
    selection = manifest["selection"]
    samples = {name: [] for name in selection["months"].values()}
    with tarfile.open(archive, "r:gz") as data:
        member = data.getmember(manifest["member"])
        if not member.isfile() or member.size != manifest["member_bytes"]:
            raise ValueError("unexpected OpenSSH archive member")
        with data.extractfile(member) as source:
            for index, raw in enumerate(source):
                name = selection["months"].get(raw[:3].decode("ascii"))
                if name is not None and len(samples[name]) < selection["records_per_split"]:
                    samples[name].append(record(raw, index, manifest))
                if all(len(rows) == selection["records_per_split"] for rows in samples.values()):
                    break
    assert all(len(rows) == selection["records_per_split"] for rows in samples.values())
    argv = ["cargo", "build", "--offline", "--locked", "-p", "logration"]
    if args.profile_release:
        argv.append("--release")
    subprocess.run(argv, cwd=ROOT, check=True)
    build = "release" if args.profile_release else "debug"
    binary = ROOT / "target" / build / ("logration.exe" if os.name == "nt" else "logration")
    work = Path(tempfile.mkdtemp(prefix="openssh-background-", dir=ROOT / "build"))
    settings = manifest["experiment"]
    rules = work / "rules.json"
    write(rules, [{"schema_version": 1, "rule_id": "failed_openssh_auth", "version": 1, "source_scope": "openssh",
                   "group_by": [settings["group"]], "predicate": {"eq": ["event_type", "logon_failed"]},
                   "correlation": {"type": "event_count", "window_ms": settings["window_ms"],
                                   "threshold": settings["threshold"], "comparator": "gte"}}])
    policies = [policy("copy"), policy("project-pid", projection={"remove_fields": ["fields.process_id"]}),
                policy("project-host", projection={"remove_fields": ["fields.host"]})]
    for kind in ("logon_failed", "logon_success", "sshd_other"):
        policies.append(policy(f"drop-{kind}", filters=[{"action": "drop", "when": {"eq": ["event_type", kind]}}]))
    policies.extend([
        policy("protect-failures", filters=[{"action": "drop", "when": {"always": True}}],
               protected_constraints=[{"type": "event", "when": {"eq": ["event_type", "logon_failed"]}}]),
        policy("drop-other-project-pid", filters=[{"action": "drop", "when": {"eq": ["event_type", "sshd_other"]}}],
               projection={"remove_fields": ["fields.process_id"]}),
    ])
    policy_path = work / "policies.json"
    write(policy_path, policies)
    search = work / "search.json"
    actions = [{"type": "remove_field", "value": "fields.process_id"},
               {"type": "drop_event_type", "value": "sshd_other"},
               {"type": "drop_event_type", "value": "logon_failed"}]
    write(search, {"actions": actions,
                   "min_retention_bps": settings["minimum_retention_bps"], "max_new": settings["max_new"],
                   "max_evaluations": 8, "timeout_ms": 20000})
    assert {row["event_id"] for row in samples["tuning"]}.isdisjoint(row["event_id"] for row in samples["held_out"])
    chosen = None
    for name in ("tuning", "held_out"):
        events = samples[name]
        events.sort(key=lambda row: (row["ts_ms"], row["event_id"]))
        normalized = work / f"{name}.jsonl"
        normalized.write_text("".join(dump(row) + "\n" for row in events), encoding="utf-8", newline="\n")
        result = work / f"{name}-replay"
        invoke(binary, "benchmark", dataset=normalized, rules=rules, policies=policy_path, out=result)
        alerts = defaultdict(dict)
        with (result / "alerts.jsonl").open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                alert = row["alert"]
                tag = alert["key"]["trigger_event_id"]
                host, = alert["key"]["group_key"]
                assert (tag, host) not in alerts[row["policy_id"]]
                alerts[row["policy_id"]][tag, host] = alert["witness_ids"]
        impacts = json.loads((result / "impacts.json").read_bytes())["policies"]
        costs = json.loads((result / "policy-cost.json").read_bytes())["policies"]
        summary = []
        for candidate, impact, cost in zip([policy("keep_all"), *policies], impacts, costs, strict=True):
            policy_id = candidate["policy_id"]
            assert impact["policy_id"] == cost["policy_id"] == policy_id
            assert alerts[policy_id] == expected(events, candidate, settings), policy_id
            assert cost["hot_bytes"] == canonical_bytes(oracle.apply_policy(events, candidate)), policy_id
            row = impact["impact"]
            summary.append({"policy": policy_id, "baseline": row["baseline"], "retained": row["retained"],
                            "lost": len(row["lost"]), "new": len(row["new"]), "hot_bytes": cost["hot_bytes"]})
        optimized = invoke(binary, "optimize", dataset=normalized, rules=rules, search=search,
                           out=work / f"{name}-optimize")["result"]
        assert optimized["optimum_proven"] and optimized["evaluated"] == 8
        front = exact_front(events, alerts["keep_all"].keys(), settings, actions)
        assert {(plan["mask"], plan["hot_bytes"], -plan["retained"], plan["new_alerts"])
                for plan in optimized["pareto"]} == front
        if name == "tuning":
            chosen = min(optimized["pareto"], key=lambda plan: (plan["hot_bytes"], plan["mask"]))
        frozen = chosen["policy"]
        frozen_alerts = expected(events, frozen, settings)
        assert frozen_alerts == alerts["keep_all"]
        frozen_bytes = canonical_bytes(oracle.apply_policy(events, frozen))
        combined = next(row for row in summary if row["policy"] == "drop-other-project-pid")
        assert frozen_bytes == combined["hot_bytes"] and combined["retained"] == len(frozen_alerts)
        witnesses = 0
        if name == "held_out":
            drop = next(item for item in policies if item["policy_id"] == "drop-logon_failed")
            lost = next(item["impact"]["lost"] for item in impacts if item["policy_id"] == drop["policy_id"])
            drop_path = work / "witness-policy.json"
            write(drop_path, drop)
            for index, alert_key in enumerate(lost[:3]):
                witness_dir = work / f"witness-{index}"
                invoke(binary, "explain", dataset=normalized, rules=rules, policy=drop_path,
                       rule=alert_key["rule_id"], alert_key=json.dumps(alert_key), out=witness_dir)
                path = witness_dir / "witness.json"
                witness = json.loads(path.read_bytes())
                tag = alert_key["trigger_event_id"], alert_key["group_key"][0]
                rows = witness["events"]
                assert witness["one_minimal"] and tag in expected(rows, policy("keep_all"), settings)
                assert tag not in expected(rows, drop, settings)
                assert all(tag not in expected(rows[:i] + rows[i + 1:], policy("keep_all"), settings)
                           for i in range(len(rows)))
                assert invoke(binary, "reproduce", witness=path)["reproduced"]
                witnesses += 1
        print(json.dumps({"split": name, "source": "Loghub OpenSSH v8", "archive_sha256": manifest["sha256"],
                          "records": len(events), "counts": dict(Counter(row["event_type"] for row in events)),
                          "source_rows": [min(row["event_id"] for row in events), max(row["event_id"] for row in events)],
                          "independent_matches": len(summary), "policies": summary,
                          "independent_minimal_witnesses": witnesses,
                          "tuning_policy": {"mask": chosen["mask"], "retained": len(frozen_alerts), "hot_bytes": frozen_bytes},
                          "profile": json.loads((result / "replay-profile.json").read_bytes()),
                          "optimizer": {"evaluated": optimized["evaluated"], "outcome": optimized["outcome"],
                                        "pareto": [{k: plan[k] for k in ("mask", "retained", "hot_bytes")}
                                                   for plan in optimized["pareto"]] },
                          "local_artifacts": work.relative_to(ROOT).as_posix()}))
        if args.profile_release:
            profile_runs(binary, work, name, normalized, rules, policy_path)


if __name__ == "__main__":
    main()
