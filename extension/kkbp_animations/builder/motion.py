"""Whether a Clip loops, plays once or stands still (D13's "loop or still" tag).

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
