"""The Builder plans without Blender: builder/ never imports bpy or mathutils, except builder/blender/."""

import ast

from conftest import PACKAGE_PARENT

BUILDER = PACKAGE_PARENT / "builder"
BLENDER_ONLY = {"bpy", "mathutils", "bmesh", "addon_utils", "gpu"}


def test_the_builders_plan_imports_nothing_from_blender():
    for path in sorted(BUILDER.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                names = [node.module]
            else:
                continue
            for name in names:
                assert name.split(".")[0] not in BLENDER_ONLY, f"builder/{path.name} imports {name}"
