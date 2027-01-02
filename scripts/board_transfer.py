"""Validate and stage the board smoke job through the pinned SSH connection."""

import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

from evidence import ROOT, digest, write_json
from collect_vivado_reports import collect

BOARD_SOURCE = ROOT / "fpga/pynq-z2/board"


def read_handoff(path, shape, build_id):
    root = ET.parse(path).getroot()
    parameters = {}
    addresses = {}
    for name in ("engine", "dma", "ps"):
        if name == "ps":
            candidates = [module for module in root.findall(".//MODULE")
                          if any(param.attrib["NAME"].lower().startswith(("pcw_", "psu_"))
                                 for param in module.findall("PARAMETERS/PARAMETER"))]
            if len(candidates) != 1:
                raise ValueError("handoff does not contain one identifiable processing system")
            module = candidates[0]
        else:
            module, = root.findall(f".//MODULE[@INSTANCE='{name}']")
        parameters[name] = {param.attrib["NAME"].lower(): param.attrib["VALUE"]
                            for param in module.findall("PARAMETERS/PARAMETER")}
        if name != "ps":
            address, = {int(region.attrib["BASEVALUE"], 0) for region in
                        root.findall(f".//MEMRANGE[@INSTANCE='{name}']")
                        if region.attrib.get("MEMTYPE") == "REGISTER"}
            addresses[name] = address
    engine = parameters["engine"]
    if (int(engine["p"]), int(engine["g"]), int(engine["kmax"]), int(engine["build_id"], 16)) != (
        shape["policies"], shape["groups"], shape["kmax"], int(build_id, 16)
    ):
        raise ValueError("engine handoff profile or build ID does not match")
    dma = parameters["dma"]
    width = int(dma["c_sg_length_width"])
    if dma["c_include_sg"] != "0" or not 8 <= width <= 26:
        raise ValueError("handoff does not contain the supported DMA configuration")
    ps_params = parameters["ps"]
    ps_clock = ps_params.get("pcw_fpga0_peripheral_freqmhz",
                             ps_params.get("psu__crl_apb__pl0_ref_ctrl__freqmhz",
                                           ps_params.get("psu__crl_apb__pl0_ref_ctrl__actual_freqmhz")))
    if ps_clock is None or float(ps_clock) != shape["clock_mhz"]:
        raise ValueError("handoff clock differs from the build profile")
    return {"addresses": addresses, "dma_length_width": width}


def prepare(overlay):
    receipt = json.loads((overlay / "build.json").read_bytes())
    if receipt["exit_code"] != 0:
        raise ValueError("overlay build did not pass")
    for name in ("timing.rpt", "timing_summary.tsv", "drc.rpt"):
        if digest(overlay / name) != receipt["artifacts"][name]["sha256"]:
            raise ValueError("board verification report differs from the build receipt")
    timing = collect(overlay)
    for field in ("setup_wns_ns", "hold_whs_ns"):
        if timing.get(field) is None or timing[field] < 0:
            raise ValueError("overlay lacks a passing setup and hold timing receipt")
    for field in ("setup_failing_endpoints", "hold_failing_endpoints", "critical_drc", "error_drc",
                  "unconstrained_endpoints", "no_clock_pins"):
        if timing[field] != 0:
            raise ValueError("overlay has failing or unverified timing and design checks")
    shape = receipt["profile"]
    hashes = {name: digest(overlay / name) for name in ("logration.bit", "logration.hwh")}
    if any(value != receipt["artifacts"][name]["sha256"] for name, value in hashes.items()):
        raise ValueError("bitstream or HWH differs from the build receipt")
    layout = read_handoff(overlay / "logration.hwh", shape, receipt["build_id"])
    profiles = json.loads((BOARD_SOURCE.parent / "profiles.json").read_bytes())
    profile, = (name for name, value in profiles.items() if value == shape)
    completed = subprocess.check_output([sys.executable, "scripts/prepare_board_smoke.py", "--profile", profile],
                                        cwd=ROOT)
    smoke = json.loads(completed)
    location = ROOT / smoke["directory"]
    config = {**smoke, **layout, "build_id": receipt["build_id"], "hashes": hashes}
    config.pop("directory")
    write_json(location / "job.json", config)
    payload = {name: overlay / name for name in hashes}
    payload.update({name: BOARD_SOURCE / name for name in ("run.py", "abi.py", "protocol.py")})
    payload.update({path.name:path for path in location.iterdir() if path.suffix == ".bin"})
    payload["job.json"] = location / "job.json"
    return location, config, payload


def transfer(arguments, board, overlay):
    location, config, payload = prepare(overlay)
    if sum(path.stat().st_size for path in payload.values()) > (32 << 20):
        raise ValueError("board smoke transfer exceeds 32 MiB")
    data = {name:base64.b64encode(path.read_bytes()).decode("ascii") for name, path in payload.items()}
    wire = repr(json.dumps({"work_root":board["work_root"], "files":data}))
    source = (BOARD_SOURCE / "staged_smoke.py").read_bytes() + b"\nmain(" + wire.encode("ascii") + b")\n"
    result = subprocess.run(arguments, input=source, capture_output=True, timeout=200, check=False)
    (location / "remote.stdout").write_bytes(result.stdout)
    (location / "remote.stderr").write_bytes(result.stderr)
    if result.returncode:
        raise ValueError("remote smoke did not finish successfully; private diagnostics are in the smoke directory")
    report = json.loads(result.stdout)
    for index in range(len(config["batches"])):
        name = f"actual-{index}.bin"
        actual = base64.b64decode(report["files"][name], validate=True)
        (location / name).write_bytes(actual)
        if actual != (location / f"expected-{index}.bin").read_bytes():
            raise ValueError("returned smoke output disagrees with the host oracle")
    measurement = report["measurement"]
    if (measurement["backend_actual"], measurement["events"], measurement["build_id"]) != (
        "fpga", config["events"], config["build_id"]
    ):
        raise ValueError("hardware smoke receipt does not match the authorized job")
    public = dict(measurement, local_artifacts=location.relative_to(ROOT).as_posix())
    write_json(location / "board-receipt.json", public)
    return public
