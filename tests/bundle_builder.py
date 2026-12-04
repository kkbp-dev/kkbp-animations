"""Writes small, valid Bundle Folders for tests, so they go through the real check.

    b = ClipBundleBuilder()                     # the default bundle: see _default
    b.clips["walk"]["frames"] = 12              # change the symbolic content before building
    path = b.build(tmp_path)                    # writes <tmp_path>/bundle/ and returns it
    edit_json(path, "entries", lambda d: d["entries"].pop())   # break it after building

Content is symbolic until `build`: bones name their parent, entries and Height Blends name Clips by
short keys, which `build` turns into Content Hashes. Clip files are real. A clip's `tracks`, when
given, replace those its moves make; its `raw` bytes replace its whole file; its `record` overrides
fields of its record. The
Reference Characters are stub Export Bundles: a manifest.json and a body.json. Standard library only.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path

from bundle import SCHEMA_VERSION, clipfile, hashing
from bundle.clipfile import Track

IDENTITY = [1.0, 0.0, 0.0, 0.0]
ONE = [1.0, 1.0, 1.0]


def turn(angle: float, axis: int = 2) -> tuple[float, ...]:
    """A unit quaternion [w, x, y, z] turning `angle` radians about axis 0, 1 or 2."""
    q = [math.cos(angle / 2), 0.0, 0.0, 0.0]
    q[1 + axis] = math.sin(angle / 2)
    return tuple(q)


class ClipBundleBuilder:
    def __init__(self, game: str = "KK", nsfw: bool = True):
        self.game = game
        self.nsfw = nsfw
        self.root_name = "p_cf_body_bone"
        self.bones: list[dict] = []
        self.clips: dict[str, dict] = {}
        self.blends: dict[str, dict] = {}
        self.entries: list[dict] = []
        self.positions: list[dict] = []
        self.sources: list[str] = []
        self.skipped: list[dict] = []
        self.characters = {sex: export_manifest(game, sex) for sex in ("female", "male")}
        self._path_ids = 100
        _default(self)

    # --- content ---------------------------------------------------------------------------

    def bone(self, name, parent=None, translation=(0.0, 0.0, 0.0), rotation=IDENTITY, scale=ONE):
        self.bones.append({"name": name, "parent": parent, "translation": list(translation),
                           "rotation": list(rotation), "scale": list(scale)})

    def bone_index(self, name) -> int:
        return next(i for i, b in enumerate(self.bones) if b["name"] == name)

    def clip(self, key, sex, frames, bundle, *, loop=False, moves=None, bones=None, also=(), dropped=()):
        """A Clip. It binds the translation, rotation and scale of `bones` (by name; all by default) at
        rest, except `moves`: {(bone, attribute): function of the frame giving its value}. `also` adds
        origins (bundle, name) the Extractor merged into it."""
        self._path_ids += 1
        origins = [{"bundle": bundle, "path_id": str(self._path_ids), "name": key}]
        for b, name in also:
            self._path_ids += 1
            origins.append({"bundle": b, "path_id": str(self._path_ids), "name": name})
        self.clips[key] = {"sex": sex, "frames": frames, "loop": loop, "moves": dict(moves or {}),
                           "bones": bones, "origins": origins,
                           "dropped": [{"reason": r, "count": n} for r, n in dropped],
                           "tracks": None, "raw": None, "record": {}}

    def tracks(self, key) -> list[Track]:
        c = self.clips[key]
        names = c["bones"] or [b["name"] for b in self.bones]
        out = []
        for name in sorted(names, key=self.bone_index):
            bone = self.bones[self.bone_index(name)]
            for attribute in clipfile.ATTRIBUTES:
                move = c["moves"].get((name, attribute))
                if move is None:
                    values = [tuple(_f32(v) for v in bone[attribute])]
                else:
                    values = [tuple(_f32(v) for v in move(f)) for f in range(c["frames"] + 1)]
                animated = len(set(values)) > 1
                out.append(Track(self.bone_index(name), attribute, animated,
                                 tuple(values) if animated else (values[0],)))
        return out

    # --- writing ---------------------------------------------------------------------------

    def build(self, parent: Path, name: str = "bundle") -> Path:
        root = Path(parent) / name
        (root / "clips").mkdir(parents=True)
        ids: dict[str, str] = {}
        clip_records = []
        for key, c in self.clips.items():
            tracks = c["tracks"] if c["tracks"] is not None else self.tracks(key)
            data = c["raw"] if c["raw"] is not None else clipfile.encode(tracks)
            ids[key] = hashing.clip_hash(data)
            (root / "clips" / f"{ids[key]}.bin").write_bytes(data)
            record = {"id": ids[key], "name": c["origins"][0]["name"], "sex": c["sex"], "frames": c["frames"],
                      "loop": c["loop"], "tracks": len(tracks), "floats": clipfile.float_count(tracks),
                      "origins": c["origins"], "dropped": c["dropped"]}
            record.update(c["record"])
            clip_records.append(record)
        blend_ids: dict[str, str] = {}
        blend_records = []
        for key, b in self.blends.items():
            record = {"id": "", "members": [{"clip": ids[k], "threshold": t} for k, t in b["members"]]}
            if b.get("other_height") is not None:
                record["other_height"] = b["other_height"]
            record["id"] = blend_ids[key] = hashing.height_blend_hash(record)
            blend_records.append(record)
        entries = []
        for e in self.entries:
            e = copy.deepcopy(e)
            for p in e["plays"]:
                if "clip" in p:
                    p["clip"] = ids[p["clip"]]
                else:
                    p["height_blend"] = blend_ids[p["height_blend"]]
            entries.append(e)
        skeleton = {"root": self.root_name, "bones": []}
        for b in self.bones:
            parent = None if b["parent"] is None else self.bone_index(b["parent"])
            path = b["name"] if parent is None else f"{skeleton['bones'][parent]['path']}/{b['name']}"
            skeleton["bones"].append({"name": b["name"], "parent": parent, "path": path,
                                      "crc32": hashing.path_hash(path), "translation": b["translation"],
                                      "rotation": b["rotation"], "scale": b["scale"]})
        write_json(root, "skeleton", skeleton)
        write_json(root, "clips", {"clips": clip_records})
        write_json(root, "blends", {"height_blends": blend_records})
        write_json(root, "entries", {"entries": entries})
        write_json(root, "positions", {"positions": copy.deepcopy(self.positions)})
        for sex, manifest in self.characters.items():
            folder = root / "characters" / sex
            folder.mkdir(parents=True)
            (folder / "body.json").write_text('{"meshes": []}\n', encoding="utf-8")
            (folder / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
        write_json(root, "manifest", {
            "game": self.game,
            "schema_version": SCHEMA_VERSION,
            "extractor": {"name": "bundle_builder", "version": "test"},
            "extracted_at": "2026-12-04T12:00:00Z",
            "options": {"nsfw": self.nsfw},
            "sources": [{"path": p, "bytes": 1000 + i, "sha256": hashlib.sha256(p.encode()).hexdigest()}
                        for i, p in enumerate(self.sources)],
            "characters": [{"sex": sex, "card_sha256": hashlib.sha256(sex.encode()).hexdigest(),
                            "schema_version": m["schema_version"]} for sex, m in self.characters.items()],
            "contents": {},
            "skipped": self.skipped,
        })
        refresh_manifest(root)
        return root


def export_manifest(game: str, sex: str) -> dict:
    """A KKBP Export Bundle's manifest.json, as KKBP's exporters write it."""
    return {"game": game, "schema_version": "1.3", "exporter": {"name": "bundle_builder", "version": "test"},
            "exported_at": "2026-12-04T12:00:00Z", "character_name": f"Reference {sex}", "card": None,
            "options": {"all_outfits": False, "all_variations": False, "physics": False,
                        "enabled_shape_keys": False, "current_pose": False},
            "passes": [{"kind": "body", "outfit": None, "mesh": "body.glb", "data": "body.json"}]}


def _f32(x: float) -> float:
    return hashing.float32(x)


# --- the default bundle -------------------------------------------------------------------------

STUDIO = "abdata/studio/anime/00.unity3d"
MAKER = "abdata/custom/custompose.unity3d"
STORY = "abdata/action/animator/00.unity3d"
H_FEMALE = "abdata/h/anim/female/00.unity3d"
H_MALE = "abdata/h/anim/male/00.unity3d"


def _default(b: ClipBundleBuilder):
    """A small Game: a 7-bone skeleton and 19 Clips in every kind of Source List entry.

    The Studio standing Clip and the maker's default pose are one Clip; eating is a Height Blend; the
    hand pose is one frame of two bones; story mode walks and runs (speed Variants) and has an NSFW
    two-height blend; an H Position pairs a female and a male list over two states, the loop in two
    motion Variants; a caress position has one character.
    """
    b.sources = [STUDIO, MAKER, STORY, H_FEMALE, H_MALE, "abdata/chara/oo_base.unity3d",
                 "abdata/studio/info/00.unity3d"]
    b.bone("cf_j_root")
    b.bone("cf_n_height", "cf_j_root")
    b.bone("cf_j_hips", "cf_n_height", translation=(0.0, 0.0, 0.9))
    b.bone("cf_j_spine01", "cf_j_hips", translation=(0.0, 0.0, 0.1))
    b.bone("cf_j_hand_L", "cf_j_spine01", translation=(0.4, 0.0, 0.4), rotation=turn(0.5, 0))
    b.bone("cf_j_index01_L", "cf_j_hand_L", translation=(0.05, 0.0, 0.0), scale=(1.0, 0.9, 0.9))
    b.bone("cf_pv_hand_L", "cf_n_height", translation=(0.5, 0.2, 0.9))

    def sway(bone, step, axis=2, sex="female"):
        return {(bone, "rotation"): lambda f, s=step: turn(s * f, axis)}

    b.clip("f_stand_00", "female", 30, STUDIO, loop=True, moves={
        **sway("cf_j_hips", 0.01), ("cf_pv_hand_L", "translation"): lambda f: (0.5, 0.2 + 0.001 * f, 0.9)},
        also=[(MAKER, "Stand_D_00")], dropped=[("low_poly_binding", 4)])
    for size, step in (("S", 0.02), ("M", 0.03), ("L", 0.04)):
        b.clip(f"f_eat_00_00_{size}", "female", 20, STUDIO, moves=sway("cf_j_spine01", step))
    b.clip("goo", "female", 0, "abdata/studio/base/00.unity3d", bones=["cf_j_hand_L", "cf_j_index01_L"],
           moves={("cf_j_index01_L", "rotation"): lambda f: turn(1.2, 1)})
    b.sources.append("abdata/studio/base/00.unity3d")
    b.clip("f_walk", "female", 24, STORY, loop=True, moves=sway("cf_j_hips", 0.05, 0))
    b.clip("f_run", "female", 16, STORY, loop=True, moves=sway("cf_j_hips", 0.08, 0))
    for size, step in (("S", 0.11), ("M", 0.12), ("L", 0.13)):
        b.clip(f"{size}M_WLoop", "female", 40, STORY, loop=True, moves=sway("cf_j_hips", step, 1))
    b.clip("khh_f_00_Idle", "female", 60, H_FEMALE, loop=True, moves=sway("cf_j_spine01", 0.005))
    b.clip("khh_m_00_Idle", "male", 60, H_MALE, loop=True, moves=sway("cf_j_spine01", 0.006))
    for size, step in (("S", 0.21), ("M", 0.22), ("L", 0.23)):
        b.clip(f"khh_f_00_{size}_WLoop1", "female", 30, H_FEMALE, loop=True, moves=sway("cf_j_hips", step, 1))
    b.clip("khh_f_00_WLoop2", "female", 30, H_FEMALE, loop=True, moves=sway("cf_j_hips", 0.3, 1))
    b.clip("khh_m_00_WLoop1", "male", 30, H_MALE, loop=True, moves=sway("cf_j_hips", 0.31, 1))
    b.clip("khh_m_00_WLoop2", "male", 30, H_MALE, loop=True, moves=sway("cf_j_hips", 0.32, 1))
    b.clip("kha_f_00_Idle", "female", 45, H_FEMALE, loop=True, moves=sway("cf_j_spine01", 0.04, 1))

    b.blends["eat"] = {"members": [("f_eat_00_00_S", 0.0), ("f_eat_00_00_M", 0.5), ("f_eat_00_00_L", 1.0)]}
    b.blends["les"] = {"members": [("SM_WLoop", 0.0), ("MM_WLoop", 0.5), ("LM_WLoop", 1.0)], "other_height": 0.5}
    b.blends["wloop1"] = {"members": [("khh_f_00_S_WLoop1", 0.0), ("khh_f_00_M_WLoop1", 0.5),
                                      ("khh_f_00_L_WLoop1", 1.0)]}

    one = lambda **kind: [{"variant": None, **kind}]  # noqa: E731
    b.entries = [
        {"source": "studio", "group": 0, "group_name": "キャラ", "category": 4, "category_name": "立ち",
         "no": 0, "name": "立ち1", "nsfw": False, "controller": "stand", "state": "f_stand_00",
         "plays": one(clip="f_stand_00")},
        {"source": "studio", "group": 0, "group_name": "キャラ", "category": 9, "category_name": "食事",
         "no": 0, "name": "食べる", "nsfw": False, "controller": "eat", "state": "f_eat_00_00",
         "plays": one(height_blend="eat")},
        {"source": "studio_hand", "hand": "left", "no": 0, "name": "グー", "nsfw": False,
         "controller": "cf_hand_L_00", "state": "goo", "plays": one(clip="goo")},
        {"source": "maker", "no": 0, "name": "基本", "nsfw": False, "controller": "custom_pose",
         "state": "Stand_D_00", "plays": one(clip="f_stand_00")},
        {"source": "story", "personality": None, "actions": [{"id": 3, "label": "歩く"}, {"id": 7, "label": "走る"}],
         "nsfw": False, "controller": "base", "state": "Locomotion",
         "plays": [{"variant": {"parameter": "speed", "value": 0.0}, "clip": "f_walk"},
                   {"variant": {"parameter": "speed", "value": 1.0}, "clip": "f_run"}]},
        {"source": "story", "personality": 10, "actions": [], "nsfw": True, "controller": "c10",
         "state": "Les_WLoop", "plays": one(height_blend="les")},
        _h("HAnime_00_04_00", 4, 0, "待機", "khh_f_00", "Idle", one(clip="khh_f_00_Idle")),
        _h("HAnime_00_04_00", 4, 1, "弱ループ", "khh_f_00", "WLoop",
           [{"variant": {"parameter": "motion", "value": 0.0}, "height_blend": "wloop1"},
            {"variant": {"parameter": "motion", "value": 1.0}, "clip": "khh_f_00_WLoop2"}]),
        _h("HAnime_00_05_00", 5, 0, "待機", "khh_m_00", "Idle", one(clip="khh_m_00_Idle")),
        _h("HAnime_00_05_00", 5, 1, "弱ループ", "khh_m_00", "WLoop",
           [{"variant": {"parameter": "motion", "value": 0.0}, "clip": "khh_m_00_WLoop1"},
            {"variant": {"parameter": "motion", "value": 1.0}, "clip": "khh_m_00_WLoop2"}]),
        _h("HAnime_00_01_00", 1, 0, "待機", "kha_f_00", "Idle", one(clip="kha_f_00_Idle")),
    ]
    b.positions = [
        {"name": "正常位", "group": "female_insertion",
         "characters": [{"sex": "female", "list": "HAnime_00_04_00"}, {"sex": "male", "list": "HAnime_00_05_00"}],
         "states": [{"state": "Idle", "entries": [6, 8]}, {"state": "WLoop", "entries": [7, 9]}]},
        {"name": None, "group": "caress", "characters": [{"sex": "female", "list": "HAnime_00_01_00"}],
         "states": [{"state": "Idle", "entries": [10]}]},
    ]
    b.skipped = [{"reason": "not_body", "count": 1}, {"reason": "layer", "count": 2}]


GROUP_NAMES = {1: "愛撫", 4: "女性挿入", 5: "男性挿入"}


def _h(list_name, group, row, name, controller, state, plays):
    position = int(list_name.rsplit("_", 1)[1])
    return {"source": "studio_h", "list": list_name, "group": group, "group_name": GROUP_NAMES[group],
            "position": position, "row": row, "name": name, "nsfw": True, "controller": controller,
            "state": state, "plays": plays}


# --- files ---------------------------------------------------------------------------------------

def _shortest(value):
    """A JSON value with every float made the float32 shortest decimal the contract writes."""
    if isinstance(value, float):
        return hashing.shortest32(value)
    if isinstance(value, list):
        return [_shortest(v) for v in value]
    if isinstance(value, dict):
        return {k: _shortest(v) for k, v in value.items()}
    return value


def write_json(root: Path, stem: str, value):
    (root / f"{stem}.json").write_text(json.dumps(_shortest(value), ensure_ascii=False, indent=1) + "\n",
                                       encoding="utf-8", newline="\n")


def read_json(root: Path, stem: str):
    return json.loads((root / f"{stem}.json").read_text(encoding="utf-8"))


def edit_json(root: Path, stem: str, change, *, refresh: bool = True):
    """Changes a data file in place: `change(data)` edits it, and what it returns is ignored. Then brings
    the Manifest's contents up to date, unless `refresh` is False, so a test sees only the problem it made."""
    data = read_json(root, stem)
    change(data)
    write_json(root, stem, data)
    if refresh and stem != "manifest":
        refresh_manifest(root)


def refresh_manifest(root: Path):
    """Recounts the Manifest's contents from the data files and the folder."""
    m = read_json(root, "manifest")
    d = {stem: read_json(root, stem) for stem in ("skeleton", "clips", "blends", "entries", "positions")}
    size = sum(p.stat().st_size for p in root.rglob("*")
               if p.is_file() and p.relative_to(root).parts[0] != "characters" and p != root / "manifest.json")
    m["contents"] = {"bones": len(d["skeleton"]["bones"]), "clips": len(d["clips"]["clips"]),
                     "height_blends": len(d["blends"]["height_blends"]), "entries": len(d["entries"]["entries"]),
                     "positions": len(d["positions"]["positions"]), "bytes": size}
    write_json(root, "manifest", m)
