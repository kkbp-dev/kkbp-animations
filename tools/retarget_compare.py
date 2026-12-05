"""Checks the Builder's retarget (D25): the Golden Clips that have an SB3Utility harness FBX
(golden/<Game>/harness/, made by tools/harness_compare.py) go on the Reference Character through the
Builder, where every control must turn as its game bone does in the Clip itself within EXACT degrees,
and through KKBP's Import Animation fed the FBX, whose difference is reported, not judged: between the
FBX's keys Blender interpolates the FBX its own way.

Usage (any Python 3.11+):

    python3 tools/retarget_compare.py [--blender min] [CLIP ...]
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

BODY, HANDS = 0.25, 1.5
EXACT = 0.1   # the Builder against the Clip it was given: the retarget's own tolerance is 1e-3 rad (0.06°)
SCRIPT = REPO / "tools" / "blender" / "compare_retarget.py"


def main(argv) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("clips", nargs="*")
    parser.add_argument("--game", default="KK")
    parser.add_argument("--blender", default="min", choices=sorted(build_library.BLENDERS))
    args = parser.parse_args(argv)
    golden = REPO / "golden" / args.game
    harness = golden / "harness"
    clips = args.clips or sorted(p.stem for p in harness.glob("*.fbx"))
    if not clips:
        print(f"no harness FBX in {harness}: run tools/harness_compare.py first")
        return 0
    work = golden / "retarget-compare" / args.blender
    shutil.rmtree(work, ignore_errors=True)
    bundle = work / "bundle"      # KKBP writes its cache into what it imports: a copy, not the Golden Clips
    shutil.copytree(golden / "golden", bundle)
    profile = work / "profile"
    shutil.copytree(build_library.KKBP, profile / "extensions" / "user_default" / "kkbp",
                    ignore=shutil.ignore_patterns("__pycache__", "wheels"))
    report = work / "report.json"
    cmd = [str(build_library.BLENDERS[args.blender]), "--background", "--factory-startup", "--python-exit-code", "1",
           "--python", str(SCRIPT), "--", str(report), str(build_library.pillow_wheel()), str(bundle), str(harness), *clips]
    with open(work / "blender.log", "w") as log:
        code, peak, reason = run_watched(cmd, BUILD, env={**os.environ, "BLENDER_USER_RESOURCES": str(profile)},
                                         stdout=log, stderr=log)
    if code or not report.is_file():
        print(f"Blender failed {reason}: see {work / 'blender.log'}")
        return 1
    failed = False
    for name, r in json.loads(report.read_text())["clips"].items():
        ok = r["body"][0] <= BODY and r["hands"][0] <= HANDS   # reported only (D25)
        print(f"{name}: {r['controls']} controls over {r['frames']} frames, {r['judged']} judged at the FBX's keys: "
              f"body {r['body'][0]}° ({r['body'][1]}), hands {r['hands'][0]}° ({r['hands'][1]}) {'within' if ok else 'over'} {BODY}°/{HANDS}°; "
              f"between keys {r['body_between_keys'][0]}° and {r['hands_between_keys'][0]}°; "
              f"against the Clip itself {r['against_clip'][0]}° ({r['against_clip'][1]})")
        ok_exact = r["against_clip"][0] <= EXACT
        failed |= not ok_exact
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
