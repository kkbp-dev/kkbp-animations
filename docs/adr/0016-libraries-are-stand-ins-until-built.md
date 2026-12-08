# A library is Stand-ins until its assets are built

The full KK Builds of Phase 6, with NSFW, took 2.1 hours for the Pose Library and 6.2 hours for the Animation Library on top of a 13-minute extraction, almost all of it in the Builder's per-asset work (about 1.8 s a Pose). Few users will use more than a small part of 4,305 assets, and nobody should wait hours before seeing one. So the libraries are made on demand.

**Set Up** extracts the whole Game (with or without NSFW, as chosen) and writes both libraries at once as **Stand-ins**: every asset the plan has, with its name, catalog, tags and description, and the thumbnail that ships with the extension (ADR 0017), but no motion. It takes minutes. The user browses, searches and picks from the whole library straight away. An asset is built when it is wanted: **Apply** on a Stand-in builds it in the background and then applies it, and **Build Poses** in the Asset Browser's context menu builds every selected Stand-in. A built asset is an ordinary asset, with its own thumbnail, so Blender's own pose tools (Apply Pose, flipped, blending) work on it. The catalog checkboxes stay, to build whole catalogs.

A Stand-in's action is empty. Blender's own pose shelf can't be given an operator of ours (D15, D19), so it would apply nothing silently; the Stand-in is marked instead: its thumbnail carries a hammer badge and a dashed outline, it has the tag `not built`, and its description starts by saying how to build it.

## Considered Options

- **Build everything (rejected)**: hours before the first asset, for assets that are rarely used.
- **A thumbnail pass on the user's machine, then build on demand (rejected)**: a thumbnail needs the Clip retargeted onto a Reference Character and rendered, which is most of a Pose's cost.
- **One library whose assets are built as a Pose or an Animation (rejected)**: every click would need a second choice, and Blender's pose tools only make sense on one-frame actions. There stay two libraries, Poses and Animations, each of all the assets; building in one doesn't build in the other.
- **Stand-ins, built on demand (chosen)**.

## Consequences

- Building one asset needs a Blender process and the stage (KKBP importing the Reference Characters). Set Up makes the stage, so an Apply on a Stand-in waits only for a background Blender to start, build the asset and write its file: seconds, shown in the header with Esc to cancel. It applies to the characters selected when the user clicked.
- Builds run one at a time from one queue, so only one background Blender holds the stage in memory; an Apply goes to the front of the queue.
- A catalog leaf is split into files of at most 100 assets, so building one asset rewrites one small file, replacing the Stand-in with the asset; the Asset Browser never shows both. The files are saved compressed.
- Tags are on Stand-ins too, so search finds unbuilt assets. Changing the tag languages rewrites every file's tags without building anything again.
- Asset data gets a new version: Apply has to tell a Stand-in from an asset.
- A library made before this, with whole-leaf files, isn't migrated (v0.1 is unreleased): Set Up asks before replacing it.
