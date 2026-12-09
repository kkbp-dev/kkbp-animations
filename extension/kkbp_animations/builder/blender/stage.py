"""The stage every asset is made and rendered on (D10, D11): both Reference Characters imported by KKBP
with its defaults, and the thumbnail look.

- A transparent background (ADR 0022), so a thumbnail sits on the Asset Browser's and the shelf's own
  colour, in a light theme or a dark one. The characters are lit by a white world and by one soft sun
  from the front left, above.
- A floor that shows only the sun's shadow, as see-through black, at most SHADOW opaque: its light was
  measured on EEVEE with this sun and world (FLOOR_SHADOW in full shadow, FLOOR_LIT lit), and the lit
  floor is fully transparent, so it has no edge.
- A 50 mm camera, fitted per asset (previews.py).
- Outlines from the compositor (OUTLINE): a ring around the whole figure, from the Cryptomatte matte of
  every material shown grown by FIGURE_LINE pixels, plus a line where skin meets clothes or hair, from
  the skin's matte grown by SKIN_LINE pixels. The user drew it in Blender's compositor; it costs about
  0.01 s a thumbnail, where Freestyle cost a second. The lines are near black, to read on a light
  background and a dark one, and opaque: the image's alpha is the figure's plus the lines'.

One character is shown at a time, in one Outfit: SFW assets in Outfit 00, NSFW ones in Outfit 01. KKBP
puts the shown Outfit's body textures in when exactly one Outfit Collection is visible (its ADR 0055).
"""

from __future__ import annotations

import math

import bpy

from ... import kkbp

SIZE = 256                  # Blender's preview size (D11)
SAMPLES = 32
SUN_ENERGY, SUN_ELEVATION, SUN_TURN = 3.0, math.radians(55), math.radians(-35)
SUN_SOFTNESS = math.radians(12)
AMBIENT = 0.5               # the world's light on the characters; the camera sees through it
FLOOR_SHADOW, FLOOR_LIT = 0.25, 0.97   # the floor's measured light in full shadow and lit
SHADOW = 0.35               # the floor's shadow at its darkest: black at this opacity (ADR 0022)
FIGURE_LINE, SKIN_LINE = 4, 2          # outline widths in pixels at SIZE
LINE_COLOUR = (0.005, 0.005, 0.005, 1.0)   # linear; about sRGB 15
STAGE = "Thumbnail stage"
MAX_OUTFITS = 8             # a Reference Character has two; KKBP numbers Outfits from 0
OUTLINE = "Thumbnail outline"


class Stage:
    """The scene: the characters by sex ("female", "male") as KKBP Characters, and the look."""

    def __init__(self, scene=None):
        self.scene = scene or bpy.context.scene
        self.kkbp = kkbp.api()
        found = {}
        for ch in self.kkbp.Character.all(self.scene):
            found[self.scene.get(f"kkbp_animations_{ch.key}", "")] = ch.key
        self.keys = {sex: found[sex] for sex in ("female", "male") if sex in found}
        self.rig_rest = {}  # Character key -> (hips joint, rest per bone); assets.py fills it

    def character(self, sex: str):
        return self.kkbp.Character(self.keys[sex])

    # --- showing ---------------------------------------------------------------------------------

    def show(self, sex: str, outfit: int):
        """Only the Reference Character of `sex` in Outfit `outfit`, evaluated so it can be posed."""
        layer = bpy.context.view_layer
        for other, key in self.keys.items():
            ch = self.kkbp.Character(key)
            _layer(layer, ch.collection).exclude = other != sex
        ch = self.character(sex)
        for n in range(MAX_OUTFITS):
            for c in {c for o in ch.outfit(n) for c in o.users_collection}:
                found = _layer(layer, c)
                if found is not None and c != ch.collection:
                    # KKBP imports the Outfits after the first hidden with the eye icon; its handler puts
                    # the body textures of the one Outfit shown in, so the shown one must be truly visible
                    found.exclude = n != outfit
                    found.hide_viewport = n != outfit
                    c.hide_render = n != outfit
        layer.update()
        shown = {o.name for o in ch.parts() if o.type == "MESH"} | {"ThumbFloor"}
        for o in self.scene.objects:
            if o.type == "MESH":
                o.hide_render = o.name not in shown
        _mattes(self.scene, ch)
        return ch


def build(bundle_folder, scene=None) -> Stage:
    """Imports both Reference Characters into an empty scene and sets up the look; returns the Stage."""
    scene = scene or bpy.context.scene
    k = kkbp.api()
    for sex in ("female", "male"):
        result = k.import_bundle(str(bundle_folder / "characters" / sex))
        if not result.ok:
            raise RuntimeError(f"KKBP couldn't import the {sex} Reference Character: "
                               f"{result.failed_step}: {result.error}")
        scene[f"kkbp_animations_{result.character_key}"] = sex
        ch = k.Character(result.character_key)
        for o in ch.parts():   # both stand at the origin; only one is shown at a time
            if o.parent is None:
                o.location = (0.0, 0.0, 0.0)
    _look(scene)
    return Stage(scene)


# --- the look --------------------------------------------------------------------------------------

def _look(scene):
    world = bpy.data.worlds.new(STAGE)
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    light, out = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeOutputWorld")
    light.inputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
    light.inputs[1].default_value = AMBIENT
    nt.links.new(light.outputs[0], out.inputs[0])

    stage = bpy.data.collections.new(STAGE)
    scene.collection.children.link(stage)
    sun = bpy.data.objects.new("ThumbSun", bpy.data.lights.new("ThumbSun", "SUN"))
    sun.data.energy, sun.data.angle = SUN_ENERGY, SUN_SOFTNESS
    sun.rotation_euler = (math.radians(90) - SUN_ELEVATION, 0.0, SUN_TURN)
    stage.objects.link(sun)
    floor = bpy.data.objects.new("ThumbFloor", bpy.data.meshes.new("ThumbFloor"))
    floor.data.from_pydata([(-50, -50, 0), (50, -50, 0), (50, 50, 0), (-50, 50, 0)], [], [(0, 1, 2, 3)])
    floor.data.materials.append(_floor_material())
    stage.objects.link(floor)
    camera = bpy.data.objects.new("ThumbCamera", bpy.data.cameras.new("ThumbCamera"))
    camera.data.lens = 50
    stage.objects.link(camera)
    scene.camera = camera

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_freestyle = False
    scene.eevee.taa_render_samples = SAMPLES
    for layer in scene.view_layers:
        layer.use_pass_cryptomatte_material = True
    _outline(scene)


def _floor_material():
    """Black, as opaque as the sun's shadow on it is deep: SHADOW in full shadow, clear where lit."""
    mat = bpy.data.materials.new("ThumbFloor")
    mat.use_nodes = True
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    nt = mat.node_tree
    nt.nodes.clear()
    diffuse, to_rgb = nt.nodes.new("ShaderNodeBsdfDiffuse"), nt.nodes.new("ShaderNodeShaderToRGB")
    grey, ramp = nt.nodes.new("ShaderNodeRGBToBW"), nt.nodes.new("ShaderNodeMapRange")
    clear, black = nt.nodes.new("ShaderNodeBsdfTransparent"), nt.nodes.new("ShaderNodeEmission")
    mix, out = nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeOutputMaterial")
    black.inputs[0].default_value = (0.0, 0.0, 0.0, 1.0)
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = FLOOR_SHADOW, FLOOR_LIT
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = SHADOW, 0.0
    nt.links.new(diffuse.outputs[0], to_rgb.inputs[0])
    nt.links.new(to_rgb.outputs[0], grey.inputs[0])
    nt.links.new(grey.outputs[0], ramp.inputs["Value"])
    nt.links.new(ramp.outputs[0], mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(black.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    return mat


def _outline(scene):
    """The compositor: the render with the figure's and the skin's outlines over it."""
    tree = bpy.data.node_groups.new(OUTLINE, "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    n, link = tree.nodes, tree.links.new
    render = n.new("CompositorNodeRLayers")
    render.scene = scene

    def ring(name, width):
        matte = n.new("CompositorNodeCryptomatteV2")
        matte.name = matte.label = name
        matte.source, matte.scene = "RENDER", scene
        link(render.outputs["Image"], matte.inputs["Image"])
        grown = n.new("CompositorNodeDilateErode")
        grown.inputs["Type"].default_value, grown.inputs["Size"].default_value = "Distance", width
        link(matte.outputs["Matte"], grown.inputs["Mask"])
        minus = n.new("ShaderNodeMath")
        minus.operation = "SUBTRACT"
        link(grown.outputs["Mask"], minus.inputs[0])
        link(matte.outputs["Matte"], minus.inputs[1])
        return minus.outputs[0]

    total = n.new("ShaderNodeMath")
    total.operation = "ADD"
    link(ring("Figure", FIGURE_LINE), total.inputs[0])
    link(ring("Skin", SKIN_LINE), total.inputs[1])
    alpha = n.new("CompositorNodeSetAlpha")
    alpha.inputs["Type"].default_value = "Apply Mask"
    link(total.outputs[0], alpha.inputs["Image"])
    link(total.outputs[0], alpha.inputs["Alpha"])
    colour = n.new("CompositorNodeRGB")
    colour.outputs[0].default_value = LINE_COLOUR
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    link(alpha.outputs["Image"], mix.inputs["Factor"])
    link(render.outputs["Image"], mix.inputs[6])
    link(colour.outputs[0], mix.inputs[7])
    opaque = n.new("ShaderNodeMath")       # the lines opaque where they meet the figure's soft edge
    opaque.operation, opaque.use_clamp = "ADD", True
    link(render.outputs["Alpha"], opaque.inputs[0])
    link(total.outputs[0], opaque.inputs[1])
    alpha_out = n.new("CompositorNodeSetAlpha")
    alpha_out.inputs["Type"].default_value = "Replace Alpha"
    link(mix.outputs[2], alpha_out.inputs["Image"])
    link(opaque.outputs[0], alpha_out.inputs["Alpha"])
    out = n.new("NodeGroupOutput")
    link(alpha_out.outputs["Image"], out.inputs[0])
    scene.compositing_node_group = tree
    scene.render.use_compositing = True


def _mattes(scene, ch):
    """Points the outline's mattes at the shown character's materials: every material of its shown
    meshes that is one of its bundle's (KKBP's outline copies aren't), and its skin."""
    tree = scene.compositing_node_group
    if tree is None or "Figure" not in tree.nodes:
        return
    layer = bpy.context.view_layer
    bundle = set(ch.materials())
    shown = {m for o in ch.parts() if o.type == "MESH" and o.visible_get(view_layer=layer)
             for m in o.data.materials if m in bundle}
    skin = set(ch.materials(roles=["body", "face"]))
    layer_name = f"{layer.name}.CryptoMaterial"
    for name, mats in (("Figure", shown), ("Skin", skin & shown or skin)):
        node = tree.nodes[name]
        node.layer_name = layer_name
        node.matte_id = ",".join(sorted(m.name for m in mats))


def _layer(view_layer, collection):
    def walk(lc):
        if lc.collection == collection:
            return lc
        for child in lc.children:
            found = walk(child)
            if found is not None:
                return found
        return None
    return walk(view_layer.layer_collection)
