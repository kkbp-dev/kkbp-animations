"""The maker's poses (D3): the pose lists in the maker's scene list bundles, one per DLC, each row naming
a bundle, its controller and a state (games.md, "The maker's poses"). The lists have no header, so
their columns are positions given by the Game's data."""

from __future__ import annotations

from .drafts import Draft, Skips, plays_of
from .games import Game
from .reader import MissingController, Reader


def maker_bundles(reader: Reader, game: Game) -> list[str]:
    """The maker's list bundles: the one the Game's data names (KK), or every bundle in that folder (KKS)."""
    return reader.bundles(game.maker_list) if reader.path(game.maker_list).is_dir() else [game.maker_list]


def maker_poses(reader: Reader, game: Game, skips: Skips) -> list[Draft]:
    columns = dict(game.maker_columns)
    rows = []
    for bundle in maker_bundles(reader, game):
        for name, tree in reader.monobehaviours(bundle):
            if name != game.maker_list_name:
                continue
            for r in tree.get("list", []):
                r = r["list"] if isinstance(r, dict) else r
                if r and r[0].strip().isdigit():
                    rows.append({k: r[i] for k, i in columns.items()})
    out, seen = [], set()
    for r in sorted(rows, key=lambda r: int(r["no"])):
        no = int(r["no"])
        if no in seen:
            continue
        seen.add(no)
        what = f"maker pose {no}"
        try:
            c, origins = reader.controller(r["bundle"], r["controller"])
        except MissingController as e:
            skips.add("missing_clip", f"{what}: {e}")
            continue
        motion = c.states.get(r["state"])
        plays = plays_of(motion, game, origins, what) if motion is not None else None
        if plays is None:
            skips.add("missing_clip", f"{what}: {r['controller']}.{r['state']}")
            continue
        record = {"source": "maker", "no": no, "name": r["name"] or r["state"],
                  "nsfw": r["state"] in game.maker_nsfw_states,
                  "controller": r["controller"], "state": r["state"]}
        out.append(Draft(record, "female", plays))
    return out
