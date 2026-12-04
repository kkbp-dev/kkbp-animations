# kkbp-animations design

How kkbp-animations is meant to work. Terms are defined in [CONTEXT.md](../../CONTEXT.md). Decisions that would be surprising without context are in [docs/adr/](../adr/). What each Game's animation data looks like is in [games.md](games.md), and the order of work is in [roadmap.md](roadmap.md).

Status: designed, no code yet.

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
- The **Clip Bundle** is a contract in kkbp-maps' style: JSON Schemas with `additionalProperties: false`, closed sets, a Manifest written last and a `major.minor` Schema Version.
- The **Builder** has KKBP import the Reference Characters, retargets every Clip onto their Rig with KKBP's public retarget, and writes the assets with catalogs, tags and thumbnails.
- **Apply** puts a library asset on the selected KKBP character.
- Planned package layout: `extension/kkbp_animations/` with `extractor/` and `bundle/` (both bpy-free), `builder/`, `apply/`, `ui/`, `jobs/` and `deps/` (standard library only), and `compat/` (the only place that checks Blender's version).

## Decisions

Numbered so code and reviews can point at them. Each says what holds now.

### Scope

- **D1 Files only.** Clips are decoded in Python from the game's files, with no SB3Utility, Wine or FBX in between (ADR 0001), and the Reference Characters are written from the files too (ADR 0003). The user picks the game folder and the library folder, nothing else. Developers run the games only to investigate.
- **D2 Order.** KK first, then KKS, then SVS. The base game's `abdata` first; Sideloader animation mods later; Apply to an H pair of characters after that.
- **D3 Source Lists.** The Studio List (its animations, its hand poses and its H animations), the maker's poses and story mode's actions. Male Clips are included. The Studio List's H animations are NSFW and come only when the Build's NSFW option is on, which it isn't by default.
- **D4 One asset per distinct Clip.** A Clip in several Source Lists is one asset carrying the tags of all of them; its catalog follows the first in the order Studio List, maker, story mode.
- **D5 Height Blends** are one asset, fitted to the character on Apply (ADR 0004). A Clip in any other blend is an asset of its own, named after its Studio entry plus what the blend parameter means (such as "weak" or "strong").
- **D6 H Clips** are single-character assets. Each is tagged with its Partner's name.

### The libraries

- **D7 Two kinds of library.** A Build makes either a Pose Library or an Animation Library, each in a folder of its own; a user may build both.
  - A **Pose** is the Clip's middle frame: frame 15 of a 30-frame Clip, the frame at half its length rounded down. This is what the legacy Pose library 2.0 used.
  - An **Animation** is the whole Clip at its own 30 fps, a key on every frame.
  - Studio's hand poses are in both kinds.
- **D8 The Rig.** Keyframes are on the controls of KKBP's Rigify rig (ADR 0002): every control the retarget drives.
- **D9 The retarget is KKBP's.** The Builder uses KKBP's Import Animation retarget, made public in KKBP's API so it takes decoded Clips as well as an FBX. That is the one planned change to KKBP. KKBP's import stays as it is; if the spike finds the faceless Export Bundle needs an import change, it is put to the user then.
- **D10 Reference Characters** (ADR 0003): one female and one male, written from the two Built-in Cards, with no face (a blank head in skin colour, hair kept) and no expressions. Each Clip is shown on the Reference Character of its own sex. They are built up body first, then hair, then clothes.
- **D11 Thumbnails.** EEVEE with KKBP's shading, a light grey background with a soft floor shadow, a three-quarter front camera fitted to the body's bounds, at Blender's preview size (256 px). Hand poses get a close-up of the hand. A Pose's thumbnail shows the Pose; an Animation's shows its middle frame. The Name Tables can give an asset another camera angle.
- **D12 Catalogs.** `KKBP Poses` or `KKBP Animations`, then `SFW` or `NSFW`. Under `SFW`: the Posture, worked out from the pose (hip height and torso angle) with corrections in the Name Tables, plus `Hands`. Under `NSFW`: the Studio List's H groups. Catalog UUIDs are uuid5 of the catalog path, so they stay the same across rebuilds.
- **D13 Names and tags.** Asset names are English, from the Name Tables. Tags: Posture, SFW or NSFW, female or male, loop or still, the hands' state, the Studio category, the Source Lists, the Partner, the original Clip name and the Studio List's Japanese display name. Blender's asset search matches only names and tags, so everything searchable is a tag. Tag words come in English plus the languages ticked for the Build (by default Blender's interface language), out of KKBP's ten. The description holds the readable details: source, Studio path, length, whether it loops. A name the tables don't know is listed in the Build Report.
- **D14 Name Tables** are drafted by Claude from the Japanese names and the Clips, and the user reviews the English. Tag words in other languages follow KKBP's translation workflow.

### Apply

- **D15 Where.** "Apply to Selected Character" in the Asset Browser's and the asset shelf's context menus, and as a button in the Asset Browser's sidebar. It works for Poses and Animations.
- **D16 What it does.** It finds the selected character through KKBP's public `Character` API, appends the action and makes it the Rig's active action (the previous action stays in the file), switches the limbs to FK and sets the scene's frame range to the Clip's. It fits the asset to the character: a Height Blend is blended at the character's height, read from the card in its KKBP bundle or, if the card is gone, estimated from the Rig's hip height; the torso's movement is scaled to the character's hip height. Each character gets its own copy of the action.
- **D17 Frame rate.** Apply resamples the Animation onto whole frames of the scene's frame rate, so it plays at the game's speed and every key sits on a frame. It changes no scene setting besides the frame range.
- **D18 Repeat.** An option, off by default, that makes a looping Clip's action cycle.
- **D19 Blender's own pose library** still applies, blends and flips Poses, without the height fitting: Height Blends give their `_M` version there.

### The product

- **D20 Two stages, one extension.** See "Shape". kkbp-animations copies the generic pieces of kkbp-maps (the wheel installer, the Build driver and its memory watchdog, reading bundles a block at a time) rather than sharing a package with it, and depends on KKBP being installed.
- **D21 Building a library.** The N-panel picks the game folder (the Game is detected), the kind of library, the NSFW option, the tag languages and the output folder. The Build runs outside Blender's UI, can be cancelled and resumes. Decoded Clips and the Reference Characters stay in the Bundle Folder beside the library, so the next Build decodes only what changed. Each catalog leaf is one .blend file holding its assets, with the `_S` and `_L` versions of its Height Blends beside them. Afterwards the N-panel offers to register the library in Blender's Preferences, as "KKBP Poses" or "KKBP Animations", and asks first.
- **D22 Dependencies** are wheels shipped inside a zip per platform, as in kkbp-maps (its ADR 0029). UnityPy is never imported in Blender's own process.
- **D23 Versions.** Blender 5.2 LTS is the minimum; every check runs on it and on the latest release. A minimum KKBP version is required, and without KKBP the panel says so instead of building.
- **D24 Game content is never committed** (ADR 0005); the Built-in Cards are not game content.
- **D25 Tests are local.** Golden Clips are made from the developer's own install. The decoder is checked against the old SB3Utility harness's FBX output, and the retarget against KKBP's Import Animation fed the same FBX. Snapshots hold counts, names, hashes and tags. A release checklist covers Windows and macOS arm64.
- **D26 Developer tools are Python**, not shell scripts, so they run on all three platforms.
- **D27 Licence.** MIT, with a NOTICE crediting what the code adapts or ships.

## ADRs

- [0001 Clips are decoded in Python, without SB3Utility](../adr/0001-clips-are-decoded-in-python-without-sb3utility.md)
- [0002 Poses and Animations drive KKBP's Rigify rig](../adr/0002-poses-and-animations-drive-the-kkbp-rigify-rig.md)
- [0003 The Reference Characters are written from the game files, not exported in the game](../adr/0003-the-reference-characters-are-written-from-the-game-files.md)
- [0004 A Height Blend is one asset, fitted to the character on Apply](../adr/0004-a-height-blend-is-one-asset-fitted-on-apply.md)
- [0005 Game content is never committed](../adr/0005-game-content-is-never-committed.md)
