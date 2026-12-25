const $ = (id) => document.getElementById(id),
  calm = matchMedia("(prefers-reduced-motion: reduce)").matches,
  num = (v) => (v >= 1000 ? Math.round(v).toLocaleString("en-CA") : v >= 100 ? Math.round(v) : v.toFixed(0)),
  round2 = (v) => +v.toPrecision(2),
  INK = "#14181b",
  MUD = "#7b5836",
  RED = "#c81e1e";

/* ---------- the big gauge ---------- */
let river, at, timer;
const step = () => river.steps[at],
  first = () => river.peaks.length - river.steps.length;
let line = null; // where the red line is drawn, so it can glide to its new place
function draw(k = 1, from = null) {
  const c = $("chart"),
    w = c.clientWidth,
    small = w < 640,
    h = small ? 380 : 500,
    d = Math.min(2, devicePixelRatio || 1);
  c.width = w * d;
  c.height = h * d;
  c.style.height = h + "px";
  const g = c.getContext("2d");
  g.scale(d, d);
  const left = small ? 84 : 112,
    base = h - 30,
    top = Math.max(...river.peaks.map((p) => p[1]), ...river.steps.map((s) => s[6])) * 1.06,
    Y = (v) => base - (v / top) * (base - 8),
    n = river.peaks.length,
    slot = (w - left) / n,
    seen = first() + at + 1,
    target = [step()[4], step()[5], step()[6]],
    now = from ? target.map((v, i) => from[i] + (v - from[i]) * k) : target;
  // enamel board: ten bars to each number, the way gauges are painted on bridge piers
  const jump = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000].find((s) => top / s <= 8),
    tick = jump / 10;
  g.fillStyle = "#fff";
  g.fillRect(0, 0, left - 10, base);
  g.fillStyle = INK;
  for (let i = 0; i * tick < top; i++) {
    const y = Y(i * tick),
      tall = Y(i * tick) - Y((i + 1) * tick);
    if (i % 2 === 0) g.fillRect(left - 10 - (i % 10 === 0 ? 24 : 15), y - tall, i % 10 === 0 ? 24 : 15, tall);
  }
  g.font = `800 ${small ? 14 : 19}px Gauge`;
  g.textAlign = "right";
  for (let v = jump; Y(v) > 14; v += jump) g.fillText(v.toLocaleString("en-CA"), left - 38, Y(v) + 6);
  g.fillRect(left - 10, 0, 3, base);
  g.fillStyle = "rgba(200,30,30,.15)";
  g.fillRect(left - 7, Y(now[2]), w - left + 7, Y(now[1]) - Y(now[2]));
  river.peaks.forEach(([y, v], i) => {
    if (i >= seen) return;
    const grow = i === seen - 1 && from ? k : 1;
    g.fillStyle = v > step()[4] || y === river.worst ? "#4a321c" : MUD;
    g.fillRect(left + i * slot, Y(v * grow), Math.max(1, slot - (small ? 0.6 : 1.8)), base - Y(v * grow));
  });
  g.fillStyle = RED;
  g.fillRect(left - 7, Y(now[0]) - 2.5, w - left + 7, 5);
  g.fillStyle = INK;
  g.fillRect(left - 7, base, w, 3);
  g.textAlign = "center";
  g.font = "600 14px Plain";
  river.peaks.forEach(([y], i) => y % (small ? 40 : 20) === 0 && g.fillText(y, left + (i + 0.5) * slot, h - 7));
  line = now;
  const year = step()[0];
  c.setAttribute("aria-label", `Yearly peak flows of the ${river.name} up to ${year}. The 100-year flood is estimated at ${num(target[0])} cubic metres a second.`);
}
function talk() {
  const s = step(),
    [year, , , , flood, low, high] = s,
    peak = river.peaks[first() + at][1],
    before = at ? river.steps[at - 1][4] : flood,
    change = Math.round((flood / before - 1) * 100);
  $("yr").textContent = year;
  $("now").innerHTML = `${num(flood)} <small>m³/s</small>`;
  let t = `From ${first() + at + 1} years of records, the 100-year flood is ${num(flood)} cubic metres a second. It could easily be anywhere from ${num(low)} to ${num(high)}.`;
  if (year === river.worst) {
    const [was, is] = river.odds,
      say = (o) => (o ? `once in ${round2(1 / o).toLocaleString("en-CA")} years` : "impossible");
    t = `The river reached ${num(peak)}. The day before, the records made that look like ${was ? `something that happens ${say(was)}` : "something that could never happen"}. With this one year added, it’s ${say(is)}, and the 100-year line ${change > 0 ? `jumps ${change}%` : "barely moves"}.`;
  } else if (Math.abs(change) >= 3) t += ` This year moved it ${change > 0 ? "up" : "down"} ${Math.abs(change)}%.`;
  $("talk").textContent = t;
  $("when").value = at;
  $("when").setAttribute("aria-valuetext", String(year));
  $("next").disabled = $("last").disabled = at === river.steps.length - 1;
}
function go(to, glide = true) {
  cancelAnimationFrame(timer);
  const from = line;
  at = to;
  talk();
  if (calm || !glide || !from) return draw();
  const began = performance.now(),
    frame = (t) => {
      const k = Math.min(1, Math.max(0, (t - began) / 700));
      draw(1 - (1 - k) ** 3, from);
      if (k < 1) timer = requestAnimationFrame(frame);
    };
  timer = requestAnimationFrame(frame);
}
function choose(code) {
  river = D.rivers.find((r) => r.code === code);
  line = null;
  $("when").min = 0;
  $("when").max = river.steps.length - 1;
  // start the year before the biggest flood, if there's enough record behind it
  const i = river.steps.findIndex((s) => s[0] >= river.worst);
  go(Math.max(0, i - 1), false);
}
$("river").innerHTML = D.rivers.map((r) => `<option value="${r.code}">${r.name}</option>`).join("");
$("river").onchange = (e) => choose(e.target.value);
$("next").onclick = () => go(Math.min(river.steps.length - 1, at + 1));
$("last").onclick = () => go(river.steps.length - 1);
$("when").oninput = (e) => go(+e.target.value, false);

/* ---------- the street ---------- */
let odds = 100;
const order = Array.from({ length: 100 }, (_, i) => i).sort((a, b) => ((a * 7919) % 101) - ((b * 7919) % 101)),
  WALLS = ["#ffffff", "#e8dfce", "#d9e2e4", "#f1e6d6"];
$("lines").innerHTML = [20, 50, 100, 200].map((v) => `<button data-v="${v}" aria-pressed="${v === odds}">1 in ${v}</button>`).join("");
$("lines").onclick = (e) => {
  if (!e.target.dataset.v) return;
  odds = +e.target.dataset.v;
  for (const b of $("lines").children) b.setAttribute("aria-pressed", b === e.target);
  street();
};
const house = (i, wet) =>
  `<svg viewBox="0 0 40 40"><path d="M3 19L20 5l17 14v21H3z" fill="${WALLS[i % 4]}" stroke="${INK}" stroke-width="2"/><path d="M1 20L20 4l19 16" fill="none" stroke="${INK}" stroke-width="4"/><path d="M16 27h8v13h-8zM7 24h6v6H7zM27 24h6v6h-6z" fill="${INK}"/>${wet ? `<path d="M0 25q5-3 10 0t10 0 10 0 10 0v15H0z" fill="${MUD}"/>` : ""}</svg>`;
function street() {
  const n = +$("stay").value,
    share = 1 - (1 - 1 / odds) ** n,
    wet = Math.round(100 * share),
    hit = new Set(order.slice(0, wet));
  $("stayed").textContent = n === 1 ? "1 year" : `${n} years`;
  $("street").innerHTML = Array.from({ length: 100 }, (_, i) => house(i, hit.has(i))).join("");
  $("wet").innerHTML = `${wet} <small>in 100</small>`;
  $("street-talk").textContent = `Staying ${n === 1 ? "one year" : `${n} years`} at a 1-in-${odds} line puts the chance of at least one flood at ${wet < 1 ? "under 1" : wet}%. ${n >= odds ? `Even after ${n} years it isn’t certain.` : n === 30 && odds === 100 ? "That’s about the length of a mortgage." : ""}`;
}
$("stay").oninput = street;

/* ---------- the test ---------- */
{
  const c = D.checks,
    most = 48;
  $("trust").textContent = `Stand in every year after the first 30, use only the past, and see whether that year beat the line. Across these six rivers that’s ${c[10].tries} tries. The black marks show how many times it should happen if the line is right.`;
  $("tally").innerHTML = [10, 20, 50]
    .map((t) => {
      const want = c[t].tries / t;
      return `<div><b>The 1-in-${t} line was beaten ${c[t].beaten} times. Expected: ${Math.round(want)}.</b><div class="run"><i style="width:${(100 * c[t].beaten) / most}%"></i><u style="left:${(100 * want) / most}%"></u></div></div>`;
    })
    .join("");
  $("verdict").textContent = "On average the lines held up, and common floods came a little less often than predicted. The trouble is the single river and the single year: these rivers share weather, so the same storm can break several lines at once. In 2013 it did.";
}

/* ---------- the staff down the side ---------- */
function staff() {
  const H = innerHeight,
    unit = 150;
  let s = "";
  for (let i = 0; i * unit < H + unit; i++) {
    const y = H - i * unit;
    for (let j = 0; j < 10; j += 2) s += `<rect x="${j === 0 ? 48 : 66}" y="${y - (j + 1) * 15}" width="${j === 0 ? 56 : 38}" height="15"/>`;
    s += `<rect x="66" y="${y - 75}" width="9" height="75"/><text x="8" y="${y - 6}" font-family="Gauge" font-weight="800" font-size="40">${i}</text>`;
  }
  $("marks").innerHTML = s;
  const rise = () => ($("level").style.height = `${5 + 88 * Math.min(1, scrollY / Math.max(1, document.body.scrollHeight - H))}%`);
  onscroll = rise;
  rise();
}
document.fonts.ready.then(() => {
  choose("05BH004");
  street();
  staff();
});
let wide = innerWidth;
addEventListener("resize", () => {
  staff();
  if (innerWidth !== wide) (wide = innerWidth), draw();
});
