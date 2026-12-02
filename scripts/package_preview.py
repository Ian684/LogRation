"""Package a local Windows preview and smoke-test the packaged executable."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from board_transfer import prepare
from evidence import ROOT, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overlay", type=Path, help="Include a locally verified, same-build bitstream/HWH pair")
    args = parser.parse_args()
    if sys.platform != "win32":
        raise RuntimeError("this package recipe expects a Windows release executable")
    output = ROOT / "build" / "deliverables"
    output.mkdir(exist_ok=True, parents=True)
    commit = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT).decode().strip()
    bundle = output / ("LogRation-0.1.0-windows-preview-" + commit[:8] + ".zip")
    if bundle.exists() or bundle.with_suffix(".zip.sha256").exists():
        raise FileExistsError(bundle)
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", "Cargo.toml", "Cargo.lock",
                    "crates", "apps/studio", "docs/results/board_status.json"], cwd=ROOT, check=True)
    target = ROOT / "build" / "preview-target"
    subprocess.run(["cargo", "build", "--release", "--locked", "--offline",
                    "--target-dir", str(target)], cwd=ROOT, check=True)
    subprocess.run(["npm.cmd", "--prefix", "apps/studio", "run", "build"], cwd=ROOT, check=True)
    executable = target / "release" / "logration.exe"
    studio = ROOT / "apps" / "studio" / "dist"
    if not executable.is_file() or not (studio / "index.html").is_file():
        raise RuntimeError("the release build did not produce the expected executable and Studio assets")
    archived = subprocess.check_output(["git","archive","--format=zip","--prefix=LogRation/",commit],cwd=ROOT)
    manifest = {"source_commit":commit,"version":"0.1.0","label":"local engineering preview","files":{}}
    board = prepare(args.overlay) if args.overlay else None
    with ZipFile(BytesIO(archived)) as source, ZipFile(bundle, "x", compression=ZIP_DEFLATED) as package:
        def put(name, content):
            package.writestr(name, content)
            manifest["files"][name] = {"sha256":sha256(content).hexdigest(),"size":len(content)}
        for item in source.infolist():
            if not item.is_dir() and not item.filename.startswith("LogRation/evidence/"):
                put(item.filename, source.read(item))
        put("LogRation/bin/logration.exe", executable.read_bytes())
        for file in sorted(studio.rglob("*")):
            if file.is_file():
                put("LogRation/apps/studio/dist/" + file.relative_to(studio).as_posix(), file.read_bytes())
        if board:
            _, configuration, payload = board
            prefix = "LogRation/overlays/" + configuration["build_id"] + "/"
            for name in ("logration.bit", "logration.hwh"):
                content = payload[name].read_bytes()
                if sha256(content).hexdigest() != configuration["hashes"][name]:
                    raise RuntimeError("overlay changed while packaging")
                put(prefix + name, content)
            fields = ("build_id", "policies", "groups", "kmax", "clock_mhz", "hashes", "addresses", "dma_length_width")
            metadata = {name:configuration[name] for name in fields}
            put(prefix + "overlay.json", json.dumps(metadata, indent=2).encode())
        package.writestr("LogRation/preview-manifest.json", json.dumps(manifest, indent=2))
    with tempfile.TemporaryDirectory(prefix="package-smoke-", dir=ROOT / "build") as tmp:
        with ZipFile(bundle) as package:
            if package.testzip() is not None:
                raise RuntimeError("zip CRC verification failed")
            for name, expected in manifest["files"].items():
                wire = package.read(name)
                if len(wire) != expected["size"] or sha256(wire).hexdigest() != expected["sha256"]:
                    raise RuntimeError("preview archive member mismatch")
            package.extractall(tmp)
        root = Path(tmp) / "LogRation"
        cli = root / "bin" / "logration.exe"
        subprocess.run([cli,"--version"],cwd=root,check=True)
        doctor = json.loads(subprocess.check_output([cli, "doctor", "--json"], cwd=root))
        if not all(doctor[key] for key in (
            "cpu_replay", "demo_dataset_valid", "demo_rules_readable", "studio_assets_present"
        )):
            raise RuntimeError("packaged CPU demo or Studio assets are unavailable")
        (root / "build").mkdir()
        subprocess.run([cli,"benchmark","--dataset","datasets/fixtures/synthetic/manifest.json",
                        "--rules","rules/examples/demo.json","--policies","policies/examples/demo.json",
                        "--out","build/package-demo"],cwd=root,check=True)
        result = json.loads((root/"build/package-demo/impacts.json").read_text(encoding="utf-8"))
        profile = json.loads((root / "build/package-demo/replay-profile.json").read_text(encoding="utf-8"))
        if profile["events"] != 40 or profile["wall_ns"] <= 0 or profile["dataset_sha256"] != result["run"]["dataset_sha256"]:
            raise RuntimeError("packaged benchmark did not measure the demo fixture")
        report = subprocess.check_output(
            [cli, "report", "build/package-demo", "--format", "json"], cwd=root
        )
        if json.loads(report)["impacts"] != result:
            raise RuntimeError("packaged report disagrees with replay output")
        csv = subprocess.check_output(
            [cli, "report", "build/package-demo", "--format", "csv"], cwd=root
        ).decode("utf-8")
        if '"keep_all"' not in csv:
            raise RuntimeError("packaged CSV did not include the baseline")
        print(json.dumps({"policies":len(result["policies"]),
                          "baseline_alerts":result["policies"][0]["impact"]["baseline"]}))
    checksum = digest(bundle)
    with bundle.with_suffix(".zip.sha256").open("x", encoding="ascii") as receipt:
        receipt.write(f"{checksum}  {bundle.name}\n")
    print(json.dumps({"file":bundle.relative_to(ROOT).as_posix(),"sha256":checksum,
                      "files_verified":len(manifest["files"]),"source_commit":commit}))


if __name__ == "__main__":
    main()
