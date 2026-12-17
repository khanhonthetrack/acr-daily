// The STORE's art (docs/career.md, The store): the three packs, the cards' frames and backs, the picture on each card that
// isn't a car, and the light behind an opening. The user, 17 Dec 2026: "Design the packs and the cards. You should take
// inspiration from EA SPORTS FC/FIFA Packs ... good graphics". Drawn for ACR Daily: the shape (a plate with a chevron at
// its top and foot, CAREER's own mark), the metals and the pictures are ours, no other game's. The words and numbers on a
// card are the game's own text over it (ig_packs.py), the cars the game's own pictures.
// From the repository's root: node tools/career_art/packs.cjs [name...]   (a headless Chrome: as render-tiles.cjs)
//   client/acr_daily/careerart/packs/<name>.png
//   server/public? none: the website shows the packs in CSS (a Worker has no room for pictures)
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');
const sharp = require(path.join(__dirname, '../../server/node_modules/sharp'));

const ROOT = path.join(__dirname, '../..');
const OUT = path.join(ROOT, 'client/acr_daily/careerart/packs');
const BROWSERS = ['C:/Program Files/Google/Chrome/Application/chrome.exe', '/usr/bin/chromium', '/usr/bin/google-chrome',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe'];
const browser = process.env.CHROME || BROWSERS.find((b) => fs.existsSync(b));

// a small fixed random, so a picture drawn again is the same one
const rng = (s) => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const P = (n) => +n.toFixed(1);
const stops = (cs) => cs.map(([o, c, a]) => `<stop offset="${o}" stop-color="${c}"${a == null ? '' : ` stop-opacity="${a}"`}/>`).join('');
const lin = (id, cs, x1 = 0, y1 = 0, x2 = 1, y2 = 1) => `<linearGradient id="${id}" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}">${stops(cs)}</linearGradient>`;
const rad = (id, cs, cx = 0.5, cy = 0.5, r = 0.6) => `<radialGradient id="${id}" cx="${cx}" cy="${cy}" r="${r}">${stops(cs)}</radialGradient>`;
const FONTS = `<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:ital,wght@0,600;0,700;0,800;1,700;1,800;1,900&display=swap" rel="stylesheet">`;

// ---------------------------------------------------------------- the card: 330 x 470
const CW = 330, CH = 470;
const CARD = 'M28 32 L116 32 L165 8 L214 32 L302 32 L318 50 L318 374 L300 400 L206 430 L165 462 L124 430 L30 400 L12 374 L12 50 Z';
const INNER = 'M32 41 L118 41 L165 18 L212 41 L298 41 L309 54 L309 371 L294 392 L202 421.500 L165 450.500 L128 421.500 L36 392 L21 371 L21 54 Z';

/** Rays from a point, alternating, some wider. */
function rays(cx, cy, n, r, seed, op = 0.16, color = '#fff') {
  const q = rng(seed); let a = 0, out = '';
  while (a < 360) {
    const w = 360 / n * (0.35 + q() * 1.1), p = (d) => `${P(cx + r * Math.cos(d * Math.PI / 180))} ${P(cy + r * Math.sin(d * Math.PI / 180))}`;
    out += `<path d="M${cx} ${cy}L${p(a)}L${p(a + w * 0.5)}Z" fill="${color}" opacity="${P((op * (0.35 + q() * 0.9)) * 100) / 100}"/>`;
    a += w;
  }
  return out;
}
/** Shards: thin triangles thrown out from a point (an epic card, a hero's). */
function shards(cx, cy, n, seed, cols) {
  const q = rng(seed); let out = '';
  for (let i = 0; i < n; i++) {
    const a = q() * Math.PI * 2, d = 40 + q() * 190, l = 26 + q() * 110, w = 3 + q() * 20;
    const x = cx + d * Math.cos(a), y = cy + d * Math.sin(a), ux = Math.cos(a), uy = Math.sin(a);
    out += `<path d="M${P(x - uy * w)} ${P(y + ux * w)}L${P(x + ux * l)} ${P(y + uy * l)}L${P(x + uy * w * 0.4)} ${P(y - ux * w * 0.4)}Z" fill="${cols[i % cols.length]}" opacity="${P((0.12 + q() * 0.5) * 100) / 100}"/>`;
  }
  return out;
}
/** Contour lines (a map's), the ground of the plainer cards. */
function contours(seed, color, op) {
  const q = rng(seed); let out = '';
  const bx = 60 + q() * 200, by = 60 + q() * 180;
  for (let k = 1; k < 17; k++) {
    let d = '';
    for (let i = 0; i <= 36; i++) {
      const a = i * 10 * Math.PI / 180, r = k * 17 * (1 + 0.16 * Math.sin(a * 3 + seed) + 0.1 * Math.sin(a * 5 + k * 0.35));
      d += `${i ? 'L' : 'M'}${P(bx + r * 1.15 * Math.cos(a))} ${P(by + r * Math.sin(a))}`;
    }
    out += `<path d="${d}Z" fill="none" stroke="${color}" stroke-width="${k % 4 ? 0.9 : 1.8}" opacity="${op}"/>`;
  }
  return out;
}
function cracks(seed) {
  const q = rng(seed); let out = '';
  for (const [sx, sy, a0, n] of [[318, 120, 170, 9], [12, 300, -15, 8], [230, 32, 100, 7]]) {
    let x = sx, y = sy, a = a0, d = `M${x} ${y}`;
    for (let i = 0; i < n; i++) {
      a += (q() - 0.5) * 80; const l = 14 + q() * 20; x += l * Math.cos(a * Math.PI / 180); y += l * Math.sin(a * Math.PI / 180); d += `L${P(x)} ${P(y)}`;
      if (q() > 0.45) out += `<path d="M${P(x)} ${P(y)}l${P((q() - 0.5) * 50)} ${P((q() - 0.5) * 50)}" stroke="#0d0604" stroke-width="1.6" fill="none"/>`;
    }
    out += `<path d="${d}" stroke="#0d0604" stroke-width="3.2" fill="none" stroke-linejoin="bevel"/><path d="${d}" transform="translate(1.500 1.500)" stroke="#e0a070" stroke-width="0.8" fill="none" opacity=".5"/>`;
  }
  return out;
}
const TREAD = (c, op) => `<pattern id="tread" width="26" height="22" patternUnits="userSpaceOnUse"><path d="M0 4L13 11L26 4V10L13 17L0 10Z" fill="${c}" opacity="${op}"/></pattern>`;

// each frame: the body's metal, its edge, what is drawn on it, the plate under the words, a glow outside
const SKINS = {
  wreck: { body: [[0, '#7c4a2c'], [0.35, '#4a2a1b'], [0.7, '#2a1812'], [1, '#150c0a']], edge: [[0, '#b5774c'], [0.3, '#4b2b1c'], [0.55, '#8d5736'], [1, '#23130d']],
    art: () => `<g filter="url(#rust)" opacity=".85"><rect width="330" height="470" fill="#7a3d1e"/></g>${rays(210, 170, 26, 480, 5, 0.1, '#ffb27a')}${cracks(11)}`, plate: ['#0c0605', 0.62], line: '#c98a5c' },
  bronze: { body: [[0, '#f3c48f'], [0.3, '#c98a4d'], [0.62, '#a66a35'], [1, '#6d4020']], edge: [[0, '#ffe3c0'], [0.28, '#8f5628'], [0.55, '#f1bd86'], [1, '#6a3c1c']],
    art: () => `${rays(228, 150, 34, 500, 7, 0.22)}${contours(3, '#5c3415', 0.28)}`, plate: ['#4a2912', 0.34], line: '#ffe0b8' },
  silver: { body: [[0, '#fbfcff'], [0.3, '#c9d0da'], [0.62, '#98a2b0'], [1, '#5d6674']], edge: [[0, '#ffffff'], [0.28, '#767f8d'], [0.55, '#f2f5fa'], [1, '#565f6d']],
    art: () => `${rays(228, 150, 34, 500, 9, 0.32)}${contours(5, '#4c5563', 0.24)}`, plate: ['#2d3542', 0.34], line: '#ffffff' },
  gold: { body: [[0, '#fff3b4'], [0.28, '#f4cf4e'], [0.62, '#d09c1d'], [1, '#86590c']], edge: [[0, '#fffbe0'], [0.28, '#a87412'], [0.55, '#ffe78a'], [1, '#7c530a']],
    art: () => `${rays(228, 150, 38, 500, 12, 0.36)}${contours(8, '#7a4f06', 0.2)}`, plate: ['#4d3203', 0.36], line: '#fff6c8', glow: '#ffcf3a' },
  works: { body: [[0, '#3a3526'], [0.3, '#17150f'], [0.7, '#0a0907'], [1, '#1d1a10']], edge: [[0, '#fff0b0'], [0.25, '#a57b1b'], [0.5, '#ffe27a'], [0.75, '#7f5a0d'], [1, '#f6d25a']],
    art: () => `${rays(215, 150, 30, 500, 21, 0.2, '#ffd75e')}<g opacity=".55">${[0, 1, 2, 3, 4, 5].map((i) => `<path d="M-20 ${330 - i * 46}L165 ${250 - i * 46}L350 ${330 - i * 46}" fill="none" stroke="#e7b93a" stroke-width="${i % 2 ? 1 : 2.4}" opacity="${0.5 - i * 0.06}"/>`).join('')}</g>`,
    plate: ['#000000', 0.45], line: '#f3cf5a', glow: '#e9b62c' },
  hero: { body: [[0, '#5b1fd0'], [0.35, '#2a0f7a'], [0.7, '#150744'], [1, '#3a0f6e']], edge: [[0, '#ffc2f4'], [0.25, '#b14cff'], [0.5, '#8ff0ff'], [0.75, '#6a2bff'], [1, '#ff7ad9']],
    art: () => `${rays(205, 165, 28, 500, 31, 0.22, '#d8a8ff')}${shards(195, 170, 60, 17, ['#ff5fd2', '#8f5bff', '#4fe3ff', '#ffffff'])}`, plate: ['#0a0330', 0.5], line: '#e9c8ff', glow: '#a64dff' },
  icon: { body: [[0, '#ffffff'], [0.35, '#f3ead8'], [0.7, '#d8c7a4'], [1, '#a98f5e']], edge: [[0, '#fff6d8'], [0.22, '#b98d2e'], [0.5, '#fff3bf'], [0.78, '#a67a22'], [1, '#ffe9a0']],
    art: () => `${rays(200, 150, 36, 500, 41, 0.5)}<g opacity=".5">${[58, 92, 126, 160].map((r, i) => `<circle cx="205" cy="165" r="${r}" fill="none" stroke="#b08a35" stroke-width="${i % 2 ? 1 : 2}" stroke-dasharray="${i % 2 ? '2 7' : '60 10'}"/>`).join('')}</g>`,
    plate: ['#5b4415', 0.3], line: '#fff8e0', glow: '#ffe7a0' },
  common: { body: [[0, '#8d95a1'], [0.35, '#5a626e'], [0.7, '#363c46'], [1, '#22262d']], edge: [[0, '#dfe5ee'], [0.28, '#4a515c'], [0.55, '#aeb7c4'], [1, '#2c313a']],
    art: () => `${contours(15, '#dfe7f2', 0.14)}<rect width="330" height="470" fill="url(#tread)"/>`, tread: ['#0b0d11', 0.22], plate: ['#0c0e12', 0.46], line: '#cdd6e2' },
  rare: { body: [[0, '#59b4ff'], [0.35, '#1f6fd6'], [0.7, '#0d3a8c'], [1, '#071d4d']], edge: [[0, '#d7f0ff'], [0.28, '#1d62b8'], [0.55, '#8fd3ff'], [1, '#0a2f72']],
    art: () => `${rays(165, 175, 30, 500, 51, 0.24, '#bfe6ff')}${contours(19, '#cfeaff', 0.16)}`, plate: ['#03102e', 0.46], line: '#bfe3ff', glow: '#2f8dff' },
  epic: { body: [[0, '#8a2be0'], [0.32, '#4b128f'], [0.7, '#22064a'], [1, '#12032b']], edge: [[0, '#ffe3ff'], [0.25, '#8b2ce8'], [0.5, '#ff9cf2'], [0.75, '#5d18b5'], [1, '#e9a8ff']],
    art: () => `${rays(165, 175, 26, 500, 61, 0.26, '#f0b8ff')}${shards(165, 175, 54, 23, ['#ff6fe0', '#b65bff', '#ffffff', '#7a3dff'])}`, plate: ['#0c0220', 0.5], line: '#f0c6ff', glow: '#c04dff' },
};
function defs(s) {
  return `<defs>${lin('body', s.body, 0.1, 0, 0.8, 1)}${lin('edge', s.edge, 0, 0, 1, 1)}${lin('edge2', [...s.edge].reverse().map(([o, c]) => [P((1 - o) * 100) / 100, c]), 0, 0, 1, 1)}
    ${lin('sheen', [[0, '#fff', 0], [0.42, '#fff', 0], [0.5, '#fff', 0.5], [0.56, '#fff', 0.06], [0.7, '#fff', 0.2], [0.74, '#fff', 0]], 0, 0, 1, 0.75)}
    ${rad('spot', [[0, '#fff', 0.55], [0.45, '#fff', 0.12], [1, '#fff', 0]], 0.55, 0.34, 0.5)}
    ${lin('plate', [[0, s.plate[0], 0], [0.22, s.plate[0], s.plate[1]], [1, s.plate[0], Math.min(1, s.plate[1] + 0.2)]], 0, 0, 0, 1)}
    ${lin('rule', [[0, s.line, 0], [0.5, s.line, 0.9], [1, s.line, 0]], 0, 0, 1, 0)}
    ${TREAD(...(s.tread || ['#000', 0.06]))}
    <clipPath id="clip"><path d="${CARD}"/></clipPath>
    <filter id="brush" x="0" y="0" width="1" height="1"><feTurbulence type="fractalNoise" baseFrequency="0.9 0.012" numOctaves="2" seed="4"/><feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0.9 0 0 0 -0.36"/></filter>
    <filter id="grain" x="0" y="0" width="1" height="1"><feTurbulence type="fractalNoise" baseFrequency="1.1" numOctaves="2" seed="8"/><feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0.8 0 0 0 -0.34"/></filter>
    <filter id="rust" x="0" y="0" width="1" height="1"><feTurbulence type="fractalNoise" baseFrequency="0.028" numOctaves="5" seed="13" result="n"/><feColorMatrix in="n" values="0 0 0 0 0.62  0 0 0 0 0.27  0 0 0 0 0.1  2.6 0 0 0 -1.15"/></filter>
    <filter id="soft" x="-.2" y="-.2" width="1.4" height="1.4"><feGaussianBlur stdDeviation="9"/></filter></defs>`;
}
function card(key) {
  const s = SKINS[key];
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${CW} ${CH}" width="${CW}" height="${CH}">${defs(s)}
  ${s.glow ? `<path d="${CARD}" fill="none" stroke="${s.glow}" stroke-width="9" opacity=".55" filter="url(#soft)"/>` : ''}
  <path d="${CARD}" fill="url(#body)"/>
  <g clip-path="url(#clip)">${s.art()}<rect width="330" height="470" filter="url(#brush)" opacity=".2"/><rect width="330" height="470" filter="url(#grain)" opacity=".22"/>
    <rect width="330" height="470" fill="url(#spot)"/><rect y="255" width="330" height="215" fill="url(#plate)"/><rect width="330" height="470" fill="url(#sheen)" opacity=".5"/>
    <rect x="45" y="327" width="240" height="1.6" fill="url(#rule)"/></g>
  <path d="${CARD}" fill="none" stroke="#000" stroke-width="11" opacity=".35"/>
  <path d="${CARD}" fill="none" stroke="url(#edge)" stroke-width="7"/><path d="${INNER}" fill="none" stroke="url(#edge2)" stroke-width="1.6" opacity=".9"/>
  <path d="M116 32L165 8L214 32" fill="none" stroke="${s.line}" stroke-width="2" opacity=".9"/><path d="M147 33L165 24L183 33V39L165 30L147 39Z" fill="${s.line}" opacity=".95"/>
  <path d="M152 436L165 446L178 436" fill="none" stroke="${s.line}" stroke-width="3" opacity=".9"/></svg>`;
}

// ---------------------------------------------------------------- a rally car from the front, its lamps lit
function carFront(c = {}) {
  const k = { body: '#14161b', hi: '#39404c', glass: '#0a0c10', lamp: '#fff6cf', glow: '#ffd86b', trim: '#e30613', ...c };
  const lamp = (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r * 2.6}" fill="${k.glow}" opacity=".28" filter="url(#lg)"/><circle cx="${x}" cy="${y}" r="${r + 2.5}" fill="#050608"/><circle cx="${x}" cy="${y}" r="${r}" fill="url(#lampg)"/>`;
  return `<g><defs>${rad('lampg', [[0, '#ffffff'], [0.55, k.lamp], [1, k.glow]], 0.5, 0.5, 0.5)}${lin('cb', [[0, k.hi], [0.5, k.body], [1, '#000']], 0, 0, 0, 1)}${lin('gl', [[0, '#5d6b7d'], [0.5, k.glass], [1, '#1b212b']], 0, 0, 1, 1)}
    <filter id="lg" x="-1" y="-1" width="3" height="3"><feGaussianBlur stdDeviation="7"/></filter></defs>
    <ellipse cx="150" cy="172" rx="150" ry="10" fill="#000" opacity=".6"/>
    <path d="M22 128h40v42q0 6-6 6H30q-8 0-8-8Z M278 128h-40v42q0 6 6 6h26q8 0 8-8Z" fill="#07080a"/>
    <path d="M86 14Q150 4 214 14L240 66H60Z" fill="url(#cb)"/><path d="M94 21Q150 12 206 21L226 62H74Z" fill="url(#gl)"/><path d="M120 18L104 62H120L138 17Z" fill="#fff" opacity=".12"/>
    <path d="M44 62H58L54 76H40Q36 70 44 62ZM256 62H242L246 76H260Q264 70 256 62Z" fill="url(#cb)"/>
    <path d="M56 64H244L276 92Q288 104 286 128L282 150H18L14 128Q12 104 24 92Z" fill="url(#cb)"/><path d="M60 68H240L262 88H38Z" fill="#fff" opacity=".07"/>
    <path d="M124 64H176L186 92H114Z" fill="${k.trim}" opacity=".95"/>
    <path d="M30 104L84 108L78 122H30Q24 114 30 104ZM270 104L216 108L222 122H270Q276 114 270 104Z" fill="#050608"/>
    ${lamp(48, 113, 7.5)}${lamp(252, 113, 7.5)}
    <path d="M96 128H204L196 148H104Z" fill="#050608"/>${[0, 1, 2, 3, 4, 5, 6].map((i) => `<rect x="${108 + i * 13}" y="130" width="3" height="16" fill="#2a2f38"/>`).join('')}
    <path d="M14 146H286L280 166Q278 170 272 170H28Q22 170 20 166Z" fill="url(#cb)"/>
    <rect x="76" y="78" width="148" height="10" rx="5" fill="#0b0c0f"/>${[94, 131, 169, 206].map((x) => lamp(x, 94, 13)).join('')}</g>`;
}

// ---------------------------------------------------------------- the packs: 380 x 560
const PACK = {
  bronze: { foil: [[0, '#5a3015'], [0.12, '#d99a5c'], [0.24, '#8b5226'], [0.5, '#e9b27a'], [0.72, '#8d5429'], [0.88, '#d5965a'], [1, '#4d2810']], deep: '#2c1508', ink: '#fff0dc', accent: '#f6c08a', word: 'BRONZE', n: 2, car: { body: '#8c4a1e', hi: '#f0b27c', trim: '#1a0d05' }, glow: '#ffb066' },
  silver: { foil: [[0, '#535c69'], [0.12, '#eef2f8'], [0.24, '#8e98a7'], [0.5, '#ffffff'], [0.72, '#8b95a4'], [0.88, '#e4e9f1'], [1, '#49515d']], deep: '#1a2029', ink: '#ffffff', accent: '#dfe8f4', word: 'SILVER', n: 3, car: { body: '#7f8a99', hi: '#ffffff', trim: '#e30613' }, glow: '#cfe2ff' },
  gold: { foil: [[0, '#7a4f08'], [0.12, '#ffe680'], [0.24, '#c08a15'], [0.5, '#fff6bd'], [0.72, '#bf8912'], [0.88, '#ffdf6a'], [1, '#6b4405']], deep: '#1b1204', ink: '#fff8d6', accent: '#ffdc5e', word: 'GOLD', n: 5, car: { body: '#9a0510', hi: '#ff5a64', trim: '#ffd23f' }, glow: '#ffd23f' },
};
const PW = 380, PH = 560;
// where a pack is torn: a ragged line under its crimp, the same for both pieces
const TEAR = (() => { const q = rng(61); return Array.from({ length: 38 }, (_, i) => [i * 10.3, 65 + (i % 2 ? -1 : 1) * (1.5 + q() * 5)]); })();
/** A pack: whole, or a piece of it ('top': the strip torn off; 'body': the bag left open, dark inside). */
function pack(key, piece = null) {
  const p = PACK[key];
  const zig = (y, up) => { let d = ''; for (let i = 0; i <= 30; i++) d += `L${P(28 + i * 10.8)} ${y + (i % 2 ? (up ? -7 : 7) : 0)}`; return d; };
  const body = `M28 24${zig(24, true)}L352 24C346 60 350 90 356 130C362 240 362 330 356 440C350 480 346 505 352 536${zig(536, false).split('L').slice(1).reverse().map((x) => 'L' + x).join('')}L28 536C34 505 30 480 24 440C18 330 18 240 24 130C30 90 34 60 28 24Z`;
  const ridges = (y0, y1) => Array.from({ length: 54 }, (_, i) => `<rect x="${P(28 + i * 6)}" y="${y0}" width="2.6" height="${y1 - y0}" fill="${i % 2 ? '#fff' : '#000'}" opacity="${i % 2 ? 0.2 : 0.22}"/>`).join('');
  const line = TEAR.map(([x, y]) => `L${P(x)} ${P(y)}`).join('');
  const cut = piece === 'top' ? `M0 0${line}L380 0Z` : piece === 'body' ? `M0 560${line}L380 560Z` : 'M0 0H380V560H0Z';
  const inside = piece !== 'body' ? '' : `<path d="M30 70Q190 34 350 70L350 92H30Z" fill="${p.deep}"/><path d="M30 70Q190 34 350 70" fill="none" stroke="${p.accent}" stroke-width="3" opacity=".8"/><path d="M44 72Q190 44 336 72L336 80H44Z" fill="#000" opacity=".55"/>`;
  const torn = piece ? `<path d="M0 66${line}" fill="none" stroke="#fff" stroke-width="2.600" opacity=".9"/><path d="M0 66${line}" transform="translate(0 ${piece === 'top' ? -2.5 : 2.5})" fill="none" stroke="#000" stroke-width="1.600" opacity=".3"/>` : '';
  return `${FONTS}<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${PW} ${PH}" width="${PW}" height="${PH}"><defs><clipPath id="cut"><path d="${cut}"/></clipPath></defs>${inside}<g clip-path="url(#cut)"><defs>
    ${lin('foil', p.foil, 0, 0.1, 1, 0.45)}${lin('foilv', [[0, '#fff', 0.35], [0.08, '#fff', 0], [0.1, '#000', 0.32], [0.13, '#fff', 0.15], [0.5, '#fff', 0], [0.87, '#000', 0.12], [0.9, '#000', 0.35], [0.92, '#fff', 0.2], [1, '#000', 0.3]], 0, 0, 0, 1)}
    ${lin('side', [[0, '#000', 0.6], [0.09, '#000', 0.1], [0.14, '#fff', 0.32], [0.2, '#fff', 0], [0.8, '#fff', 0], [0.87, '#fff', 0.22], [0.93, '#000', 0.14], [1, '#000', 0.62]], 0, 0, 1, 0)}
    ${lin('win', [[0, '#0b0d12'], [0.5, p.deep], [1, '#050608']], 0, 0, 0, 1)}${lin('ring', p.foil, 0, 0, 1, 1)}${rad('halo', [[0, p.glow, 0.95], [0.4, p.glow, 0.35], [1, p.glow, 0]], 0.5, 0.5, 0.5)}
    <clipPath id="pc"><path d="${body}"/></clipPath><clipPath id="wc"><path d="${'M74 160L190 100L306 160V352L190 420L74 352Z'}"/></clipPath>
    <filter id="sh" x="-.2" y="-.2" width="1.4" height="1.4"><feGaussianBlur stdDeviation="8"/></filter>
    <filter id="crumple" x="0" y="0" width="1" height="1"><feTurbulence type="fractalNoise" baseFrequency="0.011 0.02" numOctaves="3" seed="${key.length * 7}" result="n"/><feDiffuseLighting in="n" surfaceScale="9" diffuseConstant="1.05" lighting-color="#fff"><feDistantLight azimuth="225" elevation="52"/></feDiffuseLighting></filter></defs>
    <ellipse cx="190" cy="542" rx="150" ry="12" fill="#000" opacity=".55" filter="url(#sh)"/>
    <g clip-path="url(#pc)"><rect width="380" height="570" fill="url(#foil)"/>
      <rect width="380" height="570" filter="url(#crumple)" style="mix-blend-mode:hard-light" opacity=".42"/><rect width="380" height="570" fill="url(#foil)" style="mix-blend-mode:color"/>
      <g transform="translate(190 262)" opacity=".8">${rays(0, 0, 40, 420, 77, 0.22)}</g>
      <path d="M-10 452L190 566L390 452V500L190 614L-10 500Z" fill="${p.deep}" opacity=".85"/><path d="M-10 438L190 552L390 438V446L190 560L-10 446Z" fill="${p.accent}"/>
      <rect y="16" width="380" height="44" fill="#000" opacity=".12"/>${ridges(18, 58)}${ridges(502, 544)}
      <rect width="380" height="560" fill="url(#side)"/><rect width="380" height="560" fill="url(#foilv)"/></g>
    <path d="M62 153L190 86L318 153V359L190 434L62 359Z" fill="#000" opacity=".4" filter="url(#sh)"/>
    <path d="M66 155L190 91L314 155V357L190 429L66 357Z" fill="url(#ring)"/><path d="M74 160L190 100L306 160V352L190 420L74 352Z" fill="url(#win)"/>
    <g clip-path="url(#wc)"><g opacity=".9">${rays(190, 300, 34, 360, 91, 0.16, p.glow)}</g><ellipse cx="190" cy="292" rx="170" ry="120" fill="url(#halo)" opacity=".7"/>
      <g opacity=".5">${[0, 1, 2].map((i) => `<path d="M60 ${206 - i * 26}L190 ${138 - i * 26}L320 ${206 - i * 26}" fill="none" stroke="${p.accent}" stroke-width="${5 - i}" opacity="${0.8 - i * 0.22}"/>`).join('')}</g>
      <g transform="translate(70 218) scale(.8)">${carFront(p.car)}</g><rect x="60" y="356" width="260" height="70" fill="#000" opacity=".5"/></g>
    <path d="M74 160L190 100L306 160V352L190 420L74 352Z" fill="none" stroke="#fff" stroke-width="1.500" opacity=".35"/>
    <g font-family="'Barlow Condensed'" text-anchor="middle"><text x="190" y="86" font-size="19" font-weight="700" letter-spacing="7" fill="${key === 'bronze' ? '#2a1307' : '#14181f'}">ROAD TO PRO</text>
      <text x="190" y="486" font-size="64" font-weight="900" font-style="italic" fill="${p.ink}" stroke="#000" stroke-opacity=".35" stroke-width="6" paint-order="stroke" letter-spacing="2">${p.word}</text>
      <text x="190" y="392" font-size="17" font-weight="700" letter-spacing="5" fill="${p.ink}">${p.n} CARDS</text></g>
    <path d="M330 24L352 24L349 58Z" fill="#000" opacity=".22"/><path d="${body}" fill="none" stroke="#fff" stroke-width="1.4" opacity=".4"/><g clip-path="url(#pc)">${torn}</g></g></svg>`;
}
/** The light out of an opened pack: a fan of rays up from its mouth. 900 x 620 */
function beam(key) {
  const p = PACK[key], q = rng(19); let out = '';
  for (let i = 0; i < 26; i++) { const a = q(), w = 8 + q() * 60, x0 = 290 + a * 320, x1 = -120 + a * 1140 + (q() - 0.5) * 120; out += `<path d="M${P(x0)} 620L${P(x1 - w)} 0H${P(x1 + w)}L${P(x0 + 10)} 620Z" fill="#fff" opacity="${P((0.06 + q() * 0.24) * 100) / 100}"/>`; }
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 620" width="900" height="620"><defs>${lin('v', [[0, '#fff', 0], [0.35, '#fff', 0.35], [1, '#fff', 1]], 0, 0, 0, 1)}${lin('c', [[0, p.glow, 0], [0.5, p.glow, 0.5], [1, '#fff', 1]], 0, 0, 0, 1)}${rad('e', [[0, '#fff', 1], [0.5, p.glow, 0.7], [1, p.glow, 0]], 0.5, 0.5, 0.5)}<mask id="k"><rect width="900" height="620" fill="url(#v)"/></mask><filter id="b" x="-.2" y="-.2" width="1.4" height="1.4"><feGaussianBlur stdDeviation="10"/></filter></defs>
    <path d="M280 620L-40 0H940L620 620Z" fill="url(#c)" opacity=".75" filter="url(#b)"/><g mask="url(#k)">${out}</g><ellipse cx="450" cy="608" rx="260" ry="60" fill="url(#e)"/></svg>`;
}
/** A scrap of a pack's foil. 60 x 60 */
function scrap(key, i) {
  const p = PACK[key], q = rng(i * 37 + 5), n = 5 + i, pts = Array.from({ length: n }, (_, k) => { const a = k / n * Math.PI * 2 + q() * 0.6, r = 12 + q() * 16; return `${P(30 + r * Math.cos(a))} ${P(30 + r * Math.sin(a) * 0.7)}`; });
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 60" width="60" height="60"><defs>${lin('f', p.foil, 0, 0, 1, 1)}</defs><path d="M${pts.join('L')}Z" fill="url(#f)" stroke="#fff" stroke-width="1" stroke-opacity=".6"/></svg>`;
}

// ---------------------------------------------------------------- a card's back, in its pack's colours
function back(key) {
  const p = PACK[key], s = SKINS[key];
  return `${FONTS}<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${CW} ${CH}" width="${CW}" height="${CH}">${defs({ ...s, body: [[0, '#23272f'], [0.5, '#0d0f13'], [1, p.deep]] })}
    <path d="${CARD}" fill="url(#body)"/><g clip-path="url(#clip)">${rays(165, 232, 44, 520, 33, 0.16, p.accent)}
      ${[0, 1, 2, 3, 4, 5, 6, 7].map((i) => `<path d="M-30 ${150 + i * 44}L165 ${54 + i * 44}L360 ${150 + i * 44}" fill="none" stroke="${p.accent}" stroke-width="10" opacity="${P((0.2 - i * 0.02) * 100) / 100}"/>`).join('')}
      <rect width="330" height="470" filter="url(#grain)" opacity=".3"/><rect width="330" height="470" fill="url(#sheen)" opacity=".35"/></g>
    <path d="${CARD}" fill="none" stroke="#000" stroke-width="11" opacity=".35"/><path d="${CARD}" fill="none" stroke="url(#edge)" stroke-width="7"/><path d="${INNER}" fill="none" stroke="url(#edge2)" stroke-width="1.6" opacity=".9"/>
    <path d="M165 138L246 184V278L165 324L84 278V184Z" fill="#07080a" stroke="url(#edge)" stroke-width="6"/><path d="M165 184L214 212V232L165 204L116 232V212ZM165 222L214 250V270L165 242L116 270V250Z" fill="${p.accent}"/>
    <g font-family="'Barlow Condensed'" text-anchor="middle" fill="${p.ink}"><text x="165" y="366" font-size="28" font-weight="900" font-style="italic" letter-spacing="3">ROAD TO PRO</text><text x="165" y="388" font-size="13" font-weight="700" letter-spacing="6" opacity=".75">ACR DAILY</text></g></svg>`;
}

// ---------------------------------------------------------------- what is on a card that isn't a car: 260 x 200
const I = {
  metal: lin('m', [[0, '#ffffff'], [0.35, '#c9d2de'], [0.6, '#7d8896'], [1, '#e8edf4']], 0, 0, 1, 1), dark: lin('d', [[0, '#4a5362'], [1, '#12151b']], 0, 0, 0, 1),
  red: lin('r', [[0, '#ff5a64'], [1, '#a3030d']], 0, 0, 0, 1), gold: lin('g', [[0, '#fff3b0'], [0.5, '#f0bd32'], [1, '#9a6a0c']], 0, 0, 0.6, 1), green: lin('gr', [[0, '#8df0a8'], [1, '#17803a']], 0, 0, 0, 1),
  paper: lin('pa', [[0, '#ffffff'], [1, '#ccd3dd']], 0, 0, 0.3, 1),
};
const icon = (body) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 200" width="260" height="200"><defs>${Object.values(I).join('')}<filter id="ds" x="-.3" y="-.3" width="1.6" height="1.6"><feDropShadow dx="0" dy="7" stdDeviation="6" flood-color="#000" flood-opacity=".6"/></filter></defs><g filter="url(#ds)">${body}</g></svg>`;
const wheel = (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}" fill="#0a0b0e"/><circle cx="${x}" cy="${y}" r="${P(r * 0.62)}" fill="url(#m)"/>${[0, 72, 144, 216, 288].map((a) => `<path d="M${x} ${y}L${P(x + r * 0.58 * Math.cos((a - 14) * Math.PI / 180))} ${P(y + r * 0.58 * Math.sin((a - 14) * Math.PI / 180))}L${P(x + r * 0.58 * Math.cos((a + 14) * Math.PI / 180))} ${P(y + r * 0.58 * Math.sin((a + 14) * Math.PI / 180))}Z" fill="#14171d"/>`).join('')}<circle cx="${x}" cy="${y}" r="${P(r * 0.16)}" fill="#e30613"/>`;
const gear = (x, y, r, n, f) => `<path d="${Array.from({ length: n }, (_, i) => { const s = 360 / n, p = (d, q) => `${P(x + q * Math.cos(d * Math.PI / 180))} ${P(y + q * Math.sin(d * Math.PI / 180))}`; const a = i * s; return `${i ? 'L' : 'M'}${p(a - s * 0.3, r * 0.8)}L${p(a - s * 0.18, r)}L${p(a + s * 0.18, r)}L${p(a + s * 0.3, r * 0.8)}`; }).join('')}Z M${x + r * 0.36} ${y}a${r * 0.36} ${r * 0.36} 0 1 0 -${r * 0.72} 0a${r * 0.36} ${r * 0.36} 0 1 0 ${r * 0.72} 0Z" fill-rule="evenodd" fill="${f}"/>`;
const ICONS = {
  garage: `${gear(178, 72, 58, 11, 'url(#d)')}${gear(178, 72, 52, 11, 'url(#m)')}<circle cx="178" cy="72" r="13" fill="#e30613"/>
    <g transform="rotate(-38 96 128)"><path d="M10 118H120V142H10A12 12 0 0 1 10 118Z" fill="url(#d)" transform="translate(0 5)"/><path d="M112 106L134 92L152 100L136 116V144L152 160L134 168L112 154Z" fill="url(#d)" transform="translate(0 5)"/>
    <path d="M10 118H120V142H10A12 12 0 0 1 10 118Z" fill="url(#m)"/><path d="M108 108L134 90L156 100L138 116V144L156 160L134 170L108 152Z" fill="url(#m)"/><circle cx="12" cy="130" r="5" fill="#14171d"/><path d="M26 124H112" stroke="#fff" stroke-width="3" opacity=".9"/></g>`,
  service: `<circle cx="130" cy="108" r="74" fill="url(#d)"/><circle cx="130" cy="108" r="66" fill="url(#m)"/><circle cx="130" cy="108" r="56" fill="#0d1015"/>
    <path d="M130 108L130 60A48 48 0 0 1 171.600 132Z" fill="url(#r)"/>${Array.from({ length: 12 }, (_, i) => `<rect x="128" y="56" width="4" height="${i % 3 ? 7 : 13}" fill="#e8edf4" transform="rotate(${i * 30} 130 108)"/>`).join('')}
    <path d="M130 108L130 66M130 108L166 129" stroke="#fff" stroke-width="5" stroke-linecap="round"/><circle cx="130" cy="108" r="7" fill="url(#g)"/><rect x="118" y="12" width="24" height="20" rx="4" fill="url(#m)"/><rect x="124" y="28" width="12" height="12" fill="url(#d)"/><rect x="186" y="38" width="22" height="14" rx="4" transform="rotate(45 197 45)" fill="url(#m)"/>`,
  truck: `<path d="M14 132H246V150H14Z" fill="url(#d)"/><path d="M22 104H168L178 132H14Z" fill="url(#m)"/><path d="M160 62H206Q214 62 218 70L240 106Q246 112 246 120V134H160Z" fill="url(#r)"/><path d="M174 74H204L222 104H174Z" fill="#0d1218"/><path d="M180 78H192L206 102H190Z" fill="#fff" opacity=".2"/>
    <path d="M30 104L112 40L120 50L52 104Z" fill="url(#g)"/><path d="M112 42V70" stroke="#e8edf4" stroke-width="4"/><path d="M112 70q12 4 6 14t-14 2" fill="none" stroke="url(#m)" stroke-width="6" stroke-linecap="round"/><rect x="170" y="48" width="30" height="12" rx="4" fill="#ff9f0a"/><circle cx="185" cy="50" r="22" fill="#ffb938" opacity=".3"/>
    <rect x="234" y="112" width="12" height="10" fill="#fff2b8"/>${wheel(62, 150, 24)}${wheel(208, 150, 24)}${wheel(112, 150, 24)}`,
  dealer: `<g transform="rotate(-10 130 100)"><path d="M62 34H170L226 100L170 166H62Q50 166 50 154V46Q50 34 62 34Z" transform="translate(0 6)" fill="url(#d)"/><path d="M62 34H170L226 100L170 166H62Q50 166 50 154V46Q50 34 62 34Z" fill="url(#g)"/><circle cx="188" cy="100" r="11" fill="#1a1204"/><circle cx="188" cy="100" r="11" fill="none" stroke="#fff3b0" stroke-width="3"/>
    <g fill="#2a1a02" transform="translate(64 66)"><path d="M14 34L26 12Q28 8 34 8H66Q72 8 76 13L90 34Q100 36 100 46V58H0V46Q0 36 14 34ZM24 32H48V16H35Q32 16 30 19ZM54 32H79L69 18Q67 16 64 16H54Z" fill-rule="evenodd"/><circle cx="22" cy="60" r="11"/><circle cx="78" cy="60" r="11"/><circle cx="22" cy="60" r="5" fill="#f0bd32"/><circle cx="78" cy="60" r="5" fill="#f0bd32"/></g></g>
    <path d="M203 84q28-28 40 2" fill="none" stroke="#e8edf4" stroke-width="3.500"/>`,
  borrow: `<circle cx="130" cy="102" r="78" fill="none" stroke="url(#d)" stroke-width="17"/><circle cx="130" cy="102" r="78" fill="none" stroke="#8a4f22" stroke-width="12"/><circle cx="130" cy="102" r="82" fill="none" stroke="#d99a5c" stroke-width="2.500" opacity=".9"/>${Array.from({ length: 40 }, (_, i) => `<path d="M130 17V31" stroke="#5c3010" stroke-width="2" transform="rotate(${i * 9} 130 102)"/>`).join('')}
    ${[90, 210, 330].map((a) => `<g transform="rotate(${a} 130 102)"><path d="M136 92H204V112H136Z" fill="url(#m)"/><circle cx="158" cy="102" r="5" fill="#14171d"/><circle cx="174" cy="102" r="4.500" fill="#14171d"/><circle cx="189" cy="102" r="4" fill="#14171d"/></g>`).join('')}
    <circle cx="130" cy="102" r="26" fill="url(#d)"/><circle cx="130" cy="102" r="21" fill="url(#g)"/><path d="M130 88L146 97V105L130 96L114 105V97ZM130 101L146 110V117L130 108L114 117V110Z" fill="#241703"/>`,
  contract: `<g transform="rotate(-7 130 100)"><path d="M58 12H172L206 46V186H58Z" fill="#7d8896" transform="translate(6 6)"/><path d="M58 12H172L206 46V186H58Z" fill="url(#pa)"/><path d="M172 12V46H206Z" fill="#a9b3c1"/><rect x="76" y="34" width="72" height="11" fill="#e30613"/>${[62, 76, 90, 104].map((y, i) => `<rect x="76" y="${y}" width="${[112, 112, 98, 64][i]}" height="5" fill="#8d97a6"/>`).join('')}
    <path d="M78 150q10-26 18-8t12-10 10 14 16-18 10 16 18-6" fill="none" stroke="#123a9c" stroke-width="5" stroke-linecap="round"/><rect x="76" y="164" width="104" height="2.500" fill="#4a5362"/></g>
    <g transform="rotate(38 196 120)"><rect x="188" y="26" width="17" height="102" rx="5" fill="url(#g)"/><path d="M188 128H205L196.500 154Z" fill="#e8edf4"/><path d="M193.500 144H199.500L196.500 154Z" fill="#12151b"/><rect x="188" y="46" width="17" height="6" fill="#7a5208"/></g>`,
  cash: `${[[-16, 26, 0.75], [-7, 12, 0.9], [4, 0, 1]].map(([a, y, o]) => `<g transform="rotate(${a} 130 110) translate(0 ${y})" opacity="${o}"><rect x="30" y="52" width="200" height="96" rx="6" fill="#0c3a1c"/><rect x="33" y="50" width="196" height="94" rx="5" fill="url(#gr)"/><rect x="43" y="60" width="176" height="74" rx="3" fill="none" stroke="#e9ffe9" stroke-width="2.500" opacity=".8"/><circle cx="131" cy="97" r="28" fill="#0f5c2a"/><circle cx="131" cy="97" r="28" fill="none" stroke="#e9ffe9" stroke-width="2"/></g>`).join('')}
    <path d="M147 82.500A20 20 0 1 0 147 111.500M109 92H137M109 102H134" fill="none" stroke="#fff" stroke-width="6.500" stroke-linecap="round" transform="rotate(4 130 110)"/>
    ${[[206, 160], [186, 168], [220, 172]].map(([x, y]) => `<ellipse cx="${x}" cy="${y + 4}" rx="24" ry="9" fill="#7a5208"/><ellipse cx="${x}" cy="${y}" rx="24" ry="9" fill="url(#g)"/>`).join('')}`,
};

// ---------------------------------------------------------------- the stage of an opening: 1828 x 860; the burst behind a card
function stage() {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1828 860" width="1828" height="860"><defs>${rad('a', [[0, '#39404d'], [0.45, '#14171d'], [1, '#050608']], 0.5, 0.46, 0.7)}${lin('fl', [[0, '#1b1f27'], [1, '#040506']], 0, 0, 0, 1)}${lin('bm', [[0, '#fff', 0.34], [1, '#fff', 0]], 0, 0, 0, 1)}<filter id="b" x="-.3" y="-.3" width="1.6" height="1.6"><feGaussianBlur stdDeviation="14"/></filter></defs>
    <rect width="1828" height="860" fill="url(#a)"/><g opacity=".5">${rays(914, 400, 46, 1300, 5, 0.1)}</g>
    ${[0, 1, 2, 3, 4].map((i) => `<path d="M-60 ${560 - i * 120}L914 ${170 - i * 120}L1888 ${560 - i * 120}" fill="none" stroke="#e30613" stroke-width="${i ? 3 : 10}" opacity="${P((0.5 - i * 0.1) * 100) / 100}"/>`).join('')}
    <path d="M0 700H1828V860H0Z" fill="url(#fl)"/><path d="M0 700H1828" stroke="#3a414e" stroke-width="2"/>
    ${[[260, 30], [640, 10], [1188, -10], [1568, -30]].map(([x, a]) => `<path d="M${x - 14} -20H${x + 14}L${x + 170 + a * 4} 800H${x - 170 + a * 4}Z" fill="url(#bm)" opacity=".34" filter="url(#b)"/><rect x="${x - 26}" y="0" width="52" height="14" rx="4" fill="#e8edf4"/>`).join('')}
    <ellipse cx="914" cy="742" rx="640" ry="52" fill="#fff" opacity=".07"/></svg>`;
}
const burst = (c1, c2) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 700 700" width="700" height="700"><defs>${rad('q', [[0, '#fff', 1], [0.16, c1, 0.95], [0.5, c2, 0.35], [1, c2, 0]], 0.5, 0.5, 0.5)}${rad('mk', [[0, '#fff', 1], [0.5, '#fff', 0.6], [1, '#fff', 0]], 0.5, 0.5, 0.5)}<mask id="m"><rect width="700" height="700" fill="url(#mk)"/></mask></defs>
  <circle cx="350" cy="350" r="350" fill="url(#q)" opacity=".85"/><g mask="url(#m)">${rays(350, 350, 30, 350, 3, 0.9, '#fff')}</g></svg>`;

const ALL = {
  ...Object.fromEntries(Object.keys(SKINS).map((k) => [`card-${k}`, [CW, CH, () => card(k)]])),
  ...Object.fromEntries(Object.keys(PACK).map((k) => [`pack-${k}`, [PW, PH, () => pack(k)]])),
  ...Object.fromEntries(Object.keys(PACK).flatMap((k) => [[`packtop-${k}`, [PW, PH, () => pack(k, 'top')]], [`packbody-${k}`, [PW, PH, () => pack(k, 'body')]], [`beam-${k}`, [900, 620, () => beam(k)]],
    ...[0, 1, 2].map((i) => [`scrap-${k}-${i}`, [60, 60, () => scrap(k, i)]])])),
  ...Object.fromEntries(Object.keys(PACK).map((k) => [`back-${k}`, [CW, CH, () => back(k)]])),
  ...Object.fromEntries(Object.keys(ICONS).map((k) => [`icon-${k}`, [260, 200, () => icon(ICONS[k])]])),
  stage: [1828, 860, stage],
  'burst-gold': [700, 700, () => burst('#ffe27a', '#ff9d1e')], 'burst-epic': [700, 700, () => burst('#f3a6ff', '#7a2bff')], 'burst-rare': [700, 700, () => burst('#a8dcff', '#1d6bff')],
};
module.exports = { ALL, carFront };

if (require.main === module) (async () => {
  if (!browser) throw new Error('no Chromium found: set CHROME');
  const want = process.argv.slice(2), names = Object.keys(ALL).filter((n) => !want.length || want.some((w) => n.startsWith(w)));
  fs.mkdirSync(OUT, { recursive: true });
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'acrd-packs-'));
  for (const n of names) {
    const [w, h, f] = ALL[n], src = path.join(tmp, n + '.html'), png = path.join(tmp, n + '.png'), K = n === 'stage' || n.startsWith('burst') || n.startsWith('beam') ? 1 : 2;
    fs.writeFileSync(src, `<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:transparent}svg{display:block}</style>${f()}`);
    const profile = fs.mkdtempSync(path.join(tmp, 'p-'));
    execFileSync(browser, ['--headless=new', '--disable-gpu', '--hide-scrollbars', `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check', '--default-background-color=00000000',
      `--force-device-scale-factor=${K}`, `--window-size=${w},${h + 120}`, '--virtual-time-budget=5000', `--screenshot=${png}`, 'file:///' + src.replace(/\\/g, '/')], { stdio: 'ignore', timeout: 60000 });
    const img = sharp(png).extract({ left: 0, top: 0, width: w * K, height: h * K });
    const out = path.join(OUT, n + (n === 'stage' ? '.jpg' : '.png'));
    if (n === 'stage') await img.flatten({ background: '#050608' }).jpeg({ quality: 86, mozjpeg: true }).toFile(out);
    else await img.resize(n.startsWith('card') || n.startsWith('back') ? 495 : n.startsWith('pack') ? 570 : n.startsWith('icon') ? 390 : n.startsWith('scrap') ? 80 : n.startsWith('beam') ? 900 : 560).png({ palette: true, quality: 92, effort: 9, dither: 0.8 }).toFile(out);
    console.log(n, fs.statSync(out).size);
  }
  fs.rmSync(tmp, { recursive: true, force: true, maxRetries: 3 });
})();
