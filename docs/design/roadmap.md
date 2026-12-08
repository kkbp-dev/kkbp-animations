# Roadmap

The order of work. Decisions (D1 onwards) are in [README.md](README.md).

| Phase | What | Done when |
|---|---|---|
| 0 Bootstrap | This repository: glossary, ADRs, design, agent instructions | Committed |
| 1 KK spike | Throwaway scripts that answer: decoding one Clip of each encoding (streamed, dense, constant) in Python, compared with the SB3Utility harness's FBX; the path hashes resolved to bone names; a faceless body-only Export Bundle imported by KKBP, and what breaks without a face; one Clip retargeted onto its Rig, compared with KKBP's Import Animation; what story mode's lists look like; what the H Clips' controllers blend by, and how a female and a male H entry pair up into Partners; whether male bodies share the female skeleton | Each point answered in `docs/design/kk-spike.md`, with the decisions it settles |
| 2 Clip Bundle contract | Schemas: Manifest, Clips and their curves, Source List entries, Height Blends, Partners, the Reference Characters' Export Bundles in the Bundle Folder; the checker and its tests | A hand-made bundle passes the checker, and each rule has a failing test |
| 3 KK Extractor | Game detection, the Source Lists, the Clip decoder, Height Blends, the card reader, the Built-in Cards' Export Bundles (body, then hair, then clothes), a resumable Bundle Folder | Golden Clips and both Reference Characters pass the contract check, and KKBP imports both |
| 4 KK Builder | KKBP's public retarget (the one KKBP change, D9), Postures, the Name Tables, catalogs and tags, both kinds of library, thumbnails | Golden libraries match their snapshots on both Blender builds |
| 5 Apply | The context menus and sidebar button, Height Blends at the character's height, the hip-height fit, resampling, Repeat | Applied actions match KKBP's Import Animation within tolerance |
| 6 Product shell | Wheels inside a zip per platform, the N-panel, Set Up and libraries of Stand-ins built on demand (ADR 0016), the shipped thumbnails (ADR 0017), the Clip Listing and parallel decoding (ADR 0018), the background Build and its queue, library registration, packaging, the release checklist | **v0.1, KK only**, checked on Linux, Windows and macOS arm64 |
| 7 KKS | KKS's Source Lists, skeleton and Built-in Cards; library names that tell the Games apart | KKS Golden Clips pass the snapshots |
| 8 SVS | SVS's skeleton, IL2CPP lists and its own Rig | SVS Golden Clips pass the snapshots |
| 9 Mods | KK and KKS Sideloader animation zipmods read in place, with their Studio lists | A sample of modded Clips builds |
| 10 H pairs | Apply an H Clip and its Partner to two selected characters together | Released |

## What carries over

From kkbp-maps (`../kkbp-maps`), copied and adapted (D20):

- `extension/kkbp_maps/deps/` and `tools/lock_deps.py`, `tools/package.py`: pinned wheels inside a zip per platform.
- `extension/kkbp_maps/jobs/`: the Build driver that runs each step in a watched process, and its memory watchdog.
- The Extractor's `unity.py`: UnityPy behind one module, bundles read a block at a time (kkbp-maps ADR 0035).
- `extension/kkbp_maps/bundle/`: the contract's style, its checker and its Schema Version rules.
- `extension/kkbp_maps/ui/library.py`: registering a library in Blender's Preferences.
- `tools/golden.py` and `tools/build_golden.py`: Golden outputs made locally under the watchdog, compared with snapshots on `min` and `latest`.

From KKBP (`../kkbp`):

- `importer/kkbp/tools/animation.py`: the retarget, made public there (D9).
- `importer/kkbp/api.py`: `import_bundle` and `Character`, used as they are.
- `contract/` and `docs/design/export-bundle.md`: the Export Bundle the Extractor writes for the Reference Characters.

From the first extractor (`../koikatsu-animations/sb3-export-tool`): the SB3Utility harness, kept outside this repository as the decoder's reference during development (ADR 0001).

From the legacy Pose library 2.0 (`../kkbp references/Pose library 2.0`): the catalog tree, the middle-frame Pose and the style of names and tags, as a reference to compare with.
