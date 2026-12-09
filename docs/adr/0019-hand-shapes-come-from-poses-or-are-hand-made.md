# Hand Shapes come from Poses or are hand-made

D12 put only Studio's own hand poses under `Hands`: 21 shapes, each for the left and the right hand. The legacy Pose library 2.0 had 45 of its own there (Claw, Closed Fist, Finger Pose, Grip, Hand Around Hips, Open Palm, Relaxed Hand), and users missed the variety (kkbp-dev/kkbp-animations#2). Compared with every Pose of a full KK Build, finger joint by finger joint, 40 of them are one hand of a body Pose: 26 within 1°, the rest within 12° and alike to the eye, the small difference likely from the old importer. Four (Finger Pose 5, 6, 8 and 10) are 19° to 48° from every Pose: the user made them by hand in Blender. One was the same hand as another (Open Palm 4, dropped).

So a library also gets **Hand Shapes**: one hand of a Pose, taken alone as a hand-pose asset under `SFW/Hands`, after Studio's hand poses.

- **From the game**: the Name Tables list each by name, with the entry whose Pose it is and the hand the game poses (`[hand_shapes]`). The asset is that hand's fingers at the Pose's frame, everything above the hand at rest, retargeted as any Clip is: so applying it moves the fingers only, like Studio's hand poses. Its Clip and Pose come from the user's own install, as every asset's do.
- **The other hand** is the same shape mirrored across the character's middle before the retarget: each finger bone's turn from rest, mirrored, on its twin. Studio's own pairs check it: each of its 20 left hand poses, mirrored, is the game's right one within 0.008° (`tests/game/test_kk_hand_shapes.py`).
- **Hand-made**: the four the user made are values, not game content, so they ship in `names/hand_made.json`: each hand's 15 finger controls on KKBP's Rig, with the Rigify finger masters the legacy actions also turned folded into them (every finger bone within 0.001 mm). They are keyed straight onto the Reference Character's Rig, both hands as the user made them.
- **Names** are the legacy library's, with (Left) or (Right), Open Palm renumbered after the dropped one. A name another asset has gets "Hand Shape" added.
- **Keys** are hashes of what makes the motion (the Clip, the frame and both hands, or the hand-made values), so thumbnails and built assets are found again across Set Ups as a Clip's are (ADR 0017, D21).
- **Both kinds of library** hold them, as they do Studio's hand poses (D7): a single key in the Animation Library too.

## Considered Options

- **Studio's hand poses only (rejected)**: the issue.
- **Every distinct hand of every Pose, picked by a threshold (rejected)**: over 8,500 hands to sort into hundreds of near-duplicates with made-up names.
- **Copy all 44 legacy hands' values (rejected)**: 40 of them come from the game; taken from the user's install they stay the game's own, mirror exactly, and need no rotation data in the repository.
- **Mirroring on the Rig, or Blender's pose flip, for the other hand (rejected)**: Apply can't flip, and mirroring the game bones before the retarget is checked against the game's own pairs.
- **A row list in the Name Tables plus a hand-made file (chosen)**.

## Consequences

- `SFW/Hands` holds 129 assets in KK: Studio's 41 and 88 Hand Shapes (44 shapes, each hand). D12's catalogs and the N-panel's checkboxes don't change.
- A row whose entry plays no SFW asset in the plan (another Game version, or a mistake) is reported in the Build Report, not made.
- A Hand Shape isn't its Clip, so the asset's data says it is one and where it comes from (`hand_shape`, `shape`, `hand`): `tools/blender/apply_check.py` checks a game Hand Shape against its own hand retargeted onto each character, and leaves the hand-made ones out, having no Clip. Apply needs nothing new: the asset data stays at version 3.
- The thumbnails of the 88 are rendered from a Build of `SFW/Hands` and added to the pack (ADR 0017).
- Hand Shapes for KKS and SVS are rows in their own Name Tables, made when those Games come; the hand-made ones are every Game's.
