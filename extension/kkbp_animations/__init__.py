"""kkbp-animations: builds Blender asset libraries of Poses or Animations from a user's own game install.

Importing this package imports nothing but the standard library, so `kkbp_animations.extractor` and
`kkbp_animations.bundle` load on any Python; bpy is imported only by the Builder, Apply and the UI.
"""

NAME = "kkbp-animations"
VERSION = "0.1.0"  # the same as blender_manifest.toml's version (tests/host/test_package.py)


def register():
    """Registers the extension's interface in Blender: Apply's, for now (the N-panel comes in Phase 6)."""
    from . import compat
    from .ui import apply

    compat.require()
    apply.register()


def unregister():
    from .ui import apply
    apply.unregister()
