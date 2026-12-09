"""Apply in the file (D16 to D18): a library asset put on a KKBP character's Rig as an action of its own,
fitted to that character.

- The character's height comes from the card in its KKBP bundle; with no card it is estimated from the
  hips joint's height (`height`). A Height Blend is mixed at that height as the game mixes it.
- Each key is moved from the Reference Character's Rig, whose rest the asset records, to the
  character's (apply/fit.py): every control turned by the two rests, the torso moved about the
  character's own hips joint.
- An Animation is resampled onto whole frames of the scene's frame rate; a Pose stays one key on frame 1.
- The new action becomes the Rig's active action. The one it replaces stays in the file (a fake user
  keeps it when nothing else uses it). The limbs and fingers are switched to FK, as the assets were made, and an
  Animation sets the scene's frame range. Repeat makes a looping Clip's action cycle.
"""

from __future__ import annotations

from dataclasses import dataclass

import bpy
from mathutils import Euler, Quaternion

from ... import kkbp
from ...extractor.cards import CardError, read_card
from .. import fit, games, switches

META = "kkbp_animations"
MEMBERS = "kkbp_animations_members"
VERSION = 3            # the asset data Apply reads (builder/blender/assets.py)
SLOT = "Rig"
# The Rig's own controls and switches that KKBP's retarget sets (Rigify's names, from KKBP's Rigify Hook).
TORSO = switches.TORSO


class ApplyError(Exception):
    """Apply can't put this asset on this character; the message says why, for the user."""


class StandIn(ApplyError):
    """The asset is a Stand-in (ADR 0016): it has to be built before it can be applied."""

    def __init__(self, name: str, key: str, kind: str):
        super().__init__(f"{name} isn't built yet")
        self.key, self.kind = key, kind


@dataclass
class Applied:
    character: str
    action: object
    height: float
    estimated: bool    # the height wasn't on a card
    note: str = ""


# --- which characters, and how tall ----------------------------------------------------------------

def characters(context) -> list:
    """The KKBP characters with a selected object, in the order they were found; with none selected,
    the one KKBP's tools would work on (the active object's, or the scene's only one)."""
    api = kkbp.api()
    found = []
    for obj in context.selected_objects:
        ch = api.Character.of(obj)
        if ch is not None and ch not in found:
            found.append(ch)
    if found:
        return found
    try:
        return [api.Character.for_tool(context)]
    except api.CharacterError as e:
        raise ApplyError(str(e)) from None


def height(ch) -> tuple[float, bool, str | None]:
    """The character's height slider, whether it was estimated, and its sex if the card says it."""
    api = kkbp.api()
    try:
        card = ch.bundle().manifest.card
    except (api.CharacterError, api.BundleError):
        card = None
    if card is not None and card.is_file():
        try:
            c = read_card(card)
            return float(c.body["shapeValueBody"][0]), False, c.sex
        except (CardError, KeyError, IndexError, TypeError, ValueError):
            pass
    return fit.height_from_hips(hips_joint(ch)[2], games.hips_table(ch.game, None)), True, None


def hips_joint(ch) -> tuple:
    """Where the game's hips joint is on the character's Rig at rest: KKBP's own answer from its bundle,
    or, with the bundle gone, the head of the Rig's copy of the game's hips bone (games.HIPS_BONE)."""
    api = kkbp.api()
    try:
        joint = api.hips_joint(ch)
    except (api.CharacterError, api.BundleError):
        joint = None
    if joint is not None:
        return tuple(joint)
    name = games.HIPS_BONE.get(ch.game or "")
    found = ch.bone(name) if name else None
    bone = ch.rig.data.bones.get(found) if found else None
    estimate = games.hips_from_bone(ch.game, tuple(bone.head_local)) if bone is not None else None
    if estimate is None:
        raise ApplyError(f"{ch.name}'s KKBP bundle is gone and its Rig has no hips bone to fit the torso to")
    return estimate


# --- the asset -------------------------------------------------------------------------------------

def meta(action) -> dict:
    data = action.get(META)
    if data is None:
        raise ApplyError(f"{action.name} isn't a kkbp-animations asset")
    data = data.to_dict()
    if data.get("version") != VERSION:
        raise ApplyError(f"{action.name} is from an older kkbp-animations library: run Set Up again")
    if data.get("stand_in"):
        raise StandIn(action.name, data["key"], data["kind"])
    return data


def members(action, data) -> list[tuple[float, object]]:
    """(threshold, action) for each member of a Height Blend, or the asset alone."""
    if not data["thresholds"]:
        return [(fit.MIDDLE_HEIGHT, action)]
    found = action.get(MEMBERS) or {}
    out = []
    for threshold in data["thresholds"]:
        member = found.get(f"{threshold:g}")
        if member is None:
            raise ApplyError(f"{action.name} is missing its Height Blend member at {threshold:g}: rebuild the library")
        out.append((threshold, member))
    return out


def fcurves(action) -> list:
    return [fc for layer in action.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]


class _Channels:
    """One action's keyed controls: for each, its rotation curves (quaternion or Euler) and location. A
    Pose's keyed switches (`pose.bones["Left arm_parent"]["IK_FK"]`, builder/blender/assets.py) aren't
    controls: _fk sets them instead, and keying them on the character's action would lock its sliders."""

    def __init__(self, action):
        self.controls = {}
        for fc in fcurves(action):
            if not fc.data_path.startswith('pose.bones["'):
                continue
            name, found, prop = fc.data_path[len('pose.bones["'):].partition('"].')
            if not found:   # a custom property, such as a switch
                continue
            self.controls.setdefault(name, {}).setdefault(prop, {})[fc.array_index] = fc
        start, end = action.frame_range
        self.start, self.length = start, end - start

    def rotation(self, name, frame, mode):
        props = self.controls[name]
        if "rotation_quaternion" in props:
            fcs = props["rotation_quaternion"]
            return fit.q_normal([fcs[i].evaluate(frame) if i in fcs else (1.0, 0, 0, 0)[i] for i in range(4)])
        if "rotation_euler" in props:
            fcs = props["rotation_euler"]
            return tuple(Euler([fcs[i].evaluate(frame) if i in fcs else 0.0 for i in range(3)], mode).to_quaternion())
        return None

    def location(self, name, frame):
        fcs = self.controls[name].get("location")
        return None if fcs is None else tuple(fcs[i].evaluate(frame) if i in fcs else 0.0 for i in range(3))


# --- applying --------------------------------------------------------------------------------------

def apply(scene, ch, asset, *, repeat: bool = False) -> Applied:
    """Puts `asset` (an action from a kkbp-animations library) on the character `ch`."""
    rig = ch.rig
    if rig is None:
        raise ApplyError(f"{ch.name} has no Rigify rig: import it with KKBP's Rigify Hook")
    data = meta(asset)
    value, estimated, sex = height(ch)
    note = f"a {data['sex']} Clip on a {sex} character" if sex is not None and sex != data["sex"] else ""
    blend = members(asset, data)
    w = fit.weights([t for t, _ in blend], value)
    used = [(wi, _Channels(a)) for wi, (_, a) in zip(w, blend) if wi > 0.0]
    weights_ = [wi for wi, _ in used]
    chans = [c for _, c in used]
    pose = data["kind"] == "pose"
    if pose:
        frames, phases = 0, [0.0]
    else:
        frames = fit.scene_frames(fit.blend_length([c.length for c in chans], weights_), scene.render.fps / scene.render.fps_base)
        phases = fit.phases(frames)

    reference = data["rig"]
    joint_from, rest_from = tuple(reference["hips_joint"]), reference["rest"]
    joint_to = hips_joint(ch)
    bones = rig.data.bones
    controls = [n for n in chans[0].controls if n in rest_from and n in bones]
    rest_to = {n: tuple(bones[n].matrix_local.to_quaternion()) for n in controls}
    head_to = {n: tuple(bones[n].matrix_local.translation) for n in controls}

    keys = {n: {"rotation": [], "location": []} for n in controls}
    for p in phases:
        for n in controls:
            rf = tuple(rest_from[n][:4])
            mode = rig.pose.bones[n].rotation_mode
            qs = [c.rotation(n, c.start + fit.member_time(p, c.length), mode if mode in _EULERS else "XYZ")
                  for c in chans]
            if qs[0] is None:
                continue
            q = fit.q_blend(qs, weights_)
            keys[n]["rotation"].append(fit.refit_rotation(q, rf, rest_to[n]))
            locations = [c.location(n, c.start + fit.member_time(p, c.length)) for c in chans]
            if n == TORSO and None not in locations:
                hf = tuple(rest_from[n][4:7])
                moves = [fit.hips_move(loc, qi, rf, hf, joint_from) for loc, qi in zip(locations, qs)]
                keys[n]["location"].append(fit.torso_location(fit.v_blend(moves, weights_), q, rf, rest_to[n],
                                                              head_to[n], joint_to))

    action = _write(f"{asset.name} ({ch.name})", rig, keys, data["loop"] and repeat and not pose)
    _use(rig, action)
    _fk(rig, keys)
    if not pose:
        scene.frame_start, scene.frame_end = 1, 1 + frames
    return Applied(ch.name, action, value, estimated, note)


def _write(name, rig, keys, cycle: bool):
    action = bpy.data.actions.new(name)
    slot = action.slots.new("OBJECT", SLOT)
    bag = action.layers.new("Layer").strips.new(type="KEYFRAME").channelbags.new(slot)
    for n, k in keys.items():
        if not k["rotation"]:
            continue
        pb = rig.pose.bones[n]
        group = bag.groups.new(n)
        rotations = _continuous(k["rotation"])
        if pb.rotation_mode == "QUATERNION":
            curves = [("rotation_quaternion", i, [q[i] for q in rotations]) for i in range(4)]
        elif pb.rotation_mode == "AXIS_ANGLE":
            aa = [Quaternion(q).to_axis_angle() for q in rotations]
            curves = [("rotation_axis_angle", 0, [a for _, a in aa])] + \
                     [("rotation_axis_angle", i + 1, [ax[i] for ax, _ in aa]) for i in range(3)]
        else:
            eulers, prev = [], None
            for q in rotations:
                e = Quaternion(q).to_euler(pb.rotation_mode, prev) if prev is not None else Quaternion(q).to_euler(pb.rotation_mode)
                eulers.append(e)
                prev = e
            curves = [("rotation_euler", i, [e[i] for e in eulers]) for i in range(3)]
        if k["location"]:
            curves += [("location", i, [v[i] for v in k["location"]]) for i in range(3)]
        for prop, index, values in curves:
            fc = bag.fcurves.new(f'pose.bones["{n}"].{prop}', index=index)
            fc.group = group
            fc.keyframe_points.add(len(values))
            co = [c for f, v in enumerate(values) for c in (1.0 + f, v)]
            fc.keyframe_points.foreach_set("co", co)
            fc.keyframe_points.foreach_set("interpolation", [_BEZIER] * len(values))
            for kp in fc.keyframe_points:
                kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
            if cycle:
                fc.modifiers.new("CYCLES")
            fc.update()
    return action


_EULERS = {"XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"}
_BEZIER = bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items["BEZIER"].value


def _continuous(quaternions):
    """Each quaternion on the same side as the one before, so the curves don't flip between keys."""
    out, prev = [], None
    for q in quaternions:
        if prev is not None and fit.q_dot(q, prev) < 0.0:
            q = tuple(-c for c in q)
        out.append(q)
        prev = q
    return out


def _use(rig, action):
    """Makes `action` the Rig's active action; the one it replaces keeps a fake user if nothing else uses it."""
    ad = rig.animation_data_create()
    previous = ad.action
    if previous is not None and previous.users <= 1 and not previous.use_fake_user:
        previous.use_fake_user = True
    ad.action = action
    if ad.action_slot != action.slots[0]:
        ad.action_slot = action.slots[0]


def _fk(rig, keyed):
    """The limbs, and the chains the asset poses through their FK controls such as the fingers, in FK,
    and the head and neck following the torso, as the assets were made (apply/switches.py)."""
    switches.set_all(rig, switches.values(rig, keyed, body=True))
    rig.update_tag()
