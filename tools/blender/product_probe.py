"""In Blender, with a throwaway profile where the packaged extension and KKBP are installed: what
tools/product_check.py asks of the extension as a user's Blender has it.

    blender -b --python product_probe.py -- RESULT.json setup GAME_FOLDER OUTPUT NSFW KEEP_BUNDLE LANGUAGE...
    ...                                      RESULT.json register LIBRARY KIND
    ...                                      RESULT.json apply-stand-in BUNDLE_FOLDER OUTPUT
    ...                                      RESULT.json apply BUNDLE_FOLDER POSE_LIBRARY ANIMATION_LIBRARY
    ...                                      RESULT.json kkbp-off

`setup` queues a Set Up with the settings the panel's own code makes, and leaves the driver to the check;
`apply-stand-in` applies a Stand-in as Apply does: a Build queued first, a driver started by this Blender,
then the asset applied once it is built.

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


def setup():
    game, output, nsfw, keep, languages = args[0], args[1], args[2] == "1", args[3] == "1", args[4:]
    from importlib import import_module

    props = import_module(f"{MODULE}.ui.props")
    session = import_module(f"{MODULE}.ui.session")
    driver = import_module(f"{MODULE}.jobs.driver")
    prefs = props.preferences()
    leaves_by_default = sorted(prefs.leaves)
    prefs.game_folder, prefs.output_folder, prefs.nsfw = game, output, nsfw
    prefs.languages = set(languages)
    s = session.session()
    s.detect(prefs.game_folder)
    settings = session.settings_for(s.install, prefs.output_folder, prefs.nsfw, prefs.languages)
    settings.keep_bundle, settings.parent_pid = keep, None   # the check runs the driver
    item = driver.enqueue(settings, driver.Item("setup", replace_old=True))
    return {"builds": str(settings.folder), "item": item.id, "python": sys.executable,
            "kkbp_module": settings.kkbp_module, "kkbp_version": settings.kkbp_version, "problems": s.problems,
            "kkbp_problem": import_module(f"{MODULE}.kkbp").problem(),
            "unitypy_loaded": any(m.split(".")[0] == "UnityPy" for m in sys.modules),
            "panel": all(hasattr(bpy.types, c) for c in ("KKBP_ANIMATIONS_PT_main", "KKBP_ANIMATIONS_PT_queue",
                                                          "KKBP_ANIMATIONS_PT_catalogs", "KKBP_ANIMATIONS_PT_libraries",
                                                          "KKBP_ANIMATIONS_OT_build_selected")),
            "leaves_by_default": leaves_by_default,
            "extension": str(Path(ext().__file__).parent)}


def apply_stand_in():
    """The first Stand-in of the Pose Library, applied as Apply does it: queued, built, then applied."""
    import time
    from importlib import import_module

    bundle, output = Path(args[0]), args[1]
    kkbp = import_module(f"{MODULE}.kkbp").api()
    props = import_module(f"{MODULE}.ui.props")
    operators = import_module(f"{MODULE}.ui.operators")
    session = import_module(f"{MODULE}.ui.session")
    driver = import_module(f"{MODULE}.jobs.driver")
    ui = import_module(f"{MODULE}.ui.apply")
    applying = import_module(f"{MODULE}.apply.blender.apply")
    bpy.ops.wm.read_homefile(use_empty=True)
    prefs = props.preferences()
    prefs.game_folder, prefs.output_folder = str(game_of(output)), output
    s = session.session()
    s.detect(prefs.game_folder)
    imported = kkbp.import_bundle(str(bundle / "characters" / "female"))
    if not imported.ok:
        raise RuntimeError(f"{imported.failed_step}: {imported.error}")
    ch = kkbp.Character(imported.character_key)
    library = operators.library_folder(bpy.context, "pose")
    s.watch(operators.builds_folder(bpy.context))
    plan = s.plan("pose")
    a = plan["assets"][0]
    asset = SimpleNamespace(local_id=None, full_library_path=str(library / a["file"]), name=a["name"])
    with ui.asset_action(asset) as action:   # Apply refuses the Stand-in itself
        try:
            applying.meta(action)
            refused = False
        except applying.StandIn:
            refused = True
    started = time.time()
    item = operators.queue_build(bpy.context, "pose", keys=[a["key"]], apply=True)
    while driver.result(s.folder, item.id) is None:
        if time.time() - started > 600:
            raise RuntimeError("the Build of one Stand-in took over 10 minutes")
        time.sleep(0.25)
    seconds = time.time() - started
    outcome = driver.result(s.folder, item.id)
    if outcome["status"] != "done":
        raise RuntimeError(f"the Build {outcome['status']}: {outcome.get('message')}")
    before = set(bpy.data.actions)
    with ui.asset_action(asset) as action:
        done = applying.apply(bpy.context.scene, ch, action)
    return {"asset": a["name"], "refused_as_stand_in": refused, "seconds": round(seconds, 1),
            "built": outcome.get("built"), "action": done.action.name,
            "active": ch.rig.animation_data.action == done.action,
            "left": [x.name for x in bpy.data.actions if x not in before]}


def game_of(output):
    """The game folder the check's Set Up recorded in the builds folder's settings."""
    for settings in Path(output, "Clip Bundles", "builds").glob("*/settings.json"):
        return json.loads(settings.read_text(encoding="utf-8"))["game_folder"]
    raise RuntimeError(f"no Set Up in {output}")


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
    return {"problem": problem, "build_possible": operators.ready(bpy.context)}


try:
    out = {"setup": setup, "register": register, "apply-stand-in": apply_stand_in, "apply": apply,
           "kkbp-off": kkbp_off}[command]()
    out["ok"] = True
except Exception:
    out = {"ok": False, "error": traceback.format_exc()}
result_path.parent.mkdir(parents=True, exist_ok=True)
result_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False)[:3000])
sys.exit(0 if out["ok"] else 1)
