# kkbp-animations

Turn the animations of your own KK, KKS or SVS install into Blender asset libraries for characters imported with [KKBP](https://github.com/kkbp-dev/kkbp):

- a **Pose Library**: one pose from every animation, ready for Blender's own pose library, or
- an **Animation Library**: every animation, frame for frame.

Every asset has a thumbnail, a catalog (SFW or NSFW, then posture) and tags in your language, so you can find what it does. A button in the Asset Browser applies an asset to the selected KKBP character, fitted to that character's height and to your scene's frame rate.

It runs in Blender on Windows, macOS (Apple Silicon) and Linux. It reads the game's files directly, so the game never has to start, and it ships no game content: your library is built from your own install. It is a sister project of KKBP and [kkbp-maps](https://github.com/kkbp-dev/kkbp-maps).

**Status:** v0.1, KK only, is being finished: it builds and applies on Linux, and the Windows and macOS zips are built the same way but haven't been tried yet. KKS and SVS come next (see the [roadmap](docs/design/roadmap.md)).

## Using it

1. Install [KKBP](https://github.com/kkbp-dev/kkbp) (a release with hook interface 2.5 or later), then the kkbp-animations zip made for your platform, in Blender 5.2 or later (Preferences > Get Extensions > Install from Disk).
2. In the 3D Viewport's sidebar, open the **KKBP Animations** tab. Pick your KK folder and an output folder, choose Poses or Animations, whether to include NSFW animations, the languages you want tags in besides English, and which catalogs to build (all by default; one or two take a fraction of the time).
3. Press **Build**. It runs in the background, so Blender stays usable; Cancel and Resume carry on where it stopped. The output folder gets the library (`KK Poses` or `KK Animations`) and the Clip Bundles it was built from, which the next Build reuses.
4. When it's done, **Add to Asset Libraries**, and the Asset Browser and the KKBP asset shelf show your library. Select a KKBP character and apply a Pose or Animation from either.

Your Blender preferences are never changed by a Build: the background Blenders keep theirs in the Build's own folder.

- [Design](docs/design/README.md)
- [Glossary](CONTEXT.md)
- [Decisions](docs/adr/)

Licensed under the MIT License; see [LICENSE](LICENSE) and [NOTICE](NOTICE).
