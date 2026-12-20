// What a run was driven with: ABS, traction control and the cockpit camera, as the app's game mod read them while the
// stage clock ran (client acr_daily/assists.py). Kept as three characters (migrations/0096_run_assists.sql) and shown as
// icons, lit when used, on a daily's and a time trial stage's results once they are over (the user, 20 Dec 2026, after
// EA's F1 games' time trial boards).

export const ASSISTS = ['abs', 'tc', 'cockpit'];

/** The app's {abs, tc, cockpit} (true / false / null each) -> '10-' for the database, or null (nothing known). */
export function packAssists(a) {
  if (!a || typeof a !== 'object') return null;
  const s = ASSISTS.map((k) => (a[k] === true ? '1' : a[k] === false ? '0' : '-')).join('');
  return s === '---' ? null : s;
}

/** '10-' -> {abs: true, tc: false, cockpit: null}; null (an older app's run) -> null. */
export function unpackAssists(s) {
  if (typeof s !== 'string' || s.length !== ASSISTS.length) return null;
  const out = {};
  ASSISTS.forEach((k, i) => { out[k] = s[i] === '1' ? true : s[i] === '0' ? false : null; });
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
    if(!a){td.textContent='–';td.title=${tq('Not known: driven with an older app')};return td}
    ['abs','tc','cockpit'].forEach(function(k){var v=a[k],i=document.createElement('span');
      i.className='as '+(v===true?'on':v===false?'off':'unk');i.innerHTML=ASSVG[k];
      var t=k==='cockpit'?(v===true?${tq('Cockpit view the whole way')}:v===false?${tq('Not in the cockpit view the whole way')}:${tq('Cockpit view: not known')})
        :(v===true?F(${tq('{0}: used')},ASI[k]):v===false?F(${tq('{0}: off')},ASI[k]):F(${tq('{0}: not known')},ASI[k]));
      i.title=t;i.setAttribute('aria-label',t);td.appendChild(i)});
    return td}`;

/** The icons' look (in a page's <style>). */
export const ASSISTS_CSS = `
td.assists{white-space:nowrap;text-align:center}
.as{display:inline-block;width:22px;height:22px;margin:0 3px;vertical-align:middle}
.as svg{width:100%;height:100%;display:block}
.as.on{color:#F4F4F5}
.as.off{color:#F4F4F5;opacity:.22}
.as.unk{color:#F4F4F5;opacity:.1}`;
