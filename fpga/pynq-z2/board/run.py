"""Run a verified profile on a board explicitly delegated to this job."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import time
import xml.etree.ElementTree as ET

import abi
import protocol

DMA_OFFSETS = (0, 0x30)
DMA_ERROR_BITS = 0x770


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def wait_until(check, timeout):
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("hardware wait requires a finite positive timeout")
    end = time.monotonic() + timeout
    while not check():
        if time.monotonic() >= end:
            raise TimeoutError("finite hardware wait expired")
        time.sleep(0.0002)


def reg64(read, low, high):
    return read(low) | read(high) << 32


def register_range(hwh, instance, expected_address):
    ranges = {(int(item.attrib["BASEVALUE"], 0), int(item.attrib["HIGHVALUE"], 0))
              for item in ET.parse(str(hwh)).getroot().iter("MEMRANGE")
              if item.get("INSTANCE") == instance and item.get("MEMTYPE") == "REGISTER"}
    if len(ranges) != 1:
        raise ValueError("expected one register range for {} in the verified HWH".format(instance))
    start, end = ranges.pop()
    if start != expected_address or end < start + 3:
        raise ValueError("unexpected hardware handoff address for {}".format(instance))
    return start, end - start + 1


def open_runtime(directory, configuration):
    from pynq import MMIO, Overlay
    from pynq.ps import Clocks
    bit, hwh = directory / "logration.bit", directory / "logration.hwh"
    for path in (bit, hwh):
        if digest(path) != configuration["hashes"][path.name]:
            raise ValueError("overlay files do not match the verified build receipt")
    overlay = Overlay(str(bit), download=False)
    ips = overlay.ip_dict
    engine_address, engine_length = register_range(hwh, "engine", configuration["addresses"]["engine"])
    dma_address, _ = register_range(hwh, "dma", configuration["addresses"]["dma"])
    if "engine" in ips and ips["engine"]["phys_addr"] != engine_address:
        raise ValueError("PYNQ engine address differs from the verified HWH")
    if "dma" not in ips or ips["dma"]["phys_addr"] != dma_address:
        raise ValueError("PYNQ does not expose the verified DMA; discovered IPs: {}".format(sorted(ips)))
    dma_parameters = {key.lower(): value for key, value in ips["dma"]["parameters"].items()}
    if int(dma_parameters["c_sg_length_width"]) != configuration["dma_length_width"]:
        raise ValueError("unexpected DMA length width")
    overlay.download()
    engine = MMIO(engine_address, engine_length)
    clock_mhz = float(Clocks.fclk0_mhz)
    if not abs(clock_mhz - configuration["clock_mhz"]) <= 0.5:
        raise ValueError("live FCLK0 differs from the verified overlay profile")
    return engine, overlay.dma, clock_mhz


def prepare_job(directory, configuration):
    p, g, kmax = (configuration[name] for name in ("policies", "groups", "kmax"))
    k, window, active = (configuration[name] for name in ("threshold", "window_ms", "active_mask"))
    if not 1 <= k <= kmax or not 0 <= window < 1 << 64:
        raise ValueError("invalid window or threshold")
    seen = set()
    previous = None
    batches = []
    for index, desc in enumerate(configuration["batches"]):
        path = directory / ("batch-{}.bin".format(index))
        send_bytes, output_bytes = protocol.transfer_bounds(desc["events"], configuration["dma_length_width"])
        if path.stat().st_size != send_bytes or digest(path) != desc["sha256"]:
            raise ValueError("batch file size or hash differs from input manifest")
        record = path.read_bytes()
        ids, previous = protocol.input_records(record, p, g, active, previous, seen)
        expected_path = directory / ("expected-{}.bin".format(index))
        if expected_path.stat().st_size != output_bytes:
            raise ValueError("expected output length differs from input manifest")
        if "expected_sha256" in desc and digest(expected_path) != desc["expected_sha256"]:
            raise ValueError("expected output hash differs from input manifest")
        expected = expected_path.read_bytes()
        protocol.verify_output(expected, ids, active)
        batches.append((record, ids, expected))
    if not batches:
        raise ValueError("no batches provided")

    return batches


def run(directory, configuration, timeout, runtime=None, batches=None, retain_actual=True, output_buffers=None):
    from pynq import allocate
    import numpy as np

    p, g, kmax = (configuration[name] for name in ("policies", "groups", "kmax"))
    k, window, active = (configuration[name] for name in ("threshold", "window_ms", "active_mask"))
    if batches is None:
        batches = prepare_job(directory, configuration)
    engine, dma, clock_mhz = runtime if runtime is not None else open_runtime(directory, configuration)
    engine_profile = (engine.read(abi.REG_ABI_VERSION), engine.read(abi.REG_PARAM_P),
                      engine.read(abi.REG_PARAM_G), engine.read(abi.REG_PARAM_KMAX),
                      reg64(engine.read, abi.REG_BUILD_ID_LO, abi.REG_BUILD_ID_HI))
    if engine_profile != (abi.ABI_VERSION, p, g, kmax, int(configuration["build_id"], 16)):
        raise RuntimeError("FPGA reported unexpected ABI, parameters or build identity")

    def check_engine(flag):
        status = engine.read(abi.REG_STATUS)
        if status & abi.STATUS_ERROR:
            raise RuntimeError("engine error {}".format(engine.read(abi.REG_ERROR_CODE)))
        return status & flag

    def dma_idle():
        states = [dma.mmio.read(offset + 4) for offset in DMA_OFFSETS]
        if any(status & DMA_ERROR_BITS for status in states):
            raise RuntimeError("DMA reported channel error")
        return all(status & 2 for status in states)

    transfer_started = time.perf_counter()
    checked_output_seconds = 0
    engine.write(abi.REG_CTRL, abi.CTRL_CLEAR)
    wait_until(lambda: check_engine(abi.STATUS_IDLE), timeout)
    for reg, value in ((abi.REG_W_LO, window & 0xffffffff), (abi.REG_W_HI, window >> 32),
                       (abi.REG_K, k), (abi.REG_ACTIVE_MASK, active)):
        engine.write(reg, value)
    engine.write(abi.REG_CTRL, abi.CTRL_START_JOB)
    wait_until(lambda: check_engine(abi.STATUS_JOB_READY), timeout)
    outputs = []
    events = 0
    for index, (record, ids, expected) in enumerate(batches):
        send = allocate(shape=(len(record),), dtype=np.uint8)
        try:
            receive = allocate(shape=(len(expected),), dtype=np.uint8)
        except BaseException:
            send.freebuffer()
            raise
        launched = False
        try:
            if send.physical_address % 8 or receive.physical_address % 8:
                raise RuntimeError("DMA buffers must be 64-bit aligned")
            send[:] = np.frombuffer(record, dtype=np.uint8)
            engine.write(abi.REG_BATCH_EVENTS, len(ids))
            started = time.perf_counter()
            launched = True
            dma.recvchannel.transfer(receive)
            engine.write(abi.REG_CTRL, abi.CTRL_START_BATCH)
            dma.sendchannel.transfer(send)
            def complete():
                done = check_engine(abi.STATUS_DONE)
                return dma_idle() and done
            wait_until(complete, timeout)
            launched = False
            receive.invalidate()
            actual = receive.tobytes()
            protocol.verify_output(actual, ids, active)
            check_started = time.perf_counter()
            if retain_actual:
                with (directory / ("actual-{}.bin".format(index))).open("xb") as raw:
                    raw.write(actual)
            if actual != expected:
                raise RuntimeError("board output differs from expected per-record masks")
            if output_buffers is not None:
                output_buffers.append(actual)
            checked_output_seconds += time.perf_counter() - check_started
            events += len(ids)
            for lo, hi in ((abi.REG_IN_COUNT_LO, abi.REG_IN_COUNT_HI), (abi.REG_OUT_COUNT_LO, abi.REG_OUT_COUNT_HI)):
                if reg64(engine.read, lo, hi) != events:
                    raise RuntimeError("engine counters disagree with completed transfers")
            outputs.append({"index":index,"events":len(ids),"elapsed_ns":int((time.perf_counter()-started)*1e9),
                            "cycles_total":reg64(engine.read, abi.REG_CYCLES_LO, abi.REG_CYCLES_HI)})
        except BaseException:
            if launched:
                engine.write(abi.REG_CTRL, abi.CTRL_ABORT)
                for offset in DMA_OFFSETS:
                    dma.mmio.write(offset, 0)
                try:
                    wait_until(lambda: all(dma.mmio.read(offset+4) & 1 for offset in DMA_OFFSETS), timeout)
                    launched = False
                except TimeoutError:
                    print("DMA halt unconfirmed. Buffers retained. Operator recovery required.", flush=True)
                    while not all(dma.mmio.read(offset+4) & 1 for offset in DMA_OFFSETS):
                        time.sleep(1)
                    launched = False
            raise
        finally:
            if not launched:
                send.freebuffer()
                receive.freebuffer()
    transfer_ns = int((time.perf_counter() - transfer_started - checked_output_seconds) * 1e9)
    return {"events":events,"batches":outputs,"build_id":configuration["build_id"],
            "prepared_wire_ns":transfer_ns,
            "clock_mhz":clock_mhz,"backend_actual":"fpga"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorize-overlay", action="store_true", required=True)
    parser.add_argument("--timeout", type=float, default=10)
    args = parser.parse_args()
    manifest = json.loads(Path("job.json").read_text(encoding="utf-8"))
    print(json.dumps(run(Path("."), manifest, args.timeout)))


if __name__ == "__main__":
    main()
