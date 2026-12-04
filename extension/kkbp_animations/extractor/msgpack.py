"""A MessagePack reader, standard library only: KK's cards and character lists are MessagePack
(MessagePack-CSharp's default layout: maps keyed by field name, ext types for nothing the Extractor
reads). Decodes every type of the format; extension values come back as `Ext`."""

from __future__ import annotations

import struct
from dataclasses import dataclass


class MsgPackError(ValueError):
    pass


@dataclass(frozen=True)
class Ext:
    code: int
    data: bytes


def unpack(data: bytes):
    """The single value `data` holds. Raises MsgPackError if bytes are left over or missing."""
    value, end = unpack_from(data, 0)
    if end != len(data):
        raise MsgPackError(f"{len(data) - end} bytes left after the value")
    return value


def unpack_from(data: bytes, pos: int):
    """The value at `pos` and the position after it."""
    try:
        return _read(memoryview(data), pos)
    except (IndexError, struct.error) as e:
        raise MsgPackError(f"truncated MessagePack at {pos}: {e}") from None


def _read(b: memoryview, p: int):
    t = b[p]
    p += 1
    if t <= 0x7F:
        return t, p
    if t >= 0xE0:
        return t - 0x100, p
    if 0x80 <= t <= 0x8F:
        return _map(b, p, t & 0x0F)
    if 0x90 <= t <= 0x9F:
        return _array(b, p, t & 0x0F)
    if 0xA0 <= t <= 0xBF:
        n = t & 0x1F
        return bytes(b[p:p + n]).decode("utf-8"), p + n
    if t == 0xC0:
        return None, p
    if t == 0xC2:
        return False, p
    if t == 0xC3:
        return True, p
    fixed = {0xCA: ">f", 0xCB: ">d", 0xCC: ">B", 0xCD: ">H", 0xCE: ">I", 0xCF: ">Q",
             0xD0: ">b", 0xD1: ">h", 0xD2: ">i", 0xD3: ">q"}
    if t in fixed:
        fmt = fixed[t]
        (v,) = struct.unpack_from(fmt, b, p)
        return v, p + struct.calcsize(fmt)
    sized = {0xC4: (">B", "bin"), 0xC5: (">H", "bin"), 0xC6: (">I", "bin"),
             0xD9: (">B", "str"), 0xDA: (">H", "str"), 0xDB: (">I", "str"),
             0xDC: (">H", "array"), 0xDD: (">I", "array"), 0xDE: (">H", "map"), 0xDF: (">I", "map"),
             0xC7: (">B", "ext"), 0xC8: (">H", "ext"), 0xC9: (">I", "ext")}
    if t in sized:
        fmt, kind = sized[t]
        (n,) = struct.unpack_from(fmt, b, p)
        p += struct.calcsize(fmt)
        if kind == "bin":
            return bytes(b[p:p + n]), p + n
        if kind == "str":
            return bytes(b[p:p + n]).decode("utf-8"), p + n
        if kind == "array":
            return _array(b, p, n)
        if kind == "map":
            return _map(b, p, n)
        code = struct.unpack_from(">b", b, p)[0]
        return Ext(code, bytes(b[p + 1:p + 1 + n])), p + 1 + n
    if 0xD4 <= t <= 0xD8:
        n = 1 << (t - 0xD4)
        code = struct.unpack_from(">b", b, p)[0]
        return Ext(code, bytes(b[p + 1:p + 1 + n])), p + 1 + n
    raise MsgPackError(f"unknown MessagePack type byte {t:#x} at {p - 1}")


def _array(b, p, n):
    out = []
    for _ in range(n):
        v, p = _read(b, p)
        out.append(v)
    return out, p


def _map(b, p, n):
    out = {}
    for _ in range(n):
        k, p = _read(b, p)
        v, p = _read(b, p)
        out[k if not isinstance(k, list) else tuple(k)] = v
    return out, p
