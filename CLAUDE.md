# Working on kkbp-animations

Instructions for an AI agent (or anyone) changing this repository. Read this first, then the docs it points to.

kkbp-animations reads the animations of a user's own KK, KKS or SVS install and builds Blender asset libraries from them, for characters imported with KKBP: a **Pose Library** or an **Animation Library**, plus **Apply**, which puts an asset on the selected character. It is one Blender extension in two stages: the **Extractor** decodes **Clips** into the **Bundle Folder**, and the **Builder** turns them into a library with KKBP's help. It is a sister project of KKBP (`../kkbp`) and kkbp-maps (`../kkbp-maps`), which sit beside this repository on the development machine.

Status: Phases 0 to 5 of [docs/design/roadmap.md](docs/design/roadmap.md) are done, pushed to origin `main` at `7b28dc0`. Phase 5, Apply, is in `extension/kkbp_animations/apply/` (the fit without Blender; `apply/blender/` puts an asset on a character), its interface in `ui/apply.py`, registered by the package's `register()`, with `tools/apply_check.py` (D25 for Apply; characters at other heights from `tools/height_characters.py`) and `tools/try_apply.py` (Blender with Apply loaded in a throwaway profile). The Builder (Phase 4) is in `builder/`, the Name Tables in `names/`. kkbp-animations needs KKBP's hook interface 2.5 (`kkbp.hips_joint`), in KKBP's `main` from `e5fa7be` on (`../kkbp`, kkbp-dev/kkbp#33). The contract is at Schema Version 0.2; asset data at version 3 (Stand-ins). Phase 6, the product shell, is built and merged to `main` (`412d9aa`) but not finished: it is done when v0.1 is released, after every box of the release checklist is ticked. It holds the extension's manifest and entry point (`extension/kkbp_animations/__init__.py`, `compat/`), the pinned wheels shipped inside a zip per platform (`deps/`, `tools/package.py`), the Build driver that runs each step in a watched process outside Blender, with Blender's preferences kept in the Build's own folder (`jobs/`), the N-panel and library registration (`ui/`), and the release checklist, [docs/release/v0.1.md](docs/release/v0.1.md). A library is Stand-ins built on demand: Set Up in minutes, the thumbnails and a Clip Listing shipped with the extension (ADRs 0016 to 0018, D21). Still open for v0.1: a KKBP release with hook interface 2.5 (the latest, `v2026.12.02`, predates it), the checks on Windows and macOS, and the by-hand boxes of the checklist.

## Read before changing anything

- [CONTEXT.md](CONTEXT.md): the glossary. Use its terms, not the ones it lists under "Avoid".
- [docs/design/README.md](docs/design/README.md): the shape of the tool and every numbered decision (D1 onwards).
- [docs/design/games.md](docs/design/games.md): what each Game's animation data looks like.
- [docs/design/kk-spike.md](docs/design/kk-spike.md): how KK's Clips, lists and controllers work, measured, and how a faceless Reference Character imports into KKBP.
- [docs/design/clip-bundle.md](docs/design/clip-bundle.md) and [extension/kkbp_animations/bundle/README.md](extension/kkbp_animations/bundle/README.md): the Clip Bundle contract between the Extractor and the Builder.
- [docs/adr/](docs/adr/): decisions that look wrong without context. Check them before "fixing" something that seems odd.

## How to work

- Before writing code, list every undecided point with a proposal and wait for the user's OK.
- Record a surprising decision as a new ADR (next number in `docs/adr/`), list it in `docs/design/README.md`, and add new terms to `CONTEXT.md` (a glossary only, never implementation detail).
- Work in small commits. Stage files by path; never `git add -A`. End every commit message with the `Co-Authored-By:` trailer of the model that wrote it.
- The git author is a placeholder from the global `~/.gitconfig`; leave it alone.
- **KKBP changes:** the one planned change is the public retarget (D9), made in `../kkbp` under its own CLAUDE.md. A change to KKBP's import needs the user's OK first, even when the spike shows it is needed.
- Nothing gets installed into Blender's own Python or the user's Blender profile without their OK, and each OK covers that one install. Follow "Installing the extension into a real Blender profile" in `../kkbp-maps/CLAUDE.md`, step by step, with this extension's id.
- Long runs (decoding or building many Clips, the full test suite) run in the background.
- Host tests: `../kkbp/importer/.venv/bin/python -I -m pytest tests` (`tests/game` reads your own KK install and is skipped without one). Every contract rule has a test in `tests/host/test_check.py` that fails without it; `tests/bundle_builder.py` writes the bundles they break.

## Commands

| What | Command |
|---|---|
| The tests: host tests, and game-backed ones that skip without the install | `../kkbp/importer/.venv/bin/python -I -m pytest tests` |
| Lock the pinned dependencies after raising a pin in `deps/__init__.py` (reads PyPI; review the diff) | `python3 tools/lock_deps.py` |
| Make the zips, one per platform, into `dist/` (downloads the locked wheels once into `dist/wheels/`) | `python3 tools/package.py` |
| Check this platform's zip as a user gets it, in throwaway profiles, on `min` then `latest`, in the background | `python3 tools/product_check.py` |
| Build the Golden libraries on both builds and compare the snapshot, in the background | `python3 tools/build_golden.py` |
| Work through a Game's queue (Set Up and Builds), as the N-panel starts it | `<Blender's python> -I extension/kkbp_animations/jobs/driver.py --builds "<out>/Clip Bundles/builds/KK"` |
| Write the Clip Listing from a full extraction with NSFW (about 20 min; review the diff) | `../kkbp/importer/.venv/bin/python -I tools/extract.py ../games/Koikatsu out/listing/KK --nsfw --no-characters --parallel --no-listing --write-listing extension/kkbp_animations/listings/KK.json` |
| Build the whole Pose Library with NSFW for the thumbnail pack, every thumbnail in Outfit 00 (about 2 h, in the background) | `python3 tools/build_library.py "<out>/Clip Bundles/KK" "<out>/KK Poses" --kind pose --nsfw --sfw-thumbnails --work "<out>/KK Poses build"` |
| Pack the thumbnails from that Build | `../kkbp/importer/.venv/bin/python -I tools/render_thumbnails.py "<out>/KK Poses" "<out>/KK Poses build/plan.json"` |
| Draw the Stand-in's mark and "not built" picture again | `../kkbp/importer/.venv/bin/python -I tools/draw_marks.py` |

Set Up and the Builds keep everything but the libraries under `<output>/Clip Bundles/`: the Bundle Folder (`KK/`), the Extractor's work (`extracting/KK/`) and the builds folder (`builds/KK/`), holding the settings, the queue and each item's result, the state, the log, the shared stage, each kind's plan, and Blender's preferences (`config/`). Every Blender the driver starts gets `BLENDER_USER_CONFIG` pointing to that `config/` folder, which must exist first or Blender quietly uses the user's own. A tool that runs the driver against a throwaway profile must pass the profile's `BLENDER_USER_RESOURCES` to the driver too, or its Blenders read the user's real extensions.

## Rules the code follows

- **No game content in the repository** (ADR 0005): no bundles, Clip Bundles, Export Bundles, built libraries, meshes, textures or Golden Clips. Snapshots hold counts, names, hashes and tags only. The Built-in Cards, the shipped thumbnails rendered from them (ADR 0017) and the Clip Listings (ADR 0018) are committed: they aren't game content.
- **Files only** (ADR 0001, ADR 0003): nothing a user runs starts or talks to a game. Developers run a game only to investigate.
- **Layers:** `extractor/` and `bundle/` never import `bpy`. `jobs/` and `deps/` import only the standard library. UnityPy is never imported in Blender's own process. Blender version checks (`bpy.app.version`) live only in `compat/`. KKBP is reached only through its public API.
- **Three platforms:** Windows, macOS arm64 and Linux x64. Use `pathlib`, never hard-coded separators, drive letters or Wine paths; no shell-only tooling (D26). A wheel must match the running Python and platform; never hard-code a tag.
- **Game differences** are data about each Game, not checks of the Game's id scattered through the code.
- **Find things by meaning**, such as a Clip's bone paths and the Studio List's columns, not by guessing from names. Where a name is the only marker the game gives (`p_cf_body_bone`, the `_S`/`_M`/`_L` suffixes, the `height` parameter), list it in one place.
- **One space:** Unity's axes are converted to Blender's in one module of the Extractor. Nothing else converts axes.
- **The contract**: change it only with the user's OK. The Schema Version is `0.x`, matched exactly, and every change raises its minor, until the release whose contract covers all three Games (ADR 0015); from `1.0`, additive changes raise the minor and anything else the major.

## Running the games safely

Follow "Running the games safely" in `../kkbp/CLAUDE.md`: check a game isn't running before launching it, stop it by its exact process name, and launch through `../games/play.sh`.

## The machine

- The games are in `../games/` (KK `Koikatsu`, KKS `Koikatsu Sunshine`, SVS `Summer Vacation Scramble`), HF Patched with BepInEx.
- Blender: 5.2.2 LTS in `~/.local/opt/blender-5.2.2/` (`min`) and the snap (`latest`). A process the Claude desktop app starts can't launch the snap; use `/snap/blender/current/blender`.
- UnityPy 1.25.4 is in KKBP's dev venv, `../kkbp/importer/.venv`.
- **The decoder's reference** is the old SB3Utility harness in `../koikatsu-animations/sb3-export-tool/` (C#, net46). It drives `../games/Koikatsu/[MODDING] Tools/SB3Utility v24.3.3/` under plain Wine and Wine Mono in the prefix `~/Games/prefixes/koikatsu`. Run it from the SB3Utility folder: `wine Z:<…>/sb3-export-tool/bin/harness.exe Z:<sb3 dir> Z:<abdata>/chara/oo_base.unity3d p_cf_body_bone Z:<clip bundle> Z:<out dir> <clip names…|--list>`. It writes one FBX per Clip, which KKBP's Import Animation reads.
- **The legacy Pose library 2.0**, the library this project replaces, is in `../kkbp references/Pose library 2.0/`: 124 .blend files of one-frame actions on KKBP's Rig, with catalogs and tags.
