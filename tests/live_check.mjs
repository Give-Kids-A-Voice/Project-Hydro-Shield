// Hydro-Shield live check. Loads the published site the way a visitor's browser does and confirms that, at every
// place in tests/incidents.json (Florida drownings from news reports), the map shows that kind of water.
// Also checks that the page and its scripts load. No browser needed (Node 18+).
//
//   node tests/live_check.mjs [base-url]        default https://hydroshield.givekidsavoice.org/
//
// Exit code 0 = all good, 1 = something a family would notice is wrong (details printed).
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const BASE = (process.argv[2] || 'https://hydroshield.givekidsavoice.org/').replace(/\/?$/, '/');
const HERE = path.dirname(fileURLToPath(import.meta.url));
const { incidents } = JSON.parse(fs.readFileSync(path.join(HERE, 'incidents.json'), 'utf8'));
const MATCH = {
  pool: new Set(['pool']),
  pond: new Set(['pond', 'retention', 'reservoir', 'water', 'lake', 'basin', 'lagoon', 'wetland']),
  canal: new Set(['canal', 'ditch', 'drain', 'river', 'stream', 'water']),
};
const problems = [], rows = [];

async function get(url, kind = 'text', tries = 3) {
  for (let t = 1; ; t++) {
    try {
      const r = await fetch(url, { headers: { 'cache-control': 'no-cache' } });
      if (r.status === 404) return null;
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return kind === 'json' ? await r.json() : kind === 'buf' ? Buffer.from(await r.arrayBuffer()) : await r.text();
    } catch (e) {
      if (t >= tries) throw new Error(url + ': ' + e.message);
      await new Promise((s) => setTimeout(s, 2000 * t));
    }
  }
}

// 1. The page and its scripts load.
const html = await get(BASE).catch((e) => { problems.push('site did not load: ' + e.message); return ''; });
if (html && !/Hydro-?Shield/i.test(html)) problems.push('home page loaded but does not look like Hydro-Shield');
for (const f of ['hazards.js', 'i18n.js', 'sw.js']) {
  const s = await get(BASE + f).catch((e) => { problems.push(f + ' did not load: ' + e.message); return null; });
  if (s === null) problems.push(f + ' is missing (404)');
}
// Use the deployed hazard code, so a broken deploy fails here too.
const ctx = { window: {} };
vm.runInNewContext((await get(BASE + 'hazards.js')) || '', ctx);
const HS = ctx.HydroShield || ctx.window.HydroShield;
if (!HS || typeof HS.hazards !== 'function') { problems.push('hazards.js did not provide HydroShield.hazards'); report(); }

// 2. Water at each incident place, gathered exactly like docs/index.html does (pools, data/water, data/water2, ponds).
function undelta(d) { const o = []; let y = 0, x = 0; for (let i = 0; i < d.length; i += 2) { y += d[i]; x += d[i + 1]; o.push([y / 1e5, x / 1e5]); } return o; }
const w2 = {};
async function water2(b) {
  if (!(b in w2)) w2[b] = get(BASE + 'data/water2/' + b + '.json.gz', 'buf').then(async (buf) => {
    if (!buf) return null;
    if (buf[0] === 0x1f && buf[1] === 0x8b) buf = Buffer.from(await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
    return JSON.parse(buf.toString('utf8'));
  });
  return w2[b];
}
async function elementsAt(lat, lon, rad) {
  const dLat = rad / 110574, dLon = rad / (111320 * Math.cos(lat * Math.PI / 180)), keys = [];
  for (let y = Math.floor((lat - dLat) * 20); y <= Math.floor((lat + dLat) * 20); y++)
    for (let x = Math.floor((lon - dLon) * 20); x <= Math.floor((lon + dLon) * 20); x++) keys.push(y + '_' + x);
  const els = [], seen = {}; let covered = 0;
  const add = (a) => a.forEach((f) => {
    const g = f.g || f.d.map(undelta);
    const mem = g.map((r) => ({ role: 'outer', geometry: r.map((p) => ({ lat: p[0], lon: p[1] })) }));
    if (seen[f.i]) { seen[f.i].members = (seen[f.i].members || []).concat(mem); return; }
    const el = (g.length === 1 && g[0].length === 1) ? { type: 'node', id: f.i, lat: g[0][0][0], lon: g[0][0][1], tags: f.t }
      : { type: 'relation', id: f.i, tags: f.t, members: mem };
    seen[f.i] = el; els.push(el);
  });
  const v1 = {};
  for (const k of keys) {
    const a = await get(BASE + 'data/water/' + k + '.json', 'json');
    if (a) { covered++; v1[k] = 1; add(a); }
  }
  const blocks = {};
  keys.forEach((k) => { const p = k.split('_'); const b = Math.floor(p[0] / 4) + '_' + Math.floor(p[1] / 4); (blocks[b] = blocks[b] || []).push(k); });
  for (const [b, ks] of Object.entries(blocks)) {
    const j = await water2(b);
    if (!j) continue;
    covered++;
    ks.forEach((k) => { if (j[k]) add(v1[k] ? j[k].filter((f) => String(f.i).startsWith('nhd')) : j[k]); });
  }
  for (const k of keys) {
    const a = await get(BASE + 'data/ponds/' + k + '.json', 'json');
    if (a) add(a.map((f) => ({ i: f.i, g: f.g, t: { natural: 'water', water: 'pond', name: 'Pond (aerial estimate)' } })));
  }
  let n = 0;
  for (const k of keys) {
    const a = await get(BASE + 'data/pools/' + k + '.json', 'json');
    if (a) a.forEach((p) => els.push({ type: 'node', id: 'p' + k + '_' + n++, lat: p[0], lon: p[1], tags: { leisure: 'swimming_pool' } }));
  }
  return { elements: els, covered };
}

for (const inc of incidents) {
  try {
    const { elements, covered } = await elementsAt(inc.lat, inc.lon, inc.radius_m);
    const hz = HS.hazards({ elements }, inc.lat, inc.lon, inc.radius_m);
    const hit = hz.find((h) => MATCH[inc.water].has(h.cls));
    const ok = !!hit && covered > 0;
    rows.push({ id: inc.id, place: inc.place, water: inc.water, ok, nearest: hit ? Math.round(hit.dist) + ' m (' + hit.cls + (/aerial/.test(hit.name) ? ', aerial' : '') + ')' : 'none within ' + inc.radius_m + ' m', all: hz.length });
    if (!covered) problems.push(inc.id + ' ' + inc.place + ': no water tiles at all (data missing?)');
    else if (!hit) problems.push(inc.id + ' ' + inc.place + ': the map shows no ' + inc.water + ' within ' + inc.radius_m + ' m');
  } catch (e) {
    rows.push({ id: inc.id, place: inc.place, water: inc.water, ok: false, nearest: 'error', all: 0 });
    problems.push(inc.id + ' ' + inc.place + ': ' + e.message);
  }
}
report();

function report() {
  console.log('Hydro-Shield live check: ' + BASE + '  (' + new Date().toISOString() + ')');
  for (const r of rows) console.log((r.ok ? 'OK  ' : 'FAIL') + '  ' + r.id.padEnd(3) + ' ' + r.water.padEnd(5) + ' ' + r.nearest.padEnd(28) + ' ' + r.place);
  if (problems.length) { console.log('\nProblems:'); problems.forEach((p) => console.log(' - ' + p)); }
  console.log('\n' + (problems.length ? 'FAILED: ' + problems.length + ' problem(s)' : 'PASSED: ' + rows.length + ' places checked'));
  process.exit(problems.length ? 1 : 0);
}
