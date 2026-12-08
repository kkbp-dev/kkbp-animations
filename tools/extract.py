"""Runs the Extractor on a Game install, in a watched process (jobs/memory.py), for developers.

Usage (on a Python with UnityPy, such as KKBP's dev venv):

    ../kkbp/importer/.venv/bin/python -I tools/extract.py GAME_FOLDER BUNDLE_FOLDER [--nsfw] [--no-characters]
        [--parallel] [--no-listing] [--write-listing LISTING]

--parallel decodes in worker processes as a Build does; --no-listing compares every Clip instead of
using the Game's Clip Listing; --write-listing writes a Clip Listing from this extraction (with --nsfw;
tools/write_listing.py does it for the shipped one).

The Bundle Folder is game content: write it outside the repository (ADR 0005).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "extension"))

from kkbp_animations.jobs.memory import Limits, run_watched  # noqa: E402


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("game")
    parser.add_argument("out")
    parser.add_argument("--nsfw", action="store_true")
    parser.add_argument("--no-characters", action="store_true", help="leave the Reference Characters out (unfinished)")
    parser.add_argument("--parallel", action="store_true", help="decode in worker processes, as a Build does")
    parser.add_argument("--no-listing", action="store_true", help="compare every Clip instead of using the Clip Listing")
    parser.add_argument("--write-listing", help="write a Clip Listing from this extraction")
    parser.add_argument("--max-rss-gb", type=float, default=3.0)
    parser.add_argument("--min-available-gb", type=float, default=1.5)
    parser.add_argument("--min-swap-free-gb", type=float, default=6.0)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.worker:
        return worker(args)
    cmd = [sys.executable, "-I", str(Path(__file__).resolve()), args.game, args.out, "--worker"]
    cmd += ["--nsfw"] if args.nsfw else []
    cmd += ["--no-characters"] if args.no_characters else []
    cmd += ["--parallel"] if args.parallel else []
    cmd += ["--no-listing"] if args.no_listing else []
    cmd += ["--write-listing", args.write_listing] if args.write_listing else []
    start = time.time()
    code, peak, reason = run_watched(cmd, Limits(args.max_rss_gb, args.min_available_gb, args.min_swap_free_gb))
    print(f"{'done' if code == 0 else 'failed'}{f' ({reason})' if reason else ''} in {time.time() - start:.0f} s, "
          f"peak {peak / 2**30:.2f} GB")
    return code


def worker(args) -> int:
    from kkbp_animations.extractor.extract import Options, extract

    characters = None
    if not args.no_characters:
        from kkbp_animations.extractor.characters import write_characters
        characters = write_characters
    decode = None
    if args.parallel:
        from kkbp_animations.jobs import worker as job_worker

        decode = job_worker.parallel_decoder(argparse.Namespace(
            extension=str(REPO / "extension"), site=[], game_folder=args.game, out=args.out))
    start = time.time()
    r = extract(args.game, args.out, Options(nsfw=args.nsfw, characters=characters, decode=decode,
                                             listing=not args.no_listing,
                                             write_listing=Path(args.write_listing) if args.write_listing else None),
                log=lambda text: print(f"  [{time.time() - start:6.1f}] {text}", flush=True))
    print(f"  {r.clips} Clips, {r.entries} entries, skipped {r.skipped}, sex conflicts {r.sex_conflicts}, "
          f"bundles decoded {r.decoded_bundles}, reused {r.reused_bundles}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
