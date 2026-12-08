"""builder.plan: which assets a library gets, and their names, catalogs, tags and Partners (D4 to D13).

The test bundle's seven-bone skeleton has no legs or fingers to measure, so the Posture and hands are
stubbed here; builder.postures, builder.hands and builder.motion have tests of their own below."""

import math

import pytest

from bundle.clipfile import Track
from bundle.reader import ClipBundle
from bundle_builder import ClipBundleBuilder
from kkbp_animations.builder import hands, motion, plan, postures
from kkbp_animations.builder.names import NameTables

TABLES = {
    "studio": {"groups": {"0": "Character"}, "categories": {"0/4": "Standing", "0/9": "Eating"},
               "entries": {"0/4/0": "Stand", "0/9/0": "Eat"}},
    "hands": {"0": "Fist"}, "maker": {"0": "Basic"},
    "story": {"states": {"base/Locomotion": "Locomotion", "base/Les_WLoop": "Lesbian loop"},
              "personalities": {"10": "Airhead"}, "actions": {"3": "Walk", "7": "Run"}},
    "h": {"positions": {"HAnime_00_04_00": "Missionary", "HAnime_00_01_00": "Caress"},
          "states": {"Idle": "Idle", "WLoop": "Slow loop"},
          "kinds": {"insertion": "Insertion", "caress": "Caress", "lesbian": "Lesbian"}},
    "variants": {"speed": {"0": "Walk", "1": "Run"}, "motion": {"0": "Pattern 1", "1": "Pattern 2"}},
    "sources": {"studio": "Studio", "studio_hand": "Studio hand poses", "studio_h": "Studio H", "maker": "Maker",
                "story": "Story mode"},
}


@pytest.fixture
def cb(tmp_path, monkeypatch):
    def analyse(cb, skeleton, tables, a, first):
        a.motion = "loop"
        a.hand_states = (("L", "fist"),) if a.hand else (("L", "open"), ("R", "open"))
        a.posture = None if a.hand else tables.posture_for(first) or "Standing"
    monkeypatch.setattr(plan, "_analyse", analyse)
    return ClipBundle(ClipBundleBuilder().build(tmp_path))


def names(p):
    return {a.name: a for a in p.assets}


def test_one_asset_per_clip_or_height_blend_and_the_studio_entry_names_it(cb):
    p = plan.make(cb, NameTables(TABLES), "pose", nsfw=True)
    a = names(p)
    stand = a["Stand"]
    assert [cb.entries[i]["source"] for i, _ in stand.plays] == ["studio", "maker"]   # one Clip, two entries
    assert a["Eat"].blend is not None and cb.clips[a["Eat"].clip]["name"] == "f_eat_00_00_M"
    assert stand.catalog == "KKBP Poses/SFW/Standing" and stand.leaf == "SFW/Standing.blend"
    assert p.catalogs == sorted({x.catalog for x in p.assets})


def test_variants_are_assets_of_their_own(cb):
    a = names(plan.make(cb, NameTables(TABLES), "animation", nsfw=True))
    assert {"Locomotion - Walk", "Locomotion - Run"} <= set(a)
    assert a["Locomotion - Walk"].catalog == "KKBP Animations/SFW/Standing"


def test_a_clip_played_alone_that_is_a_height_blends_middle_member_is_that_blends_asset(tmp_path, monkeypatch):
    b = ClipBundleBuilder()
    b.entries.append({"source": "studio", "group": 0, "group_name": "キャラ", "category": 9, "category_name": "食事",
                      "no": 1, "name": "食べるM", "nsfw": False, "controller": "eat", "state": "f_eat_00_00_M",
                      "plays": [{"variant": None, "clip": "f_eat_00_00_M"}]})
    monkeypatch.setattr(plan, "_analyse", lambda *a: None)
    cb = ClipBundle(b.build(tmp_path))
    p = plan.make(cb, NameTables(TABLES), "pose", nsfw=True)
    eat = [a for a in p.assets if a.blend is not None and cb.clips[a.clip]["name"] == "f_eat_00_00_M"]
    assert len(eat) == 1 and len(eat[0].plays) == 2
    assert not [a for a in p.assets if a.blend is None and cb.clips[a.clip]["name"] == "f_eat_00_00_M"]


def test_nsfw_off_leaves_every_nsfw_entry_out(cb):
    p = plan.make(cb, NameTables(TABLES), "pose", nsfw=False)
    assert not [a for a in p.assets if a.nsfw]
    assert all(not cb.entries[i]["nsfw"] for a in p.assets for i, _ in a.plays)


def test_h_assets_are_named_by_position_state_and_sex_and_tagged_with_their_partners(cb):
    a = names(plan.make(cb, NameTables(TABLES), "pose", nsfw=True))
    female, male = a["Missionary - Idle (Female)"], a["Missionary - Idle (Male)"]
    assert female.catalog == "KKBP Poses/NSFW/Insertion" and female.nsfw
    assert female.partners == ["Missionary - Idle (Male)"] and male.partners == ["Missionary - Idle (Female)"]
    assert "Missionary - Idle (Male)" in female.tags
    assert a["Caress - Idle"].partners == []
    assert {"Missionary - Slow loop (Female) - Pattern 1", "Missionary - Slow loop (Female) - Pattern 2"} <= set(a)


def test_story_nsfw_states_go_under_lesbian_and_name_the_personality(cb):
    a = names(plan.make(cb, NameTables(TABLES), "pose", nsfw=True))
    les = a["Lesbian loop (Airhead)"]
    assert les.catalog == "KKBP Poses/NSFW/Lesbian" and "Airhead" in les.tags


def test_hand_poses_go_under_hands_with_the_hand_in_the_name(cb):
    a = names(plan.make(cb, NameTables(TABLES), "pose", nsfw=True))
    fist = a["Fist (Left)"]
    assert fist.catalog == "KKBP Poses/SFW/Hands" and fist.camera == "palm" and fist.posture is None
    assert "hand pose" in fist.tags and "left fist" in fist.tags


def test_tags_hold_the_games_names_and_the_translated_words(cb):
    tables = NameTables(TABLES, {"ja_JP": {"Standing": "立ち", "SFW": "全年齢", "female": "女性"}})
    stand = names(plan.make(cb, tables, "pose", nsfw=True))["Stand"]
    for tag in ("Standing", "立ち", "SFW", "全年齢", "female", "女性", "KK", "Studio", "Maker", "Character", "立ち1",
                "基本", "f_stand_00", "Stand_D_00", "hands open"):
        assert tag in stand.tags, tag
    assert "Studio › Character › Standing › 立ち1" in stand.description and "Maker › Poses › 基本" in stand.description


def test_unknown_names_get_fallback_names_and_are_reported(cb):
    p = plan.make(cb, NameTables({}), "pose", nsfw=True)
    assert ("Studio entry", "studio/0/4/0") in p.unknown
    assert len({a.name for a in p.assets}) == len(p.assets)   # still unique


def test_name_tables_correct_the_posture(cb):
    tables = NameTables({**TABLES, "postures": {"studio/0/9": "Sitting"}})
    assert names(plan.make(cb, tables, "pose", nsfw=True))["Eat"].catalog == "KKBP Poses/SFW/Sitting"


# --- Postures, hands and motion on hand-made poses -------------------------------------------------

def test_postures_follow_the_rules_in_order():
    m = postures.Measure
    assert postures.posture(m(height=0.4, tilt=85, thigh=80, bend=30, knee=0.2)) == "Lying"
    assert postures.posture(m(height=0.98, tilt=5, thigh=5, bend=10, knee=0.45)) == "Standing"
    assert postures.posture(m(height=0.7, tilt=70, thigh=20, bend=10, knee=0.4)) == "Standing"   # bending over
    assert postures.posture(m(height=0.5, tilt=5, thigh=10, bend=90, knee=0.02)) == "Kneeling"
    assert postures.posture(m(height=0.35, tilt=30, thigh=95, bend=150, knee=0.3)) == "Crouching"
    assert postures.posture(m(height=0.6, tilt=5, thigh=85, bend=90, knee=0.45)) == "Sitting"
    # a fighting stance: thighs out, the hips well above the knees; a kick: one thigh hanging down
    assert postures.posture(m(height=0.75, tilt=20, thigh=52, bend=60, knee=0.35, thighs=(51, 53), drop=0.38)) == "Standing"
    assert postures.posture(m(height=1.0, tilt=16, thigh=72, bend=75, knee=0.45, thighs=(4, 140), drop=-0.24)) == "Standing"
    assert postures.posture(m(height=0.61, tilt=3, thigh=86, bend=100, knee=0.44, thighs=(86, 86), drop=0.17)) == "Sitting"
    # lying curled beside someone, hips on the floor; bowing while kneeling on folded legs isn't lying
    assert postures.posture(m(height=0.09, tilt=59.9, thigh=85, bend=6, knee=0.02)) == "Lying"
    assert postures.posture(m(height=0.34, tilt=61, thigh=62, bend=151, knee=0.02)) == "Kneeling"


def test_hand_states_from_the_bend():
    assert [hands.state(d) for d in (10, 100, 250)] == ["open", "relaxed", "fist"]


def test_a_clip_that_barely_moves_is_still():
    q = lambda deg: (math.cos(math.radians(deg) / 2), math.sin(math.radians(deg) / 2), 0.0, 0.0)  # noqa: E731
    still = [Track(0, "rotation", True, (q(0), q(0.5), q(0.9)))]
    moving = [Track(0, "rotation", True, (q(0), q(5)))]
    assert motion.kind({"loop": True}, still) == "still"
    assert motion.kind({"loop": True}, moving) == "loop" and motion.kind({"loop": False}, moving) == "once"
    assert motion.kind({"loop": False}, [Track(0, "translation", True, ((0, 0, 0), (0, 0.02, 0)))]) == "once"


def test_a_plan_reads_back_from_its_json(cb):
    p = plan.make(cb, NameTables(TABLES), "pose", nsfw=True)
    back = plan.Plan.from_json(p.to_json())
    assert back == p and set(back.leaves()) == {a.leaf for a in p.assets}


def test_rows_of_a_position_whose_states_share_a_name_take_their_own_labels(tmp_path, monkeypatch):
    """KK's service standby lists four sub-positions, every one in a state named Idle."""
    b = ClipBundleBuilder()
    from bundle_builder import _h, turn
    b.clip("khh_f_16_Idle", "female", 60, "abdata/h/anim/female/00.unity3d", loop=True,
           moves={("cf_j_spine01", "rotation"): lambda f: turn(0.007 * f)})
    b.clip("khh_m_16_Idle", "male", 60, "abdata/h/anim/male/00.unity3d", loop=True,
           moves={("cf_j_spine01", "rotation"): lambda f: turn(0.008 * f)})
    b.entries += [_h("HAnime_00_04_00", 4, 2, "椅子", "khh_f_16", "Idle", [{"variant": None, "clip": "khh_f_16_Idle"}]),
                  _h("HAnime_00_05_00", 5, 2, "椅子", "khh_m_16", "Idle", [{"variant": None, "clip": "khh_m_16_Idle"}])]
    b.positions[0]["states"].append({"state": "Idle", "entries": [len(b.entries) - 2, len(b.entries) - 1]})
    monkeypatch.setattr(plan, "_analyse", lambda *a: None)
    cb = ClipBundle(b.build(tmp_path))
    tables = NameTables({**TABLES, "h": {**TABLES["h"], "rows": {"HAnime_00_04_00/0": "Floor", "HAnime_00_04_00/2": "Chair",
                                                                     "HAnime_00_05_00/0": "Floor", "HAnime_00_05_00/2": "Chair"}}})
    a = names(plan.make(cb, tables, "pose", nsfw=True))
    assert {"Missionary - Floor (Female)", "Missionary - Chair (Female)", "Missionary - Chair (Male)"} <= set(a)
    assert "Missionary - Slow loop (Female) - Pattern 1" in a   # a state named once keeps the state's name


def test_every_leaf_the_golden_libraries_have_is_a_leaf_choice():
    import json

    from conftest import REPO
    from kkbp_animations.builder.names import NameTables
    from kkbp_animations.builder.plan import leaf_choices

    choices = leaf_choices(NameTables.load("KK"))
    assert len(choices) == 13 and len({c for c, _ in choices}) == 13
    snapshot = json.loads((REPO / "tests" / "snapshots" / "library" / "KK.json").read_text(encoding="utf-8"))
    for kind in ("pose", "animation"):
        for file in snapshot[kind]["files"]:   # SFW/Standing/01.blend is a file of the leaf SFW/Standing.blend
            leaf = file.rsplit("/", 1)[0] + ".blend"
            assert (leaf, leaf.startswith("NSFW/")) in choices, file


def test_each_leaf_is_split_into_files_of_at_most_file_size_assets(cb, monkeypatch):
    monkeypatch.setattr(plan, "FILE_SIZE", 2)
    p = plan.make(cb, NameTables(TABLES), "pose", nsfw=True)
    for leaf, members in p.leaves().items():
        stem = leaf.removesuffix(".blend")
        assert [a.file for a in members] == [f"{stem}/{k // 2 + 1:02d}.blend" for k in range(len(members))]
    assert all(len(v) <= 2 for v in p.files().values())
    assert sum(len(v) for v in p.files().values()) == len(p.assets)
