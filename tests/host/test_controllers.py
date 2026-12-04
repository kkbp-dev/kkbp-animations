"""controllers.flatten: what a state plays, as clip-bundle.md describes it (D5)."""

import pytest

from kkbp_animations.extractor.controllers import (Blend, ControllerError, HeightMembers, Leaf, Plays, flatten,
                                                   replace)

ARGS = dict(height="height", other_height="height1", variants={"motion": "motion", "Speed": "speed"}, other_at=0.5)


def heights(*clips, parameter="height"):
    return Blend(parameter, 0, tuple((t, c if isinstance(c, Blend) else Leaf(c)) for t, c in zip((0.0, 0.5, 1.0), clips)))


def test_one_clip():
    assert flatten(Leaf("a"), **ARGS) == Plays(((None, None, "a"),))


def test_a_height_blend():
    assert flatten(heights("s", "m", "l"), **ARGS) == \
        Plays(((None, None, HeightMembers(((0.0, "s"), (0.5, "m"), (1.0, "l")))),))


def test_variants_of_height_blends():
    m = Blend("motion", 0, ((0.0, heights("s1", "m1", "l1")), (1.0, heights("s2", "m2", "l2"))))
    p = flatten(m, **ARGS)
    assert [(v[0], v[1]) for v in p.items] == [("motion", 0.0), ("motion", 1.0)]
    assert p.items[1][2] == HeightMembers(((0.0, "s2"), (0.5, "m2"), (1.0, "l2")))


def test_both_heights_take_the_other_at_m():
    m = heights(*(heights(f"{a}S", f"{a}M", f"{a}L", parameter="height1") for a in "SML"))
    assert flatten(m, **ARGS).items[0][2] == HeightMembers(((0.0, "SM"), (0.5, "MM"), (1.0, "LM")), other_height=0.5)


def test_an_unknown_parameter_stops():
    with pytest.raises(ControllerError):
        flatten(Blend("Breast", 0, ((0.0, Leaf("a")), (1.0, Leaf("b")))), **ARGS)


def test_a_2d_blend_stops():
    with pytest.raises(ControllerError):
        flatten(Blend("height", 1, ((0.0, Leaf("a")),)), **ARGS)


def test_nothing_to_play():
    assert flatten(Leaf(None), **ARGS) is None


def test_a_height_blend_of_one_clip_is_the_clip():
    assert flatten(heights("a", "a", "a"), **ARGS) == Plays(((None, None, "a"),))


def test_override_replaces_clips():
    assert replace(heights("s", "m", "l"), {"m": "x"}).children[1][1] == Leaf("x")
