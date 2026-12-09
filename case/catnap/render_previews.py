"""
Renders the pictures in preview/ with Blender (4.x).

    uv run catnap_case.py --assembled /tmp/catnap_assembled
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/catnap_assembled stl preview [view ...]
    uv run catnap_case.py --assembled /tmp/catnap_assembled_pi5 --board 5
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/catnap_assembled_pi5 stl preview

Arguments after `--`: the folder of assembled-position STLs, the folder of print-orientation
STLs, the output folder, then optionally the names of the views to render (default: all).
The board is the one the assembled folder holds.  The views that show its sockets (rear,
inside) are written once for each board, as rear_pi4.png, rear_pi5.png and so on; the
others are drawn for a Pi 4 only, and not at all from a Pi 5's folder.
"""
import sys
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
ASSEMBLED, PRINT, OUT = Path(args[0]), Path(args[1]), Path(args[2])
ONLY = set(args[3:])
BOARD = 5 if (ASSEMBLED / "ref_raspberry_pi_5.stl").exists() else 4
PI = f"ref_raspberry_pi_{BOARD}"
PER_BOARD = ("rear", "inside")         # views whose sockets differ between the boards
S = 0.01                                   # 1 Blender unit = 100 mm


def lin(hexcol):
    """sRGB hex -> linear RGBA."""
    out = []
    for i in (1, 3, 5):
        c = int(hexcol[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


MATERIALS = {
    "purple": ("#6B2DB5", 0.5, 0.0),
    "white": ("#F3F1EC", 0.45, 0.0),
    "gold": ("#D9A521", 0.35, 0.35),
    "black": ("#141416", 0.35, 0.0),
    "rubber": ("#101012", 0.8, 0.0),
    "metal": ("#C4C4CC", 0.3, 1.0),
    "pcb": ("#1F7A40", 0.5, 0.0),
    "floor": ("#B9B2AE", 0.9, 0.0),
}
PREFIX_MATERIAL = [("base", "purple"), ("shell", "purple"), ("cat", "white"), ("star", "gold"),
                   ("ref_fan", "black"), ("ref_feet", "rubber"), ("ref_screws", "metal"),
                   ("ref_raspberry_pi", "pcb")]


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


def load(folder, name, mat=None, offset=(0, 0, 0), rot_z=0.0):
    bpy.ops.wm.stl_import(filepath=str(folder / f"{name}.stl"), global_scale=S)
    obj = bpy.context.selected_objects[0]
    obj.name = name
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
    bpy.context.scene.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)


def want(name):
    if name in PER_BOARD:
        return not ONLY or name in ONLY or f"{name}_pi{BOARD}" in ONLY
    return BOARD == 4 and (not ONLY or name in ONLY)


def out_name(name):
    return f"{name}_pi{BOARD}" if name in PER_BOARD else name



CASE = ["base", "shell", "cat", "star"]
INSIDE = [PI, "ref_fan"]

# hero view: the concept picture's angle, seen in a mirror (see the README)
if want("assembled"):
    reset()
    for part in CASE + ["ref_feet"] + INSIDE:
        load(ASSEMBLED, part)
    floor()
    camera((205, 410, 195), (0, 0, 31), lens=85)
    render("assembled")

if want("front"):
    reset()
    for part in CASE + ["ref_feet"] + INSIDE:
        load(ASSEMBLED, part)
    floor()
    camera((-40, 470, 120), (-3, 0, 34), lens=85)
    render("front")

if want("rear"):
    # from the corner where the USB end meets the back: every socket opening in sight
    reset()
    for part in CASE + ["ref_feet"] + INSIDE:
        load(ASSEMBLED, part)
    floor()
    camera((330, -330, 210), (2, 0, 28), lens=85)
    render(out_name("rear"))

if want("top"):
    reset()
    for part in CASE:
        load(ASSEMBLED, part)
    floor()
    camera((0, -1, 560), (0, 0, 20), lens=85)
    render("top")

if want("exploded"):
    reset()
    lift = {"base": 0, "ref_feet": -16, PI: 16, "shell": 64, "ref_fan": 64, "ref_screws": 64,
            "star": 100, "cat": 112}
    for part, dz in lift.items():
        load(ASSEMBLED, part, offset=(0, 0, dz))
    floor(-34)
    camera((330, 540, 400), (0, 0, 78), lens=56)
    render("exploded")

if want("inside"):
    # the base with the Pi on it, and the shell turned over beside it with the fan in its channels
    reset()
    for part in ["base", "ref_feet", PI]:
        load(ASSEMBLED, part, offset=(0, -46, 0))
    turned = [load(ASSEMBLED, part) for part in ("shell", "ref_fan")]
    for obj in turned:
        obj.rotation_euler[0] = radians(180)
        obj.location = Vector((0, 50 * S, 0))
    bpy.context.view_layer.update()
    low = min((turned[0].matrix_world @ Vector(corner)).z for corner in turned[0].bound_box)
    for obj in turned:                                              # stand it on the floor, on its top
        obj.location.z = -3.5 * S - low
    floor()
    camera((-150, -300, 330), (0, 0, 12), lens=58)
    render(out_name("inside"))

if want("print_plates"):
    # every printed part, as it lies on the bed
    reset()
    load(PRINT, "base_pi4", mat="purple", offset=(-62, 44, 0))
    load(PRINT, "shell_pi4", mat="purple", offset=(62, 44, 0))
    load(PRINT, "cat", offset=(-50, -46, 0))
    load(PRINT, "star", offset=(40, -40, 0))
    floor(0)
    camera((30, -380, 360), (0, -6, 16), lens=55)
    render("print_plates")
