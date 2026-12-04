# The Reference Characters take flat colours, and their light and dark textures are made, not baked

KKBP's KK Template Set draws a material in its own shading only when the material has a `main` texture with `light` and `dark` variants (ADR 0008). KKBP's in-game exporter bakes those by rendering each material with the game's shader, lit from the front and from behind. The Extractor can't run the game's shaders, and the game composites a character's skin and clothes colours at run time with its own create shaders. So the Extractor makes all three from the card's colours with three plain rules:

- **Skin** is one flat colour: the card's main and sub skin colours mixed half and half. On KKBP's KK Golden Sample the game's composited body texture averages to that mix within 1%. The face is blank (ADR 0008), so nothing else on the skin is drawn.
- **Clothes and hair** are their own textures, the colour mask's red, green and blue painting the card's three colours over them one after the other, each as strongly as its channel, so where two channels overlap the later colour wins. On the Golden Sample's skirt and jacket, whose mask channels overlap with different colours, that is about five times closer to the game's composite than adding the channels' tints (mean difference 0.09 against 0.41); on its underwear adding came closer (0.02 against 0.08), but adding darkens wherever channels of one colour overlap, which the game doesn't do.
- **Light** is the colour itself; **dark** is the colour times the material's own `_ShadowColor`. Measured on the Golden Sample, the game's bakes are within about 5–10% of that for skin and plain clothes; patterned clothes differ more.

The Reference Characters only appear in thumbnails, where these rules look close to KKBP's own shading.

## Considered Options

- **Bake with the game's shaders (rejected)**: exact, but it needs the running game (ADR 0003).
- **Fit a per-shader model to the Golden Sample (rejected)**: the fits disagree from material to material, as the game's bakes include normal maps and lighting detail, so the numbers would describe one card.
- **Plain rules from the card's colours (chosen)**.

## Consequences

- No normal, detail or line textures are written; the Reference Characters show no skin detail, sunburn, paint or clothes patterns.
- A Built-in Card's clothes look best plain: patterns and emblems aren't drawn.
