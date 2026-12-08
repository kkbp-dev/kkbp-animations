"""bundle/ imports only the standard library and itself, never bpy, and nothing imports by absolute name
into it, so the Extractor, the Builder and the tools can all load it."""

import ast
import sys

from conftest import PACKAGE_PARENT

BUNDLE = PACKAGE_PARENT / "bundle"


def test_bundle_imports_only_the_standard_library():
    _only_the_standard_library(BUNDLE)


def test_jobs_and_deps_import_only_the_standard_library():
    """The Build driver runs on Blender's Python outside Blender, and Blender's process reads deps/ without
    loading a dependency (CLAUDE.md, "Layers"). The workers load the extension inside their functions,
    once their command line has put it on the path; jobs/ itself only from jobs/."""
    for folder in ("jobs", "deps"):
        _only_the_standard_library(PACKAGE_PARENT / folder, own=f"kkbp_animations.{folder}", top_level_only=True)


def _module_level(tree):
    """The module's nodes, without descending into functions."""
    todo = list(tree.body)
    while todo:
        node = todo.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        yield node
        todo.extend(ast.iter_child_nodes(node))


def _only_the_standard_library(folder, own=None, top_level_only=False):
    for path in sorted(folder.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in (_module_level(tree) if top_level_only else ast.walk(tree)):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level == 1:
                    continue  # relative: within the folder
                assert not node.level, f"{path.name} imports from outside {folder.name}/"
                names = [node.module]
            else:
                continue
            for name in names:
                if own and (name == own or name.startswith(own + ".")):
                    continue
                top = name.split(".")[0]
                assert top in sys.stdlib_module_names, f"{path.name} imports {name}"
