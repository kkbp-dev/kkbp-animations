"""Game-backed tests: they read the developer's own KK install (ADR 0005) and are skipped, with a
notice, where there is none. Set KKBP_GAMES_DIR to the folder holding `Koikatsu`; it defaults to
../games beside the repository."""

import os
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent.parent

GAMES = Path(os.environ.get("KKBP_GAMES_DIR", REPO.parent / "games"))


@pytest.fixture(scope="session")
def kk():
    from kkbp_animations.extractor.games import detect

    folder = GAMES / "Koikatsu"
    if not (folder / "abdata").is_dir():
        pytest.skip(f"no KK install in {folder}: the game-backed tests are skipped")
    pytest.importorskip("UnityPy")
    return detect(folder)


@pytest.fixture(scope="session")
def reader(kk):
    from kkbp_animations.extractor.reader import Reader

    r = Reader(kk)
    yield r
    r.close()
