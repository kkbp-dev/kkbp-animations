# NSFW is also what the pose is, not only where the game lists it

D3 made an entry NSFW when the game puts it with its H content: Studio's H animations, and the story states the Game's data lists. D4 makes an asset NSFW only when every entry playing it is. KK's data left eleven assets SFW that are not:

- Six story states, `Masturbation` to `Masturbation4`, `Shower` and `Toilet`, play the very Clips that Studio's Special H Positions play. The story entry is SFW, so D4 kept the asset SFW: in `SFW/Standing` and `SFW/Sitting`, and in a library Set Up without NSFW too.
- The maker lists its five H poses, "Ｈ１" to "Ｈ５" (`Pose_H_00` to `_04`), with its other poses and marks none of them apart.

So a Game's data can list more NSFW story states and NSFW maker poses. KK's list both, and Clip Bundle 0.3 lets a maker entry be NSFW, where 0.2 held it to `false`. Like every NSFW entry they are extracted only with Set Up's NSFW option. The six story states then share an asset with their H Position's entry and go under it, `NSFW/Special/<H Position>` (ADR 0021). The H poses have no H Position, so they get a catalog of their own, `NSFW/Maker`, with its own checkbox.

## Considered Options

- **An asset is NSFW when any entry playing it is (rejected)**: it fixes the six story states only with NSFW on. With it off the H entries aren't extracted, so the story entries alone would still put them in the SFW library. And it can't see the maker's H poses, which no H entry plays.
- **The Name Tables mark entries NSFW for the Builder (rejected)**: no contract change, but a Bundle Folder extracted without NSFW would still hold them, and the Builder would have to hide them.
- **The Game's data lists them, and the Extractor marks them (chosen)**: what the NSFW option leaves out is decided in one place, before anything is decoded.
- **The H poses under a Posture inside NSFW, or under Special (rejected)**: Special is an H kind, its sub-catalogs are H Positions, and no H Position plays these Clips.

## Consequences

- The contract is at 0.3; a Bundle Folder of 0.2 is extracted again at the next Set Up, which also brings the new flags.
- KK's library with NSFW keeps its 4,393 assets; without NSFW it has 1,089, eleven fewer. The six story assets take their H Position's names. Their thumbnails are keyed by asset and stay (ADR 0017).
- The N-panel lists 8 NSFW checkboxes; Maker shows only where the plan has NSFW maker poses.
