"""
Renders the pictures in preview/ with Blender (4.x).

    uv run penguin_case.py --assembled /tmp/penguin_assembled_pi4 --board 4
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/penguin_assembled_pi4 stl preview [view ...]

Arguments after `--`: the folder of assembled-position STLs, the folder of print-orientation
STLs, the output folder, then optionally the names of the views to render (default: all).
The board is the one whose reference model is in the first folder.  The views in
PER_BOARD are written once for each board (rear_pi4.png, rear_pi5.png); the others show
whichever board was given, and are drawn from the Pi 4's.
"""
import sys
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
ASSEMBLED, PRINT, OUT = Path(args[0]), Path(args[1]), Path(args[2])
ONLY = set(args[3:])
S = 0.01                                   # 1 Blender unit = 100 mm
BOARD = next(n for n in (4, 5) if (ASSEMBLED / f"ref_raspberry_pi_{n}.stl").exists())
PI = f"ref_raspberry_pi_{BOARD}"
PER_BOARD = {"rear", "inside"}             # views that show what differs between the boards


def lin(hexcol):
    """sRGB hex -> linear RGBA."""
    out = []
    for i in (1, 3, 5):
        c = int(hexcol[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


MATERIALS = {
    "white": ("#F3F1EC", 0.45, 0.0),
    "blue": ("#1560E8", 0.45, 0.0),
    "gold": ("#D9A521", 0.35, 0.35),
    "black": ("#1B1B1E", 0.45, 0.0),
    "rubber": ("#101012", 0.8, 0.0),
    "metal": ("#C4C4CC", 0.3, 1.0),
    "pcb": ("#1F7A40", 0.5, 0.0),
    "card": ("#C9412E", 0.5, 0.0),
    "floor": ("#B9B2AE", 0.9, 0.0),
}
PREFIX_MATERIAL = [("base", "black"), ("body", "black"), ("plate", "black"), ("eye", "black"),
                   ("face", "white"), ("mallow", "white"), ("handle", "blue"), ("beak", "gold"),
                   ("ref_fan", "rubber"), ("ref_feet", "rubber"), ("ref_screws", "metal"),
                   ("ref_power_button", "metal"), ("ref_raspberry_pi", "pcb"), ("ref_sd_card", "card")]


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
    # an STL has every triangle's corners to itself: join them, or nothing shades smooth
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-6)
    bpy.ops.object.mode_set(mode="OBJECT")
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
    if name in PER_BOARD:
        name = f"{name}_pi{BOARD}"
    bpy.context.scene.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)


def want(name):
    return not ONLY or name in ONLY or f"{name}_pi{BOARD}" in ONLY



FACE = ["face", "eye", "eye_2", "beak"]
CASE = ["base", "body", "handle", "mallow"] + FACE
INSIDE = [PI, "ref_sd_card", "ref_fan", "ref_power_button", "plate"]

# hero view: about the concept picture's angle
if want("assembled"):
    reset()
    for part in CASE + ["ref_feet"] + INSIDE:
        load(ASSEMBLED, part)
    floor()
    camera((265, 440, 200), (-12, 0, 36), lens=85)
    render("assembled")

if want("front"):
    reset()
    for part in CASE + ["ref_feet"] + INSIDE:
        load(ASSEMBLED, part)
    floor()
    camera((-12, 560, 80), (-12, 0, 36), lens=85)
    render("front")

if want("rear"):
    reset()
    for part in CASE + ["ref_feet"] + INSIDE:
        load(ASSEMBLED, part)
    floor()
    camera((150, -500, 200), (-12, 0, 34), lens=85)
    render("rear")

if want("card"):
    # low on the handle's side, a little from the back: the notch the microSD card (red) is
    # reached through, under the handle's lower arm
    reset()
    for part in CASE + ["ref_feet"] + INSIDE:
        load(ASSEMBLED, part)
    floor()
    camera((-300, -150, 34), (-40, -12, 30), lens=55)
    render("card")

if want("top"):
    reset()
    for part in CASE + ["ref_fan", "plate"]:
        load(ASSEMBLED, part)
    floor()
    camera((-12, -1, 640), (-12, 0, 20), lens=85)
    render("top")

if want("exploded"):
    reset()
    up = 92
    lift = {"ref_feet": (0, 0, -16), "base": (0, 0, 0), PI: (0, 0, 22), "ref_sd_card": (0, 0, 22),
            "plate": (0, 0, 24),
            "ref_fan": (0, 0, 28), "body": (0, 0, up), "ref_power_button": (20, -21, up), "handle": (-34, 0, up),
            "face": (0, 34, up), "eye": (0, 52, up), "eye_2": (0, 52, up), "beak": (0, 68, up), "mallow": (0, 0, up + 26)}
    for part, offset in lift.items():
        load(ASSEMBLED, part, offset=offset)
    floor(-34)
    camera((380, 690, 500), (-10, 20, 98), lens=50)
    render("exploded")

if want("inside"):
    # the base with the Pi on it; the body turned over with the fan in its chamber; the
    # plate that goes on under the fan
    reset()
    for part in ["base", "ref_feet", PI, "ref_sd_card"]:
        load(ASSEMBLED, part, offset=(-68, -30, 0))
    turned = [load(ASSEMBLED, part) for part in ("body", "ref_fan", "ref_power_button")]
    for obj in turned:
        obj.rotation_euler[0] = radians(180)
        obj.location = Vector((66 * S, -22 * S, 0))
    plate = load(ASSEMBLED, "plate")
    plate.rotation_euler[0] = radians(180)
    plate.location = Vector((-40 * S, 82 * S, 0))
    bpy.context.view_layer.update()
    for group in (turned, [plate]):                                 # stand each on the floor
        low = min((group[0].matrix_world @ Vector(corner)).z for corner in group[0].bound_box)
        for obj in group:
            obj.location.z = -3.5 * S - low
    floor()
    camera((-40, -420, 470), (0, 5, 10), lens=50)
    render("inside")

if want("print_plates"):
    # every printed part, as it lies on the bed
    reset()
    load(PRINT, f"body_pi{BOARD}", offset=(-66, 72, 0), mat="black")
    load(PRINT, f"base_pi{BOARD}", offset=(58, 72, 0), mat="black")
    load(PRINT, "plate", offset=(-92, -40, 0))
    load(PRINT, "eye", offset=(-48, -34, 0))
    load(PRINT, "eye", offset=(-48, -50, 0), as_name="eye_copy")
    load(PRINT, "face", offset=(0, -42, 0))
    load(PRINT, "mallow", offset=(50, -44, 0))
    load(PRINT, "handle", offset=(98, -44, 0))
    load(PRINT, "beak", offset=(142, -44, 0))
    floor(0)
    camera((60, -500, 480), (14, 12, 14), lens=50)
    render("print_plates")
