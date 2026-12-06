// Small DOM helpers. Text is always inserted with textContent, never as HTML,
// so station names or provider strings cannot inject markup.
export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === 'class') node.className = value;
    else if (key === 'text') node.textContent = value;
    else if (key.startsWith('on') && typeof value === 'function') node.addEventListener(key.slice(2), value);
    else if (key === 'dataset') Object.assign(node.dataset, value);
    else node.setAttribute(key, value === true ? '' : String(value));
  }
  append(node, children);
  return node;
}

function append(node, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
}

export function clear(node) { node.replaceChildren(); return node; }

// Replace a node's content; null and false children are skipped.
export function fill(node, ...children) {
  node.replaceChildren();
  append(node, children);
  return node;
}

export function fmtNum(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(value)) return 'n/a';
  return Number(value).toLocaleString('en-IN', { maximumFractionDigits: digits, minimumFractionDigits: 0 });
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const TIME_RE = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/;

// Provider times are Indian local time without a zone, so they are formatted
// from the text itself rather than through the browser's time zone.
export function fmtTime(iso, withDate = true) {
  const m = TIME_RE.exec(String(iso || ''));
  if (!m) return 'unknown time';
  const clock = `${m[4]}:${m[5]}`;
  return withDate ? `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]}, ${clock}` : clock;
}

export function timeValue(iso) {
  const m = TIME_RE.exec(String(iso || ''));
  return m ? Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]) : NaN;
}

export function bandChip(band, extra) {
  if (!band) return el('span', { class: 'chip' }, 'No official band');
  return el('span', { class: `chip lv${band.level}` }, band.label, extra ? ` ${extra}` : '');
}

export function skeleton(height = 120) {
  return el('div', { class: 'skeleton', style: `height:${height}px`, 'aria-hidden': 'true' });
}

export function errorBox(message, retry) {
  return el('div', { class: 'error', role: 'alert' },
    el('p', { text: message }),
    retry ? el('button', { class: 'btn quiet', type: 'button', style: 'margin-top:10px', onclick: retry }, 'Try again') : null);
}

export function stateBox(title, text) {
  return el('div', { class: 'state panel' }, el('strong', { text: title }), text);
}

export function store(key, value) {
  try {
    if (value === undefined) return window.localStorage.getItem(key);
    window.localStorage.setItem(key, value);
  } catch { /* storage can be blocked; the page works without it */ }
  return null;
}

// "Delhi, Delhi" reads badly, so a state that repeats the place name is dropped.
export function placeLabel(name, state) {
  return !state || state === name ? name : `${name}, ${state}`;
}

// Model feature names such as Dust_ugm3 become plain pollutant names.
export function plainFeature(name) {
  return String(name).replace(/_ugm3$/, '').replace('PM2_5', 'PM2.5').replace(/_/g, ' ');
}
