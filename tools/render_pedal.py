"""Bugz pedal bake (Blender 5.x):  blender -b -P tools/render_pedal.py [-- --draft] [--page=pedal|alt|seq] [--desk] [--dry] [--key=1.0]

After python tools/export_print.py and python tools/desk_wood.py. --desk renders the butcher-block desk alone
under the same camera and lights (desk.png, the page background); --dry only prints where the box lands. The normal MPC build uses this script's checked-in results in tools/chassis/:
plate_<page>.png (the pedal, 1280 x 628, transparent round it, on the left of the screen) and anchors.json (where every live
control landed on the screen). All geometry, materials and lighting are original; positions are in inches (face_geom.py).
Camera: perspective, tilted 21 degrees, as the Howlz / Junkz plates.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import face_geom as G  # noqa: E402

CH = TOOLS / "chassis"
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "--draft" in ARGS
DESK = "--desk" in ARGS          # the desk alone (desk.png)
DRY = "--dry" in ARGS            # print the framing, render nothing
KEY = float(next((a.split("=")[1] for a in ARGS if a.startswith("--key=")), "1.0"))
SW, SH = 1280, 628
PX = 0.01
COS = 1.0
chrome = nickel = black = white_plastic = brushed = None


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


TABLE_W, TABLE_H, TABLE_CX = 18.0, 10.0, 3.0   # the desk in inches; CX = where the shifted camera looks


def desk(z=0.0):
    """The desk: an oiled butcher-block top (tools/desk_wood.py). Under the pedal it is the shadow catcher, so the plate
    carries the pedal's real shadow; with --desk it is rendered by itself, as the page background."""
    m = bpy.data.materials.new("Butcher block")
    m.use_nodes = True
    nt = m.node_tree
    wb = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (0.5 - TABLE_CX / TABLE_W - 0.08, 0.452, 0)   # slid: no stave joint mid-page
    mp.inputs["Scale"].default_value = (1.0 / TABLE_W, 1.0 / TABLE_H, 1)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    imgs = []
    for fn in ("desk_albedo.png", "desk_height.png"):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(CH / fn))
        t.interpolation = "Cubic"
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        imgs.append(t)
    imgs[1].image.colorspace_settings.name = "Non-Color"
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.012
    rough = nt.nodes.new("ShaderNodeMapRange")       # pores and seams stay matt, the sanded wood takes the oil
    rough.inputs["To Min"].default_value = 0.68
    rough.inputs["To Max"].default_value = 0.50
    nt.links.new(imgs[0].outputs["Color"], wb.inputs["Base Color"])
    nt.links.new(imgs[1].outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], wb.inputs["Normal"])
    nt.links.new(imgs[1].outputs["Color"], rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], wb.inputs["Roughness"])
    wb.inputs["Coat Weight"].default_value = 0.10
    wb.inputs["Coat Roughness"].default_value = 0.34
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, z))
    o = bpy.context.object
    o.name = "Desk"
    o.data.materials.append(m)
    o.is_shadow_catcher = not DESK
    return o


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
def box_material(name, tex_path, mask_path, pw, ph):
    """Flake paint: the flat print on the top (Object coordinates), plain flake on the rolled edge and the walls."""
    m = material(name, srgb((198, 198, 201)), 0.0, 0.4, 0.55)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (0.5, 0.5, 0)
    mp.inputs["Scale"].default_value = (1.0 / pw, 1.0 / ph, 1)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(tex_path))
    tex.extension = "EXTEND"
    tex.interpolation = "Cubic"
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    rng = nt.nodes.new("ShaderNodeMapRange")
    rng.inputs["From Min"].default_value = 0.55
    rng.inputs["From Max"].default_value = 0.90
    nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], rng.inputs["Value"])
    plain = nt.nodes.new("ShaderNodeRGB")
    plain.outputs[0].default_value = (*srgb((128, 129, 134)), 1)
    mixn = nt.nodes.new("ShaderNodeMix")
    mixn.data_type = "RGBA"
    nt.links.new(rng.outputs["Result"], mixn.inputs["Factor"])
    nt.links.new(plain.outputs[0], mixn.inputs["A"])
    nt.links.new(tex.outputs["Color"], mixn.inputs["B"])
    nt.links.new(mixn.outputs["Result"], bsdf.inputs["Base Color"])
    # ink is painted, flake is metallic: the mask picks
    metal = nt.nodes.new("ShaderNodeMath")
    metal.operation = "MULTIPLY_ADD"
    if mask_path:
        mtex = nt.nodes.new("ShaderNodeTexImage")
        mtex.image = bpy.data.images.load(str(mask_path))
        mtex.image.colorspace_settings.name = "Non-Color"
        mtex.extension = "EXTEND"
        mtex.interpolation = "Cubic"
        nt.links.new(mp.outputs["Vector"], mtex.inputs["Vector"])
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        nt.links.new(mtex.outputs["Color"], inv.inputs[1])
        # edge/wall: all flake (mask 0)
        edge = nt.nodes.new("ShaderNodeMix")
        edge.data_type = "FLOAT"
        edge.inputs["A"].default_value = 1.0
        nt.links.new(rng.outputs["Result"], edge.inputs["Factor"])
        nt.links.new(inv.outputs[0], edge.inputs["B"])
        flakeness = edge.outputs["Result"]
    else:
        flakeness = None
    metal.inputs[1].default_value = 0.62
    metal.inputs[2].default_value = 0.10
    if flakeness is not None:
        nt.links.new(flakeness, metal.inputs[0])
    else:
        metal.inputs[0].default_value = 1.0
    nt.links.new(metal.outputs[0], bsdf.inputs["Metallic"])
    bsdf.inputs["Roughness"].default_value = 0.42
    return m



def lights():
    area("Key softbox", (-10, 4, 15), 3300 * KEY, (1.0, 0.95, 0.88), 9, 6)
    area("Front fill", (2.5, -13, 9), 230 * KEY, (1.0, 0.96, 0.92), 11, 3)
    area("Right edge", (12, 1.5, 7.5), 700 * KEY, (0.80, 0.88, 1.0), 5, 7)
    area("Back strip", (0, 13, 9), 1050 * KEY, (1.0, 0.88, 0.74), 12, 1.8)


def knob(name, x, y, z0, R, h, lobes=9, seg=200):
    """The tall fluted knob: a smooth skirt, flutes, a softly domed top (gloss black, clear coat)."""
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
    o.location = (x, y, z0)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(black)
    return o


def box(name, loc, dims, mat, bevel=0.035, segments=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, mat, bevel, segments)


def hexnut_mat(rgb):
    return material("Jack nut", srgb(rgb), 0.0, 0.35, 0.4)


sc = setup(SW, SH, 24 if DRAFT else 200)
make_materials()
lights()
H = G.PED_H
TILT = math.radians(float(next((a.split("=")[1] for a in ARGS if a.startswith("--tilt=")), "21")))
DIST = float(next((a.split("=")[1] for a in ARGS if a.startswith("--dist=")), "22.63"))
LENS = float(next((a.split("=")[1] for a in ARGS if a.startswith("--lens=")), "70"))
SHX = float(next((a.split("=")[1] for a in ARGS if a.startswith("--shx=")), "0.2647"))
SHY = float(next((a.split("=")[1] for a in ARGS if a.startswith("--shy=")), "0.0"))
PAGE = next((a.split("=")[1] for a in ARGS if a.startswith("--page=")), "pedal")

desk_ob = desk(0.0)
face = box_material("Pedal " + PAGE, CH / ("print_%s.png" % PAGE), CH / ("mask_%s.png" % PAGE), G.PED_W, G.PED_L)
box("Die-cast box", (0, 0, H / 2), (G.PED_W, G.PED_L, H), face, 0.14, 12)
box("Base plate", (0, 0, 0.012), (G.PED_W - 0.03, G.PED_L - 0.03, 0.05), black, 0.01)

anchors = {}
KR = G.KNOB_R * G.UNIT
KH = 0.46
for name, (u, v) in G.KNOBS.items():
    x, y = G.model_xy(u, v)
    cyl("Pot nut", (x, y, H + 0.012), KR * 0.80, 0.024, nickel, bevel=0.004, n=6)
    knob("Knob " + name, x, y, H + 0.03, KR, KH)
    top = H + 0.03 + 1.032 * KH
    anchors[name] = dict(c=(x, y, top), ex=(x + KR, y, top), ey=(x, y + KR, top), ez=(x, y, top - KR))

fsa = {}
for name, (u, v) in G.FS.items():
    fx, fy = G.model_xy(u, v)
    cyl("Switch washer", (fx, fy, H + 0.010), 0.32, 0.020, nickel, bevel=0.004)
    o = cyl("Switch nut", (fx, fy, H + 0.060), 0.295, 0.080, chrome, bevel=0.014, n=6)
    o.rotation_euler = (0, 0, math.radians(21 + G.FS_ROT[name]))
    cyl("Switch bushing", (fx, fy, H + 0.15), 0.245, 0.12, chrome, bevel=0.012)
    cyl("Switch plunger", (fx, fy, H + 0.31), 0.200, 0.24, chrome, bevel=0.042)
    fsa[name] = (fx, fy)

# the four jacks stand out of the back wall
by = G.PED_L / 2
for frac, col in G.JACKS:
    jx = (frac - 0.5) * G.PED_W
    rot = (math.pi / 2, 0, 0)
    dark = sum(col) < 150
    nutm = hexnut_mat((62, 62, 68) if dark else col)
    cyl("Jack washer", (jx, by + 0.008, 0.70), 0.255, 0.016, black, bevel=0.004, rot=rot)
    cyl("Jack nut", (jx, by + 0.045, 0.70), 0.235, 0.060, nutm, bevel=0.012, n=6, rot=rot)
    cyl("Jack sleeve", (jx, by + 0.115, 0.70), 0.150, 0.085, black, bevel=0.012, rot=rot)
    cyl("Jack bore", (jx, by + 0.160, 0.70), 0.100, 0.004, nickel, bevel=0, rot=rot)

target = Vector((0, -0.05, H * 0.6))
bpy.ops.object.camera_add(location=target + Vector((0, -math.sin(TILT) * DIST, math.cos(TILT) * DIST)))
cam = bpy.context.object
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type = "PERSP"
cam.data.lens = LENS
cam.data.shift_x = SHX
cam.data.shift_y = SHY
sc.camera = cam
bpy.context.view_layer.update()


def pixel(pos):
    v = world_to_camera_view(sc, cam, Vector(pos))
    return [round(SW * v.x, 2), round(SH * (1 - v.y), 2)]


layout = {"knobs": {k: {n: pixel(p) for n, p in d.items()} for k, d in anchors.items()}}
layout["leds"] = {}
for name, (u, v) in G.LEDS.items():
    lx, ly = G.model_xy(u, v)
    layout["leds"][name] = dict(c=pixel((lx, ly, H)), ex=pixel((lx + 0.1, ly, H)), ey=pixel((lx, ly + 0.1, H)))
layout["footswitch"] = {}
for name, (fx, fy) in fsa.items():
    layout["footswitch"][name] = dict(c=pixel((fx, fy, H + 0.25)), top=pixel((fx, fy + 0.34, H + 0.43)), bottom=pixel((fx, fy - 0.37, H)),
                                      left=pixel((fx - 0.40, fy, H + 0.1)), right=pixel((fx + 0.40, fy, H + 0.1)))
corners = [pixel((sx * G.PED_W / 2, sy * G.PED_L / 2, z)) for sx in (-1, 1) for sy in (-1, 1) for z in (0, H)]
layout["box"] = [min(c[0] for c in corners), min(c[1] for c in corners), max(c[0] for c in corners), max(c[1] for c in corners)]
print("BOX", layout["box"])
if DRY:
    sys.exit(0)
if DESK:
    for o in sc.objects:
        if o.type == "MESH" and o is not desk_ob:
            o.hide_render = True
    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = "RGB"
    sc.render.filepath = str(CH / ("desk%s.png" % ("_draft" if DRAFT else "")))
else:
    (CH / "anchors.json").write_text(json.dumps(layout, indent=1) + "\n")
    sc.render.filepath = str(CH / ("plate_%s%s.png" % (PAGE, "_draft" if DRAFT else "")))
bpy.ops.render.render(write_still=True)
