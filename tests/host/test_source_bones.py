"""Which bones the retarget's source armature holds (builder/motion.source_bones)."""

from types import SimpleNamespace as NS

from kkbp_animations.builder.motion import source_bones

REST = ([0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0], [1.0, 1.0, 1.0])
# hips (0) > hand (1) > finger (2) > tip (3); hips > foot (4)
BONES = [NS(index=i, parent=p, translation=REST[0], rotation=REST[1], scale=REST[2])
         for i, p in enumerate([None, 0, 1, 2, 0])]


def track(bone, rotation):
    return NS(bone=bone, attribute="rotation", animated=False, values=[rotation])


def test_the_bones_a_clip_moves_and_those_below_them():
    bent = [0.9659, 0.2588, 0.0, 0.0]
    assert source_bones(BONES, [track(2, bent), track(1, REST[1])]) == [2, 3]


def test_a_clip_that_moves_nothing_keeps_the_bones_it_binds():
    """Studio's flat hand is the fingers at rest: its asset keys them there, so it straightens a fist."""
    assert source_bones(BONES, [track(2, REST[1]), track(3, REST[1])]) == [2, 3]
    assert source_bones(BONES, [track(1, REST[1])]) == [1, 2, 3]
