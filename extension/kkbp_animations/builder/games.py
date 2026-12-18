"""What the Builder needs to know about each Game's skeleton: the bones it measures a pose by, and how a
bone's name says its side (to mirror a Hand Shape, ADR 0019).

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
    side_marks: tuple[str, str] = ("_L", "_R")   # what ends a left and a right bone's name

    def other_side(self, name: str) -> str | None:
        """The name of the bone on the other side mirroring `name`, or None for a bone of neither side."""
        left, right = self.side_marks
        if name.endswith(left):
            return name[: -len(left)] + right
        if name.endswith(right):
            return name[: -len(right)] + left
        return None


def _kk_fingers():
    return {s: {f: tuple(f"cf_j_{f}0{j}_{s}" for j in (1, 2, 3, 4)) for f in FINGERS} for s in SIDES}


SKELETONS = {
    "KK": Skeleton(hips="cf_j_hips", neck="cf_j_neck", thighs=("cf_j_thigh00_L", "cf_j_thigh00_R"),
                   knees=("cf_j_leg01_L", "cf_j_leg01_R"), ankles=("cf_j_leg03_L", "cf_j_leg03_R"),
                   hands=("cf_j_hand_L", "cf_j_hand_R"), fingers=_kk_fingers()),
}
SKELETONS["KKS"] = SKELETONS["KK"]   # the same p_cf_body_bone, bone for bone (games.md)
