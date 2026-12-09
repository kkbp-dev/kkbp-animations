# NSFW catalogs are split by H Position

D12 gave each H kind one catalog. KK's are large: Insertion holds 1,749 assets, Service 811, and browsing them meant scrolling through every position's states at once (kkbp-dev/kkbp-animations#6). Every NSFW asset belongs to an H Position, which the Name Tables already name in English, and a position holds a few dozen assets: Insertion's 36 positions hold 45 to 52 each, Service's 35 hold 8 to 37.

So each H kind's catalog has a sub-catalog per H Position, `NSFW/<H kind>/<H Position>`, and an NSFW asset goes in the one of its first H entry's position. An NSFW asset with no H Position, such as a story mode state, stays in its H kind's catalog. Every H kind is split alike, the small ones too.

The catalog checkboxes, though, stay one per H kind: a Build of "Service" builds all its positions, and the N-panel lists 7 NSFW catalogs, not about 100. So a catalog leaf, what a checkbox builds and what is split into files (ADR 0016), is no longer always a catalog: it is the first two levels of the catalog path, `SFW/<Posture>` or `NSFW/<H kind>`. Within a leaf, the files keep each position's assets together.

## Considered Options

- **Split Service only (rejected)**: Insertion is twice its size, and the user asked for every H kind alike.
- **Split by what the service is, such as handjob or titjob (rejected)**: words the game doesn't give, to be drafted and kept up; the positions are the game's own grouping and already named.
- **A checkbox per position (rejected)**: about 100 checkboxes, most for a few dozen assets.
- **A sub-catalog per H Position, a checkbox per H kind (chosen)**.

## Consequences

- A Set Up over a library built before this moves its built NSFW assets into their positions' catalogs and files without building them again (D21); their thumbnails are keyed by asset and stay (ADR 0017).
- An H Position's English name is part of a catalog path, so the Name Tables refuse one with `/` or `:` in it, as they do a catalog's name.
