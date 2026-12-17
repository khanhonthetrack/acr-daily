// Signing in the PC with a phone (QR): ACR Daily on a PC that isn't signed in (the launcher's sign-in screen, the
// game's PROFILE page) shows a QR code; the driver scans it with their phone's camera, the website opens on the phone,
// and once they are signed in there (with Steam, as always) one tap signs the PC in. No browser on the PC, no leaving a
// fullscreen game. The user, 17 Dec 2026: "build the QR sign-in through the browser".
//
//   POST /auth/qr/start   {h}   the app: h = sha256 (hex) of a secret d only it knows -> {code, url, check, expiresIn,
//                               poll}. Writes nothing: the code is signed (as the Steam sign-in's tickets, index.js).
//   GET  /q/<code>              the page the QR opens: sign in (Steam), then "Sign in my PC" (src/qrlogin.js qrPage)
//   POST /auth/qr/approve {code}  (the page, signed in) -> a NEW session for the PC, waiting in qr_logins under h
//   POST /auth/qr/poll    {d}   the app, every `poll` s while its code is shown -> {token, steamId, name} once, else
//                               {waiting: true}. Only reads until the phone has said yes.
//
// Why so: the QR carries only h, never anything that signs in. The token goes to whoever knows d, and d never leaves the
// PC. A QR seen on a stream and approved by a viewer signs the VIEWER's account into the streamer's PC (the streamer
// sees someone else's name and signs out); nobody can take an account from a QR. The PC gets a session of its own,
// never the phone's. What's left is a driver approving a code someone else showed them (their account on that
// person's PC): the page says what it does, shows the check code to match with their own screen, where the PC was
// (the country Cloudflare saw), how old the code is, and the driver gets a notice in their inbox.
//
// The code fits the app's QR maker (client/acr_daily/qrcode_min.py: at most 106 bytes): 48 bytes, 64 in base64url,
//   h (32) | expiry, Unix seconds (4) | country (2, ASCII; XX unknown) | HMAC-SHA256 of the 38 before it, cut to 10

import { shell } from './leaguepages.js';
import { noticeStmt } from './social.js';
import { mailOn } from './mail.js';
import { t, tq } from './i18n.js';

export const QR = { ttlS: 300, pollS: 3, keepMs: 15 * 60000 };
const CODE_RE = /^[\w-]{64}$/;
const HEX64 = /^[0-9a-f]{64}$/;
const enc = new TextEncoder();
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

const b64url = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const unb64url = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), (ch) => ch.charCodeAt(0));
const hex = (bytes) => [...bytes].map((x) => x.toString(16).padStart(2, '0')).join('');
const unhex = (s) => Uint8Array.from(s.match(/../g), (x) => parseInt(x, 16));

async function sha256hex(text) {
  return hex(new Uint8Array(await crypto.subtle.digest('SHA-256', enc.encode(text))));
}

async function mac(env, bytes) {
  const key = await crypto.subtle.importKey('raw', enc.encode(`qr-sign-in|${env.ADMIN_KEY || 'dev'}`), { name: 'HMAC', hash: 'SHA-256' },
    false, ['sign']);
  return new Uint8Array(await crypto.subtle.sign('HMAC', key, bytes)).slice(0, 10);
}

/** h (hex), the country (two letters) -> the code, good for QR.ttlS. */
export async function makeCode(env, h, country, now = Date.now()) {
  const b = new Uint8Array(48);
  b.set(unhex(h), 0);
  new DataView(b.buffer).setUint32(32, Math.floor(now / 1000) + QR.ttlS);
  const cc = /^[A-Z]{2}$/.test(country || '') ? country : 'XX';
  b[36] = cc.charCodeAt(0);
  b[37] = cc.charCodeAt(1);
  b.set(await mac(env, b.slice(0, 38)), 38);
  return b64url(b);
}

/** A code -> {h, expires (ms), country, check} or null (not ours, changed, or out of time). */
export async function readCode(env, code, now = Date.now()) {
  if (!CODE_RE.test(String(code || ''))) return null;
  let b;
  try { b = unb64url(code); } catch { return null; }
  if (b.length !== 48) return null;
  const want = await mac(env, b.slice(0, 38));
  if (want.some((x, i) => x !== b[38 + i])) return null;
  const expires = new DataView(b.buffer).getUint32(32) * 1000;
  if (expires <= now) return null;
  return { h: hex(b.slice(0, 32)), expires, country: String.fromCharCode(b[36], b[37]), check: checkOf(b) };
}

/** The four digits shown on the PC and on the phone for one code, to match them (from its signature: nobody picks them). */
const checkOf = (b) => String(((b[38] << 16) | (b[39] << 8) | b[40]) % 10000).padStart(4, '0');
export const checkOfCode = (code) => checkOf(unb64url(code));

/** The API's part: /auth/qr/start, /approve, /poll. -> a Response, or null (not one of these). */
export async function qrApi(req, env, path, url, me, sameOrigin, now, { json, err }) {
  if (!path.startsWith('/auth/qr/')) return null;
  if (req.method !== 'POST') return err('method not allowed', 405);
  const b = await req.json().catch(() => null) || {};
  const origin = env.SITE_URL || url.origin;

  if (path === '/auth/qr/start') {
    const h = String(b.h || '');
    if (!HEX64.test(h)) return err('bad sign-in code');
    const code = await makeCode(env, h, (req.cf && req.cf.country) || '', now);
    return json({ code, url: `${origin}/q/${code}`, check: checkOfCode(code), expiresIn: QR.ttlS,
      poll: Math.max(1, Number(env.QR_POLL_S) || QR.pollS) });
  }

  if (path === '/auth/qr/approve') {
    if (!me) return err('sign in with Steam first', 401);
    if (!sameOrigin) return err('not from this site', 403);
    if (me.banned) return err('this account is banned', 403);
    const c = await readCode(env, b.code, now);
    if (!c) return err('this code has expired: show a new one on your PC', 410);
    await env.DB.prepare('DELETE FROM qr_logins WHERE created < ?').bind(now - QR.keepMs).run();
    const token = hex(crypto.getRandomValues(new Uint8Array(32)));
    // once only: the first yes for a code wins, a second (another tab, another driver) is turned down
    const r = await env.DB.prepare('INSERT OR IGNORE INTO qr_logins (h, steam_id, token, created) VALUES (?, ?, ?, ?)')
      .bind(c.h, me.steam_id, token, now).run();
    if (!r.meta.changes) return err('this code was used already: show a new one on your PC', 409);
    const where = c.country !== 'XX' ? ` (${c.country})` : '';
    await env.DB.batch([
      env.DB.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, ?)').bind(await sha256hex(token), me.steam_id, now),
      noticeStmt(env, me.steam_id, 'account', `ACR Daily on a PC${where} was signed in to your account with a QR code from your phone. ` +
        'If that wasn\'t you, report it at acrdaily.com/report.', null, now)]);
    return json({ ok: true, name: me.name });
  }

  if (path === '/auth/qr/poll') {
    const d = String(b.d || '');
    if (!HEX64.test(d)) return err('bad sign-in code');
    const h = await sha256hex(d);
    const row = await env.DB.prepare(`SELECT q.steam_id, q.token, p.name FROM qr_logins q LEFT JOIN players p ON p.steam_id = q.steam_id
      WHERE q.h = ? AND q.token IS NOT NULL`).bind(h).first();
    if (!row) return json({ waiting: true });
    // handed over once: the token leaves the row (a second poll at the same moment finds it gone and keeps waiting)
    const r = await env.DB.prepare('UPDATE qr_logins SET token = NULL WHERE h = ? AND token = ?').bind(h, row.token).run();
    if (!r.meta.changes) return json({ waiting: true });
    return json({ token: row.token, steamId: row.steam_id, name: row.name || '' });
  }
  return err('not found', 404);
}

// ------------------------------------------------------------------ the page the QR opens: /q/<code>
const CSS = `<style>
.qr{max-width:620px}
.qr .lead{color:var(--fg2);font-size:17px;line-height:1.55;margin:10px 0 0}
.qr .card{margin-top:24px;background:var(--panel);border:1px solid var(--line);padding:22px 22px 20px;position:relative}
.qr .card::before{content:'';position:absolute;left:0;top:0;right:0;height:3px;background:var(--acc,#E30613)}
.qr .check{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap}
.qr .check b{font:700 44px/1 'Barlow Condensed',sans-serif;letter-spacing:.18em;color:var(--fg)}
.qr .check span{color:var(--fg2);font-size:15px}
.qr .facts{color:var(--fg2);font-size:15px;margin:12px 0 0}
.qr .warn{color:var(--fg2);font-size:14px;line-height:1.5;margin:16px 0 0;padding-left:12px;border-left:2px solid #FF9F0A}
.qr .go{display:flex;gap:12px;flex-wrap:wrap;margin-top:22px}
.qr .go .btn{min-height:48px;padding-left:22px;padding-right:22px;font-size:17px}
.qr .go .steam{padding:14px 22px;font-size:16px}
.qr .msg{margin:14px 0 0;font-size:15px}
.qr .msg.bad{color:#FF453A}
.qr .done{color:#30D158}
</style>`;

/** /q/<code>: the code as it came, c: what it says (readCode: null when it is no good), me: the signed-in driver or null.
 *  (Built in one go, no await: inLang, src/i18n.js.) */
export function qrPage(env, code, c, me) {
  const title = esc(t('Sign in on your PC')) + ' · ACR Daily';
  const kick = `<div class="kick">${esc(t('Sign in with your phone'))}</div>`;
  if (!c) {
    return shell(title, `${CSS}<div class="qr"><div class="top">${kick}<h1>${esc(t('This code has expired'))}</h1>
  <p class="lead">${esc(t('A code lasts 5 minutes and works once. Show a new one in ACR Daily on your PC, then scan it again.'))}</p></div></div>`,
    'account().catch(function(){});', env);
  }
  if (!me) {
    return shell(title, `${CSS}<div class="qr"><div class="top">${kick}<h1>${esc(t('Sign in ACR Daily on your PC'))}</h1>
  <p class="lead">${esc(mailOn(env) ? t('First sign in here, on this phone. Then one tap signs in your PC.') : t('First sign in here with Steam, on this phone. Then one tap signs in your PC.'))}</p></div>
  <div class="go"><a class="steam" href="/login?next=${encodeURIComponent('/q/' + code)}">${esc(mailOn(env) ? t('Sign in') : t('Sign in with Steam'))}</a></div></div>`,
    'account().catch(function(){});', env);
  }
  const data = JSON.stringify({ code, name: me.name, cc: c.country, shown: c.expires - QR.ttlS * 1000 }).replace(/</g, '\\u003c');
  return shell(title, `${CSS}<div class="qr" id="qr"><div class="top">${kick}<h1>${esc(t('Sign in ACR Daily on your PC?'))}</h1>
  <p class="lead">${esc(t('ACR Daily on a PC gets access to your account, {0}: it drives and sends runs as you, and sees your credits and messages.', me.name))}</p></div>
  <div class="card">
    <div class="check"><b>${esc(c.check)}</b><span>${esc(t('Is this the code on your PC?'))}</span></div>
    <p class="facts" id="facts"></p>
    <p class="warn">${esc(t('Only confirm a code that is on your own screen, never one somebody sent you or showed you.'))}</p>
    <div class="go" id="go"><button class="btn" type="button" id="yes">${esc(t('Sign in my PC'))}</button>
      <a class="btn ghost" href="/">${esc(t('Cancel'))}</a></div>
    <p class="msg" id="msg"></p>
  </div></div>`, `account().catch(function(){});
var Q=${data};
var where='';if(Q.cc&&Q.cc!=='XX'&&Q.cc!=='T1'){where=Q.cc;try{where=new Intl.DisplayNames([document.documentElement.lang||'en'],{type:'region'}).of(Q.cc)||Q.cc}catch(e){}}
function facts(){var s=Math.max(0,Math.round((Date.now()-Q.shown)/1000)),ago=s<60?F(${tq('{0} s ago')},s):F(${tq('{0} min ago')},Math.floor(s/60));
  $('facts').textContent=where?F(${tq('Shown on the PC {0}, in {1}.')},ago,where):F(${tq('Shown on the PC {0}.')},ago)}
facts();var tk=setInterval(facts,1000);
$('yes').addEventListener('click',function(){var b=$('yes');b.disabled=true;$('msg').className='msg';$('msg').textContent='';
  api('/auth/qr/approve',{code:Q.code}).then(function(){clearInterval(tk);
    $('go').remove();$('facts').remove();document.querySelector('#qr .warn').remove();
    var m=$('msg');m.className='msg done';m.textContent=F(${tq('Done: ACR Daily on your PC is signed in as {0}. You can close this page.')},Q.name)},
  function(e){b.disabled=false;var m=$('msg');m.className='msg bad';m.textContent=e.message})});`, env);
}
