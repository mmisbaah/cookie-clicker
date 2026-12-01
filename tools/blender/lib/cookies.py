"""
The cookie: one builder, ten skins, drawn from the skin's own colours.

The same geometry is the 40 px shop icon, the 512 px cookie you click, its
squashed frame, the crumbs it throws, the golden cookie and the Look-page
turntable, so they are always the same object.
"""
import math

from mathutils import Vector, noise

from core import (
    box, cyl, emissive_pattern, hexrgb, ico, lathe, mat, mix_rgb, place, prism, seeded, sphere,
    star_points, torus, tube, assign,
)

R = 1.0      # cookie radius
H = 0.36     # dome height at the centre
EDGE = 0.25  # height where the dome meets the rim


def _profile(rounded=1.0):
    """Bottom centre -> rim -> top centre: a baked cookie, domed and slumped at the edge."""
    pts = [(0.0, 0.0), (R * 0.9, 0.0)]
    # rounded rim: a quarter round out to the widest point, then up and in
    for i in range(1, 9):
        a = math.pi * i / 8
        pts.append((R * 0.9 + 0.1 * math.sin(a) * (1 if rounded else 0.6), EDGE * 0.5 * (1 - math.cos(a))))
    # dome: falls off towards the rim
    for i in range(9, -1, -1):
        r = R * 0.9 * i / 10
        z = EDGE + (H - EDGE) * (1 - (r / (R * 0.92)) ** 2) ** 0.8
        pts.append((r, z))
    return pts


def surface_z(r):
    """Height of the top of the dough at radius r, for sitting toppings on it."""
    if r >= R * 0.9:
        return EDGE
    return EDGE + (H - EDGE) * (1 - (r / (R * 0.92)) ** 2) ** 0.8


def _wobble(rng):
    phase = [rng.uniform(0, 6.28) for _ in range(4)]

    def f(a, z):
        return 1 + 0.022 * math.sin(3 * a + phase[0]) + 0.014 * math.sin(5 * a + phase[1]) \
            + 0.01 * math.sin(9 * a + phase[2]) + 0.006 * math.sin(14 * a + phase[3])
    return f


def _disc(dough, rng, segs=128):
    body = lathe(_profile(), dough, segs=segs, wobble=_wobble(rng), name='dough')
    # baked surface: shallow lumps
    tex_mod = body.modifiers.new('sub', 'SUBSURF')
    tex_mod.levels = tex_mod.render_levels = 1
    from core import displace
    displace(body, strength=0.035, scale=0.35)
    return body


def _scatter(rng, n, rmin=0.12, rmax=0.82, spacing=0.17):
    pts = []
    tries = 0
    while len(pts) < n and tries < 2000:
        tries += 1
        r = math.sqrt(rng.uniform(rmin ** 2, rmax ** 2))
        a = rng.uniform(0, 2 * math.pi)
        p = (r * math.cos(a), r * math.sin(a))
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > spacing ** 2 for q in pts):
            pts.append(p)
    return pts


def _chips(rng, n, color='#2a1508', size=0.085, rmax=0.8):
    m = mat('chocolate', color)
    for (x, y) in _scatter(rng, n, rmax=rmax):
        z = surface_z(math.hypot(x, y))
        s = size * rng.uniform(0.8, 1.25)
        o = ico(s, m, loc=(x, y, z - s * 0.12), sub=2,
                scale=(rng.uniform(0.95, 1.25), rng.uniform(0.85, 1.15), rng.uniform(0.7, 0.9)),
                rot=(rng.uniform(-25, 25), rng.uniform(-25, 25), rng.uniform(0, 360)), name='chip')
        from core import displace
        displace(o, strength=0.02, scale=0.04)


def _sprinkles(rng, n, colors, rmax=0.78, on=None):
    for i, (x, y) in enumerate(_scatter(rng, n, rmax=rmax, spacing=0.11)):
        z = (on or surface_z)(math.hypot(x, y))
        c = colors[i % len(colors)]
        o = cyl(0.018, 0.09, mat('glaze', c), loc=(x, y, z + 0.012), rot=(90, 0, rng.uniform(0, 360)), segs=10, bev=0.008, name='sprinkle')


def _glaze_disc(color, rng, radius=0.86, thick=0.05, z0=None):
    """A poured glaze on top: slightly irregular edge, glossy."""
    wob = _wobble(rng)
    prof = [(0, 0), (radius * 0.98, 0), (radius, thick * 0.5), (radius * 0.95, thick), (0, thick)]
    g = lathe(prof, mat('glaze', color), segs=96, wobble=lambda a, z: wob(a * 1.7, z) ** 2.2, name='glaze')
    g.location.z = (H - 0.035) if z0 is None else z0
    # follow the dome
    g.scale = (1, 1, 1)
    return g


def build_cookie(skin, colors, key='', golden=None, quality=1.0):
    """Build a cookie in the subject collection. `golden` is a tint hex for the golden cookie."""
    rng = seeded('cookie', skin, key)
    c1, c2 = colors['c1'], colors['c2']
    segs = int(128 * quality) if quality < 1 else 128
    if golden:
        dough = mat('metal', golden, rough=0.18)
        _disc(dough, rng, segs)
        _chips(rng, 8, color='#8a5a12', size=0.09)
        gm = mat('metal', '#ffe9a3', rough=0.1)
        for (x, y) in _scatter(rng, 7, rmax=0.75, spacing=0.3):
            z = surface_z(math.hypot(x, y))
            prism(star_points(4, 0.07, 0.018), 0.02, mat('emit', '#fff4c8', strength=6), loc=(x, y, z + 0.06), rot=(60, 0, 30), bev=0.004)
        return

    if skin == 'classic':
        _disc(mat('dough', c1, dark=c2), rng, segs)
        _chips(rng, 9)
    elif skin == 'chocolate':
        _disc(mat('dough', c1, dark=c2, mottle=7), rng, segs)
        _chips(rng, 13, color='#140904', size=0.08)
        _chips(rng, 4, color='#e8d9c0', size=0.065)   # white chocolate
        dz = lambda x, y: surface_z(math.hypot(x, y)) + 0.025
        for k in range(3):
            y0 = -0.45 + k * 0.42
            pts = [Vector((-0.75 + 0.15 * i, y0 + 0.07 * math.sin(i * 1.3 + k), 0)) for i in range(11)]
            pts = [Vector((p.x, p.y, dz(p.x, p.y))) for p in pts if p.length < 0.85]
            if len(pts) > 2:
                tube(pts, 0.022, mat('chocolate', '#1d0d07'), name='drizzle')
    elif skin == 'peanutButter':
        d = mat('dough', c1, dark=c2, mottle=4)
        _disc(d, rng, segs)
        # fork marks: two sets of shallow ridges, crossed
        ridge = mat('dough', c2, dark=c2)
        for ang in (0, 90):
            for i in range(-2, 3):
                off = i * 0.2
                pts = []
                for j in range(-8, 9):
                    t = j * 0.1
                    x, y = (t, off) if ang == 0 else (off, t)
                    if math.hypot(x, y) < 0.62:
                        pts.append(Vector((x, y, surface_z(math.hypot(x, y)) - 0.004)))
                if len(pts) > 2:
                    tube(pts, 0.022, ridge, name='fork')
        for (x, y) in _scatter(rng, 6, rmax=0.72, spacing=0.3):
            z = surface_z(math.hypot(x, y))
            sphere(0.1, mat('dough', '#e3b977', dark='#a87a3a'), loc=(x, y, z + 0.02), scale=(1.3, 0.85, 0.55), rot=(0, 0, rng.uniform(0, 180)), segs=24, name='peanut')
        # a thick peanut-butter swirl: the darker mass that sets it apart from the plain cookie
        swirl = []
        for i in range(40):
            a = i * 0.34
            r = 0.05 + 0.016 * i
            swirl.append(Vector((r * math.cos(a), r * math.sin(a), surface_z(r) + 0.02)))
        tube(swirl, 0.065, mat('glaze', '#7a4514'), name='swirl')
    elif skin == 'donut':
        body = torus(0.62, 0.36, mat('dough', c1, dark=c2), seg=96, rseg=32, scale=(1, 1, 0.72), name='donut')
        from core import displace
        displace(body, strength=0.025, scale=0.3)
        place(body, (0, 0, 0.26), (0, 0, 0), (1, 1, 0.72))
        icing = torus(0.62, 0.375, mat('glaze', colors.get('border', '#ffccee')), seg=96, rseg=32, name='icing')
        place(icing, (0, 0, 0.285), (0, 0, 0), (1.01, 1.01, 0.62))
        # keep only the top of the icing, with a wavy drip line
        import bmesh as _bm
        me = icing.data
        bm = _bm.new()
        bm.from_mesh(me)
        kill = [v for v in bm.verts if v.co.z < -0.02 + 0.06 * math.sin(math.atan2(v.co.y, v.co.x) * 9)]
        _bm.ops.delete(bm, geom=kill, context='VERTS')
        bm.to_mesh(me)
        bm.free()
        top = lambda r: 0.285 + 0.72 * 0.375 * max(0.0, 1 - ((r - 0.62) / 0.375) ** 2) ** 0.5 * 0.62 / 0.72
        cols = ['#ff5a7a', '#ffd166', '#7bdff2', '#b2f7a3', '#ffffff', '#c39bff']
        for i in range(34):
            a = rng.uniform(0, 6.283)
            r = 0.62 + rng.uniform(-0.25, 0.25)
            x, y = r * math.cos(a), r * math.sin(a)
            cyl(0.017, 0.085, mat('glaze', cols[i % len(cols)]), loc=(x, y, top(r) + 0.01), rot=(90, 0, rng.uniform(0, 360)), segs=10, bev=0.008, name='sprinkle')
    elif skin == 'rainbow':
        _disc(mat('dough', '#f6e6c8', dark='#d8b98a'), rng, segs)
        # a glaze poured in pastel bands, so it reads as a rainbow even blurred
        g = _glaze_disc('#fff6fb', rng, z0=H - 0.05)
        g.data.materials[0] = rainbow_glaze()
        _sprinkles(rng, 40, ['#ff6b6b', '#ffd166', '#06d6a0', '#4cc9f0', '#b388ff', '#ff99cc'],
                   on=lambda r: H - 0.0)
    elif skin == 'star':
        _disc(mat('dough', c1, dark=c2, mottle=6), rng, segs)
        crystal = mat('glaze', '#fff1a8')
        for (x, y) in _scatter(rng, 9, rmax=0.78, spacing=0.24):
            z = surface_z(math.hypot(x, y))
            prism(star_points(5, 0.09, 0.04), 0.035, crystal, loc=(x, y, z + 0.02), rot=(0, 0, rng.uniform(0, 72)), bev=0.008)
        for (x, y) in _scatter(rng, 5, rmax=0.7, spacing=0.3):
            z = surface_z(math.hypot(x, y))
            prism(star_points(4, 0.06, 0.012), 0.01, mat('emit', '#fff6c2', strength=8), loc=(x, y, z + 0.09), rot=(70, 0, 20), bev=0.003)
    elif skin == 'flaming':
        _disc(emissive_pattern(c2, '#ff8a2a', strength=14, scale=2.6, kind='cracks', dark='#1f0603', width=0.055), rng, segs)
        for (x, y) in _scatter(rng, 10, rmax=0.75, spacing=0.22):
            z = surface_z(math.hypot(x, y))
            ico(0.05, mat('emit', '#ffb347', strength=10), loc=(x, y, z + 0.03), scale=(1, 1, 0.5), sub=1)
    elif skin == 'frosted':
        _disc(mat('dough', c1, dark=c2), rng, segs)
        _glaze_disc('#e9f6ff', rng, radius=0.9, z0=H - 0.05)
        ice = mat('glass', '#dff4ff', rough=0.05, ior=1.31)
        for (x, y) in _scatter(rng, 10, rmax=0.8, spacing=0.2):
            prism(star_points(6, 0.08, 0.03), 0.012, ice, loc=(x, y, H + 0.012), rot=(0, 0, rng.uniform(0, 60)), bev=0.004)
    elif skin == 'diamond':
        # cut like a gem: few facets, flat shaded, glossy pale-blue sugar crystal
        # deeper and more saturated than the frosted skin's ice, so the two differ
        facet = lathe(_profile(rounded=0.0), mat('crystal', '#3fc6f0'), segs=16, smooth=False, name='crystal')
        for (x, y) in _scatter(rng, 6, rmax=0.7, spacing=0.3):
            z = surface_z(math.hypot(x, y))
            ico(0.07, mat('crystal', '#e8fbff'), loc=(x, y, z + 0.02), sub=1, smooth=False, scale=(1, 1, 0.8), rot=(0, 0, rng.uniform(0, 90)))
        for (x, y) in _scatter(rng, 4, rmax=0.6, spacing=0.4):
            prism(star_points(4, 0.08, 0.016), 0.01, mat('emit', '#ffffff', strength=10), loc=(x, y, H + 0.08), rot=(65, 0, 15), bev=0.003)
    elif skin == 'cosmic':
        _disc(emissive_pattern(c2, '#cbb8ff', strength=9, scale=34, kind='speckles', dark='#0a0526'), rng, segs)
        # a spiral arm of light across the top, like a tiny galaxy
        arm = []
        for i in range(24):
            a = i * 0.32
            r = 0.08 + 0.028 * i
            x, y = r * math.cos(a), r * math.sin(a)
            arm.append(Vector((x, y, surface_z(r) + 0.006)))
        tube(arm, 0.02, mat('emit', colors.get('glow', '#8a5aff'), strength=4), name='arm', taper=[1.4 - 1.2 * i / 23 for i in range(24)])
        for (x, y) in _scatter(rng, 5, rmax=0.7, spacing=0.3):
            z = surface_z(math.hypot(x, y))
            ico(0.035, mat('emit', '#ffffff', strength=12), loc=(x, y, z + 0.02), sub=1)
    else:
        _disc(mat('dough', c1, dark=c2), rng, segs)
        _chips(rng, 8)


def build_crumbs(colors, frame, frames, key='crumbs'):
    """Crumbs knocked off by a click, at one moment of the burst.

    The pieces start on the cookie's top face, fly outward and fall; the frames
    together make the sprite sheet the click plays.
    """
    rng = seeded('crumbs', key)
    dough = mat('dough', colors['c1'], dark=colors['c2'])
    choc = mat('chocolate', '#2a1508')
    t = frame / (frames - 1)
    g = -3.2
    for i in range(16):
        a = rng.uniform(0, 2 * math.pi)
        speed = rng.uniform(0.8, 1.6)
        up = rng.uniform(0.6, 1.4)
        vx, vy = math.cos(a) * speed, math.sin(a) * speed * 0.8
        x, y = vx * t, vy * t
        z = 0.3 + up * t + 0.5 * g * t * t
        s = rng.uniform(0.06, 0.12) * (1 - 0.3 * t)
        spin = rng.uniform(-720, 720) * t
        piece = ico(s, choc if i % 5 == 0 else dough, loc=(x, y, z), sub=1, smooth=False,
                    scale=(1, rng.uniform(0.6, 0.9), rng.uniform(0.5, 0.8)), rot=(spin, spin * 0.6, rng.uniform(0, 360)))


def rainbow_glaze():
    """Glossy glaze in soft rainbow bands across the cookie."""
    import bpy
    m = bpy.data.materials.new('rainbow-glaze')
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    cols = ['#ff9ec4', '#ffd38a', '#fff2a0', '#a8f0c6', '#9ad8ff', '#c8b4ff']
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, hexrgb(cols[0])
    els[1].position, els[1].color = 1.0, hexrgb(cols[-1])
    for i, c in enumerate(cols[1:-1], 1):
        e = els.new(i / (len(cols) - 1))
        e.color = hexrgb(c)
    ramp.color_ramp.interpolation = 'CONSTANT'
    mapn = nt.nodes.new('ShaderNodeMapRange')
    mapn.inputs['From Min'].default_value = -0.9
    mapn.inputs['From Max'].default_value = 0.9
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['Y'], mapn.inputs['Value'])
    nt.links.new(mapn.outputs['Result'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.18
    p.inputs['Coat Weight'].default_value = 0.8
    return m
