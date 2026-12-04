"""The body skeleton Clips bind to: the Transform tree below its root GameObject (ADR 0007).

Bones are listed parents first, in the game's child order, with their path below the root and the
CRC-32 of that path, which is how a Clip's binding names a bone. Values stay in Unity's space here.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..bundle.hashing import path_hash
from .unity import Ref, Store


@dataclass(frozen=True)
class Bone:
    name: str
    parent: int | None
    path: str
    crc32: int
    translation: tuple[float, float, float]
    rotation: tuple[float, float, float, float]   # Unity's (x, y, z, w)
    scale: tuple[float, float, float]
    ref: Ref


@dataclass
class Skeleton:
    root: str
    bones: list[Bone]

    def __post_init__(self):
        self.by_hash = {b.crc32: i for i, b in enumerate(self.bones)}
        self.by_name = {b.name: i for i, b in enumerate(self.bones)}
        self._below: dict[int, dict[int, int]] | None = None

    def below(self) -> dict[int, dict[int, int]]:
        """For each bone, the path hashes of the bones below it, relative to it: how a Clip played by an
        Animator on that bone (Studio's hand poses) binds them."""
        if self._below is None:
            out: dict[int, dict[int, int]] = {}
            for i, b in enumerate(self.bones):
                parts = b.path.split("/")
                chain, p = [], b.parent
                while p is not None:
                    chain.append(p)
                    p = self.bones[p].parent
                for depth, ancestor in enumerate(chain, start=1):
                    out.setdefault(ancestor, {})[path_hash("/".join(parts[-depth:]))] = i
            self._below = out
        return self._below

    def rest(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Every bone's local translation, rotation (x, y, z, w) and scale, as n × 3, n × 4, n × 3."""
        return (np.array([b.translation for b in self.bones], dtype=np.float64),
                np.array([b.rotation for b in self.bones], dtype=np.float64),
                np.array([b.scale for b in self.bones], dtype=np.float64))


def component(store: Store, go: Ref, type_name: str) -> Ref | None:
    for c in store.tree(go)["m_Component"]:
        ref = store.resolve(go, c["component"] if "component" in c else c)
        if ref is not None and store.type_of(ref) == type_name:
            return ref
    return None


def game_object(store: Store, name: str) -> Ref:
    """The GameObject named `name`, preferring one at the top of its hierarchy."""
    found = []
    for ref in store.refs("GameObject"):
        if store.tree(ref).get("m_Name") == name:
            t = component(store, ref, "Transform")
            top = t is not None and store.resolve(t, store.tree(t)["m_Father"]) is None
            found.append((not top, ref))
    if not found:
        raise KeyError(f"no GameObject {name!r}")
    return sorted(found)[0][1]


def name_of(store: Store, transform: Ref) -> str:
    go = store.resolve(transform, store.tree(transform)["m_GameObject"])
    return store.tree(go)["m_Name"]


def read_skeleton(store: Store, root: str) -> Skeleton:
    """Every Transform below the GameObject `root`; bones directly below it have no parent."""
    top = component(store, game_object(store, root), "Transform")
    bones: list[Bone] = []

    def walk(t: Ref, path: str, parent: int | None):
        tree = store.tree(t)
        name = name_of(store, t)
        p, r, s = tree["m_LocalPosition"], tree["m_LocalRotation"], tree["m_LocalScale"]
        bones.append(Bone(name, parent, path, path_hash(path), (p["x"], p["y"], p["z"]),
                          (r["x"], r["y"], r["z"], r["w"]), (s["x"], s["y"], s["z"]), t))
        index = len(bones) - 1
        for child in tree["m_Children"]:
            c = store.resolve(t, child)
            walk(c, f"{path}/{name_of(store, c)}", index)

    for child in store.tree(top)["m_Children"]:
        c = store.resolve(top, child)
        walk(c, name_of(store, c), None)
    return Skeleton(root, bones)


def path_hashes(store: Store, root: str) -> set[int]:
    """The path hashes of every Transform below `root`."""
    return {b.crc32 for b in read_skeleton(store, root).bones}
