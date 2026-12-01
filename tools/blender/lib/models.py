"""
Icon models: one builder per object. Each takes the item from items.json and
builds into the subject collection at roughly unit scale; build.py then
normalises the size, frames it, and lights it.
"""
import math

from mathutils import Vector

from core import (
    box, cyl, emissive_pattern, hexrgb, ico, lathe, mat, place, prism, seeded, sphere,
    star_points, circle_points, torus, tube, displace, bevel, subsurf,
)
import cookies

BUILDERS = {}


def builder(name):
    def wrap(fn):
        BUILDERS[name] = fn
        return fn
    return wrap


def build(item, items):
    fn = BUILDERS.get(item['model'])
    if fn is None:
        raise KeyError(f"no builder for model {item['model']!r} ({item['key']})")
    return fn(item['params'], item, items)


@builder('building')
def _building(p, item, items):
    import buildings
    buildings.build_building(p['id'], 2, 'icon')


@builder('cookie')
def _cookie(p, item, items):
    skin = next(s for s in items['skins'] if s['id'] == p['skin'])
    cookies.build_cookie(skin['id'], skin['colors'], key=item['key'])


# ---------------------------------------------------------------------------
# Small shared parts
# ---------------------------------------------------------------------------

GLOVE = '#f3efe6'


def capsule(a, b, r, material, name='capsule'):
    """A rounded rod from a to b: a tube with a ball on each end."""
    a, b = Vector(a), Vector(b)
    tube([a, (a + b) / 2, b], r, material, name=name)
    sphere(r, material, loc=a, segs=24)
    sphere(r, material, loc=b, segs=24)


def finger(base, direction, length, r, material, curl=0.0):
    """A finger from `base`: two segments, the second bent by `curl` (0 straight, 1 folded)."""
    base = Vector(base)
    d = Vector(direction).normalized()
    mid = base + d * length * 0.55
    # bend toward the palm side (-y)
    bent = (d * math.cos(curl * 1.6) + Vector((0, -1, 0)) * math.sin(curl * 1.6)).normalized()
    tip = mid + bent * length * 0.45
    tube([base, mid, tip], r, material, name='finger')
    sphere(r, material, loc=tip, segs=20)
    sphere(r * 1.02, material, loc=base, segs=20)


def hand(x=0.0, tilt=0.0, pose='open', mirror=1, material=None):
    """A baker's glove. Poses: open, point, thumb, peace, raised."""
    m = material or mat('cloth', GLOVE)
    s = mirror
    palm = box((0.78, 0.32, 0.8), m, loc=(x, 0, 0.55), bev=0.14)
    subsurf(palm, 1)
    cuff = torus(0.36, 0.09, mat('cloth', '#e7dcc8'), loc=(x, 0, 0.12), rot=(0, 0, 0), scale=(1.05, 0.55, 1))
    cyl(0.33, 0.25, mat('cloth', '#e7dcc8'), loc=(x, 0, 0.0), segs=40, bev=0.04)
    tips = {
        'open': [(-0.28, 0.0, 0.62, 0.0), (-0.1, 0, 0.72, 0.0), (0.09, 0, 0.66, 0.0), (0.27, 0, 0.54, 0.0)],
        'raised': [(-0.28, 0.0, 0.62, 0.0), (-0.1, 0, 0.72, 0.0), (0.09, 0, 0.66, 0.0), (0.27, 0, 0.54, 0.0)],
        'point': [(-0.28, 0, 0.32, 1.0), (-0.1, 0, 0.36, 1.0), (0.09, 0, 0.74, 0.0), (0.27, 0, 0.3, 1.0)],
        'peace': [(-0.28, 0, 0.32, 1.0), (-0.1, 0, 0.36, 1.0), (0.04, 0, 0.72, 0.0), (0.24, 0, 0.66, 0.0)],
        'thumb': [(-0.28, 0, 0.34, 1.0), (-0.1, 0, 0.36, 1.0), (0.09, 0, 0.36, 1.0), (0.27, 0, 0.32, 1.0)],
    }[pose]
    for (fx, _, length, curl) in tips:
        spread = fx * (0.9 if pose in ('open', 'raised') else 0.25)
        if pose == 'peace' and length > 0.6:
            spread = (fx - 0.14) * 1.8
        finger((x + fx * s, 0, 0.92), (spread * s, 0, 1), length, 0.095, m, curl)
    # thumb
    if pose == 'thumb':
        # built pointing along -x; the caller turns the fist on its side so it points up
        finger((x - 0.4 * s, 0.02, 0.82), (-1, 0, 0.12), 0.6, 0.11, m, 0.0)
    else:
        finger((x - 0.38 * s, 0.02, 0.48), (-0.9 * s, 0, 0.6), 0.48, 0.1, m, 0.15 if pose == 'open' else 0.7)


def mini_cookie(loc, r=0.2, rot=(0, 0, 0), key='mini'):
    """A small cookie as a part of another model (rain, jars, a can's label)."""
    rng = seeded('mini', key, loc)
    d = cyl(r, r * 0.32, mat('dough', '#e3a65e', dark='#a86a2e'), loc=loc, rot=rot, segs=32, bev=r * 0.12)
    displace(d, strength=r * 0.05, scale=0.2)
    m = mat('chocolate', '#2a1508')
    import mathutils
    rotm = mathutils.Euler([math.radians(a) for a in rot]).to_matrix()
    for i in range(4):
        a = rng.uniform(0, 6.28)
        rr = rng.uniform(0.1, 0.6) * r
        off = rotm @ Vector((rr * math.cos(a), rr * math.sin(a), r * 0.17))
        ico(r * 0.17, m, loc=Vector(loc) + off, sub=1, scale=(1, 1, 0.6), rot=rot)


def soil_mound(r=0.55, h=0.16):
    lathe([(0, 0), (r, 0), (r * 0.85, h * 0.6), (r * 0.5, h), (0, h * 1.05)], mat('soil', '#6b4a2e'), segs=48, name='soil')


def heightmap(path):
    """Grey height map from a rasterised SVG: the outline from alpha, detail from brightness."""
    import os
    from PIL import Image, ImageFilter
    out = path.replace('.png', '.height.png')
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(path):
        im = Image.open(path).convert('RGBA')
        r, g, b, a = im.split()
        lum = Image.merge('RGB', (r, g, b)).convert('L')
        px_a, px_l = a.load(), lum.load()
        h = Image.new('L', im.size, 0)
        ph = h.load()
        for y in range(im.size[1]):
            for x in range(im.size[0]):
                al = px_a[x, y] / 255
                ph[x, y] = int(255 * al * (0.55 + 0.45 * px_l[x, y] / 255))
        h = h.filter(ImageFilter.GaussianBlur(2.2))
        h.save(out)
    return out


def relief_disc(height_png, material, radius=0.78, strength=0.07, res=180):
    """A round face embossed from a height map, sitting on z=0 facing +z."""
    import bmesh as _bm
    import bpy
    bm = _bm.new()
    uv = bm.loops.layers.uv.new('UVMap')
    _bm.ops.create_grid(bm, x_segments=res, y_segments=res, size=radius, calc_uvs=True)
    kill = [v for v in bm.verts if v.co.xy.length > radius]
    _bm.ops.delete(bm, geom=kill, context='VERTS')
    from core import _obj_from_bm
    o = _obj_from_bm(bm, 'relief', material)
    tex = bpy.data.textures.new('relief', 'IMAGE')
    tex.image = bpy.data.images.load(height_png)
    tex.extension = 'CLIP'
    md = o.modifiers.new('disp', 'DISPLACE')
    md.texture = tex
    md.texture_coords = 'UV'
    md.strength = strength
    md.mid_level = 0.0
    md.direction = 'Z'
    return o


# ---------------------------------------------------------------------------
# Click upgrades
# ---------------------------------------------------------------------------

@builder('hand')
def _hand(p, item, items):
    import bpy
    if p.get('pair'):
        from core import subject_objects, link
        # Open hands (Divine Fingers, a prestige upgrade) are gilded, so the pair
        # cannot be mistaken for the cheering white gloves.
        glove = mat('metal', '#f1c24a', rough=0.22) if p['pose'] == 'open' else None
        # each glove built at the origin and then swung out, like a cheer
        for sign in (-1, 1):
            before = set(subject_objects())
            hand(0.0, pose=p['pose'], mirror=-sign, material=glove)
            pivot = bpy.data.objects.new('pivot', None)
            link(pivot)
            for o in set(subject_objects()) - before:
                o.parent = pivot
            pivot.location = (sign * 0.62, 0, 0)
            pivot.rotation_euler = (0, math.radians(16 * sign), 0)
    else:
        from core import subject_objects, link
        hand(0.0, pose=p['pose'])
        if p['pose'] == 'thumb':
            pivot = bpy.data.objects.new('pivot', None)
            link(pivot)
            for o in subject_objects():
                o.parent = pivot
            pivot.rotation_euler = (0, math.radians(90), math.radians(-25))


@builder('dumbbell')
def _dumbbell(p, item, items):
    steel = mat('metal', '#9aa3ad', rough=0.3)
    plate = mat('metal', '#2b2f36', rough=0.45)
    cyl(0.07, 2.0, steel, rot=(0, 90, 0), segs=24)
    cyl(0.11, 0.8, mat('rubber', '#1c1c1f'), rot=(0, 90, 0), segs=32)
    for sx in (-1, 1):
        for k, (r, w) in enumerate([(0.46, 0.16), (0.38, 0.12)]):
            cyl(r, w, plate, loc=(sx * (0.55 + k * 0.15), 0, 0), rot=(0, 90, 0), segs=48, bev=0.025)
        cyl(0.12, 0.08, steel, loc=(sx * 0.82, 0, 0), rot=(0, 90, 0), segs=24)


@builder('mouse')
def _mouse(p, item, items):
    body = sphere(0.5, mat('plastic', '#eef0f3', rough=0.25), scale=(0.62, 0.95, 0.42), segs=64)
    body.location.z = 0.12
    box((0.012, 0.6, 0.05), mat('plastic', '#9aa0a8'), loc=(0, -0.2, 0.33), bev=0.004)
    cyl(0.055, 0.04, mat('rubber', '#3b3f46'), loc=(0, -0.22, 0.36), rot=(0, 90, 0), segs=24, bev=0.01)
    tube([Vector((0, -0.5, 0.18)), Vector((0, -0.85, 0.12)), Vector((0.3, -1.1, 0.05)), Vector((0.5, -1.15, 0.03))], 0.03, mat('rubber', '#d8dbe0'))


@builder('bolt')
def _bolt(p, item, items):
    pts = [(-0.15, 1.0), (0.45, 1.0), (0.12, 0.18), (0.5, 0.18), (-0.35, -1.1), (-0.05, -0.1), (-0.45, -0.1)]
    prism(pts, 0.22, mat('glaze', '#ffbf00'), rot=(90, 0, 0), bev=0.05)
    prism([(x * 0.62, y * 0.62 + 0.02) for x, y in pts], 0.26, mat('emit', '#fff07a', strength=1.6), loc=(0, -0.01, 0), rot=(90, 0, 0), bev=0.03)


# ---------------------------------------------------------------------------
# Cookie upgrades
# ---------------------------------------------------------------------------

@builder('honeypot')
def _honeypot(p, item, items):
    pot = mat('ceramic', '#c47a2c')
    lathe([(0, 0), (0.45, 0), (0.62, 0.3), (0.66, 0.55), (0.55, 0.85), (0.42, 0.95), (0.44, 1.02), (0.0, 1.02)], pot, segs=64)
    lathe([(0, 1.0), (0.46, 1.0), (0.48, 1.06), (0.3, 1.14), (0.0, 1.16)], mat('wood', '#a0703a'), segs=48)
    honey = mat('glaze', '#e7a51c')
    for a, ln in ((0.3, 0.42), (1.5, 0.28), (2.6, 0.5)):
        x, y = 0.47 * math.cos(a), 0.47 * math.sin(a)
        tube([Vector((x, y, 1.0)), Vector((x * 1.25, y * 1.25, 0.93)), Vector((x * 1.32, y * 1.32, 1.0 - ln))], 0.05, honey, taper=[1, 1, 1.4])
        sphere(0.07, honey, loc=(x * 1.32, y * 1.32, 1.0 - ln), segs=20)
    tube([Vector((0.2, 0.1, 1.1)), Vector((0.6, 0.3, 1.5)), Vector((0.85, 0.45, 1.75))], 0.035, mat('wood', '#b07c42'))
    for k in range(3):
        cyl(0.1 - 0.015 * k, 0.05, mat('wood', '#b07c42'), loc=(0.2 + 0.05 * k, 0.1 + 0.025 * k, 1.13 + 0.06 * k), rot=(-20, 30, 0), segs=24)


@builder('nut')
def _nut(p, item, items):
    shell = sphere(0.6, mat('ceramic', '#7a4a24'), scale=(1, 1, 0.92), segs=64)
    shell.location.z = 0.6
    displace(shell, strength=0.02, scale=0.25)
    cap = lathe([(0, 0.0), (0.42, 0.0), (0.5, 0.12), (0.4, 0.22), (0, 0.24)], mat('dough', '#e9d2a6', dark='#cfae7a'), segs=48)
    cap.location.z = 0.0
    tube([Vector((0, 0, 1.12)), Vector((0.04, 0.02, 1.22)), Vector((0.08, 0.05, 1.28))], 0.03, mat('wood', '#5a3a1a'))


@builder('cake')
def _cake(p, item, items):
    sponge = mat('dough', '#f2d39c', dark='#d8ad6a')
    frost = mat('glaze', '#ffd2e3')
    cyl(0.9, 0.55, sponge, loc=(0, 0, 0.28), segs=64, bev=0.04)
    cyl(0.92, 0.12, frost, loc=(0, 0, 0.58), segs=64, bev=0.05)
    cyl(0.6, 0.4, sponge, loc=(0, 0, 0.84), segs=64, bev=0.04)
    cyl(0.62, 0.1, frost, loc=(0, 0, 1.06), segs=64, bev=0.04)
    rng = seeded('cake')
    for i in range(14):
        a = i / 14 * 6.283
        tube([Vector((0.91 * math.cos(a), 0.91 * math.sin(a), 0.6)), Vector((0.93 * math.cos(a), 0.93 * math.sin(a), 0.6 - rng.uniform(0.12, 0.28)))], 0.045, frost)
    for i, c in enumerate(['#7bdff2', '#ffd166', '#ff6b6b']):
        a = i * 2.1 + 0.3
        x, y = 0.3 * math.cos(a), 0.3 * math.sin(a)
        cyl(0.04, 0.32, mat('glaze', c), loc=(x, y, 1.27), segs=16, bev=0.01)
        sphere(0.05, mat('emit', '#ffb347', strength=8), loc=(x, y, 1.47), scale=(1, 1, 1.6), segs=16)
    for i in range(6):
        a = i / 6 * 6.283 + 0.4
        sphere(0.07, mat('glaze', '#c8102e'), loc=(0.48 * math.cos(a), 0.48 * math.sin(a), 1.14), segs=20)


@builder('lollipop')
def _lollipop(p, item, items):
    disc = cyl(0.62, 0.16, mat('glaze', '#fff4f7'), loc=(0, 0, 1.3), rot=(80, 0, 0), segs=64, bev=0.06)
    pts = []
    for i in range(60):
        a = i * 0.36
        r = 0.04 + 0.0095 * i
        pts.append(Vector((r * math.cos(a), -0.075, 1.3 + r * math.sin(a))))
    import mathutils
    rot = mathutils.Euler((math.radians(-10), 0, 0)).to_matrix()
    pts = [Vector((v.x, 0, 1.3)) + rot @ (v - Vector((v.x, 0, 1.3))) for v in pts]
    tube(pts, 0.045, mat('glaze', '#e8364f'))
    cyl(0.04, 1.3, mat('plastic', '#ffffff', rough=0.5), loc=(0, 0.05, 0.62), segs=16)


@builder('mooncake')
def _mooncake(p, item, items):
    lobes = lambda a, z: 1 + 0.06 * math.cos(12 * a)
    lathe([(0, 0), (0.85, 0), (0.92, 0.08), (0.92, 0.42), (0.86, 0.5), (0, 0.52)], mat('dough', '#d9913f', dark='#9a5a1e'), segs=96, wobble=lobes)
    emb = mat('dough', '#b8702c', dark='#8a4a14')
    torus(0.55, 0.035, emb, loc=(0, 0, 0.52), scale=(1, 1, 0.6))
    torus(0.3, 0.03, emb, loc=(0, 0, 0.53), scale=(1, 1, 0.6))
    for i in range(8):
        a = i / 8 * 6.283
        sphere(0.06, emb, loc=(0.42 * math.cos(a), 0.42 * math.sin(a), 0.53), scale=(1.6, 0.7, 0.5), rot=(0, 0, math.degrees(a)), segs=16)
    sphere(0.1, emb, loc=(0, 0, 0.54), scale=(1, 1, 0.5), segs=24)


@builder('gingerbread')
def _gingerbread(p, item, items):
    dough = mat('dough', '#b8682a', dark='#7a3e12', mottle=6)
    icing = mat('glaze', '#ffffff')
    th = 0.22
    parts = [
        ('c', (0, 0.95), 0.36),
        ('c', (0, 0.25), 0.42),
        ('cap', (-0.35, 0.45), (-0.8, 0.25), 0.17),
        ('cap', (0.35, 0.45), (0.8, 0.25), 0.17),
        ('cap', (-0.2, -0.05), (-0.42, -0.62), 0.19),
        ('cap', (0.2, -0.05), (0.42, -0.62), 0.19),
    ]
    for prt in parts:
        if prt[0] == 'c':
            cyl(prt[2], th, dough, loc=(prt[1][0], prt[1][1], 0), segs=48, bev=0.06)
        else:
            a, b, r = Vector((*prt[1], 0)), Vector((*prt[2], 0)), prt[3]
            capsule(a, b, r, dough)
    # squash the capsules flat like dough: scale whole subject in z later via root
    for (x, y) in [(-0.12, 1.02), (0.12, 1.02)]:
        sphere(0.045, mat('chocolate', '#1a0c06'), loc=(x, y, th / 2 + 0.01), scale=(1, 1, 0.6), segs=16)
    tube([Vector((-0.14, 0.86, th / 2 + 0.01)), Vector((0, 0.8, th / 2 + 0.01)), Vector((0.14, 0.86, th / 2 + 0.01))], 0.022, icing)
    for k, c in enumerate(['#e8364f', '#2fbf71', '#e8364f']):
        sphere(0.06, mat('glaze', c), loc=(0, 0.45 - k * 0.22, th / 2 + 0.02), scale=(1, 1, 0.6), segs=16)
    for sx in (-1, 1):
        tube([Vector((sx * 0.55, 0.42, th / 2 + 0.02)), Vector((sx * 0.62, 0.32, th / 2 + 0.02)), Vector((sx * 0.7, 0.36, th / 2 + 0.02)), Vector((sx * 0.76, 0.26, th / 2 + 0.02))], 0.02, icing)
        tube([Vector((sx * 0.26, -0.5, th / 2 + 0.02)), Vector((sx * 0.36, -0.46, th / 2 + 0.02)), Vector((sx * 0.4, -0.56, th / 2 + 0.02))], 0.02, icing)
    from core import subject_objects
    import bpy
    root = bpy.data.objects.new('gb', None)
    from core import link
    link(root)
    for o in subject_objects():
        o.parent = root
    root.scale = (1, 1, 0.55)
    root.rotation_euler = (math.radians(62), 0, 0)
    bpy.context.view_layer.update()


@builder('blackhole')
def _blackhole(p, item, items):
    sphere(0.42, mat('plastic', '#020203', rough=0.05), loc=(0, 0, 0.6), segs=64)
    # the accretion disc lies nearly flat, so it reads edge-on round the hole
    torus(0.72, 0.13, mat('emit', '#ff6a00', strength=1.8), loc=(0, 0, 0.6), rot=(12, 0, 18), scale=(1, 1, 0.1))
    torus(0.92, 0.07, mat('emit', '#9a2cff', strength=1.4), loc=(0, 0, 0.6), rot=(12, 0, 18), scale=(1, 1, 0.1))
    torus(0.46, 0.025, mat('emit', '#ffd27a', strength=3), loc=(0, 0, 0.6), rot=(0, 0, 0))


@builder('candy')
def _candy(p, item, items):
    body = sphere(0.45, mat('glaze', '#e8364f'), scale=(1.15, 0.8, 0.8), segs=48)
    body.location.z = 0.45
    for k in range(-2, 3):
        torus(0.36 - abs(k) * 0.06, 0.035, mat('glaze', '#ffffff'), loc=(k * 0.16, 0, 0.45), rot=(0, 90, 0), scale=(1, 0.8, 0.8))
    wrap = mat('glass', '#ffd2dc', rough=0.15)
    for sx in (-1, 1):
        cone = cyl(0.36, 0.42, wrap, loc=(sx * 0.68, 0, 0.45), rot=(0, sx * 90, 0), r2=0.05, segs=32, bev=0.0)
        displace(cone, strength=0.06, scale=0.08)
        cyl(0.07, 0.08, wrap, loc=(sx * 0.48, 0, 0.45), rot=(0, 90, 0), segs=24, bev=0.0)


# ---------------------------------------------------------------------------
# Research
# ---------------------------------------------------------------------------

@builder('dna')
def _dna(p, item, items):
    a_pts, b_pts = [], []
    for i in range(40):
        t = i / 39
        ang = t * 4 * math.pi
        z = t * 2.0
        a_pts.append(Vector((0.42 * math.cos(ang), 0.42 * math.sin(ang), z)))
        b_pts.append(Vector((0.42 * math.cos(ang + math.pi), 0.42 * math.sin(ang + math.pi), z)))
    tube(a_pts, 0.06, mat('glaze', '#4cc9f0'))
    tube(b_pts, 0.06, mat('glaze', '#ff6bb5'))
    cols = ['#ffd166', '#06d6a0', '#ff6b6b', '#b388ff']
    for i in range(2, 38, 3):
        a, b = a_pts[i], b_pts[i]
        mid = (a + b) / 2
        tube([a, mid], 0.035, mat('ceramic', cols[i % 4]))
        tube([mid, b], 0.035, mat('ceramic', cols[(i + 1) % 4]))


@builder('alarmclock')
def _alarmclock(p, item, items):
    red = mat('metal', '#d13b3b', rough=0.3)
    body = cyl(0.62, 0.32, red, loc=(0, 0, 0.75), rot=(90, 0, 0), segs=64, bev=0.06)
    cyl(0.52, 0.04, mat('ceramic', '#fbf8f0'), loc=(0, -0.16, 0.75), rot=(90, 0, 0), segs=64, bev=0.01)
    torus(0.54, 0.035, mat('metal', '#d9dde3'), loc=(0, -0.17, 0.75), rot=(90, 0, 0))
    hand_m = mat('plastic', '#1d1f24')
    box((0.04, 0.02, 0.36), hand_m, loc=(0, -0.19, 0.88), bev=0.008)
    box((0.04, 0.02, 0.26), hand_m, loc=(0.1, -0.19, 0.72), rot=(0, 60, 0), bev=0.008)
    for i in range(12):
        a = i / 12 * 6.283
        box((0.025, 0.01, 0.07), hand_m, loc=(0.44 * math.sin(a), -0.185, 0.75 + 0.44 * math.cos(a)), rot=(0, math.degrees(a), 0), bev=0.0)
    for sx in (-1, 1):
        s = sphere(0.24, mat('metal', '#e2e5ea', rough=0.2), loc=(sx * 0.42, 0.02, 1.36), segs=40)
        s.scale = (1, 1, 0.7)
        capsule((sx * 0.38, 0, 0.18), (sx * 0.5, 0, 0.0), 0.05, red)
    box((0.05, 0.05, 0.22), mat('metal', '#e2e5ea'), loc=(0, 0.02, 1.48), bev=0.01)


@builder('kitten')
def _kitten(p, item, items):
    face = p.get('face', 'calm')
    # Helpers, Workers, Managers: a different cat for each, so the three still
    # tell apart when blurred (the squint test), not just by their faces.
    coat = {'calm': '#f2a65a', 'smile': '#9aa3b2', 'hearts': '#f6f2ea'}[face]
    fur = mat('ceramic', coat)
    cream = mat('ceramic', '#fff1dc' if face != 'hearts' else '#ffffff')
    head = sphere(0.6, fur, loc=(0, 0, 0.6), scale=(1.12, 0.95, 0.92), segs=64)
    sphere(0.3, cream, loc=(0, -0.42, 0.45), scale=(1.15, 0.7, 0.75), segs=40)
    for sx in (-1, 1):
        cyl(0.26, 0.42, fur, loc=(sx * 0.42, 0, 1.12), rot=(0, sx * -18, 0), r2=0.02, segs=32, bev=0.03)
        cyl(0.15, 0.3, mat('ceramic', '#f6a6b8'), loc=(sx * 0.42, -0.08, 1.08), rot=(0, sx * -18, 0), r2=0.01, segs=24, bev=0.0)
    sphere(0.06, mat('glaze', '#f06292'), loc=(0, -0.62, 0.52), scale=(1.3, 0.8, 0.9), segs=20)
    face = p.get('face', 'calm')
    ink = mat('glaze', '#1a1a1a')
    for sx in (-1, 1):
        ex, ez = sx * 0.25, 0.72
        if face == 'calm':
            tube([Vector((ex - 0.1, -0.52, ez)), Vector((ex, -0.56, ez - 0.05)), Vector((ex + 0.1, -0.52, ez))], 0.022, ink)
        elif face == 'smile':
            sphere(0.09, ink, loc=(ex, -0.5, ez), scale=(1, 0.6, 1.2), segs=24)
            sphere(0.03, mat('emit', '#ffffff', strength=2), loc=(ex - 0.03, -0.56, ez + 0.04), segs=12)
        else:
            heart = [(0, -0.12), (0.12, 0.0), (0.1, 0.08), (0.05, 0.1), (0, 0.06), (-0.05, 0.1), (-0.1, 0.08), (-0.12, 0.0)]
            prism(heart, 0.05, mat('glaze', '#e8364f'), loc=(ex, -0.53, ez), rot=(90, 0, 0), bev=0.015, scale=(1.1, 1.1, 1))
        for k in (-1, 1):
            tube([Vector((sx * 0.25, -0.55, 0.47 + k * 0.03)), Vector((sx * 0.75, -0.45, 0.5 + k * 0.08))], 0.008, mat('plastic', '#ffffff'))
    if face != 'calm':
        tube([Vector((-0.13, -0.6, 0.41)), Vector((-0.06, -0.63, 0.36)), Vector((0, -0.62, 0.4)), Vector((0.06, -0.63, 0.36)), Vector((0.13, -0.6, 0.41))], 0.018, ink)
    if face == 'smile':
        # a worker's hard hat
        sphere(0.5, mat('plastic', '#ffc21a', rough=0.3), loc=(0, 0.05, 1.02), scale=(1.02, 1.0, 0.62), segs=48)
        cyl(0.62, 0.05, mat('plastic', '#ffc21a', rough=0.3), loc=(0, -0.02, 0.98), segs=48, bev=0.02)
    if face == 'hearts':
        # a manager: glasses and a dark tie under the chin
        for sx in (-1, 1):
            torus(0.13, 0.022, mat('metal', '#2a2d33'), loc=(sx * 0.25, -0.58, 0.72), rot=(90, 0, 0))
        prism([(-0.09, 0), (0.09, 0), (0.05, -0.42), (0, -0.5), (-0.05, -0.42)], 0.06, mat('cloth', '#23324f'), loc=(0, -0.42, 0.22), rot=(80, 0, 0), bev=0.01)
        box((0.5, 0.06, 0.08), mat('cloth', '#23324f'), loc=(0, -0.4, 0.24), bev=0.02)


@builder('milkglass')
def _milkglass(p, item, items):
    lathe([(0, 0), (0.42, 0), (0.46, 0.05), (0.52, 1.25), (0.49, 1.25), (0.44, 0.08), (0, 0.08)], mat('glass', '#f4fbff'), segs=64)
    lathe([(0, 0.08), (0.43, 0.08), (0.48, 1.0), (0.45, 1.03), (0, 1.04)], mat('ceramic', '#fbfaf5'), segs=64)
    mini_cookie((0.62, -0.3, 0.12), 0.32, rot=(0, -12, 0), key='milk')


@builder('microscope')
def _microscope(p, item, items):
    white = mat('plastic', '#eef0f3', rough=0.3)
    dark = mat('plastic', '#2a2d33', rough=0.35)
    box((1.0, 0.7, 0.14), white, loc=(0, 0, 0.07), bev=0.04)
    tube([Vector((0.3, 0.2, 0.1)), Vector((0.42, 0.25, 0.7)), Vector((0.2, 0.2, 1.25))], 0.11, white)
    box((0.6, 0.5, 0.06), dark, loc=(-0.05, -0.05, 0.55), bev=0.015)
    cyl(0.1, 0.55, dark, loc=(-0.05, 0.0, 1.05), rot=(-25, 0, 0), segs=32)
    cyl(0.07, 0.22, mat('metal', '#c9ced6'), loc=(-0.05, -0.05, 0.72), segs=24)
    cyl(0.07, 0.3, white, loc=(-0.05, 0.15, 1.42), rot=(-25, 0, 0), segs=24)
    cyl(0.12, 0.08, mat('metal', '#c9ced6'), loc=(0.42, 0.35, 0.85), rot=(0, 90, 0), segs=32)


# ---------------------------------------------------------------------------
# Prestige
# ---------------------------------------------------------------------------

@builder('sparkles')
def _sparkles(p, item, items):
    for (x, z, r) in [(0, 0.8, 0.75), (0.75, 1.45, 0.38), (-0.7, 1.35, 0.3)]:
        prism(star_points(4, r, r * 0.22), r * 0.22, mat('emit', '#fff0b0', strength=3), loc=(x, 0, z), rot=(90, 0, 0), bev=r * 0.06)
        prism(star_points(4, r * 0.75, r * 0.17), r * 0.3, mat('metal', '#ffd768', rough=0.15), loc=(x, 0.02, z), rot=(90, 0, 0), bev=r * 0.05)


@builder('pricetag')
def _pricetag(p, item, items):
    pts = [(-0.7, -0.45), (0.45, -0.45), (0.85, 0.0), (0.45, 0.45), (-0.7, 0.45)]
    prism(pts, 0.06, mat('paper', '#f4c95d'), rot=(70, 0, -12), bev=0.02)
    torus(0.07, 0.022, mat('metal', '#cfd4da'), loc=(0.48, -0.02, 0.0), rot=(70, 0, -12))
    tube([Vector((0.5, -0.02, 0.05)), Vector((0.9, 0.1, 0.5)), Vector((1.0, 0.3, 0.9))], 0.012, mat('cloth', '#b5332e'))
    mini_cookie((-0.15, -0.06, 0.02), 0.26, rot=(70, 0, -12), key='tag')


@builder('dreampillow')
def _dreampillow(p, item, items):
    pil = box((1.6, 1.1, 0.42), mat('cloth', '#b9b0e8'), loc=(0, 0, 0.3), bev=0.18)
    subsurf(pil, 2)
    displace(pil, strength=0.05, scale=0.5)
    # a crescent: the outer circle's arc, then back along the inner circle
    R, r, d = 0.42, 0.38, 0.2
    xi = (R * R - r * r + d * d) / (2 * d)
    yi = math.sqrt(R * R - xi * xi)
    a0 = math.atan2(yi, xi)
    b0 = math.atan2(yi, xi - d)
    moon = [(R * math.cos(a), R * math.sin(a)) for a in [a0 + (2 * math.pi - 2 * a0) * i / 30 for i in range(31)]]
    moon += [(d + r * math.cos(b), r * math.sin(b)) for b in [-b0 - (2 * math.pi - 2 * b0) * i / 30 for i in range(1, 30)]]
    prism(moon, 0.12, mat('emit', '#ffe9a0', strength=2.5), loc=(0.15, 0, 1.0), rot=(90, 0, 25), bev=0.03)
    for (x, z, r) in [(-0.55, 1.15, 0.12), (-0.25, 1.45, 0.08), (0.65, 1.4, 0.07)]:
        prism(star_points(5, r, r * 0.45), r * 0.4, mat('emit', '#fff6d0', strength=3), loc=(x, 0, z), rot=(90, 0, 0), bev=r * 0.1)


@builder('clover')
def _clover(p, item, items):
    leaf = mat('leaf', '#3fa34d')
    heart = []
    for i in range(40):
        t = i / 40 * 2 * math.pi
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        heart.append((x / 32, y / 32))
    for k in range(4):
        a = k * 90 + 45
        prism(heart, 0.06, leaf, loc=(0.32 * math.cos(math.radians(a)), 0.32 * math.sin(math.radians(a)), 0.9), rot=(0, 0, a - 90), bev=0.025, scale=(1.1, 1.1, 1))
    tube([Vector((0, 0, 0.88)), Vector((0.05, 0.05, 0.45)), Vector((0.2, 0.1, 0.0))], 0.04, mat('leaf', '#2e7d32'))
    import bpy
    from core import subject_objects, link
    root = bpy.data.objects.new('cl', None)
    link(root)
    for o in subject_objects():
        o.parent = root
    root.rotation_euler = (math.radians(55), 0, 0)
    bpy.context.view_layer.update()


@builder('hourglass')
def _hourglass(p, item, items):
    wood = mat('wood', '#7a4a22')
    for z in (0.0, 1.9):
        cyl(0.62, 0.12, wood, loc=(0, 0, z + 0.06), segs=48, bev=0.03)
    for i in range(3):
        a = i / 3 * 6.283
        cyl(0.04, 1.8, wood, loc=(0.52 * math.cos(a), 0.52 * math.sin(a), 0.98), segs=16)
    prof = [(0, 0.12), (0.42, 0.12), (0.45, 0.4), (0.3, 0.8), (0.06, 0.98), (0.3, 1.16), (0.45, 1.56), (0.42, 1.88), (0, 1.88)]
    lathe(prof, mat('glass', '#f0f8ff'), segs=64)
    sand = mat('dough', '#e6c27a', dark='#c9a050')
    lathe([(0, 0.13), (0.4, 0.13), (0.36, 0.3), (0.0, 0.5)], sand, segs=48)
    lathe([(0, 1.0), (0.18, 1.12), (0.34, 1.35), (0, 1.35)], sand, segs=48)
    cyl(0.012, 0.5, sand, loc=(0, 0, 0.75), segs=8, bev=0)


@builder('sunflower')
def _sunflower(p, item, items):
    head_z = 1.45
    import mathutils
    tilt = mathutils.Euler((math.radians(60), 0, 0)).to_matrix()
    center = Vector((0, 0, head_z))
    c = cyl(0.3, 0.12, mat('soil', '#4a2c12'), loc=center, rot=(60, 0, 0), segs=48, bev=0.05)
    pet = mat('leaf', '#ffc61a')
    for i in range(18):
        a = i / 18 * 2 * math.pi
        off = tilt @ Vector((0.48 * math.cos(a), 0.48 * math.sin(a), -0.02))
        s = sphere(0.2, pet, loc=center + off, scale=(1.0, 0.36, 0.08), segs=24)
        s.rotation_euler = (math.radians(60), 0, a)
        s.rotation_mode = 'XYZ'
        q = (tilt @ mathutils.Euler((0, 0, a)).to_matrix()).to_euler()
        s.rotation_euler = q
    tube([Vector((0, 0.1, head_z - 0.1)), Vector((0.05, 0.25, 0.8)), Vector((0, 0.2, 0.0))], 0.06, mat('leaf', '#3b8b2e'))
    for sx in (-1, 1):
        lf = sphere(0.28, mat('leaf', '#3fa34d'), loc=(sx * 0.3, 0.25, 0.65), scale=(1.0, 0.45, 0.06), rot=(0, sx * 25, 0), segs=24)


# ---------------------------------------------------------------------------
# Abilities
# ---------------------------------------------------------------------------

@builder('target')
def _target(p, item, items):
    rings = ['#e8364f', '#ffffff', '#e8364f', '#ffffff', '#e8364f']
    for i, c in enumerate(rings):
        r = 0.85 - i * 0.17
        cyl(r, 0.14 + i * 0.012, mat('plastic', c, rough=0.45), loc=(0, -i * 0.006, 0.9), rot=(90, 0, 0), segs=64, bev=0.02)
    cyl(0.08, 1.0, mat('wood', '#7a4a22'), loc=(0, 0.25, 0.4), rot=(25, 0, 0), segs=16)
    body = cyl(0.04, 0.55, mat('metal', '#c9ced6'), loc=(0.25, -0.4, 1.1), rot=(-70, 25, 0), segs=16)
    for k in range(3):
        prism([(0, 0), (0.18, 0.06), (0.18, -0.06)], 0.01, mat('plastic', '#4cc9f0'), loc=(0.37, -0.62, 1.2), rot=(-70 + k * 120, 25, 0), bev=0.0)


@builder('raincloud')
def _raincloud(p, item, items):
    cloud = mat('cloth', '#f2f4f8')
    for (x, z, r) in [(-0.5, 1.3, 0.38), (0, 1.45, 0.5), (0.5, 1.3, 0.38), (-0.2, 1.2, 0.36), (0.25, 1.18, 0.36)]:
        sphere(r, cloud, loc=(x, 0, z), segs=40)
    for i, (x, z) in enumerate([(-0.5, 0.65), (0.05, 0.35), (0.5, 0.7), (-0.2, 0.0), (0.35, 0.05)]):
        mini_cookie((x, 0, z), 0.13, rot=(70, 0, i * 30), key=f'rain{i}')


@builder('glowstar')
def _glowstar(p, item, items):
    prism(star_points(5, 0.95, 0.42), 0.3, mat('metal', '#ffcc33', rough=0.18), loc=(0, 0, 1.0), rot=(90, 0, 0), bev=0.08)
    prism(star_points(5, 0.62, 0.28), 0.32, mat('emit', '#fff2b0', strength=3.5), loc=(0, -0.02, 1.0), rot=(90, 0, 0), bev=0.05)


@builder('stopwatch')
def _stopwatch(p, item, items):
    silver = mat('metal', '#d6dae0', rough=0.18)
    cyl(0.68, 0.24, silver, loc=(0, 0, 0.8), rot=(90, 0, 0), segs=64, bev=0.07)
    cyl(0.58, 0.03, mat('ceramic', '#fbf8f0'), loc=(0, -0.12, 0.8), rot=(90, 0, 0), segs=64, bev=0.01)
    for i in range(12):
        a = i / 12 * 6.283
        box((0.022, 0.01, 0.08 if i % 3 == 0 else 0.05), mat('plastic', '#1d1f24'), loc=(0.48 * math.sin(a), -0.14, 0.8 + 0.48 * math.cos(a)), rot=(0, math.degrees(a), 0), bev=0)
    box((0.03, 0.015, 0.46), mat('plastic', '#e8364f'), loc=(0.12, -0.15, 0.98), rot=(0, 30, 0), bev=0.005)
    cyl(0.04, 0.02, mat('plastic', '#1d1f24'), loc=(0, -0.155, 0.8), rot=(90, 0, 0), segs=16, bev=0)
    cyl(0.1, 0.18, silver, loc=(0, 0, 1.56), segs=32, bev=0.02)
    torus(0.12, 0.03, silver, loc=(0, 0, 1.72), rot=(90, 0, 0))
    cyl(0.06, 0.14, silver, loc=(0.48, 0, 1.36), rot=(0, 40, 0), segs=24, bev=0.015)


# ---------------------------------------------------------------------------
# Awards
# ---------------------------------------------------------------------------

def _upright(fn):
    """Build flat, then stand the whole thing up facing the camera."""
    import bpy
    from core import subject_objects, link
    before = set(subject_objects())
    fn()
    root = bpy.data.objects.new('up', None)
    link(root)
    for o in set(subject_objects()) - before:
        if o.parent is None:
            o.parent = root
    root.rotation_euler = (math.radians(72), 0, 0)
    bpy.context.view_layer.update()


@builder('trophy')
def _trophy(p, item, items):
    gold = mat('metal', '#f1c24a', rough=0.16)
    lathe([(0, 0.55), (0.12, 0.55), (0.1, 0.75), (0.16, 0.9), (0.55, 1.15), (0.62, 1.7), (0.58, 1.72), (0.5, 1.2), (0, 1.12)], gold, segs=64)
    lathe([(0, 0.3), (0.2, 0.3), (0.12, 0.45), (0.12, 0.56), (0, 0.56)], gold, segs=48)
    for sx in (-1, 1):
        t = torus(0.24, 0.045, gold, loc=(sx * 0.62, 0, 1.38), rot=(90, 0, 0), scale=(0.8, 1, 1.2))
    box((0.8, 0.8, 0.3), mat('wood', '#3a2414'), loc=(0, 0, 0.15), bev=0.03)
    box((0.42, 0.02, 0.12), mat('metal', '#d9b24a'), loc=(0, -0.41, 0.15), bev=0.01)


@builder('robotarm')
def _robotarm(p, item, items):
    steel = mat('metal', '#aeb6c0', rough=0.28)
    accent = mat('plastic', '#ff8a2a', rough=0.3)
    cyl(0.5, 0.2, mat('metal', '#3a3f47'), loc=(0, 0, 0.1), segs=48)
    cyl(0.22, 0.3, accent, loc=(0, 0, 0.32), segs=32)
    sphere(0.2, steel, loc=(0, 0, 0.55), segs=32)
    box((0.26, 0.26, 0.9), steel, loc=(0.18, 0, 0.98), rot=(0, 25, 0), bev=0.06)
    sphere(0.18, accent, loc=(0.38, 0, 1.4), segs=32)
    box((0.22, 0.22, 0.7), steel, loc=(0.0, 0, 1.6), rot=(0, -75, 0), bev=0.05)
    sphere(0.12, steel, loc=(-0.34, 0, 1.68), segs=24)
    for sz in (-1, 1):
        box((0.26, 0.08, 0.08), mat('metal', '#3a3f47'), loc=(-0.52, 0, 1.68 + sz * 0.1), rot=(0, -sz * 20, 0), bev=0.02)


@builder('can')
def _can(p, item, items):
    tin = mat('metal', '#c9ced6', rough=0.22)
    lathe([(0, 0), (0.42, 0), (0.46, 0.04), (0.46, 1.16), (0.42, 1.2), (0, 1.2)], tin, segs=64)
    cyl(0.465, 0.8, mat('paper', '#c8352e'), loc=(0, 0, 0.6), segs=64, bev=0.0)
    mini_cookie((0, -0.47, 0.6), 0.22, rot=(90, 0, 0), key='can')
    torus(0.43, 0.025, tin, loc=(0, 0, 1.2))


@builder('moneybag')
def _moneybag(p, item, items):
    sack = mat('cloth', '#c9a46a')
    b = lathe([(0, 0), (0.5, 0.02), (0.72, 0.3), (0.74, 0.65), (0.55, 0.98), (0.2, 1.12), (0.22, 1.18), (0.42, 1.38), (0.3, 1.45), (0, 1.4)], sack, segs=64)
    displace(b, strength=0.04, scale=0.3)
    torus(0.22, 0.05, mat('cloth', '#7a3a1a'), loc=(0, 0, 1.13), scale=(1, 1, 0.8))
    cyl(0.28, 0.05, mat('metal', '#f1c24a', rough=0.18), loc=(0, -0.7, 0.6), rot=(80, 0, 0), segs=48, bev=0.015)
    for i in range(3):
        cyl(0.2, 0.05, mat('metal', '#f1c24a', rough=0.2), loc=(0.75 + i * 0.03, -0.3, 0.025 + i * 0.05), segs=40, bev=0.012)


@builder('moai')
def _moai(p, item, items):
    stone = mat('stone', '#8a8578')
    box((0.8, 0.7, 1.6), stone, loc=(0, 0, 0.8), bev=0.12)
    box((0.86, 0.3, 0.16), stone, loc=(0, -0.3, 1.25), bev=0.06)
    prism([(-0.1, 0.0), (0.1, 0.0), (0.06, 0.55), (-0.06, 0.55)], 0.26, stone, loc=(0, -0.42, 0.85), rot=(90, 0, 0), bev=0.05)
    box((0.42, 0.14, 0.08), mat('stone', '#6f6a5f'), loc=(0, -0.38, 0.52), bev=0.03)
    for sx in (-1, 1):
        box((0.1, 0.2, 0.5), stone, loc=(sx * 0.44, 0, 1.0), bev=0.04)
    cyl(0.32, 0.25, mat('stone', '#9a4a32'), loc=(0, 0.05, 1.72), segs=40, bev=0.06)


@builder('crown')
def _crown(p, item, items):
    gold = mat('metal', '#f3c64c', rough=0.15)
    lathe([(0.6, 0), (0.62, 0), (0.62, 0.42), (0.58, 0.42), (0.58, 0.02)], gold, segs=96)
    for i in range(5):
        a = i / 5 * 2 * math.pi
        x, y = 0.6 * math.cos(a), 0.6 * math.sin(a)
        prism([(-0.2, 0), (0.2, 0), (0, 0.48)], 0.05, gold, loc=(x, y, 0.4), rot=(90, 0, math.degrees(a) + 90), bev=0.015)
        sphere(0.06, mat('ceramic', '#fff8ec'), loc=(x * 1.0, y * 1.0, 0.9), segs=20)
        gem = ['#e8364f', '#2f7de1', '#2fbf71', '#e8364f', '#9b5de5'][i]
        ico(0.07, mat('crystal', gem), loc=(x * 1.04, y * 1.04, 0.22), sub=1, smooth=False)
    torus(0.61, 0.035, gold, loc=(0, 0, 0.42))
    torus(0.61, 0.035, gold, loc=(0, 0, 0.02))


@builder('emblem')
def _emblem(p, item, items):
    import os
    src = os.path.join(os.path.dirname(__file__), '..', 'cache', 'svg', f"{item['slug']}.png")
    def flat():
        cyl(0.92, 0.14, mat('metal', '#f1c24a', rough=0.2), loc=(0, 0, -0.07), segs=96, bev=0.04)
        torus(0.9, 0.05, mat('metal', '#f1c24a', rough=0.18), loc=(0, 0, 0.0))
        relief_disc(heightmap(src), mat('metal', '#ffd768', rough=0.16), radius=0.82, strength=0.09)
    _upright(flat)


@builder('gem')
def _gem(p, item, items):
    lathe([(0, 0), (0.72, 0.62), (0.62, 0.82), (0.32, 0.92), (0, 0.92)], mat('crystal', '#5ec8ff'), segs=8, smooth=False)


@builder('cupcake')
def _cupcake(p, item, items):
    pleat = lambda a, z: 1 + 0.035 * math.cos(24 * a)
    lathe([(0, 0), (0.42, 0), (0.56, 0.62), (0.55, 0.64), (0, 0.64)], mat('paper', '#ff9ec4'), segs=96, wobble=pleat)
    sphere(0.56, mat('dough', '#d9913f', dark='#9a5a1e'), loc=(0, 0, 0.68), scale=(1, 1, 0.45), segs=48)
    frost = mat('glaze', '#fff3f8')
    for i, (r, z) in enumerate([(0.42, 0.85), (0.33, 1.02), (0.23, 1.17), (0.13, 1.29)]):
        torus(r, 0.12 - i * 0.015, frost, loc=(0, 0, z), scale=(1, 1, 0.85))
    sphere(0.12, mat('glaze', '#c8102e'), loc=(0, 0, 1.43), segs=24)
    tube([Vector((0, 0, 1.52)), Vector((0.05, 0.02, 1.65)), Vector((0.14, 0.05, 1.72))], 0.015, mat('leaf', '#3b8b2e'))


@builder('dizzystar')
def _dizzystar(p, item, items):
    prism(star_points(5, 0.7, 0.32), 0.24, mat('metal', '#ffcc33', rough=0.18), loc=(0, 0, 0.95), rot=(90, 0, 15), bev=0.06)
    t = torus(1.0, 0.04, mat('emit', '#ffe38a', strength=3), loc=(0, 0, 0.95), rot=(70, 0, -20))
    for i, a in enumerate((40, 160, 280)):
        x, z = 1.0 * math.cos(math.radians(a)), 0.34 * math.sin(math.radians(a))
        prism(star_points(4, 0.12, 0.03), 0.03, mat('emit', '#fff6d0', strength=5), loc=(x, -0.1, 0.95 + z), rot=(90, 0, 0), bev=0.005)


@builder('crystalball')
def _crystalball(p, item, items):
    sphere(0.62, mat('glass', '#eef4ff', rough=0.0), loc=(0, 0, 1.05), segs=64)
    sphere(0.38, mat('emit', '#a46bff', strength=1.6), loc=(0, 0, 1.05), segs=32)
    for i in range(6):
        a = i * 1.1
        prism(star_points(4, 0.06, 0.015), 0.01, mat('emit', '#ffffff', strength=6), loc=(0.3 * math.cos(a), -0.2, 1.05 + 0.3 * math.sin(a)), rot=(90, 0, 0), bev=0.003)
    lathe([(0, 0), (0.55, 0), (0.58, 0.1), (0.4, 0.25), (0.46, 0.45), (0.3, 0.5), (0, 0.5)], mat('wood', '#4a2a14'), segs=64)


@builder('basket')
def _basket(p, item, items):
    wick = mat('wood', '#c9944a')
    b = lathe([(0, 0), (0.6, 0), (0.85, 0.55), (0.82, 0.56), (0.57, 0.04), (0, 0.04)], wick, segs=96, wobble=lambda a, z: 1 + 0.015 * math.sin(40 * a + z * 40))
    torus(0.84, 0.05, wick, loc=(0, 0, 0.56))
    t = torus(0.75, 0.045, wick, loc=(0, 0, 0.56), rot=(90, 0, 0), scale=(1, 1, 1.05))
    import bmesh as _bm
    bm = _bm.new()
    bm.from_mesh(t.data)
    _bm.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < 0], context='VERTS')
    bm.to_mesh(t.data)
    bm.free()
    sphere(0.22, mat('glaze', '#e8364f'), loc=(-0.25, 0.1, 0.6), segs=32)
    sphere(0.2, mat('glaze', '#ff9a3c'), loc=(0.25, -0.1, 0.62), segs=32)
    lathe([(0, 0), (0.09, 0.05), (0.06, 0.5), (0, 0.55)], mat('glaze', '#ff8a1f'), segs=24, loc=(0.05, 0.25, 0.5), rot=(-50, 20, 0))
    sphere(0.1, mat('leaf', '#3fa34d'), loc=(0.05, 0.12, 0.98), scale=(1, 0.4, 1.4), segs=20)


@builder('exchange')
def _exchange(p, item, items):
    cyl(0.48, 0.12, mat('metal', '#f1c24a', rough=0.18), loc=(-0.38, 0, 0.75), rot=(80, 0, 0), segs=64, bev=0.03)
    cyl(0.42, 0.12, mat('metal', '#d6dae0', rough=0.18), loc=(0.42, 0.15, 0.55), rot=(80, 0, 0), segs=64, bev=0.03)
    for sign, col in ((1, '#2fbf71'), (-1, '#4cc9f0')):
        pts = [Vector((sign * 0.7 * math.cos(math.radians(a)), -0.25, 0.65 + 0.7 * math.sin(math.radians(a)) * sign)) for a in range(200, 330, 10)]
        tube(pts, 0.045, mat('emit', col, strength=2.2))
        tip = pts[-1]
        prev = pts[-2]
        d = (tip - prev).normalized()
        cyl(0.11, 0.2, mat('emit', col, strength=2.2), loc=tip + d * 0.08, rot=(0, 0, 0), r2=0.0, segs=24, bev=0).rotation_euler = d.to_track_quat('Z', 'Y').to_euler()


@builder('chartup')
def _chartup(p, item, items):
    box((1.6, 0.1, 1.2), mat('ceramic', '#f7f7f2'), loc=(0, 0.1, 0.6), bev=0.03)
    for i, h in enumerate([0.3, 0.5, 0.75]):
        box((0.26, 0.12, h), mat('glaze', '#2fbf71'), loc=(-0.45 + i * 0.4, 0, 0.12 + h / 2), bev=0.02)
    pts = [Vector((-0.7, -0.08, 0.35)), Vector((-0.2, -0.08, 0.5)), Vector((0.1, -0.08, 0.45)), Vector((0.62, -0.08, 1.0))]
    tube(pts, 0.04, mat('glaze', '#e8364f'))
    c = cyl(0.1, 0.22, mat('glaze', '#e8364f'), loc=(0.68, -0.08, 1.08), r2=0.0, segs=24, bev=0)
    c.rotation_euler = (0, math.radians(45), 0)


@builder('coin')
def _coin(p, item, items):
    def flat():
        cyl(0.8, 0.16, mat('metal', '#f1c24a', rough=0.18), segs=96, bev=0.04)
        torus(0.76, 0.05, mat('metal', '#f6d36a', rough=0.15), loc=(0, 0, 0.08))
        mini_cookie((0, 0, 0.1), 0.42, key='coin')
    _upright(flat)


@builder('barchart')
def _barchart(p, item, items):
    box((1.6, 0.9, 0.1), mat('ceramic', '#f7f7f2'), loc=(0, 0, 0.05), bev=0.03)
    for i, (h, c) in enumerate([(0.55, '#4cc9f0'), (0.95, '#ffd166'), (0.75, '#ff6b6b'), (1.25, '#2fbf71')]):
        box((0.26, 0.4, h), mat('glaze', c), loc=(-0.54 + i * 0.36, 0, 0.1 + h / 2), bev=0.03)


@builder('palette')
def _palette(p, item, items):
    pts = []
    for i in range(48):
        a = i / 48 * 2 * math.pi
        r = 0.9 + 0.12 * math.cos(2 * a) - (0.28 if 0.2 < a < 0.9 else 0) * math.sin((a - 0.2) / 0.7 * math.pi)
        pts.append((r * math.cos(a) * 1.15, r * math.sin(a) * 0.85))
    prism(pts, 0.08, mat('wood', '#c9944a'), loc=(0, 0, 0.04), bev=0.03)
    cyl(0.12, 0.1, mat('soil', '#1a1a1a'), loc=(0.55, 0.25, 0.05), segs=24, bev=0)
    for i, c in enumerate(['#e8364f', '#ffd166', '#2fbf71', '#4cc9f0', '#9b5de5', '#ffffff']):
        a = math.radians(110 + i * 38)
        s = sphere(0.14, mat('glaze', c), loc=(0.62 * math.cos(a), 0.45 * math.sin(a), 0.12), scale=(1, 1, 0.4), segs=24)
        displace(s, strength=0.03, scale=0.1)
    cyl(0.04, 1.1, mat('wood', '#7a4a22'), loc=(0.2, -0.2, 0.25), rot=(80, 0, 40), segs=16)
    cyl(0.06, 0.18, mat('cloth', '#2a2a2a'), loc=(-0.15, 0.22, 0.3), rot=(80, 0, 40), r2=0.02, segs=16)


@builder('paintroller')
def _paintroller(p, item, items):
    cyl(0.25, 1.1, mat('cloth', '#e8364f'), loc=(0, 0, 1.3), rot=(0, 90, 0), segs=48, bev=0.05)
    tube([Vector((0.58, 0, 1.3)), Vector((0.7, 0, 1.15)), Vector((0.2, 0, 0.85)), Vector((0.1, 0, 0.6))], 0.03, mat('metal', '#c9ced6'))
    cyl(0.07, 0.6, mat('plastic', '#2a2d33'), loc=(0.08, 0, 0.32), segs=24)
    lathe([(0, 0), (0.42, 0), (0.44, 0.55), (0.0, 0.55)], mat('metal', '#d6dae0'), segs=48, loc=(-0.85, 0.2, 0))
    cyl(0.42, 0.04, mat('glaze', '#e8364f'), loc=(-0.85, 0.2, 0.53), segs=48, bev=0.01)


@builder('ribbonmedal')
def _ribbonmedal(p, item, items):
    metal = {'bronze': '#c87a3c', 'silver': '#d6dae0', 'gold': '#f1c24a'}[p['metal']]
    rib = {'bronze': '#2f7de1', 'silver': '#e8364f', 'gold': '#2fbf71'}[p['metal']]
    def flat():
        cyl(0.62, 0.12, mat('metal', metal, rough=0.18), segs=96, bev=0.04)
        torus(0.58, 0.04, mat('metal', metal, rough=0.15), loc=(0, 0, 0.06))
        prism(star_points(5, 0.36, 0.16), 0.08, mat('metal', metal, rough=0.12), loc=(0, 0, 0.08), bev=0.02)
        for sx in (-1, 1):
            prism([(-0.16, 0), (0.16, 0), (0.16 + sx * 0.25, 1.0), (-0.16 + sx * 0.25, 1.0)], 0.03, mat('cloth', rib), loc=(sx * 0.12, 0.55, -0.05), bev=0.005)
    _upright(flat)


@builder('crane')
def _crane(p, item, items):
    yellow = mat('plastic', '#ffbf1f', rough=0.4)
    dark = mat('metal', '#3a3f47')
    box((0.7, 0.7, 0.2), mat('stone', '#9a9a92'), loc=(0, 0, 0.1), bev=0.03)
    for (x, y) in [(-0.12, -0.12), (0.12, -0.12), (-0.12, 0.12), (0.12, 0.12)]:
        cyl(0.025, 1.8, yellow, loc=(x, y, 1.1), segs=12, bev=0)
    for z in [0.4, 0.8, 1.2, 1.6]:
        box((0.3, 0.3, 0.03), yellow, loc=(0, 0, z), bev=0.005)
        tube([Vector((-0.12, -0.12, z)), Vector((0.12, -0.12, z + 0.38))], 0.012, yellow)
    box((1.9, 0.12, 0.12), yellow, loc=(0.45, 0, 2.05), bev=0.02)
    box((0.3, 0.3, 0.25), dark, loc=(-0.38, 0, 2.0), bev=0.03)
    box((0.22, 0.22, 0.22), mat('glass', '#bfe3ff'), loc=(0.12, 0, 1.92), bev=0.02)
    tube([Vector((1.2, 0, 2.0)), Vector((1.2, 0, 1.2))], 0.008, dark)
    tube([Vector((1.2, 0, 1.2)), Vector((1.15, 0, 1.08)), Vector((1.24, 0, 1.02))], 0.025, dark)
    box((0.24, 0.24, 0.24), mat('paper', '#c9944a'), loc=(1.2, 0, 0.85), bev=0.02)


@builder('box')
def _box(p, item, items):
    card = mat('paper', '#c9944a')
    box((1.2, 1.0, 0.85), card, loc=(0, 0, 0.43), bev=0.02)
    box((1.22, 0.24, 0.02), mat('paper', '#e8d9b8'), loc=(0, 0, 0.86), bev=0.0)
    for sx in (-1, 1):
        f = box((0.6, 1.0, 0.02), card, loc=(sx * 0.82, 0, 0.98), rot=(0, sx * -35, 0), bev=0.0)
    mini_cookie((0, -0.51, 0.45), 0.22, rot=(90, 0, 0), key='box')


@builder('testtube')
def _testtube(p, item, items):
    def make():
        lathe([(0, 0), (0.12, 0.02), (0.18, 0.12), (0.18, 1.6), (0.2, 1.62), (0.16, 1.62), (0.16, 0.14), (0, 0.05)], mat('glass', '#f4fbff'), segs=48)
        lathe([(0, 0.06), (0.15, 0.14), (0.16, 0.9), (0, 0.92)], mat('glaze', '#3ee07a'), segs=48)
        lathe([(0, 0.2), (0.1, 0.25), (0.11, 0.85), (0, 0.88)], mat('emit', '#8dffb0', strength=1.2), segs=32)
        for i in range(6):
            sphere(0.03 + 0.01 * (i % 3), mat('glass', '#e8ffe8'), loc=(0.05 * math.sin(i * 2), 0.04 * math.cos(i * 3), 0.3 + i * 0.1), segs=12)
        cyl(0.19, 0.18, mat('rubber', '#c84a3a'), loc=(0, 0, 1.68), r2=0.16, segs=32, bev=0.02)
    import bpy
    from core import subject_objects, link
    before = set(subject_objects())
    make()
    root = bpy.data.objects.new('tt', None)
    link(root)
    for o in set(subject_objects()) - before:
        if o.parent is None:
            o.parent = root
    root.rotation_euler = (0, math.radians(-18), 0)
    bpy.context.view_layer.update()


# ---------------------------------------------------------------------------
# Garden and market
# ---------------------------------------------------------------------------

def _leaf(base, direction, length, width, material, droop=0.2):
    base = Vector(base)
    d = Vector(direction).normalized()
    mid = base + d * length * 0.5
    tip = base + d * length + Vector((0, 0, -droop * length))
    s = sphere(0.5, material, loc=(base + tip) / 2, scale=(width, length, 0.05), segs=24)
    s.rotation_euler = (tip - base).to_track_quat('Y', 'Z').to_euler()
    return s


def plant(seed, stage):
    """A seed's plant at growth stage 0-3 (sprout to ripe), standing in a soil mound."""
    green = mat('leaf', '#4caf50')
    dark = mat('leaf', '#2e7d32')
    soil_mound()
    g = [0.35, 0.6, 0.85, 1.0][stage]
    if seed == 'sprout' or stage == 0:
        tube([Vector((0, 0, 0.14)), Vector((0.02, 0, 0.32)), Vector((0, 0.01, 0.45))], 0.025, dark)
        _leaf((0, 0, 0.45), (1, 0, 0.5), 0.3, 0.32, green, 0.2)
        _leaf((0, 0, 0.45), (-1, 0, 0.5), 0.3, 0.32, green, 0.2)
        return
    if seed == 'carrot':
        for i in range(3 + stage * 2):
            a = i / (3 + stage * 2) * 6.283
            tube([Vector((0, 0, 0.14)), Vector((0.1 * math.cos(a), 0.1 * math.sin(a), 0.5 * g)), Vector((0.25 * math.cos(a) * g, 0.25 * math.sin(a) * g, 0.9 * g))], 0.02, green)
            sphere(0.08 * g, green, loc=(0.25 * math.cos(a) * g, 0.25 * math.sin(a) * g, 0.9 * g), scale=(1, 1, 0.6), segs=16)
        if stage == 3:
            lathe([(0, -0.1), (0.18, 0.15), (0.2, 0.28), (0, 0.3)], mat('glaze', '#ff8a1f'), segs=32)
    elif seed == 'corn':
        h = 1.6 * g
        tube([Vector((0, 0, 0.1)), Vector((0, 0, h))], 0.05, dark)
        for k in range(2 + stage):
            z = 0.3 + k * h / (3 + stage)
            _leaf((0, 0, z), ((-1) ** k, 0.2, 0.6), 0.6 * g, 0.12, green, 0.5)
        if stage >= 2:
            cob = lathe([(0, 0), (0.1, 0.05), (0.13, 0.25), (0.1, 0.48), (0, 0.52)], mat('kernels', '#ffd23a' if stage == 3 else '#d8e07a', scale=40), segs=32, loc=(0.1, -0.05, h * 0.55), rot=(0, 20, 0))
            for sx in (-1, 1):
                _leaf((0.1, -0.05, h * 0.55), (sx * 0.3, -0.3, 1), 0.45, 0.12, green, 0.0)
    elif seed == 'pumpkin':
        tube([Vector((-0.4, 0.1, 0.15)), Vector((0, 0, 0.2)), Vector((0.45, -0.1, 0.16))], 0.025, dark)
        for k in range(1 + stage):
            _leaf((-0.3 + k * 0.25, 0.15, 0.2), (0.2, 1, 0.3), 0.35, 0.3, green, 0.1)
        if stage == 1:
            sphere(0.08, mat('leaf', '#ffd23a'), loc=(0.2, -0.1, 0.25), scale=(1, 1, 0.6), segs=16)
        if stage >= 2:
            col = '#ff8a1f' if stage == 3 else '#9ccc65'
            r = 0.45 if stage == 3 else 0.25
            lathe([(0, 0), (r * 0.6, 0.02), (r, r * 0.6), (r * 0.65, r * 1.2), (0, r * 1.1)], mat('glaze', col), segs=48, loc=(0.1, -0.15, 0.1), wobble=lambda a, z: 1 + 0.07 * math.cos(8 * a))
            cyl(0.04, 0.15, mat('wood', '#6b4a2e'), loc=(0.1, -0.15, 0.1 + r * 1.15), segs=12)
    elif seed == 'grape':
        cyl(0.03, 1.3, mat('wood', '#8a6a4a'), loc=(0.25, 0, 0.75), segs=12)
        tube([Vector((0, 0, 0.12)), Vector((0.1, 0, 0.6 * g)), Vector((0.25, 0, 1.1 * g))], 0.03, mat('wood', '#6b4a2e'))
        for k in range(1 + stage):
            _leaf((0.25, 0, 0.5 + k * 0.25), ((-1) ** k, -0.3, 0.3), 0.4, 0.35, green, 0.1)
        if stage >= 2:
            col = '#7b3fa0' if stage == 3 else '#a5d46a'
            gm = mat('glaze', col)
            for i in range(12):
                row = [0, 1, 1, 2, 2, 2, 3, 3, 3, 3, 4, 4][i]
                x = (i % 3 - 1) * 0.1 + (row % 2) * 0.05
                sphere(0.075, gm, loc=(0.0 + x, -0.15, 0.95 * g - row * 0.11), segs=20)
    elif seed in ('starFruit', 'star'):
        bush = mat('leaf', '#43a047')
        for i in range(4 + stage * 2):
            a = i * 2.4
            sphere(0.22 * g, bush, loc=(0.25 * math.cos(a) * g, 0.25 * math.sin(a) * g, 0.35 + 0.35 * g + 0.1 * (i % 2)), segs=24)
        if stage == 2:
            for i in range(3):
                prism(star_points(5, 0.07, 0.03), 0.02, mat('leaf', '#fff59d'), loc=(0.3 * math.cos(i * 2), -0.3, 0.85 + 0.1 * i), rot=(80, 0, 0), bev=0.005)
        if stage == 3:
            for i in range(3):
                prism(star_points(5, 0.16, 0.07), 0.12, mat('emit', '#ffe14a', strength=1.8), loc=(0.32 * math.cos(i * 2.1), -0.32, 0.8 + 0.15 * i), rot=(80, 0, i * 15), bev=0.03)


@builder('plant')
def _plant(p, item, items):
    plant(p['seed'], p['stage'])


@builder('produce')
def _produce(p, item, items):
    seed = p['seed']
    if seed == 'carrot':
        c = lathe([(0, 0), (0.06, 0.2), (0.16, 0.8), (0.2, 1.15), (0.14, 1.25), (0, 1.26)], mat('glaze', '#ff8a1f'), segs=32, rot=(0, 70, 0), loc=(-0.55, 0, 0.22))
        for i in range(5):
            a = (i - 2) * 0.35
            tube([Vector((0.62, 0, 0.22)), Vector((0.9, 0.2 * a, 0.45)), Vector((1.15, 0.45 * a, 0.75))], 0.025, mat('leaf', '#4caf50'))
    elif seed == 'corn':
        lathe([(0, 0), (0.24, 0.1), (0.3, 0.6), (0.24, 1.1), (0, 1.2)], mat('kernels', '#ffd23a', scale=9), segs=48, rot=(0, 0, 0))
        # the husk peels back from the bottom of the cob, outside it
        for sx in (-1, 1):
            _leaf((sx * 0.26, -0.08, 0.05), (sx * 0.55, -0.35, 1), 1.05, 0.3, mat('leaf', '#7cb342'), 0.12)
    elif seed == 'pumpkin':
        lathe([(0, 0), (0.5, 0.02), (0.8, 0.45), (0.55, 0.9), (0, 0.85)], mat('glaze', '#ff8a1f'), segs=64, wobble=lambda a, z: 1 + 0.08 * math.cos(8 * a))
        tube([Vector((0, 0, 0.85)), Vector((0.05, 0, 1.05)), Vector((0.15, 0.02, 1.12))], 0.06, mat('wood', '#6b4a2e'))
        _leaf((0.05, 0, 0.95), (1, 0.3, 0.2), 0.4, 0.3, mat('leaf', '#4caf50'), 0.2)
    elif seed == 'grape':
        gm = mat('glaze', '#7b3fa0')
        rows = [4, 4, 3, 3, 2, 1]
        for r, n in enumerate(rows):
            for i in range(n):
                x = (i - (n - 1) / 2) * 0.2
                sphere(0.12, gm, loc=(x, 0.05 * ((i + r) % 2), 1.2 - r * 0.18), segs=24)
        tube([Vector((0, 0, 1.3)), Vector((0.05, 0, 1.5)), Vector((0.15, 0, 1.6))], 0.03, mat('wood', '#6b4a2e'))
        _leaf((0.1, 0, 1.45), (1, 0.2, 0.3), 0.45, 0.35, mat('leaf', '#4caf50'), 0.1)


def product(symbol):
    if symbol == 'COOK':
        lathe([(0, 0), (0.5, 0), (0.55, 0.1), (0.55, 1.0), (0.42, 1.1), (0.4, 1.18), (0, 1.18)], mat('glass', '#f0f8ff'), segs=64)
        for i in range(4):
            mini_cookie((0.0 + 0.05 * (i % 2), 0, 0.12 + i * 0.2), 0.36, rot=(8 * (i % 2), 6, i * 40), key=f'jar{i}')
        lathe([(0, 1.14), (0.43, 1.14), (0.45, 1.28), (0, 1.3)], mat('wood', '#b07c42'), segs=48)
    elif symbol == 'MILK':
        lathe([(0, 0), (0.42, 0), (0.45, 0.06), (0.45, 0.9), (0.24, 1.25), (0.2, 1.5), (0.22, 1.56), (0, 1.56)], mat('glass', '#f4fbff'), segs=64)
        lathe([(0, 0.05), (0.42, 0.05), (0.42, 0.88), (0.22, 1.2), (0, 1.22)], mat('ceramic', '#fbfaf5'), segs=64)
        cyl(0.23, 0.1, mat('metal', '#3a8fdc', rough=0.3), loc=(0, 0, 1.6), segs=48, bev=0.02)
        cyl(0.455, 0.35, mat('paper', '#3a8fdc'), loc=(0, 0, 0.5), segs=64, bev=0.0)
    elif symbol == 'CHOC':
        bar = box((1.4, 0.7, 0.16), mat('chocolate', '#3a1a0c'), loc=(0, 0, 0.08), bev=0.02)
        for i in range(4):
            for j in range(2):
                box((0.3, 0.3, 0.06), mat('chocolate', '#4a2412'), loc=(-0.5 + i * 0.33 - 0.15, -0.16 + j * 0.32, 0.18), bev=0.03)
        box((0.8, 0.74, 0.2), mat('metal', '#d6dae0', rough=0.35), loc=(0.35, 0, 0.09), bev=0.01)
        box((0.5, 0.76, 0.22), mat('paper', '#c8352e'), loc=(0.42, 0, 0.1), bev=0.01)
    elif symbol == 'GOLD':
        gold = mat('metal', '#f1c24a', rough=0.15)
        for (x, y, z) in [(-0.45, 0, 0), (0.45, 0, 0), (0, 0, 0.32)]:
            prism([(-0.4, -0.22), (0.4, -0.22), (0.3, 0.22), (-0.3, 0.22)], 0.6, gold, loc=(x, y, z + 0.16), rot=(90, 0, 0), bev=0.03)
    elif symbol == 'DOUGH':
        box((1.5, 1.0, 0.1), mat('wood', '#c9944a'), loc=(0, 0, 0.05), bev=0.03)
        d = sphere(0.5, mat('dough', '#f3dfb6', dark='#e2c48c', bump=0.5), loc=(0, 0, 0.38), scale=(1.2, 1.0, 0.65), segs=48)
        displace(d, strength=0.08, scale=0.3)
        cyl(0.07, 0.9, mat('wood', '#b07c42'), loc=(0.15, -0.38, 0.17), rot=(0, 90, 15), segs=24)


@builder('product')
def _product(p, item, items):
    product(p['symbol'])
