"""H Positions and Partners (D6, kk-spike.md 6).

Each HAnime list is one character of one H Position. In the female and male service and insertion
groups, a position's two lists share its number; in the lesbian, multiple-girls and darkness groups
each character has a list of its own, the position's lists numbered one after another (games.py,
`h_groups`). A position's rows are its states, in the same order in every character's list; a state
is a row number every character's list plays. An entry's Partners are the other entries of its state.

Some positions don't follow their group's layout; the Game's data lists them (`h_position_sets`).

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
    """(name, controllers) of every row of the H scene's AnimationInfo lists. KK keeps them as tab-separated
    text, each row naming each controller after the bundle that holds it; KKS as a MonoBehaviour's `param`
    rows, each a name (`nameAnimation`) and its controllers as (assetpath, file) pairs."""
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
        for name, tree in reader.monobehaviours(bundle):
            if not name.startswith("AnimationInfo") or not isinstance(tree.get("param"), list):
                continue
            for row in tree["param"]:
                controllers = set(_asset_files(row))
                if row.get("nameAnimation") and controllers:
                    out.append((row["nameAnimation"], controllers))
    return out


def _asset_files(node) -> list[str]:
    """Every controller a KKS AnimationInfo row names: the file of each {assetpath, file} pair in it."""
    if isinstance(node, dict):
        if str(node.get("assetpath", "")).endswith(".unity3d") and node.get("file"):
            return [node["file"]]
        return [f for v in node.values() for f in _asset_files(v)]
    if isinstance(node, list):
        return [f for v in node for f in _asset_files(v)]
    return []


def positions(lists: list[HList], game: Game, info: list[tuple[str, set[str]]], skips: Skips) -> list[Position]:
    groups = {g: (name, count, layout) for g, name, count, layout in game.h_groups}
    # The Game's position sets first: their lists, in number order, are one position each.
    in_set = {n: i for i, (numbers, _, _) in enumerate(game.h_position_sets) for n in numbers}
    set_lists: dict[int, list[HList]] = {}
    by_group: dict[int, list[HList]] = {}
    for h in lists:
        if h.position in in_set:
            set_lists.setdefault(in_set[h.position], []).append(h)
        else:
            by_group.setdefault(h.group, []).append(h)
    out = []
    for i, chunk in sorted(set_lists.items()):
        _, kind, count = game.h_position_sets[i]
        chunk.sort(key=lambda h: (h.position, h.name))
        if len(chunk) != count:
            raise ListError(f"H Position {[h.name for h in chunk]}: {len(chunk)} lists for {count} characters")
        out.append(Position(_name(chunk, info), kind, chunk, _states(chunk, skips)))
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
    for chunk in out_lists:
        chunk.sort(key=lambda h: (h.group, h.position, h.name))
        kinds = {groups[h.group][0] for h in chunk}
        if len(kinds) != 1:
            raise ListError(f"H Position {[h.name for h in chunk]}: lists of several kinds {sorted(kinds)}")
        count = max(groups[h.group][1] for h in chunk)
        if len(chunk) != count:
            raise ListError(f"H Position {[h.name for h in chunk]}: {len(chunk)} lists for {count} characters")
        out.append(Position(_name(chunk, info), kinds.pop(), chunk, _states(chunk, skips)))
    return out


def _name(chunk: list[HList], info: list[tuple[str, set[str]]]) -> str | None:
    """The name of the one H scene row that names every controller the position plays."""
    controllers = {c for h in chunk for c in h.controllers}
    names = {n for n, cs in info if controllers <= cs}
    return names.pop() if len(names) == 1 else None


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
