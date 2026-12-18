"""The Name Tables (D13, D14): the English names of assets, catalogs and tag words, the Posture
corrections, the SFW catalogs other than the Posture (ADR 0020), the sub-catalogs of a Posture (ADR 0025)
and the camera angles, curated per Game in names/<Game>.toml, and the tag words in other languages in
names/languages/<locale>.toml. This module only reads them. Never imports bpy.

The tables find an entry by its identity in its Source List, never by its Japanese text (a translation
mod can change the text; KKBP's ADR 0004): its `key`.

    studio/<group>/<category>/<no>    a Studio animation
    hand/<no>                         a Studio hand pose (the same name for either hand)
    maker/<no>                        a maker pose
    story/<controller>/<state>        a story mode state (a personality's controller is `c<number>`)
    h/<list>/<row>                    an H row; H rows are named from their position and state instead

`[catalogs]` and `[subcatalogs.<Posture>]` rows can also name a whole Studio category
(`studio/<group>/<category>`), a Studio group (`studio/<group>`), a story state for every personality
(`story/base/<state>`) or a whole Source List (`maker`, `story`); the most specific row wins.

An entry the tables don't name gets a fallback name from what they do know, and is reported (`unknown`).

The Hand Shapes (ADR 0019) are named here too: `[hand_shapes]` maps a name to the entry whose Pose it is
and the hand the game poses. The hand-made ones are in names/hand_made.json (builder/shapes.py).
"""

from __future__ import annotations

import tomllib
from pathlib import Path

from .postures import POSTURES

TABLES = Path(__file__).resolve().parent.parent / "names"
# Blender's locales with a table of tag words (KKBP's languages); Blender's two Portuguese share one.
LANGUAGES = {"de_DE": "de_DE", "es": "es", "fr_FR": "fr_FR", "id_ID": "id_ID", "ja_JP": "ja_JP", "pt_BR": "pt_BR",
             "pt_PT": "pt_BR", "ru_RU": "ru_RU", "th_TH": "th_TH", "zh_HANS": "zh_HANS"}
HANDS = ("left", "right")
# SFW catalogs the plan makes itself: a `[catalogs]` row can't name one.
OWN_CATALOGS = ("Hands", *POSTURES)
CAMERAS = ("three_quarter", "front", "side", "back", "top", "palm", "knuckles")
# The tag words every library has, in English; the languages' tables translate each of them.
WORDS = ("SFW", "NSFW", "female", "male", "loop", "once", "still", "hands open", "hands relaxed", "fists",
         "left hand open", "left hand relaxed", "left fist", "right hand open", "right hand relaxed", "right fist",
         "hand pose")


def entry_key(e: dict) -> str:
    s = e["source"]
    if s == "studio":
        return f"studio/{e['group']}/{e['category']}/{e['no']}"
    if s == "studio_hand":
        return f"hand/{e['no']}"
    if s == "maker":
        return f"maker/{e['no']}"
    if s == "story":
        return f"story/{e['controller']}/{e['state']}"
    return f"h/{e['list']}/{e['row']}"


def _path_safe(name: str) -> bool:
    """Whether a name can be a level of a catalog path: Blender's catalog file splits on '/' and ':'."""
    return "/" not in name and ":" not in name


def _keys(e: dict) -> list[str]:
    """The entry's key, and for a personality's own story state also the shared state's, which the
    tables use for every personality."""
    keys = [entry_key(e)]
    if e["source"] == "story" and e["personality"] is not None:
        keys.append(f"story/base/{e['state']}")
    return keys


def _wider_keys(e: dict) -> list[str]:
    """The keys a catalog row can name an entry by, the most specific first."""
    keys = _keys(e)
    if e["source"] == "studio":
        keys += [f"studio/{e['group']}/{e['category']}", f"studio/{e['group']}"]
    return keys + [{"studio_hand": "hand"}.get(e["source"], e["source"])]


class NameTables:
    def __init__(self, data: dict, languages: dict[str, dict] | None = None, source: str = "<tables>"):
        self.source = source
        studio = data.get("studio", {})
        self.groups: dict[str, str] = studio.get("groups", {})
        self.categories: dict[str, str] = studio.get("categories", {})
        self.studio: dict[str, str] = studio.get("entries", {})
        self.hands: dict[str, str] = data.get("hands", {})
        self.maker: dict[str, str] = data.get("maker", {})
        story = data.get("story", {})
        self.story_states: dict[str, str] = story.get("states", {})
        self.actions: dict[str, str] = story.get("actions", {})
        self.personalities: dict[str, str] = story.get("personalities", {})
        h = data.get("h", {})
        self.positions: dict[str, str] = h.get("positions", {})
        bad = sorted(k for k, v in self.positions.items() if not _path_safe(v))
        if bad:   # an H Position's name is part of a catalog path (ADR 0021)
            raise ValueError(f"{source}: H Positions {bad} have a '/' or ':' in their names")
        self.h_states: dict[str, str] = h.get("states", {})
        self.h_rows: dict[str, str] = h.get("rows", {})
        self.kinds: dict[str, str] = h.get("kinds", {})
        self.variants: dict[str, dict[str, str]] = data.get("variants", {})
        self.sources: dict[str, str] = data.get("sources", {})
        self.postures: dict[str, str] = data.get("postures", {})
        self.catalogs: dict[str, str] = data.get("catalogs", {})
        bad = sorted(k for k, v in self.catalogs.items()
                     if not isinstance(v, str) or not v.strip() or not _path_safe(v) or v in OWN_CATALOGS)
        if bad:
            raise ValueError(f"{source}: catalogs {bad} need a catalog name of their own, without '/' or ':', "
                             f"other than {', '.join(OWN_CATALOGS)}")
        self.subcatalogs: dict[str, dict[str, str]] = data.get("subcatalogs", {})
        bad = sorted(p for p in self.subcatalogs if p not in POSTURES)
        if bad:
            raise ValueError(f"{source}: subcatalogs of {bad}, which aren't Postures ({', '.join(POSTURES)})")
        bad = sorted(f"{p}: {k}" for p, rows in self.subcatalogs.items() for k, v in rows.items()
                     if not isinstance(v, str) or not v.strip() or not _path_safe(v))
        if bad:   # a sub-catalog's name is part of a catalog path (ADR 0025)
            raise ValueError(f"{source}: subcatalogs {bad} need a name without '/' or ':'")
        self.cameras: dict[str, str] = data.get("cameras", {})
        bad = sorted(v for v in self.cameras.values() if v not in CAMERAS)
        if bad:
            raise ValueError(f"{source}: unknown camera angles {bad}; use one of {', '.join(CAMERAS)}")
        self.hand_shapes: dict[str, dict] = data.get("hand_shapes", {})
        bad = sorted(n for n, row in self.hand_shapes.items()
                     if not isinstance(row.get("entry"), str) or row.get("hand") not in HANDS)
        if bad:
            raise ValueError(f"{source}: Hand Shapes {bad} need an entry key and a hand ({' or '.join(HANDS)})")
        self.languages = languages or {}
        self.unknown: set[tuple[str, str]] = set()   # (what, key) the tables didn't name

    @classmethod
    def load(cls, game: str, languages=(), folder: Path = TABLES) -> "NameTables":
        path = folder / f"{game}.toml"
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        words = {}
        for locale in languages:   # a locale with no table, such as English, adds nothing
            table = LANGUAGES.get(locale)
            if table and table not in words:
                lang = folder / "languages" / f"{table}.toml"
                words[table] = tomllib.loads(lang.read_text(encoding="utf-8")).get("words", {})
        return cls(data, words, str(path))

    # --- names -------------------------------------------------------------------------------

    def _get(self, table: dict, key: str, what: str, fallback: str) -> str:
        if key in table:
            return table[key]
        self.unknown.add((what, key))
        return fallback

    def group(self, e: dict) -> str:
        return self._get(self.groups, str(e["group"]), "Studio group", f"Group {e['group']}")

    def category(self, e: dict) -> str:
        return self._get(self.categories, f"{e['group']}/{e['category']}", "Studio category",
                         f"{self.group(e)} {e['category']}")

    def kind(self, kind: str) -> str:
        return self._get(self.kinds, kind, "H kind", kind.replace("_", " ").title())

    def position(self, list_name: str) -> str:
        return self._get(self.positions, list_name, "H Position", list_name)

    def personality(self, number) -> str:
        return self._get(self.personalities, str(number), "personality", f"Personality {number}")

    def action(self, action_id) -> str:
        return self._get(self.actions, str(action_id), "story action", f"Action {action_id}")

    def source_name(self, source: str) -> str:
        return self._get(self.sources, source, "Source List", source)

    def variant(self, parameter: str, value: float) -> str:
        key = f"{value:g}"
        return self._get(self.variants.get(parameter, {}), key, f"{parameter} Variant", f"{parameter} {key}")

    def entry(self, e: dict, position_list: str | None = None, by_row: bool = False) -> str:
        """The English name of an entry. An H row is its position's name and its state's, or its own
        label (`by_row`) where its position's states share a name; a hand pose's and a story state's get
        the hand and the personality added where the plan needs them."""
        key, s = entry_key(e), e["source"]
        if s == "studio":
            short = f"{e['group']}/{e['category']}/{e['no']}"
            if short in self.studio:
                return self.studio[short]
            self.unknown.add(("Studio entry", key))
            return f"{self.category(e)} {e['no'] + 1}"
        if s == "studio_hand":
            return self._get(self.hands, str(e["no"]), "hand pose", f"Hand pose {e['no'] + 1}")
        if s == "maker":
            return self._get(self.maker, str(e["no"]), "maker pose", f"Maker pose {e['no'] + 1}")
        if s == "story":
            state = f"{'base' if e['personality'] is not None else e['controller']}/{e['state']}"
            return self._get(self.story_states, state, "story state", e["state"])
        if by_row:
            state = self._get(self.h_rows, f"{e['list']}/{e['row']}", "H row", f"{e['state']} {e['row'] + 1}")
        else:
            state = self._get(self.h_states, e["state"], "H state", e["state"])
        return f"{self.position(position_list or e['list'])} - {state}"

    def posture_for(self, e: dict) -> str | None:
        """The Posture the tables set for this entry, or for its whole Studio category, or None."""
        for key in _keys(e):
            if key in self.postures:
                return self.postures[key]
        if e["source"] == "studio":
            return self.postures.get(f"studio/{e['group']}/{e['category']}")
        return None

    def catalog_for(self, e: dict) -> str | None:
        """The SFW catalog the tables give this entry, its Studio category or group or its Source List
        instead of its Posture (ADR 0020), or None."""
        return next((self.catalogs[k] for k in _wider_keys(e) if k in self.catalogs), None)

    def sfw_catalogs(self) -> list[str]:
        """The SFW catalogs the tables add, in the order they first appear."""
        return list(dict.fromkeys(self.catalogs.values()))

    def subcatalog_for(self, posture: str, e: dict) -> str | None:
        """The sub-catalog of the Posture the tables give this entry, its Studio category or group or its
        Source List (ADR 0025), or None: it then stays in the Posture's own catalog."""
        rows = self.subcatalogs.get(posture, {})
        found = next((rows[k] for k in _wider_keys(e) if k in rows), None)
        if rows and found is None:   # a split Posture the tables miss an entry of: the Build Report lists it
            self.unknown.add((f"{posture} sub-catalog", entry_key(e)))
        return found

    def subcatalog_names(self, posture: str) -> list[str]:
        """The Posture's sub-catalogs, in the order they first appear in the tables."""
        return list(dict.fromkeys(self.subcatalogs.get(posture, {}).values()))

    def camera_for(self, e: dict) -> str | None:
        return next((self.cameras[k] for k in _keys(e) if k in self.cameras), None)

    # --- tag words ---------------------------------------------------------------------------

    def words(self, english: str) -> list[str]:
        """The tag word in English and in each language the Build ticks, where that language's table has it."""
        out = [english]
        for table in self.languages.values():
            w = table.get(english)
            if w and w not in out:
                out.append(w)
        return out
