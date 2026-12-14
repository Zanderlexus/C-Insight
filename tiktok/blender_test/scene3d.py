"""3D test: Finn and his runaway shadow, rendered with Blender (bpy) + Cycles on CPU.

The visible Finn casts no shadow; an invisible copy of him (the "puppet") casts the shadow on the wall and
does its own thing. Run:  python3 scene3d.py [--still N] [--frames A B]  -> frames/####.png
"""
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "frames")
FPS, FRAMES = 30, 150
RES = (720, 1280)
SAMPLES = 16

FINN = dict(skin=(0.88, 0.62, 0.45), shirt=(0.05, 0.42, 0.78), pants=(0.06, 0.06, 0.12), hair=(0.92, 0.70, 0.15),
            shoes=(0.05, 0.05, 0.05))


def srgb(c):
    return tuple(x ** 2.2 if x > 0.04 else x / 12.92 for x in c)


def mat(name, col, rough=0.4, coat=0.3, emit=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*srgb(col), 1)
    b.inputs["Roughness"].default_value = rough
    if "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*srgb(col), 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def box(name, size, loc, material, parent=None, bevel=0.08, seg=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        m = o.modifiers.new("bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, seg, "NONE"
        bpy.ops.object.shade_smooth()
    o.data.materials.append(material)
    if parent:
        bpy.context.view_layer.update()
        o.parent = parent
        o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o


def ball(name, r, loc, material, parent=None, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=24, ring_count=12)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material)
    if parent:
        bpy.context.view_layer.update()
        o.parent = parent
        o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o


def empty(name, loc, parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    if parent:
        bpy.context.view_layer.update()
        o.parent = parent
        o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o


def make_char(tag, col, x=0.0, face=True):
    """Blocky character ~2.1 units tall. Returns dict of pivots for animation."""
    M = {k: mat(f"{tag}_{k}", c, rough=0.45 if k != "hair" else 0.35) for k, c in col.items()}
    root = empty(f"{tag}_root", (x, 0, 0))
    parts = []
    for side in (-1, 1):
        leg = empty(f"{tag}_leg{side}", (x + side * 0.17, 0, 0.78), root)
        parts.append(box(f"{tag}_legm{side}", (0.3, 0.32, 0.7), (x + side * 0.17, 0, 0.42), M["pants"], leg, 0.06))
        parts.append(box(f"{tag}_shoe{side}", (0.32, 0.4, 0.14), (x + side * 0.17, -0.03, 0.07), M["shoes"], leg, 0.05))
    torso = empty(f"{tag}_torso", (x, 0, 0.78), root)
    parts.append(box(f"{tag}_body", (0.72, 0.42, 0.78), (x, 0, 1.17), M["shirt"], torso, 0.09))
    arms = {}
    for side in (-1, 1):
        sh = empty(f"{tag}_sh{side}", (x + side * 0.49, 0, 1.48), torso)
        parts.append(box(f"{tag}_arm{side}", (0.24, 0.26, 0.6), (x + side * 0.49, 0, 1.2), M["shirt"], sh, 0.07))
        parts.append(box(f"{tag}_hand{side}", (0.22, 0.24, 0.18), (x + side * 0.49, 0, 0.86), M["skin"], sh, 0.07))
        arms[side] = sh
    head = empty(f"{tag}_head", (x, 0, 1.58), torso)
    parts.append(box(f"{tag}_headm", (0.78, 0.72, 0.72), (x, 0, 1.95), M["skin"], head, 0.16, 5))
    parts.append(box(f"{tag}_hairc", (0.84, 0.78, 0.2), (x, 0.01, 2.32), M["hair"], head, 0.08))
    for k in range(6):  # spiky hair
        bpy.ops.mesh.primitive_cone_add(radius1=0.13, depth=0.4, location=(x - 0.33 + k * 0.13, 0.05, 2.52))
        c = bpy.context.object
        c.rotation_euler = (0, (k - 2.5) * 0.12, 0)
        c.data.materials.append(M["hair"])
        bpy.ops.object.shade_smooth()
        bpy.context.view_layer.update()
        c.parent = head
        c.matrix_parent_inverse = head.matrix_world.inverted()
        parts.append(c)
    mouth = None
    if face:
        white, black = mat("eye_white", (1, 1, 1), 0.2), mat("eye_black", (0.02, 0.02, 0.03), 0.15, 0.6)
        for side in (-1, 1):
            ex = x + side * 0.17
            parts.append(ball(f"{tag}_eye{side}", 0.11, (ex, -0.35, 2.0), white, head, (1, 0.4, 1.15)))
            parts.append(ball(f"{tag}_pup{side}", 0.07, (ex, -0.39, 1.99), black, head, (1, 0.4, 1.15)))
            parts.append(ball(f"{tag}_hl{side}", 0.025, (ex - 0.03, -0.42, 2.03), white, head))
            parts.append(box(f"{tag}_brow{side}", (0.17, 0.04, 0.04), (ex, -0.37, 2.19), black, head, 0.015, 2))
            parts.append(ball(f"{tag}_blush{side}", 0.07, (x + side * 0.27, -0.36, 1.86),
                              mat("blush", (1, 0.5, 0.5), 0.5, 0), head, (1, 0.2, 0.6)))
        mouth = ball(f"{tag}_mouth", 0.08, (x, -0.36, 1.78), mat("mouth", (0.45, 0.08, 0.12), 0.4), head, (1.2, 0.3, 0.45))
        parts.append(mouth)
        parts.append(ball(f"{tag}_nose", 0.05, (x, -0.38, 1.9), M["skin"], head, (1, 0.6, 0.8)))
    return dict(root=root, torso=torso, head=head, arms=arms, mouth=mouth, parts=parts)


def key(o, path, frame, val):
    setattr(o, path, val)
    o.keyframe_insert(data_path=path, frame=frame)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.render.use_persistent_data = True
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, FRAMES
    sc.view_settings.view_transform = "Standard"
    looks = [i.identifier for i in sc.view_settings.bl_rna.properties["look"].enum_items]
    sc.view_settings.look = next((l for l in looks if "Punchy" in l), "None")
    sc.view_settings.exposure = -0.35

    world = bpy.data.worlds.new("sky")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (*srgb((0.62, 0.8, 1.0)), 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9

    # set: sidewalk, street, pastel house wall with window + door, bushes
    box("ground", (30, 30, 0.2), (0, 0, -0.1), mat("ground", (0.55, 0.55, 0.58), 0.8, 0), bevel=0)
    box("street", (30, 6, 0.21), (0, -6.5, -0.1), mat("street", (0.18, 0.18, 0.2), 0.7, 0), bevel=0)
    box("wall", (9, 0.4, 6), (0, 1.8, 3), mat("wall", (0.98, 0.72, 0.78), 0.6, 0.1), bevel=0.05)
    box("trim", (9.2, 0.5, 0.3), (0, 1.75, 0.15), mat("trim", (0.95, 0.95, 0.97), 0.4), bevel=0.05)
    box("window", (1.3, 0.1, 1.5), (-2.4, 1.58, 3.2), mat("glass", (0.7, 0.85, 0.95), 0.05, 0.8), bevel=0.04)
    box("wframe", (1.5, 0.12, 1.7), (-2.4, 1.6, 3.2), mat("trim", (0.95, 0.95, 0.97)), bevel=0.04)
    box("door", (1.1, 0.12, 2.2), (3.0, 1.58, 1.1), mat("door", (0.35, 0.6, 0.9), 0.35, 0.4), bevel=0.05)
    for bx in (-3.6, 4.2):
        ball(f"bush{bx}", 0.6, (bx, 1.1, 0.5), mat("bush", (0.25, 0.65, 0.3), 0.6, 0.1), scale=(1.3, 0.8, 0.9))

    finn = make_char("finn", FINN, 0.0, face=True)
    pup = make_char("pup", FINN, 0.0, face=False)
    for p in finn["parts"]:
        p.visible_shadow = False                       # the real Finn casts no shadow...
    for p in pup["parts"]:
        p.visible_camera = False                       # ...his shadow comes from the invisible puppet
        p.visible_diffuse = p.visible_glossy = p.visible_transmission = False

    # sun from the front-left, low: shadow lands big on the wall behind, offset to the right
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 10))
    sun = bpy.context.object
    sun.data.energy = 4.0
    sun.data.angle = math.radians(2.5)
    sun.data.color = (1.0, 0.95, 0.85)
    sun.rotation_euler = (math.radians(68), 0, math.radians(-28))
    bpy.ops.object.light_add(type="AREA", location=(2.5, -5, 4))  # soft fill
    fill = bpy.context.object
    fill.data.energy = 300
    fill.data.size = 5
    fill.data.color = (0.85, 0.9, 1.0)
    fill.rotation_euler = (math.radians(55), 0, math.radians(25))
    fill.visible_shadow = False

    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 40
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 2.8
    cam = bpy.data.objects.new("cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    target = empty("target", (0.9, 0.8, 1.6))
    cam_data.dof.focus_object = target
    tc = cam.constraints.new("TRACK_TO")
    tc.target = target
    key(cam, "location", 1, (-0.6, -8.2, 1.5))
    key(cam, "location", FRAMES, (-0.2, -6.4, 1.6))

    animate(finn, pup)
    return sc


def animate(finn, pup):
    T = lambda s: int(1 + s * FPS)                     # noqa: E731
    # idle breathing for both
    for f in range(1, FRAMES + 1, 6):
        b = 0.02 * math.sin(f / FPS * 4)
        key(finn["torso"], "location", f, (0, 0, 0.78 + b))
    # Finn: still, then turns his head to look at the shadow, mouth goes "o"
    key(finn["head"], "rotation_euler", T(0), (0, 0, 0))
    key(finn["head"], "rotation_euler", T(2.6), (0, 0, 0))
    key(finn["head"], "rotation_euler", T(3.1), (0, 0, math.radians(55)))
    key(finn["head"], "rotation_euler", T(4.2), (0, 0, math.radians(55)))
    key(finn["head"], "rotation_euler", T(4.5), (0, 0, 0))                     # double take
    key(finn["head"], "rotation_euler", T(4.9), (0, 0, math.radians(60)))
    key(finn["head"], "rotation_euler", T(6), (0, 0, math.radians(60)))
    m = finn["mouth"]
    key(m, "scale", T(0), (1.2, 0.3, 0.45))
    key(m, "scale", T(3.0), (1.2, 0.3, 0.45))
    key(m, "scale", T(3.2), (0.8, 0.3, 1.1))
    for side in (-1, 1):
        key(finn["arms"][side], "rotation_euler", T(0), (0, 0, 0))
        key(finn["arms"][side], "rotation_euler", T(3.2), (0, 0, 0))
        key(finn["arms"][side], "rotation_euler", T(3.5), (0, -side * math.radians(12), 0))
    # shadow puppet: matches Finn at first, then waves, then dances on its own
    key(pup["root"], "location", T(0), (0, 0.45, 0))
    key(pup["root"], "location", T(1.6), (0, 0.45, 0))
    key(pup["root"], "location", T(2.4), (0.9, 0.45, 0))                           # steps away
    for side in (-1, 1):
        key(pup["arms"][side], "rotation_euler", T(0), (0, 0, 0))
        key(pup["arms"][side], "rotation_euler", T(2.2), (0, 0, 0))
    for f in range(T(2.4), FRAMES + 1, 3):
        t = (f - 1) / FPS
        wave = math.sin(t * 9)
        key(pup["arms"][1], "rotation_euler", f, (0, -math.radians(150 + 20 * wave), 0))
        if t > 3.6:
            key(pup["arms"][-1], "rotation_euler", f, (0, math.radians(150 + 20 * wave), 0))
            key(pup["torso"], "rotation_euler", f, (0, math.radians(10 * math.sin(t * 6)), 0))
            key(pup["root"], "location", f, (0.9 + 0.25 * math.sin(t * 3), 0.45, abs(math.sin(t * 6)) * 0.15))
        else:
            key(pup["arms"][-1], "rotation_euler", f, (0, 0, 0))


def main():
    sc = build()
    os.makedirs(OUT, exist_ok=True)
    if "--still" in sys.argv:
        for f in map(int, sys.argv[sys.argv.index("--still") + 1:]):
            sc.frame_set(f)
            sc.render.filepath = os.path.join(OUT, f"still_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
        return
    a, b = 1, FRAMES
    if "--frames" in sys.argv:
        i = sys.argv.index("--frames")
        a, b = int(sys.argv[i + 1]), int(sys.argv[i + 2])
    sc.frame_start, sc.frame_end = a, b
    sc.render.filepath = os.path.join(OUT, "####")
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
