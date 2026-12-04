"""The Reference Characters' colours (ADR 0010): flat textures from the card's colours, with KKBP's
`light` and `dark` Texture Variants made from them rather than baked with the game's shader.

- Skin: the card's main and sub skin colours mixed half and half, which is how the game's composited
  body texture averages out (measured on KKBP's KK Golden Sample, within 1%).
- Clothes: each item's colour mask paints the card's three colours over the item's own texture, one
  over the other in mask order.
- Light is the colour itself; dark is the colour times the material's `_ShadowColor`, as the toon
  shaders darken a shadowed side (within about 10% of the game's bakes for skin and plain clothes).
"""

from __future__ import annotations

import numpy as np

FLAT = 64


def rgba(color) -> np.ndarray:
    c = np.asarray(list(color) + [1.0] * (4 - len(color)), dtype=np.float64)[:4]
    return np.clip(c, 0.0, 1.0)


def flat(color, size: int = FLAT) -> np.ndarray:
    return np.tile((rgba(color) * 255 + 0.5).astype(np.uint8), (size, size, 1))


def skin_color(body: dict) -> np.ndarray:
    return (rgba(body["skinMainColor"]) + rgba(body["skinSubColor"])) / 2


def light_dark(main: np.ndarray, shadow) -> tuple[np.ndarray, np.ndarray]:
    """The `light` and `dark` variants of a main texture (uint8 RGBA)."""
    s = rgba(shadow)
    s[3] = 1.0
    dark = np.clip(main.astype(np.float64) * s + 0.5, 0, 255).astype(np.uint8)
    return main.copy(), dark


def colored(texture: np.ndarray | None, mask: np.ndarray | None, colors: list) -> np.ndarray:
    """An item's main texture coloured by its colour mask: red paints the first colour, green the second
    over it and blue the third over that, each as strongly as its channel (ADR 0010). Where channels
    overlap the later colour wins, so overlapping channels of one colour never darken it."""
    if texture is None:
        size = mask.shape[:2] if mask is not None else (FLAT, FLAT)
        texture = np.full(size + (4,), 255, dtype=np.uint8)
    tex = texture.astype(np.float64) / 255
    if mask is None:
        tint = np.ones(tex.shape[:2] + (3,)) * rgba(colors[0])[:3]
    else:
        if mask.shape[:2] != tex.shape[:2]:
            from PIL import Image
            mask = np.asarray(Image.fromarray(mask).resize(tex.shape[1::-1]))
        m = mask.astype(np.float64)[..., :3] / 255
        tint = np.ones(tex.shape[:2] + (3,))
        for c in range(3):
            tint = tint * (1 - m[..., c:c + 1]) + rgba(colors[c])[:3] * m[..., c:c + 1]
    out = tex.copy()
    out[..., :3] *= np.clip(tint, 0, 1)
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)
