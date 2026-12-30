// /stats: COMMUNITY's Stats: how many are online and on a stage (src/onlinechart.js), then ACR Daily in numbers: players, countries, stages
// (src/playerstats.js). The user, 30 Dec 2026. GET /api/online?days=1|7|30|365 (src/presence.js adminOnline) and /api/numbers: no names in them.

import { shell } from './leaguepages.js';
import { t, tq } from './i18n.js';
import { COUNTRY_JS } from './driverpages.js';
import { ONLINE_CSS, onlineJs } from './onlinechart.js';

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

const CSS = `<style>${ONLINE_CSS}
.stt{padding:34px 0 40px}.stt h2{margin:34px 0 12px}.stt .plot h3{color:var(--fg)}
.stt .cts{border:1px solid var(--line);background:var(--panel);padding:14px 16px;margin-top:10px}.stt .cts h3{font:600 18px/1.2 'Barlow Condensed',sans-serif;margin:0;color:var(--fg);text-transform:none;letter-spacing:0}
.stt .cts p{color:var(--fg2);font-size:13px;margin:4px 0 10px}
.stt .ct{display:grid;grid-template-columns:18px minmax(90px,190px) 1fr 44px;gap:10px;align-items:center;padding:4px 0;font-size:14px}
.stt .ct .flagimg{margin:0}.stt .ct .nm{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.stt .ct .br{height:10px}.stt .ct .br i{display:block;height:100%;min-width:2px;background:#338ced;border-radius:0 4px 4px 0}
.stt .ct .vl{text-align:right;font-variant-numeric:tabular-nums}
@media (max-width:700px){.stt .ct{grid-template-columns:18px 112px 1fr 38px}}
</style>`;

export function onlinePage(env) {
  return shell(`${esc(t('Stats'))} · ACR Daily`, `${CSS}<div class="stt"><div class="kick">${esc(t('Community'))}</div><h1>${esc(t('Stats'))}</h1>
  <h2>${esc(t('Online'))}</h2><div id="online"></div>
  <div id="numbers" class="onl" hidden><h2>${esc(t('ACR Daily in numbers'))}</h2><div class="nums"></div><div id="growth"></div><div class="cts"></div></div></div>`, `account();
${COUNTRY_JS()}
${onlineJs(tq, 'LOC')}
(function(){var b=document.getElementById('online'),v=onlineView(b,{load:function(d){return fetch('/api/online?days='+d).then(function(r){if(!r.ok)throw new Error();return r.json()})},
  failed:function(){if(!b.firstChild)b.textContent=${tq('The numbers could not be read. Try again in a moment.')}}});v.load();
  // (left open: the newest count by itself)
  setInterval(function(){if(!document.hidden)v.load()},300000)})();
(function(){var box=document.getElementById('numbers'),N=null,wide=0;
  function n(x){return x.toLocaleString(LOC)}
  function grow(){var g=document.getElementById('growth');g.innerHTML='';if(N.growth.length>1)statPlot(g,${tq('Players over time')},N.growth,1,86400000,365,LOC);wide=box.clientWidth}
  function row(c){var r=el('div','ct');flag(r,c[0]);r.appendChild(el('span','nm',CNAME[c[0]]||c[0].toUpperCase()));var w=el('span','br'),i=el('i');i.style.width=100*c[1]/N.countries[0][1]+'%';w.appendChild(i);
    r.appendChild(w);r.appendChild(el('span','vl',n(c[1])));return r}
  fetch('/api/numbers').then(function(r){if(!r.ok)throw new Error();return r.json()}).then(function(j){N=j;box.hidden=false;var s=box.querySelector('.nums');
    [[j.players,${tq('players in total')}],[j.newWeek,${tq('new in the last 7 days')}],[j.driversWeek,${tq('finished a stage in the last 7 days')}],[j.countries.length,${tq('countries')}],
      [j.stages,${tq('stages finished')}],[j.hours,${tq('hours on the stages')}],[j.teams,${tq('teams')}]].forEach(function(x){var d=el('div','num');d.appendChild(el('b',null,n(x[0])));d.appendChild(el('span',null,x[1]));s.appendChild(d)});
    grow();var c=box.querySelector('.cts');if(!j.countries.length){c.hidden=true;return}
    c.appendChild(el('h3',null,${tq('Countries')}));c.appendChild(el('p',null,F(${tq('From the {0} players who have a flag.')},n(j.flags))));
    j.countries.slice(0,12).forEach(function(x){c.appendChild(row(x))});
    if(j.countries.length>12){var m=el('details');m.appendChild(el('summary',null,F(${tq('Show all {0}')},n(j.countries.length))));j.countries.slice(12).forEach(function(x){m.appendChild(row(x))});c.appendChild(m)}
  }).catch(function(){});
  addEventListener('resize',function(){if(N&&box.clientWidth!==wide)grow()})})();`, env, { title: t('Stats'), desc: t('Players online, countries and more') });
}
