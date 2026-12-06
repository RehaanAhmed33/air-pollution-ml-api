import { api, ApiError } from './api.js';
import { $, el, clear, fmtNum, fmtTime, skeleton, errorBox, placeLabel, plainFeature } from './dom.js';
import { lineChart } from './charts.js';

const POLLUTANTS = ['PM2.5', 'PM10', 'NO₂', 'SO₂', 'O₃', 'CO', 'Dust'];
let meta = null, areas = [], started = false, evidence = null;
let pollutant = 'PM2.5';
let token = 0;

const code = () => { try { return window.sessionStorage.getItem('hawa-code') || ''; } catch { return ''; } };
const saveCode = v => { try { window.sessionStorage.setItem('hawa-code', v); } catch { /* optional */ } };
const authHeaders = () => (code() ? { 'X-Access-Code': code() } : {});

export async function initResearcher(serverMeta) {
  meta = serverMeta;
  if (started) return;
  started = true;
  try { areas = (await api('/api/priority-areas')).areas; } catch { areas = []; }
  if (meta.researcher_code_required && !code()) showGate(); else showBench();
}

function showGate(message) {
  $('#research-bench').hidden = true;
  const gate = clear($('#research-gate'));
  gate.hidden = false;
  gate.className = 'gate panel';
  const input = el('input', { type: 'password', id: 'access-code', autocomplete: 'current-password', required: true });
  const err = el('p', { class: 'error', role: 'alert', hidden: !message }, message || '');
  gate.append(el('h2', { text: 'Researcher access' }),
    el('p', { class: 'hint', style: 'margin-top:6px', text: 'This area is for environmental researchers. Enter the access code you were given.' }),
    el('form', { onsubmit: async ev => {
      ev.preventDefault();
      saveCode(input.value);
      try { await api('/api/research/evidence', {}, authHeaders()); showBench(); }
      catch (e) { saveCode(''); err.hidden = false; err.textContent = e.message; }
    } }, el('label', { for: 'access-code', class: 'sr' }, 'Access code'), input, err, el('button', { class: 'btn', type: 'submit' }, 'Open researcher view')));
}

function showBench() {
  $('#research-gate').hidden = true;
  const bench = clear($('#research-bench'));
  bench.hidden = false;

  const pills = el('div', { class: 'pills', role: 'group', 'aria-label': 'Pollutant' });
  const drawPills = () => {
    clear(pills);
    POLLUTANTS.forEach(p => pills.append(el('button', { type: 'button', 'aria-pressed': String(p === pollutant),
      onclick: () => { pollutant = p; drawPills(); } }, p)));
  };
  drawPills();

  const select = el('select', { id: 'r-area' },
    areas.map(a => el('option', { value: a.id, text: placeLabel(a.name, a.state) })),
    el('option', { value: 'custom', text: 'Other coordinates' }));
  const lat = el('input', { type: 'number', step: 'any', id: 'r-lat', placeholder: '28.6139' });
  const lon = el('input', { type: 'number', step: 'any', id: 'r-lon', placeholder: '77.2090' });
  const custom = el('div', { class: 'two', hidden: true }, el('label', {}, 'Latitude', lat), el('label', {}, 'Longitude', lon));
  select.addEventListener('change', () => { custom.hidden = select.value !== 'custom'; });
  const run = el('button', { class: 'btn', type: 'button' }, 'Forecast next hour');
  const out = el('div', { class: 'result', 'aria-live': 'polite' },
    el('div', { class: 'panel state' }, el('strong', { text: 'Choose a pollutant and a place' }), 'Then run the forecast to compare our model with the baselines.'));

  run.addEventListener('click', () => {
    let place;
    if (select.value === 'custom') {
      if (lat.value === '' || lon.value === '') { clear(out).append(errorBox('Enter both a latitude and a longitude.')); return; }
      place = { name: `${parseFloat(lat.value).toFixed(3)}, ${parseFloat(lon.value).toFixed(3)}`, lat: parseFloat(lat.value), lon: parseFloat(lon.value) };
    } else {
      const a = areas.find(x => x.id === select.value);
      place = { name: placeLabel(a.name, a.state), lat: a.lat, lon: a.lon };
    }
    forecast(out, run, place);
  });

  bench.append(
    el('p', { class: 'hint', text: meta.researcher_code_required
      ? 'Researcher view uses an optional shared access code, not individual accounts or full authorization.'
      : 'Researcher is a view selection, not restricted access. Anyone using this web app can open it unless a shared access code is configured.' }),
    el('section', { class: 'controls panel' },
      el('h2', { text: 'Forecast workbench' }),
      el('div', { style: 'display:grid;gap:6px' }, el('b', { text: 'Pollutant' }), pills),
      el('label', {}, 'Place', select), custom, run,
      el('p', { class: 'hint', text: 'Our trained model forecasts PM2.5. Other pollutants show the provider forecast and a repeat-last-hour baseline.' })),
    el('div', { style: 'display:grid;gap:14px' }, out, el('div', { id: 'evidence-host' })));
  loadEvidence();
}

async function forecast(out, button, place) {
  const mine = ++token;
  button.disabled = true;
  clear(out).append(skeleton(120), skeleton(260));
  try {
    const d = await api('/api/research/forecast', { lat: place.lat, lon: place.lon, pollutant }, authHeaders());
    if (mine !== token) return;
    renderForecast(out, d, place);
  } catch (err) {
    if (mine !== token) return;
    if (err instanceof ApiError && /access code/i.test(err.message)) { saveCode(''); showGate(err.message); return; }
    clear(out).append(errorBox(err.message, () => forecast(out, button, place)));
  } finally {
    if (mine === token) button.disabled = false;
  }
}

function renderForecast(out, d, place) {
  const rungs = [
    { label: 'Repeat last hour', sub: 'Baseline: next hour equals now', value: d.persistence, cls: '' },
    { label: 'Provider forecast', sub: 'Open-Meteo / CAMS model', value: d.provider_forecast, cls: '' },
    d.our_model.available
      ? { label: 'Our XGBoost model', sub: 'Trained on data before 2025', value: d.our_model.value, cls: 'ours' }
      : { label: 'Our XGBoost model', sub: d.our_model.reason, value: null, cls: 'off' },
  ];
  const max = Math.max(...rungs.map(r => r.value || 0), d.current || 0, 1);
  const chartHost = el('div', { class: 'chart' });

  clear(out).append(
    el('section', { class: 'panel' },
      el('div', { class: 'detail-head' },
        el('div', {}, el('h2', { text: `${d.pollutant} at ${place.name}` }),
          el('p', { class: 'hint', text: `Now: ${d.current === null ? 'n/a' : fmtNum(d.current, 1)} ${d.unit} at ${fmtTime(d.as_of, false)} IST. Forecast for ${fmtTime(d.target_time, false)} IST.` })),
        el('span', { class: 'chip', text: 'Modelled single-hour value' })),
      el('div', { class: 'ladder' }, rungs.map(r => el('div', { class: `rung ${r.cls}` },
        el('div', {}, el('b', { text: r.label }), el('small', { text: r.sub })),
        el('div', { class: 'bar' }, r.value === null ? null : el('i', { style: `width:${Math.max(2, (r.value / max) * 100)}%` })),
        el('div', { class: 'v' }, r.value === null ? 'Not available' : `${fmtNum(r.value, 1)} ${d.unit}`))))),
    el('section', { class: 'panel' }, el('h3', { style: 'margin-bottom:8px', text: 'Last 72 hours and the next hour' }), chartHost),
    el('div', { class: 'callout' }, d.notes.map(n => el('p', { text: n })),
      d.our_model.available && d.our_model.estimated_inputs && d.our_model.estimated_inputs.length
        ? el('p', { text: `Inputs estimated from historical records: ${d.our_model.estimated_inputs.map(plainFeature).join(', ')}.` }) : null,
      el('p', { text: `Nearest tested area: ${fmtNum(d.coverage.distance_km, 0)} km away.` })));

  const points = [];
  if (d.provider_forecast !== null) points.push({ time: d.target_time, value: d.provider_forecast, color: 'var(--brand)' });
  if (d.our_model.available) points.push({ time: d.target_time, value: d.our_model.value, color: 'var(--b3)' });
  lineChart(chartHost, { times: d.history.times, values: d.history.values, points, unit: d.unit, label: `${d.pollutant} history` });
}

async function loadEvidence() {
  const host = clear($('#evidence-host'));
  host.append(skeleton(160));
  try {
    evidence = evidence || await api('/api/research/evidence', {}, authHeaders());
  } catch (err) {
    clear(host).append(errorBox(err.message, loadEvidence));
    return;
  }
  const tabs = [['model', 'Model results'], ['impute', 'Imputation check'], ['anom', 'Anomaly review']];
  const body = el('div');
  const bar = el('div', { class: 'tabs2', role: 'tablist' });
  const show = id => {
    [...bar.children].forEach(b => b.setAttribute('aria-selected', String(b.dataset.id === id)));
    clear(body).append(id === 'model' ? modelTable() : id === 'impute' ? imputeTable() : anomalyView());
  };
  tabs.forEach(([id, text]) => bar.append(el('button', { type: 'button', role: 'tab', 'data-id': id, onclick: () => show(id) }, text)));
  clear(host).append(el('section', { class: 'panel', style: 'padding:20px' }, el('h3', { style: 'margin-bottom:10px', text: 'Evidence behind the model' }), bar, body));
  show('model');
}

function modelTable() {
  const rows = evidence.model_comparison;
  const base = rows.find(r => r.model.startsWith('Persistence'));
  return el('div', {},
    el('div', { class: 'scroll' }, el('table', {},
      el('thead', {}, el('tr', {}, ['Model', 'MAE', 'RMSE', 'R²', 'MAE vs repeat-last-hour'].map((t, i) => el('th', { class: i ? 'n' : '', text: t })))),
      el('tbody', {}, rows.map(r => {
        const diff = base ? ((base.mae - r.mae) / base.mae) * 100 : null;
        return el('tr', {}, el('td', { text: r.model }), el('td', { class: 'n', text: fmtNum(r.mae, 3) }), el('td', { class: 'n', text: fmtNum(r.rmse, 3) }),
          el('td', { class: 'n', text: fmtNum(r.r2, 4) }),
          el('td', { class: 'n', text: r === base ? 'baseline' : `${diff >= 0 ? '' : '+'}${fmtNum(-diff, 1).replace('-', '')}% ${diff >= 0 ? 'lower error' : 'higher error'}` }));
      })))),
    el('p', { class: 'hint', style: 'margin-top:10px', text: `${evidence.model_comparison_note} Errors are in µg/m³. A high R² alone is weak evidence for an hourly forecast, because repeating the last hour already scores 0.972.` }));
}

function imputeTable() {
  const rows = evidence.imputation || [];
  if (!rows.length) return el('p', { class: 'hint', text: 'No imputation validation file was found.' });
  return el('div', {},
    el('div', { class: 'scroll' }, el('table', {},
      el('thead', {}, el('tr', {}, ['Variable', 'Test rows', 'Analogue MAE', 'Median MAE', 'Better method'].map((t, i) => el('th', { class: i && i < 4 ? 'n' : '', text: t })))),
      el('tbody', {}, rows.map(r => el('tr', {}, el('td', { text: r.variable }), el('td', { class: 'n', text: fmtNum(r.n_holdout, 0) }),
        el('td', { class: 'n', text: fmtNum(r.knn_mae, 2) }), el('td', { class: 'n', text: fmtNum(r.median_mae, 2) }), el('td', { text: r.preferred })))))),
    el('p', { class: 'hint', style: 'margin-top:10px', text: evidence.imputation_note }));
}

function anomalyView() {
  const a = evidence.anomalies;
  if (!a) return el('p', { class: 'hint', text: 'No anomaly review file was found.' });
  return el('div', {},
    el('p', { text: `${fmtNum(a.episodes, 0)} flagged episodes covering ${fmtNum(a.flagged_hours, 0)} hours.` }),
    el('div', { class: 'weather', style: 'margin:10px 0 14px' }, Object.entries(a.by_assessment).map(([k, v]) => el('span', { text: `${k}: ${v}` }))),
    el('div', { class: 'scroll' }, el('table', {},
      el('thead', {}, el('tr', {}, ['Site', 'Start', 'Direction', 'Actual', 'Predicted', 'Largest error', 'Assessment'].map((t, i) => el('th', { class: i > 2 && i < 6 ? 'n' : '', text: t })))),
      el('tbody', {}, a.largest.map(r => el('tr', {}, el('td', { text: r.site }), el('td', { text: String(r.start).replace('T', ' ').slice(0, 16) }), el('td', { text: r.direction }),
        el('td', { class: 'n', text: fmtNum(r.mean_actual_pm25_ugm3) }), el('td', { class: 'n', text: fmtNum(r.mean_predicted_pm25_ugm3) }),
        el('td', { class: 'n', text: fmtNum(r.max_absolute_error_ugm3) }), el('td', { text: r.episode_assessment })))))),
    el('p', { class: 'hint', style: 'margin-top:10px', text: `Largest 15 shown. ${a.note}` }));
}
