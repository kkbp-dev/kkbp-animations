"""Thumbnails (D11): the asset on its Reference Character, rendered at Blender's preview size from a camera
fitted to what it shows, and set as the asset's preview.

The camera looks from a fixed direction in the world (the Reference Characters face -Y), not from one
that turns with the Clip. A body is framed by its posed meshes' bounds; a hand pose by the hand's bones,
seen from the palm side unless the Name Tables say otherwise.
"""

from __future__ import annotations

import math
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

from ..games import FINGERS

VIEWS = {   # where the camera looks from, for a left hand (a right hand's x is mirrored)
    "three_quarter": Vector((0.7, -1.4, 0.45)), "front": Vector((0.0, -1.0, 0.1)), "side": Vector((1.0, 0.0, 0.1)),
    "back": Vector((0.0, 1.0, 0.15)), "top": Vector((0.2, -0.4, 1.0)),
    "palm": Vector((0.1, -0.4, -1.0)), "knuckles": Vector((1.0, -0.4, -0.2)),
}
BODY_MARGIN, HAND_MARGIN = 1.08, 1.0
HAND_BOX = 0.06     # metres around the hand's bones, so the fingertips' flesh is in frame


def render(scene, ch, camera_view: str, skeleton, hand: str | None) -> np.ndarray:
    """Renders the shown character as it stands; returns the image's pixels (RGBA floats)."""
    view = VIEWS[camera_view].copy()
    if hand:
        side = "L" if hand == "left" else "R"
        if side == "R":
            view.x = -view.x
        points = _hand_points(ch, skeleton, side)
        centre = sum(points, Vector()) / len(points)
        points += [centre + Vector((x, y, z)) * HAND_BOX for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        _fit(scene.camera, points, view, HAND_MARGIN)
    else:
        _fit(scene.camera, _mesh_points(ch), view, BODY_MARGIN)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "thumbnail.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True, scene=scene.name)
        image = bpy.data.images.load(str(path), check_existing=False)
        try:
            pixels = np.empty(len(image.pixels), dtype=np.float32)
            image.pixels.foreach_get(pixels)
            return pixels
        finally:
            bpy.data.images.remove(image)


def set_preview(idblock, size: int, pixels):
    """In one bulk copy: assigning the pixels as a sequence costs Blender about 30 ms a preview."""
    p = idblock.preview_ensure()
    p.image_size = (size, size)
    p.image_pixels_float.foreach_set(np.asarray(pixels, dtype=np.float32).reshape(-1))


def _fit(camera, points, direction, margin):
    """Puts the camera on `direction` from the points' centre, as close as it can with all of them in frame."""
    lo = Vector(map(min, *points))
    hi = Vector(map(max, *points))
    centre = (lo + hi) / 2
    d = direction.normalized()
    turn = (-d).to_track_quat("-Z", "Y")
    inverse = turn.to_matrix().inverted()
    half = math.tan(camera.data.angle / 2) / margin
    distance = 0.0
    for p in points:
        local = inverse @ (p - centre)
        distance = max(distance, -local.z + max(abs(local.x), abs(local.y)) / half)
    camera.location = centre + d * distance
    camera.rotation_euler = turn.to_euler()


def _mesh_points(ch) -> list[Vector]:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    points = []
    for obj in ch.parts():
        if obj.type != "MESH" or not obj.visible_get():
            continue
        evaluated = obj.evaluated_get(depsgraph)
        points += [evaluated.matrix_world @ Vector(c) for c in evaluated.bound_box]
    return points


def _hand_points(ch, skeleton, side: str) -> list[Vector]:
    rig = ch.control
    names = [skeleton.hands["LR".index(side)]] + [j for f in FINGERS for j in skeleton.fingers[side][f]]
    points = []
    for game_name in names:
        bone = ch.bone(game_name)
        if bone is not None:
            pb = rig.pose.bones[bone]
            points += [rig.matrix_world @ pb.head, rig.matrix_world @ pb.tail]
    return points
