"""
Theme backdrops and the share image.

A backdrop sits behind the cookie and the interface, so it is deliberately soft:
shallow depth of field, low contrast in the middle where the cookie goes, and
the theme's own swatches for the sky and the light. The same scene is rendered
wide for desktops and tall for phones.
"""
import math

import bpy
from mathutils import Vector

from core import (
    box, cyl, emissive_pattern, hexrgb, ico, lathe, link, mat, mix_rgb, prism, seeded, sphere,
    star_points, torus, tube, displace,
)
import cookies
from models import mini_cookie


def _gradient_sky(top, bottom, strength=1.0):
    """A huge emissive backdrop card: a vertical gradient between two theme colours."""
    m = bpy.data.materials.new('sky')
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    outn = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = hexrgb(bottom)
    ramp.color_ramp.elements[1].color = hexrgb(top)
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
    em.inputs['Strength'].default_value = strength
    nt.links.new(em.outputs['Emission'], outn.inputs['Surface'])
    card = box((80, 0.2, 40), None, loc=(0, 30, 10), bev=0)
    card.data.materials.append(m)
    return card


def _nebula(a, b):
    """A wall of glowing cloud: two layers of noise, coloured by the theme accents."""
    m = bpy.data.materials.new('nebula')
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    outn = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 0.07
    n1.inputs['Detail'].default_value = 8
    n1.inputs['Roughness'].default_value = 0.62
    n2 = nt.nodes.new('ShaderNodeTexNoise')
    n2.inputs['Scale'].default_value = 0.035
    n2.inputs['Detail'].default_value = 3
    for n in (n1, n2):
        nt.links.new(tc.outputs['Object'], n.inputs['Vector'])
    density = nt.nodes.new('ShaderNodeValToRGB')
    density.color_ramp.elements[0].position = 0.45
    density.color_ramp.elements[0].color = (0, 0, 0, 1)
    density.color_ramp.elements[1].position = 0.78
    density.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(n1.outputs['Fac'], density.inputs['Fac'])
    hue = nt.nodes.new('ShaderNodeValToRGB')
    hue.color_ramp.elements[0].color = hexrgb(a)
    hue.color_ramp.elements[1].color = hexrgb(b)
    nt.links.new(n2.outputs['Fac'], hue.inputs['Fac'])
    mix = nt.nodes.new('ShaderNodeMixRGB')
    mix.blend_type = 'MULTIPLY'
    mix.inputs['Fac'].default_value = 1.0
    nt.links.new(hue.outputs['Color'], mix.inputs['Color1'])
    nt.links.new(density.outputs['Color'], mix.inputs['Color2'])
    nt.links.new(mix.outputs['Color'], em.inputs['Color'])
    em.inputs['Strength'].default_value = 1.4
    nt.links.new(em.outputs['Emission'], outn.inputs['Surface'])
    card = box((120, 0.2, 120), None, loc=(0, 30, 10), bev=0)
    card.data.materials.append(m)


def _camera(shape, loc=(0, -9, 2.4), target=(0, 0, 1.4), fstop=2.2, focus=7.5, lens=40):
    s = bpy.context.scene
    cd = bpy.data.cameras.new('cam')
    cd.lens = lens if shape == 'wide' else lens * 0.62
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = fstop
    cd.dof.focus_distance = focus
    cam = bpy.data.objects.new('cam', cd)
    s.collection.objects.link(cam)
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    s.camera = cam


def _sun(color='#fff2dc', energy=3.0, angle=(50, 0, -40)):
    ld = bpy.data.lights.new('sun', 'SUN')
    ld.energy = energy
    ld.color = hexrgb(color)[:3]
    ld.angle = math.radians(8)
    lo = bpy.data.objects.new('sun', ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.rotation_euler = [math.radians(a) for a in angle]


def _point(loc, color, energy=200, size=0.5):
    ld = bpy.data.lights.new('pt', 'POINT')
    ld.energy = energy
    ld.color = hexrgb(color)[:3]
    ld.shadow_soft_size = size
    lo = bpy.data.objects.new('pt', ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.location = loc


def _ground(color, kind='stone', size=60):
    box((size, size, 0.2), mat(kind, color), loc=(0, 10, -0.1), bev=0)


def _world(color, strength=0.3):
    w = bpy.context.scene.world
    w.node_tree.nodes['Background'].inputs['Color'].default_value = hexrgb(color)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = strength


def _palm(x, y, h=4.0):
    pts = [Vector((x, y, 0)), Vector((x + 0.2, y, h * 0.5)), Vector((x + 0.5, y, h))]
    tube(pts, 0.14, mat('wood', '#8a6a4a'), taper=[1.2, 1.0, 0.7])
    for i in range(7):
        a = i / 7 * 2 * math.pi
        tip = Vector((x + 0.5 + 1.6 * math.cos(a), y + 1.6 * math.sin(a), h - 0.7))
        tube([Vector((x + 0.5, y, h)), Vector((x + 0.5 + 0.9 * math.cos(a), y + 0.9 * math.sin(a), h + 0.2)), tip], 0.12,
             mat('leaf', '#2e8b57'), taper=[1.5, 1.2, 0.3])


def _tree(x, y, h, crown, color, trunk='#6b4a2e', blobs=6, rng=None):
    tube([Vector((x, y, 0)), Vector((x + 0.1, y, h * 0.6))], 0.12, mat('wood', trunk))
    for i in range(blobs):
        a = i * 2.4
        sphere(crown * (0.7 + 0.3 * ((i * 37) % 5) / 5), mat('leaf', color),
               loc=(x + math.cos(a) * crown * 0.6, y + math.sin(a) * crown * 0.4, h * 0.6 + crown * 0.5 + (i % 3) * 0.25), segs=24)


def _cookies_scatter(rng, n, area, z=(0.1, 0.1), r=(0.25, 0.4)):
    for i in range(n):
        x = rng.uniform(*area[0])
        y = rng.uniform(*area[1])
        mini_cookie((x, y, rng.uniform(*z)), rng.uniform(*r), rot=(rng.uniform(0, 40), rng.uniform(-20, 20), rng.uniform(0, 360)), key=f's{i}')


def backdrop(theme, shape):
    th = theme['id']
    sw = theme['swatches']        # [bg, bg-2, accent, accent-2]
    rng = seeded('backdrop', th)
    bpy.context.scene.cycles.samples = bpy.context.scene.cycles.samples
    if th == 'lagoon':
        _gradient_sky('#1e7fa6', '#ffd9a8', 1.2)
        box((80, 40, 0.1), mat('glaze', '#11c2d8'), loc=(0, 28, 0.05), bev=0)
        _ground('#e8cf9a', 'dough' if False else 'soil')
        box((60, 12, 0.2), mat('dough', '#f1dcae', dark='#e2c48c'), loc=(0, -1, 0.0), bev=0)
        for (x, y, h) in [(-6, 4, 4.5), (-4.2, 7, 5.2), (5.5, 5, 4.8), (7.5, 8, 5.5)]:
            _palm(x, y, h)
        box((2.4, 1.8, 1.6), mat('wood', '#c9944a'), loc=(3.2, 6, 0.8), bev=0.05)
        cyl(2.0, 1.2, mat('cloth', '#d8b878'), loc=(3.2, 6, 2.1), r2=0.1, segs=32, bev=0.0)
        _sun('#ffd9a8', 3.0, (70, 0, -60))
        _world('#ffcf99', 0.4)
        _cookies_scatter(rng, 5, ((-3, 3), (-2, 1)))
    elif th == 'classic':
        _gradient_sky(sw[1], sw[0], 0.6)
        box((40, 0.4, 12), mat('stone', '#6a3a2a'), loc=(0, 6, 6), bev=0)
        _ground('#4a2e1e', 'wood')
        for row in range(3):
            box((7, 0.6, 0.1), mat('wood', '#7a4a22'), loc=(0, 5.6, 1.2 + row * 1.3), bev=0.02)
            for k in range(6):
                x = -3 + k * 1.2 + rng.uniform(-0.2, 0.2)
                lathe([(0, 0), (0.32, 0), (0.36, 0.1), (0.36, 0.8), (0.25, 0.9), (0, 0.92)], mat('glass', '#f0f8ff'), segs=32, loc=(x, 5.5, 1.25 + row * 1.3))
                mini_cookie((x, 5.5, 1.45 + row * 1.3), 0.25, rot=(10, 0, k * 40), key=f'j{row}{k}')
        for x in (-4, 4):
            _point((x, 3, 4.5), '#ffb46a', 450, 0.6)
            sphere(0.25, mat('emit', '#ffcf8a', strength=6), loc=(x, 3, 4.5), segs=24)
        _world('#2a1a12', 0.15)
        box((12, 2, 0.9), mat('wood', '#5a3420'), loc=(0, -0.5, 0.45), bev=0.04)
    elif th == 'midnight':
        _gradient_sky('#120a2a', '#05070f', 1.0)
        _ground('#0a0f1c', 'glaze')
        for i in range(26):
            x = -16 + i * 1.3 + rng.uniform(-0.3, 0.3)
            h = rng.uniform(2, 9)
            box((1.1, 1.1, h), mat('plastic', '#0f1428', rough=0.3), loc=(x, 12 + rng.uniform(0, 4), h / 2), bev=0.02)
            for k in range(int(h * 1.5)):
                if rng.random() < 0.45:
                    c = sw[2] if rng.random() < 0.6 else sw[3]
                    box((0.18, 0.02, 0.14), mat('emit', c, strength=4), loc=(x + rng.uniform(-0.35, 0.35), 11.4, 0.6 + k * 0.6), bev=0)
        for c, x in ((sw[2], -5), (sw[3], 5)):
            _point((x, 4, 2), c, 600, 1.0)
        _world('#05070f', 0.1)
    elif th == 'sakura':
        _gradient_sky('#ffe6ef', '#fdf3f6', 1.1)
        _ground('#f4e2d8', 'soil')
        for (x, y, h) in [(-6, 6, 3.5), (-3, 10, 4), (4, 7, 3.8), (7, 11, 4.2), (0, 14, 4.4)]:
            _tree(x, y, h, 1.6, '#f4a8bf', trunk='#5a3a2e', blobs=8)
        for i in range(60):
            prism(star_points(5, 0.06, 0.04), 0.01, mat('leaf', '#f7b6c8'), loc=(rng.uniform(-8, 8), rng.uniform(-2, 8), rng.uniform(0.02, 3)), rot=(rng.uniform(0, 90), rng.uniform(0, 90), 0), bev=0)
        _sun('#fff4f6', 3.5, (55, 0, -30))
        _world('#ffe6ef', 0.6)
    elif th == 'forest':
        _gradient_sky('#16281d', '#0f1c14', 1.0)
        _ground('#1f3a24', 'soil')
        for i in range(18):
            x = rng.uniform(-12, 12)
            y = rng.uniform(4, 16)
            h = rng.uniform(4, 8)
            cyl(0.18, h * 0.4, mat('wood', '#3a2a1a'), loc=(x, y, h * 0.2), segs=12)
            for k in range(3):
                cyl(1.6 - k * 0.4, h * 0.35, mat('leaf', '#1f5a2e'), loc=(x, y, h * 0.35 + k * h * 0.2), r2=0.05, segs=16, bev=0)
        for i in range(30):
            sphere(0.04, mat('emit', sw[2], strength=12), loc=(rng.uniform(-6, 6), rng.uniform(0, 8), rng.uniform(0.5, 3)), segs=8)
        cyl(0.5, 3, mat('wood', '#5a3a22'), loc=(-2.5, 1.2, 0.3), rot=(0, 90, 15), segs=24)
        _point((0, 1, 3), sw[3], 300, 1)
        _world('#0f1c14', 0.15)
    elif th == 'ember':
        _gradient_sky('#2a0c06', '#0a0504', 1.0)
        box((60, 40, 0.2), emissive_pattern('#1a0c08', '#ff6a1a', strength=5, scale=0.6, kind='cracks', dark='#0a0504', width=0.02), loc=(0, 10, -0.1), bev=0)
        for i in range(12):
            r = ico(rng.uniform(0.6, 2.0), mat('stone', '#2a1a14'), loc=(rng.uniform(-10, 10), rng.uniform(3, 14), 0), scale=(1, 1, 0.8), sub=2)
            displace(r, strength=0.3, scale=0.5)
        for i in range(40):
            sphere(0.03, mat('emit', '#ffb347', strength=14), loc=(rng.uniform(-6, 6), rng.uniform(0, 6), rng.uniform(0.3, 4)), segs=8)
        _point((0, 3, 1), '#ff5a1a', 900, 2)
        _world('#1a0806', 0.15)
    elif th == 'daylight':
        _gradient_sky('#c9d8e8', '#e8e6dd', 0.6)
        # a kitchen wall: soft tiles, a window, open shelves with jars
        box((40, 0.4, 12), mat('ceramic', '#e6e1d4'), loc=(0, 6, 6), bev=0)
        for k in range(14):
            box((40, 0.02, 0.012), mat('ceramic', '#cfc8b8'), loc=(0, 5.78, 0.9 + k * 0.35), bev=0)
        box((4.2, 0.1, 2.6), mat('emit', '#eaf2ff', strength=1.3), loc=(3.2, 5.75, 3.6), bev=0)
        box((4.5, 0.2, 0.15), mat('wood', '#b07c42'), loc=(3.2, 5.7, 2.25), bev=0.02)
        for row in range(2):
            box((3.6, 0.5, 0.08), mat('wood', '#b07c42'), loc=(-3.6, 5.55, 2.4 + row * 1.1), bev=0.02)
            for k in range(4):
                x = -5 + k * 0.9
                lathe([(0, 0), (0.25, 0), (0.28, 0.08), (0.28, 0.6), (0.18, 0.68), (0, 0.7)], mat('ceramic', ['#5a9edc', '#e8a44a', '#f2efe6', '#7fb07f'][(k + row) % 4]), segs=32, loc=(x, 5.5, 2.45 + row * 1.1))
        _ground('#d9d4c6', 'wood')
        box((14, 2.4, 1.0), mat('ceramic', '#fbfbf8'), loc=(0, -0.2, 0.5), bev=0.04)
        for (x, c) in [(-4.5, '#5a9edc'), (4.8, '#e8a44a')]:
            lathe([(0, 0), (0.35, 0), (0.42, 0.6), (0, 0.6)], mat('ceramic', c), segs=32, loc=(x, 0.2, 1.0))
            for k in range(5):
                sphere(0.25, mat('leaf', '#4caf50'), loc=(x + 0.2 * math.cos(k * 1.3), 0.2 + 0.2 * math.sin(k * 1.3), 1.8 + 0.15 * k), segs=16)
        _sun('#fff3e0', 2.2, (55, 0, 30))
        _world('#dfe6ee', 0.35)
    elif th == 'candy':
        _gradient_sky('#4a1263', '#2b0a3d', 1.0)
        _ground('#6a2a83', 'glaze')
        for i in range(10):
            x = rng.uniform(-9, 9)
            y = rng.uniform(4, 14)
            h = rng.uniform(2, 4)
            cyl(0.07, h, mat('plastic', '#ffffff'), loc=(x, y, h / 2), segs=12)
            c = [sw[2], sw[3], '#ffd166', '#7bdff2'][i % 4]
            cyl(0.9, 0.3, mat('glaze', c), loc=(x, y, h), rot=(85, 0, 0), segs=48, bev=0.1)
        for i in range(25):
            c = [sw[2], sw[3], '#ffd166', '#7bdff2'][i % 4]
            lathe([(0, 0), (0.3, 0), (0.28, 0.3), (0, 0.42)], mat('glaze', c), segs=32, loc=(rng.uniform(-6, 6), rng.uniform(0, 8), 0))
        _point((0, 2, 3), '#ff9ad5', 500, 1.5)
        _world('#2b0a3d', 0.3)
    elif th == 'void':
        _world('#000000', 0.0)
        # nebula: soft procedural clouds in the theme's two accents, on the back card
        _nebula(sw[2], sw[3])
        for i in range(220):
            sphere(0.03, mat('emit', '#ffffff', strength=8), loc=(rng.uniform(-20, 20), 24, rng.uniform(-4, 16)), segs=6)
        for i in range(7):
            mini_cookie((rng.uniform(-5, 5), rng.uniform(0, 8), rng.uniform(0.5, 4)), rng.uniform(0.25, 0.5), rot=(rng.uniform(0, 360), rng.uniform(0, 360), 0), key=f'v{i}')
        _point((0, -2, 3), sw[2], 400, 2)
        # a soft warm light from the viewer's side, so the floating cookies read as cookies
        _point((1.5, -6, 4), '#ffe6c8', 2600, 3)
    # Focus on the middle distance; the void's nebula sits far behind it and blurs.
    _camera(shape, loc=(0, -9, 2.2), target=(0, 2, 2.0), fstop=1.6, focus=8 if th == 'void' else 12)


def promo(items):
    """Share card: the classic cookie, the golden cookie and a few buildings, warmly lit."""
    _gradient_sky('#5a2e18', '#22223a', 1.1)
    _world('#3a2416', 0.35)
    _ground('#3a2416', 'wood')
    from core import subject_objects

    def place_cookie(skin, colors, loc, scale, rot, golden=None):
        before = set(subject_objects())
        cookies.build_cookie(skin, colors, key='promo', golden=golden)
        root = bpy.data.objects.new('c', None)
        link(root)
        for o in set(subject_objects()) - before:
            if o.parent is None:
                o.parent = root
        root.scale = (scale,) * 3
        root.rotation_euler = [math.radians(a) for a in rot]
        root.location = loc

    classic = next(s for s in items['skins'] if s['id'] == 'classic')['colors']
    # the left half carries the cookies; the right half is left for the title
    place_cookie('classic', classic, (-1.9, 0.6, 1.25), 1.25, (72, 0, -10))
    place_cookie('classic', classic, (-0.2, 1.8, 0.95), 0.55, (72, 0, 18), golden='#f1c24a')
    rng = seeded('promo')
    _cookies_scatter(rng, 6, ((-4, 4), (-1.2, 0.5)), z=(0.08, 0.1), r=(0.25, 0.35))
    for x in (-4.5, 4.5):
        _point((x, -1, 4), '#ffb46a', 700, 1.0)
    _point((0, -4, 2), '#ffe2c0', 400, 2.0)
    _camera('wide', loc=(0, -7.5, 2.6), target=(0, 1, 1.2), fstop=2.8, focus=7.6, lens=38)
