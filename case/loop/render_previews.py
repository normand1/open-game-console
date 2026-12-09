"""
Renders the pictures in preview/ with Blender (4.x).

    uv run loop_case.py --assembled /tmp/loop_assembled
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/loop_assembled stl preview [view ...]

Arguments after `--`: the folder of assembled-position STLs, the folder of print-orientation
STLs, the output folder, then optionally the names of the views to render (default: all).
Set LOOP_DRAFT=1 for quick, rough pictures.

The board is whichever reference board the assembled folder holds (`--assembled DIR
--board 5` writes a Pi 5).  The side view, which shows the board's USB and Ethernet end,
is written once for each board: side_pi4.png, side_pi5.png.  The other views show a Pi 4.
"""
import os
import sys
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
ASSEMBLED, PRINT, OUT = Path(args[0]), Path(args[1]), Path(args[2])
ONLY = set(args[3:])
DRAFT = bool(os.environ.get("LOOP_DRAFT"))
S = 0.01                                   # 1 Blender unit = 100 mm


def lin(hexcol):
    """sRGB hex -> linear RGBA."""
    out = []
    for i in (1, 3, 5):
        c = int(hexcol[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


MATERIALS = {
    "cream": ("#E9E1CF", 0.5, 0.0),
    "orange": ("#EC6A1E", 0.45, 0.0),
    "charcoal": ("#2B2B2F", 0.5, 0.0),
    "rubber": ("#101012", 0.8, 0.0),
    "metal": ("#C4C4CC", 0.3, 1.0),
    "pcb": ("#1F7A40", 0.5, 0.0),
    "floor": ("#B9B2AE", 0.9, 0.0),
}
PREFIX_MATERIAL = [("hoop", "cream"), ("tray", "cream"), ("board", "cream"), ("strap", "orange"), ("backer", "orange"),
                   ("card", "charcoal"), ("pod", "charcoal"),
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
    scene.cycles.samples = 16 if DRAFT else 64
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
    scene.render.resolution_x, scene.render.resolution_y = (900, 600) if DRAFT else (1500, 1000)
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


def floor(z=-2.7):
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, z * S))
    bpy.context.object.data.materials.append(material("floor"))


def light(loc, power, size):
    bpy.ops.object.light_add(type="AREA", location=loc)
    lamp = bpy.context.object
    lamp.data.energy = power
    lamp.data.size = size
    direction = Vector((0, 0, 0.7)) - Vector(loc)
    lamp.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def camera(loc, target, lens=70):
    bpy.ops.object.camera_add(location=Vector(loc) * S)
    cam = bpy.context.object
    cam.data.lens = lens
    direction = Vector(target) * S - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam


def render(name, back=False):
    s = -1 if back else 1                   # the lamps stand on the side the camera is on
    light((3.0, -4.0 * s, 5.0), 260, 4.0)   # key
    light((-4.5, -2.0 * s, 3.0), 70, 5.0)   # fill
    light((0.5, 4.0 * s, 4.0), 90, 4.0)     # rim
    bpy.context.scene.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)


def want(name):
    return not ONLY or name in ONLY


STRAPS = ["strap_1", "strap_2", "strap_3", "strap_4"]
PI = next(ASSEMBLED.glob("ref_raspberry_pi_*.stl")).stem      # ref_raspberry_pi_4 or _5
BOARD = "pi" + PI.rsplit("_", 1)[1]
BACK_WALL = ["hoop_back", "board", PI, "card", "ref_fan"] + STRAPS
ON_TRAY = ["tray", "ref_feet", "pod", "backer", "ref_power_button"]
ALL = ON_TRAY + BACK_WALL + ["hoop_front", "ref_screws"]

# hero view: about the concept picture's angle
if want("assembled"):
    reset()
    for part in ALL:
        load(ASSEMBLED, part)
    floor()
    camera((-350, -550, 200), (0, 0, 72), lens=85)
    render("assembled")

if want("front"):
    reset()
    for part in ALL:
        load(ASSEMBLED, part)
    floor()
    camera((0, -700, 90), (0, 0, 74), lens=85)
    render("front")

if want("side"):
    reset()
    for part in ALL:
        load(ASSEMBLED, part)
    floor()
    camera((700, 0, 90), (0, 0, 74), lens=85)
    render(f"side_{BOARD}", back=False)

if want("rear"):
    reset()
    for part in ALL:
        load(ASSEMBLED, part)
    floor()
    camera((300, 540, 200), (0, 0, 70), lens=85)
    render("rear", back=True)

if want("top"):
    reset()
    for part in ALL:
        load(ASSEMBLED, part)
    floor()
    camera((0, -1, 800), (0, 0, 60), lens=85)
    render("top")

if want("exploded"):
    reset()
    lift = {"ref_feet": (0, 0, -14), "tray": (0, 0, 0), "pod": (0, 0, 44), "backer": (0, -22, 44),
            "ref_power_button": (0, 0, 84),
            "hoop_front": (0, -85, 34), "hoop_back": (0, 40, 34), "board": (0, 40, 34),
            PI: (0, -8, 34), "card": (0, -52, 34), "ref_fan": (0, -52, 78)}
    for name in STRAPS:
        lift[name] = (0, 78, 34)
    for part, offset in lift.items():
        load(ASSEMBLED, part, offset=offset)
    floor(-17)
    camera((-430, -560, 300), (0, -4, 80), lens=62)
    render("exploded")

if want("print_plates"):
    # every printed part, as it lies on the bed
    reset()
    load(PRINT, "hoop_back", offset=(-140, 70, 0))
    load(PRINT, "hoop_front", offset=(-77, 52, 0), rot_z=180)
    load(PRINT, "tray", offset=(82, 62, 0))
    load(PRINT, "board", offset=(198, 62, 0))
    for i in range(4):
        load(PRINT, "strap", offset=(-130, -40 - i * 14, 0), as_name=f"strap_{i}")
    load(PRINT, "backer", offset=(-80, -62, 0))
    load(PRINT, "card", offset=(0, -70, 0))
    load(PRINT, "pod", offset=(70, -62, 0))
    floor(0)
    camera((20, -520, 620), (20, 4, 10), lens=50)
    render("print_plates")
