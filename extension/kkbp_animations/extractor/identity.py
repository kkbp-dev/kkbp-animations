"""Telling Clips apart by what they do (ADR 0006, D4).

Two Clips are one when they have the same sex, length and loop flag and, on every frame and every bone
either animates, their local rotations differ by at most 0.5°, their translations by at most 2 mm and
their scales by at most 0.002. A bone a Clip has no track for is at its rest pose. The Clip kept is the
first in the Source Lists' order (Studio, maker, story mode); the others become its origins.

Comparing every pair would be slow, so each Clip has a fingerprint: the core bones' rotation and
translation at its first, middle and last frames. Two Clips that are one have fingerprints within the
same tolerances, so only Clips whose fingerprints agree are compared in full.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

# Raised whenever what counts as one Clip changes (these tolerances, the fingerprint, the order Clips are
# kept in): a Clip Listing written under another version is not used (ADR 0018).
IDENTITY = 1

ROTATION_DEGREES = 0.5
TRANSLATION = 0.002
SCALE = 0.002
FINGERPRINT_DEPTH = 5     # bones this many levels below the root, or fewer


def rotation_angle(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The angle in degrees between unit quaternions, either sign, precise near zero."""
    d = np.minimum(np.linalg.norm(a - b, axis=-1), np.linalg.norm(a + b, axis=-1))
    return np.degrees(4 * np.arcsin(np.clip(d / 2, 0.0, 1.0)))


@dataclass
class Rest:
    """The skeleton's rest pose in Blender's space, as the Clip Bundle writes it."""
    translation: np.ndarray   # bones × 3
    rotation: np.ndarray      # bones × 4, [w, x, y, z]
    scale: np.ndarray         # bones × 3
    fingerprint_bones: np.ndarray

    @classmethod
    def of(cls, translation, rotation, scale, parents: list[int | None]) -> "Rest":
        depth = []
        for p in parents:
            depth.append(0 if p is None else depth[p] + 1)
        bones = np.array([i for i, d in enumerate(depth) if d <= FINGERPRINT_DEPTH], dtype=np.int64)
        return cls(np.asarray(translation, float), np.asarray(rotation, float), np.asarray(scale, float), bones)

    def values(self, attribute: str) -> np.ndarray:
        return {"translation": self.translation, "rotation": self.rotation, "scale": self.scale}[attribute]


Tracks = dict[tuple[int, str], np.ndarray]   # (bone, attribute) -> samples × components (1 × when constant)


def fingerprint(tracks: Tracks, frames: int, rest: Rest) -> np.ndarray:
    """The core bones' rotation and translation at the first, middle and last frames: n × 7."""
    picks = (0, frames // 2, frames)
    parts = {"rotation": [], "translation": []}
    for bone in rest.fingerprint_bones:
        for attribute, out in parts.items():
            values = tracks.get((int(bone), attribute))
            for f in picks:
                out.append(rest.values(attribute)[bone] if values is None else values[min(f, len(values) - 1)])
    return np.concatenate([np.asarray(parts["rotation"], dtype=np.float64).reshape(-1),
                           np.asarray(parts["translation"], dtype=np.float64).reshape(-1)])


def same(a: Tracks, b: Tracks, rest: Rest) -> bool:
    """Whether two Clips of one length move the same on every frame (ADR 0006)."""
    for key in set(a) | set(b):
        bone, attribute = key
        va = a.get(key)
        vb = b.get(key)
        default = rest.values(attribute)[bone][None, :]
        va = default if va is None else va
        vb = default if vb is None else vb
        n = max(len(va), len(vb))
        va = np.broadcast_to(va, (n, va.shape[1])) if len(va) == 1 else va
        vb = np.broadcast_to(vb, (n, vb.shape[1])) if len(vb) == 1 else vb
        if attribute == "rotation":
            if rotation_angle(va.astype(float), vb.astype(float)).max() > ROTATION_DEGREES:
                return False
        elif attribute == "translation":
            if np.linalg.norm(va.astype(float) - vb.astype(float), axis=1).max() > TRANSLATION:
                return False
        elif np.abs(va.astype(float) - vb.astype(float)).max() > SCALE:
            return False
    return True


class _Bucket:
    """Kept Clips' ids and fingerprints, in a matrix that grows by doubling."""

    def __init__(self, width: int):
        self.ids: list[str] = []
        self.matrix = np.empty((16, width))

    def add(self, clip_id: str, fp: np.ndarray):
        if len(self.ids) == len(self.matrix):
            self.matrix = np.concatenate([self.matrix, np.empty_like(self.matrix)])
        self.matrix[len(self.ids)] = fp
        self.ids.append(clip_id)


class Merger:
    """Keeps the first of every set of Clips that move the same. `load(id)` gives a kept Clip's tracks.

    A Clip kept from the Clip Listing (ADR 0018) may be kept without its fingerprint, whose tracks may not
    be decoded yet: its fingerprint is worked out from `load` only once a Clip the listing doesn't know
    is compared with it."""

    def __init__(self, rest: Rest, load):
        self.rest = rest
        self.load = load
        self.buckets: dict[tuple, _Bucket] = {}
        self.unknown: dict[tuple, list[int]] = {}   # rows of a bucket whose fingerprint isn't worked out
        self.compared = 0

    def find(self, key: tuple, tracks: Tracks, frames: int) -> tuple[str | None, np.ndarray]:
        """A kept Clip of this key (sex, frames, loop) that moves the same, and the Clip's fingerprint."""
        fp = fingerprint(tracks, frames, self.rest)
        bucket = self._bucket(key)
        if bucket is None:
            return None, fp
        for i in np.flatnonzero(self._near(bucket, key, fp)):
            self.compared += 1
            if same(tracks, self.load(bucket.ids[i]), self.rest):
                return bucket.ids[i], fp
        return None, fp

    def find_listed(self, key: tuple, matches: set[str], listed: set[str], tracks_of) -> tuple[str | None, np.ndarray | None]:
        """The first kept Clip of this key that a listed Clip is one with: a listed kept Clip when the
        listing says so (`matches`), any other when it moves the same. The Clip's own tracks
        (`tracks_of()`) are read only for that comparison; its fingerprint is returned when they were."""
        bucket = self._bucket(key, resolve=False)
        if bucket is None:
            return None, None
        tracks = fp = None
        for i, kept in enumerate(bucket.ids):
            if kept in listed:
                if kept in matches:
                    return kept, fp
                continue
            if tracks is None:
                tracks = tracks_of()
                fp = fingerprint(tracks, key[1], self.rest)
            if self._near(bucket, key, fp, i):
                self.compared += 1
                if same(tracks, self.load(kept), self.rest):
                    return kept, fp
        return None, fp

    def keep(self, key: tuple, clip_id: str, fp: np.ndarray | None):
        bucket = self.buckets.get(key)
        if bucket is None:
            bucket = self.buckets[key] = _Bucket(fingerprint_width(self.rest))
        if fp is None:
            self.unknown.setdefault(key, []).append(len(bucket.ids))
            fp = np.full(bucket.matrix.shape[1], np.nan)
        bucket.add(clip_id, fp)

    def _bucket(self, key: tuple, *, resolve: bool = True) -> _Bucket | None:
        bucket = self.buckets.get(key)
        if bucket is None or not bucket.ids:
            return None
        if resolve:
            for row in self.unknown.pop(key, []):
                bucket.matrix[row] = fingerprint(self.load(bucket.ids[row]), key[1], self.rest)
        return bucket

    def _near(self, bucket: _Bucket, key: tuple, fp: np.ndarray, row: int | None = None):
        """Which kept Clips' fingerprints are within the tolerances of `fp`: an array for all rows, or a
        bool for one row, whose fingerprint is worked out first if it isn't yet."""
        n = len(self.rest.fingerprint_bones) * 3
        if row is not None and np.isnan(bucket.matrix[row]).any():
            bucket.matrix[row] = fingerprint(self.load(bucket.ids[row]), key[1], self.rest)
            rows_left = self.unknown.get(key)
            if rows_left and row in rows_left:
                rows_left.remove(row)
        rows = bucket.matrix[:len(bucket.ids)] if row is None else bucket.matrix[row:row + 1]
        k = len(rows)
        rot = rows[:, :4 * n].reshape(k, n, 4)
        tra = rows[:, 4 * n:].reshape(k, n, 3)
        ok = (rotation_angle(rot, fp[:4 * n].reshape(n, 4)[None]).max(axis=1) <= ROTATION_DEGREES) & \
             (np.linalg.norm(tra - fp[4 * n:].reshape(n, 3)[None], axis=2).max(axis=1) <= TRANSLATION)
        return ok if row is None else bool(ok[0])


def fingerprint_width(rest: Rest) -> int:
    return len(rest.fingerprint_bones) * 3 * 7
