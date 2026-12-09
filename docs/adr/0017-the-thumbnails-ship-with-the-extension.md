# The thumbnails ship with the extension

Stand-ins (ADR 0016) need thumbnails before anything is built, and a thumbnail can't be made on the user's machine without most of the work of building its asset. So the extension ships them: the developer renders every asset's thumbnail once, from a full Build on their own install, and each zip carries them.

A thumbnail isn't game content in the sense of ADR 0005. It is an image rendered in Blender, outside the game, of the Reference Character made from a Built-in Card; no mesh, texture or Clip from the game's files is in it, and none can be taken back out of it. ADR 0005 still keeps everything else out: bundles, decoded Clips, Export Bundles, built libraries, meshes and textures.

The thumbnails are WebP at quality 85, 256 pixels, with a transparent background since ADR 0022, about 8 KB each with their alpha (3.8 KB on the old opaque background): one file per Game (`extension/kkbp_animations/thumbnails/KK.zip`, 35 MB for KK's 4,393 assets with NSFW), committed through LFS like the Built-in Cards, and written by a developer tool from a full Build. Each is named after its asset's key, the Content Hash of its Clip or Height Blend, which is the same on every install with the same game data. One set serves both libraries: an Animation's thumbnail shows its middle frame, which is its Pose.

## Considered Options

- **Stand-in thumbnails drawn without Blender, a mannequin from the Clip Bundle's bones (rejected)**: minutes to draw, but a poor picture to choose 4,305 assets from, and the user's own call was to ship the real ones.
- **No thumbnail until built (rejected)**: names alone don't tell poses apart.
- **Keep them out of git and package them from the developer's renders (rejected)**: the zip would depend on one machine's state.
- **Ship the renders in the zip (chosen)**.

## Consequences

- An asset without a shipped thumbnail (another game version, a mod, a Clip the Clip Listing doesn't know) is shown with a plain "not built" picture until it is built.
- A release that changes the Reference Characters, the thumbnails' look or the Name Tables' camera angles renders the set again: a step in the release checklist, about two hours.
- A built asset still gets a thumbnail of its own, rendered when it is built, without the Stand-in's mark.
- The shipped pack shows every asset in Outfit 00, NSFW assets too; a built NSFW asset's own thumbnail shows Outfit 01.
- The thumbnails ship without the Stand-in's mark: Set Up draws it on, from an image that ships with the extension, so the mark can change without rendering the set again.
