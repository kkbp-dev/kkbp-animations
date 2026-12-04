"""msgpack.py reads every MessagePack type a card uses."""

import struct

import pytest

from kkbp_animations.extractor.msgpack import Ext, MsgPackError, unpack


@pytest.mark.parametrize("data, value", [
    (b"\x05", 5), (b"\xff", -1), (b"\xc0", None), (b"\xc2", False), (b"\xc3", True),
    (b"\xcc\xc8", 200), (b"\xcd\x01\x00", 256), (b"\xd2\xff\xff\xff\xfe", -2),
    (b"\xca" + struct.pack(">f", 0.5), 0.5), (b"\xcb" + struct.pack(">d", 0.25), 0.25),
    (b"\xa3abc", "abc"), (b"\xd9\x03\xe3\x81\x82", "あ"), (b"\xc4\x02\x01\x02", b"\x01\x02"),
    (b"\x92\x01\xa1x", [1, "x"]), (b"\x81\xa1k\x91\x02", {"k": [2]}),
    (b"\xd4\x05\x07", Ext(5, b"\x07")), (b"\xdc\x00\x01\x03", [3]),
])
def test_values(data, value):
    assert unpack(data) == value


def test_bytes_left_over_or_missing_are_errors():
    with pytest.raises(MsgPackError):
        unpack(b"\x01\x02")
    with pytest.raises(MsgPackError):
        unpack(b"\x92\x01")
