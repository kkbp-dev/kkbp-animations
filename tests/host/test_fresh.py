"""extract.fresh(): a finished Bundle Folder is kept only when extracting again would write the same."""

import hashlib
import json
from types import SimpleNamespace

from kkbp_animations.bundle import SCHEMA_VERSION
from kkbp_animations.extractor import extract


def _setup(tmp_path, nsfw=True):
    root = tmp_path / "game"
    (root / "abdata").mkdir(parents=True)
    data = b"a game bundle"
    (root / "abdata" / "a.unity3d").write_bytes(data)
    install = SimpleNamespace(root=root, game=SimpleNamespace(id="KK"))
    folder = tmp_path / "Clip Bundles" / "KK"
    folder.mkdir(parents=True)
    manifest = {"game": "KK", "schema_version": SCHEMA_VERSION,
                "extractor": {"name": "kkbp-animations", "version": extract.EXTRACTOR_VERSION},
                "options": {"nsfw": nsfw},
                "sources": [{"path": "abdata/a.unity3d", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}],
                "characters": [{"sex": "female", "card_sha256": "f"}, {"sex": "male", "card_sha256": "m"}]}
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    characters = lambda *a: None
    characters.cards = lambda install: {"female": "f", "male": "m"}
    return install, folder, extract.Options(nsfw=nsfw, characters=characters, keep_fresh=True)


def test_an_unchanged_bundle_folder_is_fresh(tmp_path):
    install, folder, options = _setup(tmp_path)
    assert extract.fresh(install, folder, options, log=lambda t: None) is not None


def test_a_changed_game_file_isnt(tmp_path):
    install, folder, options = _setup(tmp_path)
    (install.root / "abdata" / "a.unity3d").write_bytes(b"a game bundle, patched")
    assert extract.fresh(install, folder, options, log=lambda t: None) is None


def test_a_missing_game_file_isnt(tmp_path):
    install, folder, options = _setup(tmp_path)
    (install.root / "abdata" / "a.unity3d").unlink()
    assert extract.fresh(install, folder, options, log=lambda t: None) is None


def test_other_options_or_cards_arent(tmp_path):
    install, folder, options = _setup(tmp_path)
    other = extract.Options(nsfw=False, characters=options.characters, keep_fresh=True)
    assert extract.fresh(install, folder, other, log=lambda t: None) is None
    options.characters.cards = lambda install: {"female": "f2", "male": "m"}
    assert extract.fresh(install, folder, options, log=lambda t: None) is None


def test_an_unfinished_bundle_folder_or_a_selection_isnt(tmp_path):
    install, folder, options = _setup(tmp_path)
    selecting = extract.Options(nsfw=True, characters=options.characters, select=lambda r: True)
    assert extract.fresh(install, folder, selecting, log=lambda t: None) is None
    (folder / "manifest.json").unlink()
    assert extract.fresh(install, folder, options, log=lambda t: None) is None


def test_the_work_folder_isnt_hidden():
    from pathlib import Path
    assert extract.work_folder(Path("out/Clip Bundles/KK")) == Path("out/Clip Bundles/extracting/KK")
