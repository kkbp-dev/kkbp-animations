"""What the N-panel and the Asset Browser know between redraws: the game install detected, the builds
folder they queue work in, the driver's state, and a timer that reads it and redraws. Nothing here is
saved in a .blend file.

Work goes through the driver's queue (jobs/driver.py): Set Up, Build Catalogs, Build Poses and Apply on a
Stand-in each add an item to it and start a driver if none is running. The driver stops when this
Blender is gone and leaves the queue; Resume starts another. When the driver has nothing left to do and a
library changed, Blender reads its asset libraries again, once, so built assets replace their Stand-ins on
screen (an Apply does that itself as soon as its asset is built).
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import bpy

from .. import VERSION, compat, deps, kkbp
from ..extractor.games import GAMES, Install, NotAGameFolder, UnsupportedGame, detect
from ..jobs import driver
from . import library

POLL_SECONDS = 0.5
STARTING_SECONDS = 10.0   # a driver just started may not hold its lock yet


class Session:
    def __init__(self):
        self.install: Install | None = None
        self.install_error = ""
        self.detected_folder: str | None = None
        self.folder: Path | None = None      # the builds folder the panel shows
        self.state: driver.State | None = None
        self.queue: list[driver.Item] = []
        self.driving = False                 # whether a driver works through the queue
        self.problems = deps.problems()
        self.kicked = 0.0                    # when this Blender last started a driver
        self._plans: dict = {}
        self._stamps: dict = {}              # the libraries' stamps the asset libraries were last read at
        self._outputs: set = set()           # the output folders whose libraries were looked for where
                                             # they were before ADR 0026

    # --- the game install ------------------------------------------------------------------------

    def detect(self, folder: str) -> Install | None:
        self.install, self.install_error, self.detected_folder = None, "", folder
        if not folder:
            return None
        try:
            self.install = detect(bpy.path.abspath(folder))
        except (NotAGameFolder, UnsupportedGame) as e:
            self.install_error = str(e)
            if isinstance(e, UnsupportedGame):
                self.install_error += ". KK and KKS can be set up; SVS comes later"
        return self.install

    # --- the libraries' folder ----------------------------------------------------------------------

    def move_old_libraries(self, output: Path):
        """Once a session for each output folder: moves the libraries made before ADR 0026 into the
        libraries' folder, writes its catalog file again, and takes the asset library entries of their old
        folders out. Not while a driver works in that output folder."""
        if output in self._outputs:
            return
        ids = [g.id for g in GAMES]
        if any(driver.running(driver.builds_folder(output, g)) for g in ids):
            return
        self._outputs.add(output)
        try:
            moved = driver.move_old_libraries(output, ids)
        except OSError as e:
            print(f"kkbp-animations: the libraries in {output} couldn't be moved into "
                  f"{driver.libraries_folder(output)}: {e}")
            return
        from ..builder import catalogs
        libraries = driver.libraries_folder(output)
        if moved or (libraries / catalogs.FILE_NAME).is_file():
            try:   # again each session: a version's catalog file may differ from the one before it
                catalogs.write_shared(libraries)
            except OSError as e:
                print(f"kkbp-animations: the catalog file in {libraries} couldn't be written: {e}")
        if moved:
            library.forget([driver.old_library_folder(output, g, k) for g in ids for k in driver.KINDS])

    # --- the queue -------------------------------------------------------------------------------

    def queue_item(self, settings: driver.Settings, item: driver.Item) -> driver.Item:
        """Queues `item` with these settings and starts a driver if none is running."""
        driver.enqueue(settings, item)
        (settings.folder / driver.CANCEL_ALL).unlink(missing_ok=True)
        self.watch(settings.folder)
        self._start(settings)
        return item

    def resume(self, settings: driver.Settings):
        """Starts a driver for what is left in the queue, with this Blender's settings."""
        settings.save()
        self._start(settings)

    def _start(self, settings: driver.Settings):
        driver.start(settings.folder, sys.executable)
        self.kicked = time.time()
        self.refresh()
        start_timer()

    def watch(self, folder: Path | None):
        """Shows the builds folder `folder`, such as after the output folder changes or Blender restarts."""
        if self.folder != folder:
            self.folder = folder
            self._stamps = driver.library_stamps(folder) if folder is not None else {}
            self.refresh()
            if self.driving:
                start_timer()

    def refresh(self) -> bool:
        """Reads the driver's state and the queue; whether a driver is working."""
        if self.folder is None:
            self.state, self.queue, self.driving = None, [], False
            return False
        self.state = driver.State.load(self.folder)
        self.queue = driver.queued(self.folder)
        self.driving = driver.running(self.folder)
        return self.driving or (bool(self.queue) and self._starting())

    def libraries_changed(self) -> bool:
        """Whether the driver wrote a library since the asset libraries were last read."""
        return self.folder is not None and driver.library_stamps(self.folder) != self._stamps

    def refresh_libraries(self, context):
        """Has Blender read its asset libraries again, and notes the libraries as read."""
        if self.folder is not None:
            self._stamps = driver.library_stamps(self.folder)
        library.refresh_libraries(context)

    def _starting(self) -> bool:
        return time.time() - self.kicked < STARTING_SECONDS

    def cancel(self, item_id: str | None = None):
        if self.folder is not None:
            driver.cancel(self.folder, item_id)

    def stopped(self) -> bool:
        """Work is left in the queue with no driver: Blender closed, or the driver failed."""
        return bool(self.queue) and not self.driving and not self._starting()

    def setting_up(self) -> bool:
        return any(i.type == "setup" for i in self.queue)

    # --- what Set Up made ------------------------------------------------------------------------

    def plan(self, kind: str) -> dict | None:
        """The kind's plan, read again only when it changes."""
        if self.folder is None:
            return None
        path = self.folder / kind / "plan.json"
        try:
            stamp = path.stat().st_mtime
        except OSError:
            return None
        cached = self._plans.get(path)
        if cached is None or cached[0] != stamp:
            try:
                cached = (stamp, json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                cached = (stamp, None)
            self._plans[path] = cached
        return cached[1]


SESSION: Session | None = None


def session() -> Session:
    global SESSION
    if SESSION is None:
        SESSION = Session()
    return SESSION


def _tick():
    s = session()
    going = s.refresh()
    if not going and s.libraries_changed():   # the whole run is over: read the libraries again, once
        s.refresh_libraries(bpy.context)
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type in ("VIEW_3D", "PREFERENCES", "FILE_BROWSER"):
                area.tag_redraw()
    return POLL_SECONDS if going else None


def start_timer():
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=POLL_SECONDS, persistent=True)


def settings_for(install: Install, output: str, nsfw: bool, languages, leave_out: bool = True) -> driver.Settings:
    """The settings Set Up and the Builds run with: this Blender's binary and Python, where its wheels are,
    and the KKBP it has."""
    return driver.Settings(
        game=install.game.id, game_folder=str(install.root), output=output, nsfw=nsfw,
        languages=sorted(languages), leave_out=leave_out, blender=bpy.app.binary_path, python=sys.executable,
        site=deps.site_folders(), kkbp_module=kkbp.module_name() or "", extensions=enabled_extensions(),
        kkbp_version=kkbp.version(), blender_version=compat.version_string(), extension_version=VERSION,
        parent_pid=os.getpid())


def enabled_extensions() -> list[str]:
    """The extensions this Blender has enabled, by module name (bl_ext.<repo>.<id>). The Builder's Blender
    lists them as enabled too, or enabling KKBP there removes their wheels from the shared wheels folder
    (jobs/blender_worker.py, keep_wheels)."""
    return sorted(name for name in bpy.context.preferences.addons.keys() if name.startswith("bl_ext."))


def settings_in(folder: Path) -> driver.Settings | None:
    """The settings Set Up last ran with in a builds folder, now for this Blender: a Build must run with
    Set Up's game, NSFW and languages, or its plan is out of date."""
    try:
        old = driver.Settings.load(folder)
    except (OSError, ValueError, TypeError):
        return None
    old.blender, old.python, old.site = bpy.app.binary_path, sys.executable, deps.site_folders()
    old.kkbp_module, old.kkbp_version, old.extensions = kkbp.module_name() or "", kkbp.version(), enabled_extensions()
    old.blender_version, old.extension_version, old.parent_pid = compat.version_string(), VERSION, os.getpid()
    return old


def unregister():
    """The driver goes on while this Blender lives, and stops by itself when it is gone."""
    global SESSION
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    SESSION = None
