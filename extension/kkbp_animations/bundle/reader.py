"""Reading a finished Clip Bundle (README.md), for the Builder and the tools: the data files, and each
Clip's tracks on demand. The Bundle Folder is checked first, so everything after can trust the contract.

Standard library only, relative imports only, as the rest of the package.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from . import clipfile
from .check import check


class BundleError(ValueError):
    """A Bundle Folder the checker rejects; `problems` lists what is wrong."""

    def __init__(self, path, problems: list[str]):
        self.path, self.problems = Path(path), list(problems)
        shown = "\n  ".join(self.problems[:10])
        more = f"\n  ... and {len(self.problems) - 10} more" if len(self.problems) > 10 else ""
        super().__init__(f"{self.path} isn't a valid Clip Bundle:\n  {shown}{more}")


@dataclass(frozen=True)
class Bone:
    index: int
    name: str
    parent: int | None
    translation: tuple[float, float, float]
    rotation: tuple[float, float, float, float]   # [w, x, y, z]
    scale: tuple[float, float, float]


class ClipBundle:
    """An opened Clip Bundle. Clips and Height Blends are dicts keyed by Content Hash, holding their
    records as clips.json and blends.json have them; entries and positions are the files' lists."""

    def __init__(self, path, *, checked: bool = True, deep: bool = False):
        self.path = Path(path)
        if checked:
            problems = check(self.path, deep=deep)
            if problems:
                raise BundleError(self.path, problems)
        self.manifest = self._load("manifest")
        self.game: str = self.manifest["game"]
        self.nsfw: bool = self.manifest["options"]["nsfw"]
        skeleton = self._load("skeleton")
        self.bones = tuple(Bone(i, b["name"], b["parent"], tuple(b["translation"]), tuple(b["rotation"]),
                                tuple(b["scale"])) for i, b in enumerate(skeleton["bones"]))
        self.bone_index = {b.name: b.index for b in self.bones}
        self.clips: dict[str, dict] = {c["id"]: c for c in self._load("clips")["clips"]}
        self.blends: dict[str, dict] = {h["id"]: h for h in self._load("blends")["height_blends"]}
        self.entries: list[dict] = self._load("entries")["entries"]
        self.positions: list[dict] = self._load("positions")["positions"]

    def character(self, sex: str) -> Path:
        """The folder of the Reference Character of `sex`: its KKBP Export Bundle."""
        return self.path / "characters" / sex

    def tracks(self, clip_id: str) -> list[clipfile.Track]:
        data = (self.path / "clips" / f"{clip_id}.bin").read_bytes()
        return clipfile.decode(data, self.clips[clip_id]["frames"])

    def _load(self, stem: str):
        return json.loads((self.path / f"{stem}.json").read_text(encoding="utf-8"))
