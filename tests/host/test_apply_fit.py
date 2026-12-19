"""Apply's arithmetic (apply/fit.py): Height Blend weights and timing, the scene's frames, and moving a
key from the Reference Character's Rig to another Rig as KKBP's retarget would have put it there."""

import math
import random

import pytest

from kkbp_animations.apply import fit

THRESHOLDS = [0.0, 0.5, 1.0]


@pytest.mark.parametrize("height, expected", [
    (0.0, [1, 0, 0]), (0.25, [0.5, 0.5, 0]), (0.5, [0, 1, 0]), (0.8, [0, 0.4, 0.6]), (1.0, [0, 0, 1]),
    (-0.3, [1, 0, 0]), (1.7, [0, 0, 1]),   # sliders beyond the game's range: the nearest member
])
def test_height_blend_weights_follow_the_games_blend_tree(height, expected):
    assert fit.weights(THRESHOLDS, height) == pytest.approx(expected)
    assert fit.weights([1.0, 0.0, 0.5], height) == pytest.approx([expected[2], expected[0], expected[1]])


def test_members_of_unequal_length_are_timed_by_their_share():
    w = fit.weights(THRESHOLDS, 0.25)
    assert fit.blend_length([345, 325, 325], w) == pytest.approx(335)
    assert fit.member_time(0.5, 345) == pytest.approx(172.5)


@pytest.mark.parametrize("length, fps, frames", [(40, 30, 40), (40, 24, 32), (40, 25, 33), (40, 60, 80),
                                                 (130, 29.97, 130), (1, 24, 1), (0, 24, 1)])
def test_an_animation_spans_whole_scene_frames(length, fps, frames):
    n = fit.scene_frames(length, fps)
    assert n == frames
    assert abs(n - length * fps / fit.CLIP_FPS) <= 0.5 or length * fps / fit.CLIP_FPS < 1
    p = fit.phases(n)
    assert p[0] == 0.0 and p[-1] == 1.0 and len(p) == n + 1   # a loop closes on its first key


def _rand_q(rng):
    q = fit.q_normal([rng.gauss(0, 1) for _ in range(4)])
    return q if q[0] >= 0 else tuple(-c for c in q)


def _axis_angle(axis, degrees):
    s = math.sin(math.radians(degrees) / 2)
    n = math.sqrt(sum(a * a for a in axis))
    return (math.cos(math.radians(degrees) / 2), *(a / n * s for a in axis))


def test_blended_rotations_take_the_short_way_and_stay_unit():
    a, b = _axis_angle((0, 0, 1), 10), _axis_angle((0, 0, 1), 50)
    mid = fit.q_blend([a, tuple(-c for c in b)], [0.5, 0.5])   # b given with the other sign
    assert fit.q_angle(mid, _axis_angle((0, 0, 1), 30)) < 1e-6
    assert math.isclose(sum(c * c for c in mid), 1.0)
    assert fit.q_blend([a, b], [1.0, 0.0]) == pytest.approx(a)


def test_a_key_moved_to_another_rig_makes_the_same_change_there():
    rng = random.Random(4)
    for _ in range(50):
        change = _rand_q(rng)                    # the game bone's change, in the Rig's space
        rest_a, rest_b = _rand_q(rng), _rand_q(rng)
        basis_a = fit.q_mul(fit.q_mul(fit.q_inv(rest_a), change), rest_a)
        basis_b = fit.refit_rotation(basis_a, rest_a, rest_b)
        again = fit.q_mul(fit.q_mul(rest_b, basis_b), fit.q_inv(rest_b))
        assert fit.q_angle(again, change) < 1e-6


def _retarget_torso(move, turn, rest, head, joint, source_hips):
    """The torso key KKBP's retarget makes (tools/animation.py): the hips joint moved by the source's move
    times joint height over the source hips' height, the body turned about the joint."""
    ratio = joint[2] / source_hips
    placed = tuple(j + m * ratio for j, m in zip(joint, move))
    placed = tuple(p + r for p, r in zip(placed, fit.q_rotate(turn, tuple(h - j for h, j in zip(head, joint)))))
    location = fit.q_rotate(fit.q_inv(rest), tuple(p - h for p, h in zip(placed, head)))
    rotation = fit.q_mul(fit.q_mul(fit.q_inv(rest), turn), rest)
    return location, rotation


def test_the_torso_moves_about_each_rigs_own_hips_joint():
    rng = random.Random(7)
    for _ in range(50):
        move = tuple(rng.uniform(-0.5, 0.5) for _ in range(3))   # the Clip's hips move, in the source's units
        turn, source_hips = _rand_q(rng), rng.uniform(0.8, 1.1)
        ref = dict(rest=_rand_q(rng), head=(0.0, 0.01, 0.92), joint=(0.0, -0.01, 0.98))
        other = dict(rest=_rand_q(rng), head=(0.02, 0.0, 0.81), joint=(0.0, 0.0, 0.86))
        loc_a, rot_a = _retarget_torso(move, turn, ref["rest"], ref["head"], ref["joint"], source_hips)
        loc_b, rot_b = _retarget_torso(move, turn, other["rest"], other["head"], other["joint"], source_hips)
        share = fit.hips_move(loc_a, rot_a, ref["rest"], ref["head"], ref["joint"])
        assert share == pytest.approx(tuple(m / source_hips for m in move))
        got = fit.torso_location(share, rot_a, ref["rest"], other["rest"], other["head"], other["joint"])
        assert got == pytest.approx(loc_b, abs=1e-9)
        assert fit.q_angle(fit.refit_rotation(rot_a, ref["rest"], other["rest"]), rot_b) < 1e-6


def test_height_without_a_card_is_read_back_from_the_hips():
    table = [(0.0, 0.80), (0.5, 0.86), (1.0, 0.92)]
    assert fit.height_from_hips(0.83, table) == pytest.approx(0.25)
    assert fit.height_from_hips(0.70, table) == 0.0 and fit.height_from_hips(1.2, table) == 1.0
    assert fit.height_from_hips(0.83, None) == fit.MIDDLE_HEIGHT


def test_each_games_hips_table_rises_with_the_slider():
    from kkbp_animations.apply import games
    for game, tables in games.HIPS_HEIGHTS.items():
        for sex, rows in tables.items():
            if rows:
                assert [s for s, _ in rows] == sorted(s for s, _ in rows) and rows[0][0] == 0.0 and rows[-1][0] == 1.0
                assert all(h0 < h1 for (_, h0), (_, h1) in zip(rows, rows[1:])), (game, sex)
                assert fit.height_from_hips(rows[2][1], rows) == pytest.approx(rows[2][0])
    assert games.hips_table("KK", "male") is None and games.hips_table("KK", None) == games.HIPS_HEIGHTS["KK"]["female"]
    assert games.hips_from_bone("KK", (0.0, 0.0153, 0.9155)) == pytest.approx((0.0, 0.0, 1.0445), abs=2e-4)


def test_kks_is_fitted_as_kk_is():
    """KKS's body measured the same as KK's (tools/apply_check.py --game KKS --hips): its hips joint at each
    height and its hips bone's head, here the KKS female at 0.8."""
    from kkbp_animations.apply import games
    assert games.hips_table("KKS", None) == games.hips_table("KK", None)
    assert games.hips_table("KKS", "male") is None
    assert fit.height_from_hips(1.099, games.hips_table("KKS", None)) == pytest.approx(0.8)
    assert games.hips_from_bone("KKS", (0.0, 0.0161, 0.9632)) == pytest.approx((0.0, 0.0, 1.099), abs=2e-4)
