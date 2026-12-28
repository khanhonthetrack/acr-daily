// World Rally Series '27 on the website (src/wrs.js, src/wrsapi.js): /wrs, the series (the season's calendar as
// posters, this weekend's sessions to register for, the standings, how it works), and /wrs/<s1r03>, a round (its
// poster, the itinerary once out, its six sessions, its classification). Drawn by the page's script from /api/wrs.
// Registering: POST /api/liverallies/<session>/<hour>/signup {car} (the page's own cookie), as a special event's page.

import { N_, t, tq } from './i18n.js';
import { shell } from './leaguepages.js';
import { roundOf, WRS, wrsArt } from './wrs.js';

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

// (the words the pages' scripts show, in the reader's language)
N_('Preseason'); N_('Season {0}'); N_('Round {0}'); N_('Event {0}'); N_('Not counted: for fun and practice');
N_('This weekend'); N_('Next up'); N_('Calendar'); N_('Standings'); N_('How it works'); N_('Registration opens {0}');
N_('Register'); N_('Withdraw'); N_('You are in'); N_('Under way'); N_('Results'); N_('Full results ›'); N_('Sign in with Steam to register');
N_('{0} registered'); N_('Pick your car'); N_('Itinerary out on {0}'); N_('Itinerary'); N_('Service park · {0} min');
N_('Classification'); N_('Points'); N_('Wins'); N_('Driver'); N_('Starts'); N_('Score'); N_('average of {0}'); N_('best of {0}');
N_('No results yet.'); N_('Final'); N_('Live'); N_('Itinerary out'); N_('Upcoming'); N_('Winner'); N_('Round page ›');
N_('2nd pass'); N_('Weather'); N_('Time of day'); N_('Length'); N_('Stage'); N_('Place'); N_('Sessions'); N_('The calendar comes soon.');
N_('Season {0} from {1}'); N_('{0} counted'); N_('dropped'); N_('Watch it live ›'); N_('For streamers: the live overlay ›');
N_('opens in {0}'); N_('starts in {0}'); N_('closes in {0}'); N_('Your place'); N_('pts');
N_('Hardcore · no ABS · no TC'); N_('{0} credits for every finish'); N_('Day {0}'); N_('{0} days'); N_('Power stage');
N_('Short service park: 30 min of repairs'); N_('Long service park: 90 min of repairs');

const CSS = `<style>
:root{--wrs-navy:#081634;--wrs-orange:#FF5B1F;--wrs-cyan:#2AD4F0}
.wrs h2{margin:38px 0 12px;font:800 28px/1.1 "Barlow Condensed",sans-serif;letter-spacing:.04em;text-transform:uppercase;display:flex;align-items:center;gap:12px}
.wrs h2:before{content:"";width:6px;height:24px;background:var(--wrs-orange);transform:skewX(-14deg);display:inline-block}
.wrs .hero{position:relative;overflow:hidden;border:1px solid var(--line);border-bottom:3px solid var(--wrs-orange);background:#050A16 center/cover no-repeat;
  min-height:300px;display:flex;align-items:flex-end;margin-top:6px}
.wrs .hero:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(4,8,18,.05),rgba(4,8,18,.85))}
.wrs .hero .in{position:relative;z-index:1;padding:22px 26px;display:flex;align-items:flex-end;gap:22px;flex-wrap:wrap;width:100%}
.wrs .hero img.lg{width:260px;max-width:48vw;height:auto;filter:drop-shadow(0 6px 18px rgba(0,0,0,.5))}
.wrs .hero .tx{flex:1;min-width:260px}
.wrs .hero .k{font:700 13px/1 Barlow,sans-serif;letter-spacing:.2em;text-transform:uppercase;color:var(--wrs-cyan)}
.wrs .hero .n{font:800 40px/1.02 "Barlow Condensed",sans-serif;letter-spacing:.02em;text-transform:uppercase;margin:6px 0}
.wrs .hero .f{color:#C9D4E8;font-size:15px}
.wrs .tabs{display:flex;gap:6px;flex-wrap:wrap;margin-top:14px}
.wrs .tabs a{background:var(--panel);color:var(--fg2);border:1px solid var(--line);padding:8px 13px;font:700 13px/1 Barlow,sans-serif;letter-spacing:.08em;
  text-transform:uppercase;text-decoration:none}
.wrs .tabs a.on{background:var(--wrs-orange);border-color:var(--wrs-orange);color:#fff}
.wrs .tabs a small{opacity:.7;font-weight:600;margin-left:6px}
.wrs .wk{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);background:var(--panel);border:1px solid var(--line);border-top:3px solid var(--acc2,#FF5B1F)}
@media (max-width:900px){.wrs .wk{grid-template-columns:1fr}}
.wrs .wk>a{display:block;align-self:start}.wrs .wk>a img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover}
.wrs .wk .b{padding:16px 18px;display:flex;flex-direction:column;gap:8px}
.wrs .wk .k{font:700 12px/1 Barlow,sans-serif;letter-spacing:.16em;text-transform:uppercase;color:var(--acc2,#FF5B1F)}
.wrs .wk .n{font:800 32px/1.05 "Barlow Condensed",sans-serif;text-transform:uppercase;letter-spacing:.02em}
.wrs .wk .f{color:var(--fg2);font-size:14px}
.wrs .ses{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:4px}
@media (max-width:520px){.wrs .ses{grid-template-columns:1fr}}
.wrs .se{border:1px solid var(--line);padding:9px 10px;display:flex;flex-direction:column;gap:5px;background:rgba(255,255,255,.02)}
.wrs .se.run{border-color:#30D158}.wrs .se.in{border-color:var(--wrs-orange)}
.wrs .se .t{font:800 20px/1 "Barlow Condensed",sans-serif;letter-spacing:.03em;display:flex;justify-content:space-between;align-items:baseline;gap:6px}
.wrs .se .t small{font:600 12px/1 Barlow,sans-serif;color:var(--fg2);letter-spacing:.04em}
.wrs .se .s{font-size:13px;color:var(--fg2);font-variant-numeric:tabular-nums}
.wrs .se .a{display:flex;gap:6px;flex-wrap:wrap;margin-top:auto}
.wrs .btn{background:var(--wrs-orange);color:#fff;border:0;font:700 13px/1 Barlow,sans-serif;letter-spacing:.08em;text-transform:uppercase;padding:9px 12px;
  cursor:pointer;text-decoration:none;display:inline-block}
.wrs .btn.q{background:transparent;color:var(--fg2);border:1px solid var(--line)}.wrs .btn.g{background:#30D158;color:#04140E}
.wrs .btn:disabled{opacity:.5;cursor:default}
.wrs .cal{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
@media (max-width:1000px){.wrs .cal{grid-template-columns:repeat(2,minmax(0,1fr))}}@media (max-width:600px){.wrs .cal{grid-template-columns:1fr}}
.wrs .rc{background:var(--panel);border:1px solid var(--line);text-decoration:none;color:inherit;display:flex;flex-direction:column;position:relative;transition:transform .12s}
.wrs .rc:hover{transform:translateY(-2px);border-color:var(--c,#FF5B1F)}
.wrs .rc img{display:block;width:100%;aspect-ratio:16/9;object-fit:cover}
.wrs .rc .b{padding:10px 12px 12px;display:flex;flex-direction:column;gap:3px;border-top:3px solid var(--c,#FF5B1F)}
.wrs .rc .r{font:700 11px/1 Barlow,sans-serif;letter-spacing:.16em;color:var(--c,#FF5B1F);text-transform:uppercase}
.wrs .rc .n{font:800 20px/1.1 "Barlow Condensed",sans-serif;text-transform:uppercase;letter-spacing:.02em}
.wrs .rc .d{color:var(--fg2);font-size:13px}
.wrs .rc .w{font-size:13px;margin-top:4px}
.wrs .chip{position:absolute;top:10px;right:10px;font:700 11px/1 Barlow,sans-serif;letter-spacing:.12em;text-transform:uppercase;padding:5px 8px;
  background:rgba(4,8,18,.8);color:#fff;border:1px solid rgba(255,255,255,.3)}
.wrs .chip.live{background:#30D158;color:#04140E;border-color:#30D158}.wrs .chip.next{background:var(--wrs-orange);border-color:var(--wrs-orange)}
.wrs .rc.past img{filter:saturate(.75) brightness(.85)}
.wrs table{width:100%;border-collapse:collapse}.wrs td,.wrs th{border-top:1px solid var(--line);padding:7px 8px 7px 0;text-align:left;vertical-align:middle}
.wrs th{font:700 11px/1 Barlow,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--fg2)}
.wrs td.r,.wrs th.r{text-align:right}.wrs td.c,.wrs th.c{text-align:center}.wrs .num{font-variant-numeric:tabular-nums}
.wrs .fl{width:20px;height:14px;vertical-align:-2px;margin-right:8px}
.wrs .pos{font:800 18px/1 "Barlow Condensed",sans-serif;width:34px}
.wrs tr.p1 .pos{color:#F5C542}.wrs tr.p2 .pos{color:#D7DCE3}.wrs tr.p3 .pos{color:#CD7F32}.wrs tr.me td{background:rgba(255,91,31,.08)}
.wrs .pts{font:800 18px/1 "Barlow Condensed",sans-serif}
.wrs .mini{font-size:12px;color:var(--fg2);min-width:26px}.wrs .mini.dr{text-decoration:line-through;opacity:.5}.wrs .mini.w{color:#F5C542;font-weight:700}
.wrs .tw{overflow-x:auto}
.wrs .how{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
@media (max-width:900px){.wrs .how{grid-template-columns:1fr}}
.wrs .how div{background:var(--panel);border:1px solid var(--line);padding:14px 16px}
.wrs .how b{display:block;font:800 18px/1.1 "Barlow Condensed",sans-serif;text-transform:uppercase;letter-spacing:.04em;margin-bottom:6px;color:#fff}
.wrs .how p,.wrs .how li{color:var(--fg2);font-size:14px;line-height:1.5;margin:0}.wrs .how ul{margin:0;padding-left:18px}
.wrs .ptab{display:flex;flex-wrap:wrap;gap:4px;margin-top:8px}.wrs .ptab span{font-size:12px;border:1px solid var(--line);padding:3px 6px;color:var(--fg2)}
.wrs .ptab span b{color:#fff;display:inline;font:inherit;margin:0}
.wrs .ban{display:block;width:100%;aspect-ratio:16/9;object-fit:cover;border:1px solid var(--line);border-bottom:3px solid var(--c,#FF5B1F);margin-top:6px}
.wrs .facts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1px;background:var(--line);border:1px solid var(--line);margin-top:14px}
@media (max-width:820px){.wrs .facts{grid-template-columns:repeat(2,minmax(0,1fr))}}
.wrs .fa{background:var(--panel);padding:12px 14px}.wrs .fa b{display:block;font:700 11px/1 Barlow,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--fg2);margin-bottom:6px}
.wrs .fa span{font:700 19px/1.2 "Barlow Condensed",sans-serif}
.wrs .svc td{background:repeating-linear-gradient(135deg,rgba(255,91,31,.1) 0 10px,transparent 10px 20px);font:700 13px/1 Barlow,sans-serif;letter-spacing:.12em;
  text-transform:uppercase;color:var(--wrs-orange);text-align:center}
.wrs .ss{font:800 18px/1 "Barlow Condensed",sans-serif;color:var(--c,#FF5B1F)}
.wrs .tag2.pw{border-color:#F5C542;color:#F5C542}.wrs .tag2{font:700 10px/1 Barlow,sans-serif;letter-spacing:.1em;text-transform:uppercase;border:1px solid var(--line);padding:3px 5px;color:var(--fg2);margin-left:6px}
.wrs .note2{color:var(--fg2);font-size:14px}
.wrs .crumbs{font:700 12px/1 Barlow,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--fg2);margin-top:4px}
.wrs .crumbs a{color:var(--fg2)}
.wrs .pn{display:flex;justify-content:space-between;margin-top:22px}
.wrs .lock{padding:18px;border:1px dashed var(--line);color:var(--fg2);text-align:center}
</style>`;

/** The pages' shared script: helpers, the words, a session's box with its register / withdraw buttons. */
const commonJs = () => `
  function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
  function add(p){for(var i=1;i<arguments.length;i++)if(arguments[i]!=null)p.appendChild(arguments[i]);return p}
  function F(w){var a=arguments;return String(w).replace(/\\{(\\d)\\}/g,function(_,i){return a[+i+1]})}
  function flag(c){var i=el('img','fl');i.src=c?'https://flagcdn.com/w40/'+String(c).toLowerCase()+'.png':'/brand/no-flag.png';i.alt=c?String(c).toUpperCase():'?';return i}
  function who(x){var d=el('span');add(d,flag(x.country));if(x.team&&x.team.tag)add(d,el('b',null,'['+String(x.team.tag).replace(/\\$[0-9a-fA-F]{3}|\\$[a-zA-Z<>]/g,'')+'] '));
    var a=el('a',null,x.name||'');a.href='/d/'+x.steamId;add(d,a);return d}
  function ms(v){if(v==null)return '';var h=Math.floor(v/3600000),m=Math.floor(v%3600000/60000),s=((v%60000)/1000).toFixed(1);
    return (h?h+':'+String(m).padStart(2,'0'):String(m))+':'+s.padStart(4,'0')}
  function span(v){v=Math.max(0,v);var s=Math.floor(v/1000),d=Math.floor(s/86400),h=Math.floor(s%86400/3600),m=Math.floor(s%3600/60),x=s%60;
    return (d?d+'d ':'')+(d||h?h+':'+String(m).padStart(2,'0'):String(m))+':'+String(x).padStart(2,'0')}
  function day(ms,o){return new Date(ms).toLocaleDateString([],o||{weekday:'short',day:'numeric',month:'short'})}
  function hm(ms){return new Date(ms).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})}
  function dates(from){var a=new Date(from),b=new Date(from+2*86400000);return a.toLocaleDateString([],{day:'numeric',month:'short'})+' – '+b.toLocaleDateString([],{day:'numeric',month:'short',year:'numeric'})}
  var W={pre:${tq('Preseason')},season:${tq('Season {0}')},round:${tq('Round {0}')},event:${tq('Event {0}')},nc:${tq('Not counted: for fun and practice')},
    wk:${tq('This weekend')},next:${tq('Next up')},opens:${tq('Registration opens {0}')},reg:${tq('Register')},wd:${tq('Withdraw')},youin:${tq('You are in')},
    run:${tq('Under way')},res:${tq('Results')},full:${tq('Full results ›')},signin:${tq('Sign in with Steam to register')},n:${tq('{0} registered')},
    car:${tq('Pick your car')},itin:${tq('Itinerary out on {0}')},svc:${tq('Service park · {0} min')},none:${tq('No results yet.')},
    final:${tq('Final')},live:${tq('Live')},out:${tq('Itinerary out')},up:${tq('Upcoming')},win:${tq('Winner')},page:${tq('Round page ›')},
    again:${tq('2nd pass')},avg:${tq('average of {0}')},best:${tq('best of {0}')},soon:${tq('The calendar comes soon.')},dropped:${tq('dropped')},
    watch:${tq('Watch it live ›')},bc:${tq('For streamers: the live overlay ›')},oin:${tq('opens in {0}')},sin:${tq('starts in {0}')},cin:${tq('closes in {0}')},
    pts:${tq('pts')},you:${tq('Your place')},day:${tq('Day {0}')},svcS:${tq('Short service park: 30 min of repairs')},
    svcL:${tq('Long service park: 90 min of repairs')},power:${tq('Power stage')}};
  var SURF={Tarmac:${tq('Tarmac')},Gravel:${tq('Gravel')},Snow:${tq('Snow')}};function surf(s){return SURF[s]||s}
  function utc(ms){return new Date(ms).toLocaleString([],{weekday:'short',hour:'2-digit',minute:'2-digit',hourCycle:'h23',timeZone:'UTC'})+' UTC'}
  var CDS=[];
  function sessionBox(x,cars,me,reload){var run=x.phase==='running',b=el('div','se'+(run?' run':'')+(x.signedUp?' in':''));
    add(b,add(el('div','t'),document.createTextNode(day(x.starts,{weekday:'short'})+' '+hm(x.starts)),el('small',null,utc(x.starts))));
    var s=el('div','s');add(b,s);CDS.push([s,x]);
    var a=el('div','a');add(b,a);
    if(x.phase==='upcoming'){}
    else if(x.phase==='signup'){
      if(!me.signedIn){var l=el('a','btn',W.signin);l.href='/login?next='+encodeURIComponent(location.pathname);add(a,l)}
      else if(x.signedUp){add(a,el('span','btn g',W.youin+(x.car?' · '+x.car.replace(/ (WRC)$/,''):'')));var w=el('button','btn q',W.wd);w.onclick=function(){post(x,'withdraw',{},reload)};add(a,w)}
      else cars.forEach(function(c){var k=el('button','btn',W.reg+' · '+c.replace(/ WRC$/,''));k.title=c;k.onclick=function(){post(x,'signup',{car:c},reload)};add(a,k)})}
    else if(run){var v=el('a','btn g',W.watch);v.href='/broadcast/ranked/'+x.key+'?bg=1';add(a,v)}
    if(x.eventId&&x.phase!=='upcoming'&&x.phase!=='signup'){var r=el('a','btn q',W.full);r.href='/e/'+x.eventId;add(a,r)}
    return b}
  function tickSessions(){var now=Date.now();CDS.forEach(function(p){var x=p[1],t;
    if(x.phase==='upcoming')t=F(W.oin,span(x.signupOpens-now));else if(x.phase==='signup')t=F(W.sin,span(x.starts-now))+' · '+F(W.n,x.signups||0);
    else if(x.phase==='running')t=F(W.cin,span(x.closes-now))+' · '+F(W.n,x.signups||0);else t=F(W.n,x.signups||0);p[0].textContent=t})}
  var busy=false;
  function post(x,act,body,done){if(busy)return;busy=true;fetch('/api/liverallies/'+x.key+'/'+x.starts+'/'+act,{method:'POST',credentials:'same-origin',
    headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(function(r){return r.json().then(function(j){if(!r.ok)throw new Error(j.error||r.status);return j})})
    .then(function(){done()}).catch(function(e){alert(e.message)}).then(function(){busy=false})}
  function stateChip(r,isNext){var c=r.state==='live'?['live',W.live]:r.state==='final'?['',W.final]:isNext?['next',W.next]:r.state==='itinerary'?['next',W.out]:['',W.up];
    return el('span','chip '+c[0],c[1])}
  function kick(r){return r.counts?F(W.round,String(r.no).padStart(2,'0')):F(W.event,r.no)}
  setInterval(tickSessions,1000);`;

export function wrsPage(env, season) {
  const art = wrsArt(env);
  const q = season != null && season !== '' && /^\d$/.test(season) ? season : '';
  return shell(`${esc(WRS.name)} · ACR Daily`, `${CSS}
  <div class="wrs">
  <div class="hero" style="background-image:url('${esc(art)}/hero.jpg')"><div class="in">
    <img class="lg" src="${esc(art)}/logo.png" alt="${esc(WRS.name)}">
    <div class="tx"><div class="k">${esc(t('Competitions'))} · ${esc(t('Ranked'))}</div><div class="n" id="hn">${esc(WRS.name)}</div>
    <div class="f" id="hf"></div></div></div></div>
  <div class="tabs" id="tabs"></div>
  <div id="wk"></div>
  <h2 id="calh">${esc(t('Calendar'))}</h2>
  <div class="cal" id="cal"><div class="note">${esc(t('Loading…'))}</div></div>
  <div id="stw"><h2>${esc(t('Standings'))}</h2><div class="tw"><table id="st"></table></div></div>
  <h2>${esc(t('How it works'))}</h2>
  <div class="how">
    <div><b>${esc(t('The weekend'))}</b><ul>
      <li>${esc(t('One event a weekend, driven in six sessions: Friday, Saturday and Sunday at 12:00 and 20:00 UTC.'))}</li>
      <li>${esc(t('Register in the ACR DAILY app or here, in the 30 minutes before a session. Enter as many sessions as you like.'))}</li>
      <li>${esc(t('One car at a time, as a real rally: 20 s to start on your turn, the start list by rating.'))}</li>
      <li>${esc(t('The itinerary (stages, weather, time of day) is out on Friday at 00:00 UTC, the same for all six sessions.'))}</li></ul></div>
    <div><b>${esc(t('The rally'))}</b><ul>
      <li>${esc(t('Three days: SS1 to SS3; a short service park, SS4 and SS5; a long service park, then SS6, the power stage. Some stages come back for a 2nd pass.'))}</li>
      <li>${esc(t('The short service park gives 30 minutes of repair time, the long one 90. A 2 minute break after each stage, 5 minutes at each service park.'))}</li>
      <li>${esc(t('Retired? Come back for SS6 after the long service park, with the car repaired: the stages you missed count as 30:00 each.'))} ${esc(t('Missed your SS6 start? You can join its queue once more while the session is open.'))}</li>
      <li>${esc(t('World Rally Cars: the Peugeot 206 WRC or the Citroen Xsara WRC, one table.'))}</li>
      <li>${esc(t('Hardcore Mode on. No ABS, no traction control.'))}</li></ul></div>
    <div><b>${esc(t('The score'))}</b><ul>
      <li>${esc(t('A stage you do not finish (retired, restarted, not driven) counts as 30:00. A start left unfinished still counts.'))}</li>
      <li>${esc(t('One or two starts: your best total counts. Three or more: the average of all of them.'))}</li>
      <li>${esc(t('Points to the top 100 of each event; the season counts your best 8 of 12.'))}</li>
      <li>${esc(t('The power stage (SS6): 20 points for the fastest down to 1 for 20th, from your best SS6 of the weekend.'))}</li>
      <li>${esc(t('50 credits for every finished start. A trophy for each event won, a badge for the champion.'))}</li></ul>
      <div class="ptab">${WRS.points.slice(0, 10).map((p, i) => `<span>${i + 1}. <b>${p}</b></span>`).join('')}<span>11.–50. <b>54 → 15</b></span><span>51.–100. <b>10 → 1</b></span></div></div>
  </div>
  </div>`, `${commonJs()}
  var SEASON=${JSON.stringify(q)},V=null;
  function load(){fetch('/api/wrs'+(SEASON!==''?'?season='+SEASON:''),{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.ok?r.json():null}).then(function(j){if(j){V=j;draw()}},function(){})}
  function draw(){CDS=[];var s=V.season,cars=V.series.cars;
    document.getElementById('hf').textContent=(s.no?F(W.season,s.no):W.pre)+' · '+day(s.from,{day:'numeric',month:'long'})+' – '+day(s.to,{day:'numeric',month:'long',year:'numeric'})+(s.counts?'':' · '+W.nc);
    var tb=document.getElementById('tabs');tb.innerHTML='';V.seasons.forEach(function(x){var a=el('a',x.no===s.no?'on':null,x.no?F(W.season,x.no):W.pre);
      a.href='/wrs?season='+x.no;add(a,el('small',null,day(x.from,{day:'numeric',month:'short'})));add(tb,a)});
    // this weekend: the next round not over, its six sessions
    var wk=document.getElementById('wk');wk.innerHTML='';var nr=V.rounds.find(function(r){return r.id===V.next});
    if(nr){var box=el('div','wk');box.style.setProperty('--acc2',nr.accent);var im=el('a');im.href=nr.page;var ig=el('img');ig.src=nr.art;ig.alt=nr.name;add(im,ig);add(box,im);
      var b=el('div','b');add(b,el('div','k',(nr.state==='live'?W.wk:W.next)+' · '+kick(nr)+(nr.counts?'':' · '+W.nc)),el('div','n',nr.name),
        el('div','f',nr.places.join(' → ')+' · '+dates(nr.from)+(nr.revealed?'':' · '+F(W.itin,day(nr.from,{weekday:'long',day:'numeric',month:'short'})+' '+hm(nr.from)))));
      var ses=el('div','ses');nr.sessions.forEach(function(x){add(ses,sessionBox(x,cars,V.me,load))});add(b,ses);
      var pg=el('a',null,W.page);pg.href=nr.page;add(b,pg);add(box,b);add(wk,box)}
    // the calendar
    var cal=document.getElementById('cal');cal.innerHTML='';
    if(!V.rounds.length)add(cal,el('div','note',W.soon));
    V.rounds.forEach(function(r){var a=el('a','rc'+(r.state==='final'?' past':''));a.href=r.page;a.style.setProperty('--c',r.accent);
      var i=el('img');i.src=r.art;i.alt=r.name;i.loading='lazy';add(a,i,stateChip(r,r.id===V.next));
      var b=el('div','b');add(b,el('div','r',kick(r)+' · '+dates(r.from)),el('div','n',r.name),el('div','d',r.places.join(' → ')+(r.km?' · '+r.km+' km':'')));
      if(r.podium&&r.podium[0])add(b,add(el('div','w'),document.createTextNode((r.state==='final'?'🏆 ':'▶ ')),who(r.podium[0])));
      if(r.me)add(b,el('div','d',W.you+': '+r.me.place+(r.scored?' · '+r.me.points+' '+W.pts:'')));
      add(a,b);add(cal,a)});
    // the standings (a scored season: the preseason too)
    var sw=document.getElementById('stw');sw.hidden=!s.scored;var t=document.getElementById('st');t.innerHTML='';
    if(s.scored){var h=el('tr');add(h,el('th','c','#'),el('th',null,${tq('Driver')}),el('th','r',${tq('Points')}),el('th','r',${tq('Wins')}));
      V.rounds.forEach(function(r){add(h,el('th','c','R'+r.no))});add(t,h);
      if(!V.standings.length){var tr=el('tr'),td=el('td','note2',W.none);td.colSpan=4+V.rounds.length;add(tr,td);add(t,tr)}
      V.standings.forEach(function(d){var tr=el('tr',(d.place<=3?'p'+d.place:'')+(V.me&&V.me.steamId&&d.steamId===V.me.steamId?' me':''));
        add(tr,el('td','pos c',String(d.place)),add(el('td'),who(d)),el('td','r pts num',String(d.points)),el('td','r num',String(d.wins||'')));
        V.rounds.forEach(function(r){var x=d.rounds[r.no];add(tr,el('td','c mini'+(x&&x.dropped?' dr':'')+(x&&x.place===1?' w':''),x?String(x.place):''))});add(t,tr)})}
    tickSessions()}
  load();setInterval(load,60000);
  navOn('wrs');`, env, { title: WRS.name, description: 'ACR DAILY\'s season championship for the World Rally Cars: one event a weekend, six sessions, points to the top 100.',
    image: `${art}/banner.jpg`, large: true });
}

export function wrsRoundPage(env, season, no) {
  const r = roundOf(season, no);
  if (!r) return null;
  const art = wrsArt(env);
  return shell(`${esc(r.name)} · ${esc(WRS.name)} · ACR Daily`, `${CSS}
  <div class="wrs" style="--c:${esc(r.accent)}">
  <div class="top"><div class="crumbs"><a href="/wrs?season=${season}">${esc(WRS.name)}</a> · ${esc(season ? t('Season {0}').replace('{0}', season) : t('Preseason'))}</div>
    <h1>${esc(r.name)}</h1></div>
  <img class="ban" src="${esc(art)}/${esc(r.id)}.jpg" alt="${esc(r.name)}">
  <div class="facts" id="facts"></div>
  <p class="note2">${esc(t(r.about))}</p>
  <h2>${esc(t('Sessions'))}</h2>
  <div class="ses" id="ses" style="grid-template-columns:repeat(3,minmax(0,1fr))"></div>
  <h2>${esc(t('Itinerary'))}</h2>
  <div id="itin"></div>
  <h2>${esc(t('Classification'))}</h2>
  <div class="tw"><table id="cls"></table></div>
  <div class="pn" id="pn"></div>
  </div>`, `${commonJs()}
  var ID=${JSON.stringify(r.id)},V=null;
  function load(){fetch('/api/wrs/'+ID,{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.ok?r.json():null}).then(function(j){if(j){V=j;draw()}},function(){})}
  function fact(f,k,v){add(f,add(el('div','fa'),el('b',null,k),el('span',null,v)))}
  function draw(){CDS=[];var r=V.round,f=document.getElementById('facts');f.innerHTML='';
    fact(f,${tq('When')},dates(r.from));fact(f,${tq('Rally')},r.places.join(' → '));fact(f,${tq('Surface')},r.surfaces.map(surf).join(' + '));
    fact(f,${tq('Stages')},'6 · '+F(${tq('{0} days')},3)+(r.km&&r.revealed?' · '+r.km+' km':''));fact(f,${tq('Cars')},V.series.cars.join(' · '));
    fact(f,${tq('Rules')},${tq('Hardcore · no ABS · no TC')});fact(f,${tq('Season')},r.counts?F(W.season,r.season)+' · '+kick(r):W.pre+' · '+W.nc);fact(f,${tq('Prize')},F(${tq('{0} credits for every finish')},50));
    var ses=document.getElementById('ses');ses.innerHTML='';r.sessions.forEach(function(x){add(ses,sessionBox(x,V.series.cars,V.me,load))});
    var it=document.getElementById('itin');it.innerHTML='';
    if(!r.revealed){add(it,el('div','lock','🔒 '+F(W.itin,day(r.from,{weekday:'long',day:'numeric',month:'long'})+' · '+hm(r.from))))}
    else{var t=el('table'),h=el('tr');add(h,el('th',null,'SS'),el('th',null,${tq('Stage')}),el('th',null,${tq('Place')}),el('th','r',${tq('Length')}),el('th',null,${tq('Time of day')}),el('th',null,${tq('Weather')}));add(t,h);
      r.stages.forEach(function(s){if(s.service){var sv=el('tr','svc'),td=el('td',null,'🔧 '+F(W.day,s.day)+' · '+(s.zone==='long'?W.svcL:W.svcS));td.colSpan=6;add(sv,td);add(t,sv)}
        var tr=el('tr'),nm=el('td');add(nm,document.createTextNode(s.name));if(s.again)add(nm,el('span','tag2',W.again));if(s.power)add(nm,el('span','tag2 pw',W.power));
        add(tr,el('td','ss','SS'+s.no),nm,el('td',null,s.place+' · '+surf(s.surface||'')),el('td','r num',s.lengthM?(s.lengthM/1000).toFixed(1)+' km':''),
          el('td','num',s.time+' · '+s.timeLabel),el('td',null,s.weatherLabel));add(t,tr)});add(it,t)}
    var c=document.getElementById('cls');c.innerHTML='';var hh=el('tr');
    add(hh,el('th','c','#'),el('th',null,${tq('Driver')}),el('th','r',${tq('Score')}),el('th',null,${tq('Starts')}),el('th','r',W.power));if(r.scored)add(hh,el('th','r',${tq('Points')}));add(c,hh);
    if(!V.classification.length){var tr=el('tr'),td=el('td','note2',W.none);td.colSpan=5;add(tr,td);add(c,tr)}
    V.classification.forEach(function(d){var tr=el('tr',d.place<=3?'p'+d.place:'');var st=el('td','num');
      d.starts.forEach(function(x,i){var a=el(x.eventId?'a':'span',null,(i?'  ·  ':'')+x.label.replace(' UTC','')+' '+ms(x.totalMs)+(x.finished?'':' ✗'));if(x.eventId)a.href='/e/'+x.eventId;add(st,a)});
      add(tr,el('td','pos c',String(d.place)),add(el('td'),who(d)),add(el('td','r num'),el('b',null,ms(d.scoreMs)),el('div','note2',d.average?F(W.avg,d.starts.length):F(W.best,d.starts.length))),st);
      add(tr,add(el('td','r num'),document.createTextNode(d.powerMs!=null?ms(d.powerMs):'–'),d.powerPlace&&d.powerPlace<=20?el('div','note2','P'+d.powerPlace+(r.scored?' · +'+d.powerPoints:'')):null));
      if(r.scored)add(tr,el('td','r pts num',String(d.points)));add(c,tr)});
    var pn=document.getElementById('pn');pn.innerHTML='';if(V.prev){var a=el('a',null,'‹ '+V.prev.toUpperCase());a.href='/wrs/'+V.prev;add(pn,a)}else add(pn,el('span'));
    if(V.next){var b=el('a',null,V.next.toUpperCase()+' ›');b.href='/wrs/'+V.next;add(pn,b)}
    tickSessions()}
  load();setInterval(load,30000);
  navOn('wrs');`, env, { title: `${r.name} · ${WRS.name}`, description: `${r.places.join(' → ')} · 6 stages · World Rally Cars · ${season ? `Season ${season}, round ${no}` : 'Preseason'}`,
    image: `${art}/${r.id}.jpg`, large: true });
}
