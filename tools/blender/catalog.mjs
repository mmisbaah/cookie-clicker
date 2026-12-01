/**
 * What gets rendered, and how. The one place a person edits to change the art
 * set; `export.mjs` joins it with the game data into `items.json`, which is the
 * only thing Blender reads.
 *
 * Every icon key in the game is listed exactly once, as either
 *   - a model: `{ group, model, params }` -- rendered and shown wherever the icon
 *     is drawn at 32 px or more (smaller than that, the hand-written SVG is
 *     sharper and stays), or
 *   - `UI_GLYPHS`: interface symbols that stay SVG at every size.
 * `verify-art.mjs` fails if a key in the game is in neither list, so a new
 * upgrade cannot quietly ship without art.
 */

/** Interface symbols: drawn as SVG at every size. A 3D trash can adds nothing. */
export const UI_GLYPHS = [
  '🔒', '🛠️', '♻️', '👋', '🏅', '💸', '⚠️', '📋', '✅', '🗑️', '❓', '🛒', '⚙️', '🔍', '🔤', '💾',
  '🏝️', '🌙', '🌸', '🌿', '☀️',
];

/**
 * Icon models. `model` names a builder in build.py; `params` are passed to it.
 * Cookie skins are drawn by the same builder as the hero cookie, from the
 * skin's own colours, so a 40 px shop icon and the 240 px cookie you click are
 * the same object.
 */
export const ICONS = {
  // --- cookie skins (also upgrade icons)
  '🍪': { group: 'cookie', model: 'cookie', params: { skin: 'classic' } },
  '🍫': { group: 'cookie', model: 'cookie', params: { skin: 'chocolate' } },
  '🥜': { group: 'cookie', model: 'cookie', params: { skin: 'peanutButter' } },
  '🍩': { group: 'cookie', model: 'cookie', params: { skin: 'donut' } },
  '🌈': { group: 'cookie', model: 'cookie', params: { skin: 'rainbow' } },
  '⭐': { group: 'cookie', model: 'cookie', params: { skin: 'star' } },
  '🔥': { group: 'cookie', model: 'cookie', params: { skin: 'flaming' } },
  '❄️': { group: 'cookie', model: 'cookie', params: { skin: 'frosted' } },
  '💎': { group: 'cookie', model: 'cookie', params: { skin: 'diamond' } },
  '🌌': { group: 'cookie', model: 'cookie', params: { skin: 'cosmic' } },

  // --- buildings: the shop icon is the building's middle tier on a round base
  '👆': { group: 'building', model: 'building', params: { id: 'cursor' } },
  '👵': { group: 'building', model: 'building', params: { id: 'grandma' } },
  '🌾': { group: 'building', model: 'building', params: { id: 'farm' } },
  '⛏️': { group: 'building', model: 'building', params: { id: 'mine' } },
  '🏭': { group: 'building', model: 'building', params: { id: 'factory' } },
  '🏦': { group: 'building', model: 'building', params: { id: 'bank' } },
  '🏛️': { group: 'building', model: 'building', params: { id: 'temple' } },
  '🌀': { group: 'building', model: 'building', params: { id: 'portal' } },

  // --- click upgrades: a baker's glove in different poses, and their tools
  '💪': { group: 'upgrade', model: 'dumbbell' },
  '🖱️': { group: 'upgrade', model: 'mouse' },
  '👍': { group: 'upgrade', model: 'hand', params: { pose: 'thumb' } },
  '🙌': { group: 'upgrade', model: 'hand', params: { pose: 'raised', pair: true } },
  '⚡': { group: 'upgrade', model: 'bolt' },

  // --- cookie upgrades
  '🍯': { group: 'upgrade', model: 'honeypot' },
  '🌰': { group: 'upgrade', model: 'nut' },
  '🎂': { group: 'upgrade', model: 'cake' },
  '🍭': { group: 'upgrade', model: 'lollipop' },
  '🥮': { group: 'upgrade', model: 'mooncake' },
  '🫚': { group: 'upgrade', model: 'gingerbread' },
  '🕳️': { group: 'upgrade', model: 'blackhole' },
  '🍬': { group: 'upgrade', model: 'candy' },

  // --- research
  '🧬': { group: 'upgrade', model: 'dna' },
  '⏰': { group: 'upgrade', model: 'alarmclock' },
  '🐱': { group: 'upgrade', model: 'kitten', params: { face: 'calm' } },
  '😺': { group: 'upgrade', model: 'kitten', params: { face: 'smile' } },
  '😻': { group: 'upgrade', model: 'kitten', params: { face: 'hearts' } },
  '🥛': { group: 'upgrade', model: 'milkglass' },
  '🔬': { group: 'upgrade', model: 'microscope' },

  // --- prestige
  '✨': { group: 'upgrade', model: 'sparkles' },
  '👐': { group: 'upgrade', model: 'hand', params: { pose: 'open', pair: true } },
  '🏷️': { group: 'upgrade', model: 'pricetag' },
  '💤': { group: 'upgrade', model: 'dreampillow' },
  '🍀': { group: 'upgrade', model: 'clover' },
  '⌛': { group: 'upgrade', model: 'hourglass' },
  '🌻': { group: 'upgrade', model: 'sunflower' },

  // --- abilities: lit, glowing objects
  '🎯': { group: 'ability', model: 'target' },
  '🌧️': { group: 'ability', model: 'raincloud' },
  '🌟': { group: 'ability', model: 'glowstar' },
  '⏱️': { group: 'ability', model: 'stopwatch' },

  // --- awards: the medal faces use these as their relief; the icons themselves
  '✌️': { group: 'award', model: 'hand', params: { pose: 'peace' } },
  '🖐️': { group: 'award', model: 'hand', params: { pose: 'open' } },
  '🏆': { group: 'award', model: 'trophy' },
  '🦾': { group: 'award', model: 'robotarm' },
  '🥫': { group: 'award', model: 'can' },
  '💰': { group: 'award', model: 'moneybag' },
  '🗿': { group: 'award', model: 'moai' },
  '👑': { group: 'award', model: 'crown' },
  '🕉️': { group: 'award', model: 'emblem', params: { svg: true } },
  '💠': { group: 'award', model: 'gem' },
  '🧁': { group: 'award', model: 'cupcake' },
  '💫': { group: 'award', model: 'dizzystar' },
  '🔮': { group: 'award', model: 'crystalball' },
  '🧺': { group: 'award', model: 'basket' },
  '💱': { group: 'award', model: 'exchange' },
  '📈': { group: 'award', model: 'chartup' },
  '🪙': { group: 'award', model: 'coin' },
  '📊': { group: 'award', model: 'barchart' },
  '🎨': { group: 'award', model: 'palette' },
  '🥼': { group: 'award', model: 'paintroller' },
  '🥉': { group: 'award', model: 'ribbonmedal', params: { metal: 'bronze' } },
  '🥈': { group: 'award', model: 'ribbonmedal', params: { metal: 'silver' } },
  '🥇': { group: 'award', model: 'ribbonmedal', params: { metal: 'gold' } },
  '🏗️': { group: 'award', model: 'crane' },
  '📦': { group: 'award', model: 'box' },
  '🧪': { group: 'award', model: 'testtube' },

  // --- garden & market produce
  '🌱': { group: 'garden', model: 'plant', params: { seed: 'sprout', stage: 1 } },
  '🥕': { group: 'garden', model: 'produce', params: { seed: 'carrot' } },
  '🌽': { group: 'garden', model: 'produce', params: { seed: 'corn' } },
  '🎃': { group: 'garden', model: 'produce', params: { seed: 'pumpkin' } },
  '🍇': { group: 'garden', model: 'produce', params: { seed: 'grape' } },
  '🧈': { group: 'market', model: 'product', params: { symbol: 'DOUGH' } },
};

/** The four growth stages a garden plot shows, sprout to ripe. */
export const GARDEN_STAGES = 4;

/** Bakery strip tiers: a building's tile changes look at these owned counts. */
export const BAKERY_TIERS = [1, 25, 100];

/** Theme backdrops: wide for desktop, tall for phones. */
export const BACKDROP_SIZES = { wide: [1600, 900], tall: [900, 1600] };

/** Square icon renders are made once at this size and scaled down. */
export const MASTER = 512;
export const ICON_SIZES = [64, 128, 256];
