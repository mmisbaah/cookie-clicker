/**
 * The bakery strip: the buildings you own, standing in a row behind the cookie.
 *
 * Each building appears as a rendered diorama once you own one, and its tile
 * changes look as the count crosses the tiers in the manifest (1, 25, 100 by
 * default): a single grandma at her table becomes a cottage, then two grandmas
 * and a smoking chimney. A tile that appears or steps up a tier pops in, unless
 * motion is reduced. Without the renders the strip simply does not appear.
 */

import { BUILDINGS } from '../../../shared/balance.js';
import { bakeryTier, hasTile, manifest, tileUrl } from './rendered.js';

let host = null;
/** building id -> tier currently shown */
const shown = new Map();

export function mountBakery(controller) {
  if (!manifest.tiles.length) return;
  const area = document.getElementById('play-area');
  if (!area) return;
  host = document.createElement('div');
  host.id = 'bakery-strip';
  host.className = 'bakery-strip';
  host.setAttribute('role', 'img');
  area.prepend(host);

  const paint = (animate) => renderBakery(controller.state, animate);
  controller.events.on('bought', (e) => { if (e.item && e.item.baseCost !== undefined) paint(true); });
  controller.events.on('ascended', () => paint(false));
  paint(false);
}

export function renderBakery(state, animate = false) {
  if (!host) return;
  const owned = BUILDINGS.filter((b) => hasTile(b.id))
    .map((b) => ({ b, count: state.buildings?.[b.id] ?? 0 }))
    .map((x) => ({ ...x, tier: bakeryTier(x.count) }))
    .filter((x) => x.tier > 0);

  host.hidden = owned.length === 0;
  host.setAttribute('aria-label', owned.length
    ? `Your bakery: ${owned.map((x) => `${x.count} ${x.b.name}`).join(', ')}`
    : 'Your bakery is empty');

  const keep = new Set(owned.map((x) => x.b.id));
  for (const node of [...host.children]) {
    if (!keep.has(node.dataset.building)) {
      node.remove();
      shown.delete(node.dataset.building);
    }
  }

  owned.forEach((x, i) => {
    let tile = host.querySelector(`[data-building="${x.b.id}"]`);
    const fresh = !tile;
    if (fresh) {
      tile = document.createElement('span');
      tile.className = 'bakery-tile';
      tile.dataset.building = x.b.id;
      const img = document.createElement('img');
      img.alt = '';
      img.decoding = 'async';
      img.draggable = false;
      img.addEventListener('error', () => tile.remove(), { once: true });
      tile.append(img);
    }
    // keep the shop's order, whatever order things were bought in
    if (host.children[i] !== tile) host.insertBefore(tile, host.children[i] ?? null);
    if (shown.get(x.b.id) !== x.tier) {
      tile.dataset.tier = String(x.tier);
      tile.firstChild.src = tileUrl(x.b.id, x.tier);
      tile.title = `${x.b.name} × ${x.count}`;
      if (animate && (fresh || shown.has(x.b.id))) {
        tile.classList.remove('is-new');
        // restart the pop even if it ran a moment ago
        void tile.offsetWidth;
        tile.classList.add('is-new');
      }
      shown.set(x.b.id, x.tier);
    }
    tile.title = `${x.b.name} × ${x.count}`;
  });
}
