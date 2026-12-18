"""builder.plan: which assets a library gets, and their names, catalogs, tags and Partners (D4 to D13).

The test bundle's seven-bone skeleton has no legs or fingers to measure, so the Posture and hands are
stubbed here; builder.postures, builder.hands and builder.motion have tests of their own below."""

import math

import pytest

from bundle.clipfile import Track
from bundle.reader import ClipBundle
from bundle_builder import ClipBundleBuilder
from kkbp_animations.builder import hands, motion, plan, postures, shapes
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


@pytest.fixture(autouse=True)
def no_hand_made(monkeypatch):
    """The tests below give the hand-made Hand Shapes they want (`hand_made=`); names/hand_made.json is
    checked on its own."""
    monkeypatch.setattr(plan.shapes, "load_hand_made", lambda: {})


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
    assert stand.catalog == "KK Poses/SFW/Standing" and stand.leaf == "SFW/Standing.blend"
    assert p.catalogs == sorted({x.catalog for x in p.assets})


def test_variants_are_assets_of_their_own(cb):
    a = names(plan.make(cb, NameTables(TABLES), "animation", nsfw=True))
    assert {"Locomotion - Walk", "Locomotion - Run"} <= set(a)
    assert a["Locomotion - Walk"].catalog == "KK Animations/SFW/Standing"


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
    assert female.catalog == "KK Poses/NSFW/Insertion/Missionary" and female.nsfw
    assert female.partners == ["Missionary - Idle (Male)"] and male.partners == ["Missionary - Idle (Female)"]
    assert "Missionary - Idle (Male)" in female.tags
    assert a["Caress - Idle"].partners == []
    assert {"Missionary - Slow loop (Female) - Pattern 1", "Missionary - Slow loop (Female) - Pattern 2"} <= set(a)


def test_nsfw_catalogs_split_by_h_position_and_leaves_stay_per_h_kind(cb, monkeypatch):
    monkeypatch.setattr(plan, "FILE_SIZE", 2)
    p = plan.make(cb, NameTables(TABLES), "pose", nsfw=True)
    a = names(p)
    assert a["Missionary - Idle (Male)"].catalog == "KK Poses/NSFW/Insertion/Missionary"
    assert a["Caress - Idle"].catalog == "KK Poses/NSFW/Caress/Caress"
    h = [x for x in p.assets if x.nsfw and x.catalog.count("/") == 3]
    assert h and all(x.leaf == "/".join(x.catalog.split("/")[1:3]) + ".blend" for x in h)
    assert {"KK Poses/NSFW", "KK Poses/NSFW/Insertion"}.isdisjoint(p.catalogs)   # parents come from catalogs.with_parents
    for leaf, members in p.leaves().items():   # within a leaf, each file holds the catalogs in order
        cats = [x.catalog for f in sorted({m.file for m in members}) for x in members if x.file == f]
        assert cats == sorted(cats), leaf


def test_story_nsfw_states_go_under_lesbian_and_name_the_personality(cb):
    a = names(plan.make(cb, NameTables(TABLES), "pose", nsfw=True))
    les = a["Lesbian loop (Airhead)"]
    assert les.catalog == "KK Poses/NSFW/Lesbian" and "Airhead" in les.tags


@pytest.mark.parametrize("story_nsfw", [False, True])
def test_a_story_state_sharing_an_h_clip_is_nsfw_only_when_the_game_lists_it(tmp_path, monkeypatch, story_nsfw):
    """An asset is NSFW only when every entry playing it is (D4), so a story state the Game's data
    doesn't list as NSFW keeps an H Position's Clip in SFW; listed, it goes under that position (D12)."""
    b = ClipBundleBuilder()
    b.entries.append({"source": "story", "personality": None, "actions": [], "nsfw": story_nsfw,
                      "controller": "base", "state": "Masturbation", "plays": [{"variant": None, "clip": "kha_f_00_Idle"}]})
    tables = {**TABLES, "story": {**TABLES["story"], "states": {**TABLES["story"]["states"], "base/Masturbation": "Masturbate"}}}
    monkeypatch.setattr(plan, "_analyse", lambda cb, sk, t, a, first: (
        setattr(a, "motion", "loop"), setattr(a, "hand_states", (("L", "open"), ("R", "open"))),
        setattr(a, "posture", "Standing")))
    cb = ClipBundle(b.build(tmp_path))
    a = {x.clip: x for x in plan.make(cb, NameTables(tables), "pose", nsfw=True).assets}
    idle = next(x for x in a.values() if cb.clips[x.clip]["name"] == "kha_f_00_Idle")
    assert idle.nsfw == story_nsfw
    assert idle.catalog == ("KK Poses/NSFW/Caress/Caress" if story_nsfw else "KK Poses/SFW/Standing")


@pytest.mark.parametrize("nsfw", [False, True])
def test_an_nsfw_maker_pose_goes_under_nsfw_maker_and_only_with_nsfw(tmp_path, monkeypatch, nsfw):
    """ADR 0024: a maker pose the Game lists as NSFW has no H Position, so it gets a catalog of its own."""
    b = ClipBundleBuilder()
    b.clip("Pose_H_00", "female", 0, b.sources[1], moves={("cf_j_hips", "rotation"): lambda f: (1.0, 0.0, 0.0, 0.0)})
    b.entries.append({"source": "maker", "no": 47, "name": "Ｈ１", "nsfw": True, "controller": "custom_pose",
                      "state": "Pose_H_00", "plays": [{"variant": None, "clip": "Pose_H_00"}]})
    tables = {**TABLES, "maker": {**TABLES["maker"], "47": "H Pose 1"}}
    monkeypatch.setattr(plan, "_analyse", lambda cb, sk, t, a, first: (
        setattr(a, "motion", "still"), setattr(a, "hand_states", (("L", "open"), ("R", "open"))),
        setattr(a, "posture", "Standing")))
    a = names(plan.make(ClipBundle(b.build(tmp_path)), NameTables(tables), "pose", nsfw=nsfw))
    if nsfw:
        assert a["H Pose 1"].nsfw and a["H Pose 1"].catalog == "KK Poses/NSFW/Maker"
        assert a["H Pose 1"].leaf == "NSFW/Maker.blend" and "NSFW" in a["H Pose 1"].tags
    else:
        assert "H Pose 1" not in a


def test_hand_poses_go_under_hands_with_the_hand_in_the_name(cb):
    a = names(plan.make(cb, NameTables(TABLES), "pose", nsfw=True))
    fist = a["Fist (Left)"]
    assert fist.catalog == "KK Poses/SFW/Hands" and fist.camera == "palm" and fist.posture is None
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
    assert names(plan.make(cb, tables, "pose", nsfw=True))["Eat"].catalog == "KK Poses/SFW/Sitting"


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
    assert len(choices) == 21 and len({c for c, _ in choices}) == 21
    assert [c for c, _ in choices][:7] == ["SFW/Standing.blend", *(f"SFW/Standing/{s}.blend" for s in (
        "Idle", "Talk", "Emotions", "Locomotion", "Actions", "Posing"))]
    assert choices[-1] == ("NSFW/Maker.blend", True)
    assert [c for c, _ in choices].index("SFW/Battle.blend") == [c for c, _ in choices].index("SFW/Hands.blend") + 1
    snapshot = json.loads((REPO / "tests" / "snapshots" / "library" / "KK.json").read_text(encoding="utf-8"))
    for kind in ("pose", "animation"):
        for file in snapshot[kind]["files"]:   # SFW/Standing/01.blend is a file of the leaf SFW/Standing.blend
            leaf = file.rsplit("/", 1)[0] + ".blend"
            assert (leaf, leaf.startswith("NSFW/")) in choices, file


def test_a_catalog_row_puts_an_sfw_asset_in_its_catalog_and_keeps_its_posture_as_a_tag(cb):
    tables = NameTables({**TABLES, "catalogs": {"studio/0/9": "Eating", "hand/0": "Not Hands"}})
    p = plan.make(cb, tables, "pose", nsfw=True)
    a = names(p)
    eat = a["Eat"]
    assert eat.catalog == "KK Poses/SFW/Eating" and eat.leaf == "SFW/Eating.blend"
    assert eat.posture == "Standing" and "Standing" in eat.tags
    assert a["Stand"].catalog == "KK Poses/SFW/Standing"
    assert a["Fist (Left)"].catalog == "KK Poses/SFW/Hands"   # a hand pose stays under Hands
    assert all(x.catalog.split("/")[1] == "NSFW" for x in p.assets if x.nsfw)
    assert "KK Poses/SFW/Eating" in p.catalogs


def test_a_subcatalog_row_splits_a_posture_into_leaves_of_their_own(cb):
    """ADR 0025: a Posture's sub-catalog is a catalog leaf, with its own files; a catalog row still wins."""
    tables = NameTables({**TABLES, "catalogs": {"studio/0/9": "Eating"},
                         "subcatalogs": {"Standing": {"studio/0/4": "Idle", "studio/0/9": "Never", "story": "Locomotion"}}})
    p = plan.make(cb, tables, "pose", nsfw=True)
    a = names(p)
    stand = a["Stand"]
    assert stand.catalog == "KK Poses/SFW/Standing/Idle" and stand.leaf == "SFW/Standing/Idle.blend"
    assert stand.file == "SFW/Standing/Idle/01.blend" and "Standing" in stand.tags
    assert a["Eat"].catalog == "KK Poses/SFW/Eating"
    walk = next(x for x in p.assets if x.catalog.endswith("/Locomotion"))
    assert walk.leaf == "SFW/Standing/Locomotion.blend"
    assert not any(x.leaf == "SFW/Standing.blend" for x in p.assets) and not p.unknown
    assert {"KK Poses/SFW/Standing/Idle", "KK Poses/SFW/Standing/Locomotion"} <= set(p.catalogs)


def test_each_leaf_is_split_into_files_of_at_most_file_size_assets(cb, monkeypatch):
    monkeypatch.setattr(plan, "FILE_SIZE", 2)
    p = plan.make(cb, NameTables(TABLES), "pose", nsfw=True)
    for leaf, members in p.leaves().items():
        stem = leaf.removesuffix(".blend")
        assert [a.file for a in members] == [f"{stem}/{k // 2 + 1:02d}.blend" for k in range(len(members))]
    assert all(len(v) <= 2 for v in p.files().values())
    assert sum(len(v) for v in p.files().values()) == len(p.assets)



def test_an_animation_file_holds_at_most_file_frames_counting_height_blend_members(cb, monkeypatch):
    p = plan.make(cb, NameTables(TABLES), "animation", nsfw=True)
    weight = {a.key: plan._frames(cb, a) for a in p.assets}
    eat = next(a for a in p.assets if a.blend)
    assert weight[eat.key] == sum(cb.clips[m["clip"]]["frames"] for m in eat.blend["members"]) > eat.frames
    cap = max(weight.values())   # the heaviest asset fills a file on its own
    monkeypatch.setattr(plan, "FILE_FRAMES", cap)
    p = plan.make(cb, NameTables(TABLES), "animation", nsfw=True)
    for file, members in p.files().items():
        assert len(members) == 1 or sum(weight[a.key] for a in members) <= cap, file
    assert len(p.files()) > len(p.leaves())   # the cap split some leaf
    for leaf, members in p.leaves().items():   # files numbered in order, each started only when the next asset won't fit
        members = sorted(members, key=lambda a: a.catalog)
        files = [a.file for a in members]
        assert files == sorted(files)
        for before, a in zip(members, members[1:]):
            if a.file != before.file:
                held = sum(weight[x.key] for x in members if x.file == before.file)
                assert held + weight[a.key] > cap or len([x for x in members if x.file == before.file]) == plan.FILE_SIZE


def test_pose_files_are_split_by_count_only(cb, monkeypatch):
    monkeypatch.setattr(plan, "FILE_FRAMES", 1)
    p = plan.make(cb, NameTables(TABLES), "pose", nsfw=True)
    assert all(len(v) == len(p.leaves()[v[0].leaf]) for v in p.files().values())

# --- Hand Shapes (ADR 0019) -------------------------------------------------------------------------

SHAPE_TABLES = {**TABLES, "hand_shapes": {"Grab 2": {"entry": "studio/0/4/0", "hand": "left"},
                                          "Les": {"entry": "story/c10/Les_WLoop", "hand": "right"},
                                          "Gone": {"entry": "studio/9/9/9", "hand": "left"}}}
MADE = {"Grab 10": {"state": "open", "L": {"IndexFinger1_L": [1.0, 0.0, 0.0, 0.0]},
                    "R": {"IndexFinger1_R": [0.9, 0.1, 0.0, 0.0]}},
        "Fist": {"state": "fist", "L": {"IndexFinger1_L": [0.5, 0.5, 0.5, 0.5]},
                 "R": {"IndexFinger1_R": [0.5, -0.5, 0.5, 0.5]}}}


@pytest.fixture
def shaped(cb, monkeypatch):
    monkeypatch.setattr(plan, "_shape_state", lambda cb, skeleton, clip, frame, side: "relaxed")
    tables = NameTables(SHAPE_TABLES)
    return plan.make(cb, tables, "pose", nsfw=True, hand_made=MADE), tables


def test_a_hand_shape_is_a_left_and_a_right_asset_of_the_pose_s_fingers_under_hands(cb, shaped):
    p, _ = shaped
    a = names(p)
    stand = a["Stand"]
    left, right = a["Grab 2 (Left)"], a["Grab 2 (Right)"]
    for x, hand in ((left, "left"), (right, "right")):
        assert x.hand == hand and x.catalog == "KK Poses/SFW/Hands" and x.leaf == "SFW/Hands.blend"
        assert x.clip == stand.clip and x.sex == stand.sex and x.camera == "palm" and x.posture is None
        assert x.frames == 1 and x.motion == "still" and not x.nsfw and not x.plays and x.blend is None
        assert x.shape == {"entry": "studio/0/4/0", "source": stand.key, "of": "Stand", "from": "left",
                           "frame": cb.clips[stand.clip]["frames"] // 2}
        assert {"hand pose", "SFW", "still", "Studio", "Stand"} <= set(x.tags)
    assert left.hand_states == (("L", "relaxed"),) and "left hand relaxed" in left.tags
    assert right.hand_states == (("R", "relaxed"),) and "right hand relaxed" in right.tags
    assert left.key != right.key != stand.key
    assert "mirrored from its left hand" in right.description and "mirrored" not in left.description


def test_hand_shapes_come_last_in_their_names_order_left_first(shaped):
    p, _ = shaped
    shaped_names = [a.name for a in p.assets if a.shape]
    assert [a.shape is not None for a in p.assets] == [False] * (len(p.assets) - 6) + [True] * 6
    assert shaped_names == ["Fist (Hand Shape, Left)", "Fist (Right)", "Grab 2 (Left)", "Grab 2 (Right)",
                            "Grab 10 (Left)", "Grab 10 (Right)"]


def test_a_hand_made_shape_has_no_clip_and_its_key_comes_from_its_values(shaped):
    p, _ = shaped
    a = names(p)
    left, right = a["Grab 10 (Left)"], a["Grab 10 (Right)"]
    assert left.shape == {"made": "Grab 10"} and left.clip == "" and left.sex == "female"
    assert left.key == shapes.made_key(MADE["Grab 10"]["L"]) and right.key == shapes.made_key(MADE["Grab 10"]["R"])
    assert left.hand_states == (("L", "open"),) and "Studio" not in left.tags
    assert left.catalog == "KK Poses/SFW/Hands" and "hand-made" in left.description


def test_a_name_another_asset_has_says_it_is_a_hand_shape(shaped):
    a = names(shaped[0])
    assert "Fist (Left)" in a and a["Fist (Left)"].shape is None   # Studio's hand pose keeps its name
    assert a["Fist (Hand Shape, Left)"].shape == {"made": "Fist"}
    assert a["Fist (Right)"].shape == {"made": "Fist"}               # the test bundle has no right-hand Fist


def test_a_row_whose_entry_plays_no_sfw_asset_is_reported_not_made(shaped):
    p, tables = shaped
    assert not [a for a in p.assets if a.shape and a.name.startswith(("Les", "Gone"))]
    assert {("Hand Shape entry", "Les: story/c10/Les_WLoop"), ("Hand Shape entry", "Gone: studio/9/9/9")} <= set(p.unknown)


def test_hand_shapes_are_in_both_kinds_of_library_and_survive_the_plan_file(cb, monkeypatch):
    monkeypatch.setattr(plan, "_shape_state", lambda *a: "fist")
    p = plan.make(cb, NameTables(SHAPE_TABLES), "animation", nsfw=False, hand_made=MADE)
    left = names(p)["Grab 2 (Left)"]
    assert left.catalog == "KK Animations/SFW/Hands" and left.frames == 1
    again = plan.Plan.from_json(p.to_json())
    assert names(again)["Grab 2 (Left)"] == left and names(again)["Stand"].shape is None


def test_the_shipped_hand_made_shapes_are_planned_by_default(cb, monkeypatch):
    monkeypatch.undo()   # the real names/hand_made.json
    monkeypatch.setattr(plan, "_analyse", lambda cb, skeleton, tables, a, first: setattr(a, "posture", "Standing"))
    p = plan.make(cb, NameTables(TABLES), "pose", nsfw=False)
    made = [a.name for a in p.assets if a.shape]
    assert made[:2] == ["Finger Pose 5 (Left)", "Finger Pose 5 (Right)"] and len(made) == 8


# --- Leaving out what another Game's library has (ADR 0027) ----------------------------------------

def test_an_asset_whose_clips_another_games_library_has_is_left_out_with_its_hand_shapes(cb, shaped, monkeypatch):
    from kkbp_animations.builder.overlap import LeaveOut
    before, _ = shaped
    stand = names(before)["Stand"]
    eat = names(before)["Eat"]
    members = [m["clip"] for m in eat.blend["members"]]
    left = LeaveOut(frozenset([stand.clip, *members[:-1]]), ("KK",))   # not every member of Eat's blend
    p = plan.make(cb, NameTables(SHAPE_TABLES), "pose", nsfw=True, hand_made=MADE, leave_out=left)
    a = names(p)
    assert "Stand" not in a and "Eat" in a
    assert not [x for x in p.assets if x.shape]                  # Grab 2's entry is Stand's; no hand-made ones
    assert ("Hand Shape entry", "Grab 2: studio/0/4/0") not in set(p.unknown)
    assert p.counts["left_out"] == {"assets": 1, "for": ["KK"]}
    assert plan.make(cb, NameTables(TABLES), "pose", nsfw=True).counts["left_out"] == {"assets": 0, "for": []}


def test_leave_out_reads_the_other_games_library_and_its_nsfw(tmp_path):
    import json

    from kkbp_animations.builder import catalogs, overlap
    o = overlap.Overlap("KKS", "KK", {"a": True, "b": False})
    assert not overlap.leave_out("KKS", "pose", tmp_path, [o])   # no KK library beside it
    (tmp_path / "KK Poses").mkdir()
    catalogs.write_list(tmp_path / "KK Poses", ["KK Poses/SFW/Standing"])
    assert overlap.leave_out("KKS", "pose", tmp_path, [o]) == overlap.LeaveOut(frozenset({"a"}), ("KK",))
    assert not overlap.leave_out("KKS", "animation", tmp_path, [o])
    catalogs.write_list(tmp_path / "KK Poses", ["KK Poses/NSFW/Service/X"])
    assert overlap.leave_out("KKS", "pose", tmp_path, [o]).clips == {"a", "b"}
    folder = tmp_path / "overlaps"
    folder.mkdir()
    from kkbp_animations.extractor.clips import DECODER
    from kkbp_animations.extractor.identity import IDENTITY
    (folder / "KKS-KK.json").write_text(json.dumps({"format": overlap.FORMAT, "game": "KKS", "other": "KK",
                                                    "decoder": DECODER, "identity": IDENTITY, "clips": {"a": True}}))
    (folder / "KKS-XX.json").write_text(json.dumps({"format": overlap.FORMAT, "game": "KKS", "other": "XX",
                                                    "decoder": DECODER, "identity": IDENTITY + 1, "clips": {}}))
    assert overlap.shipped("KKS", folder) == [overlap.Overlap("KKS", "KK", {"a": True})]
    assert overlap.other_games("KKS", folder) == ["KK", "XX"] and overlap.other_games("KK", folder) == []


def test_kks_name_tables_have_the_catalog_leaves_of_kk():
    """The N-panel's catalog checkboxes are one preference, made from KK's leaves (ui/props.py)."""
    from kkbp_animations.builder.plan import leaf_choices
    assert leaf_choices(NameTables.load("KKS")) == leaf_choices(NameTables.load("KK"))
