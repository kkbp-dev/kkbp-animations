"""The Extractor never imports bpy, only unity.py imports UnityPy, and jobs/ uses only the standard
library (CLAUDE.md, "Layers")."""

import ast
import sys

from conftest import PACKAGE_PARENT

EXTRACTOR = PACKAGE_PARENT / "extractor"
ALLOWED = {"numpy", "PIL", "lz4"}   # lz4: UnityPy's own, for the block reader (bundles.py)


def imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and not node.level:
            yield node.module.split(".")[0]


def test_the_extractor_imports_no_bpy_and_unitypy_only_in_unity_py():
    for path in sorted(EXTRACTOR.rglob("*.py")):
        for name in imports(path):
            assert name != "bpy", f"{path.name} imports bpy"
            if name == "UnityPy":
                assert path.name == "unity.py", f"{path.name} imports UnityPy"
            else:
                assert name in sys.stdlib_module_names or name in ALLOWED, f"{path.name} imports {name}"


def test_jobs_import_only_the_standard_library():
    for path in sorted((PACKAGE_PARENT / "jobs").glob("*.py")):
        for name in imports(path):
            assert name in sys.stdlib_module_names, f"{path.name} imports {name}"


def test_only_space_py_converts_axes():
    for path in sorted(EXTRACTOR.rglob("*.py")):
        if path.name != "space.py":
            text = path.read_text(encoding="utf-8")
            assert "diag([-1" not in text.replace(" ", ""), f"{path.name} negates an axis itself"
