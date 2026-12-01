"""
The eight buildings as small dioramas, at three tiers.

Tier 1 is what a first purchase buys, tier 3 what a hundred look like: the same
building grows rather than being swapped for a different picture. Tiles for the
bakery strip stand on a 4 x 1.6 slab and are framed identically, so a farm and a
portal line up and tier 3 is visibly bigger than tier 1. The shop icon is the
middle tier on a round base.
"""
import math

from mathutils import Vector

from core import (
    box, cyl, emissive_pattern, ico, lathe, mat, place, prism, seeded, sphere, star_points,
    torus, tube, displace, subsurf,
)
from models import mini_cookie, capsule
import cookies

SKIN = '#f1c7a5'


def _top(kind, color):
    # matte: grass and sand are cloth-rough, so the key light does not glare off them
    if kind == 'dirt':
        return mat('soil', color)
    if kind in ('stone', 'dark'):
        return mat('stone', color)
    return mat('cloth', color)


def ground(kind, mode):
    top = {'grass': '#6fae4a', 'stone': '#a49c8c', 'dirt': '#9a7a52', 'sand': '#e2c48c', 'dark': '#5a5266'}[kind]
    side = '#6b4a2e' if kind in ('grass', 'dirt') else '#7a7468'
    if mode == 'tile':
        box((4.0, 1.6, 0.18), mat('soil', side), loc=(0, 0, -0.1), bev=0.04)
        box((4.0, 1.6, 0.06), _top(kind, top), loc=(0, 0, 0.0), bev=0.03)
    else:
        lathe([(0, -0.22), (1.0, -0.22), (1.06, -0.12), (1.04, 0.0), (0, 0.02)], mat('soil', side), segs=96)
        cyl(1.02, 0.05, _top(kind, top), loc=(0, 0, 0.0), segs=96, bev=0.02)


def smoke(base, n=4, rng=None, scale=1.0):
    puff = mat('cloth', '#e6e8ec')
    for i in range(n):
        r = (0.09 + 0.035 * i) * scale
        sphere(r, puff, loc=(base[0] + 0.06 * i * scale, base[1], base[2] + 0.16 * i * scale), segs=24)


def house(x, y, w, d, h, wall='#f2e3c6', roof='#b5462e', chimney=True, door=True, rot=0):
    box((w, d, h), mat('ceramic', wall), loc=(x, y, h / 2), rot=(0, 0, rot), bev=0.02)
    rh = h * 0.6
    prism([(-w / 2 - 0.06, 0), (w / 2 + 0.06, 0), (0, rh)], d + 0.12, mat('ceramic', roof), loc=(x, y, h), rot=(90, 0, rot), bev=0.02)
    if door:
        box((w * 0.22, 0.03, h * 0.5), mat('wood', '#6b4426'), loc=(x, y - d / 2 - 0.01, h * 0.25), bev=0.01)
    box((w * 0.2, 0.03, h * 0.2), mat('emit', '#ffd38a', strength=1.5), loc=(x + w * 0.28, y - d / 2 - 0.01, h * 0.62), bev=0.0)
    if chimney:
        box((w * 0.14, w * 0.14, rh * 0.8), mat('stone', '#8a5a4a'), loc=(x + w * 0.25, y, h + rh * 0.55), bev=0.01)
        return Vector((x + w * 0.25, y, h + rh * 0.95))
    return None


def figure(x, y, scale=1.0, dress='#8e5bb5'):
    """A grandma: dress, apron, round head, grey bun, glasses, a rolling pin."""
    s = scale
    cyl(0.22 * s, 0.55 * s, mat('cloth', dress), loc=(x, y, 0.28 * s), r2=0.12 * s, segs=32, bev=0.03)
    box((0.22 * s, 0.03 * s, 0.32 * s), mat('cloth', '#fbf8f0'), loc=(x, y - 0.17 * s, 0.26 * s), rot=(-12, 0, 0), bev=0.01)
    sphere(0.14 * s, mat('ceramic', SKIN), loc=(x, y, 0.68 * s), segs=32)
    sphere(0.15 * s, mat('cloth', '#cfcfd4'), loc=(x, y + 0.03 * s, 0.73 * s), scale=(1, 1, 0.8), segs=32)
    sphere(0.08 * s, mat('cloth', '#cfcfd4'), loc=(x, y + 0.1 * s, 0.86 * s), segs=20)
    for sx in (-1, 1):
        torus(0.035 * s, 0.008 * s, mat('metal', '#3a3f47'), loc=(x + sx * 0.05 * s, y - 0.13 * s, 0.69 * s), rot=(90, 0, 0))
        capsule((x + sx * 0.18 * s, y - 0.02 * s, 0.48 * s), (x + sx * 0.14 * s, y - 0.2 * s, 0.38 * s), 0.04 * s, mat('cloth', dress))
    cyl(0.04 * s, 0.42 * s, mat('wood', '#c9944a'), loc=(x, y - 0.24 * s, 0.38 * s), rot=(0, 90, 0), segs=16)


def arrow(loc, scale=1.0, rot=(0, 0, 0)):
    pts = [(0, 0), (0.45, -0.45), (0.2, -0.45), (0.32, -0.85), (0.18, -0.9), (0.06, -0.5), (-0.12, -0.68)]
    pts = [(x * scale, y * scale) for x, y in pts]
    prism(pts, 0.1 * scale, mat('plastic', '#fbfbfd', rough=0.2), loc=loc, rot=rot, bev=0.02 * scale)


def build_building(bid, tier, mode='tile'):
    rng = seeded('building', bid, tier, mode)
    t = tier
    kinds = {'cursor': 'stone', 'grandma': 'grass', 'farm': 'grass', 'mine': 'dirt', 'factory': 'stone',
             'bank': 'stone', 'temple': 'sand', 'portal': 'dark'}
    ground(kinds[bid], mode)
    W = 1.9 if mode == 'tile' else 0.85     # half width available
    D = 0.7 if mode == 'tile' else 0.8      # half depth available
    if mode != 'tile':
        t = 2

    if bid == 'cursor':
        cookie_r = [0.32, 0.42, 0.55][t - 1]
        lathe([(0, 0), (0.36, 0), (0.3, 0.12), (0.3, 0.3), (0.38, 0.36), (0, 0.36)], mat('ceramic', '#e8e4dc'), segs=48)
        import bpy
        from core import subject_objects, link
        before = set(subject_objects())
        cookies.build_cookie('classic', {'c1': '#f4a460', 'c2': '#b87333'}, key='tile')
        root = bpy.data.objects.new('c', None)
        link(root)
        for o in set(subject_objects()) - before:
            if o.parent is None:
                o.parent = root
        root.scale = (cookie_r, cookie_r, cookie_r)
        # tilted toward the camera so its face, chips and all, is what you see
        root.rotation_euler = (math.radians(58), 0, 0)
        root.location = (0, 0, 0.36 + cookie_r * 0.75)
        n = [1, 3, 6][t - 1]
        for i in range(n):
            a = (i / n) * 2 * math.pi + 0.6
            rad = 0.0 if n == 1 else (0.75 if mode == 'tile' else 0.55) + 0.25 * (t - 2)
            x, y = rad * math.cos(a) * (1.6 if mode == 'tile' else 1), rad * math.sin(a) * 0.55
            arrow((x + 0.15, y, 1.25 + 0.08 * (i % 2)), scale=0.55, rot=(80, 0, -20 + math.degrees(a) * 0.1))
        if t == 3:
            for i in range(5):
                prism(star_points(4, 0.08, 0.02), 0.02, mat('emit', '#fff0b0', strength=6), loc=(rng.uniform(-1.4, 1.4), -0.3, rng.uniform(0.7, 1.4)), rot=(90, 0, 0), bev=0.004)

    elif bid == 'grandma':
        n = [1, 1, 2][t - 1]
        for i in range(n):
            figure(-0.35 + i * 0.75 if n > 1 else (-0.2 if t > 1 else 0.2), -0.2, scale=1.0 if mode == 'tile' else 0.9)
        box((0.7, 0.45, 0.06), mat('wood', '#a0703a'), loc=(0.75 if mode == 'tile' else 0.45, -0.15, 0.45), bev=0.01)
        for (lx, ly) in [(-0.3, -0.18), (0.3, -0.18), (-0.3, 0.18), (0.3, 0.18)]:
            cyl(0.025, 0.44, mat('wood', '#7a4a22'), loc=((0.75 if mode == 'tile' else 0.45) + lx, -0.15 + ly, 0.22), segs=12, bev=0)
        for i in range(3):
            mini_cookie(((0.6 if mode == 'tile' else 0.3) + i * 0.15, -0.15, 0.5), 0.07, key=f'g{i}')
        if t >= 2:
            top = house(-0.95 if mode == 'tile' else 0.0, 0.3, [0, 0.9, 1.25][t - 1] if mode == 'tile' else 0.8, 0.6, 0.6 if t == 2 else 0.8)
            if t == 3 and top:
                smoke(top, 4)

    elif bid == 'farm':
        rows = [2, 4, 6][t - 1] if mode == 'tile' else 3
        span = 1.5 if mode == 'tile' else 0.8
        for r in range(rows):
            y = -0.55 + r * (1.1 / max(rows - 1, 1)) if mode == 'tile' else -0.5 + r * 0.45
            box((span * 1.2, 0.18, 0.08), mat('soil', '#5a3a1e'), loc=(0.45 if mode == 'tile' else 0.0, y, 0.06), bev=0.03)
            for k in range(5 if mode == 'tile' else 3):
                x = (0.45 if mode == 'tile' else 0.0) - span * 0.5 + k * span / (4 if mode == 'tile' else 2)
                tube([Vector((x, y, 0.08)), Vector((x, y, 0.32))], 0.015, mat('leaf', '#3b8b2e'))
                mini_cookie((x, y, 0.36), 0.075, rot=(60, 0, 0), key=f'f{r}{k}')
        if t >= 2 and mode == 'tile':
            house(-1.35, 0.25, 0.7, 0.55, 0.6, wall='#b5332e', roof='#6b2a1e', chimney=False)
        if t == 3 and mode == 'tile':
            cyl(0.18, 1.0, mat('metal', '#c9ced6', rough=0.4), loc=(-1.75, 0.35, 0.5), segs=32, bev=0.02)
            sphere(0.18, mat('metal', '#c9ced6', rough=0.4), loc=(-1.75, 0.35, 1.0), scale=(1, 1, 0.7), segs=32)

    elif bid == 'mine':
        hill_r = [0.7, 0.9, 1.15][t - 1] if mode == 'tile' else 0.75
        hx = -0.7 if mode == 'tile' else 0.0
        hill = ico(hill_r, mat('stone', '#8a7a68'), loc=(hx, 0.25, 0.0), scale=(1.2, 0.8, 0.9), sub=3)
        displace(hill, strength=0.18, scale=0.4)
        fx = hx
        # the entrance stands at the foot of the hill, wherever the hill reaches
        ey = 0.25 - hill_r * 0.8 - 0.08
        # a dark tunnel running back from the portal into the rock
        box((0.5, 0.7, 0.55), mat('plastic', '#140b06', rough=0.9), loc=(fx, ey + 0.36, 0.28), bev=0.02)
        for sx in (-1, 1):
            box((0.08, 0.1, 0.62), mat('wood', '#7a4a22'), loc=(fx + sx * 0.27, ey, 0.31), bev=0.01)
        box((0.66, 0.12, 0.08), mat('wood', '#7a4a22'), loc=(fx, ey, 0.64), bev=0.01)
        rail = mat('metal', '#5a5f66')
        for sy in (-0.08, 0.08):
            tube([Vector((fx, -0.4 + sy, 0.03)), Vector((fx + 0.8, -0.45 + sy, 0.03)), Vector((fx + 1.8, -0.4 + sy, 0.03))], 0.012, rail)
        ncart = [0, 1, 2][t - 1] if mode == 'tile' else 1
        for c in range(ncart):
            cx = fx + 0.75 + c * 0.7
            box((0.42, 0.3, 0.22), mat('metal', '#6b7078', rough=0.4), loc=(cx, -0.45, 0.2), bev=0.03)
            for i in range(4):
                mini_cookie((cx - 0.12 + 0.08 * i, -0.45, 0.33 + 0.02 * (i % 2)), 0.07, rot=(rng.uniform(-30, 30), rng.uniform(-30, 30), 0), key=f'm{c}{i}')
            for sx in (-1, 1):
                cyl(0.06, 0.04, mat('metal', '#2a2d33'), loc=(cx + sx * 0.14, -0.6, 0.08), rot=(90, 0, 0), segs=16, bev=0)
        if t == 3 and mode == 'tile':
            sphere(0.06, mat('emit', '#ffcf6a', strength=8), loc=(fx + 0.35, -0.42, 0.62), segs=16)
            tube([Vector((1.2, -0.2, 0.05)), Vector((1.5, -0.25, 0.6))], 0.025, mat('wood', '#a0703a'))
            prism([(-0.3, 0), (0.3, 0.05), (0.25, 0.1), (-0.25, 0.08)], 0.05, mat('metal', '#8a9099'), loc=(1.5, -0.25, 0.62), rot=(90, 0, 20), bev=0.01)

    elif bid == 'factory':
        w = [1.1, 1.5, 2.0][t - 1] if mode == 'tile' else 1.1
        fx = -0.4 if mode == 'tile' else 0.0
        brick = mat('stone', '#a04a3a')
        box((w, 0.8, 0.7), brick, loc=(fx, 0.15, 0.35), bev=0.02)
        teeth = max(2, int(w / 0.38))
        for i in range(teeth):
            x = fx - w / 2 + (i + 0.5) * w / teeth
            prism([(-w / teeth / 2, 0), (w / teeth / 2, 0), (w / teeth / 2, 0.28)], 0.8, mat('metal', '#8a9099', rough=0.4), loc=(x, 0.15, 0.7), rot=(90, 0, 0), bev=0.01)
        for i in range(teeth):
            box((w / teeth * 0.55, 0.02, 0.22), mat('emit', '#ffd38a', strength=1.4 if t == 3 else 0.6), loc=(fx - w / 2 + (i + 0.5) * w / teeth, -0.26, 0.38), bev=0)
        nch = [1, 2, 3][t - 1] if mode == 'tile' else 2
        for c in range(nch):
            cx = fx - w / 2 + 0.2 + c * 0.35
            cyl(0.09, 0.9, brick, loc=(cx, 0.4, 1.0), segs=24, bev=0.01)
            smoke((cx, 0.4, 1.5), 3 + (t == 3), scale=0.9)
        if (t >= 2 and mode == 'tile') or mode != 'tile':
            belt_x0 = fx + w / 2 - 0.1
            box((1.2 if mode == 'tile' else 0.6, 0.25, 0.08), mat('rubber', '#2a2d33'), loc=(belt_x0 + (0.5 if mode == 'tile' else 0.2), -0.45, 0.25), bev=0.02)
            for i in range(4 if mode == 'tile' else 2):
                mini_cookie((belt_x0 + 0.05 + i * 0.27, -0.45, 0.32), 0.08, key=f'c{i}')

    elif bid == 'bank':
        cols = [2, 4, 6][t - 1] if mode == 'tile' else 4
        w = 0.35 * cols + 0.3
        marble = mat('ceramic', '#efe9dc')
        for k, (sw, sh) in enumerate([(w + 0.3, 0.08), (w + 0.18, 0.08)]):
            box((sw, 0.95 - k * 0.1, sh), marble, loc=(0, 0.1, 0.04 + k * 0.08), bev=0.01)
        for i in range(cols):
            x = -w / 2 + 0.3 + i * 0.35
            cyl(0.07, 0.7, marble, loc=(x, -0.18, 0.5), segs=24, bev=0.01)
        box((w, 0.7, 0.7), mat('ceramic', '#e2dccd'), loc=(0, 0.25, 0.5), bev=0.01)
        box((w + 0.1, 0.9, 0.1), marble, loc=(0, 0.1, 0.9), bev=0.01)
        prism([(-w / 2 - 0.05, 0), (w / 2 + 0.05, 0), (0, 0.35)], 0.9, marble, loc=(0, 0.1, 0.95), rot=(90, 0, 0), bev=0.02)
        cyl(0.12, 0.03, mat('metal', '#f1c24a', rough=0.15), loc=(0, -0.36, 1.08), rot=(90, 0, 0), segs=32, bev=0.01)
        if t == 3 and mode == 'tile':
            sphere(0.4, mat('metal', '#d7b04a', rough=0.25), loc=(0, 0.25, 1.15), scale=(1, 1, 0.7), segs=48)
        if mode == 'tile' and t >= 2:
            for s in range(t):
                for k in range(3 + s):
                    cyl(0.1, 0.035, mat('metal', '#f1c24a', rough=0.18), loc=(w / 2 + 0.3 + s * 0.25, -0.4, 0.035 + k * 0.04), segs=32, bev=0.008)

    elif bid == 'temple':
        steps = [2, 3, 4][t - 1] if mode == 'tile' else 3
        stone = mat('stone', '#d9c89a')
        base = 1.4 if mode == 'tile' else 1.2
        for k in range(steps):
            s = base - k * (base - 0.35) / steps
            box((s, s * 0.7, 0.2), stone, loc=(0, 0.1, 0.1 + k * 0.2), bev=0.02)
        top = 0.2 * steps
        cyl(0.12, 0.12, stone, loc=(0, 0.1, top + 0.06), segs=24, bev=0.01)
        import bpy
        from core import subject_objects, link
        before = set(subject_objects())
        cookies.build_cookie('classic', {'c1': '#f4a460', 'c2': '#b87333'}, key='temple', golden='#f1c24a' if t >= 2 else None)
        root = bpy.data.objects.new('c', None)
        link(root)
        for o in set(subject_objects()) - before:
            if o.parent is None:
                o.parent = root
        root.scale = (0.22, 0.22, 0.22)
        root.rotation_euler = (math.radians(70), 0, 0)
        root.location = (0, 0.1, top + 0.33)
        if t >= 2:
            for sx in (-1, 1):
                cyl(0.06, 0.6, stone, loc=(sx * base * 0.42, -0.2, 0.3), segs=20, bev=0.01)
        if t == 3:
            for sx in (-1, 1):
                cyl(0.08, 0.12, mat('metal', '#5a4a3a'), loc=(sx * base * 0.42, -0.2, 0.66), segs=20)
                sphere(0.07, mat('emit', '#ffb347', strength=10), loc=(sx * base * 0.42, -0.2, 0.78), scale=(1, 1, 1.4), segs=16)

    elif bid == 'portal':
        R = [0.45, 0.6, 0.75][t - 1] if mode == 'tile' else 0.6
        ring = torus(R, 0.1, mat('stone', '#6a6478'), loc=(0, 0.1, R + 0.12), rot=(90, 0, 0), rseg=16)
        disc = cyl(R - 0.06, 0.03, emissive_pattern('#3a1a6a', '#c48bff', strength=6, scale=4, kind='cracks', dark='#1a0a3a', width=0.05), loc=(0, 0.1, R + 0.12), rot=(90, 0, 0), segs=64, bev=0)
        for i in range(8):
            a = i / 8 * 2 * math.pi
            box((0.08, 0.06, 0.08), mat('emit', '#c48bff', strength=3), loc=(R * math.cos(a), 0.0, R + 0.12 + R * math.sin(a)), rot=(0, math.degrees(a), 0), bev=0.01)
        box((R * 1.4, 0.4, 0.12), mat('stone', '#6a6478'), loc=(0, 0.1, 0.06), bev=0.02)
        n = [2, 4, 7][t - 1] if mode == 'tile' else 3
        for i in range(n):
            a = i * 2.3
            mini_cookie((math.cos(a) * (R + 0.35) * (1.3 if mode == 'tile' else 1), -0.25, R + 0.1 + math.sin(a) * 0.4), 0.08, rot=(rng.uniform(0, 90), rng.uniform(0, 90), 0), key=f'p{i}')
        if t == 3 and mode == 'tile':
            for sx in (-1, 1):
                prism([(-0.12, 0), (0.12, 0), (0.06, 1.1), (-0.06, 1.1)], 0.2, mat('stone', '#4a4458'), loc=(sx * 1.45, 0.1, 0.0), rot=(90, 0, 0), bev=0.02)
                box((0.05, 0.02, 0.5), mat('emit', '#c48bff', strength=3), loc=(sx * 1.45, -0.01, 0.55), bev=0)
