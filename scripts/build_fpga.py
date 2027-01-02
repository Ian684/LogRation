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
from run_rtl import SOURCES
from collect_vivado_reports import collect

Z2_FPGA = ROOT / "fpga" / "pynq-z2"
ZU_FPGA = ROOT / "fpga" / "pynq-zu"
WINDOWS_LAUNCH = (
    "$arguments = @(ConvertFrom-Json $env:LOGRATION_VIVADO_ARGS); "
    "& $env:LOGRATION_VIVADO_LAUNCHER @arguments; exit $LASTEXITCODE"
)


def launch(executable, args, *, cwd, **options):
    values = [str(executable), *(str(arg) for arg in args)]
    if os.name == "nt":
        # The vendor launcher calls nested batch files that expand their arguments.
        if any(any(char in value for char in '"%!?^&|<>()\r\n') for value in values):
            raise ValueError("Vivado batch arguments contain unsupported command characters")
        shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        if not shell.is_file():
            raise FileNotFoundError("PowerShell is required to invoke the Windows Vivado launcher")
        options["env"] = dict(os.environ, LOGRATION_VIVADO_LAUNCHER=values[0],
                              LOGRATION_VIVADO_ARGS=json.dumps(values[1:]))
        command = [str(shell), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", WINDOWS_LAUNCH]
    else:
        command = values
    return subprocess.run(command, cwd=cwd, **options)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board", choices=("z2","zu"), default="z2")
    parser.add_argument("--profile")
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--vivado-root", type=Path)
    parser.add_argument("--timeout", type=int, default=7200)
    args = parser.parse_args()
    if (not args.profile and not args.probe) or args.timeout <= 0:
        parser.error("choose a profile or device probe and a finite timeout")
    board_fpga = ZU_FPGA if args.board == "zu" else Z2_FPGA
    profiles = json.loads((board_fpga / "profiles.json").read_text(encoding="utf-8"))
    if args.profile and args.profile not in profiles:
        parser.error(f"profile {args.profile} is not registered for board {args.board}")
    root = ROOT / "build" / "fpga"
    root.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(root).free < 2 << 30:
        raise ValueError("insufficient space for Vivado")
    scratch = Path(tempfile.mkdtemp(prefix=(args.profile or "probe") + "-", dir=root))
    print(f"Build evidence directory: {scratch.relative_to(ROOT)}", flush=True)
    executable = shutil.which("vivado")
    if os.name == "nt" and (args.vivado_root or executable):
        vendor = args.vivado_root or Path(executable).parent.parent
        executable = vendor / "bin" / "vivado.bat"
    if not executable or not Path(executable).is_file():
        raise FileNotFoundError("Vivado launcher unavailable")
    version_result = launch(executable, ["-version"], cwd=scratch, timeout=45,
                            capture_output=True, text=True, errors="replace")
    if version_result.returncode:
        print(version_result.stdout + version_result.stderr, file=sys.stderr, end="")
        raise ValueError("Vivado launcher did not report its version")
    version = version_result.stdout
    print(version, flush=True)
    if "v2022.2" not in version:
        raise ValueError("this overlay targets the Vivado 2022.2 board and IP toolchain")
    command = ["-mode", "batch", "-log", scratch / "vivado.log", "-nojournal", "-source"]
    if args.probe:
        probe = ROOT / "scripts" / ("probe_zu_part.tcl" if args.board == "zu" else "probe_z2_part.tcl")
        result = launch(executable, [*command, probe], cwd=scratch,
                        timeout=args.timeout, stdout=subprocess.PIPE, text=True, errors="replace")
        print(result.stdout, end="", flush=True)
        expected = "LOGRATION_PART=xczu5eg-sfvc784-1-e" if args.board == "zu" else "LOGRATION_PART=xc7z020clg400-1"
        if result.returncode or expected not in result.stdout:
            raise ValueError("Vivado did not confirm the required board part")
        return
    profile = profiles[args.profile]
    tcl = board_fpga / "tcl" / "build_overlay.tcl"
    source_hash = sha256()
    for path in sorted([*SOURCES, tcl, board_fpga/"tcl/logration_module.v", ROOT/"rtl/abi_defs.svh", Z2_FPGA/"abi.json"]):
        source_hash.update(str(path.relative_to(ROOT)).encode())
        source_hash.update(path.read_bytes())
    source_hash.update(json.dumps(profile, sort_keys=True).encode())
    build_id = source_hash.hexdigest()[:16]
    dimensions = [str(profile[key]) for key in ("policies", "groups", "kmax", "clock_mhz")]
    outcome = launch(executable, [*command, tcl, "-tclargs", ROOT, scratch, *dimensions, build_id],
                     cwd=scratch, timeout=args.timeout)
    artifacts = {item.name: {"bytes": item.stat().st_size, "sha256": digest(item)}
                 for item in sorted(scratch.iterdir()) if item.is_file()}
    code = outcome.returncode
    if code == 0 and not all(artifacts.get(item, {}).get("bytes") for item in ("logration.bit", "logration.hwh")):
        print("Vivado did not produce a complete bitstream/HWH pair", file=sys.stderr)
        code = 1
    write_json(scratch / "build.json", {"profile": profile, "tool_version": version, "build_id": build_id,
                                       "exit_code": code, "artifacts": artifacts,
                                       "parsed_reports": collect(scratch)})
    sys.exit(code)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Vivado build blocked or failed: {exc}", file=sys.stderr)
        sys.exit(1)
