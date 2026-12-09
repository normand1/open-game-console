"""
Renders the pictures in preview/ with Blender (4.x).

    uv run cottage_case.py --assembled /tmp/cottage_pi4
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/cottage_pi4 stl preview [view ...]
    uv run cottage_case.py --assembled /tmp/cottage_pi5 --board 5
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/cottage_pi5 stl preview rear card inside

Arguments after `--`: the folder of assembled-position STLs, the folder of print-orientation
STLs, the output folder, then optionally the names of the views to render (default: all).
The board is the one in the assembled folder (its ref_raspberry_pi_4 or _5).  The views
that show the sockets (BOARD_VIEWS) are written with the board in their names,
rear_pi4.png and so on; the others show the Pi 4's parts.
"""
import sys
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
ASSEMBLED, PRINT, OUT = Path(args[0]), Path(args[1]), Path(args[2])
ONLY = set(args[3:])
PI_REF = next(ASSEMBLED.glob("ref_raspberry_pi_*.stl")).stem   # ref_raspberry_pi_4 or _5
BOARD = int(PI_REF.rsplit("_", 1)[1])
BOARD_VIEWS = {"rear", "card", "inside"}
S = 0.01                                   # 1 Blender unit = 100 mm


def lin(hexcol):
    """sRGB hex -> linear RGBA."""
    out = []
    for i in (1, 3, 5):
        c = int(hexcol[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


MATERIALS = {
    "purple": ("#7A2FC9", 0.5, 0.0),
    "white": ("#F3F1EC", 0.45, 0.0),
    "blue": ("#1479DC", 0.45, 0.0),
    "gold": ("#D9A521", 0.35, 0.35),
    "black": ("#1B1B1E", 0.45, 0.0),
    "rubber": ("#101012", 0.8, 0.0),
    "metal": ("#C4C4CC", 0.3, 1.0),
    "pcb": ("#1F7A40", 0.5, 0.0),
    "floor": ("#B9B2AE", 0.9, 0.0),
}
PREFIX_MATERIAL = [("base", "black"), ("walls", "white"), ("attic", "white"), ("roof", "purple"),
                   ("door", "blue"), ("shutter", "blue"), ("moon", "gold"),
                   ("ref_fan", "rubber"), ("ref_feet", "rubber"), ("ref_screws", "metal"),
                   ("ref_power_button", "metal"), ("ref_raspberry_pi", "pcb")]


def part_material(name):
    return next(mat for prefix, mat in PREFIX_MATERIAL if name.startswith(prefix))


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


def load(folder, name, mat=None, offset=(0, 0, 0), rot_z=0.0, as_name=None):
    bpy.ops.wm.stl_import(filepath=str(folder / f"{name}.stl"), global_scale=S)
    obj = bpy.context.selected_objects[0]
    obj.name = as_name or name
    obj.location = Vector(offset) * S
    obj.rotation_euler[2] = radians(rot_z)
    obj.data.materials.append(material(mat or part_material(name)))
    bpy.ops.object.shade_auto_smooth(angle=radians(30))
    return obj


def floor(z=-3.5):
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, z * S))
    bpy.context.object.data.materials.append(material("floor"))


def light(loc, power, size):
    bpy.ops.object.light_add(type="AREA", location=loc)
    lamp = bpy.context.object
    lamp.data.energy = power
    lamp.data.size = size
    direction = Vector((0, 0, 0.3)) - Vector(loc)
    lamp.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def camera(loc, target, lens=70):
    bpy.ops.object.camera_add(location=Vector(loc) * S)
    cam = bpy.context.object
    cam.data.lens = lens
    direction = Vector(target) * S - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam


def render(name):
    light((3.0, -4.0, 5.0), 260, 4.0)       # key
    light((-4.5, -2.0, 3.0), 70, 5.0)       # fill
    light((0.5, 4.0, 4.0), 90, 4.0)         # rim
    if name in BOARD_VIEWS:
        name = f"{name}_pi{BOARD}"
    bpy.context.scene.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)


def want(name):
    return not ONLY or name in ONLY



PITCH = 25.64                              # the roof's slope, degrees (PITCH_DEG in cottage_case.py)
FRONT = ["door", "shutter", "shutter_2", "moon"]
CASE = ["base", "walls", "attic", "roof"] + FRONT
INSIDE = [PI_REF, "ref_fan", "ref_power_button"]

# hero view: the concept picture's angle, seen in a mirror (see the README)
if want("assembled"):
    reset()
    for part in CASE + ["ref_feet"] + INSIDE:
        load(ASSEMBLED, part)
    floor()
    camera((250, 400, 175), (0, 0, 31), lens=85)
    render("assembled")

if want("front"):
    reset()
    for part in CASE + ["ref_feet"] + INSIDE:
        load(ASSEMBLED, part)
    floor()
    camera((0, 520, 75), (0, 0, 32), lens=85)
    render("front")

if want("rear"):
    reset()
    for part in CASE + ["ref_feet"] + INSIDE:
        load(ASSEMBLED, part)
    floor()
    camera((-300, -370, 190), (0, 0, 30), lens=85)
    render("rear")

if want("card"):
    # the button's end, low down, looking in through the way to the microSD card
    reset()
    for part in CASE + ["ref_feet"] + INSIDE:
        load(ASSEMBLED, part)
    floor()
    camera((-470, -150, 110), (-40, -4, 26), lens=85)
    render("card")

if want("top"):
    reset()
    for part in CASE:
        load(ASSEMBLED, part)
    floor()
    camera((0, -1, 600), (0, 0, 20), lens=85)
    render("top")

if want("exploded"):
    reset()
    lift = {"ref_feet": (0, -16), "base": (0, 0), PI_REF: (0, 24), "walls": (0, 66),
            "ref_power_button": (0, 66), "door": (26, 66), "shutter": (26, 66), "shutter_2": (26, 66), "moon": (48, 66),
            "ref_fan": (0, 106), "attic": (0, 122), "roof": (0, 166)}
    for part, (dy, dz) in lift.items():
        load(ASSEMBLED, part, offset=(0, dy, dz))
    floor(-34)
    camera((430, 640, 470), (0, 14, 92), lens=64)
    render("exploded")

if want("inside"):
    # the base with the Pi on it; the walls turned over; the attic block lying on one
    # slope with the fan in its pocket
    reset()
    for part in ["base", "ref_feet", PI_REF]:
        load(ASSEMBLED, part, offset=(-62, -52, 0))
    turned = [load(ASSEMBLED, part) for part in ("walls", "ref_power_button")]
    for obj in turned:
        obj.rotation_euler[0] = radians(180)
        obj.location = Vector((62 * S, -52 * S, 0))
    tilted = [load(ASSEMBLED, part) for part in ("attic", "ref_fan")]
    for obj in tilted:
        obj.rotation_euler[1] = radians(180 - PITCH)
        obj.location = Vector((-10 * S, 62 * S, 0))
    bpy.context.view_layer.update()
    for group in (turned, tilted):                                  # stand each on the floor
        low = min((group[0].matrix_world @ Vector(corner)).z for corner in group[0].bound_box)
        for obj in group:
            obj.location.z = -3.5 * S - low
    floor()
    camera((-120, -420, 430), (0, 0, 10), lens=50)
    render("inside")

if want("print_plates"):
    # every printed part, as it lies on the bed
    reset()
    load(PRINT, "roof", offset=(0, 112, 0))
    load(PRINT, "base_pi4", offset=(-62, 34, 0), as_name="base")
    load(PRINT, "walls_pi4", offset=(60, 34, 0), as_name="walls")
    load(PRINT, "attic", offset=(-62, -48, 0))
    load(PRINT, "door", offset=(16, -44, 0))
    load(PRINT, "shutter", offset=(46, -44, 0))
    load(PRINT, "shutter", offset=(72, -44, 0), as_name="shutter_copy")
    load(PRINT, "moon", offset=(98, -44, 0))
    floor(0)
    camera((60, -470, 450), (0, 30, 14), lens=50)
    render("print_plates")
