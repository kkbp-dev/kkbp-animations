"""Spike: do male bodies (p_cm_body_00) use p_cf_body_bone unchanged? Compares each body's skinned
meshes' bone names and bind poses with the skeleton's rest (bindpose = inverse of the bone's world
matrix relative to the skeleton root, in Unity space)."""
import sys
import numpy as np
import UnityPy
from kkclip import skeleton

path = sys.argv[1]
bones, _ = skeleton(path)


def quat_mat(x, y, z, w):
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


world = {}
for p in sorted(bones, key=lambda p: p.count("/") if p else -1):
    b = bones[p]
    m = np.eye(4); m[:3, :3] = quat_mat(*b.rot) * np.array(b.scl); m[:3, 3] = b.pos
    world[b.name] = world[bones[b.parent].name] @ m if b.parent is not None else np.eye(4)  # root at identity
env = UnityPy.load(path)
gos = {o.path_id: o.read() for o in env.objects if o.type.name == "GameObject"}
binds = {}
for root in ("p_cf_body_00", "p_cm_body_00"):
    rg = next(g for g in gos.values() if g.m_Name == root)
    stack, bp_by_bone, local_tr = [rg], {}, {}
    while stack:
        g = stack.pop()
        for comp in g.m_Component:
            c = (comp.component if hasattr(comp, "component") else comp[1]).read()
            t = c.object_reader.type.name
            if t == "Transform":
                stack += [ch.read().m_GameObject.read() for ch in c.m_Children]
                local_tr[g.m_Name] = (tuple(round(v, 5) for v in (c.m_LocalPosition.x, c.m_LocalPosition.y, c.m_LocalPosition.z)),
                                      tuple(round(v, 5) for v in (c.m_LocalRotation.x, c.m_LocalRotation.y, c.m_LocalRotation.z, c.m_LocalRotation.w)))
            if t == "SkinnedMeshRenderer":
                mesh = c.m_Mesh.read()
                for tr, bp in zip(c.m_Bones, mesh.m_BindPose):
                    M = np.array([[getattr(bp, f"e{r}{k}") for k in range(4)] for r in range(4)])
                    bp_by_bone.setdefault(tr.read().m_GameObject.read().m_Name, []).append(M)
    binds[root] = bp_by_bone
    inside = [n for n in local_tr if n in world]
    diff = [n for n in inside if bones_local[n] != local_tr[n]] if "bones_local" in globals() else None
    print(root, "bone Transforms inside the body prefab:", len(inside))
    if root == "p_cf_body_00":
        f_local = local_tr
    else:
        shared = [n for n in inside if n in f_local]
        print("male/female body prefab bone Transforms differing:", [n for n in shared if f_local[n] != local_tr[n]][:20], "of", len(shared))
f, m = binds["p_cf_body_00"], binds["p_cm_body_00"]
shared = f.keys() & m.keys()
d = {n: max(float(np.abs(a - b).max()) for a in f[n] for b in m[n]) for n in shared}
print("bones skinned in both", len(shared), "max bindpose difference", max(d.values()))
print("largest", sorted(d.items(), key=lambda kv: -kv[1])[:10])
print("male-only skinned bones", sorted(m.keys() - f.keys()), "female-only", sorted(f.keys() - m.keys()))
# Compare skeleton world (root identity) with inverse bindpose translation (assumes renderer at root)
dw = {n: float(np.abs(np.linalg.inv(m[n][0])[:3, 3] - world[n][:3, 3]).max()) for n in m if n in world}
print("male bind vs p_cf_body_bone rest, max translation diff", max(dw.values()), sorted(dw.items(), key=lambda kv: -kv[1])[:5])
dwf = {n: float(np.abs(np.linalg.inv(f[n][0])[:3, 3] - world[n][:3, 3]).max()) for n in f if n in world}
print("female bind vs p_cf_body_bone rest, max translation diff", max(dwf.values()), sorted(dwf.items(), key=lambda kv: -kv[1])[:5])
