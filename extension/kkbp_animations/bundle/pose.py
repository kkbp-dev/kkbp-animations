"""A Clip's pose at one frame, in plain Python: each bone's local translation, rotation and scale (the
skeleton's rest wherever the Clip has no track), and world matrices composed as the contract says
(README.md, "Transforms": T·R·S, a child inheriting its parent's matrix, uneven scale included).

For what the Builder works out without Blender: Postures, the hands' state, whether a Clip stands
still. It composes only the bones asked for and their ancestors, so a few bones of a 579-bone skeleton
cost little. Standard library only.
"""

from __future__ import annotations

import math

ATTRIBUTE = {"translation": 0, "rotation": 1, "scale": 2}


def frame_locals(bones, tracks, frame: int) -> list[list]:
    """[translation, rotation, scale] of every bone at `frame`: the Clip's value where it has a track,
    the rest's elsewhere. A constant track holds its one value on every frame."""
    out = [[b.translation, b.rotation, b.scale] for b in bones]
    for t in tracks:
        out[t.bone][ATTRIBUTE[t.attribute]] = t.values[frame if t.animated else 0]
    return out


def rest_locals(bones) -> list[list]:
    return [[b.translation, b.rotation, b.scale] for b in bones]


def worlds(bones, locals_, wanted) -> dict[int, list[list[float]]]:
    """Bone index -> its 4x4 world matrix (row-major), for each index in `wanted` and its ancestors."""
    done: dict[int, list[list[float]]] = {}

    def world(i):
        if i not in done:
            local = trs(*locals_[i])
            parent = bones[i].parent
            done[i] = local if parent is None else matmul(world(parent), local)
        return done[i]

    for i in wanted:
        world(i)
    return done


def position(matrix) -> tuple[float, float, float]:
    return matrix[0][3], matrix[1][3], matrix[2][3]


def trs(t, q, s) -> list[list[float]]:
    """The matrix T·R·S of a translation, a unit quaternion [w, x, y, z] and a scale."""
    w, x, y, z = q
    r = [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
         [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
         [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]
    return [[r[i][0] * s[0], r[i][1] * s[1], r[i][2] * s[2], t[i]] for i in range(3)] + [[0.0, 0.0, 0.0, 1.0]]


def matmul(a, b) -> list[list[float]]:
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def angle_between(q1, q2) -> float:
    """The angle in degrees of the turn from one unit quaternion [w, x, y, z] to another."""
    dot = abs(sum(a * b for a, b in zip(q1, q2)))
    return math.degrees(2 * math.acos(min(1.0, dot)))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def length(v) -> float:
    return math.sqrt(sum(x * x for x in v))


def angle(u, v) -> float:
    """The angle in degrees between two vectors."""
    lu, lv = length(u), length(v)
    if lu == 0 or lv == 0:
        return 0.0
    return math.degrees(math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(u, v)) / (lu * lv)))))
