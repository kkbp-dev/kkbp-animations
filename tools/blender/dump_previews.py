"""In Blender: dump every action's preview of a built library, one .npz per library file.

    blender --background --factory-startup --python dump_previews.py -- LIBRARY OUT

OUT/<file>.npz holds `names` (the actions' names) and `pixels` (N × 256 × 256 × 4, uint8, top row first).
Actions without a drawn preview are left out, and so are Stand-ins (their preview is a shipped thumbnail
under the mark, ADR 0016). The pixels are game content's pictures (ADR 0017 ships
them); OUT belongs under an ignored folder.
"""

import sys
from pathlib import Path

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
library, out = Path(argv[0]), Path(argv[1])
SIZE = 256

for path in sorted(library.rglob("*.blend")):
    rel = path.relative_to(library)
    with bpy.data.libraries.load(str(path)) as (src, dst):
        dst.actions = list(src.actions)
    names, pixels = [], []
    for action in dst.actions:
        meta = action.get("kkbp_animations")
        if meta is not None and meta.get("stand_in"):
            continue
        p = action.preview
        if p is None or tuple(p.image_size) != (SIZE, SIZE):
            continue
        px = np.empty(SIZE * SIZE * 4, dtype=np.float32)
        p.image_pixels_float.foreach_get(px)
        if not px[3::4].any():
            continue
        names.append(action.name)
        pixels.append((np.clip(px, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8).reshape(SIZE, SIZE, 4)[::-1])
    target = (out / rel).with_suffix(".npz")
    target.parent.mkdir(parents=True, exist_ok=True)
    np.savez(target, names=np.array(names), pixels=np.array(pixels, dtype=np.uint8).reshape(-1, SIZE, SIZE, 4))
    print(f"{rel.as_posix()}: {len(names)} previews", flush=True)
    for action in list(dst.actions):
        bpy.data.actions.remove(action)
    bpy.data.orphans_purge(do_recursive=True)
