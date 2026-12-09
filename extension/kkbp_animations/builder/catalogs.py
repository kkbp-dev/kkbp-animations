"""Asset catalogs (D12): `KKBP Poses` or `KKBP Animations`, then `SFW/<Posture>`, `SFW/Hands`, an SFW
catalog the Name Tables name (`SFW/Battle`, ADR 0020) or `NSFW/<H kind>`. A catalog's UUID is uuid5 of its path, so it stays the same across rebuilds and assets
in users' files keep their catalog. Never imports bpy.
"""

from __future__ import annotations

import uuid

# Fixed for good: changing it changes every catalog's UUID.
NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://kkbp-animations.invalid/catalogs")
FILE_NAME = "blender_assets.cats.txt"
ROOTS = {"pose": "KKBP Poses", "animation": "KKBP Animations"}


def catalog_uuid(path: str) -> str:
    return str(uuid.uuid5(NAMESPACE, path))


def with_parents(paths) -> list[str]:
    """The paths and every catalog above them, sorted: Blender shows a parent only if it is listed."""
    out = set()
    for p in paths:
        parts = p.split("/")
        out.update("/".join(parts[:i]) for i in range(1, len(parts) + 1))
    return sorted(out)


def catalog_file(paths) -> str:
    """The text of blender_assets.cats.txt for the catalogs at `paths` and their parents."""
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
    lines += [f"{catalog_uuid(p)}:{p}:{p.replace('/', '-')}" for p in with_parents(paths)]
    return "\n".join(lines) + "\n"
