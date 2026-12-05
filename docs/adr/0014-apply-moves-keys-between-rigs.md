# Apply moves each key from the Reference Character's Rig to the character's

An asset's keys are made by KKBP's retarget on a Reference Character's Rig. A Rig's controls stand a little differently on each body: KKBP builds the Rig from the character's own skeleton, so a wider hip or a longer leg tilts the controls' rest. A key is a rotation from the control's own rest, so the same key on another Rig turns its control the other way round a slightly different axis: copied as they are, a key lands off by as much as the two rests differ, most on a bent arm or leg. And the retarget moves the torso as the game moves the hips joint, scaled by that joint's height and turned about it (KKBP's ADR 0065), and both differ from body to body.

So Apply doesn't copy keys. Each asset records the Reference Character's Rig at rest: where its hips joint is, and each keyed control's rest rotation and head. Apply turns each key into the change it makes in the Rig's space, which doesn't depend on the body, and back into a key on the character's own rest. The torso's key gives back how far the Clip moved the hips, as a share of the hips joint's height, and Apply moves the character's own hips joint (`kkbp.hips_joint`) by that share of its height and turns the body about it. The result is the action KKBP's retarget would have made on that character from the Clip: on the Golden libraries, on characters of five heights, KKBP's KK sample and the male, every control within 0.0002° and the hips joint within 0.001 mm, on both Blender builds.

A Height Blend is mixed on the members' keys before they are moved: rotations mixed the short way by the game's weights, and the hips' moves as shares of the joint's height, so each member is fitted exactly as a single Clip would be. The game mixes each of its bones instead, and some Rig controls span two game bones (the shin control spans `leg01` and `leg03`), so at a height between two members the mixes differ slightly, most at the end of the leg: on 608 mixed checks the average control is 0.0002° off and the worst a toe 0.17° off, invisible at any size. At a member's own height (0, 0.5 or 1) there is no mix and no difference. So D25 judges Apply at 0.1°, like the retarget, except a Height Blend mixed at a height between two members, which is judged at 0.25° (the user's call): matching the game's own mix exactly would need the Clip on Apply.

## Considered Options

- **Copy the keys (rejected)**: exact only on a body shaped like the Reference Character's.
- **Retarget the Clip again on Apply (rejected)**: exact for Height Blends too, but Apply would need the Clip Bundle beside the library, and a long Animation would take seconds per character instead of a fraction of one.
- **Move each key between the two Rigs' rests (chosen)**.

## Consequences

- Each asset carries its Reference Rig's rest for the controls it keys, about 2 KB; the asset data's version is 2, and a library built before it must be rebuilt.
- The fit needs KKBP's hips joint, made public as `kkbp.hips_joint` in hook interface 2.5. A character whose KKBP bundle is gone has no hips joint from KKBP: Apply takes the Rig's copy of the game's hips bone instead, an estimate.
- Three KK Height Blends of 2,988 have members of unequal length (the most uneven: `_S` 345 frames, `_M` and `_L` 325); the game plays each member at the same share of its length, and so does Apply. Between the Clip's 30 fps samples Apply follows the asset's curves, which the Clip Bundle can't check (ADR 0009): against the samples joined by straight lines they differ by up to 0.5° on a finger, reported, not judged.
