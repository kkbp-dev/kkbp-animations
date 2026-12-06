"""In Blender, with a throwaway profile where the packaged extension and KKBP are installed: what
tools/product_check.py asks of the extension as a user's Blender has it.

    blender -b --python product_probe.py -- RESULT.json request GAME_FOLDER OUTPUT KIND LANGUAGE...
    ...                                      RESULT.json register LIBRARY KIND
    ...                                      RESULT.json apply BUNDLE_FOLDER POSE_LIBRARY ANIMATION_LIBRARY
    ...                                      RESULT.json kkbp-off

Runs without --factory-startup, so the profile's preferences load with both extensions enabled.
"""

import json
import sys
import traceback
from pathlib import Path
from types import SimpleNamespace

import bpy

MODULE = "bl_ext.user_default.kkbp_animations"
argv = sys.argv[sys.argv.index("--") + 1:]
result_path, command, args = Path(argv[0]), argv[1], argv[2:]


def ext():
    return sys.modules[MODULE]


def request():
    game, output, kind, languages = args[0], args[1], args[2], args[3:]
    from importlib import import_module

    props = import_module(f"{MODULE}.ui.props")
    session = import_module(f"{MODULE}.ui.session")
    prefs = props.preferences()
    prefs.game_folder, prefs.output_folder, prefs.kind, prefs.nsfw = game, output, kind, True
    prefs.languages = set(languages)
    s = session.session()
    s.detect(prefs.game_folder)
    ticking = getattr(import_module(f"{MODULE}.ui.operators"), "ticked_leaves", None)   # zips before the checkboxes
    if ticking is None:
        req = session.request_for(s.install, prefs.output_folder, prefs.kind, prefs.nsfw, prefs.languages)
    else:   # every catalog is ticked by default
        req = session.request_for(s.install, prefs.output_folder, prefs.kind, prefs.nsfw, prefs.languages,
                                  ticking(bpy.context))
    req.keep_bundle, req.parent_pid = True, None   # the Golden Clips' Bundle Folder; the check runs the driver
    path = req.save()
    return {"request": str(path), "python": sys.executable, "kkbp_module": req.kkbp_module,
            "kkbp_version": req.kkbp_version, "site": req.site, "problems": s.problems,
            "kkbp_problem": import_module(f"{MODULE}.kkbp").problem(),
            "unitypy_loaded": any(m.split(".")[0] == "UnityPy" for m in sys.modules),
            "panel": hasattr(bpy.types, "KKBP_ANIMATIONS_PT_main") and hasattr(bpy.types, "KKBP_ANIMATIONS_PT_catalogs"),
            "leaves": getattr(req, "leaves", None),
            "extension": str(Path(ext().__file__).parent)}


def register():
    from importlib import import_module

    library = import_module(f"{MODULE}.ui.library")
    catalogs = import_module(f"{MODULE}.builder.catalogs")
    folder, kind = Path(args[0]), args[1]
    # The legacy library already holds the plain name, to check it is left as it is.
    bpy.context.preferences.filepaths.asset_libraries.new(name=catalogs.ROOTS[kind], directory=str(folder.parent))
    said = library.register_library(catalogs.ROOTS[kind], "KK", folder)
    bpy.ops.wm.save_userpref()   # a throwaway profile
    entries = {lib.name: lib.path for lib in bpy.context.preferences.filepaths.asset_libraries}
    return {"said": said, "entries": entries}


def apply():
    from importlib import import_module

    kkbp = import_module(f"{MODULE}.kkbp").api()
    ui = import_module(f"{MODULE}.ui.apply")
    applying = import_module(f"{MODULE}.apply.blender.apply")
    bundle, libraries = Path(args[0]), [Path(a) for a in args[1:]]
    bpy.ops.wm.read_homefile(use_empty=True)
    imported = kkbp.import_bundle(str(bundle / "characters" / "female"))
    if not imported.ok:
        raise RuntimeError(f"{imported.failed_step}: {imported.error}")
    ch = kkbp.Character(imported.character_key)
    out = {}
    for library in libraries:
        for path in sorted(library.rglob("*.blend")):
            with bpy.data.libraries.load(str(path), assets_only=True) as (src, _):
                names = list(src.actions)
            if not names:
                continue
            asset = SimpleNamespace(local_id=None, full_library_path=str(path), name=names[0])
            before = set(bpy.data.actions)
            with ui.asset_action(asset) as action:
                done = applying.apply(bpy.context.scene, ch, action)
            left = [a.name for a in bpy.data.actions if a not in before]
            out[library.name] = {"asset": names[0], "action": done.action.name, "height": round(done.height, 3),
                                 "active": ch.rig.animation_data.action == done.action,
                                 "left": left, "frames": list(done.action.frame_range)}
            break
    return out


def kkbp_off():
    """Without KKBP the panel says so, and neither Build nor Apply can run (D23)."""
    import addon_utils
    from importlib import import_module

    name = import_module(f"{MODULE}.kkbp").module_name()
    addon_utils.disable(name, default_set=True)
    problem = import_module(f"{MODULE}.kkbp").problem()
    operators = import_module(f"{MODULE}.ui.operators")
    return {"problem": problem, "build_possible": operators.can_build(bpy.context)}


try:
    out = {"request": request, "register": register, "apply": apply, "kkbp-off": kkbp_off}[command]()
    out["ok"] = True
except Exception:
    out = {"ok": False, "error": traceback.format_exc()}
result_path.parent.mkdir(parents=True, exist_ok=True)
result_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False)[:3000])
sys.exit(0 if out["ok"] else 1)
