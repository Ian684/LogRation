"""Check board execution prerequisites and fail explicitly if unavailable."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib

from evidence import ROOT
from board_transfer import transfer


def doctor_arguments(board):
    host = board.get("host", "")
    user = board.get("user", "")
    port = board.get("port", 22)
    if (not isinstance(host, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.:-]{0,252}", host)
            or not isinstance(user, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,63}", user)
            or type(port) is not int or not 1 <= port <= 65535):
        raise ValueError("invalid board hostname, username, or SSH port")
    configured_paths = [board.get(name) for name in ("key_path", "known_hosts")]
    if any(not isinstance(path, str) or not path for path in configured_paths):
        raise ValueError("SSH identity and verified known_hosts files are required")
    identity, known_hosts = [Path(path).expanduser() for path in configured_paths]
    if not identity.is_file() or not known_hosts.is_file():
        raise ValueError("SSH identity and verified known_hosts files must exist")
    hosts_path = known_hosts.resolve().as_posix()
    if any(character in hosts_path for character in ('"', "\r", "\n", "%", "$")):
        raise ValueError("known_hosts path contains unsupported SSH configuration characters")
    return ["ssh", "-F", os.devnull, "-o", "BatchMode=yes",
            "-o", "StrictHostKeyChecking=yes", "-o", "IdentitiesOnly=yes",
            "-o", "PasswordAuthentication=no", "-o", "KbdInteractiveAuthentication=no",
            "-o", "ConnectTimeout=10", "-o", f'UserKnownHostsFile="{hosts_path}"',
            "-o", f"GlobalKnownHostsFile={os.devnull}",
            "-i", str(identity), "-p", str(port), "-l", user, "--", host, "python3", "-"]


def remote_doctor(board):
    source = ROOT / "fpga/pynq-z2/board/doctor.py"
    result = subprocess.run(doctor_arguments(board), input=source.read_bytes(),
                            capture_output=True, timeout=30, check=False)
    if result.returncode:
        # SSH diagnostics can contain the private endpoint and filesystem paths.
        message = result.stderr.decode(errors="replace").lower()
        reasons = ("host key verification failed", "permission denied", "connection refused",
                   "connection timed out", "could not resolve hostname")
        matched = next((reason for reason in reasons if reason in message), "SSH or board doctor failed")
        raise ValueError(matched)
    report = json.loads(result.stdout)
    if report.get("system") != "Linux" or not report.get("allocate_available"):
        raise ValueError("board runtime lacks Linux or the PYNQ allocation API")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=["local"], required=True)
    parser.add_argument("--board", choices=("z2","zu"), default="z2")
    parser.add_argument("--confirm-board", action="store_true")
    parser.add_argument("--overlay", type=Path)
    parser.add_argument("--doctor-only", action="store_true")
    args = parser.parse_args()
    cfg = ROOT / "configs" / "local.toml"
    if args.doctor_only and cfg.is_file():
        try:
            with cfg.open("rb") as stream:
                board = tomllib.load(stream).get("board", {})
            print(json.dumps({"status": "PASS", "board_runtime": remote_doctor(board)}))
            return 0
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            # Only fixed messages are safe for the evidence directory.
            blocker = str(exc) if type(exc) is ValueError else type(exc).__name__
    elif args.doctor_only:
        blocker = "No authorized configs/local.toml board profile"
    elif not args.confirm_board:
        blocker = "Requires explicit authorization to program a dedicated board"
    elif not cfg.is_file():
        blocker = "No authorized configs/local.toml board profile"
    elif not args.overlay or not args.overlay.joinpath("logration.bit").is_file() or not args.overlay.joinpath("logration.hwh").is_file():
        blocker = "No verified same-build bitstream/HWH pair supplied"
    else:
        with cfg.open("rb") as stream:
            board = tomllib.load(stream).get("board", {})
        if not board.get("allow_reprogram") or not all(board.get(key) for key in (
            "host", "user", "key_path", "known_hosts", "work_root"
        )):
            blocker = "Board profile is incomplete or reprogramming is disabled"
        else:
            try:
                remote_doctor(board)
                result = transfer(doctor_arguments(board), board, args.overlay)
                print(json.dumps({"status":"PASS", "board":args.board, "board_smoke":result}))
                return 0
            except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                blocker = str(exc) if type(exc) is ValueError else type(exc).__name__
    print(json.dumps({"status":"BLOCKED", "reason":blocker}))
    return 2


if __name__ == "__main__":
    sys.exit(main())
