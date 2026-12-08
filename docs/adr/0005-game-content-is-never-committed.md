# Game content is never committed

Nothing taken from a game enters the repository or a release: no bundles, decoded Clips, Export Bundles, built libraries, textures, meshes or Golden Clips. Each user builds their own libraries from their own install, and each developer makes their own Golden Clips. What is committed is code, the contract, the Name Tables, the Built-in Cards, and test snapshots that hold only counts, names, hashes and tags.

The Built-in Cards are the one exception that looks like game data and isn't: a card is a list of item ids, colours and slider values made by a person in the maker, not an asset from the game's files. The meshes and textures it names are read from each user's own install (ADR 0003). It holds base-game items only, so every install can fill it in.

The thumbnails that ship with the extension aren't taken from a game either: they are images rendered in Blender, of a Reference Character made from a Built-in Card, from which no game asset can be recovered (ADR 0017).

## Consequences

- A developer without a Game has that Game's game-backed tests skipped, with a notice.
- The Name Tables hold names, categories and tag words, not game data, so anyone can improve them.
