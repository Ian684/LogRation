"""Verify committed source from an isolated detached worktree."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4

from evidence import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--npm-cache", type=Path, default=os.environ.get("LOGRATION_NPM_CACHE"))
    args = parser.parse_args()
    destination = ROOT / "build" / ("clean-" + uuid4().hex[:10])
    destination.parent.mkdir(exist_ok=True)
    print(f"Clean worktree: {destination.relative_to(ROOT)}", flush=True)
    subprocess.run(["git", "worktree", "add", "--detach", str(destination), "HEAD"],
                   cwd=ROOT, check=True)
    print(subprocess.check_output(["git","rev-parse","HEAD"], cwd=destination).decode().strip(), flush=True)
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if npm is None:
        raise RuntimeError("npm is unavailable")
    install = [npm,"--prefix","apps/studio","ci","--offline","--ignore-scripts","--no-audit","--no-fund"]
    if args.npm_cache:
        install.extend(("--cache", str(args.npm_cache)))
    commands = [
        install,
        [npm,"--prefix","apps/studio","run","build"],
        [sys.executable,"scripts/run.py","evidence-verify"],
        [sys.executable,"scripts/run.py","verify","--tier","software"],
        ["cargo","run","--locked","--offline","-p","logration","--","replay",
         "--dataset","datasets/fixtures/synthetic/manifest.json","--rules","rules/examples/demo.json",
         "--policies","policies/examples/demo.json","--out","build/clean-demo"],
        [sys.executable,"scripts/run.py","evidence-verify"],
    ]
    for command in commands:
        subprocess.run(command, cwd=destination, check=True)


if __name__ == "__main__":
    main()
