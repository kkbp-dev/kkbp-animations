"""The Clip Listing (ADR 0018): what a full extraction of the developer's install found, so a user's Set Up
need not decode and compare the game Clips it already knows.

For each bundle that holds a game Clip the Source Lists name: the bundle file's SHA-256 and, for every
such game Clip in it, by its object (path id), the record decoding gave it (its Content Hash, length, loop,
counts, or why it was skipped). And `matches`: for every Clip, the Clips it moves the same as (ADR 0006),
whatever their sex, so the Extractor can merge any subset of game Clips (an SFW Set Up, the Golden
selection) as comparing them would, keeping the first of each set in the Source Lists' order.

A listing is used only when it was written by the same decoder and the same identity rules; a bundle only
when its SHA-256 matches. Never imports bpy or UnityPy.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np

from . import clips as clipdec
from .identity import IDENTITY, ROTATION_DEGREES, TRANSLATION, Rest, fingerprint, rotation_angle, same
from .output import write_bytes

FORMAT = 1
LISTINGS = Path(__file__).resolve().parent.parent / "listings"


@dataclass
class Listing:
    game: str
    bundles: dict[str, dict]           # bundle -> {"sha256": str, "clips": {path id: record}}
    matches: dict[str, set[str]]       # Clip id -> the Clip ids it moves the same as

    def records(self, bundle: str, digest: str) -> dict[str, dict] | None:
        """The listed records of a bundle whose file is the one listed, or None."""
        b = self.bundles.get(bundle)
        return b["clips"] if b is not None and b["sha256"] == digest else None

    def matching(self, clip_id: str) -> set[str]:
        return self.matches.get(clip_id, set())


def path_for(game: str) -> Path:
    return LISTINGS / f"{game}.json"


def shipped(game: str, path: Path | None = None) -> Listing | None:
    """The Game's listing, or None where there is none or it was written under other rules."""
    path = path or path_for(game)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (data.get("format"), data.get("game"), data.get("decoder"), data.get("identity")) != \
            (FORMAT, game, clipdec.DECODER, IDENTITY):
        return None
    return Listing(game, data["bundles"], {k: set(v) for k, v in data["matches"].items()})


def write(path: Path, game: str, bundles: dict[str, tuple[str, dict[str, dict]]], matches: dict[str, set[str]]):
    """`bundles`: bundle -> (SHA-256, {path id: record}). One bundle a line, sorted, so a new listing's
    diff shows which bundles changed."""
    head = {"format": FORMAT, "game": game, "decoder": clipdec.DECODER, "identity": IDENTITY}
    lines = ["{" + ",".join(f"{json.dumps(k)}:{json.dumps(v)}" for k, v in head.items()) + ',"bundles":{']
    items = sorted(bundles.items())
    for n, (bundle, (digest, records)) in enumerate(items):
        clips = {k: records[k] for k in sorted(records, key=int)}
        entry = json.dumps({"sha256": digest, "clips": clips}, ensure_ascii=False, separators=(",", ":"))
        lines.append(f"{json.dumps(bundle)}:{entry}" + ("," if n < len(items) - 1 else ""))
    lines.append('},"matches":{')
    pairs = sorted((k, sorted(v)) for k, v in matches.items() if v)
    for n, (k, v) in enumerate(pairs):
        lines.append(f"{json.dumps(k)}:{json.dumps(v)}" + ("," if n < len(pairs) - 1 else ""))
    lines.append("}}")
    write_bytes(path, ("\n".join(lines) + "\n").encode("utf-8"))


def compute_matches(clips: dict[str, tuple[int, bool]], load: Callable[[str], dict], rest: Rest, *,
                    log: Callable[[str], None] = print) -> dict[str, set[str]]:
    """Every pair of Clips (id -> (frames, loop)) that move the same (ADR 0006): Clips of one length and
    loop flag whose fingerprints agree, compared in full. Slow, for the developer tool only."""
    groups: dict[tuple[int, bool], list[str]] = {}
    for cid, key in clips.items():
        groups.setdefault(key, []).append(cid)
    matches: dict[str, set[str]] = {}
    compared = 0
    n = 0
    for (frames, _), ids in sorted(groups.items()):
        ids.sort()
        fps = np.stack([fingerprint(load(cid), frames, rest) for cid in ids])
        m = len(rest.fingerprint_bones) * 3
        rot = fps[:, :4 * m].reshape(len(ids), m, 4)
        tra = fps[:, 4 * m:].reshape(len(ids), m, 3)
        for i in range(len(ids) - 1):
            ok = (rotation_angle(rot[i + 1:], rot[i][None]).max(axis=1) <= ROTATION_DEGREES) & \
                 (np.linalg.norm(tra[i + 1:] - tra[i][None], axis=2).max(axis=1) <= TRANSLATION)
            near = np.flatnonzero(ok)
            if not len(near):
                continue
            mine = load(ids[i])
            for j in near:
                other = ids[i + 1 + j]
                compared += 1
                if same(mine, load(other), rest):
                    matches.setdefault(ids[i], set()).add(other)
                    matches.setdefault(other, set()).add(ids[i])
        n += len(ids)
        log(f"  matched {n}/{len(clips)} Clips: {compared} full comparisons")
    return matches
