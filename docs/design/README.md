# kkbp-animations design

How kkbp-animations is meant to work. Terms are defined in [CONTEXT.md](../../CONTEXT.md). Decisions that would be surprising without context are in [docs/adr/](../adr/). What each Game's animation data looks like is in [games.md](games.md), and the order of work is in [roadmap.md](roadmap.md).

Status: KK spike done ([kk-spike.md](kk-spike.md)), the Clip Bundle contract written ([clip-bundle.md](clip-bundle.md)), the KK Extractor, the KK Builder and Apply (Phase 5) done; the product shell (Phase 6) in progress.

## Shape

One Blender extension, `kkbp_animations`, in two stages, plus Apply:

```
game install ──Extractor──▶ Bundle Folder ──────────────Builder──▶ Pose Library or Animation Library
             (UnityPy, no bpy)  Clip Bundle                (bpy + KKBP)   (.blend files + catalogs)
                                Reference Characters'
                                Export Bundles
                                                         Apply: library asset ──▶ selected KKBP character's Rig
```

- The **Extractor** reads a Game install from disk and never starts the game (ADR 0001, ADR 0003). It decodes the Clips the Source Lists name into the Clip Bundle, and writes one faceless KKBP Export Bundle per Built-in Card. It never imports `bpy`, and runs in its own process, never inside Blender.
- The **Clip Bundle** is a contract in kkbp-maps' style: JSON Schemas with `additionalProperties: false`, closed sets, a Manifest written last and a `major.minor` Schema Version ([clip-bundle.md](clip-bundle.md)). It holds each Clip as sampled frames (ADR 0009).
- The **Builder** has KKBP import the Reference Characters, retargets every Clip onto their Rig with KKBP's public retarget, and writes the assets with catalogs, tags and thumbnails.
- **Apply** puts a library asset on the selected KKBP character.
- Planned package layout: `extension/kkbp_animations/` with `extractor/` and `bundle/` (both bpy-free), `builder/`, `apply/`, `ui/`, `jobs/` and `deps/` (standard library only), and `compat/` (the only place that checks Blender's version).

## Decisions

Numbered so code and reviews can point at them. Each says what holds now.

### Scope

- **D1 Files only.** Clips are decoded in Python from the game's files, with no SB3Utility, Wine or FBX in between (ADR 0001), and the Reference Characters are written from the files too (ADR 0003). The user picks the game folder and the library folder, nothing else. Developers run the games only to investigate.
- **D2 Order.** KK first, then KKS, then SVS. The base game's `abdata` first; Sideloader animation mods later; Apply to an H pair of characters after that.
- **D3 Source Lists.** The Studio List (its animations, its hand poses and its H animations), the maker's poses and story mode's actions: every Clip story mode's `base` and `player` controllers and its personalities' override controllers use, tagged with the action's label where `actiontime` names the state and with the personality for a personality's own Clip ([kk-spike.md](kk-spike.md) 5). Male Clips are included. The Studio List's H animations are NSFW, and so are the story states the Game's data lists (KK: the lesbian states); they come only when the Build's NSFW option is on, which it isn't by default.
- **D4 One asset per distinct Clip.** Clips are told apart by their decoded content, not their names (ADR 0006). A Clip in several Source Lists is one asset carrying the tags of all of them; its catalog follows the first in the order Studio List, maker, story mode.
- **D5 Height Blends** are one asset, fitted to the character on Apply (ADR 0004). A blend by both characters' heights (`height` and `height1`) is a Height Blend with the other character's height fixed at `M`. A Clip in any other blend is a Variant, an asset of its own, named after its entry plus what the blend parameter means: the H loops' two `motion` patterns, the members of story mode's `Speed` blend. The H controllers' other layers (breast size, the caress touches) are left out.
- **D6 H Clips** are single-character assets. Each is tagged with its Partners' names: the other characters' Clips in the same H Position and state, from the H scene's own position lists (`h/list/*`'s `AnimationInfo`), rows paired by state name. A three-character position gives two Partners.

### The libraries

- **D7 Two kinds of library.** A Build makes either a Pose Library or an Animation Library, each in a folder of its own; a user may build both.
  - A **Pose** is the Clip's middle frame: frame 15 of a 30-frame Clip, the frame at half its length rounded down. This is what the legacy Pose library 2.0 used.
  - An **Animation** is the whole Clip at its own 30 fps, a key on every frame.
  - Studio's hand poses are in both kinds.
- **D8 The Rig.** Keyframes are on the controls of KKBP's Rigify rig (ADR 0002): every control the retarget drives.
- **D9 The retarget is KKBP's.** The Builder uses KKBP's Import Animation retarget, made public in KKBP's API so it takes decoded Clips as well as an FBX. It takes any source armature whose bones carry the game's names; the Builder builds one from the Clip Bundle, with each bone's world transforms composed as Unity does ([kk-spike.md](kk-spike.md) 4). It is `kkbp.retarget` from KKBP's hook interface 2.4. Measured on the mesh in Phase 4, it also needed a fix: it moved the torso control instead of the game's hips joint, which shifted lying Clips by 6 cm (KKBP's ADR 0065, ADR 0013). The assets key no arm stretch. KKBP's import stays as it is: the spike imported a faceless Export Bundle with no change to it.
- **D10 Reference Characters** (ADR 0003): one female and one male, written from the two Built-in Cards, with no face (a blank head in skin colour, hair kept) and no expressions: the head skeleton and the face mesh's shape stay, as KKBP's Rigify Hook needs them (ADR 0008). Each Clip is shown on the Reference Character of its own sex. They are built up body first, then hair, then clothes. Each wears two of its Built-in Card's outfits: the first for SFW assets, the second for NSFW ones, so the two kinds look apart; both outfits are on the same body, and both are in the Reference Character's Export Bundle (Outfit 00 and 01).
- **D11 Thumbnails.** EEVEE with KKBP's shading, a light grey background with a soft floor shadow, a three-quarter front camera fitted to the body's bounds, at Blender's preview size (256 px). Hand poses get a close-up of the hand. A Pose's thumbnail shows the Pose; an Animation's shows its middle frame. The Name Tables can give an asset another camera angle; hand poses are seen from the palm side unless they say otherwise. Outlines come from the compositor: a 4-pixel ring around the figure's Cryptomatte matte and a 2-pixel line where skin meets clothes or hair, as the user drew them (Freestyle cost a second a thumbnail). The floor is the background's grey, darkened only in the sun's shadow. SFW assets show Outfit 00, NSFW ones Outfit 01.
- **D12 Catalogs.** `KKBP Poses` or `KKBP Animations`, then `SFW` or `NSFW`. Under `SFW`: the Posture (Standing, Sitting, Kneeling, Crouching or Lying), worked out from the pose with corrections in the Name Tables (ADR 0011), plus `Hands`. Under `NSFW`: the H Positions' kinds (caress, service, insertion, special, lesbian, multiple girls, darkness); story mode's NSFW states go under lesbian. An asset is NSFW only when every entry playing it is. Catalog UUIDs are uuid5 of the catalog path, so they stay the same across rebuilds.
- **D13 Names and tags.** Asset names are English, from the Name Tables. Tags: Posture, SFW or NSFW, female or male, loop, once or still (still: no bone turns 1° or moves 1 cm), the hands' state (open, relaxed or a fist, from the fingers' bend), the Studio category, the Source Lists, the Partner, the original Clip name and the Studio List's Japanese display name. Blender's asset search matches only names and tags, so everything searchable is a tag. Tag words come in English plus the languages ticked for the Build (by default Blender's interface language), out of KKBP's ten. The description holds the readable details: source, Studio path, length, whether it loops. A name the tables don't know is listed in the Build Report.
- **D14 Name Tables** are drafted by Claude from the Japanese names and the Clips, and the user reviews the English. Tag words in other languages follow KKBP's translation workflow. The tables find entries by their identity in their Source List, never by their text (KKBP's ADR 0004).

### Apply

- **D15 Where.** "Apply to Selected Character" in the Asset Browser's context menu and as a button in its sidebar (with the Repeat option), and in a "KKBP" asset shelf of its own in the 3D View, in Object and Pose mode while a KKBP character is active: a click applies, and its context menu offers Apply and Apply with Repeat. Blender's pose library shelf builds its context menu in a way nothing can be added to, so it stays as it is (D19). It works for Poses and Animations.
- **D16 What it does.** It applies to every KKBP character with a selected object or, with none, to the one KKBP's `Character.for_tool` picks, found through KKBP's public `Character` API. Each character gets an action of its own, "<asset> (<character>)", made fresh from the asset (appended for as long as that takes), which becomes the Rig's active action; the previous action stays in the file, with a fake user when nothing else uses it. The limbs are switched to FK, and an Animation sets the scene's frame range to its own (a Pose, one key on frame 1, leaves the range alone). It fits the asset to the character (ADR 0014): a Height Blend is blended at the character's height as the game blends it, read from the card in its KKBP bundle (both sexes; Studio gives each character its own height) or, if the card is gone, estimated from the hips joint's height, measured per Game (a male at the middle height); every key is moved from the Reference Character's Rig to the character's, and the torso's movement is fitted to the character's hips joint (`kkbp.hips_joint`, hook interface 2.5). It refuses assets that aren't kkbp-animations', and those of an older library, which need rebuilding.
- **D17 Frame rate.** Apply resamples the Animation onto whole frames of the scene's frame rate, so it plays at the game's speed and every key sits on a frame: its length rounded to whole frames, with its first and last keys on the Clip's own ends so a loop closes (at most half a frame long or short). At 30 fps the keys are the asset's. It changes no scene setting besides the frame range.
- **D18 Repeat.** An option, off by default, that makes a looping Clip's action cycle (a Cycles modifier on each curve); the frame range stays one cycle.
- **D19 Blender's own pose library** still applies, blends and flips Poses, without the height fitting: Height Blends give their `_M` version there.

### The product

- **D20 Two stages, one extension.** See "Shape". kkbp-animations copies the generic pieces of kkbp-maps (the wheel installer, the Build driver and its memory watchdog, reading bundles a block at a time) rather than sharing a package with it, and depends on KKBP being installed.
- **D21 Building a library.** The N-panel picks the game folder (the Game is detected), the kind of library, the NSFW option, the tag languages, the output folder and the catalog leaves to build: all by default, each with its asset count and time once measured. A leaf already built that isn't ticked, or that the Build's plan doesn't have (an NSFW leaf on an SFW Build), stays in the library as it is until the user deletes its file; the catalog file lists every leaf the library holds. The Extractor still reads the whole Game: only the Builder's work shrinks. The Build runs outside Blender's UI, can be cancelled and resumes. Decoded Clips and the Reference Characters stay in the Bundle Folder beside the library, so the next Build decodes only what changed. Each catalog leaf is one .blend file holding its assets, with the `_S` and `_L` versions of its Height Blends beside them. Afterwards the N-panel offers to register the library in Blender's Preferences, as "KKBP Poses" or "KKBP Animations", and asks first.
- **D22 Dependencies** are wheels shipped inside a zip per platform, as in kkbp-maps (its ADR 0029). UnityPy is never imported in Blender's own process.
- **D23 Versions.** Blender 5.2 LTS is the minimum; every check runs on it and on the latest release. A minimum KKBP version is required, and without KKBP the panel says so instead of building.
- **D24 Game content is never committed** (ADR 0005); the Built-in Cards are not game content.
- **D25 Tests are local.** Golden Clips are made from the developer's own install. The decoder is checked against the old SB3Utility harness's FBX output at the FBX's keys, within 0.25° on the body and 1.5° on the hands and fingers (the FBX can't carry the Clips' uneven forearm and hand scale). The retarget is checked against the Clip itself: every control's world turn from rest equals its game bone's within 0.1° (0.04° measured in Phase 4). Its comparison with KKBP's Import Animation fed the same FBX is reported, not judged: between the FBX's keys Blender interpolates the FBX its own way, and a control inherits its parents' share of that (0.2° to 0.9° in Phase 4, about one pixel at 512 px). Apply is checked the same way (`tools/apply_check.py`): its action on characters of other heights, KKBP's own sample and the male, against the Clip as the game blends it at that height, retargeted onto the same character; every control within 0.1° and the hips joint within 1 mm, and a Height Blend mixed between two members within 0.25° (ADR 0014). A blend whose members differ in length is reported, not judged: it is sampled between the Clip's frames. Snapshots hold counts, names, hashes and tags. A release checklist covers Windows and macOS arm64.
- **D26 Developer tools are Python**, not shell scripts, so they run on all three platforms.
- **D27 Licence.** MIT, with a NOTICE crediting what the code adapts or ships.

## ADRs

- [0001 Clips are decoded in Python, without SB3Utility](../adr/0001-clips-are-decoded-in-python-without-sb3utility.md)
- [0002 Poses and Animations drive KKBP's Rigify rig](../adr/0002-poses-and-animations-drive-the-kkbp-rigify-rig.md)
- [0003 The Reference Characters are written from the game files, not exported in the game](../adr/0003-the-reference-characters-are-written-from-the-game-files.md)
- [0004 A Height Blend is one asset, fitted to the character on Apply](../adr/0004-a-height-blend-is-one-asset-fitted-on-apply.md)
- [0005 Game content is never committed](../adr/0005-game-content-is-never-committed.md)
- [0006 Clips are identified by their decoded content, not their names](../adr/0006-clips-are-identified-by-their-decoded-content.md)
- [0007 Bone paths resolve through the skeleton's Transform tree, not the Avatar](../adr/0007-bone-paths-resolve-through-the-skeleton-not-the-avatar.md)
- [0008 A faceless Reference Character keeps its head skeleton and face mesh](../adr/0008-a-faceless-reference-character-keeps-its-head-and-face-mesh.md)
- [0009 The Clip Bundle holds sampled frames, not the game's curves](../adr/0009-the-clip-bundle-holds-sampled-frames.md)
- [0010 The Reference Characters take flat colours, and their light and dark textures are made, not baked](../adr/0010-reference-characters-take-flat-colours-and-made-light-dark.md)
- [0011 Postures are worked out from the pose](../adr/0011-postures-are-worked-out-from-the-pose.md)
- [0012 The Golden libraries' motion is checked locally, not in the snapshot](../adr/0012-library-motion-is-checked-locally.md)
- [0013 Assets hold the game's motion: no arm stretch, and the retarget moves the hips joint](../adr/0013-assets-hold-the-games-motion.md)
- [0014 Apply moves each key from the Reference Character's Rig to the character's](../adr/0014-apply-moves-keys-between-rigs.md)
- [0015 The Schema Version stays 0.x through v0.1](../adr/0015-the-schema-version-stays-0x-through-v0-1.md)
