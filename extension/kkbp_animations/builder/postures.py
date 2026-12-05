"""Postures (D12, ADR 0011): what a Pose's body is doing as a whole, worked out from the Clip at the
Pose's frame.

From the Clip's own skeleton, in its own units (the floor is z = 0, as the Clip stands its root there),
heights over the hips' height at rest:

- `height`: the hips' height.
- `tilt`: the angle between the line from the hips to the neck and straight up, in degrees.
- `thighs`: each thigh's angle from straight down: about 0 standing, 85 sitting on a chair.
- `bend`: the mean angle each knee bends: 0 straight, near 155 kneeling on folded legs or squatting.
- `knee`: the lower knee's height.
- `drop`: how far the hips are above the higher knee: about 0.17 sitting on a chair, 0.3 to 0.45 in a
  fighting stance.

The rules, in order, measured on the whole KK Studio List against its posture-like categories:

1. Lying: the torso tilted more than LYING_TILT with the hips below LYING_HEIGHT, or tilted more than
   FLOOR_TILT with the hips on the floor (below FLOOR_HEIGHT); but not a body kneeling on folded legs
   (a knee on the floor, the hips up off it), which is bowing.
2. Standing: the hips above STANDING_HEIGHT, with a thigh hanging down (under STANDING_THIGH) or the
   hips well above the knees (STANDING_DROP): stances, lunges and kicks included.
3. Kneeling: a knee on the floor.
4. Crouching: the hips low over deeply bent knees.
5. Sitting: anything else.

The Name Tables correct the Clips these get wrong.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..bundle import pose

POSTURES = ("Standing", "Sitting", "Kneeling", "Crouching", "Lying")
DOWN = (0.0, 0.0, -1.0)
LYING_TILT, LYING_HEIGHT = 60.0, 0.6
FLOOR_TILT, FLOOR_HEIGHT = 45.0, 0.15
STANDING_HEIGHT, STANDING_THIGH, STANDING_DROP = 0.6, 40.0, 0.25
KNEELING_KNEE = 0.09     # about 10 cm on KK's skeleton, whose hips stand 1.14 up at rest
FOLDED_HEIGHT = 0.25     # a kneeling body sits on its heels at least this high
CROUCHING_HEIGHT, CROUCHING_BEND = 0.5, 110.0


@dataclass(frozen=True)
class Measure:
    height: float
    tilt: float
    thigh: float
    bend: float
    knee: float
    thighs: tuple = ()           # each thigh's angle from straight down
    drop: float = 0.0            # how far the hips are above the higher knee, over their height at rest


def measure(bones, bone_index, skeleton, locals_) -> Measure:
    hips, neck = bone_index[skeleton.hips], bone_index[skeleton.neck]
    legs = [tuple(bone_index[n] for n in names) for names in zip(skeleton.thighs, skeleton.knees, skeleton.ankles)]
    rest_hips = pose.position(pose.worlds(bones, pose.rest_locals(bones), [hips])[hips])[2]
    w = pose.worlds(bones, locals_, [hips, neck, *(i for leg in legs for i in leg)])
    at = {i: pose.position(m) for i, m in w.items()}
    thighs = [pose.sub(at[k], at[t]) for t, k, _ in legs]
    shins = [pose.sub(at[a], at[k]) for _, k, a in legs]
    return Measure(height=at[hips][2] / rest_hips,
                   tilt=pose.angle(pose.sub(at[neck], at[hips]), (0.0, 0.0, 1.0)),
                   thigh=sum(pose.angle(v, DOWN) for v in thighs) / len(thighs),
                   bend=sum(pose.angle(u, v) for u, v in zip(thighs, shins)) / len(thighs),
                   knee=min(at[k][2] for _, k, _ in legs) / rest_hips,
                   thighs=tuple(pose.angle(v, DOWN) for v in thighs),
                   drop=(at[hips][2] - max(at[k][2] for _, k, _ in legs)) / rest_hips)


def posture(m: Measure) -> str:
    kneeling = m.knee < KNEELING_KNEE
    tilted = (m.tilt > LYING_TILT and m.height < LYING_HEIGHT) or (m.tilt > FLOOR_TILT and m.height < FLOOR_HEIGHT)
    if tilted and not (kneeling and m.height > FOLDED_HEIGHT):
        return "Lying"
    thighs = m.thighs or (m.thigh,)
    if m.height > STANDING_HEIGHT and (min(thighs) < STANDING_THIGH or m.drop > STANDING_DROP):
        return "Standing"
    if kneeling:
        return "Kneeling"
    if m.height < CROUCHING_HEIGHT and m.bend > CROUCHING_BEND:
        return "Crouching"
    return "Sitting"
