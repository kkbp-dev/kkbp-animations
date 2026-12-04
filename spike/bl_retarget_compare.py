"""Spike, in Blender: retarget one Clip onto a KKBP Character's Rig two ways and compare.

A: KKBP's Import Animation fed the SB3Utility harness's FBX (import_animation).
B: KKBP's same retarget (_retarget, what D9 makes public) fed the decoded Clip, as a parentless
   source armature whose bones carry the Clip's world transforms (composed as Unity does).
Then each keyed control's world rotation (and the torso's location) is compared frame by frame.

    blender ... --python bl_retarget_compare.py -- SCENE.blend CLIP.json CLIP.fbx REPORT.json
"""
import importlib, json, math, sys
import addon_utils, bpy
from mathutils import Matrix, Quaternion, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
scene_path, clip_path, fbx_path, report_path = argv[:4]
bpy.ops.wm.open_mainfile(filepath=scene_path)
MODULE = "bl_ext.user_default.kkbp"
addon_utils.enable(MODULE, default_set=True)
kkbp = importlib.import_module(MODULE)
animation = importlib.import_module(f"{MODULE}.tools.animation")
editing = importlib.import_module(f"{MODULE}.editing")
character = importlib.import_module(f"{MODULE}.character")
rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE" and o.name.startswith("Rig "))
ch = character.Character.of(rig) if hasattr(character.Character, "of") else None
if ch is None:
    key = rig.get("kkbp_character") or next((v for k, v in rig.items() if "key" in k.lower()), None)
    ch = next(c for c in (character.Character(k) for k in {o.get("kkbp_key") for o in bpy.data.objects if o.get("kkbp_key")}) if c.rig == rig) if key is None else character.Character(key)

# A: the FBX through Import Animation
action_a = animation.import_animation(ch, fbx_path, log=print)
action_a.name = "A_fbx"
rig.animation_data.action = None

# B: the decoded Clip
data = json.load(open(clip_path))
C = Matrix(((-1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))); Ci = C.inverted()
rest = data["rest"]
order = sorted(rest, key=lambda p: p.count("/") if p else -1)


def local(t):
    x, y, z, w = t["rot"]
    return Matrix.LocRotScale(Vector(t["pos"]), Quaternion((w, x, y, z)).normalized(), Vector(t["scl"]))


def world(frame):
    out = {}
    for p in order:
        m = local({**rest[p], **frame.get(p, {})})
        par = rest[p]["parent"]
        out[p] = out[par] @ m if par is not None else m
    res = {}
    for p, m in out.items():
        b = C @ m @ Ci
        loc, rot, _ = b.decompose()
        res[rest[p]["name"]] = Matrix.LocRotScale(loc, rot, None)
    return res


rest_w = world({})
arm = bpy.data.armatures.new("decoded")
src = bpy.data.objects.new("decoded", arm)
bpy.context.scene.collection.objects.link(src)
bpy.context.view_layer.objects.active = src
bpy.ops.object.mode_set(mode="EDIT")
for name, m in rest_w.items():
    eb = arm.edit_bones.new(name)
    eb.head, eb.tail = (0, 0, 0), (0, 0.05, 0)
    eb.matrix = m
bpy.ops.object.mode_set(mode="OBJECT")
src.animation_data_create()
act = bpy.data.actions.new("decoded")
src.animation_data.action = act
for i, fr in enumerate(data["frames"]):
    w = world(fr)
    for name, m in w.items():
        pb = src.pose.bones[name]
        pb.rotation_mode = "QUATERNION"
        pb.matrix_basis = src.data.bones[name].matrix_local.inverted() @ m
        pb.keyframe_insert("location", frame=i + 1)
        pb.keyframe_insert("rotation_quaternion", frame=i + 1)
mapping = animation.pairs(ch.bundle().skeleton, src, rig)
print(len(mapping), "rig controls follow the decoded Clip")
with animation._meshes_set_aside(ch):
    action_b, slow = animation._retarget(rig, src, mapping, "B_decoded", True)

# Compare: each control's world matrix with action A and with action B
controls = [t for _, t in mapping]
scene = bpy.context.scene
start, end = (int(round(f)) for f in action_a.frame_range)
poses = {}
for name, action in (("A", action_a), ("B", action_b)):
    rig.animation_data.action = action
    for f in range(start, end + 1):
        scene.frame_set(f)
        for t in controls:
            poses[(name, f, t)] = (rig.matrix_world @ rig.pose.bones[t].matrix).copy()
worst, mid = {}, (start + end) // 2
height = (rig.matrix_world @ rig.pose.bones["torso"].matrix).translation.z
for f in range(start, end + 1):
    for t in controls:
        a, b = poses[("A", f, t)], poses[("B", f, t)]
        ang = a.to_quaternion().rotation_difference(b.to_quaternion()).angle
        ang = math.degrees(min(ang, 2 * math.pi - ang))
        d = (a.translation - b.translation).length
        w = worst.setdefault(t, [0, 0, 0])
        w[0] = max(w[0], ang); w[1] = max(w[1], d)
        if f == mid:
            w[2] = ang
rep = {"controls": len(controls), "frames": [start, end], "torso_height_m": height,
       "max_rot_deg": max(v[0] for v in worst.values()), "max_head_pos_m": max(v[1] for v in worst.values()),
       "middle_frame_max_rot_deg": max(v[2] for v in worst.values()),
       "worst": sorted(((t, round(v[0], 3), round(v[1], 4), round(v[2], 3)) for t, v in worst.items()), key=lambda x: -x[1])[:15],
       "slow_frames": slow, "all": {t: [round(v[0], 4), round(v[1], 5)] for t, v in worst.items()}}
hand = ("wrist", "Finger", "Thumb")
body = {t: v for t, v in worst.items() if not any(h in t for h in hand)}
rep["body_max_rot_deg"] = max(v[0] for v in body.values())
rep["body_worst"] = sorted(((t, round(v[0], 3), round(v[1], 4)) for t, v in body.items()), key=lambda x: -x[1])[:8]
json.dump(rep, open(report_path, "w"), indent=1)
print(json.dumps(rep, indent=1))
bpy.ops.wm.save_as_mainfile(filepath=report_path.replace(".json", ".blend"))
