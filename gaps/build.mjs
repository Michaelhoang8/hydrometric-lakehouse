// Packs the page, the rivers and the lettering into one file: node gaps/build.mjs
import { readFileSync, writeFileSync } from 'node:fs';

const here = (p) => new URL(p, import.meta.url), text = (p) => readFileSync(here(p), 'utf8').replaceAll('\r\n', '\n');
const font = (n) => readFileSync(here(`fonts/${n}.woff2`)).toString('base64');

/** Two real rivers with two holes made in one of them, to try the fixer on. */
export function sample(puzzle) {
  const start = Date.parse(puzzle.first), gone = new Set([9, 10, 11, ...Array.from({ length: 10 }, (_, i) => 30 + i)]);
  return ['date,Elbow River,Sheep River', ...puzzle.flow.map((v, i) => `${new Date(start + i * 864e5).toISOString().slice(0, 10)},${gone.has(i) ? '' : v},${puzzle.nextFlow[i] ?? ''}`)].join('\n');
}

export function page() {
  const r = JSON.parse(text('results.json')), p = JSON.parse(text('puzzles.json')), n = Math.round;
  const put = {
    TITLE: font('title'), TEXT: font('text'), CODE: (text('fill.js') + text('page/page.js')).replaceAll('export ', ''), RESULTS: JSON.stringify(r), PUZZLES: JSON.stringify(p), SAMPLE: sample(p.find((x) => x.name.startsWith('Elbow'))),
    STATIONS: r.stations, AVERAGE: n(r.lengths[14].average), LINEWEEK: n(r.lengths[7].line), LINEMONTH: n(r.lengths[30].line), NEARMONTH: n(r.lengths[30].neighbour), PEAKLINE: r.peak.line, PEAKNEAR: r.peak.neighbour, YEARS: r.peak.years, HOLES: r.real.holes, LONGEST: r.real.longest, TESTS: Object.values(r.lengths).reduce((a, x) => a + x.tests, 0).toLocaleString('en-CA'),
  };
  return text('page/source.html').replace(/@@([A-Z]+)@@/g, (_, k) => { if (!(k in put)) throw new Error(k); return put[k]; });
}

if (process.argv[1]?.endsWith('build.mjs')) writeFileSync(here('index.html'), page());
