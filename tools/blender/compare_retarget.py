"""In Blender: the Builder's retarget against KKBP's Import Animation (D25). For each Clip, KKBP imports the
SB3Utility harness's FBX of it (no arm stretch), and the Builder puts the decoded Clip on the same rig;
every control both key is compared as a world rotation. As tools/harness_compare.py does, a control is
judged at the frames where the FBX has a key on its own bone: between keys
Blender interpolates the FBX its own way, and the decoder follows Unity's curve (kk-spike.md, point 1).

    blender --background --factory-startup --python compare_retarget.py -- REPORT.json PILLOW_WHEEL BUNDLE HARNESS CLIP...
"""

import importlib
import json
import math
import sys
from pathlib import Path

import addon_utils
import bpy

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "extension"))
MODULE = "bl_ext.user_default.kkbp"
argv = sys.argv[sys.argv.index("--") + 1:]
report, wheel, bundle, harness, names = Path(argv[0]), argv[1], Path(argv[2]), Path(argv[3]), argv[4:]
bpy.ops.wm.read_homefile(use_empty=True)
addon_utils.enable(MODULE, default_set=True)
pillow = importlib.import_module(f"{MODULE}.pillow")
if not pillow.available():
    pillow.use_wheel(wheel)
    pillow.install_from_manifest()
kkbp = importlib.import_module(MODULE)
animation = importlib.import_module(f"{MODULE}.tools.animation")   # Import Animation itself, the reference

from kkbp_animations.builder.blender import source  # noqa: E402
from kkbp_animations.bundle import pose as bpose  # noqa: E402
from kkbp_animations.bundle.reader import ClipBundle  # noqa: E402
from mathutils import Matrix, Quaternion  # noqa: E402

HANDS = ("Finger", "Thumb", "wrist")
cb = ClipBundle(bundle, checked=False)
by_name = {}   # a Clip by its first origin's name, the first in the bundle's order, as tools/harness_compare.py picks it
for c in cb.clips.values():
    by_name.setdefault(c["origins"][0]["name"], c["id"])
compat = importlib.import_module(f"{MODULE}.compat")
out = {"blender": bpy.app.version_string, "clips": {}}


def poses(rig, action, frames):
    rig.animation_data.action = action
    if action.slots:
        rig.animation_data.action_slot = action.slots[0]
    got = {}
    for f in frames:
        bpy.context.scene.frame_set(f)
        got[f] = {pb.name: (rig.matrix_world @ pb.matrix).to_quaternion() for pb in rig.pose.bones}
    return got


def keyed(action):
    names = set()
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                names |= {fc.data_path.split('"')[1] for fc in bag.fcurves if '"' in fc.data_path and "rotation" in fc.data_path}
    return names


sexes = {cb.clips[by_name[n]]["sex"] for n in names}
chars = {}
for sex in sorted(sexes):
    r = kkbp.api.import_bundle(str(bundle / "characters" / sex))
    chars[sex] = kkbp.api.Character(r.character_key)
for name in names:
    clip = by_name[name]
    ch = chars[cb.clips[clip]["sex"]]
    rig = ch.rig
    for other in chars.values():
        for o in other.parts():
            o.hide_viewport = other is not ch and o.type != "ARMATURE"
    fbx = str(harness / f"{name}.fbx")
    imported = compat.import_fbx(fbx, animation.FBX_SCALE)
    arm = next(o for o in imported if o.type == "ARMATURE")
    keys = {}
    for layer in arm.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    if '"' in fc.data_path and "rotation" in fc.data_path:
                        keys.setdefault(fc.data_path.split('"')[1], set()).update(int(round(k.co.x)) for k in fc.keyframe_points)
    at_keys = {}
    for s, t in animation.pairs(ch.bundle().skeleton, arm, rig):
        at_keys[t] = keys.get(s, set())
    compat.remove_imported(imported)
    ref = animation.import_animation(ch, fbx, stretch_arms=False, log=lambda m: None)
    record = cb.clips[clip]
    src = source.make(cb, clip, list(range(record["frames"] + 1)), "compare source", bpy.context.scene.collection)
    mine = kkbp.api.retarget(ch, src, name=f"{name} builder", stretch_arms=False)
    mapping = animation.pairs(ch.bundle().skeleton, src, rig)
    bpy.data.objects.remove(src)
    a_start, a_end = (int(round(x)) for x in ref.frame_range)
    frames = list(range(max(1, a_start), min(a_end, record["frames"] + 1) + 1))
    controls = sorted(keyed(ref) & keyed(mine))
    pa, pb = poses(rig, ref, frames), poses(rig, mine, frames)
    worst = {"body": (0.0, ""), "hands": (0.0, ""), "body_between_keys": (0.0, ""), "hands_between_keys": (0.0, "")}
    judged = 0
    for f in frames:
        for c in controls:
            angle = math.degrees(pa[f][c].rotation_difference(pb[f][c]).angle)
            angle = min(angle, 360 - angle)
            part = "hands" if any(h in c for h in HANDS) else "body"
            if f in at_keys.get(c, set()):
                judged += 1
            else:
                part += "_between_keys"
            if angle > worst[part][0]:
                worst[part] = (round(angle, 3), f"{c} at frame {f}")
    # The Builder against the Clip itself: each control's world turn from rest is its game bone's, computed
    # here in plain Python from the Clip Bundle (bundle.pose), apart from the Builder's source armature.
    def m4(m):
        return Matrix([row for row in m])
    tracks = cb.tracks(clip)
    rest_w = bpose.worlds(cb.bones, bpose.rest_locals(cb.bones), [cb.bone_index[s] for s, _ in mapping])
    exact = (0.0, "")
    rig.animation_data.action = mine
    if mine.slots:
        rig.animation_data.action_slot = mine.slots[0]
    for f in frames:
        bpy.context.scene.frame_set(f)
        w = bpose.worlds(cb.bones, bpose.frame_locals(cb.bones, tracks, f - 1), [cb.bone_index[s] for s, _ in mapping])
        for s, c in mapping:
            i = cb.bone_index[s]
            turn = m4(w[i]).to_quaternion() @ m4(rest_w[i]).to_quaternion().inverted()
            want = turn @ (rig.matrix_world @ rig.data.bones[c].matrix_local).to_quaternion()
            got = (rig.matrix_world @ rig.pose.bones[c].matrix).to_quaternion()
            angle = math.degrees(want.rotation_difference(got).angle)
            angle = min(angle, 360 - angle)
            if angle > exact[0]:
                exact = (round(angle, 4), f"{c} at frame {f}")
    out["clips"][name] = {"frames": len(frames), "controls": len(controls), "judged": judged, **worst, "against_clip": exact}
report.write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps(out, indent=1))
