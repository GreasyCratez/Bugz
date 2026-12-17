"""Bugz deck parts bake (Blender 5.x):  blender -b -P tools/render3d.py -- <knobs|stomps|all> [--draft] [--raw DIR] [--key=0.18]

Raw frames of the control deck's knobs (127 turns) and footswitches (up / down) into --raw (default tools/chassis/raw);
pack_chassis.py turns them into the film strips make_skin.py uses. The pedal itself is tools/render_pedal.py. The build
never calls Blender. The camera here is orthographic, looking almost straight down, because the deck is flat.

Camera: orthographic, tilted TILT degrees. The model is stretched 1/cos(TILT) in depth, so everything lying in the face
plane lands on exactly the same screen pixels as the flat page (widgets, labels, Q-Link frames stay where they were);
only what stands up (knobs, footswitches, the box's walls) leans, which is the 3D. 1 model unit = 100 screen pixels.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
CH = TOOLS / "chassis"
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
WHAT = next((a for a in ARGS if not a.startswith("--")), "all")
DRAFT = "--draft" in ARGS
RAW = Path(ARGS[ARGS.index("--raw") + 1]) if "--raw" in ARGS else CH / "raw"
RAW.mkdir(parents=True, exist_ok=True)

TILT = math.radians(12.0)
COS, SIN = math.cos(TILT), math.sin(TILT)
W, HT = 1280, 628
PX = 0.01                                    # model units per screen pixel
PED_X, PED_Y, PED_W, PED_H = 8, 42, 752, 580
OUT_X, OUT_Y, OUT_W, OUT_H = 776, 14, 496, 606
BOX_H = 0.46                                 # box height (4.6 per cent of nothing: 46 px of wall, seen foreshortened)
PAGE_CY = HT / 2.0


def mx(px):
    return (px - W / 2.0) * PX


def my(py):
    return -(py - PAGE_CY) * PX / COS


def setup(res_x, res_y, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.film_exposure = 1.0
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == backend
                sc.cycles.device = "GPU"
                break
        except (TypeError, RuntimeError):
            continue
    sc.render.resolution_x, sc.render.resolution_y = res_x, res_y
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.world = bpy.data.worlds.new("Dim studio")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.20, 0.19, 0.19, 1)
    bg.inputs[1].default_value = 0.8
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    return sc


def material(name, color, metal=0.0, rough=0.4, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.06
    return m


def finish(obj, name, mat, bevel=0.0, segments=4):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Rolled edge", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        nrm = obj.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
        nrm.keep_sharp = True
    return obj


def cyl(name, loc, r, h, mat, bevel=0.01, n=96, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.object
    for f in o.data.polygons:
        f.use_smooth = len(f.vertices) == 4
    return finish(o, name, mat, bevel)


def area(name, loc, power, color, size, size_y, aim=(0, 0, 0)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = (Vector(aim) - ob.location).to_track_quat("-Z", "Y").to_euler()
    ob.data.energy = power
    ob.data.color = color
    ob.data.shape = "RECTANGLE"
    ob.data.size = size
    ob.data.size_y = size_y


KEY = float(next((a.split("=")[1] for a in ARGS if a.startswith("--key=")), "1.0"))


def lights():
    """One rig for every render, so a knob reflects what the plate reflects. Far away: the same from any spot."""
    area("Key softbox", (-16, 12, 24), 52000 * KEY, (1.0, 0.95, 0.88), 14, 9)
    area("Front fill", (4, -26, 15), 12000 * KEY, (1.0, 0.96, 0.92), 16, 4)
    area("Right edge", (26, 3, 11), 12000 * KEY, (0.80, 0.88, 1.0), 6, 9)
    area("Back strip", (0, 28, 14), 14000 * KEY, (1.0, 0.88, 0.74), 18, 2.4)


def camera(target, ortho):
    bpy.ops.object.camera_add(location=Vector(target) + Vector((0, -SIN * 30, COS * 30)))
    cam = bpy.context.object
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ortho
    cam.data.clip_start, cam.data.clip_end = 1, 100
    bpy.context.scene.camera = cam
    bpy.context.view_layer.update()
    return cam


def catcher(z=0.0):
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, z))
    o = bpy.context.object
    o.name = "Shadow floor"
    o.is_shadow_catcher = True


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)


chrome = None
nickel = None
black = None
white_plastic = None
brushed = None


def make_materials():
    global chrome, nickel, black, white_plastic, brushed
    chrome = material("Chrome", (0.86, 0.85, 0.82), 1.0, 0.09)
    nickel = material("Satin nickel", (0.62, 0.61, 0.58), 1.0, 0.30)
    brushed = material("Brushed steel", (0.93, 0.92, 0.90), 1.0, 0.26)
    black = material("Gloss black", (0.010, 0.010, 0.011), 0.0, 0.20, 0.6)
    white_plastic = material("White pointer", (0.80, 0.80, 0.77), 0.0, 0.35, 0.3)


# ----------------------------------------------------------------------------------------------------------------------
# ----------------------------------------------------------------------------------------------------------------------
def knob_obj(name, R, h, lobes=9, seg=160):
    """The fluted gloss-black knob (ring profile as the house knob), a bar for the pointer let into its top."""
    rings = [(0.00, 0.900, 0.0), (0.03, 0.935, 0.0), (0.20, 0.935, 0.0), (0.25, 0.900, 0.0), (0.29, 0.975, 0.6), (0.36, 1.000, 1.0),
             (0.80, 0.985, 1.0), (0.92, 0.960, 1.0), (0.97, 0.915, 0.9), (0.995, 0.840, 0.6), (1.012, 0.700, 0.25), (1.024, 0.450, 0.0),
             (1.030, 0.200, 0.0)]
    bm = bmesh.new()
    loops = []
    for zf, rf, fl in rings:
        loop = []
        for i in range(seg):
            a = i * math.tau / seg
            flute = 1.0 - 0.105 * fl * (0.5 - 0.5 * math.cos(lobes * a)) ** 0.8
            r = R * rf * flute
            loop.append(bm.verts.new((r * math.cos(a), r * math.sin(a), zf * h)))
        loops.append(loop)
    for la, lb in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((la[i], la[j], lb[j], lb[i]))
    top = bm.verts.new((0, 0, 1.032 * h))
    for i in range(seg):
        bm.faces.new((loops[-1][i], loops[-1][(i + 1) % seg], top))
    bm.faces.new(list(reversed(loops[0])))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(black)
    # the pointer: a thin white bar, round at its inner end, resting on the cap
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, R * 0.60, 1.032 * h))
    bar = bpy.context.object
    bar.dimensions = (R * 0.17, R * 0.74, 0.016)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    finish(bar, "Pointer", white_plastic, 0.006, 3)
    bar.parent = o
    return o


def render_knobs():
    sc = setup(192, 192, 24 if DRAFT else 56)
    make_materials()
    lights()
    for tag, size, KR, KH in (("k96", 96, 0.37, 0.30), ("k76", 76, 0.293, 0.24)):
        for o in [o for o in bpy.data.objects if o.type in ("MESH", "CAMERA")]:
            bpy.data.objects.remove(o, do_unlink=True)
        catcher(0.0)
        k = knob_obj("Knob", KR, KH)
        sc.render.resolution_x = sc.render.resolution_y = size * 2
        camera((0, 0, 0), size * PX)
        n = 5 if DRAFT else 127
        for fi in range(n):
            v = fi / 126.0
            phi = math.radians(-90 - 150 + 300 * v)             # pointer angle in image coordinates (y down)
            k.rotation_euler = (0, 0, math.atan2(-math.cos(phi), -math.sin(phi)))
            sc.render.filepath = str(RAW / ("%s_%03d.png" % (tag, fi)))
            bpy.ops.render.render(write_still=True)


def render_stomps():
    sc = setup(212, 212, 24 if DRAFT else 90)
    make_materials()
    lights()
    for name, rot in (("stomp_l", -5.0), ("stomp_r", 8.0)):
        for pressed in (False, True):
            for o in [o for o in bpy.data.objects if o.type in ("MESH", "CAMERA")]:
                bpy.data.objects.remove(o, do_unlink=True)
            catcher(0.0)
            cyl("Washer", (0, 0, 0.012), 0.50, 0.024, nickel, 0.005)
            o = cyl("Nut", (0, 0, 0.082), 0.465, 0.116, brushed, 0.018, 6)
            o.rotation_euler = (0, 0, math.radians(30 + rot))
            cyl("Bushing", (0, 0, 0.19), 0.27, 0.10, brushed, 0.012)
            drop = 0.07 if pressed else 0.0
            cyl("Plunger", (0, 0, 0.36 - drop), 0.255, 0.26, brushed, 0.05)
            sc.render.resolution_x = sc.render.resolution_y = 212
            camera((0, 0, 0), 1.06)
            sc.render.filepath = str(RAW / ("%s_%s.png" % (name, "on" if pressed else "off")))
            bpy.ops.render.render(write_still=True)


if WHAT in ("knobs", "all"):
    render_knobs()
if WHAT in ("stomps", "all"):
    render_stomps()
