"""
Renders the pictures in preview/ with Blender (4.x).

    uv run grimoire_case.py --assembled /tmp/grimoire_pi4
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/grimoire_pi4 stl preview [view ...]
    uv run grimoire_case.py --assembled /tmp/grimoire_pi5 --board 5
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/grimoire_pi5 stl preview --board 5

Arguments after `--`: the folder of assembled-position STLs (for the board given), the
folder of print-orientation STLs, the output folder, then optionally `--board 5` (default
4) and the names of the views to render.  The views that show the socket openings,
which differ between the boards, are written as <view>_pi4.png or <view>_pi5.png; the
others show the Pi 4's parts and are rendered only for board 4.
"""
import sys
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
ASSEMBLED, PRINT, OUT = Path(args[0]), Path(args[1]), Path(args[2])
rest = args[3:]
BOARD = 4
if "--board" in rest:
    i = rest.index("--board")
    BOARD = int(rest[i + 1])
    rest = rest[:i] + rest[i + 2:]
ONLY = set(rest)
PI = f"ref_raspberry_pi_{BOARD}"
PER_BOARD = {"assembled", "right", "inside", "underside"}   # views that show the openings
S = 0.01                                   # 1 Blender unit = 100 mm


def lin(hexcol):
    """sRGB hex -> linear RGBA."""
    out = []
    for i in (1, 3, 5):
        c = int(hexcol[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


MATERIALS = {
    "navy": ("#1C2463", 0.55, 0.0),
    "cream": ("#EFDFB4", 0.6, 0.0),
    "gold": ("#C99A32", 0.45, 0.0),
    "blue": ("#A9CDE0", 0.5, 0.0),
    "black": ("#141416", 0.35, 0.0),
    "rubber": ("#101012", 0.8, 0.0),
    "metal": ("#C4C4CC", 0.3, 1.0),
    "pcb": ("#1F7A40", 0.5, 0.0),
    "floor": ("#B9B2AE", 0.9, 0.0),
}
PREFIX_MATERIAL = [("base", "navy"), ("lid", "navy"), ("pages", "cream"), ("clasp", "gold"),
                   ("band", "gold"), ("star", "gold"), ("moon", "blue"), ("ref_fan", "black"),
                   ("ref_feet", "rubber"), ("ref_screws", "metal"), ("ref_power_button", "metal"),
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
    if name in PER_BOARD:
        name = f"{name}_pi{BOARD}"
    bpy.context.scene.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)


def want(name):
    if ONLY:
        return name in ONLY
    return name in PER_BOARD or BOARD == 4



CASE = sorted(p.stem for p in ASSEMBLED.glob("*.stl") if not p.stem.startswith("ref_"))
TRIM = [n for n in CASE if n.startswith(("band", "star", "moon"))]

# hero view, same angle as the concept picture
if want("assembled"):
    reset()
    for part in CASE + ["ref_feet", PI, "ref_fan"]:
        load(ASSEMBLED, part)
    floor()
    camera((190, -380, 240), (-6, -2, 17), lens=92)
    render("assembled")

if want("rear"):
    reset()
    for part in CASE + ["ref_feet", "ref_power_button", PI, "ref_fan"]:
        load(ASSEMBLED, part)
    floor()
    camera((-170, 380, 200), (-6, 0, 18), lens=92)
    render("rear")

if want("right"):
    reset()
    for part in CASE + ["ref_feet", PI, "ref_fan"]:
        load(ASSEMBLED, part)
    floor()
    camera((420, -150, 120), (0, 0, 18), lens=92)
    render("right")

if want("exploded"):
    reset()
    lift = {"base": 0, "ref_feet": -16, "ref_screws": -30, PI: 16,
            "pages": 70, "ref_fan": 70, "ref_power_button": 70, "lid": 132, "clasp": 30}
    for part, dz in lift.items():
        load(ASSEMBLED, part, offset=(0, -75 if part == "clasp" else 0, dz))
    for part in TRIM:
        band = part.startswith("band")
        load(ASSEMBLED, part, offset=(-28 if band else 0, 0, 0 if band else 152))
    floor(-34)
    camera((300, -560, 400), (-8, -18, 72), lens=60)
    render("exploded")

if want("inside"):
    # the case with the lid off
    reset()
    for part in ["base", "pages", "band_1", "band_2", "band_3", "ref_feet", PI,
                 "ref_fan", "ref_power_button"]:
        load(ASSEMBLED, part)
    floor()
    camera((60, -210, 330), (-4, 2, 14), lens=75)
    render("inside")

if want("underside"):
    # from below: the opening under the microSD card, beside the spine
    reset()
    for part in CASE + ["ref_feet", "ref_screws", PI, "ref_fan"]:
        load(ASSEMBLED, part)
    light((-1.5, -2.0, -4.0), 220, 4.0)     # from below
    camera((-230, -250, -260), (-14, -2, 12), lens=88)
    render("underside")

if want("print_plates"):
    # every printed part, as it lies on the bed
    reset()
    load(PRINT, f"base_pi{BOARD}", offset=(-62, 50, 0))
    load(PRINT, "lid", offset=(58, 50, 0))
    load(PRINT, f"pages_pi{BOARD}", offset=(-62, -44, 0))
    load(PRINT, "clasp", offset=(20, -30, 0))
    for i in range(3):
        load(PRINT, "band", offset=(56 + i * 18, -30, 0))
    for i in range(4):
        load(PRINT, "star_big", offset=(8 + i * 16, -68, 0))
    for i in range(2):
        load(PRINT, "star_small", offset=(76 + i * 12, -68, 0))
    load(PRINT, "moon_full", offset=(10, -90, 0))
    for i in range(2):
        load(PRINT, "moon_half", offset=(30 + i * 14, -90, 0))
        load(PRINT, "moon_crescent", offset=(60 + i * 13, -90, 0))
    floor(0)
    camera((40, -360, 360), (0, -14, 10), lens=55)
    render("print_plates")

if want("top"):
    reset()
    for part in CASE:
        load(ASSEMBLED, part)
    floor()
    camera((-6, -1, 520), (-6, 0, 20), lens=92)
    render("top")
