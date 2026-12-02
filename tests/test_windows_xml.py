import sys
from pathlib import Path
import json
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from convert_windows_xml import convert, LIMIT


def event(channel="Security", data=""):
    return ("<Event xmlns='http://schemas.microsoft.com/win/2004/08/events/event'><System>"
            f"<Channel>{channel}</Channel><EventID>4739</EventID><Computer>fixture</Computer>"
            "<TimeCreated SystemTime='2024-01-01T00:00:00Z'/></System>"
            f"<EventData>{data}</EventData></Event>").encode()


class WindowsXml(unittest.TestCase):
    def test_selection_preserves_original_position_and_duplicates(self):
        raw = event() + event("Other") + event()
        wire, receipt = convert(raw)
        rows = [json.loads(line) for line in wire.splitlines()]
        self.assertEqual(receipt["input_events"], 3)
        self.assertEqual(receipt["excluded_channels"], {"Other": 1})
        self.assertEqual([r["EventData"]["LogRationXmlOrigin"][1] for r in rows], [0, 2])
        self.assertEqual(convert(raw), (wire, receipt))

    def test_entities_and_bad_input_rejected(self):
        for raw in (b"<!DOCTYPE a>", b"<?xml version='1.0'?>", b"<Event/>", b"x" * (LIMIT + 1),
                    event("Other"), event(data="<Data Name='x'>1</Data><Data Name='x'>2</Data>")):
            with self.subTest(raw=raw[:40]), self.assertRaises(ValueError):
                convert(raw)

    def test_unicode_and_xml_escaping(self):
        wire, _ = convert(event(data="<Data Name='name'>&lt;value&gt; &#x4e2d;</Data>"))
        self.assertEqual(json.loads(wire)["EventData"]["name"], "<value> 中")


if __name__ == "__main__":
    unittest.main()
