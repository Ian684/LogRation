"""Convert a bounded Windows XML capture to the supported Windows JSONL mapping."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import xml.etree.ElementTree as ET

NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"
CHANNELS = {"Security", "Microsoft-Windows-Sysmon/Operational"}
LIMIT = 8 << 20


def convert(payload):
    if len(payload) > LIMIT:
        raise ValueError("XML capture exceeds 8 MiB")
    text = payload.decode("utf-8-sig")
    if "<!" in text or "<?" in text:
        raise ValueError("XML declarations, entities and processing instructions are unsupported")
    root = ET.fromstring("<capture>" + text + "</capture>")
    rows, excluded = [], Counter()
    digest = sha256(payload).hexdigest()
    for index, event in enumerate(root):
        if event.tag != NS + "Event":
            raise ValueError("expected namespaced Windows Event elements")
        system = event.find(NS + "System")
        if system is None:
            raise ValueError("event has no System element")
        channel = system.findtext(NS + "Channel")
        if channel not in CHANNELS:
            excluded[channel or "missing_channel"] += 1
            continue
        time = system.find(NS + "TimeCreated")
        code = system.findtext(NS + "EventID")
        computer = system.findtext(NS + "Computer")
        if time is None or not time.get("SystemTime") or not code or not computer:
            raise ValueError(f"event {index} lacks required System fields")
        fields = {}
        for data in event.findall(NS + "EventData/" + NS + "Data"):
            name = data.get("Name")
            if not name or name in fields:
                raise ValueError(f"event {index} has unnamed or duplicate Data fields")
            fields[name] = data.text or ""
        if "LogRationXmlOrigin" in fields:
            raise ValueError("reserved conversion provenance field")
        fields["LogRationXmlOrigin"] = [digest, index]
        rows.append({"Channel": channel, "EventID": int(code), "Computer": computer,
                     "TimeCreated": time.get("SystemTime"), "EventData": fields})
    if not rows:
        raise ValueError("capture has no events in supported channels")
    wire = b"".join(json.dumps(row, ensure_ascii=True, separators=(",", ":")).encode() + b"\n"
                    for row in rows)
    return wire, {"converter": "windows_xml_to_jsonl_v1", "source_sha256": digest,
                  "source_bytes": len(payload), "input_events": len(root),
                  "selected_events": len(rows), "excluded_channels": dict(excluded),
                  "output_sha256": sha256(wire).hexdigest(), "output_bytes": len(wire),
                  "selection": "complete Security and Sysmon channels in source order",
                  "byte_boundary": "normalizer raw bytes refer to derived JSONL"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    with args.source.open("rb") as source:
        wire, receipt = convert(source.read(LIMIT + 1))
    args.out.mkdir()
    (args.out / "events.jsonl").write_bytes(wire)
    manifest = {"schema_version": 1, "dataset_id": "xml-" + receipt["source_sha256"][:16],
                "files": [{"path": "events.jsonl", "mapping": "windows_json_v1",
                           "sha256": receipt["output_sha256"]}]}
    for name, value in (("manifest.json", manifest), ("conversion.json", receipt)):
        (args.out / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
