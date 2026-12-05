"""In Blender, at startup, for tools/try_apply.py: enables the profile's copy of KKBP, registers
kkbp-animations from this repository and adds the libraries to the throwaway profile's asset libraries."""

import importlib
import sys
from pathlib import Path

import addon_utils
import bpy

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "extension"))
MODULE = "bl_ext.user_default.kkbp"

argv = sys.argv[sys.argv.index("--") + 1:]
wheel, libraries = argv[0], argv[1:]
addon_utils.enable(MODULE, default_set=True)
pillow = importlib.import_module(f"{MODULE}.pillow")
if not pillow.available():
    pillow.use_wheel(wheel)
    pillow.install_from_manifest()

import kkbp_animations  # noqa: E402

kkbp_animations.register()
paths = bpy.context.preferences.filepaths
for folder in libraries:
    name = f"KKBP {Path(folder).name.title()}s"
    if Path(folder).is_dir() and name not in paths.asset_libraries:
        lib = paths.asset_libraries.new(name=name, directory=folder)
        lib.import_method = "APPEND"
print(f"kkbp-animations registered from {REPO}; asset libraries: {[l.name for l in paths.asset_libraries]}")
