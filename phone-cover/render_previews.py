"""
Renders the pictures in preview/ with Blender (4.x).

    uv run pad_cover.py --assembled /tmp/pad_cover_assembled
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/pad_cover_assembled preview [view ...]

Arguments after `--`: the folder of STLs that `--assembled` wrote (the cover as worn, and
the phone), the output folder, then optionally the names of the views (default: all).
The phone's screen shows preview/page.png, the picture measure.py took of the page.
"""
import json
import sys
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
ASSEMBLED, OUT = Path(args[0]), Path(args[1])
ONLY = set(args[2:])
HERE = Path(__file__).resolve().parent
T = json.loads((HERE / "targets.json").read_text())
S = 0.01                                   # 1 Blender unit = 100 mm
MID = (75.0, 36.0)                         # the middle of the phone, in the model's X and Y


def lin(hexcol):
    """sRGB hex -> linear RGBA."""
    out = []
    for i in (1, 3, 5):
        c = int(hexcol[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


MATERIALS = {
    "cover": ("#8E7CD6", 0.5, 0.0),
    "phone": ("#3B3B42", 0.35, 0.7),
    "floor": ("#B9B2AE", 0.9, 0.0),
}


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    col, rough, metal = MATERIALS[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = lin(col)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    return mat


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    try:                                   # render on the GPU when Blender can
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = True
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1500, 1000
    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"
    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = lin("#D8D4D2")
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    scene.world = world
    return scene


def load(name, mat, face_up):
    """An STL in the model's coordinates (Z from the glass into the phone). face_up turns
    it over, so the cover's face is up and the pad's top edge is away from the camera."""
    bpy.ops.wm.stl_import(filepath=str(ASSEMBLED / f"{name}.stl"), global_scale=S)
    obj = bpy.context.selected_objects[0]
    obj.name = name
    if face_up:
        obj.rotation_euler[0] = radians(180)
    obj.data.materials.append(material(mat))
    bpy.ops.object.shade_auto_smooth(angle=radians(30))
    return obj


def screen():
    """The page, lit, on the phone's glass (for the views with the face up)."""
    edge, mm = T["edge"], T["mm_a_point"]
    wide, long = T["points"][0] * mm, T["points"][1] * mm
    bpy.ops.mesh.primitive_plane_add(size=1, location=((edge + long / 2) * S, -(edge + wide / 2) * S, 0.03 * S))
    plane = bpy.context.object
    plane.scale = (wide * S, long * S, 1)
    plane.rotation_euler[2] = radians(90)
    mat = bpy.data.materials.new("screen")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    image = nodes.new("ShaderNodeTexImage")
    image.image = bpy.data.images.load(str(HERE / "preview" / "page.png"))
    image.interpolation = "Closest"
    bsdf = nodes["Principled BSDF"]
    links.new(image.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(image.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.9
    bsdf.inputs["Roughness"].default_value = 0.15
    plane.data.materials.append(mat)


def floor(z):
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, z * S))
    bpy.context.object.data.materials.append(material("floor"))


def light(loc, power, size, mid):
    loc = (loc[0] + mid[0] * S, loc[1] + mid[1] * S, loc[2])
    bpy.ops.object.light_add(type="AREA", location=loc)
    lamp = bpy.context.object
    lamp.data.energy = power
    lamp.data.size = size
    direction = Vector((mid[0] * S, mid[1] * S, 0.0)) - Vector(loc)
    lamp.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def camera(loc, target, lens=70):
    bpy.ops.object.camera_add(location=Vector(loc) * S)
    cam = bpy.context.object
    cam.data.lens = lens
    direction = Vector(target) * S - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam


def render(name, mid):
    light((3.0, -4.0, 5.0), 230, 4.0, mid)        # key
    light((-4.5, -2.0, 3.0), 70, 5.0, mid)        # fill
    light((0.5, 4.0, 4.0), 90, 4.0, mid)          # rim
    bpy.context.scene.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)


def want(name):
    return not ONLY or name in ONLY


UP = (MID[0], -MID[1])                     # the phone's middle with the face up
DOWN = (MID[0], MID[1])                    # and with the face down

# as held: the cover on the phone, the page on its screen
if want("on_phone"):
    reset()
    load("pad_cover", "cover", True), load("ref_phone", "phone", True), screen()
    floor(-13.3)
    camera((UP[0] + 14, UP[1] - 185, 235), (UP[0], UP[1] + 3, 0), lens=50)
    render("on_phone", UP)

# the top edge and a shoulder hood, from behind the pad's left shoulder
if want("shoulder"):
    reset()
    load("pad_cover", "cover", True), load("ref_phone", "phone", True), screen()
    floor(-13.3)
    camera((-62, 118, 100), (42, -12, 0), lens=50)
    render("shoulder", UP)

# from behind: the lips, and the webs the hoods hang from
if want("back"):
    reset()
    load("pad_cover", "cover", False), load("ref_phone", "phone", False)
    floor(-3.0)
    camera((DOWN[0] - 12, DOWN[1] - 185, 235), (DOWN[0], DOWN[1] - 3, 6), lens=50)
    render("back", DOWN)

# as it comes off the bed: the pads, the cone under the D-pad, the feet
if want("inside"):
    reset()
    load("pad_cover", "cover", False)
    floor(-3.0)
    camera((DOWN[0] - 10, DOWN[1] - 185, 235), (DOWN[0], DOWN[1] - 3, 0), lens=50)
    render("inside", DOWN)
