"""The Reference Characters from the developer's KK and KKS installs and each Game's Built-in Cards: two
outfits on one body, read back by KKBP's own open_bundle where KKBP's repository sits beside this one."""

import importlib.util
import json
import sys
from collections import Counter

import pytest

from conftest import REPO


@pytest.fixture(scope="module", params=["kk", "kks"])
def characters(request, tmp_path_factory):
    from kkbp_animations.extractor.characters import writer

    install = request.getfixturevalue(request.param)
    out = tmp_path_factory.mktemp(f"characters-{request.param}")
    entries, files = writer()(install, out, lambda text: None)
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


def test_the_top_masks_what_is_under_it(characters):
    """The female's SFW top cuts her skin (the body's mask) and her bra (the bra's alpha_mask), as the
    game sets them; her NSFW outfit has no top, so neither is cut there."""
    out, _ = characters
    folder = out / "female"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    passes = {p["outfit"]: json.loads((folder / p["data"]).read_text(encoding="utf-8")) for p in manifest["passes"]}
    materials = {m["id"]: m for m in json.loads((folder / "materials.json").read_text(encoding="utf-8"))["materials"]}
    masked = {m for m, x in materials.items() if any(t.get("role") == "alpha_mask" for t in x["textures"])}

    def outfit_materials(n):
        return {m for mesh in passes[n]["meshes"] for m in mesh["materials"]}
    assert passes[0].get("body_textures") and not passes[1].get("body_textures")
    assert any("bra" in m for m in masked & outfit_materials(0))
    assert not masked & outfit_materials(1)
