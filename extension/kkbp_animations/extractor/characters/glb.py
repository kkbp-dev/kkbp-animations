"""A minimal glTF 2.0 binary writer for the Export Bundles' passes (KKBP's export-bundle.md, "Meshes"):
accessors over one buffer, no textures, `extras.id` on every node, mesh and material."""

from __future__ import annotations

import json
import struct

import numpy as np

FLOAT, UINT16, UINT32 = 5126, 5123, 5125
ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER = 34962, 34963


class Glb:
    def __init__(self):
        self.data = bytearray()
        self.views, self.accessors = [], []

    def accessor(self, array: np.ndarray, kind: str, component: int, *, target: int | None = None,
                 bounds: bool = False) -> int:
        array = np.ascontiguousarray(array)
        while len(self.data) % 4:
            self.data += b"\0"
        view = {"buffer": 0, "byteOffset": len(self.data), "byteLength": array.nbytes}
        if target:
            view["target"] = target
        self.data += array.tobytes()
        self.views.append(view)
        acc = {"bufferView": len(self.views) - 1, "componentType": component, "count": int(len(array)), "type": kind}
        if bounds:
            acc["min"] = [float(v) for v in array.min(axis=0)]
            acc["max"] = [float(v) for v in array.max(axis=0)]
        self.accessors.append(acc)
        return len(self.accessors) - 1

    def vec(self, array, width: int, **kw) -> int:
        return self.accessor(np.asarray(array, dtype="<f4").reshape(-1, width), f"VEC{width}", FLOAT,
                             target=ARRAY_BUFFER, **kw)

    def write(self, gltf: dict) -> bytes:
        gltf = {**gltf, "buffers": [{"byteLength": len(self.data)}], "bufferViews": self.views,
                "accessors": self.accessors}
        text = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
        text += b" " * (-len(text) % 4)
        data = bytes(self.data) + b"\0" * (-len(self.data) % 4)
        body = (struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(data), 0x004E4942) + data)
        return struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body
