"""Run the vendor batch tool and record actual overlay build artifacts."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from evidence import ROOT, digest, write_json
from run_rtl import SOURCES, xilinx_environment
from collect_vivado_reports import collect

FPGA = ROOT / "fpga" / "pynq-z2"


def main():
    profiles = json.loads((FPGA / "profiles.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=profiles)
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--vivado-root", type=Path)
    parser.add_argument("--timeout", type=int, default=7200)
    args = parser.parse_args()
    if (not args.profile and not args.probe) or args.timeout <= 0:
        parser.error("choose a profile or device probe and a finite timeout")
    root = ROOT / "build" / "fpga"
    root.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(root).free < 2 << 30:
        raise ValueError("insufficient space for Vivado")
    scratch = Path(tempfile.mkdtemp(prefix=(args.profile or "probe") + "-", dir=root))
    print(f"Build evidence directory: {scratch.relative_to(ROOT)}", flush=True)
    executable = shutil.which("vivado")
    if os.name == "nt" and (args.vivado_root or executable):
        vendor = args.vivado_root or Path(executable).parent.parent
        bin_dir, env = xilinx_environment(vendor)
        executable = str(bin_dir / "vivado.exe")
    else:
        env = os.environ.copy()
    if not executable:
        raise FileNotFoundError("Vivado executable unavailable")
    env["RDI_CWD"] = str(scratch)
    version = subprocess.run([executable, "-version"], cwd=scratch, env=env, timeout=45, check=True,
                             capture_output=True, text=True, errors="replace").stdout
    print(version, flush=True)
    if "v2022.2" not in version:
        raise ValueError("this overlay targets the Vivado 2022.2 board and IP toolchain")
    command = [executable, "-mode", "batch", "-log", str(scratch / "vivado.log"), "-nojournal", "-source"]
    if args.probe:
        subprocess.run([*command, ROOT / "scripts" / "probe_part.tcl"], cwd=scratch, env=env,
                       timeout=args.timeout, check=True)
        return
    profile = profiles[args.profile]
    tcl = FPGA / "tcl" / "build_overlay.tcl"
    source_hash = sha256()
    for path in sorted([*SOURCES, tcl, ROOT/"rtl/abi_defs.svh", FPGA/"abi.json"]):
        source_hash.update(str(path.relative_to(ROOT)).encode())
        source_hash.update(path.read_bytes())
    source_hash.update(json.dumps(profile, sort_keys=True).encode())
    build_id = source_hash.hexdigest()[:16]
    dimensions = [str(profile[key]) for key in ("policies", "groups", "kmax", "clock_mhz")]
    outcome = subprocess.run([*command, tcl, "-tclargs", ROOT, scratch, *dimensions, build_id],
                             cwd=scratch, env=env, timeout=args.timeout, check=False)
    artifacts = {item.name: {"bytes": item.stat().st_size, "sha256": digest(item)}
                 for item in sorted(scratch.iterdir()) if item.is_file()}
    write_json(scratch / "build.json", {"profile": profile, "tool_version": version, "build_id": build_id,
                                       "exit_code": outcome.returncode, "artifacts": artifacts,
                                       "parsed_reports": collect(scratch)})
    sys.exit(outcome.returncode)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Vivado build blocked or failed: {exc}", file=sys.stderr)
        sys.exit(1)
