"""In Blender: compare a decoded Clip with the SB3Utility harness's FBX of it (D25, kk-spike.md 1).

Each bone's local change from rest is put in the world frame of the bone's rest, so the two files' bone
orientations drop out, and the rotations are compared frame by frame. The decoded side is already in
Blender's space. The IK pivots (cf_pv_*) are left out: SB3Utility leaves them unanimated (ADR 0007).

    blender --background --factory-startup --python compare_harness.py -- CLIP.json CLIP.fbx REPORT.json
"""

import json
import math
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
data = json.load(open(argv[0], encoding="utf-8"))
bpy.ops.wm.read_homefile(use_empty=True)
bpy.ops.import_scene.fbx(filepath=argv[1], automatic_bone_orientation=False)   # rotations only: no scale needed
src = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
start, end = (int(round(f)) for f in src.animation_data.action.frame_range)
bones = data["bones"]


def local(t, r, s):
    return Matrix.LocRotScale(Vector(t), Quaternion(r).normalized(), Vector(s))


rest_l = [local(b["translation"], b["rotation"], b["scale"]) for b in bones]
rest_w = []
for i, b in enumerate(bones):
    rest_w.append(rest_w[b["parent"]] @ rest_l[i] if b["parent"] is not None else rest_l[i])
keys = {}
for fc in src.animation_data.action.fcurves if hasattr(src.animation_data.action, "fcurves") else []:
    if "rotation" in fc.data_path and '"' in fc.data_path:
        keys.setdefault(fc.data_path.split('"')[1], set()).update(int(round(k.co.x)) for k in fc.keyframe_points)
if not keys:   # Blender 5's layered actions: the channelbag's curves
    for layer in src.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    if "rotation" in fc.data_path and '"' in fc.data_path:
                        keys.setdefault(fc.data_path.split('"')[1], set()).update(int(round(k.co.x)) for k in fc.keyframe_points)
worst, at_keys = {}, {}
for i, f in enumerate(range(start, min(end, start + data["frames"]) + 1)):
    bpy.context.scene.frame_set(f)
    for bi, track in data["rotations"].items():
        b = bones[int(bi)]
        name = b["name"]
        if b["parent"] is None or name.startswith("cf_pv_") or name not in src.pose.bones:
            continue
        q = track[min(i, len(track) - 1)]
        pb, eb = src.pose.bones[name], src.data.bones[name]
        loc_f = pb.parent.matrix.inverted() @ pb.matrix
        rl_f = eb.parent.matrix_local.inverted() @ eb.matrix_local
        wf = (src.matrix_world @ eb.matrix_local).to_quaternion()
        df = wf @ (rl_f.inverted() @ loc_f).to_quaternion() @ wf.inverted()
        wd = rest_w[int(bi)].to_quaternion()
        dd = wd @ (rest_l[int(bi)].to_quaternion().inverted() @ Quaternion(q)) @ wd.inverted()
        a = df.rotation_difference(dd).angle
        deg = math.degrees(min(a, 2 * math.pi - a))
        worst[name] = max(worst.get(name, 0.0), deg)
        if f in keys.get(name, ()):
            at_keys[name] = max(at_keys.get(name, 0.0), deg)
json.dump({"bones": worst, "at_keys": at_keys}, open(argv[2], "w", encoding="utf-8"), indent=1)
