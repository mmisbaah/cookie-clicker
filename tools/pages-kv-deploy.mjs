/**
 * Deploy dist/ to the Cloudflare Pages project, serving files from KV.
 *
 * Why not `wrangler pages deploy`: Pages stores a deployment's files through a
 * separate asset-upload API that authenticates with a short-lived upload token,
 * and the cloud environment this was built in swaps every Authorization header
 * to api.cloudflare.com for its account key -- so the upload is refused, and a
 * deployment without its assets answers 500 on every path. Everything below
 * uses only account-key endpoints:
 *
 *   1. the files go into a KV namespace, under a key prefix for this build;
 *   2. the Pages project gets that namespace bound as SITE (production and
 *      preview);
 *   3. the deployment carries no static assets, only a small `_worker.js` that
 *      serves each request from KV with the right content type and caching.
 *
 * Old builds stay in KV (each under its own prefix), so a rollback to an
 * earlier deployment still finds its files. Unchanged files are reused from
 * earlier builds, so a deploy only writes what changed. If you can run wrangler
 * normally, `node tools/deploy.mjs && npx wrangler pages deploy dist` works too.
 *
 * Run: node tools/deploy.mjs && node tools/pages-kv-deploy.mjs [preview|main]
 * Env: CLOUDFLARE_ACCOUNT_ID, and a Cloudflare API token (injected by the
 *      environment's proxy, or CLOUDFLARE_API_TOKEN).
 */
import { createHash } from 'node:crypto';
import { readdir, readFile } from 'node:fs/promises';
import { extname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(fileURLToPath(new URL('..', import.meta.url)));
const DIST = join(ROOT, 'dist');
const PROJECT = 'cookieclicker-atollingo';
const NAMESPACE = 'cookieclicker-site';
const BRANCH = process.argv[2] || 'preview';
const ACCOUNT = process.env.CLOUDFLARE_ACCOUNT_ID;
const API = 'https://api.cloudflare.com/client/v4';
if (!ACCOUNT) throw new Error('CLOUDFLARE_ACCOUNT_ID is not set');

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.ico': 'image/x-icon',
  '.woff2': 'font/woff2', '.webmanifest': 'application/manifest+json', '.txt': 'text/plain; charset=utf-8',
};

async function api(method, path, body, headers = {}) {
  const auth = process.env.CLOUDFLARE_API_TOKEN ? { Authorization: `Bearer ${process.env.CLOUDFLARE_API_TOKEN}` } : {};
  const r = await fetch(`${API}${path}`, { method, body, headers: { ...auth, ...headers } });
  const j = await r.json().catch(() => ({}));
  if (!r.ok || j.success === false) throw new Error(`${method} ${path} -> ${r.status} ${JSON.stringify(j.errors ?? j)}`);
  return j.result;
}

async function walk(dir, out = []) {
  for (const e of await readdir(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) await walk(p, out); else out.push(p);
  }
  return out;
}

// ---- 1. files into KV (or the worker), under this build's prefix
const files = [];
const whole = createHash('sha1');
for (const f of (await walk(DIST)).sort()) {
  const data = await readFile(f);
  const path = '/' + relative(DIST, f).split('\\').join('/');
  whole.update(path).update(data);
  files.push({ path, data, type: TYPES[extname(f).toLowerCase()] ?? 'application/octet-stream' });
}
const BUILD = whole.digest('hex').slice(0, 12);
// Version every script and the stylesheet with this build's id. The domain's
// Cloudflare zone stretches short browser-cache times on .js/.css to 4 hours,
// so plain URLs left browsers running the previous game for hours after a
// deploy. index.html is not stretched, so it picks up the new ids at once, and
// every module it pulls in -- and every module those import -- gets a new URL.
const stamp = (src) => src.replace(/((?:\bfrom|\bimport)\s*)(['"])(\.{1,2}\/[^'"?]+\.js)\2/g, `$1$2$3?v=${BUILD}$2`);
for (const f of files) {
  if (f.path.endsWith('.js')) f.data = Buffer.from(stamp(f.data.toString('utf8')));
  if (f.path === '/index.html') {
    f.data = Buffer.from(f.data.toString('utf8')
      .replace(/(href="\.\/style\.css)(\?v=[^"]*)?"/, `$1?v=${BUILD}"`)
      .replace(/(src="\.\/src\/main\.js)(\?v=[^"]*)?"/, `$1?v=${BUILD}"`));
  }
}
console.log(`build ${BUILD}: ${files.length} files, ${(files.reduce((n, f) => n + f.data.length, 0) / 1024).toFixed(0)} KB`);

const spaces = await api('GET', `/accounts/${ACCOUNT}/storage/kv/namespaces?per_page=100`);
let ns = spaces.find((s) => s.title === NAMESPACE);
if (!ns) ns = await api('POST', `/accounts/${ACCOUNT}/storage/kv/namespaces`, JSON.stringify({ title: NAMESPACE }), { 'Content-Type': 'application/json' });

// Reuse what is already stored: every value carries its content's sha1 (etag)
// in metadata, so a file that has not changed since an earlier build is served
// from that build's key. Only new content costs a write -- the free plan allows
// 1,000 KV writes a day, and a full upload is ~650. Small new files skip KV and
// ride inside the worker itself, so a CSS/HTML-only change needs no writes.
const stored = new Map();
{
  let cursor = '';
  do {
    const r = await fetch(`${API}/accounts/${ACCOUNT}/storage/kv/namespaces/${ns.id}/keys?limit=1000${cursor ? `&cursor=${cursor}` : ''}`,
      { headers: process.env.CLOUDFLARE_API_TOKEN ? { Authorization: `Bearer ${process.env.CLOUDFLARE_API_TOKEN}` } : {} });
    const j = await r.json();
    if (!j.success) throw new Error(`listing KV keys -> ${r.status} ${JSON.stringify(j.errors)}`);
    for (const k of j.result) if (k.metadata?.etag) stored.set(`${k.metadata.etag}${k.name.slice(k.name.indexOf('/'))}`, k.name);
    cursor = j.result_info?.cursor || '';
  } while (cursor);
}
const INLINE_LIMIT = 512 * 1024;
const routes = {};
const inline = {};
const toWrite = [];
let inlineBytes = 0;
for (const f of files) {
  f.etag = createHash('sha1').update(f.data).digest('hex').slice(0, 16);
  const have = stored.get(`${f.etag}${f.path}`);
  if (have) { routes[f.path] = [have, f.type, f.etag]; continue; }
  toWrite.push(f);
}
const newBytes = toWrite.reduce((n, f) => n + f.data.length, 0);
const inlineAll = newBytes <= INLINE_LIMIT;
for (const f of toWrite) {
  if (inlineAll) {
    inline[f.path] = f.data.toString('base64');
    inlineBytes += f.data.length;
    routes[f.path] = [null, f.type, f.etag];
  } else {
    routes[f.path] = [`${BUILD}${f.path}`, f.type, f.etag];
  }
}
console.log(`${files.length - toWrite.length} files already in KV, ${toWrite.length} new (${(newBytes / 1024).toFixed(0)} KB${inlineAll ? ', inlined in the worker' : ''})`);

if (!inlineAll) {
  let batch = [];
  let size = 0;
  const flush = async () => {
    if (!batch.length) return;
    await api('PUT', `/accounts/${ACCOUNT}/storage/kv/namespaces/${ns.id}/bulk`, JSON.stringify(batch), { 'Content-Type': 'application/json' });
    batch = [];
    size = 0;
  };
  for (const f of toWrite) {
    const value = f.data.toString('base64');
    if (size + value.length > 40 * 1024 * 1024 || batch.length >= 1000) await flush();
    batch.push({ key: `${BUILD}${f.path}`, value, base64: true, metadata: { type: f.type, etag: f.etag } });
    size += value.length;
  }
  await flush();
  console.log(`wrote ${toWrite.length} values to KV namespace ${NAMESPACE}`);
}

// ---- 2. bind the namespace to the Pages project
await api('PATCH', `/accounts/${ACCOUNT}/pages/projects/${PROJECT}`, JSON.stringify({
  deployment_configs: {
    production: { kv_namespaces: { SITE: { namespace_id: ns.id } }, compatibility_date: '2024-09-23' },
    preview: { kv_namespaces: { SITE: { namespace_id: ns.id } }, compatibility_date: '2024-09-23' },
  },
}), { 'Content-Type': 'application/json' });

// ---- 3. a deployment that is only a worker serving this build from KV
const worker = `// Generated by tools/pages-kv-deploy.mjs: serves build ${BUILD}.
// ROUTES maps each path to [KV key or null, content type, etag]; a null key
// means the file is carried in INLINE (base64) instead of KV.
const ROUTES = ${JSON.stringify(routes)};
const INLINE = ${JSON.stringify(inline)};
const bytes = (b64) => Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== 'GET' && request.method !== 'HEAD') return new Response('Method not allowed', { status: 405 });
    let path = decodeURIComponent(url.pathname);
    if (path.endsWith('/')) path += 'index.html';
    if (!ROUTES[path] && !/\\.[a-z0-9]+$/i.test(path) && ROUTES[path + '/index.html']) path += '/index.html';
    const route = ROUTES[path];
    if (!route) return new Response('Not found', { status: 404, headers: { 'content-type': 'text/plain; charset=utf-8' } });
    const [key, type, tag] = route;
    const etag = '"' + tag + '"';
    // Anything requested with ?v= (scripts, the stylesheet, art) is that exact
    // content forever. Everything else is checked on every load: no-cache
    // rather than max-age=0, which the zone would stretch to 4 hours.
    const versioned = url.searchParams.has('v');
    const fresh = !versioned && (/\\.(html|js|css|webmanifest)$/.test(path) || path.startsWith('/art/'));
    const headers = {
      'content-type': type,
      'cache-control': fresh ? 'no-cache' : 'public, max-age=31536000, immutable',
      etag,
      'x-content-type-options': 'nosniff',
    };
    if (request.headers.get('if-none-match') === etag) return new Response(null, { status: 304, headers });
    if (request.method === 'HEAD') return new Response(null, { headers });
    const body = key === null ? bytes(INLINE[path]) : await env.SITE.get(key, 'arrayBuffer');
    if (body === null) return new Response('Not found', { status: 404, headers: { 'content-type': 'text/plain; charset=utf-8' } });
    return new Response(body, { headers });
  },
};
`;
const form = new FormData();
form.append('manifest', '{}');
form.append('branch', BRANCH);
form.append('_worker.js', new Blob([worker], { type: 'application/javascript+module' }), '_worker.js');
const dep = await api('POST', `/accounts/${ACCOUNT}/pages/projects/${PROJECT}/deployments`, form);
console.log(`deployment ${dep.short_id} (${dep.environment}) ${dep.url}`);

// ---- 4. report what is in KV. Old builds are left in place on purpose, so
//         rolling back to an earlier deployment still finds its files; delete
//         stale prefixes by hand once they are no longer needed.
if (BRANCH === 'main') {
  const keys = [];
  let cursor = '';
  do {
    const r = await fetch(`${API}/accounts/${ACCOUNT}/storage/kv/namespaces/${ns.id}/keys?limit=1000${cursor ? `&cursor=${cursor}` : ''}`,
      { headers: process.env.CLOUDFLARE_API_TOKEN ? { Authorization: `Bearer ${process.env.CLOUDFLARE_API_TOKEN}` } : {} });
    const j = await r.json();
    keys.push(...j.result.map((k) => k.name));
    cursor = j.result_info?.cursor || '';
  } while (cursor);
  const builds = [...new Set(keys.map((k) => k.split('/')[0]))];
  console.log(`builds in KV: ${builds.join(', ')}`);
}
