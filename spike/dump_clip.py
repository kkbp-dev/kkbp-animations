"""Spike: decode Clips and write each, with the skeleton's rest, as JSON for Blender (Unity space).

    python dump_clip.py ABDATA BUNDLE OUT_DIR CLIP [CLIP...]
"""
import json, sys, time
from pathlib import Path
from kkclip import find_clips, decode, skeleton, crc

abdata, bundle, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
names = set(sys.argv[4:])
out.mkdir(parents=True, exist_ok=True)
bones, _ = skeleton(f"{abdata}/chara/oo_base.unity3d")
by_hash = {crc(p): p for p in bones}
rest = {p: {"name": b.name, "parent": b.parent, "pos": b.pos, "rot": b.rot, "scl": b.scl} for p, b in bones.items()}
clips = find_clips(f"{abdata}/{bundle}", names)
for name, obj in clips.items():
    t0 = time.monotonic()
    clip = decode(obj)
    frames = []
    for f in range(clip.frames + 1):
        values = clip.sample(f / 30.0)
        frame = {}
        for (h, attr), v in values.items():
            if isinstance(attr, int) and h in by_hash:
                frame.setdefault(by_hash[h], {})[{1: "pos", 2: "rot", 3: "scl"}[attr]] = v
        frames.append(frame)
    kinds, keytimes, bone_keys = {}, set(), {}
    for (h, attr), comps in clip.curves.items():
        if isinstance(attr, int) and h in by_hash:
            kinds.setdefault(by_hash[h], {})[{1: "pos", 2: "rot", 3: "scl"}[attr]] = sorted({c.kind for c in comps})
            if attr == 2 and comps[0].kind == "streamed":
                bone_keys[by_hash[h]] = sorted({round(k.time * 30, 3) for c in comps for k in c.keys})
            for c in comps:
                if c.kind == "streamed":
                    keytimes.update(round(k.time * 30) for k in c.keys if abs(k.time * 30 - round(k.time * 30)) < 1e-3)
    unresolved = sorted({h for h, a in clip.curves if h not in by_hash})
    json.dump({"name": name, "length": clip.length, "loop": clip.loop, "counts": clip.counts,
               "unresolved": unresolved, "kinds": kinds, "keytimes": sorted(keytimes), "bone_keys": bone_keys, "rest": rest, "frames": frames}, open(out / f"{name}.json", "w"))
    print(name, clip.counts, clip.frames + 1, "frames", f"{time.monotonic() - t0:.2f}s", "unresolved", len(unresolved))
missing = names - clips.keys()
if missing:
    print("not found:", sorted(missing))
