"""The hands' state (D13): open, relaxed or a fist, from how far the fingers bend at the Pose's frame.

A finger's bend is the sum of the angles between its segments, from the hand's line to the finger's
base onwards; a hand's is the mean over its four fingers (the thumb bends across the palm, not along
it, so it is left out). Under OPEN degrees a hand is open, over FIST a fist, between the two relaxed.
"""

from __future__ import annotations

from ..bundle import pose

STATES = ("open", "relaxed", "fist")
OPEN, FIST = 60.0, 160.0
CURLING = ("index", "middle", "ring", "little")


def bend(bones, bone_index, skeleton, locals_, side: int) -> float:
    s = "LR"[side]
    hand = bone_index[skeleton.hands[side]]
    joints = {f: [bone_index[j] for j in skeleton.fingers[s][f]] for f in CURLING}
    w = pose.worlds(bones, locals_, [hand, *(j for js in joints.values() for j in js)])
    total = 0.0
    for js in joints.values():
        points = [pose.position(w[hand])] + [pose.position(w[j]) for j in js]
        segments = [pose.sub(b, a) for a, b in zip(points, points[1:])]
        total += sum(pose.angle(u, v) for u, v in zip(segments, segments[1:]))
    return total / len(joints)


def state(degrees: float) -> str:
    return "open" if degrees < OPEN else "fist" if degrees > FIST else "relaxed"
