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
# They read the developer's own KK and KKS installs (ADR 0005), each skipped, with a notice, where there
# is none. Set KKBP_GAMES_DIR to the folder holding `Koikatsu` and `Koikatsu Sunshine`; it defaults to
# ../games beside the repository.

import os  # noqa: E402

import pytest  # noqa: E402

GAMES = Path(os.environ.get("KKBP_GAMES_DIR", REPO.parent / "games"))


def _install(game: str, folder: str):
    from kkbp_animations.extractor.games import detect

    path = GAMES / folder
    if not (path / "abdata").is_dir():
        pytest.skip(f"no {game} install in {path}: its game-backed tests are skipped")
    pytest.importorskip("UnityPy")
    return detect(path)


@pytest.fixture(scope="session")
def kk():
    return _install("KK", "Koikatsu")


@pytest.fixture(scope="session")
def kks():
    return _install("KKS", "Koikatsu Sunshine")


def _reader(install):
    from kkbp_animations.extractor.reader import Reader

    return Reader(install)


@pytest.fixture(scope="session")
def reader(kk):
    r = _reader(kk)
    yield r
    r.close()


@pytest.fixture(scope="session")
def kks_reader(kks):
    r = _reader(kks)
    yield r
    r.close()
