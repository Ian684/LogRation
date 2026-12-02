"""Invoke bounded proof and cover checks with the installed formal toolchain."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4
from evidence import ROOT
from run_rtl import execute, xilinx_environment


def check_source(vivado_root):
    installed = shutil.which("vivado")
    if not vivado_root and installed and os.name == "nt":
        vivado_root = Path(installed).parent.parent
    if not vivado_root:
        print("BLOCKED: configure Vivado to check the harness syntax", file=sys.stderr)
        return 127
    native, env = xilinx_environment(vivado_root)
    directory = ROOT / "build" / "formal" / f"syntax-{uuid4().hex[:8]}"
    directory.mkdir(parents=True)
    env["RDI_CWD"] = str(directory)
    paths = ("rtl/core/state_bank.sv", "rtl/core/event_count_lane.sv", "rtl/core/policy_engine.sv",
             "rtl/stream/pack.sv", "formal/engine_formal.sv", "formal/pack_formal.sv")
    execute([native / "xvlog.exe", "--sv", "--define", "FORMAL", *(ROOT / path for path in paths)], directory, env)
    print("Syntax-only: bounded checks were not run.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--syntax-only", action="store_true")
    parser.add_argument("--vivado-root", type=Path)
    args = parser.parse_args()
    if args.syntax_only:
        return check_source(args.vivado_root)
    missing = [name for name in ("sby", "yosys", "z3") if shutil.which(name) is None]
    if missing:
        print("BLOCKED: required formal executables unavailable: " + ", ".join(missing), file=sys.stderr)
        return 127
    result = 0
    for design in ("pack", "engine"):
        for task in ("bmc", "cover"):
            directory = ROOT / "build" / "formal" / f"{design}-{task}-{uuid4().hex[:8]}"
            directory.parent.mkdir(parents=True, exist_ok=True)
            print(f"{design} {task}: {directory.relative_to(ROOT)}", flush=True)
            checked = subprocess.run(["sby", "-d", str(directory), f"formal/{design}.sby", task], cwd=ROOT)
            if checked.returncode:
                result = checked.returncode
    return result


if __name__ == "__main__":
    sys.exit(main())
