# Standing is split into sub-catalogs

ADR 0011 made an SFW asset's catalog its Posture, and ADR 0020 took Studio's Battle group out of Standing. Standing still held 477 of KK's assets, four times Sitting's 103, and it was the one catalog hard to browse: idles, conversation, emotions, walks, activities and photo poses all in one list.

So the Name Tables can split a Posture into sub-catalogs, `SFW/<Posture>/<sub-catalog>`. A `[subcatalogs.<Posture>]` row names an entry, a Studio category or group, a story state for every personality (`story/base/<state>`) or a whole Source List (`maker`, `story`), and the most specific row wins. The rows apply only to assets the Posture already holds: the Posture is still worked out from the pose (ADR 0011) and still tags the asset. KK splits Standing into Idle (88), Talk (60), Emotions (53), Locomotion (21), Actions (114) and Posing (141); the other Postures stay whole. A Standing asset no row names stays in Standing itself, and the Build Report lists it with the unknown names, so the Golden snapshot's count catches a gap.

Each sub-catalog is a catalog leaf with its own checkbox and files (`SFW/Standing/Idle/01.blend`). The Posture's own checkbox stays, above its sub-catalogs, and builds all of them: a leaf builds every leaf below it. So a Standing tick, or a queued Build of Standing, made before the split still builds all of Standing.

## Considered Options

- **The Battle way, a `[catalogs]` row per Studio category (rejected)**: those rows replace the Posture, so a category with sitting poses too, such as Holiday, would pull them into Standing.
- **Split by motion, still, loop or once (rejected)**: the `still`, `loop` and `once` tags already filter that, and it doesn't say what the pose is.
- **One checkbox per Posture, as for an H kind's positions (rejected)**: Standing's sub-catalogs hold 21 to 141 assets each, worth building one at a time; an H kind has about 35 positions.
- **Sub-catalog rows in the Name Tables, a checkbox per sub-catalog under the Posture's (chosen)**.

## Consequences

- An SFW catalog is now a leaf of its own; an NSFW leaf is still its H kind (ADR 0021).
- A Set Up over a library built before this moves its built Standing assets into their sub-catalogs' files without building them again (D21). Their thumbnails are keyed by asset and stay (ADR 0017).
- The sub-catalogs aren't tags: Blender's asset search already finds a pose by its name, Posture and Studio category.
