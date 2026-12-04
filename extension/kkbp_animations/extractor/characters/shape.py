"""The card's body shape, applied to the body skeleton as the game does (ADR 0008, kk-spike.md 7).

The game keys each source value (`cf_a_*`) at evenly spaced slider values in `cf_anmShapeBody` (a binary
TextAsset beside the skeleton); `cf_custombody` lists, for each slider, which source values it sets and
which of their position, rotation and scale components. A slider value picks between keys, linearly
(angles the short way round). body_shape.py then composes the sources onto the destination bones.
Everything here is in Unity's space.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field

import numpy as np

from ..transforms import euler_quaternion
from . import body_shape


@dataclass
class Key:
    pos: tuple
    rot: tuple
    scl: tuple


@dataclass
class Value:
    """A source value or a destination bone's local transform; `rot` in Euler degrees."""
    pos: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    rot: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    scl: list = field(default_factory=lambda: [1.0, 1.0, 1.0])
    rot_set: bool = False


def read_keys(data: bytes) -> dict[str, list[Key]]:
    """cf_anmShapeBody: an int32 count, then per transform a .NET string, an int32 key count and keys of
    (int32 number, 9 float32: position, Euler rotation, scale)."""
    pos = 0

    def take(fmt):
        nonlocal pos
        v = struct.unpack_from("<" + fmt, data, pos)
        pos += struct.calcsize(fmt)
        return v

    def string():
        nonlocal pos
        n, shift = 0, 0
        while True:
            b = data[pos]
            pos += 1
            n |= (b & 0x7F) << shift
            shift += 7
            if not b & 0x80:
                break
        s = data[pos:pos + n].decode("utf-8")
        pos += n
        return s

    (count,) = take("i")
    out = {}
    for _ in range(count):
        name = string()
        (n,) = take("i")
        keys = []
        for _ in range(n):
            v = take("i9f")
            keys.append(Key(v[1:4], v[4:7], v[7:10]))
        out[name] = keys
    return out


def read_categories(text: str) -> list[tuple[int, str, list[list[bool]]]]:
    """cf_custombody: rows of slider, source name, then use flags for position, rotation, scale (x, y, z)."""
    out = []
    for line in text.replace("\r", "").split("\n"):
        cols = line.split("\t")
        if len(cols) < 11 or not cols[0].strip().lstrip("-").isdigit():
            continue
        use = [[cols[2 + 3 * a + c] != "0" for c in range(3)] for a in range(3)]
        out.append((int(cols[0]), cols[1], use))
    return out


def _lerp_angle(a: float, b: float, t: float) -> float:
    delta = (b - a) % 360.0
    if delta > 180.0:
        delta -= 360.0
    return a + delta * t


def key_at(keys: list[Key], rate: float) -> Key:
    """The game's AnimationKeyInfo.GetInfo: the first or last key at 0 or 1, else between two keys."""
    if rate == 0.0:
        return keys[0]
    if rate == 1.0:
        return keys[-1]
    x = (len(keys) - 1) * rate
    i = int(math.floor(x))
    t = x - i
    a, b = keys[i], keys[min(i + 1, len(keys) - 1)]
    return Key(tuple(p + (q - p) * t for p, q in zip(a.pos, b.pos)),
               tuple(_lerp_angle(p, q, t) for p, q in zip(a.rot, b.rot)),
               tuple(p + (q - p) * t for p, q in zip(a.scl, b.scl)))


def source_values(keys: dict[str, list[Key]], categories, sliders: list[float]) -> dict[int, Value]:
    """The source values the sliders give, by the game's SrcName index (ShapeInfoBase.ChangeValue)."""
    index = {name: i for i, name in enumerate(body_shape.SRC)}
    src = {index[name]: Value() for _, name, _ in categories if name in index}
    by_slider: dict[int, list] = {}
    for slider, name, use in categories:
        if name in index:
            by_slider.setdefault(slider, []).append((name, use))
    for slider, value in enumerate(sliders):
        for name, use in by_slider.get(slider, []):
            if name not in keys:
                continue
            k = key_at(keys[name], value)
            v = src[index[name]]
            for attr, got in ((0, k.pos), (1, k.rot), (2, k.scl)):
                target = (v.pos, v.rot, v.scl)[attr]
                for c in range(3):
                    if use[attr][c]:
                        target[c] = got[c]
    return src


def slider_values(body: dict, sex: str, nip_stand: float = 0.0) -> list[float]:
    """The values the game gives the sliders (ChaControl.InitShapeBody, hiPoly): the card's own, the
    nipple slider (13) lerped towards 1 by the nipple stand rate, and a male body's height (0) at 0.6."""
    values = [float(v) for v in body["shapeValueBody"]]
    if len(values) > 13:
        values[13] = values[13] + (1.0 - values[13]) * nip_stand
    if sex == "male":
        values[0] = 0.6
    return values


def shaped_locals(rest: dict[str, tuple], keys, categories, sliders: list[float], sex: str) -> dict[str, tuple]:
    """The local transforms (position, rotation (x, y, z, w), scale) of the destination bones the shape
    moves, from their rest `{name: (pos, rot, scl)}`. Bones it doesn't move are left out."""
    src = source_values(keys, categories, sliders)
    for i in range(len(body_shape.SRC)):
        src.setdefault(i, Value())
    dst = {}
    for i, name in enumerate(body_shape.DST):
        if name in rest:
            p, _, s = rest[name]
            dst[i] = _Tracked(list(p), [0.0, 0.0, 0.0], list(s))
    male = sex == "male"
    body_shape.update(src, dst, body_shape.MALE_HEAD if male else 1.0, body_shape.MALE_NECK if male else 1.0)
    fix = {n: _Tracked(list(rest[n][0]), [0.0, 0.0, 0.0], list(rest[n][2])) for n in ("cf_d_shoulder_L", "cf_d_shoulder_R")
           if n in rest}
    body_shape.update_always(src, dst, fix)
    out = {}
    for i, v in dst.items():
        name = body_shape.DST[i]
        rot = tuple(euler_quaternion(np.array(v.rot))) if v.rot_set else rest[name][1]
        out[name] = (tuple(v.pos), rot, tuple(v.scl))
    for name, v in fix.items():
        out[name] = (tuple(v.pos), rest[name][1], tuple(v.scl))
    return out


class _Tracked:
    """A destination bone's local transform that notes whether the rules set its rotation."""

    def __init__(self, pos, rot, scl):
        self.pos, self.scl = pos, scl
        self._rot = _Rot(self, rot)
        self.rot_set = False

    @property
    def rot(self):
        return self._rot

    @rot.setter
    def rot(self, value):
        self._rot[:] = value


class _Rot(list):
    def __init__(self, owner, values):
        super().__init__(values)
        self.owner = owner

    def __setitem__(self, key, value):
        self.owner.rot_set = True
        super().__setitem__(key, value)
