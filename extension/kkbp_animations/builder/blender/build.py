"""The Builder's steps inside Blender (D21, ADR 0016): each runs in a Blender process of its own, so its
memory is given back afterwards.

1. `make_stage`: KKBP imports both Reference Characters into an empty file with the thumbnail look, saved
   as the builds folder's stage.blend; both kinds of library share it.
2. `write_library`: Set Up's last step. Every file of one library, as the plan splits it: a Stand-in for
   each asset, or the asset itself carried over from the library's last files where it was built and its
   motion is unchanged (`carry`), relabelled from the plan. Files the plan no longer has are deleted.
3. `build_file`: opens the stage, makes some assets of one library file and writes the file again with
   them in their Stand-ins' place.

Library files are written compressed, through a temporary file, so a stopped step leaves the last one.
"""

from __future__ import annotations

import time
from pathlib import Path

import bpy

from ... import compat
from ...bundle.reader import ClipBundle
from ..games import SKELETONS
from ..plan import Plan
from . import assets, stage

STAGE_FILE = "stage.blend"


def make_stage(bundle_folder, work) -> Path:
    bpy.ops.wm.read_homefile(use_empty=True)
    stage.build(Path(bundle_folder))
    path = Path(work) / STAGE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    return path


def write_library(plan_file, library, carry: dict[str, dict], *, thumbnails_folder=None) -> dict:
    """`carry`: asset key -> {"file": the library file (library-relative) holding it built, "name": its
    name there}, for the built assets to keep. Returns, for each file, how many Stand-ins it got and the
    keys of the built assets it kept."""
    from . import standins

    plan = Plan.from_json(Path(plan_file).read_text(encoding="utf-8"))
    library = Path(library)
    thumbs = standins.Thumbnails(plan.game, **({"folder": thumbnails_folder} if thumbnails_folder else {}))
    old_files = {p.relative_to(library).as_posix() for p in library.rglob("*.blend")} if library.is_dir() else set()
    written, files = [], {}
    try:
        for file, members in plan.files().items():
            bpy.ops.wm.read_homefile(use_empty=True)
            made, built = set(), []
            by_source: dict[str, list[str]] = {}
            for a in members:
                if a.key in carry:
                    by_source.setdefault(carry[a.key]["file"], []).append(carry[a.key]["name"])
            loaded = {}
            for source, names in by_source.items():
                if (library / source).is_file():
                    for action in _load(library / source, names):
                        loaded[action.name] = action
            for a in members:
                action = loaded.get(carry[a.key]["name"]) if a.key in carry else None
                if action is None:
                    made.add(standins.make(a, plan.kind, plan.game, thumbs))
                    continue
                _rename(action, a.name)
                standins.label(action, a, plan.kind, stand_in=False)
                made.add(action)
                built.append(a.key)
            tmp = library / (file.removesuffix(".blend") + ".new.blend")
            _write(tmp, made | {m for a in made for m in (a.get(assets.MEMBERS) or {}).values()})
            written.append((tmp, library / file))
            files[file] = {"stand_ins": len(members) - len(built), "built": built}
    finally:
        thumbs.close()
    for tmp, target in written:
        tmp.replace(target)
    for old in old_files - set(files):
        (library / old).unlink(missing_ok=True)
    _remove_empty_folders(library)
    return {"files": files}


def build_file(work, plan_file, file: str, keys: list[str], library, bundle_folder, *, thumbnails: bool = True,
               thumbnail_outfit: int | None = None) -> dict:
    """Makes the assets `keys` of the library file `file` and writes the file again, each in its Stand-in's
    place; returns what was made."""
    bpy.ops.wm.open_mainfile(filepath=str(Path(work) / STAGE_FILE))
    st = stage.Stage()
    cb = ClipBundle(bundle_folder, checked=False)   # checked when the plan was made
    plan = Plan.from_json(Path(plan_file).read_text(encoding="utf-8"))
    skeleton = SKELETONS[plan.game]
    wanted = set(keys)
    members = plan.files()[file]
    made, report = set(), []
    for a in members:
        if a.key not in wanted:
            continue
        started = time.perf_counter()
        actions = assets.make(st, cb, a, plan.kind, skeleton, thumbnail=thumbnails, thumbnail_outfit=thumbnail_outfit)
        made.update(actions)
        report.append({"key": a.key, "name": a.name, "actions": [x.name for x in actions],
                       "seconds": round(time.perf_counter() - started, 2)})
    target = Path(library) / file
    if target.is_file():
        made.update(_load(target, [a.name for a in members if a.key not in wanted]))
    _write(target.with_name(target.stem + ".new.blend"), made)
    target.with_name(target.stem + ".new.blend").replace(target)
    return {"file": file, "assets": report, "blender": compat.version_string()}


def _load(path: Path, names) -> list:
    """The actions of these assets in a library file, by name: each asset with its Height Blend members."""
    names = set(names)
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        dst.actions = [n for n in src.actions if n in names or n.split(" [height ")[0] in names]
    return [a for a in dst.actions if a is not None]


def _rename(action, name: str):
    """A built asset named anew, its Height Blend members after it (assets.make names them)."""
    if action.name == name:
        return
    for threshold, member in (action.get(assets.MEMBERS) or {}).items():
        if member is not None and member is not action:
            member.name = f"{name} [height {threshold}]"
    action.name = name


def _write(path: Path, actions):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.data.libraries.write(str(path), set(actions), fake_user=True, path_remap="NONE", compress=True)


def _remove_empty_folders(library: Path):
    for folder in sorted((p for p in library.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)):
        if not any(folder.iterdir()):
            folder.rmdir()
