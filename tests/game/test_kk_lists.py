"""KK's Source Lists as games.md and kk-spike.md describe them, read from the developer's install."""

from collections import Counter

import pytest

from kkbp_animations.extractor.drafts import Skips
from kkbp_animations.extractor.hpositions import animation_info, positions
from kkbp_animations.extractor.maker import maker_poses
from kkbp_animations.extractor.story import story
from kkbp_animations.extractor.studio import StudioList


@pytest.fixture(scope="module")
def studio(reader, kk):
    return StudioList(reader, kk.game)


def test_studio_animations_and_hand_poses(studio):
    skips, layers = Skips(), set()
    drafts = studio.animations(skips, layers)
    assert len(drafts) == 716 and not skips.counts
    sexes = Counter(d.sex for d in drafts)
    assert sexes["male"] > 0 and sexes["female"] > sexes["male"]
    hands = studio.hand_poses(skips, layers)
    assert Counter(d.record["hand"] for d in hands) == {"left": 21, "right": 21}


def test_maker_poses(reader, kk):
    drafts = maker_poses(reader, kk.game, Skips())
    assert drafts[0].record["state"] == "Stand_D_00" and len(drafts) == 61
    nsfw = {d.record["state"] for d in drafts if d.record["nsfw"]}
    assert nsfw == kk.game.maker_nsfw_states and {d.record["name"] for d in drafts if d.record["nsfw"]} == {
        "Ｈ１", "Ｈ２", "Ｈ３", "Ｈ４", "Ｈ５"}


def test_story_nsfw_states_cover_the_two_height_blends(reader, kk):
    s = story(reader, kk.game, Skips(), set())
    states = {d.record["state"] for d in s.shared}
    assert kk.game.story_nsfw_states <= states
    assert s.nsfw_states and s.nsfw_states <= kk.game.story_nsfw_states


def test_h_positions(reader, kk, studio):
    skips = Skips()
    lists = studio.h_lists(skips, set())
    ps = positions(lists, kk.game, animation_info(reader, kk.game), skips)
    assert len(lists) == 192
    assert Counter(len(p.lists) for p in ps) == {2: 74, 1: 17, 3: 9}
    assert skips.counts["missing_clip"] == 2   # the pre-wait position's male row names a female base
