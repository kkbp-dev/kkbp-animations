# Thumbnails are transparent

The thumbnails were rendered on a light grey background (sRGB 232) with a grey floor, which glares in Blender's default dark theme, where the Asset Browser's tiles sit on sRGB 40 (kkbp-dev/kkbp-animations#5). Blender draws a preview's transparency over the Asset Browser's and the asset shelf's own colour, so a thumbnail with no background suits whichever theme the user has, light or dark.

So every thumbnail is rendered with a transparent background. The floor is kept only as its shadow: black, as opaque as the shadow on it is deep, 35% at its darkest, clear where the sun reaches it, so seated and lying poses still stand on something. The outlines are near black (sRGB 15), not dark grey, since a grey line reads as a lighter rim on a dark theme, and opaque where they meet the figure's soft edge. The Stand-in's dashed outline is light with a dark edge, to show on both. The "not built" picture stays an opaque grey tile: a placeholder, whose hammer would be lost on the light theme's grey.

## Considered Options

- **An option for light or dark thumbnails (rejected)**: two packs to ship and render (about 18 MB and two hours more), and a setting that takes hold only after Set Up and the Builds again.
- **A dark background (rejected)**: heavy in a light theme.
- **Transparent without the shadow (rejected)**: a seated or lying pose floats.
- **A shadow of 22%, the old floor's (rejected)**: lost on a dark theme; 50% and more compete with the outline on a light one.
- **Transparent with the shadow (chosen)**.

## Consequences

- No setting: the thumbnails follow Blender's theme.
- The shipped pack is rendered again (ADR 0017) with the next change to the thumbnails' look; until then, Stand-ins show the old light thumbnails and built assets the new ones.
- An asset built before this keeps its light thumbnail until it is built again.
