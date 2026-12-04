"""KK's body shape rules: how the card's body sliders move the body's bones (ADR 0008).

A port of the game's `ShapeBodyInfoFemale.Update` and `UpdateAlways`, which every character runs on
its body skeleton (male bodies too, kk-spike.md 7), for cards whose `typeBone` is 0: the game's own
corrections for other bone types are left out, and a card with another `typeBone` is refused
(characters/body.py). `s` holds the source values the sliders give (shape.py), `d` the destination
bones' local transforms, each with `pos`, `rot` (Euler degrees, set whole) and `scl` lists.
Generated from the game's code by a one-off script, then reviewed; edit by hand from here on.
"""

# The destination bones, by the game's index (ShapeBodyInfoFemale.DstName).
DST = (
    'cf_n_height', 'cf_s_hand_L', 'cf_s_hand_R', 'cf_s_head', 'cf_s_neck', 'cf_s_spine03',
    'cf_s_shoulder02_L', 'cf_s_shoulder02_R', 'cf_s_arm01_L', 'cf_s_arm01_R', 'cf_s_arm02_L', 'cf_s_arm02_R',
    'cf_s_arm03_L', 'cf_s_arm03_R', 'cf_s_forearm01_L', 'cf_s_forearm01_R', 'cf_s_forearm02_L', 'cf_s_forearm02_R',
    'cf_s_wrist_L', 'cf_s_wrist_R', 'cf_s_spine02', 'cf_s_spine01', 'cf_s_waist01', 'cf_s_waist02',
    'cf_s_siri_L', 'cf_s_siri_R', 'cf_s_thigh01_L', 'cf_s_thigh01_R', 'cf_s_thigh02_L', 'cf_s_thigh02_R',
    'cf_s_thigh03_L', 'cf_s_thigh03_R', 'cf_s_leg01_L', 'cf_s_leg01_R', 'cf_s_leg02_L', 'cf_s_leg02_R',
    'cf_s_leg03_L', 'cf_s_leg03_R', 'cf_d_kokan', 'cf_s_bust00_L', 'cf_d_bust01_L', 'cf_d_bust02_L',
    'cf_d_bust03_L', 'cf_s_bust01_L', 'cf_s_bust02_L', 'cf_s_bust03_L', 'cf_hit_bust02_L', 'cf_d_bnip01_L',
    'cf_s_bnip01_L', 'cf_s_bnip025_L', 'cf_s_bnip015_L', 'cf_s_bnip02_L', 'cf_s_bnipacc_L', 'cf_s_bust00_R',
    'cf_d_bust01_R', 'cf_d_bust02_R', 'cf_d_bust03_R', 'cf_s_bust01_R', 'cf_s_bust02_R', 'cf_s_bust03_R',
    'cf_hit_bust02_R', 'cf_d_bnip01_R', 'cf_s_bnip01_R', 'cf_s_bnip025_R', 'cf_s_bnip015_R', 'cf_s_bnip02_R',
    'cf_s_bnipacc_R', 'cf_hit_siri_L', 'cf_hit_siri_R', 'cf_hit_waist_L', 'cf_hit_berry', 'cf_hit_spine02_L',
    'cf_hit_shoulder_L', 'cf_hit_shoulder_R', 'cf_hit_arm_L', 'cf_hit_arm_R', 'cf_hit_spine01', 'cf_d_sk_top',
    'cf_d_sk_00_00', 'cf_d_sk_01_00', 'cf_d_sk_02_00', 'cf_d_sk_03_00', 'cf_d_sk_04_00', 'cf_d_sk_05_00',
    'cf_d_sk_06_00', 'cf_d_sk_07_00',
)

# The source values, by the game's index (ShapeBodyInfoFemale.SrcName): the names of cf_anmShapeBody's
# keyed transforms that cf_custombody's categories set.
SRC = (
    'cf_a_height', 'cf_a_height_aid', 'cf_a_head', 'cf_a_neck', 'cf_a_spine03', 'cf_a_shoulder',
    'cf_a_shoulder_L_aid03', 'cf_a_shoulder_R_aid03', 'cf_a_arm_L_aid03', 'cf_a_arm_R_aid03', 'cf_a_arm02', 'cf_a_arm03_blend01',
    'cf_a_arm03_blend02', 'cf_a_farm01', 'cf_a_farm02_blend01', 'cf_a_farm02_blend03', 'cf_a_farm03', 'cf_a_spine02',
    'cf_a_spine02_aid_berry', 'cf_a_spine01', 'cf_a_berry', 'cf_a_waist01', 'cf_a_waist02', 'cf_a_siri',
    'cf_a_thigh01_L', 'cf_a_thigh01_L_aid', 'cf_a_thigh01_R', 'cf_a_thigh01_R_aid', 'cf_a_thigh02_L_blend01', 'cf_a_thigh02_L_blend03',
    'cf_a_thigh02_R_blend01', 'cf_a_thigh02_R_blend03', 'cf_a_thigh03_L', 'cf_a_thigh03_R', 'cf_a_leg01_L', 'cf_a_leg01_R',
    'cf_a_leg02_L', 'cf_a_leg02_R', 'cf_a_leg03', 'cf_a_dan', 'cf_a_bust_ty', 'cf_a_bust00_aid03_sz',
    'cf_a_bust00_aid02_sz', 'cf_a_bust_L_ry', 'cf_a_bust_rx', 'cf_a_bust01_size', 'cf_a_bust_L_tx', 'cf_a_bust02_size',
    'cf_a_bust_tz', 'cf_a_bust03_size', 'cf_a_bust01_shape1', 'cf_a_bust02_shape1', 'cf_a_bust03_shape1', 'cf_a_hit_bust_shape1',
    'cf_a_hit_bust_shape2', 'cf_a_bnip01', 'cf_a_bnip01_size', 'cf_a_d_bnip01_size', 'cf_a_bnip02_size', 'cf_a_bnip015_size',
    'cf_a_bnip02', 'cf_a_bnipacc_stand', 'cf_a_bnipacc_size', 'cf_a_bust_R_ry', 'cf_a_bust_R_tx', 'cf_a_hit_siri_shape1',
    'cf_a_hit_siri_shape2', 'cf_a_hit_siri_shape3', 'cf_a_hit_siri_shape4', 'cf_a_hit_siri_shape5', 'cf_a_hit_siri_shape6', 'cf_a_hit_waist_shape1',
    'cf_a_hit_waist_shape2', 'cf_a_hit_waist_shape3', 'cf_a_hit_spinety_shape', 'cf_a_hit_waist_shape4', 'cf_a_hit_waist_shape5', 'cf_a_hit_berry_shape',
    'cf_a_hit_berry_shape2', 'cf_a_hit_berry_shape3', 'cf_a_hit_spine02_shape1', 'cf_a_hit_spine02_shape2', 'cf_a_hit_spine02_shape3', 'cf_a_hit_shoulder_shape1',
    'cf_a_hit_shoulder_shape2', 'cf_a_hit_shoulder_shape3', 'cf_a_hit_arm_shape2', 'cf_a_hit_arm_shape3', 'cf_a_hit_arm_shape4', 'cf_a_hit_spine01_shape1',
    'cf_a_hit_spine01_shape2', 'cf_a_sk_00_00', 'cf_a_sk_00_01', 'cf_a_sk_berry', 'cf_a_sk_thigh01_sz', 'cf_a_sk_01_00',
    'cf_a_sk_01_01', 'cf_a_sk_thigh01_sx', 'cf_a_sk_02_00', 'cf_a_sk_02_01', 'cf_a_sk_siri', 'cf_a_sk_03_00',
    'cf_a_sk_03_01', 'cf_a_sk_04_00', 'cf_a_sk_04_01', 'cf_a_sk_05_00', 'cf_a_sk_05_01', 'cf_a_sk_06_00',
    'cf_a_sk_06_01', 'cf_a_sk_07_00', 'cf_a_sk_07_01',
)

# The male body's head and neck are scaled down (ShapeBodyInfoFemale.InitShapeInfo, sex 0).
MALE_HEAD = 0.91
MALE_NECK = 0.91


def update(s, d, correct_head=1.0, correct_neck=1.0, mask=7):  # noqa: C901 (the game's own shape)
    if mask & 4:
        if 0 in d:
            v = d[0]
            v.scl[:] = [s[0].scl[0], s[0].scl[1], s[0].scl[2]]
        if 1 in d:
            v = d[1]
            v.scl[:] = [s[1].scl[0], s[1].scl[1], s[1].scl[2]]
        if 2 in d:
            v = d[2]
            v.scl[:] = [s[1].scl[0], s[1].scl[1], s[1].scl[2]]
        if 3 in d:
            v = d[3]
            v.pos[1] = s[2].pos[1]
            v.scl[:] = [s[2].scl[0] * s[1].scl[0] * correct_head, s[2].scl[1] * s[1].scl[1] * correct_head, s[2].scl[2] * s[1].scl[2] * correct_head]
        if 4 in d:
            v = d[4]
            v.pos[1] = 0
            v.pos[2] = s[3].pos[2]
            v.rot[:] = [0, 0, 0]
            v.scl[:] = [s[3].scl[0] * s[1].scl[0] * correct_neck, 1, s[3].scl[2] * s[1].scl[2] * correct_neck]
        if 5 in d:
            v = d[5]
            v.pos[2] = s[4].pos[2]
            v.rot[:] = [0, 0, 0]
            v.scl[:] = [s[4].scl[0] * s[1].scl[0], 1, s[4].scl[2] * s[1].scl[2]]
        if 6 in d:
            v = d[6]
            v.pos[0] = s[6].pos[0] + s[5].pos[0]
            v.pos[1] = s[5].pos[1]
            v.pos[2] = 0
            v.scl[:] = [s[5].scl[0], s[5].scl[1] * s[1].scl[1], s[5].scl[2] * s[6].scl[2] * s[1].scl[2]]
        if 7 in d:
            v = d[7]
            v.pos[0] = s[7].pos[0] - s[5].pos[0]
            v.pos[1] = s[5].pos[1]
            v.pos[2] = 0
            v.scl[:] = [s[5].scl[0], s[5].scl[1] * s[1].scl[1], s[5].scl[2] * s[7].scl[2] * s[1].scl[2]]
        if 8 in d:
            v = d[8]
            v.pos[0] = s[8].pos[0]
            v.pos[1] = s[5].pos[1]
            v.scl[:] = [1, s[5].scl[1] * s[1].scl[1], s[5].scl[2] * s[8].scl[2] * s[1].scl[2]]
        if 9 in d:
            v = d[9]
            v.pos[0] = s[9].pos[0]
            v.pos[1] = s[5].pos[1]
            v.scl[:] = [1, s[5].scl[1] * s[1].scl[1], s[5].scl[2] * s[9].scl[2] * s[1].scl[2]]
        if 10 in d:
            v = d[10]
            v.pos[1] = s[10].pos[1]
            v.pos[2] = s[10].pos[2]
            v.scl[:] = [1, s[10].scl[1] * s[1].scl[1], s[10].scl[2] * s[1].scl[2]]
        if 11 in d:
            v = d[11]
            v.pos[1] = s[10].pos[1]
            v.pos[2] = s[10].pos[2]
            v.scl[:] = [1, s[10].scl[1] * s[1].scl[1], s[10].scl[2] * s[1].scl[2]]
        if 12 in d:
            v = d[12]
            v.pos[1] = 0
            v.scl[:] = [1, s[11].scl[1] * s[12].scl[1] * s[1].scl[1], s[11].scl[2] * s[12].scl[2] * s[1].scl[2]]
        if 13 in d:
            v = d[13]
            v.pos[1] = 0
            v.scl[:] = [1, s[11].scl[1] * s[12].scl[1] * s[1].scl[1], s[11].scl[2] * s[12].scl[2] * s[1].scl[2]]
        if 14 in d:
            v = d[14]
            v.pos[1] = 0
            v.scl[:] = [1, s[13].scl[1] * s[1].scl[1], s[13].scl[2] * s[1].scl[2]]
        if 15 in d:
            v = d[15]
            v.pos[1] = 0
            v.scl[:] = [1, s[13].scl[1] * s[1].scl[1], s[13].scl[2] * s[1].scl[2]]
        if 16 in d:
            v = d[16]
            v.rot[:] = [0, 0, 0]
            v.scl[:] = [1, s[14].scl[1] * s[15].scl[1] * s[1].scl[1], s[14].scl[2] * s[15].scl[2] * s[1].scl[2]]
        if 17 in d:
            v = d[17]
            v.rot[:] = [0, 0, 0]
            v.scl[:] = [1, s[14].scl[1] * s[15].scl[1] * s[1].scl[1], s[14].scl[2] * s[15].scl[2] * s[1].scl[2]]
        if 18 in d:
            v = d[18]
            v.scl[:] = [1, s[16].scl[1] * s[1].scl[1], s[16].scl[2] * s[1].scl[2]]
        if 19 in d:
            v = d[19]
            v.scl[:] = [1, s[16].scl[1] * s[1].scl[1], s[16].scl[2] * s[1].scl[2]]
        if 20 in d:
            v = d[20]
            v.pos[2] = s[17].pos[2] + s[18].pos[2]
            v.scl[:] = [s[17].scl[0] * s[1].scl[0], 1, s[17].scl[2] * s[1].scl[2] * s[18].scl[2]]
        if 21 in d:
            v = d[21]
            v.pos[1] = s[19].pos[1] + s[20].pos[1]
            v.pos[2] = s[19].pos[2] + s[20].pos[2]
            v.rot[:] = [s[20].rot[0], 0, 0]
            v.scl[:] = [s[19].scl[0] * s[1].scl[0] * s[20].scl[0], s[20].scl[1], s[19].scl[2] * s[1].scl[2] * s[20].scl[2]]
        if 22 in d:
            v = d[22]
            v.pos[1] = s[20].pos[1]
            v.pos[2] = s[21].pos[2] + s[20].pos[2]
            v.rot[:] = [s[20].rot[0], 0, 0]
            v.scl[:] = [s[21].scl[0] * s[1].scl[0] * s[20].scl[0], s[20].scl[1], s[21].scl[2] * s[1].scl[2] * s[20].scl[2]]
        if 23 in d:
            v = d[23]
            v.pos[2] = s[22].pos[2]
            v.scl[:] = [s[22].scl[0] * s[1].scl[0], 1, s[22].scl[2] * s[1].scl[2]]
        if 24 in d:
            v = d[24]
            v.pos[0] = 0
            v.pos[1] = s[23].pos[1]
            v.pos[2] = s[23].pos[2] + s[22].pos[2] * 0.3
            v.rot[:] = [s[23].rot[0], 0, 0]
            v.scl[:] = [s[23].scl[0] + (-1 + s[22].scl[0]) * 0.5, s[23].scl[1], s[23].scl[2] + (-1 + s[22].scl[2]) * 0.5 + (-1 + s[21].scl[2]) * 0.5]
        if 25 in d:
            v = d[25]
            v.pos[0] = 0
            v.pos[1] = s[23].pos[1]
            v.pos[2] = s[23].pos[2] + s[22].pos[2] * 0.3
            v.rot[:] = [s[23].rot[0], 0, 0]
            v.scl[:] = [s[23].scl[0] + (-1 + s[22].scl[0]) * 0.5, s[23].scl[1], s[23].scl[2] + (-1 + s[22].scl[2]) * 0.5 + (-1 + s[21].scl[2]) * 0.5]
        if 26 in d:
            v = d[26]
            v.pos[0] = s[24].pos[0] + s[25].pos[0]
            v.pos[2] = s[24].pos[2]
            v.rot[:] = [s[24].rot[0], 0, s[24].rot[2]]
            v.scl[:] = [s[24].scl[0] * s[25].scl[0] * s[1].scl[0], 1, s[24].scl[2] * s[25].scl[2] * s[1].scl[2]]
        if 27 in d:
            v = d[27]
            v.pos[0] = s[26].pos[0] + s[27].pos[0]
            v.pos[2] = s[26].pos[2]
            v.rot[:] = [s[26].rot[0], 0, s[26].rot[2]]
            v.scl[:] = [s[26].scl[0] * s[27].scl[0] * s[1].scl[0], 1, s[26].scl[2] * s[27].scl[2] * s[1].scl[2]]
        if 28 in d:
            v = d[28]
            v.pos[0] = s[28].pos[0] + s[29].pos[0]
            v.pos[2] = s[28].pos[2] + s[29].pos[2]
            v.scl[:] = [s[28].scl[0] * s[29].scl[0] * s[1].scl[0], 1, s[28].scl[2] * s[29].scl[2] * s[1].scl[2]]
        if 29 in d:
            v = d[29]
            v.pos[0] = s[30].pos[0] + s[31].pos[0]
            v.pos[2] = s[30].pos[2] + s[31].pos[2]
            v.scl[:] = [s[30].scl[0] * s[31].scl[0] * s[1].scl[0], 1, s[30].scl[2] * s[31].scl[2] * s[1].scl[2]]
        if 30 in d:
            v = d[30]
            v.pos[0] = s[32].pos[0]
            v.pos[2] = s[32].pos[2]
            v.rot[:] = [s[32].rot[0], 0, s[32].rot[2]]
            v.scl[:] = [s[32].scl[0] * s[1].scl[0], 1, s[32].scl[2] * s[1].scl[2]]
        if 31 in d:
            v = d[31]
            v.pos[0] = s[33].pos[0]
            v.pos[2] = s[33].pos[2]
            v.rot[:] = [s[33].rot[0], 0, s[33].rot[2]]
            v.scl[:] = [s[33].scl[0] * s[1].scl[0], 1, s[33].scl[2] * s[1].scl[2]]
        if 32 in d:
            v = d[32]
            v.pos[0] = s[34].pos[0]
            v.pos[2] = s[34].pos[2]
            v.scl[:] = [s[34].scl[0] * s[1].scl[0], 1, s[34].scl[2] * s[1].scl[2]]
        if 33 in d:
            v = d[33]
            v.pos[0] = s[35].pos[0]
            v.pos[2] = s[35].pos[2]
            v.scl[:] = [s[35].scl[0] * s[1].scl[0], 1, s[35].scl[2] * s[1].scl[2]]
        if 34 in d:
            v = d[34]
            v.pos[1] = s[36].pos[1]
            v.pos[2] = s[36].pos[2]
            v.scl[:] = [s[36].scl[0] * s[1].scl[0], 1, s[36].scl[2] * s[1].scl[2]]
        if 35 in d:
            v = d[35]
            v.pos[1] = s[37].pos[1]
            v.pos[2] = s[37].pos[2]
            v.scl[:] = [s[37].scl[0] * s[1].scl[0], 1, s[37].scl[2] * s[1].scl[2]]
        if 36 in d:
            v = d[36]
            v.scl[:] = [s[38].scl[0], 1, s[38].scl[2]]
        if 37 in d:
            v = d[37]
            v.scl[:] = [s[38].scl[0], 1, s[38].scl[2]]
        if 67 in d:
            v = d[67]
            v.pos[0] = s[65].pos[0] + s[66].pos[0] + s[67].pos[0] + s[68].pos[0] + s[69].pos[0] + s[70].pos[0]
            v.pos[1] = s[67].pos[1] + s[68].pos[1] + s[70].pos[1]
            v.pos[2] = s[65].pos[2] + s[67].pos[2] + s[70].pos[2]
            v.scl[:] = [s[65].scl[0] * s[67].scl[0] * s[68].scl[0] * s[1].scl[0] * s[70].scl[0], s[65].scl[1] * s[67].scl[1] * s[68].scl[1] * s[1].scl[1] * s[70].scl[0], s[65].scl[2] * s[67].scl[2] * s[68].scl[2] * s[1].scl[2] * s[70].scl[0]]
        if 68 in d:
            v = d[68]
            v.pos[0] = 0 - s[65].pos[0] - s[66].pos[0] - s[67].pos[0] - s[68].pos[0] - s[69].pos[0] - s[70].pos[0]
            v.pos[1] = s[67].pos[1] + s[68].pos[1] + s[70].pos[1]
            v.pos[2] = s[65].pos[2] + s[67].pos[2] + s[70].pos[2]
            v.scl[:] = [s[65].scl[0] * s[67].scl[0] * s[68].scl[0] * s[1].scl[0] * s[70].scl[0], s[65].scl[1] * s[67].scl[1] * s[68].scl[1] * s[1].scl[1] * s[70].scl[0], s[65].scl[2] * s[67].scl[2] * s[68].scl[2] * s[1].scl[2] * s[70].scl[0]]
        if 69 in d:
            v = d[69]
            v.pos[1] = s[71].pos[1] + s[72].pos[1] + s[73].pos[1] + s[74].pos[1] + s[75].pos[1] + s[76].pos[1]
            v.pos[2] = s[72].pos[2] + s[73].pos[2]
            v.scl[:] = [s[71].scl[0] * s[72].scl[0] * s[1].scl[0] * s[73].scl[0] * s[76].scl[0] * s[75].scl[0], s[71].scl[0] * s[72].scl[0] * s[1].scl[1] * s[73].scl[1] * s[76].scl[1] * s[75].scl[1], s[71].scl[0] * s[72].scl[0] * s[1].scl[2] * s[73].scl[2] * s[76].scl[2] * s[75].scl[2]]
        if 70 in d:
            v = d[70]
            v.pos[0] = s[77].pos[0]
            v.pos[1] = s[77].pos[1] + s[74].pos[1] * 2 + s[78].pos[1] + s[79].pos[1]
            v.pos[2] = s[77].pos[2] + s[78].pos[2] + s[79].pos[2]
            v.scl[:] = [s[77].scl[0] * s[78].scl[0] * s[1].scl[0] * s[79].scl[0], s[77].scl[1] * s[78].scl[1] * s[1].scl[1] * s[79].scl[1], s[77].scl[2] * s[78].scl[2] * s[1].scl[2] * s[79].scl[2]]
        if 71 in d:
            v = d[71]
            v.pos[1] = s[80].pos[1] + s[81].pos[1] + s[82].pos[1]
            v.pos[2] = s[82].pos[2]
            v.scl[:] = [s[81].scl[0] * s[82].scl[0] * s[1].scl[0], s[81].scl[1] * s[82].scl[1] * s[1].scl[1], s[81].scl[2] * s[82].scl[2] * s[1].scl[2]]
        if 72 in d:
            v = d[72]
            v.pos[0] = s[83].pos[0] + s[84].pos[0] + s[85].pos[0]
            v.pos[1] = s[83].pos[1] + s[84].pos[1] + s[85].pos[1]
            v.pos[2] = s[83].pos[2] + s[84].pos[2]
            v.scl[:] = [s[83].scl[0] * s[84].scl[0] * s[85].scl[0] * s[1].scl[0], s[83].scl[1] * s[84].scl[1] * s[85].scl[1] * s[1].scl[1], s[83].scl[2] * s[84].scl[2] * s[85].scl[2] * s[1].scl[2]]
        if 73 in d:
            v = d[73]
            v.pos[0] = 0 - s[83].pos[0] - s[84].pos[0] - s[85].pos[0]
            v.pos[1] = s[83].pos[1] + s[84].pos[1] + s[85].pos[1]
            v.pos[2] = s[83].pos[2] + s[84].pos[2]
            v.scl[:] = [s[83].scl[0] * s[84].scl[0] * s[85].scl[0] * s[1].scl[0], s[83].scl[1] * s[84].scl[1] * s[85].scl[1] * s[1].scl[1], s[83].scl[2] * s[84].scl[2] * s[85].scl[2] * s[1].scl[2]]
        if 74 in d:
            v = d[74]
            v.scl[:] = [1, s[86].scl[1] * s[87].scl[1] * s[88].scl[1] * s[1].scl[0], s[86].scl[2] * s[87].scl[2] * s[88].scl[2] * s[1].scl[0]]
        if 75 in d:
            v = d[75]
            v.scl[:] = [1, s[86].scl[1] * s[87].scl[1] * s[88].scl[1] * s[1].scl[0], s[86].scl[2] * s[87].scl[2] * s[88].scl[2] * s[1].scl[0]]
        if 76 in d:
            v = d[76]
            v.pos[2] = s[89].pos[2] + s[90].pos[2]
            v.scl[:] = [s[89].scl[0] * s[90].scl[0] * s[1].scl[0], s[89].scl[1] * s[90].scl[1] * s[1].scl[1], s[89].scl[2] * s[90].scl[2] * s[1].scl[2]]
        num83 = (s[94].rot[0] if not 180 < s[94].rot[0] else s[94].rot[0] - 360)
        num84 = (s[97].rot[0] if not 180 < s[97].rot[0] else s[97].rot[0] - 360)
        if 77 in d:
            v = d[77]
            v.scl[:] = [s[1].scl[0], s[1].scl[1], s[1].scl[2]]
        if 78 in d:
            v = d[78]
            v.pos[0] = s[91].pos[0] + s[92].pos[0]
            v.pos[2] = s[91].pos[2] + s[92].pos[2] + s[93].pos[2]
            v.rot[:] = [s[91].rot[0] + s[92].rot[0] + s[92].rot[2] + num83, s[91].rot[1], s[91].rot[2]]
        if 79 in d:
            v = d[79]
            v.pos[0] = s[95].pos[0] + s[96].pos[0] - s[93].pos[0] * 0.5
            v.pos[2] = s[95].pos[2] + s[96].pos[2] + s[93].pos[2]
            v.rot[:] = [s[95].rot[0] + s[96].rot[0] + s[96].rot[2] + num83 * 0.6 + num84 * 0.6, s[95].rot[1], s[95].rot[2]]
        if 80 in d:
            v = d[80]
            v.pos[0] = s[98].pos[0] + s[99].pos[0] + s[100].pos[0] * 0.5 - s[93].pos[0]
            v.pos[2] = s[98].pos[2] + s[99].pos[2]
            v.rot[:] = [s[98].rot[0] + s[99].rot[0] + s[99].rot[2] + num84, s[98].rot[1], s[98].rot[2]]
        if 81 in d:
            v = d[81]
            v.pos[0] = s[101].pos[0] + s[102].pos[0] + s[100].pos[0]
            v.pos[2] = s[101].pos[2] + s[102].pos[2] + s[100].pos[2]
            v.rot[:] = [s[101].rot[0] + s[102].rot[0] + s[102].rot[2] + num83 * 0.6 + num84 * 0.6 + s[100].rot[0], s[101].rot[1], s[101].rot[2]]
        if 82 in d:
            v = d[82]
            v.pos[0] = s[103].pos[0] + s[104].pos[0]
            v.pos[2] = s[103].pos[2] + s[104].pos[2] + s[100].pos[2]
            v.rot[:] = [s[103].rot[0] + s[104].rot[0] + s[104].rot[2] + num83 + s[100].rot[0], s[103].rot[1], s[103].rot[2]]
        if 83 in d:
            v = d[83]
            v.pos[0] = s[105].pos[0] + s[106].pos[0] - s[100].pos[0]
            v.pos[2] = s[105].pos[2] + s[106].pos[2] + s[100].pos[2]
            v.rot[:] = [s[105].rot[0] + s[106].rot[0] + s[106].rot[2] + num83 * 0.6 + num84 * 0.6 + s[100].rot[0], s[105].rot[1], s[105].rot[2]]
        if 84 in d:
            v = d[84]
            v.pos[0] = s[107].pos[0] + s[108].pos[0] - s[100].pos[0] * 0.5 + s[93].pos[0]
            v.pos[2] = s[107].pos[2] + s[108].pos[2]
            v.rot[:] = [s[107].rot[0] + s[108].rot[0] + s[108].rot[2] + num84, s[107].rot[1], s[107].rot[2]]
        if 85 in d:
            v = d[85]
            v.pos[0] = s[109].pos[0] + s[110].pos[0] + s[93].pos[0] * 0.5
            v.pos[2] = s[109].pos[2] + s[110].pos[2] + s[93].pos[2]
            v.rot[:] = [s[109].rot[0] + s[110].rot[0] + s[110].rot[2] + num83 * 0.6 + num84 * 0.6, s[109].rot[1], s[109].rot[2]]
    if mask & 1:
        if 39 in d:
            v = d[39]
            v.pos[1] = s[40].pos[1]
            v.pos[2] = s[41].pos[2] + s[42].pos[2] + s[43].pos[2] + s[40].pos[2] + s[44].pos[2]
            v.rot[:] = [s[44].rot[0], 0, 0]
        if 40 in d:
            v = d[40]
            v.pos[0] = s[46].pos[0]
            v.pos[1] = s[45].pos[1]
            v.pos[2] = s[45].pos[2]
            v.rot[:] = [s[45].rot[0], s[43].rot[1] + s[45].rot[1], 0]
            v.scl[:] = [s[45].scl[0], s[45].scl[1], s[45].scl[2]]
        if 41 in d:
            v = d[41]
            v.pos[1] = s[47].pos[1]
            v.pos[2] = s[47].pos[2] + s[48].pos[2]
            v.rot[:] = [s[47].rot[0], 0, 0]
            v.scl[:] = [s[47].scl[0], s[47].scl[1], s[47].scl[2]]
        if 42 in d:
            v = d[42]
            v.pos[1] = s[49].pos[1]
            v.pos[2] = s[49].pos[2] + s[48].pos[2] / 2
            v.rot[:] = [s[49].rot[0], 0, 0]
            v.scl[:] = [s[49].scl[0], s[49].scl[1], s[49].scl[2]]
        if 43 in d:
            v = d[43]
            v.pos[0] = s[50].pos[0]
            v.pos[1] = s[50].pos[1]
            v.pos[2] = s[50].pos[2]
            v.rot[:] = [s[50].rot[0], s[50].rot[1], 0]
            v.scl[:] = [s[50].scl[0], s[50].scl[1], s[48].scl[2]]
        if 44 in d:
            v = d[44]
            v.pos[0] = s[51].pos[0]
            v.pos[1] = s[51].pos[1]
            v.pos[2] = s[51].pos[2]
            v.rot[:] = [s[51].rot[0], s[51].rot[1], 0]
            v.scl[:] = [s[51].scl[0] * s[48].scl[0], s[51].scl[1] * s[48].scl[1], s[51].scl[2]]
        if 45 in d:
            v = d[45]
            v.pos[1] = s[52].pos[1]
            v.pos[2] = s[52].pos[2]
            v.rot[:] = [s[52].rot[0], 0, 0]
            v.scl[:] = [s[52].scl[0] * s[48].scl[0], s[52].scl[1] * s[48].scl[1], 1]
        if 46 in d:
            v = d[46]
            v.pos[0] = s[53].pos[0]
            v.pos[1] = s[53].pos[1]
            v.pos[2] = s[53].pos[2] + s[54].pos[2]
            v.scl[:] = [s[53].scl[0] * s[54].scl[0], s[53].scl[1] * s[54].scl[0], s[53].scl[2] * s[54].scl[0]]
        if 47 in d:
            v = d[47]
            v.pos[2] = s[55].pos[2] + s[56].pos[2]
            v.scl[:] = [s[57].scl[0], s[57].scl[0], s[57].scl[2]]
        if 48 in d:
            v = d[48]
            v.pos[2] = (0 - (s[55].pos[2] - 0.01)) * 1.2
            v.scl[:] = [s[55].scl[0] * s[56].scl[0], s[55].scl[1] * s[56].scl[1], s[55].scl[2] * s[56].scl[2]]
        if 49 in d:
            v = d[49]
            v.scl[:] = [1 / s[55].scl[0] * (s[58].scl[0] * 1.2), 1 / s[55].scl[1] * (s[58].scl[1] * 1.2), 1 / s[55].scl[2]]
        if 50 in d:
            v = d[50]
            v.pos[2] = 0.0025 + s[59].pos[2] - (s[55].pos[2] - 0.01) * 1
            v.scl[:] = [0.1 + s[59].scl[1] * s[59].scl[0], 0.1 + s[59].scl[1] * s[59].scl[0], 0.1 + s[59].scl[2] * s[59].scl[0]]
        if 51 in d:
            v = d[51]
            v.pos[2] = 0.004 + s[60].pos[2] + s[55].pos[0] + s[58].pos[2]
            v.scl[:] = [s[60].scl[0] * s[58].scl[0], s[60].scl[1] * s[58].scl[1], s[60].scl[2] * s[58].scl[2]]
        if 52 in d:
            v = d[52]
            v.pos[2] = s[61].pos[2]
            v.scl[:] = [1 * s[61].scl[0] / s[60].scl[0] / s[58].scl[0] * s[62].scl[0], 1 * s[61].scl[1] / s[60].scl[1] / s[58].scl[1] * s[62].scl[1], 1 * s[61].scl[2] / s[60].scl[2] / s[58].scl[2] * s[62].scl[2]]
    if mask & 2:
        if 53 in d:
            v = d[53]
            v.pos[1] = s[40].pos[1]
            v.pos[2] = s[41].pos[2] + s[42].pos[2] + s[43].pos[2] + s[40].pos[2] + s[44].pos[2]
            v.rot[:] = [s[44].rot[0], 0, 0]
        if 54 in d:
            v = d[54]
            v.pos[0] = s[64].pos[0]
            v.pos[1] = s[45].pos[1]
            v.pos[2] = s[45].pos[2]
            v.rot[:] = [s[45].rot[0], s[63].rot[1] - s[45].rot[1], 0]
            v.scl[:] = [s[45].scl[0], s[45].scl[1], s[45].scl[2]]
        if 55 in d:
            v = d[55]
            v.pos[1] = s[47].pos[1]
            v.pos[2] = s[47].pos[2] + s[48].pos[2]
            v.rot[:] = [s[47].rot[0], 0, 0]
            v.scl[:] = [s[47].scl[0], s[47].scl[1], s[47].scl[2]]
        if 56 in d:
            v = d[56]
            v.pos[1] = s[49].pos[1]
            v.pos[2] = s[49].pos[2] + s[48].pos[2] / 2
            v.rot[:] = [s[49].rot[0], 0, 0]
            v.scl[:] = [s[49].scl[0], s[49].scl[1], s[49].scl[2]]
        if 57 in d:
            v = d[57]
            v.pos[0] = 0 - s[50].pos[0]
            v.pos[1] = s[50].pos[1]
            v.pos[2] = s[50].pos[2]
            v.rot[:] = [s[50].rot[0], 0 - s[50].rot[1], 0]
            v.scl[:] = [s[50].scl[0], s[50].scl[1], s[48].scl[2]]
        if 58 in d:
            v = d[58]
            v.pos[0] = 0 - s[51].pos[0]
            v.pos[1] = s[51].pos[1]
            v.pos[2] = s[51].pos[2]
            v.rot[:] = [s[51].rot[0], 0 - s[51].rot[1], 0]
            v.scl[:] = [s[51].scl[0] * s[48].scl[0], s[51].scl[1] * s[48].scl[1], s[51].scl[2]]
        if 59 in d:
            v = d[59]
            v.pos[1] = s[52].pos[1]
            v.pos[2] = s[52].pos[2]
            v.rot[:] = [s[52].rot[0], 0, 0]
            v.scl[:] = [s[52].scl[0] * s[48].scl[0], s[52].scl[1] * s[48].scl[1], 1]
        if 60 in d:
            v = d[60]
            v.pos[0] = 0 - s[53].pos[0]
            v.pos[1] = s[53].pos[1]
            v.pos[2] = s[53].pos[2] + s[54].pos[2]
            v.scl[:] = [s[53].scl[0] * s[54].scl[0], s[53].scl[1] * s[54].scl[0], s[53].scl[2] * s[54].scl[0]]
        if 61 in d:
            v = d[61]
            v.pos[2] = s[55].pos[2] + s[56].pos[2]
            v.scl[:] = [s[57].scl[0], s[57].scl[0], s[57].scl[2]]
        if 62 in d:
            v = d[62]
            v.pos[2] = (0 - (s[55].pos[2] - 0.01)) * 1.2
            v.scl[:] = [s[55].scl[0] * s[56].scl[0], s[55].scl[1] * s[56].scl[1], s[55].scl[2] * s[56].scl[2]]
        if 63 in d:
            v = d[63]
            v.scl[:] = [1 / s[55].scl[0] * (s[58].scl[0] * 1.2), 1 / s[55].scl[1] * (s[58].scl[1] * 1.2), 1 / s[55].scl[2]]
        if 64 in d:
            v = d[64]
            v.pos[2] = 0.0025 + s[59].pos[2] - (s[55].pos[2] - 0.01) * 1
            v.scl[:] = [0.1 + s[59].scl[1] * s[59].scl[0], 0.1 + s[59].scl[1] * s[59].scl[0], 0.1 + s[59].scl[2] * s[59].scl[0]]
        if 65 in d:
            v = d[65]
            v.pos[2] = 0.004 + s[60].pos[2] + s[55].pos[0] + s[58].pos[2]
            v.scl[:] = [s[60].scl[0] * s[58].scl[0], s[60].scl[1] * s[58].scl[1], s[60].scl[2] * s[58].scl[2]]
        if 66 in d:
            v = d[66]
            v.pos[2] = s[61].pos[2]
            v.scl[:] = [1 * s[61].scl[0] / s[60].scl[0] / s[58].scl[0] * s[62].scl[0], 1 * s[61].scl[1] / s[60].scl[1] / s[58].scl[1] * s[62].scl[1], 1 * s[61].scl[2] / s[60].scl[2] / s[58].scl[2] * s[62].scl[2]]


def update_always(s, d, fix):
    if 38 in d:
        v = d[38]
        v.pos[2] = s[39].pos[2]
    if True:
        if 'cf_d_shoulder_L' in fix:
            x = (-0.01563369)
            fix['cf_d_shoulder_L'].pos[0] = x
        if 'cf_d_shoulder_R' in fix:
            x2 = 0.01560147
            fix['cf_d_shoulder_R'].pos[0] = x2

