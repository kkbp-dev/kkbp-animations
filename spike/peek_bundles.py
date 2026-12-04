"""Spike: list the objects (type, name, and for list MonoBehaviours a few rows) in bundles."""
import sys, UnityPy
from collections import Counter
rows = int(sys.argv[1])
for path in sys.argv[2:]:
    env = UnityPy.load(path)
    types = Counter(o.type.name for o in env.objects)
    print("==", path, dict(types))
    for o in env.objects:
        t = o.type.name
        if t in ("MonoBehaviour", "TextAsset", "AnimatorController", "RuntimeAnimatorController", "AnimatorOverrideController"):
            try:
                d = o.read_typetree()
            except Exception as e:
                d = {"error": repr(e)[:100]}
            name = d.get("m_Name")
            keys = [k for k in d if not k.startswith("m_")]
            print(" ", t, name, keys[:8])
            for k in keys[:3]:
                v = d[k]
                if isinstance(v, list):
                    print("    ", k, len(v), [str(x)[:200] for x in v[:rows]])
                elif isinstance(v, str):
                    print("    ", k, v[:300].replace("\n", " | "))
            if t == "TextAsset":
                print("    ", str(d.get("m_Script", ""))[:300].replace("\n", " | "))
