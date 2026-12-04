# What each Game's animation data looks like

Facts read from the developer's own install, to design against. Paths are under the Game's `abdata/`. Anything marked _spike_ is still to be confirmed in Phase 1.

## KK

### The skeleton

- `chara/oo_base.unity3d` holds the body skeleton `p_cf_body_bone`, its Avatar `cf_body_00Avatar`, the female body `p_cf_body_00`, the male body `p_cm_body_00` and the head skeleton `p_cf_head_bone`. Whether male bodies use `p_cf_body_bone` unchanged: _spike_.
- The SB3Utility harness exports Clips on `p_cf_body_bone`: 580 bones, which KKBP's Import Animation reads.

### Clips

- Every Clip read so far is a Generic Mecanim clip: not legacy, not compressed, 30 fps. Its curves are in the muscle clip's streamed, dense and constant parts; the plain rotation and position curve lists are empty.
- Curves are bound to Transforms (`typeID` 4) by a hash of the bone's path, with attribute 1, 2 or 3 for position, rotation or scale. The Avatar and the skeleton give the paths to hash.
- A typical Studio Clip binds 321 bones (963 bindings); a maker pose binds 343.

### The Studio List

- `studio/info/*.unity3d` (23 bundles) hold the lists as MonoBehaviours whose `list` field is rows of strings, with a header row in Japanese:
  - `AnimeGroup_*`: group number and name.
  - `AnimeCategory_<group>_*`: category number and name.
  - `Anime_<group>_<category>_*`: number, group, category, display name, bundle path, Animator Controller and state name, such as `歩く1`, `studio/anime/00.unity3d`, `walk_run`, `f_aruki_00_00_01`.
  - `HAnime_*`: the H animations. Each row names two bundle and controller pairs, a state name and the game's breast and hand settings for it. Each row is for one sex; how a female row and a male row pair up into Partners: _spike_.
  - `HandAnime_*`: the hand poses, as a hand controller (`cf_hand_L_00` and its right-hand twin in `studio/base/00.unity3d`) and a state such as `goo` or `scissors`.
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
- What other blend trees blend by, such as the H Clips' speed or strength: _spike_.

### The maker's poses

- `custom/custompose.unity3d`: 59 Clips under one controller, `custom_pose`. Their list is in `custom/customscenelist.unity3d`. The default female pose, 0 "基本", is `Stand_D_00`.

### Story mode

- `action/` (64 bundles, 378 MB): `animator/`, `playeraction/`, `mobchara/`, `fixchara/`, `list/` and others. Which lists name which Clips: _spike_.

## KKS

To be read in Phase 7.

## SVS

To be read in Phase 8. Its skeleton differs from KK's and KKS's, and KKBP gives it its own Rig.
