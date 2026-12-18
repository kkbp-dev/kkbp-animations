# What each Game's animation data looks like

Facts read from the developer's own install, to design against. Paths are under the Game's `abdata/`. The KK spike's evidence for each is in [kk-spike.md](kk-spike.md).

## KK

### The skeleton

- `chara/oo_base.unity3d` holds the body skeleton `p_cf_body_bone`, its Avatar `cf_body_00Avatar`, the female body `p_cf_body_00`, the male body `p_cm_body_00` and the head skeleton `p_cf_head_bone`. Male bodies use `p_cf_body_bone` unchanged; male proportions come from the card's shape values through the same shape tables (`cf_anmShapeBody`, `cf_custombody`). The low-poly `p_cf_body_bone_low` (story mode's crowds) has extra `cf_dd_*` nodes.
- The SB3Utility harness exports Clips on `p_cf_body_bone`: 580 bones, which KKBP's Import Animation reads.

### Clips

- Every Clip read so far is a Generic Mecanim clip: not legacy, not compressed, 30 fps. Its curves are in the muscle clip's streamed, dense and constant parts; the plain rotation and position curve lists are empty.
- Curves are bound to Transforms (`typeID` 4) by the CRC32 of the bone's path below `p_cf_body_bone`, with attribute 1, 2 or 3 for position, rotation or scale. The skeleton's Transform tree gives the paths to hash; the Avatar's table lacks the 17 `cf_pv_*` IK pivots, which Clips animate (ADR 0007).
- Every one of the 20,305 Clips under `studio/anime/`, `custom/`, `h/anim/` and `action/` decodes: none is legacy or compressed, all but 17 are 30 fps. Some forearm and hand curves scale unevenly.
- A typical Studio Clip binds 321 bones (963 bindings); a maker pose binds 343.

### The Studio List

- `studio/info/*.unity3d` (23 bundles) hold the lists as MonoBehaviours whose `list` field is rows of strings, with a header row in Japanese:
  - `AnimeGroup_*`: group number and name.
  - `AnimeCategory_<group>_*`: category number and name.
  - `Anime_<group>_<category>_*`: number, group, category, display name, bundle path, Animator Controller and state name, such as `歩く1`, `studio/anime/00.unity3d`, `walk_run`, `f_aruki_00_00_01`.
  - `HAnime_<bundle>_<group>_<no>`: the H animations, one list per H Position and sex, one row per state. A row names a base controller and a position controller (or only one controller), a state name and the game's breast, motion-pattern and IK settings for it. Studio plays the position controller over the base, replacing base Clips by name. The female list (group 2 or 4) and the male list (3 or 5) with the same `<no>` hold one H Position's Partners, state for state; the three-character groups (13 multiple girls, 16 darkness) and lesbian (9) pair by controller name. The H scene's own lists, `h/list/*.unity3d`'s `AnimationInfo_NN`, name each H Position's controllers in one row and agree with all 71 two-character pairs.
  - `HandAnime_*`: the hand poses, as a hand controller (`cf_hand_L_00` and its right-hand twin in `studio/base/00.unity3d`) and a state such as `goo` or `scissors`. The list's first number is the hand (0 left, 1 right) and its display names are empty. A hand pose's Clip binds paths below the hand, not below `p_cf_body_bone`: Studio plays it on the hand.
  - The Studio List has no sex column: male Clips are in Character › 男 and Battle's male sets, and Summer › Action mixes both, telling them apart only by the Clip's `m_` prefix.
  - A row's "category" (中間項目) is, for `HAnime` lists, the H Position's number; `AnimeCategory_<bundle>_<group>` names a group's categories, its group only in its own name.
  - The pre-wait position (前待機, list 111) lists the Idle state of four sub-positions, all named `Idle`, each from another position controller; its fifth male row names a base controller (`khh_f_base`) its bundle doesn't hold.
- The Clips themselves are in `studio/anime/*.unity3d` (14 bundles, 840 Clips, 168 MB) and, for H, in `h/anim/{female,male,parts}/` (963 MB).
- Groups and their entries in the developer's install:

| Group | Entries | Categories |
|---|---|---|
| キャラ Character | 308 | Basic, Poses, Emotions, Walk/Run, Standing, Conversation, Chair, Chair & Desk, Floor, Eating, Action, Reaction, Lying, Live, Male, Extra 1 |
| スタジオ Studio | 89 | Japanese style, Mecha, Dance, Fantasy, Gravure, Holiday, Halloween, Christmas |
| バトル Battle | 278 | a female and a male set each of cut-ins, martial arts A and B, ki blast, sword, sword and shield, short swords, pistols, throwing, magic staff, magic book, two-handed sword, spear, hammer and scythe, rifle, bow |
| アウトドア Outdoor | 13 | Stretching, Moving around, Diving |
| サマー Summer | 23 | Poses, Action |
| アフタースクール After School | 4 | Poses |
| EC | 1 | Poses |
| H groups (Caress, Female service, Male service, Female insertion, Male insertion, Special, Lesbian, Multiple girls, Darkness) | 3,144 in `HAnime` | the H positions |
| Hand poses | 42 | — |

### Height Blends

- A Studio entry such as `f_eat_00_00` is an Animator Controller state whose 1D blend tree mixes `f_eat_00_00_S`, `_M` and `_L` by the parameter `height`, at thresholds 0, 0.5 and 1 (ADR 0004).
- `studio/anime/` has 62 such sets (sitting, eating, lying beside someone) and 11 Clips that exist only as `_M`.
- H controllers blend on their base layer by `height` and, in the loops, by `motion` (`motion1` for the lesbian positions' second girl): two patterns `…1` and `…2`, Studio's pattern slider. In this Unity version a blend node names its parameter by the parameter's name hash, not by an index. Other layers blend by `Breast` (breast size, 3 or 5 steps) and, in caress, by 2D touch positions. `speed` and `speedHand` set playback speed only.
- Story mode's `base` also blends by `Speed` (walk to run) and, in the lesbian states, by `height1`, the other character's height, as a two-height blend of nine Clips (`SS_` to `LL_`).

### The maker's poses

- `custom/custompose.unity3d` (and `custompose_14` to `_17` from the DLC): Clips under one controller, `custom_pose`. Their lists, one `cus_pose` per DLC with no header row, are in `custom/customscenelist.unity3d`: number, bundle, controller, name, state; 61 rows. The default female pose, 0 "基本", is `Stand_D_00`. Rows 47 to 51, "Ｈ１" to "Ｈ５" (`Pose_H_00` to `_04`), are NSFW poses the list doesn't mark apart (ADR 0024).

### Story mode

- `action/` (64 bundles, 378 MB): `animator/`, `playeraction/`, `mobchara/`, `fixchara/`, `list/` and others.
- `action/animator/NN.unity3d` holds the female controller `base` (147 states, 320 Clips), the protagonist's `player` (15 states) and one override controller per personality (`c-10` to `c38`), each swapping up to 11 of `base`'s Clips. The DLC bundles (14 to 50) carry a copy of `base` of their own beside their personalities' override controllers; their Clips are byte for byte `00`'s. `action/list/chara/NN.unity3d` names each personality's override controller. Six states are lesbian (`Lesbian`, `Lesbian2`, `Lesbian3` and their `_sub`); only `Lesbian3` and `Lesbian3_sub` blend by both heights. Six solo states (`Masturbation` to `Masturbation4`, `Shower`, `Toilet`) play Clips that Studio's Special H Positions also play (ADR 0024).
- `action/actioncontrol/00.unity3d`'s `actiontime_00` lists 176 actions with a Japanese label and the `base` state each plays; it names 78 states, and the rest follow them by transition.
- Story Clips are copies of their own: of 275 names shared with Studio or the maker, 18 hold the same bytes and 43 move differently (ADR 0006).

## KKS

KKS is laid out as KK is, with the differences below. The paths and the Source Lists' columns are KK's unless said otherwise.

### The skeleton and Clips

- KKS is built with Unity 2019.4.9f1, KK with 5.6.2f1. Its `chara/oo_base.unity3d` has the same `p_cf_body_bone`, bone for bone, and its Clips decode as KK's do: Generic Mecanim, all 30 fps, the same curve bindings.
- Its meshes store each vertex's bone weights in Unity 2019's way: a varying number of influences per vertex, the last weight left out where it is implied, and no weights where a mesh has one bone.
- Its Animator Controllers name a layer's motion set as `m_StateMachineSynchronizedLayerIndex`, where KK's have `m_StateMachineMotionSetIndex`.

### The Studio List

- Its Studio List holds all of KK's entries, and KK's Clips, saved again by Unity 2019: close to KK's but not the same bytes, so they have Content Hashes of their own (ADR 0027). `studio/anime/00.unity3d` alone is 810 MB and holds 5,006 Clips; decoding it takes about 4 GB.
- 897 animation entries play a Clip (728 female, 169 male) and 42 are hand poses. Category (17, 14) is male; (12, 22) and (12, 66) mix both sexes, as KK's Summer › Action does.
- New H groups, beside KK's: 19 and 20 service, 21 and 22 insertion, 23 special, 24 multiple girls, 26 and 27 insertion. Their lists name a sex by group, not by folder: 1, 2, 4, 6, 19, 21, 23 and 26 are female, 3, 5, 20, 22 and 27 male.
- 155 H Positions (the H scene's lists name each three-character one twice, as it is and with the girls swapped, so they have no name of their own): 118 of two characters, 21 of one and 16 of three. H EX's groups 26 and 27 are insertion but for a few positions, listed in the Game's data: 279 is service, and 285 to 289 are lists of their own: 285 and 286 one character each (special), and 287 (male), 288 and 289 (female) one multiple-girls position.
- The H scene's lists, `h/list/*.unity3d`'s `AnimationInfo`, are MonoBehaviours whose `param` rows name a position's controllers as `{assetpath, file}` pairs, not TextAssets.

### The maker's poses

- The maker's list is a folder, `custom/customscenelist/`, of one bundle per DLC: 71 poses, the first `Stand_D_00`.

### Story mode

- Story mode's NSFW states are KK's plus `Masturbation3_idle` and `Masturbation10` to `Masturbation13` (with `Masturbation11_idle`).

### Cards

- A KKS card's mark is `【KoiKatuCharaSun】`. KKS's own loader turns a KK card's outfits after the first back to their defaults, and HF Patch's plugins move the rest, so the Built-in Cards for KKS were made once in the game from KK's, outfits copied back as they were.

## SVS

To be read in Phase 8. Its skeleton differs from KK's and KKS's, and KKBP gives it its own Rig.
