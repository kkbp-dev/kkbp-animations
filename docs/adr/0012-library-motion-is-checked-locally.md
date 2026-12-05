# The Golden libraries' motion is checked locally, not in the snapshot

Phase 4 is done when the Golden libraries match their snapshots on both Blender builds. The snapshot holds what an asset is: its name, catalog, tags, frame range, the controls it keys, whether its thumbnail is drawn. It doesn't hold the keyed values. They are derived from the game's Clips, so ADR 0005 keeps them out of the repository; and a hash of them can't survive two Blender builds, whose rigs evaluate a few floating-point steps differently. So `tools/build_golden.py` writes every asset's keyed values to `golden/<Game>/libraries/`, which git ignores, and compares the two builds' values within a tolerance (1e-3; on the Golden libraries of Phase 4 they agree to six decimals). The retarget itself is checked against KKBP's Import Animation (D25).

## Consequences

- A change in the motion shows as a difference between builds only when the builds disagree; a change that moves both the same is caught by the retarget comparison and by looking at the thumbnails.
