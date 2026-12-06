"""The steps of a Build that need no Blender, run by the driver on Blender's own Python, never inside
Blender:

    <python> -I worker.py --extension <folder> [--site <folder>]... --result <file> extract --game-folder <install> --out <Bundle Folder> [--nsfw]
    <python> -I worker.py ... plan --bundle <Bundle Folder> --kind pose|animation --out <plan.json> [--nsfw] [--language <code>]...
    <python> -I worker.py ... finish --request <build-request.json>

`--extension` is the folder holding the kkbp_animations package and each `--site` a folder Blender
installed the extension's wheels into (deps.site_folders()). They go on the path before anything of the
extension is imported, since `-I` leaves both out. The result is written as JSON to `--result`.
UnityPy is loaded only here, in the extract step's process.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    sys.path[:0] = [args.extension, *args.site]
    try:
        result = {"extract": extract_step, "plan": plan_step, "finish": finish_step}[args.command](args)
        return _result(args.result, result, 0)
    except Exception as e:   # the whole traceback goes to the log; its last line to the Build Report
        import traceback

        traceback.print_exc()
        return _result(args.result, {"error": f"{type(e).__name__}: {e}"}, 1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kkbp-animations worker")
    parser.add_argument("--extension", required=True)
    parser.add_argument("--site", action="append", default=[])
    parser.add_argument("--result", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    extract = sub.add_parser("extract")
    extract.add_argument("--game-folder", required=True)
    extract.add_argument("--out", required=True)
    extract.add_argument("--nsfw", action="store_true")
    plan = sub.add_parser("plan")
    plan.add_argument("--bundle", required=True)
    plan.add_argument("--kind", choices=("pose", "animation"), required=True)
    plan.add_argument("--out", required=True)
    plan.add_argument("--nsfw", action="store_true")
    plan.add_argument("--language", action="append", default=[])
    finish = sub.add_parser("finish")
    finish.add_argument("--request", required=True)
    return parser


def extract_step(args) -> dict:
    from kkbp_animations.extractor.characters import write_characters
    from kkbp_animations.extractor.extract import Options, extract

    r = extract(args.game_folder, args.out, Options(nsfw=args.nsfw, characters=write_characters, keep_fresh=True),
                log=lambda text: print(f"  {text}", flush=True))
    return {"kept": r.kept, "clips": r.clips, "entries": r.entries, "skipped": r.skipped}


def plan_step(args) -> dict:
    from kkbp_animations.builder import plan
    from kkbp_animations.builder.names import NameTables
    from kkbp_animations.bundle.reader import ClipBundle

    cb = ClipBundle(Path(args.bundle))
    p = plan.make(cb, NameTables.load(cb.game, args.language), args.kind, nsfw=args.nsfw)
    out = Path(args.out)
    tmp = out.with_name(out.name + ".partial")
    tmp.write_text(p.to_json(), encoding="utf-8", newline="\n")
    tmp.replace(out)
    print(f"  {p.counts['assets']} assets in {len(p.leaves())} catalog leaves, {len(p.unknown)} unknown names",
          flush=True)
    return {"assets": p.counts["assets"], "leaves": len(p.leaves())}


def finish_step(args) -> dict:
    from kkbp_animations.builder import catalogs, report
    from kkbp_animations.jobs import driver

    request = driver.Request.load(args.request)
    plan = json.loads((request.folder / "plan.json").read_text(encoding="utf-8"))
    library = driver._library_state(request.library)["leaves"]
    request.library.mkdir(parents=True, exist_ok=True)
    root = catalogs.ROOTS[request.kind]
    held = [f"{root}/{leaf.removesuffix('.blend')}" for leaf in library]   # every leaf the library holds
    (request.library / catalogs.FILE_NAME).write_text(catalogs.catalog_file(held), encoding="utf-8", newline="\n")
    data = report.make(request, plan, driver.State.load(request.folder), library)
    for name, text in ((driver.REPORT_JSON, json.dumps(data, ensure_ascii=False, indent=1) + "\n"),
                       (driver.REPORT_MD, report.markdown(data))):
        (request.library / name).write_text(text, encoding="utf-8", newline="\n")
    return {"assets": data["assets"]["built"]}


def _result(path: str, result: dict, code: int) -> int:
    if "error" in result:
        print(result["error"], flush=True)
        code = code or 2
    Path(path).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
