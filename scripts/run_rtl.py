"""Compile and exercise LogRation RTL with authorized simulator tools."""

import argparse
from collections import defaultdict, deque
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile

from evidence import ROOT
from verify_abi import output_bytes, rust

RTL = ROOT / "rtl"
SOURCES = [RTL / name for name in (
    "core/state_bank.sv", "core/event_count_lane.sv", "core/policy_engine.sv",
    "stream/unpack.sv", "stream/pack.sv", "control/registers.sv", "top/logration_top.sv")]
PROFILES = [(1, 4, 4), (8, 64, 8), (16, 64, 8), (32, 64, 8)]
MUTATIONS = {
    "exclusive-window": ("event_count_lane.sv", "timestamp_q-oldest <= window_q",
                         "timestamp_q-oldest < window_q"),
    "ignore-retain": ("policy_engine.sv", "match_bit && retain[i]",
                      "match_bit && (retain[i] || retain[0])"),
    "alter-event-id": ("policy_engine.sv", "out_id <= event_id;",
                       "out_id <= event_id ^ 64'd1;"),
}
ENGINE_MISMATCH = re.compile(r"mismatch row\s+\d+: id\s+\w+/\w+ mask\s+\w+/\w+")


class EngineMismatch(RuntimeError):
    """The behavioral oracle reported an incorrect tag or alert mask."""


def xilinx_environment(root):
    env = os.environ.copy()
    lib = root / "lib" / "win64.o"
    bin_dir = root / "bin"
    native = bin_dir / "unwrapped" / "win64.o"
    mingw = root / "tps" / "mingw" / "6.2.0" / "win64.o" / "nt"
    mingw_paths = [mingw / "bin", mingw / "libexec" / "gcc" / "x86_64-w64-mingw32" / "6.2.0"]
    runtime = root / "tps" / "win64"
    java = runtime / "jre11.0.11_9"
    paths = [lib, native, bin_dir, runtime, java / "bin" / "server", java / "bin", *mingw_paths]
    env.update(RDI_APPROOT=str(root), HDI_APPROOT=str(root), RDI_BASEROOT=str(root.parent), RDI_DATADIR=str(root / "data"),
               RDI_LIBDIR=str(lib), RDI_BINDIR=str(bin_dir), XILINX_VIVADO=str(root),
               TCL_LIBRARY=str(root / "tps" / "tcl" / "tcl8.5"),
               RDI_PLATFORM="win64", RDI_OPT_EXT=".o",
               RDI_JAVAROOT=str(java),
               RDI_MINGW_LIB=os.pathsep.join(str(path) for path in mingw_paths),
               PATH=os.pathsep.join([*(str(path) for path in paths), env.get("PATH", "")]))
    return native, env


def execute(argv, scratch, env=None, timeout=120, engine=False):
    result = subprocess.run([str(arg) for arg in argv], cwd=scratch, env=env, capture_output=True,
                            text=True, errors="replace", timeout=timeout, check=False)
    print(result.stdout, end="", flush=True)
    print(result.stderr, end="", file=sys.stderr, flush=True)
    if engine and ENGINE_MISMATCH.search(result.stdout + result.stderr):
        raise EngineMismatch("RTL engine differed from the oracle")
    if result.returncode:
        raise RuntimeError(f"{Path(argv[0]).name} exited {result.returncode}")
    return result.stdout + result.stderr


def prepare_vectors(path, p, g, kmax, full):
    with path.open("w", encoding="ascii", newline="\n") as data:
        all_lanes = (1 << p) - 1
        candidate_mask = 3 & all_lanes
        directed = [(1, 0, 0, 1, all_lanes, 0), (2, 7, 0, 1, candidate_mask, candidate_mask),
                    (3, 8, 0, 1, all_lanes, candidate_mask), (4, 8, 0, 0, all_lanes, 0),
                    (5, 8, 1, 1, all_lanes, 0)]

        def reverse_candidates(mask):
            reversed_mask = mask & 1
            for lane in range(1, p):
                reversed_mask |= (mask >> lane & 1) << (p - lane)
            return reversed_mask

        adversarial = [
            directed,
            [(tag, stamp, g - 1 - group, matched, keep, mask)
             for tag, stamp, group, matched, keep, mask in directed],
            [(tag, stamp + (1 << 64) - 9, group, matched, keep, mask)
             for tag, stamp, group, matched, keep, mask in directed],
            [(tag, stamp, group, matched, reverse_candidates(keep), reverse_candidates(mask))
             for tag, stamp, group, matched, keep, mask in directed],
            [directed[0], (6, 1, 0, 0, all_lanes, 0), *directed[1:]],
        ]
        for events in adversarial:
            data.write(f"{len(events)} 2 7\n")
            for tag, stamp, group, matched, keep, mask in events:
                data.write(f"{tag:x} {stamp:x} {group} {matched} {keep:x} {mask:x}\n")
        for seed in range(25 if full else 3):
            rng = random.Random(10000 * p + seed)
            n = 1000 if full else 180
            k = [1, kmax, 2][seed % 3]
            w = [0, 7, 1000][seed % 3]
            data.write(f"{n} {k} {w:x}\n")
            times = defaultdict(deque)
            t = (1 << 64) - 5000 if seed == 3 else 0
            for row in range(n):
                t += rng.randrange(3)
                group = 0 if seed == 1 and row < 120 else rng.randrange(g)
                matched = 1 if seed == 1 and row < 120 else rng.randrange(2)
                keep = (1 << p) - 1 if row % 3 == 0 else rng.randrange(1 << p) | 1
                alerts = 0
                if matched:
                    for lane in range(p):
                        if keep & (1 << lane):
                            queue = times[group, lane]
                            queue.append(t)
                            while queue and t - queue[0] > w:
                                queue.popleft()
                            if len(queue) >= k:
                                alerts |= 1 << lane
                data.write(f"{row+1:x} {t:x} {group} {matched} {keep:x} {alerts:x}\n")


def mutated_sources(name, scratch):
    file, original, replacement = MUTATIONS[name]
    source = RTL / "core" / file
    content = source.read_text(encoding="utf-8")
    if content.count(original) != 1:
        raise RuntimeError(f"mutation {name} requires a single source match")
    output = scratch / file
    output.write_text(content.replace(original, replacement), encoding="utf-8", newline="\n")
    return [output if path == source else path for path in SOURCES]


def verify_cpu_vectors(path, binary, p, g):
    jobs = 0
    event_count = 0
    active = (1 << p) - 1
    with path.open(encoding="ascii") as vectors:
        for header in vectors:
            length_text, k_text, window_text = header.split()
            length, k, window = int(length_text), int(k_text), int(window_text, 16)
            events, expected = [], []
            for _ in range(length):
                tag, stamp, group, match, keep, alerts = next(vectors).split()
                tag = int(tag, 16)
                events.append((tag, int(stamp, 16), int(group), int(match), int(keep, 16)))
                expected.append(output_bytes(tag, int(alerts, 16)))
            observed = rust(binary, events, p, g, k, window, active)
            for row, (want, found) in enumerate(zip(expected, observed, strict=True), start=1):
                if want != found:
                    raise RuntimeError(f"P{p} job {jobs + 1}, row {row}: CPU {found} differs from Python {want}")
            jobs += 1
            event_count += length
    if jobs == 0:
        raise RuntimeError("no CPU vector jobs")
    print(f"CPU/Python matched P{p}/G{g}: {jobs} jobs, {event_count} events", flush=True)


def verilator_test(verilator, bench, options, sources, scratch, full, trace=False):
    top = bench.stem
    object_dir = scratch / f"obj_{top}"
    flags = ["--binary"]
    driver = []
    if full:
        flags = ["--cc", "--exe", "--build", "--coverage-line"]
        if top == "tb_top":
            flags += ["-CFLAGS", "-DLOGRATION_TB_TOP"]
        driver = [ROOT / "simulation" / "run_with_coverage.cpp"]
    if trace:
        flags.append("--trace")
    execute([verilator, *flags, "--timing", "--top-module", top, "--Mdir", object_dir, *options,
             *sources, bench, *driver], scratch)
    binary = f"V{top}" + (".exe" if os.name == "nt" else "")
    arguments = ["+trace"] if trace else []
    output = execute([object_dir / binary, *arguments], scratch, engine=top == "tb_engine")
    if full:
        kind = top.removeprefix("tb_")
        execute(["verilator_coverage", "--annotate", f"coverage-{kind}",
                 "--annotate-min", "1", "coverage.dat"], scratch)
        (scratch / "coverage.dat").rename(scratch / f"coverage-{kind}.dat")
    return output


def verify_profile(profile, scratch, full, vivado_root, syntax_only, sources=SOURCES,
                   cpu_binary=None, vectors_only=False, trace=False):
    p, g, k = profile
    bench = ROOT / "simulation" / "tb_engine.sv"
    bench_top = ROOT / "simulation" / "tb_top.sv"
    vectors = scratch / "vectors.txt"
    prepare_vectors(vectors, p, g, k, full)
    if cpu_binary is not None:
        verify_cpu_vectors(vectors, cpu_binary, p, g)
    if vectors_only:
        return
    expected = f"LOGRATION_ENGINE_PASS P={p} G={g} KMAX={k}"
    verilator = shutil.which("verilator")
    if verilator:
        options = [f"-DPROFILE_P={p}", f"-DPROFILE_G={g}", f"-DPROFILE_K={k}", f"-I{RTL}"]
        if syntax_only:
            execute([verilator, "--lint-only", "--timing", "--top-module", "tb_engine",
                     *options, *sources, bench, bench_top], scratch)
            return
        output = verilator_test(verilator, bench, options, sources, scratch, full, trace)
    elif vivado_root:
        native, env = xilinx_environment(vivado_root)
        env["RDI_CWD"] = str(scratch)
        options = [flag for name, value in zip(("PROFILE_P", "PROFILE_G", "PROFILE_K"), profile)
                   for flag in ("--define", f"{name}={value}")]
        execute([native / "xvlog.exe", "--sv", "--include", RTL, "--log", scratch / "xvlog.log",
                 *options, *sources, bench, bench_top], scratch, env)
        if syntax_only:
            return
        execute([native / "xelab.exe", "work.tb_engine", "--snapshot", "tb_engine", "--verbose", "2",
                 "--log", scratch / "xelab.log"], scratch, env)
        output = execute([native / "xsim.exe", "tb_engine", "-runall", "-log", scratch / "xsim.log"],
                         scratch, env, engine=True)
    else:
        raise FileNotFoundError("Verilator is unavailable; configure a working Vivado installation")
    if not re.search(re.escape(expected) + r" jobs=\d+ events=\d+", output) or "Fatal:" in output:
        raise RuntimeError("RTL testbench did not report a valid passing receipt")
    if p == 32:
        if verilator:
            top = verilator_test(verilator, bench_top, [f"-I{RTL}"], sources, scratch, full)
        else:
            execute([native / "xelab.exe", "work.tb_top", "--snapshot", "tb_top",
                     "--log", scratch / "xelab_top.log"], scratch, env)
            top = execute([native / "xsim.exe", "tb_top", "-runall", "-log", scratch / "xsim_top.log"], scratch, env)
        if "LOGRATION_TOP_PASS" not in top or "Fatal:" in top:
            raise RuntimeError("AXI top did not report a valid passing receipt")


def verify_mutations(root, vivado_root, syntax_only):
    profile = PROFILES[1]
    baseline = Path(tempfile.mkdtemp(prefix="mutation-baseline-", dir=root))
    verify_profile(profile, baseline, False, vivado_root, syntax_only)
    for name in MUTATIONS:
        scratch = Path(tempfile.mkdtemp(prefix=f"mutation-{name}-", dir=root))
        print(f"Mutation {name}, raw artifacts: {scratch.relative_to(ROOT)}", flush=True)
        try:
            verify_profile(profile, scratch, False, vivado_root, syntax_only,
                           mutated_sources(name, scratch), trace=True)
        except EngineMismatch:
            if shutil.which("verilator") and (scratch / "failure.vcd").stat().st_size == 0:
                raise RuntimeError(f"mutation {name} did not preserve a mismatch waveform")
            print(f"Mutation {name}: detected by the engine oracle", flush=True)
        else:
            if not syntax_only:
                raise RuntimeError(f"mutation {name} survived the engine oracle")
    if syntax_only:
        print("Syntax-only: mutation simulations did not run.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--vivado-root", type=Path)
    parser.add_argument("--syntax-only", action="store_true")
    parser.add_argument("--mutations", action="store_true")
    parser.add_argument("--vectors-only", action="store_true",
                        help="Compare the Python and Rust masks without running the simulator")
    parser.add_argument("--profile", type=int, choices=(1, 8, 16, 32))
    args = parser.parse_args()
    installed = shutil.which("vivado")
    vivado_root = args.vivado_root or (Path(installed).parent.parent if installed and os.name == "nt" else None)
    root = ROOT / "build" / "rtl"
    root.mkdir(parents=True, exist_ok=True)
    if args.mutations:
        if args.profile or args.full or args.vectors_only:
            parser.error("--mutations uses its own fixed profile and directed cases")
        verify_mutations(root, vivado_root, args.syntax_only)
        return
    profiles = [profile for profile in PROFILES if args.profile in (None, profile[0])]
    cpu_binary = None
    if args.vectors_only or (args.full and not args.syntax_only):
        argv = ["cargo", "build", "--locked", "--offline", "-p", "logration-hw-protocol",
                "--example", "abi_check"]
        execute(argv, ROOT)
        cpu_binary = ROOT / "target/debug/examples" / ("abi_check.exe" if os.name == "nt" else "abi_check")
    failures = 0
    for profile in profiles:
        scratch = Path(tempfile.mkdtemp(prefix=f"p{profile[0]}-", dir=root))
        print(f"RTL profile P{profile[0]}/G{profile[1]}/K{profile[2]} raw artifacts: {scratch.relative_to(ROOT)}", flush=True)
        try:
            verify_profile(profile, scratch, args.full, vivado_root, args.syntax_only,
                           cpu_binary=cpu_binary, vectors_only=args.vectors_only)
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
            print(f"RTL profile P{profile[0]} failed: {exc}", file=sys.stderr, flush=True)
            failures += 1
    if failures:
        raise RuntimeError(f"{failures} of {len(profiles)} profiles failed")
    if args.syntax_only:
        print("Syntax-only check complete. Simulation and formal evidence are separate.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"RTL verification failed: {exc}", file=sys.stderr)
        sys.exit(1)
