"""Beat 1 of ST-18, modelled and lit in Blender, rendered headless.

    blender -b -P tools/blender/beat1_phone.py -- --out /tmp/frames --start 0 --end 8 --res 2160x3840 --samples 64

The point is depth: a brick phone with beveled body, inset keys, a metal
antenna, a glass screen, a warm key light, a rim light, a shadow on the
pedestal, depth of field, and a camera that pushes in over the beat.
"""
import math
import os
import sys

import bpy
from mathutils import Vector


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"out": "/tmp/frames", "start": 0, "end": 8, "res": "2160x3840",
           "samples": 24, "fps": 24, "seconds": 5.0, "bounces": 4}
    for i in range(0, len(a), 2):
        k = a[i].lstrip("-")
        v = a[i + 1]
        out[k] = v if k in ("res", "out", "border") else float(v)
    out["start"], out["end"] = int(out["start"]), int(out["end"])
    out["samples"], out["fps"] = int(out["samples"]), int(out["fps"])
    return out


def wipe():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, base, rough=0.4, metal=0.0, spec=0.5, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    return m


def bevel(obj, width, segments=3):
    m = obj.modifiers.new("bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(50)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()
    return obj


def box(name, size, loc, material, bevel_w=0.006, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    # primitive_cube_add(size=1) is a unit cube: its scale IS its dimension
    o.scale = (size[0], size[1], size[2])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if material:
        o.data.materials.append(material)
    if bevel_w:
        bevel(o, bevel_w)
    return o


def cyl(name, r, depth, loc, material, rot=(0, 0, 0), verts=48):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc,
                                        rotation=rot, vertices=verts)
    o = bpy.context.object
    o.name = name
    if material:
        o.data.materials.append(material)
    bevel(o, r * 0.25, 2)
    return o


def build(cfg):
    wipe()
    plastic = mat("plastic", (0.020, 0.018, 0.016), rough=0.44, spec=0.45, coat=0.15)
    # micro texture: a fine bump so the plastic is moulded, not a CG slab
    nt = plastic.node_tree
    tex = nt.nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 420.0
    tex.inputs["Detail"].default_value = 6.0
    tex.inputs["Roughness"].default_value = 0.65
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.0015
    nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    key_mat = mat("key", (0.055, 0.050, 0.045), rough=0.50)
    metal = mat("metal", (0.62, 0.60, 0.58), rough=0.22, metal=1.0)
    metal.node_tree.nodes["Principled BSDF"].inputs["Anisotropic"].default_value = 0.7
    glass = mat("glass", (0.015, 0.018, 0.022), rough=0.05, spec=0.9, coat=1.0)
    # a real reflection with a little smudge on it, not a mirror
    gnt = glass.node_tree
    gn = gnt.nodes.new("ShaderNodeTexNoise")
    gn.inputs["Scale"].default_value = 60.0
    gn.inputs["Detail"].default_value = 3.0
    gmap = gnt.nodes.new("ShaderNodeMapRange")
    gmap.inputs["To Min"].default_value = 0.02
    gmap.inputs["To Max"].default_value = 0.09
    gnt.links.new(gn.outputs["Fac"], gmap.inputs["Value"])
    gnt.links.new(gmap.outputs["Result"], gnt.nodes["Principled BSDF"].inputs["Roughness"])
    cream = mat("cream", (0.72, 0.63, 0.48), rough=0.65)
    accent = mat("accent", (0.98, 0.72, 0.10), rough=0.4)

    # the ground the object sits on, so it casts a shadow
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, -0.001))
    floor = bpy.context.object
    floor.name = "floor"
    floor.data.materials.append(cream)
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 1.4, 1.6),
                                     rotation=(math.radians(78), 0, 0))
    back = bpy.context.object
    back.name = "backdrop"
    back.data.materials.append(cream)

    # a low plinth: the phone rests on something instead of floating
    box("plinth", (0.52, 0.40, 0.07), (0, 0, 0.035), cream, bevel_w=0.010)

    # the phone stands up: a brick, 16 cm wide, 34 cm tall, beveled, keys on
    # the front face, antenna up the right shoulder
    body = box("body", (0.16, 0.075, 0.34), (0, 0, 0.24), plastic, bevel_w=0.006)
    box("screen", (0.104, 0.006, 0.055), (0, -0.0385, 0.362), glass, bevel_w=0.002)
    for r in range(4):
        for c in range(3):
            box(f"key_{r}_{c}", (0.030, 0.008, 0.016),
                (-0.045 + c * 0.045, -0.0395, 0.318 - r * 0.031), key_mat,
                bevel_w=0.003)
    box("key_call", (0.030, 0.008, 0.016), (-0.045, -0.0395, 0.190), accent, bevel_w=0.002)
    box("key_end", (0.030, 0.008, 0.016), (0.045, -0.0395, 0.190), key_mat, bevel_w=0.002)
    cyl("antenna", 0.0075, 0.20, (0.066, 0.014, 0.50), metal)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0085, location=(0.066, 0.014, 0.60))
    tip = bpy.context.object
    tip.name = "antenna_tip"
    tip.data.materials.append(metal)
    bpy.ops.object.shade_smooth()
    box("earpiece", (0.09, 0.005, 0.008), (0, -0.0385, 0.397), key_mat, bevel_w=0.002)

    # lights: warm key, cool rim, soft fill
    bpy.ops.object.light_add(type="AREA", location=(-0.9, -1.1, 1.35))
    key = bpy.context.object
    key.name = "key"
    key.data.energy = 65
    key.data.size = 1.1
    key.data.color = (1.0, 0.86, 0.66)
    key.rotation_euler = (math.radians(52), 0, math.radians(-38))

    bpy.ops.object.light_add(type="AREA", location=(1.2, 0.7, 0.9))
    rim = bpy.context.object
    rim.name = "rim"
    rim.data.energy = 55
    rim.data.size = 0.7
    rim.data.color = (0.72, 0.82, 1.0)
    rim.rotation_euler = (math.radians(70), 0, math.radians(140))

    bpy.ops.object.light_add(type="AREA", location=(0.4, -1.6, 0.5))
    fill = bpy.context.object
    fill.name = "fill"
    fill.data.energy = 16
    fill.data.size = 1.6
    fill.data.color = (1.0, 0.95, 0.88)
    fill.rotation_euler = (math.radians(80), 0, math.radians(12))

    # a second practical low and warm, so the object is not lit from one side
    bpy.ops.object.light_add(type="POINT", location=(-0.55, 0.35, 0.12))
    prac = bpy.context.object
    prac.name = "practical"
    prac.data.energy = 12
    prac.data.color = (1.0, 0.72, 0.42)
    prac.data.shadow_soft_size = 0.09

    # contact darkening: a soft dark disc where the phone meets the plinth
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=0.13, location=(0, 0, 0.0715))
    disc = bpy.context.object
    disc.name = "contact"
    cm = mat("contact", (0.30, 0.24, 0.17), rough=0.8)
    cm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.25, 0.19, 0.13, 1)
    disc.data.materials.append(cm)

    # world: a soft warm room, not black
    w = bpy.data.worlds.new("world")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.48, 0.37, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.06

    # camera: a slow push in, focused on the front of the phone
    bpy.ops.object.camera_add(location=(0.0, -0.72, 0.24))
    cam = bpy.context.object
    cam.name = "cam"
    pull = float(cfg.get("cam", 1.0))
    cam.data.lens = 55
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 0.72 * pull
    cam.data.dof.aperture_fstop = 2.8
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.scene.camera = cam

    seconds = float(cfg["seconds"])
    frames = int(round(seconds * cfg["fps"]))
    cam.location = (0.0, -0.78 * pull, 0.245 + (pull - 1.0) * 0.10)
    cam.keyframe_insert("location", frame=1)
    cam.location = (0.0, -0.62 * pull, 0.235 + (pull - 1.0) * 0.10)
    cam.keyframe_insert("location", frame=frames)
    # shallow focus that racks off the front face as the camera comes in
    cam.data.dof.focus_distance = 0.72 * pull
    cam.data.dof.keyframe_insert("focus_distance", frame=1)
    cam.data.dof.focus_distance = 0.80 * pull
    cam.data.dof.keyframe_insert("focus_distance", frame=frames)
    for fc in cam.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.easing = "EASE_IN_OUT"

    # a slow turntable so the bevels and the keys read as volume
    body.parent = None
    for ob in bpy.context.scene.objects:
        if ob.name not in ("floor", "backdrop", "plinth", "key", "rim", "fill", "cam"):
            ob.rotation_euler[2] = math.radians(-6)
            ob.keyframe_insert("rotation_euler", index=2, frame=1)
            ob.rotation_euler[2] = math.radians(6)
            ob.keyframe_insert("rotation_euler", index=2, frame=frames)

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = cfg["samples"]
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.max_bounces = int(cfg.get("bounces", 4))
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 3
    sc.cycles.transmission_bounces = 4
    sc.cycles.use_fast_gi = True
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = [int(x) for x in cfg["res"].split("x")]
    sc.render.resolution_percentage = 100
    sc.render.fps = cfg["fps"]
    sc.render.film_transparent = False
    # optional border: render a region at full pixel scale, for a 1:1 detail check
    if cfg.get("border"):
        x0, x1, y0, y1 = [float(v) for v in str(cfg["border"]).split(",")]
        sc.render.use_border = True
        sc.render.use_crop_to_border = True
        sc.render.border_min_x, sc.render.border_max_x = x0, x1
        sc.render.border_min_y, sc.render.border_max_y = y0, y1
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    return sc, frames


def main():
    cfg = args()
    sc, frames = build(cfg)
    os.makedirs(cfg["out"], exist_ok=True)
    sc.frame_start, sc.frame_end = 1, frames
    sc.render.filepath = os.path.join(cfg["out"], "f_")
    sc.render.image_settings.file_format = "PNG"
    if cfg["end"] > cfg["start"]:
        sc.frame_start = int(cfg["start"]) + 1
        sc.frame_end = int(cfg["end"])
    bpy.ops.render.render(animation=True)
    print(f"[blender] frames {sc.frame_start}-{sc.frame_end} -> {cfg['out']}")


if __name__ == "__main__":
    main()
