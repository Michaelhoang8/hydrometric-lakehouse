// Fills holes in a daily record, three ways, and says when it shouldn't.
export const okay = (v) => v !== null && v !== undefined && Number.isFinite(v);

/** Where the holes are: [first missing, first present again]. Holes at either end are left out. */
export function holes(values) {
  const out = [];
  for (let i = values.findIndex(okay); i >= 0 && i < values.length; i++) {
    if (okay(values[i])) continue;
    let j = i; while (j < values.length && !okay(values[j])) j++;
    if (j < values.length) out.push([i, j]);
    i = j;
  }
  return out;
}

export const straight = (values, s, e) => Array.from({ length: e - s }, (_, i) => values[s - 1] + (values[e] - values[s - 1]) * ((i + 1) / (e - s + 1)));

/** Copies the shape of a neighbour over the hole, stretched to fit and pinned to both ends. Null if the two don't move together. */
export function neighbour(values, other, s, e, look = 75) {
  for (let i = s - 1; i <= e; i++) if (!okay(other[i])) return null;
  const pairs = [];
  for (let i = Math.max(0, s - look); i < Math.min(values.length, e + look); i++) if ((i < s || i >= e) && okay(values[i]) && okay(other[i])) pairs.push([other[i], values[i]]);
  if (pairs.length < 30) return null;
  // Rivers double and halve, so work in logs unless something is zero or below.
  const logs = pairs.every(([x, y]) => x > 0 && y > 0) && other.slice(s - 1, e + 1).every((v) => v > 0);
  const f = logs ? Math.log : (v) => v, back = logs ? Math.exp : (v) => v;
  const n = pairs.length, mx = pairs.reduce((a, [x]) => a + f(x), 0) / n, my = pairs.reduce((a, [, y]) => a + f(y), 0) / n;
  let xx = 0, yy = 0, xy = 0;
  for (const [x, y] of pairs) { const a = f(x) - mx, b = f(y) - my; xx += a * a; yy += b * b; xy += a * b; }
  if (xx < 1e-12 || yy < 1e-12) return null;
  const match = xy / Math.sqrt(xx * yy);
  if (match < 0.5) return null;
  const slope = Math.min(3, xy / xx), shape = other.slice(s - 1, e + 1).map((v) => f(v) * slope), g = e - s;
  const a = f(values[s - 1]) - shape[0], b = f(values[e]) - shape[g + 1];
  return { match, values: Array.from({ length: g }, (_, i) => { const t = (i + 1) / (g + 1); return back(shape[i + 1] + a * (1 - t) + b * t); }) };
}

/** Average distance from the truth, as a share of the truth. */
export const off = (guess, truth) => guess.reduce((sum, v, i) => sum + Math.abs(v / truth[i] - 1), 0) / guess.length;

/** Fills what's safe to fill. Without a neighbour, holes longer than `most` stay empty. */
export function repair(values, other = null, most = 7) {
  const out = [...values], notes = [];
  for (const [s, e] of holes(values)) {
    const near = other && neighbour(values, other, s, e), long = e - s > most;
    const used = near && e - s >= 7 ? near.values : long ? null : straight(values, s, e);
    if (used) used.forEach((v, i) => { out[s + i] = v; });
    notes.push({ from: s, days: e - s, how: !used ? 'left empty' : used === near?.values ? 'copied the neighbour' : 'straight line' });
  }
  return { values: out, notes };
}

/** Reads pasted rows. The last column is the neighbour if there are two columns of numbers. */
export function read(text) {
  const rows = text.trim().split(/\r?\n/).map((r) => r.split(/\t|,|;/).map((c) => c.trim())), wide = Math.max(...rows.map((r) => r.length));
  const number = (c) => (c === undefined || c === '' ? null : Number.isFinite(Number(c)) ? Number(c) : null);
  const numeric = Array.from({ length: wide }, (_, k) => k).filter((k) => rows.filter((r) => number(r[k]) !== null).length > rows.length / 4);
  if (!numeric.length) return null;
  const [main, second] = numeric.slice(-2), header = rows.length > 1 && number(rows[0][main]) === null && rows[0][main] !== '' ? rows.shift() : null;
  return { labels: rows.map((r, i) => (main > 0 ? r[0] : String(i + 1))), values: rows.map((r) => number(r[main])), other: second === undefined ? null : rows.map((r) => number(r[second])), name: header?.[main] ?? 'value' };
}
