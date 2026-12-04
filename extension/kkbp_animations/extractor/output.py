"""Writing the Bundle Folder's files: JSON with float32 numbers (bundle/README.md, "Conventions"),
written whole or not at all, and the SHA-256 of the game files the Manifest lists."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from ..bundle.hashing import shortest32


def numbers(value):
    """A value with every float rounded to float32 and written as its shortest decimal."""
    if isinstance(value, float):
        return shortest32(value) + 0.0
    if isinstance(value, dict):
        return {k: numbers(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [numbers(v) for v in value]
    return value


def write_json(path: Path, value, *, compact: bool = True):
    """UTF-8 without a byte order mark, through a temporary file so a cancelled write leaves none."""
    text = json.dumps(numbers(value), ensure_ascii=False, allow_nan=False,
                      separators=(",", ":") if compact else None, indent=None if compact else 1)
    write_bytes(path, (text + "\n").encode("utf-8"))


def write_bytes(path: Path, data: bytes):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()
