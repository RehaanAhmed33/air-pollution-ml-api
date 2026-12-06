/* AirSense India · vanilla JavaScript front end.
   Data flow: browser -> FastAPI (/api/*) -> existing Python services / MySQL.
   Every number is labelled with its source; unavailable data is shown as such. */

const DEFAULT_LOCATION = { label: 'Hyderabad, Telangana, India (city reference point)', latitude: 17.385, longitude: 78.4867, type: 'city_reference' };
// Match the server's India-only operating window. This is a bounding box,
// NOT a certified political boundary; the 50 km ML rule is a separate check.
function insideIndiaBounds(latitude, longitude) {
  const lat = Number(latitude), lon = Number(longitude);
  return Number.isFinite(lat) && Number.isFinite(lon)
    && lat >= 6 && lat <= 37.5 && lon >= 68 && lon <= 97.5;
}
const INDIA_COORD_ERROR = 'Choose a location within the supported Indian geographic window (6–37.5°N, 68–97.5°E).';
function restoreIndiaLocation() {
  const saved = loadJSON('airsense.location', DEFAULT_LOCATION);
  return insideIndiaBounds(saved.latitude, saved.longitude) ? saved : DEFAULT_LOCATION;
}
const UNIT = 'µg/m³';
const PUBLIC_DEMO = true; // Public, read-only Render edition. Local V5.3 is unchanged.
const OVERVIEW_POLLUTANTS = ['PM2.5', 'PM10', 'NO₂', 'SO₂', 'O₃', 'CO', 'Dust'];
const ALL_POLLUTANTS = ['PM2.5', 'PM10', 'NO₂', 'SO₂', 'O₃', 'CO', 'Dust'];
const POLLUTANT_COLORS = { 'PM2.5': '#0D9488', 'PM10': '#2563EB', 'NO₂': '#F59E0B', 'SO₂': '#7C3AED',
  'O₃': '#0EA5E9', 'CO': '#64748B', 'Dust': '#B45309' };
const PALETTE = ['#0D9488', '#2563EB', '#F59E0B', '#7C3AED', '#0EA5E9', '#16A34A', '#DC2626', '#64748B'];

const ROUTES = [
  { id: 'overview', label: 'Government Overview', icon: 'layout-dashboard', sub: 'Priority urban areas, pollutant overview and government archive status' },
  { id: 'map', label: 'Monitoring Station Map', icon: 'map', sub: 'Map and directory of archived government monitoring stations' },
  { id: 'historical', label: 'Archived Station Records', icon: 'chart-line', sub: 'Government snapshot values, timestamps and exports' },
  { id: 'compare', label: 'Area Comparison', icon: 'git-compare', sub: 'Compare archived stations and available pollutant records' },
  { id: 'predict', label: 'PM2.5 AI Forecast', icon: 'brain', sub: 'Experimental XGBoost one-hour forecast within the 50 km historical-site rule' },
  { id: 'anomalies', label: 'Anomaly Investigations', icon: 'triangle-alert', sub: 'Historical candidate pollution episodes for official follow-up' },
  { id: 'explain', label: 'Model Evaluation & SHAP', icon: 'lightbulb', sub: 'Historical forecasting, SHAP and clustering research evidence' },
  { id: 'research', label: 'Government Investigation Notes', icon: 'notebook-pen', sub: 'MySQL station notes, CRUD and printable reports' },
  { id: 'settings', label: 'Sources & System Status', icon: 'settings', sub: 'Data source definitions, confidence limits and connection status' },
];

const state = {
  location: restoreIndiaLocation(),
  prefs: { density: 'comfortable', animations: true, ...loadJSON('airsense.prefs', {}) },
  charts: [],
  map: null,
  renderToken: 0,
};

/* ================= helpers ================= */
const $ = (sel, root = document) => root.querySelector(sel);
const view = () => $('#view');
const drawIcons = () => { if (window.lucide) lucide.createIcons(); };

function loadJSON(key, fallback) {
  try {
    const value = JSON.parse(localStorage.getItem(key));
    return value && typeof value === 'object' ? value : fallback;
  } catch { return fallback; }
}
function saveJSON(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* storage may be blocked */ } }

function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function num(value, digits = 1) {
  if (value === null || value === undefined || value === '' || Number.isNaN(Number(value))) return '—';
  return Number(value).toLocaleString('en-IN', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}
function shortTime(value) { return value ? String(value).replace('T', ' ').slice(0, 16) : '—'; }
function clock(value) { return value ? String(value).slice(11, 16) : ''; }
function icon(name, extra = '') { return `<i data-lucide="${name}" class="${extra}"></i>`; }
function qs(params) {
  const p = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => { if (v !== null && v !== undefined && v !== '') p.set(k, v); });
  const text = p.toString();
  return text ? '?' + text : '';
}
const ok = (settled) => (settled && settled.status === 'fulfilled' ? settled.value : null);
const failReason = (settled) => (settled && settled.status === 'rejected' ? (settled.reason?.message || 'Request failed') : null);

async function api(path, options = {}) {
  const init = { headers: { 'Accept': 'application/json' }, ...options };
  if (options.json !== undefined) {
    init.method = options.method || 'POST';
    init.headers = { ...init.headers, 'Content-Type': 'application/json' };
    init.body = JSON.stringify(options.json);
  }
  let response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new Error('Cannot reach the backend. Start it with: python -m uvicorn web_api:app --port 8000');
  }
  const text = await response.text();
  let body = null;
  try { body = text ? JSON.parse(text) : null; } catch { body = { detail: text }; }
  if (!response.ok) {
    const detail = body && body.detail;
    const message = typeof detail === 'string' ? detail
      : (detail && detail.reason) || (Array.isArray(detail) ? detail.map((d) => d.msg).join('; ') : null)
      || `Request failed (${response.status})`;
    const error = new Error(message);
    error.status = response.status;
    error.detail = detail;
    throw error;
  }
  return body;
}

const skeleton = (kind = 'block') => `<div class="skeleton ${kind}"></div>`;
const busy = (label = 'Loading') => `<div class="muted small"><span class="spinner"></span>&nbsp; ${esc(label)}…</div>`;

function notice(kind, html) {
  const iconName = { info: 'info', warn: 'triangle-alert', bad: 'circle-alert', ok: 'circle-check' }[kind] || 'info';
  return `<div class="notice ${kind}">${icon(iconName)}<div>${html}</div></div>`;
}
function emptyState(iconName, title, text) {
  return `<div class="empty">${icon(iconName)}<h3>${esc(title)}</h3><p>${esc(text)}</p></div>`;
}
function unavailable(reason, title = 'Data unavailable') {
  return notice('warn', `<strong>${esc(title)}.</strong> ${esc(reason)}`);
}
function badge(text, tone = '') { return `<span class="badge ${tone}">${esc(text)}</span>`; }

function table(columns, rows) {
  if (!rows.length) return emptyState('inbox', 'No records', 'Nothing matches the current filters.');
  const head = columns.map((c) => `<th class="${c.num ? 'num' : ''}">${esc(c.label)}</th>`).join('');
  const body = rows.map((row) => `<tr>${columns.map((c) => `<td class="${c.num ? 'num' : ''}">${c.render ? c.render(row) : esc(row[c.key] ?? '—')}</td>`).join('')}</tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}

/* ---------- charts ---------- */
function makeChart(canvas, config) {
  const chart = new Chart(canvas, config);
  state.charts.push(chart);
  return chart;
}
function destroyCharts() {
  state.charts.forEach((c) => { try { c.destroy(); } catch { /* already gone */ } });
  state.charts = [];
}
function chartOptions(extra = {}) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    animation: state.prefs.animations ? { duration: 700, easing: 'easeOutQuart' } : false,
    interaction: { mode: 'nearest', intersect: false },
    plugins: {
      legend: { labels: { usePointStyle: true, boxWidth: 8, padding: 14 } },
      tooltip: { backgroundColor: '#172033', padding: 10, cornerRadius: 10, titleFont: { weight: '600' } },
    },
    ...extra,
  };
}
function drawBars(container, labels, values, colors, label, opts = {}) {
  container.innerHTML = '<canvas></canvas>';
  makeChart(container.querySelector('canvas'), {
    type: 'bar',
    data: { labels, datasets: [{ label, data: values, backgroundColor: colors, borderRadius: 6, maxBarThickness: 46 }] },
    options: chartOptions({
      indexAxis: opts.horizontal ? 'y' : 'x',
      plugins: { legend: { display: false }, tooltip: chartOptions().plugins.tooltip },
      scales: {
        x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true } },
        y: { beginAtZero: true, title: { display: !!opts.yTitle, text: opts.yTitle || '' } },
      },
    }),
  });
}

/* ---------- toasts, modal, CSV ---------- */
function toast(message, kind = 'info') {
  const el = document.createElement('div');
  el.className = `toast ${kind === 'error' ? 'error' : kind === 'success' ? 'success' : ''}`;
  el.textContent = message;
  $('#toasts').appendChild(el);
  setTimeout(() => { el.style.transition = 'opacity .3s'; el.style.opacity = '0'; setTimeout(() => el.remove(), 320); }, 3800);
}
function openModal(title, bodyHtml, footHtml = '') {
  $('#modal-title').textContent = title;
  $('#modal-body').innerHTML = bodyHtml;
  $('#modal-foot').innerHTML = footHtml;
  $('#modal').classList.remove('hidden');
  drawIcons();
  return $('#modal-body');
}
function closeModal() {
  $('#modal').classList.add('hidden');
  state.charts = state.charts.filter((c) => {
    if (c.canvas && c.canvas.closest('#modal')) { c.destroy(); return false; }
    return true;
  });
}
function csvCell(value) {
  if (value === null || value === undefined) return '';
  let text = String(value);
  if (/^[=+\-@]/.test(text)) text = "'" + text; // guard against spreadsheet formula injection
  return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}
function downloadCSV(filename, rows, columns) {
  const lines = [columns.map((c) => csvCell(c.label)).join(',')];
  rows.forEach((row) => lines.push(columns.map((c) => csvCell(c.value ? c.value(row) : row[c.key])).join(',')));
  const blob = new Blob(['\ufeff' + lines.join('\n')], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 800);
  toast(`Downloaded ${filename}`, 'success');
}
function downloadFromUrl(url, filename) {
  const a = document.createElement('a');
  a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
}

/* ---------- location ---------- */
function locationPrecisionNote(place) {
  const type = place.type || 'geocoded_place';
  if (type === 'city_reference') return 'Representative city coordinate; NOT a city-wide PM2.5 average or an officially certified city centre.';
  if (type === 'archived_station') return 'Coordinate of the named archived government station; pollution inputs are separately modelled, not measured at this station.';
  if (type === 'manual_coordinates') return 'Manually entered coordinates; values correspond to the model grid and are not verified at the exact spot.';
  if (type === 'map_point') return 'Manually selected map coordinates; environmental-provider values represent the model grid, not a verified measurement at this exact spot.';
  return 'Geocoded place reference point; map coordinates do not imply a city-wide or directly measured PM2.5 value.';
}
function locationCoordinates(place) {
  return `${Number(place.latitude).toFixed(5)}, ${Number(place.longitude).toFixed(5)}`;
}
function locationDescription(place) {
  return `${esc(place.label)} · ${esc(locationCoordinates(place))}`;
}
function setLocation(place) {
  const lat = Number(place.latitude), lon = Number(place.longitude);
  if (!insideIndiaBounds(lat, lon)) {
    toast(INDIA_COORD_ERROR, 'error');
    return false;
  }
  state.location = {
    label: String(place.label), latitude: lat, longitude: lon,
    type: place.type || 'geocoded_place', city: place.city || null,
    station_id: place.station_id || null,
  };
  saveJSON('airsense.location', state.location);
  $('#loc-input').value = '';
  $('#loc-results').classList.add('hidden');
  toast(`Location set to ${place.label} · ${locationCoordinates(place)}`, 'success');
  route();
  return true;
}
function validCoord(text, min, max) {
  const value = Number(String(text).trim());
  if (String(text).trim() === '' || !Number.isFinite(value) || value < min || value > max) return null;
  return value;
}
function bindRows(container, rows, onOpen) {
  container.querySelectorAll('tbody tr').forEach((tr, index) => {
    tr.classList.add('clickable');
    tr.addEventListener('click', () => onOpen(rows[index]));
  });
}

let suggestionTimer = null;
let suggestionSerial = 0;
let activeSuggestion = -1;
let shownSuggestions = [];

function drawTopSuggestions(places, footer = '') {
  const box = $('#loc-results');
  shownSuggestions = places;
  activeSuggestion = -1;
  if (!places.length && !footer) { box.classList.add('hidden'); box.innerHTML = ''; return; }
  box.classList.remove('hidden');
  box.innerHTML = places.map((p, i) => `<button type="button" role="option" data-i="${i}">
    <strong>${esc(p.label)}</strong>
    <span class="location-result-meta">${esc(locationCoordinates(p))} · ${esc(p.type === 'archived_station' ? 'Government station' : p.type === 'city_reference' ? 'City reference' : 'Geocoded place')}</span>
  </button>`).join('') + (footer ? `<div class="location-result-footer">${esc(footer)}</div>` : '');
  box.querySelectorAll('button[data-i]').forEach((b) => b.addEventListener('click', () => {
    setLocation(places[Number(b.dataset.i)]);
  }));
}
async function loadLocalSuggestions() {
  const q = $('#loc-input').value.trim();
  const serial = ++suggestionSerial;
  if (q.length < 2) { drawTopSuggestions([]); return; }
  try {
    const { places } = await api('/api/locations/suggest' + qs({ q }));
    if (serial !== suggestionSerial || $('#loc-input').value.trim() !== q) return;
    drawTopSuggestions(places || [], places?.length
      ? 'Choose a city or archived station. Press Enter to search additional places.'
      : 'No locally indexed area. Press Enter to search the place geocoder, or pick a point on the forecast map.');
  } catch {
    if (serial === suggestionSerial) drawTopSuggestions([], 'Local stations unavailable. Press Enter to search for a city.');
  }
}
$('#loc-input').addEventListener('input', () => {
  clearTimeout(suggestionTimer);
  suggestionTimer = setTimeout(loadLocalSuggestions, 230);
});
$('#loc-input').addEventListener('keydown', (event) => {
  const box = $('#loc-results');
  if (event.key === 'Escape') { box.classList.add('hidden'); return; }
  if (['ArrowDown', 'ArrowUp'].includes(event.key) && shownSuggestions.length && !box.classList.contains('hidden')) {
    event.preventDefault();
    activeSuggestion = (activeSuggestion + (event.key === 'ArrowDown' ? 1 : -1) + shownSuggestions.length) % shownSuggestions.length;
    box.querySelectorAll('button[data-i]').forEach((button, i) => button.classList.toggle('is-selected', i === activeSuggestion));
    return;
  }
  if (event.key === 'Enter' && activeSuggestion >= 0 && shownSuggestions[activeSuggestion] && !box.classList.contains('hidden')) {
    event.preventDefault();
    setLocation(shownSuggestions[activeSuggestion]);
  }
});
$('#loc-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const q = $('#loc-input').value.trim();
  const box = $('#loc-results');
  if (q.length < 2) { toast('Type at least two characters to search.', 'error'); return; }
  ++suggestionSerial;
  box.classList.remove('hidden');
  box.innerHTML = `<div class="small muted" style="padding:8px">${busy('Searching for named places')}</div>`;
  try {
    // Enter should NOT replace valid government-station results with the
    // (often much shorter) external geocoder list. Prefer the same station
    // directory used for live suggestions; fall back to geocoding only when
    // the archive/curated lookup has no matches.
    let local = [];
    try {
      const found = await api('/api/locations/suggest' + qs({ q }));
      local = Array.isArray(found.places) ? found.places : [];
    } catch { /* archive temporarily unavailable; try normal geocoder below */ }
    if (local.length) {
      drawTopSuggestions(local, `Showing ${local.length} matching city/station locations. Choose one to update every Government page. For places not listed, type a more specific area name.`);
    } else {
      const { places } = await api('/api/geocode' + qs({ q }));
      if (!places.length) {
        drawTopSuggestions([], 'No matching government station or geocoded place. Try another name or select coordinates on the forecast map.');
        return;
      }
      // Always require explicit selection: never auto-pick the first geocoded result.
      drawTopSuggestions(places.map((p) => ({ ...p, type: 'geocoded_place' })),
        'Select the specific place. This coordinate is a geographic reference, not a city-wide PM2.5 measurement.');
    }
    drawIcons();
  } catch (err) {
    drawTopSuggestions([], err.message || 'Neither the station directory nor the place geocoder could be reached.');
  }
});
document.addEventListener('click', (event) => {
  if (!event.target.closest('#loc-form')) $('#loc-results').classList.add('hidden');
});

/* ---------- router ---------- */
function currentRouteId() {
  const id = (location.hash || '#/overview').replace('#/', '').split('?')[0];
  return ROUTES.some((r) => r.id === id) ? id : 'overview';
}
async function route() {
  const token = ++state.renderToken;
  destroyCharts();
  destroyMap();
  closeSidebar();
  const id = currentRouteId();
  const meta = ROUTES.find((r) => r.id === id);
  document.querySelectorAll('.nav-item').forEach((b) => b.classList.toggle('active', b.dataset.route === id));
  $('#page-title').textContent = meta.label;
  $('#page-sub').textContent = meta.sub;
  const el = view();
  el.innerHTML = `<div class="fade-in">${skeleton('big')}<div style="height:16px"></div>${skeleton('block')}</div>`;
  const ctx = { el, alive: () => token === state.renderToken };
  try {
    await PAGES[id](ctx);
  } catch (err) {
    if (ctx.alive()) el.innerHTML = notice('bad', `<strong>This view could not load.</strong> ${esc(err.message)}`);
  }
  if (ctx.alive()) { el.classList.remove('fade-in'); void el.offsetWidth; el.classList.add('fade-in'); }
  drawIcons();
}

function buildNav() {
  $('#nav').innerHTML = ROUTES.map((r) => `<button class="nav-item" data-route="${r.id}">${icon(r.icon)}<span>${esc(r.label)}</span></button>`).join('');
  $('#nav').querySelectorAll('button').forEach((b) => b.addEventListener('click', () => { location.hash = '#/' + b.dataset.route; }));
}
function closeSidebar() { $('#sidebar').classList.remove('open'); $('#scrim').classList.remove('show'); }

/* Match the selected area to the shared location, never leave Delhi selected
   while the header and modelled pollutant data refer to Hyderabad. */
function nearestPriorityIndex(places, location) {
  if (!Array.isArray(places) || !places.length || !location) return -1;
  // A station/map pin near central Hyderabad must not be relabelled as the
  // city's reference coordinate in the government priority dropdown.
  if (['archived_station', 'map_point', 'manual_coordinates'].includes(location.type)) return -1;
  const name = String(location.label || '').split(',')[0].trim().toLowerCase();
  const lat = Number(location.latitude), lon = Number(location.longitude);
  let best = -1, bestDistance = Infinity;
  for (let i = 0; i < places.length; i++) {
    const p = places[i];
    const pLat = Number(p.lat), pLon = Number(p.lon);
    const distance = Math.hypot((lat - pLat) * 111, (lon - pLon) * 106);
    if ((name === String(p.name).toLowerCase() || distance <= 5) && distance < bestDistance) {
      best = i; bestDistance = distance;
    }
  }
  return best;
}

/* ================= 1. OVERVIEW ================= */
async function renderOverview(ctx) {
  const L = state.location;
  const coords = qs({ lat: L.latitude, lon: L.longitude });
  ctx.el.innerHTML = `
    <div class="hero-row">
      <div><h2>${esc(L.label)}</h2><p><strong>Selected coordinate:</strong> ${esc(locationCoordinates(L))} · ${esc(locationPrecisionNote(L))}</p>
      <p>Modelled conditions for the selected coordinate, not a city-wide measurement.</p></div>
      <div class="stat-row"><a class="btn" href="#/predict">${icon('brain')}Forecast PM2.5</a></div>
    </div>
    <div class="card gap-top" id="priority-card">
      <div class="card-head"><div><h2>Government priority urban areas</h2>
        <p>Fixed project-selected metropolitan list, not a population-density ranking.</p></div></div>
      <div class="toolbar"><div class="field grow"><label for="ov-priority">Review selected area</label>
        <select id="ov-priority" class="select"><option value="">Loading priority areas...</option></select></div>
        <button class="btn primary" id="ov-priority-open">${icon('search')}Check possible sources</button></div>
      <p class="small muted" id="ov-priority-note" style="margin-top:8px"></p>
    </div>
    <div id="ov-live-status"></div>
    <div class="pollutants" id="ov-pols">${OVERVIEW_POLLUTANTS.map(() => `<div class="pol">${skeleton()}</div>`).join('')}</div>
    <div class="grid g-main gap-top">
      <div class="card">
        <div class="card-head"><div><h2>PM2.5 hourly change</h2><p>Modelled hourly series (Open-Meteo / CAMS). Not a sensor record.</p></div>${badge('Modelled', 'blue')}</div>
        <div class="chart-box" id="ov-trend">${skeleton('block')}</div>
      </div>
      <div class="card"><div class="card-head"><div><h2>Current weather</h2><p>Open-Meteo model analysis</p></div></div><div id="ov-weather">${busy('Loading weather')}</div></div>
    </div>
    <div class="card gap-top" id="ov-indicators">
      <div class="card-head"><div>
        <h2>Possible pollution-source indicators</h2>
        <p>Screening rules using modelled pollution and weather. These are not confirmed causes or official CPCB alerts.</p>
      </div></div>
      <div id="ov-indicators-content">${busy('Checking pollutant patterns')}</div>
    </div>
    <div class="grid g-2 gap-top">
      <div class="card"><div class="card-head"><div><h2>Archived records by pollutant</h2><p>Imported government snapshot rows. Units not recorded.</p></div></div><div id="ov-dist" class="chart-box short">${busy()}</div></div>
      <div class="card"><div class="card-head"><div><h2>Station coverage</h2><p>Archived monitoring stations in the bundled public archive</p></div></div><div id="ov-cover">${busy()}</div></div>
    </div>
    <div class="card gap-top">
      <div class="card-head"><div><h2>Historical anomaly candidates</h2><p>Flags for human review, not confirmed events</p></div><a class="btn sm" href="#/anomalies">View all</a></div>
      <div id="ov-anom">${busy()}</div>
    </div>
    <div class="card gap-top">
      <div class="card-head"><div><h2>Data sources</h2><p>Which source each figure comes from</p></div></div>
      <div id="ov-sources">${busy()}</div>
    </div>`;

  api('/api/government/priority-areas').then(data => {
    if (!ctx.alive()) return;
    const places = data.areas || [];
    const matched = nearestPriorityIndex(places, state.location);
    // Non-priority search locations must not silently appear to be Delhi.
    $('#ov-priority').innerHTML = (matched < 0
      ? `<option value="custom">Searched location: ${esc(state.location.label)}</option>` : '')
      + places.map((p, i) => `<option value="${i}">${esc(p.name)}, ${esc(p.state)}</option>`).join('');
    $('#ov-priority').value = matched >= 0 ? String(matched) : 'custom';
    $('#ov-priority-note').textContent = `${data.definition || ''} Choosing a different priority area immediately updates this dashboard.`;
    $('#ov-priority').addEventListener('change', () => {
      const index = $('#ov-priority').value;
      if (index === 'custom') return;
      const chosen = places[Number(index)];
      if (chosen) setLocation({ label: `${chosen.name}, ${chosen.state}, India`, latitude: chosen.lat, longitude: chosen.lon });
    });
    $('#ov-priority-open').addEventListener('click', () => { $('#ov-indicators')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); });
  }).catch(err => {
    if (ctx.alive()) $('#ov-priority-note').textContent = `Priority list unavailable: ${err.message}`;
  });

  const [liveR, weatherR, summaryR, anomR, sysR] = await Promise.allSettled([
    api('/api/live' + coords), api('/api/weather' + coords), api('/api/summary'),
    api('/api/anomalies?limit=1000'), api('/api/system/status'),
  ]);
  if (!ctx.alive()) return;

  const live = ok(liveR);
  $('#ov-live-status').innerHTML = live
    ? notice('info', `<strong>Modelled, not measured.</strong> These pollutant concentrations are Open-Meteo/CAMS estimates at the selected coordinates, not hourly government station readings. Provider time: ${esc(shortTime(live.current_time))} IST.`)
    : unavailable(failReason(liveR), 'Modelled pollution data unavailable');
  $('#ov-pols').innerHTML = OVERVIEW_POLLUTANTS.map((name) => {
    const value = live?.values?.[name];
    const hasValue = value !== null && value !== undefined;
    return `<div class="pol fade-in" style="--c:${POLLUTANT_COLORS[name]}">
      <div class="name">${esc(name)}</div>
      <div class="val ${hasValue ? '' : 'muted'}">${hasValue ? num(value) : 'N/A'}</div>
      <div class="unit">${hasValue ? UNIT : 'not provided by the source'}</div></div>`;
  }).join('');

  if (live) {
    if (live.trend.length) {
      $('#ov-trend').innerHTML = '<canvas></canvas>';
      makeChart($('#ov-trend canvas'), trendConfig(live.trend));
    } else {
      $('#ov-trend').innerHTML = emptyState('chart-line', 'No hourly trend', 'The provider returned fewer than two consecutive hours.');
    }
  } else {
    $('#ov-trend').innerHTML = unavailable(failReason(liveR));
  }

  $('#ov-weather').innerHTML = ok(weatherR) ? weatherHtml(ok(weatherR)) : unavailable(failReason(weatherR));

  // The source-screening tool formerly on Air Quality & Sources now lives
  // here. Keep its noncausal labelling and never invent a cause when modelled
  // environmental inputs are unavailable.
  if (live) {
    try {
      const sourceResult = await api('/api/government/possible-sources', { json: {
        values: live.values || {}, weather: ok(weatherR)?.values || {},
      }});
      if (!ctx.alive()) return;
      const items = Array.isArray(sourceResult.indicators) ? sourceResult.indicators : [];
      $('#ov-indicators-content').innerHTML = items.length ? items.map(item => `
        <div class="source-indicator"><strong>${esc(item.title)}</strong>
          <span class="small muted">${esc(item.strength === 'strong' ? 'Multiple screening signals' :
            item.strength === 'moderate' ? 'Screening indication' : 'Not triggered')}</span>
          <ul>${(item.evidence || []).map(e => `<li>${esc(e)}</li>`).join('')}</ul>
        </div>`).join('') : notice('info', 'No screening patterns were flagged for the available modelled inputs.');
      $('#ov-indicators-content').innerHTML += notice('warn',
        `<strong>Possible indicators, not confirmed causes.</strong> ${esc(sourceResult.disclaimer || '')} ` +
        'This is not a government emission-source attribution or official CPCB category.');
    } catch (err) {
      if (ctx.alive()) $('#ov-indicators-content').innerHTML = unavailable(err.message, 'Possible-source screening unavailable');
    }
  } else {
    $('#ov-indicators-content').innerHTML = unavailable('Modelled pollutant inputs are not available.', 'Possible-source screening unavailable');
  }

  const summary = ok(summaryR);
  if (summary) {
    if (summary.pollutants.length) {
      $('#ov-dist').innerHTML = '<canvas></canvas>';
      makeChart($('#ov-dist canvas'), {
        type: 'doughnut',
        data: {
          labels: summary.pollutants.map((p) => p.pollutant),
          datasets: [{ data: summary.pollutants.map((p) => p.readings), backgroundColor: summary.pollutants.map((p, i) => POLLUTANT_COLORS[p.pollutant] || PALETTE[i % PALETTE.length]), borderWidth: 0 }],
        },
        options: chartOptions({ cutout: '62%', plugins: { legend: { position: 'right' } } }),
      });
    } else {
      $('#ov-dist').innerHTML = emptyState('database', 'No archived readings', 'Import a snapshot to populate this chart.');
    }
    const t = summary.totals;
    $('#ov-cover').innerHTML = `<div class="stat-row">
        <div><div class="label">Stations</div><div class="value">${num(summary.stations.total, 0)}</div><div class="sub small muted">${num(summary.stations.with_coordinates, 0)} with coordinates</div></div>
        <div><div class="label">Readings</div><div class="value">${num(t.readings, 0)}</div><div class="sub small muted">${num(t.pollutants, 0)} pollutant types</div></div>
      </div>
      <p class="small muted" style="margin-top:14px">Coverage: ${esc(shortTime(t.earliest))} → ${esc(shortTime(t.latest))}</p>
      ${notice('warn', 'Government snapshot. Units and averaging periods were not recorded at import, so values are not compared with modelled or verified data.')}`;
  } else {
    $('#ov-dist').innerHTML = unavailable(failReason(summaryR), 'Archive unavailable');
    $('#ov-cover').innerHTML = unavailable(failReason(summaryR), 'Archive unavailable');
  }

  const anomalies = ok(anomR);
  if (anomalies) {
    const latest = [...anomalies.episodes].sort((a, b) => String(b.start).localeCompare(String(a.start))).slice(0, 5);
    $('#ov-anom').innerHTML = table([
      { key: 'episode_id', label: 'Episode' },
      { label: 'Site', render: (r) => `<span class="mono">${num(r.latitude, 3)}, ${num(r.longitude, 3)}</span>` },
      { key: 'start', label: 'Start' },
      { label: 'Direction', render: (r) => badge(r.direction, r.direction === 'Pollution spike' ? 'warn' : 'blue') },
      { key: 'episode_assessment', label: 'Assessment' },
    ], latest);
  } else {
    $('#ov-anom').innerHTML = unavailable(failReason(anomR), 'Anomaly records unavailable');
  }

  const sys = ok(sysR);
  const sourceRows = [
    ['Modelled air quality', 'Open-Meteo / CAMS model. Not a station measurement.', badge('Modelled', 'blue')],
    ['Weather', 'Open-Meteo model analysis. Not an on-site sensor.', badge('Model', 'blue')],
    ['Government archive', 'Imported CPCB-style snapshot. Units not recorded.', badge('Unit not recorded', 'warn')],
    ['Anomaly review', 'Recalibrated research files. Candidates only.', badge('Candidates', 'teal')],
    ['XGBoost model bundle', sys ? (sys.artifacts.find((a) => a.id === 'xgboost_model')?.found?.[0] || 'Not found in project folder') : 'Status unknown',
      sys && sys.artifacts.find((a) => a.id === 'xgboost_model')?.available ? badge('Available', 'ok') : badge('Missing', 'bad')],
  ];
  $('#ov-sources').innerHTML = `<div class="table-wrap"><table><thead><tr><th>Source</th><th>Description</th><th>Status</th></tr></thead><tbody>
    ${sourceRows.map(([a, b, c]) => `<tr><td><strong>${esc(a)}</strong></td><td class="muted">${esc(b)}</td><td>${c}</td></tr>`).join('')}
    </tbody></table></div>`;
}

function trendConfig(trend) {
  return {
    type: 'bar',
    data: {
      labels: trend.map((r) => clock(r.time)),
      datasets: [{
        label: 'Hourly change (µg/m³)',
        data: trend.map((r) => r.change),
        backgroundColor: trend.map((r) => (r.change > 0 ? 'rgba(220,38,38,.78)' : r.change < 0 ? 'rgba(22,163,74,.78)' : '#94A3B8')),
        borderRadius: 4,
      }],
    },
    options: chartOptions({
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: '#172033', padding: 10, cornerRadius: 10,
          callbacks: {
            title: (items) => shortTime(trend[items[0].dataIndex].time),
            label: (c) => `${c.parsed.y > 0 ? '+' : ''}${num(c.parsed.y)} µg/m³ per hour`,
          },
        },
      },
      scales: {
        x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 12 } },
        y: { title: { display: true, text: 'µg/m³ change per hour' } },
      },
    }),
  };
}

function weatherHtml(weather) {
  const entries = Object.entries(weather.values || {});
  return `<div class="stat-row">${entries.map(([key, value]) => `
      <div><div class="label">${esc(key.replace(/_/g, ' '))}</div>
      <div class="value" style="font-size:20px">${num(value)}<small>${esc((weather.units || {})[key] || '')}</small></div></div>`).join('')}
    </div>
    <p class="small muted" style="margin-top:14px">${esc(weather.source)} · ${esc(shortTime(weather.time_ist))} IST</p>`;
}

/* ================= 3. POLLUTION MAP ================= */
function destroyMap() {
  if (state.map) { try { state.map.remove(); } catch { /* ignore */ } state.map = null; }
}

async function renderMap(ctx) {
  ctx.el.innerHTML = `
    <div class="card" style="padding:14px 16px;margin-bottom:var(--gap)">
      <div class="toolbar">
        <div class="field"><label for="mp-city">City with archived stations</label>
          <select id="mp-city" class="select" aria-label="Filter monitoring stations by city">
            <option value="">All cities (India)</option></select></div>
        <div class="field"><label for="mp-pol">Archived pollutant filter</label>
          <select id="mp-pol" class="select"><option value="">All pollutants</option></select></div>
        <div class="field grow"><label for="mp-station-search">Find a station or locality</label>
          <input id="mp-station-search" class="input" placeholder="Somajiguda, Bollaram, Delhi..." autocomplete="off"></div>
        <button class="btn" id="mp-fit">${icon('scan')}All India</button>
      </div>
      <p class="small muted" style="margin-top:12px">To select a different place across India, use the <strong>location search in the top header</strong>. The city, pollutant and station-name controls here filter the saved government monitoring sites.</p>
      <div class="field-error" id="mp-error"></div>
      <p class="small muted" id="mp-filter-explain" style="margin-top:10px">
        Choose a city or type a station name; click a turquoise marker to select an archived station.
      </p>
    </div>
    <div class="map-layout">
      <div class="card" style="padding:10px">
        <div id="map-canvas" role="region" aria-label="Interactive government pollution monitoring station map"></div>
      </div>
      <div class="map-side">
        <div class="card">
          <div class="label">Matching archived stations</div>
          <div class="value" id="mp-count">—</div>
          <p class="small muted" id="mp-note" style="margin-top:6px"></p>
        </div>
        <div class="card" id="mp-station-detail">
          <div class="label">Selected monitoring station</div>
          <p class="small muted" style="margin-top:10px">Click any turquoise station marker, or choose a station from the directory below.
          Then inspect its archived record or run a location-specific experimental PM2.5 forecast.</p>
        </div>
        <div class="card" style="min-height:0">
          <div class="label" style="margin-bottom:8px">Matching station directory</div>
          <div id="mp-list" style="max-height:310px;overflow:auto">${busy()}</div>
        </div>
        <div class="card">
          <div class="label">Legend and data origins</div>
          <p class="small" style="margin-top:8px"><span class="legend-dot" style="background:#0D9488"></span>Archived government station with saved coordinates</p>
          <p class="small muted" style="margin-top:9px">Archive source units are not verified. The PM2.5 forecast uses Open-Meteo/CAMS modelled inputs at the station coordinates—not live sensor readings. Nearby stations may share one environmental-model grid cell.</p>
        </div>
      </div>
    </div>`;

  const [catalog, summary] = await Promise.all([api('/api/stations'), api('/api/summary')]);
  if (!ctx.alive()) return;
  if (!window.L) {
    $('#map-canvas').textContent = 'The map library did not load. Check your internet connection; station information remains in MySQL.';
    return;
  }
  const stations = (catalog.stations || []).filter(StationDirectory.valid);
  const total = (catalog.stations || []).length;
  const cityGroups = StationDirectory.cities(stations);
  const chosenCity = StationDirectory.preferredCity(stations, state.location);
  $('#mp-city').insertAdjacentHTML('beforeend', cityGroups.map(c =>
    `<option value="${esc(c.key)}">${esc(c.city)}, ${esc(c.state)} (${c.count} stations)</option>`).join(''));
  $('#mp-city').value = chosenCity;
  const pollutants = (summary.pollutants || []).map(p => p.pollutant);
  $('#mp-pol').insertAdjacentHTML('beforeend', pollutants.map(p =>
    `<option value="${esc(p)}">${esc(p)}</option>`).join(''));

  const map = window.L.map('map-canvas', { zoomControl: true, scrollWheelZoom: true })
    .setView([Number(state.location.latitude), Number(state.location.longitude)], 10);
  state.map = map;
  const street = window.L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>',
    maxZoom: 19, crossOrigin: true,
  });
  street.on('tileerror', () => {
    if (!$('#mp-tile-warning')) {
      $('#map-canvas').insertAdjacentHTML('beforebegin',
        '<p id="mp-tile-warning" class="small muted" style="margin-bottom:8px">Basemap tiles could not load. Archived station markers remain selectable; check internet access.</p>');
    }
  });
  street.addTo(map);

  const stationLayer = window.L.layerGroup().addTo(map);
  const markers = new Map();
  let selectedStation = null;
  let shownStations = [];

  function stationLocation(s) {
    return StationDirectory.asLocation(s);
  }
  function changePageForStation(s, nextPage) {
    state.location = stationLocation(s);
    saveJSON('airsense.location', state.location);
    toast(`Selected ${s.name}, ${s.city} (${locationCoordinates(state.location)})`, 'success');
    const nextHash = '#/' + nextPage;
    if (location.hash === nextHash) route();
    else location.hash = nextHash;
  }
  function popupHtml(s) {
    const rows = Object.entries(s.pollutants || {}).map(([name, record]) =>
      `<tr><td>${esc(name)}</td><td class="num">${esc(record.n ?? 0)}</td>
       <td class="num">${num(record.mean)}</td><td>${esc(shortTime(record.latest))}</td></tr>`).join('');
    return `<div class="popup"><h4>${esc(s.name)}</h4>
      <div class="small muted">${esc(s.city)}, ${esc(s.state)}<br>
      Coordinates: ${num(s.latitude, 5)}, ${num(s.longitude, 5)}</div>
      ${rows ? `<table><thead><tr><th>Pollutant</th><th class="num">Rows</th><th class="num">Raw mean*</th><th>Latest</th></tr></thead><tbody>${rows}</tbody></table>`
        : '<p class="small muted">No archived readings available.</p>'}
      <p class="small muted">*Snapshot values with units unverified. Use the station-detail actions to request a modelled forecast.</p></div>`;
  }

  function selectStation(s, shouldFly = false) {
    if (!s || !StationDirectory.valid(s)) return;
    selectedStation = s;
    for (const [id, item] of markers.entries()) {
      item.marker.setStyle({
        radius: Number(id) === Number(s.id) ? 10 : 7,
        color: Number(id) === Number(s.id) ? '#B45309' : '#fff',
        weight: Number(id) === Number(s.id) ? 3 : 2,
        fillColor: Number(id) === Number(s.id) ? '#F59E0B' : '#0D9488',
        fillOpacity: .92,
      });
    }
    const values = Object.entries(s.pollutants || {})
      .map(([name, rec]) => `<tr><td>${esc(name)}</td><td class="num">${num(rec.mean, 2)}</td><td>${esc(shortTime(rec.latest))}</td></tr>`).join('');
    const detail = $('#mp-station-detail');
    detail.innerHTML = `<div class="label">Selected monitoring station</div>
      <h3 style="margin:8px 0 5px">${esc(s.name)}</h3>
      <p class="small muted">${esc(s.city)}, ${esc(s.state)}</p>
      <p class="small" style="margin-top:8px"><strong>Exact saved station coordinates:</strong><br>
        <span class="mono">${num(s.latitude, 6)}, ${num(s.longitude, 6)}</span></p>
      <p class="small muted" style="margin:10px 0">Government snapshot values below are archived, not live. Units and averaging periods are not verified.</p>
      ${values ? `<div class="table-wrap"><table><thead><tr><th>Pollutant</th><th>Raw mean*</th><th>Latest</th></tr></thead><tbody>${values}</tbody></table></div>`
        : '<p class="small muted">No archived pollution values at this station.</p>'}
      <div class="station-actions">
        <button type="button" class="btn primary" id="mp-station-forecast">${icon('brain')}Forecast PM2.5 here</button>
        <button type="button" class="btn" id="mp-station-live">${icon('cloud')}Modelled pollutant data here</button>
        <button type="button" class="btn" id="mp-station-history">${icon('database')}Archived records</button>
      </div>
      <p class="small muted" style="margin-top:10px">Forecasts use modelled weather/pollutant grid inputs at the selected coordinates and are available only within 50 km of a historical training site. They are not verified station-sensor forecasts.</p>`;
    $('#mp-station-forecast').addEventListener('click', () => {
      state.pendingStationForecastId = Number(s.id);
      changePageForStation(s, 'predict');
    });
    $('#mp-station-live').addEventListener('click', () => changePageForStation(s, 'live'));
    $('#mp-station-history').addEventListener('click', () => changePageForStation(s, 'historical'));
    document.querySelectorAll('#mp-list .choice').forEach(button =>
      button.classList.toggle('station-active', Number(button.dataset.id) === Number(s.id)));
    if (shouldFly) {
      map.flyTo([Number(s.latitude), Number(s.longitude)], Math.max(map.getZoom(), 11), { duration: .7 });
    }
    drawIcons();
  }

  function renderList(list) {
    const box = $('#mp-list');
    if (!list.length) {
      box.innerHTML = emptyState('map-pin-off', 'No matching stations', 'Choose another city, station name or pollutant filter.');
      return;
    }
    box.innerHTML = list.map(s => `<button type="button" class="choice station-choice ${selectedStation?.id === s.id ? 'station-active' : ''}"
      data-id="${s.id}" aria-label="Select ${esc(s.name)}">
      <strong>${esc(s.name)}</strong><br><span class="small muted">${esc(s.city)}, ${esc(s.state)}
      · ${num(s.latitude, 4)}, ${num(s.longitude, 4)}</span></button>`).join('');
    box.querySelectorAll('button[data-id]').forEach(button => button.addEventListener('click', () => {
      const result = markers.get(Number(button.dataset.id));
      if (!result) return;
      selectStation(result.station, true);
      result.marker.openPopup();
    }));
  }

  function draw({ recenter = true } = {}) {
    const cityKey = $('#mp-city').value;
    const pollutant = $('#mp-pol').value;
    const term = $('#mp-station-search').value;
    shownStations = StationDirectory.filter(stations, { cityKey, pollutant, term });
    stationLayer.clearLayers();
    markers.clear();
    shownStations.forEach(s => {
      const marker = window.L.circleMarker([s.latitude, s.longitude], {
        radius: 7, color: '#fff', weight: 2, fillColor: '#0D9488', fillOpacity: .92,
      }).addTo(stationLayer);
      marker.bindTooltip(esc(s.name));
      marker.bindPopup(popupHtml(s), { maxWidth: 340 });
      marker.on('click', () => selectStation(s));
      markers.set(Number(s.id), { marker, station: s });
    });
    $('#mp-count').textContent = `${shownStations.length} matching`;
    const selectedCityOption = $('#mp-city').selectedOptions[0];
    const scope = cityKey ? selectedCityOption.textContent : 'all Indian archive cities';
    $('#mp-note').textContent = `${shownStations.length} matching stations in ${scope}; ${stations.length} stations with coordinates in the full archive (${total} total).`;
    $('#mp-filter-explain').textContent = `Showing ${shownStations.length} matching stations. Select a turquoise map marker or a directory entry to choose one exact archived location.`;
    renderList(shownStations);
    if (selectedStation && markers.has(Number(selectedStation.id))) {
      selectStation(selectedStation);
    } else {
      selectedStation = null;
      $('#mp-station-detail').innerHTML = `<div class="label">Selected monitoring station</div>
        <p class="small muted" style="margin-top:10px">Choose one of the ${shownStations.length} matching stations to inspect archived data or request a location-specific PM2.5 forecast.</p>`;
    }
    if (recenter && shownStations.length) {
      const points = shownStations.map(s => [s.latitude, s.longitude]);
      if (shownStations.length === 1) map.flyTo(points[0], 12, { duration: .6 });
      else map.fitBounds(points, { padding: [24, 24], maxZoom: cityKey ? 11 : 9 });
    }
  }

  $('#mp-city').addEventListener('change', () => { $('#mp-station-search').value = ''; draw(); });
  $('#mp-pol').addEventListener('change', () => draw());
  $('#mp-station-search').addEventListener('input', () => draw({ recenter: false }));
  $('#mp-fit').addEventListener('click', () => {
    $('#mp-city').value = ''; $('#mp-pol').value = ''; $('#mp-station-search').value = '';
    draw();
  });
  draw();
  const selected = stations.find(s => Number(s.id) === Number(state.location.station_id));
  if (selected && markers.has(Number(selected.id))) selectStation(selected);
  setTimeout(() => { if (ctx.alive()) map.invalidateSize(); }, 150);
}

/* ================= 4. ARCHIVED STATION + MODELLED HOURLY TRENDS ================= */
async function renderHistorical(ctx) {
  // Archived government CSV records are often one snapshot timestamp only.
  // Show that single value honestly. A DIFFERENT, clearly labelled modelled
  // Open-Meteo/CAMS hourly series supplies a genuine time trend if available.
  const [options, summary, stationData] = await Promise.all([
    api('/api/stations/options'), api('/api/summary'), api('/api/stations'),
  ]);
  if (!ctx.alive()) return;
  if (!options.stations.length) {
    ctx.el.innerHTML = emptyState('database', 'No archived stations', 'Import the archived monitoring snapshot into MySQL and reload.');
    return;
  }
  const pollutants = summary.pollutants.map((item) => item.pollutant);
  ctx.el.innerHTML = `
    <div class="card">
      <div class="toolbar">
        <div class="field grow"><label for="hi-station">Archived monitoring station</label>
          <select id="hi-station" class="select"><option value="">Choose a monitoring station</option>${options.stations.map((s) =>
            `<option value="${s.id}">${esc(s.name)} — ${esc(s.city)}, ${esc(s.state)}</option>`).join('')}</select></div>
        <div class="field"><label for="hi-pollutant">Choose ONE pollutant</label>
          <select id="hi-pollutant" class="select"><option value="">Choose pollutant</option>${pollutants.map((item) =>
            `<option value="${esc(item)}">${esc(item)}</option>`).join('')}</select></div>
      </div>
      <div class="toolbar" style="margin-top:12px">
        <button class="btn primary" id="hi-apply">${icon('chart-line')}Update</button>
        <button class="btn" id="hi-csv">${icon('download')}Export selected pollutant</button>
      </div>
      <p id="hi-archive-hint" class="small muted" style="margin-top:12px"></p>
      <p class="small muted" style="margin-top:8px">
        Available archived records for the selected station and pollutant are shown automatically, without a date filter.
        The separate hourly trend below uses Open-Meteo/CAMS modelled data, NOT historical station measurements.
      </p>
    </div>
    <div id="hi-status" class="gap-top"></div>
    <div class="card gap-top">
      <div class="card-head"><div>
        <h2>Hourly pollutant trend — modelled, not measured</h2>
        <p id="hi-sub">Choose a monitoring station and one pollutant.</p>
      </div>${badge('Open-Meteo/CAMS modelled', 'blue')}</div>
      <div class="chart-box tall" id="hi-chart-box">
        ${emptyState('chart-line', 'Select a station and pollutant', 'A real hourly series is requested from the environmental model provider.')}
      </div>
      <p id="hi-change" class="small muted" style="margin-top:10px"></p>
    </div>
    <div class="card gap-top">
      <div class="card-head"><div>
        <h2>Government archived snapshot value</h2>
        <p>Actual imported CPCB/OGD source record: timestamp and raw number. Units / averaging periods not independently verified.</p>
      </div>${badge('Archived • not live', 'warn')}</div>
      <div id="hi-archive-value"></div>
      <div id="hi-table"></div>
    </div>`;

  const stationInfo = new Map(stationData.stations.map((item) => [String(item.id), item]));
  const selectedCity = String(state.location.city || String(state.location.label || '').split(',')[0]).trim().toLowerCase();
  const matchingStation = stationData.stations.find((station) =>
    state.location.station_id && Number(station.id) === Number(state.location.station_id))
    || stationData.stations.find((station) =>
      String(station.city || '').trim().toLowerCase() === selectedCity);
  if (matchingStation) $('#hi-station').value = String(matchingStation.id);

  function syncFiltersToStation() {
    const station = stationInfo.get($('#hi-station').value);
    const availability = Object.entries(station?.pollutants || {});
    const dates = availability.flatMap(([,info]) => [info.earliest, info.latest])
      .filter(Boolean).map((value) => String(value).slice(0,10)).sort();
    const prev = $('#hi-pollutant').value;
    const choices = availability.map(([pol]) => pol);
    $('#hi-pollutant').innerHTML = '<option value="">Choose pollutant</option>' +
      choices.map((pol) => `<option value="${esc(pol)}">${esc(pol)}</option>`).join('');
    // Preserve pollutant choice across stations where it is available.
    $('#hi-pollutant').value = choices.includes(prev) ? prev : (choices.includes('PM2.5') ? 'PM2.5' : (choices[0] || ''));
    $('#hi-archive-hint').textContent = station
      ? `Station: ${station.name}, ${station.city} (${num(station.latitude,5)}, ${num(station.longitude,5)}). ` +
        `Archived source dates: ${dates.length ? dates[0] + ' to ' + dates[dates.length-1] : 'not available'}. ` +
        'A single archived date cannot establish whether pollution rose or fell.'
      : 'Select a monitoring station. A mismatched city is never automatically substituted.';
  }

  let requestSerial = 0;
  async function load() {
    const seq = ++requestSerial;
    const stationId = $('#hi-station').value;
    const pollutant = $('#hi-pollutant').value;
    const station = stationInfo.get(stationId);
    if (!station || !pollutant) {
      $('#hi-status').innerHTML = notice('info', 'Choose a station and one pollutant.');
      $('#hi-chart-box').innerHTML = emptyState('chart-line', 'Choose a station', 'No values are fabricated for an unspecified location.');
      $('#hi-archive-value').innerHTML = '';
      $('#hi-table').innerHTML = '';
      $('#hi-change').textContent = '';
      return;
    }
    destroyCharts();
    $('#hi-status').innerHTML = '';
    $('#hi-chart-box').innerHTML = busy(`Loading recent modelled ${pollutant} history`);
    $('#hi-archive-value').innerHTML = busy('Loading archived government snapshot');
    $('#hi-table').innerHTML = '';
    $('#hi-change').textContent = '';

    // Fetch the archived source separately. It must display even if Open-Meteo
    // times out (and vice versa). The snapshot has limited source dates, so
    // the UI automatically fetches all available archived rows for the pollutant.
    const archiveUrl = `/api/stations/${stationId}/readings` +
      qs({ pollutant, granularity: 'raw' });
    const archiveTask = api(archiveUrl).then((record) => {
      if (!ctx.alive() || seq !== requestSerial) return;
      const rows = record.points || [];
      if (rows.length === 1) {
        const r = rows[0];
        $('#hi-archive-value').innerHTML = `
          <div class="stat-row" style="margin:14px 0">
            <div><div class="label">${esc(pollutant)} • ${esc(String(r.period).slice(0,16))}</div>
              <div class="value">${num(r.value,2)}</div>
              <p class="small muted">Single archived snapshot • source unit not recorded</p>
            </div>
          </div>`;
      } else if (rows.length > 1) {
        $('#hi-archive-value').innerHTML = notice('info',
          `This station has ${rows.length} source timestamps for ${esc(pollutant)}. ` +
          'These are archived values and are separate from the hourly modelled series.');
      } else {
        $('#hi-archive-value').innerHTML = notice('info',
          'No archived record is available for this station and pollutant. The hourly modelled series is an independent source.');
      }
      $('#hi-table').innerHTML = table([
        { label: 'Source timestamp', render: (r) => esc(shortTime(r.period)) },
        { label: 'Raw archived value', num: true, render: (r) => num(r.value,2) },
        { key: 'count', label: 'Source count', num: true },
      ], rows);
    }).catch((err) => {
      if (ctx.alive() && seq === requestSerial) {
        $('#hi-archive-value').innerHTML = unavailable(err.message, 'Archive unavailable');
      }
    });

    const latitude = Number(station.latitude), longitude = Number(station.longitude);
    const liveTask = (Number.isFinite(latitude) && Number.isFinite(longitude)
      ? api('/api/live' + qs({ lat: latitude, lon: longitude }))
      : Promise.reject(new Error('This station has no usable coordinates.')))
      .then((live) => {
        if (!ctx.alive() || seq !== requestSerial) return;
        const hourly = live.hourly_modelled || {};
        const series = hourly[pollutant] || [];
        const valid = series.filter((r) => r.value !== null && r.value !== undefined && Number.isFinite(Number(r.value)));
        $('#hi-sub').textContent = `${esc(pollutant)} • last ${series.length} provider hours at ` +
          `${num(latitude,5)}, ${num(longitude,5)} • modelled µg/m³ • timestamps IST`;
        if (valid.length < 2 || new Set(valid.map((r) => r.time)).size < 2) {
          const reason = Object.prototype.hasOwnProperty.call(hourly, pollutant)
            ? `Open-Meteo/CAMS did not return at least two distinct historical modelled hours for ${pollutant}.`
            : `The Open-Meteo/CAMS service used by this project does not provide modelled hourly ${pollutant} data.`;
          $('#hi-chart-box').innerHTML = emptyState('chart-line', 'Hourly trend unavailable',
            reason + ' The archived government snapshot remains visible separately; no trend is invented.');
          return;
        }
        const color = POLLUTANT_COLORS[pollutant] || '#0D9488';
        $('#hi-chart-box').innerHTML = '<canvas id="hi-chart"></canvas>';
        makeChart($('#hi-chart'), {
          type: 'line',
          data: {
            labels: series.map((r) => r.time),
            datasets: [{
              label: `${pollutant} (modelled µg/m³)`,
              data: series.map((r) => r.value),
              borderColor: color, backgroundColor: color,
              pointRadius: 1.6, pointHoverRadius: 5,
              borderWidth: 2.4, tension: 0.15,
              spanGaps: false, fill: false,
            }],
          },
          options: chartOptions({
            plugins: {
              legend: { display: true },
              tooltip: {
                callbacks: {
                  title: (items) => shortTime(series[items[0].dataIndex].time) + ' IST',
                  label: (c) => `${pollutant}: ${num(c.parsed.y, 2)} µg/m³ (modelled)`,
                },
              },
            },
            scales: {
              x: { grid: { display: false }, ticks: {
                maxTicksLimit: 9, autoSkip: true, maxRotation: 0,
                callback: (index) => String(series[index]?.time || '').slice(5,16).replace('T',' '),
              }},
              y: { title: { display: true, text: `${pollutant} • modelled µg/m³` } },
            },
          }),
        });
        const first = valid[0], last = valid[valid.length-1];
        const delta = Number(last.value) - Number(first.value);
        $('#hi-change').textContent = `${pollutant} net change over the shown modelled period: ` +
          `${delta > 0 ? '+' : ''}${num(delta,2)} µg/m³. ` +
          `This is a modelled trend at the selected coordinates, NOT an increase/decrease measured by this station.`;
      }).catch((err) => {
        if (ctx.alive() && seq === requestSerial) {
          $('#hi-chart-box').innerHTML = emptyState('chart-line', 'Modelled hourly trend unavailable',
            `The environmental provider could not supply a series for ${pollutant}: ${err.message}. ` +
            'No historical station trend has been fabricated.');
        }
      });
    await Promise.allSettled([archiveTask, liveTask]);
  }

  $('#hi-station').addEventListener('change', () => { syncFiltersToStation(); load(); });
  $('#hi-pollutant').addEventListener('change', load);
  $('#hi-apply').addEventListener('click', load);
  $('#hi-csv').addEventListener('click', () => {
    const station = $('#hi-station').value, pollutant = $('#hi-pollutant').value;
    if (!station || !pollutant) { toast('Select one station and pollutant before export.', 'error'); return; }
    const url = '/api/export/readings.csv' +
      qs({ station_id: station, pollutant });
    downloadFromUrl(url, `station_${station}_${pollutant.replace(/[^a-zA-Z0-9]/g,'_')}_archived.csv`);
  });
  syncFiltersToStation();
  load();
}

/* ================= 5. COMPARISON CENTRE ================= */
async function renderCompare(ctx) {
  const [catalog, summary] = await Promise.all([api('/api/stations'), api('/api/summary')]);
  if (!ctx.alive()) return;
  const pollutants = summary.pollutants.map((p) => p.pollutant);
  ctx.el.innerHTML = `
    <div class="hero-row">
      <div><h2>Comparison Centre</h2><p>Values come from the government snapshot. Units were not recorded, so compare values only within the same pollutant.</p></div>
      <div class="segmented" id="cmp-mode" role="tablist">
        <button data-mode="stations" class="active">Stations</button>
        <button data-mode="cities">Cities</button>
        <button data-mode="pollutants">Pollutants at a station</button>
      </div>
    </div>
    <div id="cmp-body"></div>`;

  const body = $('#cmp-body');
  const stationsWithData = catalog.stations.filter((s) => Object.keys(s.pollutants).length);
  const pollutantSelect = `<div class="field"><label for="cmp-pol">Pollutant</label><select id="cmp-pol" class="select">${pollutants.map((p) => `<option>${esc(p)}</option>`).join('')}</select></div>`;

  function stationMode() {
    body.innerHTML = `
      <div class="grid g-main">
        <div class="card">
          <div class="toolbar">${pollutantSelect}
            <button class="btn primary" id="cmp-run">${icon('git-compare')}Compare selected</button></div>
          <p class="small muted" style="margin-top:12px">Select up to 8 stations that have readings for this pollutant.</p>
          <div id="cmp-list" class="checks" style="margin-top:12px;max-height:280px;overflow:auto"></div>
        </div>
        <div class="card"><div class="card-head"><div><h2>Mean by station</h2><p>Average of archived readings</p></div></div>
          <div class="chart-box" id="cmp-chart"><div class="empty" style="border:0">${icon('git-compare')}<p>Select stations and press Compare.</p></div></div></div>
      </div>
      <div id="cmp-table" class="gap-top"></div>`;
    drawList();
    $('#cmp-pol').addEventListener('change', drawList);
    $('#cmp-run').addEventListener('click', runCompare);
    drawIcons();
  }

  function drawList() {
    const pol = $('#cmp-pol').value;
    const eligible = stationsWithData.filter((s) => s.pollutants[pol]);
    const box = $('#cmp-list');
    box.innerHTML = eligible.length
      ? eligible.map((s) => `<label class="check"><input type="checkbox" value="${s.id}">${esc(s.name)}</label>`).join('')
      : emptyState('inbox', 'No stations', `No archived readings for ${pol}.`);
    box.querySelectorAll('input').forEach((input) => input.addEventListener('change', () => {
      const checked = box.querySelectorAll('input:checked').length;
      if (checked > 8) { input.checked = false; toast('Compare up to 8 stations at a time.', 'error'); }
    }));
  }

  async function runCompare() {
    const ids = [...document.querySelectorAll('#cmp-list input:checked')].map((i) => i.value);
    const pol = $('#cmp-pol').value;
    if (!ids.length) { toast('Select at least one station.', 'error'); return; }
    $('#cmp-table').innerHTML = busy('Comparing');
    try {
      const result = await api('/api/stations/compare' + qs({ station_ids: ids.join(','), pollutant: pol }));
      if (!ctx.alive()) return;
      const rows = result.stations;
      if (!rows.length) { $('#cmp-table').innerHTML = emptyState('inbox', 'No comparable readings', 'The selected stations have no numeric values for this pollutant.'); return; }
      drawBars($('#cmp-chart'), rows.map((r) => r.name), rows.map((r) => r.mean_value), rows.map((_, i) => PALETTE[i % PALETTE.length]), `Mean ${pol}`, { horizontal: true, yTitle: 'Mean (unit not recorded)' });
      $('#cmp-table').innerHTML = table([
        { key: 'name', label: 'Station' }, { key: 'city', label: 'City' },
        { key: 'n', label: 'Readings', num: true },
        { label: 'Mean', num: true, render: (r) => num(r.mean_value, 2) },
        { label: 'Min', num: true, render: (r) => num(r.min_value, 2) },
        { label: 'Max', num: true, render: (r) => num(r.max_value, 2) },
        { label: 'Latest', render: (r) => esc(shortTime(r.latest)) },
      ], rows);
      if (rows.length === 1) toast('Only one station selected: nothing to compare against.');
    } catch (err) { $('#cmp-table').innerHTML = unavailable(err.message); }
  }

  function cityMode() {
    body.innerHTML = `
      <div class="card"><div class="toolbar">${pollutantSelect}</div>
        <p class="small muted" style="margin-top:12px">City value = average of its station means for the chosen pollutant. Units not recorded; this is an orientation summary, not a regulatory average.</p></div>
      <div class="grid g-main gap-top">
        <div class="card"><div class="card-head"><div><h2>Cities ranked by mean</h2></div></div><div class="chart-box tall" id="cmp-chart"></div></div>
        <div class="card"><div class="card-head"><div><h2>Table</h2></div></div><div id="cmp-table"></div></div>
      </div>`;
    const draw = () => {
      const pol = $('#cmp-pol').value;
      const groups = {};
      stationsWithData.forEach((s) => {
        const stat = s.pollutants[pol];
        if (!stat || stat.mean === null || stat.mean === undefined) return;
        const key = `${s.city}, ${s.state}`;
        groups[key] = groups[key] || { city: key, sum: 0, stations: 0, readings: 0 };
        groups[key].sum += Number(stat.mean);
        groups[key].stations += 1;
        groups[key].readings += stat.n;
      });
      const rows = Object.values(groups).map((g) => ({ city: g.city, mean_value: g.sum / g.stations, stations: g.stations, readings: g.readings }))
        .sort((a, b) => b.mean_value - a.mean_value);
      if (!rows.length) { $('#cmp-chart').innerHTML = emptyState('inbox', 'No city data', `No numeric ${pol} values in the archive.`); $('#cmp-table').innerHTML = ''; return; }
      drawBars($('#cmp-chart'), rows.map((r) => r.city), rows.map((r) => r.mean_value), rows.map((_, i) => PALETTE[i % PALETTE.length]), `Mean ${pol}`, { horizontal: true, yTitle: 'Mean (unit not recorded)' });
      $('#cmp-table').innerHTML = table([
        { key: 'city', label: 'City' }, { key: 'stations', label: 'Stations', num: true }, { key: 'readings', label: 'Readings', num: true },
        { label: 'Mean', num: true, render: (r) => num(r.mean_value, 2) },
      ], rows);
    };
    $('#cmp-pol').addEventListener('change', draw);
    draw();
  }

  function pollutantMode() {
    const withPollutants = catalog.stations.filter((s) => Object.keys(s.pollutants).length);
    if (!withPollutants.length) { body.innerHTML = emptyState('inbox', 'No station data', 'No archived station has readings.'); return; }
    body.innerHTML = `
      <div class="card"><div class="toolbar">
        <div class="field grow"><label for="cmp-station">Station</label><select id="cmp-station" class="select">${withPollutants.map((s) => `<option value="${s.id}">${esc(s.name)} — ${esc(s.city)}</option>`).join('')}</select></div>
      </div>
      ${notice('warn', 'Pollutants use different units and health reference scales, and units were not recorded at import. Bar heights are shown for orientation only. Do not read them as comparable risk.')}</div>
      <div class="grid g-main gap-top">
        <div class="card"><div class="card-head"><div><h2>Mean by pollutant</h2></div></div><div class="chart-box tall" id="cmp-chart"></div></div>
        <div class="card"><div class="card-head"><div><h2>Table</h2></div></div><div id="cmp-table"></div></div>
      </div>`;
    const draw = () => {
      const station = withPollutants.find((s) => String(s.id) === $('#cmp-station').value);
      const rows = Object.entries(station.pollutants).map(([p, st]) => ({ pollutant: p, n: st.n, mean_value: st.mean, latest: st.latest, earliest: st.earliest }));
      drawBars($('#cmp-chart'), rows.map((r) => r.pollutant), rows.map((r) => r.mean_value), rows.map((r) => POLLUTANT_COLORS[r.pollutant] || PALETTE[0]), 'Mean', { yTitle: 'Mean (unit not recorded)' });
      $('#cmp-table').innerHTML = table([
        { key: 'pollutant', label: 'Pollutant' }, { key: 'n', label: 'Readings', num: true },
        { label: 'Mean', num: true, render: (r) => num(r.mean_value, 2) },
        { label: 'Earliest', render: (r) => esc(shortTime(r.earliest)) }, { label: 'Latest', render: (r) => esc(shortTime(r.latest)) },
      ], rows);
    };
    $('#cmp-station').addEventListener('change', draw);
    draw();
  }

  const modes = { stations: stationMode, cities: cityMode, pollutants: pollutantMode };
  const setMode = (mode) => {
    destroyCharts();
    document.querySelectorAll('#cmp-mode button').forEach((b) => b.classList.toggle('active', b.dataset.mode === mode));
    modes[mode]();
  };
  document.querySelectorAll('#cmp-mode button').forEach((b) => b.addEventListener('click', () => setMode(b.dataset.mode)));
  setMode('stations');
}

/* ================= 6. PREDICTION CENTRE ================= */
async function renderPredict(ctx) {
  const L = state.location;
  ctx.el.innerHTML = `
    <div class="grid g-main">
      <div class="card">
        <div class="card-head"><div><h2>Location for prediction</h2>
          <p>Runs the existing experimental pipeline: modelled Open-Meteo/CAMS inputs, the 32-feature contract, and our saved XGBoost model.</p></div></div>
        <div class="stat-row">
          <div class="field"><label for="pr-lat">Latitude</label><input class="input mono" id="pr-lat" value="${L.latitude}" inputmode="decimal"><div class="field-error" id="pr-lat-err"></div></div>
          <div class="field"><label for="pr-lon">Longitude</label><input class="input mono" id="pr-lon" value="${L.longitude}" inputmode="decimal"><div class="field-error" id="pr-lon-err"></div></div>
        </div>
        <p class="small muted" style="margin-top:6px"><strong>Current selection:</strong> ${esc(locationDescription(L))}<br>${esc(locationPrecisionNote(L))}</p>
        <div style="margin-top:16px;display:flex;gap:10px;flex-wrap:wrap">
          <button class="btn primary" id="pr-run">${icon('brain')}Run one-hour-ahead forecast</button>
          <button class="btn" id="pr-use">${icon('map-pin')}Use current location</button>
        </div>
      </div>
      <div class="card" id="pr-model"><div class="card-head"><div><h2>Model identification</h2><p>From project file status</p></div></div>${busy()}</div>
    </div>
    <div class="card gap-top">
      <div class="card-head"><div><h2>Forecast at a named government monitoring station</h2>
        <p>Choose a city and an archived station to use its exact saved coordinates for an experimental next-hour PM2.5 forecast.</p></div>
        ${badge('Nationwide station directory', 'teal')}</div>
      <div class="toolbar">
        <div class="field"><label for="pr-station-city">City</label><select id="pr-station-city" class="select"><option value="">Loading cities…</option></select></div>
        <div class="field grow"><label for="pr-station">Monitoring station</label>
          <select id="pr-station" class="select" disabled><option value="">Loading archived stations…</option></select></div>
        <button type="button" class="btn primary" id="pr-station-choose" disabled>${icon('brain')}Forecast at selected station</button>
      </div>
      <p id="pr-station-info" class="small muted" style="margin-top:10px">Stations are archive coordinates, not verified live sensor readings. Modelled inputs may have grid resolution coarser than station spacing. The 50 km coverage rule still applies.</p>
    </div>
    <div class="card gap-top">
      <div class="card-head"><div><h2>Choose a specific map coordinate</h2>
        <p>Click the map or drag the pin to choose a specific location near the selected city or station. Then choose <strong>Use selected map point</strong>.</p></div>
        ${badge('Coordinate selection', 'teal')}</div>
      <div id="pr-picker-map" class="forecast-location-map" aria-label="Map for choosing latitude and longitude"></div>
      <div class="toolbar" style="margin-top:14px">
        <div class="field grow"><div class="small muted" id="pr-point-detail">Initial point: ${esc(locationDescription(L))}</div></div>
        <button class="btn primary" id="pr-apply">${icon('map-pin')}Use selected map point</button>
      </div>
      <p class="small muted">${esc(locationPrecisionNote(L))} Clicking a coordinate does not create a new air-quality sensor reading. Open-Meteo/CAMS can represent a larger model grid area.</p>
    </div>
    <div id="pr-result" class="gap-top"></div>`;

  api('/api/system/status').then((sys) => {
    if (!ctx.alive()) return;
    const bundle = sys.artifacts.find((a) => a.id === 'xgboost_model');
    $('#pr-model').innerHTML = `<div class="card-head"><div><h2>Model identification</h2><p>From project file status</p></div></div>
      <div class="stat-row"><div><div class="label">Model</div><div class="value" style="font-size:20px">XGBoost</div></div>
      <div><div class="label">Outputs</div><div class="value" style="font-size:20px">PM2.5</div></div></div>
      <p class="small" style="margin-top:12px">Saved bundle: ${bundle?.available ? badge('Found: ' + bundle.found[0], 'ok') : badge('Not found in project folder', 'bad')}</p>
      <p class="small muted" style="margin-top:10px">The bundled local XGBoost model runs directly on this computer when scikit-learn and xgboost are installed. The deployed API is only a fallback when the model file is absent. Predictions remain experimental.</p>`;
    drawIcons();
  }).catch((err) => { if (ctx.alive()) $('#pr-model').innerHTML = unavailable(err.message, 'Status unavailable'); });

  // Real MySQL monitoring station coordinates are selectable nationwide.
  // They are inputs to modelled environmental forecasting, NOT a live sensor stream.
  api('/api/stations').then(({ stations: archiveStations }) => {
    if (!ctx.alive()) return;
    const withCoordinates = (archiveStations || []).filter(StationDirectory.valid);
    const cityGroups = StationDirectory.cities(withCoordinates);
    const cityControl = $('#pr-station-city');
    const stationControl = $('#pr-station');
    cityControl.innerHTML = '<option value="">All archived cities</option>' +
      cityGroups.map(c => `<option value="${esc(c.key)}">${esc(c.city)}, ${esc(c.state)} (${c.count})</option>`).join('');
    cityControl.value = StationDirectory.preferredCity(withCoordinates, L);
    function updateStationOptions() {
      const matching = StationDirectory.filter(withCoordinates, { cityKey: cityControl.value });
      stationControl.disabled = !matching.length;
      stationControl.innerHTML = '<option value="">Choose a specific station</option>' +
        matching.map(s => `<option value="${s.id}">${esc(s.name)} — ${esc(s.city)}, ${esc(s.state)}</option>`).join('');
      const selectedId = Number(state.location.station_id);
      if (matching.some(s => Number(s.id) === selectedId)) stationControl.value = String(selectedId);
      $('#pr-station-choose').disabled = !stationControl.value;
      $('#pr-station-info').textContent = `${matching.length} stations in the selected scope; ${withCoordinates.length} archived stations have coordinates. Select a station to view its exact coordinates. The prediction uses modelled inputs, not its archived sensor data.`;
    }
    cityControl.addEventListener('change', updateStationOptions);
    stationControl.addEventListener('change', () => {
      const s = withCoordinates.find(st => Number(st.id) === Number(stationControl.value));
      $('#pr-station-choose').disabled = !s;
      if (s) $('#pr-station-info').textContent =
        `${s.name}, ${s.city}: ${Number(s.latitude).toFixed(6)}, ${Number(s.longitude).toFixed(6)}. Archived station coordinates; the PM2.5 inference uses modelled environmental inputs and the 50 km training-site rule.`;
    });
    $('#pr-station-choose').addEventListener('click', () => {
      const s = withCoordinates.find(st => Number(st.id) === Number(stationControl.value));
      if (!s) return;
      state.location = StationDirectory.asLocation(s);
      saveJSON('airsense.location', state.location);
      state.pendingStationForecastId = Number(s.id);
      route();
    });
    updateStationOptions();
  }).catch(err => {
    if (!ctx.alive()) return;
    $('#pr-station-city').innerHTML = '<option value="">Station archive unavailable</option>';
    $('#pr-station').innerHTML = '<option value="">Manual coordinate entry still works</option>';
    $('#pr-station-info').textContent = 'Station directory cannot load: ' + String(err.message || 'MySQL unavailable') + '. You can still use the coordinate picker.';
  });

  let selectedPoint = { label: L.label, latitude: Number(L.latitude), longitude: Number(L.longitude),
    type: L.type || 'geocoded_place', station_id: L.station_id || null, city: L.city || null };
  let forecastMap = null;
  let forecastPin = null;
  const updatePoint = (latitude, longitude) => {
    if (!insideIndiaBounds(latitude, longitude)) {
      toast(INDIA_COORD_ERROR, 'error');
      if (forecastPin) forecastPin.setLatLng([selectedPoint.latitude, selectedPoint.longitude]);
      return;
    }
    selectedPoint = { label: `Selected map point near ${L.city || L.label.split(',')[0]} (${latitude.toFixed(5)}, ${longitude.toFixed(5)})`,
      latitude, longitude, type: 'map_point', city: L.city || null };
    $('#pr-lat').value = latitude.toFixed(5);
    $('#pr-lon').value = longitude.toFixed(5);
    $('#pr-point-detail').textContent = `Map pin: ${latitude.toFixed(5)}, ${longitude.toFixed(5)} · click Use selected map point to apply.`;
    if (forecastPin) forecastPin.setLatLng([latitude, longitude]);
  };
  if (window.L) {
    forecastMap = window.L.map('pr-picker-map', { scrollWheelZoom: false }).setView([L.latitude, L.longitude], 12);
    window.L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors', maxZoom: 19
    }).addTo(forecastMap);
    forecastPin = window.L.marker([L.latitude, L.longitude], { draggable: true }).addTo(forecastMap);
    forecastPin.bindPopup('Drag this pin, or click another point, to select coordinates.');
    forecastMap.on('click', (event) => updatePoint(event.latlng.lat, event.latlng.lng));
    forecastPin.on('dragend', () => {
      const pos = forecastPin.getLatLng();
      updatePoint(pos.lat, pos.lng);
    });
    setTimeout(() => { if (ctx.alive()) forecastMap.invalidateSize(); }, 170);
  } else {
    $('#pr-picker-map').textContent = 'Interactive map tiles are unavailable. Latitude/longitude entry above still works.';
  }
  const coordFromInputs = () => {
    const latitude = validCoord($('#pr-lat').value, -90, 90);
    const longitude = validCoord($('#pr-lon').value, -180, 180);
    if (latitude === null || longitude === null || !insideIndiaBounds(latitude, longitude)) {
      toast(INDIA_COORD_ERROR, 'error'); return null;
    }
    return { latitude, longitude };
  };
  $('#pr-apply').addEventListener('click', () => {
    const coords = coordFromInputs();
    if (!coords) return;
    // If fields differ from the last selected map pin, treat them as typed
    // coordinates to avoid attaching a stale locality label.
    const samePoint = Math.abs(coords.latitude - selectedPoint.latitude) < .00001
      && Math.abs(coords.longitude - selectedPoint.longitude) < .00001;
    setLocation({ ...selectedPoint, ...coords,
      label: samePoint ? selectedPoint.label :
        `Manual coordinates (${coords.latitude.toFixed(5)}, ${coords.longitude.toFixed(5)})`,
      type: samePoint ? selectedPoint.type : 'manual_coordinates',
      station_id: samePoint ? (selectedPoint.station_id || L.station_id || null) : null });
  });
  $('#pr-use').addEventListener('click', () => {
    $('#pr-lat').value = L.latitude; $('#pr-lon').value = L.longitude;
    selectedPoint = { label: L.label, latitude: Number(L.latitude), longitude: Number(L.longitude),
      type: L.type || 'geocoded_place', station_id: L.station_id || null, city: L.city || null };
    $('#pr-point-detail').textContent = `Initial point: ${locationDescription(L)}`;
    if (forecastPin) { forecastPin.setLatLng([L.latitude,L.longitude]); forecastMap.setView([L.latitude,L.longitude],12); }
    ['#pr-lat', '#pr-lon'].forEach((s) => $(s).classList.remove('invalid'));
    ['#pr-lat-err', '#pr-lon-err'].forEach((s) => { $(s).textContent = ''; });
  });
  $('#pr-run').addEventListener('click', runPrediction);

  // A deliberate station-map forecast action runs only for the selected station.
  // The server still applies the project-defined 50 km coverage rule.
  if (state.pendingStationForecastId) {
    const pendingId = Number(state.pendingStationForecastId);
    state.pendingStationForecastId = null;
    if (L.type === 'archived_station' && Number(L.station_id) === pendingId) {
      runPrediction();
    }
  }

  async function runPrediction() {
    const lat = validCoord($('#pr-lat').value, -90, 90);
    const lon = validCoord($('#pr-lon').value, -180, 180);
    $('#pr-lat').classList.toggle('invalid', lat === null);
    $('#pr-lon').classList.toggle('invalid', lon === null);
    $('#pr-lat-err').textContent = lat === null ? 'Enter a latitude from −90 to 90.' : '';
    $('#pr-lon-err').textContent = lon === null ? 'Enter a longitude from −180 to 180.' : '';
    if (lat === null || lon === null) return;
    if (!insideIndiaBounds(lat, lon)) {
      $('#pr-result').innerHTML = notice('bad', esc(INDIA_COORD_ERROR));
      return;
    }
    const out = $('#pr-result');
    out.innerHTML = `<div class="card">${busy('Running our XGBoost pipeline. A local saved XGBoost model is preferred over the remote API.')}</div>`;
    try {
      const r = await api('/api/predict' + qs({ lat, lon }));
      if (!ctx.alive()) return;
      out.innerHTML = notice('info', `<strong>Forecast coordinate:</strong> ${num(lat, 5)}, ${num(lon, 5)}.
        This estimate is for modelled inputs around these coordinates, not an average for the entire city or a verified measurement at the pin.`)
        + predictionHtml(r);
      drawIcons();
    } catch (err) {
      if (!ctx.alive()) return;
      out.innerHTML = notice('bad', `<strong>No forecast was generated.</strong> ${esc(err.message)}
        <br><span class="small">A forecast is never estimated or substituted when inputs or the model are unavailable.</span>`);
    }
  }
}

function predictionHtml(r) {
  const coverage = r.site_coverage || {};
  const alert = r.alert;
  const alertKind = alert ? ({ watch: 'warn', change: 'info' }[alert.category] || 'ok') : 'info';
  const coverageBadge = coverage.outside_evaluated_coverage
    ? badge(`${num(coverage.distance_km, 0)} km — outside evaluated coverage`, 'bad')
    : badge(`${num(coverage.distance_km, 1)} km from nearest training site`, 'ok');
  return `
    <div class="grid g-main">
      <div class="card" style="background:linear-gradient(180deg,#ffffff,#F3FBFA)">
        <div class="label">Our XGBoost · next-hour PM2.5</div>
        <div class="value" style="font-size:52px;color:var(--teal)">${num(r.predicted_pm25_ugm3)}<small>${UNIT}</small></div>
        <p class="small muted">Input ${esc(shortTime(r.input_time_ist))} IST → forecast ${esc(shortTime(r.target_time_ist))} IST</p>
        <p class="small" style="margin-top:8px">${badge(r.execution || 'XGBoost', 'teal')}</p>
        <div class="stat-row gap-top">
          <div><div class="label">Modelled input</div><div class="value" style="font-size:20px">${num(r.input_pm25_modelled)}<small>${UNIT}</small></div></div>
          <div><div class="label">Predicted change</div><div class="value" style="font-size:20px">${r.predicted_change > 0 ? '+' : ''}${num(r.predicted_change)}<small>${UNIT}</small></div></div>
        </div>
        <div style="margin-top:16px">${coverageBadge}</div>
        ${r.alert_error ? notice('info', `Not enough compatible recent history for a comparison: ${esc(r.alert_error)}`) : ''}
        ${alert ? notice(alertKind, `<strong>${esc(alert.status)}.</strong> ${esc(alert.detail)}`) : ''}
      </div>
      <div class="card">
        <div class="card-head"><div><h2>Context</h2><p>Relative to recent modelled levels</p></div></div>
        <div class="stat-row">
          <div><div class="label">Recent typical</div><div class="value" style="font-size:20px">${alert ? num(alert.median) : '—'}</div></div>
          <div><div class="label">90th percentile</div><div class="value" style="font-size:20px">${alert ? num(alert.upper_90th) : '—'}</div></div>
          <div><div class="label">Higher than</div><div class="value" style="font-size:20px">${alert ? num(alert.higher_than_percent, 0) + '%' : '—'}</div></div>
        </div>
        <p class="small muted" style="margin-top:14px">Feature contract: <strong>${r.feature_count}</strong> features, in the saved model's order.</p>
        ${r.estimated_fields?.length ? notice('warn', `Estimated historical fields: ${esc(r.estimated_fields.join(', '))}. Confidence is limited.`) : ''}
        ${notice('info', esc(r.disclaimer))}
      </div>
    </div>
    <div class="card gap-top">
      <details>
        <summary style="cursor:pointer;font-weight:600">Inspect the ${r.feature_count} model inputs and their origins</summary>
        <div class="table-wrap gap-top" style="max-height:380px"><table class="feature-table"><thead><tr><th>Feature</th><th class="num">Value</th><th>Origin</th></tr></thead><tbody>
          ${r.features.map((f) => `<tr><td class="mono">${esc(f.name)}</td><td class="num">${num(f.value, 3)}</td><td class="small muted">${esc(f.origin)}</td></tr>`).join('')}
        </tbody></table></div>
      </details>
    </div>`;
}

/* ================= 7. ANOMALY DETECTION ================= */
async function renderAnomalies(ctx) {
  const [summary, list] = await Promise.all([api('/api/anomalies/summary'), api('/api/anomalies?limit=1000')]);
  if (!ctx.alive()) return;
  const direction = summary.by_direction || {};
  const assessments = Object.keys(summary.by_assessment || {});
  ctx.el.innerHTML = `
    <div class="grid g-4">
      <div class="card kpi"><div class="label">Flagged observations</div><div class="value">${num(summary.flagged_observations, 0)}</div><div class="sub">Hourly test-set flags</div></div>
      <div class="card kpi"><div class="label">Episodes</div><div class="value">${num(summary.episodes, 0)}</div><div class="sub">Consecutive flagged hours grouped</div></div>
      <div class="card kpi"><div class="label">Spike episodes</div><div class="value">${num(direction['Pollution spike'] || 0, 0)}</div><div class="sub">Higher than forecast</div></div>
      <div class="card kpi"><div class="label">Drop episodes</div><div class="value">${num(direction['Pollution drop'] || 0, 0)}</div><div class="sub">Lower than forecast</div></div>
    </div>
    ${notice('warn', `<strong>Candidates for human review, not confirmed events.</strong> ${esc(summary.status_note)}`)}
    <div class="card gap-top">
      <div class="toolbar">
        <div class="field grow"><label for="an-q">Search</label><input id="an-q" class="input" placeholder="Site coordinates, episode number or assessment" autocomplete="off"></div>
        <div class="field"><label for="an-dir">Direction</label><select id="an-dir" class="select"><option value="">All directions</option><option>Pollution spike</option><option>Pollution drop</option></select></div>
        <div class="field"><label for="an-ass">Assessment</label><select id="an-ass" class="select"><option value="">All assessments</option>${assessments.map((a) => `<option>${esc(a)}</option>`).join('')}</select></div>
        <button class="btn" id="an-csv">${icon('download')}Export filtered CSV</button>
      </div>
      <p class="small muted" id="an-count" style="margin-top:12px"></p>
      <div id="an-table" style="margin-top:12px"></div>
    </div>`;

  const columns = [
    { key: 'episode_id', label: 'Episode' },
    { label: 'Site (lat, lon)', render: (r) => `<span class="mono">${num(r.latitude, 4)}, ${num(r.longitude, 4)}</span>` },
    { key: 'start', label: 'Start' }, { key: 'end', label: 'End' },
    { key: 'flagged_hours', label: 'Hours', num: true },
    { label: 'Direction', render: (r) => badge(r.direction, r.direction === 'Pollution spike' ? 'warn' : 'blue') },
    { label: 'Mean actual', num: true, render: (r) => num(r.mean_actual_pm25_ugm3) },
    { label: 'Mean predicted', num: true, render: (r) => num(r.mean_predicted_pm25_ugm3) },
    { label: 'Max |error|', num: true, render: (r) => num(r.max_absolute_error_ugm3) },
    { key: 'episode_assessment', label: 'Assessment' },
  ];
  let visible = [];
  function apply() {
    const q = $('#an-q').value.trim().toLowerCase();
    const dir = $('#an-dir').value;
    const ass = $('#an-ass').value;
    visible = list.episodes.filter((e) => (!dir || e.direction === dir) && (!ass || e.episode_assessment === ass)
      && (!q || `${e.site} ${e.episode_id} ${e.episode_assessment}`.toLowerCase().includes(q)));
    $('#an-count').textContent = `${visible.length} of ${list.total} episodes shown. Click a row for its observations.`;
    $('#an-table').innerHTML = table(columns, visible);
    bindRows($('#an-table'), visible, (row) => openEpisode(row.episode_id));
  }
  ['#an-q'].forEach((s) => $(s).addEventListener('input', apply));
  ['#an-dir', '#an-ass'].forEach((s) => $(s).addEventListener('change', apply));
  $('#an-csv').addEventListener('click', () => {
    downloadCSV('anomaly_episodes_filtered.csv', visible, [
      { key: 'episode_id', label: 'episode_id' }, { key: 'site', label: 'site' }, { key: 'start', label: 'start' },
      { key: 'end', label: 'end' }, { key: 'flagged_hours', label: 'flagged_hours' }, { key: 'direction', label: 'direction' },
      { key: 'mean_actual_pm25_ugm3', label: 'mean_actual_pm25_ugm3' }, { key: 'mean_predicted_pm25_ugm3', label: 'mean_predicted_pm25_ugm3' },
      { key: 'max_absolute_error_ugm3', label: 'max_absolute_error_ugm3' }, { key: 'episode_assessment', label: 'episode_assessment' },
      { key: 'scientific_status', label: 'scientific_status' },
    ]);
  });
  apply();
}

async function openEpisode(episodeId) {
  const body = openModal(`Episode ${episodeId}`, `<div class="card" style="box-shadow:none">${busy('Loading observations')}</div>`);
  try {
    const detail = await api(`/api/anomalies/${episodeId}`);
    const e = detail.episode;
    body.innerHTML = `
      <div class="stat-row">
        <div><div class="label">Direction</div><div style="margin-top:6px">${badge(e.direction, e.direction === 'Pollution spike' ? 'warn' : 'blue')}</div></div>
        <div><div class="label">Flagged hours</div><div class="value" style="font-size:20px">${num(e.flagged_hours, 0)}</div></div>
        <div><div class="label">Max |error|</div><div class="value" style="font-size:20px">${num(e.max_absolute_error_ugm3)}<small>${UNIT}</small></div></div>
      </div>
      <p class="small" style="margin-top:14px"><strong>Location:</strong> <span class="mono">${num(detail.latitude, 4)}, ${num(detail.longitude, 4)}</span></p>
      <p class="small" style="margin-top:6px"><strong>Window:</strong> ${esc(shortTime(e.start))} → ${esc(shortTime(e.end))}</p>
      ${notice('warn', `<strong>Assessment:</strong> ${esc(e.episode_assessment)}. ${esc(e.scientific_status)}. Not confirmed; requires human review.`)}
      <div class="chart-box short" style="margin-top:14px"><canvas id="ep-chart"></canvas></div>
      <div class="table-wrap gap-top" style="max-height:260px">${table([
        { label: 'Time', render: (r) => esc(shortTime(r.target_time)) },
        { label: 'Actual', num: true, render: (r) => num(r.actual) },
        { label: 'Predicted', num: true, render: (r) => num(r.predicted) },
        { label: '|Error|', num: true, render: (r) => num(r.absolute_error) },
        { label: 'Direction', key: 'direction' },
      ], detail.observations)}</div>`;
    const obs = detail.observations;
    makeChart($('#ep-chart'), {
      type: 'line',
      data: {
        labels: obs.map((o) => shortTime(o.target_time)),
        datasets: [
          { label: 'Observed', data: obs.map((o) => o.actual), borderColor: '#0D9488', backgroundColor: '#0D9488', tension: 0.3 },
          { label: 'Model forecast', data: obs.map((o) => o.predicted), borderColor: '#2563EB', backgroundColor: '#2563EB', borderDash: [6, 4], tension: 0.3 },
        ],
      },
      options: chartOptions({ scales: { x: { ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 6 }, grid: { display: false } }, y: { title: { display: true, text: UNIT } } } }),
    });
  } catch (err) {
    body.innerHTML = unavailable(err.message, 'Episode unavailable');
  }
}

/* ================= 8. EXPLAINABLE AI ================= */
async function renderExplain(ctx) {
  const [ex, sys] = await Promise.all([api('/api/explainability'), api('/api/system/status')]);
  if (!ctx.alive()) return;
  const artifact = (id) => sys.artifacts.find((a) => a.id === id);
  const card = (title, id, text) => {
    const a = artifact(id);
    return `<div class="card">
      <div class="card-head"><div><h2>${esc(title)}</h2></div>${a?.available ? badge('Available', 'ok') : badge('Not available', 'bad')}</div>
      <p class="small muted">${esc(text)}</p>
      <p class="small" style="margin-top:12px">${a?.available ? `Found: <span class="mono">${esc(a.found.join(', '))}</span>` : 'No saved output was found in the project folder. Nothing has been generated or estimated.'}</p>
    </div>`;
  };
  ctx.el.innerHTML = `
    ${notice('info', '<strong>No new ML results are generated here.</strong> This page only displays saved outputs. Missing outputs are reported, never recreated.')}
    <div class="grid g-3 gap-top">
      ${card('SHAP feature attribution', 'shap', 'SHAP explains an individual prediction by splitting it into contributions from each input feature, relative to the model’s average output.')}
      ${card('Feature importance', 'shap', 'Global importance ranks the 32 model inputs by their average contribution across the test set. It requires the saved SHAP output.')}
      ${card('K-Means clustering', 'kmeans', 'Clustering groups observations with similar pollution, weather and history patterns. It helps to find regimes, not to prove causes.')}
    </div>
    <div class="grid g-main gap-top">
      <div class="card">
        <div class="card-head"><div><h2>How to read these explanations</h2><p>Scientific cautions for interpretation</p></div></div>
        <p class="small" style="line-height:1.7">Attribution shows how the model used its inputs. It does not show that an input physically caused the pollution level. Correlated inputs, such as neighbouring pollutants, can share credit. Explanations are only as reliable as the input data and the model.</p>
        <p class="small muted" style="margin-top:12px;line-height:1.7">The XGBoost model expects a fixed set of 32 features in a fixed order. Any explanation shown here must use that same order so it matches the model that made the prediction.</p>
      </div>
      <div class="card">
        <div class="card-head"><div><h2>To enable these views</h2><p>Add the saved outputs, then reload</p></div></div>
        <ul class="small" style="margin:0;padding-left:18px;line-height:1.8">
          ${ex.missing.length ? ex.missing.map((m) => `<li>${esc(m)}</li>`).join('') : '<li>All listed outputs are present.</li>'}
        </ul>
        <p class="small muted" style="margin-top:12px">Placing a file in the project folder is a manual step. The application does not retrain models or regenerate SHAP or clustering results.</p>
      </div>
    </div>`;
}

/* ================= 9. RESEARCH & REPORTS ================= */
async function renderResearch(ctx) {
  if (PUBLIC_DEMO) return renderResearchPublic(ctx);
  const [notes, stations, summary] = await Promise.all([api('/api/notes'), api('/api/stations/options'), api('/api/summary')]);
  if (!ctx.alive()) return;
  const categories = notes.categories;
  const stationOptions = stations.stations.map((s) => `<option value="${s.id}">${esc(s.name)} — ${esc(s.city)}</option>`).join('');
  ctx.el.innerHTML = `
    <div class="grid g-3">
      <div class="card kpi"><div class="label">Investigation notes</div><div class="value">${num(notes.notes.length, 0)}</div><div class="sub">Saved government investigation notes</div></div>
      <div class="card kpi"><div class="label">Stations</div><div class="value">${num(summary.stations.total, 0)}</div><div class="sub">${num(summary.stations.with_coordinates, 0)} with coordinates</div></div>
      <div class="card kpi"><div class="label">Archived readings</div><div class="value">${num(summary.totals.readings, 0)}</div><div class="sub">Imported snapshot rows, read-only</div></div>
    </div>
    <div class="grid g-main gap-top">
      <div class="card">
        <div class="card-head"><div><h2>Investigation notes</h2><p>Create, edit and delete your own notes. Imported government readings stay read-only.</p></div>
          <button class="btn primary" id="rs-new">${icon('plus')}New note</button></div>
        <div class="toolbar">
          <div class="field grow"><label for="rs-filter">Station</label><select id="rs-filter" class="select"><option value="">All stations</option>${stationOptions}</select></div>
          <div class="field"><label for="rs-cat">Category</label><select id="rs-cat" class="select"><option value="">All categories</option>${categories.map((c) => `<option>${esc(c)}</option>`).join('')}</select></div>
          <button class="btn" id="rs-csv">${icon('download')}Export notes CSV</button>
        </div>
        <p class="small muted" id="rs-count" style="margin-top:12px"></p>
        <div id="rs-table" style="margin-top:10px"></div>
      </div>
      <div class="card">
        <div class="card-head"><div><h2>Data summaries & exports</h2><p>CSV files for analysis</p></div></div>
        <div style="display:flex;flex-direction:column;gap:10px">
          <button class="btn" id="rs-summary">${icon('download')}Station & pollutant summary (CSV)</button>
          <div class="field"><label for="rs-export-station">Readings for one station</label>
            <select id="rs-export-station" class="select">${stationOptions}</select></div>
          <button class="btn" id="rs-readings">${icon('download')}Readings for this station (CSV)</button>
          <button class="btn blue" id="rs-report">${icon('printer')}Print research summary</button>
        </div>
        ${notice('warn', 'Exports keep government values as recorded. Units and averaging periods are not recorded at import.')}
      </div>
    </div>
    <div class="print-only" id="rs-report-print"></div>`;

  let rows = [];
  const columns = [
    { label: 'Station', render: (r) => `<strong>${esc(r.station)}</strong><br><span class="small muted">${esc(r.city)}, ${esc(r.state)}</span>` },
    { label: 'Category', render: (r) => badge(r.category, r.category === 'Follow-up' ? 'warn' : r.category === 'Data quality' ? 'blue' : 'teal') },
    { label: 'Note', render: (r) => esc(r.note.length > 140 ? r.note.slice(0, 140) + '…' : r.note) },
    { label: 'Updated (UTC)', render: (r) => esc(shortTime(r.updated_at_utc)) },
    { label: '', render: (r) => `<div style="display:flex;gap:6px;justify-content:flex-end"><button class="btn sm" data-act="edit" data-id="${r.id}">${icon('pencil')}Edit</button><button class="btn sm danger" data-act="delete" data-id="${r.id}">${icon('trash-2')}</button></div>` },
  ];
  const applyFilters = () => {
    const station = $('#rs-filter').value;
    const cat = $('#rs-cat').value;
    rows = notes.notes.filter((n) => (!station || String(n.station_id) === station) && (!cat || n.category === cat));
    $('#rs-count').textContent = `${rows.length} note${rows.length === 1 ? '' : 's'} shown`;
    $('#rs-table').innerHTML = table(columns, rows);
  };
  $('#rs-filter').addEventListener('change', applyFilters);
  $('#rs-cat').addEventListener('change', applyFilters);
  applyFilters();

  $('#rs-table').addEventListener('click', (event) => {
    const button = event.target.closest('button[data-act]');
    if (!button) return;
    const note = notes.notes.find((n) => String(n.id) === button.dataset.id);
    if (!note) return;
    if (button.dataset.act === 'edit') openNoteForm(note, stations.stations, categories);
    if (button.dataset.act === 'delete') confirmDelete(note);
  });
  $('#rs-new').addEventListener('click', () => openNoteForm(null, stations.stations, categories));
  $('#rs-csv').addEventListener('click', () => downloadCSV('research_notes.csv', rows, [
    { key: 'station', label: 'station' }, { key: 'city', label: 'city' }, { key: 'state', label: 'state' },
    { key: 'category', label: 'category' }, { key: 'note', label: 'note' },
    { key: 'created_at_utc', label: 'created_at_utc' }, { key: 'updated_at_utc', label: 'updated_at_utc' },
  ]));
  $('#rs-summary').addEventListener('click', () => downloadFromUrl('/api/export/summary.csv', 'station_pollutant_summary.csv'));
  $('#rs-readings').addEventListener('click', () => {
    const id = $('#rs-export-station').value;
    downloadFromUrl(`/api/export/readings.csv?station_id=${encodeURIComponent(id)}`, `station_${id}_readings.csv`);
  });
  $('#rs-report').addEventListener('click', () => {
    const notesSummary = categories.map((c) => `${c}: ${notes.notes.filter((n) => n.category === c).length}`).join(' · ');
    $('#rs-report-print').innerHTML = `<div class="card">
      <h2>AirSense India — Research summary</h2>
      <p class="small muted">Generated ${esc(new Date().toISOString().slice(0, 16).replace('T', ' '))} UTC</p>
      <p style="margin-top:12px">Archived government readings: <strong>${num(summary.totals.readings, 0)}</strong> across <strong>${num(summary.stations.total, 0)}</strong> stations (units not recorded at import).</p>
      <p style="margin-top:8px">Investigation notes: <strong>${num(notes.notes.length, 0)}</strong> (${esc(notesSummary)}).</p>
      <p class="small muted" style="margin-top:12px">Modelled, government and ML outputs are reported separately. Anomaly episodes are candidates for review, not confirmed events.</p></div>`;
    window.print();
  });
}

async function renderResearchPublic(ctx) {
  const [stations, summary] = await Promise.all([
    api('/api/stations/options'), api('/api/summary')
  ]);
  if (!ctx.alive()) return;
  const stationOptions = stations.stations.map(s =>
    `<option value="${s.id}">${esc(s.name)} — ${esc(s.city)}</option>`).join('');
  ctx.el.innerHTML = `
    ${notice('info', '<strong>Public read-only demonstration.</strong> You can explore the 570 archived stations and download snapshot records. Investigation notes are available only in the private MySQL edition; public visitors cannot create, edit or delete records.')}
    <div class="grid g-3 gap-top">
      <div class="card kpi"><div class="label">Archived stations</div><div class="value">${num(summary.stations.total,0)}</div></div>
      <div class="card kpi"><div class="label">Archived pollutant records</div><div class="value">${num(summary.totals.readings,0)}</div></div>
      <div class="card kpi"><div class="label">Snapshot imports</div><div class="value">${num(summary.snapshots.length,0)}</div></div>
    </div>
    <div class="card gap-top">
      <div class="card-head"><div><h2>Government archive exports</h2><p>Bundled archived snapshot; original units and averaging periods were not verified.</p></div></div>
      <div class="toolbar">
        <div class="field grow"><label for="rs-public-station">Station</label><select id="rs-public-station" class="select">${stationOptions}</select></div>
        <button class="btn" id="rs-public-download">${icon('download')}Download station snapshot CSV</button>
        <button class="btn" id="rs-public-summary">${icon('download')}Download archive summary CSV</button>
      </div>
    </div>`;
  $('#rs-public-download').addEventListener('click', () => {
    const id = $('#rs-public-station').value;
    downloadFromUrl(`/api/export/readings.csv?station_id=${encodeURIComponent(id)}`,
      `station_${id}_readings.csv`);
  });
  $('#rs-public-summary').addEventListener('click', () =>
    downloadFromUrl('/api/export/summary.csv', 'station_pollutant_summary.csv'));
}

function openNoteForm(note, stations, categories) {
  const editing = Boolean(note);
  const body = openModal(editing ? 'Edit research note' : 'New research note', `
    <div class="field"><label for="nf-station">Station</label>
      <select id="nf-station" class="select" ${editing ? 'disabled' : ''}>${stations.map((s) => `<option value="${s.id}" ${note && note.station_id === s.id ? 'selected' : ''}>${esc(s.name)} — ${esc(s.city)}, ${esc(s.state)}</option>`).join('')}</select></div>
    <div class="field" style="margin-top:14px"><label for="nf-cat">Category</label>
      <select id="nf-cat" class="select">${categories.map((c) => `<option ${note && note.category === c ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select></div>
    <div class="field" style="margin-top:14px"><label for="nf-text">Note</label>
      <textarea id="nf-text" class="textarea" maxlength="2000" placeholder="Describe the observation, data-quality concern or follow-up step">${esc(note?.note || '')}</textarea>
      <div class="small muted" id="nf-count" style="text-align:right"></div><div class="field-error" id="nf-error"></div></div>`,
    `<button class="btn" id="nf-cancel">Cancel</button><button class="btn primary" id="nf-save">${icon('check')}${editing ? 'Save changes' : 'Create note'}</button>`);
  const text = $('#nf-text');
  const count = () => { $('#nf-count').textContent = `${text.value.trim().length} / 2000`; };
  text.addEventListener('input', count);
  count();
  $('#nf-cancel').addEventListener('click', closeModal);
  $('#nf-save').addEventListener('click', async () => {
    const category = $('#nf-cat').value;
    const value = text.value.trim();
    if (!value) { $('#nf-error').textContent = 'Write a note before saving.'; return; }
    if (value.length > 2000) { $('#nf-error').textContent = 'Notes are limited to 2000 characters.'; return; }
    try {
      if (editing) await api(`/api/notes/${note.id}`, { method: 'PUT', json: { category, note: value } });
      else await api('/api/notes', { method: 'POST', json: { station_id: Number($('#nf-station').value), category, note: value } });
      closeModal();
      toast(editing ? 'Note updated' : 'Note created', 'success');
      route();
    } catch (err) { $('#nf-error').textContent = err.message; }
  });
  void body;
}

function confirmDelete(note) {
  openModal('Delete this note?', `<p>This removes the note for <strong>${esc(note.station)}</strong> permanently. Government readings are not affected.</p>`,
    `<button class="btn" id="dn-cancel">Cancel</button><button class="btn danger" id="dn-ok">${icon('trash-2')}Delete note</button>`);
  $('#dn-cancel').addEventListener('click', closeModal);
  $('#dn-ok').addEventListener('click', async () => {
    try {
      await api(`/api/notes/${note.id}`, { method: 'DELETE' });
      closeModal();
      toast('Note deleted', 'success');
      route();
    } catch (err) { toast(err.message, 'error'); }
  });
}

/* ================= 10. SETTINGS ================= */
async function renderSettings(ctx) {
  ctx.el.innerHTML = `
    <div class="grid g-2">
      <div class="card">
        <div class="card-head"><div><h2>Preferences</h2><p>Saved in this browser only</p></div></div>
        <div class="field"><label for="st-density">Density</label>
          <select id="st-density" class="select"><option value="comfortable">Comfortable</option><option value="compact">Compact</option></select></div>
        <label class="check" style="margin-top:16px"><input type="checkbox" id="st-anim"> Chart and page animations</label>
        <div style="margin-top:18px;display:flex;gap:10px;flex-wrap:wrap">
          <button class="btn" id="st-default">${icon('map-pin')}Reset location to Hyderabad</button>
          <button class="btn danger" id="st-clear">${icon('trash-2')}Clear saved preferences</button>
        </div>
      </div>
      <div class="card">
        <div class="card-head"><div><h2>Backend connection</h2><p>Live status from the FastAPI service</p></div>
          <button class="btn sm" id="st-recheck">${icon('refresh-cw')}Re-check</button></div>
        <div id="st-backend">${busy()}</div>
      </div>
    </div>
    <div class="card gap-top">
      <div class="card-head"><div><h2>Data sources</h2><p>Every figure in this app is one of these, labelled accordingly</p></div></div>
      ${table([
        { label: 'Source', render: (r) => `<strong>${esc(r[0])}</strong>` },
        { label: 'Type', render: (r) => badge(r[1], r[2]) },
        { label: 'Description', render: (r) => esc(r[3]) },
      ], [
        ['Government archive (CSV)', 'Government snapshot', 'warn', PUBLIC_DEMO ? 'Read-only bundled archived station data. Units and averaging periods not recorded.' : 'Imported into MySQL. Units and averaging periods not recorded. Not verified sensor data.'],
        ['Open-Meteo / CAMS', 'Modelled', 'blue', 'Modelled hourly air quality. Not a station measurement.'],
        ['Open-Meteo weather', 'Model analysis', 'blue', 'Modelled weather. Not an on-site sensor.'],
        ['Our XGBoost model', 'ML prediction', 'teal', 'One-hour-ahead PM2.5 from the saved model, with its 32-feature contract.'],
        ['Anomaly review files', 'Research candidates', 'teal', 'Recalibrated test-set flags for human review. Not confirmed events.'],
      ].map((r) => [r[0], r[1], r[2], r[3]]))}
    </div>
    <div class="grid g-2 gap-top">
      <div class="card">
        <div class="card-head"><div><h2>Application</h2><p>About this build</p></div></div>
        <p class="small" style="line-height:1.9">Government Air Pollution Intelligence · Final V5.3 public demo<br>Front end: HTML, CSS, vanilla JavaScript, Chart.js, Leaflet, Lucide<br>Back end: Python, FastAPI, bundled read-only station archive</p>
        <p class="small" style="margin-top:12px"><a href="/docs" target="_blank" rel="noopener">Open the API documentation</a></p>
      </div>
      <div class="card">
        <div class="card-head"><div><h2>Refresh data</h2><p>Live services are fetched on each view</p></div></div>
        <p class="small muted">This Government dashboard is the primary presentation interface; legacy Streamlit pages are optional. Nothing in this interface modifies the ML models or their saved artifacts.</p>
        <button class="btn" id="st-refresh" style="margin-top:12px">${icon('refresh-cw')}Reload current view</button>
      </div>
    </div>`;

  $('#st-density').value = state.prefs.density;
  $('#st-anim').checked = !!state.prefs.animations;
  $('#st-density').addEventListener('change', (e) => { state.prefs.density = e.target.value; savePrefs(); applyDensity(); toast('Density updated', 'success'); });
  $('#st-anim').addEventListener('change', (e) => { state.prefs.animations = e.target.checked; savePrefs(); toast('Animation preference saved', 'success'); });
  $('#st-default').addEventListener('click', () => { state.location = { ...DEFAULT_LOCATION }; saveJSON('airsense.location', state.location); toast('Location reset', 'success'); route(); });
  $('#st-clear').addEventListener('click', () => {
    try { localStorage.removeItem('airsense.prefs'); localStorage.removeItem('airsense.location'); } catch { /* ignore */ }
    state.prefs = { density: 'comfortable', animations: true };
    state.location = { ...DEFAULT_LOCATION };
    applyDensity();
    toast('Saved preferences cleared', 'success');
    route();
  });
  $('#st-refresh').addEventListener('click', route);
  $('#st-recheck').addEventListener('click', async () => { await refreshStatus(); renderBackend(); });

  async function renderBackend() {
    $('#st-backend').innerHTML = busy('Checking');
    try {
      const h = await api('/api/health');
      if (!ctx.alive()) return;
      const my = h.archive || h.mysql;
      $('#st-backend').innerHTML = `
        <div class="stat-row">
          <div><div class="label">API</div><div style="margin-top:6px">${badge('Online', 'ok')}</div></div>
          <div><div class="label">${PUBLIC_DEMO ? 'Bundled archive' : 'MySQL'}</div><div style="margin-top:6px">${my.connected ? badge('Connected', 'ok') : badge('Unavailable', 'bad')}</div></div>
        </div>
        ${my.connected ? `<p class="small muted" style="margin-top:12px">Database <span class="mono">${esc(my.database)}</span> · stations ${num(my.counts.stations, 0)} · readings ${num(my.counts.readings, 0)} · snapshots ${num(my.counts.snapshots, 0)} · notes ${num(my.counts.research_notes, 0)}</p>`
          : notice('bad', esc(my.error))}
        <p class="small muted" style="margin-top:10px">Checked ${esc(shortTime(h.time_utc))} UTC</p>`;
    } catch (err) {
      $('#st-backend').innerHTML = unavailable(err.message, 'Backend not reachable');
    }
  }
  renderBackend();
}

/* ---------- preferences ---------- */
function savePrefs() { saveJSON('airsense.prefs', state.prefs); }
function applyDensity() { document.body.classList.toggle('density-compact', state.prefs.density === 'compact'); }

/* ---------- backend status pill ---------- */
async function refreshStatus() {
  const pill = $('#status-pill');
  try {
    const h = await api('/api/health');
    const archiveStatus = h.archive || h.mysql;
    const connected = Boolean(archiveStatus && archiveStatus.connected);
    pill.className = `status-pill ${connected ? 'ok' : 'bad'}`;
    pill.innerHTML = `<span class="dot"></span><span>${connected ? (PUBLIC_DEMO ? 'Backend online · Archive ready' : 'Backend online · MySQL connected') : 'Backend online · Archive unavailable'}</span>`;
  } catch {
    pill.className = 'status-pill bad';
    pill.innerHTML = '<span class="dot"></span><span>Backend offline</span>';
  }
}

/* ---------- page registry ---------- */
const PAGES = {
  overview: renderOverview, map: renderMap, historical: renderHistorical,
  compare: renderCompare, predict: renderPredict, anomalies: renderAnomalies, explain: renderExplain,
  research: renderResearch, settings: renderSettings,
};

/* ---------- boot ---------- */
function init() {
  buildNav();
  applyDensity();
  $('#menu-btn').addEventListener('click', () => { $('#sidebar').classList.toggle('open'); $('#scrim').classList.toggle('show'); });
  $('#scrim').addEventListener('click', closeSidebar);
  $('#modal-close').addEventListener('click', closeModal);
  $('#modal').addEventListener('click', (e) => { if (e.target.id === 'modal') closeModal(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeModal(); });
  window.addEventListener('hashchange', route);
  if (!location.hash) history.replaceState(null, '', '#/overview');
  // Keep Lucide icons drawn after any page or modal update.
  let pending = false;
  new MutationObserver(() => { if (!pending) { pending = true; requestAnimationFrame(() => { pending = false; drawIcons(); }); } })
    .observe(document.body, { childList: true, subtree: true });
  route();
  refreshStatus();
  setInterval(refreshStatus, 60000);
}
init();
