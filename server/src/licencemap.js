// A licence test's road drawn from its pace notes (src/licences.js; the user, 7 Dec 2026: "some shots of the stages for
// each challenge ... put some effort in presentation"): the shape ACR Remixer gives the road (its pacenote_plan,
// stagegen/build/synth.py, 0.4.5, ported here as it is: each corner's radius from its number, how far it turns from
// long / short, tightening / opening, clothoid ramps in and out, 40 m between notes unless "into" or a number says
// otherwise), as an SVG: the timed section in white, a dashed run-up and run-out, the start and the chequered finish,
// each corner's number at its apex, the crests marked. The app draws the same (client acr_daily/licencemap.py).

const SEVERITY_RADIUS = { 1: [14, 25], 2: [25, 40], 3: [40, 60], 4: [60, 100], 5: [100, 160], 6: [160, 280] };
const DS = 2;

/** The road written as notes -> {k: curvature every 2 m (+ = right), corners: [{i (index at its apex), sev, dir}],
 *  crests: [index]}. */
export function planOf(text) {
  const toks = String(text || '').replace(/,/g, ' ').split(/\s+/).filter(Boolean);
  const k = [], corners = [], crests = [];
  let gap = 40, i = 0, pending = null;
  const straight = (m) => { for (let n = Math.floor(m / DS); n > 0; n--) k.push(0); };
  while (i < toks.length) {
    const t = toks[i++].toLowerCase();
    if (/^\d+(\.\d+)?$/.test(t)) { straight(+t); gap = 0; continue; }
    if (t === 'into') { gap = 0; continue; }
    if (t === 'crest' || t === 'dip') { pending = t; continue; }
    const m = t.match(/^([lr])([1-6])$/);
    if (!m) continue;
    if (gap) straight(gap);
    gap = 40;
    const d = m[1] === 'l' ? -1 : 1, sev = +m[2];
    const mods = new Set();
    while (i < toks.length && ['long', 'short', 'tightens', 'opens'].includes(toks[i].toLowerCase())) mods.add(toks[i++].toLowerCase());
    const [lo, hi] = SEVERITY_RADIUS[sev];
    const r = (lo + hi) / 2;
    let ang = (sev <= 2 ? 110 : 60) * Math.PI / 180;
    ang *= mods.has('long') ? 1.6 : mods.has('short') ? 0.5 : 1;
    const arc = r * ang;
    const ramp = Math.min(Math.max(0.25 * arc, 10), 60);
    const nR = Math.max(Math.floor(ramp / DS), 1), nC = Math.max(Math.floor((arc - ramp) / DS), 1);
    const f1 = mods.has('tightens') ? 0.7 : mods.has('opens') ? 1.4 : 1;
    const f = (j) => (nC === 1 ? 1 : 1 + (f1 - 1) * j / (nC - 1));
    const start = k.length;
    for (let j = 0; j < nR; j++) k.push(nR === 1 ? 0 : d / r * j / (nR - 1));
    for (let j = 0; j < nC; j++) k.push(d / (r * f(j)));
    for (let j = 0; j < nR; j++) k.push(nR === 1 ? 0 : d / (r * f1) * (1 - j / (nR - 1)));
    corners.push({ i: Math.round((start + k.length) / 2), sev, dir: m[1].toUpperCase(), long: mods.has('long') });
    if (pending) { straight(60); crests.push(k.length - 15); pending = null; }
  }
  straight(40);
  return { k, corners, crests };
}

/** The centre line in metres: [[x, y]] every 2 m, heading up from (0, 0). */
export function lineOf(plan) {
  const pts = [[0, 0]];
  let h = -Math.PI / 2, x = 0, y = 0;
  for (const c of plan.k) { h += c * DS; x += Math.cos(h) * DS; y += Math.sin(h) * DS; pts.push([x, y]); }
  return pts;
}

/** The line turned and scaled to fill w x h (pad around it), with a run-up and a run-out `lead` m long. */
export function fit(pts, w, h, pad, lead) {
  const a0 = pts[0], a1 = pts[Math.min(5, pts.length - 1)];
  const b0 = pts[pts.length - 1], b1 = pts[Math.max(0, pts.length - 6)];
  const unit = (p, q) => { const dx = p[0] - q[0], dy = p[1] - q[1], n = Math.hypot(dx, dy) || 1; return [dx / n, dy / n]; };
  const ua = unit(a0, a1), ub = unit(b0, b1);
  const pre = [a0[0] + ua[0] * lead, a0[1] + ua[1] * lead], post = [b0[0] + ub[0] * lead, b0[1] + ub[1] * lead];
  const all = [pre, ...pts, post];
  let best = null;
  for (let deg = 0; deg < 180; deg += 3) {
    const r = deg * Math.PI / 180, c = Math.cos(r), s = Math.sin(r);
    const q = all.map(([x, y]) => [x * c - y * s, x * s + y * c]);
    const xs = q.map((p) => p[0]), ys = q.map((p) => p[1]);
    const bw = Math.max(...xs) - Math.min(...xs) || 1, bh = Math.max(...ys) - Math.min(...ys) || 1;
    const k = Math.min((w - 2 * pad) / bw, (h - 2 * pad) / bh);
    // (the start on the left or at the bottom where it can be: read like a page)
    const score = k * (q[0][0] <= q[q.length - 1][0] ? 1 : 0.97);
    if (!best || score > best.score) best = { score, k, q, minx: Math.min(...xs), miny: Math.min(...ys), bw, bh };
  }
  const ox = (w - best.bw * best.k) / 2, oy = (h - best.bh * best.k) / 2;
  const tr = best.q.map(([x, y]) => [ox + (x - best.minx) * best.k, oy + (y - best.miny) * best.k]);
  return { pre: tr[0], line: tr.slice(1, -1), post: tr[tr.length - 1], scale: best.k };
}

const r1 = (v) => Math.round(v * 10) / 10;
const pathOf = (pts) => 'M' + pts.map((p) => r1(p[0]) + ' ' + r1(p[1])).join('L');

/** The test's road as an SVG, w x h: o.labels (each corner's number), o.faint (a tile's background: the line alone). */
export function mapSvg(notes, w, h, o = {}) {
  const plan = planOf(notes);
  const line = lineOf(plan);
  const len = plan.k.length * DS;
  const { pre, line: L, post, scale } = fit(line, w, h, o.pad ?? Math.round(Math.min(w, h) * 0.08 + (o.labels === false || o.faint ? 0 : 22)), Math.max(30, len * 0.14));
  const sw = o.stroke || Math.max(2, Math.min(w, h) / 40);
  const col = o.color || '#F4F4F5';
  if (o.faint) {
    return `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true"><path d="${pathOf(L)}" fill="none" stroke="${col}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  }
  const a = L[0], b = L[L.length - 1];
  const tick = (p, q) => {                     // (a bar across the road at p, q the next point)
    const dx = q[0] - p[0], dy = q[1] - p[1], n = Math.hypot(dx, dy) || 1, nx = -dy / n * sw * 2.2, ny = dx / n * sw * 2.2;
    return `M${r1(p[0] - nx)} ${r1(p[1] - ny)}L${r1(p[0] + nx)} ${r1(p[1] + ny)}`;
  };
  let labels = '';
  if (o.labels !== false) {
    const cx = L.reduce((s, p) => s + p[0], 0) / L.length, cy = L.reduce((s, p) => s + p[1], 0) / L.length;
    for (const c of plan.corners) {
      const p = L[Math.min(c.i, L.length - 1)];
      const q = L[Math.min(c.i + 2, L.length - 1)], pp = L[Math.max(c.i - 2, 0)];
      // (outside the corner: away from the turn's centre, along the normal)
      const dx = q[0] - pp[0], dy = q[1] - pp[1], n = Math.hypot(dx, dy) || 1;
      let nx = -dy / n, ny = dx / n;
      const side = (c.dir === 'R' ? -1 : 1);
      nx *= side; ny *= side;
      if (!Number.isFinite(nx)) { nx = p[0] - cx; ny = p[1] - cy; }
      const off = sw / 2 + 15;
      labels += `<g transform="translate(${r1(p[0] + nx * off)} ${r1(p[1] + ny * off)})"><rect x="-11" y="-9" width="22" height="18" fill="#000" stroke="${col}" stroke-width="1"/><text x="0" y="5" text-anchor="middle" font-family="Barlow Condensed,sans-serif" font-weight="700" font-size="14" fill="${col}">${c.dir}${c.sev}</text></g>`;
    }
    for (const ci of plan.crests) {
      const p = L[Math.min(ci, L.length - 1)];
      labels += `<path d="M${r1(p[0] - 6)} ${r1(p[1] + 4)}L${r1(p[0])} ${r1(p[1] - 6)}L${r1(p[0] + 6)} ${r1(p[1] + 4)}Z" fill="#FFD60A" stroke="#000" stroke-width="1"/>`;
    }
  }
  const chk = Math.max(3, Math.round(sw * 1.4));
  const fin = `<g transform="translate(${r1(b[0] - chk)} ${r1(b[1] - chk)})"><rect width="${chk * 2}" height="${chk * 2}" fill="#fff" stroke="#000" stroke-width="1"/><rect width="${chk}" height="${chk}" fill="#000"/><rect x="${chk}" y="${chk}" width="${chk}" height="${chk}" fill="#000"/></g>`;
  return `<svg viewBox="0 0 ${w} ${h}" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" role="img" aria-label="${String(notes).replace(/"/g, '')}">`
    + `<path d="${pathOf([pre, L[0]])}" fill="none" stroke="#85858E" stroke-width="${r1(sw * 0.7)}" stroke-dasharray="${r1(sw * 1.4)} ${r1(sw * 1.4)}" stroke-linecap="round"/>`
    + `<path d="${pathOf([L[L.length - 1], post])}" fill="none" stroke="#85858E" stroke-width="${r1(sw * 0.7)}" stroke-dasharray="${r1(sw * 1.4)} ${r1(sw * 1.4)}" stroke-linecap="round"/>`
    + `<path d="${pathOf(L)}" fill="none" stroke="#000" stroke-width="${r1(sw + 4)}" stroke-linecap="round" stroke-linejoin="round" opacity=".7"/>`
    + `<path d="${pathOf(L)}" fill="none" stroke="${col}" stroke-width="${r1(sw)}" stroke-linecap="round" stroke-linejoin="round"/>`
    + `<path d="${tick(a, L[Math.min(3, L.length - 1)])}" stroke="#30D158" stroke-width="${r1(sw * 0.9)}" stroke-linecap="round"/>`
    + fin + labels + '</svg>';
}
export const mapScaleNote = (notes) => Math.round(planOf(notes).k.length * DS);

/** A licence's emblem: a shield with its tier in chevrons (1 Rookie .. 5 World), as an SVG of size px. fg / bg: the
 *  shield's line and fill; ch: the chevrons' colour. */
export function emblemSvg(tier, size, fg = '#F4F4F5', bg = '#000', ch = null) {
  ch = ch || fg;
  let chev = '';
  for (let i = 0; i < tier; i++) {
    const y = 55 - i * 8.5;
    chev += `<path d="M19 ${y}L32 ${y - 7}L45 ${y}" fill="none" stroke="${ch}" stroke-width="4.2" stroke-linecap="square"/>`;
  }
  return `<svg viewBox="0 0 64 72" width="${size}" height="${Math.round(size * 72 / 64)}" aria-hidden="true">`
    + `<path d="M7 5H57V39C57 55 45 63 32 69C19 63 7 55 7 39Z" fill="${bg}" stroke="${fg}" stroke-width="3"/>${chev}</svg>`;
}
