"""ST-18 beat 1, motion first: the phone drops onto the plinth in a dark room
while the camera orbits and the dust drifts through the beam.

    blender -b -P tools/blender/beat18_hook.py -- --out /tmp/b18 --frames 60 --res 1080x1920 --samples 18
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
    o = {"out": "/tmp/b18", "frames": 60, "res": "1080x1920", "samples": 18,
         "start": 1, "end": 0}
    for i in range(0, len(a), 2):
        k, v = a[i].lstrip("-"), a[i + 1]
        o[k] = v if k in ("out", "res") else int(v)
    return o


def build(cfg):
    kit.fresh()
    kit.room()
    kit.shaft(loc=(-1.35, -1.5, 2.5), target=(0, 0, 0.25), energy=1400,
              angle=34, dust=14)
    bpy.ops.object.light_add(type="AREA", location=(-0.9, -1.2, 0.55))
    fill = bpy.context.object
    fill.name = "fill"
    fill.data.energy = 60
    fill.data.size = 1.2
    fill.data.color = (0.72, 0.82, 1.0)
    fill.rotation_euler = (math.radians(72), 0, math.radians(-38))
    bpy.ops.object.light_add(type="POINT", location=(0.55, -0.5, 0.30))
    kick = bpy.context.object
    kick.name = "kick"
    kick.data.energy = 8
    kick.data.color = (1.0, 0.78, 0.5)
    kick.data.shadow_soft_size = 0.08

    plastic = mat("plastic", (0.022, 0.020, 0.018), rough=0.42, spec=0.5, coat=0.15)
    key_mat = mat("key", (0.06, 0.055, 0.05), rough=0.5)
    metal = mat("metal", (0.65, 0.63, 0.6), rough=0.22, metal=1.0)
    glass = mat("glass", (0.015, 0.018, 0.022), rough=0.05, spec=0.9, coat=1.0)
    stone = kit.mat("stone", (0.16, 0.13, 0.10), rough=0.5)

    plinth = box("plinth", (0.52, 0.40, 0.07), (0, 0, 0.035), stone, bevel_w=0.008)
    body = box("body", (0.16, 0.075, 0.34), (0, 0, 0.24), plastic, bevel_w=0.006)
    box("screen", (0.104, 0.006, 0.055), (0, -0.0385, 0.362), glass, bevel_w=0.002)
    for r in range(4):
        for c in range(3):
            box(f"key_{r}_{c}", (0.030, 0.008, 0.016),
                (-0.045 + c * 0.045, -0.0395, 0.318 - r * 0.031), key_mat, bevel_w=0.002)
    box("key_call", (0.030, 0.008, 0.016), (-0.045, -0.0395, 0.190),
        kit.mat("accent", (0.98, 0.72, 0.10), rough=0.35), bevel_w=0.002)
    box("key_end", (0.030, 0.008, 0.016), (0.045, -0.0395, 0.190), key_mat, bevel_w=0.002)
    cyl("antenna", 0.0075, 0.20, (0.066, 0.014, 0.50), metal)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0085, location=(0.066, 0.014, 0.60))
    tip = bpy.context.object
    tip.name = "antenna_tip"
    tip.data.materials.append(metal)
    bpy.ops.object.shade_smooth()
    box("earpiece", (0.09, 0.005, 0.008), (0, -0.0385, 0.397), key_mat, bevel_w=0.002)

    # rig: everything above the plinth drops in together
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
    rig = bpy.context.object
    rig.name = "rig"
    for ob in bpy.context.scene.objects:
        if ob.name in ("room", "floor", "haze", "shaft", "plinth", "cam",
                       "look_at", "rig") or ob.name.startswith("mote"):
            continue
        ob.parent = rig
        ob.matrix_parent_inverse = rig.matrix_world.inverted()
    frames = cfg["frames"]
    drop = max(6, int(frames * 0.34))
    rig.location = (0, 0, 0.20)
    rig.rotation_euler = (0, 0, math.radians(-7))
    rig.keyframe_insert("location", frame=1)
    rig.keyframe_insert("rotation_euler", frame=1)
    rig.location = (0, 0, 0)
    rig.rotation_euler = (0, 0, 0)
    rig.keyframe_insert("location", frame=drop)
    rig.keyframe_insert("rotation_euler", frame=drop)
    # a small settle so the landing reads as weight, not a snap
    rig.location = (0, 0, 0.012)
    rig.keyframe_insert("location", frame=drop + 3)
    rig.location = (0, 0, 0)
    rig.keyframe_insert("location", frame=drop + 7)
    for fc in rig.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.easing = "EASE_OUT"

    # dust drifts upward slowly across the whole beat
    for ob in bpy.context.scene.objects:
        if not ob.name.startswith("mote"):
            continue
        z = ob.location.z
        ob.location.z = z - 0.12
        ob.keyframe_insert("location", frame=1)
        ob.location.z = z + 0.12
        ob.keyframe_insert("location", frame=frames)
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

    kit.camera(radius=1.05, height=0.40, lens=62, fstop=2.2, look=(0, 0, 0.30),
               arc=(-14, 8), frames=frames)
    sc = kit.render_setup(res=cfg["res"], samples=cfg["samples"])
    return sc, frames


def main():
    cfg = args()
    sc, frames = build(cfg)
    os.makedirs(cfg["out"], exist_ok=True)
    # a runner renders one range; end=0 means "to the last frame"
    sc.frame_start = int(cfg.get("start", 1))
    sc.frame_end = int(cfg.get("end", 0)) or frames
    sc.render.filepath = os.path.join(cfg["out"], "f_")
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(animation=True)
    print(f"[beat] {frames} frames -> {cfg['out']}")


if __name__ == "__main__":
    main()
