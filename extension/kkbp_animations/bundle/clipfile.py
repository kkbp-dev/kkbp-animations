"""Clip files, `clips/<id>.bin` (README, "Clip files"): a Clip's tracks, sampled at 30 fps.

Layout, little-endian: a uint32 track count; one 4-byte entry per track (uint16 bone, uint8 attribute,
uint8 animated); then each track's float32 values in track order, frame after frame for an animated
track. Standard library only.
"""

from __future__ import annotations

import math
import struct
import sys
from array import array
from dataclasses import dataclass

FPS = 30
ATTRIBUTES = ("translation", "rotation", "scale")
COMPONENTS = {"translation": 3, "rotation": 4, "scale": 3}
UNIT_TOLERANCE = 1e-3
_HEADER = struct.Struct("<I")
_ENTRY = struct.Struct("<HBB")


class ClipFileError(ValueError):
    """A clip file that doesn't follow the layout."""


@dataclass(frozen=True)
class Track:
    """One bone's translation, rotation or scale over a Clip. `values` holds one tuple of components
    when the track is constant, and `frames + 1` tuples, frame after frame, when it is animated."""

    bone: int
    attribute: str
    animated: bool
    values: tuple[tuple[float, ...], ...]


def float_count(tracks) -> int:
    """How many float32 values the tracks hold."""
    return sum(COMPONENTS[t.attribute] * len(t.values) for t in tracks)


def file_size(tracks: int, floats: int) -> int:
    """The size of a clip file with this many tracks and float32 values."""
    return _HEADER.size + _ENTRY.size * tracks + 4 * floats


def encode(tracks) -> bytes:
    """A clip file's bytes. The tracks must already be in order; values are rounded to float32."""
    out = bytearray(_HEADER.pack(len(tracks)))
    for t in tracks:
        out += _ENTRY.pack(t.bone, ATTRIBUTES.index(t.attribute), int(t.animated))
    values = array("f", (v for t in tracks for frame in t.values for v in frame))
    if sys.byteorder != "little":
        values.byteswap()
    return bytes(out) + values.tobytes()


def decode(data: bytes, frames: int) -> list[Track]:
    """The tracks of a clip file whose Clip has `frames` frames (so `frames + 1` samples).

    Raises ClipFileError where the layout breaks: a short or long file, an unknown attribute or flag.
    The contract's other rules (order, bones, unit rotations) are the checker's.
    """
    if len(data) < _HEADER.size:
        raise ClipFileError(f"it is {len(data)} bytes, too short for its track count")
    (count,) = _HEADER.unpack_from(data, 0)
    if len(data) < file_size(count, 0):
        raise ClipFileError(f"it is {len(data)} bytes, too short for its {count} track entries")
    entries = []
    for i in range(count):
        bone, attribute, animated = _ENTRY.unpack_from(data, _HEADER.size + _ENTRY.size * i)
        if attribute >= len(ATTRIBUTES):
            raise ClipFileError(f"track {i} has attribute {attribute}; it should be 0, 1 or 2")
        if animated > 1:
            raise ClipFileError(f"track {i} has animated flag {animated}; it should be 0 or 1")
        entries.append((bone, ATTRIBUTES[attribute], bool(animated)))
    floats = sum(COMPONENTS[a] * (frames + 1 if animated else 1) for _, a, animated in entries)
    expected = file_size(count, floats)
    if len(data) != expected:
        raise ClipFileError(f"it is {len(data)} bytes; its {count} tracks over {frames + 1} samples make {expected}")
    values = array("f")
    values.frombytes(data[file_size(count, 0):])
    if sys.byteorder != "little":
        values.byteswap()
    tracks, at = [], 0
    for bone, attribute, animated in entries:
        n = COMPONENTS[attribute]
        samples = frames + 1 if animated else 1
        tracks.append(Track(bone, attribute, animated,
                            tuple(tuple(values[at + s * n:at + (s + 1) * n]) for s in range(samples))))
        at += n * samples
    return tracks


def is_unit(q) -> bool:
    return abs(math.sqrt(sum(c * c for c in q)) - 1.0) <= UNIT_TOLERANCE
