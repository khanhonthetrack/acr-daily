// /licences (/career/licences goes there): LICENCES on the website, a page of its own (src/licences.js): the five licences, Rookie to
// World, each test with what it teaches, its stage, car and conditions, its medal times, my best, and its board. Driven
// in the app (the game's CAREER tab): the stage is made on the driver's PC. Linked from the header's Competitions
// (src/header.js); docs/career.md.
//
// The look (the user, 7 Dec 2026: "take inspiration from trackmania menu ... black white"; "put some effort in
// presentation ... some shots of the stages for each challenge ... the licence banner is a bit too basic"):
//   - the banner: the selected licence as a licence card (its emblem, its class, the holder, a medal for each of its
//     tests, EARNED stamped on it once it is), over the REMIX banner's in-game shots and the World final's road;
//   - the licences as blocks with their emblems (a shield, one chevron per tier: src/licencemap.js emblemSvg);
//   - the tests as tiles, each with its own road drawn faintly behind its number, a column per country;
//   - the test picked: an in-game shot of its country (src/licenceshots.js), its road as a map (src/licencemap.js:
//     the section, the run-up and run-out, the start, the finish, each corner's call, the crests), then OBJECTIVE /
//     LEADERBOARD.

import { shell } from './leaguepages.js';
import { t, tq } from './i18n.js';
import { planOf, lineOf, fit, mapSvg, emblemSvg } from './licencemap.js';

// (the map's drawing, for the page's own script: the same functions, as their source)
const MAP_JS = `var SEVERITY_RADIUS={1:[14,25],2:[25,40],3:[40,60],4:[60,100],5:[100,160],6:[160,280]},DS=2;
var r1=function(v){return Math.round(v*10)/10},pathOf=function(pts){return 'M'+pts.map(function(p){return r1(p[0])+' '+r1(p[1])}).join('L')};
${planOf.toString()}
${lineOf.toString()}
${fit.toString()}
${mapSvg.toString()}
${emblemSvg.toString()}`;

const CSS = `<style>
.car{max-width:1200px}
.csub{display:flex;gap:0;border:1px solid #2b2b31;width:max-content;margin:0 0 14px}
.csub a{padding:9px 18px;font:700 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.18em;text-transform:uppercase;color:#a1a1aa;text-decoration:none;border-right:1px solid #2b2b31}
.csub a:last-child{border-right:0}.csub a.on{background:#f4f4f5;color:#000}.csub a:hover:not(.on){background:#1c1c21;color:#f4f4f5}
.lhero{position:relative;overflow:hidden;border:1px solid #2b2b31;background:#000;min-height:330px;display:grid;grid-template-columns:1fr 440px;gap:24px;
  padding:30px 30px 26px}
@media(max-width:900px){.lhero{grid-template-columns:1fr}}
.lhero .bg{position:absolute;inset:0;background:linear-gradient(90deg,#000 0%,rgba(0,0,0,.92) 38%,rgba(0,0,0,.55) 70%,rgba(0,0,0,.75) 100%),
  url(/remix/banner.webp) right bottom/auto 125% no-repeat #000}
.lhero .road{position:absolute;right:-40px;bottom:-30px;width:760px;height:330px;opacity:.22;pointer-events:none}
.lhero .txt,.lhero .cardw{position:relative}
.lhero .kick{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.24em;color:#FF4655;text-transform:uppercase}
.lhero h1{margin:8px 0 0;font:700 84px/.9 'Barlow Condensed',sans-serif;letter-spacing:.01em;text-transform:uppercase}
.lsoon{border:1px solid #2b2b31;background:#000;padding:28px 30px;font:700 22px/1.2 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:#a1a1aa}
.lhero h1 i.beta{display:inline-block;vertical-align:middle;margin-left:16px;padding:5px 10px 4px;background:#fff;color:#000;font:700 18px/1 'Barlow Condensed',sans-serif;letter-spacing:.2em;font-style:normal}
.lhero h1 span{display:block;font-size:22px;letter-spacing:.32em;color:#a1a1aa;margin-top:10px;font-weight:600}
.lhero p{max-width:560px;color:#d4d4d8;font-size:16px;line-height:1.55;margin:16px 0 0}
.lhero .cite{margin-top:16px;font-size:12px;color:#85858e}.lhero .cite a{color:#a1a1aa}
.steps{display:flex;gap:0;margin-top:20px;border:1px solid #2b2b31;width:max-content;max-width:100%;flex-wrap:wrap}
.steps div{padding:8px 14px;border-right:1px solid #2b2b31;font:600 13px/1.2 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:#a1a1aa;background:rgba(0,0,0,.6)}
.steps div:last-child{border-right:0}.steps b{color:#f4f4f5;margin-right:6px}
/* the licence card */
.lcard{position:relative;width:100%;max-width:440px;aspect-ratio:1.586;border-radius:14px;overflow:hidden;color:#000;
  background:linear-gradient(135deg,#fafafa 0%,#e4e4e7 55%,#d4d4d8 100%);box-shadow:0 24px 60px rgba(0,0,0,.6),0 0 0 1px rgba(255,255,255,.15) inset;
  transform:rotate(-2deg);margin:8px auto 0}
.lcard:before{content:'';position:absolute;inset:0;opacity:.5;
  background:repeating-radial-gradient(circle at 115% 120%,transparent 0 9px,rgba(0,0,0,.05) 9px 10px),
  repeating-linear-gradient(115deg,transparent 0 14px,rgba(0,0,0,.035) 14px 15px)}
.lcard .holo{position:absolute;right:-30px;top:-30px;width:170px;height:170px;border-radius:50%;opacity:.5;
  background:conic-gradient(from 30deg,#ff4655,#ffd60a,#30d158,#5ba8ff,#bf5af2,#ff4655);filter:blur(18px)}
.lcard .band{position:absolute;left:0;right:0;top:0;height:44px;background:#000;color:#f4f4f5;display:flex;align-items:center;justify-content:space-between;padding:0 18px;
  font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.22em;text-transform:uppercase}
.lcard .band i{font-style:normal;color:#FF4655}
.lcard .em{position:absolute;left:18px;top:62px}
.lcard .cls{position:absolute;left:104px;top:58px;right:16px}
.lcard .cls small{display:block;font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.2em;color:#52525b;text-transform:uppercase}
.lcard .cls b{display:block;font:700 46px/1 'Barlow Condensed',sans-serif;text-transform:uppercase;letter-spacing:.01em;margin-top:4px}
.lcard .who{position:absolute;left:104px;top:132px;right:16px;font:600 12px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.16em;color:#52525b;text-transform:uppercase}
.lcard .who b{display:block;color:#000;font-size:19px;letter-spacing:.04em;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lcard .row{position:absolute;left:18px;right:18px;bottom:16px;display:flex;gap:4px}
.lcard .row i{flex:1;height:12px;background:rgba(0,0,0,.08);border:1px solid rgba(0,0,0,.25)}
.lcard .row i.bronze{background:#C8814A;border-color:#8a5530}.lcard .row i.silver{background:#b9bec6;border-color:#80858c}.lcard .row i.gold{background:#FFD60A;border-color:#b39500}
.lcard .no{position:absolute;left:18px;bottom:36px;font:600 11px/1 ui-monospace,monospace;color:#52525b;letter-spacing:.08em}
.lcard .stamp{position:absolute;right:20px;bottom:44px;transform:rotate(-12deg);border:3px solid #1E7A36;color:#1E7A36;padding:4px 10px;
  font:700 22px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;opacity:.85}
.lcard .stamp.lock{border-color:#71717a;color:#71717a}.lcard .stamp.gold{border-color:#8A6D00;color:#8A6D00}.lcard .stamp.prog{border-color:#000;color:#000}
.lcard.locked{filter:grayscale(1) brightness(.7)}
/* the licences */
.lics{display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin:18px 0 6px}
@media(max-width:820px){.lics{grid-template-columns:repeat(2,1fr)}}
.lic{background:#000;border:1px solid #2b2b31;color:#f4f4f5;padding:12px 14px;cursor:pointer;text-align:left;display:grid;
  grid-template-columns:auto 1fr;gap:0 12px;align-items:center;font:inherit;position:relative}
.lic:hover{background:#1c1c21}.lic.on{background:#f4f4f5;color:#000;border-color:#f4f4f5}
.lic .e{grid-row:span 2;display:flex}
.lic span{font:700 21px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;text-transform:uppercase}
.lic i{font:600 13px/1.2 'Barlow Condensed',sans-serif;font-style:normal;letter-spacing:.1em;text-transform:uppercase;color:#85858e}
.lic.on i{color:#52525b}.lic .bar{grid-column:1/-1;height:4px;margin-top:10px;background:#2b2b31}.lic.on .bar{background:#d4d4d8}
.lic .bar u{display:block;height:4px;background:#FFD60A}.lic.earned .bar u{background:#30d158}
.labout{color:var(--fg2);line-height:1.5;margin:12px 0 4px;max-width:820px}
.lprog{font:600 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#85858e;margin:14px 0 10px}
.lwrap{display:grid;grid-template-columns:auto 1fr;gap:22px;align-items:start}
@media(max-width:1000px){.lwrap{grid-template-columns:1fr}}
.grid{display:grid;grid-template-columns:repeat(5,116px);gap:8px}
@media(max-width:620px){.grid{grid-template-columns:repeat(3,1fr)}}
.grid h4{margin:0 0 2px;font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.06em;white-space:nowrap;overflow:hidden;text-transform:uppercase;color:#d4d4d8}
.gcol{display:flex;flex-direction:column;gap:8px}
.tile{position:relative;overflow:hidden;background:#000;border:1px solid #2b2b31;color:#f4f4f5;height:112px;padding:8px 10px;cursor:pointer;display:flex;flex-direction:column;text-align:left;font:inherit}
.tile .ln{position:absolute;inset:6px;opacity:.16;pointer-events:none}.tile .ln svg{width:100%;height:100%}
.tile>*:not(.ln){position:relative}
.tile:hover{background:#1c1c21}.tile:hover .ln{opacity:.3}.tile.on{background:#f4f4f5;color:#000;border-color:#f4f4f5}.tile.on .ln{opacity:.14}
.tile b{font:700 36px/1 'Barlow Condensed',sans-serif}.tile span{font:600 12px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.04em;
  text-transform:uppercase;color:#a1a1aa;margin-top:2px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.tile.on span{color:#3f3f46}
.slots{display:flex;gap:4px;margin-top:auto}.slots i{width:16px;height:7px;border:1px solid #3a3a44;background:#000}
.tile.on .slots i{background:#fff;border-color:#a1a1aa}
.slots i.bronze,.tile.on .slots i.bronze{background:#C8814A;border-color:#C8814A}.slots i.silver,.tile.on .slots i.silver{background:#C9CED6;border-color:#C9CED6}
.slots i.gold,.tile.on .slots i.gold{background:#FFD60A;border-color:#FFD60A}
/* the test picked */
.sheet{border:1px solid #2b2b31;background:#000}
.sheet .top{display:grid;grid-template-columns:150px 1fr;min-height:200px;border-bottom:1px solid #2b2b31;margin:0;padding:0;border-top:0}
.sheet .shot{background:#111 center/cover no-repeat;position:relative}
.sheet .shot:after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,transparent 60%,#000)}
.sheet .shot em{position:absolute;left:10px;bottom:10px;font:700 12px/1 'Barlow Condensed',sans-serif;font-style:normal;letter-spacing:.16em;color:#fff;
  text-transform:uppercase;text-shadow:0 1px 3px #000;z-index:1}
.sheet .hd{padding:18px 20px 14px;display:flex;flex-direction:column}
.sheet .no{display:inline-block;background:#f4f4f5;color:#000;font:700 26px/1 'Barlow Condensed',sans-serif;padding:4px 10px;margin-right:12px}
.sheet .fo{font:600 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#d4d4d8}
.sheet h2{margin:12px 0 0;font:700 42px/1 'Barlow Condensed',sans-serif;text-transform:uppercase}
.brk{background:#E30613;color:#fff;padding:9px 20px;font:700 14px/1.2 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;display:flex;gap:16px;flex-wrap:wrap}
.tile .bk{position:absolute;right:8px;top:8px;background:#E30613;color:#fff;padding:3px 6px;font:700 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;z-index:1}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:auto;padding-top:14px}
.chips span{border:1px solid #2b2b31;padding:5px 8px;font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:#d4d4d8}
.map{position:relative;height:210px;border-bottom:1px solid #2b2b31;background:
  linear-gradient(rgba(255,255,255,.035) 1px,transparent 1px) 0 0/24px 24px,linear-gradient(90deg,rgba(255,255,255,.035) 1px,transparent 1px) 0 0/24px 24px,#050506}
.map .leg{position:absolute;left:12px;bottom:10px;display:flex;gap:12px;font:600 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;color:#85858e}
.map .leg i{display:inline-block;width:14px;height:3px;background:#f4f4f5;vertical-align:middle;margin-right:5px}.map .leg i.d{background:repeating-linear-gradient(90deg,#85858e 0 3px,transparent 3px 6px)}
.map .len{position:absolute;right:12px;top:10px;font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;color:#d4d4d8;text-transform:uppercase}
.sheet .in{padding:16px 20px 18px}.sheet .k{font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#85858e}
.sheet .ob{font-weight:600;font-size:18px;margin:2px 0 8px}.sheet .le{color:var(--fg2);line-height:1.55;margin:0 0 12px}
.nt{font:600 13px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.06em;color:#85858e;margin-bottom:12px}
.tgts{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}@media(max-width:620px){.tgts{grid-template-columns:1fr 1fr}}
.tgt{border:1px solid #2b2b31;padding:8px 12px}.tgt .t{font:700 26px/1.1 'Barlow Condensed',sans-serif}
.tgt .k:before{content:'';display:inline-block;width:10px;height:10px;margin-right:6px;background:var(--m)}
.tgt.got{border:2px solid var(--m)}.tgt.me{background:#f4f4f5;color:#000}.tgt.me .k{color:#52525b}.tgt.me .k:before{display:none}
.stabs{display:grid;grid-template-columns:1fr 1fr;border-bottom:1px solid #2b2b31}
.stabs button{background:#000;color:#85858e;border:0;border-right:1px solid #2b2b31;padding:12px 10px;cursor:pointer;
  font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;text-transform:uppercase}
.stabs button:last-child{border-right:0}.stabs button:hover{color:#f4f4f5}.stabs button.on{background:#f4f4f5;color:#000}
.medal{display:inline-block;min-width:60px;text-align:center;padding:3px 6px;font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;
  text-transform:uppercase;border:1px solid var(--line2);color:var(--fg2)}
.medal.gold{background:#FFD60A;color:#1A1400;border-color:#FFD60A}.medal.silver{background:#C9CED6;color:#111;border-color:#C9CED6}
.medal.bronze{background:#C8814A;color:#140A02;border-color:#C8814A}
.lb{width:100%;border-collapse:collapse;margin-top:6px}.lb td,.lb th{border-top:1px solid #1f1f23;padding:6px 8px 6px 0;text-align:left;font-size:14px}
.lb th{color:var(--fg2);font-weight:600;font-size:12px}.lb .r{text-align:right}
/* a phone (the user, 14 Dec 2026: "the licences page looks bad on the phone"): nothing wider than the screen (minmax(0,1fr):
   a column no wider than its share, whatever its longest word), the big words smaller, the card's lines closer */
@media(max-width:900px){.lhero{grid-template-columns:minmax(0,1fr)}}
@media(max-width:620px){
  .csub{width:auto;max-width:100%;overflow-x:auto}.csub a{padding:9px 12px;letter-spacing:.12em;white-space:nowrap}
  .lhero{padding:22px 16px 18px;min-height:0;gap:18px}.lhero .road{width:520px;height:240px}
  .lhero h1{font-size:54px}.lhero h1 i.beta{font-size:13px;margin-left:10px;padding:4px 8px 3px}
  .lhero h1 span{font-size:15px;letter-spacing:.22em}.lhero p{font-size:15px}
  .steps div{padding:7px 10px;font-size:12px}
  .lcard .band{height:36px;padding:0 14px;font-size:12px}.lcard .em{left:14px;top:50px;transform:scale(.8);transform-origin:0 0}
  .lcard .cls{left:80px;top:46px}.lcard .cls b{font-size:34px}.lcard .who{left:80px;top:104px}.lcard .who b{font-size:16px}
  .lcard .row{left:14px;right:14px;bottom:12px}.lcard .no{left:14px;bottom:30px}
  .lcard .stamp{right:14px;bottom:50px;transform:rotate(-12deg) scale(.8);transform-origin:100% 100%}
  .lics{grid-template-columns:repeat(2,minmax(0,1fr))}
  .lic{padding:10px;gap:0 8px}.lic span{font-size:17px;letter-spacing:.04em;overflow:hidden;text-overflow:ellipsis}.lic i{font-size:11px}
  .grid{grid-template-columns:repeat(3,minmax(0,1fr))}
  .sheet .top{grid-template-columns:90px minmax(0,1fr);min-height:0}.sheet .hd{padding:14px}.sheet h2{font-size:30px}
  .sheet .no{font-size:20px}.sheet .in{padding:14px}.brk{padding:9px 14px}
}
</style>`;

const SHOT = { Wales: 'wales', Greece: 'greece', Alsace: 'alsace', Sweden: 'sweden', 'Monte Carlo': 'monte-carlo' };
const HERO_ROAD = 'R5 L4 into R3 tightens 60 crest L5 R2 60 L1 long 100 R4 opens 140 L5 crest R4 80 L3 into R3 60 L2 80 R5 120';

export function licencesPage(env) {
  return shell(t('Licences') + ' · ACR Daily', `${CSS}
  <div class="car"><div class="lhero"><div class="bg"></div><div class="road">${mapSvg(HERO_ROAD, 760, 330, { faint: true, stroke: 9 })}</div>
    <div class="txt"><div class="kick">${t('Rally licences')}</div><h1>${t('Licences')}<i class="beta">${t('Beta')}</i><span>${t('Rookie to World')}</span></h1>
    <p>${t('Learn rallying one skill at a time. Each licence is a set of short stages, each with its own car and conditions and one thing to learn. A medal on every test, bronze or better, earns the licence and opens the next one; gold on every test, the gold licence.')}</p>
    <div class="steps"><div><b>5</b>${t('Licences')}</div><div><b>75</b>${t('Tests')}</div><div><b>5</b>${t('Countries')}</div><div><b>${t('A medal')}</b>${t('to pass')}</div></div>
    <p style="font-size:14px;color:#a1a1aa"><b style="color:#fff">${t('Beta:')}</b> ${t('the tests, their stages and the medal times may still change.')}</p>
    <p style="font-size:14px;color:#a1a1aa">${t('Driven in the app: CAREER › LICENCES. Each stage is made on your PC by ACR Remixer from the road written as pace notes.')}</p>
    <div class="cite">${t('Stages by')} <a href="https://github.com/vale981/acr-remixer" rel="noopener" target="_blank">ACR Remixer</a> (hiro98 &amp; contributors, GPL-3.0-or-later)</div></div>
    <div class="cardw" id="card"></div></div>
  <div class="lics" id="tabs"></div><div id="body"><div class="empty">${t('Loading…')}</div></div></div>`, `
  ${MAP_JS}
  var D=null,SEL=null,PICK={},PANE='desc';var RK={bronze:1,silver:2,gold:3};var TIER={rookie:1,club:2,national:3,continental:4,world:5};
  var SHOT=${JSON.stringify(SHOT)};
  function mm(ms){if(ms==null)return '–';var s=ms/1000,m=Math.floor(s/60);s=s-m*60;return m+':'+(s<10?'0':'')+s.toFixed(1)}
  function medalName(m){return m==='gold'?${tq('Gold')}:m==='silver'?${tq('Silver')}:m==='bronze'?${tq('Bronze')}:''}
  function pad2(n){return (n<10?'0':'')+n}
  function html(s){var d=document.createElement('div');d.innerHTML=s;return d.firstChild}
  function card(){var l=D.licences.filter(function(x){return x.id===SEL})[0],box=$('card');box.innerHTML='';if(!l)return;
    var c=el('div','lcard'+(!l.open&&!l.earned?' locked':''));add(c,el('div','holo'));
    var band=el('div','band');add(band,add(el('span'),document.createTextNode('ACR DAILY · '),el('i',null,${tq('Rally licence')})),el('span',null,'CLASS '+l.id.charAt(0).toUpperCase()));c.appendChild(band);
    var em=el('div','em');em.appendChild(html(emblemSvg(TIER[l.id]||1,70,'#000','#fff','#000')));c.appendChild(em);
    add(c,add(el('div','cls'),el('small',null,${tq('Licence')}),el('b',null,l.name)));
    add(c,add(el('div','who'),document.createTextNode(${tq('Holder')}),el('b',null,ME&&ME.name?ME.name:${tq('Sign in with Steam')})));
    add(c,el('div','no',(ME&&ME.steamId?'No. '+String(ME.steamId).slice(-8):'No. ——')+'  ·  '+l.total+' '+${tq('tests')}));
    var st=l.comingSoon?el('div','stamp lock',${tq('Coming soon')}):l.gold?el('div','stamp gold',${tq('Gold licence')}):l.earned?el('div','stamp',${tq('Earned')}):!l.open?el('div','stamp lock',${tq('Locked')}):el('div','stamp prog',(l.medalled||0)+' / '+l.total+' '+${tq('Medals')});c.appendChild(st);
    var row=el('div','row');l.tests.forEach(function(x){row.appendChild(el('i',(x.me&&x.me.medal)||''))});c.appendChild(row);
    box.appendChild(c)}
  function tabs(){var b=$('tabs');b.innerHTML='';D.licences.forEach(function(l){var on=l.id===SEL;
    var st=l.comingSoon?${tq('Coming soon')}:l.gold?${tq('Gold licence')}:l.earned?${tq('Earned')}+' · '+(l.golds||0)+' / '+l.total+' '+${tq('Gold')}:!l.open?${tq('Locked')}:(l.medalled||0)+' / '+l.total+' '+${tq('Medals')};
    var x=el('button','lic'+(on?' on':'')+(l.earned?' earned':''));var e=el('div','e');
    e.appendChild(html(emblemSvg(TIER[l.id]||1,40,on?'#000':(l.open||l.earned?'#f4f4f5':'#52525b'),l.earned?(on?'#000':'#f4f4f5'):(on?'#f4f4f5':'#000'),l.earned?(on?'#f4f4f5':'#000'):null)));
    add(x,e,el('span',null,l.name),el('i',null,st));
    var bar=el('div','bar'),u=el('u');u.style.width=(l.total?Math.round(100*(l.golds||0)/l.total):0)+'%';bar.appendChild(u);x.appendChild(bar);
    x.onclick=function(){SEL=l.id;tabs();card();body()};b.appendChild(x)})}
  function slots(m){var s=el('div','slots');['bronze','silver','gold'].forEach(function(k){s.appendChild(el('i',(RK[m]||0)>=RK[k]?k:''))});return s}
  function board(o,box){box.innerHTML='';add(box,el('div','note',${tq('Loading…')}));
    api('/api/licences/board?test='+o.test).then(function(b){box.innerHTML='';add(box,el('div','k',${tq('Leaderboard')}));if(!b.entries.length){add(box,el('p','note',${tq('No times yet. Be the first.')}));return}
      var tb=el('table','lb');add(tb,add(el('tr'),el('th',null,'#'),el('th',null,${tq('Driver')}),el('th',null,${tq('Medal')}),el('th','r',${tq('Time')}),el('th','r',${tq('Gap')})));
      b.entries.slice(0,50).forEach(function(e){var d=el('td');var a=el('a',null,e.name||'?');a.href='/d/'+e.steamId;d.appendChild(a);
        add(tb,add(el('tr'),el('td',null,String(e.rank)),d,add(el('td'),e.medal?el('span','medal '+e.medal,medalName(e.medal)):el('span','note','–')),
          el('td','r',mm(e.totalMs)),el('td','r',e.gapMs?'+'+(e.gapMs/1000).toFixed(1):'')))});box.appendChild(tb)},function(e){box.innerHTML='';add(box,el('p','note',e.message))})}
  function stat(k,v){return add(el('div'),el('div','k',k),el('div',null,v||'–'))}
  function sheet(o){var c=el('div','sheet'),top=el('div','top');
    var shot=el('div','shot');if(SHOT[o.rally])shot.style.backgroundImage='url(/career/shot/'+SHOT[o.rally]+'.webp)';add(shot,el('em',null,TD(o.rally)));
    var hd=el('div','hd');add(hd,add(el('div'),el('span','no',pad2(o.no)),el('span','fo',o.focus)),el('h2',null,o.title),
      add(el('div','chips'),el('span',null,o.car),el('span',null,[o.weatherLabel,o.timeLabel].filter(Boolean).join(' · ')),el('span',null,o.stageName)));
    add(top,shot,hd);
    var sec=o.section,whole=o.timing==='stage',timed=whole?o.timedM:(sec?Math.round(sec[1]-sec[0]):o.sectionM);
    var map=el('div','map');map.appendChild(html(mapSvg(o.notes,600,210)));
    var leg=add(el('div','leg'),add(el('span'),el('i'),document.createTextNode(${tq('Timed')})));
    if(!whole)add(leg,add(el('span'),el('i','d'),document.createTextNode(${tq('Run-up / run-out')})));
    add(map,leg,el('div','len',(whole?${tq('Stage')}:${tq('Timed section')})+' · '+(timed?timed+' m':'–')));
    var me=o.me||{};
    var tg=el('div','tgts');['gold','silver','bronze'].forEach(function(k){var x=el('div','tgt'+((RK[me.medal]||0)>=RK[k]?' got':''));x.style.setProperty('--m',k==='gold'?'#FFD60A':k==='silver'?'#C9CED6':'#C8814A');
      add(x,el('div','k',medalName(k)),el('div','t',o.medals?mm(o.medals[k]):'–'));tg.appendChild(x)});
    add(tg,add(el('div','tgt me'),el('div','k',${tq('Your best')}),el('div','t',me.bestMs?mm(me.bestMs):'–')));
    var inn=el('div','in');
    var hurt=el('span');if(o.damage){var PART={engine:${tq('Engine')},gearbox:${tq('Gearbox')},radiator:${tq('Radiator')}};
      hurt=el('p','le',F(${tq('Your car starts this test damaged: {0}.')},Object.keys(o.damage).sort().map(function(k){return (PART[k.toLowerCase()]||k)+' '+Math.round(o.damage[k])+' %'}).join(' · ')));hurt.style.color='#FFD60A'}
    if(PANE==='board'){add(inn,tg);var bb=el('div');bb.style.marginTop='16px';inn.appendChild(bb);board(o,bb)}
    else add(inn,el('div','ob',o.objective),hurt,el('p','le',o.learn),el('div','nt',${tq('PACE NOTES')}+'  '+o.notes),tg,
      el('p','note',(me.runs?F(${tq('{0} runs')},me.runs)+' · ':'')+F(${tq('{0} drivers')},o.drivers)+' · '+(whole?${tq('Timed from the start line to the finish line; a run with a respawn does not count. A medal on every test earns the licence.')}:${tq('Only the section after the run-up is timed; a run with a respawn does not count. A medal on every test earns the licence.')})));
    var tb=el('div','stabs');[['desc',${tq('Objective')}],['board',${tq('Leaderboard')}]].forEach(function(p){var x=el('button',PANE===p[0]?'on':'',p[1]);
      x.onclick=function(){PANE=p[0];body()};tb.appendChild(x)});
    add(c,top,map,tb,inn);return c}
  function body(){var p=$('body');p.innerHTML='';var l=D.licences.filter(function(x){return x.id===SEL})[0];if(!l)return;
    add(p,el('p','labout',l.about));
    if(l.comingSoon){add(p,el('div','lsoon',${tq('Coming soon.')}));return}
    add(p,el('div','lprog',l.gold?${tq('The gold licence: gold on every test')}:l.earned?F(${tq('Earned · {0} of {1} gold for the gold licence')},l.golds,l.total):F(${tq('{0} of {1} with a medal')},l.medalled||0,l.total)+(l.open?'':' · '+${tq('opens once the licence before it is earned')})));
    var pick=PICK[l.id]||(l.tests.filter(function(t){return !(t.me&&t.me.medal)})[0]||l.tests.filter(function(t){return (t.me&&t.me.medal)!=='gold'})[0]||l.tests[0]).test;PICK[l.id]=pick;
    var g=el('div','grid'),rallies=[];l.tests.forEach(function(t){if(rallies.indexOf(t.rally)<0)rallies.push(t.rally)});
    rallies.forEach(function(r){var cc=el('div','gcol');add(cc,el('h4',null,TD(r)));l.tests.filter(function(t){return t.rally===r}).forEach(function(t){
      var x=el('button','tile'+(t.test===pick?' on':''));var ln=el('div','ln');ln.appendChild(html(mapSvg(t.notes,104,96,{faint:true,stroke:3,color:t.test===pick?'#000':'#fff'})));
      add(x,ln,el('b',null,pad2(t.no)),el('span',null,t.title),slots(t.me&&t.me.medal));
      x.onclick=function(){PICK[l.id]=t.test;body()};cc.appendChild(x)});g.appendChild(cc)});
    var w=el('div','lwrap');add(w,g,sheet(l.tests.filter(function(t){return t.test===pick})[0]));p.appendChild(w)}
  account().then(function(){return api('/api/licences')}).then(function(j){D=j;SEL=(j.licences.filter(function(l){return l.open&&!l.earned})[0]||j.licences[0]).id;tabs();card();body()})
    .catch(function(e){$('body').innerHTML='';add($('body'),el('div','empty',e.message))});
  `, env);
}
