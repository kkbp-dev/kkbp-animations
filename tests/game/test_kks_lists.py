"""KKS's Source Lists as games.md describes them, read from the developer's install."""

from collections import Counter

import pytest

from kkbp_animations.extractor.drafts import Skips
from kkbp_animations.extractor.hpositions import animation_info, positions
from kkbp_animations.extractor.maker import maker_poses
from kkbp_animations.extractor.story import story
from kkbp_animations.extractor.studio import StudioList


@pytest.fixture(scope="module")
def studio(kks_reader, kks):
    return StudioList(kks_reader, kks.game)


def test_studio_animations_and_hand_poses(studio):
    skips, layers = Skips(), set()
    drafts = studio.animations(skips, layers)
    assert len(drafts) == 897 and not skips.counts
    sexes = Counter(d.sex for d in drafts)
    assert sexes == {"female": 728, "male": 169}
    hands = studio.hand_poses(skips, layers)
    assert Counter(d.record["hand"] for d in hands) == {"left": 21, "right": 21}


def test_male_studio_categories_are_male(studio):
    drafts = studio.animations(Skips(), set())
    assert {d.sex for d in drafts if (d.record["group"], d.record["category"]) == (17, 14)} == {"male"}


def test_maker_poses_from_the_list_folder(kks_reader, kks):
    drafts = maker_poses(kks_reader, kks.game, Skips())
    assert drafts[0].record["state"] == "Stand_D_00" and len(drafts) == 71
    assert {d.record["state"] for d in drafts if d.record["nsfw"]} == kks.game.maker_nsfw_states


def test_story_nsfw_states_cover_the_two_height_blends(kks_reader, kks):
    s = story(kks_reader, kks.game, Skips(), set())
    states = {d.record["state"] for d in s.shared}
    assert kks.game.story_nsfw_states <= states
    assert s.nsfw_states and s.nsfw_states <= kks.game.story_nsfw_states


def test_h_positions(kks_reader, kks, studio):
    skips = Skips()
    lists = studio.h_lists(skips, set())
    ps = positions(lists, kks.game, animation_info(kks_reader, kks.game), skips)
    assert Counter(len(p.lists) for p in ps) == {2: 118, 1: 21, 3: 16}
    assert skips.counts["missing_clip"] == 2   # the pre-wait position's male row names a female base, as in KK
    assert sum(p.name is not None for p in ps) == 134


def test_h_ex_positions(kks_reader, kks, studio):
    ps = positions(studio.h_lists(Skips(), set()), kks.game, animation_info(kks_reader, kks.game), Skips())
    by_first = {p.lists[0].position: p for p in ps}
    assert [(h.position, h.sex) for h in by_first[287].lists] == [(287, "male"), (288, "female"), (289, "female")]
    assert by_first[287].group == "multiple_girls"
    assert (by_first[279].group, [h.sex for h in by_first[279].lists]) == ("service", ["female", "male"])
    for n in (285, 286):
        assert (by_first[n].group, len(by_first[n].lists)) == ("special", 1)
