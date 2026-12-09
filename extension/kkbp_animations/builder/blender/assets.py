"""Making one planned asset (D7, D8, D13): its Clip retargeted onto the Reference Character of its sex
with KKBP's public retarget, the action marked as an asset with its catalog, tags, description and
thumbnail, and what Apply needs to know about it (Phase 5) on the action.

- A **Pose** is one key on frame 1, from the Clip's middle frame; an **Animation** a key on every frame,
  1 to frames + 1, the Clip's samples at its own 30 fps (D7).
- A **Height Blend's** asset holds its middle member; the other members are actions of their own beside
  it, not assets, kept by a fake user and linked from the asset (ADR 0004).
- Every action's slot is named `Rig`, so it doesn't carry the Reference Character's name.
- The arms aren't lengthened: the asset holds the game's motion only.
- A **Hand Shape** (ADR 0019) is one key on frame 1 in both kinds of library: the bones below its hand,
  posed as builder.shapes works them out, retargeted; or a hand-made one's finger controls, keyed as
  names/hand_made.json holds them.
- **A Pose keys the Rig's switches** (Pose Library only) on frame 1, as the asset was made, so Blender's own
  Apply Pose works on a Rig left in IK (kkbp-dev/kkbp-animations#9, apply/switches.py): a body Pose the
  limbs in FK and the neck and head following the torso; any Pose each chain it keys the FK controls of,
  such as a hand's fingers, in FK. Apply leaves these curves out: it sets the switches itself.
- **What Apply needs** is on the action as `kkbp_animations` (META): the Clip's length, rate and loop,
  whether it is a Hand Shape and where it comes from (tools/blender/apply_check.py rebuilds its truth),
  the Height Blend's thresholds, and the Reference Character's Rig at rest (`rig`): where the game's hips
  joint is (`kkbp.hips_joint`) and each keyed control's rest rotation and head. Apply turns each key by
  the difference between that rest and the character's, and moves the torso about the character's own
  hips joint, so the asset plays on the character as the retarget would have put it there.
"""

from __future__ import annotations

import bpy
from mathutils import Matrix

from ...apply import switches
from .. import shapes
from . import previews, source

SLOT = "Rig"
META = "kkbp_animations"
MEMBERS = "kkbp_animations_members"
VERSION = 3          # 3: Stand-ins (ADR 0016), `stand_in` on every asset's META


def make(stage, cb, a, kind: str, skeleton, *, thumbnail: bool = True, thumbnail_outfit: int | None = None) -> list:
    """The asset's actions, the asset itself first. `thumbnail_outfit`: the Outfit its thumbnail shows, if
    not the asset's own; the shipped pack shows every asset in Outfit 00."""
    if a.shape is not None:
        return [_hand_shape(stage, cb, a, kind, skeleton, thumbnail=thumbnail)]
    ch = stage.show(a.sex, 1 if a.nsfw else 0)
    rig = ch.rig
    clips = [m["clip"] for m in a.blend["members"]] if a.blend else [a.clip]
    made = {}
    for clip in clips:
        _rest(rig)
        record = cb.clips[clip]
        frames = [record["frames"] // 2] if kind == "pose" else list(range(record["frames"] + 1))
        src = source.make(cb, clip, frames, "kkbp_animations source", stage.scene.collection)
        try:
            made[clip] = stage.kkbp.retarget(ch, src, name=f"{a.name} {clip}", stretch_arms=False)
        finally:
            _remove_source(src)
    asset = made[a.clip]
    asset.name = a.name
    others = []
    if a.blend:
        for m in a.blend["members"]:
            if m["clip"] != a.clip:
                other = made[m["clip"]]
                other.name = f"{a.name} [height {m['threshold']:g}]"
                other.use_fake_user = True
                others.append(other)
    for action in (asset, *others):
        if action.slots:
            action.slots[0].name_display = SLOT
    _mark(asset, a, cb, kind, _rig(stage, ch, asset))
    if kind == "pose":
        _switches(rig, asset, body=a.hand is None)
    if a.blend:
        asset[MEMBERS] = {f"{m['threshold']:g}": made[m["clip"]] for m in a.blend["members"]}
    if thumbnail:
        if thumbnail_outfit is not None:
            ch = stage.show(a.sex, thumbnail_outfit)
        _thumbnail(stage, ch, asset, a, skeleton, 1 if kind == "pose" else cb.clips[a.clip]["frames"] // 2 + 1)
    _rest(rig)
    return [asset, *others]


def _hand_shape(stage, cb, a, kind: str, skeleton, *, thumbnail: bool):
    """A Hand Shape's asset: one key on frame 1, of its hand's finger controls only."""
    ch = stage.show(a.sex, 0)
    rig = ch.rig
    _rest(rig)
    if "made" in a.shape:
        asset = _keyed(rig, shapes.load_hand_made()[a.shape["made"]]["LR"[shapes.side_index(a.hand)]], a.name)
    else:
        locals_, keep = shapes.hand_locals(cb.bones, cb.bone_index, skeleton, cb.tracks(a.clip), a.shape["frame"],
                                           shapes.side_index(a.shape["from"]), shapes.side_index(a.hand))
        src = source.make_from_locals(cb.bones, [locals_], keep, "kkbp_animations source", stage.scene.collection)
        try:
            asset = stage.kkbp.retarget(ch, src, name=a.name, stretch_arms=False)
        finally:
            _remove_source(src)
    asset.name = a.name
    if asset.slots:
        asset.slots[0].name_display = SLOT
    _mark(asset, a, cb, kind, _rig(stage, ch, asset))
    if kind == "pose":
        _switches(rig, asset, body=a.hand is None)
    if thumbnail:
        _thumbnail(stage, ch, asset, a, skeleton, 1)
    _rest(rig)
    return asset


def _keyed(rig, values: dict, name: str):
    """An action keying each control's rotation [w, x, y, z] on frame 1."""
    missing = sorted(set(values) - set(rig.pose.bones.keys()))
    if missing:
        raise RuntimeError(f"{rig.name} has no controls {missing} for a hand-made Hand Shape")
    rig.animation_data_create()
    rig.animation_data.action = bpy.data.actions.new(name)
    for control, q in values.items():
        pb = rig.pose.bones[control]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = q
        pb.keyframe_insert("rotation_quaternion", frame=1)
    action = rig.animation_data.action
    rig.animation_data.action = None
    return action


def _switches(rig, action, body: bool):
    """Keys on frame 1 of `action`, in its slot, the switches it was made with (apply/switches.py)."""
    keyed = {fc.data_path.split('"')[1] for fc in fcurves(action) if '"].' in fc.data_path}
    _use(rig, action)
    for path, (control, prop, value) in switches.values(rig, keyed, body=body).items():
        pb = rig.pose.bones[control]
        pb[prop] = value
        if not pb.keyframe_insert(f'["{prop}"]', frame=1):
            raise RuntimeError(f"couldn't key {path} on {action.name}")
    rig.animation_data.action = None


def _thumbnail(stage, ch, asset, a, skeleton, frame: int):
    _use(ch.rig, asset)
    stage.scene.frame_set(frame)
    pixels = previews.render(stage.scene, ch, a.camera, skeleton, a.hand)
    previews.set_preview(asset, stage.scene.render.resolution_x, pixels)


def _mark(action, a, cb, kind, rig):
    from .standins import label

    label(action, a, kind, stand_in=False)
    record = {"frames": a.frames, "loop": a.loop} if a.shape is not None else cb.clips[a.clip]
    action[META] = {"version": VERSION, "stand_in": False, "game": cb.game, "key": a.key, "kind": kind, "clip": a.clip, "sex": a.sex,
                    "frames": record["frames"], "fps": 30, "loop": record["loop"], "motion": a.motion,
                    "hand_shape": a.shape is not None, "shape": a.shape or {}, "hand": a.hand or "",
                    "height_blend": a.key if a.blend else "",
                    "thresholds": [m["threshold"] for m in a.blend["members"]] if a.blend else [],
                    "rig": rig}


def _rig(stage, ch, action) -> dict:
    """The Reference Character's Rig at rest, for the controls `action` keys: the hips joint and, per
    control, its rest rotation (w, x, y, z) then its head (x, y, z), in the Rig's space."""
    rest = stage.rig_rest.get(ch.key)
    if rest is None:
        joint = stage.kkbp.hips_joint(ch)
        if joint is None:
            raise RuntimeError(f"KKBP finds no hips joint on {ch.name}'s Rig")
        bones = {b.name: [*b.matrix_local.to_quaternion(), *b.matrix_local.translation] for b in ch.rig.data.bones}
        rest = stage.rig_rest[ch.key] = (list(joint), bones)
    joint, bones = rest
    keyed = sorted({fc.data_path.split('"')[1] for fc in fcurves(action) if fc.data_path.startswith("pose.bones[")})
    return {"hips_joint": joint, "rest": {name: bones[name] for name in keyed}}


def fcurves(action) -> list:
    """Every F-curve of a layered action, in every slot."""
    return [fc for layer in action.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]


def _use(rig, action):
    rig.animation_data_create()
    rig.animation_data.action = action
    if action.slots and rig.animation_data.action_slot != action.slots[0]:
        rig.animation_data.action_slot = action.slots[0]


def _rest(rig):
    """The rig at rest with no action, so the next asset starts from nothing."""
    if rig.animation_data is not None:
        rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()


def _remove_source(obj):
    data, action = obj.data, obj.animation_data.action if obj.animation_data else None
    bpy.data.objects.remove(obj)
    bpy.data.armatures.remove(data)
    if action is not None:
        bpy.data.actions.remove(action)
