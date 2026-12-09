"""Writes a Game's thumbnail pack (ADR 0017), `extension/kkbp_animations/thumbnails/<Game>.zip`, from a
full Build's Pose Library: each asset's preview as `<asset key>.webp`, 256 px, WebP quality 85, without
the Stand-in's mark (Set Up draws it on).

Usage (Python with Pillow and numpy, such as KKBP's dev venv; Blender reads the library):

    ../kkbp/importer/.venv/bin/python -I tools/render_thumbnails.py LIBRARY PLAN [--game KK] [--blender min]

LIBRARY is the full Build's Pose Library folder and PLAN its plan.json (under `Clip Bundles/builds/<Game>/`),
which names each asset's key. With --add, the pack keeps its thumbnails and gets those of the assets the
library has built (a Build of some catalog leaves, such as SFW/Hands for new Hand Shapes, ADR 0019), a new
picture replacing an old one of the same key. Stand-ins are never read. One set serves both libraries: an Animation's thumbnail is its middle frame,
which is its Pose. Commit the zip through LFS. Renders the set again only in the sense that it reads a new
full Build's previews; make that Build first, with NSFW, when the Reference Characters, the thumbnails' look
or the Name Tables' camera angles change (about 2 h), with --sfw-thumbnails so every thumbnail shows Outfit 00:
tools/build_library.py BUNDLE "<out>/KK Poses" --kind pose --nsfw --sfw-thumbnails --work <new folder>.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import build_library  # noqa: E402

DUMP = REPO / "tools" / "blender" / "dump_previews.py"
OUT = REPO / "extension" / "kkbp_animations" / "thumbnails"
QUALITY = 85
STAMP = (2026, 1, 1, 0, 0, 0)   # a fixed date in the zip, so the same pictures make the same file


def keys_of(plan: dict) -> dict[tuple[str, str], str]:
    """(library file, asset name) -> asset key, for plans that split leaves into files and those that don't."""
    return {(a.get("file") or a["leaf"], a["name"]): a["key"] for a in plan["assets"]}


def webp(pixels: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(pixels, "RGBA").save(buf, "WEBP", quality=QUALITY, method=6)
    return buf.getvalue()


def main(argv) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("library", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--game", default="KK")
    parser.add_argument("--blender", choices=sorted(build_library.BLENDERS), default="min")
    parser.add_argument("--add", action="store_true", help="keep the pack's thumbnails and add the built assets'")
    args = parser.parse_args(argv)
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    keys = keys_of(plan)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        profile = tmp / "profile"
        profile.mkdir()
        env = {**os.environ, "BLENDER_USER_RESOURCES": str(profile)}
        cmd = [str(build_library.BLENDERS[args.blender]), "--background", "--factory-startup",
               "--python-exit-code", "1", "--python", str(DUMP), "--", str(args.library), str(tmp / "dump")]
        if subprocess.run(cmd, env=env).returncode != 0:
            print("Blender failed to read the library")
            return 1
        found: dict[str, bytes] = {}
        unplanned = []
        for npz in sorted((tmp / "dump").rglob("*.npz")):
            rel = npz.relative_to(tmp / "dump").with_suffix(".blend").as_posix()
            data = np.load(npz)
            for name, pixels in zip(data["names"], data["pixels"]):
                key = keys.get((rel, str(name)))
                if key is None:
                    unplanned.append(f"{rel}: {name}")
                elif key not in found:
                    found[key] = webp(pixels)
    target = OUT / f"{args.game}.zip"
    added = len(found)
    if args.add and target.is_file():
        with zipfile.ZipFile(target) as old:
            kept = {n.removesuffix(".webp"): old.read(n) for n in old.namelist()}
        found = {**kept, **found}
    missing = sorted({k for k in keys.values()} - set(found))
    target.parent.mkdir(parents=True, exist_ok=True)
    new = target.with_suffix(".zip.new")
    with zipfile.ZipFile(new, "w", zipfile.ZIP_STORED) as z:
        for key in sorted(found):
            z.writestr(zipfile.ZipInfo(f"{key}.webp", STAMP), found[key])
    new.replace(target)
    size = target.stat().st_size
    print(f"wrote {target}: {len(found)} thumbnails ({added} from this library), {size / 1e6:.1f} MB, "
          f"{size / max(1, len(found)) / 1e3:.1f} KB each")
    if unplanned:
        print(f"{len(unplanned)} actions the plan doesn't name (left out), such as {unplanned[:3]}")
    if missing:
        print(f"{len(missing)} planned assets without a preview, such as {missing[:3]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
