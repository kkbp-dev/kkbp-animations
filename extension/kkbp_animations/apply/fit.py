"""Apply's arithmetic, in plain Python (D16 to D18, ADR 0004): how a Height Blend's members are weighted
and timed at a character's height, which times an Animation is sampled at for the scene's frame rate,
and how a key made on the Reference Character's Rig is moved onto another Rig.

Rotations are quaternions (w, x, y, z) and vectors (x, y, z), in the Rig's space, as Blender gives them.
Times are in the Clip's own frames (30 a second, D7), counted from its first.

**Moving a key to another Rig.** KKBP's retarget gives each control its game bone's change of world
rotation from rest, applied to the control's own rest. So a control's key, turned into the Rig's space
by its rest rotation, is a change that doesn't depend on the Rig; on another Rig it is turned back by
that Rig's rest rotation (`refit_rotation`). The torso also moves: the retarget moves the game's hips
joint as the Clip moves the hips, scaled by the joint's height, and turns the body about that joint
(KKBP's ADR 0065). `hips_move` takes that move back out of a key, as a share of the joint's height, and
`torso_location` puts it on another Rig about its own joint.
"""

from __future__ import annotations

import math

CLIP_FPS = 30          # every asset's own rate (D7)
MIDDLE_HEIGHT = 0.5    # the Reference Characters' height: the `_M` member an asset holds (ADR 0004)


# --- Height Blends ---------------------------------------------------------------------------------

def weights(thresholds: list[float], height: float) -> list[float]:
    """Each member's weight at `height`, as the game's 1D blend tree gives them: the two members whose
    thresholds surround it share by distance, and outside the thresholds the nearest member has it all."""
    if not thresholds:
        raise ValueError("a Height Blend has members")
    order = sorted(range(len(thresholds)), key=lambda i: thresholds[i])
    out = [0.0] * len(thresholds)
    if height <= thresholds[order[0]]:
        out[order[0]] = 1.0
        return out
    if height >= thresholds[order[-1]]:
        out[order[-1]] = 1.0
        return out
    for lo, hi in zip(order, order[1:]):
        a, b = thresholds[lo], thresholds[hi]
        if a <= height <= b:
            share = (height - a) / (b - a) if b > a else 0.0
            out[lo], out[hi] = 1.0 - share, share
            return out
    raise AssertionError("unreachable")


def blend_length(lengths: list[float], weights_: list[float]) -> float:
    """The blend's length: the members' lengths weighted, as the game times a blend tree. Each member is
    played at the same share of its own length (`member_time`), so members of unequal length stay in step."""
    return sum(n * w for n, w in zip(lengths, weights_))


def member_time(phase: float, length: float) -> float:
    """Where a member of `length` frames is at `phase` (0 to 1) of the blend."""
    return phase * length


# --- the scene's frame rate (D17) ------------------------------------------------------------------

def scene_frames(length: float, fps: float) -> int:
    """How many frames an Animation of `length` Clip frames spans at the scene's `fps`, rounded to whole
    frames: it then has keys on frames 0 to this, and plays at most half a frame long or short."""
    return max(1, round(length * fps / CLIP_FPS))


def phases(frames: int) -> list[float]:
    """The share of the Animation each whole scene frame 0 to `frames` shows. The first and last keys
    fall on the Clip's own ends, so a looping Clip closes."""
    return [k / frames for k in range(frames + 1)]


# --- quaternions -----------------------------------------------------------------------------------

def q_mul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)


def q_inv(q):
    """The inverse of a unit quaternion."""
    w, x, y, z = q
    return (w, -x, -y, -z)


def q_normal(q):
    n = math.sqrt(sum(c * c for c in q))
    if n == 0.0:
        return (1.0, 0.0, 0.0, 0.0)
    return tuple(c / n for c in q)


def q_dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def q_rotate(q, v):
    """`v` turned by the unit quaternion `q`."""
    return tuple(q_mul(q_mul(q, (0.0, *v)), q_inv(q))[1:])


def q_angle(a, b) -> float:
    """The angle in degrees between two unit quaternions' rotations."""
    w, x, y, z = q_mul(q_inv(q_normal(a)), q_normal(b))
    return math.degrees(2.0 * math.atan2(math.sqrt(x * x + y * y + z * z), abs(w)))


def q_blend(quaternions, weights_):
    """The weighted mix of rotations: each turned to the same side as the first weighted one, summed and
    normalised, as the game mixes a blend's rotations."""
    pairs = [(q, w) for q, w in zip(quaternions, weights_) if w > 0.0]
    if len(pairs) == 1:
        return q_normal(pairs[0][0])
    first = pairs[0][0]
    total = [0.0, 0.0, 0.0, 0.0]
    for q, w in pairs:
        s = w if q_dot(q, first) >= 0.0 else -w
        for i in range(4):
            total[i] += q[i] * s
    return q_normal(total)


def v_blend(vectors, weights_):
    return tuple(sum(v[i] * w for v, w in zip(vectors, weights_)) for i in range(len(vectors[0])))


# --- moving keys to another Rig --------------------------------------------------------------------

def refit_rotation(basis, rest_from, rest_to):
    """A control's key (`basis`, its rotation from rest) made on a Rig where the control rests at
    `rest_from`, for a Rig where it rests at `rest_to`: the same change in the Rig's space."""
    change = q_mul(q_mul(rest_from, basis), q_inv(rest_from))
    return q_normal(q_mul(q_mul(q_inv(rest_to), change), rest_to))


def hips_move(location, rotation, rest, head, joint):
    """How far the Clip moved the hips at a torso key, as a share of the hips joint's height: the key's
    location and rotation (`basis`) on a Rig whose torso rests at `rest` with its head at `head`, and
    whose hips joint is at `joint`."""
    placed = _add(head, q_rotate(rest, location))
    turn = q_mul(q_mul(rest, rotation), q_inv(rest))
    pivot = q_rotate(turn, _sub(head, joint))
    moved = _sub(_sub(placed, joint), pivot)
    return tuple(c / joint[2] for c in moved)


def torso_location(move, rotation_from, rest_from, rest_to, head_to, joint_to):
    """The torso key's location on another Rig: the hips joint moved by `move` (`hips_move`) times this
    Rig's joint height, the body turned about it as the key turns it (`rotation_from`, made on a Rig
    whose torso rests at `rest_from`), back in the torso's own rest space."""
    turn = q_mul(q_mul(rest_from, rotation_from), q_inv(rest_from))
    placed = _add(_add(joint_to, tuple(c * joint_to[2] for c in move)), q_rotate(turn, _sub(head_to, joint_to)))
    return q_rotate(q_inv(rest_to), _sub(placed, head_to))


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


# --- a character's height without its card ---------------------------------------------------------

def height_from_hips(hips: float, table: list[tuple[float, float]] | None) -> float:
    """The height slider a body of hips joint height `hips` (metres) most likely has, read back from a
    Game's measured `table` of (slider, hips height), clamped to the table's ends. Without a table (a
    body whose height the slider doesn't change) it is the middle height."""
    if not table:
        return MIDDLE_HEIGHT
    rows = sorted(table, key=lambda r: r[1])
    if hips <= rows[0][1]:
        return rows[0][0]
    if hips >= rows[-1][1]:
        return rows[-1][0]
    for (s0, h0), (s1, h1) in zip(rows, rows[1:]):
        if h0 <= hips <= h1:
            return s0 + (s1 - s0) * ((hips - h0) / (h1 - h0) if h1 > h0 else 0.0)
    raise AssertionError("unreachable")
