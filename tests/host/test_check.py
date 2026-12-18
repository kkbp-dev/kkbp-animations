"""The checker on synthetic Bundle Folders: the default one passes, and each rule catches its break."""

import json
import struct
import zlib
from collections import defaultdict

import pytest

from bundle import check, clipfile, hashing
from bundle.clipfile import Track
from bundle_builder import ClipBundleBuilder, edit_json, read_json, refresh_manifest, turn

# Entry indices of the default bundle (bundle_builder._default).
STAND, EAT, GOO, MAKER, WALK, LES, H_F_IDLE, H_F_WLOOP, H_M_IDLE, H_M_WLOOP, CARESS = range(11)


@pytest.fixture
def bundle(tmp_path):
    return ClipBundleBuilder().build(tmp_path)


def built(tmp_path, change, **kwargs):
    b = ClipBundleBuilder(**kwargs)
    change(b)
    return b.build(tmp_path)


def assert_problem(path, text, deep=False):
    found = check(path, deep=deep)
    assert any(text in p for p in found), f"expected a problem with {text!r}, got {found}"


def clip_id(path, name):
    return next(c["id"] for c in read_json(path, "clips")["clips"] if c["name"] == name)


def clip_record(path, name):
    return next(c for c in read_json(path, "clips")["clips"] if c["name"] == name)


def sfw_only(b: ClipBundleBuilder):
    """The default content without anything NSFW, and the option off."""
    b.nsfw = False
    b.entries = [e for e in b.entries if not e["nsfw"]]
    b.positions = []
    played = {p.get("clip") for e in b.entries for p in e["plays"]}
    blends = {p.get("height_blend") for e in b.entries for p in e["plays"]}
    b.blends = {k: v for k, v in b.blends.items() if k in blends}
    played |= {k for v in b.blends.values() for k, _ in v["members"]}
    b.clips = {k: v for k, v in b.clips.items() if k in played}


# --- the valid bundle ------------------------------------------------------------------------

def test_the_default_bundle_is_valid(bundle):
    assert check(bundle, deep=True) == []


def test_the_manifest_file_itself_can_be_given(bundle):
    assert check(bundle / "manifest.json") == []


def test_a_bundle_without_nsfw_content_is_valid(tmp_path):
    path = built(tmp_path, sfw_only)
    assert check(path, deep=True) == []
    assert read_json(path, "manifest")["options"] == {"nsfw": False}


def test_the_studio_and_maker_entries_share_one_clip(bundle):
    entries = read_json(bundle, "entries")["entries"]
    assert entries[STAND]["plays"] == entries[MAKER]["plays"]
    assert [o["name"] for o in clip_record(bundle, "f_stand_00")["origins"]] == ["f_stand_00", "Stand_D_00"]


def test_a_one_frame_clip_holds_only_constant_tracks(bundle):
    record = clip_record(bundle, "goo")
    tracks = clipfile.decode((bundle / "clips" / f"{record['id']}.bin").read_bytes(), record["frames"])
    assert record["frames"] == 0 and not any(t.animated for t in tracks)


# --- files and the Manifest -------------------------------------------------------------------

def test_a_missing_folder(tmp_path):
    assert check(tmp_path / "nothing") == [f"{tmp_path / 'nothing'} isn't a folder"]


def test_without_manifest_it_is_unfinished(bundle):
    (bundle / "manifest.json").unlink()
    assert_problem(bundle, "unfinished")


def test_another_schema_version_is_refused(bundle):
    edit_json(bundle, "manifest", lambda m: m.update(schema_version="0.1"))
    assert check(bundle) == ["manifest.json: the bundle is Schema Version 0.1; this checker reads only 0.3, "
                             "so extract the Game again"]


@pytest.mark.parametrize("stem", ["skeleton", "clips", "blends", "entries", "positions"])
def test_a_missing_data_file(bundle, stem):
    (bundle / f"{stem}.json").unlink()
    assert_problem(bundle, f"{stem}.json is missing")


def test_byte_order_mark(bundle):
    path = bundle / "entries.json"
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
    assert_problem(bundle, "entries.json starts with a byte order mark")


def test_not_utf8(bundle):
    (bundle / "entries.json").write_bytes(b'{"entries": ["\xff"]}')
    assert_problem(bundle, "entries.json isn't UTF-8")


def test_not_json(bundle):
    (bundle / "blends.json").write_text("{", encoding="utf-8")
    assert_problem(bundle, "blends.json isn't valid JSON")


def test_nan_isnt_a_number(bundle):
    text = (bundle / "skeleton.json").read_text(encoding="utf-8").replace("0.9", "NaN", 1)
    (bundle / "skeleton.json").write_text(text, encoding="utf-8")
    assert_problem(bundle, "skeleton.json isn't valid JSON")


def test_numbers_are_float32_written_shortest(bundle):
    text = (bundle / "skeleton.json").read_text(encoding="utf-8").replace("0.9", "0.9000000000000001", 1)
    (bundle / "skeleton.json").write_text(text, encoding="utf-8")
    assert_problem(bundle, "skeleton.json: 1 numbers aren't float32 values written shortest, such as 0.9000000000000001")


def test_schema_problems_name_their_file(bundle):
    edit_json(bundle, "clips", lambda d: d["clips"][0].update(extra=1))
    assert check(bundle) == ["clips.json: clips/0: 'extra' isn't allowed here"]


def test_characters_are_female_then_male(bundle):
    edit_json(bundle, "manifest", lambda m: m["characters"].reverse())
    assert_problem(bundle, "characters are ['male', 'female']; they should be ['female', 'male']")


def test_each_source_once(bundle):
    edit_json(bundle, "manifest", lambda m: m["sources"].append(dict(m["sources"][0])))
    assert_problem(bundle, "source abdata/studio/anime/00.unity3d appears 2 times")


def test_each_skip_reason_once(bundle):
    edit_json(bundle, "manifest", lambda m: m["skipped"].append({"reason": "layer", "count": 1}))
    assert_problem(bundle, "skip reason layer appears 2 times")


@pytest.mark.parametrize("key", ["bones", "clips", "height_blends", "entries", "positions", "bytes"])
def test_contents_count_what_the_bundle_holds(bundle, key):
    edit_json(bundle, "manifest", lambda m: m["contents"].update({key: m["contents"][key] + 1}))
    assert_problem(bundle, f"manifest.json: contents.{key} is")


def test_bytes_leave_out_the_characters_and_the_manifest(bundle):
    (bundle / "characters" / "female" / "extra.bin").write_bytes(b"x" * 100)
    assert check(bundle) == []


def test_a_stray_file(bundle):
    (bundle / "notes.txt").write_text("hi", encoding="utf-8")
    refresh_manifest(bundle)
    assert_problem(bundle, "notes.txt isn't part of a Bundle Folder")


def test_a_stray_clip_file(bundle):
    (bundle / "clips" / f"{'0' * 32}.bin").write_bytes(b"\0" * 4)
    refresh_manifest(bundle)
    assert_problem(bundle, f"clips/{'0' * 32}.bin isn't a listed Clip's file")


def test_a_stray_folder_in_clips(bundle):
    (bundle / "clips" / "old").mkdir()
    assert_problem(bundle, "clips/old isn't a listed Clip's file")


def test_a_stray_character_folder(bundle):
    (bundle / "characters" / "third").mkdir()
    assert_problem(bundle, "characters/third isn't a Reference Character's folder")


def test_no_nsfw_entries_with_the_option_off(tmp_path):
    def change(b):
        sfw_only(b)
        b.entries[0]["source"] = "story"
        b.entries[0] = {"source": "story", "personality": None, "actions": [], "nsfw": True,
                        "controller": "base", "state": "x", "plays": b.entries[0]["plays"]}
    assert_problem(built(tmp_path, change), "entry 0 (story x): is NSFW, and the Manifest's nsfw option is off")


def test_an_nsfw_maker_entry(tmp_path):
    """Contract 0.3: a maker entry may be NSFW (ADR 0024), and then only with the option on."""
    def nsfw_maker(b):
        next(e for e in b.entries if e["source"] == "maker")["nsfw"] = True
    assert check(built(tmp_path / "on", nsfw_maker)) == []

    def off(b):
        sfw_only(b)
        nsfw_maker(b)
    problems = check(built(tmp_path / "off", off))
    assert len(problems) == 1 and problems[0].endswith("is NSFW, and the Manifest's nsfw option is off"), problems


def test_no_h_positions_with_the_option_off(bundle):
    edit_json(bundle, "manifest", lambda m: m["options"].update(nsfw=False))
    assert_problem(bundle, "positions.json: holds H Positions, and the Manifest's nsfw option is off")


# --- Reference Characters ---------------------------------------------------------------------

def test_a_character_without_its_manifest(bundle):
    (bundle / "characters" / "male" / "manifest.json").unlink()
    assert_problem(bundle, "the male Reference Character: characters/male/manifest.json is missing")


def test_a_character_manifest_that_isnt_json(bundle):
    (bundle / "characters" / "female" / "manifest.json").write_text("{", encoding="utf-8")
    assert_problem(bundle, "characters/female/manifest.json isn't valid JSON")


def test_a_character_manifest_that_isnt_an_object(bundle):
    (bundle / "characters" / "female" / "manifest.json").write_text("[]", encoding="utf-8")
    assert_problem(bundle, "characters/female/manifest.json isn't an object")


def test_a_character_of_another_game(tmp_path):
    path = built(tmp_path, lambda b: b.characters["female"].update(game="KKS"))
    assert_problem(path, "the female Reference Character: its Export Bundle is for KKS, not KK")


def test_a_character_of_another_version_than_the_manifest_says(tmp_path):
    def change(b):
        b.characters["male"]["schema_version"] = "1.4"
    path = built(tmp_path, change)
    edit_json(path, "manifest", lambda m: m["characters"][1].update(schema_version="1.3"))
    assert_problem(path, "the male Reference Character: its Export Bundle is Schema Version 1.4; the Manifest says 1.3")


def test_a_character_of_another_kkbp_major(tmp_path):
    path = built(tmp_path, lambda b: b.characters["male"].update(schema_version="2.0"))
    assert_problem(path, "Export Bundle Schema Version 2.0 isn't 1.x")


# --- the skeleton -----------------------------------------------------------------------------

def test_parents_come_first(bundle):
    edit_json(bundle, "skeleton", lambda d: d["bones"][2].update(parent=3))
    assert_problem(bundle, "bone 2 (cf_j_hips): its parent 3 should come before it")


def test_a_path_follows_the_parents(bundle):
    edit_json(bundle, "skeleton", lambda d: d["bones"][3].update(path="cf_j_root/cf_j_spine01"))
    assert_problem(bundle, "bone 3 (cf_j_spine01): its path is cf_j_root/cf_j_spine01; its parents make it "
                           "cf_j_root/cf_n_height/cf_j_hips/cf_j_spine01")


def test_crc32_is_the_paths(bundle):
    edit_json(bundle, "skeleton", lambda d: d["bones"][1].update(crc32=d["bones"][1]["crc32"] ^ 1))
    assert_problem(bundle, "bone 1 (cf_n_height): crc32")


def test_bone_names_are_unique(tmp_path):
    path = built(tmp_path, lambda b: b.bone("cf_j_hips", "cf_j_root"))
    assert_problem(path, "bone name cf_j_hips appears 2 times")


# Two bone names whose paths below cf_j_root have the same CRC-32, found by search.
COLLIDING = ("b29685295", "b32060020")


def test_bone_hashes_are_unique(tmp_path):
    a, b_ = COLLIDING
    assert zlib.crc32(f"cf_j_root/{a}".encode()) == zlib.crc32(f"cf_j_root/{b_}".encode())

    def change(b):
        b.bone(a, "cf_j_root")
        b.bone(b_, "cf_j_root")
    path = built(tmp_path, change)
    assert_problem(path, "skeleton.json: crc32")
    assert all("isn't the CRC-32" not in p for p in check(path))


def test_rest_rotations_are_unit(bundle):
    edit_json(bundle, "skeleton", lambda d: d["bones"][0].update(rotation=[1.0, 1.0, 0.0, 0.0]))
    assert_problem(bundle, "bone 0 (cf_j_root): its rotation isn't a unit quaternion")


# --- Clips ------------------------------------------------------------------------------------

def test_clip_ids_are_unique(bundle):
    edit_json(bundle, "clips", lambda d: d["clips"].append({**d["clips"][0], "origins": [
        {"bundle": "abdata/studio/anime/00.unity3d", "path_id": "1", "name": d["clips"][0]["name"]}]}))
    assert_problem(bundle, f"clip {clip_id(bundle, 'f_stand_00')} appears 2 times")


def test_origins_are_unique(bundle):
    def change(d):
        d["clips"][1]["origins"].append(d["clips"][0]["origins"][0])
    edit_json(bundle, "clips", change)
    assert_problem(bundle, "origin abdata/studio/anime/00.unity3d#101 appears 2 times")


def test_a_clip_is_named_after_its_first_origin(bundle):
    edit_json(bundle, "clips", lambda d: d["clips"][0].update(name="Stand_D_00"))
    assert_problem(bundle, "its name Stand_D_00 should be its first origin's, f_stand_00")


def test_origins_are_sources(bundle):
    edit_json(bundle, "manifest", lambda m: m["sources"].pop(1))
    assert_problem(bundle, "origin abdata/custom/custompose.unity3d isn't one of the Manifest's sources")


def test_each_dropped_reason_once(bundle):
    edit_json(bundle, "clips", lambda d: d["clips"][0]["dropped"].append({"reason": "low_poly_binding", "count": 1}))
    assert_problem(bundle, "dropped reason low_poly_binding appears 2 times")


def test_a_missing_clip_file(bundle):
    cid = clip_id(bundle, "goo")
    (bundle / "clips" / f"{cid}.bin").unlink()
    refresh_manifest(bundle)
    assert_problem(bundle, f"clips/{cid}.bin is missing")


def test_a_clip_file_of_the_wrong_size(bundle):
    cid = clip_id(bundle, "goo")
    with open(bundle / "clips" / f"{cid}.bin", "ab") as f:
        f.write(b"\0\0\0\0")
    refresh_manifest(bundle)
    assert_problem(bundle, f"clips/{cid}.bin is")


# --- Clips, deep ------------------------------------------------------------------------------

def _with_tracks(tmp_path, given, frames=0, **record):
    def change(b):
        b.clips["goo"]["tracks"] = given
        b.clips["goo"]["frames"] = frames
        b.clips["goo"]["record"] = record
    return built(tmp_path, change)


HAND, INDEX = 4, 5


def test_deep_only_reads_clip_files(tmp_path):
    path = _with_tracks(tmp_path, [Track(INDEX, "rotation", False, ((1.0, 1.0, 0.0, 0.0),))])
    assert check(path) == []
    assert check(path, deep=True) != []


def test_a_clip_file_hashes_to_its_id(bundle):
    cid = clip_id(bundle, "goo")
    path = bundle / "clips" / f"{cid}.bin"
    data = bytearray(path.read_bytes())
    data[-1] ^= 1
    path.write_bytes(bytes(data))
    assert_problem(bundle, f"clips/{cid}.bin hashes to", deep=True)


def test_a_clip_file_that_breaks_the_layout(tmp_path):
    def change(b):
        b.clips["goo"]["raw"] = struct.pack("<IHBB", 1, HAND, 3, 0) + b"\0" * 12
        b.clips["goo"]["record"] = {"tracks": 1, "floats": 3}
    assert_problem(built(tmp_path, change), "track 0 has attribute 3", deep=True)


def test_the_record_counts_tracks_and_floats(tmp_path):
    tracks = [Track(HAND, "translation", False, ((0.0, 0.0, 0.0),)),
              Track(INDEX, "translation", False, ((0.0, 0.0, 0.0),))]
    # one more track and one fewer float: the same file size
    path = _with_tracks(tmp_path, tracks, tracks=3, floats=5)
    assert check(path) == []
    assert_problem(path, "holds 2 tracks and 6 floats; its record says 3 and 5", deep=True)


def test_tracks_are_in_order(tmp_path):
    tracks = [Track(INDEX, "translation", False, ((0.0, 0.0, 0.0),)),
              Track(HAND, "translation", False, ((0.0, 0.0, 0.0),))]
    assert_problem(_with_tracks(tmp_path, tracks), "its tracks should be in order of bone, then attribute, each once",
                   deep=True)


def test_each_track_once(tmp_path):
    tracks = [Track(HAND, "translation", False, ((0.0, 0.0, 0.0),))] * 2
    assert_problem(_with_tracks(tmp_path, tracks), "its tracks should be in order", deep=True)


def test_tracks_name_bones_of_the_skeleton(tmp_path):
    tracks = [Track(99, "scale", False, ((1.0, 1.0, 1.0),))]
    assert_problem(_with_tracks(tmp_path, tracks), "track scale of bone 99: the skeleton has no bone 99", deep=True)


def test_values_are_finite(tmp_path):
    tracks = [Track(HAND, "translation", False, ((float("inf"), 0.0, 0.0),))]
    assert_problem(_with_tracks(tmp_path, tracks), "track translation of bone 4: holds a value that isn't finite",
                   deep=True)


def test_clip_rotations_are_unit(tmp_path):
    tracks = [Track(HAND, "rotation", True, (turn(0.1), (1.0, 0.5, 0.0, 0.0)))]
    assert_problem(_with_tracks(tmp_path, tracks, frames=1),
                   "track rotation of bone 4: holds a rotation that isn't a unit quaternion", deep=True)


def test_a_track_the_same_on_every_frame_is_stored_once(tmp_path):
    tracks = [Track(HAND, "translation", True, ((0.0, 1.0, 0.0),) * 3)]
    assert_problem(_with_tracks(tmp_path, tracks, frames=2),
                   "track translation of bone 4: is the same on every frame, so it should be stored once", deep=True)


# --- Height Blends ----------------------------------------------------------------------------

def test_height_blend_ids_are_unique(bundle):
    edit_json(bundle, "blends", lambda d: d["height_blends"].append(d["height_blends"][0]))
    assert_problem(bundle, "appears 2 times")


def test_a_height_blend_id_is_its_content_hash(bundle):
    edit_json(bundle, "blends", lambda d: d["height_blends"][0]["members"][1].update(threshold=0.6))
    assert_problem(bundle, "its id should be its Content Hash")


def test_the_other_height_is_part_of_the_hash(bundle):
    def change(d):
        d["height_blends"][1]["other_height"] = 0.25
    edit_json(bundle, "blends", change)
    assert_problem(bundle, "its id should be its Content Hash")


def test_thresholds_rise(tmp_path):
    def change(b):
        b.blends["eat"]["members"] = [("f_eat_00_00_S", 0.0), ("f_eat_00_00_M", 1.0), ("f_eat_00_00_L", 1.0)]
    assert_problem(built(tmp_path, change), "its thresholds should rise from member to member")


def test_members_exist(bundle):
    def change(d):
        d["height_blends"][0]["members"][0]["clip"] = "0" * 32
    edit_json(bundle, "blends", change)
    assert_problem(bundle, f"names clip {'0' * 32}, which doesn't exist")


def test_members_share_a_sex(bundle):
    edit_json(bundle, "clips", lambda d: next(c for c in d["clips"] if c["name"] == "f_eat_00_00_L").update(sex="male"))
    assert_problem(bundle, "its members are of both sexes")


# --- entries ----------------------------------------------------------------------------------

def test_an_entry_plays_clips_that_exist(bundle):
    edit_json(bundle, "entries", lambda d: d["entries"][GOO]["plays"][0].update(clip="0" * 32))
    assert_problem(bundle, f"entry 2 (studio_hand goo): plays clip {'0' * 32}, which doesn't exist")


def test_an_entry_plays_height_blends_that_exist(bundle):
    edit_json(bundle, "entries", lambda d: d["entries"][EAT]["plays"][0].update(height_blend="0" * 32))
    assert_problem(bundle, f"entry 1 (studio f_eat_00_00): plays Height Blend {'0' * 32}, which doesn't exist")


def test_a_single_item_has_no_variant(bundle):
    edit_json(bundle, "entries", lambda d: d["entries"][GOO]["plays"][0].update(
        variant={"parameter": "motion", "value": 0.0}))
    assert_problem(bundle, "plays one item, so it has no variant")


def test_several_items_each_have_a_variant(bundle):
    edit_json(bundle, "entries", lambda d: d["entries"][WALK]["plays"][0].update(variant=None))
    assert_problem(bundle, "plays several items, so each needs a variant")


def test_variants_are_of_one_parameter(bundle):
    edit_json(bundle, "entries", lambda d: d["entries"][WALK]["plays"][1]["variant"].update(parameter="motion"))
    assert_problem(bundle, "its variants should all be of one parameter")


def test_variant_values_rise(bundle):
    edit_json(bundle, "entries", lambda d: d["entries"][WALK]["plays"][1]["variant"].update(value=0.0))
    assert_problem(bundle, "its variants' values should rise from item to item")


def test_an_entry_plays_one_sex(bundle):
    edit_json(bundle, "clips", lambda d: next(c for c in d["clips"] if c["name"] == "f_run").update(sex="male"))
    assert_problem(bundle, "entry 4 (story Locomotion): plays Clips of both sexes")


def test_an_entry_through_a_height_blend_plays_one_sex(bundle):
    def change(d):
        d["entries"][EAT]["plays"] = [
            {"variant": {"parameter": "motion", "value": 0.0}, "height_blend": d["entries"][EAT]["plays"][0]["height_blend"]},
            {"variant": {"parameter": "motion", "value": 1.0}, "clip": d["entries"][H_M_IDLE]["plays"][0]["clip"]}]
    edit_json(bundle, "entries", change)
    assert_problem(bundle, "entry 1 (studio f_eat_00_00): plays Clips of both sexes")


def test_story_actions_are_in_order(bundle):
    edit_json(bundle, "entries", lambda d: d["entries"][WALK]["actions"].reverse())
    assert_problem(bundle, "its actions should be in order of id, each once")


@pytest.mark.parametrize("index,source", [(STAND, "studio"), (H_F_IDLE, "studio_h"), (GOO, "studio_hand"),
                                          (MAKER, "maker"), (WALK, "story")])
def test_entries_are_unique_in_their_source_list(bundle, index, source):
    edit_json(bundle, "entries", lambda d: d["entries"].append(d["entries"][index]))
    assert_problem(bundle, f"entries.json: {source} entry")


# --- H Positions ------------------------------------------------------------------------------

def test_a_state_lists_one_entry_per_character(bundle):
    edit_json(bundle, "positions", lambda d: d["positions"][0]["states"][0]["entries"].pop())
    assert_problem(bundle, "position 0, state Idle: lists 1 entries for 2 characters")


def test_states_may_share_a_name(bundle):
    """Contract 0.2: KK's pre-wait position lists an Idle state per sub-position."""
    def edit(d):
        d["entries"][7]["state"] = d["entries"][9]["state"] = "Idle"
    edit_json(bundle, "entries", edit)
    edit_json(bundle, "positions", lambda d: d["positions"][0]["states"][1].update(state="Idle"))
    assert check(bundle, deep=True) == []


def test_a_list_belongs_to_one_position(bundle):
    edit_json(bundle, "positions", lambda d: d["positions"][1]["characters"][0].update(list="HAnime_00_04_00"))
    assert_problem(bundle, "HAnime list HAnime_00_04_00 appears 2 times")


def test_a_state_names_entries_that_exist(bundle):
    edit_json(bundle, "positions", lambda d: d["positions"][1]["states"][0].update(entries=[99]))
    assert_problem(bundle, "position 1, state Idle: names entry 99, which doesn't exist")


def test_a_state_names_studio_h_entries(bundle):
    edit_json(bundle, "positions", lambda d: d["positions"][1]["states"][0].update(entries=[STAND]))
    assert_problem(bundle, "names entry 0, a studio entry; it should be studio_h")


def test_a_state_names_its_characters_rows(bundle):
    edit_json(bundle, "positions", lambda d: d["positions"][0]["states"][0].update(entries=[H_F_WLOOP, H_M_IDLE]))
    assert_problem(bundle, "position 0, state Idle: names entry 7, which is HAnime_00_04_00's WLoop; "
                           "it should be HAnime_00_04_00's Idle")


def test_a_character_plays_clips_of_its_sex(bundle):
    edit_json(bundle, "clips", lambda d: next(c for c in d["clips"] if c["name"] == "khh_m_00_Idle").update(sex="female"))
    assert_problem(bundle, "position 0, state Idle: names entry 8, whose Clips aren't male")


def test_every_h_entry_is_in_a_position(bundle):
    edit_json(bundle, "positions", lambda d: d["positions"].pop())
    assert_problem(bundle, "entry 10 (HAnime_00_01_00 Idle) is in 0 H Position states; it should be in one")


def test_an_h_entry_is_in_one_position(bundle):
    edit_json(bundle, "positions", lambda d: d["positions"][1]["states"].append({"state": "Idle2", "entries": [CARESS]}))
    assert_problem(bundle, "entry 10 (HAnime_00_01_00 Idle) is in 2 H Position states")


# --- use --------------------------------------------------------------------------------------

def test_every_clip_is_played(bundle):
    edit_json(bundle, "entries", lambda d: d["entries"][GOO]["plays"][0].update(clip=clip_id(bundle, "f_stand_00")))
    assert_problem(bundle, f"clips.json: clip {clip_id(bundle, 'goo')} is played by no entry or Height Blend")


def test_every_height_blend_is_played(bundle):
    edit_json(bundle, "entries", lambda d: d["entries"][EAT]["plays"][0].pop("height_blend") and
              d["entries"][EAT]["plays"][0].update(clip=clip_id(bundle, "f_stand_00")))
    blend = read_json(bundle, "blends")["height_blends"][0]["id"]
    assert_problem(bundle, f"blends.json: Height Blend {blend} is played by no entry")


# --- the hashes -------------------------------------------------------------------------------

def test_a_height_blend_hash_doesnt_depend_on_how_numbers_are_written():
    members = [{"clip": "a" * 32, "threshold": 0}, {"clip": "b" * 32, "threshold": 1}]
    assert hashing.height_blend_hash({"members": members}) == hashing.height_blend_hash(
        {"members": [{"clip": "a" * 32, "threshold": 0.0}, {"clip": "b" * 32, "threshold": 1.0}]})
    assert hashing.height_blend_hash({"members": members}) != hashing.height_blend_hash(
        {"members": members, "other_height": 0.5})


def test_the_path_hash_is_crc32():
    assert hashing.path_hash("cf_j_root") == zlib.crc32(b"cf_j_root")
    assert hashing.path_hash("") == 0


def test_every_problem_names_its_file(bundle):
    edit_json(bundle, "positions", lambda d: d["positions"].clear())
    edit_json(bundle, "clips", lambda d: d["clips"][0].update(name="x"))
    found = check(bundle)
    assert found and all(p.split(":")[0].endswith(".json") for p in found), found


def test_messages_group_by_file(bundle):
    by_file = defaultdict(list)
    edit_json(bundle, "skeleton", lambda d: d["bones"][1].update(crc32=0))
    for p in check(bundle):
        by_file[p.split(":")[0]].append(p)
    assert list(by_file) == ["skeleton.json"]


def test_written_json_is_what_the_checker_reads(bundle):
    assert json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))["contents"]["clips"] == 19
