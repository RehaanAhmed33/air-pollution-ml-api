import { api } from './api.js';
import { $, $$, store } from './dom.js';
import { initGovernment } from './gov.js';
import { initCitizen } from './citizen.js';
import { initResearcher } from './research.js';

const VIEWS = ['government', 'citizen', 'researcher'];
const started = new Set();
let meta = { researcher_code_required: false };

function applyTheme(mode) {
  if (mode === 'light' || mode === 'dark') document.documentElement.dataset.theme = mode;
  else delete document.documentElement.dataset.theme;
}
applyTheme(store('hawa-theme'));
$('#theme-toggle').addEventListener('click', () => {
  const dark = document.documentElement.dataset.theme === 'dark'
    || (!document.documentElement.dataset.theme && window.matchMedia('(prefers-color-scheme: dark)').matches);
  const next = dark ? 'light' : 'dark';
  applyTheme(next);
  store('hawa-theme', next);
});

function show(view) {
  if (!VIEWS.includes(view)) view = 'government';
  for (const v of VIEWS) {
    $(`#view-${v}`).hidden = v !== view;
    $(`#tab-${v}`).setAttribute('aria-selected', String(v === view));
    $(`#tab-${v}`).tabIndex = v === view ? 0 : -1;
  }
  if (window.location.hash !== `#${view}`) history.replaceState(null, '', `#${view}`);
  store('hawa-view', view);
  if (view === 'citizen') initCitizen();
  if (!started.has(view)) {
    started.add(view);
    if (view === 'government') initGovernment();
    if (view === 'researcher') initResearcher(meta);
  }
}

$$('.roles button').forEach(btn => {
  btn.addEventListener('click', () => show(btn.dataset.view));
  btn.addEventListener('keydown', ev => {
    const i = VIEWS.indexOf(btn.dataset.view);
    const next = ev.key === 'ArrowRight' ? (i + 1) % 3 : ev.key === 'ArrowLeft' ? (i + 2) % 3 : null;
    if (next !== null) { ev.preventDefault(); show(VIEWS[next]); $(`#tab-${VIEWS[next]}`).focus(); }
  });
});
window.addEventListener('hashchange', () => show(window.location.hash.slice(1)));
$('.brand').addEventListener('click', ev => { ev.preventDefault(); show('government'); });

(async () => {
  try { meta = await api('/api/meta'); } catch { /* views report their own errors */ }
  const wanted = window.location.hash.slice(1) || store('hawa-view') || 'government';
  show(wanted);
})();
