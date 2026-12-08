# The Schema Version stays 0.x through v0.1

The Clip Bundle contract was to become `1.0` at the first release (bundle/README.md, "Schema Version"). v0.1 is KK only. KKS brings its own Source Lists and Built-in Cards, SVS another skeleton and its own Rig, and the Sideloader mods Clips from zipmods: most of those changes won't be additive, so under the `1.0` rules they would raise the major again within a phase or two. kkbp-maps made the same call for its Map Bundle (its ADR 0030).

The contract binds nobody else yet. To a user, the Clip Bundle is the Bundle Folder the extension writes and reads itself, and a Bundle Folder of another Schema Version is extracted again by the next Build, as a stale one is today. So the Schema Version stays `0.x`, matched exactly, through v0.1, and becomes `1.0` with the first release whose contract is meant to last: the one that covers all three Games.

## Considered Options

- **`1.0` at v0.1 (rejected)**: a promise of stability the next phases would break.
- **`0.x` until the contract covers every Game (chosen)**.

## Consequences

- Upgrading the extension can make a user's Bundle Folder stale; the next Build extracts it again (and the plan, the stage and every leaf with it).
- Asset data has its own version (2, ADR 0014), which Apply checks; this ADR doesn't change it.
