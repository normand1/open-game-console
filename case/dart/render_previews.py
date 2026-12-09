"""
Renders the pictures in preview/ with Blender (4.x).

    uv run dart_case.py --assembled /tmp/dart_pi4
    uv run dart_case.py --assembled /tmp/dart_pi5 --board 5
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/dart_pi4 stl preview [view ...]
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/dart_pi5 stl preview --board 5

Arguments after `--`: the folder of assembled-position STLs (written for the board), the
folder of print-orientation STLs, the output folder, `--board 5` for a Pi 5 (default 4),
then optionally the names of the views to render.  The views that show the sockets
(PER_BOARD) are written as rear_pi4.png, rear_pi5.png and so on; the others show the
Pi 4's case.  With no views named, a Pi 4 renders every view and a Pi 5 only those.
"""
import sys
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
ASSEMBLED, PRINT, OUT = Path(args[0]), Path(args[1]), Path(args[2])
BOARD = 4
if "--board" in args:
    i = args.index("--board")
    BOARD = int(args[i + 1])
    del args[i:i + 2]
PER_BOARD = ("side", "rear")             # the views in which the board's sockets show
ONLY = set(args[3:]) or (set(PER_BOARD) if BOARD != 4 else set())
S = 0.01                                   # 1 Blender unit = 100 mm


def lin(hexcol):
    """sRGB hex -> linear RGBA."""
    out = []
    for i in (1, 3, 5):
        c = int(hexcol[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


MATERIALS = {
    "purple": ("#6A3A9C", 0.45, 0.0),
    "cream": ("#EFE8D4", 0.45, 0.0),
    "gold": ("#D9A521", 0.35, 0.35),
    "black": ("#1B1B1E", 0.45, 0.0),
    "blue": ("#1C96DC", 0.4, 0.0),
    "rubber": ("#101012", 0.8, 0.0),
    "metal": ("#C4C4CC", 0.3, 1.0),
    "pcb": ("#1F7A40", 0.5, 0.0),
    "floor": ("#B9B2AE", 0.9, 0.0),
}
PREFIX_MATERIAL = [("base", "purple"), ("block", "purple"), ("nose", "purple"), ("plate", "purple"),
                   ("stripe", "cream"), ("swoosh", "gold"), ("louvre", "black"), ("cap", "blue"),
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
    return not ONLY or name in ONLY



STRIPES = ["stripe_a", "stripe_b", "stripe_c", "stripe_d"]
NOSE = ["nose", "stripe_c", "stripe_d", "swoosh", "cap", "plate", "ref_power_button"]
BLOCK = ["block", "stripe_a", "stripe_b"]
PI = f"ref_raspberry_pi_{BOARD}"
ON_BASE = ["base", "ref_feet", PI, "ref_fan", "louvre_r", "louvre_l"]
ALL = ON_BASE + NOSE + BLOCK

# hero view: about the concept picture's angle, seen in a mirror
if want("assembled"):
    reset()
    for part in ALL:
        load(ASSEMBLED, part)
    floor()
    camera((330, 400, 215), (4, 58, 14), lens=85)
    render("assembled")

if want("side"):
    reset()
    for part in ALL:
        load(ASSEMBLED, part)
    floor()
    camera((600, 62, 70), (0, 62, 20), lens=85)
    render("side")

if want("rear"):
    reset()
    for part in ALL:
        load(ASSEMBLED, part)
    floor()
    camera((-230, -420, 230), (0, 50, 16), lens=85)
    render("rear")

if want("top"):
    reset()
    for part in ALL:
        load(ASSEMBLED, part)
    floor()
    camera((0, 61, 760), (0, 62, 20), lens=85)
    render("top")

if want("exploded"):
    reset()
    lift = {"ref_feet": (0, 0, -16), "base": (0, 0, 0), PI: (0, 0, 20), "ref_fan": (0, 0, 34),
            "louvre_r": (30, 0, 14), "louvre_l": (-30, 0, 14),
            "plate": (0, 0, 52), "ref_power_button": (0, 0, 52), "nose": (0, 0, 84), "swoosh": (34, 10, 84),
            "cap": (0, 0, 112), "stripe_c": (0, 0, 106), "stripe_d": (0, 0, 106),
            "block": (0, -34, 108), "stripe_a": (0, -34, 132), "stripe_b": (0, -34, 132)}
    for part, offset in lift.items():
        load(ASSEMBLED, part, offset=offset)
    floor(-34)
    camera((360, 500, 330), (0, 44, 66), lens=50)
    render("exploded")

if want("inside"):
    # the base with what stands on it; the nose turned over, with the button's plate on;
    # the block turned over
    reset()
    for part in ON_BASE:
        load(ASSEMBLED, part, offset=(-108, -62, 0))
    groups = []
    for parts, where in ((NOSE, (0, -62)), (BLOCK, (108, -40))):
        group = [load(ASSEMBLED, part) for part in parts]
        for obj in group:
            obj.rotation_euler[1] = radians(180)
            obj.location = Vector((where[0] * S, where[1] * S, 0))
        groups.append(group)
    bpy.context.view_layer.update()
    for group in groups:                                            # stand each on the floor
        low = min((obj.matrix_world @ Vector(corner)).z for obj in group[:1] for corner in obj.bound_box)
        for obj in group:
            obj.location.z = -3.5 * S - low
    floor()
    camera((0, -300, 440), (0, 12, 10), lens=50)
    render("inside")

if want("print_plates"):
    # every printed part, as it lies on the bed
    reset()
    load(PRINT, f"base_pi{BOARD}", offset=(-40, 106, 0))
    load(PRINT, "nose", offset=(-80, -10, 0))
    load(PRINT, f"block_pi{BOARD}", offset=(72, -4, 0))
    load(PRINT, "plate", offset=(150, 74, 0))
    load(PRINT, "cap", offset=(150, 112, 0))
    for i, name in enumerate(("stripe_c", "stripe_d", "stripe_a", "stripe_b")):
        load(PRINT, name, offset=(-118 + i * 26, -122, 0))
    load(PRINT, "swoosh", offset=(30, -96, 0))
    load(PRINT, "louvre_r", offset=(30, -124, 0))
    load(PRINT, "louvre_l", offset=(30, -148, 0))
    floor(0)
    camera((40, -470, 560), (6, -6, 10), lens=50)
    render("print_plates")
