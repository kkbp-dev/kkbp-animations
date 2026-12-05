# Postures are worked out from the pose

An SFW asset's catalog is its Posture (D12): Standing, Sitting, Kneeling, Crouching or Lying. The game names none: Studio's categories mix postures with activities ("Eating", "Conversation", "Action"), and story mode's states say what a character does, not how she stands. So the Builder measures the Pose's frame of the Clip itself, on the Clip's own skeleton before any retarget: the hips' height against their height at rest, the tilt of the line from the hips to the neck, each thigh's angle from straight down, the knees' bend, the lower knee's height and how far the hips are above the knees. In order: a tilted body low down is Lying, unless it kneels on folded legs (bowing); hips well up with a thigh hanging down or the hips well above the knees is Standing (fighting stances, lunges, kicks and bending over included); a knee on the floor is Kneeling; hips low over deeply bent knees is Crouching; the rest is Sitting. On the whole KK Studio List every Clip in its Chair, Eating, Standing, Basic, Emotions and Conversation categories gets the Posture the category says, and of its 1,389 SFW entries a few dozen are borderline (sitting on a desk, sitting on the floor with the knees down). The Name Tables correct single entries or whole Studio categories where the rules are wrong.

## Considered Options

- **Postures from the Studio categories (rejected)**: only some categories are postures, and story mode and the H lists have none.
- **The legacy Pose library 2.0's catalogs (rejected)**: hand-sorted, and they mix postures with activities (Combat, Eating, Emote), which become tags here.
- **Measured from the pose, with corrections in the Name Tables (chosen)**.

## Consequences

- The thresholds are tuned on the whole KK Studio List, using its posture-like categories as a check; KKS and SVS are checked again when they come.
- A Height Blend is measured on its middle member, the one the asset holds.
