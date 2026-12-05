# Assets hold the game's motion: no arm stretch, and the retarget moves the hips joint

The legacy importer had an option to key the arms 5% longer, "because it makes the animation more accurate to the in-game one for some poses", and KKBP's Import Animation kept it ("Lengthen arms", on by default). Measured in Phase 4 on the mesh, it isn't a fix for an error in the retarget. The Reference Character imported without KKBP's Rigify Hook, its game bones posed by each Clip, was compared vertex by vertex with the Rigify rig after the retarget. The stretch brings the hands about 1 cm closer to the game where the arms are bent and puts them 1.5 to 2.3 cm further off where they are straight or at rest. So the libraries' assets key no arm scale: Blender's own pose library and Apply would carry it onto every character.

The same measurement found a real error, now fixed in KKBP (its ADR 0065): the retarget moved the torso control as the game moves the hips, and the control sits about 6 cm below the game's hips joint, so a lying Clip shifted the whole body by 6 cm. It now moves the game's hips joint.

## Considered Options

- **Line each rig control's rest direction up with the game's before transferring its rotation (rejected)**: KKBP's Rigify Hook bends the elbows and knees and moves the finger and ankle joints, so the rig's bones point differently from the game's at rest. Turning each control by that difference made the rig's joints land where the game's do, but the mesh is skinned to the rig's deform bones, and the plain transfer already turns each one exactly as the game turns its bone. The correction turned the feet 17° off and the shins and feet up to 2 cm worse.

## Consequences

- KKBP 2.4's `kkbp.retarget` is called with `stretch_arms=False`.
- What still differs from the game, 0.4 to 1 cm on average, is how the Rigify rig deforms: its pivots and the twist it spreads along the upper arm.
