"""Run the local software, fixture and prepared-ABI regressions."""

import subprocess
import sys

from evidence import ROOT


def main():
    commands = [
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        ["cargo", "test", "--workspace", "--locked", "--offline", "--", "--nocapture"],
        [sys.executable, "scripts/verify_ingest.py"],
        [sys.executable, "scripts/verify_replay.py", "--cases", "200"],
        [sys.executable, "scripts/verify_optimize.py"],
        [sys.executable, "scripts/verify_abi.py"],
    ]
    for command in commands:
        print("Checking " + " ".join(command[1:]), flush=True)
        finished = subprocess.run(command, cwd=ROOT)
        if finished.returncode:
            return finished.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
