"""apply.switches: the Rig's switches a Pose is made with (kkbp-dev/kkbp-animations#9), on a stand-in Rig."""

from types import SimpleNamespace

from kkbp_animations.apply import switches


class Bones(dict):
    def __iter__(self):
        return iter(self.values())


class _Bone(dict):
    def __init__(self, name, props):
        super().__init__(props)
        self.name = name


def rig():
    names = {f"{limb}_parent": {"IK_FK": 0.0} for limb in switches.LIMBS}
    names["torso"] = {"neck_follow": 0.5, "head_follow": 0.0}
    names |= {"IndexFinger1_ik_L": {"FK_IK": 1.0}, "IndexFinger1_L": {}, "IndexFinger1_ik_R": {"FK_IK": 1.0},
              "IndexFinger1_R": {}, "cf_j_sk_00_00_ik": {"FK_IK": 1.0}, "cf_j_sk_00_00": {}}
    return SimpleNamespace(pose=SimpleNamespace(bones=Bones({n: _Bone(n, p) for n, p in names.items()})))


def test_a_chains_ik_control_pairs_with_its_fk_control():
    assert switches.fk_control("IndexFinger1_ik_L") == "IndexFinger1_L"
    assert switches.fk_control("cf_j_sk_00_00_ik") == "cf_j_sk_00_00"
    assert switches.fk_control("torso") == "torso"


def test_a_body_pose_switches_limbs_follows_and_the_chains_it_keys():
    v = switches.values(rig(), {"IndexFinger1_L", "IndexFinger1_R", "torso"}, body=True)
    assert v['pose.bones["Left arm_parent"]["IK_FK"]'] == ("Left arm_parent", "IK_FK", 1.0)
    assert v['pose.bones["torso"]["neck_follow"]'][2] == 1.0 and v['pose.bones["torso"]["head_follow"]'][2] == 1.0
    assert v['pose.bones["IndexFinger1_ik_L"]["FK_IK"]'][2] == 0.0
    assert 'pose.bones["cf_j_sk_00_00_ik"]["FK_IK"]' not in v   # the skirt isn't keyed: a user's IK stays
    assert len(v) == 4 + 2 + 2


def test_a_hand_pose_switches_only_its_own_chains():
    v = switches.values(rig(), {"IndexFinger1_L"}, body=False)
    assert list(v) == ['pose.bones["IndexFinger1_ik_L"]["FK_IK"]']


def test_set_all_sets_the_values_and_a_missing_switch_is_left_out():
    r = rig()
    del r.pose.bones["torso"]["head_follow"]
    v = switches.values(r, {"IndexFinger1_R"}, body=True)
    assert 'pose.bones["torso"]["head_follow"]' not in v
    switches.set_all(r, v)
    assert r.pose.bones["Right leg_parent"]["IK_FK"] == 1.0 and r.pose.bones["IndexFinger1_ik_R"]["FK_IK"] == 0.0
    assert r.pose.bones["IndexFinger1_ik_L"]["FK_IK"] == 1.0
