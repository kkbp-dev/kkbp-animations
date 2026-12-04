"""Spike: decode one clip and report its encodings and how its bindings resolve."""
import sys
from kkclip import find_clips, decode, skeleton, crc
abdata, bundle, name = sys.argv[1:4]
bones, tos = skeleton(f"{abdata}/chara/oo_base.unity3d")
by_hash = {crc(p): p for p in bones}
clip = decode(find_clips(f"{abdata}/{bundle}", {name})[name])
print(clip.name, clip.length, clip.frames, clip.loop, clip.counts)
hashes = {h for h, _ in clip.curves}
print("bones bound", len(hashes), "resolved by tree", len(hashes & by_hash.keys()), "by TOS", len(hashes & tos.keys()))
print("skeleton bones", len(bones), "TOS", len(tos), "tree paths in TOS", len(set(map(crc, bones)) & tos.keys()))
print("unbound skeleton bones e.g.", [bones[p].name for p in bones if crc(p) not in hashes][:20])
hips = crc("cf_j_root/cf_n_height/cf_j_hips")
for t in (0, clip.length / 2, clip.length):
    print(round(t,3), [round(c.at(t), 4) for c in clip.curves[(hips, 1)]], [round(c.at(t), 4) for c in clip.curves[(hips, 2)]], [c.kind for c in clip.curves[(hips, 2)]])
extra = [p for p in tos.values() if p not in bones]
print("TOS paths not in tree", len(extra), extra[:5])
missing = [bones[p].path for p in bones if crc(p) in hashes and crc(p) not in tos]
print("bound but not in TOS", missing[:20])
