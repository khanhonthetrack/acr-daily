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
import { CAREER, PRESEASON, PRESEASON_STAGES, ROTATIONS, TWISTS, rallyAt, rallyName, rallyWindow, routeSlots, seasonAt, sideCalendar, SIDES, targetOf } from './careerdata.js';
import { WEATHER } from './conditions.js';
import { MENU_NAMES } from './stages.js';
import { epochOf } from './careerhooks.js';
import { calendarLinks } from './careercal.js';
import { CARS } from './cars.js';
import { carTier } from './careerdata.js';
import { CAR_PHOTOS } from './carphotos.js';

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
.sd .tw{margin-top:8px;padding:6px 8px;border-left:3px solid #FF9F0A;background:rgba(255,159,10,.08);font:700 13px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.08em;text-transform:uppercase;color:#FF9F0A}
.sd .tw i{display:block;font:400 12px/1.4 Barlow,sans-serif;letter-spacing:0;text-transform:none;color:#d4d4d8;font-style:normal;margin-top:2px}
.ry{background:#000;border:1px solid #2b2b31;overflow:hidden}
.ry .pic{position:relative;aspect-ratio:16/10;background-size:cover;background-position:center}
.ry .pic:after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.1) 30%,rgba(0,0,0,.85))}
.ry .tag{position:absolute;left:10px;top:10px;z-index:1;background:#000;font:700 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;padding:5px 8px;text-transform:uppercase}
.ry.fin .tag,.ry.now .tag{background:#E30613}
.ry .nm{position:absolute;left:12px;bottom:10px;z-index:1;font:700 28px/1 'Barlow Condensed',sans-serif;text-transform:uppercase}
.ry .d{padding:10px 12px;font:600 13px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.1em;color:#a1a1aa;text-transform:uppercase}
.ry.now{border-color:#f4f4f5}.ry.now .d{color:#30D158}.ry.past{opacity:.5}
.pre{border:1px solid #2b2b31;border-top:4px solid #64D2FF;background:#0d0d10;padding:18px 20px}
.pre .phd{display:flex;flex-wrap:wrap;align-items:center;gap:10px 24px}.pre .phd .logo{width:300px;max-width:100%;height:auto}
.pre .when{font:700 14px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;color:#64D2FF}
.pre .days{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:14px}
@media(max-width:900px){.pre .days{grid-template-columns:minmax(0,1fr)}}
.pre .ry .tag{background:#64D2FF;color:#000}.pre ol{margin:0;padding:10px 12px 12px 34px;font-size:13px;color:#d4d4d8;line-height:1.6}
.pre ol small{color:#a1a1aa}.pre ol .ps{color:#64D2FF;font-weight:700}
.pre .pr{display:flex;flex-wrap:wrap;justify-content:space-between;gap:2px 12px;padding:7px 0;border-bottom:1px solid #2b2b31;font-size:13px;color:#d4d4d8}
.pre .pr b{font:700 15px/1.3 'Barlow Condensed',sans-serif;color:#fff;letter-spacing:.02em}
.pre .facts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:8px}
@media(max-width:900px){.pre .facts{grid-template-columns:minmax(0,1fr)}}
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
.lot .ph{margin:-12px -14px 10px;aspect-ratio:16/9;background:#111 center/cover no-repeat}
.cr{display:block;margin-top:6px;font-size:11px;line-height:1.3;color:#71717a;text-decoration:none}.cr:hover{color:#d4d4d8}
.dcars{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px;margin-top:16px}
.dcar{background:#000;border:1px solid #2b2b31;border-bottom:4px solid var(--t)}
.dcar .ph{aspect-ratio:16/9;background:#111 center/cover no-repeat}.dcar .dt{padding:10px 12px 10px}
.dcar b{display:block;font:700 19px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.03em;text-transform:uppercase}
.dcar .c{font:600 12px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.1em;color:var(--t);text-transform:uppercase;margin-top:3px}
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
.packs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}@media(max-width:800px){.packs{grid-template-columns:minmax(0,1fr)}}
.pkw{text-align:center;padding:10px 10px 16px;background:radial-gradient(70% 55% at 50% 38%,color-mix(in srgb,var(--c) 28%,transparent),transparent 72%)}
.pkimg{width:min(240px,70%);height:auto;filter:drop-shadow(0 18px 26px rgba(0,0,0,.6));animation:pkf 4.5s ease-in-out infinite;animation-delay:var(--d);transition:transform .25s}
.pkw:hover .pkimg{transform:scale(1.04) rotate(-1.5deg)}
@keyframes pkf{0%,100%{translate:0 0}50%{translate:0 -10px}}
@media (prefers-reduced-motion:reduce){.pkimg{animation:none}}
.pkn{margin-top:10px;font:700 34px/1 'Barlow Condensed',sans-serif;text-transform:uppercase;color:var(--c)}
.pkc{font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.18em;text-transform:uppercase;color:#a1a1aa;margin-top:6px}
.pkf{display:flex;justify-content:center;gap:22px;margin-top:12px}.pkf span{display:flex;flex-direction:column;gap:4px}
.pkf i{font-style:normal;font-size:12px;color:#a1a1aa}.pkf b{font:700 22px/1 'Barlow Condensed',sans-serif;color:#fff}
.cards3{display:flex;justify-content:center;gap:26px;flex-wrap:wrap;margin-top:8px}
.cdw{text-align:center}.cd{width:150px;aspect-ratio:495/705;background-size:100% 100%;display:flex;align-items:center;justify-content:center;filter:drop-shadow(0 12px 18px rgba(0,0,0,.55));transition:transform .25s}
.cdw:hover .cd{transform:translateY(-6px)}.cd img{width:52%;height:auto;margin-top:-8%}
.cdn{margin-top:8px;font:700 16px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;text-transform:uppercase}.cdn.common{color:#c5cdd9}.cdn.rare{color:#7cc4ff}.cdn.epic{color:#d68bff}
.ctabs{position:sticky;top:0;z-index:20;display:flex;gap:2px;overflow-x:auto;margin-top:18px;background:#0A0A0B;border-bottom:1px solid #2b2b31;scrollbar-width:none}
.ctabs::-webkit-scrollbar{display:none}
.ctab{flex:none;padding:14px 16px 12px;font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;color:#a1a1aa;text-decoration:none;border-bottom:3px solid transparent}
.ctab:hover{color:#fff}.ctab.on{color:#fff;border-bottom-color:#E30613}.ctab.tpre{color:#64D2FF}.ctab.tpre.on{border-bottom-color:#64D2FF}
.cw.tabbed .tp{display:none}.cw.tabbed .tp.on{display:block}.tp>.sec:first-child h2{margin-top:22px}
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
      <p>${esc(t('Rally seasons with your own cars and money. Five tiers, Rookie to World.'))}</p>
      <p style="margin-top:22px"><a class="btn" href="/licences">${esc(t('Licences'))} (${esc(t('beta'))}) ›</a></p>
      <p style="font-size:14px;color:#a1a1aa">${esc(t('Licences are open now: 75 short tests, Rookie to World, in the app (CAREER › LICENCE).'))}</p></div></div>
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
    // (the cars' names only: their prices and runs are the dealer's and the auction house's to tell; the user, 21 Dec
    // 2026: "do you really need to state how much money is worth a car?")
    const cars = (list) => list.map((v) => esc(v.name)).join('<br>');
    const side = () => `<div class="ch">${art(`champ-${c.key}`, c.name)}<i>${cars(c.cars)}</i></div>`
      + `<div class="ch"><b>${esc(t('Off weeks: {0}', h.name))}</b><i>${cars(h.cars)}</i></div>`;
    return `<div class="tier" style="--t:${TIER_C[x.id]}"><div class="n">${i + 1}</div><h3>${esc(t(x.name))}</h3>
      <div class="lic">${esc(t('{0} stages · {1}', x.stages, x.days > 1 ? t('{0} days', x.days) : t('1 day')))}</div>
      <div class="fmt">${esc(x.groups ? t(x.groups === 1 ? '{0} group of 30' : '{0} groups of 30', x.groups) : t('Everyone else, in groups of 30'))}</div>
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
      <b>${(x.places || [x.rally]).map((c) => esc(t(c))).join(' · ')}</b><div class="d">${esc(t('Week {0}', x.week))} · ${when}</div>
      ${x.twist ? `<div class="tw">${esc(t('Twist: {0}', t(TWISTS[x.twist].name)))}<i>${esc(t(TWISTS[x.twist].about))}</i></div>` : ''}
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
    <div class="t">${esc(t('{0} in Rookie', eur(R.tiers[0].offers[o.key].target)))}</div></div>`).join('');
  const brands = R.sponsors.map((x) => `<div class="sp" style="--c:${esc(x.color)}">${art(`sponsor-${x.key}`, x.name)}<b>${esc(x.name)}</b>
    <div class="q">${esc(t('From {0}', tierName[x.tier]))}</div></div>`).join('');

  // the dealer's packs: the three, their price in Rookie and whether a car is in them (their odds and every card: the
  // store's to tell, in the app; the user, 21 Dec 2026, of the prices on this page: "this info can be found in the dealer")
  const PC = { bronze: '#C8814A', silver: '#C9CED6', gold: '#FFD60A' };
  // the packs as they are in the game: their own art (tools/career_art/packs.cjs), from the repository as the site's
  // photos are (a Worker has no room for pictures); the user, 21 Dec 2026: "use packs, that's why we have made all the
  // design and animations, not to have just tables"
  const PA = String((env && env.PACK_ART) || 'https://raw.githubusercontent.com/khanhonthetrack/acr-daily/main/client/acr_daily/careerart/packs').replace(/\/$/, '');
  const packs = R.store.packs.map((p, i) => `<div class="pkw" style="--c:${PC[p.key]};--d:${i * 0.4}s">
    <img class="pkimg" src="${esc(PA)}/pack-${esc(p.key)}.png" alt="${esc(t(p.name))}" loading="lazy">
    <div class="pkn">${esc(t(p.name))}</div><div class="pkc">${esc(t('{0} cards', p.cards))}</div>
    <div class="pkf"><span><i>${esc(t('Price in Rookie'))}</i><b>${eur(p.price)}</b></span><span><i>${esc(t('A car in it'))}</i><b>${p.car >= 1 ? esc(t('always')) : pct(p.car)}</b></span></div></div>`).join('');
  // the cards in them: each grade's frame with one of its pictures
  const CARD_ICON = { common: 'cash', rare: 'garage', epic: 'contract' };
  const GN = { common: t('Common'), rare: t('Rare'), epic: t('Epic') };
  const inPacks = ['common', 'rare', 'epic'].map((g) => `<div class="cdw"><div class="cd" style="background-image:url(${esc(PA)}/card-${g}.png)">
    <img src="${esc(PA)}/icon-${CARD_ICON[g]}.png" alt="" loading="lazy"></div><div class="cdn ${g}">${esc(GN[g])}</div></div>`).join('');

  // the cars, each with a real photo (the user, 22 Dec 2026: "for dealer and auction house, can we have images of the
  // cars?"; chose free-licence photos over drawn cards): Wikimedia Commons files, sized in docs/career/cars, from the
  // repository like the packs' art, each with its author and licence under it (src/carphotos.js; the licences ask for it)
  const CPH = String((env && env.CAR_PHOTOS) || 'https://raw.githubusercontent.com/khanhonthetrack/acr-daily/main/docs/career/cars').replace(/\/$/, '');
  const photoOf = (id) => (CAR_PHOTOS[id] ? { src: `${CPH}/${id}.webp`, by: CAR_PHOTOS[id].author, lic: CAR_PHOTOS[id].licence, page: CAR_PHOTOS[id].page } : null);
  const creditHtml = (p) => `<a class="cr" href="${esc(p.page)}" target="_blank" rel="noopener">${esc(t('Photo: {0}', p.by))} · ${esc(p.lic)}</a>`;
  const TIER_ORDER = ['rookie', 'club', 'national', 'continental', 'world'];
  const dealerCars = !Object.keys(CAR_PHOTOS).length ? '' : [...CARS].filter((c) => carTier(c.id)).sort((a, b) => TIER_ORDER.indexOf(carTier(a.id)) - TIER_ORDER.indexOf(carTier(b.id)))
    .map((c) => { const p = photoOf(c.id), tier = carTier(c.id);
      return `<div class="dcar" style="--t:${TIER_C[tier]}">${p ? `<div class="ph" style="background-image:url(${esc(p.src)})" role="img" aria-label="${esc(c.name)}"></div>` : '<div class="ph"></div>'}
      <div class="dt"><b>${esc(c.name)}</b><div class="c">${esc(c.cls)} · ${esc(tierName[tier] || tier)}</div>${p ? creditHtml(p) : ''}</div></div>`; }).join('');
  const lotPhotos = Object.fromEntries(CARS.map((c) => [c.id, photoOf(c.id)]).filter(([, p]) => p));

  // THE PRESEASON (src/careerpreseason.js): the New Year Warm-Up, shown until the first season starts. From the rules
  // alone (this page reads no database): its days, their stages and conditions, what it pays
  const pre = now < epoch && now < PRESEASON.closes + 14 * 86400000;
  const preOpen = pre && now >= PRESEASON.opens && now < PRESEASON.closes;
  const PARK = { short: 30, long: 90 };
  const preDays = PRESEASON.days.map((d, i) => {
    const last = i === PRESEASON.days.length - 1;
    const stages = (d.roads || []).map((x, j) => {
      const no = PRESEASON.days.slice(0, i).reduce((a, y) => a + y.stages, 0) + j + 1;
      const ps = last && j === d.roads.length - 1;
      return `<li${ps ? ' class="ps"' : ''}>${esc(MENU_NAMES[x.stageId] || x.stageId)} <small>· ${esc(t((WEATHER[x.weather] || {}).label || x.weather))} · ${esc(x.time)}${ps ? ' · ' + esc(t('Power Stage')) : ''}</small></li>`.replace('<li', `<li value="${no}"`);
    }).join('');
    return `<div class="ry"><div class="pic" style="background-image:url(/career/shot/${SHOT[d.rally]}.webp)"><span class="tag">${esc(t('Day {0}', i + 1))}</span><span class="nm">${esc(t(d.rally))}</span></div>
      <div class="d">${esc(t('Service Park: {0} min', PARK[d.zone] || 60))}</div><ol>${stages}</ol></div>`;
  }).join('');
  const P_ = PRESEASON.pay, lastOf = (x) => x.first - (x.places - 1) * x.step;
  // (a bonus by place, spelled out: "P1 €10,000 · P2 €9,900 · P3 €9,800 … P100 €100"; the user, 21 Dec 2026: "could be
  // explained more clearly. how much is finish. and then how much is bonus")
  const ladderText = (x) => [1, 2, 3].map((p) => `P${p} ${eur(x.first - (p - 1) * x.step)}`).join(' · ') + ` … P${x.places} ${eur(lastOf(x))}`;
  const preseason = pre ? `<section class="sec"><h2>${esc(t('Preseason'))}</h2><div class="pre">
    <div class="phd">${art('champ-preseason', PRESEASON.name)}<div class="when">${preOpen ? esc(t('Open now')) + ' · ' : ''}<span data-t="${PRESEASON.opens}"></span> – <span data-t="${PRESEASON.closes - 1}"></span></div></div>
    <p class="lead">${esc(t('One rally before Season 1, {0} stages over {1} days, open to every career driver. Hardcore Mode, no respawn, one superrally.', PRESEASON_STAGES, PRESEASON.days.length))}</p>
    <div class="days">${preDays}</div>
    <div class="facts"><div class="sd"><span class="tag">${esc(t('The car'))}</span><p>${esc(t('Everyone drives a {0} lent for the rally. Repairs and the recovery truck are free.', R.champs.flatMap((c) => c.cars).find((c) => c.id === PRESEASON.car)?.name || 'Peugeot 208 Rally4'))}</p></div>
      <div class="sd"><span class="tag">${esc(t('What it pays'))}</span>
        <div class="pr"><span>${esc(t('Finish the rally'))}</span><b>${eur(P_.finish)}</b></div>
        <div class="pr"><span>${esc(t('Bonus for your overall place'))}</span><b>${ladderText(P_.top)}</b></div>
        <div class="pr"><span>${esc(t('Bonus for your Power Stage place'))}</span><b>${ladderText(P_.power)}</b></div>
        <p>${esc(t('Example: win the rally and the Power Stage = {0}. Finish 50th = {1}.', eur(P_.finish + P_.top.first + P_.power.first), eur(P_.finish + P_.top.first - 49 * P_.top.step)))}</p></div>
      <div class="sd"><span class="tag">${esc(t('Your money'))}</span><p>${esc(t('Until Season 1 starts you have what you earn: licence medals and the Warm-Up. Spend it at the dealer, on packs and at the auction house. When Season 1 starts you get your start money: {0} in Rookie, more if your driver rating places you in a higher tier (up to {1} in World).', eur(R.startMoneys.rookie), eur(R.startMoneys.world)))}</p></div></div>
  </div></section>` : '';

  // the tabs, in order: the preseason first while it runs, else the season
  const TABS = [...(pre ? [['pre', t('Preseason')]] : []), ['season', t('Season')], ['ladder', t('Ladder')], ['rules', t('Rules')],
    ['sponsor', t('Sponsor')], ['money', t('Money')], ['packs', t('Dealer & packs')], ['auction', t('Auction house')], ['standings', t('Standings')]];
  // (the banner stays the season's: the Warm-Up has its own section under it)
  const shot = `/career/shot/${SHOT[rot[shown - 1]]}.webp`;
  const A = R.auction;
  const kick = live ? t('{0} · open now', rallyName(live, rot[live - 1])) : next ? t('Next: {0}', rallyName(next, rot[next - 1])) : t('The season is over');

  return shell(t('Career') + ' · ACR Daily', `${CSS}
  <div class="cw">
  <nav class="csub"><a class="on" href="/career">${esc(t('Career'))}</a><a href="/licences">${esc(t('Licences'))} (${esc(t('beta'))})</a></nav>
  <div class="chero"><div class="bg" style="background-image:url(${shot})"></div>
    <div class="txt"><div class="kick">${esc(t('Career'))} · ${esc(s.name)} · ${esc(kick)}</div>
      <h1>${esc(t('Road to Pro'))}</h1>
      <p>${esc(t('Seasons of rallies with your own cars, money and sponsor. Five tiers from Rookie to World, with promotion and relegation. The first season starts on Tuesday 5 January 2027. You don\'t need a licence.'))}</p>
      <div class="steps"><div><b>5</b>${esc(t('Events a season'))}</div><div><b>${R.best}</b>${esc(t('Results that count'))}</div><div><b>5</b>${esc(t('Tiers'))}</div><div><b>5</b>${esc(t('Championships'))}</div></div>
      <div class="cal"><a class="btn small" href="${esc(CAL.google)}" target="_blank" rel="noopener">${esc(t('Add to Google Calendar'))}</a><a class="btn small" href="${esc(CAL.outlook)}" target="_blank" rel="noopener">${esc(t('Add to Outlook'))}</a><a class="btn ghost small" href="${esc(CAL.webcal)}">${esc(t('Apple Calendar'))}</a><a class="btn ghost small" href="${esc(CAL.download)}">${esc(t('Download .ics'))}</a></div>
      <p style="font-size:14px;color:#a1a1aa">${esc(t('Play it in the app: CAREER in the game\'s menu.'))}${on ? '' : ' ' + esc(t('CAREER opens soon.'))}</p></div>
    <div class="mine" id="mine"><div class="k">${esc(t('Your career'))}</div><p>${esc(t('Loading…'))}</p></div></div>
  <nav class="ctabs">${TABS.map(([k, label]) => `<a class="ctab${k === 'pre' ? ' tpre' : ''}" href="#${k}" data-k="${k}">${esc(label)}</a>`).join('')}</nav>
  ${pre ? `<div class="tp" id="t-pre">${preseason}</div>` : ''}
  <div class="tp" id="t-season">
  <section class="sec"><h2>${esc(t('This season'))} · ${esc(s.name)}</h2>
    <p class="lead">${esc(t('Rallies run in weeks 1-2, 4-5, 7-8 and 10-11, with the same stages for every championship. The Season Finale runs in week 12 and pays double prize money and 1.5x points. Week 13 is the off-season, when new cars and sponsor offers come out. You see a stage for the first time when you drive it.'))}</p>
    <div class="rallies">${rallies}</div>
    <p class="lead" style="margin-top:18px">${esc(t('Side events in the off weeks, each across two or three countries: the Surface Test, the Night Show and a sponsor\'s Tour are open all week, the Weekend Double from Friday to Sunday, and one of them a season has a twist. You drive a historic car of your tier\'s class, your own or borrowed for {0} of its price per event. They pay money, no points. Hardcore Mode, and damage carries over.', pct(R.econ.historicRentShare)))}</p>
    <div class="sides">${sides}</div></section></div>

  <div class="tp" id="t-ladder">
  <section class="sec"><h2>${esc(t('The ladder'))}</h2>
    <p class="lead">${esc(t('Five tiers with one championship each. World has one group of 30 drivers, Continental two, National four, Club eight, and Rookie has everyone else. At the end of a season the top 5 of each group go up and the bottom 10 go down. In Rookie the top 80 go up. If you drive no rally in a season, you go down. Free places go to the best of the tier below.'))}</p>
    <div class="ladder">${ladder}</div></section></div>

  <div class="tp" id="t-rules">
  <section class="sec"><h2>${esc(t('The route'))}</h2>
    <p class="lead">${esc(t('Each rally has three days. Each day is a loop of stages driven twice, with a Service Park before each pass. Higher tiers drive more of the stages.'))}</p>
    <p class="lead"><b>${esc(t('Hardcore Mode, no respawn. If your car can\'t go on, you retire, and the damage stays on it.'))}</b></p>
    <p class="lead">${esc(t('Superrally: after retiring you can rejoin once, at the next Service Park or at the Power Stage. Each stage you miss costs {0} minutes.', R.tiers[0].rules.superrally))}</p>
    <div class="route"><div class="g" style="--n:${n}"><div></div>${days}<div></div>${hdr}${tierRows}</div>
      <div class="note">${esc(t('Red edge: Service Park before the stage.'))}</div></div></section>

  <section class="sec"><h2>${esc(t('The points'))}</h2>
    <div class="two"><div class="box"><h4>${esc(t('Each rally'))}</h4><div class="pts">${R.points.table.slice(0, 10).map((p, i) => `<div${i < 3 ? ' class="pod"' : ''}><i>P${i + 1}</i><b>${p}</b></div>`).join('')}</div>
      <p class="note">${esc(t('Then {0} for P11, one less a place, to {1} for P{2}.', R.points.table[10], R.points.table[R.points.table.length - 1], R.points.table.length))}</p>
      <h4 style="margin-top:14px">${esc(t('Power Stage'))}</h4><div class="pts power">${R.power.map((p, i) => `<div><i>P${i + 1}</i><b>${p}</b></div>`).join('')}</div></div>
      <div class="box"><h4>${esc(t('The season'))}</h4><p>${esc(t('Your best {0} of {1} results count. Retiring scores nothing unless you rejoin. The Season Finale pays 1.5x points: {2} for the win, {3} for the fastest on the Power Stage. The Power Stage is the last stage of your rally.', R.best, R.rallies, R.finale.points.table[0], R.finale.power[0]))}</p>
        <p>${esc(t('Groups of {0}, made by driver rating at the start of each season.', R.groups.max))}</p>
        <p>${esc(t('Season prizes: {0} (times the tier). Promotion {1}, a licence {2}, a gold licence {3}.', R.econ.seasonPrizes.map((p, i) => `P${i + 1} ${eur(p)}`).join(' · '), eur(R.econ.promotion), eur(R.econ.licence), eur(R.econ.goldLicence)))}</p>
        <p>${esc(t('Every licence medal pays once, including those you already have: bronze {0}, silver {1}, gold {2} in Rookie, up to {3} times that in World.', eur(R.econ.licenceMedals.bronze), eur(R.econ.licenceMedals.silver), eur(R.econ.licenceMedals.gold), R.econ.licenceM.world))}</p></div></div></section></div>

  <div class="tp" id="t-sponsor">
  <section class="sec"><h2>${esc(t('Your sponsor, your target, your rival'))}</h2>
    <p class="lead">${esc(t('You pick one of three sponsors each season. The sponsor pays you for every rally you finish. Before each rally you get a target, based on your pace in your group, and a rival, the driver closest to your pace. Both pay a bonus. Missing one costs nothing. You keep the same rival all season. If they don\'t drive a rally and you finish it, you beat them.'))}</p>
    <p class="note">${esc(t('Example for a driver expected to finish P14 of 30:'))}</p>
    <div class="cards">${offers}</div>
    <div class="cards" style="margin-top:8px">${brands}</div></section>

  <section class="sec"><h2>${esc(t('The press'))}</h2>
    <p class="lead">${esc(t('After each rally you can answer three questions. Your answers are public. If you call out a rival, they are told. Answers change your sponsor money at your next rally: a bold one by 20 % up or down, depending on your target, and a careful one by 5 % up.'))}</p>
    <div class="quotes" id="quotes"><div class="note">${esc(t('Loading…'))}</div></div></section></div>

  <div class="tp" id="t-packs">
  <section class="sec"><h2>${esc(t('Packs'))}</h2>
    <p class="lead">${esc(t('A pack can contain a car, discounts, cash or a better sponsor contract. You buy packs with career money, never real money. Higher tiers pay more and get more.'))}</p>
    <div class="packs">${packs}</div>
    <div class="cards3">${inPacks}</div></section>
  <section class="sec"><h2>${esc(t('The dealer'))}</h2>
    <p class="lead">${esc(t('A limited number of new cars each season, per model: {0}.', Object.entries(R.production).map(([k, v]) => `${t(k[0].toUpperCase() + k.slice(1))} ${v}`).join(', ')))}</p>
    ${dealerCars ? `<div class="dcars">${dealerCars}</div>
    <p class="note">${esc(t('Prices, and what is left of each run, in the app: CAREER › DEALER.'))}</p>` : ''}</section></div>

  <div class="tp" id="t-auction">
  <section class="sec"><h2>${esc(t('The auction house'))}</h2>
    <p class="lead">${esc(t('Used cars from other drivers and from the auction house. You can sell your own cars here.'))}</p>
    <div class="box"><h4>${esc(t('How it works'))}</h4><ul class="cols2">
      <li>${esc(t('Bidding starts at half of the low estimate.'))}</li>
      <li>${esc(t('Your bid is held from your money until you are outbid. A bid in the last {0} minutes extends the auction.', A.snipeMs / 60000))}</li>
      <li>${esc(t('You can sell with a reserve, for {0} hours. The auction house keeps {1}.', A.hours.join(' / '), pct(A.commission)))}</li>
      <li>${esc(t('The auction house buys any car right away for {0} of its value.', pct(A.houseShare)))}</li></ul></div>
    <div class="box"><h4>${esc(t('Up for auction now'))}</h4><div id="lots" class="lots"><div class="note">${esc(t('Loading…'))}</div></div><div id="lotsmore" class="note"></div></div></section></div>

  <div class="tp" id="t-money">
  <section class="sec"><h2>${esc(t('The money'))}</h2>
    <p class="lead">${esc(t('You pay for repairs at the Service Park (by the minute), for repairs in your garage between rallies, and for the recovery truck if you retire. Damage you don\'t repair stays on the car. Repairs cost half in Rookie and a little more in each tier above.'))}</p>
    <div class="mtw"><table class="mt"><tr><th>${esc(t('Tier'))}</th><th>${esc(t('Prize money'))}</th><th>${esc(t('Each finish'))}</th>
      <th>${esc(t('Target'))}</th><th>${esc(t('Rival'))}</th><th>${esc(t('Service / min'))}</th><th>${esc(t('Truck'))}</th></tr>${moneyRows}</table></div>
    <p class="note">${esc(t('Target: safe / fair / bold sponsor. The Finale\'s prize money is {0}×.', R.econ.finalePurse))}</p>
    <div class="box"><h4>${esc(t('If you run out of money'))}</h4><p>${esc(t('Your money can\'t go below zero. If you can\'t afford to repair a part under {0} %, the mechanics repair it to {0} % for free. If you have no car and can\'t buy one, your sponsor lends you one.', R.econ.patch))}</p></div></section></div>

  <div class="tp" id="t-standings">
  <section class="sec"><h2>${esc(t('Standings'))}</h2>
    <div class="chips" id="chips"></div><div class="grps" id="grps"></div><div id="table"><div class="note">${esc(t('Loading…'))}</div></div>
    <div class="zl"><span><i style="background:#30d158"></i>${esc(t('Promotion'))}</span><span><i style="background:#FF4655"></i>${esc(t('Relegation'))}</span></div></section>
  <section class="sec"><h2>${esc(t('Legends'))}</h2><div class="legends" id="legends"><div class="note">${esc(t('World podiums of each season.'))}</div></div></section></div>
  </div>`, `
  // the tabs (the user, 21 Dec 2026: "split into tabs, clear"): one shown, its address #<tab>; without this script every
  // tab's content shows one under the other, as before
  (function(){var cw=document.querySelector('.cw'),T=[].slice.call(document.querySelectorAll('.ctab'));if(!cw||!T.length)return;
    cw.classList.add('tabbed');function show(k){T.forEach(function(b){var on=b.getAttribute('data-k')===k;b.classList.toggle('on',on);
        if(on){var n=b.parentNode;n.scrollLeft+=b.getBoundingClientRect().left-n.getBoundingClientRect().left-(n.clientWidth-b.offsetWidth)/2}});   // (a phone: the open tab in sight)
      [].forEach.call(document.querySelectorAll('.tp'),function(p){p.classList.toggle('on',p.id==='t-'+k)})}
    T.forEach(function(b){b.addEventListener('click',function(e){e.preventDefault();var k=b.getAttribute('data-k');history.replaceState(null,'','#'+k);show(k);
      var n=document.querySelector('.ctabs');if(n&&n.getBoundingClientRect().top<0)n.scrollIntoView()})});
    function fromHash(){var h=location.hash.slice(1);show(T.some(function(b){return b.getAttribute('data-k')===h})?h:T[0].getAttribute('data-k'))}
    window.addEventListener('hashchange',fromHash);fromHash();
    if(document.fonts&&document.fonts.ready)document.fonts.ready.then(fromHash)})();   // (the tabs' widths change once the fonts are in)
  var CH=${JSON.stringify(R.champs.map((c) => ({ key: c.key, name: c.name, tier: c.tier }))).replace(/</g, '\\u003c')},TN=${JSON.stringify(tierName).replace(/</g, '\\u003c')};
  var PH=${JSON.stringify(lotPhotos).replace(/</g, '\\u003c')};
  var TC=${JSON.stringify(TIER_C)},ON=${on ? 'true' : 'false'},SEL=null,GRP=1,MYGRP=null;
  function eur(n){n=Math.round(n||0);return (n<0?'-':'')+'€'+Math.abs(n).toLocaleString('en-US')}
  [].forEach.call(document.querySelectorAll('[data-t]'),function(d){d.textContent=FDATE(+d.getAttribute('data-t'))});
  function logo(name,alt){var i=el('img','logo');i.src='/career/art/'+name+'.webp';i.alt=alt||'';return i}
  function mine(o){var b=$('mine');b.innerHTML='';add(b,el('div','k',${tq('Your career')}));
    if(!ME){add(b,el('p',null,${tq('Sign in to see your championship, your money and your place.')}),steamBtn());return}
    if(!o||!o.started){add(b,el('h3',null,ME.name||''),el('p',null,${tq('Not started yet. Start it in the app: CAREER in the game\'s menu.')}));return}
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
    if(!Q.length){add(box,el('div','note',${tq('No interviews yet.')}));return}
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
    api('/api/career/auctions').then(function(j){box.innerHTML='';var all=j.lots||[],L=all.slice(0,8);$('lotsmore').textContent=all.length>8?F(${tq('{0} more in the app, under CAREER › AUCTION HOUSE.')},all.length-8):'';
      if(!L.length){add(box,el('div','note',${tq('No cars up for auction now. New ones come every week.')}));return}
      L.forEach(function(x){var c=el('div','lot');c.style.setProperty('--t',TC[x.tier]||'#a1a1aa');
        var ph=PH[x.car];if(ph){var im=el('div','ph');im.style.backgroundImage='url('+ph.src+')';im.setAttribute('role','img');im.setAttribute('aria-label',x.name);c.appendChild(im)}
        add(c,el('b',null,x.name),el('div','c',(x.chassis||'')+' · '+F(${tq('{0} km')},Math.round(x.km))));
        var tg=el('div');add(tg,el('span','tg',x.house?${tq('The house')}:x.seller||''));if(x.origin==='works')add(tg,el('span','tg w',${tq('Ex-works')}));
        add(tg,el('span','tg',TN[x.tier]||x.tier));c.appendChild(tg);
        var bars=el('div','bars');Object.keys(x.condition||{}).filter(function(k){return x.condition[k]<99.5}).sort(function(p,q){return x.condition[p]-x.condition[q]}).slice(0,6).forEach(function(k){var v=Math.round(x.condition[k]);var r=el('div'),i=el('i'),s=el('s');
          s.style.width=v+'%';i.style.setProperty('--b',v>=80?'#30D158':v>=50?'#FF9F0A':'#FF453A');i.appendChild(s);add(r,el('span',null,k==='GearBox'?'Gearbox':k.replace(/([a-z])([A-Z])/g,'$1 $2')),i,el('span',null,v+' %'));bars.appendChild(r)});
        if(bars.children.length)c.appendChild(bars);
        var pr=el('div','pr');var sp=el('span',null,x.top?F(${tq('{0} bids')},x.bids):${tq('Opening bid')});add(sp,el('br'),el('em',null,${tq('estimate')}+' '+eur(x.lo)+'–'+eur(x.hi)));add(pr,el('strong',null,eur(x.top||x.start)),sp);c.appendChild(pr);
        if(ph){var cr=el('a','cr',F(${tq('Photo: {0}')},ph.by)+' · '+ph.lic);cr.href=ph.page;cr.target='_blank';cr.rel='noopener';c.appendChild(cr)}
        box.appendChild(c)})},function(e){box.innerHTML='';add(box,el('div','note',e.message))})}
  function legends(L){var box=$('legends');if(!L||!L.length)return;box.innerHTML='';var by={};
    L.forEach(function(r){var k=r.season;(by[k]=by[k]||[]).push(r)});
    Object.keys(by).forEach(function(k){var c=el('div','leg'),ol=el('ol');add(c,el('div','s',k));by[k].forEach(function(r){var li=el('li');driverName(li,r);ol.appendChild(li)});c.appendChild(ol);box.appendChild(c)})}
  account().then(function(){return ON?api('/api/career'):null}).then(function(o){mine(o);if(o)legends(o.legends)},function(){mine(null)})
    .then(function(){SEL=SEL||'rookie-m';chips();table();lots();if(ON)quotes()});
  `, env);
}
