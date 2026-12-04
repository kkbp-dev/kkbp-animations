# The Reference Characters are written from the game files, not exported in the game

The thumbnails need a KKBP character with a Rig, and nothing from the game may ship with the extension. KKBP's exporter can export a card without anyone clicking through the maker (its auto-export request), but that means starting the game during every build, and on a Mac only CrossOver can do that. Instead the Extractor writes a KKBP Export Bundle itself from a Built-in Card and the user's own game files, and KKBP imports it as usual. That gives a real Rig and KKBP's own shading, and the game never starts. The Reference Characters have no face (a blank head in skin colour) and no expressions: faces pull the eye from the pose, and the face is the part of the game's runtime look hardest to rebuild from files.

## Considered Options

- **KKBP's auto-export from the running game (rejected)**: exact, but needs a working game, BepInEx and KKBP's exporter on every user's machine, and CrossOver on macOS.
- **Our own mannequin scene plus a skeleton-only bundle for the Rig (rejected)**: less to write, but it looks less like a KKBP character and two bodies have to agree.
- **A faceless Export Bundle written from the files (chosen)**, built up body first, then hair, then clothes.

## Consequences

- The Extractor reads the Built-in Cards and the item lists, meshes and textures they name, and follows KKBP's Export Bundle contract; a contract change in KKBP can need a change here.
- Only Built-in Cards are offered. Users' own cards would bring mod items the base game files don't have.
