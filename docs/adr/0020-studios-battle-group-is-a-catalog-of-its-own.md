# Studio's Battle group is a catalog of its own

ADR 0011 made every SFW asset's catalog its Posture and turned activities into tags, rejecting the legacy Pose library 2.0's mixed catalogs such as Combat. But KK's Studio List has a whole group of game moves, Battle (バトル): a female and a male set of cut-ins, attacks, defending and being knocked down for each of 17 fighting styles and weapons, 278 Clips that no other Source List plays. Sorted by Posture they filled the SFW catalogs: 235 of Standing's 718 assets, 25 of Lying's 58. Users looking for a standing pose had to scroll past them (kkbp-dev/kkbp-animations#3).

So an SFW asset can have a catalog other than its Posture when the Name Tables say so: `[catalogs]` maps a Studio group, a Studio category or a single entry to a catalog under `SFW`, and KK's has one row, `"studio/8" = "Battle"`. As with the Posture, the asset's first SFW entry decides. A hand pose still goes under `Hands`. The Posture is still worked out and still tags the asset, so searching for "Standing" finds a standing Battle move too.

## Considered Options

- **Postures only, Battle as a tag (rejected)**: the issue.
- **A check of the Battle group in the code (rejected)**: the Games differ (D3), so which groups get a catalog is data about the Game, in its Name Tables, where KKS and SVS can add their own.
- **Battle split by sex, or by fighting style (rejected)**: the `female` and `male` tags already filter it, and 17 styles of 16 assets each make catalogs too small to browse.
- **A `[catalogs]` table in the Name Tables (chosen)**.

## Consequences

- KK's SFW catalogs: Standing 483, Sitting 105, Kneeling 49, Lying 33, Crouching 23, Battle 278, Hands 129.
- A Set Up over a library built before this moves the built Battle assets into `SFW/Battle`'s files without building them again: Set Up keeps a built asset by its key, wherever the new plan puts it (D21). Their thumbnails are keyed by asset, so the pack needs no new ones (ADR 0017).
