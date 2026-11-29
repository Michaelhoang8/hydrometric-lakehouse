/* Read-only inspector. All displayed records come from a hash-verified Spark report. */
const $ = (id) => document.getElementById(id);
const number = new Intl.NumberFormat('en-CA');
const flow = (n) => n === null ? 'Missing' : new Intl.NumberFormat('en-CA', {maximumSignificantDigits: 6}).format(n);
const labels = {A:'Partial day', B:'Ice conditions', E:'Estimated', D:'Dry', S:'Sample collected'};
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
  $('station-count').textContent = `${stations.length} ${stations.length === 1 ? 'station' : 'stations'}`;
  const fragment = document.createDocumentFragment();
  stations.forEach((s) => {
    const node = text('button', '', 'station');
    node.classList.toggle('selected', s.STATION_NUMBER === state.selected);
    node.setAttribute('aria-pressed', String(s.STATION_NUMBER === state.selected));
    node.append(text('strong', titleCase(s.STATION_NAME)), text('span', `${s.STATION_NUMBER} · ${number.format(s.observed)} observed days`));
    node.addEventListener('click', () => selectStation(s.STATION_NUMBER).catch(showError));
    fragment.append(node);
  });
  if (!stations.length) fragment.append(text('p', 'No matching stations.', 'note'));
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
  $('station-meta').textContent = `${station.LATITUDE.toFixed(4)}° N · ${Math.abs(station.LONGITUDE).toFixed(4)}° W${station.DRAINAGE_AREA_GROSS === null ? '' : ` · Gross drainage area ${number.format(station.DRAINAGE_AREA_GROSS)} km²`}`;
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
  $('record-stats').replaceChildren(...[[number.format(observed),'observed days'], [number.format(missing),'null source slots'], [number.format(periodDays - records.length),'days without source month'], [number.format(flagged),'flagged slots']].map(([value,label]) => {const node = text('div',''); node.append(text('strong',value),text('span',label));return node;}));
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
      cell.title = `${y}-${String(m).padStart(2,'0')}: ${item ? `${item.observed} observed / ${days} calendar days; ${item.flagged} flagged slots` : 'No source monthly row'}`;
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
  for(let i=0;i<=4;i++) {const value=minimum+(maximum-minimum)*i/4;const level=y(value);svg.append(element('line',{x1:left,y1:level,x2:right,y2:level,stroke:'#e3ebee'}),element('text',{x:left-9,y:level+4,'text-anchor':'end'},new Intl.NumberFormat('en-CA',{maximumSignificantDigits:3}).format(value)));}
  const ticks = year === 'all' ? [2020,2021,2022,2023,2024].map((v)=>[Date.parse(`${v}-01-01T00:00:00Z`),String(v)]) : [1,4,7,10].map((v)=>[Date.parse(`${year}-${String(v).padStart(2,'0')}-01T00:00:00Z`),['Jan','Apr','Jul','Oct'][(v-1)/3]]);
  ticks.forEach(([timestamp,label])=>svg.append(element('text',{x:x(timestamp),y:height-7,'text-anchor':'start'},label)));
  let path='', previous=null;
  data.forEach(([day,value])=>{const timestamp=Date.parse(`${day}T00:00:00Z`);if(value===null){previous=null;return;}path+=`${previous!==null && timestamp-previous===86400000?'L':'M'}${x(timestamp).toFixed(2)},${y(value).toFixed(2)} `;previous=timestamp;});
  svg.append(element('path',{d:path,fill:'none',stroke:'#086b86','stroke-width':1.6,'stroke-linejoin':'round'}));
  if($('show-flags').checked)data.forEach(([day,value,symbol])=>{if(value!==null && symbol)svg.append(element('circle',{cx:x(Date.parse(`${day}T00:00:00Z`)),cy:y(value),r:1.7,fill:'#b36313',opacity:.65}));});
  const cursor=element('line',{x1:left,x2:left,y1:top,y2:bottom,stroke:'#102d3b','stroke-dasharray':'3 3',visibility:'hidden'});svg.append(cursor);
  const lookup = new Map(data.map((r)=>[r[0],r]));
  const hit=element('rect',{x:left,y:top,width:right-left,height:bottom-top,fill:'transparent'});
  hit.addEventListener('pointermove',(event)=>{const position=(event.clientX-svg.getBoundingClientRect().left)/svg.getBoundingClientRect().width*width;const timestamp=first+Math.round((position-left)/(right-left)*(last-first)/86400000)*86400000;const day=new Date(Math.max(first,Math.min(last,timestamp))).toISOString().slice(0,10);const record=lookup.get(day);cursor.setAttribute('x1',x(Date.parse(day)));cursor.setAttribute('x2',x(Date.parse(day)));cursor.setAttribute('visibility','visible');$('chart-reading').textContent=`${day} · ${!record?'No source monthly row':record[1]===null?'Missing flow':`${flow(record[1])} m³/s`}${record&&record[2]?` · ${record[2]} — ${labels[record[2]]||record[2]}`:''}`;});
  svg.append(hit);host.replaceChildren(svg);
  host.setAttribute('aria-label',`${state.selected}: ${values.length} observed flow values during ${year === 'all'?'2020–2024':year}; missing calendar dates break the line. See monthly values for a tabular alternative.`);
  $('chart-reading').textContent=values.length?'Move across the chart to inspect a date.':'No observed flow values in this period.';
}

function renderEvidence(run) {
  $('check-summary').textContent=`${run.checks.filter((c)=>c.passed).length} executed checks passed`;
  const total=run.counts.daily_rows;
  let cumulative=0;
  $('batch-timeline').replaceChildren(...run.batches.map((batch)=>{cumulative=batch.total_daily_rows||cumulative;const node=text('div','','batch');const bar=text('span','','bar');const fill=text('i','');fill.style.width=`${cumulative/total*100}%`;bar.append(fill);node.append(text('span',batch.batch_id),bar,text('small',number.format(cumulative)));node.title=`${batch.status}; snapshot ${batch.snapshot_id}`;return node;}));
  $('checks').replaceChildren(...run.checks.map((check)=>{const node=text('div','','check');node.append(text('b',check.passed?'PASS':'FAIL'),text('span',check.name));return node;}));
  const before=run.compaction.before.reduce((s,r)=>s+r.files,0),after=run.compaction.after.reduce((s,r)=>s+r.files,0);
  $('maintenance').innerHTML=`<div class="maintenance-content"><div><p class="file-counts">${before}<small>files before</small>${after}<small>after</small></p><p>2020 monthly batches were compacted into fewer files. All ${number.format(total)} final station-day rows, values, nulls and source hashes match the independent Python expansion.</p></div><div><p><strong>${run.pruning.planned_files} of ${run.pruning.all_current_files} files</strong> planned for the station/year predicate.</p><p>Iceberg metadata planning only; this is not a measurement of bytes read or query speed. New 2023–2024 writes use an additional station bucket; earlier files remain readable.</p></div></div>`;
  const correction=run.checks.find((r)=>r.name.startsWith('controlled correction'));
  $('correction').replaceChildren(text('p',`${correction.station_id} · ${correction.date}`));
  const values=text('div','','correction-values');[['Source',correction.authentic_value],['Test fixture',correction.fixture_value],['After rollback',correction.authentic_value]].forEach(([label,value])=>{const node=text('div','');node.append(text('span',label),text('strong',`${flow(value)} m³/s`));values.append(node);});$('correction').append(values);
  $('snapshot-json').textContent=JSON.stringify(run.snapshots,null,2);
  $('source-counts').replaceChildren(...[[run.station_count,'stations'],[run.monthly_source_rows,'original monthly rows'],[run.counts.observed,'observed daily values'],[run.counts.missing,'null daily slots']].map(([value,label])=>{const node=text('div','');node.append(text('strong',number.format(value)),text('span',label));return node;}));
  $('run-meta').textContent=`Actual local run: ${run.completed_at_utc.slice(0,10)} · ${run.cpu_limit} CPUs · ${run.driver_heap} driver heap · no network during execution.`;
  $('fingerprint').textContent=`Canonical daily-row SHA-256\n${run.counts.row_sha256}\n\nSource-manifest SHA-256\n${run.source_manifest_sha256}\n\nRun ${run.run_id}`;
}

function showError(error){$('error').hidden=false;$('error').textContent=error.message;}
$('station-search').addEventListener('input',stationList);$('gaps-only').addEventListener('change',stationList);$('year').addEventListener('change',renderStation);$('show-flags').addEventListener('change',drawChart);
let resizeTimer;window.addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(()=>{if(state.series.length)drawChart();},120);});
Promise.all([fetchJSON('/api/stations.json'),fetchJSON('/api/monthly.json'),fetchJSON('/api/run.json')]).then(async([stations,monthly,run])=>{state.monthly=monthly;const observed=new Map();monthly.forEach((r)=>observed.set(r.station_id,(observed.get(r.station_id)||0)+r.observed));state.stations=stations.map((s)=>({...s,observed:observed.get(s.STATION_NUMBER)||0}));renderEvidence(run);await selectStation(stations.some((s)=>s.STATION_NUMBER==='05BH004')?'05BH004':stations[0].STATION_NUMBER);}).catch(showError);
