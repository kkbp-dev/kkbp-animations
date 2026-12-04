"""Spike: write a faceless, body-only KKBP Export Bundle from the game files alone.

Skeleton: BodyTop + p_cf_body_bone (hit boxes left out, as KKBP's exporter does). Mesh: o_body_a of
p_cf_body_00 (female) or p_cm_body_00 (male), skinned, with its prefab material and textures. No
head, face, eyes, hair, clothes, expressions or physics. No card: the prefab's default body shape.
Bone Roles and Groups are copied by id from a KKBP export of the same Game (the spike's shortcut; the
Extractor would assign them by meaning).

    python faceless_bundle.py ABDATA OUT_PARENT ROLES_FROM_SKELETON_JSON [female|male]
"""
import json, math, struct, sys, time
from pathlib import Path
import numpy as np
import UnityPy
from UnityPy.helpers.MeshHelper import MeshHandler

sys.path.insert(0, str(Path.home() / "Claude/kkbp/importer/tests"))
from bundle_builder import _Buffer, _write_json  # noqa: E402  (KKBP's test helpers: glb buffer, JSON)

ab, out_parent, roles_from = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sex = sys.argv[4] if len(sys.argv) > 4 else "female"
body_prefab = {"female": "p_cf_body_00", "male": "p_cm_body_00"}[sex]
S = np.diag([-1.0, 1.0, 1.0, 1.0])  # Unity -> glTF: negate X (the only conversion, as KKBP's exporters)
ROLE_TEX = {"_MainTex": "main", "_NormalMap": "normal", "_NormalMapDetail": "detail_normal", "_DetailMask": "detail_mask",
            "_LineMask": "line_mask", "_overtex1": "overlay", "_overtex2": "overlay", "_AlphaMask": "alpha_mask",
            "_ColorMask": "color_mask"}


def comp(go, kind):
    for c in go.m_Component:
        p = c.component if hasattr(c, "component") else c[1]
        if p.type.name == kind:
            return p.read()


def trs(t):
    p, r, s = t.m_LocalPosition, t.m_LocalRotation, t.m_LocalScale
    x, y, z, w = r.x, r.y, r.z, r.w
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4); m[:3, :3] = R * np.array([s.x, s.y, s.z]); m[:3, 3] = (p.x, p.y, p.z)
    return m


def quat(R):
    """(x, y, z, w) of an orthonormal 3x3 matrix."""
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1.0) * 2; w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s; y = (R[0, 2] - R[2, 0]) / s; z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2; w = (R[2, 1] - R[1, 2]) / s
        x = 0.25 * s; y = (R[0, 1] + R[1, 0]) / s; z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2; w = (R[0, 2] - R[2, 0]) / s
        x = (R[0, 1] + R[1, 0]) / s; y = 0.25 * s; z = (R[1, 2] + R[2, 1]) / s
    else:
        s = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2; w = (R[1, 0] - R[0, 1]) / s
        x = (R[0, 2] + R[2, 0]) / s; y = (R[1, 2] + R[2, 1]) / s; z = 0.25 * s
    return [float(v) for v in (x, y, z, w)]


env = UnityPy.load(str(ab / "chara/oo_base.unity3d"), str(ab / "chara/mm_base.unity3d"))  # mm_base: materials, textures
gos = [o.read() for o in env.objects if o.type.name == "GameObject"]
root_go = next(g for g in gos if g.m_Name == "p_cf_body_bone")
body_go = next(g for g in gos if g.m_Name == body_prefab)

# --- skeleton: world matrices in Unity space, then the rest pose without scale in glTF space
bones, world_u = [], {}
def walk(t, parent, parent_world):
    name = t.m_GameObject.read().m_Name
    if name.startswith("cf_hit_") or name.startswith("aga_"):
        return
    w = parent_world @ trs(t)
    world_u[name] = w
    bones.append((name, parent))
    for ch in t.m_Children:
        walk(ch.read(), name, w)
walk(comp(root_go, "Transform"), "BodyTop", np.eye(4))
WITH_HEAD = "--no-head" not in sys.argv
if WITH_HEAD:  # the game parents p_cf_head_bone to cf_s_head at identity (as KKBP's exports show)
    head_go = next(g for g in gos if g.m_Name == "p_cf_head_bone")
    walk(comp(head_go, "Transform"), "cf_s_head", world_u["cf_s_head"])
rest_g, game_scale = {"BodyTop": np.eye(4)}, {}
for name, _ in bones:
    w = world_u[name]
    sc = np.linalg.norm(w[:3, :3], axis=0)
    R = w[:3, :3] / sc
    U, _, Vt = np.linalg.svd(R); R = U @ Vt
    rigid = np.eye(4); rigid[:3, :3] = R; rigid[:3, 3] = w[:3, 3]
    rest_g[name] = S @ rigid @ S
    if np.abs(sc - 1).max() > 1e-4:
        game_scale[name] = [float(v) for v in sc]
ref = {b["id"]: b for b in json.loads(roles_from.read_text())["bones"]}
skel = [{"id": "BodyTop", "name": "BodyTop", "parent": None, "group": "deform", "translation": [0, 0, 0],
         "rotation": [0, 0, 0, 1], "scale": [1, 1, 1]}]
for name, parent in bones:
    local = np.linalg.inv(rest_g[parent]) @ rest_g[name]
    b = {"id": name, "name": name, "parent": parent, "group": ref.get(name, {}).get("group", "helper"),
         "translation": [float(v) for v in local[:3, 3]], "rotation": quat(local[:3, :3]), "scale": [1, 1, 1]}
    if ref.get(name, {}).get("role"):
        b["role"] = ref[name]["role"]
    if name in game_scale:
        b["game_scale"] = game_scale[name]
    skel.append(b)
index = {b["id"]: i for i, b in enumerate(skel)}
print("bones", len(skel), "with roles", sum(1 for b in skel if "role" in b), "not in reference", [n for n, _ in bones if n not in ref][:12])

# --- meshes: the body, and the face mesh with no face (a blank head)
def find_smr(root, name):
    stack = [root]
    while stack:
        g = stack.pop()
        t = comp(g, "Transform")
        stack += [c.read().m_GameObject.read() for c in t.m_Children]
        r = comp(g, "SkinnedMeshRenderer")
        if r is not None and g.m_Name == name:
            return r


def mesh_data(smr):
    mesh = smr.m_Mesh.read()
    mh = MeshHandler(mesh); mh.process()
    bnames = [t.read().m_GameObject.read().m_Name for t in smr.m_Bones]
    binds = [np.array([[getattr(bp, f"e{r}{k}") for k in range(4)] for r in range(4)]) for bp in mesh.m_BindPose]
    # The renderer's matrix in the skeleton's space, from each bone: world @ bindpose; the most common.
    from collections import Counter
    Mr = [world_u[n] @ bp for n, bp in zip(bnames, binds) if n in world_u]
    key = lambda m: tuple(np.round(m[:3, 3], 3))
    common = Counter(key(m) for m in Mr).most_common(1)[0][0]
    M = next(m for m in Mr if key(m) == common)
    off = [n for n, bp in zip(bnames, binds) if n in world_u and np.abs(world_u[n] @ bp - M).max() > 1e-3]
    missing = [n for n in bnames if n not in index]
    print("mesh", mesh.m_Name, "verts", mh.m_VertexCount, "bones", len(bnames), "bind poses off the skeleton rest", len(off), off[:6], "bones not in skeleton", missing[:6])
    V = np.array(mh.m_Vertices, dtype=float)
    pos = (S @ M @ np.c_[V, np.ones(len(V))].T).T[:, :3]
    N = np.array(mh.m_Normals, dtype=float)
    nrm = (S[:3, :3] @ M[:3, :3] @ N.T).T
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    uv = [(u, 1.0 - v) for u, v, *rest in mh.m_UV0]
    joints = [[index.get(bnames[i], 0) if w > 0 else 0 for i, w in zip(bi, bw)] for bi, bw in zip(mh.m_BoneIndices, mh.m_BoneWeights)]
    weights = [list(bw) for bw in mh.m_BoneWeights]
    tris = [tri for sub in mh.get_triangles() for tri in sub]
    return pos, nrm, uv, joints, weights, tris


meshes = [("o_body_a", "cf_m_body", find_smr(body_go, "o_body_a"))]
if WITH_HEAD:
    henv = UnityPy.load(str(ab / "chara/bo_head_00.unity3d"))
    hroot = next(o.read() for o in henv.objects if o.type.name == "GameObject" and o.read().m_Name == "p_cf_head_00")
    meshes.append(("cf_O_face", "cf_m_face_00", find_smr(hroot, "cf_O_face")))
smr = meshes[0][2]
# --- material and textures
outdir = out_parent / f"{time.strftime('%Y%m%d%H%M%S')}_Reference {sex}{'' if WITH_HEAD else ' no head'} (spike)"
(outdir / "textures").mkdir(parents=True)
mat = smr.m_Materials[0].read()
sp = mat.m_SavedProperties
def pairs(x):
    return [(k, v) for k, v in (x.items() if isinstance(x, dict) else x)]
textures, n = [], 0
for k, te in pairs(sp.m_TexEnvs):
    if not te.m_Texture or not te.m_Texture.m_PathID:
        continue
    tex = te.m_Texture.read()
    n += 1
    f = f"textures/{n:04d}.png"
    tex.image.save(outdir / f)
    t = {"raw": k, "file": f, "offset": [te.m_Offset.x, te.m_Offset.y], "scale": [te.m_Scale.x, te.m_Scale.y]}
    if k in ROLE_TEX:
        t["role"] = ROLE_TEX[k]
    textures.append(t)
def shader_name():
    try:
        sh = mat.m_Shader.read()
        return sh.m_ParsedForm.m_Name
    except Exception as e:
        print("shader not readable:", type(e).__name__)
        return "Shader Forge/main_skin"
if "--flat-skin" in sys.argv:  # a plain skin-colour main texture, as a stand-in for the composited one
    from PIL import Image
    n += 1
    f = f"textures/{n:04d}.png"
    Image.new("RGBA", (64, 64), (255, 224, 210, 255)).save(outdir / f)
    textures.insert(0, {"raw": "_MainTex", "role": "main", "file": f, "offset": [0, 0], "scale": [1, 1]})
    if "--light-dark" in sys.argv:  # stand-ins for the baked light and dark variants KKBP's template needs
        for variant, rgb in (("light", (255, 230, 218)), ("dark", (226, 170, 160))):
            n += 1
            f = f"textures/{n:04d}.png"
            Image.new("RGBA", (64, 64), rgb + (255,)).save(outdir / f)
            textures.append({"raw": "_MainTex", "role": "main", "variant": variant, "file": f, "offset": [0, 0], "scale": [1, 1]})
material = {"id": "cf_m_body", "name": mat.m_Name, "shader": shader_name(),
            "role": "body", "blend_mode": "opaque",
            "colors": {k: [c.r, c.g, c.b, c.a] for k, c in pairs(sp.m_Colors)},
            "floats": {k: float(v) for k, v in pairs(sp.m_Floats)}, "vectors": {}, "textures": textures}
print("material", mat.m_Name, material["shader"], [(t["raw"], t.get("role")) for t in textures])

# --- glb
buf = _Buffer()
nodes = []
for b in skel:
    node = {"name": b["id"], "extras": {"id": b["id"]}, "translation": b["translation"], "rotation": b["rotation"]}
    ch = [index[c["id"]] for c in skel if c["parent"] == b["id"]]
    if ch:
        node["children"] = ch
    nodes.append(node)
ibm = b"".join(struct.pack("<16f", *np.linalg.inv(rest_g[b["id"]]).T.flatten()) for b in skel)
gl_meshes, gl_mats, pass_meshes = [], [], []
for mi, (mid, matid, r) in enumerate(meshes):
    pos, nrm, uv, joints, weights, tris = mesh_data(r)
    prim = {"attributes": {
        "POSITION": buf.vec3(pos.tolist()), "NORMAL": buf.vec3(nrm.tolist()),
        "TEXCOORD_0": buf.accessor(b"".join(struct.pack("<2f", *t) for t in uv), "VEC2", len(uv)),
        "JOINTS_0": buf.accessor(b"".join(struct.pack("<4H", *j) for j in joints), "VEC4", len(joints), 5123),
        "WEIGHTS_0": buf.accessor(b"".join(struct.pack("<4f", *w) for w in weights), "VEC4", len(weights))},
        "indices": buf.accessor(b"".join(struct.pack("<3I", a, c, b) for a, b, c in tris), "SCALAR", 3 * len(tris), 5125),
        "material": mi}
    gl_meshes.append({"name": mid, "extras": {"id": mid}, "primitives": [prim]})
    gl_mats.append({"name": matid, "extras": {"id": matid}})
    nodes.append({"name": mid, "extras": {"id": mid}, "mesh": mi, "skin": 0})
    pass_meshes.append({"id": mid, "name": mid, "materials": [matid], "alternate": False})
blank_face = {"id": "cf_m_face_00", "name": "cf_m_face_00 (blank)", "shader": "Shader Forge/main_skin", "role": "face",
              "blend_mode": "opaque", "colors": {k: v for k, v in material["colors"].items()},
              "floats": dict(material["floats"]), "vectors": {}, "textures": [t for t in material["textures"] if t.get("role") == "main"]}
gltf = {"asset": {"version": "2.0", "generator": "kkbp-animations spike"}, "scene": 0,
        "scenes": [{"nodes": [0] + list(range(len(skel), len(nodes)))}], "nodes": nodes,
        "skins": [{"joints": list(range(len(skel))), "inverseBindMatrices": buf.accessor(ibm, "MAT4", len(skel)), "skeleton": 0}],
        "meshes": gl_meshes, "materials": gl_mats}
(outdir / "body.glb").write_bytes(buf.glb(gltf))
_write_json(outdir / "skeleton.json", {"bones": skel})
_write_json(outdir / "materials.json", {"materials": [material] + ([blank_face] if WITH_HEAD else [])})
_write_json(outdir / "body.json", {"kind": "body", "outfit": None, "meshes": pass_meshes})
_write_json(outdir / "expressions.json", {"expressions": [], "effects": []})
_write_json(outdir / "physics.json", {"chains": [], "colliders": []})
_write_json(outdir / "character.json", {"name": f"Reference {sex} (spike)"})
_write_json(outdir / "manifest.json", {
    "game": "KK", "schema_version": "1.3", "exporter": {"name": "kkbp-animations spike", "version": "0.0.0"},
    "exported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "character_name": f"Reference {sex} (spike)",
    "card": None, "options": {"all_outfits": False, "all_variations": False, "physics": False, "enabled_shape_keys": False, "current_pose": False},
    "passes": [{"kind": "body", "outfit": None, "mesh": "body.glb", "data": "body.json"}]})
print(outdir)
