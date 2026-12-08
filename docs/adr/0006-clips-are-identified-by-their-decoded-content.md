# Clips are identified by their decoded content, not their names

A Clip's name doesn't say which motion it is. Story mode keeps its own copies of Clips that Studio and the maker also have: of the 275 story Clip names that are also Studio or maker names, only 18 hold the same bytes, 130 move the same once decoded, and 43 differ in length, in the bones they bind or by a turn of the root. Inside the H bundles, base controllers reuse names for different Clips (`khh_f_base`: 1,040 Clips under 425 names). So the Extractor tells Clips apart by what they do: two Clips are one asset (D4) only when they have the same length and their decoded curves match within 0.5° and 2 mm on every frame. Otherwise each is an asset of its own, however alike their names.

## Consequences

- The Extractor finds a Clip by where it is (bundle and object) and compares decoded curves, never names, to merge Source List entries.
- Two story and Studio Clips with one name can become two assets; the Name Tables and tags tell them apart.
- Clips that move nothing from rest are one Clip whatever bones they bind. In KK that is only Studio's flat hand (`par_straight`): its left- and right-hand Clips are one asset, "Flat Hand (Left)", which straightens the left fingers (the user's call, Phase 6).
