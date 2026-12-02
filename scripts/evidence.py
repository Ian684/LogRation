"""Capture command outputs and verify the immutable evidence directory."""

from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from time import monotonic
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
REQUIRED = {"manifest.json", "command.json", "stdout.log", "stderr.log", "results.json"}


def utc():
    return datetime.now(timezone.utc)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def write_json(path, data):
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def git(*args):
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=False)
    return result.stdout if result.returncode == 0 else b""


def capture(argv, phase, task, timeout, directory=EVIDENCE, inputs=(), backend_actual=None,
            input_kind="not_applicable", seed=None):
    start = utc()
    run_id = start.strftime("%Y%m%dT%H%M%S.%fZ") + "-" + uuid4().hex[:12]
    runs = directory / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    staging = runs / ("." + run_id)
    staging.mkdir()
    executable = shutil.which(argv[0])
    windows_batch = executable and os.name == "nt" and Path(executable).suffix.lower() in {".bat", ".cmd"}
    commit = git("rev-parse", "HEAD").decode().strip() or None
    diff = git("diff", "HEAD", "--binary", "--", ".", ":(exclude)evidence")
    untracked = git("ls-files", "--others", "--exclude-standard", "-z",
                    "--", ".", ":(exclude)evidence").split(b"\0")
    diff_hash = sha256(diff)
    for file in sorted(filter(None, untracked)):
        path = ROOT / os.fsdecode(file)
        if path.is_file() and not path.is_symlink():
            diff_hash.update(file + b"\0" + digest(path).encode())
    command = {"argv": argv, "cwd": ".", "timeout_seconds": timeout}
    write_json(staging / "command.json", command)
    write_json(staging / "running.json", {"run_id": run_id, "started_at": start.isoformat(),
                                        "phase": phase, "task": task})
    input_hashes = [{"id": path.relative_to(ROOT).as_posix(), "sha256": digest(path), "bytes": path.stat().st_size}
                    for path in inputs]
    elapsed_start = monotonic()
    reason = None
    code = None
    with (staging / "stdout.log").open("wb") as stdout, (staging / "stderr.log").open("wb") as stderr:
        if executable is None:
            status, reason, runner_code = "BLOCKED", "Executable not found", 127
        elif windows_batch:
            status, reason, runner_code = (
                "BLOCKED", "Windows batch command requires a native executable or a safe launcher", 126
            )
        else:
            try:
                result = subprocess.run([executable, *argv[1:]], cwd=ROOT, shell=False,
                                        stdout=stdout, stderr=stderr, timeout=timeout, check=False)
                code = result.returncode
                status, runner_code = ("PASS" if code == 0 else "FAIL"), code
            except subprocess.TimeoutExpired:
                status, reason, runner_code = "FAIL", "Timeout", 124
            except OSError as exc:
                platform_error = f", winerror {exc.winerror}" if getattr(exc, "winerror", None) else ""
                status, reason, runner_code = "BLOCKED", f"Failed to start executable (errno {exc.errno}{platform_error})", 126
    results = {"status": status, "exit_code": code, "runner_exit_code": runner_code,
               "elapsed_seconds": monotonic() - elapsed_start, "reason": reason}
    manifest = {
        "schema_version": 1, "run_id": run_id, "phase": phase, "task": task,
        "started_at": start.isoformat(), "ended_at": utc().isoformat(), "status": status,
        "exit_code": code, "git_commit": commit,
        "dirty_diff_sha256": diff_hash.hexdigest() if diff or any(untracked) else None,
        "command_file": "command.json", "tool_versions": {"runner_python": os.sys.version.split()[0]},
        "inputs": input_hashes, "backend_requested": backend_actual, "backend_actual": backend_actual,
        "dataset_kind": input_kind, "seed": seed,
        "config_sha256": digest(staging / "command.json"), "bitstream_sha256": None,
        "metrics_file": "results.json", "stdout": "stdout.log", "stderr": "stderr.log",
        "limitations": [reason] if reason else [], "artifacts": [],
    }
    write_json(staging / "manifest.json", manifest)
    write_json(staging / "results.json", results)
    (staging / "SHA256SUMS").write_text(
        "".join(f"{digest(staging / name)}  {name}\n" for name in sorted(REQUIRED)),
        encoding="ascii", newline="\n",
    )
    (staging / "running.json").unlink()
    staging.rename(runs / run_id)
    return run_id, runner_code


def verify(directory=EVIDENCE):
    entries = []
    runs = directory / "runs"
    for run in sorted(runs.iterdir()) if runs.exists() else []:
        if run.name.startswith("."):
            raise ValueError(f"Run is unfinished or interrupted: {run.name}")
        sums = run / "SHA256SUMS"
        if run.is_symlink() or not run.is_dir() or sums.is_symlink():
            raise ValueError(f"Unsafe evidence directory: {run.name}")
        names = set()
        for line in sums.read_text(encoding="ascii").splitlines():
            match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.-]+)", line)
            if not match:
                raise ValueError(f"{run.name}: unsafe or malformed checksum entry")
            expected, name = match.groups()
            if name in names or name in {".", "..", "SHA256SUMS"}:
                raise ValueError(f"{run.name}: invalid or duplicate name {name}")
            names.add(name)
            path = run / name
            if path.is_symlink() or not path.is_file() or digest(path) != expected:
                raise ValueError(f"{run.name}: missing or changed file {name}")
        if not REQUIRED <= names or names | {"SHA256SUMS"} != {item.name for item in run.iterdir()}:
            raise ValueError(f"{run.name}: incorrect evidence inventory")
        manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
        if manifest["run_id"] != run.name:
            raise ValueError(f"{run.name}: manifest ID mismatch")
        entries.append({**{key: manifest[key] for key in ("run_id", "phase", "task", "status")},
                        "sha256": digest(sums)})
    return entries
