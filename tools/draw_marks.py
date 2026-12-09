"""Draws the Stand-in pictures shipped with the extension (ADR 0016, ADR 0017), into
`extension/kkbp_animations/thumbnails/`:

- `mark.png`: the Stand-in's mark, a 256 px RGBA overlay that Set Up lays over each shipped thumbnail: a
  dashed outline, light with a dark edge so it shows on a light theme and a dark one (the thumbnails are
  transparent, ADR 0022), and a hammer badge in the top right corner.
- `not-built.png`: what a Stand-in with no shipped thumbnail shows: the mark on a plain grey tile, with a
  larger hammer in the middle.

Change the look here and run it again; the thumbnail pack needn't be rendered again, since the mark is
drawn at Set Up. Needs Pillow: `../kkbp/importer/.venv/bin/python -I tools/draw_marks.py`.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "extension" / "kkbp_animations" / "thumbnails"
SIZE = 256
K = 4                                   # drawn at 4x, then shrunk, for smooth edges
DASH, DASH_EDGE = (215, 215, 222, 255), (25, 25, 30, 230)   # light with a dark edge: seen on any theme
BADGE = (45, 45, 50, 235)
WHITE = (255, 255, 255, 255)
TILE = (88, 88, 94, 255)


def hammer(size: int) -> Image.Image:
    """A white hammer, turned 45 degrees, in a `size` × `size` square (at K times)."""
    s = size / 40
    h = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(h)
    d.rounded_rectangle([18 * s, 14 * s, 22 * s, 36 * s], radius=2 * s, fill=WHITE)
    d.rounded_rectangle([9 * s, 6 * s, 31 * s, 15 * s], radius=2 * s, fill=WHITE)
    return h.rotate(-45, resample=Image.BICUBIC)


def dashes(d: ImageDraw.ImageDraw, w: int):
    m, dash, gap = 6 * K, 14 * K, 9 * K
    for colour, width, grow in ((DASH_EDGE, 5 * K, K), (DASH, 3 * K, 0)):
        for y in (m, w - m):
            x = m
            while x < w - m:
                d.line([x - grow, y, min(x + dash, w - m) + grow, y], fill=colour, width=width)
                x += dash + gap
        for x in (m, w - m):
            y = m
            while y < w - m:
                d.line([x, y - grow, x, min(y + dash, w - m) + grow], fill=colour, width=width)
                y += dash + gap


def mark() -> Image.Image:
    w = SIZE * K
    big = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    dashes(d, w)
    cx, cy, r = (SIZE - 26) * K, 26 * K, 20 * K
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=BADGE, outline=WHITE, width=2 * K)
    big.alpha_composite(hammer(40 * K), (cx - 20 * K, cy - 20 * K))
    return big.resize((SIZE, SIZE), Image.LANCZOS)


def not_built(overlay: Image.Image) -> Image.Image:
    w = SIZE * K
    big = Image.new("RGBA", (w, w), TILE)
    middle = hammer(120 * K)
    middle.putalpha(middle.getchannel("A").point(lambda a: a * 0.35))
    big.alpha_composite(middle, ((w - 120 * K) // 2, (w - 120 * K) // 2))
    tile = big.resize((SIZE, SIZE), Image.LANCZOS)
    tile.alpha_composite(overlay)
    return tile


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    m = mark()
    m.save(OUT / "mark.png", optimize=True)
    not_built(m).save(OUT / "not-built.png", optimize=True)
    print(f"wrote {OUT / 'mark.png'} and {OUT / 'not-built.png'}")


if __name__ == "__main__":
    main()
