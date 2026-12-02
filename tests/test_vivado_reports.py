from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from collect_vivado_reports import collect


class VivadoReportTests(unittest.TestCase):
    def test_missing_reports_remain_unknown(self):
        self.assertTrue(all(value is None for value in collect(ROOT / "build/nonexistent-vivado-report").values()))

    def test_timing_and_summary_parsing(self):
        (ROOT / "build").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
            scratch = Path(tmp)
            (scratch/"timing.rpt").write_text(
                "WNS(ns) TNS(ns) TNS Failing Endpoints TNS Total Endpoints WHS(ns) THS(ns) THS Failing Endpoints THS Total Endpoints\n"
                "------- ------- --------------------- ------------------- ------- ------- --------------------- -------------------\n"
                " -0.250 -1.500 6 127 0.086 0.000 0 127\n", encoding="utf-8")
            (scratch/"utilization.rpt").write_text("| Slice LUTs | 1,264 |\n| DSPs | 0 |\n", encoding="utf-8")
            result = collect(scratch)
            self.assertEqual(result["setup_wns_ns"], -0.25)
            self.assertEqual(result["setup_failing_endpoints"], 6)
            self.assertEqual(result["hold_whs_ns"], 0.086)
            self.assertEqual(result["hold_failing_endpoints"], 0)
            self.assertEqual(result["lut"], 1264)
            self.assertEqual(result["dsp"], 0)
            self.assertIsNone(result["unconstrained_endpoints"])
