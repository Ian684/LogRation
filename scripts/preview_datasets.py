"""Replay published sample rows and synthetic data in separately labeled runs."""

import json
import os
from pathlib import Path
import subprocess
import tempfile

from evidence import ROOT


def write(path, value):
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def main():
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    exe = ROOT / "target/debug" / ("logration.exe" if os.name == "nt" else "logration")
    subprocess.run(["cargo", "build", "--locked", "--offline", "-p", "logration"], cwd=ROOT, check=True)
    with tempfile.TemporaryDirectory(prefix="dataset-preview-", dir=build) as temp:
        scratch = Path(temp)
        for fixture, kind in (("synthetic", "synthetic"), ("lanl-doc", "public_documentation_preview")):
            manifest = ROOT / "datasets/fixtures" / fixture / "manifest.json"
            policies = scratch / f"{fixture}-policies.json"
            kinds = ("logon_failed", "logon_success", "event_4634")
            candidates = [{"schema_version":1,"policy_id":name,
                           "projection":{"remove_fields":fields}}
                          for name, fields in (("named-copy", []), ("project-ip", ["fields.IpAddress"]),
                                               ("project-host", ["fields.host"]),
                                               ("project-user", ["fields.user"]))]
            candidates.extend({"schema_version": 1, "policy_id": f"drop-{name}",
                               "filters":[{"action":"drop","when":{"eq":["event_type",name]}}]}
                              for name in kinds)
            candidates.append({"schema_version":1,"policy_id":"protect-success",
                               "filters":[{"action":"drop","when":{"always":True}}],
                               "protected_constraints":[{"type":"event","when":{"eq":["event_type","logon_success"]}}]})
            write(policies, candidates)
            native = scratch / f"{fixture}-rules.json"
            write(native, [{"schema_version":1,"rule_id":"successful_logon","version":1,
                           "predicate":{"eq":["event_type","logon_success"]},"group_by":["fields.user"],
                           "correlation":{"type":"event_count","threshold":1,"window_ms":1000,"comparator":"gte"}}])
            result = scratch / fixture
            subprocess.run([exe,"replay","--dataset",manifest,"--rules",native,"--policies",policies,
                            "--out",result], cwd=ROOT, check=True)
            print(json.dumps({"kind":kind,"fixture":fixture,"candidate_inputs":candidates,
                              "alerts":[json.loads(line) for line in
                                        (result / "alerts.jsonl").read_text(encoding="utf-8").splitlines()],
                              "impacts":json.loads((result / "impacts.json").read_text(encoding="utf-8")),
                              "cost":json.loads((result / "policy-cost.json").read_text(encoding="utf-8"))}))


if __name__ == "__main__":
    main()
