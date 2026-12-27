"""The story's pictures, built and rendered in Blender (pictures.py runs this and does the grading):

    blender -b --factory-startup -P tools/story/scenes.py -- <assets dir> <out dir> <width> <samples> <name> ...

Everything is made here from code (the forest, the road, the people, the cars, the rooms) but for a few CC0 models and
panoramas of Poly Haven in <assets dir>/<name>/ (client/acr_daily/story/CREDITS.txt). Metres; the road runs along +y.
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

ARGS = sys.argv[sys.argv.index('--') + 1:]
ASSETS, OUT, WIDTH, SAMPLES, NAMES = ARGS[0], ARGS[1], int(ARGS[2]), int(ARGS[3]), ARGS[4:]
ASPECT = 850 / 1840
S = None


# ---------------------------------------------------------------------- the workshop
def fresh():
    global S
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S = bpy.context.scene
    S.render.engine = 'BLENDER_EEVEE'
    S.render.resolution_x, S.render.resolution_y = WIDTH, round(WIDTH * ASPECT)
    S.eevee.taa_render_samples = SAMPLES
    for k, v in (('volumetric_tile_size', '4'), ('volumetric_samples', 96), ('use_volumetric_shadows', True), ('volumetric_shadow_samples', 24),
                 ('volumetric_start', 0.3), ('volumetric_end', 90.0), ('use_shadows', True), ('use_raytracing', False)):
        if hasattr(S.eevee, k):
            setattr(S.eevee, k, v)
    S.view_settings.view_transform = 'AgX'
    S.view_settings.look = 'None'
    w = bpy.data.worlds.new('w')
    S.world = w
    w.use_nodes = True
    sky((0.004, 0.006, 0.010), 1.0)


def sky(colour, strength):
    bg = next(n for n in S.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (*colour, 1)
    bg.inputs[1].default_value = strength


def panorama(name, turn, strength):
    """A Poly Haven panorama all round, turned by degrees."""
    t = S.world.node_tree
    bg = next(n for n in t.nodes if n.type == 'BACKGROUND')
    e = t.nodes.new('ShaderNodeTexEnvironment')
    e.image = bpy.data.images.load(os.path.join(ASSETS, name, name + '.hdr'))
    m, c = t.nodes.new('ShaderNodeMapping'), t.nodes.new('ShaderNodeTexCoord')
    m.inputs['Rotation'].default_value = (0, 0, math.radians(turn))
    t.links.new(c.outputs['Generated'], m.inputs['Vector'])
    t.links.new(m.outputs['Vector'], e.inputs['Vector'])
    t.links.new(e.outputs['Color'], bg.inputs[0])
    bg.inputs[1].default_value = strength


_mats = {}


def mat(name, colour=(0.5, 0.5, 0.5), rough=0.85, glow=0.0, metal=0.0, noise=0.0, scale=6.0, bump=0.0, image=None):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*colour, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if glow:
        b.inputs['Emission Color'].default_value = (*colour, 1)
        b.inputs['Emission Strength'].default_value = glow
    if noise or bump:
        c = t.nodes.new('ShaderNodeTexCoord')
        n = t.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = scale, 8
        t.links.new(c.outputs['Object'], n.inputs['Vector'])
        if noise:
            r = t.nodes.new('ShaderNodeMapRange')
            r.inputs[1].default_value, r.inputs[2].default_value = 0.3, 0.7
            r.inputs[3].default_value, r.inputs[4].default_value = 1 - noise, 1 + noise
            x = t.nodes.new('ShaderNodeVectorMath')
            x.operation = 'SCALE'
            x.inputs[0].default_value = colour
            t.links.new(n.outputs[0], r.inputs[0])
            t.links.new(r.outputs[0], x.inputs['Scale'])
            t.links.new(x.outputs[0], b.inputs['Base Color'])
        if bump:
            u = t.nodes.new('ShaderNodeBump')
            u.inputs['Strength'].default_value = bump
            u.inputs['Distance'].default_value = 0.05
            t.links.new(n.outputs[0], u.inputs['Height'])
            t.links.new(u.outputs[0], b.inputs['Normal'])
    if image:
        i = t.nodes.new('ShaderNodeTexImage')
        i.image = bpy.data.images.load(image)
        t.links.new(i.outputs[0], b.inputs['Base Color'])
    return m


def put(name, verts, faces, m, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.materials.append(m)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    o.location, o.rotation_euler = loc, rot
    S.collection.objects.link(o)
    return o


def cube(x, y, z, sx, sy, sz, m, rot=(0, 0, 0), bevel=0.0):
    """A box by its middle and its sizes."""
    v = [(a * sx / 2, b * sy / 2, c * sz / 2) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
    o = put('box', v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m, (x, y, z), rot)
    if bevel:
        b = o.modifiers.new('b', 'BEVEL')
        b.width, b.segments = bevel, 3
    return o


def tube(p0, p1, r0, r1, n=10):
    """(verts, faces) of a cone from p0 to p1."""
    p0, p1 = Vector(p0), Vector(p1)
    q = (p1 - p0).to_track_quat('Z', 'Y')
    v = [p + q @ Vector((r * math.cos(6.2832 * i / n), r * math.sin(6.2832 * i / n), 0)) for p, r in ((p0, r0), (p1, r1)) for i in range(n)]
    f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    return v, f


def join(parts):
    v, f = [], []
    for pv, pf in parts:
        k = len(v)
        v += pv
        f += [tuple(i + k for i in q) for q in pf]
    return v, f


def ball(c, rx, ry, rz, n=14):
    v, f = [], []
    for i in range(n + 1):
        a = math.pi * i / n
        for j in range(n):
            b = 2 * math.pi * j / n
            v.append(Vector((c[0] + rx * math.sin(a) * math.cos(b), c[1] + ry * math.sin(a) * math.sin(b), c[2] + rz * math.cos(a))))
    for i in range(n):
        for j in range(n):
            f.append((i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n))
    return v, f


def lamp(kind, loc, energy, colour=(1, 1, 1), at=None, size=0.1, angle=50, blend=0.6, vol=1.0):
    d = bpy.data.lights.new('l', kind)
    d.energy, d.color = energy, colour
    d.volume_factor = vol
    if kind == 'SPOT':
        d.spot_size, d.spot_blend, d.shadow_soft_size = math.radians(angle), blend, size
    elif kind == 'AREA':
        d.size = size
    elif kind == 'POINT':
        d.shadow_soft_size = size
    o = bpy.data.objects.new('l', d)
    o.location = loc
    if at is not None:
        o.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    S.collection.objects.link(o)
    return o


def camera(loc, at, lens=35, f=None, focus=None, roll=0.0):
    c = bpy.data.cameras.new('c')
    c.lens, c.clip_end, c.clip_start = lens, 400, 0.02
    o = bpy.data.objects.new('c', c)
    o.location = loc
    q = (Vector(at) - Vector(loc)).to_track_quat('-Z', 'Y')
    o.rotation_euler = (q @ Euler((0, 0, math.radians(roll))).to_quaternion()).to_euler()
    if f:
        c.dof.use_dof, c.dof.aperture_fstop = True, f
        c.dof.focus_distance = focus or (Vector(at) - Vector(loc)).length
    S.collection.objects.link(o)
    S.camera = o
    return o


def fog(density, colour=(0.75, 0.82, 0.9), box=(90, 140, 40), at=(0, 40, 15), forward=0.35):
    m = bpy.data.materials.new('fog')
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    o, v = t.nodes.new('ShaderNodeOutputMaterial'), t.nodes.new('ShaderNodeVolumeScatter')
    v.inputs['Color'].default_value = (*colour, 1)
    v.inputs['Density'].default_value = density
    v.inputs['Anisotropy'].default_value = forward
    t.links.new(v.outputs[0], o.inputs['Volume'])
    return cube(*at, *box, m)


def model(name, loc=(0, 0, 0), yaw=0.0, scale=1.0, pick=None):
    """A Poly Haven model: its objects under an empty."""
    with bpy.data.libraries.load(os.path.join(ASSETS, name, name + '.blend')) as (src, dst):
        dst.objects = list(src.objects)
    e = bpy.data.objects.new(name, None)
    S.collection.objects.link(e)
    for o in dst.objects:
        if o is None or o.type not in ('MESH', 'EMPTY') or (pick and not pick(o.name)):
            continue
        S.collection.objects.link(o)
        if o.parent is None:
            o.parent = e
    e.location, e.rotation_euler, e.scale = loc, (0, 0, math.radians(yaw)), (scale,) * 3
    return e


# ---------------------------------------------------------------------- the forest
def conifer(rng, h, bare=0.25, snow=False):
    """A spruce h metres tall, its first `bare` part dead twigs only."""
    parts = [tube((0, 0, -0.5), (0, 0, h), 0.012 * h + 0.03, 0.01, 7)]
    v, f = [], []
    z = 0.8
    while z < h * 0.985:
        k = z / h
        if k < bare:
            for _i in range(2):
                a, r = rng.uniform(0, 6.283), rng.uniform(0.3, 1.1)
                parts.append(tube((0, 0, z), (r * math.cos(a), r * math.sin(a), z + rng.uniform(-0.25, 0.1)), 0.012, 0.004, 3))
            z += rng.uniform(0.25, 0.5)
            continue
        reach = (0.17 * h) * (1 - (k - bare) / (1 - bare)) ** 0.85 + 0.12
        for i in range(8):
            a = 6.283 * i / 8 + rng.uniform(-0.3, 0.3)
            r = reach * rng.uniform(0.6, 1.1)
            c, s = math.cos(a), math.sin(a)
            droop = r * rng.uniform(0.25, 0.55)
            n = 4 + int(r * 5)
            for j in range(n):                       # (a branch: twigs hanging from it on both sides, shorter to its end)
                t = (j + 0.5) / n
                x, y, zz = c * r * t, s * r * t, z - droop * t ** 1.4
                l = (0.16 + 0.24 * r) * (1.1 - t) + 0.05
                for side in (-1, 1):
                    q = len(v)
                    dx, dy = c * 0.55 - side * s * 0.8, s * 0.55 + side * c * 0.8
                    b = 0.030 + 0.012 * r
                    v += [Vector((x - c * b, y - s * b, zz)), Vector((x + c * b, y + s * b, zz)),
                          Vector((x + dx * l, y + dy * l, zz - l * rng.uniform(0.35, 0.8)))]
                    f.append((q, q + 1, q + 2))
        z += max(0.16, 0.034 * h * (1 - k * 0.6)) * rng.uniform(0.8, 1.2)
    wood = mat('bark', (0.045, 0.036, 0.030), 0.95)
    leaf = mat('needles_snow', (0.32, 0.36, 0.42), 0.9, noise=0.8, scale=3) if snow else mat('needles', (0.018, 0.030, 0.020), 0.9, noise=0.5, scale=3)
    tv, tf = join(parts)
    me = bpy.data.meshes.new('tree')
    me.from_pydata([tuple(x) for x in tv + v], [], tf + [tuple(i + len(tv) for i in q) for q in f])
    me.materials.append(wood)
    me.materials.append(leaf)
    for i, p in enumerate(me.polygons):
        p.material_index = 0 if i < len(tf) else 1
    return me


def bend(y):
    return 0.0


def forest(rng, near=3.9, far=26, y0=-8, y1=95, gap=2.6, road=bend, bare=0.45, tall=(15, 22), snow=False, clear=None, ground=lambda x, y: 0.0):
    kinds = [conifer(rng, rng.uniform(*tall), bare * rng.uniform(0.7, 1.2), snow) for _i in range(5)]
    n = int((far - near) * 2 * (y1 - y0) / (gap * gap) * 0.62)
    at = []
    for _i in range(n * 3):
        if len(at) >= n:
            break
        y = rng.uniform(y0, y1)
        side = rng.choice((-1, 1))
        x = road(y) + side * (near + (far - near) * rng.random() ** 1.3)
        if any((x - a) ** 2 + (y - b) ** 2 < (gap * 0.55) ** 2 for a, b in at) or (clear and clear(x, y)):
            continue
        at.append((x, y))
        o = bpy.data.objects.new('tree', rng.choice(kinds))
        o.location = (x, y, ground(x, y) - 0.45)
        o.rotation_euler = (rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), rng.uniform(0, 6.28))
        o.scale = (rng.uniform(0.8, 1.15),) * 3
        S.collection.objects.link(o)


def land(road=bend, height=lambda x, y: 0.0, half=2.3, snow=False, wet=False, y0=-20, y1=110):
    """The ground with the road in it: banks, a ditch, two ruts."""
    rng = random.Random(4)
    from mathutils import noise as N

    def z(x, y):
        d = abs(x - road(y))
        e = max(0.0, d - half) if half else 2.0      # (half 0: no road at all)
        rough = N.noise(Vector((x * 0.35, y * 0.35, 1.7))) * 0.35 + N.noise(Vector((x * 1.4, y * 1.4, 5.1))) * 0.10
        bank = (0.55 * min(1, e / 0.7) if snow else -0.28 * math.exp(-((e - 0.6) / 0.35) ** 2) + 0.35 * min(1, max(0, e - 0.9) / 1.5))
        rut = -0.05 * math.exp(-((d - 0.8) / 0.22) ** 2)
        return height(x, y) + (bank + rough * min(1, e / 0.8) if e > 0 else rut + N.noise(Vector((x * 2.2, y * 2.2, 0))) * 0.03)
    xs = [i * 0.22 for i in range(-26, 27)]
    xs = [-34 + i * 1.9 for i in range(14)] + xs + [6.6 + i * 1.9 for i in range(15)]
    ys = [y0 + i * 0.45 for i in range(int((y1 - y0) / 0.45))]
    v = [(road(y) + x, y, z(road(y) + x, y)) for y in ys for x in xs]
    w = len(xs)
    f = [(j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i) for j in range(len(ys) - 1) for i in range(w - 1)]
    if snow:
        g, r = mat('snow', (0.62, 0.66, 0.72), 0.65, noise=0.12, scale=2, bump=0.5), mat('iced', (0.40, 0.44, 0.50), 0.35, noise=0.25, scale=1.2, bump=0.4)
    else:
        g = mat('moss', (0.028, 0.034, 0.018), 0.95, noise=0.7, scale=3, bump=0.9)
        r = mat('gravel', (0.085, 0.078, 0.070), 0.35 if wet else 0.85, noise=0.55, scale=9, bump=0.9)
    o = put('land', v, f, g, smooth=True)
    o.data.materials.append(r)
    for i, p in enumerate(o.data.polygons):
        c = p.center
        if half and abs(c.x - road(c.y)) < half:
            p.material_index = 1
    del rng
    return z


# ---------------------------------------------------------------------- the people and the cars
POSES = {                                       # the arms: (shoulder side, elbow, hand), the person looking along -y
    'stand': (((-1), (-0.245, 0.03, 1.12), (-0.215, -0.05, 0.84)), ((1), (0.245, 0.03, 1.12), (0.215, -0.05, 0.84))),
    'wave': (((-1), (-0.27, 0.02, 1.12), (-0.26, -0.04, 0.84)), ((1), (0.44, -0.02, 1.62), (0.40, -0.05, 1.93))),
    'board': (((-1), (-0.33, -0.18, 1.32), (-0.22, -0.34, 1.56)), ((1), (0.33, -0.18, 1.32), (0.22, -0.34, 1.56))),
    'reach': (((-1), (-0.27, 0.02, 1.12), (-0.26, -0.04, 0.84)), ((1), (0.30, -0.30, 1.36), (0.24, -0.62, 1.42))),
}


def person(loc, yaw=0.0, pose='stand', coat=(0.03, 0.03, 0.035), long=True, hair=False, hood=False, tall=1.78, tilt=0.0, glow=None):
    """Somebody standing: primitives melted into one shape (seen dark against a light, or far away)."""
    p = []
    for s in (-1, 1):
        p += [tube((0.095 * s, 0.02, 0.06), (0.085 * s, 0.015, 0.50), 0.052, 0.072), tube((0.085 * s, 0.015, 0.48), (0.082 * s, 0.0, 0.92), 0.070, 0.105),
              ball((0.105 * s, -0.045, 0.05), 0.055, 0.135, 0.055), tube((0.10 * s, 0.02, 0.03), (0.095 * s, 0.02, 0.24), 0.062, 0.066)]
    p += [tube((0, 0, 0.60 if long else 0.88), (0, 0, 1.12), 0.225 if long else 0.185, 0.165, 16), tube((0, 0, 1.08), (0, 0, 1.40), 0.165, 0.185, 16),
          ball((0, 0, 1.38), 0.205, 0.125, 0.12), tube((0, 0, 1.42), (0, -0.01, 1.58), 0.062, 0.055),
          ball((0, -0.015, 1.665), 0.078, 0.098, 0.118), ball((0, -0.03, 1.61), 0.06, 0.075, 0.07)]
    for s, e, h in POSES[pose]:
        sh = (0.195 * s, 0, 1.40)
        p += [tube(sh, e, 0.062, 0.05), tube(e, h, 0.05, 0.038), ball(e, 0.052, 0.052, 0.052), ball(sh, 0.07, 0.07, 0.07), ball(h, 0.042, 0.042, 0.055)]
    if hair:
        p += [ball((0, 0.025, 1.68), 0.095, 0.105, 0.115), tube((0, 0.06, 1.68), (0, 0.075, 1.42), 0.09, 0.07)]
    if hood:
        p += [ball((0, 0.015, 1.68), 0.115, 0.13, 0.14), ball((0, 0.05, 1.50), 0.15, 0.10, 0.09)]
    v, f = join(p)
    k = tall / 1.78
    m = mat('coat%s' % (coat,), coat, 0.9) if glow is None else mat('ghost', coat, 0.9, glow=glow)
    o = put('person', [x * k for x in v], f, m, loc, (tilt, 0, math.radians(yaw)), smooth=True)
    r = o.modifiers.new('r', 'REMESH')
    r.mode, r.voxel_size, r.use_smooth_shade = 'VOXEL', 0.018, True
    t = o.modifiers.new('s', 'SMOOTH')
    t.iterations, t.factor = 6, 0.5
    return o


def board(loc, yaw=0.0, glow=0.25, w=0.62, h=0.42):
    """The red board with SOS on it."""
    a = math.radians(yaw)
    red = mat('sosred%s' % glow, (0.62, 0.012, 0.018), 0.45, glow=glow)
    cube(loc[0], loc[1], loc[2], w, 0.015, h, red, (0, 0, a), 0.004)
    c = bpy.data.curves.new('sos', 'FONT')
    c.body, c.size, c.align_x, c.align_y, c.extrude = 'SOS', h * 0.74, 'CENTER', 'CENTER', 0.002
    try:
        c.font = bpy.data.fonts.load(r'C:\Windows\Fonts\arialbd.ttf')
    except RuntimeError:
        pass
    o = bpy.data.objects.new('sos', c)
    o.data.materials.append(mat('soswhite%s' % glow, (0.9, 0.9, 0.9), 0.5, glow=glow * 1.3))
    o.location = (loc[0] + math.sin(a) * 0.013, loc[1] - math.cos(a) * 0.013, loc[2])
    o.rotation_euler = (math.radians(90), 0, a)
    S.collection.objects.link(o)


def car(loc, yaw=0.0, roll=0.0, pitch=0.0, paint=(0.05, 0.055, 0.06), estate=False, tail=0.0, blink=0.0, head=0.0, scale=1.0):
    """A small car, its nose along +y: (paint, dark glass, wheels, lamps that glow)."""
    e = bpy.data.objects.new('car', None)
    S.collection.objects.link(e)

    def side(profile, half, m, bev, taper=0.0):
        n = len(profile)
        zs = [z for _y, z in profile]
        lo, hi = min(zs), max(zs)
        v = [(s * (half - taper * (z - lo) / max(0.01, hi - lo)), y, z) for s in (-1, 1) for y, z in profile]
        f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        o = put('body', v, f, m, smooth=False)
        b = o.modifiers.new('b', 'BEVEL')
        b.width, b.segments = bev, 4
        o.parent = e
        return o
    body = mat('paint%s' % (paint,), paint, 0.28, metal=0.2)
    glass, black = mat('glass', (0.006, 0.007, 0.009), 0.08), mat('rubber', (0.012, 0.012, 0.012), 0.8)
    side([(-1.98, 0.30), (-2.02, 0.62), (-1.95, 0.96), (-1.2, 1.0), (0.75, 0.98), (1.75, 0.82), (2.0, 0.66), (2.02, 0.34), (1.6, 0.22), (-1.6, 0.22)], 0.88, body, 0.07, 0.05)
    back = -1.92 if estate else -1.72
    side([(back, 0.94), (back + (0.18 if estate else 0.42), 1.42), (-0.9, 1.47), (0.05, 1.44), (0.95, 0.96)], 0.80, glass, 0.05, 0.16)
    side([(back + (0.16 if estate else 0.40), 1.41), (-0.9, 1.475), (0.08, 1.45), (0.02, 1.43), (-0.9, 1.45), (back + 0.44, 1.395)], 0.66, body, 0.01)
    for y in (-1.25, 1.28):
        for s in (-1, 1):
            v, f = tube((s * 0.70, y, 0.31), (s * 0.90, y, 0.31), 0.315, 0.315, 24)
            put('tyre', v, f, black, smooth=False).parent = e
            v, f = tube((s * 0.86, y, 0.31), (s * 0.905, y, 0.31), 0.20, 0.19, 14)
            put('rim', v, f, mat('rim', (0.45, 0.45, 0.46), 0.4, metal=0.8)).parent = e
    if not estate:
        o = cube(0, -1.80, 1.44, 1.35, 0.24, 0.03, body)
        o.parent = e
    red, amber, white = (0.9, 0.02, 0.02), (1.0, 0.36, 0.02), (1.0, 0.93, 0.80)
    for s in (-1, 1):
        cube(s * 0.68, -2.0, 0.80, 0.30, 0.06, 0.15, mat('tail%s' % tail, red, 0.3, glow=tail), bevel=0.02).parent = e
        cube(s * 0.79, -2.0, 0.66, 0.12, 0.06, 0.09, mat('blink%s' % blink, amber, 0.3, glow=blink), bevel=0.02).parent = e
        cube(s * 0.64, 1.95, 0.66, 0.34, 0.08, 0.13, mat('head%s' % head, white, 0.2, glow=head if not isinstance(head, tuple) else 0), bevel=0.03).parent = e
    e.location = loc
    e.rotation_euler = (math.radians(pitch), math.radians(roll), math.radians(yaw))
    e.scale = (scale,) * 3
    return e


def flakes(rng, n, box, size=0.012, streak=0.0, m=None):
    """Snow in the air, or rain (streak: its length)."""
    m = m or mat('flake', (0.9, 0.93, 1.0), 0.6, glow=0.12)
    v, f = [], []
    for _i in range(n):
        x, y, z = (rng.uniform(a, b) for a, b in box)
        r = size * rng.uniform(0.5, 1.4) * min(1.0, 0.25 + max(0.0, y - box[1][0]) / 7)
        k = len(v)
        if streak:
            v += [Vector((x - r, y, z)), Vector((x + r, y, z)), Vector((x + r + streak * 0.12, y, z + streak)), Vector((x - r + streak * 0.12, y, z + streak))]
            f.append((k, k + 1, k + 2, k + 3))
        else:
            v += [Vector((x + r * math.cos(1.0472 * q), y, z + r * math.sin(1.0472 * q))) for q in range(6)]
            f.append(tuple(range(k, k + 6)))
    return put('flakes', v, f, m)


# ---------------------------------------------------------------------- outside, at night
def crest(x, y):
    """The road up to a brow at y = 6 and away behind it."""
    return -((y - 6) ** 2) * 0.0055 if y > 6 else -((6 - y) ** 2) * 0.0016


def title():
    rng = random.Random(11)
    z = land(height=crest, wet=True)
    forest(rng, near=4.1, gap=2.5, ground=z)
    fog(0.045)
    person((1.75, 6.4, z(1.75, 6.4)), yaw=4, pose='board', hood=True, long=True)
    board((1.77, 6.0, z(1.75, 6.4) + 1.80), yaw=4, glow=1.5)
    lamp('SPOT', (1.0, 34, 1.9), 42000, (0.80, 0.88, 1.0), at=(0.9, 0, 1.7), angle=48, size=0.12)
    lamp('SPOT', (2.6, 34, 1.9), 42000, (0.80, 0.88, 1.0), at=(2.2, 0, 1.7), angle=48, size=0.12)
    lamp('POINT', (1.77, 5.6, z(1.75, 6.4) + 1.80), 14, (1, 0.05, 0.03), size=0.2)
    lamp('AREA', (0, -12, 9), 120, (0.45, 0.6, 1.0), at=(0, 6, 0), size=9, vol=0.2)
    camera((-0.6, -5.2, 0.95), (-0.35, 6, 2.05), 34)


def board_():
    """Signe on the crest, in the one good headlight."""
    rng = random.Random(23)
    z = land(height=crest, wet=True)
    forest(rng, near=3.8, gap=2.4, ground=z)
    fog(0.05)
    x, y = 0.25, 5.2
    person((x, y, z(x, y)), yaw=-3, pose='board', hair=True, long=True, coat=(0.055, 0.070, 0.11), tall=1.72)
    board((x + 0.02, y - 0.37, z(x, y) + 1.55), yaw=-3, glow=0.12, w=0.66, h=0.46)
    lamp('SPOT', (-0.9, -5.6, 0.62), 5200, (1.0, 0.90, 0.72), at=(0.35, 6, 1.35), angle=34, size=0.06, vol=0.35)
    lamp('SPOT', (-2.5, 26, 11), 12000, (0.55, 0.70, 1.0), at=(0, 6, 0.5), angle=60, size=0.5)
    flakes(rng, 1000, ((-5, 5), (-0.5, 12), (0, 5)), 0.0019, 0.15, mat('rain', (0.8, 0.85, 1.0), 0.3))
    camera((0.55, -2.9, 1.12), (0.28, 5.2, 1.42), 46)


def corner():
    """The same place, with nobody there: the board on the ground, the gap in the trees."""
    rng = random.Random(23)

    def bend_(y):
        return -0.0 if y < 4 else -0.028 * (y - 4) ** 2
    z = land(road=bend_, height=lambda x, y: -0.004 * max(0, y - 4) ** 2, wet=True)
    forest(rng, near=3.9, gap=2.4, road=bend_, ground=z, clear=lambda x, y: 0.6 < x < 8 and 9 < y < 40 and abs(x - (0.6 + (y - 9) * 0.32)) < 2.3)
    fog(0.05)
    for i in range(5):                                  # (saplings it took down)
        x, y = 1.9 + i * 0.55, 11 + i * 1.4
        v, f = tube((x, y, z(x, y) + 0.35), (x + 1.9 + rng.uniform(0, 1), y + rng.uniform(1.4, 2.6), z(x, y) + 0.15), 0.07, 0.03)
        put('log', v, f, mat('split', (0.30, 0.20, 0.11), 0.8))
    o = z(0.9, 2.9)
    red = mat('sosred', (0.62, 0.012, 0.018), 0.4, glow=0.35)
    cube(0.75, 2.9, o + 0.06, 0.62, 0.42, 0.015, red, (0.34, 0.06, 0.4))
    lamp('SPOT', (4.6, 21, 0.9), 9000, (1.0, 0.86, 0.66), at=(1.0, 2, 1.6), angle=44, size=0.1)
    lamp('SPOT', (-1.2, -7, 1.0), 260, (0.75, 0.85, 1.0), at=(0.5, 4, 0.4), angle=50, size=0.2)
    lamp('POINT', (-6, 24, 3), 1800, (0.08, 0.20, 1.0), size=0.3)
    camera((-0.5, -3.4, 1.05), (0.75, 8, 1.2), 32)


def trees():
    """Headlights through the trunks, and one trunk that isn't."""
    rng = random.Random(31)
    z = land(half=0, snow=True)
    forest(rng, road=lambda y: 0.0, near=0.3, far=24, gap=2.9, y0=1.5, y1=70, bare=0.6, snow=True, ground=z,
           clear=lambda x, y: y < 4 and abs(x) < 2.0 or abs(x - 1.75) < 0.9 and abs(y - 13) < 2.5 or (abs(x - 1.75 * y / 13) < 0.55 and y < 13))
    fog(0.040)
    person((1.75, 13, z(1.75, 13)), yaw=8, pose='stand', hood=True)
    for x in (-1.0, 2.9):
        lamp('SPOT', (x, 38, 1.7), 46000, (0.72, 0.84, 1.0), at=(x * 0.4 + 0.6, 0, 1.5), angle=56, size=0.15)
    flakes(rng, 1400, ((-7, 7), (0.8, 16), (0, 6)), 0.012)
    camera((-0.2, -2.2, 1.45), (0.25, 13, 2.0), 38)


def hazards():
    """The car by the road in Sweden, its lights blinking for nobody."""
    rng = random.Random(41)
    z = land(snow=True, half=2.7)
    forest(rng, near=5.2, gap=3.0, snow=True, ground=z, bare=0.2, tall=(11, 19))
    fog(0.030)
    c = (2.05, 9.5)
    car((c[0], c[1], z(2.0, 9.5) + 0.04), yaw=-7, roll=2.5, paint=(0.16, 0.17, 0.18), estate=True, tail=1.4, blink=26)
    for x, y in ((1.35, 7.3), (2.95, 7.4)):
        lamp('POINT', (x, y, 0.78), 34, (1.0, 0.38, 0.03), size=0.05)
    lamp('SPOT', (2.0, 11.7, 0.75), 900, (1.0, 0.85, 0.6), at=(0.6, 26, 0.6), angle=60, size=0.1)
    lamp('SPOT', (-1.0, -5.5, 0.9), 1300, (0.85, 0.92, 1.0), at=(0.6, 9, 0.5), angle=46, size=0.1, vol=0.3)
    lamp('AREA', (-8, 24, 20), 9000, (0.35, 0.50, 1.0), at=(0, 10, 0), size=14, vol=0.35)
    flakes(rng, 1600, ((-7, 7), (-2, 14), (0, 6)), 0.013)
    camera((-0.75, -1.6, 1.25), (0.75, 9, 1.55), 35)


def road42():
    """The forest road from the last car: fog, and something red a long way off."""
    rng = random.Random(53)
    z = land(height=lambda x, y: crest(x, y - 22), wet=True)
    forest(rng, near=3.7, gap=2.4, ground=z)
    fog(0.052)
    for x in (-0.7, 0.7):
        lamp('SPOT', (x, -4.5, 0.65), 5200, (0.95, 0.95, 1.0), at=(x * 0.3, 26, 0.9), angle=88, size=0.05, blend=1.0, vol=0.12)
    lamp('SPOT', (-3, 62, 10), 15000, (0.45, 0.58, 0.9), at=(0, 20, 1), angle=50, size=1.0)
    person((0.2, 25, z(0.2, 25)), pose='board', hood=True)
    board((0.2, 24.6, z(0.2, 25) + 1.78), glow=2.4)
    lamp('POINT', (0.2, 24.2, z(0.2, 25) + 1.8), 90, (1, 0.03, 0.02), size=0.1)
    lamp('AREA', (0, 45, 26), 1400, (0.40, 0.52, 0.8), at=(0, 20, 0), size=16, vol=0.4)
    camera((0, -2.5, 1.12), (0, 22, 1.65), 30)


def wreck():
    """On its roof among the trees, one light still on; somebody up on the road with a torch."""
    rng = random.Random(67)

    def h(x, y):
        return 3.6 / (1 + math.exp(-(y - 13.5) * 0.9))
    z = land(half=0, height=h)
    forest(rng, road=lambda y: 0.0, near=0.2, far=22, gap=3.2, y0=2, y1=40, ground=z, bare=0.55,
           clear=lambda x, y: (abs(x + 0.7) < 3.2 and 3.0 < y < 10.5) or (abs(x - 1.9) < 1.6 and y < 20) or y > 15 and abs(x - 1.9) < 2.4)
    fog(0.045)
    car((-1.0, 7.2, 1.72), yaw=118, roll=176, pitch=6, paint=(0.42, 0.43, 0.45), tail=1.0)
    a = math.radians(118)
    nose = (-1.0 - math.sin(a) * 2.05, 7.2 + math.cos(a) * 2.05, 1.05)
    lamp('SPOT', nose, 1500, (1.0, 0.82, 0.55), at=(nose[0] - 5, nose[1] - 3.4, 0.55), angle=52, size=0.05)
    lamp('POINT', (nose[0] - 0.12, nose[1] - 0.08, 1.05), 7, (1.0, 0.82, 0.55), size=0.05)
    person((1.95, 17.2, z(1.95, 17.2)), yaw=6, pose='reach', hair=True, long=True)
    lamp('SPOT', (2.2, 16.4, z(1.95, 17.2) + 1.42), 1500, (0.92, 0.96, 1.0), at=(-0.6, 7.2, 0.9), angle=17, size=0.03, blend=0.35)
    lamp('SPOT', (3.4, 34, 9), 9000, (0.42, 0.56, 0.95), at=(1.6, 12, 3), angle=50, size=1.0)
    lamp('AREA', (4.5, 0.5, 6.5), 900, (0.45, 0.60, 1.0), at=(-1, 7.2, 0.5), size=5, vol=0.12)
    flakes(rng, 900, ((-5, 5), (0, 14), (0, 6)), 0.0022, 0.16, mat('rain', (0.8, 0.85, 1.0), 0.3))
    camera((0.3, -1.8, 1.5), (0.25, 9, 2.35), 32)


def tent12():
    """The marshals' post in the forest, lit from inside, and a shape on its wall."""
    rng = random.Random(71)
    z = land(road=lambda y: -3.6, wet=True)
    forest(rng, road=lambda y: -1.0, near=5.2, gap=2.7, ground=z, clear=lambda x, y: 0 < x < 6.5 and 4 < y < 13)
    fog(0.045)
    cloth = bpy.data.materials.new('cloth')
    cloth.use_nodes = True
    t = cloth.node_tree
    b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.55, 0.50, 0.42, 1)
    tr, mx = t.nodes.new('ShaderNodeBsdfTranslucent'), t.nodes.new('ShaderNodeMixShader')
    tr.inputs[0].default_value = (0.95, 0.72, 0.42, 1)
    mx.inputs[0].default_value = 0.7
    out = next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL')
    t.links.new(b.outputs[0], mx.inputs[1])
    t.links.new(tr.outputs[0], mx.inputs[2])
    t.links.new(mx.outputs[0], out.inputs[0])
    x0, x1, y0, y1, w, r = 1.1, 5.1, 6.5, 10.0, 2.0, 2.9
    ym = (y0 + y1) / 2
    v = [(x0, y0, 0), (x1, y0, 0), (x1, y0, w), (x0, y0, w), (x0, y1, 0), (x1, y1, 0), (x1, y1, w), (x0, y1, w), (x0, ym, r), (x1, ym, r)]
    put('tent', v, [(0, 1, 2, 3), (4, 5, 6, 7), (3, 2, 9, 8), (7, 6, 9, 8), (0, 4, 7, 8, 3), (1, 5, 6, 9, 2)], cloth, (0, 0, 0.1))
    for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
        v, f = tube((x, y, 0), (x, y, w + 0.12), 0.03, 0.03)
        put('pole', v, f, mat('steel', (0.4, 0.4, 0.4), 0.4, metal=0.9))
    lamp('POINT', (3.4, 9.0, 1.1), 900, (1.0, 0.72, 0.40), size=0.06)
    o = person((2.55, y0 - 0.035, 0.0), yaw=0, pose='stand', long=True, hair=True, coat=(0.085, 0.034, 0.010), tall=1.72)      # (her shape on the cloth)
    o.scale = (1.12, 0.04, 1.06)
    lamp('SPOT', (-3.4, 30, 3), 9000, (0.45, 0.60, 1.0), at=(-2, 4, 1), angle=60, size=0.4)
    c = bpy.data.curves.new('n', 'FONT')
    c.body, c.size, c.align_x, c.align_y = '12', 0.55, 'CENTER', 'CENTER'
    o = bpy.data.objects.new('n', c)
    o.data.materials.append(mat('black', (0.01, 0.01, 0.01), 0.9))
    o.location, o.rotation_euler = (4.55, y0 - 0.01, 1.62), (math.radians(90), 0, 0)
    S.collection.objects.link(o)
    lamp('AREA', (-1, -3, 6), 260, (0.45, 0.6, 1.0), at=(1, 8, 0), size=6, vol=0.15)
    flakes(rng, 900, ((-5, 6), (-1, 9), (0, 5)), 0.0022, 0.16, mat('rain', (0.8, 0.85, 1.0), 0.3))
    camera((-0.9, -2.4, 1.35), (1.45, 8, 1.65), 32)


def dawn():
    """The corner in the morning, and the sign."""
    rng = random.Random(23)

    def bend_(y):
        return -0.0 if y < 4 else -0.028 * (y - 4) ** 2
    z = land(road=bend_, height=lambda x, y: -0.004 * max(0, y - 4) ** 2)
    forest(rng, near=4.4, gap=2.7, road=bend_, ground=z, clear=lambda x, y: x > 0 and y < 11 and x < 5)
    fog(0.022, (1.0, 0.86, 0.72), forward=0.55)
    sky((0.55, 0.50, 0.52), 0.35)
    lamp('SPOT', (-16, 62, 17), 260000, (1.0, 0.62, 0.34), at=(1, 6, 1), angle=60, size=1.2)
    wood = mat('post', (0.20, 0.14, 0.09), 0.9, noise=0.4, scale=8)
    x, y = 2.95, 4.6
    g = z(x, y)
    for d in (-0.42, 0.42):
        cube(x + d, y, g + 0.62, 0.07, 0.07, 1.35, wood, (0, 0, 0.1))
    cube(x, y - 0.05, g + 1.12, 1.15, 0.035, 0.34, mat('plank', (0.33, 0.24, 0.15), 0.85, noise=0.3, scale=7), (0, 0, 0.1), 0.01)
    c = bpy.data.curves.new('n', 'FONT')
    c.body, c.size, c.align_x, c.align_y, c.extrude = "Owen's", 0.25, 'CENTER', 'CENTER', 0.004
    try:
        c.font = bpy.data.fonts.load(r'C:\Windows\Fonts\georgia.ttf')
    except RuntimeError:
        pass
    o = bpy.data.objects.new('n', c)
    o.data.materials.append(mat('carved', (0.93, 0.88, 0.78), 0.8, glow=0.25))
    o.location, o.rotation_euler = (x + 0.008, y - 0.075, g + 1.12), (math.radians(90), 0, 0.1)
    S.collection.objects.link(o)
    lamp('AREA', (0, -5, 6), 500, (0.75, 0.82, 1.0), at=(2, 6, 0), size=8, vol=0.0)
    camera((0.1, -2.0, 1.35), (1.05, 9, 1.75), 32)


def rain93():
    """Inside the car in 1993: the road through the wet windscreen (pictures.py puts the drops on)."""
    rng = random.Random(83)
    z = land(road=lambda y: 0.004 * max(0, y - 6) ** 2, wet=True)
    forest(rng, near=3.8, gap=2.5, road=lambda y: 0.004 * max(0, y - 6) ** 2, ground=z)
    fog(0.040, (1.0, 0.9, 0.78))
    for x in (-0.6, 0.6):
        lamp('SPOT', (x, 1.6, 0.7), 3800, (1.0, 0.80, 0.50), at=(x * 0.5, 26, 0.7), angle=80, size=0.06, blend=1.0)
    lamp('SPOT', (1.6, 40, 2), 9000, (1.0, 0.30, 0.18), at=(0, 5, 1), angle=40, size=0.2)
    flakes(rng, 2200, ((-5, 5), (2, 15), (0, 5)), 0.0025, 0.22, mat('rain', (0.9, 0.85, 0.75), 0.3))
    dark = mat('dash', (0.012, 0.011, 0.010), 0.7)
    v = [(-1.3, 0.35, 0.92), (1.3, 0.35, 0.92), (1.3, 0.95, 0.99), (-1.3, 0.95, 0.99), (-1.3, 0.35, 0.3), (1.3, 0.35, 0.3)]
    put('dash', v, [(0, 1, 2, 3), (4, 5, 1, 0)], dark)
    for s in (-1, 1):
        v, f = tube((s * 1.02, 0.95, 0.95), (s * 0.72, 0.20, 1.60), 0.045, 0.05)
        put('pillar', v, f, dark)
    cube(0, 0.20, 1.63, 1.9, 0.3, 0.07, dark)
    v, f = tube((-0.52, 0.93, 1.02), (0.18, 0.62, 1.30), 0.009, 0.006)
    put('wiper', v, f, dark)
    lamp('POINT', (0.42, 0.36, 1.10), 0.25, (1.0, 0.55, 0.2), size=0.03)
    camera((-0.05, -0.42, 1.27), (0.0, 6, 1.16), 25)


# ---------------------------------------------------------------------- places
def hotel(day=False):
    """The hotel from the street: three floors of balconies, and him on the third."""
    rng = random.Random(97)
    wall = mat('render', (0.30, 0.25, 0.21), 0.9, noise=0.15, scale=0.8, bump=0.2)
    dark, wood = mat('pane', (0.010, 0.013, 0.018), 0.12), mat('shutter', (0.055, 0.075, 0.065), 0.7)
    lit = mat('litpane', (1.0, 0.66, 0.30), 0.5, glow=0.05 if day else 5.0)
    iron, white = mat('iron', (0.015, 0.015, 0.017), 0.6), mat('snowcap', (0.72, 0.76, 0.82), 0.7)
    cube(0, 6, 7, 26, 6, 14, wall)
    cube(0, 4.6, 14.2, 27, 4.4, 0.35, mat('eave', (0.06, 0.045, 0.035), 0.8))
    cube(0, 4.5, 14.45, 27, 4.2, 0.22, white)
    for fl in range(4):
        z0 = 0.6 + fl * 3.3
        for i in range(-4, 5):
            x = i * 2.7
            him = fl == 2 and i == 1
            on = him or (not day and (fl, i) in ((0, -3), (1, 3), (3, -2), (1, -1)))
            cube(x, 2.99, z0 + 1.25, 1.05, 0.08, 2.15, lit if on else dark)
            cube(x, 2.94, z0 + 1.25, 0.05, 0.08, 2.15, iron)
            for s in (-1, 1):
                cube(x + s * 0.83, 2.95, z0 + 1.25, 0.55, 0.06, 2.2, wood)
            if fl:
                cube(x, 2.45, z0 + 0.10, 2.0, 1.15, 0.12, iron)
                cube(x, 1.90, z0 + 1.10, 2.0, 0.05, 0.05, iron)
                cube(x, 1.90, z0 + 1.15, 1.98, 0.10, 0.06, white)
                cube(x, 2.42, z0 + 0.19, 1.9, 0.95, 0.07, white)
                for k in range(15):
                    cube(x - 0.98 + k * 0.14, 1.90, z0 + 0.62, 0.018, 0.018, 0.95, iron)
                for s in (-1, 1):
                    cube(x + s * 0.99, 2.42, z0 + 1.10, 0.04, 1.1, 0.04, iron)
    z2 = 0.6 + 2 * 3.3
    person((2.7 + 0.25, 2.18, z2 + 0.2), yaw=-14, pose='wave', long=False, coat=(0.62, 0.64, 0.68) if day else (0.05, 0.05, 0.055), tall=1.82)
    if day:
        sky((0.36, 0.46, 0.62), 0.55)
        lamp('AREA', (-14, -16, 22), 5200, (0.62, 0.76, 1.0), at=(0, 3, 7), size=18, vol=0.3)
        fog(0.010, box=(60, 60, 40), at=(0, 0, 15))
        flakes(rng, 1500, ((-9, 9), (-13, 1.5), (0, 14)), 0.016)
        camera((-6.5, -15.5, 1.8), (2.9, 2.6, 8.15), 64)
    else:
        lamp('POINT', (2.7, 2.62, z2 + 1.75), 190, (1.0, 0.62, 0.28), size=0.15)
        lamp('SPOT', (-9, -6, 6.5), 1500, (1.0, 0.62, 0.30), at=(-5, 3, 2), angle=80, size=0.3)
        lamp('AREA', (4, -16, 20), 4200, (0.34, 0.48, 1.0), at=(0, 3, 8), size=16, vol=0.3)
        fog(0.020, box=(60, 60, 40), at=(0, 0, 15))
        flakes(rng, 3000, ((-9, 9), (-13, 1.7), (0, 14)), 0.020)
        camera((-6.5, -15.5, 1.8), (1.7, 2.6, 7.2), 46)


def sospel():
    hotel()


def morning():
    hotel(day=True)


def corridor():
    """The third floor: doors, small lamps, one of them out. Somebody at the end of it."""
    paper, wood = mat('paper', (0.20, 0.10, 0.085), 0.85, noise=0.18, scale=2.5), mat('panel', (0.085, 0.040, 0.022), 0.45, noise=0.3, scale=5)
    carpet = mat('carpet', (0.19, 0.016, 0.018), 0.98, noise=0.4, scale=14, bump=0.6)
    L, W, H = 26, 1.05, 2.5
    cube(0, L / 2, -0.05, 2 * W, L + 4, 0.1, wood)
    cube(0, L / 2, 0.005, 1.5, L + 4, 0.012, carpet)
    cube(0, L / 2, H + 0.05, 2 * W, L + 4, 0.1, mat('ceil', (0.32, 0.28, 0.23), 0.9))
    brass = mat('brass', (0.65, 0.42, 0.16), 0.3, metal=0.9)
    for s in (-1, 1):
        cube(s * (W + 0.05), L / 2, H / 2, 0.1, L + 4, H, paper)
        cube(s * (W - 0.01), L / 2, 0.48, 0.03, L + 4, 0.96, wood)
        cube(s * (W - 0.02), L / 2, 0.98, 0.05, L + 4, 0.05, wood)
        for i in range(7):
            y = 1.9 + i * 3.6 + (1.0 if s > 0 else 0)
            cube(s * (W - 0.02), y, 1.05, 0.07, 1.10, 2.14, mat('frame', (0.05, 0.024, 0.014), 0.5), bevel=0.01)
            cube(s * (W - 0.05), y, 1.03, 0.05, 0.90, 2.04, wood, bevel=0.01)
            v, f = ball((s * (W - 0.12), y - 0.36, 1.02), 0.03, 0.03, 0.03)
            put('knob', v, f, brass, smooth=True)
            yl = y + 1.8
            on = not (i == 2 and s < 0) and i != 5
            cube(s * (W - 0.07), yl, 1.78, 0.10, 0.14, 0.20, mat('shade' if on else 'shadeoff', (1.0, 0.62, 0.28), 0.6, glow=6 if on else 0.0), bevel=0.02)
            if on:
                lamp('POINT', (s * (W - 0.30), yl, 1.78), 34, (1.0, 0.58, 0.26), size=0.06)
    cube(0, L + 0.6, H / 2, 2 * W, 0.1, H, paper)
    lamp('POINT', (0, L - 0.4, 1.7), 90, (0.60, 0.74, 1.0), size=0.2)
    person((0.16, 15.6, 0.01), yaw=3, pose='stand', long=True, hair=True)
    lamp('AREA', (0, 0.4, 2.3), 5, (1.0, 0.72, 0.45), at=(0, 5, 0), size=1.2)
    fog(0.012, (1, 0.85, 0.7), box=(2.2, L + 3, 2.6), at=(0, L / 2, 1.25))
    camera((-0.28, -0.7, 1.32), (0.05, 14, 1.22), 27)


def steam():
    """The door of the steam room: a chair under its handle, the light behind the glass."""
    tile = bpy.data.materials.new('tiles')
    tile.use_nodes = True
    t = tile.node_tree
    b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    k, c = t.nodes.new('ShaderNodeTexBrick'), t.nodes.new('ShaderNodeTexCoord')
    m = t.nodes.new('ShaderNodeMapping')
    m.inputs['Rotation'].default_value = (math.radians(90), 0, 0)
    k.offset = 0.0
    k.inputs['Color1'].default_value, k.inputs['Color2'].default_value = (0.16, 0.24, 0.24, 1), (0.13, 0.21, 0.215, 1)
    k.inputs['Mortar'].default_value = (0.035, 0.04, 0.04, 1)
    k.inputs['Scale'].default_value, k.inputs['Mortar Size'].default_value = 1.0, 0.004
    k.inputs['Brick Width'].default_value, k.inputs['Row Height'].default_value = 0.15, 0.15
    t.links.new(c.outputs['Object'], m.inputs[0])
    t.links.new(m.outputs[0], k.inputs['Vector'])
    t.links.new(k.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.18
    for x, w in ((-2.75, 4.5), (2.75, 4.5)):
        cube(x, 3.1, 1.5, w, 0.2, 3.0, tile)
    cube(0, 3.1, 2.62, 1.0, 0.2, 0.76, tile)
    cube(0, 0.5, -0.05, 12, 6, 0.1, mat('floor', (0.05, 0.065, 0.065), 0.12, noise=0.3, scale=3))
    wood = mat('door', (0.12, 0.062, 0.030), 0.5, noise=0.35, scale=4)
    for x in (-0.40, 0.40):
        cube(x, 3.02, 1.12, 0.20, 0.07, 2.24, wood, bevel=0.008)
    cube(0, 3.02, 0.42, 0.62, 0.07, 0.86, wood, bevel=0.008)
    cube(0, 3.02, 2.16, 0.62, 0.07, 0.18, wood, bevel=0.008)
    cube(0, 3.05, 1.46, 0.62, 0.02, 1.24, mat('frost', (1.0, 0.66, 0.34), 0.6, glow=1.0))
    hand = mat('hand', (0.10, 0.05, 0.03), 0.9)                    # (a palm on the other side of the glass)
    px, pz = 0.09, 1.52
    v, f = join([ball((px, 3.035, pz), 0.042, 0.004, 0.047)] + [tube((px - 0.030 + i * 0.020, 3.035, pz + 0.03), (px - 0.052 + i * 0.034, 3.035, pz + 0.118 - abs(i - 1.6) * 0.012), 0.0105, 0.009)
                                                                for i in range(4)] + [tube((px - 0.03, 3.035, pz - 0.01), (px - 0.085, 3.035, pz + 0.035), 0.012, 0.010)])
    put('hand', v, f, hand)
    cube(0.38, 2.94, 1.02, 0.16, 0.05, 0.035, mat('brass', (0.65, 0.42, 0.16), 0.3, metal=0.9), bevel=0.01)
    ch = model('WoodenChair_01', (0.36, 2.42, 0.02), 180)
    ch.rotation_euler = (math.radians(-20), 0, 0)
    lamp('SPOT', (0, 2.9, 1.5), 60, (1.0, 0.62, 0.30), at=(0.1, -2, 0.4), angle=100, size=0.4)
    lamp('AREA', (-1.6, 0.0, 2.8), 210, (0.42, 0.66, 0.80), at=(0.1, 3, 0.9), size=1.0, vol=0.12)
    fog(0.10, (0.9, 0.95, 1.0), box=(9, 5.4, 3.2), at=(0, 0.3, 1.5))
    camera((-1.25, -1.75, 1.30), (-0.05, 3, 1.12), 37)


def service(rain=False):
    """The service park: awnings, floodlights, a car on its stands."""
    rng = random.Random(103)
    if rain:
        cube(0, 20, -0.05, 90, 90, 0.1, mat('tarmac', (0.028, 0.029, 0.031), 0.16, noise=0.5, scale=1.3, bump=0.35))
    else:
        cube(0, 20, -0.05, 90, 90, 0.1, mat('trodden', (0.50, 0.53, 0.58), 0.6, noise=0.3, scale=1.6, bump=0.8))
    steel = mat('steel', (0.35, 0.35, 0.36), 0.4, metal=0.9)
    for i, (x, y, tint) in enumerate(((3.2, 9, (0.30, 0.02, 0.025)), (-6.6, 13, (0.05, 0.08, 0.16)), (4.0, 20, (0.16, 0.16, 0.17)), (-7.0, 25, (0.20, 0.03, 0.03)))):
        roof = mat('awning%d' % i, tint, 0.6)
        w, d, h = 6.0, 5.0, 2.9
        put('roof', [(-w / 2, -d / 2, h), (w / 2, -d / 2, h), (w / 2, d / 2, h), (-w / 2, d / 2, h), (0, 0, h + 1.2)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], roof, (x, y, 0))
        cube(x, y - d / 2, h - 0.17, w, 0.03, 0.36, roof)
        cube(x, y + d / 2, 1.45, w, 0.03, 2.9, roof)
        for a in (-1, 1):
            for b in (-1, 1):
                cube(x + a * w / 2, y + b * d / 2, h / 2, 0.06, 0.06, h, steel)
        lamp('AREA', (x, y, 2.75), 260 if i == 0 else 160, (1.0, 0.90, 0.74), at=(x, y, 0), size=2.4)
        cube(x, y, 2.80, 1.6, 0.14, 0.05, mat('strip', (1.0, 0.93, 0.80), 0.5, glow=9))
        car((x + 0.2, y + 0.2, 0.22), yaw=168 if i % 2 else 196, paint=((0.55, 0.56, 0.58), (0.06, 0.10, 0.28), (0.5, 0.05, 0.04), (0.5, 0.5, 0.5))[i])
    person((0.35, 7.4, 0), yaw=-30, pose='stand', hood=True)
    person((-0.55, 7.9, 0), yaw=50, pose='stand', hair=True, long=False, tall=1.7)
    person((5.0, 6.9, 0), yaw=120, pose='reach', long=False)
    for x, y in ((-2.4, 30), (9.5, 26)):
        v, f = tube((x, y, 0), (x, y, 8.5), 0.07, 0.05)
        put('mast', v, f, steel)
        cube(x, y - 0.1, 8.6, 1.2, 0.2, 0.5, mat('flood', (0.92, 0.96, 1.0), 0.5, glow=30))
        lamp('SPOT', (x, y - 0.3, 8.5), 26000, (0.86, 0.93, 1.0), at=(x * 0.3, 4, 0), angle=70, size=0.25)
    fog(0.026)
    if rain:
        flakes(rng, 2600, ((-7, 7), (0, 14), (0, 7)), 0.0026, 0.24, mat('rain', (0.8, 0.85, 1.0), 0.3))
    else:
        flakes(rng, 2200, ((-7, 7), (0, 16), (0, 7)), 0.014)
    camera((-0.6, -1.6, 1.30), (0.45, 10, 1.95), 31)


def service_snow():
    service()


def service_rain():
    service(rain=True)


# ---------------------------------------------------------------------- on a table
def desk(paper=None, turn=0.0, at=(0, 0), width=0.30, warm=(1.0, 0.70, 0.40), tone=(0.075, 0.040, 0.022)):
    """A dark table top under one lamp, a sheet on it."""
    cube(0, 0.4, -0.03, 3.2, 2.4, 0.06, mat('desktop', tone, 0.35, noise=0.35, scale=5, bump=0.15), bevel=0.01)
    if paper:
        p = os.path.join(OUT, 'paper-%s.png' % paper)
        i = bpy.data.images.load(p)
        h = width * i.size[1] / i.size[0]
        n = 14
        v = [((a / n - 0.5) * width, (b / n - 0.5) * h, 0.0015 + 0.010 * (abs(a / n - 0.5) * 2) ** 3 * (1 if b > n / 2 else 0.4)) for b in range(n + 1) for a in range(n + 1)]
        f = [(b * (n + 1) + a, b * (n + 1) + a + 1, (b + 1) * (n + 1) + a + 1, (b + 1) * (n + 1) + a) for b in range(n) for a in range(n)]
        o = put('sheet', v, f, mat('sheet' + paper, (1, 1, 1), 0.8, image=p), (at[0], at[1], 0.001), (0, 0, math.radians(turn)), smooth=True)
        uv = o.data.uv_layers.new()
        for l in o.data.loops:
            a, b = l.vertex_index % (n + 1), l.vertex_index // (n + 1)
            uv.data[l.index].uv = (a / n, b / n)
    lamp('SPOT', (-0.42, 0.55, 0.72), 34, warm, at=(at[0] + 0.02, at[1] + 0.02, 0), angle=62, size=0.05, blend=0.8)
    lamp('AREA', (1.4, -0.6, 1.4), 2.2, (0.40, 0.55, 1.0), at=(0, 0.2, 0), size=1.4)


def pen(x, y, turn):
    a = math.radians(turn)
    d = Vector((math.cos(a), math.sin(a), 0))
    p = Vector((x, y, 0.008))
    for q, r, l, r2, m in ((0, 0.0052, 0.095, 0.0058, mat('penbody', (0.01, 0.01, 0.012), 0.15)), (0.095, 0.0058, 0.04, 0.0045, mat('pencap', (0.01, 0.01, 0.012), 0.15)),
                           (-0.022, 0.0012, 0.022, 0.0050, mat('brass', (0.65, 0.42, 0.16), 0.3, metal=0.9))):
        v, f = tube(p + d * q, p + d * (q + l), r, r2, 16)
        put('pen', v, f, m, smooth=True)


def list_():
    desk('statement', turn=-9, at=(0.05, 0.03))
    model('desk_lamp_arm_01', (-0.52, 0.62, 0), 40)
    cube(0.42, 0.10, 0.012, 0.11, 0.07, 0.022, mat('cassbox', (0.02, 0.02, 0.022), 0.25), (0, 0, 0.4), 0.003)
    camera((0.20, -0.40, 0.30), (0.05, 0.075, 0.0), 40, f=2.4, focus=0.50)


def form():
    desk('form_blank', turn=6, at=(0.02, 0.02), warm=(0.80, 0.90, 1.0), tone=(0.20, 0.20, 0.21))
    pen(0.10, -0.075, 38)
    camera((-0.16, -0.36, 0.26), (0.02, 0.02, 0.0), 42, f=2.4, focus=0.44)


def tape():
    desk(None, warm=(1.0, 0.62, 0.32))
    model('portable_cassette_player', (0.05, 0.16, 0), -14)
    # (the cassette itself, a label on it in his father's hand)
    a = 0.28
    cube(-0.115, 0.03, 0.007, 0.100, 0.064, 0.012, mat('shell', (0.030, 0.028, 0.026), 0.35), (0, 0, a), 0.0015)
    cube(-0.115 - 0.004 * math.sin(a), 0.03 + 0.004, 0.0135, 0.086, 0.040, 0.0006, mat('label', (0.72, 0.64, 0.46), 0.9), (0, 0, a))
    cube(-0.115, 0.028, 0.0141, 0.040, 0.012, 0.0006, mat('window', (0.02, 0.02, 0.02), 0.1), (0, 0, a))
    for s in (-1, 1):
        x, y = -0.115 + s * 0.0215 * math.cos(a), 0.029 + s * 0.0215 * math.sin(a)
        v, f = tube((x, y, 0.013), (x, y, 0.0148), 0.0056, 0.0056, 18)
        put('hub', v, f, mat('hub', (0.75, 0.73, 0.68), 0.5))
    c = bpy.data.curves.new('n', 'FONT')
    c.body, c.size, c.align_x, c.align_y = "21.11.93", 0.0135, 'CENTER', 'CENTER'
    try:
        c.font = bpy.data.fonts.load(r'C:\Windows\Fonts\segoesc.ttf')
    except RuntimeError:
        pass
    o = bpy.data.objects.new('n', c)
    o.data.materials.append(mat('ink', (0.02, 0.03, 0.10), 0.9))
    o.location, o.rotation_euler = (-0.115 - 0.013 * math.sin(a), 0.03 + 0.0145 * math.cos(a), 0.0140), (0, 0, a)
    S.collection.objects.link(o)
    lamp('SPOT', (0.55, -0.35, 0.60), 14, (1.0, 0.66, 0.38), at=(0.05, 0.16, 0.05), angle=40, size=0.05)
    camera((-0.24, -0.26, 0.21), (-0.035, 0.085, 0.022), 40, f=3.2, focus=0.38)


def typewriter():
    """Seen over its keys: the sheet in it, one line typed."""
    shell, chrome = mat('shellgreen', (0.045, 0.065, 0.058), 0.42, noise=0.15, scale=20), mat('chrome', (0.7, 0.7, 0.7), 0.2, metal=1.0)
    desk(None, warm=(1.0, 0.72, 0.42))
    put('case', [(-0.17, -0.02, 0.0), (0.17, -0.02, 0.0), (0.17, 0.28, 0.0), (-0.17, 0.28, 0.0), (-0.17, -0.02, 0.022), (0.17, -0.02, 0.022), (0.17, 0.13, 0.075), (-0.17, 0.13, 0.075),
                 (0.17, 0.28, 0.095), (-0.17, 0.28, 0.095)],
        [(0, 3, 2, 1), (0, 1, 5, 4), (4, 5, 6, 7), (7, 6, 8, 9), (2, 3, 9, 8), (1, 2, 8, 6, 5), (3, 0, 4, 7, 9)], shell)
    rows = ('1234567890-', 'QWERTYUIOP', 'ASDFGHJKL;', 'ZXCVBNM,.?')
    black = mat('key', (0.012, 0.012, 0.013), 0.35)
    white = mat('letter', (0.85, 0.82, 0.74), 0.6, glow=0.15)
    for r, row in enumerate(rows):
        y, zz = 0.105 - r * 0.027, 0.084 - r * 0.0105
        for i, ch in enumerate(row):
            x = (i - 5) * 0.0265 + (0, 0.008, 0.014, 0.022)[r]
            v, f = tube((x, y, zz - 0.03), (x, y, zz), 0.0025, 0.0025, 6)
            put('stem', v, f, chrome)
            v, f = tube((x, y, zz), (x, y - 0.0012, zz + 0.0045), 0.0098, 0.0098, 22)
            put('key', v, f, black, smooth=False)
            v, f = tube((x, y, zz + 0.0005), (x, y - 0.0012, zz + 0.0038), 0.0106, 0.0106, 22)
            put('ring', v, f, chrome)
            c = bpy.data.curves.new('k', 'FONT')
            c.body, c.size, c.align_x, c.align_y = ch, 0.0105, 'CENTER', 'CENTER'
            o = bpy.data.objects.new('k', c)
            o.data.materials.append(white)
            o.location, o.rotation_euler = (x, y - 0.0012, zz + 0.0050), (math.radians(14), 0, 0)
            S.collection.objects.link(o)
    v, f = tube((-0.05, -0.012, 0.043), (0.09, -0.012, 0.043), 0.006, 0.006)
    put('space', v, f, black, smooth=True)
    v, f = tube((-0.185, 0.235, 0.125), (0.185, 0.235, 0.125), 0.021, 0.021, 28)
    put('platen', v, f, mat('platen', (0.015, 0.015, 0.016), 0.6), smooth=True)
    for s in (-1, 1):
        v, f = tube((s * 0.185, 0.235, 0.125), (s * 0.208, 0.235, 0.125), 0.017, 0.017, 20)
        put('knob', v, f, black)
    p = os.path.join(OUT, 'paper-typed.png')
    w, h = 0.21, 0.15
    v = [(-w / 2, 0.2125, 0.128), (w / 2, 0.2125, 0.128), (w / 2, 0.232, 0.128 + h), (-w / 2, 0.232, 0.128 + h)]
    o = put('sheet', v, [(0, 1, 2, 3)], mat('typed', (1, 1, 1), 0.85, image=p))
    uv = o.data.uv_layers.new()
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    v, f = tube((-0.13, 0.2085, 0.150), (0.13, 0.2085, 0.150), 0.0022, 0.0022)
    put('bail', v, f, chrome)
    lamp('SPOT', (-0.42, -0.30, 0.62), 26, (1.0, 0.72, 0.42), at=(0.0, 0.16, 0.12), angle=44, size=0.04)
    camera((-0.085, -0.190, 0.300), (0.004, 0.165, 0.158), 36, f=4.0, focus=0.42)


def police():
    """The interview room: a table, two chairs, one lamp, a recorder's red light."""
    wall = mat('pwall', (0.10, 0.12, 0.125), 0.8, noise=0.12, scale=1.2)
    cube(0, 3.2, 1.4, 9, 0.1, 2.8, wall)
    cube(-3.4, 0, 1.4, 0.1, 7, 2.8, wall)
    cube(3.4, 0, 1.4, 0.1, 7, 2.8, wall)
    cube(0, 0, -0.05, 9, 9, 0.1, mat('lino', (0.055, 0.060, 0.062), 0.22, noise=0.3, scale=2))
    cube(0, 3.14, 1.62, 2.3, 0.03, 0.95, mat('mirror', (0.012, 0.016, 0.020), 0.04, metal=0.6))
    for x, z0, w, h in ((0, 2.12, 2.4, 0.05), (0, 1.12, 2.4, 0.05), (-1.18, 1.62, 0.05, 1.05), (1.18, 1.62, 0.05, 1.05)):
        cube(x, 3.12, z0, w, 0.06, h, mat('steel', (0.35, 0.35, 0.36), 0.4, metal=0.9))
    cube(0, 1.0, 0.74, 1.5, 0.80, 0.035, mat('ptable', (0.16, 0.15, 0.14), 0.35), bevel=0.006)
    for x in (-0.68, 0.68):
        for y in (0.67, 1.33):
            cube(x, y, 0.36, 0.045, 0.045, 0.73, mat('steel', (0.35, 0.35, 0.36), 0.4, metal=0.9))
    model('SchoolChair_01', (-0.05, 1.95, 0), 0)
    model('SchoolChair_01', (0.25, 0.10, 0), 205)
    cube(0.52, 1.1, 0.79, 0.24, 0.16, 0.07, mat('recorder', (0.02, 0.02, 0.022), 0.4), bevel=0.006)
    cube(0.45, 1.018, 0.80, 0.012, 0.004, 0.012, mat('led', (1.0, 0.03, 0.02), 0.4, glow=30))
    cube(-0.28, 0.98, 0.759, 0.21, 0.297, 0.002, mat('white', (0.75, 0.75, 0.72), 0.8), (0, 0, 0.25))
    model('hanging_industrial_lamp', (0, 1.05, 3.20), 0)
    lamp('SPOT', (0, 1.05, 1.80), 170, (0.86, 0.94, 1.0), at=(0, 1.05, 0), angle=104, size=0.08, blend=0.55)
    lamp('POINT', (2.9, 2.6, 2.3), 30, (0.10, 0.25, 1.0), size=0.3)
    lamp('AREA', (-2.8, -2.4, 2.6), 26, (0.55, 0.70, 1.0), at=(0, 1.5, 0.8), size=1.5, vol=0.2)
    fog(0.035, box=(6.7, 6.4, 2.8), at=(0, 0, 1.4))
    camera((-1.35, -2.3, 1.38), (0.10, 1.2, 0.98), 32)


# ---------------------------------------------------------------------- panoramas
def room():
    panorama('hotel_room', 0, 0.55)
    camera((0, 0, 0), (-0.42, -0.91, -0.20), 20)


def hospital():
    panorama('hospital_room_2', 0, 0.5)
    camera((0, 0, 0), (0.53, -0.85, -0.03), 21)


def seafront():
    panorama('small_harbour_sunset', 0, 0.7)
    camera((0, 0, 0), (0.4, -0.9, 0.02), 24)


SPECIAL = {'board': board_, 'list': list_}
for name in NAMES:
    fresh()
    (SPECIAL.get(name) or globals()[name])()
    S.render.filepath = os.path.join(OUT, name + '.png')
    S.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True)
    print('DONE', name, flush=True)
