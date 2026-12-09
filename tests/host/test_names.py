"""The Name Tables (D13, D14): KK's tables read, and every language names every fixed tag word."""

import tomllib

import pytest

from kkbp_animations.builder import names
from kkbp_animations.builder.postures import POSTURES

TABLES = names.TABLES


def test_the_kk_tables_read_and_name_what_the_plan_asks_for():
    t = names.NameTables.load("KK")
    assert t.groups and t.categories and t.studio and t.hands and t.maker
    assert t.story_states and t.personalities and t.actions and t.positions and t.h_states
    assert set(t.kinds) == {"caress", "service", "insertion", "special", "lesbian", "multiple_girls", "darkness"}
    assert set(t.sources) == {"studio", "studio_h", "studio_hand", "maker", "story"}
    assert set(t.postures.values()) <= set(POSTURES)
    assert len(set(t.positions.values())) == len(t.positions), "two H Positions share an English name"


def test_every_language_translates_every_fixed_tag_word():
    t = names.NameTables.load("KK")
    wanted = set(names.WORDS) | set(POSTURES) | set(t.kinds.values()) | set(t.sources.values()) \
        | set(t.groups.values()) | set(t.categories.values())
    for locale in sorted(set(names.LANGUAGES.values())):
        words = tomllib.loads((TABLES / "languages" / f"{locale}.toml").read_text(encoding="utf-8"))["words"]
        assert not wanted - set(words), (locale, sorted(wanted - set(words)))
        assert all(isinstance(v, str) and v for v in words.values()), locale


def test_a_personalitys_own_story_state_takes_the_shared_states_corrections():
    t = names.NameTables({"postures": {"story/base/ChangeMind9": "Sitting"}, "cameras": {"story/base/Idle": "front"}})
    mine = {"source": "story", "personality": 30, "controller": "c30", "state": "ChangeMind9", "actions": []}
    assert t.posture_for(mine) == "Sitting"
    assert t.camera_for({**mine, "state": "Idle"}) == "front"


@pytest.mark.parametrize("row", [{"entry": "studio/0/4/0", "hand": "middle"}, {"hand": "left"},
                                 {"entry": 3, "hand": "left"}])
def test_a_hand_shape_row_needs_an_entry_key_and_a_hand(row):
    with pytest.raises(ValueError, match="Hand Shapes"):
        names.NameTables({"hand_shapes": {"Bad": row}})


def test_a_catalog_row_gives_an_entry_its_group_category_or_own_catalog():
    t = names.NameTables({"catalogs": {"studio/8": "Battle", "studio/0/10": "Action", "studio/0/4/2": "Odd",
                                       "story/base/Idle": "Idle"}})
    studio = {"source": "studio", "group": 8, "category": 25, "no": 0}
    assert t.catalog_for(studio) == "Battle"
    assert t.catalog_for({**studio, "group": 0, "category": 10}) == "Action"
    assert t.catalog_for({**studio, "group": 0, "category": 4, "no": 2}) == "Odd"
    assert t.catalog_for({**studio, "group": 0, "category": 4, "no": 3}) is None
    story = {"source": "story", "personality": 30, "controller": "c30", "state": "Idle", "actions": []}
    assert t.catalog_for(story) == "Idle"
    assert t.sfw_catalogs() == ["Battle", "Action", "Odd", "Idle"]


def test_the_most_specific_catalog_row_wins():
    t = names.NameTables({"catalogs": {"studio/8": "Battle", "studio/8/25": "Martial Arts", "studio/8/25/0": "One"}})
    e = {"source": "studio", "group": 8, "category": 25, "no": 0}
    assert t.catalog_for(e) == "One"
    assert t.catalog_for({**e, "no": 1}) == "Martial Arts"
    assert t.catalog_for({**e, "category": 26}) == "Battle"


@pytest.mark.parametrize("value", ["Standing", "Hands", "SFW/Battle", "Battle: 1", "", 3])
def test_a_catalog_row_needs_a_catalog_of_its_own(value):
    with pytest.raises(ValueError, match="catalogs"):
        names.NameTables({"catalogs": {"studio/8": value}})


def test_the_kk_tables_put_studios_battle_group_in_its_own_catalog():
    t = names.NameTables.load("KK")
    assert t.catalog_for({"source": "studio", "group": 8, "category": 40, "no": 1}) == "Battle"
    assert t.sfw_catalogs() == ["Battle"]


@pytest.mark.parametrize("name", ["Missionary/Anal", "Missionary: Anal"])
def test_an_h_position_name_can_be_a_catalog_level(name):
    with pytest.raises(ValueError, match="H Positions"):
        names.NameTables({"h": {"positions": {"HAnime_00_04_00": name}}})
