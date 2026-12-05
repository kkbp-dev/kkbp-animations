"""Writes the female Reference Character again at other heights, for Apply's checks (D25) and the hips
heights Apply estimates a height from when a character's card is gone (apply/games.py).

Usage (on a Python with UnityPy, such as KKBP's dev venv):

    ../kkbp/importer/.venv/bin/python -I tools/height_characters.py [--heights 0 0.25 0.8 1] [--out DIR]

For each height, the female Built-in Card with its height slider set to it is written to
DIR/cards/female_<height>.png, and the Extractor writes its Export Bundle to DIR/<height>/female. The
bundle's card.png is the whole card, as KKBP's exporter writes it (the Extractor's own Reference
Characters carry only the card's picture), so Apply reads the height from it. DIR defaults to
golden/<Game>/heights/, which git ignores (ADR 0005).
"""

from __future__ import annotations

import argparse
import shutil
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "extension"))

from kkbp_animations.extractor.cards import png_length, read_card  # noqa: E402
from kkbp_animations.extractor.characters import builtin_cards  # noqa: E402

KEY = b"\xaeshapeValueBody"   # the msgpack key of the body sliders in the card's Custom block


def with_height(card: bytes, height: float) -> bytes:
    """The card with its body height slider (shapeValueBody[0]) set to `height`."""
    start = card.index(KEY, png_length(card)) + len(KEY)
    header = card[start]
    first = start + {0xdc: 3, 0xdd: 5}.get(header, 1)   # array 16, array 32, or a fixarray
    if card[first] != 0xca:
        raise ValueError("the card's first body slider isn't a float32")
    return card[:first + 1] + struct.pack(">f", height) + card[first + 5:]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--game", default="KK")
    parser.add_argument("--games-dir", default=str(REPO.parent / "games"))
    parser.add_argument("--heights", nargs="*", type=float, default=[0.0, 0.25, 0.8, 1.0])
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    from golden_clips import GAME_FOLDERS
    from kkbp_animations.extractor.characters import writer
    from kkbp_animations.extractor.games import detect

    install = detect(Path(args.games_dir) / GAME_FOLDERS[args.game])
    out = Path(args.out) if args.out else REPO / "golden" / args.game / "heights"
    cards = builtin_cards(install.game.characters.cards)
    for height in args.heights:
        name = f"{height:g}"
        card = out / "cards" / f"female_{name}.png"
        card.parent.mkdir(parents=True, exist_ok=True)
        card.write_bytes(with_height(cards["female"].read_bytes(), height))
        assert abs(read_card(card).body["shapeValueBody"][0] - height) < 1e-6
        folder = out / name
        shutil.rmtree(folder, ignore_errors=True)
        writer({"female": card, "male": cards["male"]})(install, folder, log=lambda t: print(f"  {t}", flush=True))
        shutil.rmtree(folder / "male")   # only the female's height is varied
        (folder / "female" / "card.png").write_bytes(card.read_bytes())
        print(f"height {name}: {folder / 'female'}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(REPO / "tools"))
    sys.exit(main(sys.argv[1:]))
