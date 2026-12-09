"""builder.shapes: a Hand Shape's pose, its mirror image, its key, and the hand-made Hand Shapes (ADR 0019).

The skeleton here is a root with a hand and a finger on each side, the right side the left's mirror image
across x = 0, as the games' skeletons are (0.45 mm apart at most in KK)."""

import math
import re
import tomllib

import pytest

from bundle.clipfile import Track
from bundle.reader import Bone
from kkbp_animations.builder import hands, shapes
from kkbp_animations.builder.games import SKELETONS, Skeleton
from kkbp_animations.builder.names import TABLES, NameTables
from kkbp_animations.bundle import pose


def turn(degrees, axis):
    h = math.radians(degrees) / 2
    n = math.sqrt(sum(a * a for a in axis))
    return (math.cos(h), *(math.sin(h) * a / n for a in axis))


def mirror_q(q):
    """The mirror image across x = 0 of a turn."""
    w, x, y, z = q
    return (w, x, -y, -z)


HAND_L = ((0.3, 0.0, 1.0), turn(20, (0, 1, 1)), (1.0, 1.0, 1.0))
FINGER_L = ((0.05, 0.01, 0.0), turn(10, (0, 0, 1)), (1.0, 0.9, 0.9))


def skeleton_bones(right_finger_roll=0.0):
    """root, hand_L, finger_L, hand_R, finger_R; the right finger's rest rolled about its own x if asked
    (a twin whose rest isn't the exact mirror image)."""
    def bone(i, name, parent, t, q, s):
        return Bone(i, name, parent, tuple(t), tuple(q), tuple(s))
    (ht, hq, hs), (ft, fq, fs) = HAND_L, FINGER_L
    fq_r = mirror_q(fq)
    if right_finger_roll:
        fq_r = _mul(fq_r, turn(right_finger_roll, (1, 0, 0)))
    return [bone(0, "root", None, (0, 0, 0), (1, 0, 0, 0), (1, 1, 1)),
            bone(1, "hand_L", 0, ht, hq, hs), bone(2, "finger_L", 1, ft, fq, fs),
            bone(3, "hand_R", 0, (-ht[0], ht[1], ht[2]), mirror_q(hq), hs),
            bone(4, "finger_R", 3, (-ft[0], ft[1], ft[2]), fq_r, fs)]


def _mul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw)


SK = Skeleton(hips="root", neck="root", thighs=("root", "root"), knees=("root", "root"), ankles=("root", "root"),
              hands=("hand_L", "hand_R"), fingers={})
CURL = turn(70, (0, 0, 1))


def posed_left(bones):
    """A Clip curling the left finger, and moving the hand and the root, which a Hand Shape leaves at rest."""
    return [Track(2, "rotation", False, [CURL]), Track(1, "rotation", False, [turn(45, (1, 0, 0))]),
            Track(0, "translation", False, [(0.0, 0.5, 0.0)])]


def world_turn(bones, locals_, i):
    """A bone's world turn from its rest, as a quaternion."""
    w = pose.worlds(bones, locals_, [i])[i]
    r = pose.worlds(bones, pose.rest_locals(bones), [i])[i]
    d = pose.matmul(w, shapes.inverse(r))
    return shapes.quaternion([[d[k][c] / pose.length([d[0][c], d[1][c], d[2][c]]) for c in range(3)] for k in range(3)])


def index(bones):
    return {b.name: b.index for b in bones}


def test_the_hand_the_game_poses_keeps_its_fingers_and_everything_above_stays_at_rest():
    bones = skeleton_bones()
    locals_, keep = shapes.hand_locals(bones, index(bones), SK, posed_left(bones), 0, 0, 0)
    assert keep == [2]
    assert locals_[2][1] == CURL
    rest = pose.rest_locals(bones)
    assert locals_[0] == list(rest[0]) and locals_[1] == list(rest[1])


@pytest.mark.parametrize("roll", [0.0, 30.0])
def test_the_other_hand_gets_the_mirror_image_of_the_fingers_turn(roll):
    bones = skeleton_bones(roll)
    locals_, keep = shapes.hand_locals(bones, index(bones), SK, posed_left(bones), 0, 0, 1)
    assert keep == [4]
    left, _ = shapes.hand_locals(bones, index(bones), SK, posed_left(bones), 0, 0, 0)
    want = mirror_q(world_turn(bones, left, 2))
    got = world_turn(bones, locals_, 4)
    assert pose.angle_between(want, got) < 1e-6
    assert pose.angle_between(got, (1, 0, 0, 0)) > 10   # it moved
    assert locals_[3] == list(pose.rest_locals(bones)[3])   # the hand itself stays at rest
    if not roll:   # twins whose rest is the exact mirror image: the local turn is mirrored too
        assert pose.angle_between(locals_[4][1], mirror_q(CURL)) < 1e-6


def test_mirroring_a_mirror_gives_the_hand_back():
    bones = skeleton_bones(15.0)
    bi = index(bones)
    right, _ = shapes.hand_locals(bones, bi, SK, posed_left(bones), 0, 0, 1)
    back = [Track(4, "rotation", False, [tuple(right[4][1])]), Track(4, "translation", False, [tuple(right[4][0])]),
            Track(4, "scale", False, [tuple(right[4][2])])]
    left, _ = shapes.hand_locals(bones, bi, SK, back, 0, 1, 0)
    assert pose.angle_between(left[2][1], CURL) < 1e-6


def test_a_bone_with_no_twin_stays_at_rest():
    bones = skeleton_bones() + [Bone(5, "ring_R", 3, (-0.05, 0.0, 0.01), (1, 0, 0, 0), (1, 1, 1))]
    locals_, keep = shapes.hand_locals(bones, index(bones), SK, posed_left(bones), 0, 0, 1)
    assert keep == [4, 5] and locals_[5] == list(pose.rest_locals(bones)[5])


def test_inverse_and_decompose_undo_trs_with_uneven_scale():
    t, q, s = (0.1, -0.2, 0.3), turn(33, (1, 2, 3)), (1.0, 0.9, 0.8)
    m = pose.trs(t, q, s)
    one = pose.matmul(m, shapes.inverse(m))
    assert all(abs(one[i][j] - (i == j)) < 1e-12 for i in range(4) for j in range(4))
    t2, q2, s2 = shapes.decompose(m)
    assert max(abs(a - b) for a, b in zip(t + s, t2 + s2)) < 1e-12 and pose.angle_between(q, q2) < 1e-6


@pytest.mark.parametrize("degrees,axis", [(179, (1, 0, 0)), (179, (0, 1, 0)), (179, (0, 0, 1)), (5, (1, 1, 0))])
def test_quaternion_from_any_rotation(degrees, axis):
    q = turn(degrees, axis)
    m = pose.trs((0, 0, 0), q, (1, 1, 1))
    assert pose.angle_between(shapes.quaternion([r[:3] for r in m[:3]]), q) < 1e-6


def test_keys_tell_the_hands_the_source_and_the_frame_apart():
    keys = {shapes.game_key("c", f, src, side) for f in (1, 2) for src in ("left", "right") for side in ("left", "right")}
    assert len(keys) == 8 and all(re.fullmatch(r"[0-9a-f]{32}", k) for k in keys)
    assert shapes.made_key({"a": [1, 0, 0, 0]}) != shapes.made_key({"a": [0.9, 0.1, 0, 0]})
    assert shapes.made_key({"a": [1, 0, 0, 0], "b": [1, 0, 0, 0]}) == shapes.made_key({"b": [1, 0, 0, 0], "a": [1, 0, 0, 0]})


# --- the shipped tables --------------------------------------------------------------------------------

def test_the_hand_made_shapes_are_unit_turns_of_both_hands_fifteen_controls():
    made = shapes.load_hand_made()
    assert set(made) == {"Finger Pose 5", "Finger Pose 6", "Finger Pose 8", "Finger Pose 10"}
    for name, shape in made.items():
        assert shape["state"] in hands.STATES
        for side in "LR":
            assert len(shape[side]) == 15 and all(c.endswith(f"_{side}") for c in shape[side])
            assert all(abs(math.sqrt(sum(v * v for v in q)) - 1) < 1e-5 for q in shape[side].values())
        assert {c[:-2] for c in shape["L"]} == {c[:-2] for c in shape["R"]}
    keys = [shapes.made_key(s[side]) for s in made.values() for side in "LR"]
    assert len(set(keys)) == len(keys)


def test_every_hand_shape_name_is_one_of_a_numbered_set_with_no_gaps():
    tables = NameTables.load("KK")
    names = list(tables.hand_shapes) + list(shapes.load_hand_made())
    assert len(names) == len(set(names)) == 44
    groups: dict[str, list[int]] = {}
    for n in names:
        head, _, number = n.rpartition(" ")
        groups.setdefault(head, []).append(int(number))
    assert all(sorted(ns) == list(range(1, len(ns) + 1)) for ns in groups.values()), groups


def test_the_kk_rows_name_entries_by_key_and_kk_names_its_sides():
    data = tomllib.loads((TABLES / "KK.toml").read_text(encoding="utf-8"))
    assert all(re.fullmatch(r"(studio/\d+/\d+/\d+|maker/\d+|story/[^/]+/.+)", row["entry"])
               for row in data["hand_shapes"].values())
    assert SKELETONS["KK"].other_side("cf_j_index01_L") == "cf_j_index01_R"
    assert SKELETONS["KK"].other_side("cf_j_hips") is None
