"""Adding the libraries' folder to Blender's asset libraries as "KKBP Animations" (D21, ADR 0026): one
library holding every Game's Poses and Animations, each a top catalog. An entry of that name that points to
another folder is never changed: the library is added under a numbered name instead. Entries for where
the libraries were before ADR 0026 are taken out when the libraries move. Never saves the preferences
itself: Blender does that when its auto-save is on. And having Blender read its asset libraries again
after the driver wrote them (ui/session.py)."""

from __future__ import annotations

from pathlib import Path

import bpy


def _same(a: str, b: Path) -> bool:
    try:
        return Path(bpy.path.abspath(a)).resolve() == b.resolve()
    except OSError:
        return False


def registered(directory: Path):
    """The asset library entry for `directory`, or None."""
    for lib in bpy.context.preferences.filepaths.asset_libraries:
        if _same(lib.path, directory):
            return lib
    return None


def name_for(name: str, directory: Path) -> tuple[str, str | None]:
    """The name to add `directory` under, and the folder another entry of the plain name points to, if any."""
    taken = {lib.name: lib.path for lib in bpy.context.preferences.filepaths.asset_libraries
             if not _same(lib.path, directory)}
    if name not in taken:
        return name, None
    other = taken[name]
    candidate, n = f"{name} 2", 3
    while candidate in taken:
        candidate, n = f"{name} {n}", n + 1
    return candidate, other


def forget(directories) -> list[str]:
    """Takes out the asset library entries pointing to these folders. Returns their names."""
    prefs = bpy.context.preferences
    gone = []
    for lib in list(prefs.filepaths.asset_libraries):
        if any(_same(lib.path, d) for d in directories):
            gone.append(lib.name)
            prefs.filepaths.asset_libraries.remove(lib)
    if gone:
        prefs.is_dirty = True
    return gone


def register_library(name: str, directory: Path) -> str:
    """Adds `directory` to the asset libraries. Says what it did."""
    prefs = bpy.context.preferences
    lib = registered(directory)
    if lib is not None:
        return f"'{lib.name}' is in your asset libraries already"
    name, other = name_for(name, directory)
    prefs.filepaths.asset_libraries.new(name=name, directory=str(directory))
    what = f"Added '{name}' to your asset libraries"
    if other:
        what += f" (another library of that name points to {other}, and stays as it is)"
    prefs.is_dirty = True
    if prefs.use_preferences_save:
        return what + "; Blender saves it with your preferences"
    return what + ". Auto-save of preferences is off: save them (Preferences > Save Preferences) to keep it"


def refresh_libraries(context):
    """Has Blender read the asset libraries again, so built assets replace their Stand-ins on screen: in
    each Asset Browser showing assets and each 3D View's asset shelf. Blender's refresh needs one of them
    as its context: from a timer, a bare call is refused."""
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "FILE_BROWSER" and getattr(area.spaces.active, "browse_mode", None) == "ASSETS":
                places = [None]
            elif area.type == "VIEW_3D":
                places = [r for r in area.regions if r.type == "ASSET_SHELF"]
            else:
                continue
            for region in places:
                with context.temp_override(window=window, area=area, **({"region": region} if region else {})):
                    try:
                        bpy.ops.asset.library_refresh()
                    except RuntimeError:   # a shelf that isn't showing has no library to refresh
                        pass
