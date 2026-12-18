"""The Builder plans and Apply works out its fit without Blender: builder/ and apply/ never import bpy or
mathutils, except in their blender/ folders."""

import ast

from conftest import PACKAGE_PARENT

BUILDER = PACKAGE_PARENT / "builder"
APPLY = PACKAGE_PARENT / "apply"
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


def test_applys_fit_imports_nothing_from_blender():
    for path in sorted(APPLY.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                names = [node.module]
            else:
                continue
            for name in names:
                assert name.split(".")[0] not in BLENDER_ONLY, f"apply/{path.name} imports {name}"


def test_the_plan_imports_without_numpy():
    """tools/build_library.py and build_golden.py import the plan on a plain Python, without numpy."""
    import subprocess
    import sys

    code = ("import sys; sys.modules['numpy'] = None; sys.path.insert(0, sys.argv[1]); "
            "import kkbp_animations.builder.plan, kkbp_animations.builder.overlap")
    result = subprocess.run([sys.executable, "-I", "-c", code, str(PACKAGE_PARENT.parent)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
