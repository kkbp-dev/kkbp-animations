"""characters/: Bone Groups, the colours (ADR 0010), the glb writer and the rig's ids."""

import json
import struct

import numpy as np

from kkbp_animations.extractor.characters import roles, skin
from kkbp_animations.extractor.characters.export import Rig
from kkbp_animations.extractor.characters.glb import FLOAT, Glb


def test_groups_follow_kkbp():
    assert roles.body_group("cf_j_sk_00_00", False) == "skirt"
    assert roles.body_group("cf_d_bust01_L", False) == "breast"
    assert roles.body_group("cf_J_Eye01_s_L", True) == "eye"
    assert roles.body_group("cf_J_Nose_t", True) == "face"
    assert roles.body_group("cf_j_spine01", False) == "deform"
    assert roles.body_group("cf_t_root", False) == "helper"
    assert roles.ROLES["cf_j_index02_R"] == "right_index_intermediate"
    assert roles.is_hit("cf_hit_head") and not roles.is_hit("cf_j_head")


def test_dark_is_main_times_the_shadow_colour():
    main = skin.flat([1.0, 0.8, 0.6, 1.0], size=2)
    light, dark = skin.light_dark(main, [0.5, 1.0, 1.0, 1.0])
    assert (light == main).all()
    assert dark[0, 0].tolist() == [128, 204, 153, 255]


def test_skin_is_half_main_half_sub():
    assert np.allclose(skin.skin_color({"skinMainColor": [1, 1, 1, 1], "skinSubColor": [1, 0, 0, 1]}), [1, 0.5, 0.5, 1])


def test_a_colour_mask_picks_the_colours():
    tex = np.full((1, 2, 4), 255, dtype=np.uint8)
    mask = np.array([[[255, 0, 0, 255], [0, 255, 0, 255]]], dtype=np.uint8)
    out = skin.colored(tex, mask, [[1, 0, 0, 1], [0, 0, 1, 1], [0, 1, 0, 1]])
    assert out[0, 0, :3].tolist() == [255, 0, 0] and out[0, 1, :3].tolist() == [0, 0, 255]


def test_overlapping_channels_of_one_colour_dont_darken_it():
    tex = np.full((1, 1, 4), 255, dtype=np.uint8)
    mask = np.array([[[255, 255, 0, 255]]], dtype=np.uint8)
    pink = [0.937, 0.318, 0.596, 1]
    out = skin.colored(tex, mask, [pink, pink, pink])
    assert out[0, 0, :3].tolist() == [239, 81, 152]


def test_the_later_channel_wins_where_they_overlap():
    tex = np.full((1, 1, 4), 255, dtype=np.uint8)
    mask = np.array([[[255, 255, 0, 255]]], dtype=np.uint8)
    assert skin.colored(tex, mask, [[1, 0, 0, 1], [0, 0, 1, 1], [0, 1, 0, 1]])[0, 0, :3].tolist() == [0, 0, 255]


def test_glb_layout():
    g = Glb()
    g.vec([[0, 0, 0], [1, 2, 3]], 3, bounds=True)
    data = g.write({"asset": {"version": "2.0"}})
    magic, version, length = struct.unpack_from("<III", data)
    assert (magic, version, length) == (0x46546C67, 2, len(data))
    (n,) = struct.unpack_from("<I", data, 12)
    doc = json.loads(data[20:20 + n])
    assert doc["accessors"][0] == {"bufferView": 0, "componentType": FLOAT, "count": 2, "type": "VEC3",
                                   "min": [0.0, 0.0, 0.0], "max": [1.0, 2.0, 3.0]}


def test_ids_are_unique_and_a_role_stays_on_the_shallowest():
    rig = Rig()
    a = rig.add("cf_J_FaceRoot", None, np.eye(4), "face", "face_root")
    rig.add("cf_J_FaceRoot", a, np.eye(4), "face", "face_root")
    rig.assign_ids()
    assert [b.id for b in rig.bones] == ["cf_J_FaceRoot", "cf_J_FaceRoot_2"]
    assert [b.role for b in rig.bones] == ["face_root", None]
