"""H Positions and Partners (D6, kk-spike.md 6).

Each HAnime list is one character of one H Position. In the female and male service and insertion
groups, a position's two lists share its number; in the lesbian, multiple-girls and darkness groups
each character has a list of its own, the position's lists numbered one after another (games.py,
`h_groups`). A position's rows are its states, in the same order in every character's list; a state
is a row number every character's list plays. An entry's Partners are the other entries of its state.

The position's name is from the H scene's own lists (`AnimationInfo_*`), where one of their rows names
every controller the position plays; otherwise it has none.
"""

from __future__ import annotations

from dataclasses import dataclass

from .drafts import Draft, Skips
from .games import Game
from .reader import ListError, Reader
from .studio import HList


@dataclass
class Position:
    name: str | None
    group: str
    lists: list[HList]                      # the characters, in list order
    states: list[tuple[str, list[Draft]]]   # (state name, one draft per character)


def animation_info(reader: Reader, game: Game) -> list[tuple[str, set[str]]]:
    """(name, controllers) of every row of the H scene's AnimationInfo lists. A row names each controller
    after the bundle that holds it."""
    out = []
    for bundle in reader.bundles(game.h_lists):
        for name, text in reader.text_assets(bundle):
            if not name.startswith("AnimationInfo"):
                continue
            for line in text.splitlines():
                cols = line.split("\t")
                controllers = {cols[i + 1] for i, c in enumerate(cols[:-1])
                               if c.endswith(".unity3d") and cols[i + 1]}
                if cols and cols[0] and controllers:
                    out.append((cols[0], controllers))
    return out


def positions(lists: list[HList], game: Game, info: list[tuple[str, set[str]]], skips: Skips) -> list[Position]:
    groups = {g: (name, count, layout) for g, name, count, layout in game.h_groups}
    by_group: dict[int, list[HList]] = {}
    for h in lists:
        by_group.setdefault(h.group, []).append(h)
    found: list[list[HList]] = []
    for group, members in sorted(by_group.items()):
        _, count, layout = groups[group]
        members = sorted(members, key=lambda h: (h.position, h.name))
        if layout == "consecutive":
            if len(members) % count:
                raise ListError(f"H group {group}: {len(members)} lists don't make positions of {count}")
            found += [members[i:i + count] for i in range(0, len(members), count)]
        else:
            found += [[h] for h in members]
    # "shared": the lists of one number across the groups that share numbers make one position.
    merged: dict[tuple, list[HList]] = {}
    out_lists: list[list[HList]] = []
    for chunk in found:
        h = chunk[0]
        if groups[h.group][2] == "shared" and len(chunk) == 1:
            key = (h.position,)
            if key in merged:
                merged[key].append(h)
                continue
            merged[key] = chunk
        out_lists.append(chunk)
    out = []
    for chunk in out_lists:
        chunk.sort(key=lambda h: (h.group, h.position, h.name))
        kinds = {groups[h.group][0] for h in chunk}
        if len(kinds) != 1:
            raise ListError(f"H Position {[h.name for h in chunk]}: lists of several kinds {sorted(kinds)}")
        count = max(groups[h.group][1] for h in chunk)
        if len(chunk) != count:
            raise ListError(f"H Position {[h.name for h in chunk]}: {len(chunk)} lists for {count} characters")
        controllers = {c for h in chunk for c in h.controllers}
        names = {n for n, cs in info if controllers <= cs}
        name = names.pop() if len(names) == 1 else None
        out.append(Position(name, kinds.pop(), chunk, _states(chunk, skips)))
    return out


def _states(chunk: list[HList], skips: Skips) -> list[tuple[str, list[Draft]]]:
    rows = [{d.record["row"]: d for d in h.drafts} for h in chunk]
    numbers = sorted(set().union(*rows))
    out = []
    for n in numbers:
        drafts = [r.get(n) for r in rows]
        present = [d for d in drafts if d is not None]
        if len(present) != len(drafts):
            for d in present:
                skips.add("missing_clip", f"{d.record['list']} row {n}: its Partner's row plays no Clip")
                d.record["_orphan"] = True
            continue
        states = {d.record["state"] for d in drafts}
        if len(states) != 1:
            raise ListError(f"H Position {[h.name for h in chunk]} row {n}: the characters' states differ: {sorted(states)}")
        out.append((states.pop(), drafts))
    return out
