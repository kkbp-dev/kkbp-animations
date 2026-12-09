"""In Blender: one step of a Build (builder/blender/build.py), for the developer tools. Enables the copy
of KKBP in the throwaway profile the tool made, sets up its Pillow, and writes the step's report.

    blender --background --factory-startup --python build_step.py -- REPORT.json PILLOW_WHEEL stage BUNDLE WORK
    ...                                                              REPORT.json PILLOW_WHEEL library PLAN LIBRARY
    ...                                                              REPORT.json PILLOW_WHEEL build BUNDLE WORK PLAN FILE LIBRARY KEYS.json [--no-thumbnails] [--sfw-thumbnails]
"""

import importlib
import json
import sys
import traceback
from pathlib import Path

import addon_utils
import bpy

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "extension"))
MODULE = "bl_ext.user_default.kkbp"

argv = sys.argv[sys.argv.index("--") + 1:]
report, wheel, step, args = Path(argv[0]), argv[1], argv[2], argv[3:]
addon_utils.enable(MODULE, default_set=True)
pillow = importlib.import_module(f"{MODULE}.pillow")
if not pillow.available():
    pillow.use_wheel(wheel)
    pillow.install_from_manifest()

from kkbp_animations.builder.blender import build  # noqa: E402

try:
    if step == "stage":
        out = {"stage": str(build.make_stage(Path(args[0]), Path(args[1])))}
    elif step == "library":   # every file as Stand-ins
        out = build.write_library(Path(args[0]), Path(args[1]), {})
    else:
        bundle, work, plan, file, library, keys = args[:6]
        out = build.build_file(Path(work), Path(plan), file, json.loads(Path(keys).read_text(encoding="utf-8")),
                               Path(library), Path(bundle), thumbnails="--no-thumbnails" not in args,
                               thumbnail_outfit=0 if "--sfw-thumbnails" in args else None)
    out["ok"] = True
except Exception:
    out = {"ok": False, "error": traceback.format_exc()}
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False)[:2000])
sys.exit(0 if out["ok"] else 1)
