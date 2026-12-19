"""Checks Apply (D25, Phase 5) on each Blender build, one at a time, under the memory watchdog.

Usage (any Python 3.11+; it starts Blender itself):

    python3 tools/apply_check.py --hips                    # the hips heights apply/games.py estimates from
    python3 tools/apply_check.py                           # every check, min then latest
    python3 tools/apply_check.py --blender min --kind pose --limit 5

It needs the Golden Clips (tools/golden.py), the Golden libraries (tools/build_golden.py) and the
female Reference Character written at other heights (tools/height_characters.py). The targets are those
characters, KKBP's own KK Golden Sample (a copy of ../kkbp/contract/samples/kk, height 0.3), the male
Reference Character, a character whose card is gone and one whose whole bundle is gone. Apply's action on
each is compared with the Clip as the game blends it at that height, retargeted onto the same character
by KKBP: every control within TURN_DEGREES (MIXED_DEGREES for a Height Blend mixed at a height between two
members, ADR 0014) and the hips joint within HIPS_MM, on every frame (D25). A blend whose members differ
in length is sampled between the Clip's frames there, which the Clip Bundle can't check: it is reported.
KKBP's Import Animation fed the old harness's FBX is reported, not judged. Reports go to
golden/<Game>/apply/<build>.json, which git ignores.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "extension"))

import build_library  # noqa: E402
from kkbp_animations.jobs.memory import BUILD, run_watched  # noqa: E402

SCRIPT = REPO / "tools" / "blender" / "apply_check.py"
TURN_DEGREES = 0.1     # D25: every control's world turn
MIXED_DEGREES = 0.25   # D25: a Height Blend mixed at a height between two members (ADR 0014)
HIPS_MM = 1.0          # the hips joint's place
RESAMPLE = 0.01        # degrees and mm: a resampled key against the 30 fps action's curve at the same moment
SAMPLE = 12            # assets of each kind on the characters that aren't checked with every asset
FBX = ("Stand_D_00", "S_Idle", "f_eat_00_00_S")


def targets(golden: Path, game: str) -> list[dict]:
    heights = golden / "heights"
    out = []
    for h in ("0", "0.25", "0.5", "0.8", "1"):
        bundle = heights / h / "female"
        if not bundle.is_dir():
            sys.exit(f"no {bundle}: run tools/height_characters.py first")
        out.append({"name": f"female {h}", "bundle": str(bundle), "sex": "female", "resample": h == "0.5",
                    "every": h in ("0.25", "0.8")})
    sample = heights / "sample"
    if not sample.is_dir():
        shutil.copytree(REPO.parent / "kkbp" / "contract" / "samples" / game.lower(), sample,
                        ignore=shutil.ignore_patterns("kkbp_cache"))
    out.append({"name": "KKBP sample", "bundle": str(sample), "sex": "female", "every": True})
    male = heights / "male"
    if not male.is_dir():
        shutil.copytree(golden / "golden" / "characters" / "male", male, ignore=shutil.ignore_patterns("kkbp_cache"))
    out.append({"name": "male", "bundle": str(male), "sex": "male", "every": True})
    nocard = heights / "nocard"   # the card is gone: the height is estimated from the hips
    if not nocard.is_dir():
        shutil.copytree(heights / "0.25" / "female", nocard, ignore=shutil.ignore_patterns("kkbp_cache"))
        (nocard / "card.png").unlink()
        manifest = json.loads((nocard / "manifest.json").read_text(encoding="utf-8"))
        manifest["card"] = None
        (nocard / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    out.append({"name": "female 0.25, no card", "bundle": str(nocard), "sex": "female"})
    gone = heights / "gone"       # the whole bundle is gone: moved away once KKBP has imported it
    out.append({"name": "female 0.8, bundle gone", "bundle": str(gone), "sex": "female", "gone": True})
    return out


def restore_gone(golden: Path) -> None:
    """A fresh copy of the bundle-gone character for each Blender build: each run moves it away."""
    heights = golden / "heights"
    for folder in (heights / "gone", heights / "gone.moved"):
        shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(heights / "0.8" / "female", heights / "gone", ignore=shutil.ignore_patterns("kkbp_cache"))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--game", default="KK")
    parser.add_argument("--blender", action="append", choices=sorted(build_library.BLENDERS))
    parser.add_argument("--kind", action="append", choices=["pose", "animation"])
    parser.add_argument("--asset", action="append", help="only these assets, by name")
    parser.add_argument("--limit", type=int, default=SAMPLE,
                        help="at most this many assets of each kind on the characters not checked with every asset")
    parser.add_argument("--every", action="store_true", help="every asset on every character (hours)")
    parser.add_argument("--hips", action="store_true", help="only measure the hips heights")
    parser.add_argument("--library", type=Path, help="another library than the Golden one, with <build>/<kind>/ in it")
    parser.add_argument("--clips", type=Path, help="the Bundle Folder that library was built from")
    args = parser.parse_args(argv)
    golden = REPO / "golden" / args.game
    all_targets = targets(golden, args.game)
    if args.every:
        for t in all_targets:
            t["every"] = True
    failed = False
    for build in args.blender or ["min", "latest"]:   # one build at a time (the machine froze with two)
        work = golden / "apply" / build
        restore_gone(golden)
        profile = work / "profile"
        shutil.rmtree(profile, ignore_errors=True)
        shutil.copytree(build_library.KKBP, profile / "extensions" / "user_default" / "kkbp",
                        ignore=shutil.ignore_patterns("__pycache__", "wheels"))
        library = (args.library or golden / "libraries") / build
        harness = golden / "harness"
        spec = {"mode": "hips" if args.hips else "check", "targets": all_targets, "library": str(library),
                "clips": str(args.clips or golden / "golden"), "kinds": args.kind or ["pose", "animation"],
                "assets": args.asset, "limit": args.limit, "fps": [24, 25, 60],
                "fbx": {} if args.hips else {n: str(harness / f"{n}.fbx") for n in FBX if (harness / f"{n}.fbx").is_file()}}
        spec_path, report = work / "args.json", work / ("hips.json" if args.hips else "check.json")
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        spec_path.write_text(json.dumps(spec, indent=1), encoding="utf-8")
        report.unlink(missing_ok=True)
        cmd = [str(build_library.BLENDERS[build]), "--background", "--factory-startup", "--python-exit-code", "1",
               "--python", str(SCRIPT), "--", str(report), str(build_library.pillow_wheel()), str(spec_path)]
        code, peak, reason = run_watched(cmd, BUILD, env={**os.environ, "BLENDER_USER_RESOURCES": str(profile)})
        result = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {}
        print(f"{build}: Blender {result.get('blender')}, exit {code} {reason}, peak {peak / 2**30:.2f} GB")
        if not result.get("ok"):
            print(result.get("error", "no report"))
            failed = True
            continue
        if not result.get("ui_registers"):
            print(f"{build}: Apply's interface didn't register and unregister cleanly")
            failed = True
        if not args.hips and not result.get("operator_path", {}).get("ok"):
            print(f"{build}: the operator's path left the file wrong: {result.get('operator_path')}")
            failed = True
        if args.hips:
            for row in result["hips"]:
                if row["hips_joint"] is None:
                    print(f"  {row['target']}: no hips joint without the bundle, {row['bone_cf_j_hips']} "
                          f"{[round(x, 4) for x in row['bone_head'] or []]}")
                    continue
                print(f"  {row['target']}: height {row['height']:.3f}{' (estimated)' if row['estimated'] else ''}, "
                      f"hips joint {[round(x, 4) for x in row['hips_joint']]}, {row['bone_cf_j_hips']} "
                      f"{[round(x, 4) for x in row['bone_head'] or []]}")
            continue
        failed |= judge(build, result)
    return 1 if failed else 0


def mixed(row) -> bool:
    return row.get("mixed", sum(1 for w in row.get("weights", []) if w > 0) > 1)


def uneven(row) -> bool:
    return bool(row.get("uneven"))


def judge(build: str, result: dict) -> bool:
    bad = False
    rows = result["check"]
    reported = []
    for r in rows:
        if r.get("gone"):
            continue
        if uneven(r):   # members of unequal length, sampled between the Clip's frames: reported (ADR 0014)
            reported.append(r)
            continue
        problems = []
        if r["max_deg"] > (MIXED_DEGREES if mixed(r) else TURN_DEGREES):
            problems.append(f"turn {r['max_deg']:.3f} deg at {r['worst']}")
        if r["hips_mm"] > HIPS_MM:
            problems.append(f"hips {r['hips_mm']:.2f} mm")
        for fps, s in (r.get("resample") or {}).items():
            if s["max_deg"] > RESAMPLE or s["location_mm"] > RESAMPLE:
                problems.append(f"resample {fps} fps {s}")
        if problems:
            bad = True
            print(f"  FAIL {r['target']} / {r['kind']} / {r['asset']} (height {r['height']}): {'; '.join(problems)}")
    by_target = {}
    for r in rows:
        t = by_target.setdefault(r["target"], {"n": 0, "max": 0.0, "hips": 0.0, "height": r["height"],
                                               "estimated": r["estimated"], "seconds": 0.0})
        t["n"] += 1
        t["max"] = max(t["max"], r.get("max_deg", 0.0))
        t["hips"] = max(t["hips"], r.get("hips_mm", 0.0))
        t["seconds"] += r["apply_seconds"]
    for name, t in by_target.items():
        print(f"  {name}: height {t['height']}{' (estimated)' if t['estimated'] else ''}, {t['n']} assets, "
              f"worst turn {t['max']:.4f} deg, hips {t['hips']:.3f} mm, Apply {t['seconds'] / t['n']:.2f} s each")
    for r in reported:
        print(f"  Uneven Height Blend (reported): {r['target']} / {r['asset']} (height {r['height']}): "
              f"max {r['max_deg']:.3f} deg, mean {r['mean_deg']:.4f} deg, hips {r['hips_mm']:.3f} mm")
    for r in result.get("import_animation", []):
        print(f"  Import Animation (reported): {r['target']} {r['clip']}: max {r['max_deg']:.3f} deg, "
              f"mean {r['mean_deg']:.3f} deg, hips {r['hips_mm']:.2f} mm")
    print(f"{build}: {len(rows)} checks, {'FAILED' if bad else 'all within D25'}")
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
