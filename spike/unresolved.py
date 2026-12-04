"""Spike: name the binding hashes that p_cf_body_bone doesn't have, by hashing every Transform path
under every GameObject root in the given bundles (and every Avatar's TOS)."""
import sys, zlib
from collections import Counter
from pathlib import Path
import UnityPy
from kkclip import decode, skeleton, crc

ab = Path(sys.argv[1])
bones, _ = skeleton(ab / "chara/oo_base.unity3d")
known = {crc(p) for p in bones}
names = {}
for b in sys.argv[3:]:
    env = UnityPy.load(str(ab / b))
    for o in env.objects:
        if o.type.name == "Avatar":
            for h, p in o.read().m_TOS:
                names.setdefault(h, f"{p}  (TOS of {o.read().m_Name})")
        if o.type.name == "Transform":
            t = o.read()
            if t.m_Father and t.m_Father.m_PathID:
                continue
            def walk(t, path):
                for ch in t.m_Children:
                    c = ch.read(); n = c.m_GameObject.read().m_Name
                    p = f"{path}/{n}" if path else n
                    names.setdefault(zlib.crc32(p.encode()), f"{p}  (under {t.m_GameObject.read().m_Name})")
                    walk(c, p)
            walk(t, "")
env = UnityPy.load(str(ab / sys.argv[2]))
miss = Counter()
for o in env.objects:
    if o.type.name == "AnimationClip":
        c = decode(o.read())
        for h, a in c.curves:
            if isinstance(a, int) and h not in known:
                miss[(h, a)] += 1
for (h, a), n in miss.most_common(30):
    print(h, a, n, names.get(h, "?"))
