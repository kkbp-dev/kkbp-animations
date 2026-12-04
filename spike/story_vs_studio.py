"""Spike: for story Clips that share a name with a Studio/maker Clip but not its bytes, how far apart
are they once decoded? Max angle between the two sampled local rotations, and max position gap."""
import glob, math, sys
from collections import Counter
import UnityPy
from kkclip import decode

ab = sys.argv[1]
def load(paths):
    out = {}
    for p in paths:
        env = UnityPy.load(p)
        for o in env.objects:
            if o.type.name == "AnimationClip":
                c = o.read(); out.setdefault(c.m_Name, c)
    return out
story = load([f"{ab}/action/animator/00.unity3d"])
studio = load(sorted(glob.glob(f"{ab}/studio/anime/*.unity3d")) + [f"{ab}/custom/custompose.unity3d"])
res = []
for name in sorted(set(story) & set(studio)):
    a, b = decode(story[name]), decode(studio[name])
    if abs(a.length - b.length) > 1e-3:
        res.append((name, "length", round(a.length * 30), round(b.length * 30))); continue
    keys = set(a.curves) & set(b.curves)
    worst_r = worst_p = 0.0
    for f in range(a.frames + 1):
        sa, sb = a.sample(f / 30), b.sample(f / 30)
        for k in keys:
            if k[1] == 2:
                qa, qb = sa[k], sb[k]
                na = math.sqrt(sum(x * x for x in qa)) or 1; nb = math.sqrt(sum(x * x for x in qb)) or 1
                d = min(1.0, abs(sum(x * y for x, y in zip(qa, qb))) / na / nb)
                worst_r = max(worst_r, math.degrees(2 * math.acos(d)))
            elif k[1] == 1:
                worst_p = max(worst_p, max(abs(x - y) for x, y in zip(sa[k], sb[k])))
    res.append((name, round(worst_r, 3), round(worst_p, 5), len(set(a.curves) ^ set(b.curves))))
buckets = Counter()
for r in res:
    if r[1] == "length": buckets["different length"] += 1
    elif r[1] < 0.5 and r[2] < 0.002: buckets["same motion (<0.5 deg, <2 mm)"] += 1
    elif r[1] < 5: buckets["close (<5 deg)"] += 1
    else: buckets["different motion"] += 1
print(dict(buckets))
print("examples:", [r for r in res if r[1] != "length"][:10])
print("most different:", sorted((r for r in res if r[1] != "length"), key=lambda r: -r[1])[:8])
