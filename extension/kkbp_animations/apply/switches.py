"""The switches of KKBP's Rigify Rig a Pose is made with (kkbp-dev/kkbp-animations#9): KKBP's retarget poses
the limbs through their FK controls with the neck and head following the torso, so every asset is made with
the limbs in FK (`IK_FK` 1 on each limb's `_parent` control) and `neck_follow` and `head_follow` 1 on the
torso; a chain it poses through its FK controls, such as a finger, is in FK too (`FK_IK` 0 on the chain's IK
control). The Builder keys these on a Pose, so Blender's own Apply Pose works on a Rig left in IK; Apply
sets them. Works on any armature object's pose: never imports bpy.

KKBP's Rig names a chain's IK control after its FK control with `_ik` before the side (`IndexFinger1_ik_L`
for `IndexFinger1_L`, `cf_j_sk_00_00_ik` for `cf_j_sk_00_00`): the one place that pairing is made.
"""

from __future__ import annotations

TORSO = "torso"
LIMBS = ("Left arm", "Right arm", "Left leg", "Right leg")
LIMB_SWITCH, CHAIN_SWITCH = "IK_FK", "FK_IK"   # limbs: 1 is FK; chains: 0 is FK
FOLLOWS = ("neck_follow", "head_follow")


def fk_control(ik_control: str) -> str:
    """The FK control a chain's IK control switches: `IndexFinger1_ik_L` -> `IndexFinger1_L`."""
    base, found, side = ik_control.rpartition("_ik")
    return base + side if found else ik_control


def values(rig, keyed, *, body: bool) -> dict[str, tuple[str, str, float]]:
    """The switches to set for an asset keying the controls `keyed`, as data path -> (control, property,
    value): for a body asset (`body`) the limbs and the torso's follows; for any asset each chain whose FK
    controls it keys. A switch the Rig doesn't have is left out."""
    out = {}
    bones = rig.pose.bones

    def add(control, prop, value):
        pb = bones.get(control)
        if pb is not None and prop in pb:
            out[f'pose.bones["{control}"]["{prop}"]'] = (control, prop, value)

    if body:
        for limb in LIMBS:
            add(f"{limb}_parent", LIMB_SWITCH, 1.0)
        for prop in FOLLOWS:
            add(TORSO, prop, 1.0)
    keyed = set(keyed)
    for pb in bones:
        if CHAIN_SWITCH in pb and fk_control(pb.name) in keyed:
            add(pb.name, CHAIN_SWITCH, 0.0)
    return out


def set_all(rig, switches: dict):
    for control, prop, value in switches.values():
        rig.pose.bones[control][prop] = value
