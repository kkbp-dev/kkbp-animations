"""Bone Roles and Bone Groups of the body skeleton, by the game's bone names: a copy of KKBP's
`exporters/core/src/AdapterKit/BoneRules.cs` (KKBP's export-bundle.md, "Roles and canonical names"),
which the game marks nowhere else (kk-spike.md 3). KK, KKS and SVS name their body bones alike."""

from __future__ import annotations

NSFW = {"cf_j_kokan", "cf_d_kokan", "cf_s_kokan", "cf_j_ana", "cf_d_ana", "cf_s_ana"}
HIT_PREFIXES = ("cf_hit_", "cf_d_hit_", "o_hit_", "aim_hit")   # never exported (KKBP's Rig.IsHit)


def _roles() -> dict[str, str]:
    roles = {"cf_n_height": "body_root", "cf_j_hips": "hips", "cf_j_spine01": "spine", "cf_j_spine02": "chest",
             "cf_j_spine03": "upper_chest", "cf_j_neck": "neck", "cf_j_head": "head", "cf_J_FaceRoot": "face_root",
             "cf_j_tang_01": "tongue_root"}
    for side, s in (("left", "_L"), ("right", "_R")):
        for name, role in (("cf_j_shoulder", "shoulder"), ("cf_j_arm00", "upper_arm"), ("cf_j_forearm01", "lower_arm"),
                           ("cf_j_hand", "hand"), ("cf_j_thigh00", "upper_leg"), ("cf_j_leg01", "lower_leg"),
                           ("cf_j_foot", "foot"), ("cf_j_toes", "toes"), ("cf_J_hitomi_tx", "eye"),
                           ("cf_j_bust01", "breast"), ("cf_pv_hand", "hand_ik"), ("cf_pv_foot", "foot_ik"),
                           ("cf_pv_elbo", "elbow_pole"), ("cf_pv_knee", "knee_pole")):
            roles[name + s] = f"{side}_{role}"
        for finger in ("thumb", "index", "middle", "ring", "little"):
            for p, part in enumerate(("proximal", "intermediate", "distal"), start=1):
                roles[f"cf_j_{finger}0{p}{s}"] = f"{side}_{finger}_{part}"
    return roles


ROLES = _roles()


def is_hit(name: str) -> bool:
    return name.startswith(HIT_PREFIXES)


def body_group(name: str, under_face_root: bool) -> str:
    """KKBP's BoneRules.BodyGroup: the first rule that matches."""
    if name.startswith(("cf_j_sk_", "cf_d_sk_")):
        return "skirt"
    lower = name.lower()
    if "bust" in lower or "bnip" in lower:
        return "breast"
    if name.startswith(("cf_J_Vagina", "cm_J_dan", "cf_j_dan")) or name in NSFW:
        return "nsfw"
    if name.startswith("cf_j_tang"):
        return "mouth"
    if under_face_root:
        if name.startswith(("cf_J_Eye", "cf_J_hitomi")):
            return "eye"
        if name.startswith("cf_J_Mayu"):
            return "eyebrow"
        if name.startswith("cf_J_Mouth"):
            return "mouth"
        return "face"
    if name.startswith(("cf_j_", "cf_s_", "cf_d_")):
        return "deform"
    return "helper"
