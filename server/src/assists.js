// What a run was driven with: ABS, traction control and the cockpit camera, as the app's game mod read them while the
// stage clock ran (client acr_daily/assists.py). Kept as three characters (migrations/0096_run_assists.sql) and shown as
// icons, lit when used, on a daily's and a time trial stage's results once they are over (the user, 20 Dec 2026, after
// EA's F1 games' time trial boards). Since 0.2.31 a fourth character: steered with a wheel, a game pad or the keyboard
// (client controller.py), with an icon of its own and a filter on those results (the user, 25 Dec 2026).

export const ASSISTS = ['abs', 'tc', 'cockpit'];
export const CONTROLLERS = { wheel: 'w', gamepad: 'p', keyboard: 'k' };

/** The app's {abs, tc, cockpit (true / false / null each), controller ('wheel' / 'gamepad' / 'keyboard' / null)} ->
 *  '10-w' for the database ('10-': no controller known), or null (nothing known). */
export function packAssists(a) {
  if (!a || typeof a !== 'object') return null;
  const s = ASSISTS.map((k) => (a[k] === true ? '1' : a[k] === false ? '0' : '-')).join('');
  const c = typeof a.controller === 'string' && Object.hasOwn(CONTROLLERS, a.controller) ? CONTROLLERS[a.controller] : '';
  return s === '---' && !c ? null : s + c;
}

/** '10-w' -> {abs: true, tc: false, cockpit: null, controller: 'wheel'}; null (an older app's run) -> null. */
export function unpackAssists(s) {
  if (typeof s !== 'string' || (s.length !== ASSISTS.length && s.length !== ASSISTS.length + 1)) return null;
  const out = {};
  ASSISTS.forEach((k, i) => { out[k] = s[i] === '1' ? true : s[i] === '0' ? false : null; });
  out.controller = Object.keys(CONTROLLERS).find((k) => CONTROLLERS[k] === s[ASSISTS.length]) || null;
  return out;
}

/** The page's icons (in a page's script; tq: the page's translated-string helper, i18n.js). assistIcons(a) -> a <td>
 *  with three icons, each lit when used (cockpit: driven in the cockpit the whole way), dim when not, faint and dashed
 *  when not known; a run with nothing known: a dash. */
export const ASSISTS_JS = (tq) => `
  var ASI={abs:${tq('ABS')},tc:${tq('Traction control')},cockpit:${tq('Cockpit view')}};
  var ASSVG={
    abs:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9.5" fill="none" stroke="currentColor" stroke-width="1.6"/><text x="12" y="15.2" text-anchor="middle" font-size="7.6" font-weight="700" font-family="Barlow Condensed,Arial,sans-serif" fill="currentColor">ABS</text></svg>',
    tc:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.5l8.5 3.4v5.6c0 5-3.6 8.6-8.5 10-4.9-1.4-8.5-5-8.5-10V5.9z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><text x="12" y="14.8" text-anchor="middle" font-size="7.6" font-weight="700" font-family="Barlow Condensed,Arial,sans-serif" fill="currentColor">TC</text></svg>',
    cockpit:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9.5" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="12" cy="12" r="2.4" fill="currentColor"/><path d="M2.8 10.6c3-.9 6-1.3 9.2-1.3s6.2.4 9.2 1.3M10.3 13.8 7.4 21M13.7 13.8l2.9 7.2" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>'};
  function assistIcons(a){var td=document.createElement('td');td.className='assists';
    if(!a){td.textContent='–';td.title=${tq('Unknown (recorded with an older app version)')};return td}
    ['abs','tc','cockpit'].forEach(function(k){var v=a[k],i=document.createElement('span');
      i.className='as '+(v===true?'on':v===false?'off':'unk');i.innerHTML=ASSVG[k];
      var t=k==='cockpit'?(v===true?${tq('Cockpit view the whole way')}:v===false?${tq('Not in the cockpit view the whole way')}:${tq('Cockpit view: not known')})
        :(v===true?F(${tq('{0}: used')},ASI[k]):v===false?F(${tq('{0}: off')},ASI[k]):F(${tq('{0}: not known')},ASI[k]));
      i.title=t;i.setAttribute('aria-label',t);td.appendChild(i)});
    return td}
  var CTLS=['wheel','gamepad','keyboard'],CTLN={wheel:${tq('Wheel')},gamepad:${tq('Gamepad')},keyboard:${tq('Keyboard')}};
  var CTLSVG={
    wheel:'<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9.2"/><circle cx="12" cy="12.4" r="2.6"/><path d="M3 11.2l6.5.7M21 11.2l-6.5.7M12 15v6"/></g></svg>',
    gamepad:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7.4 6.5h9.2c2.6 0 4 1.8 4.5 4.4l1 5.1c.4 2-2.3 3.2-3.7 1.7L16 15H8l-2.4 2.7C4.2 19.2 1.5 18 1.9 16l1-5.1C3.4 8.3 4.8 6.5 7.4 6.5z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M8.2 8.8v4M6.2 10.8h4" stroke="currentColor" stroke-width="1.6"/><circle cx="15" cy="12" r="1.1" fill="currentColor"/><circle cx="17.3" cy="9.7" r="1.1" fill="currentColor"/></svg>',
    keyboard:'<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="1.9" y="5.9" width="20.2" height="12.2" rx="1.8" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M5 9.3h2M9 9.3h2M13 9.3h2M17 9.3h2M5 12.1h2M9 12.1h2M13 12.1h2M17 12.1h2M7.5 15h9" stroke="currentColor" stroke-width="1.7"/></svg>'};
  // the controller's cell: its icon, or a dash when not known
  function controllerIcon(a){var td=document.createElement('td'),c=a&&a.controller;td.className='ctl';
    if(!c){td.textContent='–';td.title=${tq('Controller: not known')};return td}
    var i=document.createElement('span');i.className='as on';i.innerHTML=CTLSVG[c];i.title=CTLN[c];i.setAttribute('role','img');i.setAttribute('aria-label',CTLN[c]);td.appendChild(i);return td}
  // the results of one controller only: its drivers placed among themselves (pos, gap); '' = everyone, as they are
  var CTLPICK={};
  function byController(es,key){var c=CTLPICK[key];if(!c)return es.map(function(e){return{e:e,pos:e.rank,gap:e.gapMs}});
    var n=0,lead=null;return es.filter(function(e){return e.assists&&e.assists.controller===c}).map(function(e){
      if(e.rank==null)return{e:e,pos:null,gap:null};if(lead===null)lead=e.totalMs;return{e:e,pos:++n,gap:e.totalMs-lead}})}
  // the filter over them: everyone, wheel, gamepad, keyboard, each with how many (nothing when no controller is known)
  function controllerFilter(es,key,again){var n={};es.forEach(function(e){var c=e.assists&&e.assists.controller;if(c)n[c]=(n[c]||0)+1});
    if(!Object.keys(n).length){CTLPICK[key]='';return null}
    var box=document.createElement('div');box.className='ctlf';box.setAttribute('role','group');box.setAttribute('aria-label',${tq('Controller')});
    [''].concat(CTLS).forEach(function(c){var b=document.createElement('button'),k=n[c]||0,on=(CTLPICK[key]||'')===c;b.type='button';b.setAttribute('aria-pressed',on?'true':'false');
      if(c){var i=document.createElement('span');i.className='as on';i.innerHTML=CTLSVG[c];b.appendChild(i)}
      b.appendChild(document.createTextNode(c?CTLN[c]+' '+k:${tq('Everyone')}));if(c&&!k&&!on)b.disabled=true;
      b.onclick=function(){CTLPICK[key]=c;again()};box.appendChild(b)});
    return box}`;

/** The icons' look (in a page's <style>). */
export const ASSISTS_CSS = `
td.assists{white-space:nowrap;text-align:center}
.as{display:inline-block;width:22px;height:22px;margin:0 3px;vertical-align:middle}
.as svg{width:100%;height:100%;display:block}
.as.on{color:#F4F4F5}
.as.off{color:#F4F4F5;opacity:.22}
.as.unk{color:#F4F4F5;opacity:.1}
td.ctl,th.ctlh{text-align:center!important}
.ctlf{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}
.ctlf button{display:inline-flex;align-items:center;gap:4px;background:none;border:1px solid var(--line2);color:var(--fg2);font:600 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.04em;padding:6px 10px;min-height:34px;border-radius:3px;cursor:pointer}
.ctlf button:hover:not(:disabled){color:var(--fg);border-color:var(--fg3)}
.ctlf button[aria-pressed="true"]{color:var(--fg);border-color:var(--acc);background:rgba(227,6,19,.12)}
.ctlf button:disabled{opacity:.35;cursor:default}
.ctlf .as{width:18px;height:18px;margin:0 2px 0 0}
@media (pointer:coarse){.ctlf button{min-height:44px}}`;
