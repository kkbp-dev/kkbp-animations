"""bundle.reader and bundle.pose: opening a checked Bundle Folder and composing a Clip's pose."""

import math

import pytest

from bundle import pose
from bundle.reader import BundleError, ClipBundle
from bundle_builder import ClipBundleBuilder, edit_json


@pytest.fixture
def opened(tmp_path):
    b = ClipBundleBuilder()
    path = b.build(tmp_path)
    return b, ClipBundle(path, deep=True)


def test_it_reads_every_data_file(opened):
    b, cb = opened
    assert cb.game == "KK" and cb.nsfw
    assert [x.name for x in cb.bones] == [x["name"] for x in b.bones]
    assert cb.bones[cb.bone_index["cf_j_hips"]].parent == cb.bone_index["cf_n_height"]
    assert len(cb.clips) == len(b.clips) and len(cb.blends) == len(b.blends)
    assert len(cb.entries) == len(b.entries) and len(cb.positions) == len(b.positions)
    assert cb.character("female") == cb.path / "characters" / "female"


def test_a_bundle_the_checker_rejects_is_refused(tmp_path):
    path = ClipBundleBuilder().build(tmp_path)
    edit_json(path, "entries", lambda d: d["entries"].pop())
    with pytest.raises(BundleError) as caught:
        ClipBundle(path)
    assert caught.value.problems


def test_a_frame_takes_the_clips_values_and_the_rest_elsewhere(opened):
    b, cb = opened
    walk = next(i for i, c in cb.clips.items() if c["name"] == "f_walk")
    hips = cb.bone_index["cf_j_hips"]
    at = pose.frame_locals(cb.bones, cb.tracks(walk), 10)
    turned = pose.angle_between(at[hips][1], cb.bones[hips].rotation)
    assert turned == pytest.approx(math.degrees(0.05 * 10), abs=0.01)   # sway("cf_j_hips", 0.05, 0)
    index = cb.bone_index["cf_j_index01_L"]
    assert at[index][2] == pytest.approx(cb.bones[index].scale)          # untouched: the rest's scale


def test_world_matrices_compose_uneven_scale_as_unity_does(opened):
    _, cb = opened
    rest = pose.rest_locals(cb.bones)
    index, hand = cb.bone_index["cf_j_index01_L"], cb.bone_index["cf_j_hand_L"]
    w = pose.worlds(cb.bones, rest, [index])
    assert set(w) >= {index, hand, cb.bone_index["cf_j_root"]}
    expected = pose.matmul(w[hand], pose.trs(*rest[index]))
    assert sum(w[index], []) == pytest.approx(sum(expected, []))
    # the hips stand 0.9 up and the spine 0.1 above them
    assert pose.position(pose.worlds(cb.bones, rest, [cb.bone_index["cf_j_spine01"]])[cb.bone_index["cf_j_spine01"]]) \
        == pytest.approx((0.0, 0.0, 1.0))
