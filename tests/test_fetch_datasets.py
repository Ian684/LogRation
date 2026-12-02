from hashlib import sha256
import io
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from fetch_datasets import fetch


class Reply(io.BytesIO):
    status = 206
    headers = {"Content-Range": "bytes 3-5/6"}

    def geturl(self):
        return "https://raw.githubusercontent.com/example/data/a/file.txt"


class FetchTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "build").mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / "build")
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.manifest = {"url": Reply().geturl(), "file": "sample.bin", "bytes": 6,
                         "expected_sha256": sha256(b"abcdef").hexdigest(),
                         "version": "a", "license": "synthetic test"}

    def test_dry_run(self):
        fetch(self.manifest, self.directory, 6, False, True)
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_rejects_traversal(self):
        with self.assertRaisesRegex(ValueError, "file name"):
            fetch(dict(self.manifest, file="../bad"), self.directory, 6, False, True)

    def test_rejects_large_file(self):
        with self.assertRaisesRegex(ValueError, "download cap"):
            fetch(self.manifest, self.directory, 5, False, True)

    def test_resumes_exact_range(self):
        partial = self.directory / "sample.bin.part"
        partial.write_bytes(b"abc")
        fetch(self.manifest, self.directory, 6, True, False, lambda request, **kwargs: Reply(b"def"))
        self.assertEqual((self.directory / "sample.bin").read_bytes(), b"abcdef")
        self.assertFalse(partial.exists())

    def test_mismatch_retains_diagnostic(self):
        partial = self.directory / "sample.bin.part"
        partial.write_bytes(b"abc")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            fetch(self.manifest, self.directory, 6, True, False, lambda request, **kwargs: Reply(b"xyz"))
        self.assertEqual(partial.read_bytes(), b"abcxyz")
        self.assertFalse((self.directory / "sample.bin").exists())
