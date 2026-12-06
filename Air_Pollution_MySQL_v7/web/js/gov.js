import { api } from './api.js';
import { $, $$, el, clear, fmtNum, fmtTime, bandChip, skeleton, errorBox, stateBox, placeLabel } from './dom.js';
import { lineChart, bandTrack } from './charts.js';

const detail = () => $('#gov-detail');
let token = 0;                 // ignores answers that arrive after a newer request
let selected = null;
let stationsLoaded = false;

export function initGovernment() {
  clear(detail()).append(stateBox('Pick an area', 'Choose an area on the left to see its pollutants, trend and the most likely source types.'));

  $$('.seg button').forEach(btn => btn.addEventListener('click', () => {
    $$('.seg button').forEach(b => b.setAttribute('aria-selected', String(b === btn)));
    const stations = btn.dataset.src === 'stations';
    $('#gov-areas').hidden = stations;
    $('#gov-stations').hidden = !stations;
    $('#gov-note').textContent = stations
      ? 'Stations from the archived government snapshot. Their locations are used to look up modelled air quality.'
      : 'Large metropolitan areas, ranked by PM2.5 right now.';
    if (stations && !stationsLoaded) loadStations();
  }));
  $('#station-form').addEventListener('submit', ev => { ev.preventDefault(); loadStations(); });
  loadOverview();
}

async function loadOverview() {
  const list = clear($('#gov-areas'));
  for (let i = 0; i < 6; i++) list.append(skeleton(58));
  try {
    const data = await api('/api/government/overview');
    $('#gov-note').textContent = 'Large metropolitan areas, ranked by PM2.5 right now.';
    clear(list);
    for (const a of data.areas) list.append(areaRow(a));
    list.append(el('p', { class: 'hint', style: 'padding:6px 2px', text: data.selection_note }));
  } catch (err) {
    clear(list).append(errorBox(err.message, loadOverview));
  }
}

function areaRow(a) {
  const level = a.band ? a.band.level : null;
  const btn = el('button', {
    type: 'button', class: `area${level !== null ? ` lv${level}` : ''}`, 'data-id': a.id,
    onclick: () => openReport({ id: a.id, name: placeLabel(a.name, a.state), lat: a.lat, lon: a.lon }),
  },
  el('span', {}, el('b', { text: a.name }), el('small', { text: a.band ? a.band.label : 'No data' })),
  el('span', { class: 'num' }, a.pm25 === null ? 'n/a' : fmtNum(a.pm25, 0), el('small', { text: 'PM2.5' })));
  // The first grid column is the coloured edge drawn by ::before.
  return btn;
}

async function loadStations() {
  const list = clear($('#station-list'));
  list.append(skeleton(58));
  try {
    const data = await api('/api/government/stations', { q: $('#station-q').value.trim(), state: $('#station-state').value, limit: 100 });
    if (!data.available) {
      clear(list).append(el('div', { class: 'error' }, el('p', { text: data.message })));
      return;
    }
    stationsLoaded = true;
    const sel = $('#station-state');
    if (sel.options.length <= 1) data.states.forEach(s => sel.append(el('option', { value: s, text: s })));
    clear(list);
    if (!data.stations.length) { list.append(el('p', { class: 'hint', text: 'No stations match. Try a different name or state.' })); return; }
    for (const s of data.stations) {
      list.append(el('button', {
        type: 'button', class: 'area', 'data-id': `st${s.id}`,
        onclick: () => openReport({ id: `st${s.id}`, name: `${s.name}, ${s.city}`, lat: s.lat, lon: s.lon }),
      }, el('span', {}, el('b', { text: s.name }), el('small', { text: `${s.city}, ${s.state}` })),
      el('span', { class: 'num' }, '', el('small', { text: `${s.readings} records` }))));
    }
    if (data.total_matches > data.stations.length) list.append(el('p', { class: 'hint', text: `Showing ${data.stations.length} of ${data.total_matches}. Narrow the search to see others.` }));
  } catch (err) {
    clear(list).append(errorBox(err.message, loadStations));
  }
}

async function openReport(place) {
  selected = place.id;
  $$('.area').forEach(b => b.setAttribute('aria-current', String(b.dataset.id === String(place.id))));
  const mine = ++token;
  const box = clear(detail());
  box.append(el('div', { class: 'detail-head' }, el('h2', { text: place.name })), skeleton(150), skeleton(260));
  try {
    const data = await api('/api/government/report', { lat: place.lat, lon: place.lon, name: place.name });
    if (mine !== token) return;
    render(data);
  } catch (err) {
    if (mine !== token) return;
    clear(detail()).append(el('div', { class: 'detail-head' }, el('h2', { text: place.name })), errorBox(err.message, () => openReport(place)));
  }
}

function render(d) {
  const pm25 = d.pollutants.find(p => p.name === 'PM2.5');
  const box = clear(detail());
  box.append(el('div', { class: 'detail-head' },
    el('h2', { text: d.location.name }),
    el('p', { class: 'hint', text: `Modelled air for ${fmtTime(d.as_of)} IST` })));

  const chartHost = el('div', { class: 'chart' });
  const picker = el('select', { 'aria-label': 'Pollutant shown in the trend' },
    d.pollutants.map(p => el('option', { value: p.name, text: p.name })));
  const draw = () => {
    const unit = d.pollutants.find(p => p.name === picker.value).unit;
    lineChart(chartHost, { times: d.history.times, values: d.history.series[picker.value] || [], unit, label: `${picker.value} over the last 72 hours` });
  };
  picker.addEventListener('change', draw);

  box.append(el('div', { class: 'hero' },
    el('div', { class: `panel` },
      el('p', { class: 'hint', text: 'PM2.5 now' }),
      el('div', { class: 'big' }, pm25 && pm25.value !== null ? fmtNum(pm25.value, 0) : 'n/a', el('small', { text: 'µg/m³' })),
      el('div', { style: 'margin-top:12px' }, bandChip(pm25 && pm25.band, 'on the CPCB scale')),
      d.pm10_to_pm25_ratio ? el('p', { class: 'hint', style: 'margin-top:10px', text: `PM10 is ${d.pm10_to_pm25_ratio} times PM2.5.` }) : null),
    el('div', { class: 'panel' },
      el('div', { class: 'trend-head' }, el('h3', { text: 'Last 72 hours' }), picker),
      chartHost)));
  draw();

  box.append(el('div', { class: 'cols' },
    el('section', { class: 'panel' }, el('h3', { text: 'Pollutants now' }),
      d.pollutants.map(p => el('div', { class: 'pol-row' },
        el('b', { text: p.name }),
        el('div', {}, bandTrack(p.band)),
        el('div', { class: 'val' }, p.value === null ? 'n/a' : `${fmtNum(p.value)} ${p.unit}`,
          el('small', { text: p.band ? p.band.label : 'No official band' }))))),
    el('section', { class: 'panel' }, el('h3', { text: 'Possible sources' }),
      d.indicators.map(i => el('div', { class: 'cause' },
        el('h4', {}, i.title, i.strength !== 'none' ? el('span', { class: `strength ${i.strength}`, text: i.strength === 'strong' ? 'Strong match' : 'Possible match' }) : null),
        el('ul', {}, i.evidence.map(e => el('li', { text: e }))))),
      el('p', { class: 'caveat', text: d.indicators[0].caveat }))));

  if (d.weather) {
    const w = d.weather;
    const bits = [
      w.wind_speed_kmh != null ? `Wind ${fmtNum(w.wind_speed_kmh)} km/h` : null,
      w.temperature_c != null ? `Temperature ${fmtNum(w.temperature_c)} °C` : null,
      w.humidity_percent != null ? `Humidity ${fmtNum(w.humidity_percent, 0)}%` : null,
      w.precipitation_mm != null ? `Rain ${fmtNum(w.precipitation_mm)} mm` : null,
    ].filter(Boolean);
    box.append(el('div', { class: 'weather', 'aria-label': 'Current weather' }, bits.map(b => el('span', { text: b }))));
  }
  box.append(el('div', { class: 'notes' }, d.notes.map(n => el('p', { text: n }))));
}
