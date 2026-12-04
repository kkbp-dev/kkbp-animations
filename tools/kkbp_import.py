"""Imports Reference Characters with KKBP in Blender, one build at a time, under the memory watchdog.

Usage (any Python 3.11+; it starts Blender itself):

    python3 tools/kkbp_import.py BUNDLE_FOLDER [--builds min latest] [--out OUT]

Each build gets a throwaway profile in OUT holding a copy of KKBP's importer (../kkbp/importer/kkbp),
so nothing is installed into the user's own Blender. KKBP imports `characters/female` and
`characters/male` with its defaults and built-in Hooks; the report, the saved scene and a picture are
written to OUT/<build>.json, .blend and .png. Exits 1 if a character fails to import.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "extension"))

from kkbp_animations.jobs.memory import BUILD, run_watched  # noqa: E402

BLENDERS = {"min": Path.home() / ".local/opt/blender-5.2.2/blender",
            "latest": Path(os.environ.get("KKBP_BLENDER_LATEST", "/snap/blender/current/blender"))}
KKBP = REPO.parent / "kkbp" / "importer" / "kkbp"


def pillow_wheel() -> Path:
    found = sorted((REPO.parent / "kkbp" / "importer" / "tests" / ".work" / "wheels").glob("pillow-*.whl"))
    if not found:
        sys.exit("no Pillow wheel in ../kkbp/importer/tests/.work/wheels: run KKBP's test setup once")
    return found[-1]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("bundle")
    parser.add_argument("--builds", nargs="*", default=["min", "latest"], choices=sorted(BLENDERS))
    parser.add_argument("--out", default=str(REPO / "out" / "kkbp-import"))
    args = parser.parse_args(argv)
    characters = [str(Path(args.bundle, "characters", sex).resolve()) for sex in ("female", "male")]
    failed = False
    for build in args.builds:   # one build at a time (the machine froze with two)
        work = Path(args.out) / build
        profile = work / "profile"
        shutil.rmtree(profile, ignore_errors=True)
        shutil.copytree(KKBP, profile / "extensions" / "user_default" / "kkbp",
                        ignore=shutil.ignore_patterns("__pycache__", "wheels"))
        report = work / f"{build}.json"
        cmd = [str(BLENDERS[build]), "--background", "--factory-startup", "--python-exit-code", "1",
               "--python", str(Path(__file__).resolve().parent / "blender" / "import_reference.py"), "--",
               str(report), str(pillow_wheel()), *characters]
        code, peak, reason = run_watched(cmd, BUILD, env={**os.environ, "BLENDER_USER_RESOURCES": str(profile)})
        result = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {}
        for c in result.get("characters", []):
            ok = c.get("ok") and not c.get("exception")
            failed |= not ok
            print(f"{build} {Path(c['bundle']).name}: {'imported' if ok else 'FAILED'}, rig {c.get('rig_bones')} bones, "
                  f"{c.get('outfits')} outfits, "
                  f"warnings {c.get('warnings')}, hooks {({k: v[0] for k, v in c.get('hooks', {}).items()})}")
            if not ok:
                print(c.get("error") or c.get("exception"))
        if code != 0 or not result:
            failed = True
            print(f"{build}: Blender exited {code} {reason}")
        print(f"{build}: report, scene and picture in {work}, peak {peak / 2**30:.2f} GB")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
