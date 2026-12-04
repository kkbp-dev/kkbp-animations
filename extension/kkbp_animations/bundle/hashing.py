"""The Content Hashes, the path hash and the float32 number rule of the contract (README, "Conventions"
and "Content Hashes").

The Extractor hashes with these functions and the checker re-computes with them, so the definitions
live in one place.
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
import zlib


# --- numbers ---------------------------------------------------------------------------

def float32(x: float) -> float:
    """x rounded to the nearest float32. Raises OverflowError beyond float32's range."""
    return struct.unpack("<f", struct.pack("<f", x))[0]


def shortest32(x: float) -> float:
    """The float32 nearest to x, as the float of its shortest round-trip decimal: what a bundle writes."""
    v = float32(x)
    if not math.isfinite(v):
        raise OverflowError(f"{x!r} isn't a finite float32")
    for digits in range(1, 10):
        candidate = float(format(v, f".{digits}g"))
        if float32(candidate) == v:
            return candidate
    return float(repr(v))  # not reached: 9 significant digits always round-trip a float32


def is_shortest32(text: str) -> bool:
    """Whether a JSON number's text is a float32 written as its shortest round-trip decimal."""
    try:
        x = float(text)
        return math.isfinite(x) and shortest32(x) == x
    except (OverflowError, ValueError):
        return False


# --- hashing ---------------------------------------------------------------------------

def digest(data: bytes) -> str:
    """H(x): the first 32 hex digits of the SHA-256 of `data`."""
    return hashlib.sha256(data).hexdigest()[:32]


def canonical(value) -> bytes:
    """C(v): the canonical JSON of a value whose number fields the caller has already made floats."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def json_hash(value) -> str:
    return digest(canonical(value))


def _f(x) -> float:
    return float(x) + 0.0  # an int becomes a float, and -0.0 becomes 0.0


def clip_hash(data: bytes) -> str:
    """A Clip's id: the Content Hash of its clip file's bytes."""
    return digest(data)


def height_blend_hash(blend: dict) -> str:
    """A Height Blend's id, from its record in blends.json: its members in order and its other height."""
    other = blend.get("other_height")
    return json_hash({
        "members": [{"clip": m["clip"], "threshold": _f(m["threshold"])} for m in blend["members"]],
        "other_height": None if other is None else _f(other),
    })


def path_hash(path: str) -> int:
    """The game's hash of a bone's path below the skeleton's root, as a Clip binds it: CRC-32 of its UTF-8."""
    return zlib.crc32(path.encode("utf-8"))
