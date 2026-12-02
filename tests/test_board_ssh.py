import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from board_test import doctor_arguments
from evidence import ROOT


class BoardSshArguments(unittest.TestCase):
    def test_connection_uses_only_explicit_host_and_pinned_host_keys(self):
        scratch = ROOT / "build"
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as folder:
            identity = Path(folder) / "board key"
            known_hosts = Path(folder) / "board hosts"
            identity.touch()
            known_hosts.touch()
            board = {"host": "pynq.example", "user": "xilinx", "port": 2222,
                     "key_path": str(identity), "known_hosts": str(known_hosts)}
            args = doctor_arguments(board)
            self.assertEqual(args[:3], ["ssh", "-F", os.devnull])
            self.assertIn("StrictHostKeyChecking=yes", args)
            self.assertIn(f'UserKnownHostsFile="{known_hosts.resolve().as_posix()}"', args)
            self.assertIn(f"GlobalKnownHostsFile={os.devnull}", args)
            self.assertEqual(args[-4:], ["--", "pynq.example", "python3", "-"])
            for bad_host in ("-oProxyCommand=echo", "user@somewhere", "host;other"):
                with self.subTest(bad_host=bad_host), self.assertRaises(ValueError):
                    doctor_arguments(dict(board, host=bad_host))


if __name__ == "__main__":
    unittest.main()
