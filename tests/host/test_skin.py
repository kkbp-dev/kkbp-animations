"""unity._skin: a mesh's bone indices and weights as four per vertex, from Unity 5.6's and Unity 2019's forms."""

import numpy as np
import pytest

from kkbp_animations.extractor.unity import _skin


def test_four_stay_four():
    i, w = _skin([(1, 2, 3, 4)], [(0.4, 0.3, 0.2, 0.1)], 1)
    assert i.tolist() == [[1, 2, 3, 4]] and np.allclose(w, [[0.4, 0.3, 0.2, 0.1]])


def test_fewer_are_padded():
    i, w = _skin([(5, 6), (7, 8)], [(0.75, 0.25), (1.0, 0.0)], 2)
    assert i.tolist() == [[5, 6, 0, 0], [7, 8, 0, 0]] and np.allclose(w, [[0.75, 0.25, 0, 0], [1, 0, 0, 0]])


def test_the_left_out_weight_is_what_the_others_leave():
    i, w = _skin([(5, 6, 7)], [(0.5, 0.25)], 1)
    assert i.tolist() == [[5, 6, 7, 0]] and np.allclose(w, [[0.5, 0.25, 0.25, 0]])


def test_one_bone_has_no_weights():
    i, w = _skin([(9,), (3,)], None, 2)
    assert i.tolist() == [[9, 0, 0, 0], [3, 0, 0, 0]] and np.allclose(w, [[1, 0, 0, 0]] * 2)


def test_no_skin():
    assert _skin(None, None, 3) == (None, None)


def test_mismatched_counts_stop():
    with pytest.raises(ValueError):
        _skin([(1, 2, 3, 4)], [(1.0,)], 1)
