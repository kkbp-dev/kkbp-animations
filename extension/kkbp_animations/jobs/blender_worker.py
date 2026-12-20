"""The Builder's steps of a Build, run by the driver in its own `blender -b --factory-startup`, with
Blender's preferences in the Build's own folder (BLENDER_USER_CONFIG), so nothing here can change the
user's settings. KKBP is enabled by the module name the user's Blender has it under; kkbp_animations
is imported from its folder, not enabled:

    blender -b --factory-startup --python blender_worker.py -- --extension <folder> --kkbp <module> --result <file> stage --bundle <Bundle Folder> --work <builds folder>
    ...                                                                                            library --plan <plan.json> --library <folder> --carry <carry.json>
    ...                                                                                            build --bundle ... --work ... --plan <plan.json> --library <folder> --file <file> --keys <keys.json>

`library` (Set Up's Stand-ins) needs no KKBP and doesn't enable it. Each `--enabled <module>` names an
extension the user's Blender has enabled (see keep_wheels).
"""

import argparse
import json
import sys
import traceback
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kkbp-animations blender worker")
    parser.add_argument("--extension", required=True)
    parser.add_argument("--kkbp", required=True)
    parser.add_argument("--result", required=True)
    parser.add_argument("--enabled", action="append", default=[])
    sub = parser.add_subparsers(dest="command", required=True)
    stage = sub.add_parser("stage")
    stage.add_argument("--bundle", required=True)
    stage.add_argument("--work", required=True)
    library = sub.add_parser("library")
    for name in ("--plan", "--library", "--carry"):
        library.add_argument(name, required=True)
    build = sub.add_parser("build")
    for name in ("--bundle", "--work", "--plan", "--library", "--file", "--keys"):
        build.add_argument(name, required=True)
    return parser


def keep_wheels(enabled: list[str], kkbp: str):
    """Lists the user's enabled extensions as enabled in this Blender's preferences, without loading them.
    Enabling KKBP makes Blender sync the shared wheels folder (<extensions>/.local, which
    BLENDER_USER_CONFIG doesn't move) to the wheels of the extensions its preferences list as enabled, and
    remove every other wheel. With only KKBP listed, that took this extension's wheels (Pillow, which
    KKBP may use, and UnityPy) and any other extension's from the user's install. With the user's own
    list, the sync finds the wheels as they are and changes nothing. These preferences are in the Build's
    folder: the user's aren't touched."""
    import bpy

    addons = bpy.context.preferences.addons
    for module in enabled:
        if module != kkbp and module not in addons:
            addons.new().module = module


def enable_kkbp(module: str):
    import addon_utils

    if not module:
        raise RuntimeError("The Build's request names no KKBP module: start the Build from the N-panel")
    try:
        # Recorded in this Blender's own preferences only: they are in the Build's folder.
        addon_utils.enable(module, default_set=True, handle_error=_raise)
    except ModuleNotFoundError:
        raise RuntimeError(f"KKBP ({module}) can't be found by a background Blender. Install KKBP into the "
                           f"\"User Default\" or \"blender.org\" repository") from None
    if module not in sys.modules:
        raise RuntimeError(f"KKBP ({module}) didn't load in the background Blender; see the log")


def _raise(e):
    raise e


def run(args) -> dict:
    if args.command == "library":
        from kkbp_animations.builder.blender import build

        carry = json.loads(Path(args.carry).read_text(encoding="utf-8"))
        return build.write_library(Path(args.plan), Path(args.library), carry)
    keep_wheels(args.enabled, args.kkbp)
    enable_kkbp(args.kkbp)
    from kkbp_animations.builder.blender import build

    if args.command == "stage":
        return {"stage": str(build.make_stage(Path(args.bundle), Path(args.work)))}
    keys = json.loads(Path(args.keys).read_text(encoding="utf-8"))
    return build.build_file(Path(args.work), Path(args.plan), args.file, keys, Path(args.library), Path(args.bundle))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = build_parser().parse_args(argv)
    sys.path.insert(0, args.extension)
    try:
        result, code = run(args), 0
    except Exception as e:
        traceback.print_exc()
        result, code = {"error": f"{type(e).__name__}: {e}"}, 1
    Path(args.result).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    sys.stdout.flush()
    sys.exit(code)


if __name__ == "__main__":   # Blender runs --python scripts as __main__
    main()
