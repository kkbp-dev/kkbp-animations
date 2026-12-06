"""The N-panel's operators: starting, cancelling and resuming a Build, opening its report and log, adding
the library to the asset libraries, and deleting a Game's Clip Bundles."""

from __future__ import annotations

import shutil
from pathlib import Path

import bpy
from bpy.props import BoolProperty

from .. import kkbp
from ..builder import catalogs
from ..jobs import driver
from . import library
from .props import leaf_items, preferences
from .session import request_for, session


def output_folder(context) -> Path | None:
    folder = preferences(context).output_folder
    return Path(bpy.path.abspath(folder)).resolve() if folder else None


def build_folder(context) -> Path | None:
    s, out = session(), output_folder(context)
    return driver.build_folder(out, s.install.game.id, preferences(context).kind) if out and s.install else None


def library_folder(context) -> Path | None:
    s, out = session(), output_folder(context)
    return driver.library_folder(out, s.install.game.id, preferences(context).kind) if out and s.install else None


def ticked_leaves(context) -> list[str]:
    """The ticked catalog leaves the Build would make: the NSFW ones only with NSFW on."""
    prefs = preferences(context)
    return [leaf for leaf, _, _, nsfw in leaf_items() if leaf in prefs.leaves and (prefs.nsfw or not nsfw)]


def can_build(context) -> bool:
    s = session()
    return s.install is not None and not s.problems and kkbp.problem() is None


class KKBP_ANIMATIONS_OT_build(bpy.types.Operator):
    bl_idname = "kkbp_animations.build"
    bl_label = "Build"
    bl_description = "Read the game's animations and build the library in the background; Blender stays usable"

    @classmethod
    def poll(cls, context):
        if not can_build(context):
            return False
        if output_folder(context) is None:
            cls.poll_message_set("Pick an output folder first")
            return False
        if not ticked_leaves(context):
            cls.poll_message_set("Tick at least one catalog")
            return False
        return not session().running()

    def execute(self, context):
        prefs = preferences(context)
        request = request_for(session().install, str(output_folder(context)), prefs.kind, prefs.nsfw, prefs.languages,
                              ticked_leaves(context))
        session().start(request)
        self.report({"INFO"}, f"Building {request.library}")
        return {"FINISHED"}


class KKBP_ANIMATIONS_OT_resume(bpy.types.Operator):
    bl_idname = "kkbp_animations.resume"
    bl_label = "Resume"
    bl_description = "Run the last Build again with its own settings: what it finished is kept"

    @classmethod
    def poll(cls, context):
        folder = build_folder(context)
        return (folder is not None and (folder / driver.REQUEST_FILE).is_file() and can_build(context)
                and not session().running())

    def execute(self, context):
        old = driver.Request.load(build_folder(context) / driver.REQUEST_FILE)
        s = session()
        s.start(request_for(s.install, old.output, old.kind, old.nsfw, old.languages, old.leaves))
        return {"FINISHED"}


class KKBP_ANIMATIONS_OT_tick_leaves(bpy.types.Operator):
    bl_idname = "kkbp_animations.tick_leaves"
    bl_label = "Tick Catalogs"
    bl_description = "Tick every catalog shown, or none"
    bl_options = {"INTERNAL"}

    tick: BoolProperty()

    def execute(self, context):
        prefs = preferences(context)
        shown = {leaf for leaf, _, _, nsfw in leaf_items() if prefs.nsfw or not nsfw}
        prefs.leaves = (set(prefs.leaves) | shown) if self.tick else (set(prefs.leaves) - shown)
        return {"FINISHED"}


class KKBP_ANIMATIONS_OT_cancel(bpy.types.Operator):
    bl_idname = "kkbp_animations.cancel"
    bl_label = "Cancel"
    bl_description = "Stop the Build after stopping its current step; Resume carries on from there"

    @classmethod
    def poll(cls, context):
        return session().running()

    def execute(self, context):
        session().cancel()
        return {"FINISHED"}


class KKBP_ANIMATIONS_OT_open_report(bpy.types.Operator):
    bl_idname = "kkbp_animations.open_report"
    bl_label = "Open Build Report"
    bl_description = "Open the Build Report in the program your system uses for Markdown files"

    log: BoolProperty(description="Open the Build's log instead")

    @classmethod
    def poll(cls, context):
        return library_folder(context) is not None

    def execute(self, context):
        path = (build_folder(context) / driver.LOG_FILE) if self.log else (library_folder(context) / driver.REPORT_MD)
        if not path.is_file():
            self.report({"WARNING"}, f"{path} isn't there yet")
            return {"CANCELLED"}
        bpy.ops.wm.path_open(filepath=str(path))
        return {"FINISHED"}


class KKBP_ANIMATIONS_OT_register_library(bpy.types.Operator):
    bl_idname = "kkbp_animations.register_library"
    bl_label = "Add to Asset Libraries"
    bl_description = "Add the library to Blender's asset libraries, so the Asset Browser and the KKBP shelf show it"

    @classmethod
    def poll(cls, context):
        folder = library_folder(context)
        return folder is not None and (folder / catalogs.FILE_NAME).is_file() and library.registered(folder) is None

    def invoke(self, context, event):
        folder = library_folder(context)
        name, other = library.name_for(catalogs.ROOTS[preferences(context).kind], session().install.game.id, folder)
        message = f"Adds '{name}' ({folder}) to Blender's asset libraries"
        if other:
            message += f". Another library is called {name.rsplit(' (', 1)[0]} already ({other}); it stays as it is"
        return context.window_manager.invoke_confirm(self, event, title="Add to Asset Libraries?", message=message,
                                                     confirm_text="Add")

    def execute(self, context):
        folder = library_folder(context)
        self.report({"INFO"}, library.register_library(catalogs.ROOTS[preferences(context).kind],
                                                       session().install.game.id, folder))
        return {"FINISHED"}


class KKBP_ANIMATIONS_OT_delete_bundles(bpy.types.Operator):
    bl_idname = "kkbp_animations.delete_bundles"
    bl_label = "Delete Clip Bundles"
    bl_description = ("Delete this Game's Clip Bundles and the Builds' work files to free disk space. The libraries "
                      "stay; the next Build reads the game again")

    @classmethod
    def poll(cls, context):
        folders = _bundle_folders(context)
        if not folders or not any(f.exists() for f in folders):
            return False
        builds = folders[2]
        return not session().running() and not any(driver.is_running(builds / kind) for kind in catalogs.ROOTS)

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(
            self, event, title="Delete the Clip Bundles?",
            message=f"Deletes {', '.join(str(f) for f in _bundle_folders(context) if f.exists())} for good. "
                    f"The libraries stay", confirm_text="Delete", icon="WARNING")

    def execute(self, context):
        for f in _bundle_folders(context):
            shutil.rmtree(f, ignore_errors=True)
        session().state, session().state_folder = None, None
        self.report({"INFO"}, "Deleted the Clip Bundles")
        return {"FINISHED"}


def _bundle_folders(context) -> list[Path]:
    s, out = session(), output_folder(context)
    if not (out and s.install):
        return []
    game, bundles = s.install.game.id, out / driver.BUNDLES
    return [bundles / game, bundles / "extracting" / game, bundles / "builds" / game]


CLASSES = (KKBP_ANIMATIONS_OT_build, KKBP_ANIMATIONS_OT_resume, KKBP_ANIMATIONS_OT_tick_leaves, KKBP_ANIMATIONS_OT_cancel,
           KKBP_ANIMATIONS_OT_open_report, KKBP_ANIMATIONS_OT_register_library, KKBP_ANIMATIONS_OT_delete_bundles)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
