"""Spike, in Blender: render a saved scene's character from a three-quarter front view.
    blender ... --python bl_render.py -- SCENE.blend OUT.png [ENGINE]"""
import sys, math
import bpy
from mathutils import Vector
argv = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.open_mainfile(filepath=argv[0])
sc = bpy.context.scene
if len(argv) > 3:  # ACTION FRAME: pose the rig first; hide the spike's source armatures
    rig = next(o for o in sc.objects if o.type == "ARMATURE" and o.name.startswith("Rig "))
    rig.animation_data.action = bpy.data.actions[argv[3]]
    sc.frame_set(int(argv[4]))
    for o in sc.objects:
        if o.name == "decoded":
            o.hide_render = o.hide_viewport = True
meshes = [o for o in sc.objects if o.type == "MESH" and o.visible_get()]
pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
center = (lo + hi) / 2; size = max(hi - lo)
cam = bpy.data.objects.new("SpikeCam", bpy.data.cameras.new("SpikeCam"))
sc.collection.objects.link(cam)
cam.location = center + Vector((size * 0.9, -size * 1.6, size * 0.15))
cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.lens = 50
sc.camera = cam
if not any(o.type == "LIGHT" for o in sc.objects):
    sun = bpy.data.objects.new("SpikeSun", bpy.data.lights.new("SpikeSun", "SUN"))
    sun.rotation_euler = (0.8, 0.2, 0.6); sc.collection.objects.link(sun)
sc.render.engine = argv[2] if len(argv) > 2 else "BLENDER_EEVEE"
sc.render.resolution_x = sc.render.resolution_y = 512
sc.render.filepath = argv[1]
bpy.ops.render.render(write_still=True)
