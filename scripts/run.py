"""Run a project check and preserve the actual command output."""

import argparse
import json
from pathlib import Path
import sys

from evidence import EVIDENCE, ROOT, capture, verify, write_json
from status import show

PHASES = {
    "P00": ["python", "-m", "unittest", "discover", "-s", "tests", "-v"],
    "P01": ["python", "scripts/verify_specs.py"],
    "P02": ["python", "scripts/verify_ingest.py"],
    "P03": ["python", "scripts/verify_replay.py", "--cases", "100"],
    "P04": ["python", "scripts/verify_replay.py", "--cases", "200"],
    "P05": ["python", "scripts/verify_optimize.py"],
    "P06": ["python", "scripts/preview_datasets.py"],
    "P07": ["cargo", "run", "--release", "--offline", "--locked", "-p", "logration-hw-protocol", "--example", "kernel_bench"],
    "P08": ["python", "scripts/verify_abi.py"],
    "P09": ["python", "scripts/run_rtl.py"],
    "P14": ["python", "scripts/verify_studio.py"],
}
TIERS = {
    ("software", False): ["python", "scripts/verify_software.py"],
    ("rtl", False): ["python", "scripts/run_rtl.py"],
    ("rtl", True): ["python", "scripts/run_rtl.py", "--full"],
    ("formal", False): ["python", "scripts/run_formal.py"],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("status")
    modes.add_parser("evidence-verify")
    phase = modes.add_parser("phase")
    phase.add_argument("phase", choices=[f"P{i:02}" for i in range(17)])
    phase.add_argument("--dry-run", action="store_true")
    tier = modes.add_parser("verify")
    tier.add_argument("--tier", choices=("software", "rtl", "formal"), required=True)
    tier.add_argument("--full", action="store_true")
    fpga = modes.add_parser("fpga-build")
    fpga.add_argument("--board", choices=("z2","zu"), default="z2")
    fpga.add_argument("--profile", required=True)
    fpga.add_argument("--timeout", type=int, default=7200)
    board = modes.add_parser("board-test")
    board.add_argument("--profile", required=True, choices=["local"])
    board.add_argument("--board", choices=("z2","zu"), default="z2")
    board.add_argument("--confirm-board", action="store_true")
    board.add_argument("--doctor-only", action="store_true")
    board.add_argument("--overlay", type=Path)
    benchmark = modes.add_parser("benchmark")
    benchmark.add_argument("--suite", choices=("public", "synthetic"), required=True)
    benchmark.add_argument("--backend", choices=("cpu", "fpga"), required=True)
    benchmark.add_argument("--confirm-board", action="store_true")
    benchmark.add_argument("--full", action="store_true")
    benchmark.add_argument("--board-bundle", type=Path)
    benchmark.add_argument("--board-receipt", type=Path)
    benchmark.add_argument("--end-to-end", action="store_true")
    check = modes.add_parser("exec", help="Capture a specific local command without using a shell")
    check.add_argument("--phase", required=True)
    check.add_argument("--task", required=True)
    check.add_argument("--timeout", type=float, default=120)
    check.add_argument("--input", action="append", default=[], type=Path)
    check.add_argument("argv", nargs=argparse.REMAINDER)
    args = parser.parse_args()

    if args.mode == "status":
        show()
        return 0
    if args.mode == "evidence-verify":
        try:
            entries = verify()
            write_json(EVIDENCE / "index.json", {"schema_version": 1, "runs": entries})
        except (ValueError, OSError, KeyError) as exc:
            print(exc, file=sys.stderr)
            return 1
        print(f"Verified {len(entries)} evidence runs")
        return 0
    if args.mode == "fpga-build":
        argv = ["python", "scripts/build_fpga.py", "--board", args.board, "--profile", args.profile,
                "--timeout", str(args.timeout)]
        phase_id, task, timeout, inputs = "P11", "P11.3", args.timeout + 60, []
    elif args.mode == "board-test":
        argv = ["python", "scripts/board_test.py", "--board", args.board, "--profile", args.profile]
        if args.confirm_board:
            argv.append("--confirm-board")
        if args.doctor_only:
            argv.append("--doctor-only")
        if args.overlay:
            argv.extend(("--overlay", str(args.overlay)))
        phase_id, task, timeout, inputs = "P12", "P12.3", 60 if args.doctor_only else 240, []
    elif args.mode == "benchmark":
        if args.backend == "fpga":
            if not all(path and path.is_file() for path in (args.board_bundle, args.board_receipt)):
                print("BLOCKED: provide matching --board-bundle and --board-receipt from an authorized board run",
                      file=sys.stderr)
                return 2
            inputs = [args.board_bundle.resolve(), args.board_receipt.resolve()]
            if any(not path.is_relative_to(ROOT) for path in inputs):
                parser.error("board bundle and receipt must be inside the repository")
            argv = ["python", "scripts/summarize_board_bench.py", "--bundle", str(args.board_bundle),
                    "--receipt", str(args.board_receipt)]
            if args.end_to_end:
                argv.append("--end-to-end")
            phase_id, task, timeout = "P13", "P13.2", 300
        elif args.suite == "public":
            source = ROOT / "datasets/cache/loghub-ssh-v8.tar.gz"
            if not source.is_file():
                print("BLOCKED: acquire the OpenSSH archive listed in docs/results/datasets.md", file=sys.stderr)
                return 2
            argv = ["python", "scripts/verify_openssh_background.py"]
        else:
            argv = PHASES["P07"]
            if args.full:
                argv = [*argv[:-1], "tiled_bench"]
        if args.backend == "cpu":
            phase_id, task, timeout, inputs = "P07", "P07.2", 300, []
    elif args.mode == "exec":
        argv = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
        inputs = [path.resolve() for path in args.input]
        if not argv or not 0 < args.timeout < float("inf"):
            parser.error("exec requires a command and a finite positive timeout")
        if any(not path.is_relative_to(ROOT) or not path.is_file() for path in inputs):
            parser.error("inputs must be files inside the repository")
        phase_id, task, timeout = args.phase, args.task, args.timeout
    else:
        inputs, timeout = [], 300
        if args.mode == "phase":
            phase_id, task = args.phase, args.phase
            argv = PHASES.get(phase_id)
            if args.dry_run:
                print(json.dumps({"phase": phase_id, "argv": argv, "status": "NOT_RUN"}))
                return 0
        else:
            phase_id, task = {"software": "P02", "rtl": "P10", "formal": "P10"}[args.tier], args.tier
            argv = TIERS.get((args.tier, args.full))
        if not argv:
            print(f"NOT_RUN: no runnable acceptance command for {task}", file=sys.stderr)
            return 2
    try:
        run_id, exit_code = capture(argv, phase_id, task, timeout, inputs=inputs)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    print(f"Evidence: evidence/runs/{run_id}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
