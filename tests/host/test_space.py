"""space.py: Unity to Blender as the contract gives it, and Unity to glTF as KKBP's exporters write."""

import numpy as np
import pytest

from kkbp_animations.extractor import space
from kkbp_animations.extractor.transforms import quaternion_matrix, trs


def test_the_contract_conversions():
    assert space.vector_to_blender([1, 2, 3]).tolist() == [-1, -3, 2]
    assert space.quaternion_to_blender([0.1, 0.2, 0.3, 0.9]).tolist() == [0.9, 0.1, 0.3, -0.2]
    assert space.scale_to_blender([1, 2, 3]).tolist() == [1, 3, 2]


def _blender_matrix(t, q, s):
    w, x, y, z = q
    return trs(t, [x, y, z, w], s)


@pytest.mark.parametrize("seed", range(5))
def test_converted_parts_compose_to_the_converted_matrix(seed):
    rng = np.random.default_rng(seed)
    t, q, s = rng.normal(size=3), rng.normal(size=4), rng.uniform(0.5, 1.5, size=3)
    q /= np.linalg.norm(q)
    c = np.diag([1.0, 1.0, 1.0, 1.0])
    c[:3, :3] = [[-1, 0, 0], [0, 0, -1], [0, 1, 0]]   # a Unity vector into Blender's space
    expected = c @ trs(t, q, s) @ np.linalg.inv(c)
    got = _blender_matrix(space.vector_to_blender(t), space.quaternion_to_blender(q), space.scale_to_blender(s))
    assert np.allclose(got, expected)


def test_gltf_negates_x_only():
    m = trs([1, 2, 3], [0.0, 0.0, np.sin(0.3), np.cos(0.3)], [1, 1, 1])
    g = space.matrix_to_gltf(m)
    assert np.allclose(g[:3, 3], space.vector_to_gltf([1, 2, 3]))
    assert np.allclose(g[:3, :3], quaternion_matrix(space.quaternion_to_gltf([0.0, 0.0, np.sin(0.3), np.cos(0.3)])))
    assert space.triangles_to_gltf([0, 1, 2]).tolist() == [0, 2, 1]
