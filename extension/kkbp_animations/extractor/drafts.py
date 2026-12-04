"""Source List entries before their Clips are decoded.

A `Draft` is an entry's own fields (entries.schema.json, without `plays`), the sex of the Clips it
plays, and what it plays as game Clips (`Origin`s). Once the Clips are decoded and told apart
(ADR 0006), extract.py turns drafts into the entries of entries.json.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .controllers import ControllerError, HeightMembers, Motion, Plays, flatten
from .games import Game
from .reader import Origin
from .unity import Ref


@dataclass(frozen=True)
class Members:
    """A Height Blend of game Clips."""
    members: tuple[tuple[float, Origin], ...]
    other_height: float | None = None


Item = Origin | Members


@dataclass
class Draft:
    record: dict                                   # the entry's fields, `plays` left out
    sex: str
    plays: tuple[tuple[str | None, float | None, Item], ...]

    @property
    def source(self) -> str:
        return self.record["source"]

    def origins(self) -> list[Origin]:
        out = []
        for _, _, item in self.plays:
            out += [o for _, o in item.members] if isinstance(item, Members) else [item]
        return out


@dataclass
class Skips:
    """What the Source Lists named but the bundle can't carry, by skip reason."""
    counts: Counter = field(default_factory=Counter)
    examples: dict = field(default_factory=dict)

    def add(self, reason: str, what: str, n: int = 1):
        self.counts[reason] += n
        self.examples.setdefault(reason, []).append(what)


def plays_of(motion: Motion, game: Game, origins: dict[Ref, Origin], what: str) -> tuple | None:
    """What a state's motion plays as game Clips, or None when it names no Clip that is in the files."""
    try:
        plays: Plays | None = flatten(motion, height=game.height_parameter, other_height=game.other_height_parameter,
                                      variants=dict(game.variant_parameters), other_at=game.other_height_at)
    except ControllerError as e:
        raise ControllerError(f"{what}: {e}") from None
    if plays is None:
        return None

    def item(x):
        if isinstance(x, HeightMembers):
            if any(r not in origins for _, r in x.members):
                return None
            return Members(tuple((t, origins[r]) for t, r in x.members), x.other_height)
        return origins.get(x)

    out = []
    for parameter, value, x in plays.items:
        it = item(x)
        if it is None:
            return None
        out.append((parameter, value, it))
    return tuple(out)
