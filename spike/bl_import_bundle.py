"""Spike, in Blender: import a bundle with KKBP and report what each Step and Hook did.

    blender ... --python bl_import_bundle.py -- BUNDLE PILLOW_WHEEL HOOKS(none|builtin|A,B) REPORT.json [SAVE.blend]
"""
import importlib, json, sys, traceback
import addon_utils, bpy

argv = sys.argv[sys.argv.index("--") + 1:]
bundle, wheel, hooks, report = argv[:4]
save = argv[4] if len(argv) > 4 else None
MODULE = "bl_ext.user_default.kkbp"
bpy.ops.wm.read_homefile(use_empty=True)
addon_utils.enable(MODULE, default_set=True)
pillow = importlib.import_module(f"{MODULE}.pillow")
if not pillow.available():
    pillow.use_wheel(wheel)
    pillow.install_from_manifest()
kkbp = importlib.import_module(MODULE)
if hooks == "none":
    names = []
elif hooks == "builtin":
    steps = importlib.import_module(f"{MODULE}.pipeline.steps")
    registry = importlib.import_module(f"{MODULE}.pipeline.hooks")
    names = [h.name for h in registry.builtin_in_order(steps.BUILTIN_HOOKS)]
else:
    names = [h.strip() for h in hooks.split(",")]
logs = []
try:
    result = kkbp.api.import_bundle(bundle, hooks=names)
    out = {"ok": result.ok, "failed_step": result.failed_step, "error": str(result.error) if result.error else None,
           "steps": {s.name: s.status for s in result.steps},
           "hooks": {h.name: (h.status, getattr(h, "reason", None)) for h in result.hooks},
           "warnings": list(result.warnings), "seconds": round(result.seconds, 1), "character": result.character_name}
    try:
        ch = kkbp.api.Character(result.character_key)
        out["rig"] = ch.rig.name if ch.rig else None
        out["rig_bones"] = len(ch.rig.data.bones) if ch.rig else 0
        out["objects"] = sorted(o.name for o in ch.parts())
    except Exception as e:
        out["character_error"] = repr(e)
except Exception:
    out = {"exception": traceback.format_exc()}
json.dump(out, open(report, "w"), indent=1, ensure_ascii=False, default=str)
print(json.dumps(out, indent=1, ensure_ascii=False, default=str)[:4000])
if save:
    bpy.ops.wm.save_as_mainfile(filepath=save)
