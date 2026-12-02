"""Compare public rule identity, fields and conditions with pinned pySigma parsing."""

import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess

from sigma.rule import SigmaRule
from evidence import ROOT


def fields(node):
    if hasattr(node, "detection_items"):
        return set().union(*(fields(item) for item in node.detection_items))
    return {node.field} if node.field is not None else set()


def main():
    assert importlib.metadata.version("pysigma") == "2.2.0"
    directory = ROOT / "datasets/cache/sigma-public"
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    rules = [entry for entry in manifest["files"] if entry["kind"] == "rule"]
    paths = [directory / entry["file"] for entry in rules]
    binary = ROOT / "target/debug" / ("logration.exe" if os.name == "nt" else "logration")
    compiled = subprocess.run([binary, "rules", "compile", *paths], cwd=ROOT, capture_output=True)
    if compiled.returncode not in (0, 2):
        raise RuntimeError(compiled.stderr.decode(errors="replace"))
    report = json.loads(compiled.stdout)
    checks = []
    for entry, path, actual in zip(rules, paths, report["entries"], strict=True):
        text = path.read_text(encoding="utf-8")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
        external = SigmaRule.from_yaml(text)
        assert not external.errors
        conditions = [condition.parsed for condition in external.detection.parsed_condition]
        assert all(condition is not None for condition in conditions)
        dependencies = set().union(*(fields(node) for node in external.detection.detections.values()))
        mapped = {"fields.event_id_native" if field == "EventID" else
                  "fields.host" if field == "Computer" else "fields." + field for field in dependencies}
        if actual["status"] == "supported":
            assert actual["rule"]["rule_id"] == str(external.id)
            assert set(actual["depends_on"]) == mapped
        checks.append({"path": entry["path"], "sha256": entry["sha256"], "pysigma": "parsed",
                       "logration": actual["status"], "diagnostic": actual.get("diagnostic"),
                       "identity_and_fields_equal": actual["status"] == "supported"})
    print(json.dumps({"commit": manifest["commit"], "pysigma_version": "2.2.0",
        "selection": manifest["selection"], "counts": report["counts"], "checks": checks,
        "limitations": "Parser identity and field dependency comparison. pySigma is not an execution oracle."}))
    if report["counts"]["supported"] < 10:
        raise ValueError("fewer than ten supported public rules in the fixed sample")


if __name__ == "__main__":
    main()
