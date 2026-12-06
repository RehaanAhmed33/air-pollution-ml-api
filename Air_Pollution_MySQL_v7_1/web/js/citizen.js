import { api } from './api.js';
import { $, el, clear, fill, fmtNum, fmtTime, bandChip } from './dom.js';

let map = null, marker = null, token = 0, ready = false;
const INDIA = { center: [22.8, 79.5], zoom: 5 };

export function initCitizen() {
  if (ready) { if (map) setTimeout(() => map.invalidateSize(), 50); return; }
  ready = true;
  idle();
  buildMap();
  buildCoordinateForm();
  $('#place-form').addEventListener('submit', onSearch);
}

function buildMap() {
  if (!window.L || window.__leafletFailed) { showFallback(); return; }
  map = L.map('map', { zoomControl: true, minZoom: 4, maxZoom: 14, maxBounds: [[3, 63], [40, 101]] }).setView(INDIA.center, INDIA.zoom);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 14, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  map.on('click', ev => check(ev.latlng.lat, ev.latlng.lng, `Selected point`));
  setTimeout(() => map.invalidateSize(), 50);
}

function showFallback() {
  $('#map-fallback').hidden = false;
  $('#map').hidden = true;
}

function buildCoordinateForm() {
  const lat = el('input', { type: 'number', step: 'any', min: '-90', max: '90', id: 'c-lat', placeholder: '28.6139', 'aria-label': 'Latitude' });
  const lon = el('input', { type: 'number', step: 'any', min: '-180', max: '180', id: 'c-lon', placeholder: '77.2090', 'aria-label': 'Longitude' });
  const form = el('form', { class: 'coords', onsubmit: ev => { ev.preventDefault(); if (lat.value !== '' && lon.value !== '') check(parseFloat(lat.value), parseFloat(lon.value), 'Entered point'); } },
    el('label', {}, 'Latitude', lat), el('label', {}, 'Longitude', lon), el('button', { class: 'btn quiet', type: 'submit' }, 'Check air'));
  const geo = el('button', { class: 'btn quiet', type: 'button', onclick: useMyLocation }, 'Use my location');
  $('#verdict').after(el('div', { class: 'coords-wrap', style: 'grid-column:1/-1' }, form, geo));
}

function useMyLocation() {
  if (!navigator.geolocation) return fail('Your browser cannot share a location. Search for a place instead.');
  navigator.geolocation.getCurrentPosition(
    pos => check(pos.coords.latitude, pos.coords.longitude, 'Your location'),
    () => fail('Location sharing was blocked. Search for a place or click the map instead.'),
    { timeout: 10000 });
}

async function onSearch(ev) {
  ev.preventDefault();
  const q = $('#place-q').value.trim();
  const list = $('#place-results');
  if (q.length < 2) { fail('Type at least two letters of a city or area.'); return; }
  try {
    const data = await api('/api/geocode', { q });
    clear(list);
    if (!data.results.length) { list.append(el('li', { class: 'hint', style: 'padding:8px 10px', text: 'No place found. Try another spelling.' })); list.hidden = false; return; }
    for (const r of data.results) {
      list.append(el('li', {}, el('button', { type: 'button', onclick: () => { list.hidden = true; goTo(r.latitude, r.longitude, r.label); } }, r.label)));
    }
    list.hidden = false;
  } catch (err) { fail(err.message); }
}

function goTo(lat, lon, label) {
  if (map) map.setView([lat, lon], 10);
  check(lat, lon, label);
}

function idle() {
  const v = $('#verdict');
  v.className = 'verdict sky-idle';
  clear(v).append(el('h2', { text: 'Is the air clear?' }),
    el('p', { class: 'lead', text: 'Click anywhere on the map, search for a place, or share your location.' }),
    el('p', { class: 'small', text: 'See a PM2.5 category from the last 24 modelled hours, plus a separate next-hour forecast when available.' }));
}

function fail(message) {
  const v = $('#verdict');
  v.className = 'verdict sky-idle';
  clear(v).append(el('h2', { text: 'No answer yet' }), el('p', { class: 'lead', text: message }));
}

async function check(lat, lon, label) {
  const mine = ++token;
  if (map) {
    if (marker) marker.setLatLng([lat, lon]); else marker = L.marker([lat, lon]).addTo(map);
  }
  const v = $('#verdict');
  v.className = 'verdict sky-idle';
  clear(v).append(el('h2', { text: 'Checking the air' }),
    el('p', { class: 'lead', text: `${label}: ${lat.toFixed(3)}, ${lon.toFixed(3)}` }),
    el('p', { class: 'small', text: 'The forecast model can take up to a minute to wake the first time.' }));
  try {
    const d = await api('/api/citizen/verdict', { lat, lon });
    if (mine !== token) return;
    const above = d.verdict === 'polluted';
    v.className = `verdict ${above ? 'sky-haze' : d.verdict === 'not_polluted' ? 'sky-clear' : 'sky-idle'}`;
    const avg = d.averaging || {};
    const category = avg.available
      ? el('p', { class: 'lead', text: `Last 24 hours: ${fmtNum(d.pm25, 1)} µg/m³ (modelled mean).` })
      : el('p', { class: 'lead', text: `A reliable 24-hour category is unavailable (${fmtNum(avg.valid_hours || 0, 0)}/24 complete hours).` });
    const next = d.forecast || {};
    const forecastText = next.available
      ? `Our XGBoost predicts ${fmtNum(next.predicted_pm25, 1)} µg/m³ for ${fmtTime(next.target_time)} IST (experimental forecast).`
      : next.reason || 'The next-hour XGBoost prediction is unavailable here.';
    fill(v,
      el('h2', { text: avg.available ? `${d.headline} — PM2.5` : 'No 24-hour assessment' }),
      category,
      avg.available ? bandChip(d.band, '24-hour PM2.5 comparison') : null,
      avg.available ? el('p', { class: 'small', text: above
        ? 'The modelled 24-hour PM2.5 mean is above the 60 µg/m³ screening line.'
        : 'The modelled 24-hour PM2.5 mean is at or below 60 µg/m³. This does not mean pollution-free air.' }) : null,
      el('div', { class: 'weather', style: 'margin:12px 0' },
        el('span', { text: d.current_pm25 == null ? 'Current PM2.5: unavailable' : `Current modelled PM2.5: ${fmtNum(d.current_pm25, 1)} µg/m³` })),
      el('p', { class: 'small', text: forecastText }),
      el('details', {}, el('summary', { text: 'Data and assessment details' }),
        el('p', { text: `${label}: ${lat.toFixed(3)}, ${lon.toFixed(3)}. Assessment ends ${fmtTime(d.for_time)} IST.` }),
        el('p', { text: d.limitations }),
        el('p', { text: `XGBoost coverage limit: 50 km from a trained location. Nearest: ${fmtNum(next.nearest_training_site_km, 1)} km.` })));
  } catch (err) {
    if (mine !== token) return;
    fail(err.message);
  }
}
