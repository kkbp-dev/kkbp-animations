# The Clip Bundle holds sampled frames, not the game's curves

The game stores a Clip as curves: cubic keys where it streams them, samples where it packs them dense, and one value where a curve is constant (ADR 0001). The Clip Bundle doesn't carry those. The Extractor evaluates them as Unity does and writes each bone's local translation, rotation and scale at every frame at 30 fps, storing a track that never changes once. Both libraries need frames anyway: a Pose is one frame and an Animation a key on every frame (D7). So the Builder needs no curve maths and can't evaluate a cubic differently from the Extractor, and two Clips are compared frame by frame for ADR 0006 with no further decoding.

## Considered Options

- **The game's curves, converted to Blender's space (rejected)**: lossless and about the same size, since the game's keys are dense, but it puts a curve evaluator in `bundle/` and makes the Builder sample what the Extractor has already sampled to compare Clips.
- **Every bone at every frame (rejected)**: simplest, but about ten times the size, as most of a Clip's 963 bindings are constant.
- **Frames, with constant tracks stored once (chosen)**.

## Consequences

- Between frames the Clip Bundle knows only what the Builder interpolates. Apply resamples Animations at other frame rates (D17) from the frames, as it would from the library's keys.
- The 17 KK Clips that aren't 30 fps in the game are sampled at 30 fps like the others.
- A Game's H Clips take about 1 to 2 GB of the Bundle Folder; they come only with the NSFW option on.
