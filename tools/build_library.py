"""Builds a Pose Library or an Animation Library from a Bundle Folder, one Blender at a time, under the
memory watchdog: D21's steps for developers, without the driver's queue.

Usage (any Python 3.11+; Blender does the building):

    python3 tools/build_library.py BUNDLE_FOLDER LIBRARY_FOLDER --kind pose [--nsfw] [--languages ja_JP]
           [--blender min|latest] [--work WORK] [--leaf SFW/Standing.blend ...] [--no-thumbnails]
           [--sfw-thumbnails]

The plan is made here (builder/plan.py, no Blender), then Blender makes the stage, writes every library
file as Stand-ins (ADR 0016), and builds the files of the leaves asked for (all by default), each in a
process of its own, with a throwaway profile holding a copy of ../kkbp/importer/kkbp: nothing is
installed into Blender or your profile. The library is game content: write it outside the repository.
--sfw-thumbnails renders every thumbnail in Outfit 00, NSFW assets too: the build that the shipped
thumbnail pack is made from.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "extension"))

from kkbp_animations.bundle.reader import ClipBundle  # noqa: E402
from kkbp_animations.builder import catalogs, plan  # noqa: E402
from kkbp_animations.builder.names import NameTables  # noqa: E402
from kkbp_animations.jobs import driver  # noqa: E402
from kkbp_animations.jobs.memory import BUILD, run_watched  # noqa: E402

BLENDERS = {"min": Path.home() / ".local/opt/blender-5.2.2/blender",
            "latest": Path(os.environ.get("KKBP_BLENDER_LATEST", "/snap/blender/current/blender"))}
KKBP = REPO.parent / "kkbp" / "importer" / "kkbp"
STEP = REPO / "tools" / "blender" / "build_step.py"


def pillow_wheel() -> Path:
    found = sorted((REPO.parent / "kkbp" / "importer" / "tests" / ".work" / "wheels").glob("pillow-*.whl"))
    if not found:
        sys.exit("no Pillow wheel in ../kkbp/importer/tests/.work/wheels: run KKBP's test setup once")
    return found[-1]


def make_plan(bundle: Path, kind: str, nsfw: bool, languages) -> plan.Plan:
    cb = ClipBundle(bundle)
    tables = NameTables.load(cb.game, languages)
    return plan.make(cb, tables, kind, nsfw=nsfw)


def build(bundle: Path, library: Path, kind: str, *, nsfw=False, languages=(), blender="min", work=None,
          leaves=None, thumbnails=True, sfw_thumbnails=False, log=print) -> dict:
    bundle, library = bundle.resolve(), library.resolve()
    work = (work or library.parent / f"{library.name} build").resolve()
    work.mkdir(parents=True, exist_ok=True)
    started = time.time()
    p = make_plan(bundle, kind, nsfw, languages)
    plan_file = work / "plan.json"
    plan_file.write_text(p.to_json(), encoding="utf-8")
    log(f"plan: {p.counts['assets']} assets in {len(p.leaves())} leaves, {len(p.unknown)} unknown names "
        f"({time.time() - started:.0f} s)")
    profile = work / f"profile-{blender}"
    shutil.rmtree(profile, ignore_errors=True)
    shutil.copytree(KKBP, profile / "extensions" / "user_default" / "kkbp",
                    ignore=shutil.ignore_patterns("__pycache__", "wheels"))
    env = {**os.environ, "BLENDER_USER_RESOURCES": str(profile)}
    wheel = str(pillow_wheel())

    def step(name, *args):
        report = work / "reports" / f"{name.replace('/', '_')}.json"
        cmd = [str(BLENDERS[blender]), "--background", "--factory-startup", "--python-exit-code", "1",
               "--python", str(STEP), "--", str(report), wheel, *args]
        t0 = time.time()
        with open(work / "reports" / f"{name.replace('/', '_')}.log", "w") as out:
            code, peak, reason = run_watched(cmd, BUILD, env=env, stdout=out, stderr=out)
        result = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {"ok": False}
        result.update(seconds=round(time.time() - t0, 1), peak_gb=round(peak / 2**30, 2), exit=code, stopped=reason)
        log(f"{name}: {'done' if result.get('ok') else 'FAILED'} in {result['seconds']} s, peak {result['peak_gb']} GB"
            + (f" ({reason})" if reason else ""))
        if not result.get("ok"):
            log(result.get("error", f"see {report.with_suffix('.log')}"))
        return result

    (work / "reports").mkdir(exist_ok=True)
    results = {"stage": step("stage", "stage", str(bundle), str(work))}
    if results["stage"].get("ok"):
        library.mkdir(parents=True, exist_ok=True)
        results["library"] = step("library", "library", str(plan_file), str(library))
    if results.get("library", {}).get("ok"):
        wanted = set(leaves or p.leaves())
        files: dict[str, list[str]] = {}
        for a in p.assets:
            if any(driver.covers(leaf, a.leaf) for leaf in wanted):
                files.setdefault(a.file, []).append(a.key)
        for file, keys in sorted(files.items()):
            keys_file = work / "reports" / f"{file.replace('/', '_')}.keys.json"
            keys_file.write_text(json.dumps(keys), encoding="utf-8")
            results[file] = step(file, "build", str(bundle), str(work), str(plan_file), file, str(library),
                                 str(keys_file), *([] if thumbnails else ["--no-thumbnails"]),
                                 *(["--sfw-thumbnails"] if sfw_thumbnails else []))
    library.mkdir(parents=True, exist_ok=True)
    (library / catalogs.FILE_NAME).write_text(catalogs.catalog_file(p.catalogs), encoding="utf-8", newline="\n")
    report = {"kind": kind, "blender": blender, "counts": p.counts, "unknown": [list(u) for u in p.unknown],
              "steps": results, "seconds": round(time.time() - started, 1)}
    (work / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("bundle", type=Path)
    parser.add_argument("library", type=Path)
    parser.add_argument("--kind", choices=("pose", "animation"), required=True)
    parser.add_argument("--nsfw", action="store_true")
    parser.add_argument("--languages", nargs="*", default=[])
    parser.add_argument("--blender", choices=sorted(BLENDERS), default="min")
    parser.add_argument("--work", type=Path)
    parser.add_argument("--leaf", action="append", dest="leaves")
    parser.add_argument("--no-thumbnails", action="store_true")
    parser.add_argument("--sfw-thumbnails", action="store_true", help="every thumbnail in Outfit 00")
    args = parser.parse_args(argv)
    report = build(args.bundle, args.library, args.kind, nsfw=args.nsfw, languages=args.languages,
                   blender=args.blender, work=args.work, leaves=args.leaves, thumbnails=not args.no_thumbnails,
                   sfw_thumbnails=args.sfw_thumbnails)
    failed = [k for k, v in report["steps"].items() if not v.get("ok")]
    print(f"{'FAILED: ' + ', '.join(failed) if failed else 'built'} in {report['seconds']} s")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
