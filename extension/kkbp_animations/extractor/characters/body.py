"""A faceless Reference Character's body (ADR 0003, ADR 0008): the body skeleton shaped by the card,
the head skeleton under it, the body mesh and the face mesh with no face (a blank skin material).

Hair and clothes go in Outfit Passes, one per outfit the character wears (outfit.py), as KKBP's
exporter puts them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..cards import Card
from ..games import Install
from ..reader import Reader
from ..skeleton import component, game_object, read_skeleton
from ..unity import Ref, Store
from . import roles, shape, skin
from .export import FACE_ROOT, ExportBundle, Mesh, Pass, Rig, _ancestors, add_tree, mesh_from
from .lists import text_bytes


class CharacterError(ValueError):
    pass


@dataclass
class Built:
    bundle: ExportBundle
    files: set[Path] = field(default_factory=set)


def _text(store: Store, name: str) -> bytes:
    for ref in store.refs("TextAsset"):
        t = store.tree(ref)
        if t.get("m_Name") == name:
            return text_bytes(t)
    raise CharacterError(f"no TextAsset {name!r}")


def smr_of(store: Store, root_go: Ref, mesh_name: str) -> Ref:
    """The SkinnedMeshRenderer on the GameObject named `mesh_name` below `root_go`."""
    stack = [component(store, root_go, "Transform")]
    while stack:
        t = stack.pop()
        tree = store.tree(t)
        go = store.resolve(t, tree["m_GameObject"])
        if store.tree(go).get("m_Name") == mesh_name:
            smr = component(store, go, "SkinnedMeshRenderer")
            if smr is not None:
                return smr
        stack += [store.resolve(t, c) for c in tree["m_Children"]]
    raise CharacterError(f"no skinned mesh {mesh_name!r}")


def smr_bones(store: Store, smr: Ref) -> list[str]:
    from ..skeleton import name_of
    return [name_of(store, store.resolve(smr, b)) for b in store.tree(smr)["m_Bones"]]


def material_record(store: Store, smr: Ref, mid: str, role: str | None, main: np.ndarray, bundle: ExportBundle,
                    blend_mode: str = "opaque", slot: int = 0) -> dict:
    """A material of the bundle from the renderer's own material: its shader values as the game set
    them, and a main texture with its light and dark variants (skin.py)."""
    mref = store.resolve(smr, store.tree(smr)["m_Materials"][slot])
    mt = store.tree(mref)
    sp = mt["m_SavedProperties"]

    def pairs(x):
        return x.items() if isinstance(x, dict) else [(k, v) for k, v in x]
    colors = {k: [v["r"], v["g"], v["b"], v["a"]] for k, v in pairs(sp["m_Colors"])}
    floats = {k: float(v) for k, v in pairs(sp["m_Floats"])}
    light, dark = skin.light_dark(main, colors.get("_ShadowColor", [1, 1, 1, 1]))
    textures = []
    for variant, pixels in ((None, main), ("light", light), ("dark", dark)):
        t = {"role": "main", "raw": "_MainTex", "file": bundle.texture(pixels), "offset": [0.0, 0.0], "scale": [1.0, 1.0]}
        if variant:
            t["variant"] = variant
        textures.append(t)
    record = {"id": mid, "name": mt.get("m_Name", mid), "shader": shader_name(store, mref)}
    if role:
        record["role"] = role
    record.update({"blend_mode": blend_mode, "colors": colors, "floats": floats, "vectors": {}, "textures": textures})
    return record


def shader_name(store: Store, material: Ref) -> str:
    ref = store.resolve(material, store.tree(material)["m_Shader"])
    if ref is not None and store.is_loaded(ref):
        try:
            name = store.tree(ref).get("m_ParsedForm", {}).get("m_Name") or store.name(ref)
            store.forget(ref)
            if name:
                return name
        except Exception:   # a shader whose typetree UnityPy can't read
            pass
    return "Shader Forge/main_skin"


def build_body(install: Install, reader: Reader, card: Card, items: dict, name: str) -> tuple[ExportBundle, dict]:
    g = install.game.characters
    if card.body.get("typeBone", 0) != 0:
        raise CharacterError(f"{card.path.name}: body type {card.body.get('typeBone')}; a Built-in Card needs 0")
    store = reader.store(g.body_bundle)
    skeleton = read_skeleton(store, install.game.skeleton_root)
    rest = {b.name: (b.translation, b.rotation, b.scale) for b in skeleton.bones}
    keys = shape.read_keys(_text(store, g.shape_keys))
    cats = shape.read_categories(_text(reader.store(g.shape_list_bundle), g.shape_categories).decode("utf-8"))
    locals_ = shape.shaped_locals(rest, keys, cats, shape.slider_values(card.body, card.sex), card.sex)

    rig = Rig()
    top = rig.add("BodyTop", None, np.eye(4), "deform")
    root = rig.add(install.game.skeleton_root, top, np.eye(4), "deform")
    body_bones = add_tree(rig, store, component(store, game_object(store, install.game.skeleton_root), "Transform"),
                          root, locals_=locals_, group=roles.body_group, include_self=False)
    head_parent = body_bones[g.head_parent]
    head_t = component(store, game_object(store, g.head_skeleton), "Transform")
    head_bones = add_tree(rig, store, head_t, head_parent, group=roles.body_group)
    head_root = head_bones[g.head_skeleton]

    bundle = ExportBundle(install.game.id, name, rig)
    body_pass = Pass("body", None)
    bundle.passes.append(body_pass)
    skin_main = skin.flat(skin.skin_color(card.body))

    # The body.
    prefab = dict(g.body_prefabs)[card.sex]
    smr = smr_of(store, game_object(store, prefab), g.body_mesh)
    bones = [rig.find(n, below=root) for n in smr_bones(store, smr)]
    if any(b is None for b in bones):
        raise CharacterError(f"{prefab}'s {g.body_mesh} has bones the body skeleton lacks")
    mesh = store.mesh(store.resolve(smr, store.tree(smr)["m_Mesh"]))
    material = material_record(store, smr, "cf_m_body" if card.sex == "female" else "cm_m_body", "body", skin_main, bundle)
    bundle.materials.append(material)
    body_pass.meshes.append(mesh_from(mesh, bones, rig, g.body_mesh, g.body_mesh, [material["id"]]))

    # The face mesh, blank (ADR 0008).
    head = items.get(g.head_category, {}).get(int(card.face.get("headId", 0)))
    if head is None:
        raise CharacterError(f"{card.path.name}: head {card.face.get('headId')} isn't in the base game's lists")
    hstore = reader.store(head["MainAB"])
    hsmr = smr_of(hstore, game_object(hstore, head["MainData"]), g.face_mesh)
    hbones = [rig.find(n, below=head_root) for n in smr_bones(hstore, hsmr)]
    if any(b is None for b in hbones):
        raise CharacterError(f"{head['MainData']}'s {g.face_mesh} has bones the head skeleton lacks")
    hmesh = hstore.mesh(hstore.resolve(hsmr, hstore.tree(hsmr)["m_Mesh"]))
    fmat = material_record(hstore, hsmr, "cf_m_face_00", "face", skin_main, bundle)
    fmat["name"] = f"{fmat['name']} (blank)"
    bundle.materials.append(fmat)
    body_pass.meshes.insert(0, mesh_from(hmesh, hbones, rig, g.face_mesh, g.face_mesh, [fmat["id"]]))
    return bundle, {"root": root, "head_root": head_root, "body_bones": body_bones, "head_bones": head_bones}


def settle_groups(rig: Rig, meshes: list[Mesh]):
    """KKBP's rule: a helper bone some mesh weights, or above one, isn't safe to delete; it is `face` if
    it is at or below the face root and `deform` otherwise."""
    weighted = set()
    for m in meshes:
        weighted.update(int(j) for j, w in zip(m.joints.reshape(-1), m.weights.reshape(-1)) if w > 0)
    needed = set()
    for i in weighted:
        while i is not None and i not in needed:
            needed.add(i)
            i = rig.bones[i].parent
    for i in needed:
        b = rig.bones[i]
        if b.group == "helper":
            below = any(rig.bones[a].name == FACE_ROOT for a in _ancestors(rig, i))
            b.group = "face" if below else "deform"
