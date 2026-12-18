# A library leaves out what another Game's library has

KKS's Source Lists hold nearly all of KK's: its Studio List has every one of KK's entries, and most of KK's H Positions are in its H lists. Its Clips are KK's, saved again by a newer Unity, so they are close to KK's but not the same bytes, and they get Content Hashes of their own. With both Games in one asset library (ADR 0026), a user who has both would have most of KK's assets twice.

So each Game can ship a **Game Overlap** with another Game: its Clips that the other Game has too, by Content Hash, and whether an SFW entry of the other Game plays each. The developer writes it from whole extractions of both Games with NSFW (`tools/game_overlap.py`). A Clip is the other Game's when one of the other Game's Clips with its name, sex, length and loop flag moves the same by the Extractor's own rules (ADR 0006). KKS ships one with KK; KK ships none, being the first. KKS's has 10,014 of its 16,443 Clips, 1,176 of them in an SFW entry of KK, the largest difference 0.073°; 6,134 KKS Clips share a name, sex, length and loop flag with one of KK's and move differently.

Set Up has the option "Leave Out What KK Has", on by default, shown when the other Game's library is in the libraries' folder. With it on, an asset is left out when the other Game's library of its kind has been set up beside it and every Clip the asset plays is the other Game's: an SFW one, or any when that library was set up with NSFW. Its Hand Shapes go with it, and so do the hand-made Hand Shapes, which every library has. Set Up of KKS after KK leaves KK's assets out; Set Up of KK after KKS does nothing to KKS, whose Builds then say to run Set Up again.

## Considered Options

- **Compare the libraries at Set Up (rejected)**: it needs both Games' Clip Bundles decoded, and a user may have set up KK long ago or from another install.
- **Match by Source List entry (rejected)**: KKS's maker list holds KK's poses in another order, and many of KKS's H states share a name with KK's but move differently; what a user sees in a pose is its Clip.
- **Leave out KK's assets from KK's library instead (rejected)**: KK is set up first by most users, and its library would change under them when they add KKS.
- **A list shipped with the later Game, applied when the other's library is beside it (chosen)**.

## Consequences

- A KKS library beside KK's holds what KK's doesn't: KKS's own entries, and the KK entries whose Clips KKS changed. A KKS asset left out is still one KKS plays; the KK asset holds its KK names and tags.
- The overlap names Content Hashes, so it holds for the decoder and identity rules it was written by, as a Clip Listing does (ADR 0018); written by others, it is not used, and nothing is left out.
- The option and the other Game's libraries are part of the plan's fingerprint: setting up the other Game, or turning the option off, plans again. Built assets that stay in the plan stay built.
