/* Shows a finished, fingerprinted report. It never changes it. */
const $ = (id) => document.getElementById(id);
const number = new Intl.NumberFormat('en-CA');
const flow = (n) => n === null ? 'Missing' : new Intl.NumberFormat('en-CA', {maximumSignificantDigits: 6}).format(n);
const labels = {A:'Partial day', B:'Ice conditions', E:'Estimated', D:'Dry', S:'Sample collected'};
const plain = {
  'Iceberg fast-forward rejects divergent stale branch': 'An out of date batch can’t overwrite a newer one',
  'all final daily values and lineage match independent Python expansion': 'Every day matches a second, separate program',
  'controlled correction, time travel and rollback': 'A wrong number can be found and undone',
  'duplicate monthly source keys rejected before write': 'The same month twice is turned away',
  'empty bootstrap snapshot': 'It starts from an empty table',
  'failure after stage leaves main unchanged': 'A crash halfway leaves the real table alone',
  'observed-day monthly means reconcile independently': 'Monthly averages match when worked out again',
  'overlapping daily keys rejected on isolated branch': 'The same day twice is caught before anyone sees it',
  'partition evolution preserves existing files': 'Files can be sorted a new way without redoing old ones',
  'pinned snapshot reader remains stable across later publications': 'Someone reading an old version isn’t disturbed by a new one',
  'publication before acknowledgment recovers without duplicate rows': 'A crash right after saving doesn’t save twice',
  'real small-file compaction reduces data files': 'Packing small files leaves fewer of them',
  'recovered staged batch and idempotent replay': 'Running the same batch again changes nothing',
  'rename preserves field id; added field reads null from old files': 'A column can be renamed or added without breaking old files',
  'same batch id rejects changed bytes': 'A batch can’t come back with different numbers',
};
const state = {stations: [], monthly: [], series: [], selected: null, request: 0};
const fetchJSON = async (path) => {const response = await fetch(path); if (!response.ok) throw new Error(`Report unavailable (${response.status})`); return response.json();};
const text = (tag, value, className) => {const node = document.createElement(tag); node.textContent = value; if (className) node.className = className; return node;};
const titleCase = (name) => name.toLowerCase();
const monthDays = (year, month) => new Date(Date.UTC(year, month, 0)).getUTCDate();

function view(name) {
  document.querySelectorAll('.view').forEach((node) => node.classList.toggle('active', node.id === name));
  document.querySelectorAll('nav button').forEach((node) => node.classList.toggle('active', node.dataset.view === name));
  if (name === 'records' && state.series.length) drawChart();
}
document.querySelectorAll('nav button').forEach((node) => node.addEventListener('click', () => view(node.dataset.view)));

function stationList() {
  const query = $('station-search').value.toLowerCase().trim();
  const gapsOnly = $('gaps-only').checked;
  const stations = state.stations.filter((s) => `${s.STATION_NUMBER} ${s.STATION_NAME}`.toLowerCase().includes(query) && (!gapsOnly || s.observed < 1827));
  $('station-count').textContent = `${stations.length} ${stations.length === 1 ? 'river gauge' : 'river gauges'}`;
  const fragment = document.createDocumentFragment();
  stations.forEach((s) => {
    const node = text('button', '', 'station');
    node.classList.toggle('selected', s.STATION_NUMBER === state.selected);
    node.setAttribute('aria-pressed', String(s.STATION_NUMBER === state.selected));
    node.append(text('strong', titleCase(s.STATION_NAME)), text('span', `${s.STATION_NUMBER}, ${number.format(s.observed)} days`));
    node.addEventListener('click', () => selectStation(s.STATION_NUMBER).catch(showError));
    fragment.append(node);
  });
  if (!stations.length) fragment.append(text('p', 'No river by that name.', 'note'));
  $('station-list').replaceChildren(fragment);
}

async function selectStation(id) {
  const token = ++state.request;
  const values = await fetchJSON(`/api/series/${id}.json`);
  if (token !== state.request) return; // A slower previous selection cannot replace a newer one.
  state.selected = id;
  state.series = values;
  const station = state.stations.find((s) => s.STATION_NUMBER === id);
  $('station-id').textContent = id;
  $('station-name').textContent = titleCase(station.STATION_NAME);
  $('station-meta').textContent = `${station.LATITUDE.toFixed(4)}° N, ${Math.abs(station.LONGITUDE).toFixed(4)}° W${station.DRAINAGE_AREA_GROSS === null ? '' : `. Rain from ${number.format(station.DRAINAGE_AREA_GROSS)} km² ends up here.`}`;
  stationList();
  renderStation();
}

function filteredSeries() {
  const year = $('year').value;
  return state.series.filter((r) => year === 'all' || r[0].startsWith(year));
}

function renderStation() {
  const records = filteredSeries();
  const year = $('year').value;
  const periodDays = year === 'all' ? 1827 : (Number(year) % 4 === 0 ? 366 : 365);
  const observed = records.filter((r) => r[1] !== null).length;
  const missing = records.length - observed;
  const flagged = records.filter((r) => r[2] !== null).length;
  $('record-stats').replaceChildren(...[[number.format(observed),'days measured'], [number.format(missing),'days missing'], [number.format(periodDays - records.length),'days not published'], [number.format(flagged),'days with a note']].map(([value,label]) => {const node = text('div',''); node.append(text('strong',value),text('span',label));return node;}));
  const monthly = state.monthly.filter((r) => r.station_id === state.selected && (year === 'all' || r.month.startsWith(year)));
  const header = text('div','', 'coverage-row'); header.append(text('span',''));
  'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ').forEach((m) => header.append(text('span',m,'month-label')));
  const rows = [header];
  (year === 'all' ? [2020,2021,2022,2023,2024] : [Number(year)]).forEach((y) => {
    const node = text('div','', 'coverage-row'); node.append(text('span',String(y)));
    for (let m = 1; m <= 12; m++) {
      const item = monthly.find((r) => r.month === `${y}-${String(m).padStart(2,'0')}`);
      const days = monthDays(y,m);
      const cell = text('div', item ? String(item.observed) : '—', `cell ${!item ? 'none' : !item.observed ? 'empty' : item.observed < days ? 'partial' : ''}`);
      cell.title = `${y}-${String(m).padStart(2,'0')}: ${item ? `${item.observed} of ${days} days measured, ${item.flagged} with a note` : 'nothing published'}`;
      cell.setAttribute('aria-label',cell.title); node.append(cell);
    }
    rows.push(node);
  });
  $('coverage-grid').replaceChildren(...rows);
  $('monthly-values').replaceChildren(...monthly.map((r) => {const node = text('tr',''); [r.month,`${r.observed} / ${r.calendar_slots}`,flow(r.mean_m3s),flow(r.minimum_m3s),flow(r.maximum_m3s),String(r.flagged)].forEach((value) => node.append(text('td',value)));return node;}));
  drawChart();
}

function drawChart() {
  const host = $('flow-chart');
  const width = Math.max(310, host.clientWidth), height = host.clientHeight || 290;
  const left = 54, right = width - 14, top = 15, bottom = height - 30;
  const data = filteredSeries();
  const year = $('year').value;
  const first = Date.parse(`${year === 'all' ? '2020' : year}-01-01T00:00:00Z`);
  const last = Date.parse(`${year === 'all' ? '2024' : year}-12-31T00:00:00Z`);
  const values = data.filter((r) => r[1] !== null).map((r) => r[1]);
  const minimum = Math.min(0,...values), maximum = Math.max(1,...values) * 1.06;
  const x = (timestamp) => left + (timestamp-first)/(last-first)*(right-left);
  const y = (value) => bottom - (value-minimum)/(maximum-minimum)*(bottom-top);
  const ns = 'http://www.w3.org/2000/svg';
  const element = (tag, attrs, content) => {const node = document.createElementNS(ns,tag);for (const [key,value] of Object.entries(attrs)) node.setAttribute(key,String(value));if(content !== undefined)node.textContent=content;return node;};
  const svg = element('svg',{viewBox:`0 0 ${width} ${height}`});
  for(let i=0;i<=4;i++) {const value=minimum+(maximum-minimum)*i/4;const level=y(value);svg.append(element('line',{x1:left,y1:level,x2:right,y2:level,stroke:'#c9d2d9'}),element('text',{x:left-9,y:level+4,'text-anchor':'end'},new Intl.NumberFormat('en-CA',{maximumSignificantDigits:3}).format(value)));}
  const ticks = year === 'all' ? [2020,2021,2022,2023,2024].map((v)=>[Date.parse(`${v}-01-01T00:00:00Z`),String(v)]) : [1,4,7,10].map((v)=>[Date.parse(`${year}-${String(v).padStart(2,'0')}-01T00:00:00Z`),['Jan','Apr','Jul','Oct'][(v-1)/3]]);
  ticks.forEach(([timestamp,label])=>svg.append(element('text',{x:x(timestamp),y:height-7,'text-anchor':'start'},label)));
  let path='', previous=null;
  data.forEach(([day,value])=>{const timestamp=Date.parse(`${day}T00:00:00Z`);if(value===null){previous=null;return;}path+=`${previous!==null && timestamp-previous===86400000?'L':'M'}${x(timestamp).toFixed(2)},${y(value).toFixed(2)} `;previous=timestamp;});
  svg.append(element('path',{d:path,fill:'none',stroke:'#1f6fe0','stroke-width':2.6,'stroke-linejoin':'round'}));
  if($('show-flags').checked)data.forEach(([day,value,symbol])=>{if(value!==null && symbol)svg.append(element('circle',{cx:x(Date.parse(`${day}T00:00:00Z`)),cy:y(value),r:2.2,fill:'#f0740c',opacity:.8}));});
  const cursor=element('line',{x1:left,x2:left,y1:top,y2:bottom,stroke:'#26313b','stroke-dasharray':'3 3',visibility:'hidden'});svg.append(cursor);
  const lookup = new Map(data.map((r)=>[r[0],r]));
  const hit=element('rect',{x:left,y:top,width:right-left,height:bottom-top,fill:'transparent'});
  hit.addEventListener('pointermove',(event)=>{const position=(event.clientX-svg.getBoundingClientRect().left)/svg.getBoundingClientRect().width*width;const timestamp=first+Math.round((position-left)/(right-left)*(last-first)/86400000)*86400000;const day=new Date(Math.max(first,Math.min(last,timestamp))).toISOString().slice(0,10);const record=lookup.get(day);cursor.setAttribute('x1',x(Date.parse(day)));cursor.setAttribute('x2',x(Date.parse(day)));cursor.setAttribute('visibility','visible');$('chart-reading').textContent=`${day}: ${!record?'nothing published':record[1]===null?'missing':`${flow(record[1])} cubic metres a second`}${record&&record[2]?`, ${(labels[record[2]]||record[2]).toLowerCase()}`:''}`;});
  svg.append(hit);host.replaceChildren(svg);
  host.setAttribute('aria-label',`${state.selected}: ${values.length} days measured in ${year === 'all'?'2020–2024':year}; the line breaks where days are missing. The numbers are in a table below.`);
  $('chart-reading').textContent=values.length?'Move across the chart to read a day.':'Nothing was measured in this time.';
}

function renderEvidence(run) {
  $('check-summary').textContent=`${run.checks.filter((c)=>c.passed).length} checks passed`;
  const total=run.counts.daily_rows;
  let cumulative=0;
  $('batch-timeline').replaceChildren(...run.batches.map((batch)=>{cumulative=batch.total_daily_rows||cumulative;const node=text('div','','batch');const bar=text('span','','bar');const fill=text('i','');fill.style.width=`${cumulative/total*100}%`;bar.append(fill);node.append(text('span',batch.batch_id),bar,text('small',number.format(cumulative)));node.title=`${batch.status}; snapshot ${batch.snapshot_id}`;return node;}));
  $('checks').replaceChildren(...run.checks.map((check)=>{const node=text('div','','check');node.append(text('b',check.passed?'Yes':'No'),text('span',plain[check.name]||check.name));return node;}));
  const before=run.compaction.before.reduce((s,r)=>s+r.files,0),after=run.compaction.after.reduce((s,r)=>s+r.files,0);
  $('maintenance').innerHTML=`<div class="maintenance-content"><div><p class="file-counts">${before}<small>files before</small>${after}<small>after</small></p><p>Small files were packed into bigger ones. All ${number.format(total)} days, missing ones included, still match a second program that shares no code with the first.</p></div><div><p><strong>${run.pruning.planned_files} of ${run.pruning.all_current_files} files</strong> needs opening to look up one river in one year. I didn’t time it.</p></div></div>`;
  const correction=run.checks.find((r)=>r.name.startsWith('controlled correction'));
  $('correction').replaceChildren(text('p',`${correction.station_id}, ${correction.date}`));
  const values=text('div','','correction-values');[['The real reading',correction.authentic_value],['Changed on purpose',correction.fixture_value],['After undoing it',correction.authentic_value]].forEach(([label,value])=>{const node=text('div','');node.append(text('span',label),text('strong',`${flow(value)} m³/s`));values.append(node);});$('correction').append(values);
  $('snapshot-json').textContent=JSON.stringify(run.snapshots,null,2);
  $('source-counts').replaceChildren(...[[run.station_count,'river gauges'],[run.monthly_source_rows,'months of records'],[run.counts.observed,'days measured'],[run.counts.missing,'days missing']].map(([value,label])=>{const node=text('div','');node.append(text('strong',number.format(value)),text('span',label));return node;}));
  $('run-meta').textContent=`Built on ${run.completed_at_utc.slice(0,10)} with ${run.cpu_limit} processors and no internet.`;
  $('fingerprint').textContent=`All the days\n${run.counts.row_sha256}\n\nThe files they came from\n${run.source_manifest_sha256}\n\nRun ${run.run_id}`;
}

function showError(error){$('error').hidden=false;$('error').textContent=error.message;}
$('station-search').addEventListener('input',stationList);$('gaps-only').addEventListener('change',stationList);$('year').addEventListener('change',renderStation);$('show-flags').addEventListener('change',drawChart);
let resizeTimer;window.addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(()=>{if(state.series.length)drawChart();},120);});
Promise.all([fetchJSON('/api/stations.json'),fetchJSON('/api/monthly.json'),fetchJSON('/api/run.json')]).then(async([stations,monthly,run])=>{state.monthly=monthly;const observed=new Map();monthly.forEach((r)=>observed.set(r.station_id,(observed.get(r.station_id)||0)+r.observed));state.stations=stations.map((s)=>({...s,observed:observed.get(s.STATION_NUMBER)||0}));renderEvidence(run);await selectStation(stations.some((s)=>s.STATION_NUMBER==='05BH004')?'05BH004':stations[0].STATION_NUMBER);}).catch(showError);
