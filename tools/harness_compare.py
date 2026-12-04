"""Checks the decoder against the old SB3Utility harness (D25): a few Golden Clips' FBX, made under Wine,
compared bone by bone in Blender, within 0.25° on the body and 1.5° on the hands and fingers.

Usage (after tools/golden.py; Linux with Wine and the harness, as CLAUDE.md "The machine" describes):

    python3 tools/harness_compare.py [--build min]

The FBX and reports go to golden/KK/harness/ (game content, ignored by git).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "extension"))

from kkbp_animations.extractor.characters.roles import ROLES  # noqa: E402
from kkbp_animations.jobs.memory import BUILD, run_watched  # noqa: E402

GAME = REPO.parent / "games" / "Koikatsu"
SB3 = GAME / "[MODDING] Tools" / "SB3Utility v24.3.3"
HARNESS = REPO.parent / "koikatsu-animations" / "sb3-export-tool" / "bin" / "harness.exe"
PREFIX = Path.home() / "Games" / "prefixes" / "koikatsu"
BODY, HANDS = 0.25, 1.5
# Judged on the bones with Bone Roles, which the Rig follows (D8, D9); helper bones under unevenly
# scaled parents differ more, as the FBX can't carry that scale (kk-spike.md 1), and are reported.


def z(path: Path) -> str:
    return "Z:" + str(path.resolve()).replace("/", "\\")


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--build", default="min")
    parser.add_argument("--golden", default=str(REPO / "golden" / "KK" / "golden"))
    parser.add_argument("--clip", action="append", nargs=2, metavar=("BUNDLE", "NAME"),
                        help="a Golden Clip by its origin's bundle and name; Stand_D_00 and two others by default")
    args = parser.parse_args(argv)
    folder = Path(args.golden)
    clips = json.loads((folder / "clips.json").read_text(encoding="utf-8"))["clips"]
    skeleton = json.loads((folder / "skeleton.json").read_text(encoding="utf-8"))["bones"]
    wanted = args.clip or default_clips(clips)
    out = folder.parent / "harness"
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(REPO / "extension" / "kkbp_animations"))
    from bundle import clipfile
    failed = False
    for bundle, name in wanted:
        clip = next(c for c in clips if any(o["bundle"] == bundle and o["name"] == name for o in c["origins"]))
        fbx = out / f"{name}.fbx"
        if not fbx.is_file():
            subprocess.run(["wine", z(HARNESS), z(SB3), z(GAME / "abdata/chara/oo_base.unity3d"), "p_cf_body_bone",
                            z(GAME / bundle), z(out), name], cwd=SB3, env={**os.environ, "WINEPREFIX": str(PREFIX)},
                           check=False, capture_output=True)
        if not fbx.is_file():
            print(f"{name}: the harness wrote no FBX")
            failed = True
            continue
        tracks = clipfile.decode((folder / "clips" / f"{clip['id']}.bin").read_bytes(), clip["frames"])
        data = {"bones": skeleton, "frames": clip["frames"],
                "rotations": {str(t.bone): [list(v) for v in t.values] for t in tracks if t.attribute == "rotation"}}
        (out / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
        report = out / f"{name}.report.json"
        profile = out / "profile"   # a throwaway profile: nothing touches the user's own Blender
        code, _, reason = run_watched([str(blender(args.build)), "--background", "--factory-startup", "--python",
                                       str(REPO / "tools" / "blender" / "compare_harness.py"), "--",
                                       str(out / f"{name}.json"), str(fbx), str(report)], BUILD,
                                      env={**os.environ, "BLENDER_USER_RESOURCES": str(profile)},
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        result = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {}
        hands = hand_bones(skeleton)

        def split(d, only_roles=True):
            d = {n: a for n, a in d.items() if n in ROLES or not only_roles}
            return (max((a for n, a in d.items() if n not in hands), default=None),
                    max((a for n, a in d.items() if n in hands), default=None))
        body, hand = split(result.get("at_keys", {}))
        body_all, hand_all = split(result.get("bones", {}))
        helpers = split(result.get("at_keys", {}), only_roles=False)
        ok = body is not None and body <= BODY and (hand is None or hand <= HANDS)
        failed |= not ok
        r = lambda x: None if x is None else round(x, 4)
        print(f"{name}: at the FBX's keys body {r(body)}°, hands {r(hand)}° ({'within' if ok else 'OUTSIDE'} {BODY}° / "
              f"{HANDS}°) on the Bone Role bones; between keys up to {r(body_all)}° and {r(hand_all)}°; "
              f"every bone at the keys {r(helpers[0])}° and {r(helpers[1])}°"
              f"{f' ({reason})' if reason else ''}")
    return 1 if failed else 0


def default_clips(clips):
    names = ("Stand_D_00",)
    out = [(o["bundle"], o["name"]) for c in clips for o in c["origins"][:1] if o["name"] in names]
    dense = [c for c in clips if c["frames"] > 30 and c["origins"][0]["bundle"].startswith("abdata/studio/anime")]
    h = [c for c in clips if c["origins"][0]["bundle"].startswith("abdata/h/anim/female")]
    for c in dense[:1] + h[:1]:
        out.append((c["origins"][0]["bundle"], c["origins"][0]["name"]))
    return out


def hand_bones(skeleton) -> set[str]:
    """The forearms and everything below them: the hands and fingers (D25)."""
    names = {b["name"] for b in skeleton}
    out = set()
    for i, b in enumerate(skeleton):
        j = i
        while j is not None:
            if skeleton[j]["name"].startswith("cf_j_forearm01"):
                out.add(b["name"])
                break
            j = skeleton[j]["parent"]
    return out & names


def blender(build):
    from kkbp_import import BLENDERS
    return BLENDERS[build]


if __name__ == "__main__":
    sys.path.insert(0, str(REPO / "tools"))
    sys.exit(main(sys.argv[1:]))
