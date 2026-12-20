"""The Studio List (D3): its animations, its hand poses and its H animations.

The lists are MonoBehaviours in the Studio info bundles whose `list` field is rows of strings with a
header row in Japanese (games.md, "The Studio List"). Columns are found by their header (games.py).
A list's kind, and the group a category list belongs to, are named only by the list's name:
`Anime_*`, `AnimeGroup_*`, `AnimeCategory_<bundle>_<group>`, `HandAnime_<hand>_*`, `HAnime_*`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .controllers import Blend, Leaf, clips_of
from .drafts import Draft, Skips, plays_of
from .games import Columns, Game
from .reader import ListError, MissingController, Reader

ANIME = re.compile(r"Anime_\d+_\d+_\d+$")
GROUP = re.compile(r"AnimeGroup_\d+$")
CATEGORY = re.compile(r"AnimeCategory_\d+_(\d+)$")
HAND = re.compile(r"HandAnime_(\d+)_\d+$")
H_LIST = re.compile(r"HAnime_\d+_\d+_\d+$")


@dataclass
class HList:
    """One HAnime list: one character of one H Position (kk-spike.md 6)."""
    name: str
    group: int
    position: int
    sex: str
    controllers: tuple[str, ...]   # each row's position controller, or its only one, in row order
    drafts: list[Draft]        # its rows that play Clips, in order


def _rows(tree: dict) -> list[list[str]]:
    return [r["list"] if isinstance(r, dict) else list(r) for r in tree.get("list", [])]


def _table(rows: list[list[str]], columns: Columns, what: str) -> list[dict[str, str]]:
    """The data rows of a list as dicts, found by the header row's text."""
    for i, row in enumerate(rows):
        try:
            index = columns.find(row)
        except ValueError:
            continue
        out = []
        for r in rows[i + 1:]:
            if not r or not r[0].strip().lstrip("-").isdigit():
                continue
            out.append({k: (r[j] if j < len(r) else "") for k, j in index.items()})
        return out
    raise ListError(f"{what}: no header row with the columns {[t for _, t, _ in columns.fields]}")


class StudioList:
    def __init__(self, reader: Reader, game: Game):
        self.reader, self.game = reader, game
        self.groups: dict[int, str] = {}
        self.categories: dict[tuple[int, int], str] = {}
        self.anime: list[dict] = []
        self.hands: list[tuple[str, dict]] = []
        self.h: dict[str, list[dict]] = {}
        for bundle in reader.bundles(game.studio_info):
            for name, tree in reader.monobehaviours(bundle):
                if "list" not in tree:
                    continue
                rows = _rows(tree)
                if GROUP.match(name):
                    for r in _table(rows, game.group_columns, name):
                        self.groups[int(r["no"])] = r["name"]
                elif m := CATEGORY.match(name):
                    for r in _table(rows, game.category_columns, name):
                        self.categories[(int(m[1]), int(r["no"]))] = r["name"]
                elif ANIME.match(name):
                    self.anime += _table(rows, game.anime_columns, name)
                elif m := HAND.match(name):
                    hand = dict(game.hands).get(int(m[1]))
                    if hand is None:
                        raise ListError(f"{name}: the Game's data names no hand for list {m[1]}")
                    self.hands += [(hand, r) for r in _table(rows, game.hand_columns, name)]
                elif H_LIST.match(name):
                    self.h[name] = _table(rows, game.h_columns, name)

    def _plays(self, bundle: str, controller: str, state: str, what: str, skips: Skips, swaps_from=None):
        try:
            c, origins = self.reader.controller(bundle, controller)
        except MissingController as e:
            skips.add("missing_clip", f"{what}: {e}")
            return None, None
        motion = c.states.get(state)
        if motion is None:
            skips.add("missing_clip", f"{what}: {controller} has no state {state!r}")
            return None, c
        if swaps_from is not None:
            motion = swaps_from(motion, origins)
        plays = plays_of(motion, self.game, origins, what)
        if plays is None:
            skips.add("missing_clip", f"{what}: {controller}.{state} plays no Clip in the files")
        return plays, c

    def _sex(self, group: int, category: int, bundle: str, controller: str, state: str) -> str:
        if (group, category) in self.game.male_categories:
            return "male"
        if (group, category) in self.game.mixed_categories:
            c, _ = self.reader.controller(bundle, controller)
            first = clips_of(c.states[state])[0]
            if self.reader.clip_name(bundle, first).startswith(self.game.male_clip_prefixes):
                return "male"
        return "female"

    def animations(self, skips: Skips, layers: set) -> list[Draft]:
        out = []
        for r in sorted(self.anime, key=lambda r: (int(r["group"]), int(r["category"]), int(r["no"]))):
            g, cat, no = int(r["group"]), int(r["category"]), int(r["no"])
            what = f"Studio {g}/{cat}/{no}"
            plays, c = self._plays(r["bundle"], r["controller"], r["state"], what, skips)
            _layers(c, r["bundle"], layers)
            if plays is None:
                continue
            record = {"source": "studio", "group": g, "group_name": self.groups.get(g, str(g)), "category": cat,
                      "category_name": self.categories.get((g, cat), str(cat)), "no": no,
                      "name": r["name"] or r["state"], "nsfw": False, "controller": r["controller"],
                      "state": r["state"]}
            out.append(Draft(record, self._sex(g, cat, r["bundle"], r["controller"], r["state"]), plays))
        return out

    def hand_poses(self, skips: Skips, layers: set) -> list[Draft]:
        out = []
        order = {h: i for i, (_, h) in enumerate(self.game.hands)}
        for hand, r in sorted(self.hands, key=lambda hr: (order[hr[0]], int(hr[1]["no"]))):
            what = f"Studio hand pose {hand} {r['no']}"
            plays, c = self._plays(r["bundle"], r["controller"], r["state"], what, skips)
            _layers(c, r["bundle"], layers)
            if plays is None:
                continue
            record = {"source": "studio_hand", "hand": hand, "no": int(r["no"]), "name": r["name"] or r["state"],
                      "nsfw": False, "controller": r["controller"], "state": r["state"]}
            out.append(Draft(record, "female", plays))
        return out

    def h_lists(self, skips: Skips, layers: set) -> list[HList]:
        out = []
        h_groups = {g[0]: g[1] for g in self.game.h_groups}
        for list_name, rows in sorted(self.h.items(), key=lambda kv: _h_order(kv)):
            if not rows:
                continue
            group, position = int(rows[0]["group"]), int(rows[0]["category"])
            if group not in h_groups:
                raise ListError(f"{list_name}: H group {group} isn't in the Game's data")
            drafts, sexes, controllers = [], set(), []
            group_sex = dict(self.game.h_group_sexes).get(group)
            for i, r in enumerate(rows):
                own = r["position_controller"] or r["controller"]
                if own not in controllers:
                    controllers.append(own)
                sexes.add(group_sex or self._h_sex((r["position_bundle"], r["bundle"]), list_name))
                what = f"{list_name} row {i}"
                swap = None
                if r["position_controller"]:
                    try:
                        swap = self._by_name(r["position_bundle"], r["position_controller"], r["bundle"])
                    except MissingController as e:
                        skips.add("missing_clip", f"{what}: {e}")
                        continue
                plays, c = self._plays(r["bundle"], r["controller"], r["state"], what, skips, swap)
                _layers(c, r["bundle"], layers)
                if plays is None:
                    continue
                record = {"source": "studio_h", "list": list_name, "group": group,
                          "group_name": self.groups.get(group, str(group)), "position": position, "row": i,
                          "name": r["name"] or r["state"], "nsfw": True, "controller": own, "state": r["state"]}
                drafts.append(Draft(record, "", plays))
            if len(sexes) != 1:
                raise ListError(f"{list_name}: rows of several sexes {sorted(sexes)}")
            sex = sexes.pop()
            for d in drafts:
                d.sex = sex
            out.append(HList(list_name, group, position, sex, tuple(controllers), drafts))
        return out

    def _h_sex(self, bundles: tuple[str, str], what: str) -> str:
        """A row's sex from the folder of its position controller's bundle, or else of its base
        controller's: KKS keeps some position controllers in studio/anime/, which holds both sexes."""
        for bundle in bundles:
            for folder, sex in self.game.h_sex_folders:
                if bundle and bundle.startswith(folder):
                    return sex
        raise ListError(f"{what}: {' and '.join(b for b in bundles if b)} are in no folder the Game's data "
                        "gives a sex")

    def _by_name(self, position_bundle: str, position_controller: str, base_bundle: str):
        """Studio plays the position controller over the base, replacing each base Clip by the
        position's Clip of the same name (kk-spike.md 6)."""
        pc, p_origins = self.reader.controller(position_bundle, position_controller)
        by_name = {}
        for ref in pc.clips:
            if ref is not None and ref in p_origins:
                by_name.setdefault(self.reader.clip_name(position_bundle, ref), p_origins[ref])
        reader = self.reader

        def swap(motion, origins):
            def walk(m):
                if isinstance(m, Leaf):
                    if m.clip is None:
                        return m
                    name = reader.clip_name(base_bundle, m.clip)
                    o = by_name.get(name)
                    if o is None:
                        return m
                    key = ("swap", o.bundle, o.path_id)
                    origins[key] = o
                    return Leaf(key)
                return Blend(m.parameter, m.kind, tuple((t, walk(ch)) for t, ch in m.children))
            return walk(motion)
        return swap


def _h_order(kv):
    rows = kv[1]
    if not rows:
        return (0, 0, kv[0])
    return (int(rows[0]["category"]), int(rows[0]["group"]), kv[0])


def _layers(c, bundle: str, layers: set):
    if c is not None and c.other_layers:
        for i in range(c.other_layers):
            layers.add((bundle, c.name, i))

