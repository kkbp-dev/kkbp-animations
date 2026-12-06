"""Checks this platform's zip as a user gets it, on each Blender build, one at a time (D25, Phase 6).

Usage (any Python 3.11 or later; run it in the background, it takes a while):

    python3 tools/product_check.py                       # min then latest, both kinds
    python3 tools/product_check.py --blender min --kind pose --no-package --no-extract

For each Blender build, in a throwaway profile under tests/.work/product/<build>/ (never your own):

1. KKBP (a copy of ../kkbp/importer/kkbp, with its Pillow) and this platform's zip from dist/ are installed.
2. In that Blender: no dependency problem, UnityPy not loaded, the N-panel registered, and a Build request
   made by the panel's own code.
3. The Golden Clips' Bundle Folder (golden/<Game>/golden) is copied into the output, and the driver builds
   each kind from it, as the panel starts it. The library must match the Golden library snapshot, and its
   keyed values the developer build's (tools/build_golden.py) within its tolerance. The profile's
   userpref.blend must be byte for byte the same afterwards. A second run keeps every leaf.
4. The library is added to the asset libraries (an entry of the same name pointing elsewhere stays), a
   Pose and an Animation are applied to a Reference Character, and with KKBP turned off the panel says so.
5. Unless --no-extract: a Build from the whole KK install through the driver, SFW, with only the Hands
   catalog ticked: the installed Extractor on the shipped wheels, a Bundle Folder that passes the deep
   check, only the Hands leaf built, and a catalog file listing only it.

With --full (after every build's checks, on the first Blender build): full KK Builds with NSFW, a Pose Library
then an Animation Library sharing one Bundle Folder, from the installed extension in the same throwaway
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
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "extension"))

import build_golden  # noqa: E402
import build_library  # noqa: E402
from kkbp_animations import VERSION  # noqa: E402
from kkbp_animations.jobs.memory import BUILD, EXTRACT, run_watched  # noqa: E402

WORK = REPO / "tests" / ".work" / "product"   # under home: the snap can't see /tmp
PROBE = REPO / "tools" / "blender" / "product_probe.py"
KKBP = REPO.parent / "kkbp" / "importer" / "kkbp"
GAME = REPO.parent / "games" / "Koikatsu"
PLATFORM = {"linux": "linux_x64", "win32": "windows_x64", "darwin": "macos_arm64"}[sys.platform]


def main(argv) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--blender", action="append", choices=sorted(build_library.BLENDERS))
    parser.add_argument("--kind", action="append", choices=("pose", "animation"))
    parser.add_argument("--no-package", action="store_true", help="use the zip already in dist/")
    parser.add_argument("--no-extract", action="store_true", help="leave out the full SFW extraction")
    parser.add_argument("--full", action="store_true", help="then full KK Builds with NSFW (hours)")
    args = parser.parse_args(argv)
    golden = REPO / "golden" / "KK" / "golden"
    if not (golden / "manifest.json").is_file():
        print(f"{golden} has no Golden Clips: run tools/golden.py first")
        return 1
    if not args.no_package and subprocess.run([sys.executable, str(REPO / "tools" / "package.py"), "--offline"]).returncode:
        print("packaging failed (run tools/package.py without --offline once to download the wheels)")
        return 1
    zip_path = REPO / "dist" / f"kkbp_animations-{VERSION}-{PLATFORM}.zip"
    failures = []
    builds = args.blender or ["min", "latest"]
    for build in builds:   # one Blender at a time
        failures += [f"{build}: {f}" for f in check(build, zip_path, golden, args.kind or ["pose", "animation"],
                                                    extract=not args.no_extract)]
    if args.full:   # after every build's checks, in the first build's profile
        failures += [f"{builds[0]} full: {f}" for f in full(builds[0])]
    print("\n" + ("PASSED" if not failures else "FAILED:\n  " + "\n  ".join(failures)))
    return 1 if failures else 0


def check(build: str, zip_path: Path, golden: Path, kinds: list[str], *, extract: bool) -> list[str]:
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
    say(f"installed {zip_path.name} and KKBP into {profile}")

    # 2. the extension in Blender, and a request from the panel's code
    for kind in kinds:
        output = out / kind   # a library per output folder, so each kind's Bundle Folder is its own copy
        r = probe(f"request-{kind}", "request", str(GAME), str(output), kind, *build_golden.LANGUAGES)
        if r["problems"] or r["kkbp_problem"] or r["unitypy_loaded"] or not r["panel"] or len(r["leaves"]) != 13:
            fails.append(f"in Blender: problems {r['problems']}, KKBP {r['kkbp_problem']}, UnityPy loaded "
                         f"{r['unitypy_loaded']}, panel {r['panel']}, ticked by default {r['leaves']}")
        say(f"{kind}: request made; KKBP {r['kkbp_module']} {r['kkbp_version']}")
        shutil.copytree(golden, output / "Clip Bundles" / "KK")
        # 3. the Build, as the panel starts it
        prefs = profile / "config" / "userpref.blend"
        before = _sha(prefs)
        driver = Path(r["extension"]) / "jobs" / "driver.py"
        started = time.time()
        code = subprocess.run([r["python"], "-I", str(driver), "--request", r["request"]],
                              stdout=subprocess.DEVNULL, env=env).returncode
        state = json.loads((Path(r["request"]).parent / "build-state.json").read_text(encoding="utf-8"))
        say(f"{kind}: Build {state['status']} in {time.time() - started:.0f} s, peak "
            f"{max((s['peak_gb'] for s in state['steps']), default=0):.2f} GB")
        if code or state["status"] != "done" or state["message"]:
            fails.append(f"{kind}: the Build {state['status']}: {state['message']}")
            continue
        if _sha(prefs) != before:
            fails.append(f"{kind}: the Build changed the profile's userpref.blend")
        library = output / f"KK {'Poses' if kind == 'pose' else 'Animations'}"
        fails += [f"{kind}: {d}" for d in compare(build, kind, library, work, env)]
        code = subprocess.run([r["python"], "-I", str(driver), "--request", r["request"]],
                              stdout=subprocess.DEVNULL, env=env).returncode
        again = json.loads((Path(r["request"]).parent / "build-state.json").read_text(encoding="utf-8"))
        redone = [s["id"] for s in again["steps"] if s["status"] not in ("kept",) and s["id"] not in ("finish",)]
        say(f"{kind}: a second Build: {again['status']}, made again: {redone or 'nothing'}")
        if code or redone:
            fails.append(f"{kind}: a second Build made {redone} again")
        # 4. the asset libraries
        reg = probe(f"register-{kind}", "register", str(library), kind)
        root = "KKBP Poses" if kind == "pose" else "KKBP Animations"
        if reg["entries"].get(f"{root} (KK)") != str(library) or reg["entries"].get(root) != str(library.parent):
            fails.append(f"{kind}: registering gave {reg['entries']}")
        say(f"{kind}: {reg['said']}")
    built = [out / k / f"KK {'Poses' if k == 'pose' else 'Animations'}" for k in kinds]
    applied = probe("apply", "apply", str(out / kinds[0] / "Clip Bundles" / "KK"), *map(str, built))
    for name, a in applied.items():
        if not ok_applied(a):
            fails.append(f"Apply from {name}: {a}")
    say(f"applied {', '.join(f'{v['asset']} ({k})' for k, v in applied.items() if k != 'ok')}")
    off = probe("kkbp-off", "kkbp-off")
    if not off["problem"] or off["build_possible"]:
        fails.append(f"without KKBP: {off}")
    say(f"without KKBP the panel says: {off['problem']}")
    # 5. the installed Extractor on the shipped wheels
    if extract:
        fails += extraction(work, r, say, env)
    return fails


def full(build: str) -> list[str]:
    """Full KK Builds with NSFW, both kinds, through the installed extension of `build`'s check."""
    work = WORK / build
    profile, out = work / "profile", WORK / "full" / "out"
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("BLENDER_USER")},
           "BLENDER_USER_RESOURCES": str(profile)}
    blender = str(build_library.BLENDERS[build])
    fails, results = [], {}
    for kind in ("pose", "animation"):
        result = WORK / "full" / f"request-{kind}.json"
        result.parent.mkdir(parents=True, exist_ok=True)
        with open(result.with_suffix(".log"), "w") as f:
            run_watched([blender, "-b", "--python-exit-code", "1", "--python", str(PROBE), "--", str(result), "request",
                         str(GAME), str(out), kind], BUILD, env=env, stdout=f, stderr=f)
        r = json.loads(result.read_text(encoding="utf-8"))
        if not r.get("ok"):
            return [f"{kind}: no request: {r.get('error')}"]
        req = json.loads(Path(r["request"]).read_text(encoding="utf-8"))
        req.update(keep_bundle=False, languages=[])
        Path(r["request"]).write_text(json.dumps(req, indent=1), encoding="utf-8")
        driver = Path(r["extension"]) / "jobs" / "driver.py"
        started = time.time()
        print(f"[{build}] full {kind} Build started", flush=True)
        code = subprocess.run([r["python"], "-I", str(driver), "--request", r["request"]], stdout=subprocess.DEVNULL,
                              env=env).returncode
        state = json.loads((Path(r["request"]).parent / "build-state.json").read_text(encoding="utf-8"))
        library = out / f"KK {'Poses' if kind == 'pose' else 'Animations'}"
        report = json.loads((library / "build-report.json").read_text(encoding="utf-8")) \
            if (library / "build-report.json").is_file() else {}
        results[kind] = {"status": state["status"], "message": state["message"],
                         "minutes": round((time.time() - started) / 60, 1), "steps": state["steps"],
                         "assets": report.get("assets"), "not_built": report.get("not_built"),
                         "unknown": len(report.get("unknown", [])), "disk_gb": report.get("disk_gb")}
        print(f"[{build}] full {kind} Build {state['status']} in {results[kind]['minutes']} min: "
              f"{report.get('assets')}, disk {report.get('disk_gb')}", flush=True)
        if code or state["status"] != "done" or state["message"]:
            fails.append(f"{kind}: {state['status']}: {state['message']}")
    (WORK / "full" / "full.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    return fails


def ok_applied(a) -> bool:
    return not isinstance(a, dict) or a is True or (a.get("active") and a.get("left") == [a.get("action")])


def compare(build: str, kind: str, library: Path, work: Path, env: dict) -> list[str]:
    summary, values = work / f"{kind}.summary.json", work / f"{kind}.values.json"
    cmd = [str(build_library.BLENDERS[build]), "--background", "--factory-startup", "--python-exit-code", "1",
           "--python", str(build_golden.SUMMARIZE), "--", str(library), str(summary), str(values)]
    code, _, reason = run_watched(cmd, BUILD, stdout=subprocess.DEVNULL, env=env)
    if code:
        return [f"summarizing the library failed {reason}"]
    got = json.loads(summary.read_text(encoding="utf-8"))
    got["unknown_names"] = len(json.loads((library / "build-report.json").read_text(encoding="utf-8"))["unknown"])
    snapshot = json.loads((build_golden.SNAPSHOTS / "KK.json").read_text(encoding="utf-8")).get(kind)
    diff = build_golden._diff(snapshot, got)
    out = [f"the library differs from the snapshot: {d}" for d in diff[:10]]
    developer = REPO / "golden" / "KK" / "libraries" / build / f"{kind}.values.json"
    if developer.is_file():
        worst = build_golden._motion(developer, values)
        print(f"  {kind}: keyed values against the developer build: largest difference {worst[0]:.2e}")
        if worst[0] > build_golden.MOTION_TOLERANCE:
            out.append(f"keyed values differ from the developer build by {worst[0]:.2e} at {worst[1]}")
    else:
        print(f"  ({developer} isn't there: run tools/build_golden.py to compare keyed values)")
    return out


def extraction(work: Path, r: dict, say, env: dict) -> list[str]:
    """A Build from the whole install through the driver, as the panel starts it with one catalog ticked: the
    installed Extractor on the shipped wheels (SFW), then only the Hands leaf."""
    if not (GAME / "abdata").is_dir():
        say(f"no KK install in {GAME}: the whole-install Build is left out")
        return []
    output = work / "whole"
    blender = str(build_library.BLENDERS[work.name])
    result = work / "request-whole.json"
    with open(result.with_suffix(".log"), "w") as f:
        run_watched([blender, "-b", "--python-exit-code", "1", "--python", str(PROBE), "--", str(result), "request",
                     str(GAME), str(output), "pose"], BUILD, env=env, stdout=f, stderr=f)
    w = json.loads(result.read_text(encoding="utf-8"))
    if not w.get("ok"):
        return [f"whole install: no request: {w.get('error')}"]
    req = json.loads(Path(w["request"]).read_text(encoding="utf-8"))
    req.update(keep_bundle=False, nsfw=False, languages=[], leaves=["SFW/Hands.blend"])
    Path(w["request"]).write_text(json.dumps(req, indent=1), encoding="utf-8")
    started = time.time()
    code = subprocess.run([w["python"], "-I", str(Path(w["extension"]) / "jobs" / "driver.py"), "--request",
                           w["request"]], stdout=subprocess.DEVNULL, env=env).returncode
    state = json.loads((Path(w["request"]).parent / "build-state.json").read_text(encoding="utf-8"))
    steps = {s["id"]: s for s in state["steps"]}
    say(f"whole install, SFW, Hands only: Build {state['status']} in {time.time() - started:.0f} s; extraction "
        f"{steps['extract']['seconds']:.0f} s, peak {steps['extract']['peak_gb']:.2f} GB; steps {sorted(steps)}")
    fails = []
    if code or state["status"] != "done" or state["message"]:
        return [f"whole install: the Build {state['status']}: {state['message']}"]
    if any(s.startswith(("part:", "join:")) and "SFW/Hands.blend" not in s for s in steps):
        fails.append(f"whole install: built more than the Hands leaf: {sorted(steps)}")
    library = output / "KK Poses"
    cats = (library / "blender_assets.cats.txt").read_text(encoding="utf-8")
    if "KKBP Poses/SFW/Hands:" not in cats or "Standing" in cats:
        fails.append("whole install: the catalog file doesn't list just the Hands leaf")
    check = subprocess.run([sys.executable, str(REPO / "tools" / "check_bundle.py"), str(output / "Clip Bundles" / "KK")],
                           capture_output=True, text=True)
    say(f"deep check: {check.stdout.strip().splitlines()[-1] if check.stdout.strip() else check.returncode}")
    if check.returncode:
        fails.append(f"whole install: the Bundle Folder fails the deep check: {check.stdout[-500:]}")
    return fails


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
