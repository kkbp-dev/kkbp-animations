"""The N-panel's and the Asset Browser's operators (D15, D21): Set Up, Build Catalogs, Build Poses on the
selected Stand-ins, Cancel and Resume, opening a Build Report and the log, adding the libraries' folder to
the asset libraries, and deleting a Game's Clip Bundles."""

from __future__ import annotations

import shutil
from pathlib import Path

import bpy
from bpy.props import BoolProperty, EnumProperty

from .. import kkbp
from ..builder import catalogs
from ..jobs import driver
from . import library
from .props import KINDS, leaf_items, preferences
from .session import session, settings_for, settings_in

NOT_BUILT_TAG = "not built"   # builder/blender/standins.py's tag on every Stand-in
LONG_SECONDS = 3600           # Build Catalogs asks first when it would take longer


def output_folder(context) -> Path | None:
    folder = preferences(context).output_folder
    return Path(bpy.path.abspath(folder)).resolve() if folder else None


def builds_folder(context) -> Path | None:
    s, out = session(), output_folder(context)
    if not out or not s.install:
        return None
    s.move_old_libraries(out)
    return driver.builds_folder(out, s.install.game.id)


def libraries_folder(context) -> Path | None:
    out = output_folder(context)
    return driver.libraries_folder(out) if out else None


def library_folder(context, kind: str) -> Path | None:
    s, out = session(), output_folder(context)
    return driver.library_folder(out, s.install.game.id, kind) if out and s.install else None


def ready(context) -> bool:
    """Whether work can be queued: a game install, the dependencies, KKBP."""
    s = session()
    return s.install is not None and not s.problems and kkbp.problem() is None


def set_up(context) -> driver.Settings | None:
    """The settings of the Set Up this output folder holds, for this Blender, or None before one."""
    folder = builds_folder(context)
    if folder is None or not (folder / driver.SETTINGS_FILE).is_file():
        return None
    for kind in driver.KINDS:
        if not (folder / kind / "plan.json").is_file():
            return None
    return settings_in(folder)


def _game() -> str:
    """The detected Game's id, KK until one is detected."""
    install = session().install
    return install.game.id if install else "KK"


def ticked_leaves(context) -> list[str]:
    """The ticked catalog leaves Build Catalogs would build: the NSFW ones only when Set Up had NSFW on."""
    prefs, r = preferences(context), set_up(context)
    nsfw = bool(r and r.nsfw)
    return [leaf for leaf, _, _, leaf_nsfw in leaf_items(_game()) if leaf in prefs.leaves and (nsfw or not leaf_nsfw)]


def catalog_work(context, kind: str, leaves) -> tuple[int, int]:
    """(assets left to build, library files they are in) for these leaves of the kind's library."""
    plan = session().plan(kind)
    if plan is None:
        return 0, 0
    counts = driver.leaf_counts(plan, driver.library_state(library_folder(context, kind)))
    left = [c for leaf, c in counts.items() if any(driver.covers(t, leaf) for t in leaves)]   # each once
    return sum(n - b for n, b, _ in left), sum(f for *_, f in left)


# --- Set Up -----------------------------------------------------------------------------------------

class KKBP_ANIMATIONS_OT_set_up(bpy.types.Operator):
    bl_idname = "kkbp_animations.set_up"
    bl_label = "Set Up"
    bl_description = ("Read the game's animations and write both libraries, every asset as a Stand-in that is "
                      "built when you apply it: a few minutes, in the background")

    @classmethod
    def poll(cls, context):
        if not ready(context):
            return False
        if output_folder(context) is None:
            cls.poll_message_set("Pick an output folder first")
            return False
        session().watch(builds_folder(context))
        if session().setting_up():
            cls.poll_message_set("Set Up is running")
            return False
        return True

    def invoke(self, context, event):
        old = [library_folder(context, k) for k in driver.KINDS
               if driver.library_state(library_folder(context, k)).get("old")]
        if not old:
            return self.execute(context)
        return context.window_manager.invoke_confirm(
            self, event, title="Replace the old libraries?",
            message=f"{' and '.join(str(f) for f in old)} hold libraries made by an earlier kkbp-animations, "
                    f"whose files Set Up can't keep. Set Up deletes them and writes them again as Stand-ins",
            confirm_text="Replace", icon="WARNING")

    def execute(self, context):
        prefs = preferences(context)
        old = any(driver.library_state(library_folder(context, k)).get("old") for k in driver.KINDS)
        settings = settings_for(session().install, str(output_folder(context)), prefs.nsfw, prefs.languages,
                                prefs.leave_out)
        session().queue_item(settings, driver.Item("setup", replace_old=old, parent_pid=settings.parent_pid))
        self.report({"INFO"}, f"Setting up {settings.game} in {settings.output}")
        return {"FINISHED"}


# --- building ---------------------------------------------------------------------------------------

def queue_build(context, kind: str, *, keys=None, leaves=None, apply: bool = False) -> driver.Item | None:
    """Queues a Build of the kind's library with Set Up's settings, or None before a Set Up."""
    settings = set_up(context)
    if settings is None:
        return None
    item = driver.Item("build", kind=kind, keys=keys, leaves=leaves, apply=apply, parent_pid=settings.parent_pid)
    return session().queue_item(settings, item)


class KKBP_ANIMATIONS_OT_build_catalogs(bpy.types.Operator):
    bl_idname = "kkbp_animations.build_catalogs"
    bl_label = "Build Catalogs"
    bl_description = "Build every Stand-in of the ticked catalogs, in the background; Blender stays usable"

    @classmethod
    def poll(cls, context):
        if not ready(context) or set_up(context) is None:
            cls.poll_message_set("Run Set Up first")
            return False
        if not ticked_leaves(context):
            cls.poll_message_set("Tick at least one catalog")
            return False
        if not catalog_work(context, preferences(context).kind, ticked_leaves(context))[0]:
            cls.poll_message_set("Every asset of the ticked catalogs is built")
            return False
        return True

    def invoke(self, context, event):
        kind = preferences(context).kind
        assets, files = catalog_work(context, kind, ticked_leaves(context))
        seconds, gb = driver.estimate(kind, assets, files)
        if seconds <= LONG_SECONDS:
            return self.execute(context)
        from .panel import duration
        return context.window_manager.invoke_confirm(
            self, event, title="Build for a long time?",
            message=f"Building {assets} assets takes about {duration(seconds)} and up to {gb:.1f} GB. Blender "
                    f"stays usable, and Cancel stops it; what was built stays", confirm_text="Build")

    def execute(self, context):
        kind = preferences(context).kind
        queue_build(context, kind, leaves=ticked_leaves(context))
        self.report({"INFO"}, f"Building {len(ticked_leaves(context))} catalogs of {driver.LIBRARY_NAMES[kind]}")
        return {"FINISHED"}


def stand_in(asset) -> bool:
    """Whether an asset representation is a Stand-in, by its tag: the Asset Browser can't read its META."""
    data = getattr(asset, "metadata", None)
    return data is not None and any(t.name == NOT_BUILT_TAG for t in data.tags)


def asset_key(context, asset) -> tuple[str, str] | None:
    """(kind, key) of an asset of one of this output folder's libraries, from the plan, or None."""
    if not asset.full_library_path:
        return None
    path = Path(asset.full_library_path).resolve()
    for kind in driver.KINDS:
        folder = library_folder(context, kind)
        if folder is None:
            continue
        try:
            rel = path.relative_to(folder.resolve()).as_posix()
        except ValueError:
            continue
        plan = session().plan(kind)
        if plan is None:
            return None
        for a in plan["assets"]:
            if a.get("file", a["leaf"]) == rel and a["name"] == asset.name:
                return kind, a["key"]
    return None


def selected_stand_ins(context) -> list:
    return [a for a in (getattr(context, "selected_assets", None) or []) if a.id_type == "ACTION" and stand_in(a)]


class KKBP_ANIMATIONS_OT_build_selected(bpy.types.Operator):
    bl_idname = "kkbp_animations.build_selected"
    bl_label = "Build Poses"
    bl_description = "Build the selected Stand-ins in the background; Blender stays usable"

    kind: EnumProperty(items=KINDS, options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        if kkbp.problem():
            cls.poll_message_set(kkbp.problem())
            return False
        return bool(selected_stand_ins(context))

    def execute(self, context):
        found = [asset_key(context, a) for a in selected_stand_ins(context)]
        keys = sorted({key for kind, key in filter(None, found) if kind == self.kind})
        if not keys:
            self.report({"ERROR"}, "These Stand-ins aren't in the libraries of the Game and output folder in the "
                                   "KKBP Animations panel: pick that install and folder, or run Set Up")
            return {"CANCELLED"}
        if queue_build(context, self.kind, keys=keys) is None:
            self.report({"ERROR"}, "Run Set Up first")
            return {"CANCELLED"}
        self.report({"INFO"}, f"Building {len(keys)} {driver.LIBRARY_NAMES[self.kind].lower()}"
                              f"{f'; {len(found) - len(keys)} others skipped' if len(found) > len(keys) else ''}")
        return {"FINISHED"}


def build_menu(self, context):
    """Build Poses (Build Animations in the Animation Library) in the Asset Browser's context menu."""
    stand_ins = selected_stand_ins(context)
    if not stand_ins:
        return
    first = asset_key(context, stand_ins[0])
    if first:
        kind = first[0]
    else:   # a Stand-in of another output folder or Game: its library's folder says its kind
        parts = Path(stand_ins[0].full_library_path or "").parts
        kind = "animation" if any(p.endswith(" Animations") and p != driver.LIBRARIES for p in parts) else "pose"
    words = {"pose": "Build Poses", "animation": "Build Animations"}[kind]
    if len(stand_ins) > 1:
        words += f" ({len(stand_ins)})"
    self.layout.operator(KKBP_ANIMATIONS_OT_build_selected.bl_idname, text=words, icon="MOD_BUILD").kind = kind


class KKBP_ANIMATIONS_OT_tick_leaves(bpy.types.Operator):
    bl_idname = "kkbp_animations.tick_leaves"
    bl_label = "Tick Catalogs"
    bl_description = "Tick every catalog shown, or none"
    bl_options = {"INTERNAL"}

    tick: BoolProperty()

    def execute(self, context):
        prefs, r = preferences(context), set_up(context)
        shown = {leaf for leaf, _, _, nsfw in leaf_items(_game()) if (r and r.nsfw) or not nsfw}
        prefs.leaves = (set(prefs.leaves) | shown) if self.tick else (set(prefs.leaves) - shown)
        return {"FINISHED"}


class KKBP_ANIMATIONS_OT_cancel(bpy.types.Operator):
    bl_idname = "kkbp_animations.cancel"
    bl_label = "Cancel"
    bl_description = "Stop the work running and drop everything queued; what was built stays"

    @classmethod
    def poll(cls, context):
        return bool(session().queue)

    def execute(self, context):
        s = session()
        if s.stopped():   # no driver to see a cancel: the queue is dropped here
            for item in s.queue:
                (s.folder / driver.QUEUE / f"{item.id}.json").unlink(missing_ok=True)
        else:
            s.cancel()
        s.refresh()
        return {"FINISHED"}


class KKBP_ANIMATIONS_OT_resume(bpy.types.Operator):
    bl_idname = "kkbp_animations.resume"
    bl_label = "Resume"
    bl_description = "Carry on with the queue that stopped, such as when Blender closed: what was done is kept"

    @classmethod
    def poll(cls, context):
        return ready(context) and session().stopped()

    def execute(self, context):
        settings = settings_in(session().folder)
        if settings is None:
            self.report({"ERROR"}, "The queue's settings can't be read: run Set Up again")
            return {"CANCELLED"}
        session().resume(settings)
        return {"FINISHED"}


# --- reports, libraries, disk -----------------------------------------------------------------------

class KKBP_ANIMATIONS_OT_open_report(bpy.types.Operator):
    bl_idname = "kkbp_animations.open_report"
    bl_label = "Open Build Report"
    bl_description = "Open the Build Report in the program your system uses for Markdown files"

    kind: EnumProperty(items=KINDS, options={"SKIP_SAVE"})
    log: BoolProperty(description="Open the log of Set Up and the Builds instead", options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return builds_folder(context) is not None

    def execute(self, context):
        path = (builds_folder(context) / driver.LOG_FILE) if self.log \
            else (library_folder(context, self.kind) / driver.REPORT_MD)
        if not path.is_file():
            self.report({"WARNING"}, f"{path} isn't there yet")
            return {"CANCELLED"}
        bpy.ops.wm.path_open(filepath=str(path))
        return {"FINISHED"}


def unregistered_library(context) -> Path | None:
    """The libraries' folder, when Set Up wrote its catalog file and it isn't in the asset libraries yet."""
    folder = libraries_folder(context)
    if folder is not None and (folder / catalogs.FILE_NAME).is_file() and library.registered(folder) is None:
        return folder
    return None


class KKBP_ANIMATIONS_OT_register_library(bpy.types.Operator):
    bl_idname = "kkbp_animations.register_library"
    bl_label = "Add to Asset Libraries"
    bl_description = ("Add the libraries to Blender's asset libraries as one, KKBP Animations, so the Asset Browser "
                      "and the KKBP shelf show them")

    @classmethod
    def poll(cls, context):
        return unregistered_library(context) is not None

    def invoke(self, context, event):
        folder = unregistered_library(context)
        name, other = library.name_for(driver.LIBRARIES, folder)
        message = f"Adds '{name}' ({folder})"
        if other:
            message += f"; another library is called {driver.LIBRARIES} already ({other}) and stays as it is"
        return context.window_manager.invoke_confirm(self, event, title="Add to Asset Libraries?",
                                                     message=message, confirm_text="Add")

    def execute(self, context):
        self.report({"INFO"}, library.register_library(driver.LIBRARIES, unregistered_library(context)))
        return {"FINISHED"}


class KKBP_ANIMATIONS_OT_delete_bundles(bpy.types.Operator):
    bl_idname = "kkbp_animations.delete_bundles"
    bl_label = "Delete Clip Bundles"
    bl_description = ("Delete this Game's Clip Bundles and the Builds' work files to free disk space. Built assets "
                      "stay; Stand-ins can't be built until Set Up runs again, which reads the game again")

    @classmethod
    def poll(cls, context):
        folders = _bundle_folders(context)
        if not folders or not any(f.exists() for f in folders):
            return False
        return not driver.running(folders[2]) and not session().queue

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(
            self, event, title="Delete the Clip Bundles?",
            message=f"Deletes {', '.join(str(f) for f in _bundle_folders(context) if f.exists())} for good. Built "
                    f"assets stay; the Stand-ins can't be built until Set Up runs again",
            confirm_text="Delete", icon="WARNING")

    def execute(self, context):
        for f in _bundle_folders(context):
            shutil.rmtree(f, ignore_errors=True)
        session().refresh()
        self.report({"INFO"}, "Deleted the Clip Bundles")
        return {"FINISHED"}


def _bundle_folders(context) -> list[Path]:
    s, out = session(), output_folder(context)
    if not (out and s.install):
        return []
    game, bundles = s.install.game.id, out / driver.BUNDLES
    return [bundles / game, bundles / "extracting" / game, bundles / "builds" / game]


CLASSES = (KKBP_ANIMATIONS_OT_set_up, KKBP_ANIMATIONS_OT_build_catalogs, KKBP_ANIMATIONS_OT_build_selected,
           KKBP_ANIMATIONS_OT_tick_leaves, KKBP_ANIMATIONS_OT_cancel, KKBP_ANIMATIONS_OT_resume,
           KKBP_ANIMATIONS_OT_open_report, KKBP_ANIMATIONS_OT_register_library, KKBP_ANIMATIONS_OT_delete_bundles)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.ASSETBROWSER_MT_context_menu.append(build_menu)


def unregister():
    bpy.types.ASSETBROWSER_MT_context_menu.remove(build_menu)
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
