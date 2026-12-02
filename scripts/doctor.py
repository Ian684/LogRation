"""Inventory the development tools without installing or configuring them."""

import argparse
import ctypes
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import tomllib
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
TOOLS = {
    "git": (["--version"], "P00"),
    "python": (["--version"], "P00–P16"),
    "rustup": (["--version"], "P02"),
    "rustc": (["--version"], "P02–P08/P14"),
    "cargo": (["--version"], "P02–P08/P14"),
    "node": (["--version"], "P14"),
    "npm": (["--version"], "P14"),
    "vivado": (["-version"], "P11"),
    "vitis_hls": (["-version"], "optional tooling"),
    "verilator": (["--version"], "P09/P10"),
    "yosys": (["-V"], "P10"),
    "sby": (["--version"], "P10"),
    "z3": (["--version"], "P10"),
    "ssh": (["-V"], "P12/P13"),
    "scp": ([], "P12/P13"),
    "wsl": (["--list", "--quiet"], "optional Linux runtime"),
}


def redact(value):
    for path, label in [(ROOT, "<repo>"), (Path.home(), "<home>")]:
        for spelling in (str(path), path.as_posix()):
            value = value.replace(spelling, label)
    return value


def probe(argv, cwd, timeout=20, ok=(0,)):
    argv = [str(arg) for arg in argv]
    if os.name == "nt" and Path(argv[0]).suffix.lower() in {".bat", ".cmd"}:
        # Only trusted tool paths and fixed diagnostic arguments reach cmd.exe.
        if any(any(char in arg for char in '&|<>^%!"\r\n') for arg in argv):
            return {"status": "BLOCKED", "exit_code": None, "output": "Unsafe batch argument"}
        command = subprocess.list2cmdline(argv)
        argv = f'cmd.exe /d /v:off /s /c "{command}"'
    try:
        completed = subprocess.run(
            argv, cwd=cwd, timeout=timeout,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "BLOCKED", "exit_code": None, "output": redact(str(exc))}
    raw = completed.stdout
    encoding = "utf-16-le" if b"\x00" in raw else "utf-8"
    return {
        "status": "PASS" if completed.returncode in ok else "BLOCKED",
        "exit_code": completed.returncode,
        "output": redact(raw.decode(encoding, errors="replace").strip()),
    }


def memory_bytes():
    if os.name != "nt":
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    # MEMORYSTATUSEX comprises two DWORDs followed by seven DWORDLONGs.
    status = (ctypes.c_uint64 * 8)()
    ctypes.cast(status, ctypes.POINTER(ctypes.c_uint32))[0] = ctypes.sizeof(status)
    return int(status[1]) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None


def network():
    checks = {}
    for url in ("https://index.crates.io/config.json", "https://registry.npmjs.org/-/ping"):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=8) as response:
                checks[url] = {"status": "PASS", "http_status": response.status}
        except (OSError, ValueError) as exc:
            checks[url] = {"status": "BLOCKED", "reason": redact(str(exc))}
    return checks


def inventory():
    config = ROOT / "configs" / "local.toml"
    overrides = tomllib.loads(config.read_text(encoding="utf-8")).get("tools", {}) if config.exists() else {}
    report = {"os": platform.system(), "arch": platform.machine(),
              "cpu_cores": os.cpu_count(), "memory_bytes": memory_bytes(),
              "disk_free_bytes": shutil.disk_usage(ROOT).free, "tools": {}, "checks": {}}
    paths = {}
    with tempfile.TemporaryDirectory(prefix="doctor-", dir=ROOT / "build") as tmp:
        work = Path(tmp)
        for name, (args, phase) in TOOLS.items():
            executable = overrides.get(name) or (sys.executable if name == "python" else shutil.which(name))
            if executable and any(symbol in str(executable) for symbol in '&|<>^%!"\r\n'):
                executable = None
            result = probe([executable, *args], work, ok=(0, 1) if name == "scp" else (0,)) if executable else {}
            if executable:
                paths[name] = executable
            report["tools"][name] = {
                "available": bool(executable), "path": redact(str(executable)) if executable else None,
                "version": next((line for line in result.get("output", "").splitlines()
                                 if not line.startswith(("warn:", "info:"))), None)
                if result.get("status") == "PASS" and name not in {"scp", "wsl"} else None,
                "status": result.get("status", "BLOCKED"), "required_for": phase,
                "reason": None if result.get("status") == "PASS" else result.get("output") or "Executable not found or path rejected",
            }
        checks = report["checks"]
        (work / "test.py").write_text("print(6 * 7)\n", encoding="utf-8")
        (work / "test.js").write_text("console.log(6 * 7)\n", encoding="utf-8")
        (work / "main.rs").write_text('fn main() { println!("{}", 6 * 7); }\n', encoding="utf-8")
        checks["python_compile"] = probe([sys.executable, "-m", "py_compile", "test.py"], work)
        for name, argv in [
            ("node", ["--check", "test.js"]),
            ("rustc", ["main.rs", "-o", "smoke.exe" if os.name == "nt" else "smoke"]),
            ("vivado", ["-mode", "batch", "-nolog", "-nojournal", "-source", ROOT / "scripts" / "probe_part.tcl"]),
        ]:
            checks[name] = probe([paths[name], *argv], work, 90) if name in paths else {
                "status": "BLOCKED", "output": "Executable not found"
            }
        if checks["rustc"]["status"] == "PASS":
            checks["rust_smoke"] = probe([work / ("smoke.exe" if os.name == "nt" else "smoke")], work)
        if checks["vivado"]["status"] == "PASS" and "LOGRATION_PART=xc7z020clg400-1" not in checks["vivado"]["output"]:
            checks["vivado"]["status"] = "BLOCKED"
    report["network"] = network()
    report["board"] = {"status": "NOT_RUN", "reason": "Board connection and overlay ownership require a separate authorized profile"}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print the full inventory as JSON")
    args = parser.parse_args()
    (ROOT / "build").mkdir(exist_ok=True)
    report = inventory()
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=True))
    else:
        for name, entry in report["tools"].items():
            print(name, entry["status"], entry["version"] or entry["reason"])


if __name__ == "__main__":
    main()
