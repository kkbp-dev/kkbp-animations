"""Checks this platform's zip as a user gets it, on each Blender build, one at a time (D25, Phase 6).

Usage (any Python 3.11 or later; run it in the background, it takes a while):

    python3 tools/product_check.py                       # min then latest, both kinds
    python3 tools/product_check.py --blender min --kind pose --no-package --no-extract
    python3 tools/product_check.py --game KKS                # KKS, and KKS beside KK's library

For each Blender build, in a throwaway profile under tests/.work/product/<build>/ (never your own):

1. KKBP (a copy of ../kkbp/importer/kkbp, with its Pillow), this platform's zip from dist/ and a bystander
   extension with a wheel of its own are installed. After every run of the driver, the shared wheels
   folder still holds this extension's wheels and the bystander's: the Builder's Blender must not
   remove them (kkbp-dev/kkbp-animations#3).
2. In that Blender: no dependency problem, UnityPy not loaded, the N-panel registered, no catalog ticked by
   default, and a Set Up queued by the panel's own code, on the Golden Clips' Bundle Folder
   (golden/<Game>/golden) copied into the output. The driver runs it as the panel starts it: both libraries
   hold every planned asset as a Stand-in with a drawn thumbnail, and the profile's userpref.blend is byte
   for byte the same afterwards.
3. Apply on a Stand-in: the Stand-in is refused as an asset, a Build of it is queued and run by a driver
   that Blender starts, and the built asset applies.
4. A Build of every catalog of both kinds: the libraries match the Golden library snapshot, their keyed
   values the developer build's (tools/build_golden.py) within its tolerance. Set Up again keeps every
   built asset and makes nothing again.
5. The libraries' folder is added to the asset libraries as KKBP Animations (an entry of that name pointing
   elsewhere stays), a
   Pose and an Animation are applied to a Reference Character, and with KKBP turned off the panel says so.
6. For a Game other than KK: KK's Golden Clips set up with NSFW, then the Game's, in one output with "Leave
   Out What Other Games Have" on (ADR 0027): every catalog of the catalog file is under the one root
   catalog, both Games' libraries are in it, and the Game's libraries leave out assets for KK, the rest
   Stand-ins with drawn thumbnails.
7. Unless --no-extract: Set Up on the Game's whole install with NSFW, timed, then a Build of the Hands catalog
   of the Pose Library: the installed Extractor on the shipped wheels and Clip Listing, a Bundle Folder
   that passes the deep check, and only the Hands files built.

With --full (after every build's checks, on the first Blender build): full Builds with NSFW, both
libraries of the whole-install Set Up built whole, from the installed extension in the same throwaway
profile, into tests/.work/product/full/ (game content, ignored by git). Each step's time and peak memory,
and the disk, go to full.json there, for the release checklist and the driver's estimates. Hours long.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "extension"))

import build_golden  # noqa: E402
import build_library  # noqa: E402
from kkbp_animations import VERSION  # noqa: E402
from kkbp_animations.deps import PINS  # noqa: E402
from kkbp_animations.jobs.memory import BUILD, EXTRACT, run_watched  # noqa: E402

WORK = REPO / "tests" / ".work" / "product"   # under home: the snap can't see /tmp
PROBE = REPO / "tools" / "blender" / "product_probe.py"
KKBP = REPO.parent / "kkbp" / "importer" / "kkbp"
GAMES = {"KK": REPO.parent / "games" / "Koikatsu", "KKS": REPO.parent / "games" / "Koikatsu Sunshine"}
BYSTANDER = "kkbp_check_bystander"   # an extension, and its wheel's distribution, that isn't ours
PLATFORM = {"linux": "linux_x64", "win32": "windows_x64", "darwin": "macos_arm64"}[sys.platform]


def main(argv) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--game", default="KK", choices=sorted(GAMES))
    parser.add_argument("--blender", action="append", choices=sorted(build_library.BLENDERS))
    parser.add_argument("--kind", action="append", choices=("pose", "animation"))
    parser.add_argument("--no-package", action="store_true", help="use the zip already in dist/")
    parser.add_argument("--no-extract", action="store_true", help="leave out the full SFW extraction")
    parser.add_argument("--full", action="store_true", help="then full Builds with NSFW (hours)")
    args = parser.parse_args(argv)
    game = args.game
    needed = {game, "KK"}   # KK's Golden Clips too, to set up beside it
    for g in sorted(needed):
        if not (golden_of(g) / "manifest.json").is_file():
            print(f"{golden_of(g)} has no Golden Clips: run tools/golden.py first")
            return 1
    if not args.no_package and subprocess.run([sys.executable, str(REPO / "tools" / "package.py"), "--offline"]).returncode:
        print("packaging failed (run tools/package.py without --offline once to download the wheels)")
        return 1
    zip_path = REPO / "dist" / f"kkbp_animations-{VERSION}-{PLATFORM}.zip"
    failures = []
    builds = args.blender or ["min", "latest"]
    # each build's check has its own output: both libraries, one Bundle Folder
    for build in builds:   # one Blender at a time
        failures += [f"{build}: {f}" for f in check(build, zip_path, game, args.kind or ["pose", "animation"],
                                                    extract=not args.no_extract)]
    if args.full:   # after every build's checks, in the first build's profile
        failures += [f"{builds[0]} full: {f}" for f in full(builds[0], game)]
    print("\n" + ("PASSED" if not failures else "FAILED:\n  " + "\n  ".join(failures)))
    return 1 if failures else 0


def golden_of(game: str) -> Path:
    return REPO / "golden" / game / "golden"


def library_name(game: str, kind: str) -> str:
    return f"{game} {'Poses' if kind == 'pose' else 'Animations'}"


def check(build: str, zip_path: Path, game: str, kinds: list[str], *, extract: bool) -> list[str]:
    blender = str(build_library.BLENDERS[build])
    work = WORK / build
    shutil.rmtree(work, ignore_errors=True)
    profile, out = work / "profile", work / "out"
    # Every process, the driver's too, runs as a Blender started with this profile would: never the user's.
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("BLENDER_USER")},
           "BLENDER_USER_RESOURCES": str(profile)}
    fails = []
    say = lambda text: print(f"[{build}] {text}", flush=True)

    def blender_run(*cmd, name):
        log = work / f"{name}.log"
        with open(log, "w") as f:
            code, _, reason = run_watched([blender, *cmd], BUILD, env=env, stdout=f, stderr=f)
        if code:
            raise RuntimeError(f"{name} failed ({reason or code}); see {log}")

    def probe(name, command, *probe_args) -> dict:
        result = work / f"{name}.json"
        try:
            blender_run("-b", "--python-exit-code", "1", "--python", str(PROBE), "--", str(result), command,
                        *probe_args, name=name)
        except RuntimeError as e:
            detail = json.loads(result.read_text()).get("error", "") if result.is_file() else ""
            raise RuntimeError(f"{e}\n{detail}") from None
        return json.loads(result.read_text(encoding="utf-8"))

    # 1. KKBP and the zip in a throwaway profile
    shutil.copytree(KKBP, profile / "extensions" / "user_default" / "kkbp",
                    ignore=shutil.ignore_patterns("__pycache__", "wheels"))
    wheel = build_library.pillow_wheel()
    blender_run("-b", "--python-exit-code", "1", "--python-expr",
                "import addon_utils, importlib, bpy\n"
                "addon_utils.enable('bl_ext.user_default.kkbp', default_set=True)\n"
                "p = importlib.import_module('bl_ext.user_default.kkbp.pillow')\n"
                f"p.available() or (p.use_wheel({str(wheel)!r}), p.install_from_manifest())\n"
                "bpy.ops.wm.save_userpref()", name="kkbp")
    blender_run("--command", "extension", "install-file", "--repo", "user_default", "--enable", str(zip_path),
                name="install")
    blender_run("--command", "extension", "install-file", "--repo", "user_default", "--enable",
                str(bystander(work)), name="bystander")
    say(f"installed {zip_path.name} and KKBP into {profile}")

    # 2. Set Up from the panel's code, on the Golden Clips
    bundle = out / "Clip Bundles" / game
    shutil.copytree(golden_of(game), bundle)
    r = probe("setup", "setup", str(GAMES[game]), str(out), "1", "1", *build_golden.LANGUAGES)
    if r["problems"] or r["kkbp_problem"] or r["unitypy_loaded"] or not r["panel"] or r["leaves_by_default"]:
        fails.append(f"in Blender: problems {r['problems']}, KKBP {r['kkbp_problem']}, UnityPy loaded "
                     f"{r['unitypy_loaded']}, panel {r['panel']}, ticked by default {r['leaves_by_default']}")
    say(f"Set Up queued; KKBP {r['kkbp_module']} {r['kkbp_version']}")
    builds = Path(r["builds"])
    prefs = profile / "config" / "userpref.blend"
    before = _sha(prefs)
    outcome, seconds = drive(r, builds, env, r["item"])
    say(f"Set Up {outcome['status']} in {seconds:.0f} s")
    if outcome["status"] != "done":
        return fails + [f"Set Up {outcome['status']}: {outcome.get('message')}"]
    libraries = {k: out / "KKBP Animations" / library_name(game, k) for k in ("pose", "animation")}
    for kind, library in libraries.items():
        got = summarize(build, library, work, f"{kind}-stand-ins", env)
        assets = [a for f in got["files"].values() for a in f["assets"].values()]
        planned = len(json.loads((builds / kind / "plan.json").read_text(encoding="utf-8"))["assets"])
        bad = [a for a in assets if not a["meta"].get("stand_in") or not a["preview_drawn"]
               or "not built" not in a["tags"]]
        say(f"{kind}: {len(assets)} Stand-ins of {planned} planned, {len(bad)} without the mark, tag or thumbnail")
        if len(assets) != planned or bad:
            fails.append(f"{kind}: after Set Up {len(assets)} Stand-ins of {planned}; {len(bad)} unmarked")
    if _sha(prefs) != before:
        fails.append("Set Up changed the profile's userpref.blend")
    # 3. Apply on a Stand-in
    a = probe("apply-stand-in", "apply-stand-in", str(bundle), str(out))
    say(f"Apply on the Stand-in {a['asset']}: built in {a['seconds']} s, then applied as {a['action']}")
    if not a["refused_as_stand_in"] or not ok_applied(a):
        fails.append(f"Apply on a Stand-in: {a}")
    # 4. every catalog built, compared with the snapshot; Set Up again keeps them
    for kind in kinds:
        item = enqueue(r, builds, {"type": "build", "kind": kind, "leaves": _leaves(builds, kind)})
        outcome, seconds = drive(r, builds, env, item)
        say(f"{kind}: every catalog built: {outcome['status']} in {seconds:.0f} s, {len(outcome.get('built', []))} "
            f"assets")
        if outcome["status"] != "done":
            fails.append(f"{kind}: the Build {outcome['status']}: {outcome.get('message')}")
            continue
        fails += [f"{kind}: {d}" for d in compare(build, game, kind, libraries[kind], work, env)]
    item = enqueue(r, builds, {"type": "setup"})
    outcome, seconds = drive(r, builds, env, item)
    state = json.loads((builds / "state.json").read_text(encoding="utf-8"))
    redone = [st["id"] for st in state["steps"] if st["status"] != "kept" and not st["id"].startswith(("library:",
                                                                                                       "finish"))]
    say(f"Set Up again: {outcome['status']} in {seconds:.0f} s, kept {outcome.get('kept')}, made again: "
        f"{redone or 'nothing'}")
    built = {k: len(json.loads((builds / k / "plan.json").read_text(encoding="utf-8"))["assets"]) for k in kinds}
    if outcome["status"] != "done" or redone or any(outcome.get("kept", {}).get(k) != n for k, n in built.items()):
        fails.append(f"Set Up again made {redone} again and kept {outcome.get('kept')} of {built}")
    # 5. the asset libraries, Apply on built assets, KKBP off
    root = libraries[kinds[0]].parent
    reg = probe("register", "register", str(root))
    if reg["entries"].get("KKBP Animations 2") != str(root) or reg["entries"].get("KKBP Animations") != str(root.parent):
        fails.append(f"registering gave {reg['entries']}")
    say(reg["said"])
    applied = probe("apply", "apply", str(bundle), *(str(libraries[k]) for k in kinds))
    for name, a in applied.items():
        if not ok_applied(a):
            fails.append(f"Apply from {name}: {a}")
    say(f"applied {', '.join(f'{v['asset']} ({k})' for k, v in applied.items() if k != 'ok')}")
    off = probe("kkbp-off", "kkbp-off")
    if not off["problem"] or off["build_possible"]:
        fails.append(f"without KKBP: {off}")
    say(f"without KKBP the panel says: {off['problem']}")
    # 6. beside KK's library, leaving out what it has
    if game != "KK":
        fails += together(build, work, game, builds, probe, say, env)
    # 7. the installed Extractor on the shipped wheels and Clip Listing
    if extract:
        fails += extraction(work, game, probe, say, env)
    return fails


def together(build: str, work: Path, game: str, alone: Path, probe, say, env: dict) -> list[str]:
    """KK's Golden Clips set up with NSFW, then the Game's, in one output with leave-out on (ADR 0027). `alone`:
    the builds folder of the Game's Set Up by itself."""
    output, fails = work / "together", []
    for g in ("KK", game):
        shutil.copytree(golden_of(g), output / "Clip Bundles" / g)
        r = probe(f"setup-together-{g}", "setup", str(GAMES[g]), str(output), "1", "1", *build_golden.LANGUAGES)
        outcome, seconds = drive(r, Path(r["builds"]), env, r["item"])
        say(f"beside KK: {g} Set Up {outcome['status']} in {seconds:.0f} s")
        if outcome["status"] != "done":
            return [f"beside KK: {g} Set Up {outcome['status']}: {outcome.get('message')}"]
    builds = Path(r["builds"])
    root = output / "KKBP Animations"
    for kind in ("pose", "animation"):
        p = json.loads((builds / kind / "plan.json").read_text(encoding="utf-8"))
        left = p["counts"]["left_out"]
        problem = left_out_problem(json.loads((alone / kind / "plan.json").read_text(encoding="utf-8")), p)
        library = root / library_name(game, kind)
        got = summarize(build, library, work, f"together-{kind}", env)
        assets = [a for f in got["files"].values() for a in f["assets"].values()]
        bad = [a for a in assets if not a["meta"].get("stand_in") or not a["preview_drawn"]]
        say(f"beside KK: {kind}: {len(assets)} Stand-ins, {left['assets']} left out for {left['for']} with their "
            f"Hand Shapes; {len(bad)} without the mark or thumbnail")
        if left["for"] != ["KK"] or not left["assets"] or len(assets) != len(p["assets"]) or bad or problem:
            fails.append(f"beside KK: {kind}: {len(assets)} Stand-ins of {len(p['assets'])} planned, {len(bad)} "
                         f"unmarked, left out {left}; {problem}")
    lines = [ln for ln in (root / "blender_assets.cats.txt").read_text(encoding="utf-8").splitlines()
             if ln.count(":") >= 2 and not ln.startswith(("#", "VERSION"))]
    paths = [ln.split(":")[1] for ln in lines]
    top = "KKBP Animations"
    outside = [x for x in paths if x != top and not x.startswith(f"{top}/")]
    libraries = sorted({x.split("/")[1] for x in paths if x.count("/") >= 1})
    want = sorted(library_name(g, k) for g in ("KK", game) for k in ("pose", "animation"))
    say(f"beside KK: the catalog file has {len(paths)} catalogs under {top}, for {libraries}")
    if outside or paths.count(top) != 1 or libraries != want:
        fails.append(f"beside KK: the catalog file: {len(outside)} outside {top} ({outside[:3]}), "
                     f"root {paths.count(top)} times, libraries {libraries}")
    return fails


def left_out_problem(alone: dict, beside: dict) -> str:
    """What is wrong with the plan `beside` another Game's library against the plan `alone`, or "": it holds
    only assets the plan alone has, and drops the ones its count says it left out plus Hand Shapes, which go
    with them (ADR 0027)."""
    keys = {a["key"] for a in beside["assets"]}
    extra = keys - {a["key"] for a in alone["assets"]}
    gone = [a for a in alone["assets"] if a["key"] not in keys]
    counted = [a for a in gone if not a.get("shape")]
    if extra or len(counted) != beside["counts"]["left_out"]["assets"]:
        return (f"{len(extra)} assets it doesn't have alone; {len(gone)} gone, {len(counted)} of them not Hand Shapes, "
                f"against {beside['counts']['left_out']['assets']} left out")
    return ""


def enqueue(r: dict, builds: Path, item: dict) -> str:
    """Queues an item as the panel does, written here so the check, not Blender, runs the driver. The
    settings lose the pid of the last Blender that queued (a panel writes its own), so the driver runs on."""
    settings = builds / "settings.json"
    settings.write_text(json.dumps({**json.loads(settings.read_text(encoding="utf-8")), "parent_pid": None}),
                        encoding="utf-8")
    item = {"id": hashlib.sha256(f"{time.time()}{item}".encode()).hexdigest()[:12], "created": time.time(), **item}
    path = builds / "queue" / f"{item['id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(item), encoding="utf-8")
    return item["id"]


def drive(r: dict, builds: Path, env: dict, item: str) -> tuple[dict, float]:
    """Runs the installed driver on the queue, as the panel starts it; the item's result and the seconds."""
    started = time.time()
    subprocess.run([r["python"], "-I", str(Path(r["extension"]) / "jobs" / "driver.py"), "--builds", str(builds)],
                   stdout=subprocess.DEVNULL, env=env)
    done = builds / "done" / f"{item}.json"
    outcome = json.loads(done.read_text(encoding="utf-8")) if done.is_file() else {"status": "not run"}
    # Checked before any other Blender starts: one with these extensions enabled installs the wheels again.
    if missing := wheels_missing(Path(env["BLENDER_USER_RESOURCES"])):
        outcome = {**outcome, "status": f"{outcome['status']}, but removed wheels",
                   "message": f"{outcome.get('message') or ''} the shared wheels folder lost {missing}".strip()}
    return outcome, time.time() - started


def wheels_missing(profile: Path) -> list[str]:
    """The wheels this extension and the bystander installed that the profile's shared wheels folder no
    longer holds."""
    have = set()
    for site in (profile / "extensions" / ".local" / "lib").glob("python*/site-packages"):
        have |= {_norm(d.name.split("-")[0]) for d in site.glob("*.dist-info")}
    return sorted(n for n in [*PINS, BYSTANDER] if _norm(n) not in have)


def _norm(name: str) -> str:
    return name.lower().replace("-", "_").replace(".", "_")


def bystander(work: Path) -> Path:
    """An extension that isn't ours, with a one-module wheel: one the Builder's Blender must leave alone."""
    wheel = work / f"{BYSTANDER}-1.0-py3-none-any.whl"
    info = f"{BYSTANDER}-1.0.dist-info"
    files = {f"{BYSTANDER}/__init__.py": "",
             f"{info}/METADATA": f"Metadata-Version: 2.1\nName: {BYSTANDER}\nVersion: 1.0\n",
             f"{info}/WHEEL": "Wheel-Version: 1.0\nGenerator: product_check\nRoot-Is-Purelib: true\n"
                              "Tag: py3-none-any\n"}
    files[f"{info}/RECORD"] = "".join(f"{name},,\n" for name in files) + f"{info}/RECORD,,\n"
    with zipfile.ZipFile(wheel, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    extension = work / f"{BYSTANDER}.zip"
    with zipfile.ZipFile(extension, "w") as z:
        z.writestr("blender_manifest.toml",
                   f'schema_version = "1.0.0"\nid = "{BYSTANDER}"\nversion = "1.0.0"\nname = "Bystander"\n'
                   f'tagline = "Holds a wheel for product_check"\nmaintainer = "kkbp-animations"\n'
                   f'type = "add-on"\nblender_version_min = "4.2.0"\nlicense = ["SPDX:GPL-3.0-or-later"]\n'
                   f'wheels = ["./wheels/{wheel.name}"]\n')
        z.writestr("__init__.py", "def register():\n    pass\n\n\ndef unregister():\n    pass\n")
        z.write(wheel, f"wheels/{wheel.name}")
    return extension


def _leaves(builds: Path, kind: str) -> list[str]:
    return sorted({a["leaf"] for a in json.loads((builds / kind / "plan.json").read_text(encoding="utf-8"))["assets"]})


def full(build: str, game: str) -> list[str]:
    """Both libraries of the whole-install Set Up of `build`'s check built whole, through its driver."""
    work = WORK / build
    profile = work / "profile"
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("BLENDER_USER")},
           "BLENDER_USER_RESOURCES": str(profile)}
    setup = work / "setup-whole.json"
    if not setup.is_file():
        return ["no whole-install Set Up to build from: run the check without --no-extract first"]
    r = json.loads(setup.read_text(encoding="utf-8"))
    builds = Path(r["builds"])
    fails, results = [], {}
    for kind in ("pose", "animation"):
        print(f"[{build}] full {kind} Build started", flush=True)
        item = enqueue(r, builds, {"type": "build", "kind": kind, "leaves": _leaves(builds, kind)})
        outcome, seconds = drive(r, builds, env, item)
        state = json.loads((builds / "state.json").read_text(encoding="utf-8"))
        library = Path(json.loads((builds / "settings.json").read_text(encoding="utf-8"))["output"]) / \
            library_name(game, kind)
        results[kind] = {"status": outcome["status"], "message": outcome.get("message"),
                         "minutes": round(seconds / 60, 1), "steps": state["steps"],
                         "built": len(outcome.get("built", [])), "failed": len(outcome.get("failed", {})),
                         "disk_gb": round(sum(f.stat().st_size for f in library.rglob("*.blend")) / 2**30, 2)}
        print(f"[{build}] full {kind} Build {outcome['status']} in {results[kind]['minutes']} min: "
              f"{results[kind]['built']} assets, {results[kind]['disk_gb']} GB", flush=True)
        if outcome["status"] != "done":
            fails.append(f"{kind}: {outcome['status']}: {outcome.get('message')}")
    (WORK / "full").mkdir(parents=True, exist_ok=True)
    (WORK / "full" / "full.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    return fails


def ok_applied(a) -> bool:
    return not isinstance(a, dict) or a is True or (a.get("active") and a.get("left") == [a.get("action")])


def summarize(build: str, library: Path, work: Path, name: str, env: dict) -> dict:
    summary, values = work / f"{name}.summary.json", work / f"{name}.values.json"
    cmd = [str(build_library.BLENDERS[build]), "--background", "--factory-startup", "--python-exit-code", "1",
           "--python", str(build_golden.SUMMARIZE), "--", str(library), str(summary), str(values)]
    code, _, reason = run_watched(cmd, BUILD, stdout=subprocess.DEVNULL, env=env)
    if code:
        raise RuntimeError(f"summarizing {library} failed ({reason or code})")
    return json.loads(summary.read_text(encoding="utf-8"))


def compare(build: str, game: str, kind: str, library: Path, work: Path, env: dict) -> list[str]:
    got = summarize(build, library, work, kind, env)
    got["unknown_names"] = len(json.loads((library / "build-report.json").read_text(encoding="utf-8"))["unknown"])
    snapshot = json.loads((build_golden.SNAPSHOTS / f"{game}.json").read_text(encoding="utf-8")).get(kind)
    diff = build_golden._diff(snapshot, got)
    out = [f"the library differs from the snapshot: {d}" for d in diff[:10]]
    developer = REPO / "golden" / game / "libraries" / build / f"{kind}.values.json"
    if developer.is_file():
        worst = build_golden._motion(developer, work / f"{kind}.values.json")
        print(f"  {kind}: keyed values against the developer build: largest difference {worst[0]:.2e}")
        if worst[0] > build_golden.MOTION_TOLERANCE:
            out.append(f"keyed values differ from the developer build by {worst[0]:.2e} at {worst[1]}")
    else:
        print(f"  ({developer} isn't there: run tools/build_golden.py to compare keyed values)")
    return out


def extraction(work: Path, game: str, probe, say, env: dict) -> list[str]:
    """Set Up on the Game's whole install with NSFW, as the panel queues it, timed: the installed Extractor on the
    shipped wheels and Clip Listing. Then a Build of the Pose Library's Hands catalog only."""
    install = GAMES[game]
    if not (install / "abdata").is_dir():
        say(f"no {game} install in {install}: the whole-install Set Up is left out")
        return []
    output = work / "whole"
    w = probe("setup-whole", "setup", str(install), str(output), "1", "0")
    builds = Path(w["builds"])
    outcome, seconds = drive(w, builds, env, w["item"])
    state = json.loads((builds / "state.json").read_text(encoding="utf-8"))
    steps = {st["id"]: st for st in state["steps"]}
    say(f"whole install with NSFW: Set Up {outcome['status']} in {seconds:.0f} s; "
        + ", ".join(f"{k} {v['seconds']:.0f} s" for k, v in steps.items())
        + f"; peak {max(v['peak_gb'] for v in steps.values()):.2f} GB")
    if outcome["status"] != "done":
        return [f"whole install: Set Up {outcome['status']}: {outcome.get('message')}"]
    fails = []
    item = enqueue(w, builds, {"type": "build", "kind": "pose", "leaves": ["SFW/Hands.blend"]})
    outcome, seconds = drive(w, builds, env, item)
    state = json.loads((builds / "state.json").read_text(encoding="utf-8"))
    files = sorted(st["id"].split(":", 2)[2] for st in state["steps"] if st["id"].startswith("build:"))
    say(f"whole install: the Hands catalog built: {outcome['status']} in {seconds:.0f} s, files {files}")
    if outcome["status"] != "done" or not files or any(not f.startswith("SFW/Hands/") for f in files):
        fails.append(f"whole install: the Hands Build {outcome['status']} built {files}")
    check = subprocess.run([sys.executable, str(REPO / "tools" / "check_bundle.py"), str(output / "Clip Bundles" / game)],
                           capture_output=True, text=True)
    say(f"deep check: {check.stdout.strip().splitlines()[-1] if check.stdout.strip() else check.returncode}")
    if check.returncode:
        fails.append(f"whole install: the Bundle Folder fails the deep check: {check.stdout[-500:]}")
    return fails


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
