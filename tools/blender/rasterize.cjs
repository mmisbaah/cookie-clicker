/**
 * Rasterise the hand-drawn SVG icons that medals carry as their relief.
 *
 * The medal faces are embossed from the game's own icon art rather than from
 * new drawings, so a medal and the small icon beside its name are the same
 * picture. Chromium draws each SVG at 512 px on a transparent page; build.py
 * reads alpha (the outline) and brightness (the detail) as a height map.
 *
 * Run: node tools/blender/rasterize.cjs   (needs Playwright's Chromium)
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

(async () => {
  const items = JSON.parse(fs.readFileSync(path.join(__dirname, 'items.json'), 'utf8'));
  const { ART } = await import(path.join(__dirname, '../../public/src/ui/art.js'));
  const out = path.join(__dirname, 'cache', 'svg');
  fs.mkdirSync(out, { recursive: true });
  const keys = [...new Set(items.medals.map((m) => m.icon))];
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 512, height: 512 } });
  for (const key of keys) {
    const svg = ART[key];
    if (!svg) throw new Error(`no SVG art for ${key}`);
    const sized = svg.replace('<svg ', '<svg width="512" height="512" ');
    await page.setContent(`<html><body style="margin:0;background:transparent">${sized}</body></html>`);
    const slug = items.medals.find((m) => m.icon === key).iconSlug;
    await page.screenshot({ path: path.join(out, `${slug}.png`), omitBackground: true, clip: { x: 0, y: 0, width: 512, height: 512 } });
  }
  await browser.close();
  console.log(`rasterised ${keys.length} medal reliefs to ${path.relative(process.cwd(), out)}`);
})();
