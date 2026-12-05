"""Builds the Golden libraries from the Golden Clips on each Blender build, one at a time, and compares
them with the snapshot (D25, Phase 4).

Usage (any Python 3.11+; Blender does the building):

    python3 tools/build_golden.py                          # both kinds, min then latest, compare
    python3 tools/build_golden.py --blender min --kind pose
    python3 tools/build_golden.py --update-snapshot        # record the snapshot from the first build, then compare

The Golden Clips (golden/<Game>/golden, made by tools/golden.py) are built with NSFW on and Japanese tag
words, into golden/<Game>/libraries/<build>/<kind>/ (ignored by git: built libraries are game content,
ADR 0005). The snapshot, tests/snapshots/library/<Game>.json, holds names, catalogs, tags, frame ranges,
keyed controls and whether each preview is drawn. The keyed values are compared only locally: between
the builds, within MOTION_TOLERANCE, from golden/<Game>/libraries/<build>/<kind>.values.json.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "extension"))

import build_library  # noqa: E402
from kkbp_animations.jobs.memory import BUILD, run_watched  # noqa: E402

SNAPSHOTS = REPO / "tests" / "snapshots" / "library"
SUMMARIZE = REPO / "tools" / "blender" / "summarize_library.py"
LANGUAGES = ["ja_JP"]
MOTION_TOLERANCE = 1e-3   # a keyed value (quaternion component or metre) may differ this much between builds


def main(argv) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--game", default="KK")
    parser.add_argument("--blender", action="append", choices=sorted(build_library.BLENDERS))
    parser.add_argument("--kind", action="append", choices=("pose", "animation"))
    parser.add_argument("--no-thumbnails", action="store_true")
    parser.add_argument("--update-snapshot", action="store_true")
    parser.add_argument("--summarize-only", action="store_true", help="summarize and compare the libraries already built")
    args = parser.parse_args(argv)
    golden = REPO / "golden" / args.game / "golden"
    if not (golden / "manifest.json").is_file():
        print(f"{golden} has no Golden Clips: run tools/golden.py first")
        return 0
    builds = args.blender or ["min", "latest"]
    kinds = args.kind or ["pose", "animation"]
    out = REPO / "golden" / args.game / "libraries"
    failed = False
    summaries = {}
    for build in builds:   # one Blender at a time
        for kind in kinds:
            library = out / build / kind
            work = out / build / f".{kind} build"
            if args.summarize_only:
                report = json.loads((work / "build_report.json").read_text(encoding="utf-8"))
            else:
                report = build_library.build(golden, library, kind, nsfw=True, languages=LANGUAGES, blender=build,
                                             work=work, thumbnails=not args.no_thumbnails)
            bad = [k for k, v in report["steps"].items() if not v.get("ok")]
            if bad:
                print(f"{build} {kind}: FAILED {bad}")
                failed = True
                continue
            summary, values = out / build / f"{kind}.summary.json", out / build / f"{kind}.values.json"
            cmd = [str(build_library.BLENDERS[build]), "--background", "--factory-startup", "--python-exit-code", "1",
                   "--python", str(SUMMARIZE), "--", str(library), str(summary), str(values)]
            code, _, reason = run_watched(cmd, BUILD)
            if code:
                print(f"{build} {kind}: the summary failed {reason}")
                failed = True
                continue
            summaries[(build, kind)] = json.loads(summary.read_text(encoding="utf-8"))
            summaries[(build, kind)]["unknown_names"] = len(report["unknown"])
    for kind in kinds:
        done = [b for b in builds if (b, kind) in summaries]
        if not done:
            continue
        snap = SNAPSHOTS / f"{args.game}.json"
        recorded = json.loads(snap.read_text(encoding="utf-8")) if snap.is_file() else {}
        if args.update_snapshot:
            recorded[kind] = summaries[(done[0], kind)]
            snap.parent.mkdir(parents=True, exist_ok=True)
            snap.write_text(json.dumps(recorded, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            print(f"{kind}: snapshot recorded from {done[0]}")
        for b in done:
            diff = _diff(recorded.get(kind), summaries[(b, kind)])
            print(f"{b} {kind}: {'matches the snapshot' if not diff else f'{len(diff)} differences'}")
            for d in diff[:20]:
                print("  ", d)
            failed |= bool(diff)
        if len(done) > 1:
            worst = _motion(out / done[0] / f"{kind}.values.json", out / done[1] / f"{kind}.values.json")
            ok = worst[0] <= MOTION_TOLERANCE
            print(f"{kind}: keyed values {done[0]} vs {done[1]}: largest difference {worst[0]:.2e} at {worst[1]}"
                  f" ({'within' if ok else 'OVER'} {MOTION_TOLERANCE})")
            failed |= not ok
    return 1 if failed else 0


def _diff(want, got, where="") -> list[str]:
    if want is None:
        return [f"{where or 'snapshot'}: nothing recorded"]
    if isinstance(want, dict) and isinstance(got, dict):
        out = []
        for k in sorted(set(want) | set(got)):
            if k not in got:
                out.append(f"{where}/{k}: missing")
            elif k not in want:
                out.append(f"{where}/{k}: new")
            else:
                out += _diff(want[k], got[k], f"{where}/{k}")
        return out
    return [] if want == got else [f"{where}: {want!r} -> {got!r}"]


def _motion(a_path: Path, b_path: Path):
    a, b = json.loads(a_path.read_text()), json.loads(b_path.read_text())
    worst = (0.0, "")
    for action in sorted(set(a) & set(b)):
        for curve in sorted(set(a[action]) & set(b[action])):
            for x, y in zip(a[action][curve], b[action][curve]):
                d = abs(x - y)
                if "rotation_quaternion" in curve:   # q and -q are the same turn
                    d = min(d, abs(x + y)) if math.isfinite(d) else d
                if d > worst[0]:
                    worst = (d, f"{action} {curve}")
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
