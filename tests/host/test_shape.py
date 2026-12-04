"""characters/shape.py: the game's slider keys and categories."""

import struct

from kkbp_animations.extractor.characters import shape


def test_keys_between_and_at_the_ends():
    keys = [shape.Key((0, 0, 0), (350, 0, 0), (1, 1, 1)), shape.Key((1, 2, 3), (10, 0, 0), (2, 2, 2))]
    assert shape.key_at(keys, 0.0) is keys[0] and shape.key_at(keys, 1.0) is keys[1]
    k = shape.key_at(keys, 0.5)
    assert k.pos == (0.5, 1.0, 1.5) and k.scl == (1.5, 1.5, 1.5)
    assert abs(k.rot[0] - 360.0) < 1e-9   # the short way round


def test_read_keys_and_categories():
    name = "cf_a_head".encode()
    data = struct.pack("<i", 1) + bytes([len(name)]) + name + struct.pack("<i", 1) + struct.pack("<i9f", 0, *range(9))
    assert shape.read_keys(data)["cf_a_head"][0].scl == (6.0, 7.0, 8.0)
    cats = shape.read_categories("1\tcf_a_head\t0\t0\t0\t0\t0\t0\t1\t1\t0\r\n")
    assert cats == [(1, "cf_a_head", [[False] * 3, [False] * 3, [True, True, False]])]


def test_male_height_is_fixed():
    assert shape.slider_values({"shapeValueBody": [0.2] * 14}, "male")[0] == 0.6
    assert shape.slider_values({"shapeValueBody": [0.2] * 14}, "female", nip_stand=1.0)[13] == 1.0
