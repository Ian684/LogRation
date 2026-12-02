"""Stage a single authorized board job in an isolated work directory."""

import base64
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def main(wire):
    request = json.loads(wire)
    root = Path(request["work_root"]).expanduser()
    if not root.is_absolute() or root.is_symlink() or root.resolve() != root:
        raise ValueError("board work root must be an absolute non-symlink directory")
    root.mkdir(mode=0o700, exist_ok=True)
    if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise ValueError("board work root must be private to the SSH user")
    with (root / "smoke.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        directory = Path(tempfile.mkdtemp(prefix="smoke-", dir=str(root)))
        for name, content in request["files"].items():
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name):
                raise ValueError("invalid staged file name")
            with (directory / name).open("xb") as artifact:
                artifact.write(base64.b64decode(content, validate=True))
        command = [sys.executable, "run.py", "--authorize-overlay"]
        if os.geteuid() != 0 and not os.access("/dev/mem", os.R_OK | os.W_OK):
            command[:0] = ["sudo", "-n"]
        # The job directory is private; files from a privileged driver must still be readable by the SSH user.
        os.umask(0o022)
        with (directory / "driver.stderr").open("wb") as stderr:
            completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=stderr, cwd=str(directory))
        (directory / "driver.stdout").write_bytes(completed.stdout)
        if completed.returncode:
            error = (directory / "driver.stderr").read_bytes()
            print(json.dumps({"driver_exit_code":completed.returncode,
                              "stdout":base64.b64encode(completed.stdout).decode("ascii"),
                              "stderr":base64.b64encode(error).decode("ascii")}))
            sys.exit(1)
        outputs = {path.name:base64.b64encode(path.read_bytes()).decode("ascii")
                   for path in directory.glob("actual-*.bin")}
        print(json.dumps({"measurement":json.loads(completed.stdout.splitlines()[-1]), "files":outputs}))
