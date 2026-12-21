# kkbp-animations

Turn animations from your KK, KKS or SVS install into Blender asset libraries for characters imported with [KKBP](https://github.com/kkbp-dev/kkbp):

- a fully featured **Animation Library**: every animation in the game
- a simple **Pose Library**: one pose from each animation

[Download](https://github.com/kkbp-dev/kkbp-animations/releases) · [Usage instructions](https://github.com/kkbp-dev/kkbp-animations#Usage)

<p align="center"><img src="docs/images/readme/hero.png" alt="A KKBP character in Blender with the Lip Balm Idle pose applied, beside the Asset Browser showing the Pose Library's Standing catalog, where poses not built yet carry a hammer and a dashed outline" width="900"></p>

Every asset has a thumbnail and tags so you can find what it does. A button in the Asset Browser applies an asset to the selected KKBP character, adjusted to that character's height and to your scene's frame rate.

Setting up takes a few minutes. Both libraries will appear with temporary assets in them, denoted by the dashed line around each thumbnail. The plugin will build each pose on demand. Applying an un-built pose builds it. You can also build multiple poses or an entire catalog at once. Once an animation is built, it is an ordinary pose asset that will work with the built in Blender pose asset tools.

It runs in Blender on Windows, Mac and Linux. It reads the game's files directly, so the game never has to start, and it ships no game content: your library is built from your own install.

**Status:** v0.3 reads KK and KKS. It builds and applies on Linux; the Windows and macOS zips are built the same way but haven't been tried yet. SVS comes next (see the [roadmap](docs/design/roadmap.md)).

## Usage

1. Install [KKBP](https://github.com/kkbp-dev/kkbp) v2026.12.08 or later in Blender 5.2 or later (Preferences > Get Extensions > Install from Disk > Select the extension's zip file).
2. Install [the kkbp-animations zip made for your platform](https://github.com/kkbp-dev/kkbp-animations/releases) 
3. In the 3D Viewport's sidebar, open the **KKBP Animations** tab. Pick your KK or KKS folder and an output folder, whether to include NSFW animations, and the languages you want tags in besides English.
4. Click **Set Up** and wait a few minutes for the animation clips to extract. The output folder gets a new `KKBP Animations` folder, which holds both asset libraries and the extracted animation clip data.
    1. KK and KKS have overlapping animation data. If you own KKS, you can build the entire library from that. If you want to keep them separate you can build the KK library, then build the KKS library with the `Leave Out What KK Has` option to skip the duplicated animations the KK library has (this option is on by default).
6. When setup is finished, click the **Add to Asset Libraries** button to add the **KKBP Animations** asset catalog.
7. Select a KKBP character, right click an animation asset in the library and click **Apply to Selected Character**. A background blender process is opened, the animation is built on-demand and then applied to your character. Once an animation or pose is built, the thumbnail changes to indicate it is available to use as a normal blender asset.
8. (Optional) To build several assets at once, select them in the Asset Browser and right-click › **Build Poses** (or **Build Animations**).
9. (Optional) It is recommended to use the on-demand system rather than building the whole catalog because it can take several hours to build. If you want to build the whole catalog anyway, open the kkbp-animations sidebar and tick which ones you want under **Build Catalogs**. Builds run one at a time in the background. Clicking `Cancel` or closing Blender stops the build, and `Resume` let's you resume where it left off.
10. (Optional) Running Set Up again after an update (or to add NSFW) keeps what you built unless its animation changed.
