"""Package frozen prepared vectors and canonical input for the Z2 E2E benchmark."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
from string import ascii_letters, digits
from zipfile import ZipFile, ZIP_DEFLATED

from board_transfer import BOARD_SOURCE
from evidence import digest
from verify_replay import count, dump, event, policy, rule

FRAME = struct.Struct("<QQIB3xI4x")


def synthetic_inputs(source, job, wire_dir):
    case = job["case"]
    source_digest = sha256("".join(batch["sha256"] for batch in job["batches"]).encode()).hexdigest()
    policies = job["active_mask"].bit_count()
    lane_names = (ascii_letters + digits)[:policies]
    payload = bytearray()
    for index, batch in enumerate(job["batches"]):
        blob = source.read(f"{wire_dir}/batch-{index}.bin")
        if sha256(blob).hexdigest() != batch["sha256"] or len(blob) != FRAME.size * batch["events"]:
            raise ValueError("source vector differs from its manifest")
        for tag, timestamp, group, match, mask in FRAME.iter_unpack(blob):
            lanes = "".join(name for lane, name in enumerate(lane_names) if mask & (1 << lane))
            row = event(tag, timestamp, group, host=f"{group:03}", match=bool(match), lanes=lanes)
            row["provenance"]["source_file_sha256"] = source_digest
            row["provenance"]["dataset_id"] = case
            payload.extend(dump(row).encode() + b"\n")
    rules = [rule("synthetic-count", {"eq":["fields.match", True]}, group_by=["fields.host"],
                  source_scope="sample", correlation=count(job["window_ms"], job["threshold"]))]
    policies = [policy(f"policy-{lane}", filters=[{"action":"drop",
                                                  "when":{"not":{"contains":["fields.lanes", lane_names[lane]]}}}])
                for lane in range(1, policies)]
    return {"events.jsonl":bytes(payload), "rules.json":dump(rules).encode(), "policies.json":dump(policies).encode()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, required=True)
    parser.add_argument("--arm-cli", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--measurements", type=int, choices=(10, 30), default=30)
    cases = parser.add_mutually_exclusive_group(required=True)
    cases.add_argument("--openssh", type=Path, metavar="P06_OUTPUT")
    cases.add_argument("--optimizer", action="store_true", help="Package the exact OpenSSH optimizer fixture")
    cases.add_argument("--synthetic-case")
    args = parser.parse_args()

    with ZipFile(args.suite) as source, ZipFile(args.out, "x", compression=ZIP_DEFLATED) as bundle:
        suite = json.loads(source.read("suite.json"))
        if args.openssh or args.optimizer:
            job, = suite["jobs"]
            inputs = {name:(args.openssh / name).read_bytes() if args.openssh else source.read(name)
                      for name in suite["provenance"]["input_sha256"]}
            if {name:sha256(raw).hexdigest() for name, raw in inputs.items()} != suite["provenance"]["input_sha256"]:
                raise ValueError("OpenSSH canonical input differs from the registered P06 files")
            wire_dir = "job-00"
        else:
            (index, job), = ((i, job) for i, job in enumerate(suite["jobs"]) if job["case"] == args.synthetic_case)
            wire_dir = f"job-{index:02d}"
            inputs = synthetic_inputs(source, job, wire_dir)
            suite["provenance"]["canonical_input"] = "events.jsonl"
            suite["provenance"]["input_sha256"] = {name:sha256(raw).hexdigest() for name, raw in inputs.items()}
        suite["jobs"] = [job]
        if args.measurements != 30:
            if args.synthetic_case is None or job["events"] < 100000:
                raise ValueError("the reduced E2E budget applies only to large synthetic cases")
            suite["provenance"]["canonical_measurements"] = args.measurements
        for name in ("logration.bit", "logration.hwh"):
            bundle.writestr(name, source.read(name))
        for name in source.namelist():
            if name.startswith(wire_dir + "/"):
                bundle.writestr("job-00/" + name.split("/", 1)[1], source.read(name))
        for name in ("abi.py", "protocol.py", "run.py", "run_suite.py", "doctor.py", "canonical_e2e.py"):
            bundle.write(BOARD_SOURCE / name, name)
        bundle.write(Path(__file__).with_name("oracle.py"), "oracle.py")
        bundle.write(args.arm_cli, "logration")
        for name, raw in inputs.items():
            bundle.writestr(name, raw)
        bundle.writestr("suite.json", json.dumps(suite))
    print(json.dumps({"archive_sha256":digest(args.out), "arm_cli_sha256":digest(args.arm_cli),
                      "case":job["case"], "events":job["events"], "provenance":suite["provenance"]}))


if __name__ == "__main__":
    main()
