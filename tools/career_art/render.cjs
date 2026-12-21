// CAREER's pictures: the sponsors', the teams' and the championships' logos, drawn for ACR Daily (made-up names, no
// brand's marks), by Chromium from the sheet below; their fonts are from Google Fonts, all under the SIL Open Font
// License. From the repository's root: node tools/career_art/render.cjs
//   client/acr_daily/careerart/<kind>-<key>.png       the logo alone, transparent, 480 x 160 (white words: dark pages)
//   client/acr_daily/careerart/<kind>-<key>-tile.jpg  sponsors and teams: the logo on its colour, 480 x 270
//   server/src/careerart.js                          the logos as WEBP (base64), 300 x 100, for the website (/career/art/<name>.webp)
// The keys are the server's (src/careerdata.js SPONSORS, TEAMS, CHAMPS).
const fs = require('fs');
const path = require('path');
const sharp = require(path.join(__dirname, '../../server/node_modules/sharp'));

const ROOT = path.join(__dirname, '../..');
const OUT = path.join(ROOT, 'client/acr_daily/careerart');
const TIER_C = { rookie: '#30D158', club: '#5BA8FF', national: '#BF5AF2', continental: '#FF9F0A', world: '#FFD60A' };
const LEVEL = { rookie: 1, club: 2, national: 3, continental: 4, world: 5 };

const P = (a, r, cx = 50, cy = 50) => [cx + r * Math.sin(a * Math.PI / 180), cy - r * Math.cos(a * Math.PI / 180)].map((v) => +v.toFixed(2));
const ring = (n, f) => Array.from({ length: n }, (_, i) => f(i * 360 / n, i)).join('');

// ---------------------------------------------------------------- the sponsors' marks (100 x 100: m = the mark's
// colour, k = its cut-outs: the page's black on a logo, the tile's colour on a tile)
const MARK = {
  kestrel: `<path class="m" d="M6 64 58 14H94L42 64Z"/><path class="m" d="M30 88 62 56H92L60 88Z" opacity=".72"/><path class="m" d="M4 88 18 74H42L28 88Z" opacity=".45"/>`,
  halden: `<path class="m" d="M50 4 90 16V50C90 74 72 89 50 97 28 89 10 74 10 50V16Z"/><path class="k" d="M33 28H43V45H57V28H67V74H57V55H43V74H33Z"/>`,
  nordlys: `<circle cx="50" cy="50" r="39" fill="none" stroke="var(--m)" stroke-width="16" pathLength="100" stroke-dasharray="3.75 1.25"/>
    <circle cx="50" cy="50" r="27" fill="none" stroke="var(--m)" stroke-width="3"/>
    <path d="M30 57C38 40 48 66 58 46S70 40 72 43" fill="none" stroke="var(--m)" stroke-width="5.5" stroke-linecap="round"/>`,
  bramble: `<g transform="rotate(35 50 50)"><ellipse class="m" cx="50" cy="50" rx="30" ry="43"/>
    <path d="M50 9C33 33 67 63 50 91" fill="none" stroke="var(--k)" stroke-width="6.5" stroke-linecap="round"/></g>`,
  ferrovia: `<path class="m" d="M30 18H96L84 36H18Z"/><path class="m" d="M20 41H86L74 59H8Z" opacity=".8"/><path class="m" d="M10 64H76L64 82H-2Z" opacity=".6"/>`,
  copperline: `<path class="m" d="M50 38 64 96H55L50 74 45 96H36Z"/><circle class="m" cx="50" cy="32" r="8"/>
    ${[18, 31, 44].map((r, i) => [[45, 135], [-135, -45]].map(([a, b]) => `<path d="M${P(a, r, 50, 32)}A${r} ${r} 0 0 1 ${P(b, r, 50, 32)}" fill="none" stroke="var(--m)" stroke-width="7" stroke-linecap="round" opacity="${1 - i * 0.25}"/>`).join('')).join('')}`,
  atlas: `<circle class="m" cx="50" cy="52" r="40"/><circle class="k" cx="50" cy="52" r="13"/>
    ${ring(10, (a) => { const [x, y] = P(a, 27, 50, 52); return `<circle class="k" cx="${x}" cy="${y}" r="3.6"/>`; })}
    ${ring(5, (a) => { const [x, y] = P(a + 36, 19, 50, 52); return `<circle class="m2" cx="${x}" cy="${y}" r="2.2"/>`; })}
    <path d="M${P(-62, 46, 50, 52)}A46 46 0 0 1 ${P(-8, 46, 50, 52)}" fill="none" stroke="#E30613" stroke-width="13" stroke-linecap="round"/>`,
  vireo: `<path class="m" d="M88 10C40 10 10 36 12 90 64 90 90 60 88 10Z"/><path class="k" d="M56 26 36 58H50L42 82 68 46H53Z"/>`,
  marlow: `<circle cx="50" cy="52" r="40" fill="none" stroke="var(--m)" stroke-width="6"/><rect class="m" x="45" y="1" width="10" height="8" rx="2"/>
    ${ring(12, (a, i) => `<line x1="${P(a, i % 3 ? 31 : 27, 50, 52)[0]}" y1="${P(a, i % 3 ? 31 : 27, 50, 52)[1]}" x2="${P(a, 35, 50, 52)[0]}" y2="${P(a, 35, 50, 52)[1]}" stroke="var(--m)" stroke-width="${i % 3 ? 2.5 : 4.5}"/>`)}
    <line x1="50" y1="52" x2="50" y2="26" stroke="var(--m)" stroke-width="5" stroke-linecap="round"/>
    <line x1="50" y1="52" x2="67" y2="60" stroke="var(--m)" stroke-width="4" stroke-linecap="round"/><circle class="m" cx="50" cy="52" r="5"/>`,
  granite: `<path class="m" d="M50 6 88 28 50 50 12 28Z"/><path class="m" d="M12 28 50 50V94L12 72Z" opacity=".72"/><path class="m" d="M88 28V72L50 94V50Z" opacity=".48"/>`,
  pinewood: `<circle cx="50" cy="50" r="45" fill="none" stroke="var(--m)" stroke-width="5"/>
    <path class="m" d="M50 13 67 39H58L73 59H62L78 79H22L38 59H27L42 39H33Z"/><rect class="m" x="45" y="78" width="10" height="11"/>`,
  riviera: `<path class="m" d="M16 58A34 34 0 0 1 84 58Z"/><rect class="k" x="10" y="40" width="80" height="3"/><rect class="k" x="10" y="48" width="80" height="4"/>
    <path d="M8 70q10.5-8 21 0t21 0 21 0 21 0" fill="none" stroke="var(--m)" stroke-width="5.5" stroke-linecap="round"/>
    <path d="M18 84q8-6 16 0t16 0 16 0 16 0" fill="none" stroke="var(--m)" stroke-width="5" stroke-linecap="round" opacity=".6"/>`,
  northwind: `<path class="m" d="M50 4 58 42 96 50 58 58 50 96 42 58 4 50 42 42Z"/>
    <path class="k" d="M50 4 58 42 50 50ZM96 50 58 58 50 50ZM50 96 42 58 50 50ZM4 50 42 42 50 50Z" opacity=".38"/><circle class="k" cx="50" cy="50" r="4"/>`,
};
const SPONSORS = [
  { key: 'kestrel', word: 'KESTREL', sub: 'FUELS', color: '#E4572E', font: "italic 800 70px 'Exo 2'" },
  { key: 'halden', word: 'Halden', sub: 'INSURANCE', color: '#2E86AB', mark: '#4BA3C7', font: "700 66px 'Montserrat'" },
  { key: 'nordlys', word: 'NORDLYS', sub: 'TYRES', color: '#3BB273', font: "italic 700 68px 'Chakra Petch'" },
  { key: 'bramble', word: 'Bramble', sub: 'COFFEE ROASTERS', color: '#8C5E3C', mark: '#C08552', font: "800 70px 'Fraunces'" },
  { key: 'ferrovia', word: 'FERROVIA', sub: 'LOGISTICS', color: '#F2A541', font: "400 60px 'Archivo Black'" },
  { key: 'copperline', word: 'copperline', sub: 'TELECOM', color: '#C46D3B', mark: '#DA8A55', font: "700 62px 'Space Grotesk'" },
  { key: 'atlas', word: 'ATLAS', sub: 'BRAKES', color: '#6C757D', mark: '#B4BCC4', font: "700 80px 'Oswald'" },
  { key: 'vireo', word: 'vireo', sub: 'ENERGY', color: '#9BC53D', font: "700 78px 'Quicksand'" },
  { key: 'marlow', word: 'MARLOW', sub: 'WATCHMAKERS', color: '#B8A44C', mark: '#D4BF62', font: "700 60px 'Cinzel'" },
  { key: 'granite', word: 'Granite', sub: 'BANK', color: '#4A4E69', mark: '#8F95BD', font: "400 74px 'DM Serif Display'" },
  { key: 'pinewood', word: 'PINEWOOD', sub: 'OUTDOOR', color: '#2D6A4F', mark: '#52B788', font: "400 82px 'Bebas Neue'" },
  { key: 'riviera', word: 'Riviera', sub: 'MOTORS', color: '#D62246', mark: '#EE3B5E', font: "italic 900 72px 'Playfair Display'" },
  { key: 'northwind', word: 'NORTHWIND', sub: 'AIR', color: '#5FA8D3', font: "italic 700 64px 'Titillium Web'" },
];

// ---------------------------------------------------------------- the teams' crests (100 x 110: the team's colour,
// a white edge, a white motif; no maker's badge)
const SHAPE = {
  shield: 'M50 4 92 14V54C92 80 72 96 50 106 28 96 8 80 8 54V14Z',
  roundel: 'M50 9A46 46 0 1 1 49.99 9Z',
  diamond: 'M50 4 96 55 50 106 4 55Z',
  hex: 'M50 5 93 30V80L50 105 7 80V30Z',
  square: 'M22 12H78Q90 12 90 24V86Q90 98 78 98H22Q10 98 10 86V24Q10 12 22 12Z',
};
const W = (s) => `<g fill="#fff">${s}</g>`;
const LETTER = (c, y = 84, s = 46) => `<text x="50" y="${y}" text-anchor="middle" font-family="Barlow Condensed" font-weight="800" font-style="italic" font-size="${s}" fill="#fff">${c}</text>`;
const TEAMS = [
  { key: 'arden', big: 'ARDEN', sub: 'RALLY TEAM', color: '#1D3557', shape: 'shield', motif: W('<path d="M8 36 92 18V34L8 52Z"/>') + LETTER('A', 92) },
  { key: 'bohemia', big: 'BOHEMIA', sub: 'MOTORSPORT', color: '#2A9D8F', shape: 'diamond', motif: W('<path d="M33 48 37 30 50 40 63 30 67 48Z"/>') + LETTER('B', 86, 40) },
  { key: 'hanseatic', big: 'HANSEATIC', sub: 'RACING', color: '#264653', shape: 'roundel',
    motif: `<circle cx="50" cy="55" r="31" fill="none" stroke="#fff" stroke-width="5"/>${ring(12, (a) => `<rect x="47" y="18" width="6" height="9" fill="#fff" transform="rotate(${a} 50 55)"/>`)}${LETTER('H', 72, 44)}` },
  { key: 'hanriver', big: 'HAN RIVER', sub: 'MOTORSPORT', color: '#457B9D', shape: 'roundel',
    motif: [40, 55, 70].map((y, i) => `<path d="M22 ${y}q7-7 14 0t14 0 14 0 14 0" fill="none" stroke="#fff" stroke-width="${6 - i}" stroke-linecap="round" opacity="${1 - i * 0.2}"/>`).join('') },
  { key: 'chevron', big: 'CHEVRON', sub: 'RALLY', color: '#E63946', shape: 'shield', motif: W('<path d="M18 72 50 40 82 72V90L50 58 18 90Z"/><circle cx="50" cy="26" r="6"/>') },
  { key: 'mayfair', big: 'MAYFAIR', sub: 'MINIS', color: '#2B2D42', shape: 'square',
    motif: W(Array.from({ length: 16 }, (_, i) => (i + (i >= 8 ? 1 : 0)) % 2 ? '' : `<rect x="${18 + (i % 8) * 8}" y="${22 + (i >= 8 ? 8 : 0)}" width="8" height="8"/>`).join('')) + LETTER('MM', 86, 40) },
  { key: 'torino', big: 'TORINO', sub: 'CORSE', color: '#0B3954', shape: 'shield', motif: W('<path d="M50 14 53 40 60 54V62H67V96H33V62H40V54L47 40Z"/>') },
  { key: 'mirafiori', big: 'MIRAFIORI', sub: 'RALLY CLUB', color: '#C1121F', shape: 'roundel',
    motif: ring(5, (a) => `<ellipse cx="50" cy="38" rx="10" ry="16" fill="#fff" transform="rotate(${a} 50 55)"/>`) + '<circle cx="50" cy="55" r="7" fill="#C1121F"/>' },
  { key: 'danube', big: 'DANUBE', sub: 'RALLY TEAM', color: '#6D6875', shape: 'hex',
    motif: W('<rect x="30" y="26" width="6" height="46"/><rect x="64" y="26" width="6" height="46"/><rect x="6" y="60" width="88" height="6"/>')
      + '<path d="M6 54Q20 54 33 28 50 52 67 28 80 54 94 54" fill="none" stroke="#fff" stroke-width="3.5"/>'
      + '<path d="M14 84q9-7 18 0t18 0 18 0 18 0" fill="none" stroke="#fff" stroke-width="4.5" stroke-linecap="round"/>' },
  { key: 'pleiades', big: 'PLEIADES', sub: 'MOTORSPORT', color: '#1E40AF', shape: 'roundel',
    motif: '<ellipse cx="50" cy="58" rx="34" ry="13" fill="none" stroke="#fff" stroke-width="4" transform="rotate(-24 50 58)"/>' + W('<path d="M62 22 65 33 76 36 65 39 62 50 59 39 48 36 59 33Z"/><circle cx="50" cy="58" r="8"/>') },
  { key: 'dieppe', big: 'DIEPPE', sub: 'CLASSIC', color: '#0077B6', shape: 'shield',
    motif: W('<path d="M48 20V74H22Z"/><path d="M54 30 78 74H54Z"/>') + '<path d="M18 84q8-6 16 0t16 0 16 0 16 0" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round"/>' },
  { key: 'portello', big: 'PORTELLO', sub: 'HISTORIC', color: '#9D0208', shape: 'shield', motif: W('<path d="M24 96V58A26 26 0 0 1 76 58V96H63V60A13 13 0 0 0 37 60V96Z"/><path d="M45 26H55L53 36H47Z"/>') },
];

// ---------------------------------------------------------------- the championships' badges (the tier's colour,
// its rank in chevrons: one at Rookie, five at World; Historic in a double ring)
const CHAMPS = [
  ['rookie-m', 'Junior Rally Cup'], ['rookie-h', 'Historic Trophy'], ['club-m', 'Kit Car Cup'], ['club-h', 'Classic Club Series'],
  ['national-m', 'National Rally2'], ['national-h', 'National Historic'], ['continental-m', 'Group A Masters'],
  ['continental-h', 'Group B Trophy'], ['world-m', 'World Rally Series'], ['world-h', 'Group S Legends'],
].map(([key, name]) => ({ key, name, tier: key.split('-')[0], historic: key.endsWith('-h') }));
function badge(c) {
  const col = TIER_C[c.tier];
  const n = LEVEL[c.tier];
  const chev = Array.from({ length: n }, (_, i) => { const y = 78 - i * 11 - (5 - n) * 5.5; return `<path d="M30 ${y} 50 ${y - 10} 70 ${y}V${y + 6}L50 ${y - 4} 30 ${y + 6}Z"/>`; }).join('');
  return c.historic
    ? `<circle cx="50" cy="55" r="46" fill="#141417" stroke="${col}" stroke-width="5"/><circle cx="50" cy="55" r="37" fill="none" stroke="${col}" stroke-width="2"/><g fill="${col}">${chev}</g>`
    : `<path d="${SHAPE.hex}" fill="${col}"/><g fill="#0A0A0B">${chev}</g>`;
}

// the preseason's badge (src/careerpreseason.js, the New Year Warm-Up; 21 Dec 2026): the championships' hexagon in ice
// blue (a winter rally, before any tier's colour), a sun rising for the new year
const PRESEASON_C = '#64D2FF';
function preseasonBadge() {
  const rays = [-60, -30, 0, 30, 60].map((a) => { const [x1, y1] = P(a, 22, 50, 70); const [x2, y2] = P(a, 33, 50, 70); return `<path d="M${x1} ${y1}L${x2} ${y2}" stroke="#0A0A0B" stroke-width="5.5" stroke-linecap="round"/>`; }).join('');
  return `<path d="${SHAPE.hex}" fill="${PRESEASON_C}"/><path d="M33 70a17 17 0 0 1 34 0Z" fill="#0A0A0B"/>${rays}<path d="M24 77H76" stroke="#0A0A0B" stroke-width="5.5" stroke-linecap="round"/>`;
}
const PRESEASON_CELL = `<div class="cell" id="champ-preseason"><div class="logo champ" style="--t:${PRESEASON_C}">
      <svg class="crest" viewBox="0 0 100 110">${preseasonBadge()}</svg>
      <div class="word"><b>NEW YEAR WARM-UP</b><i>PRESEASON  ·  2027</i></div></div></div>`;

// ---------------------------------------------------------------- the sheet
const FONTS = ['Exo+2:ital,wght@1,800', 'Montserrat:wght@700', 'Chakra+Petch:ital,wght@1,700', 'Fraunces:opsz,wght@72,800',
  'Archivo+Black', 'Space+Grotesk:wght@700', 'Oswald:wght@700', 'Quicksand:wght@700', 'Cinzel:wght@700', 'DM+Serif+Display',
  'Bebas+Neue', 'Playfair+Display:ital,wght@1,900', 'Titillium+Web:ital,wght@1,700', 'Barlow+Condensed:ital,wght@0,600;0,700;0,800;1,800'];
function sheet() {
  const sp = SPONSORS.map((s) => {
    const mk = s.mark || s.color;
    const logo = (tile) => `<div class="logo" style="--m:${tile ? '#fff' : mk};--k:${tile ? 'var(--bg)' : '#0A0A0B'};--sub:${tile ? 'rgba(255,255,255,.78)' : mk}">
      <svg class="mark" viewBox="0 0 100 100">${MARK[s.key]}</svg><div class="word"><b style="font:${s.font}">${s.word}</b><i>${s.sub}</i></div></div>`;
    return `<div class="cell" id="sponsor-${s.key}">${logo(false)}</div><div class="tile" id="sponsor-${s.key}-tile" style="--c:${s.color}">${logo(true)}</div>`;
  }).join('');
  const tm = TEAMS.map((t) => {
    const logo = `<div class="logo team"><svg class="crest" viewBox="0 0 100 110"><defs><clipPath id="c-${t.key}"><path d="${SHAPE[t.shape]}"/></clipPath></defs>
      <path d="${SHAPE[t.shape]}" fill="${t.color}"/><g clip-path="url(#c-${t.key})">${t.motif}</g><path d="${SHAPE[t.shape]}" fill="none" stroke="#fff" stroke-width="4"/></svg>
      <div class="word"><b>${t.big}</b><i>${t.sub}</i></div></div>`;
    return `<div class="cell" id="team-${t.key}">${logo}</div><div class="tile" id="team-${t.key}-tile" style="--c:${t.color}">${logo}</div>`;
  }).join('');
  const ch = CHAMPS.map((c) => `<div class="cell" id="champ-${c.key}"><div class="logo champ" style="--t:${TIER_C[c.tier]}">
      <svg class="crest" viewBox="0 0 100 110">${badge(c)}</svg>
      <div class="word"><b class="${c.historic ? 'h' : ''}">${c.name.toUpperCase()}</b><i>${c.tier.toUpperCase()}${c.historic ? '  ·  HISTORIC' : ''}</i></div></div></div>`).join('');
  return `<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?${FONTS.map((f) => 'family=' + f).join('&')}&display=block" rel="stylesheet">
<style>
body{margin:0;background:#0A0A0B;display:flex;flex-wrap:wrap;gap:10px;width:980px}
.cell{width:480px;height:160px}
.logo{width:480px;height:160px;box-sizing:border-box;padding:0 16px;display:flex;align-items:center;gap:20px}
.mark{width:112px;height:112px;flex:none;overflow:visible}.mark .m{fill:var(--m)}.mark .k{fill:var(--k)}.mark .m2{fill:var(--m);opacity:.5}
.crest{width:118px;height:130px;flex:none;overflow:visible}
.word{min-width:0;flex:1;display:flex;flex-direction:column;justify-content:center}
.word b{display:block;color:#fff;white-space:nowrap;line-height:.95;font-synthesis:none}
.word i{display:block;font:700 19px/1 'Barlow Condensed';font-style:normal;letter-spacing:.34em;color:var(--sub);margin-top:10px;white-space:nowrap}
.team .word b{font:800 italic 58px/1 'Barlow Condensed';letter-spacing:.01em}.team .word i{color:rgba(255,255,255,.72)}
.champ .word b{font:800 italic 48px/1 'Barlow Condensed'}.champ .word b.h{font:700 46px/1 'Oswald';letter-spacing:.02em}
.champ .word i{color:var(--t)}
.tile{width:480px;height:270px;position:relative;overflow:hidden;display:flex;align-items:center;justify-content:center;
  --bg:color-mix(in srgb,var(--c) 52%,#000);
  background:radial-gradient(120% 90% at 18% 10%,color-mix(in srgb,var(--c) 85%,#000) 0,transparent 62%),linear-gradient(140deg,color-mix(in srgb,var(--c) 58%,#000),color-mix(in srgb,var(--c) 24%,#000))}
.tile:before{content:'';position:absolute;inset:0;background:repeating-linear-gradient(115deg,rgba(255,255,255,.045) 0 2px,transparent 2px 26px)}
.tile:after{content:'';position:absolute;left:0;right:0;bottom:0;height:6px;background:var(--c)}
.tile .logo{position:relative;transform:scale(.94)}
</style></head><body>
${sp}${tm}${ch}${PRESEASON_CELL}
</body></html>`;
}

module.exports = { sheet, CHAMPS, OUT, PRESEASON_CELL };

if (require.main === module) (async () => {
  const { chromium } = require('playwright');
  fs.mkdirSync(OUT, { recursive: true });
  const html = sheet();
  fs.writeFileSync(path.join(__dirname, 'sheet.html'), html);
  const b = await chromium.launch();
  const p = await b.newPage({ deviceScaleFactor: 2, viewport: { width: 980, height: 900 } });
  await p.goto('file://' + path.join(__dirname, 'sheet.html'));
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(1500);
  await p.evaluate(() => {           // each word as large as fits its logo, once every font is in
    for (const b of document.querySelectorAll('.word b')) {
      let s = parseFloat(getComputedStyle(b).fontSize);
      while (b.scrollWidth > b.parentElement.clientWidth && s > 20) { s -= 1; b.style.fontSize = s + 'px'; }
    }
  });
  const missing = await p.evaluate(() => [...document.fonts].filter((f) => f.status !== 'loaded').map((f) => f.family + ' ' + f.style + ' ' + f.weight));
  if (missing.length) console.error('fonts not loaded:', missing.join(', '));
  await p.evaluate(() => { document.body.style.background = 'transparent'; });   // (the logos: clear behind them)
  const web = {};
  const ids = await p.evaluate(() => [...document.querySelectorAll('.cell, .tile')].map((e) => e.id));
  for (const id of ids) {
    const buf = await p.locator('#' + id).screenshot({ omitBackground: !id.endsWith('-tile') });
    if (id.endsWith('-tile')) {
      await sharp(buf).resize(480, 270).jpeg({ quality: 86, mozjpeg: true }).toFile(path.join(OUT, id + '.jpg'));
    } else {
      await sharp(buf).resize(480, 160).png({ palette: true, quality: 92, effort: 10 }).toFile(path.join(OUT, id + '.png'));
      web[id] = (await sharp(buf).resize(300, 100).webp({ quality: 80, alphaQuality: 80, effort: 6 }).toBuffer()).toString('base64');
    }
  }
  await b.close();
  const js = '// CAREER\'s logos for the website (/career/art/<name>.webp): made by tools/career_art/render.cjs, do not edit.\n'
    + 'export const CAREER_ART = {\n' + Object.entries(web).map(([k, v]) => `  '${k}': '${v}',`).join('\n') + '\n};\n';
  fs.writeFileSync(path.join(ROOT, 'server/src/careerart.js'), js);
  console.log(ids.length, 'pictures;', (js.length / 1024).toFixed(0), 'KB of website logos');
})();
