# One asset library for every Game

Up to v0.2 each library was an asset library of its own, "KKBP Poses" and "KKBP Animations", in the output folder as `KK Poses` and `KK Animations`. KKS brings two more, and every Game would add two entries to Blender's list of asset libraries.

So the output folder holds `KKBP Animations/`, the one folder Blender has as the asset library "KKBP Animations", and each library is a folder in it, `<Game> Poses` or `<Game> Animations`. Each is also a catalog of its assets under the root catalog "KKBP Animations": `KKBP Animations/KK Poses/SFW/Standing`, `KKBP Animations/KKS Animations/NSFW/Service`. Blender's "All Libraries" merges every asset library's catalogs into one tree, and the root keeps the Games' libraries together there instead of adding one top catalog for each. Blender reads one catalog file, at the asset library's root, so each library keeps the catalogs it uses in a list of its own (`catalogs.json`), and Set Up writes the shared catalog file from every library's list. Set Up of one Game leaves the others' libraries and catalogs as they are.

The Clip Bundles stay beside it in the output folder, outside the asset library: Blender would scan their files, and Set Up's stage is a .blend file.

## Considered Options

- **Two asset libraries for every Game (rejected)**: four entries with KKS, six with SVS, each to add and keep in Preferences.
- **Two asset libraries, Poses and Animations, each with a catalog per Game (rejected)**: each library would still be a folder per Game holding its own catalog file, and Blender reads only the root's.
- **The output folder as the asset library (rejected)**: Blender would scan the Clip Bundles too, and the stage would show up there.
- **One asset library, a catalog per Game and kind (chosen)**: the user's call.

## Consequences

- KK's catalogs are `KK Poses/…` and `KK Animations/…` now, where they were `KKBP Poses/…` and `KKBP Animations/…`. They keep the old paths' UUIDs, so assets built before, and copies of them in users' files, stay in their catalogs. Other Games' UUIDs are uuid5 of their own paths.
- The first time the N-panel sees an output folder with libraries where they were before, it moves them into `KKBP Animations/`, writes their catalog lists from their old catalog files, and takes the old asset library entries out of Preferences. Nothing is built again.
- An entry already called "KKBP Animations" that points to another folder stays; the libraries are added as "KKBP Animations 2".
- A Stand-in of another Game or output folder than the N-panel's can't be built from the Asset Browser; it says so.
