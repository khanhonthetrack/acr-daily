// /career/licences (and /career): CAREER > LICENCES on the website (src/licences.js): the five licences, Rookie to
// World, each test with what it teaches, its stage, car and conditions, its medal times, my best, and its board
// (opened on a click). Driven in the app (the game's CAREER tab): the stage is made on the driver's PC.

import { shell } from './leaguepages.js';
import { t, tq } from './i18n.js';

const CSS = `<style>
.car{max-width:1180px}
.carban{position:relative;overflow:hidden;padding:26px 28px 22px;border:1px solid #2b2b31;
  background:linear-gradient(90deg,#000 0%,rgba(0,0,0,.88) 50%,rgba(0,0,0,.4) 100%),url(/remix/banner.webp) center/cover no-repeat #000}
.carban h1{margin:6px 0 0;font:700 64px/1 'Barlow Condensed',sans-serif;letter-spacing:.02em;text-transform:uppercase}
.carban p{max-width:680px;color:var(--fg2);font-size:16px;line-height:1.5;margin:10px 0 0}
.carban .cite{margin-top:14px;font-size:12px;color:var(--fg3)}.carban .cite a{color:var(--fg2)}
.lics{display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin:20px 0 6px}
@media(max-width:820px){.lics{grid-template-columns:repeat(2,1fr)}}
.lic{background:#000;border:1px solid #2b2b31;color:#f4f4f5;padding:12px 14px 12px;cursor:pointer;text-align:left;display:grid;
  grid-template-columns:auto 1fr;gap:0 12px;align-items:center;font:inherit}
.lic:hover{background:#1c1c21}.lic.on{background:#f4f4f5;color:#000;border-color:#f4f4f5}
.lic b{font:700 46px/1 'Barlow Condensed',sans-serif;grid-row:span 2}
.lic span{font:700 21px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;text-transform:uppercase}
.lic i{font:600 13px/1.2 'Barlow Condensed',sans-serif;font-style:normal;letter-spacing:.1em;text-transform:uppercase;color:#85858e}
.lic.on i{color:#52525b}.lic .bar{grid-column:1/-1;height:4px;margin-top:10px;background:#2b2b31}.lic.on .bar{background:#d4d4d8}
.lic .bar u{display:block;height:4px;background:#f4f4f5}.lic.on .bar u{background:#000}.lic.earned .bar u{background:#30d158}
.labout{color:var(--fg2);line-height:1.5;margin:14px 0 6px;max-width:800px}
.lprog{font:600 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#85858e;margin:16px 0 10px}
.lwrap{display:grid;grid-template-columns:auto 1fr;gap:22px;align-items:start}
@media(max-width:980px){.lwrap{grid-template-columns:1fr}}
.grid{display:grid;grid-template-columns:repeat(5,112px);gap:8px}
@media(max-width:620px){.grid{grid-template-columns:repeat(3,1fr)}}
.grid h4{margin:0 0 2px;font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.06em;white-space:nowrap;overflow:hidden;text-transform:uppercase;color:#d4d4d8}
.gcol{display:flex;flex-direction:column;gap:8px}
.tile{background:#000;border:1px solid #2b2b31;color:#f4f4f5;height:108px;padding:8px 10px;cursor:pointer;display:flex;flex-direction:column;text-align:left;font:inherit}
.tile:hover{background:#1c1c21}.tile.on{background:#f4f4f5;color:#000;border-color:#f4f4f5}
.tile b{font:700 36px/1 'Barlow Condensed',sans-serif}.tile span{font:600 12px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.04em;
  text-transform:uppercase;color:#a1a1aa;margin-top:2px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.tile.on span{color:#3f3f46}
.slots{display:flex;gap:4px;margin-top:auto}.slots i{width:16px;height:7px;border:1px solid #3a3a44}
.slots i.bronze{background:#C8814A;border-color:#C8814A}.slots i.silver{background:#C9CED6;border-color:#C9CED6}.slots i.gold{background:#FFD60A;border-color:#FFD60A}
.sheet{border:1px solid #2b2b31;background:#000}
.sheet .top{margin:0;border-top:0;padding:18px 20px 16px;border-bottom:1px solid #2b2b31;background:linear-gradient(90deg,#000,rgba(0,0,0,.6)),var(--pic,none) center/cover #000}
.sheet .no{display:inline-block;background:#f4f4f5;color:#000;font:700 26px/1 'Barlow Condensed',sans-serif;padding:4px 10px;margin-right:12px}
.sheet .fo{font:600 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase}
.sheet h2{margin:12px 0 0;font:700 40px/1 'Barlow Condensed',sans-serif;text-transform:uppercase}
.sheet .in{padding:16px 20px 18px}.sheet .k{font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#85858e}
.sheet .ob{font-weight:600;font-size:18px;margin:6px 0 8px}.sheet .le{color:var(--fg2);line-height:1.5;margin:0 0 12px}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;border:1px solid #2b2b31;padding:10px 14px;margin-bottom:8px}
@media(max-width:620px){.stats{grid-template-columns:1fr 1fr}}.stats div div{font-weight:600;margin-top:4px}
.nt{font:600 13px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.06em;color:#85858e;margin-bottom:12px}
.tgts{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}@media(max-width:620px){.tgts{grid-template-columns:1fr 1fr}}
.tgt{border:1px solid #2b2b31;padding:8px 12px}.tgt .t{font:700 26px/1.1 'Barlow Condensed',sans-serif}
.tgt .k:before{content:'';display:inline-block;width:10px;height:10px;margin-right:6px;background:var(--m)}
.tgt.got{border:2px solid var(--m)}.tgt.me{background:#f4f4f5;color:#000}.tgt.me .k{color:#52525b}.tgt.me .k:before{display:none}
.medal{display:inline-block;min-width:60px;text-align:center;padding:3px 6px;font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;
  text-transform:uppercase;border:1px solid var(--line2);color:var(--fg2)}
.medal.gold{background:#FFD60A;color:#1A1400;border-color:#FFD60A}.medal.silver{background:#C9CED6;color:#111;border-color:#C9CED6}
.medal.bronze{background:#C8814A;color:#140A02;border-color:#C8814A}
.lb{width:100%;border-collapse:collapse;margin-top:6px}.lb td,.lb th{border-top:1px solid #1f1f23;padding:6px 8px 6px 0;text-align:left;font-size:14px}
.lb th{color:var(--fg2);font-weight:600;font-size:12px}.lb .r{text-align:right}
.stabs{display:grid;grid-template-columns:1fr 1fr;border-bottom:1px solid #2b2b31}
.stabs button{background:#000;color:#85858e;border:0;border-right:1px solid #2b2b31;padding:12px 10px;cursor:pointer;
  font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;text-transform:uppercase}
.stabs button:last-child{border-right:0}.stabs button:hover{color:#f4f4f5}.stabs button.on{background:#f4f4f5;color:#000}
.soon{border:1px solid #2b2b31;background:#000;padding:30px;color:#85858e;text-align:center;font:700 20px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase}
</style>`;

export function licencesPage(env) {
  return shell(t('Licences') + ' · ' + t('Career') + ' · ACR Daily', `${CSS}
  <div class="car"><div class="carban"><div class="kick">${t('Career')}</div><h1>${t('Licences')}</h1>
  <p>${t('Learn rallying one skill at a time. Each licence is a set of short stages, each with its own car and conditions and one thing to learn. Gold on every test earns the licence and opens the next one.')}</p>
  <p>${t('Driven in the app: CAREER › LICENCES. Each stage is made on your PC by ACR Remixer from the road written as pace notes; the first time takes a minute or two.')}</p>
  <div class="cite">${t('Stages by')} <a href="https://github.com/vale981/acr-remixer" rel="noopener" target="_blank">ACR Remixer</a> (hiro98 &amp; contributors, GPL-3.0-or-later)</div></div>
  <div class="lics" id="tabs"></div><div id="body"><div class="empty">${t('Loading…')}</div></div></div>`, `
  var D=null,SEL=null,PICK={},PANE='desc';var RK={bronze:1,silver:2,gold:3};
  function mm(ms){if(ms==null)return '–';var s=ms/1000,m=Math.floor(s/60);s=s-m*60;return m+':'+(s<10?'0':'')+s.toFixed(1)}
  function medalName(m){return m==='gold'?${tq('Gold')}:m==='silver'?${tq('Silver')}:m==='bronze'?${tq('Bronze')}:''}
  function pad2(n){return (n<10?'0':'')+n}
  function tabs(){var b=$('tabs');b.innerHTML='';D.licences.forEach(function(l){
    var st=l.earned?(l.gold?${tq('Earned · all gold')}:${tq('Earned')}):l.comingSoon?${tq('Soon')}:!l.open?${tq('Locked')}:(l.passed||0)+' / '+l.total;
    var x=el('button','lic'+(l.id===SEL?' on':'')+(l.earned?' earned':''));add(x,el('b',null,l.name.charAt(0)),el('span',null,l.name),el('i',null,st));
    var bar=el('div','bar'),u=el('u');u.style.width=(l.total?Math.round(100*(l.passed||0)/l.total):0)+'%';bar.appendChild(u);x.appendChild(bar);
    x.onclick=function(){SEL=l.id;tabs();body()};b.appendChild(x)})}
  function slots(m){var s=el('div','slots');['bronze','silver','gold'].forEach(function(k){s.appendChild(el('i',(RK[m]||0)>=RK[k]?k:''))});return s}
  function board(o,box){box.innerHTML='';add(box,el('div','note',${tq('Loading…')}));
    api('/api/licences/board?test='+o.test).then(function(b){box.innerHTML='';add(box,el('div','k',${tq('Leaderboard')}));if(!b.entries.length){add(box,el('p','note',${tq('No times yet. Be the first.')}));return}
      var tb=el('table','lb');add(tb,add(el('tr'),el('th',null,'#'),el('th',null,${tq('Driver')}),el('th',null,${tq('Medal')}),el('th','r',${tq('Time')}),el('th','r',${tq('Gap')})));
      b.entries.slice(0,50).forEach(function(e){var d=el('td');var a=el('a',null,e.name||'?');a.href='/d/'+e.steamId;d.appendChild(a);
        add(tb,add(el('tr'),el('td',null,String(e.rank)),d,add(el('td'),e.medal?el('span','medal '+e.medal,medalName(e.medal)):el('span','note','–')),
          el('td','r',mm(e.totalMs)),el('td','r',e.gapMs?'+'+(e.gapMs/1000).toFixed(1):'')))});box.appendChild(tb)},function(e){box.innerHTML='';add(box,el('p','note',e.message))})}
  function stat(k,v){return add(el('div'),el('div','k',k),el('div',null,v||'–'))}
  function sheet(o){var c=el('div','sheet'),top=el('div','top');
    add(top,add(el('div'),el('span','no',pad2(o.no)),el('span','fo',o.focus)),el('h2',null,o.title));
    var me=o.me||{},sec=o.section,timed=sec?Math.round(sec[1]-sec[0])+' m':(o.sectionM?'~'+o.sectionM+' m':'');
    var tg=el('div','tgts');['gold','silver','bronze'].forEach(function(k){var x=el('div','tgt'+((RK[me.medal]||0)>=RK[k]?' got':''));x.style.setProperty('--m',k==='gold'?'#FFD60A':k==='silver'?'#C9CED6':'#C8814A');
      add(x,el('div','k',medalName(k)),el('div','t',o.medals?mm(o.medals[k]):'–'));tg.appendChild(x)});
    add(tg,add(el('div','tgt me'),el('div','k',${tq('Your best')}),el('div','t',me.bestMs?mm(me.bestMs):'–')));
    var inn=el('div','in');
    if(PANE==='board'){add(inn,tg);
      var bb=el('div');bb.style.marginTop='16px';inn.appendChild(bb);board(o,bb)}
    else add(inn,el('div','k',${tq('Objective')}),el('div','ob',o.objective),el('p','le',o.learn),
      add(el('div','stats'),stat(${tq('Car')},o.car),stat(${tq('Conditions')},[o.weatherLabel,o.timeLabel].filter(Boolean).join(', ')),stat(${tq('Stage')},TD(o.rally)+' · '+o.stageName),stat(${tq('Timed section')},timed)),
      el('div','nt',${tq('PACE NOTES')}+'  '+o.notes),tg,
      el('div','note',(me.runs?F(${tq('{0} runs')},me.runs)+' · ':'')+F(${tq('{0} drivers')},o.drivers)+' · '+${tq('Only the section after the run-up is timed; a run with a respawn does not count. Gold on every test earns the licence. Driven in the app: CAREER › LICENCES.')}));
    var tb=el('div','stabs');[['desc',${tq('Description')}],['board',${tq('Leaderboard')}]].forEach(function(p){var x=el('button',PANE===p[0]?'on':'',p[1]);
      x.onclick=function(){PANE=p[0];body()};tb.appendChild(x)});
    add(c,top,tb,inn);return c}
  function body(){var p=$('body');p.innerHTML='';var l=D.licences.filter(function(x){return x.id===SEL})[0];if(!l)return;
    add(p,el('p','labout',l.about));
    if(l.comingSoon){add(p,el('div','soon',${tq('Its tests are coming soon.')}));return}
    add(p,el('div','lprog',l.earned?(l.gold?${tq('Earned · all gold')}:${tq('Earned')}):F(${tq('{0} of {1} passed · {2} gold')},l.passed,l.total,l.golds)+(l.open?'':' · '+${tq('opens once the licence before it is earned')})));
    var pick=PICK[l.id]||(l.tests.filter(function(t){return !(t.me&&t.me.medal)})[0]||l.tests[0]).test;PICK[l.id]=pick;
    var g=el('div','grid'),rallies=[];l.tests.forEach(function(t){if(rallies.indexOf(t.rally)<0)rallies.push(t.rally)});
    rallies.forEach(function(r){var cc=el('div','gcol');add(cc,el('h4',null,TD(r)));l.tests.filter(function(t){return t.rally===r}).forEach(function(t){
      var x=el('button','tile'+(t.test===pick?' on':''));add(x,el('b',null,pad2(t.no)),el('span',null,t.title),slots(t.me&&t.me.medal));
      x.onclick=function(){PICK[l.id]=t.test;body()};cc.appendChild(x)});g.appendChild(cc)});
    var w=el('div','lwrap');add(w,g,sheet(l.tests.filter(function(t){return t.test===pick})[0]));p.appendChild(w)}
  account().then(function(){return api('/api/licences')}).then(function(j){D=j;SEL=(j.licences.filter(function(l){return l.open&&!l.earned})[0]||j.licences[0]).id;tabs();body()})
    .catch(function(e){$('body').innerHTML='';add($('body'),el('div','empty',e.message))});
  `, env);
}
