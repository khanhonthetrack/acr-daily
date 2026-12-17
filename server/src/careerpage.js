// /career: CAREER on the website (src/career.js, docs/career.md): the ladder from Rookie to World (each championship's
// logo, its cars and the size of their runs), this season's five rallies, the one 20-stage route each tier drives a part
// of, the points, any championship's standings, the sponsor (a target and a rival each rally), the garage (the dealer's
// runs, the auction house and its lots), the store's packs and their odds, the money, the legends; the signed-in driver's own career at the top. Driven in
// the app (the game's CAREER tab). Hidden for now, like LICENCES beside it (/licences): linked from nowhere, out
// of search engines (src/index.js).
//
// The look is LICENCES' (src/licencespage.js) and the app's: black and white, hard edges, big condensed numbers, red
// for what matters, each tier its colour; the logos drawn for CAREER (/career/art/: tools/career_art). Money is euros,
// the career's own (never ACR Daily's credits).

import { shell } from './leaguepages.js';
import { t, tq } from './i18n.js';
import { rulesOut } from './career.js';
import { CAREER, ROTATIONS, rallyAt, rallyName, rallyWindow, routeSlots, seasonAt, sideCalendar, SIDES, targetOf } from './careerdata.js';
import { epochOf } from './careerhooks.js';
import { calendarLinks } from './careercal.js';

const SHOT = { Wales: 'wales', Greece: 'greece', Alsace: 'alsace', Sweden: 'sweden', 'Monte Carlo': 'monte-carlo' };
const TIER_C = { rookie: '#30D158', club: '#5BA8FF', national: '#BF5AF2', continental: '#FF9F0A', world: '#FFD60A' };
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const eur = (n) => `€${Math.round(n || 0).toLocaleString('en-US')}`;
const pct = (x) => `${Math.round(x * 100)} %`;
const art = (name, alt, cls = 'logo') => `<img class="${cls}" src="/career/art/${esc(name)}.webp" alt="${esc(alt)}" loading="lazy">`;

const CSS = `<style>
.cw{max-width:1200px}
.csub{display:flex;gap:0;border:1px solid #2b2b31;width:max-content;margin:0 0 14px}
.csub a{padding:9px 18px;font:700 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.18em;text-transform:uppercase;color:#a1a1aa;text-decoration:none;border-right:1px solid #2b2b31}
.csub a:last-child{border-right:0}.csub a.on{background:#f4f4f5;color:#000}.csub a:hover:not(.on){background:#1c1c21;color:#f4f4f5}
.chero{position:relative;overflow:hidden;border:1px solid #2b2b31;background:#000;min-height:350px;display:grid;grid-template-columns:1fr 400px;gap:24px;padding:30px 30px 26px;border-bottom:4px solid #FF4655}
@media(max-width:900px){.chero{grid-template-columns:1fr}}
.chero .bg{position:absolute;inset:0;background-size:cover;background-position:center;opacity:.55}
.chero .bg:after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,#000 0%,rgba(0,0,0,.88) 40%,rgba(0,0,0,.4) 75%,rgba(0,0,0,.8) 100%)}
.chero .txt,.chero .mine{position:relative}
.kick{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.24em;color:#FF4655;text-transform:uppercase}
.chero h1{margin:8px 0 0;font:700 84px/.9 'Barlow Condensed',sans-serif;text-transform:uppercase}
.chero h1 span{display:block;font-size:22px;letter-spacing:.32em;color:#a1a1aa;margin-top:10px;font-weight:600}
.chero p{max-width:600px;color:#d4d4d8;font-size:16px;line-height:1.55;margin:16px 0 0}
.steps{display:flex;margin-top:20px;border:1px solid #2b2b31;width:max-content;max-width:100%;flex-wrap:wrap}
.steps div{padding:8px 14px;border-right:1px solid #2b2b31;font:600 13px/1.2 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:#a1a1aa;background:rgba(0,0,0,.6)}
.steps div:last-child{border-right:0}.steps b{color:#f4f4f5;margin-right:6px}
.mine{background:rgba(10,10,11,.88);border:1px solid #2b2b31;padding:20px 22px;align-self:start;backdrop-filter:blur(4px)}
.mine .k{font:700 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.2em;color:#85858e;text-transform:uppercase}
.mine .logo{display:block;width:300px;max-width:100%;height:auto;margin:8px 0 2px}
.mine h3{margin:6px 0 2px;font:700 30px/1 'Barlow Condensed',sans-serif;text-transform:uppercase}
.mine .sub{font:600 14px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.12em;color:#a1a1aa;text-transform:uppercase}
.mine .nums{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin:14px 0 4px;border-top:1px solid #2b2b31;padding-top:12px}
.mine .nums b{display:block;font:700 30px/1 'Barlow Condensed',sans-serif}.mine .nums b.bad{color:#FF453A}.mine .nums b.up{color:#30D158}
.mine .nums small{display:block;font-size:12px;color:#a1a1aa;margin-top:4px}
.mine p{font-size:14px;color:#a1a1aa;margin:10px 0 0;line-height:1.45}
.mine .steam{margin-top:12px}
.sec{margin:34px 0 0}.sec>h2{font:700 30px/1 'Barlow Condensed',sans-serif;letter-spacing:.04em;text-transform:uppercase;margin:0 0 4px}
.sec>.lead{color:#a1a1aa;font-size:15px;margin:0 0 14px;max-width:860px;line-height:1.5}
.ladder{display:grid;grid-template-columns:repeat(5,1fr);gap:8px}
@media(max-width:1000px){.ladder{grid-template-columns:repeat(2,1fr)}}
.tier{background:#000;border:1px solid #2b2b31;border-top:4px solid var(--t);padding:14px 14px 12px;position:relative}
.tier .n{font:700 46px/1 'Barlow Condensed',sans-serif;color:var(--t)}
.sec>h3{margin:26px 0 6px;font:700 26px/1 'Barlow Condensed',sans-serif;text-transform:uppercase}
.tier h3{margin:2px 0 0;font:700 24px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase}
.tier .lic{font:600 12px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.14em;color:var(--t);text-transform:uppercase;margin-top:4px}
.tier .fmt{margin:10px 0;font-size:13px;color:#d4d4d8;line-height:1.5;border-top:1px solid #2b2b31;padding-top:10px}
.tier .ch{margin-top:10px}.tier .ch .logo{width:100%;height:auto;display:block}
.tier .ch i{display:block;font-style:normal;font-size:12px;color:#a1a1aa;line-height:1.45}
.rallies{display:grid;grid-template-columns:repeat(5,1fr);gap:8px}
@media(max-width:900px){.rallies{grid-template-columns:repeat(2,1fr)}}
.sides{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:8px}
@media(max-width:900px){.sides{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:520px){.sides{grid-template-columns:minmax(0,1fr)}}
.sd{background:#111114;border:1px solid #2b2b31;padding:12px 14px}.sd.now{border-color:#fff}
.sd .tag{display:inline-block;background:#000;font:700 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;padding:5px 8px;text-transform:uppercase}
.sd.now .tag{background:#30D158;color:#000}
.sd b{display:block;margin-top:8px;font:700 22px/1.05 'Barlow Condensed',sans-serif;text-transform:uppercase}
.sd .d{font-size:12px;color:#a1a1aa;margin-top:3px}.sd p{font-size:13px;color:#d4d4d8;line-height:1.45;margin:8px 0 0}
.sd .pay{font-size:13px;color:#30D158;font-weight:600;margin-top:6px}
.ry{background:#000;border:1px solid #2b2b31;overflow:hidden}
.ry .pic{position:relative;aspect-ratio:16/10;background-size:cover;background-position:center}
.ry .pic:after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.1) 30%,rgba(0,0,0,.85))}
.ry .tag{position:absolute;left:10px;top:10px;z-index:1;background:#000;font:700 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;padding:5px 8px;text-transform:uppercase}
.ry.fin .tag,.ry.now .tag{background:#E30613}
.ry .nm{position:absolute;left:12px;bottom:10px;z-index:1;font:700 28px/1 'Barlow Condensed',sans-serif;text-transform:uppercase}
.ry .d{padding:10px 12px;font:600 13px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.1em;color:#a1a1aa;text-transform:uppercase}
.ry.now{border-color:#f4f4f5}.ry.now .d{color:#30D158}.ry.past{opacity:.5}
.route{background:#000;border:1px solid #2b2b31;padding:16px 18px;overflow-x:auto}
.route .g{display:grid;grid-template-columns:130px repeat(var(--n),minmax(26px,1fr));gap:4px;align-items:center;min-width:760px}
.route .h{font:700 12px/1 'Barlow Condensed',sans-serif;color:#a1a1aa;text-align:center;padding:6px 0;background:#1c1c21}
.route .h.s{box-shadow:inset 3px 0 #FF4655}
.route .day{font:700 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.18em;color:#85858e;text-transform:uppercase}
.route .tn{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;border-left:4px solid var(--t);padding-left:8px}
.route .c{height:12px;background:var(--t)}.route .c.off{background:transparent;border:1px solid #2b2b31;height:10px}
.route .note{margin-top:10px}
.pts{display:grid;grid-template-columns:repeat(10,minmax(0,1fr));gap:6px}.pts div{text-align:center;background:#1c1c21;padding:6px 0}
.pts div b{display:block;font:700 26px/1 'Barlow Condensed',sans-serif}.pts div i{font:600 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;color:#85858e;font-style:normal}
.pts div.pod{background:#f4f4f5;color:#000}.pts div.pod i{color:#52525b}.pts.power div{background:#E30613}.pts.power div i{color:#fff}
.chips{display:grid;grid-template-columns:repeat(5,1fr);gap:6px;margin-bottom:12px}
@media(max-width:900px){.chips{grid-template-columns:repeat(2,1fr)}}
.chips button{background:#000;border:1px solid #2b2b31;padding:4px;cursor:pointer;color:#a1a1aa;font:600 13px/1 'Barlow Condensed',sans-serif}
.chips button img{width:100%;height:auto;display:block}.chips button.on{border-color:#f4f4f5;background:#1c1c21}
table.cst{width:100%;border-collapse:collapse;font-size:14px}
table.cst th{text-align:left;font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#85858e;padding:8px;border-bottom:1px solid #2b2b31}
table.cst td{padding:8px;border-bottom:1px solid #1c1c21}table.cst .r{text-align:right}
table.cst tr.up td:first-child{box-shadow:inset 4px 0 #30d158}table.cst tr.down td:first-child{box-shadow:inset 4px 0 #FF4655}
table.cst tr.me td{background:#1c1c21}
.zl{display:flex;gap:16px;font-size:13px;color:#a1a1aa;margin-top:10px}.zl i{display:inline-block;width:10px;height:10px;margin-right:6px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media(max-width:900px){.two{grid-template-columns:1fr}}
.money{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:16px}@media(max-width:900px){.money{grid-template-columns:minmax(0,1fr)}}
div.mtw{overflow-x:auto}table.mt{width:100%;border-collapse:collapse;font-size:14px;background:#000;border:1px solid #2b2b31}
table.mt th,table.mt td{padding:8px 10px;border-bottom:1px solid #1c1c21;text-align:right}table.mt th:first-child,table.mt td:first-child{text-align:left}
table.mt th{font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#85858e}
.box{background:#000;border:1px solid #2b2b31;padding:16px 18px}.box h4{margin:0 0 6px;font:700 18px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase}
.box p,.box li{font-size:14px;color:#d4d4d8;line-height:1.5}.box ul{margin:6px 0 0;padding-left:18px}.box+.box{margin-top:10px}.two>.box+.box{margin-top:0}
.cols2{columns:2;column-gap:28px}.cols2 li{break-inside:avoid}@media(max-width:900px){.cols2{columns:1}}
.lots{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:8px}
.lot{background:#000;border:1px solid #2b2b31;padding:12px 14px;border-left:4px solid var(--t)}
.lot b{display:block;font:700 19px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.03em;text-transform:uppercase}
.lot .c{font:600 12px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.1em;color:#85858e;text-transform:uppercase;margin-top:2px}
.lot .tg{display:inline-block;font:700 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;padding:3px 6px;background:#1c1c21;margin:8px 4px 0 0;text-transform:uppercase}
.lot .tg.w{background:#FFD60A;color:#000}
.lot .pr{display:flex;justify-content:space-between;align-items:end;margin-top:10px;border-top:1px solid #1c1c21;padding-top:8px}
.lot .pr strong{font:700 24px/1 'Barlow Condensed',sans-serif}.lot .pr span{font-size:12px;color:#a1a1aa;text-align:right;line-height:1.4}.lot .pr em{font-style:normal;white-space:nowrap}
.lot .bars{margin-top:8px;font-size:12px;color:#a1a1aa}.lot .bars div{display:grid;grid-template-columns:70px 1fr 34px;gap:6px;align-items:center;margin-top:3px}
.lot .bars i{height:5px;background:#2b2b31;display:block;position:relative}.lot .bars i s{position:absolute;inset:0 auto 0 0;background:var(--b)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:8px}
.sp{background:#000;border:1px solid #2b2b31;padding:10px 14px 14px;border-top:4px solid var(--c)}
.sp .logo{display:block;width:100%;max-width:300px;height:auto;margin:0 0 6px -6px}
.sp b{display:block;font:700 20px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.04em}
.sp .o{font-size:14px;color:#d4d4d8;margin:6px 0}.sp .t{font-size:12px;color:#a1a1aa;line-height:1.5}
.sp .q{font:600 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;text-transform:uppercase;color:#85858e;margin-top:8px}
.packs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}@media(max-width:800px){.packs{grid-template-columns:minmax(0,1fr)}}
.pk{background:#000;border:1px solid #2b2b31}.pk .hd{background:var(--c);color:#000;padding:14px 18px;display:flex;justify-content:space-between;align-items:end;font:700 40px/1 'Barlow Condensed',sans-serif;text-transform:uppercase}
.pk .hd small{font-size:15px;letter-spacing:.14em}.pk .bd{padding:12px 18px 14px}.pk .bd div{display:flex;justify-content:space-between;font-size:14px;color:#d4d4d8;padding:4px 0}.pk .bd div b{font:700 17px/1 'Barlow Condensed',sans-serif;color:var(--g,#f4f4f5)}
.legends{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:8px}
.leg{background:#000;border:1px solid #2b2b31;padding:12px 14px}.leg .s{font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;color:#85858e;text-transform:uppercase}
.leg ol{margin:8px 0 0;padding-left:22px;font-size:14px}
.note{color:#85858e;font-size:13px}
.cal{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0 6px}
.grps{display:flex;gap:6px;margin:8px 0}.grps button{background:#000;border:1px solid #2b2b31;color:#a1a1aa;font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;padding:7px 12px;cursor:pointer}.grps button.on{border-color:#f4f4f5;color:#f4f4f5}
td.r.drop{color:#52525b;text-decoration:line-through}
.quotes{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:8px}.qt{background:#000;border:1px solid #2b2b31;padding:14px 16px}.qt p{margin:0 0 8px;font-size:15px;line-height:1.5;color:#d4d4d8}.qt .s{font:600 12px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.14em;color:#85858e;text-transform:uppercase}.qt .s b{color:#FF4655}
</style>`;

/** The page. now: the time (the season and its rallies drawn); on: CAREER open on the server (else: "opens soon"). */
/** /career while CAREER is closed (CAREER_FROM empty or ahead; the user, 11 Dec 2026: "Career you can just write COMING
 *  SOON"): ROAD TO PRO coming soon, and LICENCES (/licences, a page of its own) open as a beta. */
export function careerSoonPage() {
  return shell(t('Career') + ' · ACR Daily', `${CSS}
  <div class="cw">
  <div class="chero" style="grid-template-columns:1fr"><div class="bg" style="background-image:url(/career/shot/wales.webp)"></div>
    <div class="txt"><div class="kick">${esc(t('Career'))}</div>
      <h1>${esc(t('Road to Pro'))}<span>${esc(t('Coming soon'))}</span></h1>
      <p>${esc(t('Seasons, a sponsor, a rival to beat and your own cars: from club rallies to the world championship.'))}</p>
      <p style="margin-top:22px"><a class="btn" href="/licences">${esc(t('Licences'))} (${esc(t('beta'))}) ›</a></p>
      <p style="font-size:14px;color:#a1a1aa">${esc(t('Earn your rally licence now: 75 short tests, Rookie to World, driven in the app (CAREER › LICENCE).'))}</p></div></div>
  </div>`);
}

export function careerPage(env, now = Date.now(), on = true) {
  const R = rulesOut();
  const epoch = epochOf(env);
  const CAL = calendarLinks((env && env.SITE_URL) || 'https://acrdaily.com');
  const s = seasonAt(Math.max(now, epoch), epoch);
  const rot = ROTATIONS[s.quarter];
  const live = now >= epoch ? rallyAt(s, now) : null;
  const next = [1, 2, 3, 4, 5].find((no) => rallyWindow(s, no).opens > now) || null;
  const shown = live || next || CAREER.rallies;
  const champs = Object.fromEntries(R.champs.map((c) => [c.key, c]));
  const tierName = Object.fromEntries(R.tiers.map((x) => [x.id, t(x.name)]));

  const hist = Object.fromEntries(R.historic.map((c) => [c.tier, c]));
  const ladder = R.tiers.map((x, i) => {
    const c = champs[`${x.id}-m`], h = hist[x.id];
    const cars = (list) => list.map((v) => `${esc(v.name)} · ${eur(v.price)} · ${esc(t('a run of {0}', v.run))}`).join('<br>');
    const side = () => `<div class="ch">${art(`champ-${c.key}`, c.name)}<i>${cars(c.cars)}</i></div>`
      + `<div class="ch"><b>${esc(t('Off weeks: {0}', h.name))}</b><i>${cars(h.cars)}</i></div>`;
    return `<div class="tier" style="--t:${TIER_C[x.id]}"><div class="n">${i + 1}</div><h3>${esc(t(x.name))}</h3>
      <div class="lic">${esc(t('{0} stages · {1}', x.stages, x.days > 1 ? t('{0} days', x.days) : t('1 day')))}</div>
      <div class="fmt">${esc(t('Prize money {0} a rally', eur(x.purse)))}<br>${esc(t('Season Finale: {0}', eur(x.finalePurse)))}</div>
      <div class="fmt">${esc(x.groups ? t('{0} groups of 30 · {1} places', x.groups, x.places) : t('Everyone else, in groups of 30'))}</div>
      ${side()}</div>`;
  }).join('');

  const rallies = rot.map((r, i) => {
    const no = i + 1, w = rallyWindow(s, no);
    const cls = no === CAREER.rallies ? ' fin' : '';
    const state = now >= epoch && w.closes <= now ? ' past' : live === no ? ' now' : '';
    const tag = no === CAREER.rallies ? t('Season Finale') : t('Rally {0}', no);
    return `<div class="ry${cls}${state}"><div class="pic" style="background-image:url(/career/shot/${SHOT[r]}.webp)"><span class="tag">${esc(tag)}</span><span class="nm">${esc(t(r))}</span></div>
      <div class="d"><span data-t="${w.opens}"></span> – <span data-t="${w.closes}"></span>${live === no ? ' · ' + esc(t('Open now')) : ''}</div></div>`;
  }).join('');

  // the off weeks' side events (src/careersides.js): no points, money (a Sponsor Day's sponsor is each tier's own)
  const sideOf = Object.fromEntries(R.sides.map((x) => [x.kind, x]));
  const sides = sideCalendar(s).map((x) => {
    const on = now >= x.opens && now < x.closes;
    const when = `<span data-t="${x.opens}"></span> – <span data-t="${x.closes - 1}"></span>`;
    return `<div class="sd${on ? ' now' : ''}"><span class="tag">${esc(t(SIDES[x.kind].name))}${on ? ' · ' + esc(t('Open now')) : ''}</span>
      <b>${esc(t(x.rally))}</b><div class="d">${esc(t('Week {0}', x.week))} · ${when}</div>
      <p>${esc(t(sideOf[x.kind].about))}</p><div class="pay">${esc(t('Rookie: {0}', sideOf[x.kind].pay.rookie))}</div></div>`;
  }).join('');

  // the route: 20 stages over three days (each day a loop driven twice), the part each tier drives
  const slots = routeSlots();
  const n = slots.length;
  const hdr = slots.map((x, i) => `<div class="h${x.service ? ' s' : ''}" title="${esc(t('Day {0}', x.day))}${x.service ? ' · ' + esc(t('Service Park before')) : ''}">${i + 1}</div>`).join('');
  const days = [1, 2, 3].map((d) => { const a = slots.findIndex((x) => x.day === d), b = slots.length - [...slots].reverse().findIndex((x) => x.day === d);
    return `<div class="day" style="grid-column:${a + 2} / ${b + 2}">${esc(t('Day {0}', d))}</div>`; }).join('');
  const tierRows = R.tiers.map((x) => `<div class="tn" style="--t:${TIER_C[x.id]}">${esc(t(x.name))}</div>${slots.map((_, i) =>
    `<div class="c${i < x.stages ? '' : ' off'}" style="--t:${TIER_C[x.id]}"></div>`).join('')}`).join('');

  const moneyRows = R.tiers.map((x) => `<tr><td>${esc(t(x.name))}</td><td>${eur(x.purse)}</td><td>${eur(x.finish)}</td>
    <td>${R.offers.map((o) => eur(x.offers[o.key].target)).join(' / ')}</td><td>${eur(x.offers.fair.rival)}</td><td>${eur(x.service)}</td><td>${eur(x.recovery)}</td></tr>`).join('');

  // the sponsor: the three offers with what each would ask of a driver expected 14th of 30, and the brands
  const OC = { safe: '#30D158', fair: '#5BA8FF', bold: '#FF4655' };
  const offers = R.offers.map((o) => `<div class="sp" style="--c:${OC[o.key]}"><b>${esc(t(o.name))}</b>
    <div class="o">${esc(t('P{0} or better', targetOf(o.key, 14, 30)))}</div>
    <div class="t">${esc(t('{0} when you do it, in Rookie', eur(R.tiers[0].offers[o.key].target)))}</div></div>`).join('');
  const brands = R.sponsors.map((x) => `<div class="sp" style="--c:${esc(x.color)}">${art(`sponsor-${x.key}`, x.name)}<b>${esc(x.name)}</b>
    <div class="q">${esc(t('From {0}', tierName[x.tier]))}</div></div>`).join('');

  // the dealer's packs: the three, their price in Rookie and their odds, and every card by its grade
  const PC = { bronze: '#C8814A', silver: '#C9CED6', gold: '#FFD60A' }, GC = { common: '#a1a1aa', rare: '#5BA8FF', epic: '#BF5AF2' };
  const GN = { common: t('Common'), rare: t('Rare'), epic: t('Epic') };
  const cardText = (c) => ({ cash: () => t('{0} in cash', eur(c.amount)), garage: () => t('{0} % off garage repairs, until it has saved {1}', c.pct, eur(c.left)),
    dealer: () => t('{0} % off new cars, until it has saved {1}', c.pct, eur(c.left)), service: () => t('{0} free minutes at the Service Park', c.left),
    truck: () => t('{0} free recovery trucks', c.left), borrow: () => t('a historic car borrowed for nothing, {0} times', c.left),
    contract: () => (c.left === 1 ? t('the sponsor pays {0} % more for your next rally', c.pct) : t('the sponsor pays {0} % more for your next {1} rallies', c.pct, c.left)) })[c.kind]();
  const packs = R.store.packs.map((p) => `<div class="pk" style="--c:${PC[p.key]}"><div class="hd"><span>${esc(t(p.name))}</span><small>${esc(t('{0} cards', p.cards))}</small></div>
    <div class="bd"><div><span>${esc(t('Price in Rookie'))}</span><b>${eur(p.price)}</b></div><div><span>${esc(t('A car in it'))}</span><b>${p.car >= 1 ? esc(t('always')) : pct(p.car)}</b></div>
    ${R.store.grades.map((g) => `<div style="--g:${GC[g]}"><span>${esc(t('Other cards: {0}', GN[g]))}</span><b>${p.odds[g]} %</b></div>`).join('')}</div></div>`).join('');
  const inPacks = R.store.grades.map((g) => `<div class="box" style="margin:0;border-top:4px solid ${GC[g]}"><h4>${esc(GN[g])}</h4><ul>${R.store.cards[g].map((c) => `<li>${esc(cardText(c))}</li>`).join('')}</ul></div>`).join('');

  const shot = `/career/shot/${SHOT[rot[shown - 1]]}.webp`;
  const A = R.auction;
  const kick = live ? t('{0} · open now', rallyName(live, rot[live - 1])) : next ? t('Next: {0}', rallyName(next, rot[next - 1])) : t('The season is over');

  return shell(t('Career') + ' · ACR Daily', `${CSS}
  <div class="cw">
  <nav class="csub"><a class="on" href="/career">${esc(t('Career'))}</a><a href="/licences">${esc(t('Licences'))} (${esc(t('beta'))})</a></nav>
  <div class="chero"><div class="bg" style="background-image:url(${shot})"></div>
    <div class="txt"><div class="kick">${esc(t('Career'))} · ${esc(s.name)} · ${esc(kick)}</div>
      <h1>${esc(t('From Rookie to World'))}<span>${esc(t('Your own money · your own cars'))}</span></h1>
      <p>${esc(t('Road to Pro: seasons of 13 weeks from Tuesday 5 January 2027, five events in each (four rallies of one 20-stage route, Rookies the first 8 stages, World all 20, and a Season Finale open all of week 12 on a shorter route), the best four counting. Start in Rookie with {0} of savings (at the opening, seeded by driver rating, with the start money of your tier). No licence is needed: every licence medal pays, those you have won already too. Buy a car new or at the auction house, and pick one sponsor for the season. Each rally it sets you a target and a rival to beat. The car keeps the damage you bring home, and its repairs are your one bill. At the season\'s end the top 5 of each group go up a tier and the bottom 10 go down.', eur(R.startMoney)))}</p>
      <div class="steps"><div><b>5</b>${esc(t('Events a season'))}</div><div><b>${R.best}</b>${esc(t('Best results count'))}</div><div><b>5</b>${esc(t('Tiers'))}</div><div><b>5</b>${esc(t('Championships'))}</div></div>
      <div class="cal"><a class="btn small" href="${esc(CAL.google)}" target="_blank" rel="noopener">${esc(t('Add to Google Calendar'))}</a><a class="btn small" href="${esc(CAL.outlook)}" target="_blank" rel="noopener">${esc(t('Add to Outlook'))}</a><a class="btn ghost small" href="${esc(CAL.webcal)}">${esc(t('Apple Calendar'))}</a><a class="btn ghost small" href="${esc(CAL.download)}">${esc(t('Download .ics'))}</a></div>
      <p style="font-size:14px;color:#a1a1aa">${esc(t('Driven in the app: the game\'s CAREER tab.'))}${on ? '' : ' ' + esc(t('CAREER opens soon.'))}</p></div>
    <div class="mine" id="mine"><div class="k">${esc(t('Your career'))}</div><p>${esc(t('Loading…'))}</p></div></div>

  <section class="sec"><h2>${esc(t('The ladder'))}</h2>
    <p class="lead">${esc(t('Five tiers, one championship each, in groups of 30: World one group, Continental two, National four, Club eight, Rookie everyone else. At a season\'s end every group\'s top 5 go up and its bottom 10 go down (World: none up; Rookie: the tier\'s top 80 up, none down), and empty seats are filled from the best of the tier below. Everyone in a group is in its standings: a season not driven scores 0 and goes down.'))}</p>
    <div class="ladder">${ladder}</div></section>

  <section class="sec"><h2>${esc(t('This season'))} · ${esc(s.name)}</h2>
    <p class="lead">${esc(t('Weeks 1-2, 4-5, 7-8 and 10-11: a rally each, open two weeks, the same stages for every championship, hidden until you drive them. Week 12: the Season Finale, one day, open one week: double the prize money, half as many points again. Week 13: the off-season (the next season\'s new cars at the dealer and your sponsor offers). The order of the countries turns with the seasons.'))}</p>
    <div class="rallies">${rallies}</div>
    <p class="lead" style="margin-top:18px">${esc(t('The off weeks: a Test Day, a Fan Show and a Sponsor Day, single player and open all week, and Weekend Warriors, open from Friday to Sunday. In a historic car of your tier\'s class, your own or borrowed for {0} of its price an event, Hardcore Mode, the damage in and out. No points, only money: it grows with the tier.', pct(R.econ.historicRentShare)))}</p>
    <div class="sides">${sides}</div></section>

  <section class="sec"><h2>${esc(t('The route'))}</h2>
    <p class="lead">${esc(t('Every rally is one route: three days, each a loop of stages driven twice, a Service Park before each pass. Every tier drives it from the start; the higher the tier, the further: everyone drives, some drive more.'))}</p>
    <p class="lead"><b>${esc(t('Hardcore Mode, no respawn, in every tier: a car that can\'t go on is retired, and keeps its damage.'))}</b></p>
    <p class="lead">${esc(t('Superrally: retire on a stage and you may rejoin once, at the next Service Park, or else at the Power Stage with a Service Park of your own; each stage missed counts as {0} minutes, and you are ranked with the finishers.', R.tiers[0].rules.superrally))}</p>
    <div class="route"><div class="g" style="--n:${n}"><div></div>${days}<div></div>${hdr}${tierRows}</div>
      <div class="note">${esc(t('Red edge: a Service Park before that stage.'))}</div></div></section>

  <section class="sec"><h2>${esc(t('The points'))}</h2>
    <div class="two"><div class="box"><h4>${esc(t('Each rally'))}</h4><div class="pts">${R.points.table.map((p, i) => `<div${i < 3 ? ' class="pod"' : ''}><i>P${i + 1}</i><b>${p}</b></div>`).join('')}</div>
      <h4 style="margin-top:14px">${esc(t('Power Stage'))}</h4><div class="pts power">${R.power.map((p, i) => `<div><i>P${i + 1}</i><b>${p}</b></div>`).join('')}</div></div>
      <div class="box"><h4>${esc(t('The season'))}</h4><p>${esc(t('The best {0} of the {1} count: the worst is dropped once all have run. Every finisher scores; a retirement that doesn\'t rejoin scores nothing. The Season Finale pays half as many points again: {2} for the win, {3} for the fastest on its Power Stage. The Power Stage is your tier\'s last stage.', R.best, R.rallies, R.finale.points.table[0], R.finale.power[0]))}</p>
        <p>${esc(t('Groups of {0}, dealt by driver rating at each season\'s start so a tier\'s groups are as strong as each other. Points, prize money, promotion, targets and rivals are a group\'s.', R.groups.max))}</p>
        <p>${esc(t('Season prizes: {0} (× the tier). Promotion {1}, a licence {2}, the gold licence {3}.', R.econ.seasonPrizes.map((p, i) => `P${i + 1} ${eur(p)}`).join(' · '), eur(R.econ.promotion), eur(R.econ.licence), eur(R.econ.goldLicence)))}</p>
        <p>${esc(t('Every licence medal pays once, those won before your career too: bronze {0}, silver {1}, gold {2} in the Rookie licence, up to {3} times that in World\'s. No licence is needed to race.', eur(R.econ.licenceMedals.bronze), eur(R.econ.licenceMedals.silver), eur(R.econ.licenceMedals.gold), R.econ.licenceM.world))}</p></div></div></section>

  <section class="sec"><h2>${esc(t('Your sponsor, your target, your rival'))}</h2>
    <p class="lead">${esc(t('Once a season you pick one of three offers. The sponsor pays your entries, and money for each rally you finish. Before each rally it sets two goals: a target, a place worked out from your pace against your group (easier if more drivers turn up, never harder), and a rival, the driver closest to your pace. Each pays a bonus; missing one costs nothing. The rival is yours all season, with a running score; if they skip a rally, the driver closest to your pace stands in.'))}</p>
    <p class="note">${esc(t('For a driver whose pace says P14 of 30:'))}</p>
    <div class="cards">${offers}</div>
    <div class="cards" style="margin-top:8px">${brands}</div></section>

  <section class="sec"><h2>${esc(t('Standings'))}</h2>
    <div class="chips" id="chips"></div><div class="grps" id="grps"></div><div id="table"><div class="note">${esc(t('Loading…'))}</div></div>
    <div class="zl"><span><i style="background:#30d158"></i>${esc(t('Promotion'))}</span><span><i style="background:#FF4655"></i>${esc(t('Relegation'))}</span></div></section>

  <section class="sec"><h2>${esc(t('The dealer'))}</h2>
    <p class="lead">${esc(t('New cars, built in a numbered run each season ({0}): when a run is gone, it is gone until next season\'s. And packs.', Object.entries(R.production).map(([k, v]) => `${t(k[0].toUpperCase() + k.slice(1))} ${v}`).join(', ')))}</p>
    <h3>${esc(t('Packs'))}</h3>
    <p class="lead">${esc(t('Packs, a gamble for fun: any car of the game, new or used, modern or historic, or a wreck; money off your bills; a better contract. Bought with your career\'s euros, never real money. On average a pack gives back less than it costs. The prices grow with the tier, and so does what is in them.'))}</p>
    <div class="packs">${packs}</div><div class="packs" style="margin-top:8px">${inPacks}</div>
    <p class="note">${esc(t('The amounts are Rookie\'s. The car is modern or historic evenly; new {0} %, used {1} %, a wreck {2} %. For a Rookie its tier is {3}; a higher tier\'s driver gets higher ones more. A card works by itself, at the next bill or rally it is for.', R.store.cars.state.new, R.store.cars.state.works + R.store.cars.state.good + R.store.cars.state.worn, R.store.cars.state.wreck, R.tiers.map((x, i) => `${tierName[x.id]} ${R.store.cars.tier.rookie[i]} %`).join(', ')))}</p></section>

  <section class="sec"><h2>${esc(t('The auction house'))}</h2>
    <p class="lead">${esc(t('Used cars, as they are: their damage, their kilometres, their story (wins, podiums, ex-works cars). Drivers sell here too.'))}</p>
    <div class="box"><h4>${esc(t('How it works'))}</h4><ul class="cols2">
      <li>${esc(t('Each lot has an estimate, from its price, its age, its rallies, its damage and its story; bidding opens at half of its low end.'))}</li>
      <li>${esc(t('A bid is held from the bidder\'s own money until outbid or the close; a bid in the last {0} minutes moves the close on.', A.snipeMs / 60000))}</li>
      <li>${esc(t('A seller sets a reserve and {0} hours; the house takes {1} of the sale.', A.hours.join(' / '), pct(A.commission)))}</li>
      <li>${esc(t('The house buys any car at once for {0} of its value, and puts its own lots up every week.', pct(A.houseShare)))}</li></ul></div>
    <div class="box"><h4>${esc(t('Up for auction now'))}</h4><div id="lots" class="lots"><div class="note">${esc(t('Loading…'))}</div></div><div id="lotsmore" class="note"></div></div></section>

  <section class="sec"><h2>${esc(t('The money'))}</h2>
    <p class="lead">${esc(t('Repairs are your one bill: every minute at the Service Park (an hour at most), the garage between rallies, part by part, and the truck after a retirement. What you don\'t mend starts the next rally as it is. Rookie pays half price, and a little more each tier. What you keep buys your next car.'))}</p>
    <div class="mtw"><table class="mt"><tr><th>${esc(t('Tier'))}</th><th>${esc(t('Prize money'))}</th><th>${esc(t('Each finish'))}</th>
      <th>${esc(t('Target'))}</th><th>${esc(t('Rival'))}</th><th>${esc(t('Service / min'))}</th><th>${esc(t('Truck'))}</th></tr>${moneyRows}</table></div>
    <p class="note">${esc(t('Target: safe / fair / bold. The Finale\'s prize money is {0}×.', R.econ.finalePurse))}</p>
    <div class="box"><h4>${esc(t('Nobody goes broke'))}</h4><p>${esc(t('You never go below zero. If you can\'t pay to mend a part under {0} %, the mechanics bring it up to {0} % for free as you start. With no car and no money for one, your sponsor lends you one.', R.econ.patch))}</p></div></section>

  <section class="sec"><h2>${esc(t('The press'))}</h2>
    <p class="lead">${esc(t('After every rally, three questions, if you like. Your answers are public; call out a rival and they hear about it.'))}</p>
    <div class="quotes" id="quotes"><div class="note">${esc(t('Loading…'))}</div></div></section>

  <section class="sec"><h2>${esc(t('Legends'))}</h2><div class="legends" id="legends"><div class="note">${esc(t('The World podiums, season by season.'))}</div></div></section>
  </div>`, `
  var CH=${JSON.stringify(R.champs.map((c) => ({ key: c.key, name: c.name, tier: c.tier }))).replace(/</g, '\\u003c')},TN=${JSON.stringify(tierName).replace(/</g, '\\u003c')};
  var TC=${JSON.stringify(TIER_C)},ON=${on ? 'true' : 'false'},SEL=null,GRP=1,MYGRP=null;
  function eur(n){n=Math.round(n||0);return (n<0?'-':'')+'€'+Math.abs(n).toLocaleString('en-US')}
  [].forEach.call(document.querySelectorAll('[data-t]'),function(d){d.textContent=FDATE(+d.getAttribute('data-t'))});
  function logo(name,alt){var i=el('img','logo');i.src='/career/art/'+name+'.webp';i.alt=alt||'';return i}
  function mine(o){var b=$('mine');b.innerHTML='';add(b,el('div','k',${tq('Your career')}));
    if(!ME){add(b,el('p',null,${tq('Sign in to see your championship, your money and your place.')}),steamBtn());return}
    if(!o||!o.started){add(b,el('h3',null,ME.name||''),el('p',null,${tq('Not started yet. Start it in the app: the game\'s CAREER tab.')}));return}
    var m=o.me,row=(o.standings||[]).filter(function(r){return r.me})[0];
    add(b,logo('champ-'+m.champ,m.champName),el('div','sub',(TN[m.tier]||m.tierName)+' · '+o.season.name+(o.round?' · '+o.round.name:'')));
    var n=el('div','nums');
    add(n,add(el('div'),el('div','k',${tq('Money')}),el('b',m.money<0?'bad':null,eur(m.money))),
      add(el('div'),el('div','k',${tq('Target')}),el('b',null,o.sponsor&&o.sponsor.goal&&o.sponsor.goal.target?'P'+o.sponsor.goal.target:'–'),el('small',null,o.sponsor&&o.sponsor.signed?o.sponsor.signed.name:'')),
      add(el('div'),el('div','k',${tq('Place')}),el('b',row&&row.zone==='up'?'up':row&&row.zone==='down'?'bad':null,row?'P'+row.pos:'–')));b.appendChild(n);
    var rv=o.sponsor&&o.sponsor.goal&&o.sponsor.goal.rival;if(rv)add(b,el('p',null,F(${tq('Rival: {0} ({1}–{2} this season)')},rv.name,rv.score.me,rv.score.them)));
    var car=(o.cars||[]).filter(function(c){return c.active})[0];
    add(b,el('p',null,car?car.name+(car.chassis?' · '+car.chassis:''):${tq('No car yet')}));SEL=SEL||m.champ;GRP=m.grp||1;MYGRP=GRP;
    if(o.calendarLinks){var cl=el('div','cal');var g=el('a','btn small',${tq('My calendar: Google')});g.href=o.calendarLinks.google;g.target='_blank';var ol=el('a','btn small',${tq('Outlook')});ol.href=o.calendarLinks.outlook;ol.target='_blank';add(cl,g,ol);b.appendChild(cl)}}
  function chips(){var c=$('chips');c.innerHTML='';CH.forEach(function(x){var b=el('button',x.key===SEL?'on':'');b.title=x.name+' · '+TN[x.tier];b.appendChild(logo('champ-'+x.key,x.name));
    b.onclick=function(){SEL=x.key;GRP=1;chips();table()};c.appendChild(b)})}
  function grps(j){var g=$('grps');g.innerHTML='';if(!j.groups||j.groups.length<2)return;j.groups.forEach(function(x){var b=el('button',x.grp===j.grp?'on':'',F(${tq('Group {0} · {1}')},x.name,x.n));b.onclick=function(){GRP=x.grp;table()};g.appendChild(b)})}
  function quotes(){var box=$('quotes');api('/api/career/quotes').then(function(j){box.innerHTML='';var Q=(j.quotes||[]).slice(0,9);
    if(!Q.length){add(box,el('div','note',${tq('No interviews yet: the first come with the first rally.')}));return}
    Q.forEach(function(q){var c=el('div','qt');add(c,el('p',null,'\u201c'+q.t+'\u201d'));var s=el('div','s');var n=el('span');driverName(n,q);add(s,n,' · '+q.title);if(q.rival)add(s,' · ',el('b',null,${tq('Rivalry')}));c.appendChild(s);box.appendChild(c)})},function(){box.innerHTML=''})}
  function table(){var box=$('table');box.innerHTML='';add(box,el('div','note',${tq('Loading…')}));
    api('/api/career/standings?champ='+SEL+'&group='+GRP).then(function(j){box.innerHTML='';grps(j);
      if(!j.standings.length){add(box,el('div','note',${tq('No one has driven a rally of this season yet.')}));return}
      var tb=el('table','cst'),h=el('tr');add(h,el('th',null,'#'),el('th',null,${tq('Driver')}));
      j.rounds.forEach(function(r){var th=el('th','r',r.no===${CAREER.rallies}?'F':String(r.no));th.title=r.name||'';h.appendChild(th)});add(h,el('th','r',${tq('Wins')}),el('th','r',${tq('Points')}));tb.appendChild(h);
      j.standings.forEach(function(x){var tr=el('tr',(x.zone||'')+(ME&&ME.steamId===x.steamId?' me':'')),d=el('td');driverName(d,x);
        add(tr,el('td',null,String(x.pos)),d);j.rounds.forEach(function(r){var c=(x.cells||{})[r.eventId];add(tr,el('td','r'+(c&&c.dropped?' drop':''),c?(c.dnf?'DNF':String(c.pts)):''))});
        add(tr,el('td','r',String(x.wins||0)),el('td','r',String(x.points)));tb.appendChild(tr)});
      var w=el('div');w.style.overflowX='auto';w.appendChild(tb);box.appendChild(w)},
      function(e){box.innerHTML='';add(box,el('div','note',ON?e.message:${tq('CAREER opens soon.')}))})}
  function lots(){var box=$('lots');if(!ON){box.innerHTML='';add(box,el('div','note',${tq('CAREER opens soon.')}));return}
    api('/api/career/auctions').then(function(j){box.innerHTML='';var all=j.lots||[],L=all.slice(0,8);$('lotsmore').textContent=all.length>8?F(${tq('{0} more lots in the app: the game\'s CAREER tab, AUCTION HOUSE.')},all.length-8):'';
      if(!L.length){add(box,el('div','note',${tq('No lots up now: the house puts new ones up every week.')}));return}
      L.forEach(function(x){var c=el('div','lot');c.style.setProperty('--t',TC[x.tier]||'#a1a1aa');
        add(c,el('b',null,x.name),el('div','c',(x.chassis||'')+' · '+F(${tq('{0} km')},Math.round(x.km))));
        var tg=el('div');add(tg,el('span','tg',x.house?${tq('The house')}:x.seller||''));if(x.origin==='works')add(tg,el('span','tg w',${tq('Ex-works')}));
        add(tg,el('span','tg',TN[x.tier]||x.tier));c.appendChild(tg);
        var bars=el('div','bars');Object.keys(x.condition||{}).filter(function(k){return x.condition[k]<99.5}).sort(function(p,q){return x.condition[p]-x.condition[q]}).slice(0,6).forEach(function(k){var v=Math.round(x.condition[k]);var r=el('div'),i=el('i'),s=el('s');
          s.style.width=v+'%';i.style.setProperty('--b',v>=80?'#30D158':v>=50?'#FF9F0A':'#FF453A');i.appendChild(s);add(r,el('span',null,k==='GearBox'?'Gearbox':k.replace(/([a-z])([A-Z])/g,'$1 $2')),i,el('span',null,v+' %'));bars.appendChild(r)});
        if(bars.children.length)c.appendChild(bars);
        var pr=el('div','pr');var sp=el('span',null,x.top?F(${tq('{0} bids')},x.bids):${tq('Opening bid')});add(sp,el('br'),el('em',null,${tq('estimate')}+' '+eur(x.lo)+'–'+eur(x.hi)));add(pr,el('strong',null,eur(x.top||x.start)),sp);c.appendChild(pr);
        box.appendChild(c)})},function(e){box.innerHTML='';add(box,el('div','note',e.message))})}
  function legends(L){var box=$('legends');if(!L||!L.length)return;box.innerHTML='';var by={};
    L.forEach(function(r){var k=r.season;(by[k]=by[k]||[]).push(r)});
    Object.keys(by).forEach(function(k){var c=el('div','leg'),ol=el('ol');add(c,el('div','s',k));by[k].forEach(function(r){var li=el('li');driverName(li,r);ol.appendChild(li)});c.appendChild(ol);box.appendChild(c)})}
  account().then(function(){return ON?api('/api/career'):null}).then(function(o){mine(o);if(o)legends(o.legends)},function(){mine(null)})
    .then(function(){SEL=SEL||'rookie-m';chips();table();lots();if(ON)quotes()});
  `, env);
}
