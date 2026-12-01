// Structural validation of the icon art, from Node where no DOM is needed.
//
// This is deliberately separate from the browser pass in `tools/ICON-ART.md`.
// `DOMParser` accepts `fill="#NaNNaNNaN"` without complaint -- it is a valid
// XML attribute value -- so a `shade()` or `mix()` that was handed a `url(#...)`
// instead of a hex silently paints black or nothing at all. That is the one
// failure mode a browser cannot see, and it is the one that has bitten twice
// (a stray Devanagari digit and a word pasted into a hex literal), so the
// colour literals are checked here and the geometry is checked there.
//
// Run: npm run verify-art [module...]
//
// The second half checks the Blender renders in public/art/ (see the end).
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, statSync } from 'node:fs';

const modules = process.argv.slice(2);

// Only report on the modules we were asked about, by re-importing them.
const selected = [];
for (const name of (modules.length ? modules : ['cookie', 'buildings', 'powers', 'awards', 'world'])) {
  const mod = await import(`../public/src/ui/art/${name}.js`);
  selected.push([name, Object.values(mod)[0]]);
}

const HEX_VALUE = /(fill|stroke|stop-color|stop-opacity|flood-color|lighting-color)="([^"]*)"/g;
const LEGAL = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/;
const problems = [];
let total = 0;

for (const [name, art] of selected) {
  for (const [emoji, source] of Object.entries(art)) {
    total++;
    if (!source) { problems.push(`${name} ${emoji} -> still null`); continue; }
    if (!source.startsWith('<svg ')) problems.push(`${name} ${emoji} -> does not start with <svg`);
    if (!source.trimEnd().endsWith('</svg>')) problems.push(`${name} ${emoji} -> does not end with </svg>`);

    // A colour attribute that starts with # must be a real hex. `url(#id)` is a
    // reference, not a colour, so it is deliberately not matched here.
    for (const m of source.matchAll(HEX_VALUE)) {
      const [, attr, value] = m;
      if (value.startsWith('#') && !LEGAL.test(value)) {
        problems.push(`${name} ${emoji} -> bad ${attr} ${JSON.stringify(value)}`);
      }
      if (value.includes('NaN')) {
        problems.push(`${name} ${emoji} -> ${attr} contains NaN (a mix()/shade() got a url or a non-hex)`);
      }
    }
    // Tag balance: every opened non-void tag must close.
    const stack = [];
    for (const m of source.matchAll(/<(\/?)([a-zA-Z][\w:-]*)((?:"[^"]*"|'[^']*'|[^>"'])*?)(\/?)>/g)) {
      const [, close, tag, , self] = m;
      if (self === '/' || ['path', 'rect', 'circle', 'ellipse', 'line', 'polygon', 'polyline',
        'stop', 'feGaussianBlur', 'feTurbulence', 'feColorMatrix', 'use', 'image'].includes(tag)) continue;
      if (close) {
        const top = stack.pop();
        if (top !== tag) { problems.push(`${name} ${emoji} -> </${tag}> closes <${top ?? 'nothing'}>`); break; }
      } else stack.push(tag);
    }
    if (stack.length) problems.push(`${name} ${emoji} -> unclosed <${stack.join('>, <')}>`);
  }
}

console.log(`checked ${total} icons across ${selected.length} modules`);
console.log(problems.length ? `PROBLEMS (${problems.length}):\n` + problems.join('\n') : 'no problems');
if (problems.length) process.exitCode = 1;

// ---------------------------------------------------------------------------
// Rendered art (tools/blender/). Four checks, as agreed for the art upgrade:
//   1. completeness -- every planned render exists at every size;
//   2. clean edges  -- no light halo where the object meets transparency;
//   3. budget       -- what the game downloads stays small;
//   4. squint test  -- no two icons collapse into the same blur of colour.
// Plus: the report's hashes match the files, so its measurements are current,
// and every icon the game names is either rendered or listed as an SVG glyph.
// ---------------------------------------------------------------------------
if (!modules.length) verifyRenders();

function verifyRenders() {
  const root = new URL('../', import.meta.url);
  const at = (rel) => new URL(rel, root);
  const itemsPath = at('tools/blender/items.json');
  const reportPath = at('tools/blender/art-report.json');
  if (!existsSync(itemsPath) || !existsSync(reportPath)) {
    console.log('renders: no items.json/art-report.json yet -- skipped');
    return;
  }
  const items = JSON.parse(readFileSync(itemsPath, 'utf8'));
  const report = JSON.parse(readFileSync(reportPath, 'utf8'));
  const bad = [];
  const warn = [];
  const art = (rel) => at(`public/art/${rel}`);

  // 0. the plan covers the game: every icon key is rendered or SVG-only
  const planned = new Set([...items.icons.map((i) => i.key), ...items.uiGlyphs.map((i) => i.key)]);
  for (const key of items.svgKeys) if (!planned.has(key)) bad.push(`icon ${key} is neither rendered nor listed as an SVG glyph (tools/blender/catalog.mjs)`);

  // 1. completeness
  const expect = [];
  for (const it of items.icons) for (const s of items.sizes.icons) expect.push(`icons/${it.slug}-${s}.webp`);
  for (const it of items.icons) expect.push(`icons/${it.slug}-128.png`);
  for (const m of items.medals) for (const s of items.sizes.icons) expect.push(`medals/${m.id}-${s}.webp`);
  for (const st of items.stocks) for (const s of items.sizes.icons) expect.push(`market/${st.symbol}-${s}.webp`);
  for (const sd of items.seeds) for (let g = 0; g < items.gardenStages; g++) for (const s of [128, 256]) expect.push(`garden/${sd.id}-${g}-${s}.webp`);
  expect.push('garden/plot-128.webp', 'garden/plot-256.webp');
  for (const sk of items.skins) {
    expect.push(`hero/${sk.id}.webp`, `hero/${sk.id}-pressed.webp`, `hero/${sk.id}.png`, `crumbs/${sk.id}.webp`, `turntable/${sk.id}.webp`);
  }
  expect.push('golden/golden-128.webp', 'golden/golden-256.webp', 'golden/glint.webp');
  for (const e of items.golden) expect.push(`golden/${e.id}-128.webp`);
  for (const b of items.buildings) for (const t of [1, 2, 3]) expect.push(`tiles/${b.id}-${t}.webp`);
  for (const th of items.themes) for (const shape of ['wide', 'tall']) expect.push(`backdrops/${th.id}-${shape}.webp`);
  expect.push('promo/share.jpg', 'promo/icon-512.png', 'promo/icon-192.png', 'promo/icon-180.png', 'promo/icon-32.png');
  let missing = 0;
  for (const rel of expect) if (!existsSync(art(rel))) { missing++; if (missing <= 10) bad.push(`missing render: public/art/${rel}`); }
  if (missing > 10) bad.push(`...and ${missing - 10} more missing`);

  // integrity: the report describes the files actually on disk
  let stale = 0;
  for (const [rel, e] of Object.entries(report.files)) {
    if (!existsSync(art(rel))) { bad.push(`report lists a file that is gone: ${rel}`); continue; }
    const sha = createHash('sha1').update(readFileSync(art(rel))).digest('hex');
    if (sha !== e.sha1) stale++;
  }
  if (stale) bad.push(`${stale} files changed since finalize.py measured them -- re-run it`);

  // 2. clean edges
  const halos = Object.entries(report.files).filter(([, e]) => e.halo !== undefined);
  // e.halo is the edge whitening the pipeline added over a correct shrink of
  // the master render (finalize.py). A real halo adds 10-25 points.
  for (const [rel, e] of halos) if (e.halo > 0.05) bad.push(`halo on ${rel}: edges washed toward white by ${(e.halo * 100).toFixed(1)} points`);

  // 3. budget. The browser fetches one size of each picture, and only the
  //    equipped skin's cookie and the current theme's backdrop. The 2 MB limit
  //    is on the heaviest real session: a 3x phone that opens every page, so
  //    every icon, medal, crop, product and tile at the size it would pick
  //    (128 px; 256 px for the garden), every golden variant, one skin's
  //    cookie, crumbs and turntable (the heaviest skin) and one backdrop (the
  //    heaviest). PNG fallbacks only reach a browser without WebP.
  const size = (rel) => (existsSync(art(rel)) ? statSync(art(rel)).size : 0);
  const sum = (list) => list.reduce((n, rel) => n + size(rel), 0);
  const perSkin = items.skins.map((sk) => sum([`hero/${sk.id}.webp`, `hero/${sk.id}-pressed.webp`, `crumbs/${sk.id}.webp`, `turntable/${sk.id}.webp`]));
  const perTheme = items.themes.map((th) => Math.max(size(`backdrops/${th.id}-wide.webp`), size(`backdrops/${th.id}-tall.webp`)));
  const session = sum([
    ...items.icons.map((i) => `icons/${i.slug}-128.webp`),
    ...items.medals.map((m) => `medals/${m.id}-128.webp`),
    ...items.stocks.map((s) => `market/${s.symbol}-128.webp`),
    ...items.seeds.flatMap((sd) => Array.from({ length: items.gardenStages }, (_, g) => `garden/${sd.id}-${g}-256.webp`)),
    'garden/plot-256.webp',
    ...items.buildings.flatMap((b) => [1, 2, 3].map((t) => `tiles/${b.id}-${t}.webp`)),
    'golden/golden-128.webp', 'golden/glint.webp', ...items.golden.map((e) => `golden/${e.id}-128.webp`),
  ]) + Math.max(0, ...perSkin) + Math.max(0, ...perTheme);
  const onDisk = Object.keys(report.files).reduce((n, rel) => n + size(rel), 0);
  const total = session;
  const LIMIT = 2 * 1024 * 1024;
  if (total > LIMIT) bad.push(`a full session downloads ${(total / 1024).toFixed(0)} KB of art, over the 2 MB budget`);
  for (const sk of items.skins) {
    const rel = `hero/${sk.id}.webp`;
    if (existsSync(art(rel)) && size(rel) > 60 * 1024) bad.push(`hero ${sk.id}: ${(size(rel) / 1024).toFixed(0)} KB, over 60 KB`);
  }
  const icon128 = items.icons.map((i) => `icons/${i.slug}-128.webp`).filter((rel) => existsSync(art(rel))).map(size);
  const avg = icon128.reduce((a, b) => a + b, 0) / Math.max(1, icon128.length);
  if (avg > 8 * 1024) bad.push(`128 px icons average ${(avg / 1024).toFixed(1)} KB, over 8 KB`);
  if (avg && avg < 2 * 1024) warn.push(`128 px icons average only ${(avg / 1024).toFixed(1)} KB -- check they are not blank`);

  // 4. squint test: blurred to 12 x 12, two icons should still differ
  const SQUINT = 0.93;
  for (const [score, a, b] of report.squintTop ?? []) {
    if (score >= SQUINT) bad.push(`squint test: ${a} and ${b} look alike blurred (${(score * 100).toFixed(1)}% similar)`);
  }

  console.log(`renders: ${expect.length - missing}/${expect.length} present, ` +
    `${halos.length} edges measured, full-session download ${(total / 1024).toFixed(0)} KB (limit 2048), ` +
    `all files on disk ${(onDisk / 1024).toFixed(0)} KB, ` +
    `128 px icons avg ${(avg / 1024).toFixed(1)} KB, closest squint pair ` +
    `${report.squintTop?.[0] ? `${report.squintTop[0][1]}/${report.squintTop[0][2]} ${(report.squintTop[0][0] * 100).toFixed(1)}%` : 'n/a'}`);
  for (const w of warn) console.log(`  note: ${w}`);
  if (bad.length) {
    console.log(`RENDER PROBLEMS (${bad.length}):\n` + bad.join('\n'));
    process.exitCode = 1;
  } else {
    console.log('renders: no problems');
  }
}
