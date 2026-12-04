"""transforms.py: Unity's Euler order, matrices and their decomposition."""

import numpy as np

from kkbp_animations.extractor.transforms import decompose, euler_quaternion, multiply, quaternion_matrix, trs


def axis(a, deg):
    v = np.zeros(3)
    v["xyz".index(a)] = np.sin(np.radians(deg) / 2)
    return np.array([*v, np.cos(np.radians(deg) / 2)])


def test_unity_turns_about_z_then_x_then_y():
    q = euler_quaternion([10, 20, 30])
    expected = multiply(multiply(axis("y", 20), axis("x", 10)), axis("z", 30))
    assert np.allclose(q, expected)


def test_decompose_undoes_trs():
    q = euler_quaternion([30, -40, 70])
    t, r, s = decompose(trs([1, 2, 3], q, [0.9, 1.1, 1.2]))
    assert np.allclose(t, [1, 2, 3]) and np.allclose(s, [0.9, 1.1, 1.2])
    assert np.allclose(quaternion_matrix(r), quaternion_matrix(q))
