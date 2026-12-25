import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { holes, neighbour, off, read, repair, straight } from './fill.js';
import { load, puzzles, study } from './measure.mjs';
import { page } from './build.mjs';

const text = (p) => readFileSync(new URL(p, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const river = Array.from({ length: 120 }, (_, i) => 50 + 30 * Math.sin(i / 9) + (i % 7));

test('holes at either end are not holes', () => assert.deepEqual(holes([null, 1, null, null, 2, null]), [[2, 4]]));

test('a straight line joins both ends', () => assert.deepEqual(straight([2, null, null, null, 10], 1, 4), [4, 6, 8]));

test('a neighbour that moves the same way gives the hole back almost exactly', () => {
  const mine = river.map((v) => 3 * v ** 1.4), torn = mine.map((v, i) => (i >= 50 && i < 64 ? null : v)), got = neighbour(torn, river, 50, 64);
  assert.ok(got.match > 0.999);
  assert.ok(off(got.values, mine.slice(50, 64)) < 1e-9);
});

test('a neighbour that moves on its own is refused', () => {
  const torn = river.map((v, i) => (i >= 50 && i < 64 ? null : v));
  assert.equal(neighbour(torn, river.map((_, i) => 20 + ((i * 7919) % 31)), 50, 64), null);
  assert.equal(neighbour(torn, river.map((v, i) => (i === 55 ? null : v)), 50, 64), null);
});

test('long holes stay empty without help, and every fill is noted', () => {
  const torn = river.map((v, i) => ((i >= 20 && i < 22) || (i >= 50 && i < 64) ? null : v));
  const alone = repair(torn), helped = repair(torn, river);
  assert.deepEqual(alone.notes.map((n) => n.how), ['straight line', 'left empty']);
  assert.deepEqual(helped.notes.map((n) => n.how), ['straight line', 'copied the neighbour']);
  assert.equal(alone.values[55], null);
  torn.forEach((v, i) => { if (v !== null) assert.equal(helped.values[i], v); });
});

test('numbers below zero work too', () => {
  const cold = river.map((v) => v - 60), torn = cold.map((v, i) => (i >= 50 && i < 60 ? null : v));
  assert.ok(neighbour(torn, cold, 50, 60).values.every((v, i) => Math.abs(v - cold[50 + i]) < 1e-9));
});

test('pasted rows are read with or without a heading', () => {
  const a = read('day,mine,theirs\n1 May,3,4\n2 May,,5\n3 May,5,6');
  assert.deepEqual([a.labels, a.values, a.other, a.name], [['1 May', '2 May', '3 May'], [3, null, 5], [4, 5, 6], 'mine']);
  assert.deepEqual(read('3\n\n5').values, [3, null, 5]);
  assert.equal(read('hello'), null);
});

test('the study and the rivers come out the same again', () => {
  const stations = load();
  assert.deepEqual(study(stations), JSON.parse(text('results.json')));
  assert.deepEqual(JSON.parse(JSON.stringify(puzzles(stations))), JSON.parse(text('puzzles.json')));
});

test('what the page says about the results is true', () => {
  const { lengths, peak } = JSON.parse(text('results.json'));
  for (const r of Object.values(lengths)) assert.ok(r.average > Math.max(r.line, r.neighbour, r.hold));
  for (const d of [1, 3]) assert.ok(lengths[d].line < lengths[d].neighbour);
  for (const d of [14, 30, 60]) assert.ok(lengths[d].neighbour < lengths[d].line);
  assert.ok(peak.neighbour > peak.line);
});

test('the committed page is current', () => assert.equal(text('index.html'), page()));
