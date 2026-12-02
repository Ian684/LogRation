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

    def test_routed_hierarchy_and_drc_severities(self):
        (ROOT / "build").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
            scratch = Path(tmp)
            (scratch / "utilization.rpt").write_text(
                "| Instance | Module | Total LUTs | FFs | RAMB36 | RAMB18 | DSP Blocks |\n"
                "| overlay_wrapper | (top) | 8,645 | 5266 | 34 | 2 | 0 |\n"
                "| dma | axi_dma | 1200 | 2000 | 2 | 1 | 0 |\n", encoding="utf-8")
            (scratch / "timing.rpt").write_text(
                "1. checking no_clock (0)\n4. checking unconstrained_internal_endpoints (2)\n", encoding="utf-8")
            (scratch / "drc.rpt").write_text(
                "Violations found: 4\n| EXAMPLE-1 | Critical Warning | Sample | 1 |\n"
                "| EXAMPLE-2 | Warning | Sample | 3 |\n", encoding="utf-8")
            result = collect(scratch)
            self.assertEqual((result["lut"], result["ff"], result["bram_tiles"], result["dsp"]), (8645, 5266, 35, 0))
            self.assertEqual((result["no_clock_pins"], result["unconstrained_endpoints"]), (0, 2))
            self.assertEqual((result["critical_drc"], result["error_drc"]), (1, 0))
