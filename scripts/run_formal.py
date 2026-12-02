"""Invoke bounded proof and cover checks with the installed formal toolchain."""

import shutil
import subprocess
import sys
from uuid import uuid4
from evidence import ROOT


def main():
    missing = [name for name in ("sby", "yosys", "z3") if shutil.which(name) is None]
    if missing:
        print("BLOCKED: required formal executables unavailable: " + ", ".join(missing), file=sys.stderr)
        return 127
    for task in ("bmc", "cover"):
        directory = ROOT / "build" / "formal" / f"pack-{task}-{uuid4().hex[:8]}"
        directory.parent.mkdir(parents=True, exist_ok=True)
        checked = subprocess.run(["sby", "-d", str(directory), "formal/pack.sby", task], cwd=ROOT)
        if checked.returncode:
            return checked.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
