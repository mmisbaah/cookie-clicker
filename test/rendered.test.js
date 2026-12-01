import test from 'node:test';
import assert from 'node:assert/strict';

import { ACHIEVEMENTS, BUILDINGS, COOKIE_SKINS, SEEDS, STOCKS, THEMES } from '../shared/balance.js';
import { ART } from '../public/src/ui/art.js';
import { ART_MANIFEST as M } from '../public/art/manifest.js';
import { bakeryTier, gardenStage, hasIconArt } from '../public/src/ui/rendered.js';

// ---------------------------------------------------------------------------
// Bakery strip tiers
// ---------------------------------------------------------------------------

test('a building has no tile until one is owned, then steps up at each tier', () => {
  const [t1, t2, t3] = M.bakeryTiers;
  assert.equal(bakeryTier(0), 0);
  assert.equal(bakeryTier(t1), 1);
  assert.equal(bakeryTier(t2 - 1), 1);
  assert.equal(bakeryTier(t2), 2);
  assert.equal(bakeryTier(t3 - 1), 2);
  assert.equal(bakeryTier(t3), 3);
  assert.equal(bakeryTier(1e9), 3);
});

test('the tiers are the agreed 1, 25 and 100', () => {
  assert.deepEqual(M.bakeryTiers, [1, 25, 100]);
});

// ---------------------------------------------------------------------------
// Garden growth stages
// ---------------------------------------------------------------------------

test('a growing crop shows the early stages and only a ripe one the last', () => {
  const last = M.gardenStages - 1;
  assert.equal(gardenStage(0, false), 0);
  assert.ok(gardenStage(0.99, false) < last, 'an unripe crop never looks ripe');
  assert.equal(gardenStage(1, true), last);
  // stages only move forward as the crop grows
  let prev = 0;
  for (let p = 0; p <= 1; p += 0.05) {
    const s = gardenStage(p, false);
    assert.ok(s >= prev);
    prev = s;
  }
});

// ---------------------------------------------------------------------------
// The manifest agrees with the game
// ---------------------------------------------------------------------------

test('every rendered icon has a hand-drawn SVG to fall back to', () => {
  for (const key of Object.keys(M.icons)) {
    assert.ok(ART[key], `rendered ${key} has no SVG fallback`);
    assert.ok(hasIconArt(key));
  }
});

test('medals exist only for real achievements, with a known tier', () => {
  const ids = new Set(ACHIEVEMENTS.map((a) => a.id));
  for (const [id, tier] of Object.entries(M.medals)) {
    assert.ok(ids.has(id), `medal for unknown achievement ${id}`);
    assert.ok(['bronze', 'silver', 'gold'].includes(tier));
  }
});

test('rendered sets name only things the game has', () => {
  const has = (list, key) => new Set(list.map((x) => x[key]));
  for (const id of M.skins) assert.ok(has(COOKIE_SKINS, 'id').has(id));
  for (const id of M.tiles) assert.ok(has(BUILDINGS, 'id').has(id));
  for (const id of M.garden) assert.ok(has(SEEDS, 'id').has(id));
  for (const s of M.market) assert.ok(has(STOCKS, 'symbol').has(s));
  for (const id of M.backdrops) assert.ok(has(THEMES, 'id').has(id));
});
