// /career: CAREER on the website (src/career.js, docs/career.md): the ladder from Rookie to World (each championship's
// logo, its cars and the size of their runs), this season's five rallies, the one 20-stage route each tier drives a part
// of, the points, any championship's standings, the sponsor (a target and a rival each rally), the garage (the dealer's
// runs, the auction house and its lots), the store's packs and their odds, the money, the past seasons; the signed-in driver's own career at the top. Driven in
// the app (the game's CAREER tab). Hidden for now, like LICENCES beside it (/licences): linked from nowhere, out
// of search engines (src/index.js).
//
// The look is LICENCES' (src/licencespage.js) and the app's: black and white, hard edges, big condensed numbers, red
// for what matters, each tier its colour; the logos drawn for CAREER (/career/art/: tools/career_art). Money is euros,
// the career's own (never ACR Daily's credits).

import { shell } from './leaguepages.js';
import { t, tn, tq, tqp } from './i18n.js';
import { rulesOut } from './career.js';
import { CAREER, PRESEASON, PRESEASON_STAGES, ROTATIONS, TWISTS, rallyAt, rallyName, rallyWindow, routeSlots, seasonAt, sideCalendar, SIDES, targetOf } from './careerdata.js';
import { WEATHER } from './conditions.js';
import { MENU_NAMES } from './stages.js';
import { epochOf } from './careerhooks.js';
import { calendarLinks } from './careercal.js';
import { CARS } from './cars.js';
import { carTier, CHAMPS, HISTORIC, carFitsChamp, MAKES, PRICES, carRating, opensAt, runOf, START_MONEY } from './careerdata.js';
import { CAR_PHOTOS } from './carphotos.js';
import { MINE_CSS, mineJs } from './careermine.js';
import { SEASON_CSS, seasonData, seasonHtml, seasonJs } from './careerseason.js';

const SHOT = { Wales: 'wales', Greece: 'greece', Alsace: 'alsace', Sweden: 'sweden', 'Monte Carlo': 'monte-carlo' };
const TIER_C = { rookie: '#30D158', club: '#5BA8FF', national: '#BF5AF2', continental: '#FF9F0A', world: '#FFD60A' };
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const eur = (n) => `€${Math.round(n || 0).toLocaleString('en-US')}`;
const pct = (x) => `${Math.round(x * 100)} %`;
const art = (name, alt, cls = 'logo') => `<img class="${cls}" src="/career/art/${esc(name)}.webp" alt="${esc(alt)}" loading="lazy">`;

const CSS = `<style>
.cw{max-width:1200px}
.chero{position:relative;overflow:hidden;border:1px solid #2b2b31;background:#000;min-height:350px;display:grid;grid-template-columns:1fr 400px;gap:24px;padding:30px 30px 26px;border-bottom:4px solid #FF4655}
@media(max-width:900px){.chero{grid-template-columns:minmax(0,1fr)}}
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
.scars{margin-top:8px;font-size:13px;line-height:1.5;color:#d4d4d8}.scars div{display:grid;grid-template-columns:82px minmax(0,1fr)}.scars i{font-style:normal;color:var(--t)}
.cards .box+.box{margin-top:0}
.route .c{height:16px;box-sizing:border-box;background:var(--t)}.route .c.off{background:transparent;border:1px solid #2b2b31}.route .sdc{background:#71717a}.route .h.sd0{color:#fff}.route .pw{font:700 11px/16px 'Barlow Condensed',sans-serif;color:#000;text-align:center;box-shadow:inset 0 0 0 2px #fff}
.snav{display:flex;flex-wrap:wrap;gap:6px;margin-top:20px}.snav a{padding:9px 13px;border:1px solid #3f3f46;color:#f4f4f5;text-decoration:none;font:700 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;text-transform:uppercase}.snav a:hover{border-color:#fff}.tp .sec{scroll-margin-top:60px}
.gar2 .mcells{grid-template-columns:1fr 1fr}.gar2 .mcells .mb:first-child{grid-column:1/-1}.gar2 .mgrid{grid-template-columns:minmax(0,1fr)}.g2:has(>#mymoney:empty){grid-template-columns:minmax(0,1fr)}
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
.tg{display:inline-block;font:700 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;padding:3px 6px;background:#1c1c21;margin:8px 4px 0 0;text-transform:uppercase;color:#d4d4d8}
.tg.w{background:#FFD60A;color:#000}.tg.me{background:#30D158;color:#000}
.lot .pr{display:flex;justify-content:space-between;align-items:end;margin-top:10px;border-top:1px solid #1c1c21;padding-top:8px}
.lot .pr strong{font:700 24px/1 'Barlow Condensed',sans-serif}.lot .pr span{font-size:12px;color:#a1a1aa;text-align:right;line-height:1.4}.lot .pr em{font-style:normal;white-space:nowrap}
.bars{margin-top:8px;font-size:12px;color:#a1a1aa}.bars div{display:grid;grid-template-columns:96px 1fr 40px;gap:6px;align-items:center;margin-top:3px}
.bars i{height:5px;background:#2b2b31;display:block;position:relative}.bars i s{position:absolute;inset:0 auto 0 0;background:var(--b)}
.bars.big{font-size:13px}.bars.big div{grid-template-columns:120px 1fr 44px;margin-top:5px}.bars.big i{height:8px}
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
.legends[hidden]{display:none}.legends{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:8px}
.leg{background:#000;border:1px solid #2b2b31;padding:12px 14px}.leg .s{font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;color:#85858e;text-transform:uppercase}
.leg ol{margin:8px 0 0;padding-left:22px;font-size:14px}
.note{color:#85858e;font-size:13px}
.cal{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0 6px}
.grps{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}.grps select{background:#111114;color:#f4f4f5;border:1px solid #3f3f46;padding:9px 10px;font:600 15px Barlow,sans-serif;border-radius:0;min-width:200px}.grps button{background:#000;border:1px solid #2b2b31;color:#a1a1aa;font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;padding:7px 12px;cursor:pointer}.grps button.on{border-color:#f4f4f5;color:#f4f4f5}
td.r.drop{color:#52525b;text-decoration:line-through}
.shop{display:grid;grid-template-columns:220px minmax(0,1fr);gap:16px;align-items:start}
.flt{background:#000;border:1px solid #2b2b31;padding:2px 14px 12px;position:sticky;top:52px;max-height:calc(100vh - 64px);overflow:auto}
.flt h5{margin:14px 0 6px;font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.18em;text-transform:uppercase;color:#85858e}
.flt label{display:flex;align-items:center;gap:8px;padding:3px 0;font:500 14px/1.3 Barlow,sans-serif;letter-spacing:0;text-transform:none;color:#d4d4d8;cursor:pointer;margin:0}
.flt label span{font:500 14px/1.3 Barlow,sans-serif;text-transform:none;letter-spacing:0;color:#d4d4d8;margin:0;display:inline}
.flt label i{margin-left:auto;font-style:normal;font-size:12px;color:#71717a}.flt label.z{opacity:.38}
.flt input{accent-color:#E30613;margin:0;flex:none}
.flt .fclr{margin-top:12px;background:none;border:0;padding:0;color:#a1a1aa;font:600 13px Barlow,sans-serif;text-decoration:underline;cursor:pointer}
.sortbar{display:flex;align-items:center;gap:10px;flex-wrap:wrap;border:1px solid #2b2b31;background:#000;padding:8px 12px;margin-bottom:10px}
.sortbar .n{font:700 16px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;margin-right:auto}
.sortbar label{font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#85858e;display:flex;gap:8px;align-items:center}
.sortbar select{background:#111114;color:#f4f4f5;border:1px solid #2b2b31;padding:6px 8px;font:500 14px Barlow,sans-serif;border-radius:0}
.xb{background:#000;border:1px solid #3f3f46;color:#f4f4f5;font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;padding:8px 11px;cursor:pointer;white-space:nowrap}
.xb:hover{border-color:#f4f4f5}.xb:disabled{opacity:.5;cursor:wait}.wbtn.on{border-color:#FFD60A;color:#FFD60A}
.fltbtn{display:none}
@media(max-width:800px){.shop{grid-template-columns:minmax(0,1fr)}.flt{display:none;position:static;max-height:none}.flt.open{display:block}.fltbtn{display:inline-block}}
.ph{display:block;background:#111 center/cover no-repeat;aspect-ratio:16/9}
.plate{display:flex;flex-direction:column;justify-content:center;align-items:center;aspect-ratio:16/9;background:linear-gradient(135deg,#1a1a1f,#0b0b0d);border-bottom:3px solid var(--t,#3f3f46);color:#f4f4f5;text-decoration:none;text-align:center;padding:8px}
.plate span{font:700 26px/1 'Barlow Condensed',sans-serif;letter-spacing:.06em;text-transform:uppercase}
.plate b{font:600 12px/1.2 'Barlow Condensed',sans-serif;letter-spacing:.18em;color:var(--t,#a1a1aa);text-transform:uppercase;margin-top:6px}
.alist{display:flex;flex-direction:column;gap:8px}
.ar{display:grid;grid-template-columns:220px minmax(0,1fr) 190px;gap:14px;background:#000;border:1px solid #2b2b31;border-left:4px solid var(--t);padding:10px}
.ar .cr{margin-top:4px;overflow-wrap:anywhere}.ar>div{min-width:0}.ar.lead{box-shadow:inset 0 0 0 1px #30D158}
.an{font:700 22px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.02em;text-transform:uppercase;color:#f4f4f5;text-decoration:none}.an:hover{text-decoration:underline}
.ar .c,.lv .c{font:600 13px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.1em;color:#85858e;text-transform:uppercase;margin-top:3px}
.cnd{font-size:13px;color:#d4d4d8;margin-top:6px}.cnd b{font-weight:700}
.ap{display:flex;flex-direction:column;align-items:flex-end;gap:5px;text-align:right}
.ap strong{font:700 30px/1 'Barlow Condensed',sans-serif}.ap span{font-size:13px;color:#a1a1aa}
.tl{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.06em;color:#d4d4d8}.tl.soon{color:#FF453A}
@media(max-width:700px){.ar{grid-template-columns:120px minmax(0,1fr);gap:10px}.an{font-size:18px}.ar .tgs{display:none}
  .ap{grid-column:1/-1;flex-direction:row;flex-wrap:wrap;align-items:center;justify-content:space-between;text-align:left;border-top:1px solid #1c1c21;padding-top:8px}
  .ap strong{font-size:24px}.ar .plate span{font-size:18px}}
.pgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px}
.pc{background:#000;border:1px solid #2b2b31;border-bottom:4px solid var(--t);display:flex;flex-direction:column;min-width:0}
.pc>.cr{padding:0 12px}.pc .pb{padding:8px 12px 12px;display:flex;flex-direction:column;gap:3px;flex:1}
.pn{font:700 19px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.03em;text-transform:uppercase;color:#f4f4f5;text-decoration:none}.pn:hover{text-decoration:underline}
.pc .c{font:600 12px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.1em;color:var(--t);text-transform:uppercase}
.rt{font-size:12px;color:#a1a1aa}.pp{font:700 26px/1 'Barlow Condensed',sans-serif;margin-top:4px}.pp small{font:500 13px Barlow,sans-serif;color:#30D158;margin-left:6px}
.stk{font-size:13px;color:#FF9F0A;font-weight:600}.stk.out{color:#FF453A}.stk.ok{color:#a1a1aa;font-weight:400}
.pa{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;margin-top:auto;padding-top:8px}
.cmpk{font-size:12px;color:#a1a1aa;display:flex;gap:5px;align-items:center;cursor:pointer}.cmpk input{accent-color:#E30613;margin:0}
@media(max-width:520px){.pgrid{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.pn{font-size:16px}.pp{font-size:21px}.pc .pb{padding:8px}.pa{flex-direction:column;align-items:stretch}.pc .plate span{font-size:18px}}
.back{display:inline-block;margin:0 0 12px;font:700 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#a1a1aa;text-decoration:none}.back:hover{color:#fff}
.lv{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);grid-template-areas:'p r' 'd r';gap:0 20px;align-items:start}.lvp{grid-area:p}.lvr{grid-area:r}.lvd{grid-area:d}
@media(max-width:900px){.lv{grid-template-columns:minmax(0,1fr);grid-template-areas:'p' 'r' 'd'}.lvr h3{margin-top:12px}}
.lv h3{margin:0;font:700 42px/.95 'Barlow Condensed',sans-serif;text-transform:uppercase;color:#fff}
.lv h4,#dview>h4{margin:18px 0 6px;font:700 18px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase}
.lv .plate span{font-size:44px}
.buy{background:#000;border:1px solid #2b2b31;border-top:4px solid var(--t);padding:14px 16px;margin-top:12px}
.buy .k{font:700 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.2em;color:#85858e;text-transform:uppercase}
.buy strong{display:block;font:700 46px/1 'Barlow Condensed',sans-serif;margin:4px 0}
.buy .ln{display:flex;justify-content:space-between;gap:10px;font-size:14px;color:#d4d4d8;padding:5px 0;border-top:1px solid #1c1c21}
.bid{margin:12px 0 10px;padding:12px;background:#1c1c21}.bid p{margin:0 0 8px;font-size:14px;color:#d4d4d8}.bid .bf{display:flex;gap:8px;flex-wrap:wrap}
.bid input{flex:1 1 120px;min-width:0;background:#000;border:1px solid #3f3f46;color:#fff;font:700 22px/1 'Barlow Condensed',sans-serif;padding:9px 11px}
${MINE_CSS}${SEASON_CSS}/* the garage: my cars and the cards in hand */
#gar>.sec:first-child{margin-top:22px}.ghd{display:flex;gap:8px 16px;align-items:center;flex-wrap:wrap;margin-bottom:12px}.ghd h2{margin:0}.ghd .xb{text-decoration:none}.ghd h2{margin-right:auto}.ghd span{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:#a1a1aa}.ghd b{color:#fff;font-size:20px;letter-spacing:0}
.gg{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:14px;align-items:start}.gc{background:#000;border:1px solid #2b2b31;border-top:4px solid var(--t);min-width:0}.gc.race{border-color:#f4f4f5;border-top-color:var(--t)}
.gc>.cr{padding:0 14px}.gc .gb{padding:10px 14px 14px}.gc .nm{font:700 24px/1.05 'Barlow Condensed',sans-serif;color:#fff}.gc .c{font:600 13px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.1em;color:#85858e;text-transform:uppercase;margin-top:3px}
.gc .tgs:empty{display:none}.gst{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:12px;border-top:1px solid #1c1c21;padding-top:10px}.gst i{display:block;font:600 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#85858e}.gst b{display:block;margin-top:5px;font:700 19px/1.05 'Barlow Condensed',sans-serif;color:#fff}
.gac{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}.gac .xb{padding:11px 13px}.gac .xb.on{background:#f4f4f5;color:#000}.ln2{font-size:14px;color:#a1a1aa;margin-top:10px}
.sf{margin-top:12px;padding:12px;background:#1c1c21}.sf .fld{display:flex;gap:12px;flex-wrap:wrap}.sf label{display:block;flex:1 1 170px;min-width:0;font-size:13px;color:#a1a1aa}
.sf select,.sf input{display:block;box-sizing:border-box;width:100%;margin-top:5px;background:#000;border:1px solid #3f3f46;color:#fff;font:inherit;font-weight:600;font-size:16px;padding:10px}
.sf .act{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:12px}.sf p{margin:10px 0 0;font-size:13px;color:#a1a1aa}
.pt{display:grid;grid-template-columns:minmax(0,1fr) 46px auto;gap:10px;align-items:center;padding:6px 0;border-top:1px solid #2b2b31;font-size:14px}.pt:first-child{border-top:0}.pt b{text-align:right}.pt .xb{min-width:74px}
.hand{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:12px}.hc{display:grid;grid-template-columns:86px minmax(0,1fr);gap:14px;align-items:center;background:#000;border:1px solid #2b2b31;padding:10px 12px}
.hc .cd{width:86px;filter:none}.hc .nm{font:700 17px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#fff}.hc strong{display:block;font:700 28px/1 'Barlow Condensed',sans-serif;margin-top:4px}.hc p{margin:5px 0 0;font-size:13px;color:#a1a1aa;line-height:1.35}
.hc .common{color:#c5cdd9}.hc .rare{color:#7cc4ff}.hc .epic{color:#d68bff}.gbtn{margin-top:10px}
@media(max-width:760px){.gc .ph,.gc .plate{aspect-ratio:21/9}.gg{grid-template-columns:minmax(0,1fr)}.gac .xb{flex:1 1 auto}}
.buy .app{margin:12px 0 10px;padding:10px 12px;background:#1c1c21;font:700 15px/1.25 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase}
table.kv{width:100%;border-collapse:collapse;font-size:14px}table.kv th{text-align:left;color:#85858e;font:600 12px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;padding:7px 10px 7px 0;border-bottom:1px solid #1c1c21;width:38%;vertical-align:top}
table.kv td{padding:7px 0;border-bottom:1px solid #1c1c21;color:#d4d4d8}
.rel{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(200px,230px);gap:8px;overflow-x:auto;padding-bottom:6px}
.cmpbar{position:sticky;bottom:0;z-index:15;display:flex;gap:10px;align-items:center;flex-wrap:wrap;background:#f4f4f5;color:#000;padding:10px 14px;margin-top:12px;font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase}
.cmpbar span{margin-right:auto}.cmpbar .xb{background:#000;color:#fff;border-color:#000}.cmpbar .xb.g{background:transparent;color:#000}
table.cmp{table-layout:fixed;min-width:560px}table.cmp tr>th:first-child{width:110px}table.cmp td,table.cmp th{text-align:left;vertical-align:top}table.cmp td .ph,table.cmp td .plate{width:100%;max-width:260px}table.cmp td b{font:700 18px/1.1 'Barlow Condensed',sans-serif;text-transform:uppercase}
.ctoast{position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:60;background:#f4f4f5;color:#000;padding:12px 16px;width:max-content;max-width:min(560px,92vw);font-size:14px;line-height:1.4;display:flex;gap:12px;align-items:center;box-shadow:0 10px 30px rgba(0,0,0,.6)}
.ctoast .steam{flex:none}.cw [hidden],.ctoast[hidden]{display:none!important}
.sold{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px;margin-top:18px}.sold .box+.box{margin-top:0}
.sold table.mt{font-size:13px}.sold table.mt th,.sold table.mt td{padding:7px 6px;white-space:nowrap}.sold table.mt td:first-child{white-space:normal}@media(max-width:900px){.sold{grid-template-columns:minmax(0,1fr)}}
.quotes{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(320px,100%),1fr));gap:8px}.qt{background:#000;border:1px solid #2b2b31;padding:14px 16px}.qt p{margin:0 0 8px;font-size:15px;line-height:1.5;color:#d4d4d8}.qt .s{font:600 12px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.14em;color:#85858e;text-transform:uppercase}.qt .s b{color:#FF4655}
/* A PHONE (the user, 1 Jan 2027: "It looks too tight and ugly"): your career first and short, the other tabs straight at their
   content, nothing wider than the screen, tables as lines one can read */
@media(max-width:700px){
  .chero{min-height:0;padding:18px 16px;gap:14px;border-bottom-width:3px}
  .kick{font-size:12px;line-height:1.35;letter-spacing:.14em}
  .chero h1{margin-top:6px;font-size:clamp(40px,14vw,60px)}
  .chero p{font-size:15px;line-height:1.5;margin-top:10px}
  .steps{display:grid;grid-template-columns:1fr 1fr;width:auto;margin-top:14px}
  .steps div,.steps div:last-child{border:0;padding:8px 10px;font-size:12px;letter-spacing:.06em}
  .cal{gap:8px}.cal .btn{flex:1 1 40%;justify-content:center;text-align:center;background:#000;border:1px solid #3f3f46;color:#f4f4f5;white-space:normal}
  .cw.in .chero .txt>*:not(.kick):not(h1){display:none}
  .cw.tabbed:not(.first) .chero{display:none}
  .mine{padding:14px 16px}.mine .logo{width:210px;margin:6px 0 0 -6px}.mine .sub{font-size:13px;letter-spacing:.06em}
  .mine .nums{grid-template-columns:auto auto auto;justify-content:space-between;gap:12px;margin-top:10px;padding-top:10px}.mine .nums b{font-size:26px;margin-top:4px}
  .mine p{margin-top:8px}
  .ctabs{margin:14px -16px 0;padding:0 8px;-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 14px,#000 calc(100% - 28px),transparent);mask-image:linear-gradient(90deg,transparent 0,#000 14px,#000 calc(100% - 28px),transparent)}
  .cw.tabbed:not(.first) .ctabs{margin-top:0}
  .ctab{padding:16px 12px 13px;letter-spacing:.08em}
  .sec{margin-top:28px}.sec>h2{font-size:28px;margin-bottom:8px}.sec>.lead{font-size:15px;margin-bottom:12px}.tp>.sec:first-child h2{margin-top:20px}
  .ry.fin{grid-column:1/-1}.ry.fin .pic{aspect-ratio:21/9}.ry .nm{font-size:25px;left:10px}.ry .tag{left:8px;top:8px;font-size:11px;letter-spacing:.1em}.ry .d{padding:9px 10px;letter-spacing:.05em}
  .sides{gap:10px}.sd{padding:14px}.sd p{font-size:14px}.sd .scars{border-top:1px solid #2b2b31;margin-top:12px;padding-top:10px}
  .ladder{grid-template-columns:minmax(0,1fr)}
  .tier{display:grid;grid-template-columns:34px minmax(0,1fr) 136px;gap:0 10px;border-top-width:1px;border-top-color:#2b2b31;border-left:4px solid var(--t);padding:12px 14px}
  .tier .n{font-size:40px;grid-row:1/3}.tier h3{font-size:21px;letter-spacing:.02em;margin:0}.tier .lic{grid-column:2;margin:3px 0 0;letter-spacing:.08em}
  .tier .fmt{grid-column:2;border:0;margin:6px 0 0;padding:0}.tier .ch{margin:0;grid-column:3;grid-row:1/5;align-self:center}.tier .ch+.ch{grid-column:2;grid-row:4;margin-top:4px;font-size:14px}
  .route{padding:12px 10px;overflow:hidden}.route .g{grid-template-columns:76px repeat(var(--n),minmax(0,1fr));gap:4px 2px;min-width:0}
  .route .h{font-size:9px;letter-spacing:0;padding:5px 0}.route .h.s{box-shadow:inset 2px 0 #FF4655}.route .day{font-size:10px;letter-spacing:.06em}
  .route .tn{font-size:11px;letter-spacing:.01em;border-left-width:3px;padding-left:5px}
  .pts{grid-template-columns:repeat(5,minmax(0,1fr))}.pts div{padding:8px 0}.box{padding:14px}.box p+p{margin-top:10px}
  .cards.of{grid-template-columns:repeat(3,minmax(0,1fr))}.cards.br{grid-template-columns:repeat(2,minmax(0,1fr))}
  .sp{padding:10px 10px 12px}.sp b{font-size:17px;letter-spacing:.02em}.sp .o{font-size:13px}.sp .logo{margin-left:-4px}.sp .q{letter-spacing:.08em}
  .packs{grid-template-columns:repeat(3,minmax(0,1fr));gap:4px}.pkw{padding:6px 2px 12px}.pkimg{width:92%}.pkn{font-size:24px}.pkc{font-size:12px;letter-spacing:.08em}.pkf{flex-direction:column;align-items:center;gap:8px}.pkf b{font-size:20px}
  .cards3{gap:10px;flex-wrap:nowrap;margin-top:16px}.cdw{flex:1 1 0;min-width:0}.cd{width:100%}.cdn{font-size:14px;letter-spacing:.08em}
  .cr,.ar .cr{white-space:normal;overflow-wrap:anywhere;font-size:10px}.pc>.cr{padding:0 8px}
  .ar{padding:10px}.ar .cnd{margin-top:5px}.tl{white-space:nowrap}
  .sortbar{padding:8px 10px}.sortbar label{flex:1 1 100%;order:9}.sortbar select{flex:1;min-width:0;font-size:16px;padding:8px}
  .chips{display:flex;flex-wrap:nowrap;overflow-x:auto;margin:0 -16px 12px;padding:0 16px;scrollbar-width:none}.chips::-webkit-scrollbar{display:none}.chips button{flex:0 0 156px}
  .grps select{width:100%;font-size:16px}
  table.cst th,table.cst td{padding:9px 6px}table.cst th{letter-spacing:.06em}
  /* (the money: a tier a card; the cars sold: a line each) */
  .tiermoney,.tiermoney tbody{display:block;border:0;background:none}.tiermoney tr{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px 12px;background:#000;border:1px solid #2b2b31;border-left:4px solid var(--t);padding:12px 14px;margin-bottom:8px}
  .tiermoney tr:first-child{display:none}table.tiermoney td{display:block;border:0;padding:0;text-align:left;font-weight:600}.tiermoney td:before{content:attr(data-l);display:block;font:600 11px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:#85858e}
  table.tiermoney td:first-child,.tiermoney td.w{grid-column:1/-1}.tiermoney td.w{order:9}.tiermoney td:first-child{font:700 20px/1 'Barlow Condensed',sans-serif;text-transform:uppercase;color:var(--t)}.tiermoney td:first-child:before{display:none}
  .sold .last table,.sold .last tbody{display:block}.sold .last tr{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 12px;padding:10px 12px;border-bottom:1px solid #1c1c21}.sold .last tr:first-child{display:none}
  .sold .last table.mt td{display:block;border:0;padding:0}.sold .last td:first-child{grid-row:1/4}.sold .last td:nth-child(2){font:700 20px/1.1 'Barlow Condensed',sans-serif}.sold .last td:nth-child(n+3){font-size:12px;color:#a1a1aa}
  .note+.box,.note+.cards{margin-top:14px}.sec>.note{margin:10px 0}
  .lv h3{font-size:34px}.buy strong{font-size:38px}.bid input,.stewform input{font-size:20px}
}
</style>`;

/** The page. now: the time (the season and its rallies drawn); on: CAREER open on the server (else: "opens soon"). */
/** /career while CAREER is closed (CAREER_FROM empty or ahead; the user, 11 Dec 2026: "Career you can just write COMING
 *  SOON"): ROAD TO PRO coming soon, and LICENCES (/licences, a page of its own) open. */
export function careerSoonPage() {
  return shell(t('Career') + ' · ACR Daily', `${CSS}
  <div class="cw">
  <div class="chero" style="grid-template-columns:1fr"><div class="bg" style="background-image:url(/career/shot/wales.webp)"></div>
    <div class="txt"><div class="kick">${esc(t('Career'))}</div>
      <h1>${esc(t('Road to Pro'))}<span>${esc(t('Coming soon'))}</span></h1>
      <p>${esc(t('Rally seasons with your own cars and money. Five tiers, Rookie to World.'))}</p>
      <p style="margin-top:22px"><a class="btn" href="/licences">${esc(t('Licences'))} ›</a></p>
      <p style="font-size:14px;color:#a1a1aa">${esc(t('Licences are open now: 75 short tests, Rookie to World, in the app (CAREER › LICENCE).'))}</p></div></div>
  </div>`);
}

export function careerPage(env, now = Date.now(), on = true) {
  const R = rulesOut();
  const base = epochOf(env), epoch = opensAt(base);        // (when the career opens: 1 January 2027, 01:00 UTC; its first rally: base)
  const CAL = calendarLinks((env && env.SITE_URL) || 'https://acrdaily.com');
  const s = seasonAt(Math.max(now, epoch), base);
  const rot = ROTATIONS[s.quarter];
  const live = now >= epoch ? rallyAt(s, now) : null;
  const next = [1, 2, 3, 4, 5].find((no) => rallyWindow(s, no).opens > now) || null;
  const shown = live || next || CAREER.rallies;
  const champs = Object.fromEntries(R.champs.map((c) => [c.key, c]));
  const tierName = Object.fromEntries(R.tiers.map((x) => [x.id, t(x.name)]));

  const ladder = R.tiers.map((x, i) => {
    const c = champs[`${x.id}-m`];
    // (the cars' names only: their prices and runs are the dealer's and the auction house's to tell; the user, 21 Dec
    // 2026: "do you really need to state how much money is worth a car?")
    const cars = (list) => list.map((v) => esc(v.name)).join('<br>');
    const side = () => `<div class="ch">${art(`champ-${c.key}`, c.name)}<i>${cars(c.cars)}</i></div>`
      + `<div class="ch"><b>${esc(t('Start money: {0}', eur(START_MONEY[x.id])))}</b></div>`;
    return `<div class="tier" style="--t:${TIER_C[x.id]}"><div class="n">${i + 1}</div><h3>${esc(t(x.name))}</h3>
      <div class="lic">${esc(t('{0} stages · {1}', x.stages, tn('{0} day', '{0} days', x.days)))}</div>
      <div class="fmt">${esc(x.groups ? tn('{0} group of 30', '{0} groups of 30', x.groups) : t('Everyone else, all in one group'))}</div>
      ${side()}</div>`;
  }).join('');

  const rallies = rot.map((r, i) => ({ no: i + 1, place: t(r), pic: SHOT[r], fin: i + 1 === CAREER.rallies, ...rallyWindow(s, i + 1) }));

  // the off weeks' side events (src/careersides.js): no points, money (a Sponsor Day's sponsor is each tier's own)
  const sideOf = Object.fromEntries(R.sides.map((x) => [x.kind, x]));
  const carNames = Object.fromEntries(CARS.map((c) => [c.id, c.name]));   // (the historic car drawn for each tier)
  const sides = sideCalendar(s).map((x) => ({ kind: x.kind, name: t(SIDES[x.kind].name), opens: x.opens, closes: x.closes, places: (x.places || [x.rally]).map((c) => t(c)).join(' · '),
    pic: SHOT[(x.places || [x.rally])[0]], about: t(sideOf[x.kind].about), pay: t('Rookie: {0}', sideOf[x.kind].pay.rookie),
    twist: x.twist ? { name: t('Twist: {0}', t(TWISTS[x.twist].name)), about: t(TWISTS[x.twist].about) } : null, cars: R.tiers.map((y) => [t(y.name), carNames[x.cars[y.id]] || '']) }));

  // the route: the shakedown, then 20 stages over three days (each day a loop driven twice), the part each tier drives; its last is its Power Stage
  const slots = routeSlots();
  const n = slots.length + 1;
  const hdr = `<div class="h sd0" title="${esc(t('Shakedown'))}">SD</div>` + slots.map((x, i) => `<div class="h${x.service ? ' s' : ''}" title="${esc(t('Day {0}', x.day))}${x.service ? ' · ' + esc(t('Service Park before')) : ''}">${i + 1}</div>`).join('');
  const days = [1, 2, 3].map((d) => { const a = slots.findIndex((x) => x.day === d), b = slots.length - [...slots].reverse().findIndex((x) => x.day === d);
    return `<div class="day" style="grid-column:${a + (d === 1 ? 2 : 3)} / ${b + 3}">${esc(t('Day {0}', d))}</div>`; }).join('');
  const tierRows = R.tiers.map((x) => `<div class="tn" style="--t:${TIER_C[x.id]}">${esc(t(x.name))}</div><div class="c sdc"></div>${slots.map((_, i) =>
    `<div class="c${i < x.stages ? '' : ' off'}${i === x.stages - 1 ? ' pw' : ''}" style="--t:${TIER_C[x.id]}">${i === x.stages - 1 ? 'PS' : ''}</div>`).join('')}`).join('');

  // (a phone shows each tier as a card, its heads beside the numbers: data-l)
  const moneyHeads = [t('Tier'), t('Prize money'), t('Each finish'), t('Target'), t('Rival'), t('Service / min'), t('Truck')];
  const moneyRows = R.tiers.map((x) => `<tr style="--t:${TIER_C[x.id]}">${[esc(t(x.name)), eur(x.purse), eur(x.finish), R.offers.map((o) => eur(x.offers[o.key].target)).join(' / '),
    eur(x.offers.fair.rival), eur(x.service), eur(x.recovery)].map((v, i) => `<td data-l="${esc(moneyHeads[i])}"${i === 3 ? ' class="w"' : ''}>${v}</td>`).join('')}</tr>`).join('');

  // the points of a rally: Rookie's, and the other tiers'
  const ptsBox = (who, { points: { table }, power }) => `<div class="box"><h4>${esc(who)} · ${esc(t('Each rally'))}</h4><div class="pts">${table.slice(0, 10).map((p, i) => `<div${i < 3 ? ' class="pod"' : ''}><i>P${i + 1}</i><b>${p}</b></div>`).join('')}</div>
      <p class="note">${esc(t('Then {0} for P11, one less a place, to {1} for P{2}.', table[10], table[table.length - 1], table.length))}</p>
      <h4 style="margin-top:14px">${esc(t('Power Stage'))}</h4><div class="pts power">${power.map((p, i) => `<div><i>P${i + 1}</i><b>${p}</b></div>`).join('')}</div></div>`;

  // the sponsor: the three offers with what each would ask of a driver expected 14th of 30, and the brands
  const OC = { safe: '#30D158', fair: '#5BA8FF', bold: '#FF4655' };
  const offers = R.offers.map((o) => `<div class="sp" style="--c:${OC[o.key]}"><b>${esc(t(o.name))}</b>
    <div class="o">${esc(t('P{0} or better', targetOf(o.key, 14, 30)))}</div>
    <div class="t">${esc(t('{0} in Rookie', eur(R.tiers[0].offers[o.key].target)))}</div></div>`).join('');
  const brands = R.sponsors.map((x) => `<div class="sp" style="--c:${esc(x.color)}">${art(`sponsor-${x.key}`, x.name)}<b>${esc(x.name)}</b>
    <div class="q">${esc(t('From {0}', tierName[x.tier]))}</div></div>`).join('');

  // the dealer's packs: the three, their price and whether a car is in them (their odds and every card: the
  // store's to tell, in the app; the user, 21 Dec 2026, of the prices on this page: "this info can be found in the dealer")
  const PC = { bronze: '#C8814A', silver: '#C9CED6', gold: '#FFD60A' };
  // the packs as they are in the game: their own art (tools/career_art/packs.cjs), from the repository as the site's
  // photos are (a Worker has no room for pictures); the user, 21 Dec 2026: "use packs, that's why we have made all the
  // design and animations, not to have just tables"
  const PA = String((env && env.PACK_ART) || 'https://raw.githubusercontent.com/khanhonthetrack/acr-daily/main/client/acr_daily/careerart/packs').replace(/\/$/, '');
  const packs = R.store.packs.map((p, i) => `<div class="pkw" style="--c:${PC[p.key]};--d:${i * 0.4}s">
    <img class="pkimg" src="${esc(PA)}/pack-${esc(p.key)}.png" alt="${esc(t(p.name))}" loading="lazy">
    <div class="pkn">${esc(t(p.name))}</div><div class="pkc">${esc(t('{0} cards', p.cards))}</div>
    <div class="pkf"><span><i>${esc(t('Price'))}</i><b>${eur(p.price)}</b></span><span><i>${esc(t('Contains a car'))}</i><b>${p.car >= 1 ? esc(t('always')) : pct(p.car)}</b></span></div>
    <div class="pko" data-pack="${esc(p.key)}"><div class="odds">${['common', 'rare', 'epic'].map((g) => `${esc(t({ common: 'Common', rare: 'Rare', epic: 'Epic' }[g]))} ${p.odds[g]} %`).join(' · ')}</div></div></div>`).join('');
  // the cards in them: each grade's frame with one of its pictures
  const CARD_ICON = { common: 'cash', rare: 'garage', epic: 'contract' };
  const GN = { common: t('Common'), rare: t('Rare'), epic: t('Epic') };
  const inPacks = ['common', 'rare', 'epic'].map((g) => `<div class="cdw"><div class="cd" style="background-image:url(${esc(PA)}/card-${g}.png)">
    <img src="${esc(PA)}/icon-${CARD_ICON[g]}.png" alt="" loading="lazy"></div><div class="cdn ${g}">${esc(GN[g])}</div></div>`).join('');

  // the cars, each with a real photo (the user, 22 Dec 2026: "for dealer and auction house, can we have images of the
  // cars?"; chose free-licence photos over drawn cards): Wikimedia Commons files, sized in docs/career/cars, from the
  // repository like the packs' art, each with its author and licence under it (src/carphotos.js; the licences ask for it)
  const CPH = String((env && env.CAR_PHOTOS) || 'https://raw.githubusercontent.com/khanhonthetrack/acr-daily/main/docs/career/cars').replace(/\/$/, '');
  const photoOf = (id) => (CAR_PHOTOS[id] ? { src: `${CPH}/${id}.webp`, by: CAR_PHOTOS[id].author === 'Unknown author' ? t('Unknown author') : CAR_PHOTOS[id].author,
    lic: CAR_PHOTOS[id].licence === 'Public domain' ? t('Public domain') : CAR_PHOTOS[id].licence, page: CAR_PHOTOS[id].page } : null);
  const creditHtml = (p) => `<a class="cr" href="${esc(p.page)}" target="_blank" rel="noopener">${esc(t('Photo: {0}', p.by))} · ${esc(p.lic)}</a>`;
  const TIER_ORDER = ['rookie', 'club', 'national', 'continental', 'world'];
  const lotPhotos = Object.fromEntries(CARS.map((c) => [c.id, photoOf(c.id)]).filter(([, p]) => p));
  // a car's picture: its photo, else a dark plate with its make and tier (the photos are being added: every place looks
  // right without one)
  const picHtml = (id, name, tier, href) => {
    const p = photoOf(id), tag = href ? 'a' : 'div', h = href ? ` href="${esc(href)}"` : '';
    return p ? `<${tag} class="ph"${h} style="background-image:url(${esc(p.src)})" role="img" aria-label="${esc(name)}"></${tag}>${creditHtml(p)}`
      : `<${tag} class="plate"${h} aria-label="${esc(name)}"><span>${esc(MAKES[id] || name)}</span><b>${esc(tierName[tier] || '')}</b></${tag}>`;
  };

  // THE DEALER (the user, 22 Dec 2026: the dealer laid out like a big online shop, packs a tab of their own): every model
  // the career sells, from the rules (anyone may look); what is left of this season's run and the driver's own price come
  // from /api/career once signed in (the page's script)
  const champName = Object.fromEntries([...R.champs, ...HISTORIC].map((c) => [c.key, c.name]));
  const DC = CARS.filter((c) => carTier(c.id) && PRICES[c.id]).map((c) => {
    const hist = HISTORIC.find((h) => carFitsChamp(c.id, h.key));
    return { car: c.id, name: c.name, cls: c.cls, make: MAKES[c.id] || '', price: PRICES[c.id], rating: carRating(c.id), run: runOf(c.id),
      tier: carTier(c.id), champs: CHAMPS.filter((x) => carFitsChamp(c.id, x.key)).map((x) => champName[x.key] || x.name),
      historic: hist ? { name: champName[hist.key] || hist.name, tier: hist.tier } : null };
  }).sort((a, b) => TIER_ORDER.indexOf(a.tier) - TIER_ORDER.indexOf(b.tier) || a.price - b.price);
  // the price ranges both shops filter by
  const PB = [[0, 25000], [25000, 75000], [75000, 200000], [200000, 1e12]];
  const pbLabel = ([lo, hi]) => (lo === 0 ? t('Under {0}', eur(hi)) : hi >= 1e12 ? t('Over {0}', eur(lo)) : `${eur(lo)} – ${eur(hi)}`);
  const PBL = PB.map(pbLabel);
  // a filter column: groups [{k, h, opts: [[value, label]]}] counted over items (of: the item's value in a group)
  const facetHtml = (groups, items, of) => groups.map((g) => `<h5>${esc(g.h)}</h5>${g.opts.map(([v, label]) =>
    `<label><input type="checkbox" data-g="${esc(g.k)}" value="${esc(v)}"><span>${esc(label)}</span><i>${items.filter((x) => of(x, g.k) === v).length}</i></label>`).join('')}`).join('')
    + `<button type="button" class="fclr">${esc(t('Clear all'))}</button>`;
  const uniq = (a) => [...new Set(a)];
  const pbOf = (p) => String(PB.findIndex(([lo, hi]) => p >= lo && p < hi));
  const dealerGroups = [
    { k: 'tier', h: t('Tier'), opts: TIER_ORDER.map((x) => [x, tierName[x]]) },
    { k: 'cls', h: t('Class'), opts: uniq(DC.map((c) => c.cls)).map((x) => [x, x]) },
    { k: 'make', h: t('Make'), opts: uniq(DC.map((c) => c.make)).sort().map((x) => [x, x]) },
    { k: 'price', h: t('Price'), opts: PB.map((_, i) => [String(i), PBL[i]]) },
  ];
  const dealerFacets = facetHtml(dealerGroups, DC, (c, k) => (k === 'price' ? pbOf(c.price) : c[k]));
  const dealerCards = DC.map((c) => `<div class="pc" data-car="${esc(c.car)}" style="--t:${TIER_C[c.tier]}">${picHtml(c.car, c.name, c.tier, `#dealer/${c.car}`)}
    <div class="pb"><a class="pn" href="#dealer/${esc(c.car)}">${esc(c.name)}</a><div class="c">${esc(c.cls)} · ${esc(tierName[c.tier])}</div>
    <div class="rt">${esc(t('Rating {0}', c.rating))} · ${esc(c.make)}</div><div class="pp">${eur(c.price)}</div><div class="stk" data-stk="${esc(c.car)}"></div>
    <div class="pa"><button type="button" class="xb bb" data-buyc="${esc(c.car)}" hidden></button><button type="button" class="xb wbtn" data-w="${esc(c.car)}">☆ ${esc(t('Watch'))}</button><label class="cmpk"><input type="checkbox" data-cmp="${esc(c.car)}">${esc(t('Compare'))}</label></div></div></div>`).join('');
  const sortBar = (id, n, opts, fl) => `<div class="sortbar"><span class="n" id="${id}n">${esc(n)}</span><button type="button" class="xb fltbtn" data-f="${fl}">${esc(t('Filters'))}</button>
    <label>${esc(t('Sort'))} <select id="${id}">${opts.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join('')}</select></label></div>`;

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
      <div class="d">${esc(t('Service Park before the first stage: {0} min', PARK[d.zone] || 60))}</div><ol>${stages}</ol></div>`;
  }).join('');
  const P_ = PRESEASON.pay, lastOf = (x) => x.first - (x.places - 1) * x.step;
  // (a bonus by place, spelled out: "P1 €10,000 · P2 €9,900 · P3 €9,800 … P100 €100"; the user, 21 Dec 2026: "could be
  // explained more clearly. how much is finish. and then how much is bonus")
  const ladderText = (x) => [1, 2, 3].map((p) => `P${p} ${eur(x.first - (p - 1) * x.step)}`).join(' · ') + ` … P${x.places} ${eur(lastOf(x))}`;
  const preseason = pre ? `<section class="sec"><h2>${esc(t('Preseason'))}</h2><div class="pre">
    <div class="phd">${art('champ-preseason', PRESEASON.name)}<div class="when">${preOpen ? esc(t('Live')) + ' · ' : ''}<span data-t="${PRESEASON.opens}"></span> – <span data-t="${PRESEASON.closes - 1}"></span></div></div>
    <p class="lead">${esc(t('One rally before Season 1, {0} stages over {1} days, open to every career driver. Hardcore Mode, no respawn, one superrally.', PRESEASON_STAGES, PRESEASON.days.length))}</p>
    <div class="days">${preDays}</div>
    <div class="facts"><div class="sd"><span class="tag">${esc(t('The car'))}</span><p>${esc(t('Everyone drives a {0} lent for the rally. Repairs and the recovery truck are free.', R.champs.flatMap((c) => c.cars).find((c) => c.id === PRESEASON.car)?.name || 'Peugeot 208 Rally4'))}</p></div>
      <div class="sd"><span class="tag">${esc(t('Payouts'))}</span>
        <div class="pr"><span>${esc(t('Finish the rally'))}</span><b>${eur(P_.finish)}</b></div>
        <div class="pr"><span>${esc(t('Bonus for your overall place'))}</span><b>${ladderText(P_.top)}</b></div>
        <div class="pr"><span>${esc(t('Bonus for your Power Stage place'))}</span><b>${ladderText(P_.power)}</b></div>
        <p>${esc(t('Example: win the rally and the Power Stage = {0}. Finish 50th = {1}.', eur(P_.finish + P_.top.first + P_.power.first), eur(P_.finish + P_.top.first - 49 * P_.top.step)))}</p>
        <p>${esc(t('The money for finishing is paid immediately. Bonuses are paid when the rally closes.'))}</p></div>
      <div class="sd"><span class="tag">${esc(t('Your money'))}</span><p>${esc(t('Until 1 January you have what you earn: licence medals and the Warm-Up. Spend it at the dealer, on packs and at the auction house. On 1 January you get your start money: {0} in Rookie, more if your place in the daily ranking puts you in a higher tier (up to {1} in World).', eur(R.startMoneys.rookie), eur(R.startMoneys.world)))}</p></div></div>
  </div></section>` : '';

  // the tabs, in order: the preseason first while it runs, else the season
  // (the user, 1 Jan 2027: the season, the garage with the money in it, the sponsor, the dealer, packs, the auction house, the standings, and ABOUT with the ladder and the rules)
  const TABS = [...(pre ? [['pre', t('Preseason')]] : []), ['season', t('Season')], ['garage', t('Garage')], ['sponsor', t('Sponsor')], ['dealer', t('Dealer')],
    ['packs', t('Packs')], ['auction', t('Auction house')], ['standings', t('Standings')], ['about', t('ABOUT')]];
  // ABOUT, the last tab: all of it in short (the user, 22 Dec 2026: "this page would explain everything"), as the app's
  const about = [
    ...(pre ? [[t('Warm-Up'), t('A rally before the first season, in a car lent to you. Repairs are free and it pays money.')]] : []),
    [t('Your tier'), t('Everyone\'s in. On 1 January 2027 the daily ranking decided your tier: the top 30 went to World, the next 60 to Continental, then 120 to National and 240 to Club. Everyone else starts in Rookie, and so do new drivers.')],
    [t('A season'), t('Four rallies, two weeks each, then the Finale in week 12 with double prize money and 1.5x points. Your best 4 of 5 count.')],
    [t('A rally'), t('8 stages in Rookie, 12 in Club, 16 in National, 18 in Continental and 20 in World. Start whenever you want while it\'s live, take a break and carry on later. It\'s Hardcore Mode, respawn allowed.')],
    [t('Points and promotion'), t('From Club up, a win is 60 points, P10 gets 22 and P30 gets 1. The ten fastest on the Power Stage get 10 to 1 more. You race in a group of 30: the top 5 go up, the bottom 10 go down. If you don\'t drive all season, you go down too.')],
    [t('Rookie'), t('Everyone in one big group. A win is 500 points, P11 gets 400, then it\'s one less per place. The top half of the finishers win money. After the season the top 80 go up to Club, and nobody goes down.')],
    [t('Your sponsor and your rival'), t('Pick one for the season. They pay for every finish, for hitting your target and for beating your rival. If you miss, it costs you nothing.')],
    [t('Your car and its damage'), t('You race your own car. Damage stays until you pay to fix it, in the garage or at the Service Park. If you retire, you pay the recovery truck too.')],
    [t('Money'), t('You get it from prize money, your sponsor, side events and licence medals. You can\'t go below zero. No car and no money? Your sponsor lends you one.')],
    [t('Off weeks'), t('Side events in old rally cars, between the rallies. The car is picked for you. You win money, no points.')],
    [t('New cars, packs and used cars'), t('The dealer gets a limited number of new cars each season. Packs can have cars, cash and discounts in them. At the auction house you buy used cars and sell yours.')],
  ].map(([k, x]) => `<div class="box"><h4>${esc(k)}</h4><p>${esc(x)}</p></div>`).join('');
  // (the banner stays the season's: the Warm-Up has its own section under it)
  const shot = `/career/shot/${SHOT[rot[shown - 1]]}.webp`;
  const A = R.auction;
  const kick = live ? `${rallyName(live, rot[live - 1])} · ${t('Live')}` : next ? t('Next: {0}', rallyName(next, rot[next - 1])) : t('The season is over');

  return shell(t('Career') + ' · ACR Daily', `${CSS}
  <div class="cw">
  <div class="chero"><div class="bg" style="background-image:url(${shot})"></div>
    <div class="txt"><div class="kick">${esc(t('Career'))} · ${esc(s.name)} · ${esc(kick)}</div>
      <h1>${esc(t('Road to Pro'))}</h1>
      <p>${esc(t('Your own cars, your own money, your own sponsor. Five tiers from Rookie to World: drive well and you go up, finish last and you go down. Everyone\'s in, no licence needed. Season 1 starts on Tuesday 5 January.'))}</p>
      <div class="steps"><div><b>5</b>${esc(t('Events a season'))}</div><div><b>${R.best}</b>${esc(t('Results that count'))}</div><div><b>5</b>${esc(t('Tiers'))}</div><div><b>5</b>${esc(t('Championships'))}</div></div>
      <div class="cal"><a class="btn small" href="${esc(CAL.google)}" target="_blank" rel="noopener">${esc(t('Add to Google Calendar'))}</a><a class="btn small" href="${esc(CAL.outlook)}" target="_blank" rel="noopener">${esc(t('Add to Outlook'))}</a><a class="btn ghost small" href="${esc(CAL.webcal)}">${esc(t('Apple Calendar'))}</a><a class="btn ghost small" href="${esc(CAL.download)}">${esc(t('Download .ics'))}</a></div>
      <p style="font-size:14px;color:#a1a1aa">${esc(t('You drive in the app. The rest you can do here.'))}${on ? '' : ' ' + esc(t('CAREER opens soon.'))}</p></div>
    <div class="mine" id="mine"><div class="k">${esc(t('Your career'))}</div><p>${esc(t('Loading…'))}</p></div></div>
  <nav class="ctabs">${TABS.map(([k, label]) => `<a class="ctab${k === 'pre' ? ' tpre' : ''}" href="#${k}" data-k="${k}">${esc(label)}</a>`).join('')}</nav>
  ${pre ? `<div class="tp" id="t-pre">${preseason}</div>` : ''}
  <div class="tp" id="t-season">${seasonHtml(esc, s.name, [t('Five rallies in 13 weeks. Each one is live for two weeks, the Finale for one. The Finale pays double prize money and 1.5x points. You see the stages 24 hours before the start.'),
    t('Between the rallies there are side events in old rally cars. The car is picked for you: use your own, or borrow one for up to {0} in Rookie. You win money, no points. It\'s Hardcore Mode, and the damage stays.', eur(R.tiers[0].rent))])}</div>

  <div class="tp" id="t-garage"><div class="g2 gar2"><div id="gar"><div class="note">${esc(t('Loading…'))}</div></div><div id="mymoney"></div></div></div>

  <div class="tp" id="t-sponsor"><div id="mysponsor"></div><div class="g2 half">
  <section class="sec"><h2>${esc(t('Sponsor, target and rival'))}</h2>
    <p class="lead">${esc(t('Pick one of three sponsors each season. They pay you for every finish, with a bonus if you hit your target and another if you beat your rival. Your rival is someone about as fast as you, the same one all season. If they don\'t drive, you just have to finish.'))}</p>
    <p class="note">${esc(t('Say your pace is good for P14 of 30:'))}</p>
    <div class="cards of">${offers}</div>
    <div class="cards br" style="margin-top:8px">${brands}</div></section>

  <section class="sec"><h2>${esc(t('Interviews'))}</h2>
    <p class="lead">${esc(t('After each rally you get three questions. Everyone can read your answers, and if you call out a rival, they get a message. Talk big and your sponsor pays 20 % more if you hit your target, 20 % less if you don\'t. Play it safe and it\'s 5 % more.'))}</p>
    <div id="myint"></div>
    <div class="quotes" id="quotes" style="margin-top:14px"><div class="note">${esc(t('Loading…'))}</div></div></section></div></div>

  <div class="tp" id="t-dealer">
  <section class="sec"><h2>${esc(t('The dealer'))}</h2>
    <p class="lead">${esc(t('A limited number of new cars each season.'))} ${esc(t('Watch one and we\'ll tell you when new ones come or it\'s almost sold out.'))}</p>
    <div class="shop" id="dshop"><aside class="flt" id="dfl">${dealerFacets}</aside>
      <div class="res">${sortBar('dsort', tn('{0} car', '{0} cars', DC.length), [['tier', t('By tier')], ['plo', t('Price: low to high')], ['phi', t('Price: high to low')], ['rating', t('Rating')]], 'dfl')}
        <div class="pgrid" id="dgrid">${dealerCards}</div></div></div>
    <div id="dview" hidden></div>
    <div class="cmpbar" id="cmpbar" hidden></div>
    </section></div>

  <div class="tp" id="t-packs">
  <section class="sec"><h2>${esc(t('Packs'))}</h2>
    <p class="lead">${esc(t('Cars, cash, discounts or more money from your sponsor. You pay with career money, never real money.'))}</p>
    <div class="packs">${packs}</div><div id="mypack"></div>
    <div class="cards3">${inPacks}</div></section></div>

  <div class="tp" id="t-auction">
  <section class="sec"><h2>${esc(t('The auction house'))}</h2>
    <p class="lead">${esc(t('Used cars from other drivers and the house. Bid on them, or sell yours.'))} ${esc(t('Watch a model and we\'ll tell you when one turns up or is about to go.'))}</p>
    <p id="asell" hidden><a class="btn small" href="#garage">${esc(t('Sell a car from your garage'))}</a></p>
    <div class="shop" id="ashop"><aside class="flt" id="afl"><h5>${esc(t('Filters'))}</h5></aside>
      <div class="res">${sortBar('asort', t('Loading…'), [['end', t('Ending soonest')], ['new', t('Newly listed')], ['plo', t('Price: low to high')], ['phi', t('Price: high to low')], ['bids', t('Most bids')]], 'afl')}
        <div class="alist" id="lots"><div class="note">${esc(t('Loading…'))}</div></div></div></div>
    <div id="alot" hidden></div>
    <div class="sold" id="asold"></div>
    <div class="box" style="margin-top:18px"><h4>${esc(t('How it works'))}</h4><ul class="cols2">
      <li>${esc(t('Bidding starts at half of the low estimate.'))}</li>
      <li>${esc(t('Your money is locked until someone bids more. A bid in the last {0} minutes adds extra time.', A.snipeMs / 60000))}</li>
      <li>${esc(t('Put yours up for {0} hours, with a minimum price if you want. The house keeps {1}.', A.hours.join(' / '), pct(A.commission)))}</li>
      <li>${esc(t('In a hurry? The house buys your car right away for {0} of its value.', pct(A.houseShare)))}</li></ul></div></section></div>

  <div class="tp" id="t-standings">
  <section class="sec"><h2>${esc(t('Standings'))}</h2>
    <div class="chips" id="chips"></div><div class="grps" id="grps"></div><div id="table"><div class="note">${esc(t('Loading…'))}</div></div>
    <div class="zl"><span><i style="background:#30d158"></i>${esc(t('Promotion'))}</span><span><i style="background:#FF4655"></i>${esc(t('Relegation'))}</span></div></section></div>

  <div class="tp" id="t-about">
  <nav class="snav"><a href="#about">${esc(t('How it works'))}</a><a href="#about/ladder">${esc(t('Ladder'))}</a><a href="#about/rules">${esc(t('Rules'))}</a><a href="#about/money">${esc(t('Money'))}</a><a href="#about/past">${esc(t('Past seasons'))}</a></nav>
  <section class="sec"><h2>${esc(t('How it works'))}</h2><div class="cards" style="grid-template-columns:repeat(auto-fill,minmax(320px,1fr))">${about}</div></section>
  <section class="sec" id="s-ladder"><h2>${esc(t('Tiers'))}</h2>
    <p class="lead">${esc(t('From Club up you race in groups of 30. After the season the top 5 of each group go up and the bottom 10 go down. Rookie is one big group, and the top 80 go up. If you don\'t drive all season, you go down. Free places go to the best from the tier below.'))}</p>
    <div class="ladder">${ladder}</div></section>
  <section class="sec" id="s-rules"><h2>${esc(t('Route'))}</h2>
    <p class="lead">${esc(t('A rally has up to three days. You drive most stages twice, with Service Parks in between. The higher your tier, the more stages you drive.'))}</p>
    <p class="lead">${esc(t('Every rally starts with a shakedown: one short stage to get a feel for the road. Nothing counts there, not even damage. You can skip it.'))}</p>
    <p class="lead"><b>${esc(t('Hardcore Mode, respawn allowed. If your car is done, you\'re out, and the damage stays.'))}</b></p>
    <p class="lead">${esc(t('You can come back once, at the next Service Park or at the Power Stage. Every stage you miss costs {0} minutes.', R.tiers[0].rules.superrally))}</p>
    <div class="route"><div class="g" style="--n:${n}"><div></div>${days}<div></div>${hdr}${tierRows}</div>
      <div class="note">${esc(t('SD: shakedown. PS: your Power Stage. Red edge: Service Park before the stage.'))} ${esc(t('Some rallies have a route of their own, with shorter and longer Service Parks.'))}</div></div></section>

  <section class="sec"><h2>${esc(t('Points'))}</h2>
    <div class="two">${ptsBox(t('Rookie'), R.rookie)}${ptsBox('Club – World', R)}</div>
    <div class="two" style="margin-top:16px">
      <div class="box"><h4>${esc(t('The season'))}</h4><p>${esc(t('Your best {0} of {1} rallies count. If you retire and don\'t come back, you get no points. The Finale pays 1.5x points. The Power Stage is the last stage of the rally.', R.best, R.rallies))}</p>
        <p>${esc(t('From Club up you race in groups of {0}, sorted by the daily ranking. All Rookies are in one group.', R.groups.max))}</p>
        <p>${esc(t('Season prizes: {0} (times the tier). Promotion {1}, a licence {2}, a gold licence {3}.', R.econ.seasonPrizes.map((p, i) => `P${i + 1} ${eur(p)}`).join(' · '), eur(R.econ.promotion), eur(R.econ.licence), eur(R.econ.goldLicence)))}</p>
        <p>${esc(t('Every licence medal pays once, old ones too: bronze {0}, silver {1}, gold {2} in Rookie, up to {3} times that in World.', eur(R.econ.licenceMedals.bronze), eur(R.econ.licenceMedals.silver), eur(R.econ.licenceMedals.gold), R.econ.licenceM.world))}</p></div></div></section>
  <section class="sec" id="s-money"><h2>${esc(t('Money'))}</h2>
    <p class="lead">${esc(t('Repairs cost money: by the minute at the Service Park, or in your garage between rallies. If you retire, you pay the recovery truck too. Rookies pay half price, and it goes up a bit with every tier.'))}</p>
    <div class="mtw"><table class="mt tiermoney"><tr>${moneyHeads.map((h) => `<th>${esc(h)}</th>`).join('')}</tr>${moneyRows}</table></div>
    <p class="note">${esc(t('Target: safe / fair / bold sponsor. The Finale\'s prize money is {0}×.', R.econ.finalePurse))}</p>
    <div class="box"><h4>${esc(t('If you run out of money'))}</h4><p>${esc(t('You can\'t go below zero. If you can\'t pay for a repair, the mechanics fix the part to {0} % for free. No car and no money? Your sponsor lends you one.', R.econ.patch))}</p></div></section>
  <section class="sec" id="s-past"><h2>${esc(t('Past seasons'))}</h2><button type="button" class="xb" id="pastb">${esc(t('Show past seasons'))}</button><div class="legends" id="past" hidden><div class="note">${esc(t('Loading…'))}</div></div></section></div>
  </div>`, `
  // the tabs (the user, 21 Dec 2026: "split into tabs, clear"): one shown, its address #<tab>; without this script every
  // tab's content shows one under the other, as before
  (function(){var cw=document.querySelector('.cw'),T=[].slice.call(document.querySelectorAll('.ctab'));if(!cw||!T.length)return;
    cw.classList.add('tabbed');var DEF=T[0].getAttribute('data-k'),OLD={money:'garage',ladder:'about/ladder',rules:'about/rules'};function show(k){cw.classList.toggle('first',k===DEF);T.forEach(function(b){var on=b.getAttribute('data-k')===k;b.classList.toggle('on',on);
        if(on){var n=b.parentNode;n.scrollLeft+=b.getBoundingClientRect().left-n.getBoundingClientRect().left-(n.clientWidth-b.offsetWidth)/2}});   // (a phone: the open tab in sight)
      [].forEach.call(document.querySelectorAll('.tp'),function(p){p.classList.toggle('on',p.id==='t-'+k)})}
    T.forEach(function(b){b.addEventListener('click',function(e){e.preventDefault();var k=b.getAttribute('data-k');history.replaceState(null,'','#'+k);show(k);if(window.SUBR)window.SUBR(k,'');
      var n=document.querySelector('.ctabs');if(n&&n.getBoundingClientRect().top<0)n.scrollIntoView()})});
    // (#auction/<lot>, #dealer/<car>, #dealer/compare: a tab and a view in it, opened by SUBR below)
    // (the tabs there were until 1 Jan 2027: OLD)
    function fromHash(){var h=location.hash.slice(1);if(OLD[h]){h=OLD[h];history.replaceState(null,'','#'+h)}var k=h.split('/')[0],ok=T.some(function(b){return b.getAttribute('data-k')===k});
      show(ok?k:DEF);if(ok&&window.SUBR)window.SUBR(k,decodeURIComponent(h.slice(k.length+1)))}
    window.addEventListener('hashchange',fromHash);fromHash();
    if(document.fonts&&document.fonts.ready)document.fonts.ready.then(fromHash)})();   // (the tabs' widths change once the fonts are in)
  var CH=${JSON.stringify(R.champs.map((c) => ({ key: c.key, name: c.name, tier: c.tier }))).replace(/</g, '\\u003c')},TN=${JSON.stringify(tierName).replace(/</g, '\\u003c')};
  var PH=${JSON.stringify(lotPhotos).replace(/</g, '\\u003c')};
  var TC=${JSON.stringify(TIER_C)},ON=${on ? 'true' : 'false'},SEL=null,GRP=1,MYGRP=null,MYCH=null,CASH=null,LOTID=null,ME_O=null,GO=null,READY=false;
  function eur(n){n=Math.round(n||0);return (n<0?'-':'')+'€'+Math.abs(n).toLocaleString('en-US')}
  [].forEach.call(document.querySelectorAll('[data-t]'),function(d){d.textContent=FDATE(+d.getAttribute('data-t'))});
  function logo(name,alt){var i=el('img','logo');i.src='/career/art/'+name+'.webp';i.alt=alt||'';return i}
  // ABOUT's PAST SEASONS, behind a button (the user, 2 Jan 2027: no Warm-Up on the other tabs, "In About there can be a button to show prior seasons"):
  // each season's World podium, and the Warm-Up of before the first one. Its results are its event's page, for who is signed in
  function past(o){var box=$('past'),by={};if(!o)return;box.innerHTML='';
    (o.legends||[]).forEach(function(r){(by[r.season]=by[r.season]||[]).push(r)});
    Object.keys(by).forEach(function(k){var c=el('div','leg'),ol=el('ol');add(c,el('div','s',k),el('div','note',${tq('World podium')}));by[k].forEach(function(r){var li=el('li');driverName(li,r);ol.appendChild(li)});c.appendChild(ol);box.appendChild(c)});
    var w=o.preseason;if(w&&w.status==='closed'){var c=el('div','leg');add(c,el('div','s',w.name),el('div','note',FDATE(w.opens)+' – '+FDATE(w.closes-1)+' · '+P(${tqp('{0} driver', '{0} drivers')},w.drivers)));
      if(ME){var a=el('a','btn small',${tq('Results')});a.href='/e/'+w.eventId;add(c,add(el('p'),a))}box.appendChild(c)}
    if(!box.firstChild)box.appendChild(el('div','note',${tq('No season is over yet.')}))}
  function showPast(on){$('past').hidden=!on;$('pastb').hidden=on}
  $('pastb').onclick=function(){showPast(true)};
  function mine(o){CASH=o&&o.started&&o.me?o.me.spendable:null;var b=$('mine');b.innerHTML='';add(b,el('div','k',${tq('Your career')}));
    if(!ME){add(b,el('p',null,${tq('Sign in to see your championship, your money and your place.')}),steamBtn());return}
    if(!o||!o.started){add(b,el('h3',null,ME.name||''),el('p',null,${tq('Open CAREER in the game\'s menu to see it.')}));return}
    document.querySelector('.cw').classList.add('in');   // (a phone: my career in place of the words about it)
    var m=o.me,row=(o.standings||[]).filter(function(r){return r.me&&r.rounds})[0];   // (no place before a first rally)
    add(b,logo('champ-'+m.champ,m.champName),el('div','sub',(TN[m.tier]||m.tierName)+' · '+o.season.name+(o.round?' · '+o.round.name:'')));
    var n=el('div','nums');
    add(n,add(el('div'),el('div','k',${tq('Budget')}),el('b',m.money<0?'bad':null,eur(m.money))),
      add(el('div'),el('div','k',${tq('Target')}),el('b',null,o.sponsor&&o.sponsor.goal&&o.sponsor.goal.target?'P'+o.sponsor.goal.target:'–'),el('small',null,o.sponsor&&o.sponsor.signed?o.sponsor.signed.name:'')),
      add(el('div'),el('div','k',${tq('Place')}),el('b',row&&row.zone==='up'?'up':row&&row.zone==='down'?'bad':null,row?'P'+row.pos:'–')));b.appendChild(n);
    var rv=o.sponsor&&o.sponsor.goal&&o.sponsor.goal.rival;if(rv)add(b,el('p',null,F(${tq('Rival: {0} ({1}–{2} this season)')},rv.name,rv.score.me,rv.score.them)));
    var car=(o.cars||[]).filter(function(c){return c.active})[0];
    add(b,el('p',null,car?car.name+(car.chassis?' · '+car.chassis:''):(o.cars||[]).length?F(${tq('No car for the {0} yet')},m.champName):${tq('No car yet')}));var ga=el('a','btn small',${tq('Garage')});ga.href='#garage';add(b,add(el('p'),ga),todoList(o));SEL=SEL||m.champ;GRP=m.grp||1;MYGRP=GRP;MYCH=m.champ;
    if(o.calendarLinks){var cl=el('div','cal');var g=el('a','btn small',${tq('My calendar: Google')});g.href=o.calendarLinks.google;g.target='_blank';var ol=el('a','btn small',${tq('Outlook')});ol.href=o.calendarLinks.outlook;ol.target='_blank';add(cl,g,ol);b.appendChild(cl)}}
  function chips(){var c=$('chips');c.innerHTML='';CH.forEach(function(x){var b=el('button',x.key===SEL?'on':'');b.title=x.name+' · '+TN[x.tier];b.appendChild(logo('champ-'+x.key,x.name));
    b.onclick=function(){SEL=x.key;GRP=x.key===MYCH?MYGRP:1;PAGE=1;chips();table()};c.appendChild(b)})}
  function grps(j){var g=$('grps');g.innerHTML='';if(!j.groups||j.groups.length<2)return;
    if(j.groups.length>8){var s=el('select');s.setAttribute('aria-label',${tq('Standings')});j.groups.forEach(function(x){var o=el('option',null,F(${tq('Group {0} · {1}')},x.name,x.n));o.value=x.grp;o.selected=x.grp===j.grp;s.appendChild(o)});
      s.onchange=function(){GRP=+s.value;PAGE=1;table()};g.appendChild(s);return}                 // (Rookie has 72: as buttons the page was 5,000 pixels wide)
    j.groups.forEach(function(x){var b=el('button',x.grp===j.grp?'on':'',F(${tq('Group {0} · {1}')},x.name,x.n));b.onclick=function(){GRP=x.grp;PAGE=1;table()};g.appendChild(b)})}
  function quotes(){var box=$('quotes');api('/api/career/quotes').then(function(j){box.innerHTML='';var Q=(j.quotes||[]).slice(0,9);
    if(!Q.length){add(box,el('div','note',${tq('No interviews yet.')}));return}
    Q.forEach(function(q){var c=el('div','qt');add(c,el('p',null,'\u201c'+q.t+'\u201d'));var s=el('div','s');var n=el('span');driverName(n,q);add(s,n,' · '+q.title);if(q.rival)add(s,' · ',el('b',null,${tq('Rivalry')}));c.appendChild(s);box.appendChild(c)})},function(){box.innerHTML=''})}
  // ALL / ME / MY TEAM / STARRED and pages of 30, as the dailies' sheets (the user, 2 Jan 2027; src/stars.js, src/pager.js). The server cuts them:
  // Rookie has 2,600 drivers
  function whoBtns(j){var bar=el('div','whobar'),mode=whoMode(),box=$('table');
    function b(k,label,on,go){var x=el('button',null,label);x.type='button';x.setAttribute('data-k',k);x.setAttribute('aria-pressed',on?'true':'false');x.onclick=go;bar.appendChild(x)}
    function pick(k){return function(){try{localStorage.setItem(WHOKEY,k)}catch(e){}PAGE=1;table()}}
    var team=ME&&ME.team&&ME.team.tag;if(mode==='team'&&!team)mode='all';
    b('all',${tq('All')},mode==='all',pick('all'));
    if(ME&&MYCH)b('me',j.me&&j.me.pos?F(${tq('You: {0}')},'P'+j.me.pos):${tq('Me')},false,function(){try{localStorage.setItem(WHOKEY,'all')}catch(e){}
      if(SEL!==MYCH){SEL=MYCH;chips()}GRP=MYGRP;PAGE='me';table(true)});
    if(team)b('team',${tq('My team')},mode==='team',pick('team'));
    b('starred',${tq('Starred')},mode==='starred',pick('starred'));return bar}
  function pagesOf(j){if(j.pages<2)return null;var nav=el('nav','pager'),last=0;
    function b(label,p,cur){var x=el('button',null,label);x.type='button';if(cur)x.setAttribute('aria-current','page');if(p==null)x.disabled=true;else x.onclick=function(){PAGE=p;table()};nav.appendChild(x)}
    b('\u2039',j.page>1?j.page-1:null);
    for(var i=1;i<=j.pages;i++){if(i>2&&i<j.pages-1&&Math.abs(i-j.page)>1)continue;if(i>last+1)nav.appendChild(el('span','gap','\u2026'));
      b(((i-1)*j.per+1)+'\u2013'+Math.min(j.found,i*j.per),i,i===j.page);last=i}
    b('\u203a',j.page<j.pages?j.page+1:null);return nav}
  var PAGE=1,ASKED=0;
  function table(find){var box=$('table'),mode=whoMode(),no=++ASKED;if(mode==='team'&&!(ME&&ME.team&&ME.team.tag))mode='all';
    if(!box.querySelector('table')){box.innerHTML='';add(box,el('div','note',${tq('Loading…')}))}
    api('/api/career/standings?champ='+SEL+'&group='+GRP+'&page='+PAGE+(mode==='all'?'':'&who='+mode)+(mode==='starred'?'&ids='+stars().slice(-300).join(','):'')).then(function(j){
      if(no!==ASKED)return;box.innerHTML='';PAGE=j.page;grps(j);
      if(!j.drove){add(box,el('div','note',Date.now()<${base}?F(${tq('Nobody has points yet: the first rally opens on {0}.')},FDATE(${base})):${tq('No one has driven a rally of this season yet.')}))}
      box.appendChild(whoBtns(j));
      if(!j.standings.length){add(box,el('div','note',mode==='team'?${tq('No drivers from your team in this group.')}:${tq('No starred drivers in this group. Use the ☆ next to a driver\'s name to add one.')}));return}
      var tb=el('table','cst'),h=el('tr');add(h,el('th',null,'#'),el('th',null,${tq('Driver')}));
      j.rounds.forEach(function(r){var th=el('th','r',r.no===${CAREER.rallies}?'F':String(r.no));th.title=r.name||'';h.appendChild(th)});add(h,el('th','r',${tq('Wins')}),el('th','r',${tq('Points')}));tb.appendChild(h);
      j.standings.forEach(function(x){
        var tr=el('tr',(x.zone||'')+(ME&&ME.steamId===x.steamId?' me':'')),d=el('td');d.appendChild(starBtn(x.steamId,function(){if(whoMode()==='starred')table()}));driverName(d,x);
        add(tr,el('td',null,x.pos?String(x.pos):'\u2013'),d);   // (no place before a first rally)
        j.rounds.forEach(function(r){var c=(x.cells||{})[r.eventId];add(tr,el('td','r'+(c&&c.dropped?' drop':''),c?(c.dnf?'DNF':String(c.pts)):''))});
        add(tr,el('td','r',String(x.wins||0)),el('td','r',String(x.points)));tb.appendChild(tr)});
      var w=el('div');w.style.overflowX='auto';w.appendChild(tb);box.appendChild(w);var nav=pagesOf(j);if(nav)box.appendChild(nav);
      var my=find===true&&tb.querySelector('tr.me');if(my)my.scrollIntoView({block:'center'})},
      function(e){if(no!==ASKED)return;box.innerHTML='';add(box,el('div','note',ON?e.message:${tq('CAREER opens soon.')}))})}
  // THE SHOPS (the user, 22 Dec 2026: a watchlist of car models; the auction house laid out like a big auction site, the
  // dealer like a big online shop): filters on the left with counts, a sort bar, a car's own view (#auction/<lot>,
  // #dealer/<car>), compare, and Watch (signed in: POST /api/career/watch; the app sends the messages). Bidding is
  // here too (the user, 28 Dec 2026: "One should be able to bid in auction house on the website"), and so is selling my own cars
  // (1 Jan 2027: "i cant sell cars for career on the website?"), and then all the rest: src/careermine.js.
  var DC=${JSON.stringify(DC).replace(/</g, '\\u003c')},PB=${JSON.stringify(PB)},PBL=${JSON.stringify(PBL).replace(/</g, '\\u003c')},TORD=${JSON.stringify(TIER_ORDER)};
  var PA=${JSON.stringify(PA)},DCM={},CHN={},WATCHED={},STOCK=null,LOTS=null,AJ={},CMP=[],AF=null,DF=null,ASORT='end',DSORT='tier',TT=null;
  DC.forEach(function(c){DCM[c.car]=c});CH.forEach(function(c){CHN[c.key]=c.name});
  var CB=[[90,101],[70,90],[50,70],[0,50]];
  var TALE={'barn find':${tq('Barn find')},'write-off':${tq('Write-off')},'ex-works':${tq('Ex-works')},'private car':${tq('Private car')}};
  function carNm(c){return DCM[c]?DCM[c].name:c}
  function hasW(c){return !!WATCHED[c]}
  function wstate(b){var on=hasW(b.getAttribute('data-w'));b.classList.toggle('on',on);b.textContent=on?'★ '+${tq('Watching')}:'☆ '+${tq('Watch')};
    b.title=on?${tq('Stop watching this car')}:${tq('Get a message when this car is listed, ends soon or runs low')}}
  function wbtn(car){var b=el('button','xb wbtn');b.type='button';b.setAttribute('data-w',car);wstate(b);return b}
  function wsync(){if(AF){AF.redraw();adraw()}[].forEach.call(document.querySelectorAll('[data-w]'),wstate)}
  function setW(list){WATCHED={};(list||[]).forEach(function(c){WATCHED[c]=1});wsync()}
  function toast(text,signin){var b=$('ctoast');if(!b){b=el('div','ctoast');b.id='ctoast';b.setAttribute('role','status');document.body.appendChild(b)}
    b.innerHTML='';add(b,el('span',null,text));if(signin)b.appendChild(steamBtn());b.hidden=false;clearTimeout(TT);TT=setTimeout(function(){b.hidden=true},signin?9000:5000)}
  function watchToggle(car,b){if(!ME){toast(${tq('Sign in with Steam to watch cars.')},true);return}
    var on=!hasW(car);b.disabled=true;
    api('/api/career/watch',{car:car,on:on}).then(function(o){if(o&&o.watch&&o.watch.cars)setW(o.watch.cars);else{if(on)WATCHED[car]=1;else delete WATCHED[car];wsync()}
      toast(on?F(${tq('Watching the {0}. We\'ll message you when something happens.')},carNm(car)):F(${tq('Stopped watching the {0}.')},carNm(car)))},
      function(e){if(e.status===401)toast(${tq('Sign in with Steam to watch cars.')},true);
        else toast(/open the CAREER page once/.test(e.message)?${tq('Open CAREER in the game\'s menu once first.')}:e.message)})
      .then(function(){b.disabled=false})}
  document.addEventListener('click',function(e){var t=e.target;if(!t.closest)return;
    var w=t.closest('[data-w]');if(w){e.preventDefault();watchToggle(w.getAttribute('data-w'),w);return}
    var f=t.closest('.fltbtn');if(f){var p=$(f.getAttribute('data-f'));if(p)p.classList.toggle('open')}});
  // a car's picture: its photo and its credit under it (the licences ask for it), else a plate with its make and tier
  function credit(p){var cr=el('a','cr',F(${tq('Photo: {0}')},p.by)+' · '+p.lic);cr.href=p.page;cr.target='_blank';cr.rel='noopener';return cr}
  function carPic(car,name,tier,href){var f=document.createDocumentFragment(),p=PH[car],a=el(href?'a':'div',p?'ph':'plate');if(href)a.href=href;
    a.style.setProperty('--t',TC[tier]||'#a1a1aa');a.setAttribute('aria-label',name);
    if(p){a.style.backgroundImage='url('+p.src+')';a.setAttribute('role','img');add(f,a,credit(p))}
    else{add(a,el('span',null,(DCM[car]&&DCM[car].make)||name),el('b',null,TN[tier]||''));f.appendChild(a)}return f}
  function pbIdx(p){for(var i=0;i<PB.length;i++)if(p>=PB[i][0]&&p<PB[i][1])return String(i);return '0'}
  // a filter column: groups [{k, h, opts: [[value, label]]}]; of(item, k): the item's value. Ticks in a group: any of
  // them; across groups: all. Each option's count: the items it would show with the other groups' ticks.
  function facets(box,groups,items,of,onChange){var sel={};groups.forEach(function(g){sel[g.k]={}});
    function ok(x,skip){return groups.every(function(g){if(g.k===skip)return true;var s=sel[g.k];return !Object.keys(s).length||s[of(x,g.k)]})}
    function draw(){box.innerHTML='';groups.forEach(function(g){if(!g.opts.length)return;add(box,el('h5',null,g.h));var base=items.filter(function(x){return ok(x,g.k)});
      g.opts.forEach(function(o){var n=base.filter(function(x){return of(x,g.k)===o[0]}).length,lb=el('label',n||sel[g.k][o[0]]?null:'z'),cb=el('input');
        cb.type='checkbox';cb.checked=!!sel[g.k][o[0]];cb.onchange=function(){if(cb.checked)sel[g.k][o[0]]=1;else delete sel[g.k][o[0]];draw();onChange()};
        add(lb,cb,el('span',null,o[1]),el('i',null,String(n)));box.appendChild(lb)})});
      var c=el('button','fclr',${tq('Clear all')});c.type='button';c.onclick=function(){groups.forEach(function(g){sel[g.k]={}});draw();onChange()};box.appendChild(c)}
    draw();return {ok:function(x){return ok(x,null)},redraw:draw}}
  function partName(k){return k==='GearBox'?'Gearbox':k.replace(/([a-z])([A-Z])/g,'$1 $2')}
  function ccol(v){return v>=80?'#30D158':v>=50?'#FF9F0A':'#FF453A'}
  function condAvg(c){var v=Object.keys(c||{}).map(function(k){return c[k]}).filter(function(x){return typeof x==='number'});return v.length?v.reduce(function(a,b){return a+b},0)/v.length:100}
  function bars(c,big){var b=el('div','bars'+(big?' big':''));Object.keys(c||{}).filter(function(k){return big||c[k]<99.5}).sort(function(p,q){return c[p]-c[q]}).slice(0,big?99:6).forEach(function(k){
      var v=Math.round(c[k]),r=el('div'),i=el('i'),s=el('s');s.style.width=v+'%';i.style.setProperty('--b',ccol(v));i.appendChild(s);add(r,el('span',null,partName(k)),i,el('span',null,v+' %'));b.appendChild(r)});return b}
  function condLine(c){var d=el('div','cnd'),a=Math.round(condAvg(c)),ks=Object.keys(c||{}).sort(function(p,q){return c[p]-c[q]}),b=el('b',null,a+' %');b.style.color=ccol(a);
    add(d,${tq('Condition')}+' ',b);if(ks.length&&c[ks[0]]<99.5){var w=Math.round(c[ks[0]]),wb=el('b',null,partName(ks[0])+' '+w+' %');wb.style.color=ccol(w);add(d,' · '+${tq('worst part')}+' ',wb)}return d}
  // time left, ticking; red in the last hour
  function tleft(ms){if(ms<=0)return ${tq('Ended')};var s=Math.floor(ms/1000),d=Math.floor(s/86400),h=Math.floor(s%86400/3600),m=Math.floor(s%3600/60);
    return d?F(${tq('{0} d {1} h left')},d,h):h?F(${tq('{0} h {1} min left')},h,m):F(${tq('{0} min {1} s left')},m,s%60)}
  function tick1(s){var d=+s.getAttribute('data-closes')-Date.now();s.textContent=tleft(d);s.classList.toggle('soon',d<3600000)}
  function tlEl(closes){var s=el('span','tl');s.setAttribute('data-closes',closes);tick1(s);return s}
  setInterval(function(){[].forEach.call(document.querySelectorAll('[data-closes]'),tick1)},1000);
  function backA(href,text){var a=el('a','back','‹ '+text);a.href=href;return a}
  function kvRow(tb,k,v){var tr=el('tr');add(tr,el('th',null,k),add(el('td'),v));tb.appendChild(tr)}
  function toTop(){var n=document.querySelector('.ctabs'),p=document.querySelector('.tp.on');if(n&&p)window.scrollTo(0,p.getBoundingClientRect().top+window.scrollY-n.offsetHeight)}
  function htable(heads,rows){var tb=el('table','mt'),h=el('tr');heads.forEach(function(x){h.appendChild(el('th',null,x))});tb.appendChild(h);
    rows.forEach(function(r){var tr=el('tr');r.forEach(function(c){tr.appendChild(add(el('td'),c))});tb.appendChild(tr)});return add(el('div','mtw'),tb)}

  // THE AUCTION HOUSE
  function lprice(x){return x.top||x.start}
  function aof(x,k){if(k==='price')return pbIdx(lprice(x));if(k==='works')return x.origin==='works'?'y':'n';if(k==='watch')return hasW(x.car)?'y':'n';
    if(k==='cond'){var a=condAvg(x.condition);for(var i=0;i<CB.length;i++)if(a>=CB[i][0]&&a<CB[i][1])return String(i);return '3'}return x[k]}
  function lots(){var box=$('lots');if(!ON){box.innerHTML='';add(box,el('div','note',${tq('CAREER opens soon.')}));$('asortn').textContent='';return}
    api('/api/career/auctions').then(function(j){AJ=j||{};LOTS=AJ.lots||[];if(ME&&AJ.watching)AJ.watching.forEach(function(c){WATCHED[c]=1});
      var uq=function(f){var o=[];LOTS.forEach(function(x){var v=f(x);if(v&&o.indexOf(v)<0)o.push(v)});return o.sort()};
      AF=facets($('afl'),[{k:'tier',h:${tq('Tier')},opts:TORD.filter(function(x){return LOTS.some(function(l){return l.tier===x})}).map(function(x){return [x,TN[x]]})},
        {k:'cls',h:${tq('Class')},opts:uq(function(x){return x.cls}).map(function(x){return [x,x]})},
        {k:'make',h:${tq('Make')},opts:uq(function(x){return x.make}).map(function(x){return [x,x]})},
        {k:'price',h:${tq('Price')},opts:PBL.map(function(l,i){return [String(i),l]})},
        {k:'cond',h:${tq('Condition')},opts:[['0',${tq('90 % and up')}],['1','70 – 90 %'],['2','50 – 70 %'],['3',${tq('Under 50 %')}]]},
        {k:'works',h:${tq('Origin')},opts:[['y',${tq('Ex-works only')}]]},
        {k:'watch',h:${tq('Watchlist')},opts:[['y',${tq('Watched only')}]]}],LOTS,aof,adraw);
      wsync();asold();gdraw();route()},
      function(e){box.innerHTML='';add(box,el('div','note',e.message));$('asortn').textContent=''})}
  function adraw(){if(!LOTS||!AF)return;var box=$('lots'),s=ASORT,L=LOTS.filter(AF.ok);box.innerHTML='';
    L.sort(function(a,b){return s==='new'?b.id-a.id:s==='plo'?lprice(a)-lprice(b):s==='phi'?lprice(b)-lprice(a):s==='bids'?(b.bids-a.bids)||(a.closes-b.closes):a.closes-b.closes});
    $('asortn').textContent=P(${tqp('{0} car', '{0} cars')},L.length);
    if(!LOTS.length){add(box,el('div','note',${tq('Nothing up for auction right now. New cars come every week.')}));return}
    if(!L.length){add(box,el('div','note',${tq('No cars match these filters.')}));return}
    L.forEach(function(x){box.appendChild(arow(x))})}
  function ltags(x){var tg=el('div','tgs');add(tg,el('span','tg',x.house?${tq('Auction house')}:x.seller||''));if(x.origin==='works')add(tg,el('span','tg w',${tq('Ex-works')}));
    add(tg,el('span','tg',TN[x.tier]||x.tier||''));if(x.leading)add(tg,el('span','tg me',${tq('Your bid leads')}));if(x.mine)add(tg,el('span','tg me',${tq('Your car')}));return tg}
  function arow(x){var r=el('div','ar'+(x.leading?' lead':'')),href='#auction/'+x.id;r.style.setProperty('--t',TC[x.tier]||'#a1a1aa');
    var pw=el('div');pw.appendChild(carPic(x.car,x.name,x.tier,href));
    var info=el('div'),a=el('a','an',x.name);a.href=href;
    add(info,a,el('div','c',[x.chassis,F(${tq('{0} km')},Math.round(x.km))].filter(Boolean).join(' · ')),condLine(x.condition),ltags(x));
    var ap=el('div','ap');add(ap,el('strong',null,eur(lprice(x))),el('span',null,x.bids?P(${tqp('{0} bid', '{0} bids')},x.bids):${tq('Opening bid')}),tlEl(x.closes),wbtn(x.car));
    add(r,pw,info,ap);return r}
  function soldInto(box,car,list){box.innerHTML='';var s=(AJ.soldBy||{})[car];
    if(s)add(box,el('p','note',F(${tq('{0} sold recently: average {1}, from {2} to {3}.')},s.n,eur(s.avg),eur(s.lo),eur(s.hi))));
    if(!list||!list.length){if(!s)add(box,el('div','note',${tq('None sold yet.')}));return}
    box.appendChild(htable([${tq('Sold')},${tq('Distance')},${tq('Price')}],list.map(function(r){return [FDATE(r.at),F(${tq('{0} km')},Math.round(r.km)),eur(r.price)]})))}
  // the lots read again: the filters as they are, the open lot drawn again only if it moved (always: after a bid of mine)
  function relots(always){return api('/api/career/auctions').then(function(j){var was=JSON.stringify((LOTS||[]).filter(function(l){return l.id===LOTID})[0]||null);
      AJ=j||{};if(!LOTS)LOTS=[];LOTS.length=0;(AJ.lots||[]).forEach(function(l){LOTS.push(l)});if(AF)AF.redraw();adraw();asold();gdraw();
      if(LOTID){$('ashop').hidden=true;$('asold').hidden=true;$('asell').hidden=true;if(always||JSON.stringify(LOTS.filter(function(l){return l.id===LOTID})[0]||null)!==was)openLot(LOTID,true)}},function(){})}
  setInterval(function(){var i=$('bidn');if(document.hidden||!LOTID||$('alot').hidden||(i&&(document.activeElement===i||i.value!==i.defaultValue||i.disabled)))return;relots()},30000);
  function bidBox(x){var d=el('div','bid');
    if(!ME){add(d,el('p',null,${tq('Sign in with Steam to bid.')}),steamBtn());return d}
    if(x.mine){add(d,el('p',null,${tq("This is your car, so you can't bid on it.")}));if(!x.bids)d.appendChild(takeBack(x.id,x.name));return d}
    // (a raise of my own bid frees the one it takes the place of)
    var can=CASH==null?null:CASH+(x.leading?x.top:0);
    if(can!=null&&can<x.next){add(d,el('p',null,F(${tq('You need {0} to bid, and you have {1}.')},eur(x.next),eur(can))));return d}
    if(can!=null)add(d,el('p',null,F(${tq('You can bid up to {0}.')},eur(can))));
    var f=el('form','bf'),i=el('input'),b=el('button','btn small',x.leading?${tq('Raise bid')}:${tq('Place bid')});i.id='bidn';i.type='text';i.inputMode='numeric';i.maxLength=12;i.defaultValue=String(x.next);
    i.setAttribute('aria-label',${tq('Your bid')});b.type='submit';add(f,i,b);d.appendChild(f);
    f.onsubmit=function(e){e.preventDefault();var n=/^[\\s€.,\\d]+$/.test(i.value)?Math.round(+i.value.replace(/[^\\d]/g,'')):NaN;
      if(!(n>=x.next)){toast(F(${tq('Enter at least {0}.')},eur(x.next)));i.focus();return}
      if(!sure(b,F(${tq('Bid {0} for the {1}? Your money is locked until someone bids more. If you win, you get the car as it is.')},eur(n),x.name)))return;
      b.disabled=i.disabled=true;api('/api/career/auction/bid',{id:x.id,amount:n}).then(function(o){mine(o);shopMe(o);var l=((o.auction||{}).lots||[]).find(function(y){return y.id===x.id});
        toast(F(l&&!l.reserveMet?${tq("Your bid of {0} leads, but it's below the seller's reserve. The car isn't sold for less.")}:${tq('Your bid of {0} leads.')},eur(n)))},
        function(e){if(e.status===401)toast(${tq('Sign in with Steam to bid.')},true);else toast(e.message)}).then(function(){return relots(true)}).then(function(){b.disabled=i.disabled=false})};
    return d}
${mineJs()}${seasonJs(seasonData(rallies, sides))}  // THE GARAGE (the user, 1 Jan 2027: "There should be a garage page so u can see what cars u have and what cards u have ... then when i see
  // my cars there is a button to sell them as well"): my cars, each to race, repair and sell, and the cards in hand; the app's own calls and rules
  function sold2(pr,b,text){b.disabled=true;return pr.then(function(o){mine(o);shopMe(o);toast(text)},
      function(e){if(e.status===401)toast(${tq('Sign in with Steam to sell your cars.')},true);else toast(e.message)}).then(function(){return relots(true)}).then(function(){b.disabled=false})}
  function takeBack(id,name){var b=el('button','xb',${tq('Take it back')});b.type='button';
    b.onclick=function(){sold2(api('/api/career/auction/withdraw',{id:id}),b,F(${tq('The {0} is back in your garage.')},name))};return b}
  function opt(sel,v,t){var o=el('option',null,t);o.value=v;sel.appendChild(o)}
  function sellForm(c){var f=el('form','sf'),h=el('select'),q=el('select'),i=el('input'),l3=el('label',null,${tq('Your reserve')}),R=AJ.rules||{},E=c.estimate||{},max=(R.reserveMax||2)*E.hi;
    (R.hours||[24,48,72]).forEach(function(n){opt(h,n,P(${tqp('{0} hour', '{0} hours')},n))});h.value='48';
    opt(q,'0',${tq('No reserve')});opt(q,String(E.lo),F(${tq('Low estimate: {0}')},eur(E.lo)));opt(q,String(E.hi),F(${tq('High estimate: {0}')},eur(E.hi)));opt(q,'x',${tq('Another amount')});q.value=String(E.lo);
    i.type='text';i.inputMode='numeric';i.maxLength=12;l3.appendChild(i);l3.hidden=true;q.onchange=function(){l3.hidden=q.value!=='x';if(!l3.hidden)i.focus()};
    var go=el('button','btn small',${tq('Start auction')}),now=el('button','xb',F(${tq('Sell now: {0}')},eur(c.house))),act=el('div','act');go.type='submit';now.type='button';add(act,go,now);
    add(f,add(el('div','fld'),add(el('label',null,${tq('Duration')}),h),add(el('label',null,${tq('Reserve')}),q),l3),act,
      el('p',null,F(${tq("You can't drive it while it's up for auction. You can take it back until someone bids. {0} auctions at a time.")},R.listings||3)));
    f.onsubmit=function(e){e.preventDefault();var n=q.value!=='x'?+q.value:/^[\\s€.,\\d]+$/.test(i.value)&&/\\d/.test(i.value)?Math.round(+i.value.replace(/[^\\d]/g,'')):NaN;
      if(!(n>=0&&n<=max)){toast(F(${tq('Enter an amount up to {0}.')},eur(max)));i.focus();return}
      now.disabled=true;sold2(api('/api/career/auction/list',{id:c.id,hours:+h.value,reserve:n}),go,F(${tq('The {0} is up for auction.')},c.name)).then(function(){now.disabled=false})};
    now.onclick=function(){if(!sure(now,F(${tq("Sell the {0} for {1}? You can't undo it.")},c.name,eur(c.house))))return;
      go.disabled=true;sold2(api('/api/career/car/sell',{id:c.id}),now,F(${tq('Sold: the {0} for {1}.')},c.name,eur(c.house))).then(function(){go.disabled=false})};
    return f}
  var SRC={auction:${tq('Bought at auction')},pack:${tq('From a pack')},loan:${tq("Sponsor's loan car")},rent:${tq('Borrowed')},preseason:${tq('Lent for the Warm-Up')}};
  var HN={garage:${tq('Garage repairs')},service:${tq('Service Park')},truck:${tq('Recovery truck')},dealer:${tq('Dealer')},borrow:${tq('Historic car')},contract:${tq('Better contract')}};
  function act(path,body,b,text){b.disabled=true;return api('/api/career/car/'+path,body).then(function(o){mine(o);shopMe(o);toast(text)},
      function(e){b.disabled=false;if(e.status===401)toast(${tq('Sign in with Steam to see your cars and cards.')},true);else toast(e.message)})}
  function gbtn(text,on,fn){var b=el('button','xb'+(on?' on':''),text);b.type='button';b.onclick=function(){fn(b)};return b}
  function gopen(c,k){GO=GO&&GO.id===c.id&&GO.k===k?null:{id:c.id,k:k};gdraw();var n=$('gc'+c.id),b=n&&n.querySelector('.gac .on');if(b)b.focus()}
  // each worn part with what it costs to mend (less my cards), and all of them
  function fixForm(c,cash){var d=el('div','sf'),q=c.repair,low=(q.lines||[]).slice().sort(function(a,b){return a.life-b.life});
    low.forEach(function(x){var r=el('div','pt'),v=el('b',null,Math.round(x.life)+' %'),b=gbtn(eur(x.pay),false,function(b){act('repair',{id:c.id,parts:[x.part]},b,F(${tq('Repaired: {0}.')},partName(x.part)))});
      v.style.color=ccol(x.life);b.disabled=x.pay>cash;b.setAttribute('aria-label',F(${tq('Repair {0} for {1}')},partName(x.part),eur(x.pay)));add(r,el('span',null,partName(x.part)),v,b);d.appendChild(r)});
    if(low.length>1){var a=el('div','act'),all=el('button','btn small',F(${tq('Repair all: {0}')},eur(q.pay)));all.type='button';all.disabled=q.pay>cash;all.onclick=function(){act('repair',{id:c.id},all,F(${tq('The {0} is good as new.')},c.name))};a.appendChild(all);d.appendChild(a)}
    if(q.pay<q.total)add(d,el('p',null,F(${tq('Your cards save you {0}.')},eur(q.total-q.pay))));
    add(d,el('p',null,q.pay>cash?F(${tq('You have {0}.')},eur(cash)):${tq("You can also repair at the Service Park. Until then the damage stays.")}));return d}
  function gcar(c,m){var tier=(DCM[c.car]||{}).tier||m.tier,d=el('div','gc'+(c.active?' race':'')),g=el('div','gb'),tg=el('div','tgs'),own=!!c.estimate,worn=(c.repair.lines||[]).length,open=GO&&GO.id===c.id?GO.k:null;
    d.id='gc'+c.id;d.style.setProperty('--t',TC[tier]||'#a1a1aa');d.appendChild(carPic(c.car,c.name,tier));
    add(g,el('div','nm',c.name),el('div','c',[c.cls,c.chassis].filter(Boolean).join(' · ')));
    if(c.active)add(tg,el('span','tg me',${tq('Your race car')}));if(c.listed)add(tg,el('span','tg w',${tq('Up for auction')}));if(SRC[c.source])add(tg,el('span','tg',SRC[c.source]));
    if(c.offWeek)add(tg,el('span','tg',${tq('Off weeks')}));else if(!c.fits&&own)add(tg,el('span','tg',${tq('Collection')}));add(g,tg);
    var st=el('div','gst'),a=Math.round(condAvg(c.condition)),S=c.story||{};function cell(k,v,col){var x=el('div'),b=el('b',null,v);if(col)b.style.color=col;add(x,el('i',null,k),b);st.appendChild(x)}
    cell(${tq('Condition')},a+' %',ccol(a));cell(${tq('Value')},own?eur(c.value):'–');cell(${tq('Rating')},String(c.rating));
    cell(${tq('Rallies')},String(c.rounds||0));cell(${tq('Distance')},F(${tq('{0} km')},Math.round(c.km)));cell(${tq('Wins')},String(S.wins||0));g.appendChild(st);
    var lot=c.listed&&(AJ.mine||[]).filter(function(x){return x.carId===c.id})[0],ac=el('div','gac');
    if(lot){var ln=el('div','ln2'),la=el('a',null,eur(lprice(lot))+' · '+P(${tqp('{0} bid', '{0} bids')},lot.bids));la.href='#auction/'+lot.id;add(ln,la,' · ',tlEl(lot.closes));g.appendChild(ln)}
    if(c.listed){if(!lot||!lot.bids)ac.appendChild(takeBack(c.listed,c.name))}
    else if(c.source!=='preseason'){
      if(c.fits&&!c.active)ac.appendChild(gbtn(${tq('Race this car')},false,function(b){act('select',{id:c.id},b,F(${tq('You race the {0} now.')},c.name))}));
      if(worn)ac.appendChild(gbtn(F(${tq('Repair: {0}')},eur(c.repair.pay)),open==='fix',function(){gopen(c,'fix')}));
      if(own)ac.appendChild(gbtn(${tq('Sell')},open==='sell',function(){gopen(c,'sell')}));
      if(c.source==='rent')ac.appendChild(gbtn(c.repair.pay?F(${tq('Return: repairs {0}')},eur(c.repair.pay)):${tq('Return')},false,function(b){act('return',{id:c.id},b,F(${tq('You returned the {0}.')},c.name))}))}
    if(ac.childNodes.length)g.appendChild(ac);if(open==='fix'&&worn)g.appendChild(fixForm(c,m.spendable));if(open==='sell'&&own)g.appendChild(sellForm(c));
    d.appendChild(g);return d}
  function hcard(p){var w0=cardWords(p),big=w0[0],what=w0[1];
    var d=el('div','hc'),cd=el('div','cd'),i=el('img'),w=el('div');cd.style.backgroundImage='url('+PA+'/card-'+p.grade+'.png)';i.src=PA+'/icon-'+p.kind+'.png';i.alt='';i.loading='lazy';cd.appendChild(i);
    add(w,el('div','nm',HN[p.kind]||p.kind),el('strong',p.grade,big),el('p',null,what));add(d,cd,w);return d}
  function gdraw(){var box=$('gar');$('asell').hidden=!ME_O||!!LOTID;
    if(!ON||!ME||!ME_O){if(!READY)return;box.innerHTML='';var s=el('section','sec'),bx=el('div','box');add(s,el('h2',null,${tq('Garage')}),bx);
      if(!ON)add(bx,el('p',null,${tq('CAREER opens soon.')}));else if(!ME)add(bx,el('p',null,${tq('Sign in with Steam to see your cars and cards.')}),steamBtn());else add(bx,el('p',null,${tq('Open CAREER in the game\'s menu to see it.')}));
      box.appendChild(s);return}
    if(box.contains(document.activeElement)&&/^(INPUT|SELECT)$/.test(document.activeElement.tagName)&&GO)return;   // (a reserve being typed: not drawn over)
    var m=ME_O.me,C=(ME_O.cars||[]).slice().sort(function(a,b){return (b.active-a.active)||((b.fits?1:0)-(a.fits?1:0))||((b.offWeek?1:0)-(a.offWeek?1:0))||b.rating-a.rating}),K=(ME_O.store||{}).perks||[];
    box.innerHTML='';var s1=el('section','sec'),h1=el('div','ghd');add(h1,el('h2',null,${tq('Your cars')}));if(K.length){var jc=el('a','xb',P(${tqp('{0} card', '{0} cards')},K.length)+' ↓');jc.href='#garage';jc.onclick=function(e){e.preventDefault();$('hand').scrollIntoView({behavior:'smooth'})};h1.appendChild(jc)}s1.appendChild(h1);
    if(!C.some(function(c){return c.active})){var nc=el('div','box');nc.style.marginBottom='14px';
      if(m.loan){add(nc,el('p',null,F(${tq('No car? Your sponsor lends you a {0} until you buy one or the season ends.')},carNm(m.loan))));var lb=el('button','btn small gbtn',${tq('Take the loan car')});lb.type='button';lb.onclick=function(){act('loan',{},lb,F(${tq('You race the {0} now.')},carNm(m.loan)))};nc.appendChild(lb)}
      else{add(nc,el('p',null,C.some(function(c){return c.fits&&!c.listed})?${tq('Pick the car you want to race.')}:C.length?F(${tq('None of your cars can race in the {0}. Get one from the dealer or the auction house.')},m.champName):${tq('No car yet. Get one from the dealer or the auction house.')}));[['#dealer',${tq('Dealer')}],['#auction',${tq('Auction house')}]].forEach(function(x){var ab=el('a','btn small gbtn',x[1]);ab.href=x[0];add(nc,ab,' ')})}
      s1.appendChild(nc)}
    if(C.length){var gr=el('div','gg');C.forEach(function(c){gr.appendChild(gcar(c,m))});s1.appendChild(gr)}box.appendChild(s1);
    var s2=el('section','sec');s2.id='hand';var h2=el('div','ghd'),pk=el('a','btn small',${tq('Packs')});pk.href='#packs';add(h2,el('h2',null,${tq('Your cards')}));s2.appendChild(h2);
    if(K.length){var hd=el('div','hand');K.forEach(function(p){hd.appendChild(hcard(p))});add(s2,hd,el('p','note',${tq('Cards are used automatically.')}))}
    else{var e=el('div','box');pk.classList.add('gbtn');add(e,el('p',null,${tq('No cards yet. You get them from packs.')}),pk);s2.appendChild(e)}
    box.appendChild(s2)}
  function closeLot(){LOTID=null;$('alot').hidden=true;$('alot').innerHTML='';$('ashop').hidden=false;$('asold').hidden=false;$('asell').hidden=!ME_O}
  function openLot(id,stay){LOTID=id;var x=(LOTS||[]).filter(function(l){return l.id===id})[0],v=$('alot');$('ashop').hidden=true;$('asold').hidden=true;$('asell').hidden=true;v.hidden=false;v.innerHTML='';
    if(!x){add(v,backA('#auction',${tq('All cars')}),el('div','note',${tq('This auction has ended.')}));if(!stay)toTop();return}
    v.style.setProperty('--t',TC[x.tier]||'#a1a1aa');var P=el('div','lvp'),L=el('div','lvd'),R=el('div','lvr'),st=x.story||{},kv=el('table','kv');
    P.appendChild(carPic(x.car,x.name,x.tier));add(L,el('h4',null,${tq('Condition, part by part')}),bars(x.condition,true));
    kvRow(kv,${tq('Chassis')},x.chassis||'–');kvRow(kv,${tq('Distance')},F(${tq('{0} km')},Math.round(x.km)));kvRow(kv,${tq('Rallies')},String(x.rounds||0));
    kvRow(kv,${tq('Results')},F(${tq('Starts {0} · wins {1} · podiums {2}')},st.starts||0,st.wins||0,st.podiums||0));
    if(x.tale)kvRow(kv,${tq('Story')},TALE[x.tale]||x.tale);kvRow(kv,${tq('Seller')},x.house?${tq('Auction house')}:x.seller||'');
    if(x.champs&&x.champs.length)kvRow(kv,${tq('Races in')},x.champs.map(function(k){return CHN[k]||k}).join(', '));add(L,el('h4',null,${tq('About this car')}),kv);
    add(R,el('h3',null,x.name),el('div','c',[x.make,x.cls,TN[x.tier]].filter(Boolean).join(' · ')),ltags(x));
    var b=el('div','buy');add(b,el('div','k',x.top?${tq('Current bid')}:${tq('Opening bid')}),el('strong',null,eur(lprice(x))));
    function ln(k,val){var d=el('div','ln');add(d,el('span',null,k),add(el('b'),val));b.appendChild(d)}
    ln(${tq('Time left')},tlEl(x.closes));ln(${tq('Ends')},FDATETIME(x.closes));ln(${tq('Bids')},String(x.bids||0));ln(${tq('Next bid')},eur(x.next));
    ln(${tq('Estimate')},eur(x.lo)+' – '+eur(x.hi));if(x.top!=null)ln(${tq('Reserve')},x.reserveMet?${tq('met')}:${tq('not met yet')});ln(${tq('Repairs to new')},eur(x.bill));
    add(b,bidBox(x),wbtn(x.car));R.appendChild(b);
    var bh=el('div'),sd=el('div');add(R,el('h4',null,${tq('Bid history')}),bh,el('h4',null,F(${tq('Recently sold: {0}')},x.name)),sd);add(bh,el('div','note',${tq('Loading…')}));
    add(v,backA('#auction',${tq('All cars')}),add(el('div','lv'),P,R,L));if(!stay)toTop();
    api('/api/career/lot?id='+x.id).then(function(d){bh.innerHTML='';var B=d.bids||[];
      if(!B.length)add(bh,el('div','note',${tq('No bids yet.')}));
      else bh.appendChild(htable([${tq('Bidder')},${tq('Bid')},${tq('When')}],B.map(function(r){return [r.me?${tq('You')}:r.who||'',eur(r.amount),FDATETIME(r.at)]})));
      soldInto(sd,x.car,d.sold)},function(e){bh.innerHTML='';add(bh,el('div','note',e.message));soldInto(sd,x.car,[])})}
  function asold(){var box=$('asold');box.innerHTML='';var R=AJ.recent||[],S=AJ.soldBy||{},b1=el('div','box last'),b2=el('div','box');
    add(b1,el('h4',null,${tq('Recently sold')}));
    if(!R.length)add(b1,el('div','note',${tq('Nothing sold yet.')}));
    else b1.appendChild(htable([${tq('Car')},${tq('Price')},${tq('Estimate')},${tq('Sold')}],R.map(function(r){return [add(el('span'),r.name||carNm(r.car),r.chassis?add(el('div','note'),r.chassis):null),eur(r.price),eur(r.lo)+' – '+eur(r.hi),FDATE(r.at)]})));
    add(b2,el('h4',null,${tq('Prices by model')}));var ks=Object.keys(S).sort(function(a,b){return S[b].n-S[a].n});
    if(!ks.length)add(b2,el('div','note',${tq('Nothing sold yet.')}));
    else b2.appendChild(htable([${tq('Car')},${tq('Sold')},${tq('Average')},${tq('Range')}],ks.map(function(k){var s=S[k];return [carNm(k),String(s.n),eur(s.avg),eur(s.lo)+' – '+eur(s.hi)]})));
    add(box,b1,b2)}
  $('asort').onchange=function(){ASORT=this.value;adraw()};

  // THE DEALER (the cards are the page's own; this filters, sorts and adds the driver's stock and price)
  function dof(c,k){return k==='price'?pbIdx(c.price):c[k]}
  function ddraw(){var g=$('dgrid'),cards={},s=DSORT,ti=function(c){return TORD.indexOf(c.tier)};[].forEach.call(g.children,function(n){cards[n.getAttribute('data-car')]=n});
    var L=DC.filter(DF.ok);L.sort(function(a,b){return s==='plo'?a.price-b.price:s==='phi'?b.price-a.price:s==='rating'?b.rating-a.rating:(ti(a)-ti(b))||(a.price-b.price)});
    DC.forEach(function(c){if(cards[c.car])cards[c.car].hidden=true});L.forEach(function(c){var n=cards[c.car];if(n){n.hidden=false;g.appendChild(n)}});
    $('dsortn').textContent=L.length?P(${tqp('{0} car', '{0} cars')},L.length):${tq('No cars match these filters.')}}
  // what is left of this season's run (signed in: /api/career's dealer), else how many a season
  function stkOf(c){var s=STOCK&&STOCK[c.car];if(!s)return [F(${tq('{0} new cars a season')},c.run),'ok'];
    var low=Math.max(2,Math.ceil((s.run||c.run)*0.1));if(s.left<=0)return [${tq('Sold out this season')},'out'];
    return s.left<=low?[F(${tq('Only {0} left this season')},s.left),'']:[F(${tq('{0} of {1} left this season')},s.left,s.run||c.run),'ok']}
  function dstock(){DC.forEach(function(c){var x=stkOf(c);[].forEach.call(document.querySelectorAll('[data-stk="'+c.car+'"]'),function(e){e.textContent=x[0];e.className='stk'+(x[1]?' '+x[1]:'')});
    var s=STOCK&&STOCK[c.car];[].forEach.call(document.querySelectorAll('[data-car="'+c.car+'"] .pp'),function(e){e.innerHTML='';add(e,eur(c.price));if(s&&s.pay!=null&&s.pay<c.price)add(e,el('small',null,F(${tq('you pay {0}')},eur(s.pay))))})})}
  function miniCard(c){var d=el('div','pc'),pb=el('div','pb'),a=el('a','pn',c.name);d.setAttribute('data-car',c.car);d.style.setProperty('--t',TC[c.tier]);a.href='#dealer/'+c.car;
    d.appendChild(carPic(c.car,c.name,c.tier,'#dealer/'+c.car));add(pb,a,el('div','c',c.cls+' · '+TN[c.tier]),el('div','pp',eur(c.price)));d.appendChild(pb);return d}
  function closeCar(){$('dview').hidden=true;$('dview').innerHTML='';$('dshop').hidden=false;cmpbar()}
  function openCar(id){var c=DCM[id],v=$('dview'),P=el('div','lvp'),L=el('div','lvd'),R=el('div','lvr'),kv=el('table','kv');$('dshop').hidden=true;$('cmpbar').hidden=true;v.hidden=false;v.innerHTML='';
    v.style.setProperty('--t',TC[c.tier]);P.appendChild(carPic(c.car,c.name,c.tier));
    kvRow(kv,${tq('Class')},c.cls);kvRow(kv,${tq('Tier')},TN[c.tier]);kvRow(kv,${tq('Rating')},String(c.rating));kvRow(kv,${tq('Make')},c.make);
    kvRow(kv,${tq('Championship')},c.champs.join(', ')||${tq('None: a historic car')});
    if(c.historic)kvRow(kv,${tq('Off weeks')},${tq('Can be picked for any tier\'s side events')});
    kvRow(kv,${tq('New cars a season')},String(c.run));add(L,el('h4',null,${tq('About this car')}),kv);
    add(R,el('h3',null,c.name),el('div','c',c.make+' · '+c.cls+' · '+TN[c.tier]));
    var b=el('div','buy'),sk=el('div','stk'),cm=el('button','xb',CMP.indexOf(c.car)<0?${tq('Add to compare')}:${tq('Remove from compare')});sk.setAttribute('data-stk',c.car);
    var pp=el('div','pp');b.setAttribute('data-car',c.car);pp.style.fontSize='46px';
    add(b,el('div','k',${tq('New, from the dealer')}),pp,sk);var by=el('div','buyb');by.setAttribute('data-buy',c.car);b.appendChild(by);
    cm.type='button';cm.style.marginLeft='8px';cm.onclick=function(){cmpSet(c.car,CMP.indexOf(c.car)<0);cm.textContent=CMP.indexOf(c.car)<0?${tq('Add to compare')}:${tq('Remove from compare')}};
    add(b,wbtn(c.car),cm);R.appendChild(b);
    var same=DC.filter(function(x){return x.car!==c.car&&x.cls===c.cls});if(!same.length)same=DC.filter(function(x){return x.car!==c.car&&x.tier===c.tier});
    var rel=el('div','rel');same.forEach(function(x){rel.appendChild(miniCard(x))});
    add(v,backA('#dealer',${tq('All cars')}),add(el('div','lv'),P,R,L));if(same.length)add(v,el('h4',null,same[0].cls===c.cls?${tq('Others in this class')}:${tq('Others in this tier')}),rel);
    dstock();buys();toTop()}
  function cmpSet(car,on){var i=CMP.indexOf(car);if(on&&i<0){if(CMP.length>=3){toast(${tq('Compare up to 3 cars.')});return}CMP.push(car)}if(!on&&i>=0)CMP.splice(i,1);
    [].forEach.call(document.querySelectorAll('[data-cmp]'),function(x){x.checked=CMP.indexOf(x.getAttribute('data-cmp'))>=0});cmpbar()}
  function cmpbar(){var b=$('cmpbar');b.innerHTML='';b.hidden=!CMP.length||!$('dview').hidden;if(b.hidden)return;
    var go=el('a','xb',${tq('Compare')}),cl=el('button','xb g',${tq('Clear')});go.href='#dealer/compare';cl.type='button';cl.onclick=function(){CMP=[];cmpSet('',false)};
    if(CMP.length<2){go.removeAttribute('href');go.style.opacity='.5'}add(b,el('span',null,F(${tq('{0} of 3 cars to compare')},CMP.length)),go,cl)}
  function openCmp(){if(CMP.length<2){closeCar();return}var v=$('dview'),C=CMP.map(function(k){return DCM[k]});$('dshop').hidden=true;$('cmpbar').hidden=true;v.hidden=false;v.innerHTML='';
    var tb=el('table','mt cmp'),h=el('tr');h.appendChild(el('th'));C.forEach(function(c){var td=el('td'),a=el('a',null,c.name);a.href='#dealer/'+c.car;td.appendChild(carPic(c.car,c.name,c.tier,'#dealer/'+c.car));add(td,add(el('b'),a));h.appendChild(td)});tb.appendChild(h);
    function row(k,f){var tr=el('tr');tr.appendChild(el('th',null,k));C.forEach(function(c){tr.appendChild(add(el('td'),f(c)))});tb.appendChild(tr)}
    row(${tq('Price')},function(c){var s=STOCK&&STOCK[c.car];return eur(c.price)+(s&&s.pay!=null&&s.pay<c.price?' ('+F(${tq('you pay {0}')},eur(s.pay))+')':'')});
    row(${tq('Rating')},function(c){return String(c.rating)});row(${tq('Class')},function(c){return c.cls});row(${tq('Tier')},function(c){return TN[c.tier]});row(${tq('Make')},function(c){return c.make});
    row(${tq('Championship')},function(c){return c.champs.join(', ')||(c.historic?c.historic.name:'–')});row(${tq('Stock')},function(c){return stkOf(c)[0]});
    row('',function(c){return wbtn(c.car)});
    add(v,backA('#dealer',${tq('All cars')}),el('h3',null,${tq('Compare')}),add(el('div','mtw'),tb));v.querySelector('h3').style.cssText="font:700 34px/1 'Barlow Condensed',sans-serif;text-transform:uppercase;margin:0 0 10px";toTop()}
  document.addEventListener('change',function(e){var x=e.target;if(x.getAttribute&&x.getAttribute('data-cmp')!=null)cmpSet(x.getAttribute('data-cmp'),x.checked)});
  DF=facets($('dfl'),[{k:'tier',h:${tq('Tier')},opts:TORD.map(function(x){return [x,TN[x]]})},
    {k:'cls',h:${tq('Class')},opts:DC.map(function(c){return c.cls}).filter(function(x,i,a){return a.indexOf(x)===i}).map(function(x){return [x,x]})},
    {k:'make',h:${tq('Make')},opts:DC.map(function(c){return c.make}).filter(function(x,i,a){return a.indexOf(x)===i}).sort().map(function(x){return [x,x]})},
    {k:'price',h:${tq('Price')},opts:PBL.map(function(l,i){return [String(i),l]})}],DC,dof,ddraw);
  $('dsort').onchange=function(){DSORT=this.value;ddraw()};ddraw();dstock();wsync();
  // the views by address: #auction/<lot>, #dealer/<car>, #dealer/compare
  window.SUBR=function(k,r){if(k==='auction'&&LOTS){if(+r)openLot(+r);else closeLot()}
    if(k==='about'&&r&&$('s-'+r)){if(r==='past')showPast(true);$('s-'+r).scrollIntoView()}
    if(k==='sponsor'&&r==='interview'&&ME_O)$('myint').scrollIntoView();
    if(k==='dealer'){if(r==='compare')openCmp();else if(DCM[r])openCar(r);else closeCar()}};
  // signed in: the watched models, this season's stock and the driver's own prices (/api/career)
  function shopMe(o){if(o&&o.started){ME_O=o;if(GO&&!(o.cars||[]).some(function(c){return c.id===GO.id&&!c.listed&&(GO.k!=='fix'||(c.repair.lines||[]).length)}))GO=null}gdraw();mdraw();if(o&&o.watch&&o.watch.cars)setW(o.watch.cars);if(o&&o.dealer&&o.dealer.new){STOCK={};o.dealer.new.forEach(function(x){STOCK[x.car]=x});dstock();buys()}}
  function route(){var h=location.hash.slice(1),k=h.split('/')[0];window.SUBR(k,decodeURIComponent(h.slice(k.length+1)))}
  route();
  account().then(function(){return ON?api('/api/career'):null}).then(function(o){READY=true;mine(o);past(o);shopMe(o)},function(){READY=true;mine(null);gdraw();mdraw()})
    .then(function(){SEL=SEL||'rookie-m';chips();table();lots();if(ON)quotes()});
  `, env);
}
