"""
Render the Cookie Empire art set. Reads only tools/blender/items.json.

    /opt/bpyenv/bin/python tools/blender/build.py <job> [--only key,key] [--samples N]

Jobs: icons, hero, crumbs, turntable, golden, buildings, tiles, medals, garden,
market, backdrops, promo, all. Raw renders go to tools/blender/out/raw/; then
run finalize.py to scale, compress, and write public/art/ and the manifest.
"""
import argparse
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'lib'))

import bpy  # noqa: E402
import core  # noqa: E402
from core import reset, rig, normalize, render  # noqa: E402

RAW = os.path.join(HERE, 'out', 'raw')
ITEMS = json.load(open(os.path.join(HERE, 'items.json')))
SKINS = {s['id']: s for s in ITEMS['skins']}
# A cookie reads best from above; most objects from a classic three-quarter view.
VIEW_ELEV = {'cookie': 52, 'medal': 24}


def out(*parts):
    p = os.path.join(RAW, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def done(path, t0):
    print(f'  {os.path.relpath(path, RAW)}  {time.time() - t0:.1f}s', flush=True)


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------

def job_icons(args):
    import models
    for it in ITEMS['icons']:
        if args.only and it['key'] not in args.only and it['slug'] not in args.only:
            continue
        if args.group and it['group'] != args.group:
            continue
        t0 = time.time()
        reset(samples=args.samples or 64, size=(ITEMS['sizes']['master'],) * 2)
        models.build(it, ITEMS)
        normalize()
        rig(elev=VIEW_ELEV.get(it['group'], 32))
        p = out('icons', f"{it['slug']}.png")
        render(p)
        done(p, t0)


def _group_under(name):
    """Parent everything built so far to one empty, to move it as a unit."""
    root = bpy.data.objects.new(name, None)
    core.link(root)
    for o in core.subject_objects():
        if o.parent is None:
            o.parent = root
    return root


def _skins(args):
    return [s for s in ITEMS['skins'] if not args.only or s['id'] in args.only]


# The hero is seen nearly from above, the way you look at a cookie on a plate.
HERO_ELEV = 62


def job_hero(args):
    """Each skin's clickable cookie at 512 px, resting and squashed by a press."""
    import cookies
    for skin in _skins(args):
        t0 = time.time()
        reset(samples=args.samples or 96, size=(512, 512))
        cookies.build_cookie(skin['id'], skin['colors'], key='hero')
        root = normalize()
        frame = core.fit_frame(margin=1.1, elev=HERO_ELEV)
        rig(elev=HERO_ELEV, frame=frame)
        p = out('hero', f"{skin['id']}.png")
        render(p)
        done(p, t0)
        # The press: flattened and spread, same camera, so the two frames line up.
        root.scale = (root.scale[0] * 1.045, root.scale[1] * 1.045, root.scale[2] * 0.8)
        bpy.context.view_layer.update()
        p = out('hero', f"{skin['id']}-pressed.png")
        render(p)
        done(p, t0)


CRUMB_FRAMES = 10


def job_crumbs(args):
    """Each skin's crumb burst: 10 frames, played at the click point."""
    import cookies
    for skin in _skins(args):
        for f in range(CRUMB_FRAMES):
            t0 = time.time()
            reset(samples=args.samples or 32, size=(256, 256))
            cookies.build_crumbs(skin['colors'], f, CRUMB_FRAMES, key=skin['id'])
            from mathutils import Vector
            rig(elev=HERO_ELEV, frame=(Vector((0, 0, 0.3)), 3.0, 0.0), shadow=0)
            p = out('crumbs', skin['id'], f'{f:02d}.png')
            render(p)
        done(p, t0)


TURN_FRAMES = 16


def job_turntable(args):
    """Each skin on a pedestal, turning: 16 frames for the Look page."""
    import cookies
    from mathutils import Vector
    for skin in _skins(args):
        t0 = time.time()
        for f in range(TURN_FRAMES):
            reset(samples=args.samples or 40, size=(384, 384))
            cookies.build_cookie(skin['id'], skin['colors'], key='hero')
            c = _group_under('cookie')
            # standing on its edge, leaning back a little, turning round the vertical
            c.scale = (0.62, 0.62, 0.62)
            c.rotation_euler = (math.radians(72), 0, math.radians(f / TURN_FRAMES * 360))
            c.location = (0, 0, 0.66 + 0.6)
            core.lathe([(0, 0), (0.62, 0), (0.6, 0.08), (0.48, 0.14), (0.42, 0.55), (0.52, 0.6), (0.55, 0.66), (0, 0.66)],
                       core.mat('ceramic', '#f2efe8'), segs=64)
            rig(elev=14, frame=(Vector((0, 0, 1.05)), 2.5, 0.0))
            p = out('turntable', skin['id'], f'{f:02d}.png')
            render(p)
        done(p, t0)


GOLDEN_TINTS = {
    'golden': '#f1c24a', 'frenzy': '#ff9f3a', 'blessing': '#ffe9a8', 'clickStorm': '#ffd23a',
    'lucky': '#cfe06a', 'jackpot': '#ff9ac8',
}
GLINT_FRAMES = 8


def job_golden(args):
    """The golden cookie, its five effect tints, and an 8-frame glint."""
    import cookies
    classic = SKINS['classic']['colors']
    for name, tint in GOLDEN_TINTS.items():
        if args.only and name not in args.only:
            continue
        t0 = time.time()
        reset(samples=args.samples or 64, size=(512, 512))
        cookies.build_cookie('classic', classic, key='golden', golden=tint)
        normalize()
        rig(elev=HERO_ELEV, frame=core.fit_frame(margin=1.12, elev=HERO_ELEV))
        p = out('golden', f'{name}.png')
        render(p)
        done(p, t0)
    for f in range(GLINT_FRAMES):
        if args.only and 'glint' not in args.only:
            break
        t0 = time.time()
        reset(samples=args.samples or 48, size=(256, 256))
        cookies.build_cookie('classic', classic, key='golden', golden=GOLDEN_TINTS['golden'])
        normalize()
        frame = core.fit_frame(margin=1.12, elev=HERO_ELEV)
        # No shadow: these frames play over the resting golden image, which has
        # its own, and the low glint light would throw a long dark one.
        rig(elev=HERO_ELEV, frame=frame, shadow=0)
        # a narrow bright light sweeping across: its reflection is the glint
        ld = bpy.data.lights.new('glint', 'AREA')
        ld.energy = 9000
        ld.size = 0.12
        lo = bpy.data.objects.new('glint', ld)
        bpy.context.scene.collection.objects.link(lo)
        x = -3 + 6 * f / (GLINT_FRAMES - 1)
        lo.location = (x, -1.6, 2.2)
        from mathutils import Vector
        lo.rotation_euler = (Vector((0, 0, 0.3)) - lo.location).to_track_quat('-Z', 'Y').to_euler()
        p = out('golden', 'glint', f'{f:02d}.png')
        render(p)
    done(p, t0)


def job_tiles(args):
    """Bakery strip tiles: each building at three tiers, 512 x 256, framed identically."""
    import buildings
    from mathutils import Vector
    for b in ITEMS['buildings']:
        if args.only and b['id'] not in args.only:
            continue
        for tier in (1, 2, 3):
            t0 = time.time()
            reset(samples=args.samples or 64, size=(512, 256))
            buildings.build_building(b['id'], tier, 'tile')
            rig(elev=26, azim=-18, aspect=2.0, frame=(Vector((0, 0, 0.82)), 4.5, -0.2))
            p = out('tiles', f"{b['id']}-{tier}.png")
            render(p)
            done(p, t0)


def job_medals(args):
    """Achievement medals, struck in the tier their place in the group earns."""
    import models
    metal = {'bronze': '#c87a3c', 'silver': '#d6dae0', 'gold': '#f1c24a'}
    rim = {'bronze': '#d98d4c', 'silver': '#e6e9ee', 'gold': '#f6d36a'}
    for m in ITEMS['medals']:
        if args.only and m['id'] not in args.only:
            continue
        t0 = time.time()
        reset(samples=args.samples or 56, size=(512, 512))
        src = os.path.join(HERE, 'cache', 'svg', f"{m['iconSlug']}.png")

        def flat():
            core.cyl(0.95, 0.16, core.mat('metal', metal[m['tier']], rough=0.24), loc=(0, 0, -0.08), segs=96, bev=0.05)
            core.torus(0.93, 0.06, core.mat('metal', rim[m['tier']], rough=0.16), loc=(0, 0, 0.0))
            models.relief_disc(models.heightmap(src), core.mat('metal', rim[m['tier']], rough=0.18), radius=0.84, strength=0.11)
        models._upright(flat)
        normalize()
        rig(elev=VIEW_ELEV['medal'])
        p = out('medals', f"{m['id']}.png")
        render(p)
        done(p, t0)


def job_garden(args):
    """Each seed at four growth stages, and the empty plot."""
    import models
    for seed in ITEMS['seeds']:
        if args.only and seed['id'] not in args.only and 'plot' not in args.only:
            continue
        for stage in range(ITEMS['gardenStages']):
            t0 = time.time()
            reset(samples=args.samples or 48, size=(512, 512))
            models.plant(seed['id'], stage)
            normalize()
            rig()
            p = out('garden', f"{seed['id']}-{stage}.png")
            render(p)
            done(p, t0)
    t0 = time.time()
    reset(samples=args.samples or 48, size=(512, 512))
    core.box((1.8, 1.8, 0.16), core.mat('wood', '#8a5a2e'), loc=(0, 0, 0.08), bev=0.04)
    core.box((1.6, 1.6, 0.18), core.mat('soil', '#6b4a2e'), loc=(0, 0, 0.1), bev=0.05)
    normalize()
    rig()
    p = out('garden', 'plot.png')
    render(p)
    done(p, t0)


def job_market(args):
    import models
    for st in ITEMS['stocks']:
        if args.only and st['symbol'] not in args.only:
            continue
        t0 = time.time()
        reset(samples=args.samples or 56, size=(512, 512))
        models.product(st['symbol'])
        normalize()
        rig()
        p = out('market', f"{st['symbol']}.png")
        render(p)
        done(p, t0)


def job_backdrops(args):
    import scenes
    for th in ITEMS['themes']:
        if args.only and th['id'] not in args.only:
            continue
        for shape, size in ITEMS['sizes']['backdrops'].items():
            t0 = time.time()
            reset(samples=args.samples or 48, size=tuple(size), transparent=False)
            scenes.backdrop(th, shape)
            p = out('backdrops', f"{th['id']}-{shape}.png")
            render(p)
            done(p, t0)


def job_promo(args):
    import scenes
    t0 = time.time()
    reset(samples=args.samples or 96, size=(1200, 630), transparent=False)
    scenes.promo(ITEMS)
    p = out('promo', 'share.png')
    render(p)
    done(p, t0)


JOBS = {
    'icons': job_icons, 'hero': job_hero, 'crumbs': job_crumbs, 'turntable': job_turntable,
    'golden': job_golden, 'tiles': job_tiles, 'medals': job_medals, 'garden': job_garden,
    'market': job_market, 'backdrops': job_backdrops, 'promo': job_promo,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('job')
    ap.add_argument('--only', default='')
    ap.add_argument('--group', default='')
    ap.add_argument('--samples', type=int, default=0)
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    args = ap.parse_args(argv)
    args.only = set(filter(None, args.only.split(',')))
    jobs = list(JOBS) if args.job == 'all' else args.job.split(',')
    for j in jobs:
        print(f'== {j}', flush=True)
        t0 = time.time()
        JOBS[j](args)
        print(f'== {j} done in {time.time() - t0:.0f}s', flush=True)


if __name__ == '__main__':
    main()
