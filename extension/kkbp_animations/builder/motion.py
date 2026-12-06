"""Whether a Clip loops, plays once or stands still (D13's "loop or still" tag), and which bones the
retarget's source armature needs.

A Clip is still when no bone turns more than STILL_DEGREES from its first frame and no bone moves more
than STILL_METRES; otherwise it loops where the game loops it and plays once where it doesn't.
"""

from __future__ import annotations

from ..bundle import pose

STILL_DEGREES = 1.0
STILL_METRES = 0.01


def kind(record: dict, tracks) -> str:
    for t in tracks:
        if not t.animated:
            continue
        first = t.values[0]
        if t.attribute == "rotation" and any(pose.angle_between(first, v) > STILL_DEGREES for v in t.values):
            return "loop" if record["loop"] else "once"
        if t.attribute == "translation" and any(pose.length(pose.sub(v, first)) > STILL_METRES for v in t.values):
            return "loop" if record["loop"] else "once"
    return "still"


MOVED = 1e-4   # a track's value this far from rest, on any frame, moves its bone


def source_bones(bones, tracks) -> list[int]:
    """The bones the retarget's source armature holds, parents first: those a track moves from rest on any
    frame, and every bone below them. A Clip that moves nothing from rest, such as Studio's flat hand
    (`par_straight`), holds a pose of those bones all the same: then the bones it binds, and below them."""
    rest = pose.rest_locals(bones)
    moved = set()
    for t in tracks:
        r = rest[t.bone][pose.ATTRIBUTE[t.attribute]]
        if any(max(abs(a - b) for a, b in zip(v, r)) > MOVED for v in t.values):
            moved.add(t.bone)
    keep = moved or {t.bone for t in tracks}
    for b in bones:   # parents come before children in the skeleton
        if b.parent is not None and b.parent in keep:
            keep.add(b.index)
    return [b.index for b in bones if b.index in keep]
