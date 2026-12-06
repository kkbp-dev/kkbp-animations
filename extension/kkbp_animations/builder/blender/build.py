"""The Build's steps inside Blender (D21): each runs in a Blender process of its own, so a Build's memory
is given back after every step and a cancelled Build loses at most one leaf.

1. `make_stage`: KKBP imports both Reference Characters into an empty file with the thumbnail look,
   saved as the work folder's stage.blend.
2. `make_leaf`: opens the stage, makes every asset of one catalog leaf and writes the leaf's .blend into
   the library; returns what it made. The Build driver makes a leaf in parts instead (`make_part`, at most
   a hundred assets each, so a cancel loses little) and joins them into the leaf's .blend (`join_parts`).
"""

from __future__ import annotations

import json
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


def make_leaf(work, plan_file, leaf: str, library, bundle_folder, *, thumbnails: bool = True) -> dict:
    out = Path(library) / leaf
    return _make(work, plan_file, leaf, None, None, out, bundle_folder, thumbnails)


def make_part(work, plan_file, leaf: str, start: int, stop: int, out, bundle_folder, *,
              thumbnails: bool = True) -> dict:
    """Assets `start` to `stop` (exclusive) of one leaf, written to the part file `out`, with what was made
    beside it (`out` with .json), written last: a part counts as made only once both are there."""
    out = Path(out)
    result = _make(work, plan_file, leaf, start, stop, out, bundle_folder, thumbnails)
    result.update(start=start, stop=stop)
    out.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result


def join_parts(parts, out) -> dict:
    """The part files' actions, assets and Height Blend members alike, written into one leaf .blend: each
    keeps its asset data, thumbnail and custom properties. The leaf is replaced only once it is whole."""
    bpy.ops.wm.read_homefile(use_empty=True)
    for part in parts:
        with bpy.data.libraries.load(str(part), link=False) as (src, dst):
            dst.actions = list(src.actions)
    actions = set(bpy.data.actions)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.stem + ".partial.blend")
    bpy.data.libraries.write(str(tmp), actions, fake_user=True, path_remap="NONE")
    tmp.replace(out)
    return {"leaf": str(out), "actions": len(actions), "assets": sum(a.asset_data is not None for a in actions)}


def _make(work, plan_file, leaf, start, stop, out: Path, bundle_folder, thumbnails) -> dict:
    bpy.ops.wm.open_mainfile(filepath=str(Path(work) / STAGE_FILE))
    st = stage.Stage()
    cb = ClipBundle(bundle_folder, checked=False)   # checked when the plan was made
    plan = Plan.from_json(Path(plan_file).read_text(encoding="utf-8"))
    skeleton = SKELETONS[plan.game]
    made, report = set(), []
    for a in plan.leaves()[leaf][start:stop]:
        started = time.perf_counter()
        actions = assets.make(st, cb, a, plan.kind, skeleton, thumbnail=thumbnails)
        made.update(actions)
        report.append({"name": a.name, "actions": [x.name for x in actions],
                       "seconds": round(time.perf_counter() - started, 2)})
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.data.libraries.write(str(out), made, fake_user=True, path_remap="NONE")
    return {"leaf": leaf, "assets": report, "blender": compat.version_string()}
