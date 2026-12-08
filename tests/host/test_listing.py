"""listing.py: the Clip Listing a Game ships (ADR 0018)."""

import json

import numpy as np

from kkbp_animations.extractor import clips as clipdec
from kkbp_animations.extractor import listing
from kkbp_animations.extractor.identity import IDENTITY, Rest

REST = Rest.of(np.zeros((3, 3)), np.tile([1.0, 0, 0, 0], (3, 1)), np.ones((3, 3)), [None, 0, 1])


def turn(deg):
    return np.array([np.cos(np.radians(deg) / 2), 0, 0, np.sin(np.radians(deg) / 2)])


def clip(deg):
    return {(1, "rotation"): np.array([turn(0), turn(deg)])}


RECORD = {"name": "a", "id": "aa", "frames": 1, "loop": False, "tracks": 1, "floats": 4, "dropped": {}}
BUNDLES = {"abdata/x.unity3d": ("cafe", {"12": RECORD, "3": {"skip": "empty", "name": "b"}}),
           "abdata/y.unity3d": ("beef", {"7": {**RECORD, "id": "bb"}})}


def test_written_then_read(tmp_path):
    path = tmp_path / "KK.json"
    listing.write(path, "KK", BUNDLES, {"aa": {"bb"}, "bb": {"aa"}, "cc": set()})
    got = listing.shipped("KK", path)
    assert got.records("abdata/x.unity3d", "cafe") == {"3": {"skip": "empty", "name": "b"}, "12": RECORD}
    assert got.matching("aa") == {"bb"} and got.matching("cc") == set()
    assert len(path.read_text(encoding="utf-8").splitlines()) == 7   # a line a bundle and a line a match


def test_a_changed_bundle_isnt_listed(tmp_path):
    path = tmp_path / "KK.json"
    listing.write(path, "KK", BUNDLES, {})
    got = listing.shipped("KK", path)
    assert got.records("abdata/x.unity3d", "other") is None
    assert got.records("abdata/z.unity3d", "cafe") is None


def test_a_listing_under_other_rules_isnt_used(tmp_path):
    path = tmp_path / "KK.json"
    listing.write(path, "KK", BUNDLES, {})
    assert listing.shipped("KKS", path) is None
    data = json.loads(path.read_text(encoding="utf-8"))
    for field, value in (("decoder", clipdec.DECODER + 1), ("identity", IDENTITY + 1), ("format", listing.FORMAT + 1)):
        path.write_text(json.dumps({**data, field: value}), encoding="utf-8")
        assert listing.shipped("KK", path) is None
    assert listing.shipped("KK", tmp_path / "none.json") is None


def test_matches_are_every_pair_that_moves_the_same():
    store = {"a": clip(10), "b": clip(10.3), "c": clip(10.6), "d": clip(30), "e": clip(10)}
    lengths = {"a": (1, False), "b": (1, False), "c": (1, False), "d": (1, False), "e": (1, True)}
    got = listing.compute_matches(lengths, store.__getitem__, REST, log=lambda _: None)
    assert got == {"a": {"b"}, "b": {"a", "c"}, "c": {"b"}}   # not transitive; another loop flag is apart
