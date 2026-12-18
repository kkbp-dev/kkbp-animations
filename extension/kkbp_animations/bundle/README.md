# The Clip Bundle contract

The contract between the Extractor and the Builder: the JSON Schemas in `schema/`, the closed sets in `schema/sets/`, the clip file layout and the rules below, which the schemas can't express. Why it looks this way is in [docs/design/clip-bundle.md](../../../docs/design/clip-bundle.md); terms are in [CONTEXT.md](../../../CONTEXT.md). The checker in this package checks all of it: `check(path)` returns every problem it finds, and `check(path, deep=True)` also reads every clip file.

| Bundle Folder file | Schema |
|---|---|
| `manifest.json` | `manifest.schema.json` |
| `skeleton.json` | `skeleton.schema.json` |
| `clips.json` | `clips.schema.json` |
| `blends.json` | `blends.schema.json` |
| `entries.json` | `entries.schema.json` |
| `positions.json` | `positions.schema.json` |
| `clips/<id>.bin` | "Clip files" below |
| `characters/female/`, `characters/male/` | KKBP's Export Bundle contract |

Every schema has an `$id` under `https://schemas.kkbp-animations.invalid/0.3/`. The host doesn't exist; the checker loads the files from this folder and resolves the relative `$ref`s. The schemas are strict (`additionalProperties: false`) and use only the keywords the checker's validator knows.

## Schema Version

`major.minor`. While the major is 0, a Builder accepts only bundles of exactly its own version, and every contract change raises the minor. From `1.0`, at the first release whose contract covers all three Games (ADR 0015; v0.1 stays at `0.x`), a Builder accepts every bundle of its own major and ignores unknown fields; an additive change raises the minor and any other the major. Changing what a Content Hash covers, or the clip file layout, is never additive. This is version `0.3`.

| Version | Change |
|---|---|
| `0.1` | The first contract. |
| `0.2` | A position's states may share a name (KK's pre-wait position lists one Idle per sub-position); the H group set holds the positions' kinds (`service`, `insertion`) instead of the Studio groups of their female and male lists. |
| `0.3` | A maker entry may be NSFW, from the Game's list of NSFW maker poses (ADR 0024). |

## Conventions

- **Files.** The Bundle Folder holds the six data files, `clips/<id>.bin` for each Clip, and the two Reference Characters' Export Bundles in `characters/female/` and `characters/male/`, and nothing else. All JSON is UTF-8 without a byte order mark. The Extractor writes `manifest.json` last; a folder without one holds an unfinished Clip Bundle.
- **Numbers.** Every JSON number with a fraction or an exponent is a float32 value written as its shortest decimal that reads back as the same float32 (`0.9`, not `0.8999999761581421`). No NaN or infinity. Clip files hold float32 values.
- **Space.** Every translation, rotation and scale is in Blender's space: right-handed, +Z up, metres. The Extractor converts Unity's as KKBP's Export Bundles do, so a Clip fits the Rig of a character KKBP imported: a Unity vector `(x, y, z)` is `(−x, −z, y)`, a Unity quaternion `(x, y, z, w)` is `[w, x, z, −y]`, and a Unity scale `(x, y, z)` is `(x, z, y)`. Quaternions are unit quaternions `[w, x, y, z]`.
- **Transforms.** A bone's local transform is the matrix T·R·S of its translation, rotation and scale; its world transform is its parent's world transform times its local one, and a bone without a parent has its local one, as the skeleton's root stands at the origin. Scale may be uneven, and a child inherits it as Unity's Transforms do: compose the matrices, never the parts.
- **Frames.** Clips are sampled at 30 fps. A Clip's `frames` is its length in seconds × 30, rounded; it holds `frames + 1` samples, sample `i` taken at `i / 30` s and the last at the Clip's end. A looping Clip's last sample is its first again. A Pose is frame `frames // 2` (D7).
- **Ids.** Bones and entries are numbered by their position in their list. Clips and Height Blends are identified by Content Hash. H Positions have no ids.
- **Names** are the game's own, in the game's language. English names are the Builder's, from the Name Tables.

## Content Hashes

`H(x)` is the first 32 hex digits of the SHA-256 of `x`. `C(v)` is the canonical JSON of a value: keys sorted, no spaces (`json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=True)`), every value the schema types as `number` written as a float (`1.0`, never `1`; `0.0`, never `-0.0`).

- **Clip:** `H(file bytes)` of `clips/<id>.bin`.
- **Height Blend:** `H(C({"members": [{"clip", "threshold"}, …], "other_height": h}))`, its members in order and `h` null when it has no `other_height`.
- A bone's `crc32` isn't a Content Hash: it is the game's hash of the bone's path, `zlib.crc32` of its UTF-8, which is how a Clip binds the bone.

## Clip files

`clips/<id>.bin`, little-endian:

| Bytes | What |
|---|---|
| 4 | uint32: the track count `T`, at least 1 |
| `4 · T` | per track: uint16 bone index, uint8 attribute (0 translation, 1 rotation, 2 scale), uint8 animated (0 or 1) |
| `4 · F` | float32 values: each track's in track order. A constant track holds one value set; an animated track `frames + 1`, frame after frame. A set is 3 components for a translation or a scale and 4 for a rotation, `[w, x, y, z]` |

`F` is the record's `floats`. A track is one bone's translation, rotation or scale over the Clip. A bone attribute without a track stays at its rest in `skeleton.json`.

## Rules the schemas can't express

### Manifest and files

- `schema_version` is the checker's own while the major is 0.
- `characters` are the female Reference Character, then the male one.
- Each source `path` appears once, and so does each skip `reason`.
- `contents` counts what the data files hold: bones, Clips, Height Blends, entries and H Positions. `bytes` is the size of every file outside `characters/`, except `manifest.json`.
- Every file in the folder is a data file or a listed Clip's file, apart from what is inside `characters/female/` and `characters/male/`; `characters/` holds nothing else.
- With `options.nsfw` off, no entry is NSFW and there are no H Positions.

### Reference Characters

- Each Reference Character's folder holds a finished Export Bundle: it has a `manifest.json`.
- Its `game` is the bundle's.
- Its `schema_version` is the one the Manifest records for it, and its major is 1, the one this contract is written for. The rest of the Export Bundle follows KKBP's own contract; KKBP's `open_bundle` checks it when the Builder imports it.

### The skeleton

- A bone's parent comes before it.
- A bone's `path` is its parent's path, a `/` and its name; a bone without a parent has its name as its path.
- `crc32` is the CRC-32 of the path. Bone names are unique, and so are their `crc32`s: a Clip can't tell two bones of one hash apart.
- Every rest rotation is a unit quaternion (within 1e-3).

### Clips

- Clip ids are unique, and each origin (bundle and `path_id`) belongs to one Clip.
- A Clip's `name` is its first origin's. Every origin's bundle is one of the Manifest's sources.
- Each dropped `reason` appears once per Clip.
- The clip file exists and is `4 + 4 · tracks + 4 · floats` bytes.
- Deep check only:
  - the file's hash is the Clip's `id`;
  - it follows the layout, with an attribute of 0 to 2 and an animated flag of 0 or 1, and holds as many tracks and floats as its record says;
  - its tracks are in order of bone, then attribute, each once, and name bones of the skeleton;
  - every value is finite, and every rotation a unit quaternion (within 1e-3);
  - a track is animated exactly when its values differ between samples: a track that is the same on every frame is stored once.

### Height Blends

- Height Blend ids are unique, and each is its Content Hash.
- Thresholds rise from member to member.
- Every member's Clip exists, and the members are of one sex.
- The game plays a blend's members at the same normalized time, as Unity's blend trees do, whatever their lengths.
- `other_height` is present only where the game blends by both characters' heights (`height` and `height1`): the members are those it plays with the other character at that height (D5).

### Entries

- Each entry is unique in its Source List: a `studio` entry by group, category and number; `studio_h` by list and row; `studio_hand` by hand and number; `maker` by number; `story` by controller and state.
- Every Clip and Height Blend an entry plays exists.
- An entry plays one item with no variant, or several items that each have a variant, all of one parameter, with values rising from item to item. Each item with a variant is a Variant: an asset of its own (D5).
- The Clips an entry plays, directly or through Height Blends, are of one sex.
- A story entry's actions are in order of id, each once.

### H Positions

- A state lists one entry per character, in the characters' order. A position's states are its rows, in order; two may share a name.
- Each HAnime list belongs to one character of one H Position.
- Every entry a state names exists, is a `studio_h` entry from that character's list and of that state, and plays Clips of that character's sex.
- Every `studio_h` entry is in exactly one state of one H Position.
- An entry's Partners are the other entries of its state. A one-character position gives none.

### Use

- Every Clip is played by an entry or a Height Blend, and every Height Blend by an entry.
