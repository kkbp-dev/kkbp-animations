"""The steps of a Build that need no Blender, run by the driver on Blender's own Python, never inside
Blender:

    <python> -I worker.py --extension <folder> [--site <folder>]... --result <file> extract --game-folder <install> --out <Bundle Folder> [--nsfw]
    <python> -I worker.py ... plan --bundle <Bundle Folder> --kind pose|animation --out <plan.json> [--nsfw] [--language <code>]... [--leave-out <libraries>]
    <python> -I worker.py ... finish --builds <builds folder>
    <python> -I worker.py ... decode --game-folder <install> --out <Bundle Folder> --jobs <share.json> --parent <pid>

`decode` is one of the extract step's decode workers (jobs/decoders.py), started by the extract step
itself; it stops when the process that started it is gone.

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
        steps = {"extract": extract_step, "plan": plan_step, "finish": finish_step, "decode": decode_step}
        result = steps[args.command](args)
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
    plan.add_argument("--leave-out", help="the libraries' folder: leave out what other Games' libraries hold")
    finish = sub.add_parser("finish")
    finish.add_argument("--builds", required=True)
    decode = sub.add_parser("decode")
    decode.add_argument("--game-folder", required=True)
    decode.add_argument("--out", required=True)
    decode.add_argument("--jobs", required=True)
    decode.add_argument("--parent", type=int, required=True)
    return parser


def extract_step(args) -> dict:
    from kkbp_animations.extractor.characters import write_characters
    from kkbp_animations.extractor.extract import Options, extract

    r = extract(args.game_folder, args.out, Options(nsfw=args.nsfw, characters=write_characters, keep_fresh=True,
                                                    decode=parallel_decoder(args)),
                log=lambda text: print(f"  {text}", flush=True))
    return {"kept": r.kept, "clips": r.clips, "entries": r.entries, "skipped": r.skipped}


def parallel_decoder(args):
    """The extract step's Options.decode: its bundles shared out among decode workers, each a process of
    this script, watched (ADR 0018)."""
    import os

    from kkbp_animations.extractor.extract import work_folder
    from kkbp_animations.jobs import decoders

    def command(share: Path) -> list[str]:
        cmd = [sys.executable, "-I", str(Path(__file__).resolve()), "--extension", args.extension,
               "--result", str(share.with_suffix(".result.json"))]
        for s in args.site:
            cmd += ["--site", s]
        return cmd + ["decode", "--game-folder", args.game_folder, "--out", args.out, "--jobs", str(share),
                      "--parent", str(os.getpid())]

    def decode(out: Path, jobs: list):
        decoders.run(jobs, command, work_folder(Path(out)) / "decoders", notice=lambda t: print(f"  {t}", flush=True))

    return decode


def decode_step(args) -> dict:
    from kkbp_animations.extractor.extract import DecodeJob, decode_jobs
    from kkbp_animations.jobs.driver import alive

    jobs = [DecodeJob(**j) for j in json.loads(Path(args.jobs).read_text(encoding="utf-8"))]
    decode_jobs(args.game_folder, args.out, jobs, log=lambda text: print(text, flush=True),
                cancel=lambda: not alive(args.parent))
    return {"bundles": len(jobs), "clips": sum(len(j.path_ids) for j in jobs)}


def plan_step(args) -> dict:
    from kkbp_animations.builder import plan
    from kkbp_animations.builder.names import NameTables
    from kkbp_animations.bundle.reader import ClipBundle

    from kkbp_animations.builder.overlap import leave_out

    cb = ClipBundle(Path(args.bundle))
    left = leave_out(cb.game, args.kind, Path(args.leave_out)) if args.leave_out else None
    p = plan.make(cb, NameTables.load(cb.game, args.language), args.kind, nsfw=args.nsfw, leave_out=left)
    out = Path(args.out)
    tmp = out.with_name(out.name + ".partial")
    tmp.write_text(p.to_json(), encoding="utf-8", newline="\n")
    tmp.replace(out)
    print(f"  {p.counts['assets']} assets in {len(p.leaves())} catalog leaves, {len(p.unknown)} unknown names",
          flush=True)
    return {"assets": p.counts["assets"], "leaves": len(p.leaves())}


def finish_step(args) -> dict:
    """Set Up's last step: each library's catalog list, every catalog its plan has, the shared catalog file
    written from every library's list (builder/catalogs.py), and each library's Build Report."""
    from kkbp_animations.builder import catalogs, report
    from kkbp_animations.jobs import driver

    folder = Path(args.builds)
    settings = driver.Settings.load(folder)
    state = driver.State.load(folder)
    out = {}
    for kind in driver.KINDS:
        plan = json.loads((folder / kind / "plan.json").read_text(encoding="utf-8"))
        library = settings.library(kind)
        library.mkdir(parents=True, exist_ok=True)
        catalogs.write_list(library, plan["catalogs"])
        data = report.make(settings, kind, plan, state, driver.library_state(library))
        for name, text in ((driver.REPORT_JSON, json.dumps(data, ensure_ascii=False, indent=1) + "\n"),
                           (driver.REPORT_MD, report.markdown(data))):
            (library / name).write_text(text, encoding="utf-8", newline="\n")
        out[kind] = data["assets"]
    catalogs.write_shared(driver.libraries_folder(settings.output))
    return out


def _result(path: str, result: dict, code: int) -> int:
    if "error" in result:
        print(result["error"], flush=True)
        code = code or 2
    Path(path).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
