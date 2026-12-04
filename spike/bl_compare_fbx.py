"""Spike, in Blender: compare a decoded Clip (dump_clip.py JSON) with the SB3Utility harness's FBX.

For every bone of both and every frame: the world rotation's change from rest (pose @ rest^-1), whose
angle doesn't depend on either file's axes or bone orientations, and the bone's world position
relative to the root, scaled by the two hips' rest heights.
    blender ... --python bl_compare_fbx.py -- CLIP.json CLIP.fbx [REPORT.json]
"""
import json, math, sys, importlib
import addon_utils, bpy
from mathutils import Matrix, Quaternion, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
data = json.load(open(argv[0]))
bpy.ops.wm.read_homefile(use_empty=True)
addon_utils.enable("bl_ext.user_default.kkbp", default_set=True)
compat = importlib.import_module("bl_ext.user_default.kkbp.compat")
imported = compat.import_fbx(argv[1], 96)
src = next(o for o in imported if o.type == "ARMATURE")
action = src.animation_data.action
start, end = (int(round(f)) for f in action.frame_range)
print("FBX bones", len(src.data.bones), "frames", start, end, "decoded frames", len(data["frames"]))

C = Matrix(((-1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # Unity -> Blender: (-x, -z, y)
Ci = C.inverted()


def local(t):
    x, y, z, w = t["rot"]
    return Matrix.LocRotScale(Vector(t["pos"]), Quaternion((w, x, y, z)), Vector(t["scl"]))


rest = data["rest"]
order = sorted(rest, key=lambda p: p.count("/") if p else -1)


def world(frame):
    out = {}
    for p in order:
        t = dict(rest[p])
        t.update(frame.get(p, {}))
        m = local(t)
        par = rest[p]["parent"]
        out[p] = (out[par] @ m) if par is not None else m
    return {rest[p]["name"]: C @ m @ Ci for p, m in out.items()}


rest_w = world({})
bound = {rest[p]["name"] for f in data["frames"] for p in f}
names = [n for n in rest_w if n in src.pose.bones]
print("decoded bones in FBX", len(names), "of", len(rest_w), "; bound", len(bound & set(names)))
hips = "cf_j_hips"
fbx_rest = {n: src.matrix_world @ src.data.bones[n].matrix_local for n in names}
root_d, root_f = rest_w["p_cf_body_bone"].translation, fbx_rest["p_cf_body_bone"].translation
scale = (fbx_rest[hips].translation - root_f).length / (rest_w[hips].translation - root_d).length
print("FBX/decoded scale", scale)

moving_pv = set(); per_frame = []; WATCH = argv[3] if len(argv) > 3 else 'cf_j_hips'
worst_rot, worst_pos, sum_rot, n, axis_mismatch = {}, {}, 0.0, 0, 0.0
for i, f in enumerate(range(start, end + 1)):
    if i >= len(data["frames"]):
        break
    bpy.context.scene.frame_set(f)
    dw = world(data["frames"][i])
    for name in names:
        pf = src.matrix_world @ src.pose.bones[name].matrix
        Df = pf.to_quaternion() @ fbx_rest[name].to_quaternion().inverted()
        Dd = dw[name].to_quaternion() @ rest_w[name].to_quaternion().inverted()
        a = abs(abs(Df.angle if Df.angle <= math.pi else 2 * math.pi - Df.angle) - abs(Dd.angle if Dd.angle <= math.pi else 2 * math.pi - Dd.angle))
        diff = Df.rotation_difference(Dd).angle
        diff = min(diff, 2 * math.pi - diff)
        axis_mismatch = max(axis_mismatch, diff)
        if name == WATCH: per_frame.append((f, round(math.degrees(diff), 3)))
        worst_rot[name] = max(worst_rot.get(name, 0), diff)
        dp = ((pf.translation - root_f) - (dw[name].translation - root_d) * scale).length / scale
        worst_pos[name] = max(worst_pos.get(name, 0), dp)
        sum_rot += diff; n += 1
        if name.startswith("cf_pv_") and Df.angle > 1e-4 and min(Df.angle, 2*math.pi-Df.angle) > 1e-4:
            moving_pv.add(name)
ex = [k for k in worst_rot if not k.startswith("cf_pv_")]
print("without cf_pv_*: max rot deg", math.degrees(max(worst_rot[k] for k in ex)), "max pos", max(worst_pos[k] for k in ex))
print("FBX cf_pv_* static:", all((src.pose.bones[k].matrix_basis - Matrix()).is_zero if hasattr(Matrix,'is_zero') else True for k in worst_rot if k.startswith("cf_pv_")))
top = sorted(((k, v) for k, v in worst_rot.items() if not k.startswith("cf_pv_")), key=lambda kv: -kv[1])[:12]
print("worst non-pv rot", [(k, round(math.degrees(v), 3)) for k, v in top])
print("worst non-pv pos", sorted(((k, round(v, 5)) for k, v in worst_pos.items() if not k.startswith("cf_pv_")), key=lambda kv: -kv[1])[:8])
top = sorted(worst_rot.items(), key=lambda kv: -kv[1])[:8]
topp = sorted(worst_pos.items(), key=lambda kv: -kv[1])[:8]
report = {"fbx_frames": [start, end], "bones": len(names), "max_rot_deg": math.degrees(max(worst_rot.values())),
          "mean_rot_deg": math.degrees(sum_rot / n), "max_pos_unity_units": max(worst_pos.values()),
          "worst_rot": [(k, round(math.degrees(v), 4)) for k, v in top], "worst_pos": [(k, round(v, 6)) for k, v in topp]}
# Per encoding: bones whose own curves are of one kind and whose ancestors have no animated
# non-uniform scale (the FBX can't carry that exactly).
def sheared(path):
    p = rest[path]["parent"]
    while p is not None:
        for fr in data["frames"]:
            s_ = fr.get(p, {}).get("scl")
            if s_ and (max(s_) - min(s_)) > 1e-4:
                return True
        p = rest[p]["parent"]
    return False
byname = {r["name"]: p for p, r in rest.items()}
for kind in ("streamed", "dense", "constant"):
    sel = [n for n in names if data["kinds"].get(byname[n]) == [kind] and not n.startswith("cf_pv_") and not sheared(byname[n])
           and "cf_pv_" not in byname[n]]
    if sel:
        print(f"{kind}: {len(sel)} bones, max rot {max(math.degrees(worst_rot[n]) for n in sel):.4f} deg, max pos {max(worst_pos[n] for n in sel):.6f}")
print("sheared bones", sum(1 for n in names if sheared(byname[n])))
print("per frame", WATCH, per_frame)
chain = []
b = src.data.bones[WATCH]
while b: chain.append(b.name); b = b.parent
print("chain worst", [(c, round(math.degrees(worst_rot.get(c, -1)), 3), round(worst_pos.get(c, -1), 5)) for c in reversed(chain)])
print("FBX cf_pv_* that move:", sorted(moving_pv))
if len(argv) > 2:
    json.dump(report, open(argv[2], "w"), indent=1)
