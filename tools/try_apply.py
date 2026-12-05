"""Starts Blender with Apply loaded, to try it by hand, in a throwaway profile: nothing is installed into
your own Blender.

Usage (any Python 3.11+):

    python3 tools/try_apply.py [--blender min|latest] [--library DIR ...] [FILE.blend]

The profile (golden/try-apply/<build>/profile, which git ignores) holds a copy of KKBP's importer
(../kkbp/importer/kkbp); kkbp-animations is loaded from this repository and registered at startup. Each
--library (by default the Golden libraries of `min`) is added to that profile's asset libraries. Open a
scene with a KKBP character, or import one, then use "Apply to Selected Character" in the Asset
Browser or the KKBP asset shelf.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import build_library  # noqa: E402


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--blender", default="min", choices=sorted(build_library.BLENDERS))
    parser.add_argument("--library", action="append")
    parser.add_argument("blend", nargs="?")
    args = parser.parse_args(argv)
    libraries = args.library or [str(REPO / "golden" / "KK" / "libraries" / "min" / k) for k in ("pose", "animation")]
    profile = REPO / "golden" / "try-apply" / args.blender / "profile"
    shutil.rmtree(profile, ignore_errors=True)
    shutil.copytree(build_library.KKBP, profile / "extensions" / "user_default" / "kkbp",
                    ignore=shutil.ignore_patterns("__pycache__", "wheels"))
    cmd = [str(build_library.BLENDERS[args.blender]), "--python", str(REPO / "tools" / "blender" / "try_apply.py"),
           *([args.blend] if args.blend else []), "--", str(build_library.pillow_wheel()), *libraries]
    return subprocess.call(cmd, env={**os.environ, "BLENDER_USER_RESOURCES": str(profile)})


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
