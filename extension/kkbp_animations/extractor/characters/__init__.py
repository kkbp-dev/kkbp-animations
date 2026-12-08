"""The Reference Characters (ADR 0003, D10): faceless KKBP Export Bundles written from the Built-in
Cards and the user's game files, body first (body.py), then hair and clothes (outfit.py): the card's first outfit for SFW
assets and its second for NSFW ones.

    characters = writer()                     # the extension's Built-in Cards for the Game
    entries, files = characters(install, bundle_folder / "characters", log)

`writer` returns what extract.Options.characters takes: a function writing `female/` and `male/` and
returning the Manifest's `characters` and the game files it read.
"""

from __future__ import annotations

from pathlib import Path

CARDS = Path(__file__).resolve().parent.parent.parent / "cards"
SEXES = ("female", "male")


def builtin_cards(game_cards: str) -> dict[str, Path]:
    return {sex: CARDS / game_cards / f"{sex}.png" for sex in SEXES}


def writer(cards: dict[str, Path] | None = None):
    def write(install, folder: Path, log=print):
        from ..bundles import cab_index
        from ..cards import mod_items, read_card
        from ..reader import Reader
        from .body import CharacterError, build_body, settle_groups
        from .lists import read_lists
        from .outfit import add_outfits

        paths = cards or builtin_cards(install.game.characters.cards)
        reader = Reader(install, cabs=cab_index([install.asset("chara")]))
        try:
            items = read_lists(reader, install.game.characters.item_lists)
            out = []
            for sex in SEXES:
                card = read_card(paths[sex])
                if card.sex != sex:
                    raise CharacterError(f"{paths[sex].name} is a {card.sex} card; the {sex} Reference Character needs a {sex} one")
                if mod_items(card):
                    raise CharacterError(f"{paths[sex].name} uses items from mods; a Built-in Card holds base-game items only")
                log(f"writing the {sex} Reference Character from {paths[sex].name}")
                name = f"Reference {sex}"
                bundle, parts = build_body(install, reader, card, items, name)
                add_outfits(install, reader, card, items, bundle, parts)
                settle_groups(bundle.rig, [m for p in bundle.passes for m in p.meshes])
                bundle.write(Path(folder) / sex, card.png)
                out.append({"sex": sex, "card_sha256": card.sha256, "schema_version": "1.3"})
            return out, set(reader.read)
        finally:
            reader.close()

    def card_hashes(install) -> dict[str, str]:
        """The SHA-256 of each card the Reference Characters would be written from (extract.fresh)."""
        import hashlib

        paths = cards or builtin_cards(install.game.characters.cards)
        return {sex: hashlib.sha256(paths[sex].read_bytes()).hexdigest() for sex in SEXES}

    write.cards = card_hashes
    return write


def write_characters(install, folder: Path, log=print):
    """The Reference Characters from the extension's own Built-in Cards."""
    return writer()(install, folder, log)


write_characters.cards = writer().cards
