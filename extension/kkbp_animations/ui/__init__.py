"""The extension's interface in Blender: Apply's (D15) and the N-panel that builds a library (D21), with
its operators and the extension's preferences. Imports bpy."""

from __future__ import annotations

from . import apply, operators, panel, props, session

MODULES = (props, operators, panel, apply)


def register():
    for m in MODULES:
        m.register()


def unregister():
    session.unregister()
    for m in reversed(MODULES):
        m.unregister()
