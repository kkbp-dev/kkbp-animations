"""The contract rules the schemas can't express (README, "Rules the schemas can't express").

Runs on files that already passed their schemas, so every field has its type.
"""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path

from . import clipfile, hashing

DATA_FILES = ("manifest", "skeleton", "clips", "blends", "entries", "positions")
SEXES = ("female", "male")
KKBP_MAJOR = 1  # the Export Bundle major the Reference Characters are written for
CHARACTERS = "characters"
ENTRY_KEYS = {
    "studio": ("group", "category", "no"),
    "studio_h": ("list", "row"),
    "studio_hand": ("hand", "no"),
    "maker": ("no",),
    "story": ("controller", "state"),
}


def check(root: Path, d: dict, sets: dict, deep: bool) -> list[str]:
    """Every rule problem in a bundle. `d` maps each data file's stem to its parsed JSON; `sets` maps a
    closed set's name to its values in order."""
    c = _Context(root, d, sets)
    c.skeleton()
    c.clips()
    c.blends()
    c.entries()
    c.positions()
    c.use()
    c.characters()
    c.manifest()
    c.files()
    if deep:
        c.deep_clips()
    return c.problems


def _sorted_strictly(values) -> bool:
    return all(a < b for a, b in zip(values, values[1:]))


class _Context:
    def __init__(self, root, d, sets):
        self.root = root
        self.d = d
        self.sets = sets
        self.problems: list[str] = []
        self.bones = d["skeleton"]["bones"]
        self.clip = {c["id"]: c for c in d["clips"]["clips"]}
        self.blend = {b["id"]: b for b in d["blends"]["height_blends"]}
        self.entries_ = d["entries"]["entries"]
        self.used_clips: set[str] = set()
        self.used_blends: set[str] = set()

    def add(self, file: str, message: str):
        self.problems.append(f"{file}.json: {message}")

    def unique(self, file: str, what: str, values):
        for value, n in Counter(values).items():
            if n > 1:
                self.add(file, f"{what} {value} appears {n} times")

    # --- skeleton --------------------------------------------------------------------------

    def skeleton(self):
        for i, b in enumerate(self.bones):
            where = f"bone {i} ({b['name']})"
            parent = b["parent"]
            if parent is not None and parent >= i:
                self.add("skeleton", f"{where}: its parent {parent} should come before it")
                continue
            expected = b["name"] if parent is None else f"{self.bones[parent]['path']}/{b['name']}"
            if b["path"] != expected:
                self.add("skeleton", f"{where}: its path is {b['path']}; its parents make it {expected}")
            if b["crc32"] != hashing.path_hash(b["path"]):
                self.add("skeleton", f"{where}: crc32 {b['crc32']} isn't the CRC-32 of its path, "
                                     f"{hashing.path_hash(b['path'])}")
            if not clipfile.is_unit(b["rotation"]):
                self.add("skeleton", f"{where}: its rotation isn't a unit quaternion")
        self.unique("skeleton", "bone name", (b["name"] for b in self.bones))
        self.unique("skeleton", "crc32", (b["crc32"] for b in self.bones))

    # --- clips -----------------------------------------------------------------------------

    def clips(self):
        clips = self.d["clips"]["clips"]
        self.unique("clips", "clip", (c["id"] for c in clips))
        self.unique("clips", "origin", (f"{o['bundle']}#{o['path_id']}" for c in clips for o in c["origins"]))
        sources = {s["path"] for s in self.d["manifest"]["sources"]}
        for c in self.clip.values():
            where = f"clip {c['id']}"
            if c["name"] != c["origins"][0]["name"]:
                self.add("clips", f"{where}: its name {c['name']} should be its first origin's, {c['origins'][0]['name']}")
            for o in c["origins"]:
                if o["bundle"] not in sources:
                    self.add("clips", f"{where}: origin {o['bundle']} isn't one of the Manifest's sources")
            self.unique("clips", f"{where}: dropped reason", (r["reason"] for r in c["dropped"]))
            path = self.root / "clips" / f"{c['id']}.bin"
            if not path.is_file():
                self.add("clips", f"{where}: clips/{c['id']}.bin is missing")
                continue
            expected = clipfile.file_size(c["tracks"], c["floats"])
            if path.stat().st_size != expected:
                self.add("clips", f"{where}: clips/{c['id']}.bin is {path.stat().st_size} bytes; its record says {expected}")

    def deep_clips(self):
        for c in self.clip.values():
            where = f"clip {c['id']}"
            path = self.root / "clips" / f"{c['id']}.bin"
            if not path.is_file():
                continue
            data = path.read_bytes()
            if hashing.clip_hash(data) != c["id"]:
                self.add("clips", f"{where}: clips/{c['id']}.bin hashes to {hashing.clip_hash(data)}, not its id")
            try:
                tracks = clipfile.decode(data, c["frames"])
            except clipfile.ClipFileError as ex:
                self.add("clips", f"{where}: clips/{c['id']}.bin: {ex}")
                continue
            if len(tracks) != c["tracks"] or clipfile.float_count(tracks) != c["floats"]:
                self.add("clips", f"{where}: clips/{c['id']}.bin holds {len(tracks)} tracks and "
                                  f"{clipfile.float_count(tracks)} floats; its record says {c['tracks']} and {c['floats']}")
            keys = [(t.bone, clipfile.ATTRIBUTES.index(t.attribute)) for t in tracks]
            if not _sorted_strictly(keys):
                self.add("clips", f"{where}: its tracks should be in order of bone, then attribute, each once")
            for t in tracks:
                track = f"{where}: track {t.attribute} of bone {t.bone}"
                if t.bone >= len(self.bones):
                    self.add("clips", f"{track}: the skeleton has no bone {t.bone}")
                if not all(math.isfinite(v) for frame in t.values for v in frame):
                    self.add("clips", f"{track}: holds a value that isn't finite")
                    continue
                if t.attribute == "rotation" and not all(clipfile.is_unit(q) for q in t.values):
                    self.add("clips", f"{track}: holds a rotation that isn't a unit quaternion")
                if t.animated and len(set(t.values)) == 1:
                    self.add("clips", f"{track}: is the same on every frame, so it should be stored once")

    # --- Height Blends ---------------------------------------------------------------------

    def blends(self):
        blends = self.d["blends"]["height_blends"]
        self.unique("blends", "Height Blend", (b["id"] for b in blends))
        for b in self.blend.values():
            where = f"Height Blend {b['id']}"
            if hashing.height_blend_hash(b) != b["id"]:
                self.add("blends", f"{where}: its id should be its Content Hash, {hashing.height_blend_hash(b)}")
            if not _sorted_strictly([m["threshold"] for m in b["members"]]):
                self.add("blends", f"{where}: its thresholds should rise from member to member")
            sexes = set()
            for m in b["members"]:
                self.used_clips.add(m["clip"])
                if m["clip"] not in self.clip:
                    self.add("blends", f"{where}: names clip {m['clip']}, which doesn't exist")
                else:
                    sexes.add(self.clip[m["clip"]]["sex"])
            if len(sexes) > 1:
                self.add("blends", f"{where}: its members are of both sexes")

    # --- entries ---------------------------------------------------------------------------

    def sexes_of(self, entry) -> set[str]:
        out = set()
        for p in entry["plays"]:
            if "clip" in p:
                if p["clip"] in self.clip:
                    out.add(self.clip[p["clip"]]["sex"])
            elif p["height_blend"] in self.blend:
                out |= {self.clip[m["clip"]]["sex"] for m in self.blend[p["height_blend"]]["members"]
                        if m["clip"] in self.clip}
        return out

    def entries(self):
        for source, fields in ENTRY_KEYS.items():
            self.unique("entries", f"{source} entry", (" ".join(str(e[f]) for f in fields)
                                                       for e in self.entries_ if e["source"] == source))
        for i, e in enumerate(self.entries_):
            where = f"entry {i} ({e['source']} {e['state']})"
            for p in e["plays"]:
                if "clip" in p:
                    self.used_clips.add(p["clip"])
                    if p["clip"] not in self.clip:
                        self.add("entries", f"{where}: plays clip {p['clip']}, which doesn't exist")
                else:
                    self.used_blends.add(p["height_blend"])
                    if p["height_blend"] not in self.blend:
                        self.add("entries", f"{where}: plays Height Blend {p['height_blend']}, which doesn't exist")
            variants = [p["variant"] for p in e["plays"]]
            if len(variants) == 1:
                if variants[0] is not None:
                    self.add("entries", f"{where}: plays one item, so it has no variant")
            elif any(v is None for v in variants):
                self.add("entries", f"{where}: plays several items, so each needs a variant")
            else:
                if len({v["parameter"] for v in variants}) > 1:
                    self.add("entries", f"{where}: its variants should all be of one parameter")
                if not _sorted_strictly([v["value"] for v in variants]):
                    self.add("entries", f"{where}: its variants' values should rise from item to item")
            if len(self.sexes_of(e)) > 1:
                self.add("entries", f"{where}: plays Clips of both sexes")
            if e["source"] == "story":
                ids = [a["id"] for a in e["actions"]]
                if not _sorted_strictly(ids):
                    self.add("entries", f"{where}: its actions should be in order of id, each once")
            if e["nsfw"] and not self.d["manifest"]["options"]["nsfw"]:
                self.add("entries", f"{where}: is NSFW, and the Manifest's nsfw option is off")

    # --- H Positions -----------------------------------------------------------------------

    def positions(self):
        positions = self.d["positions"]["positions"]
        if positions and not self.d["manifest"]["options"]["nsfw"]:
            self.add("positions", "holds H Positions, and the Manifest's nsfw option is off")
        self.unique("positions", "HAnime list", (c["list"] for p in positions for c in p["characters"]))
        placed = Counter()
        for n, pos in enumerate(positions):
            chars = pos["characters"]
            self.unique("positions", f"position {n}: state", (s["state"] for s in pos["states"]))
            for s in pos["states"]:
                where = f"position {n}, state {s['state']}"
                if len(s["entries"]) != len(chars):
                    self.add("positions", f"{where}: lists {len(s['entries'])} entries for {len(chars)} characters")
                for i, character in zip(s["entries"], chars):
                    placed[i] += 1
                    if i >= len(self.entries_):
                        self.add("positions", f"{where}: names entry {i}, which doesn't exist")
                        continue
                    e = self.entries_[i]
                    if e["source"] != "studio_h":
                        self.add("positions", f"{where}: names entry {i}, a {e['source']} entry; it should be studio_h")
                        continue
                    if e["list"] != character["list"] or e["state"] != s["state"]:
                        self.add("positions", f"{where}: names entry {i}, which is {e['list']}'s {e['state']}; "
                                              f"it should be {character['list']}'s {s['state']}")
                    if self.sexes_of(e) - {character["sex"]}:
                        self.add("positions", f"{where}: names entry {i}, whose Clips aren't {character['sex']}")
        for i, e in enumerate(self.entries_):
            if e["source"] == "studio_h" and placed[i] != 1:
                self.add("positions", f"entry {i} ({e['list']} {e['state']}) is in {placed[i]} H Position states; "
                                      "it should be in one")

    # --- use -------------------------------------------------------------------------------

    def use(self):
        for cid in self.clip:
            if cid not in self.used_clips:
                self.add("clips", f"clip {cid} is played by no entry or Height Blend")
        for bid in self.blend:
            if bid not in self.used_blends:
                self.add("blends", f"Height Blend {bid} is played by no entry")

    # --- Reference Characters, Manifest and files ------------------------------------------

    def characters(self):
        from .check import load  # check imports this module

        m = self.d["manifest"]
        sexes = [c["sex"] for c in m["characters"]]
        if sexes != list(SEXES):
            self.add("manifest", f"characters are {sexes}; they should be {list(SEXES)}, in that order")
            return
        for c in m["characters"]:
            folder = self.root / CHARACTERS / c["sex"]
            where = f"the {c['sex']} Reference Character"
            if not (folder / "manifest.json").is_file():
                self.add("manifest", f"{where}: {CHARACTERS}/{c['sex']}/manifest.json is missing, so its Export "
                                     "Bundle is unfinished or not there")
                continue
            found: list[str] = []
            theirs = load(folder / "manifest.json", found, numbers=False)
            if theirs is None or not isinstance(theirs, dict):
                self.problems.extend(found or [f"{CHARACTERS}/{c['sex']}/manifest.json isn't an object"])
                continue
            if theirs.get("game") != m["game"]:
                self.add("manifest", f"{where}: its Export Bundle is for {theirs.get('game')}, not {m['game']}")
            version = theirs.get("schema_version")
            if version != c["schema_version"]:
                self.add("manifest", f"{where}: its Export Bundle is Schema Version {version}; the Manifest says "
                                     f"{c['schema_version']}")
            if c["schema_version"].split(".")[0] != str(KKBP_MAJOR):
                self.add("manifest", f"{where}: Export Bundle Schema Version {c['schema_version']} isn't "
                                     f"{KKBP_MAJOR}.x, the one this contract is written for")

    def manifest(self):
        m = self.d["manifest"]
        self.unique("manifest", "source", (s["path"] for s in m["sources"]))
        self.unique("manifest", "skip reason", (s["reason"] for s in m["skipped"]))
        size = sum(p.stat().st_size for p in self._own_files() if p.name != "manifest.json" or p.parent != self.root)
        counted = {
            "bones": len(self.bones), "clips": len(self.d["clips"]["clips"]),
            "height_blends": len(self.d["blends"]["height_blends"]), "entries": len(self.entries_),
            "positions": len(self.d["positions"]["positions"]), "bytes": size,
        }
        for key, value in counted.items():
            if m["contents"][key] != value:
                self.add("manifest", f"contents.{key} is {m['contents'][key]}; the bundle holds {value}")

    def _own_files(self):
        """Every file of the folder outside characters/."""
        return [p for p in self.root.rglob("*")
                if p.is_file() and p.relative_to(self.root).parts[0] != CHARACTERS]

    def files(self):
        allowed = {f"{name}.json" for name in DATA_FILES} | {f"clips/{cid}.bin" for cid in self.clip}
        for p in sorted(self.root.iterdir()):
            if p.name == CHARACTERS and p.is_dir():
                for q in sorted(p.iterdir()):
                    if q.name not in SEXES or not q.is_dir():
                        self.add("manifest", f"{CHARACTERS}/{q.name} isn't a Reference Character's folder")
            elif p.name == "clips" and p.is_dir():
                for q in sorted(p.iterdir()):
                    name = q.relative_to(self.root).as_posix()
                    if q.is_dir() or name not in allowed:
                        self.add("manifest", f"{name} isn't a listed Clip's file")
            elif p.name not in allowed or not p.is_file():
                self.add("manifest", f"{p.name} isn't part of a Bundle Folder")
