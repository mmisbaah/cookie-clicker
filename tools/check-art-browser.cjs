/**
 * Headless browser check of the rendered art in the running game, on a desktop
 * and a phone viewport. Starts the dev server itself.
 *
 *   node tools/check-art-browser.cjs        (needs Playwright's Chromium)
 *
 * Checks: what the first load downloads, the hero cookie render and its press
 * frame, the crumb burst, the bakery strip filling and stepping up a tier, the
 * golden cookie, garden growth stages, market products, award medals, the
 * Look-page turntable, theme backdrops, reduced motion, the SVG fallback when an
 * image fails, and no console errors.
 */
const { chromium, devices } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const PORT = 5187;
// BASE=https://... checks a deployed copy instead of starting the dev server.
const URL = process.env.BASE || `http://127.0.0.1:${PORT}/`;
const SHOTS = process.env.SHOTS || '';
const results = [];
const check = (name, ok, detail = '') => {
  results.push({ name, ok: !!ok });
  console.log(ok ? 'PASS' : 'FAIL', name, detail);
};

async function run(label, contextOpts) {
  const browser = await chromium.launch();
  const ctx = await browser.newContext(contextOpts);
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  const artBytes = new Map();
  page.on('response', async (r) => {
    const u = r.url();
    if (!u.includes('/art/')) return;
    try { artBytes.set(u, (await r.body()).length); } catch { /* aborted */ }
  });

  await page.goto(URL, { waitUntil: 'networkidle' });
  const S = (fn, arg) => page.evaluate(fn, arg);

  // 1. first load: the hero and the backdrop, not the whole set
  const firstKB = [...artBytes.values()].reduce((a, b) => a + b, 0) / 1024;
  check(`${label}: first load fetches little art`, firstKB < 400, `${firstKB.toFixed(0)} KB in ${artBytes.size} files`);

  // 2. hero render
  await page.waitForSelector('#cookie.cookie--rendered', { timeout: 8000 }).catch(() => {});
  check(`${label}: hero cookie shows its render`, await S(() => !!document.querySelector('#cookie.cookie--rendered .hero-art img')?.naturalWidth));

  // 3. press frame + crumb burst
  const box = await page.locator('#cookie').boundingBox();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  const pressed = await S(() => document.querySelector('#cookie').classList.contains('is-pressed'));
  const burst = await S(() => document.querySelectorAll('.crumb-burst').length);
  await page.mouse.up();
  check(`${label}: a press shows the squashed frame`, pressed);
  check(`${label}: a click throws a rendered crumb burst`, burst > 0, `${burst}`);

  // 4. bakery strip: nothing owned -> hidden; owning shows tiles at the right tier
  const strip0 = await S(() => document.getElementById('bakery-strip')?.hidden);
  await S(() => {
    const g = window.cookie.game;
    Object.assign(g.state.buildings, { cursor: 3, grandma: 30, farm: 120 });
    g.events.emit('bought', { item: { baseCost: 1 }, count: 1, cost: 0 });
  });
  await page.waitForTimeout(400);
  const tiles = await S(() => [...document.querySelectorAll('.bakery-tile')].map((t) => `${t.dataset.building}:${t.dataset.tier}`));
  check(`${label}: the bakery strip is empty with no buildings`, strip0 === true);
  check(`${label}: the strip shows owned buildings at their tier`, tiles.join() === 'cursor:1,grandma:2,farm:3', tiles.join());
  const tilesLoaded = await S(() => [...document.querySelectorAll('.bakery-tile img')].every((i) => i.complete && i.naturalWidth > 0));
  check(`${label}: strip tiles load`, tilesLoaded);

  // 5. golden cookie
  await S(() => {
    const g = window.cookie.game;
    g.state.goldens.push({ id: 'chk', x: 30, y: 40, until: g.now() + 60000 });
    g.events.emit('goldens-changed');
  });
  await page.waitForTimeout(500);
  check(`${label}: golden cookies are the rendered golden cookie`, await S(() => !!document.querySelector('.golden--rendered .golden-art')?.naturalWidth));

  if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${label}-play.png`) });

  // 6. shop icons render at row size
  await S(() => window.cookie.togglePage('shop'));
  await page.waitForTimeout(800);
  const shopReady = await S(() => document.querySelectorAll('#page-shop .tile-icon .art-box.art-ready').length);
  check(`${label}: shop rows show rendered icons`, shopReady >= 3, `${shopReady} ready`);
  const hudSvg = await S(() => {
    // tiny icons keep the SVG: any art-box under 32 px must not show its image
    return [...document.querySelectorAll('.art-box')].filter((b) => b.getBoundingClientRect().width > 0 && b.getBoundingClientRect().width < 32)
      .every((b) => getComputedStyle(b.querySelector('.art-img') || b).display === 'none' || !b.querySelector('.art-img'));
  });
  check(`${label}: icons under 32 px keep the hand-drawn SVG`, hudSvg);
  if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${label}-shop.png`) });
  await S(() => window.cookie.closePage());

  // 7. garden, market
  await S(() => {
    const g = window.cookie.game;
    const now = g.now();
    g.state.garden.plotCount = Math.max(6, g.state.garden.plotCount);
    g.state.garden.plots[0] = { seedId: 'carrot', plantedAt: now - 60000, readyAt: now - 1000, lockedCps: 1 };
    g.state.garden.plots[1] = { seedId: 'pumpkin', plantedAt: now - 1000, readyAt: now + 600000, lockedCps: 1 };
    g.events.emit('garden-changed');
    window.cookie.togglePage('play');
  });
  await page.waitForTimeout(1200);
  const plots = await S(() => [...document.querySelectorAll('.plot-icon .art-box')].map((b) => b.classList.contains('art-ready')));
  check(`${label}: garden plots show rendered growth stages`, plots.length >= 2 && plots.every(Boolean), JSON.stringify(plots));
  const stocks = await S(() => document.querySelectorAll('.stock-icon .art-box.art-ready').length);
  check(`${label}: market rows show the rendered products`, stocks >= 3, `${stocks}`);
  if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${label}-play-page.png`) });
  await S(() => window.cookie.closePage());

  // 8. awards: unlocked achievements show their medal
  await S(() => {
    const g = window.cookie.game;
    const ids = ['firstClick', 'click100', 'click1k', 'jar', 'firstHarvest'];
    for (const id of ids) if (!g.state.achievements.includes(id)) g.state.achievements.push(id);
    window.cookie.togglePage('awards');
  });
  await page.waitForTimeout(1200);
  const medals = await S(() => document.querySelectorAll('.award-icon .art-box.art-ready').length);
  check(`${label}: unlocked awards show struck medals`, medals >= 3, `${medals}`);
  if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${label}-awards.png`) });
  await S(() => window.cookie.closePage());

  // 9. look page: turntable + backdrop switching
  await S(() => window.cookie.togglePage('look'));
  await page.waitForTimeout(800);
  const spin = await S(() => {
    const n = document.querySelector('#skin-stage .skin-spin');
    return n ? getComputedStyle(n).animationName : null;
  });
  check(`${label}: the Look page turns the equipped skin`, spin === 'turntable', String(spin));
  if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${label}-look.png`) });
  const themes = await S(async () => {
    const out = [];
    for (const id of ['sakura', 'midnight', 'lagoon']) {
      window.cookie.game.setTheme(id);
      await new Promise((r) => setTimeout(r, 50));
      out.push(getComputedStyle(document.documentElement).getPropertyValue('--backdrop-wide').includes(`${id}-wide`));
    }
    return out;
  });
  check(`${label}: switching theme switches the backdrop`, themes.every(Boolean), JSON.stringify(themes));
  await S(() => window.cookie.closePage());

  // 10. reduced motion: no crumb burst, glint and turntable stand still
  await S(() => window.cookie.game.setReduceMotion(true));
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  const burstReduced = await S(() => document.querySelectorAll('.crumb-burst').length);
  check(`${label}: reduced motion: no crumb burst`, burstReduced === 0, `${burstReduced}`);
  await S(() => window.cookie.game.setReduceMotion(false));

  // Console errors are checked before step 11, which blocks images on purpose
  // (the browser logs each blocked request as an error).
  check(`${label}: no console errors`, errors.length === 0, errors.slice(0, 3).join(' | '));

  // 11. fallback: a skin whose render fails keeps the drawn cookie
  await page.route('**/art/hero/**', (r) => r.abort());
  await S(() => {
    const g = window.cookie.game;
    if (!g.state.prefs.ownedSkins.includes('chocolate')) g.state.prefs.ownedSkins.push('chocolate');
    g.setSkin('chocolate');
  });
  await page.waitForTimeout(600);
  const fb = await S(() => ({
    rendered: document.querySelector('#cookie').classList.contains('cookie--rendered'),
    svg: !!document.querySelector('#cookie .cookie-face > svg.art'),
  }));
  check(`${label}: a failed hero render falls back to the SVG cookie`, !fb.rendered && fb.svg, JSON.stringify(fb));
  await page.unroute('**/art/hero/**');
  const totalKB = [...artBytes.values()].reduce((a, b) => a + b, 0) / 1024;
  console.log(`  ${label}: art downloaded over the whole session ${totalKB.toFixed(0)} KB in ${artBytes.size} files`);
  await browser.close();
}

(async () => {
  const server = process.env.BASE ? null
    : spawn(process.execPath, ['server/serve.js'], { cwd: ROOT, env: { ...process.env, PORT: String(PORT) }, stdio: 'ignore' });
  if (server) await new Promise((r) => setTimeout(r, 800));
  try {
    await run('desktop', { viewport: { width: 1280, height: 860 }, deviceScaleFactor: 1 });
    await run('phone', { ...devices['iPhone 13'] });
  } finally {
    server?.kill();
  }
  const failed = results.filter((r) => !r.ok);
  console.log(failed.length ? `${failed.length} FAILED` : `ALL ${results.length} PASSED`);
  process.exit(failed.length ? 1 : 0);
})();
