"""What the Builder needs to know about each Game's skeleton: the bones it measures a pose by.

These names are the only markers the games give for the hips, knees, feet and fingers in a Clip
(CLAUDE.md, "Find things by meaning"), so they are listed here, once per Game.
"""

from __future__ import annotations

from dataclasses import dataclass

FINGERS = ("thumb", "index", "middle", "ring", "little")
SIDES = ("L", "R")


@dataclass(frozen=True)
class Skeleton:
    hips: str
    neck: str
    thighs: tuple[str, str]      # left, right: where each leg leaves the hips
    knees: tuple[str, str]
    ankles: tuple[str, str]
    hands: tuple[str, str]
    fingers: dict                # side -> finger -> the finger's joints, base first, tip last


def _kk_fingers():
    return {s: {f: tuple(f"cf_j_{f}0{j}_{s}" for j in (1, 2, 3, 4)) for f in FINGERS} for s in SIDES}


SKELETONS = {
    "KK": Skeleton(hips="cf_j_hips", neck="cf_j_neck", thighs=("cf_j_thigh00_L", "cf_j_thigh00_R"),
                   knees=("cf_j_leg01_L", "cf_j_leg01_R"), ankles=("cf_j_leg03_L", "cf_j_leg03_R"),
                   hands=("cf_j_hand_L", "cf_j_hand_R"), fingers=_kk_fingers()),
}
