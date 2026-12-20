"""Asset catalogs (D12, ADR 0026): one asset library, "KKBP Animations", holds every Game's libraries, each
a catalog of its own under the catalog "KKBP Animations": `<Game> Poses` or `<Game> Animations`, then `SFW/<Posture>`, `SFW/Hands`, an SFW
catalog the Name Tables name (`SFW/Battle`, ADR 0020) or `NSFW/<H kind>`. Blender reads one catalog file,
at the asset library's root, so each library keeps the catalogs it uses in a list of its own and the root
file is written from every library's list. Blender merges every asset library's catalogs into one tree
when it shows all of them, so the root catalog keeps the Games' libraries in one place there.

The plans, the lists and `catalog_uuid` use a catalog's path below the root, "KK Poses/SFW/Standing"; only
the catalog file adds the root.

A catalog's UUID is uuid5 of its path, so it stays the same across rebuilds and assets in users' files keep
their catalog. KK's catalogs were `KKBP Poses/…` and `KKBP Animations/…` before ADR 0026, and keep those
paths' UUIDs. Never imports bpy.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

# Fixed for good: changing it changes every catalog's UUID.
NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://kkbp-animations.invalid/catalogs")
FILE_NAME = "blender_assets.cats.txt"
LIST_NAME = "catalogs.json"          # jobs/driver.py's CATALOG_LIST
KIND_NAMES = {"pose": "Poses", "animation": "Animations"}
# The Game whose catalogs were "KKBP Poses/…" and "KKBP Animations/…" before ADR 0026: its UUIDs are
# still those paths'.
FIRST_GAME = "KK"
TOP = "KKBP Animations"
# Not uuid5 of TOP: that is "KK Animations"'s, which was "KKBP Animations" before ADR 0026.
TOP_UUID = str(uuid.uuid5(NAMESPACE, "the root catalog"))


def root(game: str, kind: str) -> str:
    """A library's top catalog, "KK Poses"; also its folder's name."""
    return f"{game} {KIND_NAMES[kind]}"


def catalog_uuid(path: str) -> str:
    top, _, rest = path.partition("/")
    game, _, kind_name = top.partition(" ")
    if game == FIRST_GAME and kind_name in KIND_NAMES.values():
        path = f"KKBP {kind_name}" + (f"/{rest}" if rest else "")
    return str(uuid.uuid5(NAMESPACE, path))


def with_parents(paths) -> list[str]:
    """The paths and every catalog above them, sorted: Blender shows a parent only if it is listed."""
    out = set()
    for p in paths:
        parts = p.split("/")
        out.update("/".join(parts[:i]) for i in range(1, len(parts) + 1))
    return sorted(out)


def write_list(library: Path, paths):
    """A library's catalog list, which the shared catalog file is written from."""
    (library / LIST_NAME).write_text(json.dumps(sorted(set(paths)), indent=1, ensure_ascii=False) + "\n",
                                     encoding="utf-8", newline="\n")


def write_shared(libraries: Path) -> list[str]:
    """The catalog file at the asset library's root, from every library's catalog list. Returns its paths,
    below the root."""
    paths = []
    for path in sorted(libraries.glob(f"*/{LIST_NAME}")):
        try:
            paths += json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    libraries.mkdir(parents=True, exist_ok=True)
    tmp = libraries / (FILE_NAME + ".partial")
    tmp.write_text(catalog_file(paths), encoding="utf-8", newline="\n")
    tmp.replace(libraries / FILE_NAME)
    return with_parents(paths)


def catalog_file(paths) -> str:
    """The text of blender_assets.cats.txt for the catalogs at `paths` and their parents, under the root."""
    lines = [
        "# This is an Asset Catalog Definition file for Blender.",
        "#",
        "# Empty lines and lines starting with `#` will be ignored.",
        "# The first non-ignored line should be the version indicator.",
        '# Other lines are of the format "UUID:catalog/path/for/assets:simple catalog name"',
        "#",
        "# Written by kkbp-animations; a rebuild writes it again.",
        "",
        "VERSION 1",
        "",
    ]
    lines.append(f"{TOP_UUID}:{TOP}:{TOP}")
    lines += [f"{catalog_uuid(p)}:{TOP}/{p}:{p.replace('/', '-')}" for p in with_parents(paths)]
    return "\n".join(lines) + "\n"
