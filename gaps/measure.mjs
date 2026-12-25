// Hides real days, fills them four ways and checks each against what really happened: node gaps/measure.mjs
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { holes, neighbour, off, okay, straight } from './fill.js';

const here = (p) => new URL(p, import.meta.url), DAY = 864e5, START = Date.UTC(2020, 0, 1), DAYS = 1827;
const when = (i) => new Date(START + i * DAY), iso = (i) => when(i).toISOString().slice(0, 10);

export function load() {
  const places = JSON.parse(readFileSync(here('../data/stations.json'))), flows = new Map(), ice = new Map(), listed = new Map();
  for (let year = 2020; year < 2025; year++) for (const line of gunzipSync(readFileSync(here(`../data/monthly-${year}.jsonl.gz`))).toString().trim().split('\n')) {
    const r = JSON.parse(line), k = r.STATION_NUMBER, first = (Date.UTC(year, r.MONTH - 1, 1) - START) / DAY, n = new Date(Date.UTC(year, r.MONTH, 0)).getUTCDate();
    if (!flows.has(k)) { flows.set(k, Array(DAYS).fill(null)); ice.set(k, Array(DAYS).fill(false)); listed.set(k, Array(DAYS).fill(false)); }
    for (let d = 1; d <= n; d++) { flows.get(k)[first + d - 1] = r[`FLOW${d}`]; ice.get(k)[first + d - 1] = r[`FLOW_SYMBOL${d}`] === 'B'; listed.get(k)[first + d - 1] = true; }
  }
  const far = (a, b) => { const r = Math.PI / 180, q = Math.sin(((a.LATITUDE - b.LATITUDE) * r) / 2) ** 2 + Math.cos(a.LATITUDE * r) * Math.cos(b.LATITUDE * r) * Math.sin(((a.LONGITUDE - b.LONGITUDE) * r) / 2) ** 2; return 12742 * Math.asin(Math.sqrt(q)); };
  const stations = places.filter((p) => flows.has(p.STATION_NUMBER)).map((p) => ({ id: p.STATION_NUMBER, name: p.STATION_NAME, flow: flows.get(p.STATION_NUMBER), ice: ice.get(p.STATION_NUMBER), listed: listed.get(p.STATION_NUMBER), p }));
  for (const s of stations) s.near = stations.filter((o) => o !== s).map((o) => [far(s.p, o.p), o]).sort((a, b) => a[0] - b[0]).slice(0, 12);
  return stations;
}

const calendar = (i) => iso(i).slice(5), byDay = new Map();
for (let i = 0; i < DAYS; i++) byDay.set(calendar(i), [...(byDay.get(calendar(i)) ?? []), i]);

/** The average of the same date in the other years. */
function usual(flow, s, e) {
  const out = [];
  for (let i = s; i < e; i++) { const same = byDay.get(calendar(i)).filter((j) => j !== i && okay(flow[j])).map((j) => flow[j]); if (same.length < 2) return null; out.push(same.reduce((a, b) => a + b) / same.length); }
  return out;
}

export function best(station, s, e) {
  let found = null;
  for (const [km, o] of station.near) { const n = neighbour(station.flow, o.flow, s, e); if (n && (!found || n.match > found.match)) found = { ...n, km, name: o.name, id: o.id, flow: o.flow }; }
  return found;
}

export function fill(station, s, e) {
  const f = station.flow, average = usual(f, s, e), next = best(station, s, e);
  return average && next && { hold: Array(e - s).fill(f[s - 1]), average, line: straight(f, s, e), neighbour: next.values, next };
}

const median = (a) => { const b = [...a].sort((x, y) => x - y), m = b.length >> 1; return b.length % 2 ? b[m] : (b[m - 1] + b[m]) / 2; };
const maker = (seed) => () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const WAYS = ['line', 'neighbour', 'hold', 'average'], LENGTHS = [1, 3, 7, 14, 30, 60];

export function study(stations) {
  const random = maker(7), lengths = {}, clean = (s, a, b) => { for (let i = a; i < b; i++) if (!(s.flow[i] > 0.02)) return false; return true; };
  for (const g of LENGTHS) {
    const errors = Object.fromEntries(WAYS.map((w) => [w, []]));
    for (const s of stations) for (let k = 0, tries = 0; k < 6 && tries < 60; tries++) {
      const a = 1 + Math.floor(random() * (DAYS - g - 2)); if (!clean(s, a - 1, a + g + 1)) continue;
      const got = fill(s, a, a + g); if (!got) continue;
      k++; for (const w of WAYS) errors[w].push(off(got[w], s.flow.slice(a, a + g)));
    }
    lengths[g] = { tests: errors.line.length, ...Object.fromEntries(WAYS.map((w) => [w, Math.round(median(errors[w]) * 1000) / 10])) };
  }
  // Put a two-week hole over each year's highest day and see how much of the peak comes back.
  const peak = { line: [], neighbour: [], average: [] };
  for (const s of stations) for (let y = 2020; y < 2025; y++) {
    const from = (Date.UTC(y, 3, 1) - START) / DAY, to = (Date.UTC(y, 9, 1) - START) / DAY; if (s.flow.slice(from, to).some((v) => !(v > 0.02))) continue;
    let top = from; for (let i = from; i < to; i++) if (s.flow[i] > s.flow[top]) top = i;
    if (top - 7 < from || top + 8 > to) continue;
    const got = fill(s, top - 7, top + 7); if (!got) continue;
    for (const w of Object.keys(peak)) peak[w].push(Math.max(...got[w]) / s.flow[top]);
  }
  // The real holes: days inside a month that was published, with readings on both sides.
  const real = []; for (const s of stations) for (const [a, b] of holes(s.flow)) if (s.listed.slice(a, b).every(Boolean)) real.push(b - a);
  return { lengths, peak: { years: peak.line.length, ...Object.fromEntries(Object.entries(peak).map(([w, v]) => [w, Math.round(median(v) * 100)])) }, real: { holes: real.length, week: real.filter((d) => d <= 7).length, longest: Math.max(...real) }, stations: stations.length };
}

const PUZZLES = [['05BH004', '2023-06-14', 14], ['05BJ004', '2020-06-20', 16], ['05CC002', '2023-06-16', 20], ['05AA024', '2022-06-08', 14], ['07BE001', '2020-07-02', 20], ['05BL024', '2022-06-08', 14], ['05BB001', '2021-06-22', 21], ['07HA001', '2022-05-25', 21], ['05EA001', '2023-04-12', 12]];
const NAMES = (n) => n.toLowerCase().replace(/(^|[\s(.'-])([a-z])/g, (_, a, b) => a + b.toUpperCase()).replace(/ (At|Near|Below|Above|Of|The) /g, (m) => m.toLowerCase());

export function puzzles(stations) {
  const digits = (v) => Number(v.toPrecision(4)), out = [];
  for (const [id, start, days] of PUZZLES) {
    const s = stations.find((x) => x.id === id), a = (Date.parse(start) - START) / DAY, got = s && fill(s, a, a + days);
    if (!got) { console.error('no puzzle for', id); continue; }
    const from = a - 24, to = a + days + 24;
    out.push({ name: NAMES(s.name), first: iso(from), hole: [24, 24 + days], flow: s.flow.slice(from, to).map((v) => (okay(v) ? digits(v) : null)), next: NAMES(got.next.name), nextFlow: got.next.flow.slice(from, to).map((v) => (okay(v) ? digits(v) : null)), km: Math.round(got.next.km), ways: Object.fromEntries(['line', 'neighbour', 'average'].map((w) => [w, got[w].map(digits)])) });
  }
  return out;
}

if (process.argv[1]?.endsWith('measure.mjs')) {
  const stations = load(), results = study(stations);
  writeFileSync(here('results.json'), JSON.stringify(results, null, 1) + '\n');
  writeFileSync(here('puzzles.json'), JSON.stringify(puzzles(stations)) + '\n');
  console.log(JSON.stringify(results));
}
