"""The only module that imports UnityPy: it opens game bundles and hands out plain data.

Everything else in the Extractor works on a Store: objects named by `Ref` (file name, path id), their
typetrees as dicts, and decoded meshes and pixels as numpy arrays. Tests give the logic a synthetic
Store instead, so they need neither UnityPy nor a game. Adapted from kkbp-maps' `extractor/unity.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import numpy as np

Ref = tuple[str, int]


@dataclass
class MeshData:
    """A Unity mesh in Unity's space: float32 arrays, None where absent; the triangle indices of each
    submesh as int arrays into the vertex buffer; per vertex four bone indices and weights."""
    name: str
    positions: np.ndarray | None
    normals: np.ndarray | None
    tangents: np.ndarray | None
    uv0: np.ndarray | None
    uv1: np.ndarray | None
    colors: np.ndarray | None
    submeshes: list[np.ndarray]
    bone_indices: np.ndarray | None   # n × 4 int
    bone_weights: np.ndarray | None   # n × 4 float
    bind_poses: list[np.ndarray]      # 4 × 4 each, row-major as Unity's Matrix4x4 e<row><column>


@dataclass
class TextureData:
    """A Texture2D's settings."""
    name: str
    width: int
    height: int
    format: int
    color_space: int          # m_ColorSpace: 1 sRGB, 0 linear


class Store:
    """What the Extractor reads from game bundles. UnityStore reads real ones."""

    def refs(self, type_name: str) -> list[Ref]: ...
    def type_of(self, ref: Ref) -> str | None: ...
    def tree(self, ref: Ref) -> dict: ...
    def resolve(self, owner: Ref, pptr: dict) -> Ref | None: ...
    def is_loaded(self, ref: Ref) -> bool: ...
    def bundle_of(self, ref: Ref) -> Path: ...
    def forget(self, ref: Ref) -> None: ...
    def mesh(self, ref: Ref) -> MeshData: ...
    def texture(self, ref: Ref) -> TextureData: ...
    def pixels(self, ref: Ref) -> np.ndarray: ...
    def close(self) -> None: ...

    def name(self, ref: Ref) -> str:
        """An object's m_Name."""
        return self.tree(ref).get("m_Name", "")

    def named(self, type_name: str) -> dict[str, Ref]:
        """The objects of a type by their m_Name; the first of two with one name wins."""
        out: dict[str, Ref] = {}
        for ref in self.refs(type_name):
            out.setdefault(self.tree(ref).get("m_Name", ""), ref)
        return out


def unitypy():
    """UnityPy, imported. Its export module imports fmod_toolkit, which only AudioClips use and which
    the extension doesn't ship: where it isn't installed, an empty module stands in."""
    import importlib.util
    import sys

    try:
        present = "fmod_toolkit" in sys.modules or importlib.util.find_spec("fmod_toolkit") is not None
    except (ImportError, ValueError):
        present = False
    if not present:
        import types

        stub = types.ModuleType("fmod_toolkit", "Stands in for fmod_toolkit: audio isn't read.")

        def missing(name):
            raise AttributeError(f"fmod_toolkit.{name}: audio isn't read")

        stub.__getattr__ = missing
        sys.modules["fmod_toolkit"] = stub
    import UnityPy

    return UnityPy


class UnityStore(Store):
    def __init__(self, paths, cabs: dict[str, Path] | None = None):
        """The objects of one or more bundles. `cabs` maps serialized files to the bundles that hold
        them (bundles.cab_index): a bundle the loaded files point into is loaded too. Bundles are read
        a block at a time (bundles.py)."""
        UnityPy = unitypy()   # here, so the rest of the Extractor imports without it

        self.env = UnityPy.Environment()
        self._blocks = []
        self._bundle_of_file: dict[str, Path] = {}
        self.paths = [Path(p) for p in ([paths] if isinstance(paths, (str, Path)) else paths)]
        for p in self.paths:
            self._load_bundle(p)
        cabs = cabs or {}
        loaded = set(self.paths)
        while True:
            present = {sf.name.lower() for sf in _serialized_files(self.env)}
            wanted = sorted({cabs[e] for sf in _serialized_files(self.env) for e in _external_names(sf)
                             if e not in present and e in cabs} - loaded)
            if not wanted:
                break
            for bundle in wanted:
                loaded.add(bundle)
                self._load_bundle(bundle)
        self.loaded = sorted(loaded)   # every bundle read, the dependencies included
        self._objects: dict[Ref, object] = {}
        self._files: dict[str, object] = {}
        for sf in _serialized_files(self.env):
            self._files[sf.name.lower()] = sf
            for pid, obj in sf.objects.items():
                self._objects[(sf.name, pid)] = obj
        self._by_type: dict[str, list[Ref]] = {}
        for ref, obj in self._objects.items():
            self._by_type.setdefault(obj.type.name, []).append(ref)
        self._trees: dict[Ref, dict] = {}

    def _load_bundle(self, path: Path):
        """Parses each file of a bundle into the environment as UnityPy's BundleFile would, over a lazy
        stream."""
        from UnityPy.files import SerializedFile
        from UnityPy.helpers import ImportHelper
        from UnityPy.streams import EndianBinaryReader

        from .bundles import Blocks

        blocks = Blocks(path)
        self._blocks.append(blocks)
        for name, offset, size in blocks.nodes:
            f = ImportHelper.parse_file(EndianBinaryReader(blocks.stream(offset, size)), self.env, name)
            self.env.register_cab(name, f)
            self.env.files[name] = f
            if isinstance(f, SerializedFile):
                self._bundle_of_file[f.name] = Path(path)

    def close(self):
        self._trees.clear()
        self._objects.clear()
        self.env = None
        for b in self._blocks:
            b.close()
        self._blocks = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def refs(self, type_name):
        return list(self._by_type.get(type_name, ()))

    def type_of(self, ref):
        obj = self._objects.get(ref)
        return obj.type.name if obj is not None else None

    def is_loaded(self, ref):
        return ref in self._objects

    def bundle_of(self, ref):
        return self._bundle_of_file[ref[0]]

    def tree(self, ref):
        t = self._trees.get(ref)
        if t is None:
            t = self._trees[ref] = self._objects[ref].read_typetree()
        return t

    def name(self, ref):
        """An object's m_Name, read without parsing the rest of it (a Clip's frames are large)."""
        if ref in self._trees:
            return self._trees[ref].get("m_Name", "")
        try:
            return self._objects[ref].peek_name() or ""
        except Exception:
            return self.tree(ref).get("m_Name", "")

    def forget(self, ref):
        """Drops a cached typetree (Clips, textures and meshes hold large arrays)."""
        self._trees.pop(ref, None)

    def resolve(self, owner, pptr):
        if not pptr or not pptr.get("m_PathID"):
            return None
        fid, pid = pptr["m_FileID"], pptr["m_PathID"]
        if fid == 0:
            return (owner[0], pid)
        sf = self._objects[owner].assets_file
        external = sf.externals[fid - 1].path.replace("\\", "/").rsplit("/", 1)[-1]
        target = self._files.get(external.lower())
        return (target.name if target is not None else external, pid)

    def mesh(self, ref):
        from UnityPy.helpers.MeshHelper import MeshHandler

        obj = self._objects[ref].read()
        h = MeshHandler(obj)
        h.process()

        def arr(values, width):
            if values is None or len(values) == 0:
                return None
            a = np.asarray(values, dtype=np.float32)
            if a.ndim == 1:
                a = a.reshape(-1, width)
            return np.ascontiguousarray(a[:, :width])

        tree = self.tree(ref)
        binds = [np.array([[bp[f"e{r}{c}"] for c in range(4)] for r in range(4)], dtype=np.float64)
                 for bp in tree.get("m_BindPose", [])]
        self.forget(ref)
        indices, weights = _skin(h.m_BoneIndices, h.m_BoneWeights, h.m_VertexCount)
        return MeshData(
            name=obj.m_Name, positions=arr(h.m_Vertices, 3), normals=arr(h.m_Normals, 3),
            tangents=arr(h.m_Tangents, 4), uv0=arr(h.m_UV0, 2), uv1=arr(h.m_UV1, 2), colors=arr(h.m_Colors, 4),
            submeshes=[np.asarray(t, dtype=np.int64).reshape(-1) for t in h.get_triangles()],
            bone_indices=indices, bone_weights=weights, bind_poses=binds)

    def texture(self, ref):
        t = self.tree(ref)
        return TextureData(name=t.get("m_Name", ""), width=t["m_Width"], height=t["m_Height"],
                           format=t["m_TextureFormat"], color_space=t.get("m_ColorSpace", 1))

    def pixels(self, ref):
        """The full-size image (mip 0), rows top first, as uint8 H × W × 4 (RGBA)."""
        obj = self._objects[ref].read()
        self.forget(ref)
        return np.ascontiguousarray(np.asarray(obj.image.convert("RGBA")))


def _skin(indices, weights, vertices: int):
    """Bone indices and weights as four per vertex. Unity 5.6 (KK) stores four; Unity 2019 (KKS) as many as
    the mesh needs, and may leave out the last weight, which is then what the others leave of 1 (with one
    bone a vertex, no weights at all)."""
    if not indices or not vertices:
        return None, None
    i = np.asarray(indices, dtype=np.int64).reshape(vertices, -1)
    w = np.asarray(weights, dtype=np.float32).reshape(vertices, -1) if weights else np.zeros((vertices, 0), np.float32)
    if w.shape[1] == i.shape[1] - 1:
        w = np.concatenate([w, 1.0 - w.sum(axis=1, keepdims=True)], axis=1)
    if w.shape[1] != i.shape[1] or i.shape[1] > 4:
        raise ValueError(f"a mesh's skin has {i.shape[1]} bone indices and {w.shape[1]} weights a vertex")
    pad = 4 - i.shape[1]
    i = np.pad(i, ((0, 0), (0, pad)))
    w = np.pad(w, ((0, 0), (0, pad)))
    return np.ascontiguousarray(i), np.ascontiguousarray(w)


def _external_names(sf) -> list[str]:
    """The lower-cased file names a serialized file's external references point into."""
    return [e.path.replace("\\", "/").rsplit("/", 1)[-1].lower() for e in sf.externals]


def _serialized_files(env) -> Iterator:
    """Every SerializedFile in an Environment, however deeply its bundles nest them."""
    from UnityPy.files import SerializedFile

    stack = list(env.files.values())
    while stack:
        f = stack.pop()
        if isinstance(f, SerializedFile):
            yield f
        elif hasattr(f, "files"):
            stack.extend(f.files.values())
