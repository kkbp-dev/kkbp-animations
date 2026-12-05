"""The Build's steps inside Blender (D21): each runs in a Blender process of its own, so a Build's memory
is given back after every step and a cancelled Build loses at most one leaf.

1. `make_stage`: KKBP imports both Reference Characters into an empty file with the thumbnail look,
   saved as the work folder's stage.blend.
2. `make_leaf`: opens the stage, makes every asset of one catalog leaf and writes the leaf's .blend into
   the library; returns what it made.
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


def make_leaf(work, plan_file, leaf: str, library, bundle_folder, *, thumbnails: bool = True) -> dict:
    bpy.ops.wm.open_mainfile(filepath=str(Path(work) / STAGE_FILE))
    st = stage.Stage()
    cb = ClipBundle(bundle_folder, checked=False)   # checked when the plan was made
    plan = Plan.from_json(Path(plan_file).read_text(encoding="utf-8"))
    skeleton = SKELETONS[plan.game]
    made, report = set(), []
    for a in plan.leaves()[leaf]:
        started = time.perf_counter()
        actions = assets.make(st, cb, a, plan.kind, skeleton, thumbnail=thumbnails)
        made.update(actions)
        report.append({"name": a.name, "actions": [x.name for x in actions],
                       "seconds": round(time.perf_counter() - started, 2)})
    out = Path(library) / leaf
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.data.libraries.write(str(out), made, fake_user=True, path_remap="NONE")
    return {"leaf": leaf, "assets": report, "blender": compat.version_string()}
