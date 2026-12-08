"""The only place that checks Blender's version (CLAUDE.md, "Layers"). What differs between the Blender
builds the extension supports is named here by what it does, not by a version."""

from __future__ import annotations

import bpy

MINIMUM = (5, 2, 0)  # D23: Blender 5.2 LTS


class UnsupportedBlender(RuntimeError):
    pass


def version_string() -> str:
    return bpy.app.version_string


def require():
    if tuple(bpy.app.version) < MINIMUM:
        raise UnsupportedBlender(f"kkbp-animations needs Blender {'.'.join(map(str, MINIMUM))} or later; this is "
                                 f"{bpy.app.version_string}")
