"""In Blender: summarize a built library for the Golden snapshot, and dump its keyed values.

    blender --background --factory-startup --python summarize_library.py -- LIBRARY SUMMARY.json VALUES.json

The summary holds names, catalogs, tags, descriptions' hashes, frame ranges, keyed controls and the
preview's size and coverage: no game content (ADR 0005). VALUES.json holds every asset's keyed values,
for the local comparison between Blender builds; it stays under golden/, which git ignores.
"""

import hashlib
import json
import sys
from pathlib import Path

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
library, summary_path, values_path = Path(argv[0]), Path(argv[1]), Path(argv[2])
# A library of its own (tools/build_library.py) has its catalog file; one in the libraries' folder
# (ADR 0026) has its catalogs, under its own name, in the shared file one up.
CATS = library / "blender_assets.cats.txt"
shared = not CATS.is_file()
if shared:
    CATS = library.parent / "blender_assets.cats.txt"
catalogs = {}
for line in CATS.read_text(encoding="utf-8").splitlines():
    if line and not line.startswith(("#", "VERSION")):
        uuid, path, _ = line.split(":", 2)
        top, _, path = path.partition("/")   # the root catalog, "KKBP Animations" (builder/catalogs.py)
        if path and (not shared or path.split("/")[0] == library.name):
            catalogs[uuid] = path


def fcurves(action):
    out = []
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                out += list(bag.fcurves)
    return out


summary, values = {"catalogs": sorted(catalogs.values()), "files": {}}, {}
for path in sorted(library.rglob("*.blend")):
    rel = path.relative_to(library).as_posix()
    with bpy.data.libraries.load(str(path)) as (src, dst):
        dst.actions = list(src.actions)
    assets, others = {}, []
    for action in dst.actions:
        curves = fcurves(action)
        controls = sorted({fc.data_path.split('"')[1] for fc in curves if '"' in fc.data_path})
        keyed = {f"{fc.data_path}[{fc.array_index}]": [round(k.co.y, 6) for k in fc.keyframe_points] for fc in curves}
        values[f"{rel}/{action.name}"] = keyed
        if action.asset_data is None:
            others.append({"name": action.name, "frames": list(action.frame_range), "controls": len(controls)})
            continue
        data = action.asset_data
        preview = action.preview
        size, covered = (0, 0), 0.0
        if preview is not None and preview.image_size[0]:
            size = tuple(preview.image_size)
            px = preview.image_pixels_float[:]
            first = px[:4]   # a corner: the background, transparent since ADR 0022
            covered = sum(1 for i in range(0, len(px), 4)
                          if abs(px[i] - first[0]) > 0.02 or abs(px[i + 3] - first[3]) > 0.02) / (len(px) // 4)
        meta = action["kkbp_animations"].to_dict() if "kkbp_animations" in action else {}
        members = sorted(action["kkbp_animations_members"].keys()) if "kkbp_animations_members" in action else []
        assets[action.name] = {
            "catalog": catalogs.get(data.catalog_id, data.catalog_id), "tags": sorted(t.name for t in data.tags),
            "description_sha": hashlib.sha256(data.description.encode()).hexdigest()[:16],
            "frames": list(action.frame_range), "controls": len(controls), "slots": [s.name_display for s in action.slots],
            "preview": list(size), "preview_drawn": covered > 0.05,
            "meta": {k: meta[k] for k in sorted(meta) if k in ("kind", "sex", "frames", "fps", "loop", "motion", "thresholds", "stand_in")},
            "height_blend_members": members}
    summary["files"][rel] = {"assets": assets, "others": sorted(others, key=lambda o: o["name"])}
    for a in list(dst.actions):
        bpy.data.actions.remove(a)
summary_path.parent.mkdir(parents=True, exist_ok=True)
summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
values_path.parent.mkdir(parents=True, exist_ok=True)
values_path.write_text(json.dumps(values), encoding="utf-8")
print(f"summarized {len(summary['files'])} files")
