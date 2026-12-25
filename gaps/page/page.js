
const $ = (id) => document.getElementById(id), NS = 'http://www.w3.org/2000/svg';
const put = (parent, tag, attrs = {}, text) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); if (text !== undefined) e.textContent = text; parent.append(e); return e; };
const wobble = (seed) => () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647 - 0.5; };

/** A patch of back and forth crayon between two edges. */
function scribble(parent, x0, x1, top, bottom, colour, gap = 13, width = 11, seed = 3) {
  const r = wobble(seed); let d = '', up = true;
  for (let x = x0; x < x1; x += gap) { const a = top(x) + r() * 9, b = bottom(x) + r() * 9; d += `${d ? 'L' : 'M'}${(x + r() * 6).toFixed(1)} ${(up ? a : b).toFixed(1)}L${(x + gap * 0.5 + r() * 6).toFixed(1)} ${(up ? b : a).toFixed(1)}`; up = !up; }
  return put(parent, 'path', { d, fill: 'none', stroke: colour, 'stroke-width': width, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' });
}

{ // The cover: a sun, some hills and a river, coloured in badly.
  const g = put($('cover'), 'g', { filter: 'url(#wax)' }), hill = (x) => 330 + Math.sin(x / 150) * 34 + Math.sin(x / 61) * 12, river = (x) => 396 + Math.sin(x / 190 + 1) * 15;
  for (let i = 0; i < 14; i++) { const a = (i / 14) * Math.PI * 2; put(g, 'path', { d: `M${1190 + Math.cos(a) * 92} ${118 + Math.sin(a) * 92}L${1190 + Math.cos(a) * 128} ${118 + Math.sin(a) * 128}`, stroke: '#f0740c', 'stroke-width': 10, 'stroke-linecap': 'round' }); }
  scribble(g, 1118, 1264, (x) => 118 - Math.sqrt(Math.max(0, 5300 - (x - 1190) ** 2)), (x) => 118 + Math.sqrt(Math.max(0, 5300 - (x - 1190) ** 2)), '#ffc61a', 11, 12);
  scribble(g, -20, 1420, hill, () => 470, '#35b25f', 14, 13, 5);
  scribble(g, -20, 1420, (x) => river(x), (x) => river(x) + 46, '#1f6fe0', 12, 13, 8);
  for (const [x, h] of [[905, 62], [1000, 96], [1066, 128], [1130, 84], [1345, 120]]) { put(g, 'path', { d: `M${x} ${hill(x) + 10}v-34`, stroke: '#8a4b1c', 'stroke-width': 13, 'stroke-linecap': 'round' }); scribble(g, x - 30, x + 32, (t) => hill(x) - 20 - h * (1 - Math.abs(t - x) / 34), () => hill(x) - 20, '#157a3a', 9, 10, x); }
}

const small = () => innerWidth < 760;
let at = 0, now, guess, shown, spot, box, last;
const plot = () => (small() ? { w: 560, h: 520, l: 62, r: 12, t: 26, b: 58, f: 23 } : { w: 1050, h: 440, l: 74, r: 14, t: 22, b: 48, f: 20 });
const X = (i) => box.l + (i / (now.flow.length - 1)) * (box.w - box.l - box.r), Y = (v) => box.h - box.b - (v / now.top) * (box.h - box.t - box.b);
const path = (values, from) => values.map((v, i) => (okay(v) ? `${i && okay(values[i - 1]) ? 'L' : 'M'}${X(from + i).toFixed(1)} ${Y(v).toFixed(1)}` : '')).join('');
const date = (i, o = { month: 'long', day: 'numeric' }) => new Date(Date.parse(now.first) + i * 864e5).toLocaleDateString('en-CA', { timeZone: 'UTC', ...o });
const percent = (x) => `${Math.round(x * 100)}%`, amount = (v) => (v < 10 ? v.toFixed(1) : Math.round(v).toLocaleString('en-CA'));

function draw() {
  const svg = $('chart'), [s, e] = now.hole; box = plot(); svg.setAttribute('viewBox', `0 0 ${box.w} ${box.h}`); svg.replaceChildren();
  const step = [0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000].find((v) => now.top / v < 5) ?? 5000;
  for (let v = 0; v < now.top; v += step) { put(svg, 'path', { d: `M${box.l} ${Y(v)}H${box.w - box.r}`, stroke: '#c9d2d9', 'stroke-width': 2 }); put(svg, 'text', { x: box.l - 10, y: Y(v) + 7, 'text-anchor': 'end', 'font-size': box.f }, v.toLocaleString('en-CA')); }
  const n = now.flow.length - 1, marks = [0, s, e, n];
  marks.forEach((i, k) => put(svg, 'text', { x: X(i), y: box.h - 14, 'text-anchor': k === 0 ? 'start' : k === 3 ? 'end' : 'middle', 'font-size': box.f }, date(i, small() ? { month: 'short', day: 'numeric' } : undefined)));
  put(svg, 'rect', { x: X(s - 1), y: box.t, width: X(e) - X(s - 1), height: box.h - box.t - box.b, fill: '#fff1b0', rx: 10 });
  const g = put(svg, 'g', { filter: 'url(#wax)', fill: 'none', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
  const base = () => box.h - box.b, on = (i) => now.flow[Math.max(0, Math.min(n, Math.round(i)))], day = (x) => ((x - box.l) / (box.w - box.l - box.r)) * n;
  scribble(g, X(0) + 3, X(s - 1), (x) => Y(on(day(x))) + 8, base, '#a9d6ff', 11, 9); scribble(g, X(e), X(n), (x) => Y(on(day(x))) + 8, base, '#a9d6ff', 11, 9, 11);
  if (shown) {
    scribble(g, X(s - 1) + 6, X(e), (x) => Y(on(day(x))) + 8, base, '#a9d6ff', 11, 9, 5);
    const ends = (v) => [now.flow[s - 1], ...v, now.flow[e]];
    put(g, 'path', { d: path(ends(now.ways.line), s - 1), stroke: '#f0740c', 'stroke-width': 6, 'stroke-dasharray': '2 14' });
    put(g, 'path', { d: path(ends(now.ways.neighbour), s - 1), stroke: '#1f9a4c', 'stroke-width': 7 });
    put(g, 'path', { d: path(now.flow, 0), stroke: '#1f6fe0', 'stroke-width': 9 });
  } else { put(g, 'path', { d: path(now.flow.slice(0, s), 0), stroke: '#1f6fe0', 'stroke-width': 9 }); put(g, 'path', { d: path(now.flow.slice(e), e), stroke: '#1f6fe0', 'stroke-width': 9 }); }
  put(g, 'path', { id: 'yours', stroke: '#e0342b', 'stroke-width': 9 });
  if (!shown && !guess.some(okay)) (small() ? ['Draw', 'here'] : ['Draw here']).forEach((t, k) => put(svg, 'text', { x: (X(s - 1) + X(e)) / 2, y: box.t + 44 + k * 32, 'text-anchor': 'middle', 'font-size': box.f + 7, style: 'pointer-events:none' }, t));
  put(svg, 'rect', { class: 'hole', x: X(s - 1), y: 0, width: X(e) - X(s - 1), height: box.h, fill: 'transparent' });
  mark();
}
function mark() {
  const [s, e] = now.hole, whole = guess.every(okay); $('yours').setAttribute('d', path(whole ? [now.flow[s - 1], ...guess, now.flow[e]] : guess, whole ? s - 1 : s));
  $('check').disabled = shown || !whole;
}
function touch(ev) {
  if (shown) return; const r = $('chart').getBoundingClientRect(), k = box.w / r.width, [s, e] = now.hole, n = now.flow.length - 1;
  const i = Math.max(0, Math.min(e - s - 1, Math.round((((ev.clientX - r.left) * k - box.l) / (box.w - box.l - box.r)) * n) - s)), v = Math.max(now.top * 0.002, Math.min(now.top, ((box.h - box.b - (ev.clientY - r.top) * k) / (box.h - box.t - box.b)) * now.top));
  if (last) { const [a, b] = last; for (let j = Math.min(a, i); j <= Math.max(a, i); j++) guess[j] = a === i ? v : b + ((v - b) * (j - a)) / (i - a); } else { if (!guess.some(okay)) { guess[i] = v; draw(); } guess[i] = v; }
  last = [i, v]; spot = i; mark();
}
$('chart').addEventListener('pointerdown', (ev) => { if (shown || !ev.target.classList.contains('hole')) return; ev.preventDefault(); last = null; touch(ev); const move = (m) => touch(m), up = () => { removeEventListener('pointermove', move); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); }; addEventListener('pointermove', move); addEventListener('pointerup', up); addEventListener('pointercancel', up); });
$('chart').addEventListener('keydown', (ev) => {
  const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[ev.key]; if (!d || shown) return; ev.preventDefault();
  if (!guess.every(okay)) { guess = straight(now.flow, ...now.hole); spot = 0; draw(); }
  spot = Math.max(0, Math.min(guess.length - 1, spot + d[0])); guess[spot] = Math.max(now.top * 0.002, Math.min(now.top, guess[spot] + d[1] * now.top * 0.02)); mark();
  $('say').textContent = `${date(now.hole[0] + spot)}: ${amount(guess[spot])}`;
});

function start() {
  now = { ...PUZZLES[at] }; const [s, e] = now.hole; guess = Array(e - s).fill(null); shown = false; last = null; spot = 0;
  now.top = Math.max(...now.flow, ...now.ways.average, ...now.ways.neighbour) * 1.18;
  $('name').textContent = now.name; $('ask').textContent = `The gauge went quiet for ${e - s} days in ${date(s, { month: 'long', year: 'numeric' })}. Draw across the yellow part. The numbers up the side are cubic metres of water a second.`; $('say').textContent = ''; draw();
}
$('check').onclick = () => {
  shown = true; const [s, e] = now.hole, truth = now.flow.slice(s, e), you = off(guess, truth), line = off(now.ways.line, truth), near = off(now.ways.neighbour, truth); draw();
  const say = $('say'), bit = (c, t) => { const x = document.createElement('span'); x.className = c; x.textContent = t; return x; }, b = document.createElement('b'); b.textContent = you < Math.min(line, near) ? 'You beat them both!' : you < line ? 'You beat the straight line.' : you < near ? 'You beat the river next door.' : 'Hard, isn’t it?';
  say.replaceChildren(b, ' Your ', bit('you', 'red line'), ` was off by ${percent(you)} a day. The dotted `, bit('line', 'straight line'), ` was off by ${percent(line)}. Copying `, bit('near', now.next), `, ${now.km} km away, was off by ${percent(near)}. The thick `, bit('real', 'blue line'), ' is what the river did.');
};
$('next').onclick = () => { at = (at + 1) % PUZZLES.length; start(); };

const WAYS = [['neighbour', 'Copy a nearby river', '#1f9a4c'], ['line', 'Draw a straight line', '#f0740c'], ['hold', 'Repeat the last reading', '#7b3fb8'], ['average', 'Use the usual for that date', '#e0342b']];
function bars(days) {
  for (const b of $('lengths').children) b.setAttribute('aria-pressed', String(b.dataset.days === String(days)));
  $('bars').replaceChildren(...WAYS.map(([k, name, colour], i) => {
    const row = document.createElement('div'), label = document.createElement('span'), svg = document.createElementNS(NS, 'svg'), v = RESULTS.lengths[days][k], w = small() ? 420 : 800, end = Math.max(10, (v / 80) * (w - 70)); row.className = 'bar'; label.textContent = name;
    svg.setAttribute('viewBox', `0 0 ${w} 58`); svg.setAttribute('preserveAspectRatio', 'xMinYMid meet'); scribble(put(svg, 'g', { filter: 'url(#wax)' }), 6, end, () => 12, () => 46, colour, 9, 9, i + 2); put(svg, 'text', { x: end + 14, y: 39, 'font-size': 29 }, `${v < 10 ? v.toFixed(0) : Math.round(v)}% off`); row.append(label, svg); return row;
  }));
}
for (const d of Object.keys(RESULTS.lengths)) { const b = document.createElement('button'); b.type = 'button'; b.className = 'plain'; b.dataset.days = d; b.textContent = d === '1' ? '1 day' : `${d} days`; b.onclick = () => bars(d); $('lengths').append(b); }

function flood() {
  const svg = $('flood'), s = small(), w = s ? 560 : 1050, h = s ? 430 : 400, base = h - 74; svg.setAttribute('viewBox', `0 0 ${w} ${h}`); svg.replaceChildren(); const g = put(svg, 'g', { filter: 'url(#wax)' }), wide = w / 3;
  [['The real flood', 100, '#1f6fe0'], ['The river next door', RESULTS.peak.neighbour, '#1f9a4c'], ['A straight line', RESULTS.peak.line, '#f0740c']].forEach(([name, v, c], i) => {
    const x0 = i * wide + 14, x1 = (i + 1) * wide - 14, top = base - (v / 100) * (base - 78); scribble(g, x0, x1, (x) => top + Math.abs(Math.sin((x - x0) / 26)) * -16, () => base, c, 11, 11, i + 4);
    put(svg, 'text', { x: (x0 + x1) / 2, y: top - 34, 'text-anchor': 'middle', 'font-size': s ? 36 : 42, style: 'font-family:Daruma' }, `${v}%`);
    const words = s && name.length > 14 ? [name.slice(0, name.lastIndexOf(' ')), name.slice(name.lastIndexOf(' ') + 1)] : [name]; words.forEach((t, k) => put(svg, 'text', { x: (x0 + x1) / 2, y: base + 34 + k * 26, 'text-anchor': 'middle', 'font-size': 24 }, t));
  });
}

let fixed = null;
function fix() {
  const got = read($('mine').value), list = $('fixes'); list.replaceChildren(); fixed = null; const add = (t, how, c = '') => { const li = document.createElement('li'), b = document.createElement('b'); li.className = c; b.textContent = how; li.append(t, b); list.append(li); };
  if (!got || got.values.filter(okay).length < 3) add('I need a column with at least three numbers in it.', '');
  else { const r = repair(got.values, got.other); fixed = { ...got, ...r }; if (!r.notes.length) add('There are no holes between your readings.', ''); for (const n of r.notes) add(`${got.labels[n.from]}, ${n.days} ${n.days === 1 ? 'row' : 'rows'}: `, n.how, n.how === 'left empty' ? 'left' : ''); }
  $('save').disabled = !fixed;
}
$('mine').oninput = fix;
export const table = (f) => ['row,' + f.name + ',where it came from', ...f.values.map((v, i) => { const n = f.notes.find((x) => i >= x.from && i < x.from + x.days); return [f.labels[i], okay(v) ? Number(v.toPrecision(5)) : '', n ? n.how : 'reading'].map((c) => (/[",\n]/.test(c) ? `"${String(c).replaceAll('"', '""')}"` : c)).join(','); })].join('\r\n');
$('save').onclick = () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + table(fixed)], { type: 'text/csv' })); a.download = 'filled-in.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); };

let wide = small(); addEventListener('resize', () => { if (small() !== wide) { wide = small(); draw(); flood(); bars(14); } });
start(); bars(14); flood(); fix();
