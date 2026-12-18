# Clip Bundle

The Clip Bundle is the versioned contract between the Extractor and the Builder: what the Extractor writes into the Bundle Folder for one Game, and the only Clip data the Builder reads. It follows kkbp-maps' Map Bundle in style (JSON Schemas with `additionalProperties: false`, closed sets, a Manifest written last, a `major.minor` Schema Version). Terms are in [CONTEXT.md](../../CONTEXT.md).

The contract itself, with the schemas, the closed sets, the clip file layout and every rule the schemas can't express, is in [extension/kkbp_animations/bundle/](../../extension/kkbp_animations/bundle/README.md). This note says what it holds and why.

## Layout

```
manifest.json       written last: Game, Schema Version, Extractor, options, sources, Reference Characters, contents, skips
skeleton.json       the body skeleton at rest: every bone's name, parent, path, path hash and local transform
clips.json          one record per distinct Clip: name, sex, frames, loop, origins, dropped bindings
clips/<id>.bin      the Clip's tracks, sampled at 30 fps
blends.json         the Height Blends
entries.json        the Source List entries, each naming what it plays
positions.json      the H Positions: their characters and, per state, one entry each
characters/female/  the female Reference Character's KKBP Export Bundle
characters/male/    the male one's
```

The Clip Bundle is everything but `characters/`; the Bundle Folder is the whole. Nothing else is in the folder: what the Extractor keeps while it works and what the Builder keeps to resume a Build live elsewhere.

## Decisions

- **Frames, not curves** (ADR 0009). The Extractor evaluates the game's curves and stores each bone's local translation, rotation and scale at every frame at 30 fps; a track that doesn't change is stored once. The Builder does no curve maths, and the Extractor compares Clips (ADR 0006) frame by frame. The Clips that aren't 30 fps in the game are sampled at 30 fps too, and an euler curve becomes rotations.
- **One space.** Everything is already in Blender's space, converted the way KKBP's Export Bundles are, so a Clip fits a KKBP character's Rig. Uneven scale is kept, and transforms compose as Unity's do (kk-spike.md, points 1 and 4).
- **The skeleton travels with the Clips.** `skeleton.json` is the Game's body skeleton (`p_cf_body_bone` in KK), with the rest of every bone a Clip leaves alone. It includes the `cf_pv_*` IK pivots, which Clips animate and the retarget doesn't use yet (ADR 0007). Bindings the skeleton can't name are dropped and counted on their Clip.
- **Clip identity.** A Clip's id is the Content Hash of its clip file. Two game Clips that move the same within ADR 0006's tolerance are one Clip: the one decoded first, in the order Studio, maker, story mode, is kept, and every game Clip it stands for is listed among its `origins`.
- **Sex** is on each Clip, so the Builder puts it on the Reference Character of its own sex. The Extractor decides it from the Game's data.
- **Entries.** Each Source List entry keeps the game's own fields and names (group, category, number, controller, state, display name) as a tagged union on its Source List. A Clip several entries play is one asset with the tags of all of them (D4).
- **What an entry plays.** An entry plays one Clip or Height Blend, or several Variants: the members of a blend that isn't by height, each with its parameter (`motion`, `speed`) and value. The Extractor flattens the game's nested blend trees into this, leaves out the controllers' other layers and counts them (D5).
- **Height Blends** keep the game's thresholds. A blend by both characters' heights becomes a Height Blend with the other character at `M`, and says so with `other_height` (D5).
- **H Positions** list their characters (sex and HAnime list) and, for each state, one entry per character. Partners aren't stored: an entry's Partners are the other entries of its state (D6). One-character positions are listed too, with no Partners.
- **NSFW.** The Manifest records the Build's NSFW option. Studio's H entries are NSFW, and so are the story states the Game's data lists as such (KK: the lesbian states, and the solo states whose Clips Studio's Special H Positions also play (`Masturbation` to `Masturbation4`, `Shower`, `Toilet`)), and so are the maker's poses the Game's data lists (KK: `Pose_H_00` to `_04`, ADR 0024). With the option off the Extractor writes no NSFW entry and no H Position (D3).
- **The Reference Characters** are KKBP Export Bundles in folders of their own, with the Built-in Card's hash and the Export Bundle's Schema Version in the Manifest. The checker checks only that each is finished, for the same Game and of KKBP's major 1; KKBP's `open_bundle` checks the rest when the Builder imports it, as `bundle/` can't load KKBP.
- **Numbers** are float32 values written as their shortest decimal, as in kkbp-maps.
- **Version.** `0.3`, accepted only as an exact match until the release that covers all three Games (ADR 0015). 0.3 lets a maker entry be NSFW (ADR 0024); 0.2 lets a position's states share a name and gives positions their kind (`service`, `insertion`) rather than a Studio group (bundle/README.md, "Schema Version").

## Size

A typical Studio Clip binds 321 bones, most of them constant. Sampled, a Clip is a few kilobytes of constants plus about 1.5 KB per frame of animated tracks. The H Clips, which come only with the NSFW option on, make up most of a Game: for KK about 1 to 2 GB, near the 963 MB of the game's own `h/anim/`.

## The checker

`bundle/` never imports `bpy` and uses only the standard library and relative imports, so the Extractor, the Builder, the tests and the developer tools all use it.

```python
from bundle import check
problems = check(path)             # schemas and rules; [] when the Bundle Folder is valid
problems = check(path, deep=True)  # also reads every clip file: layout, order, values, hash
```

It validates the JSON Schemas with its own validator for the keywords they use (copied from kkbp-maps). `bundle.clipfile` reads and writes clip files. `tools/check_bundle.py <folder>...` runs a deep check from the command line.

## Testing

`tests/bundle_builder.py` writes small, valid Bundle Folders into a temporary folder: a seven-bone skeleton, real clip files, every kind of entry, Height Blends, Variants, a two-character and a one-character H Position, and stub Export Bundles. The tests break them one rule at a time, and a test checks that the validator agrees with `jsonschema`. Golden Clips get the same check from Phase 3.

```
../kkbp/importer/.venv/bin/python -I -m pytest tests
```
