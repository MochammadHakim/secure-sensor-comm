"""Plaintext message helpers (JSON before encryption) and clocks."""

import json
import time


def now_us():
    """Wall-clock time in microseconds. All containers share the host clock."""
    return time.time_ns() // 1000


def dumps(obj):
    return json.dumps(obj, separators=(",", ":")).encode("utf-8")


def sized_json(base, size):
    """JSON of `base` plus a "p" filler field, exactly `size` bytes long (ASCII only)."""
    empty = dumps({**base, "p": ""})
    if size < len(empty):
        raise ValueError("size %d is smaller than the minimum %d" % (size, len(empty)))
    out = dumps({**base, "p": "x" * (size - len(empty))})
    assert len(out) == size
    return out
