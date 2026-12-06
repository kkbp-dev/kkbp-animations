"""What the N-panel knows between redraws: the game install detected, the Build it started or found,
and a timer that reads the driver's state file and redraws. Nothing here is saved in a .blend file."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import bpy

from .. import VERSION, compat, deps, kkbp
from ..extractor.games import Install, NotAGameFolder, UnsupportedGame, detect
from ..jobs import driver

POLL_SECONDS = 0.5


class Session:
    def __init__(self):
        self.install: Install | None = None
        self.install_error = ""
        self.detected_folder: str | None = None
        self.process: subprocess.Popen | None = None
        self.state: driver.State | None = None
        self.state_folder: Path | None = None
        self.problems = deps.problems()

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
                self.install_error += ". v0.1 builds KK only; KKS and SVS come later"
        return self.install

    # --- the Build -------------------------------------------------------------------------------

    def start(self, request: driver.Request):
        path = request.save()
        (request.folder / driver.CANCEL_FILE).unlink(missing_ok=True)
        self.process = subprocess.Popen([sys.executable, "-I", str(driver.JOBS / "driver.py"), "--request", str(path)],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **driver._quiet())
        self.state_folder = request.folder
        self.state = None
        start_timer()

    def watch(self, folder: Path):
        """Reads the state of the Build in `folder`, if there is one, such as after Blender restarts."""
        if self.state_folder != folder:
            self.state_folder = folder
            self.state = driver.State.load(folder)
            if self.running():
                start_timer()

    def running(self) -> bool:
        if self.process is not None and self.process.poll() is None:
            return True
        return bool(self.state and self.state.status == "running" and driver.alive(self.state.pid))

    def cancel(self):
        if self.state_folder:
            driver.cancel(self.state_folder)

    def refresh(self) -> bool:
        """Reads the state file; whether a Build is still going on."""
        if self.state_folder:
            self.state = driver.State.load(self.state_folder) or self.state
        if self.process is not None and self.process.poll() is not None:
            self.process = None
            self.state = driver.State.load(self.state_folder) if self.state_folder else None
        return self.running()

    def stop(self):
        """Blender is unloading the extension: a Build it started is cancelled."""
        if self.process is not None and self.process.poll() is None:
            self.cancel()


SESSION: Session | None = None


def session() -> Session:
    global SESSION
    if SESSION is None:
        SESSION = Session()
    return SESSION


def _tick():
    going = session().refresh()
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type in ("VIEW_3D", "PREFERENCES"):
                area.tag_redraw()
    return POLL_SECONDS if going else None


def start_timer():
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=POLL_SECONDS, persistent=True)


def request_for(install: Install, output: str, kind: str, nsfw: bool, languages, leaves=None) -> driver.Request:
    """The Build request for this Blender: its binary and Python, where its wheels are, and the KKBP it has.
    `leaves`: the catalog leaves to build, or None for all."""
    return driver.Request(
        game=install.game.id, game_folder=str(install.root), output=output, kind=kind, nsfw=nsfw,
        languages=sorted(languages), leaves=None if leaves is None else sorted(leaves),
        blender=bpy.app.binary_path, python=sys.executable, site=deps.site_folders(),
        kkbp_module=kkbp.module_name() or "", kkbp_version=kkbp.version(), blender_version=compat.version_string(),
        extension_version=VERSION, parent_pid=os.getpid())


def unregister():
    global SESSION
    if SESSION is not None:
        SESSION.stop()
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    SESSION = None
