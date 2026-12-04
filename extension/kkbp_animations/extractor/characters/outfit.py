"""Hair and clothes: an Outfit Pass per outfit the Reference Character wears (D10: body first, then hair,
then clothes), as KKBP's exporter puts both in each Outfit's Pass. Outfit 00 is the card's first outfit,
which SFW assets are shown in; Outfit 01 its second, which NSFW assets are shown in.

- Hair: each of the card's hair parts is its list item's prefab, under the head bone the game hangs
  hair from; its bones come along (group `hair`) and its meshes are skinned to them.
- Clothes: each worn item's prefab skinned to the body's bones by name, as the game does. A composite
  school top is its sub-parts (games.py). The outer shoes are worn, as in the maker. The top's masks
  cut what is under it, as the game sets them: its body mask the skin (`body_textures`), its bra mask
  the bra and a jacket's inner mask the shirt under it (`alpha_mask` on their materials). A top worn
  without a bra hides the bra, and a bottom that says so hides the shorts.
- Colours: skin.py; every material gets its main texture with light and dark variants (ADR 0010).
Only GameObjects active in the prefab are taken: the others are the game's alternate clothing states.
"""

from __future__ import annotations

import re

import numpy as np

from ..skeleton import component, game_object, name_of
from ..unity import MeshData, Ref, Store
from . import skin
from .body import CharacterError, shader_name
from .export import Pass, add_tree, mesh_from

MAX_TEXTURE = 1024
DUMMY = "p_dummy"
# The game's clothes parts, in the card's order (games.py, clothes_categories).
TOP, BOTTOM, BRA, SHORTS = 0, 1, 2, 3


def add_outfits(install, reader, card, items, bundle, parts):
    """An Outfit Pass for each of the card's outfits the Game's data names (the SFW one, then the one
    NSFW assets are shown in, D10); an outfit slot the card leaves without clothes gives no Pass."""
    hair_roots: dict[str, int] = {}
    for coordinate in install.game.characters.outfits:
        if coordinate < len(card.coordinates):
            add_outfit(install, reader, card, items, bundle, parts, coordinate, hair_roots)


def add_outfit(install, reader, card, items, bundle, parts, coordinate, hair_roots):
    g = install.game.characters
    rig = bundle.rig
    outfit = Pass("outfit", coordinate)
    head_parent = rig.find(g.hair_parent, below=parts["head_root"])
    wears = False
    for cat, part in zip(g.hair_categories, card.hair["parts"]):
        row = items.get(cat, {}).get(int(part["id"]))
        if row is None:
            raise CharacterError(f"{card.path.name}: hair {part['id']} isn't in the base game's lists")
        if row["MainData"] == DUMMY:
            continue
        colors = {"_Color": part["baseColor"], "_Color2": part["startColor"], "_Color3": part["endColor"],
                  "_LineColor": part.get("outlineColor", [0, 0, 0, 1])}
        _prefab(reader, row, bundle, outfit, rig, head_parent, "hair", colors,
                [part["baseColor"], part["startColor"], part["endColor"]], None, hair_roots)
    clothes = card.coordinates[coordinate]["clothes"]
    worn = list(zip(g.clothes_categories, clothes["parts"]))
    shoes = clothes["parts"][len(g.clothes_categories)] if len(clothes["parts"]) > len(g.clothes_categories) else None
    if shoes is not None and int(shoes["id"]) != 0:
        worn[-1] = (g.clothes_categories[-1], shoes)   # the outer shoes, as the maker shows them
    top_rows = _rows(items, g, worn[TOP][0], worn[TOP][1], clothes)
    bottom_rows = _rows(items, g, worn[BOTTOM][0], worn[BOTTOM][1], clothes)
    hidden = set()
    if any(r.get("NotBra") == "1" for r in top_rows):
        hidden.add(BRA)       # the top is worn without a bra
    if any(r.get("HideShorts") == "1" for r in bottom_rows):
        hidden.add(SHORTS)    # the bottom hides the shorts under it
    bra_mask = None
    for index, (cat, part) in enumerate(worn):
        if index in hidden:
            continue
        rows = _rows(items, g, cat, part, clothes)
        colors = [c["baseColor"] for c in part["colorInfo"][:3]]
        inner = None
        for n, r in enumerate(rows):
            if r["MainData"] == DUMMY:
                continue
            mats = _prefab(reader, r, bundle, outfit, rig, parts["root"], "accessory",
                           {"_Color": colors[0], "_Color2": colors[1], "_Color3": colors[2]}, colors, r, hair_roots)
            wears = True
            if index == TOP and n == 0 and len(rows) > 1:
                inner = mats   # a composite top's inner part, which the jacket's inner mask cuts
            if index == TOP:
                mask = _mask(reader, r, "OverBodyMask")
                if mask is not None:
                    outfit.body_textures.append({"material": "cf_m_body" if card.sex == "female" else "cm_m_body",
                                                 "texture": _alpha(bundle, mask)})
                bra_mask = bra_mask if bra_mask is not None else _mask(reader, r, "OverBraMask")
                inner_mask = _mask(reader, r, "OverInnerMask")
                if inner_mask is not None and inner:
                    _add_alpha(bundle, inner, _alpha(bundle, inner_mask))
            if index == BRA and bra_mask is not None:
                # The game lays the top's bra mask over the bra's UVs, or over their lower half for a bra
                # whose list says so (ChaControl.ChangeClothesTop).
                half = r["MabUV"] == "1" if "MabUV" in r else r.get("Coordinate") == "2"
                _add_alpha(bundle, mats, _alpha(bundle, bra_mask, offset=[0.0, -1.0] if half else [0.0, 0.0],
                                                scale=[1.0, 2.0] if half else [1.0, 1.0]))
    if wears:
        bundle.passes.append(outfit)


def _rows(items, g, cat, part, clothes) -> list[dict]:
    """A worn item's list rows: its own, or a composite school top's sub-parts (games.py)."""
    row = items.get(cat, {}).get(int(part["id"]))
    if row is None:
        raise CharacterError(f"clothes item {part['id']} (list {cat}) isn't in the base game's lists")
    if row["MainData"] == DUMMY and cat == g.clothes_categories[TOP]:
        subs = g.top_sub_parts.get(int(row.get("Kind", 0)), ())
        return [items[c][int(i)] for c, i in zip(subs, clothes.get("subPartsId", []))
                if int(i) in items.get(c, {}) and items[c][int(i)]["MainData"] != DUMMY]
    return [row]


def _mask(reader, row, key):
    name = row.get(key, "0")
    if name in ("0", ""):
        return None
    return _texture(reader, row.get(f"{key}AB", "0") if row.get(f"{key}AB", "0") != "0" else row["MainAB"], name)


def _alpha(bundle, pixels, offset=(0.0, 0.0), scale=(1.0, 1.0)) -> dict:
    return {"role": "alpha_mask", "raw": "_AlphaMask", "file": bundle.texture(pixels), "offset": list(offset),
            "scale": list(scale)}


def _add_alpha(bundle, material_ids, texture):
    """The mask on each of an item's materials, as the game sets it on the item's renderers."""
    for m in bundle.materials:
        if m["id"] in material_ids and not any(t.get("role") == "alpha_mask" for t in m["textures"]):
            m["textures"].append(dict(texture))


def _prefab(reader, row, bundle, outfit, rig, parent, group, color_values, colors, list_row, hair_roots) -> list[str]:
    """Adds an item's prefab to the Pass; returns the ids of the materials it made."""
    made: list[str] = []
    store = reader.store(row["MainAB"])
    root = game_object(store, row["MainData"])
    root_t = component(store, root, "Transform")
    own, prefab_root = {}, None
    if group == "hair":   # clothes bring no bones of their own: the game skins them to the body's
        if row["MainData"] in hair_roots:   # the same hair in every outfit: its bones are added once
            prefab_root = hair_roots[row["MainData"]]
            own = {rig.bones[i].name: i for i in range(len(rig.bones)) if rig.is_below(i, prefab_root)}
        else:
            own = add_tree(rig, store, root_t, parent, group=lambda name, under: group, skip=lambda name: False)
            prefab_root = hair_roots[row["MainData"]] = own[name_of(store, root_t)]
    for go, renderer, skinned in _renderers(store, root, install_alternates(reader)):
        if not skinned and store.tree(go)["m_Name"] not in own:
            continue   # a rigid clothes part: none in the base game's lists as far as measured
        if skinned:
            names = [name_of(store, store.resolve(renderer, b)) for b in store.tree(renderer)["m_Bones"]]
            bones = [rig.find(n, below=prefab_root) if group == "hair" else None for n in names]
            bones = [b if b is not None else rig.find(n) for b, n in zip(bones, names)]
            if any(b is None for b in bones):
                missing = sorted({n for b, n in zip(bones, names) if b is None})
                raise CharacterError(f"{row['MainData']}: bones the skeleton lacks: {missing[:5]}")
            mesh = store.mesh(store.resolve(renderer, store.tree(renderer)["m_Mesh"]))
        else:
            filt = component(store, go, "MeshFilter")
            mesh = store.mesh(store.resolve(filt, store.tree(filt)["m_Mesh"]))
            n = len(mesh.positions)
            mesh.bone_indices = np.zeros((n, 4), dtype=np.int64)
            mesh.bone_weights = np.tile([1.0, 0, 0, 0], (n, 1)).astype(np.float32)
            mesh.bind_poses = [np.eye(4)]
            bones = [own[store.tree(go)["m_Name"]]]
        if mesh.positions is None or not len(mesh.positions):
            continue
        mats = []
        for slot, m in enumerate(store.tree(renderer)["m_Materials"][:len(mesh.submeshes)]):
            mref = store.resolve(renderer, m)
            mats.append(_material(reader, store, mref, bundle, color_values, colors, list_row))
        made += mats
        name = store.tree(go)["m_Name"]
        outfit.meshes.append(mesh_from(mesh, bones, rig, _unique(name, {x.id for x in outfit.meshes} | _body_mesh_ids(bundle)),
                                       name, mats))
    return made


def install_alternates(reader):
    return re.compile(reader.install.game.characters.alternate_state_nodes or r"(?!)")


def _renderers(store: Store, root: Ref, alternate: re.Pattern):
    """(GameObject, renderer, skinned) of every renderer on an active GameObject below `root` and not
    under one of the half-off states' nodes."""
    stack = [(root, True)]
    while stack:
        go, active = stack.pop()
        tree = store.tree(go)
        active = active and bool(tree.get("m_IsActive", 1)) and not alternate.match(tree.get("m_Name", ""))
        if active:
            smr = component(store, go, "SkinnedMeshRenderer")
            mr = component(store, go, "MeshRenderer")
            if smr is not None:
                yield go, smr, True
            elif mr is not None and component(store, go, "MeshFilter") is not None:
                yield go, mr, False
        t = component(store, go, "Transform")
        for c in store.tree(t)["m_Children"]:
            ct = store.resolve(t, c)
            stack.append((store.resolve(ct, store.tree(ct)["m_GameObject"]), active))


def _material(reader, store, mref, bundle, color_values, colors, list_row) -> str:
    mt = store.tree(mref)
    sp = mt["m_SavedProperties"]

    def pairs(x):
        return x.items() if isinstance(x, dict) else [(k, v) for k, v in x]
    own_colors = {k: [v["r"], v["g"], v["b"], v["a"]] for k, v in pairs(sp["m_Colors"])}
    floats = {k: float(v) for k, v in pairs(sp["m_Floats"])}
    for k, v in color_values.items():
        if k in own_colors:
            own_colors[k] = [float(x) for x in v]
    tex = {k: store.resolve(mref, v["m_Texture"]) for k, v in pairs(sp["m_TexEnvs"])}
    main = mask = None
    if list_row is not None:
        ab = list_row.get("MainTexAB", "0")
        main = _texture(reader, list_row["MainAB"] if ab in ("0", "") else ab, list_row.get("MainTex", "0"))
        ab = list_row.get("ColorMaskAB", "0")
        mask = _texture(reader, list_row["MainAB"] if ab in ("0", "") else ab, list_row.get("ColorMaskTex", "0"))
    if main is None and tex.get("_MainTex") is not None and store.is_loaded(tex["_MainTex"]):
        main = _small(store.pixels(tex["_MainTex"]))
    if mask is None and tex.get("_ColorMask") is not None and store.is_loaded(tex["_ColorMask"]):
        mask = _small(store.pixels(tex["_ColorMask"]))
    pixels = skin.colored(main, mask, colors)
    light, dark = skin.light_dark(pixels, own_colors.get("_ShadowColor", [1, 1, 1, 1]))
    textures = []
    for variant, p in ((None, pixels), ("light", light), ("dark", dark)):
        t = {"role": "main", "raw": "_MainTex", "file": bundle.texture(p), "offset": [0.0, 0.0], "scale": [1.0, 1.0]}
        if variant:
            t["variant"] = variant
        textures.append(t)
    mid = _unique(re.sub(r"[^A-Za-z0-9_.-]", "_", mt.get("m_Name", "mat")) or "mat", {m["id"] for m in bundle.materials})
    blend = "cutout" if (pixels[..., 3] < 250).any() else "opaque"
    bundle.materials.append({"id": mid, "name": mt.get("m_Name", mid), "shader": shader_name(store, mref),
                             "blend_mode": blend, "colors": own_colors, "floats": floats, "vectors": {},
                             "textures": textures})
    return mid


def _texture(reader, bundle_path, name) -> np.ndarray | None:
    if not name or name == "0" or not bundle_path or bundle_path == "0":
        return None
    s = reader.store(bundle_path)
    for ref in s.refs("Texture2D"):
        if s.name(ref) == name:
            return _small(s.pixels(ref))
    return None


def _small(pixels: np.ndarray) -> np.ndarray:
    h, w = pixels.shape[:2]
    if max(h, w) <= MAX_TEXTURE:
        return pixels
    from PIL import Image
    f = MAX_TEXTURE / max(h, w)
    return np.asarray(Image.fromarray(pixels).resize((max(1, int(w * f)), max(1, int(h * f))), Image.LANCZOS))


def _body_mesh_ids(bundle) -> set[str]:
    return {m.id for p in bundle.passes for m in p.meshes}


def _unique(base: str, used: set[str]) -> str:
    out, n = base[:60], 1
    while out in used:
        n += 1
        out = f"{base[:56]}_{n}"
    return out
