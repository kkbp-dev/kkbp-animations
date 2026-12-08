# A Clip Listing ships with each Game

ADR 0006 tells Clips apart by comparing their decoded curves, and the answer is the same on every install with the same game data. Measured on a full KK extraction with NSFW (profiled, 935 s): reading the Source Lists took 6%, decoding all 13,331 game Clips 58%, and comparing them to merge 3,194 duplicates 36%. Every user's Set Up repeated work whose result was known in advance.

So each Game ships a **Clip Listing**, written by a developer tool from a full extraction of the developer's install: every bundle that holds a Clip the Source Lists name, with the bundle file's hash, and in it every game Clip by its object, with its own Content Hash and the group of game Clips it is one Clip with. The Extractor already hashes each bundle file. Where a bundle's hash matches the listing's, its game Clips follow the listing: of each group, only the game Clip the Extractor keeps (the first present, in the order Studio, maker, story mode) is decoded, and nothing is compared. Decoding the kept game Clip gives its Content Hash, which must be the listing's. A bundle the listing doesn't have, or whose hash differs, is decoded in full and its Clips compared as before (ADR 0006), against every Clip kept so far, listed or not.

The listing holds locations, names and hashes only, like the snapshots, so ADR 0005 allows it in the repository.

## Considered Options

- **Compare every time (rejected)**: over a third of Set Up spent re-deriving a known answer.
- **Trust the listing for a known game version and skip the checks (rejected)**: installs differ by DLC and patch level, and a wrong merge would silently give an asset the wrong motion.
- **Hash each game Clip's raw bytes (rejected)**: reading every object's bytes costs a pass through UnityPy per Clip, and patches replace whole bundles anyway.
- **A listing checked bundle by bundle, with the comparison kept for the rest (chosen)**.

## Consequences

- The Clip Bundle doesn't change: the same Clips, origins and ids come out either way. A test checks that an extraction with the listing equals one without it.
- The comparison stays: mods (Phase 9) and installs the listing doesn't cover still need it.
- A change to the decoder or to ADR 0006's tolerances means writing the listing again, from the developer's install, before a release.
- With the comparisons and duplicates gone, decoding is most of what is left of Set Up. The Extractor decodes bundles in several worker processes (at most four, as many as free memory and cores allow, each watched like any Build step), and in one when memory is short.
