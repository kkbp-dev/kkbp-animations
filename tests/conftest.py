"""Puts the contract and the extension on the path."""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EXTENSION = REPO / "extension"
PACKAGE_PARENT = EXTENSION / "kkbp_animations"
SCHEMAS = PACKAGE_PARENT / "bundle" / "schema"

# bundle/ is imported as a top-level package, as the tools do; the rest as kkbp_animations.<module>.
for folder in (PACKAGE_PARENT, EXTENSION, Path(__file__).resolve().parent):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))


# --- game-backed tests (tests/game) ------------------------------------------------------------------
# They read the developer's own KK install (ADR 0005) and are skipped, with a notice, where there is
# none. Set KKBP_GAMES_DIR to the folder holding `Koikatsu`; it defaults to ../games beside the repository.

import os  # noqa: E402

import pytest  # noqa: E402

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
