"""In Blender: Apply's checks (D25, Phase 5), for tools/apply_check.py.

    blender --background --factory-startup --python apply_check.py -- REPORT.json PILLOW_WHEEL ARGS.json

ARGS.json: {"mode": "hips" | "check", "targets": [{"name", "bundle", "sex"}], "library": DIR,
"clips": GOLDEN_BUNDLE_FOLDER, "kinds": [...], "assets": [names] | null, "limit": N | null,
"fps": [24, 25, 60], "fbx": {clip name: path}}

- hips: for each target, KKBP's hips joint, the Rig's copy of the game's hips bone and the card's height.
- check: for each target and each asset of its sex, Apply's action against the truth: the Clip as the
  game blends it at the character's height (each bone's local translation and scale mixed by weight,
  rotations mixed the short way, members timed by their share of their length), put on the same character
  by KKBP's retarget. Every control's world turn and the hips joint's place are compared on every frame.
  Resampling is checked by applying again at other frame rates, against the 30 fps action's curves.
  KKBP's Import Animation fed the old harness's FBX is compared too, and only reported (D25).
"""

import importlib
import json
import math
import sys
import time
import traceback
from pathlib import Path

import addon_utils
import bpy
from mathutils import Vector

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "extension"))
MODULE = "bl_ext.user_default.kkbp"

argv = sys.argv[sys.argv.index("--") + 1:]
report_path, wheel, args = Path(argv[0]), argv[1], json.loads(Path(argv[2]).read_text(encoding="utf-8"))
addon_utils.enable(MODULE, default_set=True)
pillow = importlib.import_module(f"{MODULE}.pillow")
if not pillow.available():
    pillow.use_wheel(wheel)
    pillow.install_from_manifest()

import kkbp_animations  # noqa: E402
from kkbp_animations import kkbp  # noqa: E402
from kkbp_animations.apply import fit  # noqa: E402
from kkbp_animations.apply.blender import apply as applying  # noqa: E402
from kkbp_animations.builder import shapes  # noqa: E402
from kkbp_animations.builder.blender import source  # noqa: E402
from kkbp_animations.builder.games import SKELETONS  # noqa: E402
from kkbp_animations.bundle import pose  # noqa: E402
from kkbp_animations.bundle.reader import ClipBundle  # noqa: E402

API = kkbp.api()


# --- characters ------------------------------------------------------------------------------------

def import_target(t):
    result = API.import_bundle(t["bundle"])
    if not result.ok:
        raise RuntimeError(f"{t['name']}: {result.failed_step}: {result.error}")
    ch = API.Character(result.character_key)
    for o in ch.parts():
        if o.parent is None:
            o.location = (0.0, 0.0, 0.0)
    if t.get("gone"):
        Path(t["bundle"]).rename(t["bundle"] + ".moved")
    return ch


def show_only(ch, chars):
    """Only `ch` in the view layer, its meshes disabled in viewports: the checks pose only its Rig, and
    every frame would otherwise deform all its meshes again (KKBP's retarget sets them aside too)."""
    layer = bpy.context.view_layer
    for other in chars:
        lc = _layer(layer.layer_collection, other.collection)
        if lc is not None:
            lc.exclude = other != ch
    for o in ch.parts():
        if o.type == "MESH":
            o.hide_viewport = True
    layer.update()


def _layer(lc, collection):
    if lc.collection == collection:
        return lc
    for child in lc.children:
        found = _layer(child, collection)
        if found is not None:
            return found
    return None


# --- the truth: the game's blend, retargeted -------------------------------------------------------

def locals_at(cb, bones, tracks, frames, t):
    """Every bone's local [translation, rotation, scale] at time `t` (Clip frames, may be fractional)."""
    lo = max(0, min(frames, math.floor(t + 1e-9)))
    hi = min(frames, lo + 1)
    share = max(0.0, t - lo)
    a = pose.frame_locals(bones, tracks, lo)
    if share < 1e-9 or hi == lo:
        return a
    b = pose.frame_locals(bones, tracks, hi)
    return [[fit.v_blend([x[0], y[0]], [1 - share, share]), fit.q_blend([x[1], y[1]], [1 - share, share]),
             fit.v_blend([x[2], y[2]], [1 - share, share])] for x, y in zip(a, b)]


def hand_shape_truth(cb, ch, data, name):
    """A game Hand Shape's hand, as builder.shapes works it out, put on the character by KKBP's retarget."""
    shape = data["shape"]
    sk = SKELETONS[cb.game]
    locals_, keep = shapes.hand_locals(cb.bones, cb.bone_index, sk, cb.tracks(data["clip"]), shape["frame"],
                                       shapes.side_index(shape["from"]), shapes.side_index(data["hand"]))
    src = source.make_from_locals(cb.bones, [locals_], keep, name, bpy.context.scene.collection)
    truth = API.retarget(ch, src, name=name, stretch_arms=False)
    remove_object(src)
    return truth


def blended_source(cb, members, weights, times, name):
    """A source armature (as builder/blender/source.make) keyed at frames 1, 2, ... with the game's blend
    of `members` (clip ids) by `weights`, each member at its own time from `times` (one list per key)."""
    bones = cb.bones
    used = [(cid, w) for cid, w in zip(members, weights) if w > 0]
    tracks = {cid: cb.tracks(cid) for cid, _ in used}
    keep = sorted(set().union(*(source.moved_bones(bones, tracks[cid]) for cid, _ in used)))
    tracked = {tr.bone for cid, _ in used for tr in tracks[cid]}
    obj = _armature(bones, keep, name)   # every bone any member moves
    action = bpy.data.actions.new(name)
    obj.animation_data_create()
    obj.animation_data.action = action
    samples = {b.name: [] for b in obj.data.bones}
    index = {b.name: i for i, b in enumerate(bones)}
    for key_times in times:
        per = [locals_at(cb, bones, tracks[cid], cb.clips[cid]["frames"], tt) for (cid, _), tt in zip(used, key_times)]
        ws = [w for _, w in used]
        if len(per) == 1:
            mixed = per[0]
        else:
            mixed = [[fit.v_blend([p[i][0] for p in per], ws), fit.q_blend([p[i][1] for p in per], ws),
                      fit.v_blend([p[i][2] for p in per], ws)] if i in tracked else per[0][i] for i in range(len(bones))]
        world = source._worlds(bones, mixed)
        for name_ in samples:
            w = world[index[name_]].to_quaternion().to_matrix().to_4x4()
            w.translation = world[index[name_]].translation
            loc, rot, _ = (obj.data.bones[name_].matrix_local.inverted() @ w).decompose()
            samples[name_].append((loc, rot))
    for name_, s in samples.items():
        pb = obj.pose.bones[name_]
        pb.rotation_mode = "QUATERNION"
        for path, n, part in (("location", 3, 0), ("rotation_quaternion", 4, 1)):
            for axis in range(n):
                fc = action.fcurve_ensure_for_datablock(obj, f'pose.bones["{name_}"].{path}', index=axis)
                fc.keyframe_points.add(len(s))
                fc.keyframe_points.foreach_set("co", [c for k, v in enumerate(s) for c in (float(k + 1), v[part][axis])])
                fc.update()
    return obj


def _armature(bones, keep, name):
    rest = source._worlds(bones, pose.rest_locals(bones))
    data = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    layer = bpy.context.view_layer
    was = layer.objects.active
    layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    for i in keep:
        eb = data.edit_bones.new(bones[i].name)
        eb.head, eb.tail = (0, 0, 0), (0, source.BONE_LENGTH, 0)
        m = rest[i].to_quaternion().to_matrix().to_4x4()
        m.translation = rest[i].translation
        eb.matrix = m
    bpy.ops.object.mode_set(mode="OBJECT")
    layer.objects.active = was
    return obj


def remove_object(obj):
    data, action = obj.data, obj.animation_data.action if obj.animation_data else None
    bpy.data.objects.remove(obj)
    bpy.data.armatures.remove(data)
    if action is not None:
        bpy.data.actions.remove(action)


# --- comparing -------------------------------------------------------------------------------------

def pose_of(rig, action, frame, controls, joint):
    ad = rig.animation_data
    ad.action = action
    if ad.action_slot != action.slots[0]:
        ad.action_slot = action.slots[0]
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    turns = {n: (rig.matrix_world @ rig.pose.bones[n].matrix).to_quaternion() for n in controls}
    torso = rig.pose.bones[applying.TORSO]
    hips = rig.matrix_world @ torso.matrix @ torso.bone.matrix_local.inverted() @ Vector(joint)
    return turns, hips


def compare(rig, a, b, frames, joint):
    controls = sorted({fc.data_path.split('"')[1] for fc in applying.fcurves(a)} &
                      {fc.data_path.split('"')[1] for fc in applying.fcurves(b)})
    worst, worst_at, hips_worst, total, count = 0.0, None, 0.0, 0.0, 0
    for f in frames:
        ta, ha = pose_of(rig, a, f, controls, joint)
        tb, hb = pose_of(rig, b, f, controls, joint)
        for n in controls:
            d = fit.q_angle(tuple(ta[n]), tuple(tb[n]))
            total, count = total + d, count + 1
            if d > worst:
                worst, worst_at = d, (n, f)
        hips_worst = max(hips_worst, (ha - hb).length)
    return {"max_deg": round(worst, 5), "mean_deg": round(total / max(count, 1), 5), "worst": worst_at,
            "hips_mm": round(hips_worst * 1000, 4), "controls": len(controls), "frames": len(frames)}


# --- the library -----------------------------------------------------------------------------------

def library_assets(library, kinds):
    out = []
    for kind in kinds:
        for path in sorted((Path(library) / kind).rglob("*.blend")):
            with bpy.data.libraries.load(str(path), assets_only=True) as (src, _):
                names = list(src.actions)
            for name in names:
                out.append((kind, path, name))
    return out


def load_asset(path, name):
    before = set(bpy.data.actions)
    with bpy.data.libraries.load(str(path), link=False) as (_, dst):
        dst.actions = [name]
    return dst.actions[0], [a for a in bpy.data.actions if a not in before]


# --- the checks ------------------------------------------------------------------------------------

def hips_report(chars, targets):
    out = []
    for ch, t in zip(chars, targets):
        rig = ch.rig
        try:   # a Game not measured yet has no estimate for a character whose bundle is gone
            joint = applying.hips_joint(ch)
            value, estimated, sex = applying.height(ch)
        except applying.ApplyError:
            joint, (value, estimated, sex) = None, (None, True, None)
        found = ch.bone("cf_j_hips")
        out.append({"target": t["name"], "height": value, "estimated": estimated, "sex": sex,
                    "hips_joint": list(joint) if joint else None, "bone_cf_j_hips": found,
                    "bone_head": list(rig.data.bones[found].head_local) if found else None,
                    "torso_head": list(rig.data.bones["torso"].head_local),
                    "hips_named": {b.name: list(b.head_local) for b in rig.data.bones if "hips" in b.name.lower()}})
    return out


def check(chars, targets, cb):
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = 30, 1.0
    assets = library_assets(args["library"], args["kinds"])
    if args.get("assets"):
        assets = [a for a in assets if a[2] in set(args["assets"])]
    results = []
    for ch, t in zip(chars, targets):
        show_only(ch, chars)
        rig = ch.rig
        joint = applying.hips_joint(ch)
        done = {k: 0 for k in args["kinds"]}
        limit = None if t.get("every") else args.get("limit")
        for kind, path, name in assets:
            if limit and done[kind] >= limit:
                continue
            action, appended = load_asset(path, name)
            try:
                data = applying.meta(action)
                made = data.get("hand_shape") and "made" in (data.get("shape") or {})
                if data["sex"] != t["sex"] or made:   # a hand-made Hand Shape has no Clip to check it by (ADR 0019)
                    continue
                done[kind] += 1
                started = time.perf_counter()
                applied = applying.apply(scene, ch, action)
                took = time.perf_counter() - started
                if t.get("gone"):   # KKBP's retarget needs the bundle: Apply alone, with its estimates
                    results.append({"target": t["name"], "kind": kind, "asset": name, "height": round(applied.height, 4),
                                    "estimated": applied.estimated, "apply_seconds": round(took, 3), "gone": True})
                    rig.animation_data.action = None
                    bpy.data.actions.remove(applied.action)
                    continue
                if data.get("hand_shape"):   # its hand alone at the Pose's frame, mirrored or not (ADR 0019)
                    truth = hand_shape_truth(cb, ch, data, f"truth {name}")
                    r = compare(rig, applied.action, truth, [1] if data["kind"] == "pose" else [1, 2], joint)
                    r.update({"target": t["name"], "kind": kind, "asset": name, "hand_shape": True,
                              "height": round(applied.height, 4), "estimated": applied.estimated,
                              "weights": [1.0], "mixed": False, "uneven": False, "apply_seconds": round(took, 3)})
                    results.append(r)
                    print(json.dumps(r), flush=True)
                    bpy.data.actions.remove(truth)
                    rig.animation_data.action = None
                    bpy.data.actions.remove(applied.action)
                    continue
                if data["thresholds"]:
                    blend = cb.blends[data["height_blend"]]
                    members = [m["clip"] for m in blend["members"]]
                    thresholds = [m["threshold"] for m in blend["members"]]
                else:
                    members, thresholds = [data["clip"]], [fit.MIDDLE_HEIGHT]
                w = fit.weights(thresholds, applied.height)
                lengths = [cb.clips[c]["frames"] for c in members]
                if data["kind"] == "pose":
                    times = [[cb.clips[c]["frames"] // 2 for c in members]]
                else:
                    used = [(n, wi) for n, wi in zip(lengths, w) if wi > 0]
                    n = fit.scene_frames(fit.blend_length([u for u, _ in used], [wi for _, wi in used]), 30)
                    times = [[fit.member_time(p, length) for length in lengths] for p in fit.phases(n)]
                times = [[tt for tt, wi in zip(row, w) if wi > 0] for row in times]
                src = blended_source(cb, members, w, times, f"truth {name}")
                truth = API.retarget(ch, src, name=f"truth {name}", stretch_arms=False)
                remove_object(src)
                frames = list(range(1, len(times) + 1))
                r = compare(rig, applied.action, truth, frames, joint)
                mixed = [n for n, wi in zip(lengths, w) if wi > 0]
                r.update({"target": t["name"], "kind": kind, "asset": name, "height": round(applied.height, 4),
                          "estimated": applied.estimated, "weights": [round(x, 4) for x in w],
                          "mixed": len(mixed) > 1, "uneven": data["kind"] == "animation" and len(set(mixed)) > 1,
                          "apply_seconds": round(took, 3)})
                if data["kind"] == "animation" and t.get("resample"):
                    r["resample"] = resample(scene, ch, action, applied.action, joint)
                results.append(r)
                print(json.dumps(r), flush=True)
                bpy.data.actions.remove(truth)
                rig.animation_data.action = None
                bpy.data.actions.remove(applied.action)
            finally:
                for a in appended:
                    if a.name in bpy.data.actions:
                        bpy.data.actions.remove(a)
    return results


def resample(scene, ch, asset, at30, joint):
    """Apply again at other frame rates; each key against the 30 fps action at the same moment: rotations
    by the angle between them (a curve between keys isn't a unit quaternion; Blender normalises it, and so
    does Apply), the torso's location by distance."""
    out = {}
    rig = ch.rig
    start, end = at30.frame_range

    def by_channel(action):
        found = {}
        for fc in applying.fcurves(action):
            found.setdefault(fc.data_path, {})[fc.array_index] = fc
        return found

    reference = by_channel(at30)
    for fps in args.get("fps", []):
        scene.render.fps = fps
        other = applying.apply(scene, ch, asset).action
        n = int(other.frame_range[1] - other.frame_range[0])
        worst, hips = 0.0, 0.0
        for path, curves in by_channel(other).items():
            ref = reference[path]
            for k in range(n + 1):
                at = start + (end - start) * k / n
                got = [curves[i].keyframe_points[k].co.y for i in sorted(curves)]
                want = [ref[i].evaluate(at) for i in sorted(curves)]
                if path.endswith("rotation_quaternion"):
                    worst = max(worst, fit.q_angle(tuple(got), tuple(want)))
                elif path.endswith("location"):
                    hips = max(hips, sum((a - b) ** 2 for a, b in zip(got, want)) ** 0.5)
        out[str(fps)] = {"frames": n, "max_deg": round(worst, 6), "location_mm": round(hips * 1000, 4),
                         "range": [scene.frame_start, scene.frame_end]}
        rig.animation_data.action = None
        bpy.data.actions.remove(other)
    scene.render.fps = 30
    return out


def import_animation(chars, targets, cb):
    """KKBP's Import Animation fed the harness FBX, against Apply of the asset holding that Clip at a
    height where the blend is that Clip alone (reported only, D25)."""
    tools = importlib.import_module(f"{MODULE}.tools.animation")
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = 30, 1.0
    by_name = {}   # a Clip by its first origin's name, the first in the bundle's order, as tools/harness_compare.py picks it
    for cid, c in cb.clips.items():
        by_name.setdefault(c["origins"][0]["name"], cid)
    out = []
    index = []   # (path, name, asset data) of every Animation, read once
    for _, path, name in library_assets(args["library"], ["animation"]):
        action, appended = load_asset(path, name)
        data = applying.meta(action)
        if not data.get("hand_shape"):
            index.append((path, name, data))
        for a in appended:
            bpy.data.actions.remove(a)
    for ch, t in zip(chars, targets):
        if t.get("gone") or t["name"].endswith("no card"):
            continue
        show_only(ch, chars)
        joint = applying.hips_joint(ch)
        value = applying.height(ch)[0]
        for clip_name, fbx in args.get("fbx", {}).items():
            cid = by_name.get(clip_name)
            for path, name, data in index:
                if data["sex"] != t["sex"]:
                    continue
                if data["thresholds"]:
                    blend = cb.blends[data["height_blend"]]
                    w = fit.weights([m["threshold"] for m in blend["members"]], value)
                    if [m["clip"] for m, wi in zip(blend["members"], w) if wi == 1.0] != [cid]:
                        continue
                elif data["clip"] != cid:
                    continue
                action, appended = load_asset(path, name)
                try:
                    applied = applying.apply(scene, ch, action).action
                    imported = tools.import_animation(ch, fbx, stretch_arms=False, log=lambda m: None)
                    lo, hi = (int(x) for x in imported.frame_range)
                    r = compare(ch.rig, applied, imported, list(range(lo, hi + 1)), joint)
                    r.update({"target": t["name"], "asset": name, "clip": clip_name})
                    out.append(r)
                    print(json.dumps(r), flush=True)
                    ch.rig.animation_data.action = None
                    bpy.data.actions.remove(applied)
                    bpy.data.actions.remove(imported)
                finally:
                    for a in appended:
                        if a.name in bpy.data.actions:
                            bpy.data.actions.remove(a)
    return out


def operator_path(chars, targets):
    """What the operator does with an asset of a library file: append it (and its Height Blend members)
    for as long as Apply needs it, put it on the character, and leave only the character's new action."""
    from types import SimpleNamespace

    from kkbp_animations.ui import apply as ui

    ch, t = chars[0], targets[0]
    show_only(ch, chars)
    for kind in args["kinds"]:
        blended = None
        for _, path, name in library_assets(args["library"], [kind]):
            action, appended = load_asset(path, name)
            data = applying.meta(action)
            for a in appended:
                bpy.data.actions.remove(a)
            if data["sex"] == t["sex"] and data["thresholds"]:
                blended = (path, name)
                break
        if blended is None:
            continue
        before = set(bpy.data.actions)
        asset = SimpleNamespace(local_id=None, full_library_path=str(blended[0]), name=blended[1])
        with ui.asset_action(asset) as action:
            done = applying.apply(bpy.context.scene, ch, action)
        left = [a.name for a in bpy.data.actions if a not in before]
        ok = left == [done.action.name] and ch.rig.animation_data.action == done.action
        ch.rig.animation_data.action = None
        bpy.data.actions.remove(done.action)
        if not ok:
            return {"ok": False, "kind": kind, "left": left}
    return {"ok": True}


def ui_registers():
    kkbp_animations.register()
    try:
        ok = hasattr(bpy.types, "KKBP_ANIMATIONS_OT_apply") and hasattr(bpy.types, "VIEW3D_AST_kkbp_animations") \
            and hasattr(bpy.types, "ASSETBROWSER_PT_kkbp_animations_apply")
    finally:
        kkbp_animations.unregister()
    return ok and not hasattr(bpy.types, "KKBP_ANIMATIONS_OT_apply")


out = {"blender": bpy.app.version_string}
try:
    bpy.ops.wm.read_homefile(use_empty=True)
    out["ui_registers"] = ui_registers()
    targets = args["targets"]
    chars = [import_target(t) for t in targets]
    if args["mode"] == "hips":
        out["hips"] = hips_report(chars, targets)
    else:
        cb = ClipBundle(args["clips"], checked=False)
        out["operator_path"] = operator_path(chars, targets)
        out["check"] = check(chars, targets, cb)
        if args.get("fbx"):
            out["import_animation"] = import_animation(chars, targets, cb)
    out["ok"] = True
except Exception:
    out["ok"] = False
    out["error"] = traceback.format_exc()
report_path.parent.mkdir(parents=True, exist_ok=True)
report_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k in ("ok", "error", "blender", "ui_registers", "operator_path")})[:3000])
sys.exit(0 if out["ok"] else 1)
