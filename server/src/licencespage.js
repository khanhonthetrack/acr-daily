// /career/licences (and /career): CAREER > LICENCES on the website (src/licences.js): the five licences, Rookie to
// World, each test with what it teaches, its stage, car and conditions, its medal times, my best, and its board
// (opened on a click). Driven in the app (the game's CAREER tab): the stage is made on the driver's PC.

import { shell } from './leaguepages.js';
import { t, tq } from './i18n.js';

const CSS = `<style>
.car{max-width:1100px}
.carban{position:relative;overflow:hidden;padding:26px 28px 22px;border:1px solid var(--line);
  background:linear-gradient(90deg,rgba(10,10,11,.96) 0%,rgba(10,10,11,.85) 50%,rgba(10,10,11,.35) 100%),url(/remix/banner.webp) center/cover no-repeat #111}
.carban h1{margin:6px 0 0;font:700 60px/1 'Barlow Condensed',sans-serif;letter-spacing:.02em}
.carban p{max-width:640px;color:var(--fg2);font-size:16px;line-height:1.5;margin:10px 0 0}
.carban .cite{margin-top:14px;font-size:12px;color:var(--fg3)}.carban .cite a{color:var(--fg2)}
.ltabs{display:flex;gap:4px;margin:22px 0 14px;border-bottom:1px solid var(--line);flex-wrap:wrap}
.ltabs button{background:none;border:0;border-bottom:3px solid transparent;color:var(--fg2);padding:10px 14px;cursor:pointer;
  font:600 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase}
.ltabs button.on{color:var(--fg);border-bottom-color:var(--acc)}.ltabs button i{font-style:normal;color:var(--fg3);margin-left:6px}
.labout{color:var(--fg2);line-height:1.5;margin:0 0 16px;max-width:760px}
.lprog{font:600 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:var(--fg2);margin-bottom:14px}
.lt{border:1px solid var(--line);background:var(--panel);margin-bottom:10px}
.lt .h{display:grid;grid-template-columns:60px 1fr auto;gap:14px;align-items:center;padding:12px 14px;cursor:pointer}
.lt .no{font:700 26px/1 'Barlow Condensed',sans-serif;color:var(--fg3)}
.lt .tt{font:700 21px/1.1 'Barlow Condensed',sans-serif;text-transform:uppercase;letter-spacing:.02em}
.lt .fo{color:var(--acct,#FF4655);font:600 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;margin-bottom:4px}
.lt .ln{color:var(--fg2);font-size:13px;margin-top:4px}
.lt .md{display:flex;gap:6px;align-items:center}
.lt .b{display:none;padding:0 14px 14px 88px;border-top:1px solid var(--line)}.lt.open .b{display:block}
@media(max-width:620px){.lt .b{padding-left:14px}.lt .h{grid-template-columns:40px 1fr}.lt .md{grid-column:2}}
.lt .ob{font-weight:600;margin:12px 0 6px}.lt .le{color:var(--fg2);line-height:1.5;margin:0 0 10px}
.lt .nt{font-family:ui-monospace,monospace;font-size:12px;color:var(--fg3);margin-bottom:10px}
.medal{display:inline-block;min-width:64px;text-align:center;padding:4px 7px;font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;
  text-transform:uppercase;border:1px solid var(--line2);color:var(--fg2)}
.medal.gold{background:#FFD60A;color:#1A1400;border-color:#FFD60A}.medal.silver{background:#C9CED6;color:#111;border-color:#C9CED6}
.medal.bronze{background:#C8814A;color:#140A02;border-color:#C8814A}.medal.mine{outline:2px solid var(--fg)}
.lb{width:100%;border-collapse:collapse;margin-top:6px}.lb td,.lb th{border-top:1px solid var(--line);padding:6px 8px 6px 0;text-align:left;font-size:14px}
.lb th{color:var(--fg2);font-weight:600;font-size:12px}.lb .r{text-align:right}
.soon{border:1px dashed var(--line2);padding:22px;color:var(--fg2);text-align:center}
</style>`;

export function licencesPage(env) {
  return shell(t('Licences') + ' · ' + t('Career') + ' · ACR Daily', `${CSS}
  <div class="car"><div class="carban"><div class="kick">${t('Career')}</div><h1>${t('Licences')}</h1>
  <p>${t('Learn rallying one skill at a time. Each licence is a set of short stages, each with its own car and conditions and one thing to learn. Bronze or better on every test earns the licence and opens the next one.')}</p>
  <p>${t('Driven in the app: CAREER › LICENCES. Each stage is made on your PC by ACR Remixer from the road written as pace notes; the first time takes a minute or two.')}</p>
  <div class="cite">${t('Stages by')} <a href="https://github.com/vale981/acr-remixer" rel="noopener" target="_blank">ACR Remixer</a> (hiro98 &amp; contributors, GPL-3.0-or-later)</div></div>
  <div class="ltabs" id="tabs"></div><div id="body"><div class="empty">${t('Loading…')}</div></div></div>`, `
  navOn('ranked');
  var D=null,SEL=null,OPEN={};
  function mm(ms){if(ms==null)return '–';var s=ms/1000,m=Math.floor(s/60);s=s-m*60;return m+':'+(s<10?'0':'')+s.toFixed(1)}
  function medalName(m){return m==='gold'?${tq('Gold')}:m==='silver'?${tq('Silver')}:m==='bronze'?${tq('Bronze')}:''}
  function tabs(){var b=$('tabs');b.innerHTML='';D.licences.forEach(function(l){var x=el('button',l.id===SEL?'on':'',l.name);
    if(l.earned)add(x,el('i',null,'✓'));else if(l.comingSoon)add(x,el('i',null,${tq('soon')}));else if(l.passed)add(x,el('i',null,l.passed+'/'+l.total));
    x.onclick=function(){SEL=l.id;tabs();body()};b.appendChild(x)})}
  function medals(o){var w=el('div','md');['gold','silver','bronze'].forEach(function(m){var s=el('span','medal '+m+((o.me&&o.me.medal===m)?' mine':''),o.medals?mm(o.medals[m]):medalName(m));
    s.title=medalName(m)+(o.medals?'':' · '+${tq('times once the stage has been made')});w.appendChild(s)});return w}
  function board(o,box){box.innerHTML='';add(box,el('div','note',${tq('Loading…')}));
    api('/api/licences/board?test='+o.test).then(function(b){box.innerHTML='';if(!b.entries.length){add(box,el('p','note',${tq('No times yet. Be the first.')}));return}
      var tb=el('table','lb');add(tb,add(el('tr'),el('th',null,'#'),el('th',null,${tq('Driver')}),el('th',null,${tq('Medal')}),el('th','r',${tq('Time')}),el('th','r',${tq('Gap')})));
      b.entries.slice(0,50).forEach(function(e){var d=el('td');var a=el('a',null,e.name||'?');a.href='/d/'+e.steamId;d.appendChild(a);
        add(tb,add(el('tr'),el('td',null,String(e.rank)),d,add(el('td'),e.medal?el('span','medal '+e.medal,medalName(e.medal)):el('span','note','–')),
          el('td','r',mm(e.totalMs)),el('td','r',e.gapMs?'+'+(e.gapMs/1000).toFixed(1):'')))});box.appendChild(tb)},function(e){box.innerHTML='';add(box,el('p','note',e.message))})}
  function test(o){var c=el('div','lt'+(OPEN[o.test]?' open':''));var h=el('div','h');
    add(h,el('div','no',o.code),add(el('div'),el('div','fo',o.focus),el('div','tt',o.title),
      el('div','ln',[TD(o.rally),o.stageName,o.car,[o.weatherLabel,o.timeLabel].filter(Boolean).join(', ')].join(' · ')+(o.lengthM?' · '+km(o.lengthM):''))),medals(o));
    var b=el('div','b');var bb=el('div');
    add(b,el('div','ob',o.objective),el('p','le',o.learn),el('div','nt',${tq('Pace notes:')}+' '+o.notes),
      el('div','note',(o.me?F(${tq('Your best: {0} · {1} runs')},mm(o.me.bestMs),o.me.runs)+(o.me.medal?' · '+medalName(o.me.medal):''):${tq('Not driven yet.')})+' · '+F(${tq('{0} drivers')},o.drivers)),bb);
    h.onclick=function(){OPEN[o.test]=!OPEN[o.test];c.className='lt'+(OPEN[o.test]?' open':'');if(OPEN[o.test])board(o,bb)};
    if(OPEN[o.test])board(o,bb);add(c,h,b);return c}
  function body(){var p=$('body');p.innerHTML='';var l=D.licences.filter(function(x){return x.id===SEL})[0];if(!l)return;
    add(p,el('p','labout',l.about));
    if(l.comingSoon){add(p,el('div','soon',${tq('Its tests are coming soon.')}));return}
    add(p,el('div','lprog',l.earned?(l.gold?${tq('Earned · all gold')}:${tq('Earned')}):F(${tq('{0} of {1} passed · {2} gold')},l.passed,l.total,l.golds)+(l.open?'':' · '+${tq('opens once the licence before it is earned')})));
    l.tests.forEach(function(o){p.appendChild(test(o))})}
  account().then(function(){return api('/api/licences')}).then(function(j){D=j;SEL=(j.licences.filter(function(l){return l.open&&!l.earned})[0]||j.licences[0]).id;tabs();body()})
    .catch(function(e){$('body').innerHTML='';add($('body'),el('div','empty',e.message))});
  `, env);
}
