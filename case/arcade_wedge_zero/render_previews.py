"""
Renders the pictures in preview/ with Blender (4.x).

    uv run wedge_zero_case.py --assembled /tmp/wedge_zero_assembled
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/wedge_zero_assembled stl preview [view ...] [--draft]

Arguments after `--`: the folder of assembled-position STLs, the folder of print-orientation
STLs, the output folder, then optionally the names of the views to render (default: all).
`--draft` renders small and fast, to look at a change.
"""
import sys
from math import cos, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
DRAFT = "--draft" in args
args = [a for a in args if a != "--draft"]
ASSEMBLED, PRINT, OUT = Path(args[0]), Path(args[1]), Path(args[2])
ONLY = set(args[3:])
S = 0.01                                   # 1 Blender unit = 100 mm


def lin(hexcol):
    """sRGB hex -> linear RGBA."""
    out = []
    for i in (1, 3, 5):
        c = int(hexcol[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


MATERIALS = {
    "black": ("#17171A", 0.45, 0.0),
    "red": ("#D8453F", 0.5, 0.0),
    "teal": ("#0E9E92", 0.5, 0.0),
    "rubber": ("#101012", 0.8, 0.0),
    "metal": ("#3A3A40", 0.35, 1.0),
    "pcb": ("#1F7A40", 0.5, 0.0),
    "card": ("#D8D8DC", 0.4, 0.0),
    "floor": ("#B9B2AE", 0.9, 0.0),
}
PART_MATERIAL = {
    "base": "black", "shell": "black", "bezel": "red", "front_panel": "teal",
    "ref_feet": "rubber", "ref_screws": "metal", "ref_raspberry_pi_zero": "pcb",
    "ref_microsd_card": "card", "ref_gpio_header": "black",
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


def load(folder, name, mat=None, offset=(0, 0, 0), rot_z=0.0):
    bpy.ops.wm.stl_import(filepath=str(folder / f"{name}.stl"), global_scale=S)
    obj = bpy.context.selected_objects[0]
    obj.name = name
    obj.location = Vector(offset) * S
    obj.rotation_euler[2] = radians(rot_z)
    obj.data.materials.append(material(mat or PART_MATERIAL[name]))
    bpy.ops.object.shade_auto_smooth(angle=radians(30))
    return obj


def floor(z=-2.0):
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, z * S))
    bpy.context.object.data.materials.append(material("floor"))


def light(loc, power, size):
    bpy.ops.object.light_add(type="AREA", location=loc)
    lamp = bpy.context.object
    lamp.data.energy = power
    lamp.data.size = size
    direction = Vector((0, 0, 0.1)) - Vector(loc)
    lamp.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def camera(loc, target, lens=70):
    bpy.ops.object.camera_add(location=Vector(loc) * S)
    cam = bpy.context.object
    cam.data.lens = lens
    direction = Vector(target) * S - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam


def render(name, back=False):
    s = -1 if back else 1                   # from behind, the key light comes round too
    light((2.0 * s, -2.6 * s, 3.2), 110, 3.0)       # key
    light((-3.0 * s, -1.4 * s, 2.0), 30, 4.0)       # fill
    light((0.4 * s, 2.8 * s, 2.6), 40, 3.0)         # rim
    bpy.context.scene.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)


def want(name):
    return not ONLY or name in ONLY


CASE = ["base", "shell", "bezel", "front_panel", "ref_feet", "ref_screws"]
BOARD = ["ref_raspberry_pi_zero", "ref_microsd_card"]
LEAN = radians(15)                          # the front face leans back this much

if want("assembled"):
    # the hero view, same angle as the concept picture
    reset()
    for part in CASE + BOARD:
        load(ASSEMBLED, part)
    floor()
    camera((122, -215, 118), (3, 0, 13), lens=70)
    render("assembled")

if want("rear"):
    # the back: the three sockets in their bay
    reset()
    for part in CASE + BOARD:
        load(ASSEMBLED, part)
    floor()
    camera((-95, 220, 105), (0, 0, 13), lens=70)
    render("rear", back=True)

if want("microsd"):
    # the right side: the window for the microSD card
    reset()
    for part in CASE + BOARD:
        load(ASSEMBLED, part)
    floor()
    camera((235, 60, 70), (30, 6, 12), lens=75)
    render("microsd")

if want("exploded"):
    reset()
    lift = {"base": 0, "ref_feet": -10, "ref_screws": 0, "ref_raspberry_pi_zero": 14,
            "ref_microsd_card": 14, "shell": 52, "front_panel": 34, "bezel": 34}
    push = {"front_panel": -40, "bezel": -66, "ref_screws": -10}
    slide = {"ref_microsd_card": 14}
    for part, dz in lift.items():
        load(ASSEMBLED, part, offset=(slide.get(part, 0), push.get(part, 0), dz))
    floor(-12)
    camera((200, -370, 250), (0, -24, 32), lens=58)
    render("exploded")

if want("inside"):
    # the base with the board on its posts, and the shell turned over
    reset()
    load(ASSEMBLED, "base", offset=(-46, 0, 0))
    load(ASSEMBLED, "ref_raspberry_pi_zero", offset=(-46, 0, 0))
    load(ASSEMBLED, "ref_microsd_card", offset=(-46, 0, 0))
    load(PRINT, "shell", offset=(46, 0, 0))
    floor(0)
    camera((20, -200, 210), (0, 0, 8), lens=58)
    render("inside")

if want("front"):
    # the bezel from behind, with the panel part of the way up into it: the rails that
    # hold the panel in, and that run in the shell's grooves
    reset()
    load(ASSEMBLED, "bezel")
    load(ASSEMBLED, "front_panel", offset=(0, -15 * sin(LEAN), -15 * cos(LEAN)))
    floor(-9)
    camera((-70, 120, 150), (0, -19, 12), lens=70)
    render("front", back=True)

if want("print_plates"):
    # every printed part, as it lies on the bed
    reset()
    load(PRINT, "base", offset=(-46, 32, 0))
    load(PRINT, "shell", offset=(46, 32, 0))
    load(PRINT, "bezel", offset=(-46, -30, 0))
    load(PRINT, "front_panel", offset=(46, -30, 0))
    floor(0)
    camera((30, -220, 240), (0, -2, 4), lens=58)
    render("print_plates")
