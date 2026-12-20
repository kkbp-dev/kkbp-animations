"""What Apply needs to know about each Game.

- **HIPS_HEIGHTS**: how high the game's hips joint stands on a KKBP Rig for each value of the height
  slider, for the default body otherwise; Apply reads a character's height back from it when the card is
  gone (D16). Measured by `tools/apply_check.py --hips` on characters written from the female Built-in
  Card with only the height slider changed. A KK male body ignores the slider (the game shapes every
  male at 0.6), so a male is given the middle height.
- **HIPS_BONE**: the game's hips bone, which a Rig keeps a copy of (found by its id through KKBP's
  `Character.bone`); the only marker left to fit the torso to when a character's KKBP bundle is gone.
  KKBP's Rigify Hook puts that copy's head at the same share of the hips joint's height on every body
  (HIPS_FROM_BONE: the joint's height over the head's, and how far forward of the joint the head is, as
  a share of its height; measured on the heights above and KKBP's KK sample, which differs by 0.1%).

Measured on Blender 5.2.2 and the snap's build, which agree. KKS's body is KK's: its heights, its male's
(at 0.6 on the female's rows) and its hips bone measure the same to 0.1 mm.
"""

from __future__ import annotations

HIPS_HEIGHTS: dict[str, dict[str, list[tuple[float, float]] | None]] = {
    "KK": {"female": [(0.0, 0.9537), (0.25, 0.9991), (0.5, 1.0445), (0.8, 1.099), (1.0, 1.1353)], "male": None},
}
HIPS_HEIGHTS["KKS"] = HIPS_HEIGHTS["KK"]
HIPS_BONE = {"KK": "cf_j_hips", "KKS": "cf_j_hips"}
HIPS_FROM_BONE = {"KK": (1 / 0.87646, 0.01668)}
HIPS_FROM_BONE["KKS"] = HIPS_FROM_BONE["KK"]


def hips_from_bone(game: str | None, head) -> tuple | None:
    """The hips joint estimated from the head of the Rig's copy of HIPS_BONE, or None for a Game not measured."""
    found = HIPS_FROM_BONE.get(game or "")
    if found is None:
        return None
    up, forward = found
    return (head[0], head[1] - forward * head[2], head[2] * up)


def hips_table(game: str | None, sex: str | None) -> list[tuple[float, float]] | None:
    """The (slider, hips height) rows to estimate a height from, or None to take the middle height. A
    character whose sex isn't known (no card) is measured as a female body."""
    tables = HIPS_HEIGHTS.get(game or "", {})
    return tables.get(sex or "female") or None
