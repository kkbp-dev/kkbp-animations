"""The N-panel (D21): the 3D Viewport's sidebar, tab "KKBP Animations". Without KKBP, or with one too old,
it says so instead of building (D23)."""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import bpy

from .. import kkbp
from ..jobs import driver
from . import library
from .operators import build_folder, library_folder, output_folder, ticked_leaves
from .props import leaf_items, preferences
from .session import session

CATEGORY = "KKBP Animations"


def draw_problems(layout) -> bool:
    """What stops a Build: the dependencies, KKBP. Whether there was anything."""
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
        row = layout.row(align=True)
        row.prop(prefs, "kind", expand=True)
        layout.prop(prefs, "nsfw")
        col = layout.column(align=True)
        col.label(text="Tags in English and:")
        grid = col.grid_flow(columns=3, even_columns=True, align=True)
        grid.prop(prefs, "languages")
        out = output_folder(context)
        if out:
            layout.label(text=f"Library: {library_folder(context).name}, Clip Bundles: {driver.BUNDLES}",
                         icon="ASSET_MANAGER")
            minutes, gb = driver.estimate(s.install.game.id, prefs.kind, prefs.nsfw, ticked_leaves(context))
            if minutes is not None:
                layout.label(text=f"A first Build: about {_duration(minutes * 60)} and {gb:.1f} GB", icon="TIME")
                free = _free_gb(out)
                if free is not None and free < gb:
                    _wrapped(layout.box(), f"Only {free:.1f} GB free where the output goes", icon="ERROR")


class KKBP_ANIMATIONS_PT_catalogs(Base, bpy.types.Panel):
    """The catalog leaves to build (D21): all by default. An unticked leaf already built stays as it is."""
    bl_label = "Catalogs"
    bl_parent_id = "KKBP_ANIMATIONS_PT_main"

    @classmethod
    def poll(cls, context):
        return session().install is not None

    def draw(self, context):
        layout = self.layout
        prefs = preferences(context)
        game = session().install.game.id
        built = _built_leaves(library_folder(context))
        columns = layout.row()
        for nsfw in (False, True):
            if nsfw and not prefs.nsfw:
                continue
            col = columns.column(align=True)
            col.label(text="NSFW" if nsfw else "SFW")
            for leaf, name, _, leaf_nsfw in leaf_items(game):
                if leaf_nsfw != nsfw:
                    continue
                row = col.row(align=True)
                row.prop_enum(prefs, "leaves", leaf, text=name, icon="CHECKBOX_HLT" if leaf in prefs.leaves
                              else "CHECKBOX_DEHLT")
                known = driver.leaf_estimate(game, prefs.kind, leaf)
                hint = f"{known[0]}, {_duration(known[1])}" if known else ""
                if leaf in built:
                    hint = f"{hint} (built)".strip()
                if hint:
                    sub = row.row()
                    sub.alignment = "RIGHT"
                    sub.label(text=hint)
        row = layout.row(align=True)
        row.operator("kkbp_animations.tick_leaves", text="All").tick = True
        row.operator("kkbp_animations.tick_leaves", text="None").tick = False


def _built_leaves(library) -> set[str]:
    if library is None:
        return set()
    try:
        return {leaf for leaf in json.loads((library / driver.LIBRARY_STATE).read_text(encoding="utf-8"))["leaves"]
                if (library / Path(*leaf.split('/'))).is_file()}
    except (OSError, ValueError, KeyError):
        return set()


class KKBP_ANIMATIONS_PT_build(Base, bpy.types.Panel):
    bl_label = "Build"
    bl_parent_id = "KKBP_ANIMATIONS_PT_main"

    @classmethod
    def poll(cls, context):
        return session().install is not None and not session().problems and kkbp.problem() is None

    def draw(self, context):
        layout = self.layout
        s = session()
        folder = build_folder(context)
        if folder is not None:
            s.watch(folder)
        state = s.state
        if s.running():
            if state:
                _progress(layout, state)
            layout.operator("kkbp_animations.cancel", icon="CANCEL")
            return
        row = layout.row(align=True)
        row.scale_y = 1.4
        row.operator("kkbp_animations.build", icon="PLAY")
        if state and state.status in ("cancelled", "stopped", "failed"):
            _wrapped(layout, _finished_text(state), icon="ERROR" if state.status == "failed" else "PAUSE")
            layout.operator("kkbp_animations.resume", icon="RECOVER_LAST")
        elif state and state.status == "done":
            _wrapped(layout, _finished_text(state), icon="CHECKMARK")
        row = layout.row(align=True)
        row.operator("kkbp_animations.open_report", text="Log", icon="TEXT").log = True
        row.operator("kkbp_animations.delete_bundles", text="Delete Clip Bundles", icon="TRASH")


class KKBP_ANIMATIONS_PT_report(Base, bpy.types.Panel):
    bl_label = "Build Report"
    bl_parent_id = "KKBP_ANIMATIONS_PT_main"

    @classmethod
    def poll(cls, context):
        folder = library_folder(context) if session().install else None
        return folder is not None and (folder / driver.REPORT_JSON).is_file()

    def draw(self, context):
        layout = self.layout
        folder = library_folder(context)
        report = _report(folder / driver.REPORT_JSON)
        if report is None:
            layout.label(text="The Build Report can't be read", icon="ERROR")
            return
        a = report["assets"]
        col = layout.column(align=True)
        col.label(text=f"{a['built']} of {a['planned']} assets built; {a['in_library']} in the library",
                  icon="ASSET_MANAGER")
        if report["not_built"]:
            col.label(text=f"{len(report['not_built'])} catalog leaves not built", icon="ERROR")
        if report["unknown"]:
            col.label(text=f"{len(report['unknown'])} names the Name Tables don't know", icon="QUESTION")
        layout.operator("kkbp_animations.open_report", icon="TEXT").log = False
        entry = library.registered(folder)
        if entry is None:
            layout.operator("kkbp_animations.register_library", icon="ADD")
        else:
            layout.label(text=f"In your asset libraries as '{entry.name}'", icon="CHECKMARK")


_reports: dict = {}


def _report(path):
    """The Build Report, read again only when it changes."""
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


def _progress(layout, state: driver.State):
    total = len(state.steps)
    finished = sum(1 for s in state.steps if s.status not in ("pending", "running"))
    current = state.current()
    text = f"{finished} of {total} steps"
    if current:
        text = f"{_step_text(current.id)} ({finished + 1} of {total})"
    layout.progress(factor=finished / total if total else 0, type="BAR", text=text)
    layout.label(text=f"Running for {_duration(time.time() - state.started)}", icon="TIME")


def _step_text(step_id: str) -> str:
    kind, _, rest = step_id.partition(":")
    leaf = rest.rpartition(":")[0] if kind == "part" else rest
    leaf = leaf.removesuffix(".blend")
    if kind == "part":
        return f"Building {leaf}, part {rest.rpartition(':')[2].replace('/', ' of ')}"
    return {"extract": "Reading the game's animations", "plan": "Planning the library",
            "stage": "Importing the Reference Characters", "join": f"Saving {leaf}", "leaf": f"Keeping {leaf}",
            "finish": "Writing the catalogs and the report"}[kind]


def _finished_text(state: driver.State) -> str:
    words = {"done": "Built", "failed": "The Build failed", "cancelled": "Cancelled",
             "stopped": "Stopped when Blender closed", "running": "Stopped"}[state.status]
    took = f" in {_duration(state.finished - state.started)}" if state.finished else ""
    return f"{words}{took}{f': {state.message}' if state.message else ''}"


def _duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    if minutes < 1:
        return "under a minute"
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60} h {minutes % 60:02d} min"


def _free_gb(folder) -> float | None:
    for f in (folder, *folder.parents):
        if f.exists():
            try:
                return shutil.disk_usage(f).free / 2**30
            except OSError:
                return None
    return None


CLASSES = (KKBP_ANIMATIONS_PT_main, KKBP_ANIMATIONS_PT_catalogs, KKBP_ANIMATIONS_PT_build, KKBP_ANIMATIONS_PT_report)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
