"""Decoding Clips: a production port of AssetStudio's AnimationClip converter (MIT, Perfare), which the
KK spike checked against the SB3Utility harness (kk-spike.md 1, ADR 0001).

A Generic Mecanim Clip keeps its curves in the muscle clip: streamed (cubic keys), then dense (samples),
then constant, numbered in that order. Each GenericBinding takes as many curves as its attribute has
components. The decoder evaluates every curve as Unity does at 30 fps and hands out each bound bone's
local translation, rotation and scale per frame in Blender's space (ADR 0009); a track that never
changes is kept once. Bindings that don't name a bone of the skeleton are dropped and counted.
"""

from __future__ import annotations

import struct
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from . import space
from .skeleton import Skeleton
from .transforms import euler_quaternion

FPS = 30
# Raised whenever the decoder's output changes, so cached decodes (extract.py) are made again.
DECODER = 2
TRANSFORM = 4
POSITION, ROTATION, SCALE, EULER = 1, 2, 3, 4
COMPONENTS = {POSITION: 3, ROTATION: 4, SCALE: 3, EULER: 3}
ATTRIBUTE = {POSITION: "translation", ROTATION: "rotation", SCALE: "scale", EULER: "rotation"}
ORDER = {"translation": 0, "rotation": 1, "scale": 2}
KEY_EPSILON = 1e-6


class Skip(Exception):
    """A Clip the bundle can't carry, with its skip reason (sets/skip-reason)."""

    def __init__(self, reason: str, message: str = ""):
        super().__init__(message or reason)
        self.reason = reason


@dataclass
class Track:
    bone: int
    attribute: str           # translation, rotation or scale
    values: np.ndarray       # float32, samples × components (1 × components when not animated)

    @property
    def animated(self) -> bool:
        return len(self.values) > 1


@dataclass
class Decoded:
    name: str
    frames: int
    loop: bool
    tracks: list[Track]
    dropped: Counter = field(default_factory=Counter)

    def encode(self) -> bytes:
        """The clip file (bundle/README.md, "Clip files"), byte for byte as bundle.clipfile writes it."""
        head = struct.pack("<I", len(self.tracks))
        entries = b"".join(struct.pack("<HBB", t.bone, ORDER[t.attribute], int(t.animated)) for t in self.tracks)
        values = np.concatenate([t.values.reshape(-1) for t in self.tracks]).astype("<f4")
        return head + entries + values.tobytes()

    @property
    def float_count(self) -> int:
        return sum(t.values.size for t in self.tracks)


def sample_times(start: float, stop: float) -> tuple[int, np.ndarray]:
    """The Clip's frames at 30 fps and its sample times: i / 30 s from its start, the last at its end."""
    length = max(0.0, stop - start)
    frames = int(round(length * FPS))
    times = start + np.arange(frames + 1, dtype=np.float64) / FPS
    times[-1] = start + length
    return frames, times


def decode(tree: dict, skeleton: Skeleton, low_poly: set[int] = frozenset()) -> Decoded:
    """A Clip from its typetree. Raises Skip for a legacy or compressed Clip, or one that moves no bone
    of the skeleton (`not_body`)."""
    name = tree.get("m_Name", "")
    if tree.get("m_Legacy"):
        raise Skip("legacy", f"{name} is a legacy Clip")
    if tree.get("m_Compressed"):
        raise Skip("compressed", f"{name} is a compressed Clip")
    muscle = tree["m_MuscleClip"]
    frames, times = sample_times(muscle["m_StartTime"], muscle["m_StopTime"])
    loop = bool(muscle["m_LoopTime"])
    bindings = tree["m_ClipBindingConstant"]["genericBindings"]

    names = _root(bindings, skeleton)
    dropped: Counter = Counter()
    wanted: list[tuple[int, int, int]] = []   # (bone, attribute, first curve)
    at = 0
    for b in bindings:
        transform = b["typeID"] == TRANSFORM
        n = COMPONENTS.get(b["attribute"], 1) if transform else 1
        if not transform:
            dropped["not_transform"] += 1
        elif b["path"] in names:
            wanted.append((names[b["path"]], b["attribute"], at))
        elif b["path"] in low_poly:
            dropped["low_poly_binding"] += 1
        else:
            dropped["unresolved_binding"] += 1
        at += n
    data = muscle["m_Clip"]["data"]
    curves = evaluate(data, times)
    if curves.shape[1] != at:
        raise ValueError(f"{name}: its bindings take {at} curves, its muscle clip holds {curves.shape[1]}")
    if not wanted:
        raise Skip("not_body", f"{name} moves no bone of {skeleton.root}")

    by_bone: dict[tuple[int, str], np.ndarray] = {}
    eulers = {}
    for bone, attribute, first in wanted:
        values = curves[:, first:first + COMPONENTS[attribute]]
        if attribute == EULER:
            eulers[bone] = values
        else:
            by_bone[(bone, ATTRIBUTE[attribute])] = values
    for bone, values in eulers.items():
        by_bone.setdefault((bone, "rotation"), euler_quaternion(values))

    tracks = []
    for (bone, attribute), values in sorted(by_bone.items(), key=lambda kv: (kv[0][0], ORDER[kv[0][1]])):
        if attribute == "rotation":
            values = space.quaternion_to_blender(_continuous(values))
        elif attribute == "translation":
            values = space.vector_to_blender(values)
        else:
            values = space.scale_to_blender(values)
        if loop and len(values) > 1:
            values = values.copy()
            values[-1] = values[0]
        values = values.astype(np.float32)
        if len(values) > 1 and not (values != values[0]).any():
            values = values[:1]
        tracks.append(Track(bone, attribute, np.ascontiguousarray(values)))
    return Decoded(name, frames, loop, tracks, dropped)


def _root(bindings: list[dict], skeleton: Skeleton) -> dict[int, int]:
    """How the Clip's paths name bones: below the skeleton's root, or, when that names none of them,
    below the one bone that names the most (the Animator a Studio hand pose plays on)."""
    paths = {b["path"] for b in bindings if b["typeID"] == TRANSFORM}
    if paths & skeleton.by_hash.keys():
        return skeleton.by_hash
    best, hits = None, 0
    for names in skeleton.below().values():
        n = len(paths & names.keys())
        if n > hits:
            best, hits = names, n
    return best if best is not None else skeleton.by_hash


def _continuous(q: np.ndarray) -> np.ndarray:
    """Unit quaternions, each on the same side as the one before, the first with w ≥ 0."""
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    if q[0, 3] < 0:
        q = -q
    if len(q) > 1:
        flips = np.cumsum(np.einsum("ij,ij->i", q[1:], q[:-1]) < 0) % 2
        q[1:][flips == 1] *= -1
    return q


# --- the muscle clip's curves -----------------------------------------------------------------------

def evaluate(data: dict, times: np.ndarray) -> np.ndarray:
    """Every curve of a muscle clip (streamed, dense, constant) at `times`: samples × curves."""
    streamed = data["m_StreamedClip"]
    dense = data["m_DenseClip"]
    constant = np.asarray(data["m_ConstantClip"]["data"], dtype=np.float64)
    parts = [_streamed(np.asarray(streamed["data"], dtype=np.uint32), streamed["curveCount"], times),
             _dense(dense, times),
             np.broadcast_to(constant, (len(times), len(constant)))]
    return np.concatenate(parts, axis=1)


def read_streamed(words: np.ndarray) -> list[tuple[float, np.ndarray, np.ndarray]]:
    """The streamed clip's frames: (time, curve indices, n × 4 cubic coefficients a, b, c, d)."""
    as_float = words.view(np.float32)
    as_int = words.view(np.int32)
    frames, pos = [], 0
    while pos < len(words):
        time = float(as_float[pos])
        count = int(as_int[pos + 1])
        block = slice(pos + 2, pos + 2 + 5 * count)
        keys_i = as_int[block].reshape(count, 5)
        keys_f = as_float[block].reshape(count, 5)
        frames.append((time, keys_i[:, 0].astype(np.int64), keys_f[:, 1:].astype(np.float64)))
        pos += 2 + 5 * count
    return frames


def _streamed(words: np.ndarray, count: int, times: np.ndarray) -> np.ndarray:
    out = np.zeros((len(times), count))
    if count == 0:
        return out
    frames = read_streamed(words)[1:-1]   # the first and last frames are Unity's sentinels
    key_time, key_curve, key_coeff = [], [], []
    table = np.full((len(frames), count), -1, dtype=np.int64)
    k = 0
    for f, (time, curves, coeffs) in enumerate(frames):
        n = len(curves)
        table[f, curves] = np.arange(k, k + n)
        key_time.append(np.full(n, time))
        key_curve.append(curves)
        key_coeff.append(coeffs)
        k += n
    if k == 0:
        return out
    key_time = np.concatenate(key_time)
    key_coeff = np.concatenate(key_coeff)
    key_curve = np.concatenate(key_curve)
    table = np.maximum.accumulate(table, axis=0)   # each curve's last key at or before each frame
    first = np.full(count, -1, dtype=np.int64)
    for i in range(k - 1, -1, -1):
        first[key_curve[i]] = i
    frame_times = np.array([t for t, _, _ in frames])
    at = np.searchsorted(frame_times, times + KEY_EPSILON, side="right") - 1
    ids = np.where(at[:, None] >= 0, table[np.maximum(at, 0)], -1)
    ids = np.where(ids >= 0, ids, first[None, :])
    missing = ids < 0
    ids = np.maximum(ids, 0)
    a, b, c, d = (key_coeff[ids, j] for j in range(4))
    dt = times[:, None] - key_time[ids]
    dt = np.where(np.isfinite(dt), dt, 0.0)
    values = ((a * dt + b) * dt + c) * dt + d
    return np.where(missing, 0.0, values)


def _dense(dense: dict, times: np.ndarray) -> np.ndarray:
    n, frames = dense["m_CurveCount"], dense["m_FrameCount"]
    if n == 0:
        return np.zeros((len(times), 0))
    samples = np.asarray(dense["m_SampleArray"], dtype=np.float64).reshape(frames, n)
    x = (times - dense["m_BeginTime"]) * dense["m_SampleRate"]
    i0 = np.clip(np.floor(x).astype(np.int64), 0, frames - 1)
    i1 = np.minimum(i0 + 1, frames - 1)
    f = np.clip(x - i0, 0.0, 1.0)[:, None]
    return samples[i0] * (1 - f) + samples[i1] * f


def read_file(data: bytes, frames: int) -> dict[tuple[int, str], np.ndarray]:
    """A clip file's tracks as {(bone, attribute): samples × components}, read with numpy (the
    checker's bundle.clipfile reads the same layout one value at a time)."""
    (count,) = struct.unpack_from("<I", data, 0)
    entries = np.frombuffer(data, dtype=np.uint8, count=4 * count, offset=4).reshape(count, 4)
    values = np.frombuffer(data, dtype="<f4", offset=4 + 4 * count)
    names = ("translation", "rotation", "scale")
    out, at = {}, 0
    for bone_lo, bone_hi, attribute, animated in entries:
        width = 4 if attribute == 1 else 3
        samples = frames + 1 if animated else 1
        n = width * samples
        out[(int(bone_lo) | int(bone_hi) << 8, names[attribute])] = values[at:at + n].reshape(samples, width)
        at += n
    return out


def tracks_of(decoded: Decoded) -> dict[tuple[int, str], np.ndarray]:
    return {(t.bone, t.attribute): t.values for t in decoded.tracks}
