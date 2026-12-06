import { el, fmtNum, fmtTime, timeValue } from './dom.js';

const NS = 'http://www.w3.org/2000/svg';
const svg = (tag, attrs = {}) => {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n;
};

function niceTicks(min, max, count = 4) {
  const span = Math.max(max - min, 1e-6);
  const raw = span / count;
  const pow = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map(m => m * pow).find(s => s >= raw) || raw;
  const lo = Math.floor(min / step) * step;
  const hi = Math.ceil(max / step) * step;
  const ticks = [];
  for (let t = lo; t <= hi + step / 2; t += step) ticks.push(Number(t.toFixed(6)));
  return ticks;
}

/**
 * Line chart with hover read-out.
 *  options.times   array of ISO strings
 *  options.values  array of numbers or null
 *  options.points  optional [{time, value, label, color}] drawn after the line
 *  options.unit    text shown in the read-out
 */
export function lineChart(host, { times, values, points = [], unit = '', label = 'Trend' }) {
  host.replaceChildren();
  const pairs = times.map((t, i) => ({ x: timeValue(t), y: values[i], t })).filter(p => Number.isFinite(p.x));
  const valid = pairs.filter(p => p.y !== null && p.y !== undefined && Number.isFinite(p.y));
  if (valid.length < 2) {
    host.append(el('p', { class: 'hint', text: 'Not enough hourly values to draw a trend.' }));
    return;
  }
  const W = 720, H = 250, L = 46, R = 16, T = 14, B = 28;
  const extra = points.map(p => ({ x: timeValue(p.time), y: p.value })).filter(p => Number.isFinite(p.x) && Number.isFinite(p.y));
  const xs = [...valid.map(p => p.x), ...extra.map(p => p.x)];
  const ys = [...valid.map(p => p.y), ...extra.map(p => p.y)];
  const x0 = Math.min(...xs), x1 = Math.max(...xs);
  const ticks = niceTicks(Math.min(...ys), Math.max(...ys));
  const y0 = ticks[0], y1 = ticks[ticks.length - 1];
  const sx = x => L + ((x - x0) / (x1 - x0 || 1)) * (W - L - R);
  const sy = y => T + (1 - (y - y0) / (y1 - y0 || 1)) * (H - T - B);

  const root = svg('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img',
    'aria-label': `${label}. Latest ${fmtNum(valid[valid.length - 1].y)} ${unit}, lowest ${fmtNum(Math.min(...valid.map(p => p.y)))}, highest ${fmtNum(Math.max(...valid.map(p => p.y)))}.` });

  for (const t of ticks) {
    root.append(svg('line', { class: 'grid', x1: L, x2: W - R, y1: sy(t), y2: sy(t) }));
    const txt = svg('text', { class: 'axis', x: L - 8, y: sy(t) + 4, 'text-anchor': 'end' });
    txt.textContent = fmtNum(t, 1);
    root.append(txt);
  }
  const labelCount = 4;
  for (let i = 0; i <= labelCount; i++) {
    const x = x0 + ((x1 - x0) * i) / labelCount;
    const d = new Date(x);
    const iso = `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}-${String(d.getUTCDate()).padStart(2, '0')}T${String(d.getUTCHours()).padStart(2, '0')}:00`;
    const txt = svg('text', { class: 'axis', x: sx(x), y: H - 7, 'text-anchor': i === 0 ? 'start' : i === labelCount ? 'end' : 'middle' });
    txt.textContent = fmtTime(iso);
    root.append(txt);
  }

  // The line is drawn in segments so missing hours leave a visible gap.
  let d = '';
  let started = false;
  for (const p of pairs) {
    if (p.y === null || p.y === undefined || !Number.isFinite(p.y)) { started = false; continue; }
    d += `${started ? 'L' : 'M'}${sx(p.x).toFixed(1)},${sy(p.y).toFixed(1)} `;
    started = true;
  }
  const first = valid[0], last = valid[valid.length - 1];
  root.append(svg('path', { class: 'area-fill', d: `${d} L${sx(last.x)},${sy(y0)} L${sx(first.x)},${sy(y0)} Z` }));
  root.append(svg('path', { class: 'line', d }));

  if (extra.length) {
    const from = valid[valid.length - 1];
    for (const [i, p] of points.entries()) {
      const px = timeValue(p.time);
      if (!Number.isFinite(px) || !Number.isFinite(p.value)) continue;
      root.append(svg('line', { x1: sx(from.x), y1: sy(from.y), x2: sx(px), y2: sy(p.value), stroke: p.color || 'currentColor', 'stroke-width': 2, 'stroke-dasharray': '5 4' }));
      root.append(svg('circle', { cx: sx(px), cy: sy(p.value), r: 5.5, fill: p.color || 'currentColor', stroke: 'var(--paper)', 'stroke-width': 2 }));
      host.dataset.points = String(i + 1);
    }
  }

  const guide = svg('line', { class: 'guide', y1: T, y2: H - B, visibility: 'hidden' });
  const dot = svg('circle', { r: 4.5, fill: 'var(--brand)', stroke: 'var(--paper)', 'stroke-width': 2, visibility: 'hidden' });
  root.append(guide, dot);

  const tip = el('div', { class: 'tip', hidden: true });
  host.append(root, tip);

  root.addEventListener('pointermove', ev => {
    const box = root.getBoundingClientRect();
    const scale = W / box.width;
    const x = x0 + (((ev.clientX - box.left) * scale - L) / (W - L - R)) * (x1 - x0);
    let best = valid[0];
    for (const p of valid) if (Math.abs(p.x - x) < Math.abs(best.x - x)) best = p;
    guide.setAttribute('x1', sx(best.x)); guide.setAttribute('x2', sx(best.x));
    dot.setAttribute('cx', sx(best.x)); dot.setAttribute('cy', sy(best.y));
    guide.setAttribute('visibility', 'visible'); dot.setAttribute('visibility', 'visible');
    tip.hidden = false;
    tip.textContent = `${fmtTime(best.t)}: ${fmtNum(best.y)} ${unit}`;
    tip.style.left = `${(sx(best.x) / W) * 100}%`;
    tip.style.top = `${(sy(best.y) / H) * 100}%`;
  });
  root.addEventListener('pointerleave', () => {
    tip.hidden = true;
    guide.setAttribute('visibility', 'hidden'); dot.setAttribute('visibility', 'hidden');
  });
}

/** Six-segment category track; the segment of the current band is solid. */
export function bandTrack(band) {
  if (!band) return el('div', { class: 'track none', 'aria-hidden': 'true' });
  const segs = [0, 1, 2, 3, 4, 5].map(i => el('i', { class: `lv${i}${i === band.level ? ' on' : ''}` }));
  return el('div', { class: 'track', 'aria-hidden': 'true' }, ...segs);
}
