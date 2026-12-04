"""Spike, in Blender: compare each bone's LOCAL change from rest, decoded vs the harness's FBX.

Each local delta (rest_local^-1 @ pose_local) is expressed in the world frame of the bone's rest, so
the two files' bone orientations drop out; rotations are compared as quaternions, positions as the
local offset's change, scaled. Grouped by the encoding of the bone's own rotation curves.
    blender ... --python bl_compare_local.py -- CLIP.json CLIP.fbx
"""
import json, math, sys, importlib
import addon_utils, bpy
from mathutils import Matrix, Quaternion, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
data = json.load(open(argv[0]))
bpy.ops.wm.read_homefile(use_empty=True)
addon_utils.enable("bl_ext.user_default.kkbp", default_set=True)
compat = importlib.import_module("bl_ext.user_default.kkbp.compat")
src = next(o for o in compat.import_fbx(argv[1], 96) if o.type == "ARMATURE")
start, end = (int(round(f)) for f in src.animation_data.action.frame_range)
C = Matrix(((-1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))); Ci = C.inverted()
rest = data["rest"]
order = sorted(rest, key=lambda p: p.count("/") if p else -1)


def local(t):
    x, y, z, w = t["rot"]
    return Matrix.LocRotScale(Vector(t["pos"]), Quaternion((w, x, y, z)).normalized(), Vector(t["scl"]))


rest_l = {p: local(rest[p]) for p in rest}
rest_w = {}
for p in order:
    par = rest[p]["parent"]
    rest_w[p] = rest_w[par] @ rest_l[p] if par is not None else rest_l[p]
scale = 96 * 0.01  # FBX_SCALE, from cm


def frame_of(i):
    return {p: local({**rest[p], **data["frames"][i].get(p, {})}) for p in data["frames"][i]}


worst = {}
keyframes = set(data["keytimes"])
for i, f in enumerate(range(start, end + 1)):
    bpy.context.scene.frame_set(f)
    fr = frame_of(i)
    for p, pl in fr.items():
        name = rest[p]["name"]
        if rest[p]["parent"] is None or name not in src.pose.bones:
            continue
        pb, b = src.pose.bones[name], src.data.bones[name]
        loc_f = pb.parent.matrix.inverted() @ pb.matrix
        rl_f = b.parent.matrix_local.inverted() @ b.matrix_local
        Wf = (src.matrix_world @ b.matrix_local).to_quaternion()
        Df = Wf @ (rl_f.inverted() @ loc_f).to_quaternion() @ Wf.inverted()
        Wd = (C @ rest_w[p] @ Ci).to_quaternion()
        Dd_u = (rest_l[p].to_quaternion().inverted() @ pl.to_quaternion())
        Dd = Wd @ (C @ Dd_u.to_matrix().to_4x4() @ Ci).to_quaternion() @ Wd.inverted()
        a = Df.rotation_difference(Dd).angle
        a = math.degrees(min(a, 2 * math.pi - a))
        # position: the local offset in the parent's rest world frame
        pf = (src.matrix_world @ b.parent.matrix_local).to_3x3() @ (loc_f.translation - rl_f.translation)
        pd = (C @ rest_w[rest[p]["parent"]] @ Ci).to_3x3() @ (C.to_3x3() @ (pl.translation - rest_l[p].translation)) * scale
        dp = (pf - pd).length / scale
        w = worst.setdefault(name, [0, 0, 0, p])
        w[0] = max(w[0], a); w[1] = max(w[1], dp)
        if i in data['bone_keys'].get(p, keyframes):
            w[2] = max(w[2], a)
groups = {}
for name, (a, dp, ak, p) in worst.items():
    if name.startswith("cf_pv_"):
        g = "cf_pv_ (IK pivots)"
    else:
        g = "/".join(data["kinds"].get(p, {}).get("rot", ["-"]))
    groups.setdefault(g, []).append((name, a, dp, ak))
for g, items in sorted(groups.items()):
    wa = max(items, key=lambda x: x[1]); wp = max(items, key=lambda x: x[2])
    print(f"rot {g}: {len(items)} bones; max rot {wa[1]:.4f} deg ({wa[0]}), at key times {max(x[3] for x in items):.4f}; max pos {wp[2]:.6f} ({wp[0]})")
def nonuniform(p):
    return any(fr.get(p, {}).get("scl") and max(fr[p]["scl"]) - min(fr[p]["scl"]) > 1e-4 for fr in data["frames"])
st = sorted(groups.get("streamed", []), key=lambda x: -x[1])
print("streamed top", [(n, round(a, 4), round(ak, 4), nonuniform(worst[n][3])) for n, a, dp, ak in st[:6]])
clean = [x for x in st if not nonuniform(worst[x[0]][3])]
print("streamed without own non-uniform scale: max rot", round(max(x[1] for x in clean), 4), "at key times", round(max(x[3] for x in clean), 5))
