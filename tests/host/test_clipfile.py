"""Clip files: what encode writes, decode reads back, and decode refuses a broken layout."""

import struct

import pytest

from bundle import clipfile
from bundle.clipfile import ClipFileError, Track


def tracks():
    return [Track(0, "translation", False, ((0.0, 1.0, 2.0),)),
            Track(0, "rotation", True, ((1.0, 0.0, 0.0, 0.0), (0.5, 0.5, 0.5, 0.5), (0.0, 1.0, 0.0, 0.0))),
            Track(3, "scale", False, ((1.0, 0.5, 0.25),))]


def test_round_trip():
    data = clipfile.encode(tracks())
    assert clipfile.decode(data, 2) == tracks()
    assert len(data) == clipfile.file_size(3, clipfile.float_count(tracks())) == 4 + 12 + 4 * (3 + 12 + 3)


def test_the_layout_is_little_endian():
    data = clipfile.encode(tracks()[:1])
    assert data == struct.pack("<IHBB3f", 1, 0, 0, 0, 0.0, 1.0, 2.0)


def test_values_are_float32():
    data = clipfile.encode([Track(0, "translation", False, ((0.1, 0.0, 0.0),))])
    assert clipfile.decode(data, 0)[0].values[0][0] == struct.unpack("<f", struct.pack("<f", 0.1))[0]


@pytest.mark.parametrize("data,message", [
    (b"\0\0", "too short for its track count"),
    (struct.pack("<I", 2) + b"\0" * 4, "too short for its 2 track entries"),
    (struct.pack("<IHBB", 1, 0, 3, 0), "track 0 has attribute 3"),
    (struct.pack("<IHBB", 1, 0, 0, 2), "track 0 has animated flag 2"),
    (struct.pack("<IHBB2f", 1, 0, 0, 0, 0.0, 0.0), "it is 16 bytes; its 1 tracks over 1 samples make 20"),
    (struct.pack("<IHBB3f", 1, 0, 0, 1, 0.0, 0.0, 0.0), "over 2 samples make 32"),
])
def test_a_broken_layout(data, message):
    frames = 1 if b"\x01\x00\x00\x00\x00\x00\x00\x01" in data else 0
    with pytest.raises(ClipFileError, match=message):
        clipfile.decode(data, frames)


def test_unit():
    assert clipfile.is_unit((1.0, 0.0, 0.0, 0.0))
    assert clipfile.is_unit((1.0005, 0.0, 0.0, 0.0))
    assert not clipfile.is_unit((1.01, 0.0, 0.0, 0.0))
