"""Spike: story mode's Clips. action/animator/NN holds the `base` controller, its Clips, and one
AnimatorOverrideController per personality; compares Clip names and data with Studio's and the maker's."""
import glob, hashlib, sys
from collections import Counter, defaultdict
import UnityPy
from controllers import read_controllers

ab = sys.argv[1]


def clip_hash(c):
    d = c.m_MuscleClip.m_Clip.data
    h = hashlib.sha1()
    h.update(repr(list(d.m_StreamedClip.data)).encode()); h.update(repr(list(d.m_DenseClip.m_SampleArray)).encode())
    h.update(repr(list(d.m_ConstantClip.data)).encode())
    h.update(repr([(b.path, b.attribute) for b in c.m_ClipBindingConstant.genericBindings]).encode())
    return h.hexdigest()[:16]


def clips_in(path):
    env = UnityPy.load(path)
    return env, {o.path_id: o.read() for o in env.objects if o.type.name == "AnimationClip"}


env, story = clips_in(f"{ab}/action/animator/00.unity3d")
base = read_controllers(f"{ab}/action/animator/00.unity3d", "base")[0]
print("base: params", base["params"], "states", len(base["states"]), "clips", len(base["clips"]), "layers", len({s['layer'] for s in base['states']}))
print("  states e.g.", [s["name"] for s in base["states"]][:25])
blends = Counter(tuple(nd["params"]) for s in base["states"] for t in s["trees"][:1] for nd in t if nd["children"])
print("  blend params", dict(blends))
ovs = [o.read() for o in env.objects if o.type.name == "AnimatorOverrideController"]
sizes = Counter()
for ov in ovs:
    n = sum(1 for p in ov.m_Clips if p.m_OverrideClip and p.m_OverrideClip.m_PathID)
    sizes[n] += 1
print("override controllers", len(ovs), "clips replaced per controller", dict(sizes))
ex = ovs[0]
print(" ", ex.m_Name, [(p.m_OriginalClip.read().m_Name, p.m_OverrideClip.read().m_Name) for p in ex.m_Clips if p.m_OverrideClip and p.m_OverrideClip.m_PathID][:8])
story_names = Counter(c.m_Name for c in story.values())
print("story clips", len(story), "distinct names", len(story_names))
studio = {}
for f in sorted(glob.glob(f"{ab}/studio/anime/*.unity3d")) + [f"{ab}/custom/custompose.unity3d"]:
    _, cs = clips_in(f)
    for c in cs.values():
        studio.setdefault(c.m_Name, set()).add(clip_hash(c))
same_name = [n for n in story_names if n in studio]
same_data = [n for n in same_name if any(clip_hash(c) in studio[n] for c in story.values() if c.m_Name == n)]
print("story names also in Studio/maker", len(same_name), "of which identical data", len(same_data))
print("  e.g. only in story:", sorted(n for n in story_names if n not in studio)[:20])
studio_hashes = {h for hs in studio.values() for h in hs}
story_hashes = {clip_hash(c) for c in story.values()}
print("story clips whose data is in Studio/maker under any name", len(story_hashes & studio_hashes), "of", len(story_hashes), "distinct")
