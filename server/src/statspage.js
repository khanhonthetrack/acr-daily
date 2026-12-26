// /stage/:date/:slot - the statistics of one daily: records, the field, a speed map of the stage,
// the spread of finishing times and the section times. Same look as the main page.
// Speed map colour: one-hue sequential ramp, dark (slow) -> ACR red (fast), on the black ground.

import { FAVICON } from './logo.js';
import { earthJs } from './earth.js';
import { TM_JS } from './tmtext.js';
import { I18N_JS, LANG_CSS, langTag, t, tq, tqp } from './i18n.js';
import { HEADER_CSS, siteHeader } from './header.js';
import { metaTags } from './pagemeta.js';
import { ASSISTS_CSS, ASSISTS_JS } from './assists.js';

export function statsPage(date, slot, env = {}) {
  return `<!doctype html>
<html lang="${langTag()}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SS${slot} · ${date} · ${t('Stage statistics')} · ACR Daily</title>
${metaTags({ title: `SS${slot} · ${date} · ${t('Stage statistics')}`, url: `/stage/${date}/${slot}`, site: env.SITE_URL || '' })}
<link rel="icon" href="${FAVICON}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&family=Barlow:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{--bg:#0A0A0B;--line:#1F1F23;--line2:#2B2B31;--fg:#F4F4F5;--fg2:#A1A1AA;--fg3:#85858E;--acc:#E30613;--acct:#FF4655;--bad:#FF453A}
*{box-sizing:border-box;margin:0}
html{background:var(--bg)}
body{color:var(--fg);font:15px/1.5 Barlow,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit}
.wrap{max-width:1200px;margin:0 auto;padding:0 24px 64px}
.k{font:600 11px/1.3 Barlow,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--fg3)}
.plate{display:flex;gap:14px;align-items:baseline;margin-top:28px;padding-top:20px;border-top:2px solid var(--fg)}
.ss{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;color:var(--acct,#FF4655)}
.where{font:600 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--fg2)}
h1{font:700 clamp(40px,6vw,72px)/.95 'Barlow Condensed',sans-serif;text-transform:uppercase;margin:12px 0 18px}
.spec{display:flex;flex-wrap:wrap;gap:6px 28px;color:var(--fg2);font-size:14px;padding-bottom:20px;border-bottom:1px solid var(--line)}
.spec b{color:var(--fg);font-weight:500}
h2{font:600 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;text-transform:uppercase;color:var(--fg2);margin:44px 0 14px}
.jtiles{grid-template-columns:repeat(3,minmax(0,1fr))!important;margin-bottom:8px}
.tiles{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.tile{padding:16px 0 18px}
.tile+.tile{padding-left:20px;border-left:1px solid var(--line)}
.tile .v{font:600 34px/1 'Barlow Condensed',sans-serif;font-feature-settings:'tnum';margin:10px 0 6px;white-space:nowrap}
.tile .v small{font-size:16px;color:var(--fg2);margin-left:4px}
.tile .who{font-size:13px;color:var(--fg2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fieldline{display:flex;flex-wrap:wrap;gap:8px 28px;font-size:14px;color:var(--fg2);margin-top:14px}
.fieldline b{color:var(--fg);font-weight:500;font-feature-settings:'tnum'}
.grid2{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(0,1fr);gap:40px}
.speedmap{position:relative;aspect-ratio:16/10}
.speedmap svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.legend{display:flex;align-items:center;gap:10px;font-size:12px;color:var(--fg3);margin-top:8px;font-feature-settings:'tnum'}
.legend i{flex:0 0 160px;height:6px;background:linear-gradient(90deg,#2B2B31,#7A1E22,#E30613)}
.side p{color:var(--fg2);font-size:14px;margin-bottom:12px;max-width:40ch}
.fastslow{border-top:1px solid var(--line)}
.fastslow div{display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid var(--line);font-size:14px;color:var(--fg2)}
.fastslow b{color:var(--fg);font-weight:500;font-feature-settings:'tnum'}
.spread{position:relative;height:86px;border-bottom:1px solid var(--line2);margin-top:6px}
.spread .dot{position:absolute;bottom:14px;width:10px;height:10px;margin-left:-5px;border-radius:50%;background:var(--fg2);border:2px solid var(--bg);cursor:default}
.spread .dot.p1{background:var(--acc)}
.spread .tick{position:absolute;bottom:-20px;font-size:12px;color:var(--fg3);transform:translateX(-50%);font-feature-settings:'tnum';white-space:nowrap}
.spread .med{position:absolute;bottom:0;top:6px;border-left:1px dashed var(--fg3)}
.spread .med span{position:absolute;top:-2px;left:6px;font-size:11px;color:var(--fg3);white-space:nowrap}
.tablewrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-feature-settings:'tnum'}
th{font:600 11px/1 Barlow,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--fg3);text-align:right;padding:10px 0 10px 12px;border-bottom:1px solid var(--line2);white-space:nowrap}
th:first-child,td:first-child{text-align:left;padding-left:0}
td{padding:10px 0 10px 12px;border-bottom:1px solid var(--line);text-align:right;color:var(--fg2);font:500 15px/1 'Barlow Condensed',sans-serif;white-space:nowrap}
td:first-child{font:500 14px/1.2 Barlow,sans-serif;color:var(--fg)}
td.best{color:var(--acct,#FF4655);font-weight:700}
tr.ideal td{color:var(--fg);border-bottom:1px solid var(--line2)}
tr.ideal td:first-child{font-weight:600}
.flagimg{width:18px;height:12px;margin-right:8px;vertical-align:-1px;object-fit:cover;box-shadow:0 0 0 1px rgba(255,255,255,.12)}
.teamtag{font:700 1.02em/1 'Barlow Condensed',sans-serif;letter-spacing:.06em;margin-right:6px}
.tip{position:fixed;pointer-events:none;background:#111113;border:1px solid var(--line2);padding:7px 10px;font-size:13px;display:none;z-index:5;white-space:nowrap}
.tip b{color:var(--fg);font-weight:600;font-feature-settings:'tnum'}
.empty{color:var(--fg3);padding:20px 0;border-bottom:1px solid var(--line)}
.sat{display:inline-flex;align-items:center;gap:8px;margin-top:14px;font:600 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;text-decoration:none;color:var(--fg)}
.sat:hover{color:var(--acct,#FF4655)}
.sat i{font:700 10px/1 'Barlow Condensed',sans-serif;font-style:normal;letter-spacing:.12em;color:var(--acct,#FF4655);border:1px solid var(--acc);border-radius:3px;padding:2px 4px}
@media (max-width:900px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}.tile:nth-child(odd){padding-left:0;border-left:0}.tile:nth-child(n+3){border-top:1px solid var(--line)}.grid2{grid-template-columns:1fr;gap:20px}.wrap{padding:0 16px 48px}}
table.results td.pos{color:var(--fg3);width:40px}
table.results td.drv{text-align:left;color:var(--fg);font:500 14px/1.2 Barlow,sans-serif}
table.results th:nth-child(2){text-align:left}
table.results tr.p1 td.pos{color:var(--acct,#FF4655)}
table.results tr.dnf td{color:var(--fg3)}
table.results td a{text-decoration:none}
table.results th.asth{text-align:center}
${ASSISTS_CSS}
${LANG_CSS}
${HEADER_CSS}
</style>
</head>
<body>
${siteHeader(env, { me: true })}
<main class="wrap" id="app"><p class="empty" style="margin-top:40px">${t('Loading the stage…')}</p></main>
<div class="tip" id="tip"></div>
<script>
${I18N_JS()}
(function(){
  var DATE='${date}',SLOT=${Number(slot)};
  ${earthJs()}
  function $(id){return document.getElementById(id)}
  function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
  var NS='http://www.w3.org/2000/svg';
  function sv(tag,a){var e=document.createElementNS(NS,tag);for(var k in a||{})e.setAttribute(k,a[k]);return e}
  function fmt(ms){if(ms==null)return'–';var m=Math.floor(ms/60000),s=(ms%60000)/1000;return m+':'+(s<10?'0':'')+s.toFixed(3)}
  function secs(ms){return ms==null?'–':(ms/1000).toFixed(2)}
  function flag(p,c){var i=el('img','flagimg');i.src=c?'https://flagcdn.com/w40/'+c+'.png':'/brand/no-flag.png';i.alt=c?c.toUpperCase():'?';p.appendChild(i)}
  ${TM_JS}
  // a driver: their flag and team tag (x: {country, tag}), then the text
  function who(p,x,text){if(x){flag(p,x.country);if(x.tag)tmInto(p,x.tag.fmt,x.tag.text,x.tag.color,'teamtag')}p.appendChild(document.createTextNode(text||''));return p}
  var tip=$('tip');
  function showTip(e,html){tip.innerHTML=html;tip.style.display='block';var x=Math.min(window.innerWidth-tip.offsetWidth-8,e.clientX+14);tip.style.left=x+'px';tip.style.top=(e.clientY+14)+'px'}
  function hideTip(){tip.style.display='none'}
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  // sequential ramp: #2B2B31 (slow) -> #E30613 (fast)
  function ramp(t){t=Math.max(0,Math.min(1,t));var a=[43,43,49],b=[227,6,19];return'rgb('+a.map(function(v,i){return Math.round(v+(b[i]-v)*Math.pow(t,0.85))}).join(',')+')'}

  ${ASSISTS_JS(tq)}
  // the results with what each run was driven with (src/assists.js), once the day is over: until then the timing sheet
  // on the main page (the user, 20 Dec 2026)
  var OVER=new Date().toISOString().slice(0,10)>DATE;
  function getj(u){return fetch(u,{cache:'no-store'}).then(function(r){return r.json()})}
  Promise.all([getj('/api/stats?date='+DATE+'&slot='+SLOT),OVER?getj('/api/leaderboard?date='+DATE+'&slot='+SLOT).catch(function(){return null}):null])
    .then(function(a){render(a[0],a[1])});

  function results(app,b){
    app.appendChild(el('h2',null,${tq('Results')}));
    var es=(b&&b.entries)||[];if(!es.length){app.appendChild(el('p','empty',${tq('No finishers yet.')}));return}
    var box=el('div');app.appendChild(box);
    function draw(){box.innerHTML='';var flt=controllerFilter(es,'day',draw);if(flt)box.appendChild(flt);sheet(box,byController(es,'day'))}
    draw()}
  function sheet(box,rows){
    var tw=el('div','tablewrap'),t=el('table','results'),hr=el('tr');
    [[${tq('Pos')}],[${tq('Driver')}],[${tq('Time')}],[${tq('Gap')}],[${tq('Controller')},'ctlh'],[${tq('Assists')},'asth']].forEach(function(h){var th=el('th',h[1]||null,h[0]);
      if(h[1]==='asth')th.title=${tq('ABS · traction control · cockpit view. Lit: used (cockpit: driven in the cockpit view the whole way)')};hr.appendChild(th)});t.appendChild(hr);
    rows.forEach(function(x){var e=x.e,dnf=e.status==='dnf',tr=el('tr',x.pos===1?'p1':(dnf?'dnf':''));tr.appendChild(el('td','pos',dnf?'–':String(x.pos)));
      var n=el('td','drv'),a=el('a',null,e.name||'?');a.href='/d/'+e.steamId;flag(n,e.country);n.appendChild(a);tr.appendChild(n);
      var tm=el('td');if(dnf){tm.textContent=${tq('DNF')};tm.title=e.reason||''}else{var ta=el('a',null,fmt(e.totalMs));ta.href='/run/'+e.runId;tm.appendChild(ta)}tr.appendChild(tm);
      tr.appendChild(el('td',null,dnf||x.pos===1||x.gap==null?'':'+'+(x.gap/1000).toFixed(3)));
      tr.appendChild(controllerIcon(e.assists));tr.appendChild(assistIcons(e.assists));t.appendChild(tr)});
    tw.appendChild(t);box.appendChild(tw)}

  function render(d,board){
    var app=$('app');app.innerHTML='';
    if(d.error){app.appendChild(el('p','empty',${tq('No stage for this day.')}));return}
    var ch=d.challenge;document.title=(ch.menuName||ch.stageName||ch.track)+' · '+${tq('Stage statistics')};
    var p=el('div','plate');p.appendChild(el('span','ss','SS'+ch.slot));
    p.appendChild(el('span','where',[TD(ch.rally),TD(ch.surface),(d.lengthM/1000).toFixed(2)+' km',FDATE(DATE+'T00:00:00Z',{utc:true,year:true})].filter(Boolean).join('  ·  ')));
    app.appendChild(p);app.appendChild(el('h1',null,ch.menuName||ch.stageName||ch.track));
    var spec=el('div','spec');[[${tq('Car')},ch.car+(ch.carClass?' · '+ch.carClass:'')],[${tq('Weather')},TD(ch.weatherLabel)],[${tq('Start')},TD(ch.timeLabel)]].forEach(function(x){
      var s=el('span');s.appendChild(document.createTextNode(x[0]+'  '));s.appendChild(el('b',null,x[1]||'–'));spec.appendChild(s)});app.appendChild(spec);
    if(EARTH[ch.track]){   // today's: live drivers on it; earlier days: the stage on its own
      var today=new Date().toISOString().slice(0,10)===DATE;
      var a=el('a','sat',${tq('On the satellite map ›')});a.href=today?'/lab/map?ss='+SLOT:'/lab/map?stage='+encodeURIComponent(ch.track);
      a.appendChild(el('i',null,${tq('EXPERIMENTAL')}));app.appendChild(a)}

    // ---- records
    app.appendChild(el('h2',null,${tq('Records')}));
    var R=d.records,tiles=el('div','tiles');
    function tile(k,v,unit,text,x){var t=el('div','tile');t.appendChild(el('div','k',k));var vv=el('div','v',v);if(unit)vv.appendChild(el('small',null,unit));t.appendChild(vv);
      t.appendChild(who(el('div','who'),x,text));tiles.appendChild(t)}
    tile(${tq('Fastest')},R.fastest?fmt(R.fastest.totalMs):'–','',R.fastest?R.fastest.name:${tq('No finishers yet')},R.fastest);
    tile(${tq('Top speed')},R.topSpeed?Math.round(R.topSpeed.kmh):'–','km/h',R.topSpeed?R.topSpeed.name+' · '+F(${tq('at km {0}')},R.topSpeed.km.toFixed(1)):'',R.topSpeed);
    tile(${tq('Winning average')},R.avgSpeed!=null?R.avgSpeed.toFixed(1):'–','km/h',R.fastest?R.fastest.name:'',R.fastest);
    tile(${tq('Longest flat out')},R.longestFlatOut?(R.longestFlatOut.ms/1000).toFixed(1):'–','s',R.longestFlatOut?R.longestFlatOut.name+' · '+F(${tq('from km {0}')},R.longestFlatOut.km.toFixed(1)):'',R.longestFlatOut);
    tile(${tq('Ideal run')},R.ideal?fmt(R.ideal.ms):'–','',R.ideal&&R.ideal.gainMs!=null?F(${tq('best sections · −{0} s vs P1')},(R.ideal.gainMs/1000).toFixed(2)):${tq('best sections combined')});
    app.appendChild(tiles);
    var FL=d.field,fl=el('div','fieldline');
    [[${tq('drivers')},FL.drivers],[${tq('finished')},FL.finishers],[${tq('DNF')},FL.dnfs],[${tq('clean runs (no reset)')},FL.cleanRuns],[${tq('median')},fmt(FL.medianMs)]].forEach(function(x){
      var s=el('span');s.appendChild(el('b',null,String(x[1])));s.appendChild(document.createTextNode(' '+x[0]));fl.appendChild(s)});
    app.appendChild(fl);

    // ---- results, with each run's assists (the day over)
    if(OVER)results(app,board);

    // ---- speed map
    app.appendChild(el('h2',null,${tq('Where it is fast')}));
    var g2=el('div','grid2');var mapCol=el('div');var mapBox=el('div','speedmap');mapCol.appendChild(mapBox);g2.appendChild(mapCol);var side=el('div','side');g2.appendChild(side);app.appendChild(g2);
    var segs=d.speedMap.filter(function(s){return s.avg!=null});
    if(!segs.length){mapBox.appendChild(el('p','empty',${tq('The speed map appears with the first finished run.')}))}
    else drawSpeedMap(mapBox,ch.route,d.speedMap,side,(d.air&&d.air.spots)||[],EARTH[ch.track]);

    // ---- jumps
    app.appendChild(el('h2',null,${tq('Jumps')}));
    var A=d.air||{};
    if(!A.runsWithData){app.appendChild(el('p','empty',${tq('Jumps are measured by app version 0.11 and newer. They appear here with the first run from it.')}))}
    else{
      var jt=el('div','tiles jtiles');
      function jtile(k,v,unit,text,x){var t=el('div','tile');t.appendChild(el('div','k',k));var vv=el('div','v',v);if(unit)vv.appendChild(el('small',null,unit));t.appendChild(vv);
        t.appendChild(who(el('div','who'),x,text));jt.appendChild(t)}
      var LJ=A.longestJump,MA=A.mostAirtime;
      jtile(${tq('Longest jump')},LJ?(LJ.ms/1000).toFixed(2):'–','s',LJ?LJ.name+' · km '+LJ.km.toFixed(2)+' · '+Math.round(LJ.kmh)+' km/h':${tq('No jumps yet')},LJ);
      jtile(${tq('Most airtime in a run')},MA?(MA.ms/1000).toFixed(2):'–','s',MA?MA.name+' · '+P(${tqp('{0} jump', '{0} jumps')},MA.count):'',MA);
      jtile(${tq('Jump spots')},String((A.spots||[]).length),'',(A.spots||[]).length?${tq('places where most drivers fly')}:'');
      app.appendChild(jt);
      if((A.spots||[]).length){
        var tw=el('div','tablewrap'),tb=el('table'),hr=el('tr');[${tq('Spot')},${tq('Where')},${tq('Drivers in the air')},${tq('Average airtime')},${tq('Longest')}].forEach(function(h){hr.appendChild(el('th',null,h))});tb.appendChild(hr);
        A.spots.forEach(function(s,i){var tr=el('tr');tr.appendChild(el('td',null,'J'+(i+1)));tr.appendChild(el('td',null,'km '+(s.m/1000).toFixed(2)));
          tr.appendChild(el('td',null,String(s.drivers)));tr.appendChild(el('td',null,(s.avgMs/1000).toFixed(2)+' s'));
          var b=el('td');b.appendChild(document.createTextNode((s.best.ms/1000).toFixed(2)+' s  ·  '));who(b,{tag:s.best.tag},s.best.name);tr.appendChild(b);tb.appendChild(tr)});
        tw.appendChild(tb);app.appendChild(tw);
      }
    }

    // ---- spread of finishing times
    app.appendChild(el('h2',null,${tq('The field')}));
    var T=FL.totals;
    if(T.length<1){app.appendChild(el('p','empty',${tq('No finishers yet.')}))}
    else{
      var sp=el('div','spread'),lo=T[0].totalMs,hi=Math.max(lo+1000,T[T.length-1].totalMs);
      function X(ms){return 2+96*(ms-lo)/(hi-lo)}
      if(FL.medianMs!=null&&T.length>2){var md=el('div','med');md.style.left=X(FL.medianMs)+'%';md.appendChild(el('span',null,F(${tq('median {0}')},fmt(FL.medianMs))));sp.appendChild(md)}
      T.forEach(function(t,i){var dt=el('div','dot'+(i===0?' p1':''));dt.style.left=X(t.totalMs)+'%';dt.style.bottom=(14+(i%3)*14)+'px';
        dt.addEventListener('pointermove',function(e){showTip(e,'<b>'+fmt(t.totalMs)+'</b>  P'+t.rank+'  '+esc((t.tag?'['+t.tag.text+'] ':'')+t.name)+(t.penaltyMs>0?'  · +'+Math.round(t.penaltyMs/1000)+' s':''))});
        dt.addEventListener('pointerleave',hideTip);sp.appendChild(dt)});
      [[lo,'P1 '+fmt(lo)],[hi,'+'+((hi-lo)/1000).toFixed(1)+' s']].forEach(function(x){var tk=el('div','tick',x[1]);tk.style.left=X(x[0])+'%';sp.appendChild(tk)});
      app.appendChild(sp);app.appendChild(el('div',null,'')).style.height='24px';
    }

    // ---- sections
    app.appendChild(el('h2',null,${tq('Sections (tenths of the stage)')}));
    var S=d.sections;
    if(!S.table.length){app.appendChild(el('p','empty',${tq('No section times yet.')}))}
    else{
      var tw=el('div','tablewrap'),t=el('table'),hr=el('tr');hr.appendChild(el('th',null,${tq('Driver')}));
      for(var i=0;i<10;i++)hr.appendChild(el('th',null,'S'+(i+1)));hr.appendChild(el('th',null,${tq('Clock')}));t.appendChild(hr);
      var ir=el('tr','ideal');ir.appendChild(el('td',null,${tq('Best of everyone')}));
      S.best.forEach(function(b){var c=el('td','best',b?secs(b.ms):'–');if(b)c.title=b.name;ir.appendChild(c)});
      ir.appendChild(el('td',null,R.ideal?fmt(R.ideal.ms):'–'));t.appendChild(ir);
      S.table.forEach(function(r){var tr=el('tr'),n=el('td');who(n,r,r.name);tr.appendChild(n);
        r.durs.forEach(function(v,i){var b=S.best[i];tr.appendChild(el('td',b&&v===b.ms?'best':'',secs(v)))});
        var tot=r.durs.reduce(function(a,b){return b==null?a:a+b},0);tr.appendChild(el('td',null,fmt(tot)));t.appendChild(tr)});
      tw.appendChild(t);app.appendChild(tw);
    }
  }

  function drawSpeedMap(box,pts,segs,side,spots,g){
    // drawn as the stage is on Earth when it is lined up (g, earth.js), else in the game's own (mirrored) frame
    var Q=pts.map(earthScreen(g));
    var W=800,H=500,pad=30,mx=0,mz=0,i;for(i=0;i<Q.length;i++){mx+=Q[i][0];mz+=Q[i][1]}mx/=Q.length;mz/=Q.length;
    var a=earthAngle(Q,W,H,pad,!!g),c=Math.cos(a),s=Math.sin(a);
    function rot(p){return[(p[0]-mx)*c-(p[1]-mz)*s,(p[0]-mx)*s+(p[1]-mz)*c]}
    var R=Q.map(rot),x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;R.forEach(function(p){x0=Math.min(x0,p[0]);x1=Math.max(x1,p[0]);y0=Math.min(y0,p[1]);y1=Math.max(y1,p[1])});
    var k=Math.min((W-2*pad)/(x1-x0||1),(H-2*pad)/(y1-y0||1)),ox=(W-(x1-x0)*k)/2-x0*k,oy=(H-(y1-y0)*k)/2-y0*k;
    function PT(i){var r=R[i];return[r[0]*k+ox,r[1]*k+oy]}
    var cum=[0];for(i=1;i<pts.length;i++)cum.push(cum[i-1]+Math.hypot(pts[i][0]-pts[i-1][0],pts[i][1]-pts[i-1][1]));
    var vals=segs.filter(function(x){return x.avg!=null}).map(function(x){return x.avg});
    // colour scale from the 10th to the 90th percentile, so one crash or one straight doesn't flatten it
    var sorted=vals.slice().sort(function(a,b){return a-b});
    var vmin=sorted[Math.floor(sorted.length*0.1)],vmax=sorted[Math.min(sorted.length-1,Math.floor(sorted.length*0.9))];
    var svg=sv('svg',{viewBox:'0 0 '+W+' '+H,role:'img','aria-label':${tq('Stage map coloured by average speed')}});
    // casing
    var all=pts.map(function(_,j){var q=PT(j);return q[0].toFixed(1)+','+q[1].toFixed(1)}).join(' ');
    svg.appendChild(sv('polyline',{points:all,fill:'none',stroke:'#16161A','stroke-width':12,'stroke-linejoin':'round','stroke-linecap':'round'}));
    segs.forEach(function(sg){
      var idx=[];for(var j=0;j<pts.length;j++)if(cum[j]>=sg.from-2&&cum[j]<=sg.to+2)idx.push(j);
      if(idx.length<2)return;
      var line=idx.map(function(j){var q=PT(j);return q[0].toFixed(1)+','+q[1].toFixed(1)}).join(' ');
      var col=sg.avg==null?'#2B2B31':ramp((sg.avg-vmin)/((vmax-vmin)||1));
      var pl=sv('polyline',{points:line,fill:'none',stroke:col,'stroke-width':5,'stroke-linecap':'round','stroke-linejoin':'round'});
      var hit=sv('polyline',{points:line,fill:'none',stroke:'transparent','stroke-width':22});
      hit.addEventListener('pointermove',function(e){showTip(e,'km <b>'+(sg.from/1000).toFixed(2)+'–'+(sg.to/1000).toFixed(2)+'</b> · '+F(${tq('average {0}')},'<b>'+(sg.avg==null?'–':Math.round(sg.avg))+' km/h</b>')+(sg.max?' · '+F(${tq('fastest {0} ({1})')},Math.round(sg.max),esc(sg.maxBy)):''));pl.setAttribute('stroke-width',8)});
      hit.addEventListener('pointerleave',function(){hideTip();pl.setAttribute('stroke-width',5)});
      svg.appendChild(pl);svg.appendChild(hit);
    });
    // jump spots: a ring and a label
    (spots||[]).forEach(function(sp,n){var j=0;while(j<cum.length-1&&cum[j]<sp.m)j++;var q=PT(j);
      svg.appendChild(sv('circle',{cx:q[0],cy:q[1],r:8,fill:'none',stroke:'#F4F4F5','stroke-width':1.5}));
      var tx=sv('text',{x:q[0]+12,y:q[1]-8,fill:'#F4F4F5','font-size':13,'font-family':'Barlow Condensed','font-weight':600});tx.textContent='J'+(n+1);svg.appendChild(tx)});
    var A=PT(0),Z=PT(pts.length-1);
    svg.appendChild(sv('circle',{cx:A[0],cy:A[1],r:5,fill:'#F4F4F5'}));
    var fin=sv('g',{transform:'translate('+(Z[0]-7)+','+(Z[1]-7)+')'});fin.appendChild(sv('rect',{width:14,height:14,fill:'#F4F4F5'}));
    fin.appendChild(sv('rect',{width:7,height:7,fill:'#0A0A0B'}));fin.appendChild(sv('rect',{x:7,y:7,width:7,height:7,fill:'#0A0A0B'}));svg.appendChild(fin);
    box.appendChild(svg);
    var lg=el('div','legend');lg.appendChild(el('span',null,Math.round(vmin)+' km/h'));lg.appendChild(el('i'));lg.appendChild(el('span',null,F(${tq('{0} km/h average')},Math.round(vmax))));
    box.parentNode.appendChild(lg);
    // fastest and slowest parts
    var ranked=segs.filter(function(x){return x.avg!=null}).slice().sort(function(a,b){return b.avg-a.avg});
    side.appendChild(el('p',null,${tq('Average speed of every finisher through each part of the stage. Hover the road for details.')}));
    var fs=el('div','fastslow');
    [[${tq('Fastest part')},ranked[0]],[${tq('Slowest part')},ranked[ranked.length-1]]].forEach(function(x){if(!x[1])return;var r=el('div');r.appendChild(el('span',null,x[0]+' · km '+(x[1].from/1000).toFixed(1)));r.appendChild(el('b',null,Math.round(x[1].avg)+' km/h'));fs.appendChild(r)});
    side.appendChild(fs);
  }
})();
</script>
</body>
</html>`;
}
