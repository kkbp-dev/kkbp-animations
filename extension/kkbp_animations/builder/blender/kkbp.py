"""KKBP's public API, found as its hook interface says (an extension's module name differs between
systems), and the hook interface version the Builder needs: 2.4, which made the retarget public."""

from __future__ import annotations

import sys

import bpy

NEEDS = (2, 4)


class KKBPError(RuntimeError):
    pass


def api():
    for name in bpy.context.preferences.addons.keys():
        if name.rpartition(".")[2] == "kkbp" and name in sys.modules:
            kkbp = sys.modules[name].api
            have = tuple(int(x) for x in kkbp.HOOK_API_VERSION.split("."))
            if have[0] != NEEDS[0] or have < NEEDS:
                raise KKBPError(f"KKBP's hook interface is {kkbp.HOOK_API_VERSION}; kkbp-animations needs "
                                f"{NEEDS[0]}.{NEEDS[1]} or a later {NEEDS[0]}.x. Update KKBP.")
            return kkbp
    raise KKBPError("KKBP isn't enabled: kkbp-animations builds its libraries with KKBP")
