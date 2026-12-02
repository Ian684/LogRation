"""Check board execution prerequisites and fail explicitly if unavailable."""

import argparse
import json
from pathlib import Path
import sys
import tomllib

from evidence import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=["local"], required=True)
    parser.add_argument("--confirm-board", action="store_true")
    parser.add_argument("--overlay", type=Path)
    args = parser.parse_args()
    cfg = ROOT / "configs" / "local.toml"
    if not args.confirm_board:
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
            blocker = "Remote deployment and evidence retrieval have not passed verification"
    print(json.dumps({"status":"BLOCKED", "reason":blocker}))
    return 2


if __name__ == "__main__":
    sys.exit(main())
