"""Runs Set Up and Builds outside Blender's process (D21, ADR 0016), a step at a time, each step in a
process of its own under the memory watchdog.

Work comes as items in a queue, one JSON file each in `Clip Bundles/builds/<Game>/queue/`, which the
N-panel and the Asset Browser add to and anyone can. One driver at a time works through a Game's queue,
an Apply's item first, then the oldest, and stops when it is empty:

    setup    extract              on Blender's own Python (worker.py): the game install into the Bundle Folder
             plan:<kind>          on Blender's own Python: every asset, its name, catalog and tags, for both kinds
             stage                in `blender -b` (blender_worker.py): KKBP imports the Reference Characters
             library:<kind>       in `blender -b`: every library file, Stand-ins and the built assets kept
             finish               on Blender's own Python: the catalog files and the Build Reports
    build    build:<kind>:<file>  in `blender -b`: some Stand-ins of one library file built, the file written again

A build item names assets by key, or catalog leaves to build whole; assets already built are left alone.
Set Up keeps a built asset whose motion is unchanged (`motion`): the same Clips, the same stage. A library
made before Stand-ins (its build.json has `leaves`) is replaced only by a Set Up item that says so.

    <python> -I driver.py --builds <Clip Bundles/builds/<Game>>

The builds folder holds the settings the N-panel last wrote (`settings.json`), the queue, each finished
item's result (`done/<id>.json`), the state of the item running (`state.json`, written after every
change), the log, the plans, the stage and Blender's preferences. The driver stops an item when
`cancel-<id>` or `cancel` (everything queued) appears there, and stops altogether, leaving the queue,
when the Blender that wrote the settings is gone; the next driver resumes it, dropping that Blender's
Apply items, whose characters are gone with it.

Every Blender the driver starts reads and writes its preferences in the builds folder
(BLENDER_USER_CONFIG), never in the user's profile, so nothing it does can change their settings.

Imports only the standard library.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

if __package__ in (None, ""):   # run as a script: the extension's folder is two up
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
    from kkbp_animations.jobs import memory
else:
    from . import memory

BUNDLES = "Clip Bundles"
LIBRARIES = "KKBP Animations"        # the one asset library: every Game's Poses and Animations (D21, ADR 0026)
CATALOG_LIST = "catalogs.json"       # in each library: the catalogs its assets use, for the shared catalog file
OLD_CATALOG_FILE = "blender_assets.cats.txt"   # a library of its own's catalog file, before ADR 0026
KINDS = ("pose", "animation")
LIBRARY_NAMES = {"pose": "Poses", "animation": "Animations"}
SETTINGS_FILE, STATE_FILE, LOG_FILE, LOCK_FILE = "settings.json", "state.json", "build.log", "driver.pid"
CANCEL_ALL, QUEUE, DONE = "cancel", "queue", "done"
RESULT_FILE = "step-result.json"
LIBRARY_STATE = "build.json"         # in each library: what each built asset was built from
LIBRARY_FORMAT = 2                   # 2: Stand-ins; a build.json with `leaves` is a library made before them
REPORT_JSON, REPORT_MD = "build-report.json", "build-report.md"
JOBS = Path(__file__).resolve().parent
EXTENSION = JOBS.parent.parent       # the folder holding the kkbp_animations package


@dataclass
class Settings:
    """What Set Up and the Builds after it run with: the N-panel writes them with every item it queues."""
    game: str                      # the Game's id, as detect() found it
    game_folder: str
    output: str                    # holds "KKBP Animations", the libraries' folder, and "Clip Bundles"
    blender: str                   # the Blender binary that runs the Builder's steps
    python: str                    # Blender's own Python, which runs the Extractor and the plan
    nsfw: bool = False
    languages: list[str] = field(default_factory=list)   # tag languages besides English
    leave_out: bool = True         # leave out what other Games' libraries beside it hold (ADR 0027)
    site: list[str] = field(default_factory=list)        # where Blender installed the wheels
    kkbp_module: str = ""          # KKBP's module name in the Blender that wrote the settings
    extensions: list[str] = field(default_factory=list)  # the extensions enabled there (bl_ext.<repo>.<id>)
    kkbp_version: str = ""
    blender_version: str = ""
    extension_version: str = ""
    parent_pid: int | None = None  # the driver stops when this process is gone
    keep_bundle: bool = False      # developers: set up from the Bundle Folder as it is, without extracting

    @property
    def bundle(self) -> Path:
        return Path(self.output) / BUNDLES / self.game

    @property
    def folder(self) -> Path:
        """The builds folder: settings, queue, results, state, log, plans, stage and Blender's preferences."""
        return builds_folder(self.output, self.game)

    def library(self, kind: str) -> Path:
        return library_folder(self.output, self.game, kind)

    def save(self) -> Path:
        path = self.folder / SETTINGS_FILE
        _write_json(path, asdict(self))
        return path

    @classmethod
    def load(cls, folder) -> "Settings":
        return cls(**json.loads((Path(folder) / SETTINGS_FILE).read_text(encoding="utf-8")))


@dataclass
class Item:
    """One piece of work in the queue."""
    type: str                      # "setup" or "build"
    kind: str = ""                 # a build's library: "pose" or "animation"
    keys: list[str] | None = None  # a build's assets, by key
    leaves: list[str] | None = None  # or its catalog leaves, built whole ("SFW/Standing.blend")
    apply: bool = False            # an Apply waits for it: it goes first, and is dropped with its Blender
    replace_old: bool = False      # Set Up may replace a library made before Stand-ins
    parent_pid: int = 0            # the Blender that queued it
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    created: float = field(default_factory=time.time)


def libraries_folder(output) -> Path:
    """The folder Blender has as its "KKBP Animations" asset library: every Game's libraries, and the one
    catalog file that holds their catalogs."""
    return Path(output) / LIBRARIES


def library_folder(output, game: str, kind: str) -> Path:
    return libraries_folder(output) / f"{game} {LIBRARY_NAMES[kind]}"


def other_libraries(output, game: str, kind: str) -> list[list]:
    """The other Games' libraries of `kind` in the libraries' folder that Set Up has written: [name, whether
    it has NSFW catalogs]. What a plan leaves out for them depends on these (ADR 0027)."""
    out = []
    suffix = f" {LIBRARY_NAMES[kind]}"
    folder = libraries_folder(output)
    for path in sorted(folder.glob(f"*{suffix}")) if folder.is_dir() else []:
        if path.name == f"{game}{suffix}":
            continue
        try:
            listed = json.loads((path / CATALOG_LIST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.append([path.name, any("/NSFW" in c for c in listed)])
    return out


def old_library_folder(output, game: str, kind: str) -> Path:
    """Where a library was before ADR 0026: in the output folder itself, an asset library of its own."""
    return Path(output) / f"{game} {LIBRARY_NAMES[kind]}"


def move_old_libraries(output, games) -> list[Path]:
    """Moves each library of these Games from where it was before ADR 0026 into the libraries' folder,
    unless one is there already, with the catalogs its own catalog file had as its catalog list. Its
    catalogs were "KKBP Poses/…" and "KKBP Animations/…", which were KK's; they are "KK Poses/…" and
    "KK Animations/…" now, under the same UUIDs (builder/catalogs.py). Returns the libraries moved."""
    moved = []
    for game in games:
        for kind in KINDS:
            old, new = old_library_folder(output, game, kind), library_folder(output, game, kind)
            if not (old / LIBRARY_STATE).is_file() or new.exists():
                continue
            new.parent.mkdir(parents=True, exist_ok=True)
            old.rename(new)
            cdf = new / OLD_CATALOG_FILE
            if cdf.is_file():
                before, after = f"KKBP {LIBRARY_NAMES[kind]}", f"{game} {LIBRARY_NAMES[kind]}"
                paths = []
                for line in cdf.read_text(encoding="utf-8").splitlines():
                    parts = line.split(":")
                    if len(parts) == 3 and not line.startswith("#"):
                        path = parts[1]
                        paths.append(after + path[len(before):] if path.split("/")[0] == before else path)
                _write_json(new / CATALOG_LIST, sorted(set(paths)))
                cdf.unlink()
            moved.append(new)
    return moved


def builds_folder(output, game: str) -> Path:
    return Path(output) / BUNDLES / "builds" / game


# --- the queue, for whoever adds to it ----------------------------------------------------------------

def enqueue(settings: Settings, item: Item) -> Item:
    """Saves the settings and queues the item; start() runs it."""
    settings.save()
    _write_json(settings.folder / QUEUE / f"{item.id}.json", asdict(item))
    return item


def queued(folder) -> list[Item]:
    """The queue in the order it is worked through: Apply's items first, then the oldest."""
    items = []
    for path in sorted((Path(folder) / QUEUE).glob("*.json")):
        try:
            items.append(Item(**json.loads(path.read_text(encoding="utf-8"))))
        except (OSError, ValueError, TypeError):
            continue
    return sorted(items, key=lambda i: (not i.apply, i.created))


def result(folder, item_id: str) -> dict | None:
    """A finished item's result: its status (done, failed, cancelled, dropped), what it built and what failed."""
    return _json(Path(folder) / DONE / f"{item_id}.json")


def library_stamps(folder) -> dict[str, tuple[int, int]]:
    """When each library of the builds folder `folder` last changed: its build.json's time stamp and size, which the
    driver writes after Set Up and after every library file it builds, by kind. A library without one is
    left out, and so is everything when Set Up hasn't run. Blender reads its asset libraries again when
    these change (ui/session.py)."""
    try:
        settings = Settings.load(folder)
    except (OSError, ValueError, TypeError):
        return {}
    out = {}
    for kind in KINDS:
        try:
            found = (settings.library(kind) / LIBRARY_STATE).stat()
            out[kind] = (found.st_mtime_ns, found.st_size)
        except OSError:
            continue
    return out


def cancel(folder, item_id: str | None = None):
    """Cancels one item, queued or running, or with no id everything queued and the item running."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if item_id is not None:
        (folder / QUEUE / f"{item_id}.json").unlink(missing_ok=True)
    (folder / (CANCEL_ALL if item_id is None else f"cancel-{item_id}")).write_text("", encoding="utf-8")


def running(folder) -> bool:
    """Whether a driver is working through this builds folder's queue."""
    pid = _read_pid(Path(folder) / LOCK_FILE)
    return pid is not None and alive(pid)


def start(folder, python: str) -> subprocess.Popen | None:
    """Starts a driver for the queue unless one is running; it stops when the queue is empty."""
    if running(folder):
        return None
    return subprocess.Popen([python, "-I", str(JOBS / "driver.py"), "--builds", str(folder)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **_quiet())


# --- the state of the item running ------------------------------------------------------------------

@dataclass
class Step:
    id: str
    status: str = "pending"        # pending, running, done, kept, failed, skipped, cancelled
    seconds: float = 0.0
    peak_gb: float = 0.0
    reason: str = ""


@dataclass
class State:
    status: str = "running"        # running, done, failed, cancelled, stopped
    pid: int = 0
    item: str = ""                 # the id of the item it is or was working on
    type: str = ""
    kind: str = ""
    started: float = 0.0
    finished: float = 0.0
    steps: list[Step] = field(default_factory=list)
    message: str = ""

    @classmethod
    def load(cls, folder) -> "State | None":
        try:
            data = json.loads((Path(folder) / STATE_FILE).read_text(encoding="utf-8"))
            data["steps"] = [Step(**s) for s in data["steps"]]
            return cls(**data)
        except (OSError, ValueError, TypeError, KeyError):
            return None

    def save(self, folder: Path):
        _write_json(Path(folder) / STATE_FILE, asdict(self))

    def current(self) -> Step | None:
        return next((s for s in self.steps if s.status == "running"), None)

    def progress(self) -> float:
        finished = sum(s.status not in ("pending", "running") for s in self.steps)
        return finished / len(self.steps) if self.steps else 0.0


# --- running ----------------------------------------------------------------------------------------

class Driver:
    def __init__(self, folder, *, run=memory.run_watched, extract_limits=None, build_limits=None):
        self.folder = Path(folder)
        self.run = run
        self.extract_limits = extract_limits or memory.EXTRACT.capped()
        self.build_limits = build_limits or memory.BUILD.capped()
        self.settings: Settings | None = None
        self.item: Item | None = None
        self.state = State()

    # --- the queue ---

    def serve(self) -> list[dict]:
        """Works through the queue until it is empty, or the Blender that wrote the settings is gone.
        Returns each item's result. Only one driver serves a builds folder at a time."""
        self.folder.mkdir(parents=True, exist_ok=True)
        lock = self.folder / LOCK_FILE
        if not _take_lock(lock):
            return []
        results = []
        self._log = open(self.folder / LOG_FILE, "a", encoding="utf-8")
        try:
            while True:
                self.settings = Settings.load(self.folder)
                if self._parent_gone():
                    self._say("Blender is gone: the queue waits for the next driver")
                    break
                self._drop_stale()
                if (self.folder / CANCEL_ALL).exists():
                    for item in queued(self.folder):
                        results.append(self._finish(item, {"status": "cancelled", "message": "cancelled"}))
                    (self.folder / CANCEL_ALL).unlink(missing_ok=True)
                items = queued(self.folder)
                if not items:
                    break
                results.append(self._finish(items[0], self.process(items[0])))
        finally:
            lock.unlink(missing_ok=True)
            self._log.close()
        return results

    def process(self, item: Item) -> dict:
        self.item = item
        self.state = State(pid=os.getpid(), item=item.id, type=item.type, kind=item.kind, started=time.time())
        self.state.save(self.folder)
        what = "Set Up" if item.type == "setup" else f"a Build of {LIBRARY_NAMES[item.kind].lower()}"
        self._say(f"{what} ({item.id}) of {self.settings.game}{' with NSFW' if self.settings.nsfw else ''}")
        out: dict = {}
        try:
            out = self._setup() if item.type == "setup" else self._build()
        except Exception as e:   # a bug of the driver's own: the item fails with it, and says so
            import traceback

            traceback.print_exc(file=self._log)
            self.state.status, self.state.message = "failed", f"{type(e).__name__}: {e}"
        if self.state.status == "running":
            self.state.status = "done"
        self.state.finished = time.time()
        self.state.save(self.folder)
        self._say(f"{item.id}: {self.state.status}{f': {self.state.message}' if self.state.message else ''}")
        return {"status": self.state.status, "message": self.state.message, **out}

    def _finish(self, item: Item, outcome: dict) -> dict:
        outcome = {"id": item.id, "type": item.type, "kind": item.kind, "finished": time.time(), **outcome}
        if outcome.get("status") != "stopped":   # a stopped item stays queued for the next driver
            _write_json(self.folder / DONE / f"{item.id}.json", outcome)
            (self.folder / QUEUE / f"{item.id}.json").unlink(missing_ok=True)
        (self.folder / f"cancel-{item.id}").unlink(missing_ok=True)
        return outcome

    def _drop_stale(self):
        """Apply's items of a Blender that is gone: their characters went with it."""
        for item in queued(self.folder):
            if item.apply and item.parent_pid != (self.settings.parent_pid or 0):
                self._finish(item, {"status": "dropped", "message": "the Blender that asked is gone"})

    def _parent_gone(self) -> bool:
        pid = self.settings.parent_pid
        return bool(pid) and not alive(pid)

    def stopping(self) -> str:
        if (self.folder / CANCEL_ALL).exists() or (self.item and (self.folder / f"cancel-{self.item.id}").exists()):
            return "cancelled"
        if self._parent_gone():
            return "stopped"
        return ""

    # --- Set Up ---

    def _setup(self) -> dict:
        r = self.settings
        steps = {k: Step(k) for k in ("extract", "plan:pose", "plan:animation", "stage",
                                       "library:pose", "library:animation", "finish")}
        self.state.steps = list(steps.values())
        for kind in KINDS:
            if _library_state(r.library(kind)).get("old") and not self.item.replace_old:
                return self._fail(f"{r.library(kind)} holds a library made before Stand-ins: Set Up asks before "
                                  f"replacing it")
        if r.keep_bundle and (r.bundle / "manifest.json").is_file():
            steps["extract"].status = "kept"
        elif not self._step(steps["extract"], self._worker_cmd(*self._extract_args()), self.extract_limits):
            return self._fail("the extraction failed")
        for kind in KINDS:
            if not self._plan(steps[f"plan:{kind}"], kind):
                return self._fail(f"the {kind} plan failed")
        if not self._stage(steps["stage"]):
            return self._fail("making the stage (KKBP importing the Reference Characters) failed")
        kept, reverted = {}, {}
        for kind in KINDS:
            library = r.library(kind)
            old = _library_state(library)
            if old.get("old"):
                _remove_old_library(library, old)
                old = _library_state(library)
            plan = self._read_plan(kind)
            stage = self._stage_fingerprint()
            carry = {a["key"]: {"file": old["assets"][a["key"]]["file"], "name": old["assets"][a["key"]]["name"]}
                     for a in plan["assets"]
                     if a["key"] in old["assets"] and old["assets"][a["key"]].get("motion") == _motion(stage, kind, a)}
            carry_file = self._kind_folder(kind) / "carry.json"
            _write_json(carry_file, carry)
            library.mkdir(parents=True, exist_ok=True)
            step = steps[f"library:{kind}"]
            outcome = self._step(step, self._blender_cmd("library", "--plan", str(self._plan_file(kind)),
                                                         "--library", str(library), "--carry", str(carry_file)),
                                 self.build_limits, result=True)
            if outcome is None:
                return self._fail(f"writing the {LIBRARY_NAMES[kind]} library failed")
            built = {k for f in outcome.get("files", {}).values() for k in f["built"]}
            by_key = {a["key"]: a for a in plan["assets"]}
            state = {"format": LIBRARY_FORMAT, "stage": stage,
                     "assets": {k: {"file": by_key[k]["file"], "name": by_key[k]["name"],
                                    "motion": _motion(stage, kind, by_key[k])} for k in sorted(built)}}
            _write_json(library / LIBRARY_STATE, state)
            kept[kind] = len(built)
            reverted[kind] = len(set(old["assets"]) - built)
        if not self._step(steps["finish"], self._worker_cmd("finish", "--builds", str(self.folder)),
                          self.extract_limits):
            return self._fail("writing the catalogs and the Build Reports failed")
        return {"kept": kept, "reverted": reverted}

    def _plan(self, step: Step, kind: str) -> bool:
        r = self.settings
        manifest_sha = _sha256_file(r.bundle / "manifest.json")
        fp = self._plan_fingerprint(manifest_sha, kind)
        plan_file = self._plan_file(kind)
        marker = plan_file.with_name("plan.fingerprint")
        if _read_text(marker) == fp and plan_file.is_file():
            step.status = "kept"
            return True
        marker.unlink(missing_ok=True)
        args = ["plan", "--bundle", str(r.bundle), "--kind", kind, "--out", str(plan_file)]
        args += (["--nsfw"] if r.nsfw else []) + [f"--language={x}" for x in r.languages]
        args += ["--leave-out", str(libraries_folder(r.output))] if r.leave_out else []
        if not self._step(step, self._worker_cmd(*args), self.extract_limits):
            return False
        marker.write_text(fp, encoding="utf-8")
        return True

    def _stage(self, step: Step) -> bool:
        fp = self._stage_fingerprint()
        stage_file, marker = self.folder / "stage.blend", self.folder / "stage.fingerprint"
        if _read_text(marker) == fp and stage_file.is_file():
            step.status = "kept"
            return True
        marker.unlink(missing_ok=True)
        if not self._step(step, self._blender_cmd("stage", "--bundle", str(self.settings.bundle),
                                                  "--work", str(self.folder)), self.build_limits):
            return False
        marker.write_text(fp, encoding="utf-8")
        return True

    def _plan_fingerprint(self, manifest_sha: str, kind: str) -> str:
        r = self.settings
        others = other_libraries(r.output, r.game, kind) if r.leave_out else []
        return _fingerprint(manifest_sha, kind, r.nsfw, sorted(r.languages), r.extension_version, r.leave_out,
                            others)

    def _stage_fingerprint(self) -> str:
        r = self.settings
        return _fingerprint(_sha256_file(r.bundle / "manifest.json"), r.extension_version, r.blender_version,
                            r.kkbp_version)

    # --- a Build ---

    def _build(self) -> dict:
        r, kind = self.settings, self.item.kind
        library = r.library(kind)
        state = _library_state(library)
        plan_file = self._plan_file(kind)
        if state.get("old") or not plan_file.is_file() or not (r.bundle / "manifest.json").is_file():
            return self._fail("run Set Up first")
        plan = self._read_plan(kind)
        manifest_sha = _sha256_file(r.bundle / "manifest.json")
        if _read_text(plan_file.with_name("plan.fingerprint")) != self._plan_fingerprint(manifest_sha, kind) \
                or state.get("stage") != self._stage_fingerprint():
            return self._fail("Set Up is out of date (another version, setting, Blender, or another Game's "
                              "library beside it): run Set Up again")
        stage_step = Step("stage")
        self.state.steps = [stage_step]
        if not self._stage(stage_step):
            return self._fail("making the stage (KKBP importing the Reference Characters) failed")
        stage = self._stage_fingerprint()
        wanted = set(self.item.keys or []) | {a["key"] for a in plan["assets"]
                                              if any(covers(leaf, a["leaf"]) for leaf in self.item.leaves or [])}
        todo: dict[str, list[dict]] = {}
        for a in plan["assets"]:
            if a["key"] in wanted and state["assets"].get(a["key"], {}).get("motion") != _motion(stage, kind, a):
                todo.setdefault(a["file"], []).append(a)
        steps = [(Step(f"build:{kind}:{file}"), members) for file, members in todo.items()]
        self.state.steps += [s for s, _ in steps]
        self.state.save(self.folder)
        built, failed = [], {}
        for step, members in steps:
            keys_file = self._kind_folder(kind) / "keys.json"
            _write_json(keys_file, [a["key"] for a in members])
            file = members[0]["file"]
            cmd = self._blender_cmd("build", "--bundle", str(r.bundle), "--work", str(self.folder),
                                    "--plan", str(plan_file), "--library", str(library), "--file", file,
                                    "--keys", str(keys_file))
            if self._step(step, cmd, self.build_limits):
                for a in members:
                    state["assets"][a["key"]] = {"file": file, "name": a["name"], "motion": _motion(stage, kind, a)}
                    built.append(a["key"])
                _write_json(library / LIBRARY_STATE, state)
            elif self.state.status != "running":
                break
            else:
                failed.update({a["key"]: step.reason for a in members})
        for s in self.state.steps:
            if s.status == "pending":
                s.status = "skipped"
        if failed and self.state.status == "running":
            self.state.status = "failed"
            self.state.message = f"{len(failed)} of {len(wanted)} assets weren't built; see {LOG_FILE}"
        return {"built": built, "failed": failed, "already": len(wanted) - sum(len(m) for m in todo.values())}

    # --- steps ---

    def _fail(self, message: str) -> dict:
        if self.state.status == "running":
            self.state.status, self.state.message = "failed", message
        for s in self.state.steps:
            if s.status == "pending":
                s.status = "skipped"
        return {}

    def _step(self, step: Step, cmd: list[str], limits: memory.Limits, *, result: bool = False):
        """Runs a step; whether it succeeded, or with `result`, its outcome (None if it didn't)."""
        why = self.stopping()
        if why:
            self.state.status = why
            return None if result else False
        step.status = "running"
        self.state.save(self.folder)
        self._say(f"{step.id}: started")
        result_file = self.folder / RESULT_FILE
        result_file.unlink(missing_ok=True)
        start = time.time()
        env = {**os.environ, "BLENDER_USER_CONFIG": str(self._config())} if cmd[0] == self.settings.blender else None
        code, peak, reason = self.run(cmd, limits, stop=lambda: bool(self.stopping()), notice=self._say,
                                      stdout=self._log, stderr=self._log, env=env, **_quiet())
        step.seconds, step.peak_gb = round(time.time() - start, 1), round(peak / memory.GB, 2)
        outcome = _json(result_file) or {}
        if reason == "cancelled":
            step.status = "cancelled"
            self.state.status = self.stopping() or "cancelled"
        elif code != 0:
            step.status = "failed"
            step.reason = reason or outcome.get("error") or f"exit code {code}; see {LOG_FILE}"
        else:
            step.status = "kept" if outcome.get("kept") else "done"
        self._say(f"{step.id}: {step.status}{f' ({step.reason})' if step.reason else ''} in {step.seconds:.0f} s, "
                  f"peak {step.peak_gb:.2f} GB")
        self.state.save(self.folder)
        ok = step.status in ("done", "kept")
        if result:
            return outcome if ok else None
        return ok

    def _config(self) -> Path:
        """The folder the Builder's Blender keeps its preferences in. It must exist: Blender ignores
        BLENDER_USER_CONFIG for a folder that doesn't, and would use the user's own."""
        folder = self.folder / "config"
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _kind_folder(self, kind: str) -> Path:
        folder = self.folder / kind
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _plan_file(self, kind: str) -> Path:
        return self._kind_folder(kind) / "plan.json"

    def _read_plan(self, kind: str) -> dict:
        return json.loads(self._plan_file(kind).read_text(encoding="utf-8"))

    def _extract_args(self) -> list[str]:
        r = self.settings
        nsfw = r.nsfw or _bundle_nsfw(r.bundle)   # the Bundle Folder only grows: NSFW Clips stay once there
        return ["extract", "--game-folder", r.game_folder, "--out", str(r.bundle)] + (["--nsfw"] if nsfw else [])

    def _worker_cmd(self, *args: str) -> list[str]:
        r = self.settings
        cmd = [r.python, "-I", str(JOBS / "worker.py"), "--extension", str(EXTENSION),
               "--result", str(self.folder / RESULT_FILE)]
        for s in r.site:
            cmd += ["--site", s]
        return cmd + list(args)

    def _blender_cmd(self, *args: str) -> list[str]:
        r = self.settings
        return [r.blender, "-b", "--factory-startup", "--python-exit-code", "1",
                "--python", str(JOBS / "blender_worker.py"), "--",
                "--extension", str(EXTENSION), "--kkbp", r.kkbp_module, "--result", str(self.folder / RESULT_FILE),
                *(f"--enabled={m}" for m in r.extensions), *args]

    def _say(self, text: str):
        line = f"[{time.strftime('%H:%M:%S')}] {text}"
        print(line, flush=True)
        self._log.write(line + "\n")
        self._log.flush()


# --- the libraries ----------------------------------------------------------------------------------

def _motion(stage: str, kind: str, asset: dict) -> str:
    """What a built asset's motion and thumbnail come from: its Clips, the stage it was built on, and what
    picks its outfit and camera. Its name, catalog, tags and description aren't in it: Set Up relabels."""
    blend = asset.get("blend") or {}
    return _fingerprint(stage, kind, asset["key"], asset.get("clip"), blend.get("members"), asset.get("sex"),
                        asset.get("frames"), asset.get("nsfw"), asset.get("camera"), asset.get("hand"))


def _library_state(library: Path) -> dict:
    """A library's build.json: {"format", "stage", "assets": {key: {"file", "name", "motion"}}}, empty if
    there is none, or {"old": True, ...} for a library made before Stand-ins."""
    data = _json(Path(library) / LIBRARY_STATE)
    if isinstance(data, dict) and isinstance(data.get("leaves"), dict):
        return {"old": True, "leaves": data["leaves"], "assets": {}}
    if isinstance(data, dict) and data.get("format") == LIBRARY_FORMAT and isinstance(data.get("assets"), dict):
        return data
    return {"format": LIBRARY_FORMAT, "stage": "", "assets": {}}


def _remove_old_library(library: Path, old: dict):
    """A library made before Stand-ins: its leaf files, its state and its reports."""
    for leaf in old["leaves"]:
        (library / Path(*leaf.split("/"))).unlink(missing_ok=True)
    for name in (LIBRARY_STATE, REPORT_JSON, REPORT_MD):
        (library / name).unlink(missing_ok=True)


def library_state(library) -> dict:
    """The library's build.json, as the panel reads it."""
    return _library_state(Path(library))


def _bundle_nsfw(bundle: Path) -> bool:
    try:
        return bool(json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))["options"]["nsfw"])
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _take_lock(lock: Path) -> bool:
    """The builds folder's lock, held by this process: taken if no live driver holds it."""
    for _ in range(2):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            pid = _read_pid(lock)
            if pid is not None and alive(pid) and pid != os.getpid():
                return False
            lock.unlink(missing_ok=True)   # a driver that died without letting go
            continue
        with os.fdopen(fd, "w") as f:
            f.write(str(os.getpid()))
        return True
    return False


def _read_pid(path: Path) -> int | None:
    try:
        return int(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def _fingerprint(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def _json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


# --- estimates --------------------------------------------------------------------------------------

# Measured on KK with Blender 5.2.2 (docs/release/v0.1.md): the seconds building one asset takes, and
# those every library file a Build writes adds (a background Blender starting, opening the stage, saving);
# and the disk a built asset takes in its compressed file (the full KK Builds with NSFW of 2026-12-12:
# 0.25 GB for 4,264 Poses, 1.57 GB for 4,293 Animations).
SECONDS_PER_ASSET = {"pose": 1.8, "animation": 6.0}
SECONDS_PER_FILE = 4.0
GB_PER_ASSET = {"pose": 0.00006, "animation": 0.00037}


def covers(leaf: str, asset_leaf: str) -> bool:
    """Whether a Build of the catalog leaf `leaf` builds an asset of `asset_leaf`: its own, and a Posture's
    covers its sub-catalogs (ADR 0025), so SFW/Standing.blend is all of Standing."""
    return asset_leaf == leaf or asset_leaf.startswith(leaf.removesuffix(".blend") + "/")


def leaf_counts(plan: dict, library: dict) -> dict[str, tuple[int, int, int]]:
    """For each catalog leaf of a plan: (its assets, those built, the files a Build of the rest writes)."""
    built = set(library.get("assets", {}))
    out: dict[str, list] = {}
    for a in plan["assets"]:
        c = out.setdefault(a["leaf"], [0, 0, set()])
        c[0] += 1
        if a["key"] in built:
            c[1] += 1
        else:
            c[2].add(a.get("file", a["leaf"]))
    return {leaf: (n, b, len(files)) for leaf, (n, b, files) in out.items()}


def leaf_total(counts: dict[str, tuple[int, int, int]], leaf: str) -> tuple[int, int, int]:
    """leaf_counts summed over every leaf a Build of `leaf` builds (covers)."""
    parts = [c for asset_leaf, c in counts.items() if covers(leaf, asset_leaf)]
    return sum(c[0] for c in parts), sum(c[1] for c in parts), sum(c[2] for c in parts)


def estimate(kind: str, assets: int, files: int) -> tuple[float, float]:
    """(seconds, GB of disk) building `assets` assets in `files` library files takes, roughly."""
    if not assets:
        return 0.0, 0.0
    return assets * SECONDS_PER_ASSET[kind] + files * SECONDS_PER_FILE, assets * GB_PER_ASSET[kind]


# --- the platform ---------------------------------------------------------------------------------

def alive(pid: int) -> bool:
    if not pid:
        return False
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.OpenProcess.restype = ctypes.c_void_p
        handle = kernel32.OpenProcess(0x00100000, False, pid)   # SYNCHRONIZE
        if not handle:
            return False
        try:
            kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            return kernel32.WaitForSingleObject(ctypes.c_void_p(handle), 0) == 0x102   # WAIT_TIMEOUT
        finally:
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel32.CloseHandle(ctypes.c_void_p(handle))
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _quiet() -> dict:
    """On Windows, a step's process opens no console window."""
    return {"creationflags": 0x08000000} if sys.platform == "win32" else {}   # CREATE_NO_WINDOW


def _write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".partial")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(path)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="kkbp-animations driver", description="Works through a Game's queue.")
    parser.add_argument("--builds", required=True, help="the Game's builds folder, Clip Bundles/builds/<Game>")
    args = parser.parse_args(argv)
    results = Driver(args.builds).serve()
    return 0 if all(r.get("status") == "done" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
