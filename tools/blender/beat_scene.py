"""One beat of a short, built from the kit.

    blender -b -P tools/blender/beat_scene.py -- --object charger --frames 72 --start 1 --end 9

Every beat shares the room, the light rig and the camera move, so a short looks
like one piece of work. What changes is the object and what it does.
"""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402
from beat1_phone import box, cyl, mat  # noqa: E402


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o = {"out": "/tmp/beat", "frames": 72, "res": "2160x3840", "samples": 10,
         "start": 1, "end": 0, "object": "phone", "haze": 1, "build_only": 0,
         "arc0": -14, "arc1": 8, "look": 0, "shots": 0}
    for i in range(0, len(a), 2):
        k, v = a[i].lstrip("-"), a[i + 1]
        o[k.replace("-", "_")] = v if k in ("out", "res", "object") else int(v)
    return o


MATS = {}


def mats():
    if MATS:
        return MATS
    MATS.update({
        "plastic": mat("plastic", (0.022, 0.020, 0.018), rough=0.42, spec=0.5, coat=0.15),
        "key": mat("key", (0.06, 0.055, 0.05), rough=0.5),
        "metal": mat("metal", (0.65, 0.63, 0.6), rough=0.22, metal=1.0),
        "glass": mat("glass", (0.015, 0.018, 0.022), rough=0.05, spec=0.9, coat=1.0),
        "stone": kit.mat("stone", (0.16, 0.13, 0.10), rough=0.5),
        "accent": kit.mat("accent", (0.98, 0.72, 0.10), rough=0.35),
        "brass": kit.mat("brass", (0.72, 0.55, 0.22), rough=0.3, metal=1.0),
        "led": kit.mat("led", (0.05, 0.05, 0.05), rough=0.3,
                       emit=(1.0, 0.35, 0.15), emit_strength=6.0),
    })
    return MATS


def phone_parts():
    m = mats()
    box("body", (0.16, 0.075, 0.34), (0, 0, 0.24), m["plastic"], bevel_w=0.006)
    box("screen", (0.104, 0.006, 0.055), (0, -0.0385, 0.362), m["glass"], bevel_w=0.002)
    for r in range(4):
        for c in range(3):
            box(f"key_{r}_{c}", (0.030, 0.008, 0.016),
                (-0.045 + c * 0.045, -0.0395, 0.318 - r * 0.031), m["key"], bevel_w=0.002)
    box("key_call", (0.030, 0.008, 0.016), (-0.045, -0.0395, 0.190), m["accent"], bevel_w=0.002)
    box("key_end", (0.030, 0.008, 0.016), (0.045, -0.0395, 0.190), m["key"], bevel_w=0.002)
    cyl("antenna", 0.0075, 0.20, (0.066, 0.014, 0.50), m["metal"])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0085, location=(0.066, 0.014, 0.60))
    tip = bpy.context.object
    tip.name = "antenna_tip"
    tip.data.materials.append(m["metal"])
    bpy.ops.object.shade_smooth()
    box("earpiece", (0.09, 0.005, 0.008), (0, -0.0385, 0.397), m["key"], bevel_w=0.002)


def anim_drop(frames, height=0.20):
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
    rig = bpy.context.object
    rig.name = "rig"
    for ob in list(bpy.context.scene.objects):
        if ob.name in ("room", "floor", "haze", "shaft", "shaft_aim", "plinth",
                       "cam", "look_at", "rig", "fill", "kick") or ob.name.startswith("mote"):
            continue
        ob.parent = rig
        ob.matrix_parent_inverse = rig.matrix_world.inverted()
    drop = max(6, int(frames * 0.34))
    rig.location = (0, 0, height)
    rig.rotation_euler = (0, 0, math.radians(-7))
    rig.keyframe_insert("location", frame=1)
    rig.keyframe_insert("rotation_euler", frame=1)
    rig.location = (0, 0, 0)
    rig.rotation_euler = (0, 0, 0)
    rig.keyframe_insert("location", frame=drop)
    rig.keyframe_insert("rotation_euler", frame=drop)
    rig.location = (0, 0, 0.012)
    rig.keyframe_insert("location", frame=drop + 3)
    rig.location = (0, 0, 0)
    rig.keyframe_insert("location", frame=drop + 7)
    for fc in rig.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.easing = "EASE_OUT"


def build_phone(frames):
    phone_parts()
    anim_drop(frames)


def build_charger(frames):
    m = mats()
    box("base", (0.30, 0.22, 0.07), (0, 0, 0.035), m["plastic"], bevel_w=0.010)
    box("cradle", (0.18, 0.09, 0.05), (0, 0, 0.085), m["plastic"], bevel_w=0.008)
    cyl("socket", 0.022, 0.05, (0, -0.08, 0.055), m["brass"])
    phone_parts()
    anim_drop(frames, height=0.26)


def build_coins(frames):
    m = mats()
    for i in range(9):
        x = -0.10 + (i % 3) * 0.10
        y = -0.06 + (i // 3) * 0.09
        c = cyl(f"coin_{i}", 0.050, 0.014, (x, y, 0.077 + (i // 3) * 0.015), m["brass"])
        c.scale = (0, 0, 0)
        c.keyframe_insert("scale", frame=1)
        start = 6 + i * 5
        c.scale = (1, 1, 1)
        c.keyframe_insert("scale", frame=start)
        for fc in c.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.easing = "EASE_OUT"


def build_screen(frames):
    m = mats()
    phone_parts()
    # the display lights up a digit at a time
    for i in range(6):
        box(f"digit_{i}", (0.014, 0.004, 0.026),
            (-0.030 + i * 0.012, -0.0415, 0.362), m["led"], bevel_w=0.001)
    anim_drop(frames, height=0.10)


def build_cta(frames):
    m = mats()
    phone_parts()
    anim_drop(frames, height=0.16)
    cyl("ring", 0.13, 0.004, (0, 0, 0.006), m["accent"])
    bpy.context.object.scale = (0, 0, 1)
    bpy.context.object.keyframe_insert("scale", frame=1)
    bpy.context.object.scale = (1, 1, 1)
    bpy.context.object.keyframe_insert("scale", frame=frames)


def build_elevator(frames):
    """A car on a rail, a cable, and a brake that closes when the cable goes."""
    m = mats()
    # guide rail up the back
    cyl("rail", 0.012, 1.10, (0.10, 0.06, 0.55), m["metal"], verts=24)
    # the car
    box("car", (0.26, 0.20, 0.30), (0, 0, 0.42), m["plastic"], bevel_w=0.008)
    box("door", (0.16, 0.006, 0.22), (0, -0.101, 0.40), m["key"], bevel_w=0.003)
    box("roof", (0.27, 0.21, 0.012), (0, 0, 0.575), m["metal"], bevel_w=0.004)
    # the hoist cable, thin and bright
    cable = cyl("cable", 0.004, 0.55, (0, 0, 0.86), m["metal"], verts=16)
    # brake jaws either side of the rail
    for i, side in enumerate((-1, 1)):
        jaw = box(f"jaw_{i}", (0.02, 0.05, 0.07), (0.10 + side * 0.055, 0.06, 0.52),
                  m["brass"], bevel_w=0.003)
        jaw.keyframe_insert("location", frame=1)
        jaw.location = (0.10 + side * 0.024, 0.06, 0.52)
        jaw.keyframe_insert("location", frame=int(frames * 0.55))
        for fc in jaw.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.easing = "EASE_OUT"
    # the car drops a little, then stops dead
    drop = int(frames * 0.5)
    for name in ("car", "door", "roof"):
        ob = bpy.data.objects[name]
        ob.keyframe_insert("location", frame=1)
        ob.location.z -= 0.06
        ob.keyframe_insert("location", frame=drop)
        ob.location.z += 0.06
        ob.keyframe_insert("location", frame=drop + 2)
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
    cable.keyframe_insert("scale", frame=1)
    cable.scale = (1, 1, 1.06)
    cable.keyframe_insert("scale", frame=drop)


def build_hand(frames):
    """A finger with its pad ridges, lowered into water."""
    m = mats()
    skin = kit.mat("skin", (0.62, 0.44, 0.34), rough=0.55, spec=0.35)
    finger = cyl("finger", 0.030, 0.24, (0, 0, 0.30), skin, rot=(0, 0, 0), verts=48)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.030, location=(0, 0, 0.18))
    tip = bpy.context.object
    tip.name = "tip"
    tip.data.materials.append(skin)
    bpy.ops.object.shade_smooth()
    # the pad ridges appear as the finger takes water
    for i in range(4):
        bpy.ops.mesh.primitive_torus_add(location=(0, 0, 0.185 + i * 0.022),
                                         major_radius=0.030, minor_radius=0.004,
                                         major_segments=48, minor_segments=12)
        r = bpy.context.object
        r.name = f"ridge_{i}"
        r.data.materials.append(kit.mat(f"ridge_{i}", (0.55, 0.38, 0.29), rough=0.6))
        r.scale = (0, 0, 0)
        r.keyframe_insert("scale", frame=1)
        r.scale = (1, 1, 1)
        r.keyframe_insert("scale", frame=int(frames * (0.45 + 0.1 * i)))
        for fc in r.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.easing = "EASE_OUT"
    # water: a still surface the finger enters
    bpy.ops.mesh.primitive_plane_add(size=0.9, location=(0, 0, 0.10))
    water = bpy.context.object
    water.name = "water"
    wm = kit.mat("water", (0.05, 0.18, 0.24), rough=0.06, spec=0.9, coat=1.0)
    wm.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 0.6
    water.data.materials.append(wm)
    # the whole hand sinks a little over the beat
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
    rig = bpy.context.object
    rig.name = "rig"
    for ob in list(bpy.context.scene.objects):
        if ob.name in ("room", "floor", "haze", "shaft", "shaft_aim", "plinth",
                       "cam", "look_at", "rig", "fill", "kick", "water") or ob.name.startswith("mote"):
            continue
        ob.parent = rig
        ob.matrix_parent_inverse = rig.matrix_world.inverted()
    rig.location = (0, 0, 0.06)
    rig.keyframe_insert("location", frame=1)
    rig.location = (0, 0, -0.02)
    rig.keyframe_insert("location", frame=frames)
    for fc in rig.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.easing = "EASE_IN_OUT"


BUILDERS = {"phone": build_phone, "charger": build_charger, "coins": build_coins,
            "screen": build_screen, "cta": build_cta, "elevator": build_elevator,
            "hand": build_hand}


def main():
    cfg = args()
    kit.fresh()
    kit.room()
    if cfg["haze"]:
        kit.shaft(loc=(-1.35, -1.5, 2.5), target=(0, 0, 0.25), energy=1400,
                  angle=34, dust=14)
    else:
        kit.shaft(loc=(-1.35, -1.5, 2.5), target=(0, 0, 0.25), energy=900,
                  angle=40, dust=0)
    bpy.ops.object.light_add(type="AREA", location=(-0.9, -1.2, 0.55))
    fill = bpy.context.object
    fill.name = "fill"
    fill.data.energy = 55
    fill.data.size = 1.2
    fill.data.color = (0.72, 0.82, 1.0)
    fill.rotation_euler = (math.radians(72), 0, math.radians(-38))
    bpy.ops.object.light_add(type="POINT", location=(0.55, -0.5, 0.30))
    kick = bpy.context.object
    kick.name = "kick"
    kick.data.energy = 8
    kick.data.color = (1.0, 0.78, 0.5)
    kick.data.shadow_soft_size = 0.08

    box("plinth", (0.52, 0.40, 0.07), (0, 0, 0.035), mats()["stone"], bevel_w=0.008)
    BUILDERS.get(cfg["object"], build_phone)(cfg["frames"])
    kit.camera(radius=1.05, height=0.40, lens=62, fstop=2.2,
               look=(0, 0, 0.28 + 0.04 * int(cfg.get("look", 0))),
               arc=(cfg["arc0"], cfg["arc1"]), frames=cfg["frames"],
               shots=int(cfg.get("shots", 0)) or max(2, round(cfg["frames"] / 48)))
    sc = kit.render_setup(res=cfg["res"], samples=cfg["samples"])
    if cfg["build_only"]:
        print(f"[build] {cfg['object']} ok, {len(bpy.context.scene.objects)} objects")
        return
    os.makedirs(cfg["out"], exist_ok=True)
    sc.frame_start = int(cfg["start"])
    sc.frame_end = int(cfg["end"]) or cfg["frames"]
    sc.render.filepath = os.path.join(cfg["out"], "f_")
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(animation=True)
    print(f"[beat] {cfg['object']} frames {sc.frame_start}-{sc.frame_end} -> {cfg['out']}")


if __name__ == "__main__":
    main()
