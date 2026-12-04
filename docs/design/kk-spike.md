# KK spike (Phase 1)

What the throwaway scripts in `spike/` (deleted with Phase 3; see git history before it) found in the developer's KK install, and the decisions it settles. Terms are in [CONTEXT.md](../../CONTEXT.md); paths are under the Game's `abdata/`. Counts are from one install (base game plus the official DLC the HF Patch adds).

Status: done; the user accepted the decisions at the end on 2026-12-03.

## 1. Decoding Clips in Python

`spike/kkclip.py` ports AssetStudio's AnimationClip converter (MIT) onto UnityPy 1.25.4:

- The muscle clip's curves are numbered streamed first, then dense, then constant. Each `GenericBinding` takes as many curves as its attribute has components (position 3, rotation 4, scale 3, euler 3; anything else 1).
- **Streamed:** the clip's `uint` array is a run of frames, each a time, a key count and keys of (curve index, four cubic coefficients). The first and last frames are Unity's sentinels and are skipped. A key's value at time `t` is `((a·dt + b)·dt + c)·dt + d` with `dt` = `t` minus the key's time, until the curve's next key. This is Unity's own evaluation; AssetStudio's Hermite slopes give the same curve.
- **Dense:** `m_FrameCount` × `m_CurveCount` samples at `m_SampleRate` from `m_BeginTime`, read linearly between samples.
- **Constant:** one value per curve for the whole Clip.

`Stand_D_00` (the maker's default pose) uses all three at once: 305 streamed, 45 dense and 3,080 constant curves over 343 bones (each bone: position, rotation and scale). Compared with the SB3Utility harness's FBX of the same Clip (`spike/bl_compare_local.py`, each bone's local change from rest, so the two files' axes and bone orientations drop out):

| Bone's rotation curves | Bones | Largest difference |
|---|---|---|
| constant | 268 | 0.0000° and 7 µm |
| dense | 1 | 0.0000° |
| streamed | 57 | 0.0000° at the bone's own key times; up to 0.18° between them |
| `cf_pv_*` (IK pivots) | 17 | up to 85°: SB3Utility leaves them unanimated (point 2) |

Between streamed keys the FBX holds only the keys, and Blender's FBX importer interpolates them its own way; the decoder evaluates Unity's cubic. In world space the hands and fingers differ by up to 1.3° more, because the Clip scales the forearm (0.92, 1, 1) and the hand (1, 0.9, 0.9) unevenly, which the FBX's bone axes can't carry exactly; the decoder composes the transforms as Unity does.

Every AnimationClip under `studio/anime/`, `custom/`, `h/anim/` and `action/` (20,305 Clips) decodes without an error (`spike/survey_clips.py`): none is legacy or compressed, all but 17 are 30 fps, and one binding in the whole set is an euler curve. Opening and reading the bundles took about four minutes on the development machine, three of them for `h/anim/` (17,190 Clips, 963 MB).

## 2. Path hashes and bone names

- A binding's `path` is the CRC32 of the bone's Transform path below `p_cf_body_bone` (`cf_j_root/cf_n_height/cf_j_hips`), so hashing the skeleton's own Transform tree names every body binding: all 343 of `Stand_D_00`'s.
- The Avatar `cf_body_00Avatar`'s TOS (hash → path) is **not** enough: it lacks the 17 `cf_pv_*` IK pivots (which Clips do animate) and has 50 paths of mesh objects that aren't bones. SB3Utility names bones through the TOS, which is why its FBX leaves the pivots at rest.
- Some Clips also bind paths that only `p_cf_body_bone_low` has, the low-poly skeleton story mode uses for crowds (`cf_dd_arm02_R`, `cf_dd_thigh02_L`, `k_f_armup*` below them): 4 bindings in 223 Studio Clips, 12 in story mode's. On `p_cf_body_bone` the game ignores them.
- `h/anim/parts/` (542 Clips) and a few H Clips with 1 to 4 bindings animate H items and hands, not the body.

## 3. A faceless Export Bundle from the game files

`spike/faceless_bundle.py` writes a KKBP Export Bundle (Schema Version 1.3) from `chara/oo_base.unity3d`, `chara/mm_base.unity3d` (the body's material and textures) and `chara/bo_head_00.unity3d` (the face mesh), with no card. KKBP's `open_bundle` accepts it with no warnings, and KKBP imports it unchanged. Step by step:

| Bundle | KKBP Core Import | Built-in Hooks (defaults) |
|---|---|---|
| Body only: `p_cf_body_bone` and `o_body_a` | Imports | **Rigify fails**: it tells the head from an accessory by its child, the Eye Controller, which KKBP makes only from the `left_eye` and `right_eye` bones |
| + `p_cf_head_bone` and the face mesh `cf_O_face` with a material of its own (role `face`, no textures) | Imports | Rigify builds the rig (1,186 bones); its head-track target is placed from the eyelid vertex groups (`cf_J_Eye07_s_*`), which only the face mesh has. **Everything renders transparent** |
| + a `main` texture | Imports | Still transparent |
| + `main` `light` and `dark` variants | Imports | **Draws in KKBP's own shading**, with outlines and the rig |

So nothing in KKBP's import has to change. What a faceless Reference Character needs from the Extractor:

- **The head skeleton and the face mesh's geometry and weights**, under `cf_s_head` as the game parents it. "Faceless" means no face textures, eyes, eyebrows, eyelines, teeth, tongue, tears or expressions; Rigify warns only that there are no face controls.
- **`main` with its `light` and `dark` variants** on the body and the blank face. KKBP's KK Template Set uses "KK Light Dark" for every material with them, and its Transparent fallback without. KKBP's in-game exporter bakes those variants with the game's shader; the Extractor has to make them. The female prefab's body material has no `_MainTex` at all: the game composites the skin with its `create_body` Create Material from the card's colours.
- **Bone Roles and Groups.** The spike copied them by id from the KK Golden Sample. The game marks none of them; the Extractor needs a table of bone names to roles, in one place.
- **The card's body shape.** Without a card the body has the prefab's rest proportions. Shape sliders move the `cf_s_*`/`cf_d_*` bones through `cf_anmShapeBody` (point 7), and 14 breast bones' bind poses differ from the skeleton's rest.
- Hit boxes (`cf_hit_*`, `aga_*`) are left out, as KKBP's exporter does.

## 4. Retargeting one Clip

`spike/bl_retarget_compare.py` puts `Stand_D_00` on the faceless female's Rig twice: (A) KKBP's Import Animation fed the harness's FBX, and (B) KKBP's same retarget (`tools/animation._retarget`) fed the decoded Clip, as a parentless armature whose bones carry the Clip's world transforms composed as Unity does. Both map the same 69 controls, and no frame needs the slow per-depth posing.

| Controls | Largest difference over 41 frames |
|---|---|
| Body, arms, legs, head (49) | 0.20° (between streamed keys, as in point 1) |
| Wrists and fingers (20) | 1.31° (the forearm's and hand's uneven scale, as in point 1) |
| Any control's position | 3.3 mm |

So KKBP's retarget needs only a source armature with the game's bone names; it doesn't care whether that came from an FBX.

## 5. Story mode's lists

- `action/animator/NN.unity3d` (one per DLC number) holds the female controller `base` (147 states, 320 Clips), the protagonist's `player` (15 states) and one `AnimatorOverrideController` per personality, `c-10` to `c38`, which swaps 0 to 11 of `base`'s Clips for the personality's own (`f_stand_00_00` → `Stand_08_01`).
- `action/list/chara/NN.unity3d` names each personality's override controller: rows of `MotionBundle`, `MotionAsset` and `Personality`.
- `action/actioncontrol/00.unity3d`'s `actiontime_00` gives 176 actions (id, Japanese label, action, `base` state, duration). They name 78 of `base`'s states; the other 69 are follow-on states (`Dinner 0`, `Club_Swim2 2`) reached by transitions.
- `base` blends by `height` (Height Blends), by `Speed` (walk to run in `Locomotion`), and in the lesbian states by `height1`, the other character's height: a two-height blend of nine Clips, `SS_WLoop` to `LL_WLoop`.
- Story Clips are objects of their own. Of 344 Clip names in `action/animator/00`, 275 are also Studio or maker names, but only 18 hold the same bytes. Decoded and compared, 130 move the same (within 0.5° and 2 mm), 102 within 5°, and 43 differ: in length, in the bones they bind, or by a turn of the root.

## 6. H controllers and Partners

**How Studio plays an H row** (from the game's code, `Studio.OCIChar.LoadAnime`): it loads the row's base controller (`khs_f_base`), then the position controller (`khs_f_00`) over it, replacing each base Clip by the position's Clip of the same name (`Illusion.Utils.Animator.SetupAnimatorOverrideController`), and plays the row's state. Position controllers' Clip names are unique; base controllers are placeholders, and reuse names (`khh_f_base`: 1,040 Clips, 425 names). Rows with only one controller (the lesbian, masturbation and peeping positions) play it directly.

**What the controllers blend by**, on the base layer:

- `height`, the character's height slider: every H state is a Height Blend (`S_`, `M_`, `L_`).
- `motion`, Studio's "pattern" slider (and in the H scene a value that drifts): the loops mix two variants, `WLoop1` and `WLoop2`. A row's "motion fluctuation" column says whether it has them.
- `height1`, the other character's height, in story mode's lesbian states (point 5).

On other layers: synced layers blend the same states by `Breast` (breast size, 3 or 5 steps), switched on by a row's "breast layer" column; the caress positions add one layer per touch, blending by `Breast` and by 2D touch positions (`muneL_X`/`muneL_Y` and so on). `speed` and `speedHand` only set playback speed.

**Partners.** Each `HAnime_<bundle>_<group>_<no>` list is one H position for one sex, and its rows are the position's states. The groups are 1 caress, 2 and 3 female and male service, 4 and 5 female and male insertion, 6 special, 9 lesbian, 13 multiple girls, 16 darkness.

- Two-character positions: the female list (group 2 or 4) and the male list (3 or 5) with the same `<no>` have the same states in the same order. All 71 such pairs agree with the H scene's own lists, `h/list/*.unity3d`'s `AnimationInfo_NN`, where one row names a position's male and female controllers (and its Japanese name, such as 正常位).
- Three-character positions have no single partner: multiple girls is one male and two female lists (`khh3_m_00`, `khh3_f_00_00`, `khh3_f_00_01`), darkness two male and one female; lesbian pairs two female lists (`khr_f_00_00`, `khr_f_00_01`). They pair by controller name and consecutive numbers.
- Caress and the special positions are one character alone.

## 7. Male bodies

Male bodies use `p_cf_body_bone` unchanged. The game's code names no other body skeleton; the male body prefab's 549 bone Transforms equal the female's; and both bodies' bind poses agree within 0.0015 units (the male body adds three `cm_J_dan_f_*` bones, which `p_cf_body_bone` already has). Both sexes run `ChaControl.InitShapeBody` with the same tables (`cf_anmShapeBody`, `cf_custombody`), so male proportions come from the card's shape values: on the prefab's rest the male body is as slim as the female's.

## Decisions it settles

1. **Clips are told apart by their decoded content** (ADR 0006): two Clips are one asset only with the same length and curves within 0.5° and 2 mm on every frame. Names don't decide it (points 5 and 6).
2. **Bone paths resolve through `p_cf_body_bone`'s Transform tree** (ADR 0007). The `cf_pv_*` pivots are decoded but not retargeted yet; bindings only `p_cf_body_bone_low` has are dropped and counted (point 2).
3. **A faceless Reference Character keeps its head skeleton and the face mesh's shape** (ADR 0008), with no face textures, eyes or expressions. The Extractor writes `main` with `light` and `dark` variants for the body and the blank face, composited from the `create_body` inputs and the Built-in Card's colours, applies the card's body shape through `cf_anmShapeBody`, and gives Bone Roles from one table of names. How the variants are made is Phase 3 design. KKBP's import doesn't change (point 3).
4. **Blends** (D5): the `height`+`height1` blends are Height Blends with the other character at `M`; the H loops' two `motion` patterns and the members of story mode's `Speed` blend are assets of their own; the breast-size layers and the caress touch layers are left out of v1 (points 5 and 6).
5. **Partners** (D6) come from the H scene's `AnimationInfo` lists, rows paired by state name; a three-character H Position gives two Partners. CONTEXT.md gains **H Position** (point 6).
6. **Story mode's Source List** (D3) is every Clip `base`, `player` and the personalities' override controllers use, tagged with `actiontime`'s label where it names the state and with the personality for a personality's own Clip (point 5).
7. **KKBP's public retarget** (D9) takes any source armature whose bones carry the game's names; the Builder builds it from the Clip Bundle with world transforms composed as Unity does (point 4).
8. **Tolerances** (D25): the retarget matches KKBP's Import Animation fed the harness's FBX within 0.25° on the body and 1.5° on the hands and fingers (points 1 and 4).
9. **The spike's scripts** stayed in `spike/` until the Phase 3 Extractor replaced them; they are deleted, and git history keeps them.
