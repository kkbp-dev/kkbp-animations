"""Writing a KKBP Export Bundle (KKBP's export-bundle.md, Schema Version 1.3) from game objects.

`Rig` holds the character's bones with their world matrices in Unity's space, the body shaped as the
card says. `ExportBundle` collects meshes (skinned with those matrices, as the game draws them at rest),
materials and textures per Pass, and writes the folder: every transform in glTF's space (space.py), bone
rest poses without scale and the scale in `game_scale` (KKBP's ADR 0008), the Manifest last.
"""

from __future__ import annotations

import datetime
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ... import NAME, VERSION
from .. import space
from ..output import write_bytes, write_json
from ..transforms import matrix_quaternion
from ..unity import MeshData, Ref, Store
from . import roles
from .glb import ELEMENT_ARRAY_BUFFER, FLOAT, UINT16, UINT32, Glb

SCHEMA_VERSION = "1.3"
FACE_ROOT = "cf_J_FaceRoot"   # KKBP's face groups are the bones at or below it (BoneRules.BodyGroup)


@dataclass
class RigBone:
    name: str
    parent: int | None
    world: np.ndarray          # 4 × 4, Unity's space, with the game's scale
    group: str
    role: str | None = None
    id: str = ""


class Rig:
    def __init__(self):
        self.bones: list[RigBone] = []
        self.by_name: dict[str, list[int]] = {}

    def add(self, name: str, parent: int | None, local: np.ndarray, group: str, role: str | None = None) -> int:
        world = (self.bones[parent].world if parent is not None else np.eye(4)) @ local
        self.bones.append(RigBone(name, parent, world, group, role))
        self.by_name.setdefault(name, []).append(len(self.bones) - 1)
        return len(self.bones) - 1

    def find(self, name: str, below: int | None = None) -> int | None:
        """The bone of this name; of several, the one below `below`, or else the first."""
        hits = self.by_name.get(name, [])
        if below is not None:
            for i in hits:
                if self.is_below(i, below):
                    return i
        return hits[0] if hits else None

    def is_below(self, i: int, ancestor: int) -> bool:
        while i is not None:
            if i == ancestor:
                return True
            i = self.bones[i].parent
        return False

    def assign_ids(self):
        """KKBP's ids: the game name, simplified to ASCII, with a counter where two would clash; a
        Bone Role stays on the shallowest bone of its name."""
        used: set[str] = set()
        seen_roles: set[str] = set()
        for b in self.bones:
            base = re.sub(r"[^A-Za-z0-9_.-]", "_", b.name)[:60] or "bone"
            bid, n = base, 1
            while bid in used:
                n += 1
                bid = f"{base}_{n}"
            used.add(bid)
            b.id = bid
            if b.role in seen_roles:
                b.role = None
            elif b.role:
                seen_roles.add(b.role)

    def rest(self, i: int) -> np.ndarray:
        """A bone's world rest pose without scale, in glTF's space."""
        w = self.bones[i].world
        r = w[:3, :3] / np.linalg.norm(w[:3, :3], axis=0)
        u, _, vt = np.linalg.svd(r)
        m = np.eye(4)
        m[:3, :3] = u @ vt
        m[:3, 3] = w[:3, 3]
        return space.matrix_to_gltf(m)


def add_tree(rig: Rig, store: Store, transform: Ref, parent: int | None, *, locals_: dict | None = None,
             group=None, skip=roles.is_hit, include_self: bool = True) -> dict[str, int]:
    """Adds a Transform and everything below it (or only below it) to the rig. `locals_` replaces the
    local transform of the bones it names (the body shape); `group(name, under_face_root)` gives groups."""
    from ..skeleton import name_of
    from ..transforms import trs

    out = {}

    def walk(t: Ref, parent: int | None, under: bool):
        tree = store.tree(t)
        name = name_of(store, t)
        if skip(name):
            return
        if name in (locals_ or {}):
            p, q, s = locals_[name]
        else:
            p = [tree["m_LocalPosition"][c] for c in "xyz"]
            q = [tree["m_LocalRotation"][c] for c in "xyzw"]
            s = [tree["m_LocalScale"][c] for c in "xyz"]
        under = under or name == FACE_ROOT
        g = group(name, under) if group else "helper"
        i = rig.add(name, parent, trs(p, q, s), g, roles.ROLES.get(name))
        out.setdefault(name, i)
        for c in tree["m_Children"]:
            walk(store.resolve(t, c), i, under)

    start_under = parent is not None and any(rig.bones[a].name == FACE_ROOT for a in _ancestors(rig, parent))
    if include_self:
        walk(transform, parent, start_under)
    else:
        for c in store.tree(transform)["m_Children"]:
            walk(store.resolve(transform, c), parent, start_under)
    return out


def _ancestors(rig: Rig, i: int | None):
    while i is not None:
        yield i
        i = rig.bones[i].parent


@dataclass
class Mesh:
    id: str
    name: str
    positions: np.ndarray      # glTF's space
    normals: np.ndarray
    uv: np.ndarray             # glTF's convention (v down)
    joints: np.ndarray         # n × 4 rig indices
    weights: np.ndarray
    submeshes: list[np.ndarray]
    materials: list[str]


def skin(mesh: MeshData, bones: list[int], rig: Rig) -> tuple[np.ndarray, np.ndarray]:
    """The mesh's vertices and normals where the rig's bones put them, in Unity's space: each vertex
    by its weighted bones' world matrix times their bind pose, as the game skins it."""
    mats = np.stack([rig.bones[b].world @ bp for b, bp in zip(bones, mesh.bind_poses)])
    w = mesh.bone_weights / np.maximum(mesh.bone_weights.sum(axis=1, keepdims=True), 1e-12)
    blended = np.einsum("nk,nkij->nij", w, mats[mesh.bone_indices])
    v = np.c_[mesh.positions, np.ones(len(mesh.positions))]
    pos = np.einsum("nij,nj->ni", blended, v)[:, :3]
    nrm = np.einsum("nij,nj->ni", blended[:, :3, :3], mesh.normals)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    return pos, nrm


def mesh_from(mesh: MeshData, bones: list[int], rig: Rig, mid: str, name: str, materials: list[str]) -> Mesh:
    pos, nrm = skin(mesh, bones, rig)
    uv = mesh.uv0 if mesh.uv0 is not None else np.zeros((len(pos), 2))
    joints = np.asarray(bones)[mesh.bone_indices]
    weights = mesh.bone_weights / np.maximum(mesh.bone_weights.sum(axis=1, keepdims=True), 1e-12)
    joints = np.where(weights > 0, joints, 0)
    return Mesh(mid, name, space.vector_to_gltf(pos), space.direction_to_gltf(nrm),
                np.c_[uv[:, 0], 1.0 - uv[:, 1]], joints, weights,
                [space.triangles_to_gltf(t) for t in mesh.submeshes], materials)


@dataclass
class Pass:
    kind: str                  # "body" or "outfit"
    outfit: int | None
    meshes: list[Mesh] = field(default_factory=list)
    body_textures: list[dict] = field(default_factory=list)


class ExportBundle:
    def __init__(self, game: str, name: str, rig: Rig):
        self.game, self.name, self.rig = game, name, rig
        self.passes: list[Pass] = []
        self.materials: list[dict] = []
        self.textures: list[tuple[str, np.ndarray]] = []

    def texture(self, pixels: np.ndarray) -> str:
        path = f"textures/{len(self.textures) + 1:04d}.png"
        self.textures.append((path, pixels))
        return path

    def write(self, folder: Path, card_png: bytes | None):
        folder = Path(folder)
        if folder.exists():
            for f in sorted(folder.rglob("*"), reverse=True):
                f.unlink() if f.is_file() else f.rmdir()
        folder.mkdir(parents=True, exist_ok=True)
        self.rig.assign_ids()
        for path, pixels in self.textures:
            write_bytes(folder / path, _png(pixels))
        bones = []
        rests = [self.rig.rest(i) for i in range(len(self.rig.bones))]
        for i, b in enumerate(self.rig.bones):
            local = np.linalg.inv(rests[b.parent]) @ rests[i] if b.parent is not None else rests[i]
            record = {"id": b.id, "name": b.name, "parent": self.rig.bones[b.parent].id if b.parent is not None else None}
            if b.role:
                record["role"] = b.role
            record.update({"group": b.group, "translation": [float(x) for x in local[:3, 3]],
                           "rotation": [float(x) for x in matrix_quaternion(local[:3, :3])], "scale": [1.0, 1.0, 1.0]})
            scale = np.linalg.norm(b.world[:3, :3], axis=0)
            if np.abs(scale - 1).max() > 1e-6:
                record["game_scale"] = [float(x) for x in scale]
            bones.append(record)
        passes = []
        for p in self.passes:
            stem = "body" if p.kind == "body" else f"outfits/{p.outfit:02d}/outfit"
            write_bytes(folder / f"{stem}.glb", self._glb(p, rests))
            data = {"kind": p.kind, "outfit": p.outfit,
                    "meshes": [{"id": m.id, "name": m.name, "materials": m.materials, "alternate": False} for m in p.meshes]}
            if p.body_textures:
                data["body_textures"] = p.body_textures
            write_json(folder / f"{stem}.json", data, compact=False)
            passes.append({"kind": p.kind, "outfit": p.outfit, "mesh": f"{stem}.glb", "data": f"{stem}.json"})
        write_json(folder / "skeleton.json", {"bones": bones}, compact=False)
        write_json(folder / "materials.json", {"materials": self.materials}, compact=False)
        write_json(folder / "expressions.json", {"expressions": [], "effects": []}, compact=False)
        write_json(folder / "physics.json", {"chains": [], "colliders": []}, compact=False)
        write_json(folder / "character.json", {"name": self.name}, compact=False)
        if card_png is not None:
            write_bytes(folder / "card.png", card_png)
        write_json(folder / "manifest.json", {
            "game": self.game, "schema_version": SCHEMA_VERSION, "exporter": {"name": f"{NAME} Extractor", "version": VERSION},
            "exported_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "character_name": self.name, "card": "card.png" if card_png is not None else None,
            "options": {"all_outfits": sum(p.kind == "outfit" for p in self.passes) > 1, "all_variations": False, "physics": False, "enabled_shape_keys": False,
                        "current_pose": False},
            "passes": passes}, compact=False)

    def _glb(self, p: Pass, rests) -> bytes:
        g = Glb()
        rig = self.rig
        nodes = []
        children: dict[int, list[int]] = {}
        for i, b in enumerate(rig.bones):
            if b.parent is not None:
                children.setdefault(b.parent, []).append(i)
        for i, b in enumerate(rig.bones):
            local = np.linalg.inv(rests[b.parent]) @ rests[i] if b.parent is not None else rests[i]
            node = {"name": b.id, "extras": {"id": b.id}, "translation": [float(x) for x in local[:3, 3]],
                    "rotation": [float(x) for x in matrix_quaternion(local[:3, :3])]}
            if i in children:
                node["children"] = children[i]
            nodes.append(node)
        roots = [i for i, b in enumerate(rig.bones) if b.parent is None]
        ibm = np.stack([np.linalg.inv(r).T.reshape(-1) for r in rests]).astype("<f4")
        skin = {"joints": list(range(len(rig.bones))), "inverseBindMatrices": g.accessor(ibm, "MAT4", FLOAT),
                "skeleton": roots[0]}
        meshes, materials, mesh_nodes = [], [], []
        mat_index: dict[str, int] = {}
        for m in p.meshes:
            attrs = {"POSITION": g.vec(m.positions, 3, bounds=True), "NORMAL": g.vec(m.normals, 3),
                     "TEXCOORD_0": g.vec(m.uv, 2),
                     "JOINTS_0": g.accessor(m.joints.astype("<u2"), "VEC4", UINT16),
                     "WEIGHTS_0": g.vec(m.weights, 4)}
            prims = []
            for sub, mat in zip(m.submeshes, m.materials):
                if mat not in mat_index:
                    mat_index[mat] = len(materials)
                    materials.append({"name": mat, "extras": {"id": mat}})
                idx = g.accessor(np.asarray(sub, dtype="<u4"), "SCALAR", UINT32, target=ELEMENT_ARRAY_BUFFER)
                prims.append({"attributes": attrs, "indices": idx, "material": mat_index[mat]})
            meshes.append({"name": m.id, "extras": {"id": m.id}, "primitives": prims})
            mesh_nodes.append(len(nodes))
            nodes.append({"name": m.id, "extras": {"id": m.id}, "mesh": len(meshes) - 1, "skin": 0})
        gltf = {"asset": {"version": "2.0", "generator": f"{NAME} Extractor {VERSION}"}, "scene": 0,
                "scenes": [{"nodes": roots + mesh_nodes}], "nodes": nodes, "skins": [skin], "meshes": meshes,
                "materials": materials}
        return g.write(gltf)


def _png(pixels: np.ndarray) -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(np.ascontiguousarray(pixels.astype(np.uint8))).save(buf, format="PNG")
    return buf.getvalue()
