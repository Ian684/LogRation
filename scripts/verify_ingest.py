"""Compare the Rust normalizer with independent JSON/CSV fixture interpretation."""

import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from evidence import ROOT

FIXTURES = ROOT / "datasets" / "fixtures"
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def checksum(payload):
    return hashlib.sha256(payload).hexdigest()


def expected(manifest_path):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = []
    event_id = 0
    raw_bytes = 0
    for file in manifest["files"]:
        data = (manifest_path.parent / file["path"]).read_bytes()
        assert checksum(data) == file["sha256"]
        raw_bytes += len(data)
        for index, row in enumerate(data.splitlines(keepends=True)):
            event_id += 1
            if file["mapping"] == "windows_json_v1":
                wire = json.loads(row)
                clock = datetime.fromisoformat(wire["TimeCreated"]) - EPOCH
                time_ms = (clock.days * 86400 + clock.seconds) * 1000 + clock.microseconds // 1000
                code = int(wire["EventID"])
                source = {"Security": "windows_security",
                          "Microsoft-Windows-Sysmon/Operational": "windows_sysmon"}[wire["Channel"]]
                kinds = {("windows_security", 4624): "logon_success",
                         ("windows_security", 4625): "logon_failed",
                         ("windows_sysmon", 1): "process_create"}
                kind = kinds.get((source, code), f"event_{code}")
                fields = wire.get("EventData", {}).copy()
                for field in ("TargetUserName", "User"):
                    if field in fields:
                        fields["user"] = fields[field]
                        break
                fields.update(host=wire["Computer"], event_id_native=code)
            else:
                source = "lanl_auth"
                columns = next(csv.reader([row.decode("utf-8")], strict=True))
                time_ms = int(columns[0]) * 1000
                names = ("source_user", "user", "source_host", "host",
                         "authentication_type", "logon_type", "orientation", "outcome")
                fields = {key: value for key, value in zip(names, columns[1:], strict=True)
                          if value and value != "?"}
                kind = {"Success": "logon_success", "Fail": "logon_failed", "?": "logon_unknown"}[columns[-1]]
            records.append({
                "schema_version": 1, "event_id": event_id, "ts_ms": time_ms,
                "source": source, "event_type": kind, "fields": fields,
                "provenance": {"dataset_id": manifest["dataset_id"], "source_file_sha256": file["sha256"],
                               "record_index": index, "raw_len_bytes": len(row), "mapping_version": file["mapping"]},
            })
    return sorted(records, key=lambda row: (row["ts_ms"], row["event_id"])), raw_bytes


def cli(*args, code=0):
    result = subprocess.run(["cargo", "run", "--quiet", "--locked", "--offline", "-p", "logration", "--",
                             *map(str, args)], cwd=ROOT, capture_output=True, check=False)
    if code != result.returncode:
        raise RuntimeError(f"Command exit {result.returncode}, expected {code}: {result.stderr.decode(errors='replace')}")
    return json.loads(result.stdout) if result.stdout else None


def run():
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ingest-", dir=build) as scratch:
        out = Path(scratch)
        for fixture in ("synthetic", "lanl-doc"):
            manifest = FIXTURES / fixture / "manifest.json"
            first, repeat = out / fixture, out / (fixture + "-repeat")
            reference, raw_bytes = expected(manifest)
            report = cli("normalize", manifest, "--out", first)
            report_again = cli("normalize", manifest, "--out", repeat)
            data = first.read_bytes()
            actual = [json.loads(line) for line in data.splitlines()]
            assert actual == reference
            assert repeat.read_bytes() == data
            assert report_again == report
            stats = report["stats"]
            assert stats["accepted"] == stats["read"] == len(reference)
            assert stats["raw_bytes"] == raw_bytes and stats["canonical_bytes"] == len(data)
            if fixture == "synthetic":
                assert stats["duplicate_contents"] == 2 and stats["accepted"] == 40
            cli("normalize", manifest, "--out", first, code=1)
            print(json.dumps({"fixture": fixture, "sha256": checksum(data), "report": report, "records": actual},
                             ensure_ascii=True))
        negative = FIXTURES / "negative" / "manifest.json"
        strict = out / "strict.jsonl"
        report = cli("normalize", negative, "--out", strict, code=2)
        assert not strict.exists()
        assert report["complete"] is False
        assert report["stats"]["rejected"] == 7
        assert report["stats"]["read"] == 11
        assert report["stats"]["accepted"] == 4
        partial = out / "partial.jsonl"
        partial_report = cli("normalize", negative, "--out", partial, "--allow-rejected")
        assert partial_report == report
        ids = {json.loads(line)["event_id"] for line in partial.read_bytes().splitlines()}
        assert ids == {1, 6, 7, 11}
        assert {entry["event_id"] for entry in report["quarantine"]} == {2, 3, 4, 5, 8, 9, 10}
        print(json.dumps({"fixture": "negative", "report": report, "accepted_ids": sorted(ids)}))


if __name__ == "__main__":
    run()
