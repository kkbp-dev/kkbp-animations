# A faceless Reference Character keeps its head skeleton and face mesh

ADR 0003 gives the Reference Characters no face. The spike showed that "no face" can't mean no head: KKBP's Rigify Hook tells the head bone apart by the Eye Controller it makes from the eye bones, and places the head-track target from the eyelid vertex groups, which only the face mesh has. Without them the Hook fails. So a Reference Character keeps the head skeleton `p_cf_head_bone` and the face mesh's geometry and weights, with a plain skin material; "faceless" means no face textures, eyes, eyebrows, eyelines, teeth, tongue, tears or expressions. KKBP's import stays unchanged.

KKBP's KK Template Set also draws a material only when it has a `main` texture with its `light` and `dark` variants, which KKBP's in-game exporter bakes with the game's shader; without them a material gets the Transparent fallback. The Extractor therefore writes all three for the body and the blank face: the skin composited from the `create_body` inputs and the Built-in Card's colours, with light and dark versions made in Python. It also applies the card's body shape through the game's shape tables (`cf_anmShapeBody`), since male proportions come from the card and not from the skeleton, and gives the bones their Bone Roles from one table of names, as the game marks none.

## Consequences

- How the light and dark variants are made is Phase 3 design; they only need to look close to KKBP's own shading on a thumbnail.
- The Reference Characters show a smooth head with the face's shape, not a sphere.
