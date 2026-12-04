"""Spike: the Avatar's TOS and the skeleton's Transform tree in oo_base."""
import sys, zlib, UnityPy
env = UnityPy.load(sys.argv[1])
names = {}
for obj in env.objects:
    if obj.type.name in ("Avatar",):
        av = obj.read()
        print("Avatar", av.m_Name, type(av.m_TOS), len(av.m_TOS))
        tos = av.m_TOS
        items = list(tos.items()) if isinstance(tos, dict) else tos
        print(items[:5])
        bad = [(h, p) for h, p in items if zlib.crc32(p.encode()) != h]
        print("crc32 mismatches", len(bad), bad[:3])
    if obj.type.name == "GameObject":
        go = obj.read()
        if go.m_Name.startswith("p_c"):
            print("GO", go.m_Name)
    if obj.type.name == "Animator":
        a = obj.read()
        print("Animator", a.m_GameObject.read().m_Name, a.m_Avatar.read().m_Name if a.m_Avatar else None)
