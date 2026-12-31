// CASUAL's pacenotes page (/n/<token>): for the person next to the driver (or on Discord) without the game. Phone-first,
// dark, big text: the lobby's stage's notes in a list, NEXT / BACK buttons, a tap on a note sets the current one, the place
// kept in localStorage. No login: the link (token) is the key. The script is a plain string (wrangler bundles with
// keepNames: a function stringified from server code would carry a helper that is not there in the browser).
// Its language (ZZT_eremo33, 29 Nov 2026: "in english only, not matching the user ACR configuration"): the app's QR adds
// ?lang=<the app's language>; else the cookie / the phone's own (src/i18n.js pickLang). Made inside inLang(): the notes
// from their tokens in that language's co-driver words (copilot.js noteText), the buttons and words by t().
import { LANGS, PICK_JS, lang, langTag, t } from './i18n.js';
import { noteText } from './copilot.js';

const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const CSS = `
:root{--bg:#0b0b0d;--bg2:#15151a;--line:#2a2a33;--fg:#f4f4f6;--fg2:#a9a9b4;--acc:#FF4655}
/* the note on now: the in-game notes' orange bar (seen on a phone 26 Nov 2026: a thin line, under the header) */
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;background:var(--bg);color:var(--fg);font-family:'Barlow Condensed','Arial Narrow',Arial,sans-serif}
header{position:sticky;top:0;z-index:5;background:var(--bg2);border-bottom:2px solid var(--acc);padding:10px 16px;display:flex;
  align-items:center;gap:12px}
header .mark{font-weight:800;letter-spacing:.12em;color:var(--fg);font-size:15px;white-space:nowrap;border-bottom:3px solid var(--acc)}
header .t{min-width:0;flex:1}
header .t b{display:block;font-size:22px;line-height:1.1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
header .t span{display:block;color:var(--fg2);font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
ol{list-style:none;margin:0;padding:34vh 0 42vh}
li.n{display:flex;align-items:baseline;gap:14px;padding:16px;border-bottom:1px solid var(--line);cursor:pointer;opacity:.55}
li.n .num{width:2.2em;color:var(--fg2);font-size:20px;text-align:right}
li.n .tx{flex:1;min-width:0;overflow-wrap:anywhere;hyphens:auto;font-size:34px;font-weight:700;line-height:1.1;letter-spacing:.02em;text-transform:uppercase}
li.n .d{color:var(--fg2);font-size:20px;white-space:nowrap}
li.n.past{opacity:.3}
li.n.cur{opacity:1;background:#FF9F0A;color:#0b0b0d}
li.n.cur .num,li.n.cur .d{color:#0b0b0d}
li.n.cur .tx{font-size:44px}
nav{position:fixed;left:0;right:0;bottom:0;z-index:5;display:flex;gap:8px;padding:10px 12px calc(10px + env(safe-area-inset-bottom));
  background:var(--bg2);border-top:1px solid var(--line)}
/* (the buttons' words in every language: 'Indietro', 'Aktuális'... sized by their words, smaller on a narrow phone) */
nav button{flex:1 1 auto;min-width:0;min-height:64px;border:0;border-radius:6px;background:#26262e;color:var(--fg);
  font:800 clamp(16px,5vw,26px) 'Barlow Condensed','Arial Narrow',Arial,sans-serif;letter-spacing:.03em;text-transform:uppercase;cursor:pointer;
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding:0 8px}
header .lp{position:relative;flex:0 0 auto;color:var(--fg2);font:600 15px 'Barlow Condensed',Arial,sans-serif;letter-spacing:.08em;
  text-transform:uppercase;padding:6px 4px}
header .lp select{position:absolute;inset:0;width:100%;height:100%;opacity:0;font-size:16px;cursor:pointer}
header .lp select option{background:#15151a;color:#f4f4f6}
nav button.next{flex:2 1 auto;background:var(--acc)}
nav button.jump{min-width:72px;font-size:clamp(14px,4.2vw,18px)}
nav button:active{filter:brightness(1.25)}
.gone{max-width:420px;margin:18vh auto;padding:0 24px;text-align:center}
.gone b{display:block;color:var(--fg);letter-spacing:.12em;font-size:18px;margin-bottom:12px}
.gone p{font-size:24px;margin:0;color:var(--fg2)}
/* a crew event's stages (?ss=): the driver's stage now marked; the one shown filled */
.ss{position:sticky;top:57px;z-index:4;display:flex;gap:6px;overflow-x:auto;padding:8px 12px;background:var(--bg);border-bottom:1px solid var(--line)}
.ss a{flex:0 0 auto;padding:8px 14px;border:1px solid var(--line);border-radius:6px;color:var(--fg2);text-decoration:none;font:700 18px 'Barlow Condensed',Arial,sans-serif}
.ss a.on{background:var(--fg);color:var(--bg);border-color:var(--fg)}
.ss a.now{border-color:#FF9F0A;color:#FF9F0A}.ss a.on.now{background:#FF9F0A;color:#0b0b0d}
/* SIT IN: over the buttons on the notes, in the middle of the waiting page */
.sit{background:var(--bg2);border-top:1px solid var(--line);padding:12px 16px;display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.sit .w{flex:1 1 180px;min-width:0;font-size:18px;line-height:1.25;color:var(--fg2)}
.sit .w b{display:inline;margin:0;font-size:inherit;letter-spacing:0;color:var(--fg)}
.sit .bad{flex:1 1 100%;color:#FF6961;font-size:17px;margin:0}
.sit .bad:empty{display:none}
.sit a.b,.sit button{flex:0 0 auto;min-height:48px;padding:0 18px;display:inline-flex;align-items:center;border:0;border-radius:6px;background:var(--acc);color:#fff;
  font:800 19px 'Barlow Condensed','Arial Narrow',Arial,sans-serif;letter-spacing:.03em;text-transform:uppercase;text-decoration:none;cursor:pointer}
.sit button.q{background:#26262e;color:var(--fg)}
.sit button:disabled{opacity:.5}
.sit.low{position:fixed;left:0;right:0;bottom:calc(85px + env(safe-area-inset-bottom));z-index:4}
.sit.mid{margin:26px auto 0;max-width:420px;border:1px solid var(--line);border-radius:8px;flex-direction:column;align-items:stretch;text-align:center;padding:20px}
.sit.mid .w{flex:0 0 auto;font-size:20px}
.sit.mid a.b,.sit.mid button{justify-content:center}
`;

/** The seat beside the driver (casual.js seatFor): sign in, sit in, or leave it again, before the start; '' when there is
 *  nothing to say. where: 'mid' (the waiting page) | 'low' (over the notes' buttons). */
function seatBox(token, seat, me, where) {
  if (!seat || !seat.open) return '';
  const box = (words, button = '') => `<div class="sit ${where}" id="sit"><span class="w">${words}</span>${button}<p class="bad" id="sitbad"></p></div>`;
  const who = `<b>${esc(seat.driver || '?')}</b>`;
  const say = (text) => esc(text).replace('{0}', () => who);
  if (seat.mine) {
    return box(say(t('You are {0}\'s co-driver. They can start now.')), `<button type="button" class="q" data-on="0">${esc(t('Leave the seat'))}</button>`);
  }
  if (seat.why) return me ? box(esc(t(seat.why))) : '';
  if (!me) {
    const back = encodeURIComponent(`/n/${token}?lang=${lang()}`);
    return box(say(t('Sign in to be listed as {0}\'s co-driver in the results. The pace notes are also available without signing in.')),
      `<a class="b" href="/login?next=${back}">${esc(seat.byEmail ? t('Sign in') : t('Sign in with Steam'))}</a>`);
  }
  return box(`${say(t('Be listed as {0}\'s co-driver in the results?'))} ${esc(t('You are signed in as {0}.', me.name))}`,
    `<button type="button" data-on="1">${esc(t('Sit in as co-driver'))}</button>`);
}

const SIT_SCRIPT = (token) => `(function(){var s=document.getElementById('sit'),b=s&&s.querySelector('button');if(!b)return;
b.onclick=function(){b.disabled=true;window.SITTING=true;document.getElementById('sitbad').textContent='';
fetch('/api/n/${token}/sit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({on:b.getAttribute('data-on')==='1'})})
.then(function(r){return r.json().then(function(j){if(!r.ok)throw new Error(j.error||r.status);location.reload()})})
.catch(function(e){b.disabled=false;window.SITTING=false;document.getElementById('sitbad').textContent=e.message})}})();`;

const SCRIPT = `
(function(){
  var token=document.body.getAttribute('data-t')||'';
  var KEY='acrn:'+token;
  var items=[].slice.call(document.querySelectorAll('li.n'));
  var cur=0;
  try{var s=parseInt(localStorage.getItem(KEY),10);if(s>=0&&s<items.length)cur=s}catch(e){}
  function show(i,smooth){
    if(!items.length)return;
    cur=Math.max(0,Math.min(items.length-1,i));
    for(var k=0;k<items.length;k++){items[k].className='n'+(k<cur?' past':'')+(k===cur?' cur':'')}
    try{localStorage.setItem(KEY,String(cur))}catch(e){}
    center(smooth);
  }
  function center(smooth){
    var el=items[cur];if(!el)return;
    var r=el.getBoundingClientRect();
    var want=window.innerHeight/2-r.height/2;
    window.scrollTo({top:window.pageYOffset+r.top-want,behavior:smooth?'smooth':'auto'});
  }
  document.getElementById('next').onclick=function(){show(cur+1,true)};
  document.getElementById('back').onclick=function(){show(cur-1,true)};
  document.getElementById('jump').onclick=function(){center(true)};
  items.forEach(function(el,i){el.onclick=function(){show(i,true)}});
  document.addEventListener('keydown',function(e){
    var k=e.key;
    if(k==='ArrowRight'||k==='ArrowDown'||k===' '||k==='PageDown'){e.preventDefault();show(cur+1,true)}
    else if(k==='ArrowLeft'||k==='ArrowUp'||k==='PageUp'){e.preventDefault();show(cur-1,true)}
  });
  function wake(){try{if(navigator.wakeLock&&navigator.wakeLock.request){navigator.wakeLock.request('screen').catch(function(){})}}catch(e){}}
  wake();
  document.addEventListener('visibilitychange',function(){if(document.visibilityState==='visible')wake()});
  // (a crew event, the driver's own stage shown: the next one when they move on to it)
  var ssNow=document.body.getAttribute('data-cur');
  if(ssNow&&!/[?&]ss=/.test(location.search)){setInterval(function(){
    fetch('/api/n/'+encodeURIComponent(token.split('/')[0]),{cache:'no-store'}).then(function(r){return r.json()}).then(function(j){
      if(j&&j.cur&&String(j.cur)!==ssNow)location.reload()}).catch(function(){})},20000)}
  show(cur,false);
})();
`;

const head = (title) => `<!doctype html><html lang="${langTag()}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow"><meta name="theme-color" content="#0b0b0d">
<title>${esc(title)}</title><style>${CSS}</style></head>`;

/** The languages, for a co-driver who reads another than the driver's app (a link shared on Discord): the code shown, the
 *  languages by name when opened (a cookie, then the page again without ?lang=: src/i18n.js PICK_JS). */
const picker = () => `<label class="lp" title="Language"><span aria-hidden="true">${esc(lang())}</span><select aria-label="Language" onchange="${PICK_JS}">${
  LANGS.map(([c, n]) => `<option value="${c}"${c === lang() ? ' selected' : ''}>${esc(n)}</option>`).join('')}</select></label>`;

/** The notes page for a lobby's stage, in the language being made (inLang). info: {stage: {stageName, menuName, rally},
 *  car: {name}, notes: [{n, at, text, k (the game's tokens)}]}. */
export function notesPage(token, info, seat = null, me = null, byEmail = false) {
  if (seat) seat.byEmail = byEmail;
  if (info.wait) return waitPage(token, info, seat, me);
  const notes = info.notes || [];
  const name = info.stage.menuName || info.stage.stageName || info.stage.track || '';
  const sub = [seat && seat.mine && me && t('Co-driver: {0}', me.name), info.stage.rally && t(info.stage.rally), info.car && info.car.name]
    .filter(Boolean).join(' · ');
  const rows = notes.map((x, i) => {
    const next = notes[i + 1];
    const d = next ? Math.max(0, Math.round(next.at - x.at)) : null;
    const text = (typeof x.k === 'string' && noteText(x.k, lang())) || x.text;
    return `<li class="n"><span class="num">${esc(x.n)}</span><span class="tx">${esc(String(text).toUpperCase())}</span>` +
      `<span class="d">${d == null ? '' : esc(d) + ' m'}</span></li>`;
  }).join('');
  // (a crew event: its stages as buttons, the driver's stage now marked; the cursor kept for each stage apart)
  const many = Array.isArray(info.stages) && info.stages.length > 1;
  const ssBar = many ? `<div class="ss">${info.stages.map((x) => `<a href="?ss=${x.no}&amp;lang=${esc(lang())}" class="${
    [x.no === info.no ? 'on' : '', x.no === info.cur ? 'now' : ''].join(' ').trim()}">SS${x.no}${x.no === info.cur ? ' · ' + esc(t('now')) : ''}</a>`).join('')}</div>` : '';
  const key = many ? `${token}/${info.no}` : token;
  return `${head(t('{0} pacenotes', name))}<body data-t="${esc(key)}"${many && info.cur ? ` data-cur="${info.cur}"` : ''}>
<header><span class="mark">ACR DAILY</span><div class="t"><b>${esc((many ? 'SS' + info.no + ' · ' : '') + name)}</b><span>${esc(sub)}</span></div>${picker()}</header>
${ssBar}<ol>${rows}</ol>
<nav><button id="back" type="button">${esc(t('Back'))}</button><button id="jump" type="button">${esc(t('Jump'))}</button><button id="next" class="next" type="button">${esc(t('Next'))}</button></nav>
${seatBox(token, seat, me, 'low')}
<script>${SCRIPT}</script><script>${SIT_SCRIPT(token)}</script></body></html>`;
}

/** Before the stage starts (a CODRIVER lobby still open, a crew event's stages not drawn yet): the notes come at the start
 *  (the daily's stage is hidden until it is driven); the page looks again every 10 s. */
function waitPage(token, info, seat, me) {
  return `${head(t('Pacenotes'))}<body><div class="gone"><b>${esc(info.title || 'ACR DAILY')}</b><p>${esc(t('Your driver\'s notes appear here as their stage starts. Keep this page open.'))}</p>${seatBox(token, seat, me, 'mid')}</div>
<script>setInterval(function(){if(!window.SITTING)location.reload()},10000);${SIT_SCRIPT(token)}</script></body></html>`;
}

/** The friendly page for a token that is unknown or past its time. */
export function notesGonePage() {
  return `${head(t('Pacenotes'))}<body><div class="gone"><b>ACR DAILY</b><p>${esc(t('These pacenotes are no longer available. Ask the driver for a new lobby link.'))}</p></div></body></html>`;
}
