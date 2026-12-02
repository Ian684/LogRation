import ast
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

BOARD = Path(__file__).resolve().parents[1] / "fpga/pynq-z2/board"
sys.path.insert(0, str(BOARD))
import protocol
from run import register_range, wait_until


class BoardProtocolTests(unittest.TestCase):
    def test_python36_syntax(self):
        for script in BOARD.glob("*.py"):
            ast.parse(script.read_text(encoding="utf-8"), filename=str(script), feature_version=(3, 6))

    def test_valid_input_output(self):
        wire = struct.pack("<QQQQ", 8, 100, 1 << 32, 3)
        ids, order = protocol.input_records(wire, 2, 2, 3)
        self.assertEqual((ids, order), ([8], (100, 8)))
        protocol.verify_output(struct.pack("<QQ", 8, 3), ids, 3)

    def test_verified_hwh_register_address(self):
        with tempfile.TemporaryDirectory() as folder:
            hwh = Path(folder) / "overlay.hwh"
            hwh.write_text('<SYSTEM><MEMRANGE INSTANCE="engine" MEMTYPE="REGISTER" '
                           'BASEVALUE="0x40000000" HIGHVALUE="0x40000fff"/></SYSTEM>', encoding="utf-8")
            self.assertEqual(register_range(hwh, "engine", 0x40000000), (0x40000000, 4096))
            with self.assertRaises(ValueError):
                register_range(hwh, "engine", 0x40400000)

    def test_batch_bound_and_empty(self):
        self.assertEqual(protocol.transfer_bounds(7, 8), (224, 112))
        with self.assertRaises(ValueError):
            protocol.transfer_bounds(8, 8)
        with self.assertRaises(ValueError):
            protocol.transfer_bounds(0, 8)

    def test_finite_board_wait(self):
        for timeout in (0, float("inf"), float("nan")):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                wait_until(lambda: True, timeout)
        with patch("run.time.monotonic", side_effect=[0, 0.25, 1]), patch("run.time.sleep") as sleep:
            with self.assertRaises(TimeoutError):
                wait_until(lambda: False, 1)
            sleep.assert_called_once()

    def test_invalid_group_and_mask(self):
        for descriptor, mask in [(3, 3), (1 << 33, 3), (0, 0), (0, 5)]:
            with self.subTest(descriptor=descriptor, mask=mask), self.assertRaises(ValueError):
                protocol.input_records(struct.pack("<QQQQ", 8, 100, descriptor, mask), 2, 2, 3)

    def test_repeated_tag_across_batches(self):
        known = set()
        record = struct.pack("<QQQQ", 8, 100, 0, 1)
        _, order = protocol.input_records(record, 1, 1, 1, seen=known)
        with self.assertRaises(ValueError):
            protocol.input_records(record, 1, 1, 1, order, known)

    def test_output_errors_are_not_success(self):
        for key, descriptor in [(1, 0), (8, 4), (8, 1 << 32), (8, 1 << 48)]:
            with self.subTest(key=key, descriptor=descriptor), self.assertRaises(ValueError):
                protocol.verify_output(struct.pack("<QQ", key, descriptor), [8], 3)
