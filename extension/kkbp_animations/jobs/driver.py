"""Runs a Build outside Blender's process, a step at a time, each step in a process of its own under the
memory watchdog (D21):

    extract          on Blender's own Python (worker.py): the game install into the Bundle Folder
    plan             on Blender's own Python: every asset, its name, catalog and tags (builder/plan.py)
    stage            in `blender -b` (blender_worker.py): KKBP imports the Reference Characters
    part:<leaf>:<k>  in `blender -b`: at most PART_SIZE assets of one catalog leaf, into a part file
    join:<leaf>      in `blender -b`: the leaf's parts joined into its one .blend in the library
    finish           on Blender's own Python: the catalogs and the Build Report

A Build makes the catalog leaves its request ticks (all by default). A leaf already in the library that
isn't ticked, or that this plan doesn't have (an NSFW leaf on an SFW Build), stays as it is until the
user deletes its file; the catalog file lists every leaf the library holds.

    <python> -I driver.py --request <file>

The request (Request, as JSON) says what to build; the N-panel writes it, and anyone can. The driver
keeps the Build's request, state (`build-state.json`, written after every change), log and work files
in its builds folder, `Clip Bundles/builds/<Game>/<kind>/`. It stops between polls when `cancel`
appears there, or when the process that started it (Blender) is gone. A part or join that fails leaves
its leaf out, and the Build carries on; the Build Report lists it. Running the same request again
resumes: a fresh Bundle Folder, the plan, the stage, finished parts and unchanged leaves are kept.

Every Blender the driver starts reads and writes its preferences in the builds folder
(BLENDER_USER_CONFIG), never in the user's profile, so nothing it does can change their settings.

Imports only the standard library.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

if __package__ in (None, ""):   # run as a script: the extension's folder is two up
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
    from kkbp_animations.jobs import memory
else:
    from . import memory

BUNDLES = "Clip Bundles"
LIBRARY_NAMES = {"pose": "Poses", "animation": "Animations"}
STATE_FILE, REQUEST_FILE, LOG_FILE, CANCEL_FILE = "build-state.json", "build-request.json", "build.log", "cancel"
RESULT_FILE = "step-result.json"
LIBRARY_STATE = "build.json"         # in the library: what each leaf was built from
REPORT_JSON, REPORT_MD = "build-report.json", "build-report.md"
PART_SIZE = 100                      # assets per part: what a cancel or a failure loses at most
JOBS = Path(__file__).resolve().parent
EXTENSION = JOBS.parent.parent       # the folder holding the kkbp_animations package


@dataclass
class Request:
    game: str                      # the Game's id, as detect() found it
    game_folder: str
    output: str                    # holds the library, "<Game> Poses" or "<Game> Animations", and "Clip Bundles"
    kind: str                      # "pose" or "animation"
    blender: str                   # the Blender binary that runs the Builder's steps
    python: str                    # Blender's own Python, which runs the Extractor and the plan
    nsfw: bool = False
    languages: list[str] = field(default_factory=list)   # tag languages besides English
    site: list[str] = field(default_factory=list)        # where Blender installed the wheels
    kkbp_module: str = ""          # KKBP's module name in the Blender that made the request
    kkbp_version: str = ""
    blender_version: str = ""
    extension_version: str = ""
    leaves: list[str] | None = None  # the catalog leaves to build (library-relative .blend paths); None: all
    parent_pid: int | None = None  # the Build stops when this process is gone
    keep_bundle: bool = False      # developers: build from the Bundle Folder as it is, without extracting

    @property
    def bundle(self) -> Path:
        return Path(self.output) / BUNDLES / self.game

    @property
    def folder(self) -> Path:
        """The Build's own folder: its request, state, log, plan, stage, parts and Blender's preferences."""
        return Path(self.output) / BUNDLES / "builds" / self.game / self.kind

    @property
    def library(self) -> Path:
        return library_folder(self.output, self.game, self.kind)

    def save(self) -> Path:
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / REQUEST_FILE
        _write_json(path, asdict(self))
        return path

    @classmethod
    def load(cls, path) -> "Request":
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))


def library_folder(output, game: str, kind: str) -> Path:
    return Path(output) / f"{game} {LIBRARY_NAMES[kind]}"


def build_folder(output, game: str, kind: str) -> Path:
    return Path(output) / BUNDLES / "builds" / game / kind


@dataclass
class Step:
    id: str
    status: str = "pending"        # pending, running, done, kept, failed, skipped, cancelled
    seconds: float = 0.0
    peak_gb: float = 0.0
    reason: str = ""

    @property
    def leaf(self) -> str | None:
        kind, _, rest = self.id.partition(":")
        if kind == "part":
            return rest.rpartition(":")[0]
        return rest if kind in ("join", "leaf") else None


@dataclass
class State:
    status: str = "running"        # running, done, failed, cancelled, stopped
    pid: int = 0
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

    def not_built(self) -> dict[str, str]:
        """Leaf -> why it wasn't built."""
        out = {}
        for s in self.steps:
            if s.leaf and s.status in ("failed", "skipped") and s.leaf not in out:
                out[s.leaf] = s.reason or s.status
        return out


def is_running(folder) -> bool:
    """Whether a Build is running in this builds folder, by a driver that is still alive."""
    state = State.load(folder)
    return bool(state and state.status == "running" and alive(state.pid))


def cancel(folder):
    Path(folder).mkdir(parents=True, exist_ok=True)
    Path(folder, CANCEL_FILE).write_text("", encoding="utf-8")


# --- running ----------------------------------------------------------------------------------------

class Driver:
    def __init__(self, request: Request, *, run=memory.run_watched, extract_limits=None, build_limits=None):
        self.request = request
        self.folder = request.folder
        self.run = run
        self.extract_limits = extract_limits or memory.EXTRACT.capped()
        self.build_limits = build_limits or memory.BUILD.capped()
        self.state = State(pid=os.getpid(), started=time.time(),
                           steps=[Step("extract"), Step("plan"), Step("stage"), Step("finish")])

    def stopping(self) -> str:
        if (self.folder / CANCEL_FILE).exists():
            return "cancelled"
        if self.request.parent_pid and not alive(self.request.parent_pid):
            return "stopped"
        return ""

    def build(self) -> State:
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / CANCEL_FILE).unlink(missing_ok=True)
        self.state.save(self.folder)
        log = open(self.folder / LOG_FILE, "a", encoding="utf-8")
        try:
            self._log = log
            r = self.request
            self._say(f"Build of a {r.game} {LIBRARY_NAMES[r.kind][:-1]} Library{' with NSFW' if r.nsfw else ''} "
                      f"into {r.library}")
            self._steps()
        except Exception as e:   # a bug of the driver's own: the Build fails with it, and says so
            import traceback

            traceback.print_exc(file=log)
            self.state.status, self.state.message = "failed", f"{type(e).__name__}: {e}"
        finally:
            self.state.finished = time.time()
            self.state.save(self.folder)
            self._say(f"Build {self.state.status}{f': {self.state.message}' if self.state.message else ''}")
            log.close()
        return self.state

    def _steps(self):
        r = self.request
        by_id = {s.id: s for s in self.state.steps}
        # --- the Bundle Folder ------------------------------------------------------------------------
        if r.keep_bundle and (r.bundle / "manifest.json").is_file():
            by_id["extract"].status = "kept"
        elif not self._step(by_id["extract"], self._worker_cmd("extract", *self._extract_args()), self.extract_limits):
            return self._fail("the extraction failed")
        manifest_sha = _sha256_file(r.bundle / "manifest.json")
        # --- the plan ---------------------------------------------------------------------------------
        plan_fp = _fingerprint(manifest_sha, r.kind, r.nsfw, sorted(r.languages), r.extension_version)
        plan_file = self.folder / "plan.json"
        if _read_text(self.folder / "plan.fingerprint") == plan_fp and plan_file.is_file():
            by_id["plan"].status = "kept"
        else:
            (self.folder / "plan.fingerprint").unlink(missing_ok=True)
            args = ["plan", "--bundle", str(r.bundle), "--kind", r.kind, "--out", str(plan_file)]
            args += (["--nsfw"] if r.nsfw else []) + [f"--language={x}" for x in r.languages]
            if not self._step(by_id["plan"], self._worker_cmd(*args), self.extract_limits):
                return self._fail("the plan failed")
            (self.folder / "plan.fingerprint").write_text(plan_fp, encoding="utf-8")
        planned = _leaves(json.loads(plan_file.read_text(encoding="utf-8")))
        leaves = {k: v for k, v in planned.items() if r.leaves is None or k in r.leaves}
        # --- the stage --------------------------------------------------------------------------------
        stage_fp = _fingerprint(manifest_sha, r.extension_version, r.blender_version, r.kkbp_version)
        stage_file = self.folder / "stage.blend"
        if _read_text(self.folder / "stage.fingerprint") == stage_fp and stage_file.is_file():
            by_id["stage"].status = "kept"
        else:
            (self.folder / "stage.fingerprint").unlink(missing_ok=True)
            if not self._step(by_id["stage"], self._blender_cmd("stage", "--bundle", str(r.bundle),
                                                                "--work", str(self.folder)), self.build_limits):
                return self._fail("making the stage (KKBP importing the Reference Characters) failed")
            (self.folder / "stage.fingerprint").write_text(stage_fp, encoding="utf-8")
        # --- the leaves -------------------------------------------------------------------------------
        library_state = _library_state(r.library)
        work = {}
        for leaf, assets in leaves.items():
            fp = _fingerprint(stage_fp, r.kind, assets)
            work[leaf] = fp
            built = library_state["leaves"].get(leaf)
            if built and built["fingerprint"] == fp and (r.library / Path(*leaf.split("/"))).is_file():
                self._insert(Step(f"leaf:{leaf}", status="kept"))
                continue
            n = max(1, math.ceil(len(assets) / PART_SIZE))
            for k in range(n):
                self._insert(Step(f"part:{leaf}:{k + 1}/{n}"))
            self._insert(Step(f"join:{leaf}"))
        self.state.save(self.folder)
        for leaf, assets in leaves.items():
            if not self._leaf(leaf, len(assets), work[leaf], library_state):
                if self.state.status != "running":
                    return
        # Leaves this Build didn't make stay as they are; one whose file the user deleted is forgotten.
        for leaf in sorted(set(library_state["leaves"]) - set(leaves)):
            if not (r.library / Path(*leaf.split("/"))).is_file():
                del library_state["leaves"][leaf]
        _write_json(r.library / LIBRARY_STATE, library_state)
        # --- the catalogs and the report --------------------------------------------------------------
        self.state.save(self.folder)
        if not self._step(by_id["finish"], self._worker_cmd("finish", "--request", str(self.folder / REQUEST_FILE)),
                          self.extract_limits):
            return self._fail("writing the catalogs and the Build Report failed")
        not_built = self.state.not_built()
        self.state.status = "done"
        if not_built:
            self.state.message = f"{len(not_built)} of {len(leaves)} catalog leaves not built"
        elif not leaves:
            self.state.message = "no catalog leaf was ticked that this library has"

    def _leaf(self, leaf: str, count: int, fp: str, library_state: dict) -> bool:
        r = self.request
        steps = [s for s in self.state.steps if s.leaf == leaf]
        if steps[0].status == "kept":
            return True
        parts_dir = self.folder / "parts" / fp[:16]
        parts = []
        for k, step in enumerate(s for s in steps if s.id.startswith("part:")):
            start, stop = k * PART_SIZE, min(count, (k + 1) * PART_SIZE)
            part = parts_dir / f"part-{k + 1}.blend"
            parts.append(part)
            if part.is_file() and part.with_suffix(".json").is_file():
                step.status = "kept"
                continue
            cmd = self._blender_cmd("part", "--bundle", str(r.bundle), "--work", str(self.folder),
                                    "--plan", str(self.folder / "plan.json"), "--leaf", leaf,
                                    "--start", str(start), "--stop", str(stop), "--out", str(part))
            if not self._step(step, cmd, self.build_limits):
                if step.status == "failed":   # a cancelled Build keeps the leaf's last version until Resume
                    for later in steps:
                        if later.status == "pending":
                            later.status, later.reason = "skipped", f"{step.id} failed"
                    self._forget_leaf(leaf, library_state)
                return False
        target = r.library / Path(*leaf.split("/"))
        join = steps[-1]
        if not self._step(join, self._blender_cmd("join", "--out", str(target), "--parts", *map(str, parts)),
                          self.build_limits):
            if join.status == "failed":
                self._forget_leaf(leaf, library_state)
            return False
        library_state["leaves"][leaf] = {"fingerprint": fp, "assets": count}
        _write_json(r.library / LIBRARY_STATE, library_state)
        shutil.rmtree(parts_dir, ignore_errors=True)
        return True

    def _forget_leaf(self, leaf: str, library_state: dict):
        """A leaf that couldn't be built leaves the library: an older version of it would be out of date."""
        library_state["leaves"].pop(leaf, None)
        (self.request.library / Path(*leaf.split("/"))).unlink(missing_ok=True)
        _write_json(self.request.library / LIBRARY_STATE, library_state)

    def _insert(self, step: Step):
        self.state.steps.insert(len(self.state.steps) - 1, step)   # before finish

    def _fail(self, message: str):
        if self.state.status == "running":
            self.state.status, self.state.message = "failed", message
        for s in self.state.steps:
            if s.status == "pending":
                s.status = "skipped"

    def _step(self, step: Step, cmd: list[str], limits: memory.Limits) -> bool:
        why = self.stopping()
        if why:
            self.state.status = why
            return False
        step.status = "running"
        self.state.save(self.folder)
        self._say(f"{step.id}: started")
        result_file = self.folder / RESULT_FILE
        result_file.unlink(missing_ok=True)
        start = time.time()
        env = {**os.environ, "BLENDER_USER_CONFIG": str(self._config())} if cmd[0] == self.request.blender else None
        code, peak, reason = self.run(cmd, limits, stop=lambda: bool(self.stopping()), notice=self._say,
                                      stdout=self._log, stderr=self._log, env=env, **_quiet())
        step.seconds, step.peak_gb = round(time.time() - start, 1), round(peak / memory.GB, 2)
        outcome = {}
        if result_file.is_file():
            try:
                outcome = json.loads(result_file.read_text(encoding="utf-8"))
            except ValueError:
                outcome = {}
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
        return step.status in ("done", "kept")

    def _config(self) -> Path:
        """The folder the Builder's Blender keeps its preferences in. It must exist: Blender ignores
        BLENDER_USER_CONFIG for a folder that doesn't, and would use the user's own."""
        folder = self.folder / "config"
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _extract_args(self) -> list[str]:
        r = self.request
        nsfw = r.nsfw or _bundle_nsfw(r.bundle)   # the Bundle Folder only grows: NSFW Clips stay once there
        return ["extract", "--game-folder", r.game_folder, "--out", str(r.bundle)] + (["--nsfw"] if nsfw else [])

    def _worker_cmd(self, *args: str) -> list[str]:
        r = self.request
        cmd = [r.python, "-I", str(JOBS / "worker.py"), "--extension", str(EXTENSION),
               "--result", str(self.folder / RESULT_FILE)]
        for s in r.site:
            cmd += ["--site", s]
        return cmd + list(args)

    def _blender_cmd(self, *args: str) -> list[str]:
        r = self.request
        return [r.blender, "-b", "--factory-startup", "--python-exit-code", "1",
                "--python", str(JOBS / "blender_worker.py"), "--",
                "--extension", str(EXTENSION), "--kkbp", r.kkbp_module, "--result", str(self.folder / RESULT_FILE),
                *args]

    def _say(self, text: str):
        line = f"[{time.strftime('%H:%M:%S')}] {text}"
        print(line, flush=True)
        self._log.write(line + "\n")
        self._log.flush()


def _leaves(plan: dict) -> dict[str, list]:
    """Library-relative .blend path -> its assets as the plan has them, in plan order."""
    out: dict[str, list] = {}
    for a in plan["assets"]:
        out.setdefault(a["leaf"], []).append(a)
    return out


def _library_state(library: Path) -> dict:
    try:
        data = json.loads((library / LIBRARY_STATE).read_text(encoding="utf-8"))
        if isinstance(data.get("leaves"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"leaves": {}}


def _bundle_nsfw(bundle: Path) -> bool:
    try:
        return bool(json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))["options"]["nsfw"])
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _fingerprint(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


# --- estimates --------------------------------------------------------------------------------------

# Measured on full KK Builds with NSFW, on Blender 5.2.2 (docs/release/v0.1.md): for each catalog leaf, its
# assets and the seconds its parts and join took; for each Game and NSFW setting, the seconds of the steps
# every Build has (extraction, plan, stage) and the gigabytes of the Bundle Folder; and the gigabytes of
# library per asset of each kind. Filled in from the full Builds; a leaf not listed has no estimate.
LEAVES: dict[tuple[str, str], dict[str, tuple[int, float]]] = {}
FIXED: dict[tuple[str, bool], tuple[float, float]] = {}       # (seconds, Bundle Folder GB)
GB_PER_ASSET: dict[tuple[str, str], float] = {}


def leaf_estimate(game: str, kind: str, leaf: str) -> tuple[int, float] | None:
    """(assets, seconds) a catalog leaf takes, or None where it hasn't been measured."""
    return LEAVES.get((game, kind), {}).get(leaf)


def estimate(game: str, kind: str, nsfw: bool, leaves) -> tuple[float | None, float | None]:
    """(minutes, GB of disk) a first Build of these leaves takes, roughly, or None where it hasn't been
    measured."""
    fixed = FIXED.get((game, nsfw))
    each = [leaf_estimate(game, kind, leaf) for leaf in leaves]
    if fixed is None or not each or any(e is None for e in each) or (game, kind) not in GB_PER_ASSET:
        return None, None
    seconds = fixed[0] + sum(s for _, s in each)
    return seconds / 60, fixed[1] + GB_PER_ASSET[(game, kind)] * sum(n for n, _ in each)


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
    parser = argparse.ArgumentParser(prog="kkbp-animations build", description="Runs a Build from a request file.")
    parser.add_argument("--request", required=True, help="a build-request.json (Request)")
    args = parser.parse_args(argv)
    request = Request.load(args.request)
    if is_running(request.folder) and State.load(request.folder).pid != os.getpid():
        print(f"A Build is already running in {request.folder}")
        return 2
    state = Driver(request).build()
    return 0 if state.status == "done" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
