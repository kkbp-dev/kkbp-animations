"""Spike: a pure-Python decoder for KK's Generic Mecanim AnimationClips, on UnityPy.

Ported from AssetStudio's AnimationClipConverter and StreamedClip (MIT, Perfare): the muscle clip's
curves are numbered streamed first, then dense, then constant, and each GenericBinding takes as many
curves as its attribute has components (position 3, rotation 4, scale 3, euler 3, else 1).
Everything here is in Unity's space; nothing converts axes.
"""
from __future__ import annotations

import math
import struct
import zlib
from dataclasses import dataclass, field

import UnityPy

FPS = 30.0
DIMS = {1: 3, 2: 4, 3: 3, 4: 3}
ATTR = {1: "pos", 2: "rot", 3: "scl", 4: "euler"}


@dataclass
class Key:
    time: float
    coeff: tuple  # a, b, c, d: value(t) = ((a*dt + b)*dt + c)*dt + d


def read_streamed(data_u32):
    """[(time, [(curve index, coeff)])] from the streamed clip's uint array."""
    buf = struct.pack(f"<{len(data_u32)}I", *data_u32)
    frames, pos = [], 0
    while pos < len(buf):
        time, n = struct.unpack_from("<fi", buf, pos)
        pos += 8
        keys = []
        for _ in range(n):
            idx, *coeff = struct.unpack_from("<i4f", buf, pos)
            pos += 20
            keys.append((idx, tuple(coeff)))
        frames.append((time, keys))
    return frames


@dataclass
class Curve:
    kind: str  # streamed, dense, constant
    keys: list = field(default_factory=list)  # streamed: Key; dense: values per frame; constant: [value]
    begin: float = 0.0
    rate: float = FPS

    def at(self, t):
        if self.kind == "constant":
            return self.keys[0]
        if self.kind == "dense":
            i = (t - self.begin) * self.rate
            i0 = max(0, min(len(self.keys) - 1, int(math.floor(i))))
            i1 = min(len(self.keys) - 1, i0 + 1)
            f = i - i0
            return self.keys[i0] * (1 - f) + self.keys[i1] * f if i1 != i0 else self.keys[i0]
        key = self.keys[0]
        for k in self.keys:
            if k.time <= t + 1e-6:
                key = k
            else:
                break
        a, b, c, d = key.coeff
        dt = t - key.time
        if not math.isfinite(dt):
            return d
        return ((a * dt + b) * dt + c) * dt + d


@dataclass
class Clip:
    name: str
    length: float
    loop: bool
    curves: dict  # (path hash, attribute) -> [Curve per component]
    counts: dict  # encoding -> curve count

    @property
    def frames(self):
        return int(round(self.length * FPS))

    def sample(self, t):
        """{(hash, attr): tuple of component values} at time t."""
        return {k: tuple(c.at(t) for c in comps) for k, comps in self.curves.items()}


def decode(clip_obj) -> Clip:
    mc = clip_obj.m_MuscleClip
    c = mc.m_Clip.data
    s, d, k = c.m_StreamedClip, c.m_DenseClip, c.m_ConstantClip
    curves = []
    n_streamed = s.curveCount
    streamed = [Curve("streamed") for _ in range(n_streamed)]
    frames = read_streamed(s.data)
    # AssetStudio skips the first and last frames: they are Unity's sentinels.
    for time, keys in frames[1:-1]:
        for idx, coeff in keys:
            streamed[idx].keys.append(Key(time, coeff))
    curves += streamed
    nd = d.m_CurveCount
    arr = d.m_SampleArray
    for ci in range(nd):
        curves.append(Curve("dense", [arr[f * nd + ci] for f in range(d.m_FrameCount)], d.m_BeginTime, d.m_SampleRate))
    curves += [Curve("constant", [v]) for v in k.data]
    bound = {}
    i = 0
    for b in clip_obj.m_ClipBindingConstant.genericBindings:
        n = DIMS.get(b.attribute, 1) if b.typeID == 4 else 1
        bound[(b.path, b.attribute if b.typeID == 4 else ("custom", b.typeID, b.attribute))] = curves[i:i + n]
        i += n
    assert i == len(curves), (i, len(curves))
    return Clip(clip_obj.m_Name, mc.m_StopTime - mc.m_StartTime, bool(mc.m_LoopTime), bound,
                {"streamed": n_streamed, "dense": nd, "constant": len(k.data)})


def find_clips(path, names=None):
    env = UnityPy.load(str(path))
    out = {}
    for obj in env.objects:
        if obj.type.name == "AnimationClip":
            clip = obj.read()
            if names is None or clip.m_Name in names:
                out[clip.m_Name] = clip
    return out


@dataclass
class Bone:
    name: str
    path: str
    parent: str | None
    pos: tuple
    rot: tuple  # x, y, z, w
    scl: tuple


def skeleton(path, root="p_cf_body_bone"):
    """{path: Bone} of the root GameObject's Transform tree, paths relative to the root, plus the
    Avatar TOS {hash: path} of the Animator on it."""
    env = UnityPy.load(str(path))
    gos = {o.path_id: o for o in env.objects if o.type.name == "GameObject"}
    rootgo = next(o.read() for o in gos.values() if o.read().m_Name == root)
    tos = {}
    for o in env.objects:
        if o.type.name == "Animator":
            a = o.read()
            if a.m_GameObject.read().m_Name == root and a.m_Avatar:
                tos = dict(a.m_Avatar.read().m_TOS)
    tr = next(c.read() for c in (x.component if hasattr(x, "component") else x[1] for x in rootgo.m_Component) if c.type.name == "Transform")
    bones = {}

    def walk(t, path, parent):
        name = t.m_GameObject.read().m_Name
        p, r, s = t.m_LocalPosition, t.m_LocalRotation, t.m_LocalScale
        bones[path] = Bone(name, path, parent, (p.x, p.y, p.z), (r.x, r.y, r.z, r.w), (s.x, s.y, s.z))
        for ch in t.m_Children:
            ct = ch.read()
            cn = ct.m_GameObject.read().m_Name
            walk(ct, f"{path}/{cn}" if path else cn, path)

    walk(tr, "", None)
    return bones, tos


def crc(path):
    return zlib.crc32(path.encode())
