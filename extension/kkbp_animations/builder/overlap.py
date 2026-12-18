"""Game Overlaps (ADR 0027): the Clips a Game has that another Game has too, so a library can leave out
what the other Game's library of the same kind, in the same asset library, already holds.

KKS's Source Lists hold most of KK's Studio and H entries, playing KKS's own copies of KK's Clips. A Game
Overlap, shipped with the extension and written on the developer's machine from whole extractions of both
Games (tools/game_overlap.py), names each of the Game's Clips the other Game has, by Content Hash, and
whether an SFW entry of the other Game plays it. At Set Up, with "Leave out what other Games have" on, an
asset is left out when the other Game's library of its kind is in the libraries' folder and every Clip the
asset plays is the other Game's: an SFW one, or any when that library was set up with NSFW. Its Hand
Shapes, and the hand-made ones, go with it: the other library has them. Never imports bpy.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from . import catalogs

FORMAT = 1
OVERLAPS = Path(__file__).resolve().parent.parent / "listings" / "overlap"


@dataclass
class Overlap:
    game: str
    other: str
    clips: dict[str, bool]   # Clip id -> whether an SFW entry of the other Game plays it


def shipped(game: str, folder: Path | None = None) -> list[Overlap]:
    """The Game's overlaps with other Games, those written by today's decoder and identity rules: the Content
    Hashes they name are the ones a Set Up gives."""
    from ..extractor.clips import DECODER        # numpy: only where an overlap is read, not where plan is
    from ..extractor.identity import IDENTITY

    out = []
    for path in sorted((folder or OVERLAPS).glob(f"{game}-*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (data.get("format"), data.get("game"), data.get("decoder"), data.get("identity")) == \
                (FORMAT, game, DECODER, IDENTITY):
            out.append(Overlap(game, data["other"], {k: bool(v) for k, v in data["clips"].items()}))
    return out


def other_games(game: str, folder: Path | None = None) -> list[str]:
    """The Games the Game has a shipped overlap with, by their files' names, without reading them."""
    return sorted(p.stem.split("-", 1)[1] for p in (folder or OVERLAPS).glob(f"{game}-*.json"))


@dataclass
class LeaveOut:
    clips: frozenset = frozenset()   # Clip ids an asset may be left out for
    games: tuple = ()                # the other Games whose libraries hold them

    def __bool__(self) -> bool:
        return bool(self.games)


def leave_out(game: str, kind: str, libraries: Path, overlaps: list[Overlap] | None = None) -> LeaveOut:
    """What a library of `game` and `kind` leaves out for the other Games' libraries of that kind in the
    libraries' folder. A library counts once Set Up has written its catalog list; it was set up with NSFW
    when an NSFW catalog is in it."""
    clips, games = set(), []
    for o in shipped(game) if overlaps is None else overlaps:
        other = Path(libraries) / catalogs.root(o.other, kind)
        try:
            listed = json.loads((other / catalogs.LIST_NAME).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        nsfw = any("/NSFW" in p for p in listed)
        clips.update(c for c, sfw in o.clips.items() if sfw or nsfw)
        games.append(o.other)
    return LeaveOut(frozenset(clips), tuple(games))
