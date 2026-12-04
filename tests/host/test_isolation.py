"""bundle/ imports only the standard library and itself, never bpy, and nothing imports by absolute name
into it, so the Extractor, the Builder and the tools can all load it."""

import ast
import sys

from conftest import PACKAGE_PARENT

BUNDLE = PACKAGE_PARENT / "bundle"


def test_bundle_imports_only_the_standard_library():
    for path in sorted(BUNDLE.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    continue  # relative: within bundle/
                names = [node.module]
            else:
                continue
            for name in names:
                top = name.split(".")[0]
                assert top in sys.stdlib_module_names, f"{path.name} imports {name}"
