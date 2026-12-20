"""cards.py reads a KK or KKS character card: its picture, then MessagePack blocks."""

import struct

import pytest

from kkbp_animations.extractor.cards import CardError, mod_items, read_card

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x00IEND\xaeB`\x82"


def mp(value):
    """A tiny MessagePack writer for the test: maps, lists, short strings, small ints, bytes."""
    if isinstance(value, dict):
        return bytes([0x80 | len(value)]) + b"".join(mp(k) + mp(v) for k, v in value.items())
    if isinstance(value, list):
        return bytes([0x90 | len(value)]) + b"".join(mp(v) for v in value)
    if isinstance(value, bool):
        return b"\xc3" if value else b"\xc2"
    if isinstance(value, int):
        return bytes([value])
    if isinstance(value, bytes):
        return b"\xc4" + bytes([len(value)]) + value
    if value is None:
        return b"\xc0"
    data = value.encode()
    return (bytes([0xA0 | len(data)]) if len(data) < 32 else b"\xd9" + bytes([len(data)])) + data


def prefixed(*values):
    return b"".join(struct.pack("<i", len(v)) + v for v in values)


def string(s):
    data = s.encode()
    return bytes([len(data)]) + data


def card(tmp_path, sex=1, sideloader=(), mark="【KoiKatuChara】"):
    blocks = {"Custom": prefixed(mp({"headId": 0}), mp({"shapeValueBody": [0]}), mp({"parts": []})),
              "Coordinate": mp([prefixed(mp({"parts": []}), mp({"parts": []})) + b"\x01"]),
              "Parameter": mp({"sex": sex, "lastname": "A", "firstname": "B"}),
              "KKEx": mp({"com.bepis.sideloader.universalautoresolver": [0, {"info": list(sideloader)}]})}
    pos, infos, data = 0, [], b""
    for name, b in blocks.items():
        infos.append({"name": name, "version": "0", "pos": pos, "size": len(b)})
        pos += len(b)
        data += b
    header = mp({"lstInfo": infos})
    out = (PNG + struct.pack("<i", 100) + string(mark) + string("0.0.0") + struct.pack("<i", 0)
           + struct.pack("<i", len(header)) + header + struct.pack("<q", len(data)) + data)
    path = tmp_path / "card.png"
    path.write_bytes(out)
    return path


def test_a_card(tmp_path):
    c = read_card(card(tmp_path))
    assert (c.sex, c.name, c.png, c.face, len(c.coordinates)) == ("female", "A B", PNG, {"headId": 0}, 1)
    assert mod_items(c) == []


def test_a_kks_card(tmp_path):
    assert read_card(card(tmp_path, mark="【KoiKatuCharaSun】")).name == "A B"


def test_another_mark(tmp_path):
    with pytest.raises(CardError):
        read_card(card(tmp_path, mark="【AIS_Chara】"))


def test_mod_items(tmp_path):
    assert mod_items(read_card(card(tmp_path, sex=0, sideloader=["x"]))) == ["x"]


def test_not_a_card(tmp_path):
    (tmp_path / "x.png").write_bytes(PNG)
    with pytest.raises(CardError):
        read_card(tmp_path / "x.png")
