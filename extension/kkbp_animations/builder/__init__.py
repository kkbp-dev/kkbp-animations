"""The Builder: turns a Bundle Folder into a Pose Library or an Animation Library (D7 to D14).

Everything in this package except `blender/` never imports bpy: what each asset is, its name, catalog,
tags and Posture are worked out from the Clip Bundle and the Name Tables in plain Python (plan.py),
so the host tests cover them. `blender/` makes the assets and thumbnails from that plan with KKBP.
"""
