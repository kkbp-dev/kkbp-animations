"""Postures (D12): what a Pose's body is doing as a whole, worked out from the Clip at the Pose's frame.

From the Clip's own skeleton, in its own units (the floor is z = 0, as the Clip stands its root there):

- `height`: the hips' height over their height at rest.
- `tilt`: the angle between the line from the hips to the neck and straight up, in degrees.
- `thigh`: the mean angle between each thigh and straight down: about 0 standing, 90 sitting on a chair.
- `bend`: the mean angle each knee bends: 0 straight, near 150 in a deep squat.
- `knee`: the lower knee's height over the hips' height at rest.

The rules, in order: a tilted body low down is Lying; thighs hanging down with the hips well up is
Standing (bending over included); a knee on the floor is Kneeling; hips low over deeply bent knees is
Crouching; anything else is Sitting. The Name Tables correct the Clips these get wrong.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..bundle import pose

POSTURES = ("Standing", "Sitting", "Kneeling", "Crouching", "Lying")
DOWN = (0.0, 0.0, -1.0)
LYING_TILT, LYING_HEIGHT = 60.0, 0.6
STANDING_HEIGHT, STANDING_THIGH = 0.6, 40.0
KNEELING_KNEE = 0.09     # about 10 cm on KK's skeleton, whose hips stand 1.14 up at rest
CROUCHING_HEIGHT, CROUCHING_BEND = 0.5, 110.0


@dataclass(frozen=True)
class Measure:
    height: float
    tilt: float
    thigh: float
    bend: float
    knee: float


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
                   knee=min(at[k][2] for _, k, _ in legs) / rest_hips)


def posture(m: Measure) -> str:
    if m.tilt > LYING_TILT and m.height < LYING_HEIGHT:
        return "Lying"
    if m.height > STANDING_HEIGHT and m.thigh < STANDING_THIGH:
        return "Standing"
    if m.knee < KNEELING_KNEE:
        return "Kneeling"
    if m.height < CROUCHING_HEIGHT and m.bend > CROUCHING_BEND:
        return "Crouching"
    return "Sitting"
