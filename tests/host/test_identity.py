"""identity.py: two Clips are one within 0.5°, 2 mm and 0.002 on every frame (ADR 0006)."""

import numpy as np

from kkbp_animations.extractor.identity import Merger, Rest, same

REST = Rest.of(np.zeros((3, 3)), np.tile([1.0, 0, 0, 0], (3, 1)), np.ones((3, 3)), [None, 0, 1])


def turn(deg):
    return np.array([np.cos(np.radians(deg) / 2), 0, 0, np.sin(np.radians(deg) / 2)])


def clip(deg, move=0.0):
    return {(1, "rotation"): np.array([turn(0), turn(deg)]), (2, "translation"): np.array([[0.0, 0, move]] * 2)}


def test_within_the_tolerances():
    assert same(clip(10), clip(10.4, 0.0019), REST)
    assert not same(clip(10), clip(10.6), REST)
    assert not same(clip(10), clip(10, 0.0021), REST)


def test_a_missing_track_is_the_rest_pose():
    a = clip(0.3)
    b = {(1, "rotation"): np.array([turn(0)])}
    assert same(a, b, REST)


def test_the_merger_keeps_the_first():
    store = {"first": clip(10), "far": clip(40)}
    m = Merger(REST, store.__getitem__)
    for cid in ("first", "far"):
        match, fp = m.find(("female", 1, False), store[cid], 1)
        assert match is None
        m.keep(("female", 1, False), cid, fp)
    assert m.find(("female", 1, False), clip(10.2), 1)[0] == "first"
    assert m.find(("male", 1, False), clip(10.2), 1)[0] is None


# --- the Clip Listing's side of the merge (ADR 0018) ---------------------------------------------------

KEY = ("female", 1, False)


def test_a_listed_clip_follows_the_listing_without_its_tracks():
    store = {"a": clip(10), "b": clip(40)}
    m = Merger(REST, store.__getitem__)
    m.keep(KEY, "a", None)                       # listed, never decoded
    m.keep(KEY, "b", None)
    read = []
    match, fp = m.find_listed(KEY, {"b"}, {"a", "b", "c"}, lambda: read.append(1) or clip(40))
    assert (match, fp, read) == ("b", None, [])  # the listing says so: nothing read, nothing compared
    assert m.find_listed(KEY, set(), {"a", "b", "c"}, lambda: read.append(1))[0] is None
    assert read == [] and m.compared == 0


def test_a_listed_clip_is_compared_with_kept_clips_the_listing_doesnt_know():
    store = {"listed": clip(40), "new": clip(10)}
    m = Merger(REST, store.__getitem__)
    m.keep(KEY, "listed", None)
    m.keep(KEY, "new", m.find(KEY, store["new"], 1)[1])   # an unlisted Clip, compared and kept
    match, fp = m.find_listed(KEY, set(), {"listed", "mine"}, lambda: clip(10.2))
    assert match == "new" and fp is not None and m.compared == 1


def test_the_first_kept_wins_whether_listed_or_not():
    store = {"new": clip(10), "listed": clip(10.1)}
    m = Merger(REST, store.__getitem__)
    m.keep(KEY, "new", m.find(KEY, store["new"], 1)[1])
    m.keep(KEY, "listed", None)
    assert m.find_listed(KEY, {"listed"}, {"listed", "mine"}, lambda: clip(10.2))[0] == "new"


def test_an_unlisted_clip_works_out_the_listed_fingerprints_it_needs():
    loads = []
    store = {"listed": clip(10)}
    m = Merger(REST, lambda cid: loads.append(cid) or store[cid])
    m.keep(KEY, "listed", None)
    assert m.find(KEY, clip(10.3), 1)[0] == "listed"
    assert m.find(KEY, clip(30), 1)[0] is None
    assert loads.count("listed") == 2            # once for its fingerprint, once to compare; then known
