"""Story mode's Source List (D3, kk-spike.md 5).

The shared controllers (`base`, female, and `player`, male) are in the Game's shared animator bundle.
Each personality has an override controller, named by the personality lists, over the `base` of its
own animator bundle. Every state of the shared controllers that plays a Clip is an entry. A personality
gets an entry for each `base` state it plays differently: `candidates` lists every state whose game
Clips differ from the shared one's, and extract.py keeps those that still differ once the Clips are
decoded and told apart (ADR 0006). Entries carry the labels of the actions (`actiontime`) that play
their state.
"""

from __future__ import annotations

from dataclasses import dataclass

from .drafts import Draft, Skips, plays_of
from .games import Game
from .reader import MissingController, Reader
from .studio import _rows, _table


@dataclass
class Story:
    shared: list[Draft]
    candidates: list[Draft]        # personality entries, kept only where they differ once decoded
    nsfw_states: set[str]          # states that blend by both characters' heights (for tests/game)


def _actions(reader: Reader, game: Game) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for name, tree in reader.monobehaviours(game.story_actions):
        if name != game.story_actions_list:
            continue
        for r in _table(_rows(tree), game.story_action_columns, name):
            out.setdefault(r["state"], []).append({"id": int(r["id"]), "label": r["label"]})
    return {s: sorted(a, key=lambda x: x["id"]) for s, a in out.items()}


def _personalities(reader: Reader, game: Game) -> list[tuple[int, str, str]]:
    """(personality, bundle, override controller) of every personality list row."""
    out = []
    for bundle in reader.bundles(game.story_personalities):
        for _, tree in reader.monobehaviours(bundle):
            for p in tree.get("param", []):
                if {"MotionAsset", "MotionBundle", "Personality"} <= set(p):
                    out.append((int(p["Personality"]), p["MotionBundle"], p["MotionAsset"]))
    return sorted(set(out))


def story(reader: Reader, game: Game, skips: Skips, layers: set) -> Story:
    actions = _actions(reader, game)
    shared, by_state = [], {}
    nsfw_states = set()
    base_name = game.story_controllers[0][0]
    for controller, sex in game.story_controllers:
        c, origins = reader.controller(game.story_shared_bundle, controller)
        if c.other_layers:
            layers.update((game.story_shared_bundle, c.name, i) for i in range(c.other_layers))
        for state, motion in c.states.items():
            plays = plays_of(motion, game, origins, f"story {controller}.{state}")
            if plays is None:
                continue
            if any(getattr(item, "other_height", None) is not None for _, _, item in plays):
                nsfw_states.add(state)
            record = {"source": "story", "personality": None, "actions": actions.get(state, []),
                      "nsfw": state in game.story_nsfw_states, "controller": controller, "state": state}
            d = Draft(record, sex, plays)
            shared.append(d)
            if controller == base_name:
                by_state[state] = d
    candidates = []
    for personality, bundle, name in _personalities(reader, game):
        try:
            c, origins = reader.controller(bundle, name)
        except MissingController as e:
            skips.add("missing_clip", f"personality {personality}: {e}")
            continue
        for state, motion in c.states.items():
            plays = plays_of(motion, game, origins, f"story {name}.{state}")
            own = by_state.get(state)
            if plays is None or (own is not None and own.plays == plays):
                continue
            record = {"source": "story", "personality": personality, "actions": actions.get(state, []),
                      "nsfw": state in game.story_nsfw_states, "controller": name, "state": state}
            candidates.append(Draft(record, "female", plays))
    return Story(shared, candidates, nsfw_states)
