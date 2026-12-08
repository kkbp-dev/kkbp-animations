"""KKBP's public API, found as its hook interface says (an extension's module name differs between
systems), and the hook interface version kkbp-animations needs: 2.5. 2.4 made the retarget public, which
the Builder uses; 2.5 the hips joint it moves the torso about, which the Builder records on each asset
and Apply fits to the character."""

from __future__ import annotations

import sys

import bpy

NEEDS = (2, 5)


class KKBPError(RuntimeError):
    pass


def module_name() -> str | None:
    """The name KKBP's module has in this Blender (such as bl_ext.user_default.kkbp), or None."""
    for name in bpy.context.preferences.addons.keys():
        if name.rpartition(".")[2] == "kkbp" and name in sys.modules:
            return name
    return None


def api():
    name = module_name()
    if name is None:
        raise KKBPError("KKBP isn't enabled: kkbp-animations builds and applies its libraries with KKBP. "
                        "Install and enable KKBP")
    kkbp = sys.modules[name].api
    have = tuple(int(x) for x in kkbp.HOOK_API_VERSION.split("."))
    if have[0] != NEEDS[0] or have < NEEDS:
        raise KKBPError(f"This KKBP is too old: its hook interface is {kkbp.HOOK_API_VERSION}, and kkbp-animations "
                        f"needs {NEEDS[0]}.{NEEDS[1]} or a later {NEEDS[0]}.x. Update KKBP")
    return kkbp


def problem() -> str | None:
    """Why KKBP can't be used (D23), in words for the user, or None."""
    try:
        api()
    except KKBPError as e:
        return str(e)
    return None


def version() -> str:
    """KKBP's version, as its manifest gives it, or "" if it isn't enabled."""
    import addon_utils

    name = module_name()
    if name is None:
        return ""
    found = addon_utils.module_bl_info(sys.modules[name]).get("version", ())
    return ".".join(str(x) for x in found) if isinstance(found, tuple) else str(found)
