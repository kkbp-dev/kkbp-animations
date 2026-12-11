# kkbp-animations

Turn the animations of your own KK, KKS or SVS install into Blender asset libraries for characters imported with [KKBP](https://github.com/kkbp-dev/kkbp):

- a **Pose Library**: one pose from every animation, ready for Blender's own pose library, and
- an **Animation Library**: every animation, frame for frame.

<p align="center"><img src="docs/images/readme/hero.png" alt="A KKBP character in Blender with the Lip Balm Idle pose applied, beside the Asset Browser showing the Pose Library's Standing catalog, where poses not built yet carry a hammer and a dashed outline" width="900"></p>

Every asset has a thumbnail, a catalog (SFW or NSFW, then posture) and tags in your language, so you can find what it does. A button in the Asset Browser applies an asset to the selected KKBP character, fitted to that character's height and to your scene's frame rate.

Setting up takes a few minutes: both libraries appear at once with every asset in them, each a **Stand-in** (marked with a hammer and a dashed outline) until you use it. Applying a Stand-in builds it in seconds, then applies it; from then on it is an ordinary asset that Blender's own pose tools work with too.

It runs in Blender on Windows, macOS (Apple Silicon) and Linux. It reads the game's files directly, so the game never has to start, and it ships no game content: your library is built from your own install. It is a sister project of KKBP and [kkbp-maps](https://github.com/kkbp-dev/kkbp-maps).

**Status:** v0.1, KK only, is being finished: it builds and applies on Linux, and the Windows and macOS zips are built the same way but haven't been tried yet. KKS and SVS come next (see the [roadmap](docs/design/roadmap.md)).

## Using it

1. Install [KKBP](https://github.com/kkbp-dev/kkbp) (a release with hook interface 2.5 or later), then the kkbp-animations zip made for your platform, in Blender 5.2 or later (Preferences > Get Extensions > Install from Disk).
2. In the 3D Viewport's sidebar, open the **KKBP Animations** tab. Pick your KK folder and an output folder, whether to include NSFW animations, and the languages you want tags in besides English.
3. Press **Set Up**. It runs in the background for a few minutes, so Blender stays usable. The output folder gets both libraries (`KK Poses` and `KK Animations`) and the Clip Bundles they are built from.
4. **Add to Asset Libraries**, and the Asset Browser and the KKBP asset shelf show both. Select a KKBP character and apply a Pose or Animation from either: a Stand-in is built first, with its progress in the header (Esc cancels).
5. To build several at once, select them in the Asset Browser and right-click › **Build Poses** (or **Build Animations**). To build whole catalogs, tick them under **Build Catalogs** in the sidebar tab, where each shows how long it takes. Builds run one at a time in the background; Cancel stops them and Resume carries on after Blender closes.

Running Set Up again, say to add NSFW or after an update, keeps what you built unless its animation changed. Your Blender preferences are never changed: the background Blenders keep theirs in the output's own `Clip Bundles` folder.

- [Design](docs/design/README.md)
- [Glossary](CONTEXT.md)
- [Decisions](docs/adr/)

Licensed under the MIT License; see [LICENSE](LICENSE) and [NOTICE](NOTICE).
