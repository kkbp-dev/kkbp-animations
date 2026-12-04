"""In Blender: import Reference Characters with KKBP's default import and built-in Hooks, report what
each Step and Hook did, save the scene and render a three-quarter front picture.

    blender --background --factory-startup --python import_reference.py -- REPORT.json PILLOW_WHEEL BUNDLE...
"""

import importlib
import json
import sys
import traceback
from pathlib import Path

import addon_utils
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
report, wheel, bundles = Path(argv[0]), argv[1], argv[2:]
MODULE = "bl_ext.user_default.kkbp"
bpy.ops.wm.read_homefile(use_empty=True)
addon_utils.enable(MODULE, default_set=True)
pillow = importlib.import_module(f"{MODULE}.pillow")
if not pillow.available():
    pillow.use_wheel(wheel)
    pillow.install_from_manifest()
kkbp = importlib.import_module(MODULE)
steps = importlib.import_module(f"{MODULE}.pipeline.steps")
registry = importlib.import_module(f"{MODULE}.pipeline.hooks")
hooks = [h.name for h in registry.builtin_in_order(steps.BUILTIN_HOOKS)]
out = {"blender": bpy.app.version_string, "characters": []}
for n, bundle in enumerate(bundles):
    try:
        r = kkbp.api.import_bundle(bundle, hooks=hooks)
        item = {"bundle": bundle, "ok": r.ok, "failed_step": r.failed_step, "error": str(r.error) if r.error else None,
                "steps": {s.name: s.status for s in r.steps},
                "hooks": {h.name: [h.status, getattr(h, "reason", None)] for h in r.hooks},
                "warnings": list(r.warnings)}
        ch = kkbp.api.Character(r.character_key)
        item["rig_bones"] = len(ch.rig.data.bones) if ch.rig else 0
        for o in ch.parts():
            o.location.x += 1.2 * n
        if ch.rig:
            ch.rig.location.x += 1.2 * n
    except Exception:
        item = {"bundle": bundle, "exception": traceback.format_exc()}
    out["characters"].append(item)
report.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(report.with_suffix(".blend")))

sc = bpy.context.scene
meshes = [o for o in sc.objects if o.type == "MESH" and o.visible_get()]
if meshes:
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    center, size = (lo + hi) / 2, max(hi - lo)
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    sc.collection.objects.link(cam)
    cam.location = center + Vector((size * 0.6, -size * 1.5, size * 0.1))
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    if not any(o.type == "LIGHT" for o in sc.objects):
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        sun.rotation_euler = (0.8, 0.2, 0.6)
        sc.collection.objects.link(sun)
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 768, 512
    sc.render.filepath = str(report.with_suffix(".png"))
    bpy.ops.render.render(write_still=True)
print(json.dumps(out, indent=1, ensure_ascii=False, default=str)[:3000])
