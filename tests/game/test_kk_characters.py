"""The Reference Characters from the developer's install: two outfits on one body, read back by KKBP's
own open_bundle where KKBP's repository sits beside this one. Uses KKBP's sample card and the game's
stock male card, standing in for the Built-in Cards."""

import importlib.util
import json
import sys
from collections import Counter

import pytest

from conftest import GAMES, REPO

FEMALE = REPO.parent / "kkbp" / "contract" / "sample-cards" / "kk.png"
MALE = GAMES / "Koikatsu" / "UserData" / "chara" / "male" / "ill_male_01.png"


@pytest.fixture(scope="module")
def characters(kk, tmp_path_factory):
    if not FEMALE.is_file() or not MALE.is_file():
        pytest.skip("KKBP's sample card or the game's stock male card isn't there")
    from kkbp_animations.extractor.characters import writer

    out = tmp_path_factory.mktemp("characters")
    entries, files = writer({"female": FEMALE, "male": MALE})(kk, out, lambda text: None)
    return out, entries


def test_two_outfits_on_one_body(characters):
    out, entries = characters
    assert [e["sex"] for e in entries] == ["female", "male"]
    for sex in ("female", "male"):
        manifest = json.loads((out / sex / "manifest.json").read_text(encoding="utf-8"))
        assert [(p["kind"], p["outfit"]) for p in manifest["passes"]] == [("body", None), ("outfit", 0), ("outfit", 1)]
        bones = json.loads((out / sex / "skeleton.json").read_text(encoding="utf-8"))["bones"]
        assert len({b["id"] for b in bones}) == len(bones)
        hair = Counter(b["name"] for b in bones if b["group"] == "hair")
        assert hair and max(hair.values()) == 1   # the hair's bones once, though both outfits wear it


def test_kkbp_opens_them(characters):
    kkbp = REPO.parent / "kkbp" / "importer" / "kkbp"
    if not kkbp.is_dir():
        pytest.skip("KKBP's repository isn't beside this one")
    # KKBP's bundle package, loaded under a name of its own: this repository's contract is `bundle` here.
    spec = importlib.util.spec_from_file_location("kkbp_bundle", kkbp / "bundle" / "__init__.py",
                                                  submodule_search_locations=[str(kkbp / "bundle")])
    module = importlib.util.module_from_spec(spec)
    sys.modules["kkbp_bundle"] = module
    spec.loader.exec_module(module)
    out, _ = characters
    for sex in ("female", "male"):
        assert module.open_bundle(out / sex).warnings == ()
