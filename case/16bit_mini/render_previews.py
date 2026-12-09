"""
Renders the pictures in preview/ with Blender (4.x).

    uv run mini16_case.py --assembled /tmp/mini16_assembled
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/mini16_assembled stl preview [view ...]

    uv run mini16_case.py --assembled /tmp/mini16_assembled_pi5 --board 5
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/mini16_assembled_pi5 stl preview --board 5

Arguments after `--`: the folder of assembled-position STLs, the folder of print-orientation
STLs, the output folder, then optionally the names of the views to render (default: all),
and `--board 5` for the parts cut for a Raspberry Pi 5 (default 4).  The view from behind
shows the sockets, which differ between the boards, so it is written as rear_pi4.png or
rear_pi5.png.  Every other view shows the Pi 4's parts, and is rendered for board 4 only.
"""
import sys
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
BOARD = 4
if "--board" in args:
    i = args.index("--board")
    BOARD = int(args[i + 1])
    del args[i:i + 2]
ASSEMBLED, PRINT, OUT = Path(args[0]), Path(args[1]), Path(args[2])
ONLY = set(args[3:]) or ({"rear"} if BOARD != 4 else set())
PI = f"ref_raspberry_pi_{BOARD}"                 # the reference board in the assembled STLs
S = 0.01                                   # 1 Blender unit = 100 mm


def lin(hexcol):
    """sRGB hex -> linear RGBA."""
    out = []
    for i in (1, 3, 5):
        c = int(hexcol[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


MATERIALS = {
    "cream": ("#E3D8BC", 0.55, 0.0),
    "lavender": ("#A88BD4", 0.5, 0.0),
    "purple": ("#3A2450", 0.5, 0.0),
    "black": ("#141416", 0.35, 0.0),
    "rubber": ("#101012", 0.8, 0.0),
    "metal": ("#C4C4CC", 0.3, 1.0),
    "pcb": ("#1F7A40", 0.5, 0.0),
    "floor": ("#B9B2AE", 0.9, 0.0),
}
PART_MATERIAL = {
    "base": "cream", "body": "cream", "top": "cream",
    "front_panel_camera": "purple", "front_panel_blank": "purple",
    "inlay_ring": "lavender", "accent_left": "lavender", "accent_right": "lavender", "accent": "lavender",
    "ref_camera": "black", "ref_fan": "black", "ref_feet": "rubber", "ref_screws": "metal",
    "ref_power_button": "metal", "ref_raspberry_pi_4": "pcb", "ref_raspberry_pi_5": "pcb",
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


def load(folder, name, mat=None, offset=(0, 0, 0), rot_z=0.0):
    bpy.ops.wm.stl_import(filepath=str(folder / f"{name}.stl"), global_scale=S)
    obj = bpy.context.selected_objects[0]
    obj.name = name
    obj.location = Vector(offset) * S
    obj.rotation_euler[2] = radians(rot_z)
    obj.data.materials.append(material(mat or PART_MATERIAL[name]))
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
    return not ONLY or name in ONLY


OUTER = ["base", "body", "top", "inlay_ring", "accent_left", "accent_right", "ref_feet", "ref_screws"]

# hero views, same angle as the concept picture
for name, panel, extra in (("with_camera", "front_panel_camera", ["ref_camera"]),
                           ("no_camera", "front_panel_blank", [])):
    if want(name):
        reset()
        for part in OUTER + [panel] + extra:
            load(ASSEMBLED, part)
        floor()
        camera((120, -380, 185), (2, -4, 27), lens=70)
        render(name)

if want("rear"):
    # the back and the left side: every socket, cut for this board
    reset()
    for part in OUTER + ["front_panel_camera", "ref_camera", "ref_power_button", PI]:
        load(ASSEMBLED, part)
    floor()
    camera((-200, 340, 160), (0, 0, 28), lens=70)
    render(f"rear_pi{BOARD}")

if want("microsd"):
    # the right side: the opening for the microSD card, and the chute in to the card
    reset()
    for part in OUTER + ["front_panel_blank", PI]:
        load(ASSEMBLED, part)
    floor()
    camera((390, -60, 165), (38, 8, 30), lens=72)
    render("microsd")

if want("exploded"):
    reset()
    lift = {"base": 0, "ref_feet": -18, "ref_screws": 0, PI: 0,
            "body": 62, "front_panel_camera": 62, "ref_camera": 62, "ref_power_button": 62,
            "top": 118, "ref_fan": 100, "inlay_ring": 82, "accent_left": 82, "accent_right": 82}
    push = {"front_panel_camera": -45, "ref_camera": -45, "ref_screws": -14}
    for part, dz in lift.items():
        dx = {"accent_left": -14, "accent_right": 14}.get(part, 0)
        load(ASSEMBLED, part, offset=(dx, push.get(part, 0), dz))
    floor(-22)
    camera((230, -560, 360), (0, -12, 80), lens=58)
    render("exploded")

if want("inside"):
    # the top turned over (fan mount) next to the back of the camera panel
    reset()
    load(PRINT, "top", offset=(-48, 12, 0))
    load(PRINT, "front_panel_camera", offset=(56, -6, 0))
    floor(0)
    camera((25, -250, 260), (2, 0, 4), lens=58)
    render("inside")

if want("print_plates"):
    # every printed part of the camera version, as it lies on the bed
    reset()
    load(PRINT, f"base_pi{BOARD}", mat="cream", offset=(-62, 60, 0))
    load(PRINT, f"body_pi{BOARD}", mat="cream", offset=(62, 60, 0))
    load(PRINT, "top", offset=(-62, -32, 0))
    load(PRINT, "front_panel_camera", offset=(45, -30, 0))
    load(PRINT, "front_panel_blank", offset=(45, -82, 0))
    load(PRINT, "inlay_ring", offset=(-62, -80, 0))
    load(PRINT, "accent", offset=(98, -30, 0))
    load(PRINT, "accent", offset=(112, -30, 0))
    floor(0)
    camera((60, -330, 330), (0, -8, 10), lens=55)
    render("print_plates")
