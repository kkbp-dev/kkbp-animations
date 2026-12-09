"""Hand Shapes (ADR 0019): one hand of a Pose, taken alone as a hand pose under `SFW/Hands`. Never imports bpy.

- **From the game**: a row of the Name Tables' `[hand_shapes]` names an entry and the hand the game poses.
  The shape is that hand's fingers at the Pose's frame of the entry's asset (D7): every bone below the hand
  as the Clip has it there, everything else at rest, so the asset keys only the fingers, as Studio's hand
  poses do. The other hand gets the same shape mirrored across the character's middle: x = 0 in the
  Bundle's space, which is Blender's (the characters face -Y).
- **Hand-made**: names/hand_made.json holds the Rig's finger controls for both hands, made in Blender by
  the user (not game content), keyed straight onto the Reference Character's Rig.

A Hand Shape's key is a hash of what makes its motion, so its thumbnail and a built asset are found again
the way a Clip's are (ADR 0017): the Clip, the frame and the two hands, or the hand-made values.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from ..bundle import pose
from .names import HANDS, TABLES

HAND_MADE = TABLES / "hand_made.json"
HAND_MADE_FORMAT = 1
MIRROR = [[-1.0, 0, 0, 0], [0, 1.0, 0, 0], [0, 0, 1.0, 0], [0, 0, 0, 1.0]]   # x -> -x


def load_hand_made(path: Path = HAND_MADE) -> dict[str, dict]:
    """Name -> {"state": "open" | "relaxed" | "fist", "L": {control: [w, x, y, z]}, "R": {...}}."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("format") != HAND_MADE_FORMAT:
        raise ValueError(f"{path}: format {data.get('format')!r}, expected {HAND_MADE_FORMAT}")
    return data["shapes"]


def game_key(clip: str, frame: int, source: str, side: str) -> str:
    """A game Hand Shape's key: its Clip, the frame, the hand the game poses and the hand it is for."""
    return _hash(f"hand shape|{clip}|{frame}|{source}|{side}")


def made_key(values: dict) -> str:
    """A hand-made Hand Shape's key, from its controls' values."""
    return _hash("hand made|" + json.dumps(values, sort_keys=True))


def _hash(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def side_index(hand: str) -> int:
    return HANDS.index(hand)


# --- the hand alone -------------------------------------------------------------------------------

def below(bones, root: int) -> list[int]:
    """Every bone below `root`, parents first (they come before their children in the skeleton)."""
    inside = {root}
    for b in bones:
        if b.parent is not None and b.parent in inside:
            inside.add(b.index)
    return [b.index for b in bones if b.index in inside and b.index != root]


def hand_locals(bones, bone_index, skeleton, tracks, frame: int, source: int, side: int) -> tuple[list, list[int]]:
    """The local [translation, rotation, scale] of every bone for the Hand Shape of hand `side` (0 left,
    1 right) taken from hand `source` at `frame`, and the bones below that hand, which the retarget's
    source armature holds. Everything above the hands stays at rest."""
    rest = pose.rest_locals(bones)
    at = pose.frame_locals(bones, tracks, frame)
    fingers = below(bones, bone_index[skeleton.hands[source]])
    posed = [list(x) for x in rest]
    for i in fingers:
        posed[i] = list(at[i])
    target = below(bones, bone_index[skeleton.hands[side]])
    if side == source:
        return posed, target
    return mirrored(bones, bone_index, skeleton, posed, fingers, target), target


def mirrored(bones, bone_index, skeleton, posed, fingers, target) -> list:
    """`posed` with each bone of `target` given the mirror image of its other-side twin's turn from rest,
    in world space: twin' = M · twin · twin_rest⁻¹ · M · rest, M the mirror across x = 0. A bone with no
    twin stays at rest."""
    rest = pose.rest_locals(bones)
    world = pose.worlds(bones, posed, fingers)
    rest_world = pose.worlds(bones, rest, fingers + target)
    want = {}
    for j in target:
        twin = bone_index.get(skeleton.other_side(bones[j].name) or "")
        if twin is None or twin not in world:
            continue
        turn = pose.matmul(world[twin], inverse(rest_world[twin]))
        want[j] = pose.matmul(pose.matmul(pose.matmul(MIRROR, turn), MIRROR), rest_world[j])
    out = [list(x) for x in posed]
    for j in target:   # parents first, so a parent's world is settled before its children's
        if j not in want:
            continue
        parent = bones[j].parent
        parent_world = want.get(parent) or _world(bones, out, parent)
        out[j] = list(decompose(pose.matmul(inverse(parent_world), want[j])))
    return out


def _world(bones, locals_, i):
    return pose.worlds(bones, locals_, [i])[i]


# --- 4x4 matrices (row-major, as bundle.pose makes them) --------------------------------------------

def inverse(m) -> list[list[float]]:
    """The inverse of an affine matrix T·R·S (S may be uneven)."""
    a = [row[:3] for row in m[:3]]
    det = (a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1]) - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0])
           + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]))
    inv = [[(a[(j + 1) % 3][(i + 1) % 3] * a[(j + 2) % 3][(i + 2) % 3]
             - a[(j + 1) % 3][(i + 2) % 3] * a[(j + 2) % 3][(i + 1) % 3]) / det for j in range(3)] for i in range(3)]
    t = [m[0][3], m[1][3], m[2][3]]
    it = [-sum(inv[i][k] * t[k] for k in range(3)) for i in range(3)]
    return [inv[i] + [it[i]] for i in range(3)] + [[0.0, 0.0, 0.0, 1.0]]


def decompose(m) -> tuple[tuple, tuple, tuple]:
    """Translation, unit quaternion [w, x, y, z] and scale of a matrix T·R·S, the scale from the columns'
    lengths (a sheared matrix keeps its nearest turn)."""
    s = tuple(math.sqrt(sum(m[r][c] ** 2 for r in range(3))) for c in range(3))
    r = [[m[i][c] / s[c] for c in range(3)] for i in range(3)]
    return (m[0][3], m[1][3], m[2][3]), quaternion(r), s


def quaternion(r) -> tuple[float, float, float, float]:
    """The unit quaternion [w, x, y, z] of a 3x3 rotation matrix, w >= 0."""
    trace = r[0][0] + r[1][1] + r[2][2]
    if trace > 0:
        k = 0.5 / math.sqrt(trace + 1.0)
        q = (0.25 / k, (r[2][1] - r[1][2]) * k, (r[0][2] - r[2][0]) * k, (r[1][0] - r[0][1]) * k)
    elif r[0][0] > r[1][1] and r[0][0] > r[2][2]:
        k = 2.0 * math.sqrt(1.0 + r[0][0] - r[1][1] - r[2][2])
        q = ((r[2][1] - r[1][2]) / k, 0.25 * k, (r[0][1] + r[1][0]) / k, (r[0][2] + r[2][0]) / k)
    elif r[1][1] > r[2][2]:
        k = 2.0 * math.sqrt(1.0 + r[1][1] - r[0][0] - r[2][2])
        q = ((r[0][2] - r[2][0]) / k, (r[0][1] + r[1][0]) / k, 0.25 * k, (r[1][2] + r[2][1]) / k)
    else:
        k = 2.0 * math.sqrt(1.0 + r[2][2] - r[0][0] - r[1][1])
        q = ((r[1][0] - r[0][1]) / k, (r[0][2] + r[2][0]) / k, (r[1][2] + r[2][1]) / k, 0.25 * k)
    n = math.sqrt(sum(x * x for x in q))
    q = tuple(x / n for x in q)
    return q if q[0] >= 0 else tuple(-x for x in q)
