from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evidence import ROOT, capture, verify


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "build").mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / "build")
        self.addCleanup(temp.cleanup)
        self.evidence = Path(temp.name)

    def run_check(self, argv, timeout=30):
        run, code = capture(argv, "P00", "P00.3", timeout, directory=self.evidence)
        return self.evidence / "runs" / run, code

    def test_success_and_tampering(self):
        run, code = self.run_check([sys.executable, "-c", "print(42)"])
        self.assertEqual(code, 0)
        self.assertEqual((run / "stdout.log").read_text().strip(), "42")
        self.assertEqual(verify(self.evidence)[0]["status"], "PASS")
        with (run / "stdout.log").open("ab") as stream:
            stream.write(b"changed")
        with self.assertRaisesRegex(ValueError, "changed file stdout.log"):
            verify(self.evidence)

    def test_failed_command_keeps_exit_code_and_stderr(self):
        run, code = self.run_check([sys.executable, "-c",
                                    "import sys; print('failure',file=sys.stderr); sys.exit(7)"])
        self.assertEqual(code, 7)
        self.assertEqual((run / "stderr.log").read_text().strip(), "failure")
        self.assertEqual(verify(self.evidence)[0]["status"], "FAIL")

    def test_timeout(self):
        _, code = self.run_check([sys.executable, "-c", "import time; time.sleep(30)"], 0.5)
        self.assertEqual(code, 124)
        self.assertEqual(verify(self.evidence)[0]["status"], "FAIL")

    def test_missing_tool(self):
        _, code = self.run_check(["logration-unsupported-tool-9dd35113"])
        self.assertEqual(code, 127)
        self.assertEqual(verify(self.evidence)[0]["status"], "BLOCKED")

    def test_path_escape(self):
        run, _ = self.run_check([sys.executable, "-c", "pass"])
        with (run / "SHA256SUMS").open("a", encoding="ascii") as stream:
            stream.write("0" * 64 + "  ../manifest.json\n")
        with self.assertRaisesRegex(ValueError, "unsafe"):
            verify(self.evidence)
