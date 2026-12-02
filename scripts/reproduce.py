"""Check an evidence receipt and rerun a known project phase."""

import argparse
import json
import sys

from evidence import EVIDENCE, ROOT, digest, verify
from run import PHASES
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    entries = {entry["run_id"]: entry for entry in verify()}
    if args.run_id not in entries:
        raise ValueError("unknown evidence run ID")
    path = EVIDENCE / "runs" / args.run_id
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    for item in manifest["inputs"]:
        candidate = (ROOT / item["id"]).resolve()
        if not candidate.is_relative_to(ROOT) or not candidate.is_file() or digest(candidate) != item["sha256"]:
            raise ValueError("recorded input bytes do not match this worktree")
    phase = manifest["phase"]
    argv = PHASES.get(phase)
    command = json.loads((path / "command.json").read_text(encoding="utf-8"))
    if command.get("argv") != argv:
        raise ValueError("receipt was not produced by a registered phase command")
    print(f"Source receipt verified. Rerunning {phase} in the current toolchain.", flush=True)
    return subprocess.run([sys.executable, "scripts/run.py", "phase", phase], cwd=ROOT).returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError) as exc:
        print(exc, file=sys.stderr)
        sys.exit(2)
