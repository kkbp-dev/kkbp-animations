"""Hand Shapes (ADR 0019) on KK's own Clips: a mirrored hand is the game's other hand.

Studio's hand poses come as a left and a right hand of each shape, so mirroring each left one onto the
right hand must give the game's own right one. Measured on the developer's install: 0.008° at most, over
the 15 finger joints of the 20 pairs (the 21st, the flat hand, is one Clip, ADR 0006). The skeleton's two
sides are each other's mirror image at rest within 0.45 mm."""

import shutil

import pytest

from bundle.reader import ClipBundle
from kkbp_animations.builder import shapes
from kkbp_animations.builder.games import FINGERS, SKELETONS
from kkbp_animations.bundle import pose
from kkbp_animations.extractor.extract import Options, extract, work_folder

MIRROR_DEGREES = 0.05
SYMMETRY_METRES = 0.001


@pytest.fixture(scope="module")
def hands_bundle(kk, tmp_path_factory):
    folder = tmp_path_factory.mktemp("hand-poses") / "KK"
    extract(kk.root, folder, Options(select=lambda r: r["source"] == "studio_hand"), log=lambda text: None)
    # without the Reference Characters the Manifest stays in the work folder: enough to read the Clips
    shutil.copy(work_folder(folder) / "manifest.without-characters.json", folder / "manifest.json")
    return ClipBundle(folder, checked=False)


def _turn(m) -> tuple:
    scale = [pose.length([m[r][c] for r in range(3)]) for c in range(3)]
    return shapes.quaternion([[m[r][c] / scale[c] for c in range(3)] for r in range(3)])


def test_the_two_sides_are_mirror_images_at_rest(hands_bundle):
    cb, sk = hands_bundle, SKELETONS["KK"]
    names = [sk.hands[0], *(j for f in FINGERS for j in sk.fingers["L"][f])]
    ids = [cb.bone_index[n] for n in names] + [cb.bone_index[sk.other_side(n)] for n in names]
    rest = pose.worlds(cb.bones, pose.rest_locals(cb.bones), ids)
    for n in names:
        (lx, ly, lz), (rx, ry, rz) = (pose.position(rest[cb.bone_index[x]]) for x in (n, sk.other_side(n)))
        assert pose.length((lx + rx, ly - ry, lz - rz)) < SYMMETRY_METRES, n


def test_a_mirrored_left_hand_pose_is_the_games_right_one(hands_bundle):
    cb, sk = hands_bundle, SKELETONS["KK"]
    pairs: dict[int, dict[str, str]] = {}
    for e in cb.entries:
        pairs.setdefault(e["no"], {})[e["hand"]] = e["plays"][0]["clip"]
    pairs = {no: p for no, p in pairs.items() if p["left"] != p["right"]}
    assert len(pairs) == 20
    joints = [cb.bone_index[j] for f in FINGERS for j in sk.fingers["R"][f][:3]]
    worst = 0.0
    for p in pairs.values():
        left, right = p["left"], p["right"]
        mirrored, _ = shapes.hand_locals(cb.bones, cb.bone_index, sk, cb.tracks(left), cb.clips[left]["frames"] // 2, 0, 1)
        own, _ = shapes.hand_locals(cb.bones, cb.bone_index, sk, cb.tracks(right), cb.clips[right]["frames"] // 2, 1, 1)
        wm, wo = pose.worlds(cb.bones, mirrored, joints), pose.worlds(cb.bones, own, joints)
        worst = max(worst, *(pose.angle_between(_turn(wm[j]), _turn(wo[j])) for j in joints))
    print(f"mirrored left hand poses against the game's right ones: {worst:.4f}° at most")
    assert worst < MIRROR_DEGREES
