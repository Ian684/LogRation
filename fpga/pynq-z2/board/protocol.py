"""Python 3.6-compatible ABI validation used before touching the DMA engine."""

import struct

INPUT = struct.Struct("<QQQQ")
OUTPUT = struct.Struct("<QQ")


def input_records(payload, p, g, active, previous=None, seen=None):
    if not payload or len(payload) % INPUT.size:
        raise ValueError("input is not a nonempty set of complete ABI records")
    if not 1 <= p <= 32 or not 1 <= g <= 256 or active <= 0 or active >> p or not active & 1:
        raise ValueError("invalid active baseline/profile")
    ids = []
    known = set() if seen is None else seen
    for event, ts, descriptor, mask in INPUT.iter_unpack(payload):
        if descriptor >> 33 or mask >> 32 or (descriptor & 0xffffffff) >= g:
            raise ValueError("invalid group or input descriptor")
        if not mask & 1 or mask & ~active:
            raise ValueError("invalid retain mask")
        order = (ts, event)
        if event in known or (previous is not None and previous > order):
            raise ValueError("invalid input order or identity")
        known.add(event)
        ids.append(event)
        previous = order
    return ids, previous


def verify_output(payload, ids, active):
    if len(payload) != OUTPUT.size * len(ids):
        raise ValueError("incorrect output length")
    for expected, (actual, descriptor) in zip(ids, OUTPUT.iter_unpack(payload)):
        if actual != expected or descriptor >> 32 or descriptor & ~active:
            raise ValueError("incorrect output identity, mask, or status")


def transfer_bounds(events, width):
    if not 8 <= width <= 26 or events <= 0:
        raise ValueError("unverified DMA length width or empty batch")
    sizes = (INPUT.size * events, OUTPUT.size * events)
    if max(sizes) >= 1 << width:
        raise ValueError("batch exceeds DMA length register")
    return sizes
