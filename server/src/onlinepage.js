// /stats: COMMUNITY's Stats, how many have ACR Daily open and how many are on a stage (src/onlinechart.js; the user, 30 Dec 2026).
// GET /api/online?days=1|7|30|365: the admin's numbers (src/presence.js adminOnline), for everyone; no names in them.

import { shell } from './leaguepages.js';
import { t, tq } from './i18n.js';
import { ONLINE_CSS, onlineJs } from './onlinechart.js';

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

export function onlinePage(env) {
  return shell(`${esc(t('Stats'))} · ACR Daily`, `<style>${ONLINE_CSS}.stt{padding:34px 0 40px}.stt h1{margin-bottom:14px}.stt .plot h3{color:var(--fg)}</style><div class="stt"><div class="kick">${esc(t('Community'))}</div><h1>${esc(t('Stats'))}</h1>
  <div id="online"></div></div>`, `account();
${onlineJs(tq, 'LOC')}
(function(){var b=document.getElementById('online'),v=onlineView(b,{load:function(d){return fetch('/api/online?days='+d).then(function(r){if(!r.ok)throw new Error();return r.json()})},
  failed:function(){if(!b.firstChild)b.textContent=${tq('The numbers could not be read. Try again in a moment.')}}});v.load();
  // (left open: the newest count by itself)
  setInterval(function(){if(!document.hidden)v.load()},300000)})();`, env, { title: t('Stats'), desc: t('How many are driving right now') });
}
