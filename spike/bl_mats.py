import sys, bpy
argv = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.open_mainfile(filepath=argv[0])
for o in bpy.context.scene.objects:
    if o.type == "MESH" and o.name.startswith("Body"):
        for slot in o.material_slots:
            m = slot.material
            if not m or not m.node_tree:
                continue
            imgs = [(n.name, n.image.name if n.image else None) for n in m.node_tree.nodes if n.type == "TEX_IMAGE"]
            groups = [(n.name, n.node_tree.name if n.node_tree else None) for n in m.node_tree.nodes if n.type == "GROUP"]
            out = [n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"]
            print("MAT", m.name, "images", imgs[:12], "groups", groups[:6])
            print("   output linked from", [(l.from_node.name, l.from_socket.name) for o_ in out for i in o_.inputs for l in i.links])
