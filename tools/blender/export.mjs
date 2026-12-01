/**
 * Game data -> tools/blender/items.json, the only file Blender reads.
 *
 * Skin colours, building names, achievement order, seeds, stocks and theme
 * palettes all come from `shared/balance.js`, and the render plan from
 * `catalog.mjs`. Re-run this and re-render after changing either, and the art
 * follows: a skin whose colour changes in the balance table gets a new render,
 * not a stale one. Output is deterministic (sorted, no timestamps) so a diff of
 * items.json shows exactly what changed.
 *
 * Run: node tools/blender/export.mjs
 */
import { writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import * as B from '../../shared/balance.js';
import { ART } from '../../public/src/ui/art.js';
import {
  BACKDROP_SIZES, BAKERY_TIERS, GARDEN_STAGES, ICON_SIZES, ICONS, MASTER, UI_GLYPHS,
} from './catalog.mjs';

/** A file-safe name for an emoji key: its code points, `u1f36a`, `u2744-fe0f`. */
export const slug = (key) => 'u' + [...key].map((c) => c.codePointAt(0).toString(16)).join('-');

/** Every icon the game data names, with where it is used. */
function iconUses() {
  const uses = new Map();
  const walk = (v, table) => {
    if (Array.isArray(v)) return v.forEach((x) => walk(x, table));
    if (!v || typeof v !== 'object') return;
    if (typeof v.icon === 'string') {
      if (!uses.has(v.icon)) uses.set(v.icon, []);
      uses.get(v.icon).push(`${table}:${v.name ?? v.label ?? v.id}`);
    }
    for (const [k, x] of Object.entries(v)) if (k !== 'icon') walk(x, table);
  };
  for (const [name, value] of Object.entries(B)) if (!name.endsWith('_BY_ID')) walk(value, name);
  return uses;
}

/**
 * Medal tier from an achievement's place in its group: the tables list each
 * group easiest first, so the first of a group strikes bronze and the last gold.
 */
function medalTiers() {
  const groups = new Map();
  for (const a of B.ACHIEVEMENTS) {
    if (!groups.has(a.group)) groups.set(a.group, []);
    groups.get(a.group).push(a);
  }
  const out = [];
  for (const list of groups.values()) {
    list.forEach((a, i) => {
      const t = list.length === 1 ? 2 : Math.round((i / (list.length - 1)) * 2);
      out.push({
        id: a.id, name: a.name, group: a.group, icon: a.icon, iconSlug: slug(a.icon),
        tier: ['bronze', 'silver', 'gold'][t],
      });
    });
  }
  return out;
}

export function buildItems() {
  const uses = iconUses();
  const icons = Object.entries(ICONS).map(([key, spec]) => ({
    key, slug: slug(key), group: spec.group, model: spec.model, params: spec.params ?? {},
    uses: uses.get(key) ?? [],
  }));
  return {
    version: 1,
    sizes: { master: MASTER, icons: ICON_SIZES, backdrops: BACKDROP_SIZES },
    skins: B.COOKIE_SKINS.map((s) => ({ id: s.id, name: s.name, icon: s.icon, colors: s.colors })),
    themes: B.THEMES.map((t) => ({ id: t.id, name: t.name, swatches: t.swatches })),
    buildings: B.BUILDINGS.map((b) => ({ id: b.id, name: b.name, icon: b.icon })),
    bakeryTiers: BAKERY_TIERS,
    golden: B.GOLDEN.effects.map((e) => ({ id: e.id, label: e.label })),
    seeds: B.SEEDS.map((s) => ({ id: s.id, name: s.name, icon: s.icon })),
    gardenStages: GARDEN_STAGES,
    stocks: B.STOCKS.map((s) => ({ symbol: s.symbol, name: s.name, icon: s.icon })),
    medals: medalTiers(),
    icons,
    uiGlyphs: UI_GLYPHS.map((key) => ({ key, slug: slug(key) })),
    svgKeys: Object.keys(ART).sort(),
  };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const items = buildItems();
  const out = new URL('./items.json', import.meta.url);
  await writeFile(out, JSON.stringify(items, null, 1) + '\n');
  console.log(`items.json: ${items.icons.length} icons, ${items.uiGlyphs.length} SVG-only glyphs, ` +
    `${items.skins.length} skins, ${items.buildings.length} buildings, ${items.medals.length} medals, ` +
    `${items.seeds.length} seeds, ${items.stocks.length} stocks, ${items.themes.length} themes`);
}
