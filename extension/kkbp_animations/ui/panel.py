"""The N-panel (D21): the 3D Viewport's sidebar, tab "KKBP Animations". Set Up, the queue's progress,
Build Catalogs, and both libraries with their Build Reports. Without KKBP, or with one too old, it says
so instead (D23)."""

from __future__ import annotations

import json
import shutil
import time

import bpy

from .. import kkbp
from ..jobs import driver
from . import library
from .operators import (builds_folder, catalog_work, libraries_folder, library_folder, output_folder, set_up,
                        ticked_leaves, unregistered_library)
from .props import leaf_items, preferences
from .session import session

CATEGORY = "KKBP Animations"


def draw_problems(layout) -> bool:
    """What stops Set Up and the Builds: the dependencies, KKBP. Whether there was anything."""
    problems = list(session().problems)
    kkbp_problem = kkbp.problem()
    if kkbp_problem:
        problems.append(kkbp_problem)
    if problems:
        box = layout.box()
        box.alert = True
        for p in problems:
            _wrapped(box, p, icon="ERROR")
    return bool(problems)


def _wrapped(layout, text: str, icon: str = "NONE", width: int = 46):
    """Text over as many lines as it needs, since a panel label doesn't wrap."""
    words, line, first = text.split(), "", True
    col = layout.column(align=True)
    for w in words:
        if line and len(line) + len(w) + 1 > width:
            col.label(text=line, icon=icon if first else "BLANK1")
            line, first = w, False
        else:
            line = f"{line} {w}".strip()
    if line:
        col.label(text=line, icon=icon if first else "BLANK1")


class Base:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = CATEGORY


class KKBP_ANIMATIONS_PT_main(Base, bpy.types.Panel):
    bl_label = "KKBP Animations"

    def draw(self, context):
        layout = self.layout
        prefs = preferences(context)
        s = session()
        if draw_problems(layout):
            return
        if s.detected_folder != prefs.game_folder:
            s.detect(prefs.game_folder)
        layout.prop(prefs, "game_folder", text="Game")
        if s.install_error:
            _wrapped(layout.box(), s.install_error, icon="ERROR")
        elif s.install:
            layout.label(text=f"{s.install.game.id} at {s.install.root.name}", icon="CHECKMARK")
        layout.prop(prefs, "output_folder", text="Output")
        if not s.install:
            return
        s.watch(builds_folder(context))
        layout.prop(prefs, "nsfw")
        others = _overlapping_games(s.install.game.id, output_folder(context))
        if others:
            layout.prop(prefs, "leave_out", text=f"Leave Out What {' and '.join(others)} Has")
        col = layout.column(align=True)
        col.label(text="Tags in English and:")
        grid = col.grid_flow(columns=3, even_columns=True, align=True)
        grid.prop(prefs, "languages")
        row = layout.row(align=True)
        row.scale_y = 1.4
        row.operator("kkbp_animations.set_up", icon="IMPORT")
        out = output_folder(context)
        if out is None:
            return
        r = set_up(context)
        if r is None:
            _wrapped(layout, f"Set Up writes {s.install.game.id} Poses and {s.install.game.id} Animations in the "
                             f"output folder in a few minutes, every asset as a Stand-in that is built when you "
                             f"apply it.", icon="INFO")
        elif r.nsfw != prefs.nsfw or sorted(r.languages) != sorted(prefs.languages) or \
                (others and r.leave_out != prefs.leave_out):
            _wrapped(layout, "The options or the tag languages changed since Set Up: run it again to use them. "
                             "Built assets stay built.", icon="INFO")
        free = _free_gb(out)
        if free is not None and free < 2.0:
            _wrapped(layout.box(), f"Only {free:.1f} GB free where the output goes", icon="ERROR")


class KKBP_ANIMATIONS_PT_queue(Base, bpy.types.Panel):
    """What runs in the background: Set Up, the Builds, their progress, Cancel and Resume."""
    bl_label = "Progress"
    bl_parent_id = "KKBP_ANIMATIONS_PT_main"

    @classmethod
    def poll(cls, context):
        s = session()
        return s.install is not None and (bool(s.queue) or s.state is not None)

    def draw(self, context):
        layout = self.layout
        s = session()
        state = s.state
        if s.driving and state is not None and state.status == "running":
            _progress(layout, state, s.queue)
        elif s.stopped():
            _wrapped(layout, f"Stopped with {_count(len(s.queue), 'item')} left, such as when Blender closed. "
                             f"Resume carries on; what was done is kept.", icon="PAUSE")
            row = layout.row(align=True)
            row.operator("kkbp_animations.resume", icon="RECOVER_LAST")
        elif state is not None:
            _wrapped(layout, _finished_text(state), icon=_finished_icon(state))
        if s.queue:
            layout.operator("kkbp_animations.cancel", icon="CANCEL")
        layout.operator("kkbp_animations.open_report", text="Log", icon="TEXT").log = True


class KKBP_ANIMATIONS_PT_catalogs(Base, bpy.types.Panel):
    """Build Catalogs (D21): whole catalog leaves of one library, none ticked by default."""
    bl_label = "Build Catalogs"
    bl_parent_id = "KKBP_ANIMATIONS_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        return session().install is not None and set_up(context) is not None

    def draw(self, context):
        layout = self.layout
        prefs, s = preferences(context), session()
        kind = prefs.kind
        _wrapped(layout, "Apply and Build Poses in the Asset Browser build what you pick. This builds whole "
                         "catalogs.", icon="INFO")
        layout.row(align=True).prop(prefs, "kind", expand=True)
        plan = s.plan(kind)
        if plan is None:
            return
        counts = driver.leaf_counts(plan, driver.library_state(library_folder(context, kind)))
        nsfw_on = set_up(context).nsfw
        columns = layout.row()
        for nsfw in (False, True):
            if nsfw and not nsfw_on:
                continue
            col = columns.column(align=True)
            col.label(text="NSFW" if nsfw else "SFW")
            items = leaf_items(s.install.game.id)
            for leaf, name, _, leaf_nsfw in items:
                n, built, files = driver.leaf_total(counts, leaf)
                if leaf_nsfw != nsfw or not n:
                    continue
                # A Posture's row builds its sub-catalogs too; theirs follow it, indented (ADR 0025).
                parent = next((p for p, *_ in items if p != leaf and driver.covers(p, leaf)), None)
                row = col.row(align=True)
                if parent:
                    row.separator(factor=2.0)
                    row.active = parent not in prefs.leaves
                ticked = leaf in prefs.leaves or (parent in prefs.leaves if parent else False)
                row.prop_enum(prefs, "leaves", leaf, text=name, icon="CHECKBOX_HLT" if ticked else "CHECKBOX_DEHLT")
                sub = row.row()
                sub.alignment = "RIGHT"
                if built == n:
                    sub.label(text=f"{n} built")
                else:
                    seconds, _ = driver.estimate(kind, n - built, files)
                    sub.label(text=f"{n - built} left, {duration(seconds)}")
        row = layout.row(align=True)
        row.operator("kkbp_animations.tick_leaves", text="All").tick = True
        row.operator("kkbp_animations.tick_leaves", text="None").tick = False
        assets, files = catalog_work(context, kind, ticked_leaves(context))
        if assets:
            seconds, gb = driver.estimate(kind, assets, files)
            layout.label(text=f"{assets} to build: about {duration(seconds)}, up to {gb:.1f} GB", icon="TIME")
        row = layout.row(align=True)
        row.scale_y = 1.2
        row.operator("kkbp_animations.build_catalogs", icon="PLAY")


class KKBP_ANIMATIONS_PT_libraries(Base, bpy.types.Panel):
    """Both libraries: how much is built, the Build Reports, the asset libraries and the Clip Bundles."""
    bl_label = "Libraries"
    bl_parent_id = "KKBP_ANIMATIONS_PT_main"

    @classmethod
    def poll(cls, context):
        return session().install is not None and set_up(context) is not None

    def draw(self, context):
        layout = self.layout
        s = session()
        for kind in driver.KINDS:
            folder = library_folder(context, kind)
            plan = s.plan(kind)
            box = layout.box()
            col = box.column(align=True)
            row = col.row(align=True)
            row.label(text=folder.name, icon="ASSET_MANAGER")
            op = row.operator("kkbp_animations.open_report", text="", icon="TEXT")
            op.kind, op.log = kind, False
            if plan is not None:
                built = len(driver.library_state(folder).get("assets", {}))
                col.label(text=f"{built} of {len(plan['assets'])} built, the rest Stand-ins")
            report = _report(folder / driver.REPORT_JSON)
            if report and report.get("unknown"):
                col.label(text=f"{len(report['unknown'])} names the Name Tables don't know", icon="QUESTION")
        reverted = _reverted(s)
        if reverted:
            _wrapped(layout, f"Set Up turned {reverted} built assets back into Stand-ins: their Clips or the "
                             f"Reference Characters changed.", icon="INFO")
        entry = library.registered(libraries_folder(context))
        if entry is not None:
            layout.label(text=f"In your asset libraries as '{entry.name}'", icon="CHECKMARK")
        elif unregistered_library(context) is not None:
            layout.operator("kkbp_animations.register_library", icon="ADD")
        layout.operator("kkbp_animations.delete_bundles", text="Delete Clip Bundles", icon="TRASH")


def _reverted(s) -> int:
    """How many built assets the last Set Up turned back into Stand-ins, while its result is the latest."""
    state = s.state
    if state is None or state.type != "setup" or s.folder is None:
        return 0
    done = driver.result(s.folder, state.item) or {}
    return sum((done.get("reverted") or {}).values())


_reports: dict = {}


def _report(path):
    """A Build Report, read again only when it changes."""
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return None
    cached = _reports.get(path)
    if cached is None or cached[0] != stamp:
        try:
            cached = (stamp, json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            cached = (stamp, None)
        _reports[path] = cached
    return cached[1]


def _progress(layout, state: driver.State, queue: list):
    current = state.current()
    layout.label(text=_item_text(state, queue), icon="SORTTIME")
    total = len(state.steps)
    finished = sum(1 for st in state.steps if st.status not in ("pending", "running"))
    text = _step_text(current.id) if current else f"{finished} of {total} steps"
    if total > 1:
        text += f" ({min(finished + 1, total)} of {total})"
    layout.progress(factor=state.progress(), type="BAR", text=text)
    waiting = [i for i in queue if i.id != state.item]
    line = f"Running for {duration(time.time() - state.started)}"
    if waiting:
        line += f"; {_count(len(waiting), 'more')} waiting"
    layout.label(text=line, icon="TIME")


def _item_text(state: driver.State, queue: list) -> str:
    if state.type == "setup":
        return "Set Up"
    item = next((i for i in queue if i.id == state.item), None)
    what = driver.LIBRARY_NAMES.get(state.kind, "").lower()
    if item is None:
        return f"Building {what}"
    if item.leaves:
        return f"Building {_count(len(item.leaves), 'catalog')} of {what}"
    n = len(item.keys or [])
    words = f"Building {n} {what if n != 1 else what.rstrip('s')}"
    return words + (" to apply" if item.apply else "")


def _step_text(step_id: str) -> str:
    kind, _, rest = step_id.partition(":")
    if kind == "build":
        return f"Building in {rest.partition(':')[2].removesuffix('.blend')}"
    names = {"pose": "Poses", "animation": "Animations"}
    return {"extract": "Reading the game's animations",
            "plan": f"Planning the {names.get(rest, rest)}",
            "stage": "Importing the Reference Characters",
            "library": f"Writing the {names.get(rest, rest)} as Stand-ins",
            "finish": "Writing the catalogs and the reports"}.get(kind, step_id)


def _finished_text(state: driver.State) -> str:
    what = "Set Up" if state.type == "setup" else f"Building {driver.LIBRARY_NAMES.get(state.kind, '').lower()}"
    words = {"done": "done", "failed": "failed", "cancelled": "cancelled", "stopped": "stopped when Blender closed",
             "running": "stopped"}.get(state.status, state.status)
    took = f" in {duration(state.finished - state.started)}" if state.finished else ""
    return f"{what} {words}{took}{f': {state.message}' if state.message else ''}"


def _finished_icon(state: driver.State) -> str:
    return {"done": "CHECKMARK", "failed": "ERROR"}.get(state.status, "PAUSE")


def _count(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 or word == 'more' else 's'}"


def duration(seconds: float) -> str:
    if seconds < 60:
        return "under a minute"
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60} h {minutes % 60:02d} min"


def _overlapping_games(game: str, out) -> list[str]:
    """The other Games whose libraries are in the output's libraries' folder and that this Game shares assets
    with (ADR 0027): only then is Leave Out shown."""
    if out is None:
        return []
    from ..builder.overlap import other_games

    present = {name.rsplit(" ", 1)[0] for kind in driver.KINDS for name, _ in driver.other_libraries(out, game, kind)}
    return [g for g in other_games(game) if g in present]


def _free_gb(folder) -> float | None:
    for f in (folder, *folder.parents):
        if f.exists():
            try:
                return shutil.disk_usage(f).free / 2**30
            except OSError:
                return None
    return None


CLASSES = (KKBP_ANIMATIONS_PT_main, KKBP_ANIMATIONS_PT_queue, KKBP_ANIMATIONS_PT_catalogs,
           KKBP_ANIMATIONS_PT_libraries)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
