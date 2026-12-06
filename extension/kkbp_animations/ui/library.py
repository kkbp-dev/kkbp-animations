"""Adding a library to Blender's asset libraries (D21), as "KKBP Poses" or "KKBP Animations". An entry
of that name that points to another folder, such as the legacy Pose library 2.0, is never changed: the
library is added under a name with its Game instead. Never saves the preferences itself: Blender does
that when its auto-save is on."""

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


def name_for(name: str, game: str, directory: Path) -> tuple[str, str | None]:
    """The name to add `directory` under, and the folder another entry of the plain name points to, if any."""
    taken = {lib.name: lib.path for lib in bpy.context.preferences.filepaths.asset_libraries
             if not _same(lib.path, directory)}
    if name not in taken:
        return name, None
    other = taken[name]
    candidate, n = f"{name} ({game})", 2
    while candidate in taken:
        candidate, n = f"{name} ({game} {n})", n + 1
    return candidate, other


def register_library(name: str, game: str, directory: Path) -> str:
    """Adds `directory` to the asset libraries. Says what it did."""
    prefs = bpy.context.preferences
    lib = registered(directory)
    if lib is not None:
        return f"'{lib.name}' is in your asset libraries already"
    name, other = name_for(name, game, directory)
    prefs.filepaths.asset_libraries.new(name=name, directory=str(directory))
    what = f"Added '{name}' to your asset libraries"
    if other:
        what += f" (another '{name.rsplit(' (', 1)[0]}' points to {other}, and stays as it is)"
    prefs.is_dirty = True
    if prefs.use_preferences_save:
        return what + "; Blender saves it with your preferences"
    return what + ". Auto-save of preferences is off: save them (Preferences > Save Preferences) to keep it"
