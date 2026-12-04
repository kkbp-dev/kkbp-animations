"""Makes the Golden Clips from your own install, checks them, and compares them with the snapshot.

Usage (on a Python with UnityPy, such as KKBP's dev venv):

    ../kkbp/importer/.venv/bin/python -I tools/golden.py                    # extract, deep-check, compare
    ... tools/golden.py --update-snapshot                                  # record the snapshot after an intended change
    ... tools/golden.py --cards FEMALE.png MALE.png                        # other cards than the Built-in Cards (developers)
    ... tools/golden.py --full                                             # the whole install, NSFW on, counts only

The Golden Bundle Folder goes to golden/<Game>/ (ignored by git; ADR 0005), extracted in a process of its
own under the memory watchdog (extension/kkbp_animations/jobs/memory.py). The snapshot,
tests/snapshots/golden/<Game>.json, holds counts, names, hashes and tags only, never game content.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "extension"))
sys.path.insert(0, str(REPO / "extension" / "kkbp_animations"))
sys.path.insert(0, str(REPO / "tools"))

from kkbp_animations.jobs.memory import Limits, run_watched  # noqa: E402

from golden_clips import GAME_FOLDERS, GOLDEN, selector  # noqa: E402

SNAPSHOTS = REPO / "tests" / "snapshots" / "golden"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--game", default="KK", choices=sorted(GOLDEN))
    parser.add_argument("--games-dir", default=os.environ.get("KKBP_GAMES_DIR", str(REPO.parent / "games")))
    parser.add_argument("--out", default=str(REPO / "golden"))
    parser.add_argument("--cards", nargs=2, metavar=("FEMALE", "MALE"))
    parser.add_argument("--full", action="store_true", help="every entry, NSFW on; the snapshot keeps counts only")
    parser.add_argument("--update-snapshot", action="store_true")
    parser.add_argument("--max-rss-gb", type=float, default=3.0)
    parser.add_argument("--min-available-gb", type=float, default=1.5)
    parser.add_argument("--min-swap-free-gb", type=float, default=6.0)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    key = "full" if args.full else "golden"
    folder = Path(args.out) / args.game / key
    if args.worker:
        return worker(args, folder)

    game_root = Path(args.games_dir) / GAME_FOLDERS[args.game]
    if not game_root.is_dir():
        print(f"{game_root} isn't there: no {args.game} install, so no Golden Clips to make")
        return 0
    cmd = [sys.executable, "-I", str(Path(__file__).resolve()), "--worker", "--game", args.game,
           "--games-dir", args.games_dir, "--out", args.out] + (["--full"] if args.full else [])
    if args.cards:
        cmd += ["--cards", *args.cards]
    start = time.time()
    code, peak, reason = run_watched(cmd, Limits(args.max_rss_gb, args.min_available_gb, args.min_swap_free_gb))
    print(f"{key}: {'done' if code == 0 else 'failed'}{f' ({reason})' if reason else ''} in {time.time() - start:.0f} s, "
          f"peak {peak / 2**30:.2f} GB")
    if code != 0:
        return 1

    from bundle import check
    problems = check(folder, deep=True)
    print(f"{key}: {'passes the deep check' if not problems else f'{len(problems)} problems'}")
    for p in problems[:30]:
        print(f"  {p}")
    status = compare_snapshot(args.game, key, summary(folder, counts_only=args.full), args.update_snapshot)
    return 1 if problems else status


def worker(args, folder: Path) -> int:
    from kkbp_animations.extractor.characters import writer
    from kkbp_animations.extractor.extract import Options, extract

    cards = {"female": Path(args.cards[0]), "male": Path(args.cards[1])} if args.cards else None
    options = Options(nsfw=True, select=None if args.full else selector(args.game), characters=writer(cards))
    r = extract(Path(args.games_dir) / GAME_FOLDERS[args.game], folder, options,
                log=lambda text: print(f"  {text}", flush=True))
    print(f"  {r.clips} Clips, {r.entries} entries, skipped {r.skipped}, sex conflicts {r.sex_conflicts}")
    return 0


# --- the snapshot -----------------------------------------------------------------------------------

def summary(path: Path, counts_only: bool) -> dict:
    """What the snapshot holds of a Bundle Folder: counts, names, hashes and tags, no game content."""
    def load(stem):
        return json.loads((path / f"{stem}.json").read_text(encoding="utf-8"))
    manifest = load("manifest")
    clips, entries, blends, positions = (load(s) for s in ("clips", "entries", "blends", "positions"))
    out = {
        "contents": {k: v for k, v in manifest["contents"].items() if k != "bytes"},
        "skipped": {s["reason"]: s["count"] for s in manifest["skipped"]},
        "entries_by_source": dict(sorted(Counter(e["source"] for e in entries["entries"]).items())),
        "clips_by_sex": dict(sorted(Counter(c["sex"] for c in clips["clips"]).items())),
        "origins": sum(len(c["origins"]) for c in clips["clips"]),
        "dropped": dict(sorted(Counter(d["reason"] for c in clips["clips"] for d in c["dropped"]).items())),
        "characters": [{"sex": c["sex"], "card_sha256": c["card_sha256"]} for c in manifest["characters"]],
    }
    for c in manifest["characters"]:
        skel = json.loads((path / "characters" / c["sex"] / "skeleton.json").read_text(encoding="utf-8"))
        mats = json.loads((path / "characters" / c["sex"] / "materials.json").read_text(encoding="utf-8"))
        manifest_c = json.loads((path / "characters" / c["sex"] / "manifest.json").read_text(encoding="utf-8"))
        outfits = {}
        for p in manifest_c["passes"]:
            data = json.loads((path / "characters" / c["sex"] / p["data"]).read_text(encoding="utf-8"))
            outfits["body" if p["outfit"] is None else f"outfit {p['outfit']:02d}"] = len(data["meshes"])
        out[f"character_{c['sex']}"] = {"bones": len(skel["bones"]), "groups": dict(sorted(Counter(b["group"] for b in skel["bones"]).items())),
                                        "materials": sorted(m["id"] for m in mats["materials"]), "meshes": outfits}
    if counts_only:
        return out
    out["clips"] = {c["id"]: {"name": c["name"], "sex": c["sex"], "frames": c["frames"], "loop": c["loop"],
                              "tracks": c["tracks"], "origins": sorted(o["name"] for o in c["origins"])} for c in clips["clips"]}
    out["height_blends"] = sorted(b["id"] for b in blends["height_blends"])
    out["entries"] = [{k: e.get(k) for k in ("source", "controller", "state", "name", "personality")} |
                      {"plays": [p.get("clip") or p.get("height_blend") for p in e["plays"]]} for e in entries["entries"]]
    out["positions"] = [{"name": p["name"], "group": p["group"], "lists": [c["list"] for c in p["characters"]],
                         "states": [s["state"] for s in p["states"]]} for p in positions["positions"]]
    return out


def compare_snapshot(game: str, key: str, now: dict, update: bool) -> int:
    path = SNAPSHOTS / f"{game}.json"
    recorded = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if update:
        recorded[key] = now
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(recorded, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8",
                        newline="\n")
        print(f"recorded {key} in {path.relative_to(REPO)}")
        return 0
    if key not in recorded:
        print(f"{key}: not in the snapshot yet (run with --update-snapshot to record it)")
        return 0
    if recorded[key] == now:
        print(f"{key}: matches the snapshot")
        return 0
    for field in sorted(set(recorded[key]) | set(now)):
        if recorded[key].get(field) != now.get(field):
            print(f"{key}: {field} differs from the snapshot")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
