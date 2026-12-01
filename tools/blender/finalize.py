"""
Raw renders -> the shipped art in public/art/, plus the manifest, contact sheets
and the measurements verify-art.mjs checks.

    /opt/bpyenv/bin/python tools/blender/finalize.py

- Scaling is done on premultiplied alpha, so a shrunk icon never picks up a
  light fringe from the transparent background (the classic halo).
- WebP is what the game loads. A PNG fallback is written where a browser
  without WebP would otherwise see nothing better than the SVG: the 128 px icons
  and the hero cookies. Everything still falls back to the SVG, then the emoji.
- art-report.json records, for every shipped file, its hash, its size, its edge
  (halo) measurement and a 12 x 12 "squint" thumbnail. verify-art.mjs re-hashes
  the files, so the report cannot quietly go stale.
"""
import hashlib
import json
import os
import sys
from itertools import combinations

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
RAW = os.path.join(HERE, 'out', 'raw')
SHEETS = os.path.join(HERE, 'out', 'sheets')
ART = os.path.join(ROOT, 'public', 'art')
ITEMS = json.load(open(os.path.join(HERE, 'items.json')))

Q_ICON = 82
Q_256 = 72   # only fetched by very dense screens drawing an icon large
Q_BIG = 80
Q_BACK = 68

report = {'files': {}, 'groups': {}, 'squint': {}}


def shrink(im, size):
    """Resize on premultiplied alpha: no halo from the transparent black around the object."""
    if im.size == size:
        return im.copy()
    pm = im.convert('RGBa').resize(size, Image.LANCZOS)
    return pm.convert('RGBA')


def whitening(im):
    """Share of edge pixels washed toward white compared with the solid object beside them."""
    px = im.load()
    w, h = im.size
    edge = washed = 0
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            r, g, b, a = px[x, y]
            if not (12 < a < 150):
                continue
            solid = [px[x + dx, y + dy] for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                     if (dx or dy) and px[x + dx, y + dy][3] > 200]
            if not solid:
                continue
            edge += 1
            m = [sum(n[i] for n in solid) / len(solid) for i in range(3)]
            room = sum(255 - c for c in m)
            moved = sum(max(0, e - c) for e, c in zip((r, g, b), m))
            if room > 30 and moved / room > 0.45 and (max(r, g, b) - min(r, g, b)) < (max(m) - min(m)) * 0.6:
                washed += 1
    return washed / edge if edge else 0.0


def reference_shrink(master, size):
    """A correct downscale, written independently of shrink(): premultiply by hand, resize, divide."""
    r, g, b, a = master.split()
    from PIL import ImageChops
    pm = [ImageChops.multiply(c, a) for c in (r, g, b)]
    small = [c.resize(size, Image.LANCZOS) for c in pm + [a]]
    sa = small[3]
    lut_a = sa.load()
    out = Image.new('RGBA', size)
    po = out.load()
    chans = [c.load() for c in small[:3]]
    for y in range(size[1]):
        for x in range(size[0]):
            al = lut_a[x, y]
            if al == 0:
                po[x, y] = (0, 0, 0, 0)
            else:
                po[x, y] = tuple(min(255, int(ch[x, y] * 255 / al)) for ch in chans) + (al,)
    return out


def halo(shipped, master):
    """What the pipeline added: edge whitening of the shipped file over a correct shrink of its master.

    Measured as a difference because the rig's rim light legitimately brightens
    the silhouette of polished metal: that is in the master and cancels out. A
    real halo -- a resize or encode that drags in the transparent background --
    adds 10 to 25 points here; a correct pipeline adds none.
    """
    ref = reference_shrink(master, shipped.size)
    return round(whitening(shipped) - whitening(ref), 4)


def squint(im):
    """What the icon looks like squinting: 12 x 12, premultiplied colour masses."""
    s = im.convert('RGBa').resize((12, 12), Image.BOX)
    return [list(p) for p in (s.get_flattened_data() if hasattr(s, 'get_flattened_data') else s.getdata())]


def save(im, rel, fmt='webp', quality=Q_ICON, group='misc', measure=None):
    path = os.path.join(ART, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if fmt == 'webp':
        # exact: keep the true colour of nearly transparent edge pixels. Lossy
        # WebP otherwise rewrites them, which drew a pale rim round dark glossy
        # objects (caught by the halo check on the grapes).
        im.save(path, 'WEBP', quality=quality, method=6, alpha_quality=90, exact=(im.mode == 'RGBA'))
    elif fmt == 'png':
        if im.mode == 'RGBA':
            q = im.quantize(colors=256, method=Image.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
            q.save(path, 'PNG', optimize=True)
        else:
            im.save(path, 'PNG', optimize=True)
    elif fmt == 'jpg':
        im.convert('RGB').save(path, 'JPEG', quality=86, optimize=True, progressive=True)
    data = open(path, 'rb').read()
    entry = {'bytes': len(data), 'sha1': hashlib.sha1(data).hexdigest(), 'group': group, 'size': list(im.size)}
    if measure is not None and measure is not False:
        back = Image.open(path).convert('RGBA')
        entry['halo'] = halo(back, measure)
    report['files'][rel] = entry
    report['groups'].setdefault(group, 0)
    report['groups'][group] += len(data)
    return path


def raw(*parts):
    p = os.path.join(RAW, *parts)
    if not os.path.exists(p):
        raise SystemExit(f'missing render: {os.path.relpath(p, ROOT)} (run build.py first)')
    return Image.open(p).convert('RGBA')


def strip(frames, size):
    """Frames side by side, one row: the sprite sheets the game steps through."""
    w, h = size
    sheet = Image.new('RGBA', (w * len(frames), h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.paste(shrink(f, size), (i * w, 0))
    return sheet


def contact(name, images, cell=160, cols=10, label=None):
    os.makedirs(SHEETS, exist_ok=True)
    rows = (len(images) + cols - 1) // cols
    sheet = Image.new('RGBA', (cols * cell, rows * cell), (58, 60, 68, 255))
    for i, im in enumerate(images):
        t = shrink(im, (cell, int(cell * im.size[1] / im.size[0])) if im.size[0] >= im.size[1] else (int(cell * im.size[0] / im.size[1]), cell))
        x = (i % cols) * cell + (cell - t.size[0]) // 2
        y = (i // cols) * cell + (cell - t.size[1]) // 2
        sheet.alpha_composite(t, (x, y))
    sheet.convert('RGB').save(os.path.join(SHEETS, f'{name}.png'))


def icons():
    shown = []
    for it in ITEMS['icons']:
        im = raw('icons', f"{it['slug']}.png")
        for s in ITEMS['sizes']['icons']:
            save(shrink(im, (s, s)), f"icons/{it['slug']}-{s}.webp", quality=Q_ICON if s < 256 else Q_256, group='icons', measure=(im if s == 128 else None))
        save(shrink(im, (128, 128)), f"icons/{it['slug']}-128.png", 'png', group='fallback-png')
        report['squint'][it['key']] = squint(shrink(im, (64, 64)))
        shown.append(im)
    contact('icons', shown)


def hero():
    shown = []
    for sk in ITEMS['skins']:
        for suffix in ('', '-pressed'):
            im = raw('hero', f"{sk['id']}{suffix}.png")
            save(im, f"hero/{sk['id']}{suffix}.webp", quality=Q_BIG, group='hero', measure=(im if suffix == '' else None))
            if not suffix:
                save(im, f"hero/{sk['id']}.png", 'png', group='fallback-png')
            shown.append(im)
    contact('hero', shown, cell=200, cols=10)


def crumbs():
    shown = []
    for sk in ITEMS['skins']:
        frames = [raw('crumbs', sk['id'], f'{f:02d}.png') for f in range(10)]
        sheet = strip(frames, (192, 192))
        save(sheet, f"crumbs/{sk['id']}.webp", quality=Q_ICON, group='crumbs')
        shown.append(sheet)
    contact('crumbs', shown, cell=640, cols=2)


def turntable():
    shown = []
    for sk in ITEMS['skins']:
        frames = [raw('turntable', sk['id'], f'{f:02d}.png') for f in range(16)]
        sheet = strip(frames, (192, 192))
        save(sheet, f"turntable/{sk['id']}.webp", quality=76, group='turntable')
        shown.append(sheet)
    contact('turntable', shown, cell=800, cols=2)


def golden():
    shown = []
    base = raw('golden', 'golden.png')
    for s in (128, 256):
        save(shrink(base, (s, s)), f'golden/golden-{s}.webp', group='golden', measure=(base if s == 128 else None))
    save(shrink(base, (128, 128)), 'golden/golden-128.png', 'png', group='fallback-png')
    shown.append(base)
    for eff in ITEMS['golden']:
        im = raw('golden', f"{eff['id']}.png")
        save(shrink(im, (128, 128)), f"golden/{eff['id']}-128.webp", group='golden')
        shown.append(im)
    frames = [raw('golden', 'glint', f'{f:02d}.png') for f in range(8)]
    save(strip(frames, (128, 128)), 'golden/glint.webp', group='golden')
    contact('golden', shown + frames, cell=200, cols=7)


def tiles():
    shown = []
    for b in ITEMS['buildings']:
        for tier in (1, 2, 3):
            im = raw('tiles', f"{b['id']}-{tier}.png")
            save(im, f"tiles/{b['id']}-{tier}.webp", quality=Q_BIG, group='tiles')
            shown.append(im)
    contact('tiles', shown, cell=320, cols=3)


def medals():
    shown = []
    for m in ITEMS['medals']:
        im = raw('medals', f"{m['id']}.png")
        for s in ITEMS['sizes']['icons']:
            save(shrink(im, (s, s)), f"medals/{m['id']}-{s}.webp", quality=Q_ICON if s < 256 else Q_256, group='medals', measure=(im if s == 128 else None))
        shown.append(im)
    contact('medals', shown, cols=10)


def garden():
    shown = []
    for seed in ITEMS['seeds']:
        for st in range(ITEMS['gardenStages']):
            im = raw('garden', f"{seed['id']}-{st}.png")
            for s in (128, 256):
                save(shrink(im, (s, s)), f"garden/{seed['id']}-{st}-{s}.webp", group='garden', measure=(im if s == 128 else None))
            shown.append(im)
    plot = raw('garden', 'plot.png')
    for s in (128, 256):
        save(shrink(plot, (s, s)), f'garden/plot-{s}.webp', group='garden')
    contact('garden', shown + [plot], cols=7)


def market():
    shown = []
    for st in ITEMS['stocks']:
        im = raw('market', f"{st['symbol']}.png")
        for s in ITEMS['sizes']['icons']:
            save(shrink(im, (s, s)), f"market/{st['symbol']}-{s}.webp", quality=Q_ICON if s < 256 else Q_256, group='market', measure=(im if s == 128 else None))
        shown.append(im)
    contact('market', shown, cols=5)


def backdrops():
    shown = []
    for th in ITEMS['themes']:
        for shape in ('wide', 'tall'):
            im = raw('backdrops', f"{th['id']}-{shape}.png").convert('RGB')
            save(im, f"backdrops/{th['id']}-{shape}.webp", quality=Q_BACK, group='backdrops')
            shown.append(im.convert('RGBA'))
    contact('backdrops', shown, cell=300, cols=6)


def _font(size):
    for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf'):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def promo():
    """Share card with the title, and the app icons cut from the classic hero cookie."""
    card = raw('promo', 'share.png')
    d = ImageDraw.Draw(card)
    title, sub = 'Cookie Empire', 'Bake. Build. Ascend.'
    # fit the title into the right half with a margin, measured rather than guessed
    left, right = 640, card.size[0] - 56
    size = 84
    while size > 30 and d.textlength(title, font=_font(size)) > right - left:
        size -= 2
    d.text((left, 210), title, font=_font(size), fill=(255, 238, 205, 255), stroke_width=3, stroke_fill=(60, 30, 12, 255))
    d.text((left + 4, 210 + size + 22), sub, font=_font(max(24, size // 2)), fill=(255, 214, 150, 255), stroke_width=2, stroke_fill=(60, 30, 12, 255))
    save(card.convert('RGB'), 'promo/share.jpg', 'jpg', group='promo')
    hero = raw('hero', 'classic.png')
    for size in (512, 192, 180, 64, 32):
        bg = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        r = max(2, size // 5)
        ImageDraw.Draw(bg).rounded_rectangle((0, 0, size - 1, size - 1), radius=r, fill=(26, 26, 46, 255))
        c = shrink(hero, (int(size * 0.86), int(size * 0.86)))
        bg.alpha_composite(c, ((size - c.size[0]) // 2, (size - c.size[1]) // 2))
        save(bg, f'promo/icon-{size}.png', 'png', group='promo')
    contact('promo', [card], cell=600, cols=1)


def squint_pairs():
    """The squint test: icons whose blurred colour masses are near-identical."""
    keys = list(report['squint'])
    out = []
    for a, b in combinations(keys, 2):
        pa, pb = report['squint'][a], report['squint'][b]
        # compare only where either icon has something: the empty corners every
        # icon shares say nothing about whether the two can be told apart
        cells = [(p, q) for p, q in zip(pa, pb) if p[3] > 25 or q[3] > 25]
        if not cells:
            continue
        diff = sum(abs(x - y) for p, q in cells for x, y in zip(p, q)) / (len(cells) * 4 * 255)
        out.append([round(1 - diff, 4), a, b])
    out.sort(reverse=True)
    report['squintTop'] = out[:12]


STEPS = {'icons': icons, 'hero': hero, 'crumbs': crumbs, 'turntable': turntable, 'golden': golden,
         'tiles': tiles, 'medals': medals, 'garden': garden, 'market': market, 'backdrops': backdrops,
         'promo': promo}


def main():
    wanted = sys.argv[1:] or list(STEPS)
    rp = os.path.join(HERE, 'art-report.json')
    if os.path.exists(rp) and sys.argv[1:]:
        old = json.load(open(rp))
        report['files'].update({k: v for k, v in old.get('files', {}).items() if v.get('group') not in wanted and not any(k.startswith(w + '/') for w in wanted)})
        report['squint'].update(old.get('squint', {}) if 'icons' not in wanted else {})
    for step in wanted:
        print(f'== {step}', flush=True)
        STEPS[step]()
    # group totals from the merged file list
    report['groups'] = {}
    for rel, e in report['files'].items():
        report['groups'][e['group']] = report['groups'].get(e['group'], 0) + e['bytes']
    squint_pairs()
    report['files'] = dict(sorted(report['files'].items()))
    json.dump(report, open(rp, 'w'), indent=1)
    manifest()
    tot = sum(v for k, v in report['groups'].items() if k != 'fallback-png')
    print(f"WebP/JPG shipped: {tot / 1024:.0f} KB; PNG fallbacks: {report['groups'].get('fallback-png', 0) / 1024:.0f} KB")
    for g, v in sorted(report['groups'].items()):
        print(f'  {g:13s} {v / 1024:7.0f} KB')


def manifest():
    """public/art/manifest.js: what exists, as an ES module the game imports."""
    files = report['files']
    have = lambda rel: rel in files
    icons_ = {it['key']: it['slug'] for it in ITEMS['icons'] if have(f"icons/{it['slug']}-128.webp")}
    version = hashlib.sha1(''.join(v['sha1'] for v in files.values()).encode()).hexdigest()[:10]
    m = {
        'version': version,
        'iconSizes': ITEMS['sizes']['icons'],
        'icons': icons_,
        'skins': [s['id'] for s in ITEMS['skins'] if have(f"hero/{s['id']}.webp")],
        'crumbs': [s['id'] for s in ITEMS['skins'] if have(f"crumbs/{s['id']}.webp")],
        'crumbFrames': 10,
        'turntable': [s['id'] for s in ITEMS['skins'] if have(f"turntable/{s['id']}.webp")],
        'turntableFrames': 16,
        'golden': have('golden/golden-128.webp'),
        'goldenEffects': [e['id'] for e in ITEMS['golden'] if have(f"golden/{e['id']}-128.webp")],
        'glintFrames': 8,
        'tiles': sorted({rel.split('/')[1].rsplit('-', 1)[0] for rel in files if rel.startswith('tiles/')}),
        'bakeryTiers': ITEMS['bakeryTiers'],
        'medals': {m['id']: m['tier'] for m in ITEMS['medals'] if have(f"medals/{m['id']}-128.webp")},
        'garden': sorted({s['id'] for s in ITEMS['seeds'] if have(f"garden/{s['id']}-0-128.webp")}),
        'gardenStages': ITEMS['gardenStages'],
        'market': [s['symbol'] for s in ITEMS['stocks'] if have(f"market/{s['symbol']}-128.webp")],
        'backdrops': sorted({rel.split('/')[1].rsplit('-', 1)[0] for rel in files if rel.startswith('backdrops/')}),
    }
    body = json.dumps(m, ensure_ascii=False, indent=1)
    src = ('// Generated by tools/blender/finalize.py from the Blender renders. Do not edit.\n'
           '// Lists the rendered art that exists; anything not listed falls back to the\n'
           '// hand-drawn SVG and then the emoji.\n'
           f'export const ART_MANIFEST = {body};\n')
    open(os.path.join(ART, 'manifest.js'), 'w').write(src)


if __name__ == '__main__':
    main()
