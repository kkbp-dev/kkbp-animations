"""The plan of a Build: every asset a Pose Library or an Animation Library gets, worked out from the Clip
Bundle and the Name Tables before Blender makes anything (D4, D5, D7, D12, D13). Never imports bpy.

- **One asset per distinct Clip or Height Blend** an entry plays (D4, D5). A Clip played directly that
  is also a Height Blend's middle member is that Height Blend's asset. Each Variant is an asset of its
  own, named after its entry plus what the Variant means.
- **Its first entry** names it and gives its catalog: the first in the order Studio, its hand poses,
  its H animations, the maker, story mode, preferring an SFW entry. It is NSFW only if every entry
  playing it is NSFW.
- **A Height Blend's asset** holds its middle member (`_M`, ADR 0004); the others go beside it.
- **Catalogs** (D12): `SFW/<Posture>`, `SFW/Hands` for hand poses, `NSFW/<H kind>/<H Position>` (ADR 0021),
  `NSFW/Maker` for the maker's NSFW poses (ADR 0024),
  or the SFW catalog the Name Tables give the first entry instead of its Posture (`SFW/Battle`, ADR 0020).
  A Posture can be split into sub-catalogs the Name Tables name (`SFW/Standing/Idle`, ADR 0025). A catalog
  leaf, what a catalog checkbox builds, is an SFW catalog or an H kind (`NSFW/Service`). Each is a
  folder of .blend files of at most FILE_SIZE assets each, by catalog then in plan order (D21, ADR 0016):
  building an asset rewrites only its own file. An Animation Library file also holds at most FILE_FRAMES
  frames, its Height Blends' members counted, since building a file takes memory by its frames (ADR 0023).
- **Tags** (D13): everything searchable, in English plus the Build's languages where it is a tag word.
- **Hand Shapes** (ADR 0019): after every other asset, a Left and a Right asset for each Hand Shape the Name
  Tables or names/hand_made.json name, under `SFW/Hands`, in both kinds of library (builder/shapes.py).
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict, dataclass, field

from ..bundle import pose
from . import catalogs, hands, motion, postures, shapes
from .games import SKELETONS
from .names import HANDS, NameTables, entry_key
from .overlap import LeaveOut

ORDER = ("studio", "studio_hand", "studio_h", "maker", "story")
FPS = 30
FILE_SIZE = 100     # assets per library file (D21)
FILE_FRAMES = 12000  # frames per Animation Library file (ADR 0023): 29,304 passed the 8 GB a step may use


@dataclass
class Asset:
    key: str                     # the Clip's or the Height Blend's Content Hash
    clip: str                    # the Clip whose frames the asset holds
    blend: dict | None           # the Height Blend, when the asset is one
    sex: str
    plays: list = field(default_factory=list)    # (entry index, variant or None), first entry first
    name: str = ""
    nsfw: bool = False
    hand: str | None = None      # "left" or "right" for a Studio hand pose
    posture: str | None = None
    hand_states: tuple = ()      # (side, state) for each hand the asset shows
    motion: str = ""
    catalog: str = ""
    leaf: str = ""                   # the catalog leaf, "SFW/Standing.blend", as the catalog checkboxes name it
    file: str = ""                   # the library file holding it, "SFW/Standing/01.blend"
    camera: str = ""
    tags: list = field(default_factory=list)
    description: str = ""
    partners: list = field(default_factory=list)
    frames: int = 0
    loop: bool = False
    shape: dict | None = None    # a Hand Shape's source (ADR 0019): {"entry", "source", "of", "from", "frame"}
                                 # from a game Pose, or {"made": its name in hand_made.json}

    @property
    def first(self) -> int:
        return self.plays[0][0]


@dataclass
class Plan:
    kind: str                    # "pose" or "animation"
    assets: list
    catalogs: list               # every catalog path the assets use
    unknown: list                # (what, key) the Name Tables didn't name
    counts: dict
    game: str = ""

    def leaves(self) -> dict[str, list]:
        """Catalog leaf -> its assets, in plan order."""
        out = defaultdict(list)
        for a in self.assets:
            out[a.leaf].append(a)
        return dict(out)

    def files(self) -> dict[str, list]:
        """Library-relative .blend path -> its assets, in plan order."""
        out = defaultdict(list)
        for a in self.assets:
            out[a.file].append(a)
        return dict(out)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=1)

    @classmethod
    def from_json(cls, text: str) -> "Plan":
        d = json.loads(text)
        d["assets"] = [Asset(**{**a, "plays": [tuple(p) for p in a["plays"]],
                                "hand_states": tuple(tuple(h) for h in a["hand_states"])}) for a in d["assets"]]
        d["unknown"] = [tuple(u) for u in d["unknown"]]
        return cls(**d)


def make(cb, tables: NameTables, kind: str, *, nsfw: bool, game: str | None = None,
         hand_made: dict | None = None, leave_out: LeaveOut | None = None) -> Plan:
    """The plan for a Pose Library (`kind` "pose") or an Animation Library ("animation") of the Clip
    Bundle `cb`. NSFW entries come only when `nsfw` is on and the bundle has them. `hand_made`: the
    hand-made Hand Shapes, by default names/hand_made.json's. `leave_out`: what other Games' libraries
    hold (builder/overlap.py, ADR 0027): an asset every Clip of which is there is left out, with its Hand
    Shapes, and the hand-made ones."""
    nsfw = nsfw and cb.nsfw
    skeleton = SKELETONS[game or cb.game]
    entries = [(i, e) for i, e in enumerate(cb.entries) if nsfw or not e["nsfw"]]
    entries.sort(key=lambda ie: (ORDER.index(ie[1]["source"]), ie[0]))
    positions = _positions(cb)

    played_blends = {p["height_blend"] for _, e in entries for p in e["plays"] if "height_blend" in p}
    middle_of = {_middle(cb.blends[b]): b for b in sorted(played_blends)}
    assets: dict[str, Asset] = {}
    for i, e in entries:
        for p in e["plays"]:
            if "height_blend" in p:
                key, blend = p["height_blend"], cb.blends[p["height_blend"]]
                clip = _middle(blend)
            else:
                key = middle_of.get(p["clip"], p["clip"])
                blend = cb.blends[key] if key in cb.blends else None
                clip = _middle(blend) if blend else p["clip"]
            if key not in assets:
                record = cb.clips[clip]
                assets[key] = Asset(key, clip, blend, record["sex"], frames=record["frames"], loop=record["loop"])
            assets[key].plays.append((i, p["variant"]))

    left: list[Asset] = []
    if leave_out:
        for key, a in list(assets.items()):
            played = [m["clip"] for m in a.blend["members"]] if a.blend else [a.clip]
            if all(c in leave_out.clips for c in played):
                left.append(assets.pop(key))
    left_entries = {entry_key(cb.entries[i]) for a in left for i, _ in a.plays}

    root = catalogs.root(cb.game, kind)
    for a in assets.values():
        sfw = [(i, v) for i, v in a.plays if not cb.entries[i]["nsfw"]]
        if sfw:   # the first SFW entry names it and gives its catalog
            a.plays.remove(sfw[0])
            a.plays.insert(0, sfw[0])
        a.nsfw = not sfw
        first = cb.entries[a.first]
        a.hand = first.get("hand") if first["source"] == "studio_hand" else None
        _analyse(cb, skeleton, tables, a, first)
        a.catalog = f"{root}/{_catalog(tables, a, first, positions)}"
        a.leaf = _leaf(a.catalog)
        a.camera = tables.camera_for(first) or ("palm" if a.hand else "three_quarter")

    ordered = list(assets.values())
    _name(cb, tables, ordered, positions)
    for a in ordered:
        a.partners = _partners(cb, a, positions, assets, middle_of)
        a.tags = _tags(cb, tables, a, positions)
        a.description = _description(cb, tables, a, positions, kind)
    ordered += _hand_shapes(cb, skeleton, tables, ordered, root,
                            {} if leave_out else shapes.load_hand_made() if hand_made is None else hand_made,
                            left_entries)
    for leaf, members in Plan(kind, ordered, [], [], {}).leaves().items():
        _split(leaf, sorted(members, key=lambda a: a.catalog), cb, kind)   # a position's assets together
    counts = {"assets": len(ordered), "nsfw": sum(a.nsfw for a in ordered),
              "height_blends": sum(a.blend is not None for a in ordered),
              "by_catalog": dict(sorted(_count(a.catalog for a in ordered).items())),
              "left_out": {"assets": len(left), "for": list(leave_out.games) if leave_out else []}}
    return Plan(kind, ordered, sorted({a.catalog for a in ordered}), sorted(tables.unknown), counts, cb.game)


def _leaf(catalog: str) -> str:
    """The catalog leaf an asset of this catalog is in, what a catalog checkbox builds: an SFW catalog is a
    leaf of its own, a Posture's sub-catalogs too (ADR 0025); an NSFW one is its H kind, not its positions
    (ADR 0021)."""
    parts = catalog.split("/")[1:]
    return "/".join(parts if parts[0] == "SFW" else parts[:2]) + ".blend"


def _split(leaf: str, members: list, cb, kind: str) -> None:
    """Gives each of a leaf's assets, in order, its file: a new one after FILE_SIZE assets or, in an
    Animation Library, before the frames would pass FILE_FRAMES (ADR 0023)."""
    number, count, frames = 1, 0, 0
    for a in members:
        weight = _frames(cb, a) if kind == "animation" else 0
        if count == FILE_SIZE or (count and frames + weight > FILE_FRAMES):
            number, count, frames = number + 1, 0, 0
        a.file = f"{leaf.removesuffix('.blend')}/{number:02d}.blend"
        count, frames = count + 1, frames + weight


def _frames(cb, a: Asset) -> int:
    """The frames an asset's file holds for it: every member of a Height Blend, which go beside it."""
    if a.blend:
        return sum(cb.clips[m["clip"]]["frames"] for m in a.blend["members"])
    return a.frames


def leaf_choices(tables: NameTables) -> list[tuple[str, bool]]:
    """Every catalog leaf a library of this Game can have (D12), as (library-relative .blend path, NSFW), in
    the order the N-panel lists them: the Postures, each followed by its sub-catalogs (ADR 0025), the hand
    poses, the Name Tables' own SFW catalogs (ADR 0020), then the H kinds and the maker's NSFW poses
    (ADR 0024). A Build can be limited to some of them (D21)."""
    from ..bundle import closed_sets

    sfw = [leaf for p in postures.POSTURES
           for leaf in (f"SFW/{p}", *(f"SFW/{p}/{s}" for s in tables.subcatalog_names(p)))]
    sfw += ["SFW/Hands", *(f"SFW/{c}" for c in tables.sfw_catalogs())]
    nsfw = [*(f"NSFW/{tables.kind(k)}" for k in closed_sets()["h-group"]), f"NSFW/{tables.source_name('maker')}"]
    return [(f"{leaf}.blend", False) for leaf in sfw] + [(f"{leaf}.blend", True) for leaf in nsfw]


# --- what the Clip does ----------------------------------------------------------------------------

def _middle(blend: dict) -> str:
    """A Height Blend's middle member: the one at the threshold nearest the default height, 0.5."""
    return min(blend["members"], key=lambda m: (abs(m["threshold"] - 0.5), m["threshold"]))["clip"]


def _analyse(cb, skeleton, tables, a: Asset, first: dict):
    tracks = cb.tracks(a.clip)
    record = cb.clips[a.clip]
    at = pose.frame_locals(cb.bones, tracks, record["frames"] // 2)   # the Pose's frame (D7)
    a.motion = motion.kind(record, tracks)
    sides = (0,) if a.hand == "left" else (1,) if a.hand == "right" else (0, 1)
    a.hand_states = tuple(("LR"[s], hands.state(hands.bend(cb.bones, cb.bone_index, skeleton, at, s))) for s in sides)
    if a.hand is None:
        a.posture = tables.posture_for(first) or postures.posture(
            postures.measure(cb.bones, cb.bone_index, skeleton, at))


# --- catalogs and names ----------------------------------------------------------------------------

def _positions(cb) -> dict[int, tuple[dict, int, int]]:
    """Entry index -> (its H Position, its state's index, its character's index)."""
    out = {}
    for pos in cb.positions:
        for s, state in enumerate(pos["states"]):
            for c, i in enumerate(state["entries"]):
                out[i] = (pos, s, c)
    return out


def _position(a: Asset, positions) -> dict | None:
    """The H Position of the asset's first H entry, or None."""
    return next((positions[i][0] for i, _ in a.plays if i in positions), None)


def _catalog(tables, a: Asset, first: dict, positions) -> str:
    if a.hand:
        return "SFW/Hands"
    if not a.nsfw:
        own = tables.catalog_for(first)
        if own:
            return f"SFW/{own}"
        sub = tables.subcatalog_for(a.posture, first)   # ADR 0025
        return f"SFW/{a.posture}/{sub}" if sub else f"SFW/{a.posture}"
    pos = _position(a, positions)
    if pos:   # its H Position's kind, then the position (ADR 0021)
        return f"NSFW/{tables.kind(pos['group'])}/{tables.position(pos['characters'][0]['list'])}"
    if first["source"] == "maker":   # a maker pose the Game lists as NSFW (ADR 0024)
        return f"NSFW/{tables.source_name('maker')}"
    return f"NSFW/{tables.kind('lesbian')}"   # a story state the Game lists as NSFW that no H Position plays


def _base_name(cb, tables, a: Asset, positions) -> str:
    i, variant = a.plays[0]
    e = cb.entries[i]
    if e["source"] == "studio_h":
        pos, s, c = positions[i]
        repeated = sum(st["state"] == e["state"] for st in pos["states"]) > 1
        name = tables.entry(e, position_list=pos["characters"][0]["list"], by_row=repeated)
        sexes = [ch["sex"] for ch in pos["characters"]]
        sex = a.sex.title()
        name += f" ({sex} {sexes[:c + 1].count(a.sex)})" if sexes.count(a.sex) > 1 else f" ({sex})" if len(sexes) > 1 else ""
    else:
        name = tables.entry(e)
    if e["source"] == "story" and e["personality"] is not None:
        name += f" ({tables.personality(e['personality'])})"
    if a.hand:
        name += f" ({a.hand.title()})"
    if variant is not None:
        name += f" - {tables.variant(variant['parameter'], variant['value'])}"
    return name


def _name(cb, tables, assets: list, positions):
    """English names, unique in the library: a name two assets share gets the first entry's Studio
    category or Source List added, then a number."""
    for a in assets:
        a.name = _base_name(cb, tables, a, positions)
    by_name = defaultdict(list)
    for a in assets:
        by_name[a.name].append(a)
    for name, same in by_name.items():
        if len(same) < 2:
            continue
        for a in same:
            e = cb.entries[a.first]
            where = tables.category(e) if e["source"] == "studio" else tables.source_name(e["source"])
            a.name = f"{name} ({where})"
    seen = defaultdict(int)
    for a in assets:
        seen[a.name] += 1
        if seen[a.name] > 1:
            a.name = f"{a.name} {seen[a.name]}"


def _partners(cb, a: Asset, positions, assets, middle_of) -> list[str]:
    """The names of the other characters' assets in the same H Position state (D6)."""
    out = []
    for i, _ in a.plays:
        if i not in positions:
            continue
        pos, s, c = positions[i]
        for other_c, j in enumerate(pos["states"][s]["entries"]):
            if other_c == c:
                continue
            for p in cb.entries[j]["plays"]:
                key = p.get("height_blend") or middle_of.get(p["clip"], p["clip"])
                if key in assets and assets[key].name not in out:
                    out.append(assets[key].name)
    return out


# --- Hand Shapes (ADR 0019) ------------------------------------------------------------------------

def _hand_shapes(cb, skeleton, tables, assets: list, root: str, hand_made: dict, left_entries=frozenset()) -> list:
    """A Left and a Right asset for each Hand Shape, in their names' order. A row whose entry plays no SFW
    asset in this plan is reported, not made; one whose entry's asset was left out for another Game's
    library is left out too."""
    by_entry: dict[str, Asset] = {}
    for a in assets:
        for i, _ in a.plays:
            by_entry.setdefault(entry_key(cb.entries[i]), a)
    taken = {a.name for a in assets}
    out = []
    for name, row in tables.hand_shapes.items():
        src = by_entry.get(row["entry"])
        if src is None and row["entry"] in left_entries:
            continue
        if src is None or src.nsfw:
            tables.unknown.add(("Hand Shape entry", f"{name}: {row['entry']}"))
            continue
        frame = cb.clips[src.clip]["frames"] // 2   # the Pose's frame (D7)
        source = row["hand"]
        state = _shape_state(cb, skeleton, src.clip, frame, shapes.side_index(source))
        e = cb.entries[src.first]
        for hand in HANDS:
            mirror = "" if hand == source else f", mirrored from its {source} hand"
            description = "\n".join([f"Hand Shape: the {hand} hand of {src.name}{mirror}",
                                     *src.description.split("\n")[:2], f"The Pose's frame, {frame}"])
            out.append(_shape_asset(name, hand, root, taken, shapes.game_key(src.clip, frame, source, hand),
                                    src.clip, src.sex, state, description,
                                    {"entry": row["entry"], "source": src.key, "of": src.name, "from": source,
                                     "frame": frame},
                                    tables, cb.game, [tables.source_name(e["source"]), src.name]))
    for name, made in hand_made.items():
        for hand in HANDS:
            values = made["LR"[shapes.side_index(hand)]]
            out.append(_shape_asset(name, hand, root, taken, shapes.made_key(values), "", "female", made["state"],
                                    "Hand Shape: hand-made in Blender (from the legacy Pose library 2.0)",
                                    {"made": name}, tables, cb.game, []))
    out.sort(key=lambda a: (_natural(a.name.rsplit(" (", 1)[0]), HANDS.index(a.hand)))
    return out


def _shape_asset(name, hand, root, taken, key, clip, sex, state, description, shape, tables, game, extra) -> Asset:
    side = "LR"[shapes.side_index(hand)]
    full = f"{name} ({hand.title()})"
    if full in taken:   # another asset has the name: say what this one is
        full = f"{name} (Hand Shape, {hand.title()})"
    taken.add(full)
    a = Asset(key, clip, None, sex, name=full, hand=hand, hand_states=((side, state),), motion="still",
              catalog=f"{root}/SFW/Hands", leaf="SFW/Hands.blend", camera="palm", description=description,
              frames=1, shape=shape)
    words: list[str] = []
    for english, translated in (("SFW", True), (sex, True), ("still", True), ("hand pose", True),
                                *((w, True) for w in _hands_words(a.hand_states)), (game, False),
                                *((w, False) for w in extra)):
        for w in (tables.words(english) if translated else [english]):
            if w and w not in words:
                words.append(w)
    a.tags = words
    return a


def _shape_state(cb, skeleton, clip: str, frame: int, side: int) -> str:
    """The hand's state (D13) in a game Hand Shape."""
    locals_, _ = shapes.hand_locals(cb.bones, cb.bone_index, skeleton, cb.tracks(clip), frame, side, side)
    return hands.state(hands.bend(cb.bones, cb.bone_index, skeleton, locals_, side))


def _natural(name: str) -> tuple:
    """"Claw 10" after "Claw 9"."""
    head, _, tail = name.rpartition(" ")
    return (head, int(tail)) if tail.isdigit() else (name, 0)


# --- tags and description --------------------------------------------------------------------------

def _tags(cb, tables, a: Asset, positions) -> list[str]:
    words: list[str] = []

    def add(english, translated=True):
        for w in (tables.words(english) if translated else [english]):
            if w and w not in words:
                words.append(w)

    if a.posture:
        add(a.posture)
    add("NSFW" if a.nsfw else "SFW")
    add(a.sex)
    add(a.motion)
    if a.hand:
        add("hand pose")
    for w in _hands_words(a.hand_states):
        add(w)
    add(cb.game, translated=False)
    for i, _ in a.plays:
        e = cb.entries[i]
        add(tables.source_name(e["source"]))
        if e["source"] == "studio":
            add(tables.group(e))
            add(tables.category(e))
        elif e["source"] == "studio_h" and i in positions:
            pos = positions[i][0]
            add(tables.kind(pos["group"]))
            add(tables.position(pos["characters"][0]["list"]), translated=False)
        elif e["source"] == "story":
            if e["personality"] is not None:
                add(tables.personality(e["personality"]), translated=False)
            for act in e["actions"]:
                add(tables.action(act["id"]), translated=False)
                add(act["label"], translated=False)
        if e.get("name"):
            add(e["name"], translated=False)   # the game's own display name, in its language
    for p in a.partners:
        add(p, translated=False)
    for clip in _clips(a):
        for o in cb.clips[clip]["origins"]:
            add(o["name"], translated=False)
    return words


def _hands_words(states) -> list[str]:
    """One tag for both hands when they agree, else one per hand."""
    if len(states) == 2 and states[0][1] == states[1][1]:
        return [{"open": "hands open", "relaxed": "hands relaxed", "fist": "fists"}[states[0][1]]]
    names = {"open": "hand open", "relaxed": "hand relaxed", "fist": "fist"}
    return [f"{'left' if s == 'L' else 'right'} {names[st]}" for s, st in states]


def _clips(a: Asset) -> list[str]:
    return [m["clip"] for m in a.blend["members"]] if a.blend else [a.clip]


def _description(cb, tables, a: Asset, positions, kind: str) -> str:
    lines = []
    for i, variant in a.plays:
        e = cb.entries[i]
        s = e["source"]
        if s == "studio":
            where = f"Studio › {tables.group(e)} › {tables.category(e)} › {e['name']}"
        elif s == "studio_hand":
            where = f"Studio › Hand poses › {e['hand'].title()} › {tables.entry(e)}"
        elif s == "studio_h":
            pos = positions[i][0] if i in positions else None
            pos_name = tables.position(pos["characters"][0]["list"]) if pos else e["list"]
            where = f"Studio › H › {tables.kind(pos['group']) if pos else ''} › {pos_name} › {e['name']} ({e['state']})"
        elif s == "maker":
            where = f"Maker › Poses › {e['name']}"
        else:
            who = f" ({tables.personality(e['personality'])})" if e["personality"] is not None else ""
            where = f"Story mode › {e['controller']} › {e['state']}{who}"
        if variant is not None:
            where += f" › {tables.variant(variant['parameter'], variant['value'])}"
        lines.append(where)
    record = cb.clips[a.clip]
    seconds = record["frames"] / FPS
    lines.append(f"Clip: {', '.join(sorted({o['name'] for c in _clips(a) for o in cb.clips[c]['origins']}))}")
    lines.append(f"{record['frames']} frames ({seconds:.2f} s) at {FPS} fps, "
                 f"{'loops' if record['loop'] else 'plays once'}"
                 + (f"; the Pose is frame {record['frames'] // 2}" if kind == "pose" else ""))
    if a.blend:
        lines.append("Height Blend: the asset is the middle height; the others are kept beside it for Apply")
    if a.partners:
        lines.append(f"Partners: {', '.join(a.partners)}")
    return "\n".join(lines)


def _count(values) -> dict:
    out = defaultdict(int)
    for v in values:
        out[v] += 1
    return out
