"""The beat kit: a dark 3D room with a shaft of light, a camera rig that
orbits, and the shared materials. Every beat imports this so the shorts look
like one body of work instead of separate experiments.
"""
import math

import bpy


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, base, rough=0.4, metal=0.0, spec=0.5, coat=0.0, emit=None,
        emit_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1.0)
        b.inputs["Emission Strength"].default_value = emit_strength
    return m


def room(size=(6.0, 6.0, 3.2), wall=(0.035, 0.040, 0.048), floor_rough=0.55):
    """A dark box the light can live in, so the frame has depth behind the
    subject instead of a flat backdrop."""
    m = mat("room", wall, rough=0.8)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, size[2] / 2))
    box = bpy.context.object
    box.name = "room"
    box.scale = size
    box.data.materials.append(m)
    bpy.context.view_layer.objects.active = box
    # inward facing, so we are inside the room
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.flip_normals()
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0.001))
    fl = bpy.context.object
    fl.name = "floor"
    fl.data.materials.append(mat("floor", (0.09, 0.075, 0.06), rough=floor_rough))
    return box


def shaft(loc=(-1.2, -1.6, 2.6), target=(0, 0, 0.2), energy=900, angle=32,
          color=(1.0, 0.82, 0.58), dust=60, spread=1.5):
    """One warm spot from above plus a volume box, which is what puts the
    visible beam and the haze in the air."""
    bpy.ops.object.light_add(type="SPOT", location=loc)
    sp = bpy.context.object
    sp.name = "shaft"
    sp.data.energy = energy
    sp.data.spot_size = math.radians(angle)
    sp.data.spot_blend = 0.45
    sp.data.color = color
    # aim with a constraint instead of hand-rolled angles: the beam has to
    # actually land on the subject or the frame comes out black
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=target)
    aim = bpy.context.object
    aim.name = "shaft_aim"
    con = sp.constraints.new("TRACK_TO")
    con.target = aim
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"

    vm = bpy.data.materials.new("haze")
    vm.use_nodes = True
    nt = vm.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Density"].default_value = 0.012
    vol.inputs["Anisotropy"].default_value = 0.35
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.6))
    box = bpy.context.object
    box.name = "haze"
    box.scale = (spread * 2, spread * 2, 3.2)
    box.data.materials.append(vm)

    motes = []
    for i in range(dust):
        a = i * 2.399
        r = 0.18 + 0.55 * ((i * 37) % 100) / 100.0
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.004 + 0.004 * ((i * 53) % 7) / 7,
                                             location=(math.cos(a) * r,
                                                       math.sin(a) * r,
                                                       0.15 + 0.85 * ((i * 71) % 100) / 100))
        mo = bpy.context.object
        mo.name = f"mote_{i}"
        mo.data.materials.append(mat(f"mote_{i}", (1, 0.9, 0.75), rough=0.5,
                                     emit=(1.0, 0.86, 0.62), emit_strength=2.2))
        motes.append(mo)
    return sp, motes


def camera(radius=0.95, height=0.34, lens=70, fstop=2.4, look=(0, 0, 0.26),
           arc=(-10, 10), frames=72, ease=True, shots=1, lens_step=6):
    """Orbit rig: the camera travels an arc around the subject and always
    looks at it, so the object is never static in frame."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=look)
    tgt = bpy.context.object
    tgt.name = "look_at"
    bpy.ops.object.camera_add(location=(0, -radius, height))
    cam = bpy.context.object
    cam.name = "cam"
    cam.data.lens = lens
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = tgt
    cam.data.dof.aperture_fstop = fstop
    bpy.context.scene.camera = cam
    con = cam.constraints.new("TRACK_TO")
    con.target = tgt
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    shots = max(1, int(shots))
    span = (arc[1] - arc[0])
    per = frames / shots
    for sh in range(shots):
        a0 = arc[0] + span * sh / shots
        a1 = arc[0] + span * (sh + 1) / shots
        f0 = int(sh * per) + 1
        f1 = int((sh + 1) * per) if sh + 1 < shots else frames
        # each shot gets its own lens, so a cut also changes the framing
        cam.data.lens = lens + lens_step * (sh % 2) * (1 if sh else 0)
        for f, ang in ((f0, a0), (f1, a1)):
            a = math.radians(ang)
            cam.location = (math.sin(a) * radius, -math.cos(a) * radius, height)
            cam.keyframe_insert("location", frame=f)
        for fc in cam.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                # a hard cut at the start of every shot after the first
                kp.interpolation = "CONSTANT" if kp.co[0] == f0 and sh else "BEZIER"
                if kp.interpolation == "BEZIER" and ease:
                    kp.easing = "EASE_IN_OUT"
    return cam, tgt


def render_setup(res="1080x1920", samples=24, bounces=4, fps=24,
                 look="AgX - Punchy"):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.max_bounces = bounces
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 3
    sc.cycles.transmission_bounces = 4
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = [int(v) for v in res.split("x")]
    sc.render.resolution_percentage = 100
    sc.render.fps = fps
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = look
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.025, 0.035, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.4
    return sc
