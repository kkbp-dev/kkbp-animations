"""The source armature KKBP's retarget reads (D9): one bone per game bone the Clip moves, named as the
game names it, standing at the bone's world rest pose, with no parents; its action keys each bone's
world transform at each frame, composed as Unity does (the contract's "Transforms").

Only the bones the Clip moves away from rest, and the bones below them, are made: a hand pose's Clip
moves only the fingers, so the retarget then keys only the finger controls.
"""

from __future__ import annotations

import bpy
from mathutils import Matrix, Quaternion, Vector

from ...bundle import pose

MOVED = 1e-4
BONE_LENGTH = 0.05


def _matrix(t, q, s) -> Matrix:
    return Matrix.LocRotScale(Vector(t), Quaternion(q), Vector(s))


def _worlds(bones, locals_) -> list:
    out = [None] * len(bones)
    for b in bones:
        local = _matrix(*locals_[b.index])
        out[b.index] = local if b.parent is None else out[b.parent] @ local
    return out


def moved_bones(bones, tracks) -> list[int]:
    """The bones a track moves from rest on any frame, and every bone below them, parents first."""
    rest = pose.rest_locals(bones)
    moved = set()
    for t in tracks:
        r = rest[t.bone][pose.ATTRIBUTE[t.attribute]]
        if any(max(abs(a - b) for a, b in zip(v, r)) > MOVED for v in t.values):
            moved.add(t.bone)
    keep = set(moved)
    for b in bones:   # parents come before children in the skeleton
        if b.parent is not None and b.parent in keep:
            keep.add(b.index)
    return [b.index for b in bones if b.index in keep]


def make(cb, clip_id: str, frames: list[int], name: str, collection) -> bpy.types.Object:
    """The source armature of a Clip, keyed at Blender frames 1, 2, ... for the Clip's `frames`."""
    tracks = cb.tracks(clip_id)
    bones = cb.bones
    keep = moved_bones(bones, tracks)
    rest = _worlds(bones, pose.rest_locals(bones))
    data = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    view_layer = bpy.context.view_layer
    was_active = view_layer.objects.active
    view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    for i in keep:
        eb = data.edit_bones.new(bones[i].name)
        eb.head, eb.tail = (0.0, 0.0, 0.0), (0.0, BONE_LENGTH, 0.0)
        m = rest[i].to_quaternion().to_matrix().to_4x4()
        m.translation = rest[i].translation
        eb.matrix = m
    bpy.ops.object.mode_set(mode="OBJECT")
    view_layer.objects.active = was_active

    action = bpy.data.actions.new(name)
    obj.animation_data_create()
    obj.animation_data.action = action
    samples = {i: [] for i in keep}
    for f in frames:
        world = _worlds(bones, pose.frame_locals(bones, tracks, f))
        for i in keep:
            # The bone's world turn as the retarget reads it (to_quaternion), its uneven scale left out:
            # decompose() would take a sheared matrix's rotation another way.
            w = world[i].to_quaternion().to_matrix().to_4x4()
            w.translation = world[i].translation
            loc, rot, _ = (data.bones[bones[i].name].matrix_local.inverted() @ w).decompose()
            samples[i].append((loc, rot))
    for i in keep:
        pb = obj.pose.bones[bones[i].name]
        pb.rotation_mode = "QUATERNION"
        for path, n, part in (("location", 3, 0), ("rotation_quaternion", 4, 1)):
            for axis in range(n):
                fc = action.fcurve_ensure_for_datablock(obj, f'pose.bones["{pb.name}"].{path}', index=axis)
                fc.keyframe_points.add(len(frames))
                co = []
                for k, s in enumerate(samples[i]):
                    co += [float(k + 1), s[part][axis]]
                fc.keyframe_points.foreach_set("co", co)
                fc.update()
    return obj
