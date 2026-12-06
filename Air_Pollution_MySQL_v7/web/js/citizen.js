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
    el('p', { class: 'small', text: 'You will get one answer: polluted or not polluted.' }));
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
    const polluted = d.verdict === 'polluted';
    v.className = `verdict ${polluted ? 'sky-haze' : 'sky-clear'}`;
    const when = d.basis === 'next-hour forecast' ? `PM2.5 expected around ${fmtNum(d.pm25, 0)} µg/m³ in the next hour.` : `PM2.5 is about ${fmtNum(d.pm25, 0)} µg/m³ right now.`;
    fill(v,
      el('h2', { text: d.headline }),
      el('p', { class: 'lead', text: when }),
      bandChip(d.band, 'on the CPCB scale'),
      d.basis !== 'next-hour forecast' ? el('p', { class: 'small', text: d.note || 'Only the current level is available here.' }) : null,
      el('details', {}, el('summary', { text: 'How this was decided' }),
        el('p', { text: `${label}: ${lat.toFixed(3)}, ${lon.toFixed(3)}. For ${fmtTime(d.for_time)} IST (${d.basis}).` }),
        el('p', { text: d.limitations }),
        d.basis === 'next-hour forecast' && d.note ? el('p', { text: d.note }) : null));
  } catch (err) {
    if (mine !== token) return;
    fail(err.message);
  }
}
