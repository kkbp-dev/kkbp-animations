"""Writes a Game Overlap: which of a Game's Clips another Game has too (ADR 0027), for developers.

Usage: <python with numpy> -I tools/game_overlap.py OTHER_BUNDLE BUNDLE OUT.json

    ../kkbp/importer/.venv/bin/python -I tools/game_overlap.py "<KK Bundle Folder>" "<KKS Bundle Folder>" \
        extension/kkbp_animations/listings/overlap/KKS-KK.json

Both Bundle Folders are whole extractions with NSFW. A Clip of BUNDLE is in OTHER_BUNDLE when a Clip there
of its name, sex, length and loop flag moves the same, as the Extractor tells Clips apart (ADR 0006): KKS
holds copies of KK's Clips, saved again by a newer Unity, so they are close, not the same bytes.
The file names each such Clip of BUNDLE by its Content Hash, with whether an SFW entry of the other Game
plays it (builder/overlap.py); it holds hashes only (ADR 0005).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "extension" / "kkbp_animations"))

from bundle.reader import ClipBundle  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "extension"))

from kkbp_animations.builder.overlap import FORMAT  # noqa: E402
from kkbp_animations.extractor.clips import DECODER  # noqa: E402
from kkbp_animations.extractor.identity import IDENTITY, Rest, rotation_angle, same  # noqa: E402


def sfw_clips(cb: ClipBundle) -> set[str]:
    """The Clips an SFW entry plays, directly or as a member of a Height Blend."""
    out = set()
    for e in cb.entries:
        if e["nsfw"]:
            continue
        for p in e["plays"]:
            if "clip" in p:
                out.add(p["clip"])
            else:
                out.update(m["clip"] for m in cb.blends[p["height_blend"]]["members"])
    return out


def rest_of(cb: ClipBundle) -> Rest:
    return Rest.of([b.translation for b in cb.bones], [b.rotation for b in cb.bones], [b.scale for b in cb.bones],
                   [b.parent for b in cb.bones])


def tracks(cb: ClipBundle, clip_id: str, index: dict[str, int]) -> dict:
    """A Clip's tracks for identity.same, by the bone indices of `index` (bone name to index)."""
    return {(index[cb.bones[t.bone].name], t.attribute): np.asarray(t.values, dtype=np.float32)
            for t in cb.tracks(clip_id)}


def largest_rotation(a: dict, b: dict) -> float:
    """The largest rotation between tracks both Clips have, in degrees: how close a match is."""
    worst = 0.0
    for key, x in a.items():
        y = b.get(key)
        if key[1] != "rotation" or y is None:
            continue
        n = max(len(x), len(y))
        x2 = np.broadcast_to(x, (n, 4)) if len(x) == 1 else x
        y2 = np.broadcast_to(y, (n, 4)) if len(y) == 1 else y
        worst = max(worst, float(rotation_angle(x2.astype(float), y2.astype(float)).max()))
    return worst


def overlap(other: ClipBundle, own: ClipBundle) -> tuple[dict, dict]:
    if [b.name for b in other.bones] != [b.name for b in own.bones]:
        raise SystemExit("the two Games' skeletons differ: their Clips can't be compared")
    index = {b.name: b.index for b in own.bones}
    rest = rest_of(own)
    by_key = defaultdict(list)
    for cid, c in other.clips.items():
        by_key[(c["name"], c["sex"], c["frames"], c["loop"])].append(cid)
    other_sfw = sfw_clips(other)
    found, stats, worst = {}, Counter(), 0.0
    loaded: dict[str, dict] = {}
    for cid, c in sorted(own.clips.items()):
        candidates = by_key.get((c["name"], c["sex"], c["frames"], c["loop"]), [])
        if not candidates:
            stats["no_namesake"] += 1
            continue
        mine = tracks(own, cid, index)
        for o in candidates:
            if o not in loaded:
                if len(loaded) > 2000:
                    loaded.clear()
                loaded[o] = tracks(other, o, index)
            if same(mine, loaded[o], rest):
                found[cid] = {"sfw": o in other_sfw}
                worst = max(worst, largest_rotation(mine, loaded[o]))
                stats["same"] += 1
                break
        else:
            stats["moves_differently"] += 1
    summary = {"clips": len(own.clips), **stats, "largest_rotation_degrees": round(worst, 4),
               "sfw_in_other": sum(v["sfw"] for v in found.values())}
    return found, summary


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("other")
    parser.add_argument("bundle")
    parser.add_argument("out")
    args = parser.parse_args(argv)
    other, own = ClipBundle(args.other, checked=False), ClipBundle(args.bundle, checked=False)
    if not (other.nsfw and own.nsfw):
        parser.error("both Bundle Folders must be whole extractions with NSFW")
    found, summary = overlap(other, own)
    data = {"format": FORMAT, "game": own.game, "other": other.game, "decoder": DECODER, "identity": IDENTITY,
            "clips": {k: v["sfw"] for k, v in sorted(found.items())}}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=0, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
