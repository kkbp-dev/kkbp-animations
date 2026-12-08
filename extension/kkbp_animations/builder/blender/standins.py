"""Stand-ins (ADR 0016): every planned asset that isn't built yet, as an empty action marked as an asset,
with its name, catalog, tags and description, and the thumbnail that ships with the extension (ADR 0017)
under the Stand-in's mark.

- The tag `not built` and the description's first line say it is a Stand-in and how to build it; the
  action's META says so to Apply (`stand_in`).
- The shipped thumbnails are a zip per Game, `thumbnails/<Game>.zip`, of `<asset key>.webp`. Set Up draws
  the mark on (`thumbnails/mark.png`, a 256 px RGBA image laid over the thumbnail), so the mark can change
  without rendering the set again. An asset with no shipped thumbnail shows `thumbnails/not-built.png`.
"""

from __future__ import annotations

import tempfile
import zipfile
from pathlib import Path

import bpy
import numpy as np

from .. import catalogs
from .assets import META, VERSION

THUMBNAILS = Path(__file__).resolve().parent.parent.parent / "thumbnails"
MARK = "mark.png"
NOT_BUILT = "not-built.png"
NOT_BUILT_TAG = "not built"
SIZE = 256
BUILD_WORDS = {"pose": "Build Poses", "animation": "Build Animations"}


def description(a, kind: str) -> str:
    return f"Not built yet: Apply builds it, or right-click › {BUILD_WORDS[kind]}.\n{a.description}"


class Thumbnails:
    """The shipped thumbnails of one Game, under the Stand-in's mark, as Blender preview pixels."""

    def __init__(self, game: str, folder: Path = THUMBNAILS):
        self.folder = Path(folder)
        pack = self.folder / f"{game}.zip"
        self.zip = zipfile.ZipFile(pack) if pack.is_file() else None
        self.names = set(self.zip.namelist()) if self.zip else set()
        self.mark = _image(self.folder / MARK) if (self.folder / MARK).is_file() else None
        self._plain = None

    def close(self):
        if self.zip is not None:
            self.zip.close()

    def has(self, key: str) -> bool:
        return f"{key}.webp" in self.names

    def pixels(self, key: str) -> np.ndarray:
        """The asset's thumbnail under the mark, or the plain "not built" picture: SIZE × SIZE × 4 floats."""
        if not self.has(key):
            if self._plain is None:
                self._plain = _image(self.folder / NOT_BUILT)
            return self._plain
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f"{key}.webp"
            path.write_bytes(self.zip.read(f"{key}.webp"))
            return marked(_image(path), self.mark)


def marked(image: np.ndarray, mark: np.ndarray | None) -> np.ndarray:
    """`mark` laid over `image` by its alpha."""
    if mark is None:
        return image
    alpha = mark[..., 3:4]
    out = image.copy()
    out[..., :3] = mark[..., :3] * alpha + image[..., :3] * (1 - alpha)
    out[..., 3:4] = alpha + image[..., 3:4] * (1 - alpha)
    return out


def make(a, kind: str, game: str, thumbnails: Thumbnails):
    """A Stand-in's action for the planned asset `a`."""
    action = bpy.data.actions.new(a.name)
    label(action, a, kind, stand_in=True)
    action[META] = {"version": VERSION, "stand_in": True, "game": game, "kind": kind, "key": a.key,
                    "clip": a.clip, "sex": a.sex}
    p = action.preview_ensure()
    p.image_size = (SIZE, SIZE)
    p.image_pixels_float = thumbnails.pixels(a.key).reshape(-1)
    return action


def label(action, a, kind: str, *, stand_in: bool):
    """The asset's name, catalog, tags and description from the plan, written anew (a Set Up with other
    tag languages relabels built assets too)."""
    if action.asset_data is None:
        action.asset_mark()
    data = action.asset_data
    data.catalog_id = catalogs.catalog_uuid(a.catalog)
    data.description = description(a, kind) if stand_in else a.description
    while data.tags:
        data.tags.remove(data.tags[0])
    for tag in a.tags + ([NOT_BUILT_TAG] if stand_in else []):
        data.tags.new(tag, skip_if_exists=True)


def is_stand_in(action) -> bool:
    data = action.get(META)
    return bool(data is not None and data.get("stand_in"))


def _image(path: Path) -> np.ndarray:
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        w, h = image.size
        if (w, h) != (SIZE, SIZE):
            image.scale(SIZE, SIZE)
        px = np.empty(SIZE * SIZE * 4, dtype=np.float32)
        image.pixels.foreach_get(px)
        return px.reshape(SIZE, SIZE, 4)
    finally:
        bpy.data.images.remove(image)
