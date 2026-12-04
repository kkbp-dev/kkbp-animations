import json, sys, importlib, math
import addon_utils, bpy
from mathutils import Matrix, Quaternion, Vector
argv = sys.argv[sys.argv.index("--") + 1:]
data = json.load(open(argv[0])); bone = argv[2]
bpy.ops.wm.read_homefile(use_empty=True)
addon_utils.enable("bl_ext.user_default.kkbp", default_set=True)
compat = importlib.import_module("bl_ext.user_default.kkbp.compat")
src = next(o for o in compat.import_fbx(argv[1], 96) if o.type == "ARMATURE")
C = Matrix(((-1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))); Ci = C.inverted()
path = next(p for p, r in data["rest"].items() if r["name"] == bone)
for fi in (0, 20):
    bpy.context.scene.frame_set(fi + 1)
    pb = src.pose.bones[bone]
    loc = pb.parent.matrix.inverted() @ pb.matrix
    rl = src.data.bones[bone].parent.matrix_local.inverted() @ src.data.bones[bone].matrix_local
    # pose local in Unity frame: undo bone-orientation differences via rest: unity_local = R_u_rest * (rl^-1 loc) in parent-bone frame... print both raw
    q = data["frames"][fi][path]["rot"]
    print("frame", fi, "decoded quat xyzw", [round(v, 5) for v in q], "norm", round(math.sqrt(sum(v*v for v in q)), 6))
    print("  decoded rest", [round(v, 5) for v in data["rest"][path]["rot"]])
    print("  FBX local delta (rest^-1 pose) angle", round(math.degrees((rl.inverted() @ loc).to_quaternion().angle), 4))
    rq = data["rest"][path]["rot"]; R = Quaternion((rq[3], *rq[:3])); P = Quaternion((q[3], *q[:3]))
    print("  decoded local delta angle", round(math.degrees((R.inverted() @ P.normalized()).angle), 4))
    print("  fbx curves", [(c.data_path, c.array_index, round(c.evaluate(fi + 1), 5)) for c in src.animation_data.action.fcurves if f'"{bone}"' in c.data_path and "rot" in c.data_path] if hasattr(src.animation_data.action, "fcurves") else None)
