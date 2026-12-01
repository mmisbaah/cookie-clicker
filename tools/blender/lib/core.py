"""
Scene, studio rig, material library and geometry helpers for the Cookie Empire
art pipeline. Everything here is generated in code: no imported models, no
image textures, no HDRI. The world light is a flat colour.

The rig follows tools/ICON-ART.md: one key light from the upper left, a soft
fill, a thin rim, a three-quarter orthographic camera (no perspective
distortion), a transparent background and a soft contact shadow underneath.
"""
import math
import zlib
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

# ---------------------------------------------------------------------------
# Scene
# ---------------------------------------------------------------------------

SUBJECT = 'subject'
_cache = {}


def seeded(*parts):
    """A random generator that gives the same stream for the same name, every run."""
    return random.Random(zlib.crc32('|'.join(str(p) for p in parts).encode()))


def reset(samples=64, size=(512, 512), transparent=True):
    _cache.clear()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.02
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 6
    s.cycles.transparent_max_bounces = 8
    s.cycles.transmission_bounces = 6
    s.render.resolution_x, s.render.resolution_y = size
    s.render.resolution_percentage = 100
    s.render.film_transparent = transparent
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGBA'
    s.render.image_settings.color_depth = '8'
    s.view_settings.view_transform = 'AgX'
    try:
        s.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    s.render.threads_mode = 'AUTO'
    world = bpy.data.worlds.new('world')
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.62, 0.66, 0.74, 1)
    bg.inputs['Strength'].default_value = 0.35
    s.world = world
    col = bpy.data.collections.new(SUBJECT)
    s.collection.children.link(col)
    return s


def subject_objects():
    return [o for o in bpy.data.collections[SUBJECT].all_objects if o.type in {'MESH', 'CURVE'}]


def link(obj):
    bpy.data.collections[SUBJECT].objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

def hexrgb(h, alpha=1.0):
    h = h.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), alpha)


def mix_rgb(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3)) + (1.0,)


def _bsdf(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    return m, nt, p


def _set(p, **kw):
    names = {
        'color': 'Base Color', 'metal': 'Metallic', 'rough': 'Roughness', 'ior': 'IOR',
        'sss': 'Subsurface Weight', 'coat': 'Coat Weight', 'coat_rough': 'Coat Roughness',
        'sheen': 'Sheen Weight', 'trans': 'Transmission Weight', 'emit': 'Emission Color',
        'emit_strength': 'Emission Strength', 'spec': 'Specular IOR Level', 'aniso': 'Anisotropic',
        'alpha': 'Alpha',
    }
    for k, v in kw.items():
        sock = p.inputs.get(names[k])
        if sock is not None:
            sock.default_value = v


def _bump(nt, p, strength=0.2, scale=12.0, detail=6.0, kind='noise', distance=0.02):
    tc = nt.nodes.new('ShaderNodeTexCoord')
    if kind == 'noise':
        tex = nt.nodes.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value = scale
        tex.inputs['Detail'].default_value = detail
        out = tex.outputs['Fac']
    else:
        tex = nt.nodes.new('ShaderNodeTexVoronoi')
        tex.feature = 'DISTANCE_TO_EDGE'
        tex.inputs['Scale'].default_value = scale
        out = tex.outputs['Distance']
    nt.links.new(tc.outputs['Object'], tex.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    bump.inputs['Distance'].default_value = distance
    nt.links.new(out, bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
    return bump


def mat(kind, color='#888888', **kw):
    """The shared material library. Same kind and colour -> same material."""
    key = (kind, color, tuple(sorted(kw.items())))
    if key in _cache and _cache[key].name in bpy.data.materials:
        return _cache[key]
    c = hexrgb(color) if isinstance(color, str) else color
    m, nt, p = _bsdf(f'{kind}-{color}')
    if kind == 'dough':
        # Baked dough: soft highlight, a little warmth under the surface, and a
        # mottled colour between the lit and the shaded tone of the skin.
        dark = hexrgb(kw.get('dark', color)) if isinstance(kw.get('dark', color), str) else kw['dark']
        tc = nt.nodes.new('ShaderNodeTexCoord')
        noise = nt.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = kw.get('mottle', 5.0)
        noise.inputs['Detail'].default_value = 4
        nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[0].color = c
        ramp.color_ramp.elements[1].position = 0.75
        ramp.color_ramp.elements[1].color = dark
        nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
        _set(p, rough=0.72, sss=0.06, spec=0.35)
        p.inputs['Subsurface Radius'].default_value = (0.4, 0.2, 0.1)
        if p.inputs.get('Subsurface Scale'):
            p.inputs['Subsurface Scale'].default_value = 0.05
        _bump(nt, p, strength=kw.get('bump', 0.35), scale=kw.get('grain', 28), detail=8)
    elif kind == 'chocolate':
        _set(p, color=c, rough=0.28, spec=0.6, coat=0.25, coat_rough=0.2)
        _bump(nt, p, strength=0.08, scale=40)
    elif kind == 'glaze':
        _set(p, color=c, rough=0.18, coat=0.8, coat_rough=0.05, spec=0.6)
        _bump(nt, p, strength=0.04, scale=18)
    elif kind == 'metal':
        _set(p, color=c, metal=1.0, rough=kw.get('rough', 0.26), aniso=0.3)
        _bump(nt, p, strength=0.03, scale=60)
    elif kind == 'glass':
        # Icon glass: mostly see-through with a strong glossy skin. Physically
        # transmissive glass over a transparent background has nothing behind it
        # to refract and renders near-black; this keeps contents visible and
        # still reads as glass from its rim highlights.
        _set(p, color=c, rough=kw.get('rough', 0.03), ior=kw.get('ior', 1.45), spec=0.9, coat=1.0, coat_rough=0.0, alpha=0.28)
    elif kind == 'ceramic':
        _set(p, color=c, rough=0.3, coat=0.6, coat_rough=0.08)
    elif kind == 'plastic':
        _set(p, color=c, rough=kw.get('rough', 0.35), spec=0.5)
    elif kind == 'cloth':
        _set(p, color=c, rough=0.92, sheen=0.6)
        _bump(nt, p, strength=0.12, scale=90, detail=2)
    elif kind == 'wood':
        tc = nt.nodes.new('ShaderNodeTexCoord')
        wave = nt.nodes.new('ShaderNodeTexWave')
        wave.wave_type = 'RINGS'
        wave.inputs['Scale'].default_value = 3
        wave.inputs['Distortion'].default_value = 6
        wave.inputs['Detail'].default_value = 3
        nt.links.new(tc.outputs['Object'], wave.inputs['Vector'])
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color = c
        ramp.color_ramp.elements[1].color = mix_rgb(c, (0, 0, 0, 1), 0.35)
        nt.links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
        _set(p, rough=0.6)
        _bump(nt, p, strength=0.1, scale=30)
    elif kind == 'soil':
        tc = nt.nodes.new('ShaderNodeTexCoord')
        noise = nt.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 18
        noise.inputs['Detail'].default_value = 10
        nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color = mix_rgb(c, (0, 0, 0, 1), 0.45)
        ramp.color_ramp.elements[1].color = c
        nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
        _set(p, rough=0.95)
        _bump(nt, p, strength=0.6, scale=40, detail=10)
    elif kind == 'stone':
        tc = nt.nodes.new('ShaderNodeTexCoord')
        noise = nt.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 6
        noise.inputs['Detail'].default_value = 8
        nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color = mix_rgb(c, (0, 0, 0, 1), 0.25)
        ramp.color_ramp.elements[1].color = mix_rgb(c, (1, 1, 1, 1), 0.12)
        nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
        _set(p, rough=0.85)
        _bump(nt, p, strength=0.45, scale=14, detail=8)
    elif kind == 'leaf':
        _set(p, color=c, rough=0.45, sss=0.1, coat=0.2)
        _bump(nt, p, strength=0.1, scale=25)
    elif kind == 'paper':
        _set(p, color=c, rough=0.8)
        _bump(nt, p, strength=0.08, scale=70)
    elif kind == 'emit':
        _set(p, color=c, emit=c, emit_strength=kw.get('strength', 4.0), rough=0.4)
    elif kind == 'kernels':
        # corn: glossy yellow broken into rounded kernels by a cell pattern
        _set(p, color=c, rough=0.3, coat=0.4, spec=0.6)
        tc = nt.nodes.new('ShaderNodeTexCoord')
        vor = nt.nodes.new('ShaderNodeTexVoronoi')
        vor.feature = 'DISTANCE_TO_EDGE'
        vor.inputs['Scale'].default_value = kw.get('scale', 22)
        nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
        bump = nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.8
        bump.inputs['Distance'].default_value = 0.03
        nt.links.new(vor.outputs['Distance'], bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
    elif kind == 'crystal':
        # cut sugar: glossy, a little translucent, bright where facets catch light
        _set(p, color=c, rough=0.06, coat=1.0, coat_rough=0.0, trans=0.35, ior=1.6, spec=0.9)
    elif kind == 'rubber':
        _set(p, color=c, rough=0.6)
    else:
        raise ValueError(kind)
    _cache[key] = m
    return m


def emissive_pattern(base, glow, strength=6.0, scale=6.0, kind='cracks', base_mat='dough', dark=None, width=0.06):
    """A dough (or other) surface whose cracks or speckles glow: lava, stardust."""
    m, nt, p = _bsdf(f'pattern-{kind}-{glow}')
    c = hexrgb(base)
    g = hexrgb(glow)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    vor.inputs['Scale'].default_value = scale
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    if kind == 'cracks':
        vor.feature = 'DISTANCE_TO_EDGE'
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
        ramp.color_ramp.elements[1].position = width
        ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
        nt.links.new(vor.outputs['Distance'], ramp.inputs['Fac'])
    else:  # speckles: tiny bright points
        vor.feature = 'F1'
        vor.inputs['Randomness'].default_value = 1.0
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
        ramp.color_ramp.elements[1].position = 0.08
        ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
        nt.links.new(vor.outputs['Distance'], ramp.inputs['Fac'])
    # The ramp only gates how strongly it glows; the glow's colour is fixed.
    mulnode = nt.nodes.new('ShaderNodeMath')
    mulnode.operation = 'MULTIPLY'
    mulnode.inputs[1].default_value = strength
    nt.links.new(ramp.outputs['Color'], mulnode.inputs[0])
    nt.links.new(mulnode.outputs[0], p.inputs['Emission Strength'])
    p.inputs['Emission Color'].default_value = g
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 5
    nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].color = c
    cr.color_ramp.elements[1].color = hexrgb(dark) if dark else mix_rgb(c, (0, 0, 0, 1), 0.4)
    nt.links.new(noise.outputs['Fac'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], p.inputs['Base Color'])
    _set(p, rough=0.7 if base_mat == 'dough' else 0.3)
    _bump(nt, p, strength=0.3, scale=28)
    return m


def assign(obj, material):
    if obj.data.materials:
        obj.data.materials[0] = material
    else:
        obj.data.materials.append(material)
    return obj


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------

def _obj_from_bm(bm, name, material=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for poly in me.polygons:
            poly.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    link(obj)
    if material is not None:
        assign(obj, material)
    return obj


def place(obj, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    obj.location = loc
    obj.rotation_euler = Euler([math.radians(a) for a in rot])
    obj.scale = scale if not isinstance(scale, (int, float)) else (scale, scale, scale)
    return obj


def bevel(obj, width=0.03, segments=3, angle=40):
    m = obj.modifiers.new('bevel', 'BEVEL')
    m.width = width
    m.segments = segments
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    m.harden_normals = False
    return obj


def subsurf(obj, levels=2):
    m = obj.modifiers.new('subsurf', 'SUBSURF')
    m.levels = levels
    m.render_levels = levels
    return obj


def displace(obj, strength=0.05, scale=0.6, kind='CLOUDS', seed=0):
    tex = bpy.data.textures.new(f'disp{len(bpy.data.textures)}', kind)
    if kind == 'CLOUDS':
        tex.noise_scale = scale
        tex.noise_depth = 2
    m = obj.modifiers.new('disp', 'DISPLACE')
    m.texture = tex
    m.strength = strength
    m.mid_level = 0.5
    m.texture_coords = 'LOCAL'
    return obj


def box(size=(1, 1, 1), material=None, loc=(0, 0, 0), rot=(0, 0, 0), bev=0.04, name='box'):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    o = _obj_from_bm(bm, name, material, smooth=False)
    place(o, loc, rot)
    if bev:
        bevel(o, bev, 3)
    return o


def sphere(r=0.5, material=None, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), segs=48, name='sphere'):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=segs // 2, radius=r)
    o = _obj_from_bm(bm, name, material)
    place(o, loc, rot, scale)
    return o


def ico(r=0.5, material=None, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), sub=2, smooth=True, name='ico'):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    o = _obj_from_bm(bm, name, material, smooth=smooth)
    place(o, loc, rot, scale)
    return o


def cyl(r=0.5, h=1.0, material=None, loc=(0, 0, 0), rot=(0, 0, 0), segs=48, r2=None, bev=0.02, name='cyl', smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    o = _obj_from_bm(bm, name, material, smooth=smooth)
    place(o, loc, rot)
    if bev:
        bevel(o, bev, 2, angle=50)
    return o


def torus(R=0.5, r=0.15, material=None, loc=(0, 0, 0), rot=(0, 0, 0), seg=64, rseg=24, name='torus', scale=(1, 1, 1)):
    bm = bmesh.new()
    verts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        ring = []
        for j in range(rseg):
            b = 2 * math.pi * j / rseg
            x = (R + r * math.cos(b)) * math.cos(a)
            y = (R + r * math.cos(b)) * math.sin(a)
            z = r * math.sin(b)
            ring.append(bm.verts.new((x, y, z)))
        verts.append(ring)
    for i in range(seg):
        for j in range(rseg):
            a, b = verts[i][j], verts[(i + 1) % seg][j]
            c, d = verts[(i + 1) % seg][(j + 1) % rseg], verts[i][(j + 1) % rseg]
            bm.faces.new((a, b, c, d))
    o = _obj_from_bm(bm, name, material)
    place(o, loc, rot, scale)
    return o


def lathe(profile, material=None, segs=64, loc=(0, 0, 0), rot=(0, 0, 0), name='lathe', wobble=None, smooth=True):
    """Spin a (radius, height) profile, bottom to top, round the z axis.

    A profile point with radius 0 closes the shape there. `wobble(angle)` returns
    a radius factor per angle, for things that are round but hand-made.
    """
    bm = bmesh.new()
    rings = []
    for (r, z) in profile:
        ring = []
        if r <= 1e-6:
            ring = [bm.verts.new((0, 0, z))]
        else:
            for i in range(segs):
                a = 2 * math.pi * i / segs
                k = wobble(a, z) if wobble else 1.0
                ring.append(bm.verts.new((r * k * math.cos(a), r * k * math.sin(a), z)))
        rings.append(ring)
    for ra, rb in zip(rings, rings[1:]):
        if len(ra) == 1 and len(rb) == 1:
            continue
        if len(ra) == 1:
            for i in range(segs):
                bm.faces.new((ra[0], rb[i], rb[(i + 1) % segs]))
        elif len(rb) == 1:
            for i in range(segs):
                bm.faces.new((ra[i], rb[0], ra[(i + 1) % segs]))
        else:
            for i in range(segs):
                bm.faces.new((ra[i], ra[(i + 1) % segs], rb[(i + 1) % segs], rb[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = _obj_from_bm(bm, name, material, smooth=smooth)
    place(o, loc, rot)
    return o


def prism(points, depth=0.2, material=None, loc=(0, 0, 0), rot=(0, 0, 0), bev=0.03, name='prism', scale=(1, 1, 1)):
    """Extrude a 2D outline (x, y points, any winding) by `depth` along z, centred."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, -depth / 2)) for x, y in points]
    face = bm.faces.new(vs)
    bmesh.ops.recalc_face_normals(bm, faces=[face])
    if face.normal.z > 0:
        face.normal_flip()
    res = bmesh.ops.extrude_face_region(bm, geom=[face])
    top = [g for g in res['geom'] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, 0, depth)), verts=top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = _obj_from_bm(bm, name, material, smooth=False)
    place(o, loc, rot, scale)
    if bev:
        bevel(o, bev, 3, angle=30)
    return o


def tube(points, radius=0.05, material=None, name='tube', taper=None, closed=False, res=12):
    """A round tube along a polyline of 3D points (stems, handles, drizzles)."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = 4
    cu.resolution_u = res
    cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(points) - 1)
    for bp, p in zip(sp.bezier_points, points):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    sp.use_cyclic_u = closed
    if taper:
        for bp, t in zip(sp.bezier_points, taper):
            bp.radius = t
    o = bpy.data.objects.new(name, cu)
    link(o)
    if material is not None:
        o.data.materials.append(material)
    return o


def star_points(n=5, r1=1.0, r2=0.45, rot=90):
    pts = []
    for i in range(n * 2):
        a = math.radians(rot) + math.pi * i / n
        r = r1 if i % 2 == 0 else r2
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def circle_points(n=32, r=1.0, sx=1.0, sy=1.0):
    return [(r * sx * math.cos(2 * math.pi * i / n), r * sy * math.sin(2 * math.pi * i / n)) for i in range(n)]


# ---------------------------------------------------------------------------
# Framing, rig, render
# ---------------------------------------------------------------------------

def bounds(objs=None):
    objs = objs or subject_objects()
    dg = bpy.context.evaluated_depsgraph_get()
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        ev = o.evaluated_get(dg)
        try:
            me = ev.to_mesh()
        except RuntimeError:
            continue
        mw = ev.matrix_world
        for v in me.vertices:
            w = mw @ v.co
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
        ev.to_mesh_clear()
    return lo, hi


def normalize(target=2.0):
    """Scale and move the subject so its largest side is `target` and it stands on z=0."""
    bpy.context.view_layer.update()
    objs = subject_objects()
    root = bpy.data.objects.new('root', None)
    link(root)
    for o in objs:
        if o.parent is None:
            o.parent = root
    lo, hi = bounds(objs)
    size = max(hi - lo)
    k = target / size if size > 0 else 1
    c = (lo + hi) / 2
    root.scale = (k, k, k)
    root.location = (-c.x * k, -c.y * k, -lo.z * k)
    bpy.context.view_layer.update()
    return root


VIEW = {'elev': 32.0, 'azim': -32.0}


def camera_axes(elev=None, azim=None):
    elev = math.radians(VIEW['elev'] if elev is None else elev)
    azim = math.radians(VIEW['azim'] if azim is None else azim)
    # direction from subject toward camera
    back = Vector((math.sin(azim) * math.cos(elev), -math.cos(azim) * math.cos(elev), math.sin(elev)))
    forward = -back
    right = forward.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(forward).normalized()
    return forward, right, up


def fit_frame(margin=1.14, elev=None, azim=None, aspect=1.0):
    """Where to aim and how wide to look so the subject fills the frame."""
    forward, right, up = camera_axes(elev, azim)
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in subject_objects():
        ev = o.evaluated_get(dg)
        try:
            me = ev.to_mesh()
        except RuntimeError:
            continue
        pts += [ev.matrix_world @ v.co for v in me.vertices]
        ev.to_mesh_clear()
    xs = [p.dot(right) for p in pts]
    ys = [p.dot(up) for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    center = right * cx + up * cy
    scale = max(w, h * aspect) * margin
    return center, scale, min(p.z for p in pts)


def rig(margin=1.14, elev=None, azim=None, shadow=0.55, aspect=1.0, frame=None, key=1.0):
    """Camera fitted to the subject, three lights, and a shadow catcher under it."""
    s = bpy.context.scene
    forward, right, up = camera_axes(elev, azim)
    if frame is None:
        frame = fit_frame(margin, elev, azim, aspect)
    center, scale, zmin = frame
    cam_data = bpy.data.cameras.new('cam')
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = scale
    cam_data.clip_end = 200
    cam = bpy.data.objects.new('cam', cam_data)
    s.collection.objects.link(cam)
    cam.location = center - forward * 40
    cam.rotation_euler = forward.to_track_quat('-Z', 'Y').to_euler()
    s.camera = cam

    def area(name, energy, size, pos, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        s.collection.objects.link(lo)
        lo.location = pos
        lo.rotation_euler = (center - pos).to_track_quat('-Z', 'Y').to_euler()
        return lo

    d = 6.0
    # key: upper left of the frame, in front of the subject
    area('key', 900 * key, 3.0, center - right * d * 0.8 + up * d * 0.9 - forward * d * 0.7, (1.0, 0.97, 0.92))
    # fill: right, low, broad and soft
    area('fill', 220 * key, 6.0, center + right * d - forward * d * 0.6 - up * d * 0.1, (0.92, 0.95, 1.0))
    # rim: behind and above, thin
    area('rim', 520 * key, 1.6, center + forward * d * 0.9 + up * d * 0.8 + right * d * 0.3, (1.0, 0.98, 0.95))
    if shadow:
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=30)
        me = bpy.data.meshes.new('ground')
        bm.to_mesh(me)
        bm.free()
        g = bpy.data.objects.new('ground', me)
        s.collection.objects.link(g)
        g.location = (0, 0, zmin)
        g.is_shadow_catcher = True
    return cam


def render(path):
    s = bpy.context.scene
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)
