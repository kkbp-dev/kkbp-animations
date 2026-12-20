"""Reading KK and KKS character cards: the Built-in Cards the Reference Characters are made from (ADR 0003).

A card is a PNG picture followed by the game's data: a product number, the mark (`【KoiKatuChara】` in
KK, `【KoiKatuCharaSun】` in KKS), a version, the face picture, a MessagePack block header and the blocks
it lists (`Custom`: face, body and hair; `Coordinate`: the outfits; `Parameter`: the sex and name;
`KKEx`: plugin data). Values come back as the game wrote them; nothing here knows what an id means (characters/ looks ids up in the game's lists).
"""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path

from .msgpack import MsgPackError, unpack

MARKS = ("【KoiKatuChara】", "【KoiKatuCharaSun】")
IEND = b"IEND"
SIDELOADER = "com.bepis.sideloader.universalautoresolver"


class CardError(ValueError):
    pass


@dataclass
class Card:
    path: Path
    sha256: str
    png: bytes
    sex: str                 # "female" or "male"
    name: str
    face: dict
    body: dict
    hair: dict
    coordinates: list[dict]  # each: {"clothes": {...}, "accessory": {...}}
    extended: dict           # KKEx: plugin id -> its data (None when absent)
    blocks: list[str]


class _Reader:
    def __init__(self, data: bytes, pos: int):
        self.data, self.pos = data, pos

    def take(self, fmt: str):
        try:
            (v,) = struct.unpack_from("<" + fmt, self.data, self.pos)
        except struct.error:
            raise CardError("the card's data ends early") from None
        self.pos += struct.calcsize(fmt)
        return v

    def string(self) -> str:
        n, shift = 0, 0
        while True:
            if self.pos >= len(self.data) or shift > 35:
                raise CardError("the card's data ends inside a string")
            b = self.data[self.pos]
            self.pos += 1
            n |= (b & 0x7F) << shift
            shift += 7
            if not b & 0x80:
                break
        s = self.data[self.pos:self.pos + n]
        self.pos += n
        return s.decode("utf-8")

    def bytes(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise CardError("the card's data ends early")
        b = self.data[self.pos:self.pos + n]
        self.pos += n
        return b


def png_length(data: bytes) -> int:
    i = data.find(IEND)
    if not data.startswith(b"\x89PNG") or i < 0:
        raise CardError("it isn't a PNG card")
    return i + 8   # the chunk's type and its CRC


def _length_prefixed(data: bytes, count: int) -> list:
    """The first `count` MessagePack values, each after its int32 length (ChaFileCustom: face, body,
    hair; ChaFileCoordinate: clothes, accessories, then the makeup after a flag)."""
    out, pos = [], 0
    while pos + 4 <= len(data) and len(out) < count:
        (n,) = struct.unpack_from("<i", data, pos)
        pos += 4
        out.append(unpack(data[pos:pos + n]) if n > 0 else None)
        pos += max(n, 0)
    return out


def read_card(path: Path) -> Card:
    path = Path(path)
    data = path.read_bytes()
    end = png_length(data)
    r = _Reader(data, end)
    r.take("i")                      # product number
    mark = r.string()
    if mark not in MARKS:
        raise CardError(f"{path.name} isn't a KK or KKS character card ({mark})")
    r.string()                       # version
    r.bytes(r.take("i"))             # the face picture
    try:
        header = unpack(r.bytes(r.take("i")))
        r.take("q")                  # the blocks' total length
        base = r.pos
        blocks = {b["name"]: data[base + b["pos"]:base + b["pos"] + b["size"]] for b in header["lstInfo"]}
        parameter = unpack(blocks["Parameter"])
        face, body, hair = _length_prefixed(blocks["Custom"], 3)
        coordinates = []
        for raw in unpack(blocks["Coordinate"]):
            clothes, accessory = _length_prefixed(raw, 2)
            coordinates.append({"clothes": clothes, "accessory": accessory})
        extended = unpack(blocks["KKEx"]) if "KKEx" in blocks else {}
    except (MsgPackError, KeyError, TypeError, ValueError) as e:
        raise CardError(f"{path.name}: its data can't be read ({e})") from None
    sex = {0: "male", 1: "female"}.get(parameter.get("sex"))
    if sex is None:
        raise CardError(f"{path.name}: unknown sex {parameter.get('sex')!r}")
    name = f"{parameter.get('lastname', '')} {parameter.get('firstname', '')}".strip()
    return Card(path, hashlib.sha256(data).hexdigest(), data[:end], sex, name, face, body, hair, coordinates,
                extended or {}, list(blocks))


def mod_items(card: Card) -> list:
    """What Sideloader recorded the card uses from mods: each a mod item the base game doesn't have.
    Plugins installed in the game write KKEx data on every card; Sideloader's resolve info is what says
    an item came from a mod."""
    data = card.extended.get(SIDELOADER)
    if isinstance(data, list) and len(data) > 1 and isinstance(data[1], dict):
        return list(data[1].get("info") or [])
    return []
