"""identity.py: two Clips are one within 0.5°, 2 mm and 0.002 on every frame (ADR 0006)."""

import numpy as np

from kkbp_animations.extractor.identity import Merger, Rest, same

REST = Rest.of(np.zeros((3, 3)), np.tile([1.0, 0, 0, 0], (3, 1)), np.ones((3, 3)), [None, 0, 1])


def turn(deg):
    return np.array([np.cos(np.radians(deg) / 2), 0, 0, np.sin(np.radians(deg) / 2)])


def clip(deg, move=0.0):
    return {(1, "rotation"): np.array([turn(0), turn(deg)]), (2, "translation"): np.array([[0.0, 0, move]] * 2)}


def test_within_the_tolerances():
    assert same(clip(10), clip(10.4, 0.0019), REST)
    assert not same(clip(10), clip(10.6), REST)
    assert not same(clip(10), clip(10, 0.0021), REST)


def test_a_missing_track_is_the_rest_pose():
    a = clip(0.3)
    b = {(1, "rotation"): np.array([turn(0)])}
    assert same(a, b, REST)


def test_the_merger_keeps_the_first():
    store = {"first": clip(10), "far": clip(40)}
    m = Merger(REST, store.__getitem__)
    for cid in ("first", "far"):
        match, fp = m.find(("female", 1, False), store[cid], 1)
        assert match is None
        m.keep(("female", 1, False), cid, fp)
    assert m.find(("female", 1, False), clip(10.2), 1)[0] == "first"
    assert m.find(("male", 1, False), clip(10.2), 1)[0] is None
