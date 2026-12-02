"""Freeze P12 golden cases and independently verify their expected board output."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import struct
from zipfile import ZIP_DEFLATED, ZipFile

from board_transfer import BOARD_SOURCE, prepare
from evidence import ROOT, digest
from oracle import apply_policy
from verify_abi import input_bytes, masks, output_bytes, rust
from verify_openssh_background import expected as openssh_alerts


def golden_jobs(p, g, kmax):
    all_lanes = (1 << p) - 1
    yield "single-k1", 1, 0, all_lanes, (1,), [(1, 0, 0, 1, all_lanes)]
    boundary = [(1, 0, 0, 1, 7), (2, 500, 1, 1, 7), (3, 1000, 0, 1, 3),
                (4, 1000, 0, 0, 7), (5, 1001, 0, 1, 5), (6, 1001, 0, 1, 7), (7, 1500, 1, 1, 7)]
    yield "appendix-b", 2, 1000, 7, (3, 4), boundary
    for index in range(18):
        seed = 242024 + index
        rng = random.Random(seed)
        active = (1 << min(p, (8, 16, 32)[index % 3])) - 1
        threshold = 1 + index % kmax
        window = (0, 7, 1000)[index % 3]
        timestamp = (1 << 64) - 256 if index == 17 else 0
        events = []
        for tag in range(1, 65):
            timestamp += rng.randrange(3)
            group = g - 1 if tag % 2 else rng.randrange(g)
            events.append((tag, timestamp, group, int(rng.randrange(5) != 0), rng.randrange(active + 1) | 1))
        yield "seed-{}".format(seed), threshold, window, active, (1, 7, 56), events


def stress_jobs(p, g, kmax):
    for index in range(30):
        seed = 242100 + index
        rng = random.Random(seed)
        active = (1 << min(p, (8, 16, 32)[index % 3])) - 1
        threshold = 1 + index % kmax
        window = (0, 7, 1000, 65535)[index % 4]
        timestamp = (1 << 64) - 100000 if index == 29 else 0
        size = 34000
        shape = (1024, 4096, 8192)[index % 3]
        full, tail = divmod(size, shape)
        batches = (shape,) * full + ((tail,) if tail else ())
        events = []
        for tag in range(1, size + 1):
            timestamp += rng.randrange(3)
            group = g - 1 if index % 2 and tag % 2 else rng.randrange(g)
            events.append((tag, timestamp, group, int(rng.randrange(5) != 0), rng.randrange(active + 1) | 1))
        yield f"stress-seed-{seed}", threshold, window, active, batches, events


def openssh_job(work, p, g, kmax, search=None):
    """Project the already frozen P06 held-out case into the board ABI."""
    evidence = ROOT / "evidence/runs/20261202T115525.041332Z-bb3c9a2ca42b/stdout.log"
    held_out = next(row for row in map(json.loads, evidence.read_text(encoding="utf-8").splitlines())
                    if row["split"] == "held_out")
    inputs = {"held_out.jsonl": "dataset_sha256", "policies.json": "policies_sha256",
              "rules.json": "rules_sha256"}
    for name, key in inputs.items():
        if digest(work / name) != held_out["profile"][key]:
            raise ValueError(f"{name} differs from the frozen held-out evidence")
    rows = list(map(json.loads, (work / "held_out.jsonl").read_text(encoding="utf-8").splitlines()))
    rules = json.loads((work / "rules.json").read_bytes())
    rule, = rules
    settings = {"group": rule["group_by"][0], **rule["correlation"]}
    candidates = json.loads((work / "policies.json").read_bytes())
    if search is not None:
        actions = search["actions"]
        if len(actions) != 3 or any(action["type"] not in ("remove_field", "drop_event_type") for action in actions):
            raise ValueError("expected the frozen three-action OpenSSH optimizer problem")
        candidates = []
        for mask in range(1 << len(actions)):
            selected = [action for bit, action in enumerate(actions) if mask & (1 << bit)]
            candidates.append({"policy_id": f"candidate-{mask}", "schema_version": 1,
                               "projection": {"remove_fields":[action["value"] for action in selected
                                                               if action["type"] == "remove_field"]},
                               "filters": [{"action":"drop", "when":{"eq":["event_type", action["value"]]}}
                                           for action in selected if action["type"] == "drop_event_type"]})
    policies = [{"policy_id": "keep_all"}, *candidates]
    group_key = settings["group"].removeprefix("fields.")
    groups = {host: index for index, host in enumerate(sorted({row["fields"][group_key] for row in rows}))}
    if len(groups) > g or len(policies) > p or settings["threshold"] > kmax:
        raise ValueError("held-out workload exceeds the physical overlay profile")
    retained = {}
    expected = {}
    counts = []
    for index, policy in enumerate(policies):
        lane = 1 << index
        for event in apply_policy(rows, policy):
            if group_key in event["fields"]:
                tag = event["event_id"]
                retained[tag] = retained.get(tag, 0) | lane
        alerts = openssh_alerts(rows, policy, settings)
        counts.append(len(alerts))
        for tag, _ in alerts:
            expected[tag] = expected.get(tag, 0) | lane
    if not counts[0] or (search is None and counts != [item["retained"] + item["new"] for item in held_out["policies"]]):
        raise ValueError("prepared workload disagrees with the frozen P06 rule results")
    events = [(row["event_id"], row["ts_ms"], groups[row["fields"][group_key]],
               int(row["event_type"] == "logon_failed"), retained[row["event_id"]]) for row in rows]
    full, tail = divmod(len(events), 1024)
    sizes = (1024,) * full + ((tail,) if tail else ())
    case = "loghub-openssh-v8-held-out" if search is None else "loghub-openssh-v8-held-out-optimizer"
    job = (case, settings["threshold"], settings["window_ms"],
           (1 << len(policies)) - 1, sizes, events)
    reference = [output_bytes(row[0], expected.get(row[0], 0)) for row in events]
    provenance = {"archive_sha256": held_out["archive_sha256"], "source_rows": held_out["source_rows"],
                  "input_sha256": {name: held_out["profile"][key] for name, key in inputs.items()},
                  "groups": len(groups), "policy_alerts": dict(zip((policy["policy_id"] for policy in policies), counts))}
    return job, reference, provenance, candidates


def tiled_jobs(p, g, kmax):
    rng = random.Random(242024)
    logical_lanes = 128
    k, window = min(4, kmax), 1000
    logical = [(index + 1, index // 2, (index // 4 % 2) * g + index % 2,
                int(index % 7 != 0), rng.getrandbits(logical_lanes) | 1) for index in range(256)]
    wide = sha256()
    for event, mask in zip(logical, masks(logical, logical_lanes, k, window), strict=True):
        wide.update(event[0].to_bytes(8, "little") + mask.to_bytes(16, "little"))
    jobs, tiles = [], []
    for group_partition in range(2):
        partition = [row for row in logical if row[2] // g == group_partition]
        for first in range(1, logical_lanes, p - 1):
            count = min(p - 1, logical_lanes - first)
            lane_mask = (1 << count) - 1
            events = [(tag, ts, group % g, match, 1 | ((mask >> first) & lane_mask) << 1)
                      for tag, ts, group, match, mask in partition]
            jobs.append((f"group-{group_partition}-policy-{first}", k, window,
                         (lane_mask << 1) | 1, (7, len(events) - 7), events))
            tiles.append({"first":first, "count":count, "partition":group_partition})
    return jobs, {"tiles":tiles, "logical_events":len(logical), "logical_policies":logical_lanes,
                  "merged_sha256":wide.hexdigest()}


def synthetic_jobs(p, g, kmax, size, widths, skew=False):
    if p < max(widths) or g != 64 or kmax < 8:
        raise ValueError("synthetic fixture requires G64/K8 and enough physical policies")
    for policies in widths:
        rng = random.Random(242024)
        active = (1 << policies) - 1
        events = []
        timestamp = 0
        for index in range(size):
            timestamp += rng.randrange(3)
            group = rng.randrange(g)
            if skew and index % 2:
                group = g - 1
            events.append((index + 1, timestamp, group, rng.randrange(5) != 0, (rng.getrandbits(32) & active) | 1))
        full, tail = divmod(size, 8192)
        sizes = (8192,) * full + ((tail,) if tail else ())
        distribution = "skewed" if skew else "uniform"
        yield f"synthetic-{distribution}-{size}-p{policies}", 8, 1000, active, sizes, events


def wide_synthetic_jobs(p, g, kmax, size):
    if (p, g, kmax) != (32, 64, 8):
        raise ValueError("the registered wide fixture requires P32/G64/K8")
    widths = [(first, min(p - 1, 128 - first)) for first in range(1, 128, p - 1)]
    provenance = {"logical_events":size, "logical_policies":128, "wide_benchmark":True,
                  "measurements":10 if size == 1_000_000 else 30,
                  "tiles":[{"first":first, "count":count, "partition":0} for first, count in widths]}
    full, tail = divmod(size, 8192)
    batches = (8192,) * full + ((tail,) if tail else ())

    def cases():
        for first, count in widths:
            rng, extension = random.Random(242024), random.Random(242025)
            active = (1 << (count + 1)) - 1
            events = []
            timestamp = 0
            for index in range(size):
                timestamp += rng.randrange(3)
                group, match = rng.randrange(g), int(rng.randrange(5) != 0)
                wide = rng.getrandbits(32) | (extension.getrandbits(96) << 32)
                events.append((index + 1, timestamp, group, match, 1 | ((wide >> first) << 1) & active))
            yield f"synthetic-uniform-{size}-p128-tile-{first}", 8, 1000, active, batches, events

    return cases(), provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overlay", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    cases_group = parser.add_mutually_exclusive_group()
    cases_group.add_argument("--stress", action="store_true",
                             help="Freeze 30 jobs and 1,020,000 prepared events instead of the golden matrix")
    cases_group.add_argument("--openssh-held-out", type=Path, metavar="P06_OUTPUT",
                             help="Pack the hash-verified OpenSSH held-out event_count workload")
    cases_group.add_argument("--openssh-optimizer", type=Path, metavar="P06_OUTPUT",
                             help="Prepare the frozen exact eight-candidate OpenSSH optimization problem")
    cases_group.add_argument("--tiled", action="store_true",
                             help="Test 128 logical policies and two group partitions on the physical overlay")
    cases_group.add_argument("--synthetic-size", type=int, choices=(100000, 1000000),
                             help="Prepare uniform primary benchmark cells for 8, 16 and 32 active policies")
    cases_group.add_argument("--crossover", action="store_true",
                             help="Prepare the 1, 32 and 256 event crossover cases with eight active policies")
    cases_group.add_argument("--wide-synthetic-size", type=int, choices=(100000, 1000000),
                             help="Prepare the registered 128-policy synthetic cell as verified P32 tiles")
    cases_group.add_argument("--group-skew", action="store_true",
                             help="Prepare matched uniform and skewed 100,000-event P32 cases")
    args = parser.parse_args()
    _, configuration, payload = prepare(args.overlay)
    fields = ("policies", "groups", "kmax", "clock_mhz", "build_id", "hashes", "addresses", "dma_length_width")
    profile = {field: configuration[field] for field in fields}
    p, g, kmax = (profile[field] for field in ("policies", "groups", "kmax"))
    rust_binary = ROOT / "target/debug/examples" / ("abi_check.exe" if os.name == "nt" else "abi_check")
    jobs = []
    provenance = {}
    held_out_reference = None
    canonical_payload = {}
    if args.openssh_held_out or args.openssh_optimizer:
        work = args.openssh_held_out or args.openssh_optimizer
        search = json.loads((work / "search.json").read_bytes()) if args.openssh_optimizer else None
        job, held_out_reference, provenance, candidates = openssh_job(work, p, g, kmax, search)
        if search is not None:
            canonical_payload = {"held_out.jsonl": (work / "held_out.jsonl").read_bytes(),
                                 "rules.json": (work / "rules.json").read_bytes(),
                                 "policies.json": json.dumps(candidates).encode(),
                                 "search.json": (work / "search.json").read_bytes()}
            provenance["input_sha256"] = {name:sha256(raw).hexdigest() for name, raw in canonical_payload.items()}
            provenance["optimizer"] = True
        cases = (job,)
        reference = "rust-abi-checked/full-openssh-alert-keys"
    elif args.stress:
        cases = stress_jobs(p, g, kmax)
        reference = "rust-abi-checked/prefix-128-oracle"
    elif args.tiled:
        cases, provenance = tiled_jobs(p, g, kmax)
        reference = "rust-abi-checked/full-python-oracle-with-merged-masks"
    elif args.synthetic_size:
        cases = synthetic_jobs(p, g, kmax, args.synthetic_size, (8, 16, 32))
        reference = "rust-abi-checked/prefix-128-oracle"
    elif args.wide_synthetic_size:
        cases, provenance = wide_synthetic_jobs(p, g, kmax, args.wide_synthetic_size)
        reference = "rust-abi-checked/prefix-128-oracle-with-merged-masks"
    elif args.crossover:
        cases = (job for size in (1, 32, 256) for job in synthetic_jobs(p, g, kmax, size, (8,)))
        reference = "rust-abi-checked/full-python-oracle"
    elif args.group_skew:
        cases = (job for skew in (False, True) for job in synthetic_jobs(p, g, kmax, 100000, (32,), skew=skew))
        reference = "rust-abi-checked/prefix-128-oracle"
    else:
        cases = golden_jobs(p, g, kmax)
        reference = "rust-abi-checked/full-python-oracle"
    wide_masks = [0] * args.wide_synthetic_size if args.wide_synthetic_size else None
    with ZipFile(args.out, "x", compression=ZIP_DEFLATED) as bundle:
        for name in ("logration.bit", "logration.hwh", "run.py", "protocol.py", "abi.py"):
            bundle.write(payload[name], name)
        for name in ("run_suite.py", "doctor.py", "benchmark.py"):
            bundle.write(BOARD_SOURCE / name, name)
        for name, raw in canonical_payload.items():
            bundle.writestr(name, raw)
        for index, (case, k, window, active, sizes, events) in enumerate(cases):
            expected = rust(rust_binary, events, p, g, k, window, active)
            oracle = held_out_reference
            if oracle is None:
                large_case = args.stress or args.synthetic_size or args.wide_synthetic_size or args.group_skew
                oracle_events = events[:128] if large_case else events
                oracle = [output_bytes(row[0], mask) for row, mask in zip(
                    oracle_events, masks(oracle_events, p, k, window), strict=True)]
            if expected[:len(oracle)] != oracle:
                raise ValueError(f"Rust and the independent oracle disagree for {case}")
            if case == "appendix-b" and bytes.fromhex("".join(expected)) != (
                BOARD_SOURCE.parent / "golden/appendix_b.output.bin"
            ).read_bytes():
                raise ValueError("Appendix B expected bytes differ from the existing golden file")
            batches = []
            offset = 0
            for batch, size in enumerate(sizes):
                end = offset + size
                source = bytes.fromhex("".join(map(input_bytes, events[offset:end])))
                output = bytes.fromhex("".join(expected[offset:end]))
                if wide_masks is not None:
                    first = provenance["tiles"][index]["first"]
                    for tag, mask, _ in struct.iter_unpack("<QIH2x", output):
                        if index and wide_masks[tag - 1] & 1 != mask & 1:
                            raise ValueError("prepared reference baseline differs across tiles")
                        wide_masks[tag - 1] |= (mask & 1) | (mask >> 1) << first
                bundle.writestr(f"job-{index:02d}/batch-{batch}.bin", source)
                bundle.writestr(f"job-{index:02d}/expected-{batch}.bin", output)
                batches.append({"events":size, "sha256":sha256(source).hexdigest(),
                                "expected_sha256":sha256(output).hexdigest()})
                offset = end
            if offset != len(events):
                raise ValueError("board batch schedule did not cover its input")
            jobs.append({"case":case, "threshold":k, "window_ms":window,
                         "active_mask":active, "events":offset, "batches":batches})
        if wide_masks is not None:
            checksum = sha256()
            for tag, mask in enumerate(wide_masks, 1):
                checksum.update(tag.to_bytes(8, "little") + mask.to_bytes(16, "little"))
            provenance["merged_sha256"] = checksum.hexdigest()
            provenance["case"] = f"synthetic-uniform-{args.wide_synthetic_size}-p128"
        bundle.writestr("suite.json", json.dumps({"profile":profile, "jobs":jobs,
                                                 "reference":reference, "provenance":provenance}))
    print(json.dumps({"bundle":args.out.as_posix(), "sha256":digest(args.out), "jobs":len(jobs),
                      "events":sum(job["events"] for job in jobs), "provenance":provenance}))


if __name__ == "__main__":
    main()
