# kkbp-animations

Turn animations from your KK, KKS or SVS install into Blender asset libraries for characters imported with [KKBP](https://github.com/kkbp-dev/kkbp):

- a fully featured **Animation Library**: every animation in the game
- a simple **Pose Library**: one pose from each animation

[Download](https://github.com/kkbp-dev/kkbp-animations/releases) · [Usage instructions](https://github.com/kkbp-dev/kkbp-animations#Usage)

<p align="center"><img src="docs/images/readme/hero.png" alt="A KKBP character in Blender with the Lip Balm Idle pose applied, beside the Asset Browser showing the Pose Library's Standing catalog, where poses not built yet carry a hammer and a dashed outline" width="900"></p>

Every asset has a thumbnail, a catalog and tags in your language, so you can find what it does. A button in the Asset Browser applies an asset to the selected KKBP character, fitted to that character's height and to your scene's frame rate.

Setting up takes a few minutes. Both libraries will appear with temporary assets in them, denoted by the dashed line around each thumbnail. The plugin will build each pose on demand. Applying an un-built pose builds it. You can also build multiple poses or an entire catalog at once. Once an animation is built, it is an ordinary pose asset that will work with the built in Blender pose asset tools.

It runs in Blender on Windows, Mac and Linux. It reads the game's files directly, so the game never has to start, and it ships no game content: your library is built from your own install.

**Status:** v0.3 reads KK and KKS. It builds and applies on Linux; the Windows and macOS zips are built the same way but haven't been tried yet. SVS comes next (see the [roadmap](docs/design/roadmap.md)).

## Usage

1. Install [KKBP](https://github.com/kkbp-dev/kkbp) v2026.12.08 or later in Blender 5.2 or later (Preferences > Get Extensions > Install from Disk).
2. Install [the kkbp-animations zip made for your platform](https://github.com/kkbp-dev/kkbp-animations/releases) 
3. In the 3D Viewport's sidebar, open the **KKBP Animations** tab. Pick your KK or KKS folder and an output folder, whether to include NSFW animations, and the languages you want tags in besides English.
4. Press **Set Up**. It runs in the background for a few minutes, so Blender stays usable. The output folder gets `KKBP Animations`, holding both libraries (`KK Poses` and `KK Animations`, or `KKS Poses` and `KKS Animations`), and the Clip Bundles they are built from. Set up KK and KKS into the same output folder to have both Games in one asset library: with **Leave Out What KK Has**, on by default, KKS's libraries leave out the animations KK's already have.
5. **Add to Asset Libraries**, and the Asset Browser and the KKBP asset shelf show them as one library, **KKBP Animations**, with a catalog for each Game's Poses and Animations. Select a KKBP character, right click a pose asset, and click **Apply to Selected Character**. A background blender process is opened, the pose is automatically built and then applied to your character. Once a pose is built, the thumbnail changes to indicate the pose is available to use as a normal blender pose asset.
6. To build several at once, select them in the Asset Browser and right-click › **Build Poses** (or **Build Animations**). To build whole catalogs, tick them under **Build Catalogs** in the kkbp-animations sidebar tab, where each shows how long it takes. Builds run one at a time in the background; Cancel stops them and Resume carries on after Blender closes.
7. Running Set Up again to add NSFW (or after an update), keeps what you built unless its animation changed. Your Blender preferences are never changed: the background Blenders keep theirs in the output's own `Clip Bundles` folder.
