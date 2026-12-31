// Signing in by email (docs/party-mode.md; the user, 17 Dec 2026: "log in ... via email, using a one time link"): for
// whoever has no Steam account at hand, a guest at a hotseat party or a co-driver on a phone.
//
//   GET  /auth/methods                          {steam: true, email}: what the app offers
//   GET  /login?next=                           the website's sign-in: Steam or an address (emails off: straight to Steam)
//   POST /auth/email/start  {email, next?}      an email with a link and a six-digit code -> {ticket, expiresIn}
//   POST /auth/email/code   {ticket, code, app?}  the code typed where the email was asked for -> signed in there: the
//                                               website's cookie, or (app: true) the app's {token, steamId, name}
//   GET  /auth/email/<link>                     the email's link: a page with a SIGN IN button
//   POST /auth/email/link   {link}              ... pressed -> signed in in that browser
//   GET  /auth/link/steam                       (an email account) LINK STEAM: Steam's page, back to index.js's callback
//   POST /auth/email/delete {sure: true}        (an email account) deleted (accounts.js deleteEmailAccount)
//   GET  /auth/email/mine                       (a Steam account) its own address, on their driver page -> {on, email}
//   POST /auth/email/start  {email, add: true}  (a Steam account) a code to add that address to it, no link (the user, 17 Dec
//   POST /auth/email/add    {ticket, code}      2026); typed: the address signs in to it from then on, in place of the one before
//   POST /auth/email/remove {}                  (a Steam account) its address gone: Steam only again
//
// Why so: the link signs in the browser it is opened in, never the one that asked, so a link asked for by someone else and
// pressed by mistake gives them nothing. The code goes the other way: typed where it was asked for, with the ticket only
// that page has. Opening the link only shows a button: mail scanners open links by themselves. Each is good for 10 minutes
// and once; five wrong codes and it is over. Only hashes are kept. Nobody learns whether an address has an account.

import { newEmailId, deleteEmailAccount, isEmailId, isSteamId } from './accounts.js';
import { shell } from './leaguepages.js';
import { mailOn, sendMail } from './mail.js';
import { t, tq } from './i18n.js';

export const EM = { ttlMs: 10 * 60000, tries: 5, perAddress: 3, perIp: 10, hourMs: 3600000, perDay: 300, keepMs: 86400000 };
const HEX64 = /^[0-9a-f]{64}$/;
const enc = new TextEncoder();
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const hex = (bytes) => [...bytes].map((x) => x.toString(16).padStart(2, '0')).join('');
const random = () => hex(crypto.getRandomValues(new Uint8Array(32)));
const sha = async (text) => hex(new Uint8Array(await crypto.subtle.digest('SHA-256', enc.encode(text))));

/** An address as typed -> {email: where the mail goes, key: whose account it is}, or null. Gmail's dots and +words all
 *  reach one mailbox, so they are one account; no other provider promises that, and there they could be two people. */
export function readEmail(v) {
  const email = String(v == null ? '' : v).trim().toLowerCase();
  const m = email.match(/^([a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*)@((?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,})$/);
  if (!m || email.length > 254 || m[1].length > 64) return null;
  const gmail = m[2] === 'gmail.com' || m[2] === 'googlemail.com';
  return { email, key: gmail ? `${m[1].split('+')[0].replace(/\./g, '')}@gmail.com` : email };
}

function sixDigits() {
  const b = new Uint32Array(1);
  do crypto.getRandomValues(b); while (b[0] >= 4294000000);      // (every code as likely as the next)
  return String(b[0] % 1000000).padStart(6, '0');
}

/** The email, in the language of whoever asked for it (inLang). */
function mailOf(code, link) {
  const subject = t('{0} is your ACR Daily code', code);
  const lines = [t('Your sign-in code for ACR Daily:'), t('Or press this link to sign in in the browser it opens:'),
    t('The code and the link are valid for 10 minutes and can be used once. If you did not request this email, you can ignore it.')];
  return { subject, text: `${lines[0]}\n\n${code}\n\n${lines[1]}\n${link}\n\n${lines[2]}\n\nACR Daily · acrdaily.com`,
    html: `<div style="font:16px/1.5 Arial,sans-serif;color:#17171b;max-width:460px"><p>${esc(lines[0])}</p>
<p style="font:700 34px/1 Arial,sans-serif;letter-spacing:8px;margin:18px 0">${code}</p><p>${esc(lines[1])}</p>
<p><a href="${esc(link)}" style="display:inline-block;background:#E30613;color:#fff;text-decoration:none;font-weight:700;padding:12px 22px">${esc(t('Sign in'))}</a></p>
<p style="color:#666;font-size:14px">${esc(lines[2])}</p></div>` };
}

/** The email with the code that adds the address to a Steam account: no link in it, nobody is signed in by it. */
function addMailOf(code) {
  const lines = [t('Your code to add this address to your ACR Daily account:'),
    t('The code is valid for 10 minutes and can be used once. If you did not request this email, you can ignore it.')];
  return { subject: t('{0} is your ACR Daily code', code), text: `${lines[0]}\n\n${code}\n\n${lines[1]}\n\nACR Daily · acrdaily.com`,
    html: `<div style="font:16px/1.5 Arial,sans-serif;color:#17171b;max-width:460px"><p>${esc(lines[0])}</p>
<p style="font:700 34px/1 Arial,sans-serif;letter-spacing:8px;margin:18px 0">${code}</p><p style="color:#666;font-size:14px">${esc(lines[1])}</p></div>` };
}

/** The address proved by a driver signed in with Steam: it opens their account from now on (one address an account: the one
 *  before goes). -> a Response. */
async function addTo(env, row, me, now, json, err) {
  const has = await env.DB.prepare('SELECT steam_id FROM emails WHERE key = ?').bind(row.key).first();
  if (has && isEmailId(has.steam_id)) return err('that address has an account of its own here: sign in with it and press Link Steam, and the two become one', 409);
  if (has && has.steam_id !== me.steam_id) return err('that address is on another account already', 409);
  const [, put] = await env.DB.batch([env.DB.prepare('DELETE FROM emails WHERE steam_id = ?').bind(me.steam_id),
    env.DB.prepare('INSERT OR IGNORE INTO emails (key, email, steam_id, created) VALUES (?, ?, ?, ?)').bind(row.key, row.email, me.steam_id, now)]);
  if (!put.meta.changes) return err('that address is on another account already', 409);     // (two at once)
  return json({ ok: true, email: row.email });
}

/** The address proved: its account (made the first time), and a new session. -> {token, steamId, name, fresh: no name of
 *  their own picked yet} | {error} */
async function signIn(env, row, now) {
  const id = newEmailId();
  await env.DB.prepare('INSERT OR IGNORE INTO emails (key, email, steam_id, created) VALUES (?, ?, ?, ?)').bind(row.key, row.email, id, now).run();
  const sid = (await env.DB.prepare('SELECT steam_id FROM emails WHERE key = ?').bind(row.key).first()).steam_id;
  const name = `Driver ${sid.slice(-5)}`;
  if (isEmailId(sid)) {
    await env.DB.prepare('INSERT OR IGNORE INTO players (steam_id, name, steam_name, created) VALUES (?, ?, ?, ?)').bind(sid, name, name, now).run();
  }
  const p = await env.DB.prepare('SELECT name, custom_name, banned FROM players WHERE steam_id = ?').bind(sid).first();
  if (!p) return { error: 'this account is gone' };
  if (p.banned) return { error: 'this account is banned', status: 403 };
  const token = random();
  await env.DB.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, ?)').bind(await sha(token), sid, now).run();
  return { token, steamId: sid, name: p.name, fresh: isEmailId(sid) && !p.custom_name };
}

/** deps: {json, err, cookie(token): the website's Set-Cookie, safeNext, say(fn): fn() in the request's language,
 *  app: the app's own request (no browser sends its User-Agent)}. -> a Response, or null (not one of these). */
export async function emailApi(req, env, path, url, me, sameOrigin, now, { json, err, cookie, safeNext, say }) {
  if (path === '/auth/methods') return json({ steam: true, email: mailOn(env) });
  const steam = !!me && isSteamId(me.steam_id) && !me.banned;
  if (path === '/auth/email/mine' && req.method === 'GET') {
    if (!steam) return err('sign in with Steam first', 401);
    const r = await env.DB.prepare('SELECT email FROM emails WHERE steam_id = ?').bind(me.steam_id).first();
    const res = json({ on: mailOn(env), email: r ? r.email : null });
    res.headers.set('Cache-Control', 'no-store');
    return res;
  }
  if (!path.startsWith('/auth/email/') || req.method !== 'POST') return null;
  if (!sameOrigin) return err('refused: not from this site', 403);
  const b = await req.json().catch(() => null) || {};

  if (path === '/auth/email/delete') {
    if (!me) return err('sign in first', 401);
    if (!isEmailId(me.steam_id)) return err('only an email account can be deleted here', 409);
    if (b.sure !== true) return err('say you are sure');
    await deleteEmailAccount(env, me.steam_id, now);
    return new Response(JSON.stringify({ ok: true }), { headers: { 'Content-Type': 'application/json', 'Set-Cookie': cookie('') } });
  }
  if (path === '/auth/email/remove') {               // (the way in by Steam stays: an email account has no other, deleted above)
    if (!steam) return err('sign in with Steam first', 401);
    await env.DB.prepare('DELETE FROM emails WHERE steam_id = ?').bind(me.steam_id).run();
    return json({ ok: true, email: null });
  }
  if (!mailOn(env)) return err('signing in by email is off: use Steam', 404);

  if (path === '/auth/email/start') {
    const a = readEmail(b.email);
    if (!a) return err('that is not an email address');
    if (b.add === true && !steam) return err('sign in with Steam first', 401);
    const adds = b.add === true ? me.steam_id : null;
    const ticket = random(), link = random(), code = sixDigits(), id = await sha(ticket);
    const ip = await sha(`ip|${env.ADMIN_KEY || 'dev'}|${req.headers.get('CF-Connecting-IP') || ''}`);
    await env.DB.prepare('DELETE FROM email_logins WHERE created < ?').bind(now - EM.keepMs).run();
    // (the limits in the insert itself: requests sent together can't all pass)
    const r = await env.DB.prepare(`INSERT INTO email_logins (id, key, email, code, link, ip, next, created, adds)
      SELECT ?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?13 WHERE (SELECT COUNT(*) FROM email_logins WHERE key = ?2 AND created > ?9) < ?10
        AND (SELECT COUNT(*) FROM email_logins WHERE ip = ?6 AND created > ?9) < ?11
        AND (SELECT COUNT(*) FROM email_logins) < ?12`)
      .bind(id, a.key, a.email, await sha(`${id}|${code}`), await sha(link), ip, safeNext(b.next), now, now - EM.hourMs, EM.perAddress, EM.perIp,
        Number(env.EMAIL_PER_DAY) || EM.perDay, adds).run();
    if (!r.meta.changes) return err('too many sign-in emails: wait an hour, or use Steam', 429);
    const mail = say(() => adds ? addMailOf(code) : mailOf(code, `${env.SITE_URL || url.origin}/auth/email/${link}`));
    const s = await sendMail(env, { to: a.email, ...mail });
    if (!s.ok) {
      await env.DB.prepare('UPDATE email_logins SET used = ? WHERE id = ?').bind(now, id).run();
      return err(s.why === 'address' ? 'that address takes no email from us: check it, or use Steam' : 'the email could not be sent: try again later, or use Steam', 503);
    }
    return json({ ticket, expiresIn: EM.ttlMs / 1000, ...(s.dev ? { dev: s.dev } : {}) });
  }

  let row = null;
  if (path === '/auth/email/code' || path === '/auth/email/add') {
    const adds = path === '/auth/email/add' ? (steam ? me.steam_id : '') : null;
    if (adds === '') return err('sign in with Steam first', 401);
    const ticket = String(b.ticket || ''), code = String(b.code || '').replace(/\D/g, '');
    if (!HEX64.test(ticket)) return err('this code has expired: ask for a new one', 410);
    const id = await sha(ticket);
    // (each try counted before it is looked at)
    await env.DB.prepare('UPDATE email_logins SET tries = tries + 1 WHERE id = ? AND used IS NULL').bind(id).run();
    const got = await env.DB.prepare('SELECT * FROM email_logins WHERE id = ? AND used IS NULL AND created > ?').bind(id, now - EM.ttlMs).first();
    if (!got || got.tries > EM.tries || got.adds !== adds) return err('this code has expired: ask for a new one', 410);
    if (got.code !== await sha(`${id}|${code}`)) return err('that is not the code in the email');
    row = got;
  } else if (path === '/auth/email/link') {
    const link = String(b.link || '');
    row = HEX64.test(link) ? await linkRow(env, link, now) : null;
    if (!row) return err('this link has expired: ask for a new one', 410);
  } else return err('not found', 404);

  const once = await env.DB.prepare('UPDATE email_logins SET used = ? WHERE id = ? AND used IS NULL').bind(now, row.id).run();
  if (!once.meta.changes) return err('this code has expired: ask for a new one', 410);
  if (row.adds) return addTo(env, row, me, now, json, err);
  const s = await signIn(env, row, now);
  if (s.error) return err(s.error, s.status || 410);
  if (b.app === true && path === '/auth/email/code') return json({ token: s.token, steamId: s.steamId, name: s.name, fresh: s.fresh });
  return new Response(JSON.stringify({ ok: true, name: s.name, fresh: s.fresh, next: safeNext(row.next) }),
    { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store', 'Set-Cookie': cookie(s.token) } });
}

const linkRow = async (env, link, now) => env.DB.prepare('SELECT * FROM email_logins WHERE link = ? AND adds IS NULL AND used IS NULL AND tries <= ? AND created > ?')
  .bind(await sha(link), EM.tries, now - EM.ttlMs).first();
/** The email's link opened -> whose it is ('a•••@example.com'), or null (over, used, not ours). */
export async function linkOf(env, link, now = Date.now()) {
  const row = HEX64.test(link) ? await linkRow(env, link, now) : null;
  return row ? row.email.replace(/^(.)[^@]*/, '$1•••') : null;
}

// ------------------------------------------------------------------ the pages
const CSS = `<style>
.si{max-width:480px}
.si .card{margin-top:22px;background:var(--panel);border:1px solid var(--line);padding:22px}
.si .steam{display:flex;justify-content:center;padding:15px 18px;font-size:16px}
.si .or{display:flex;align-items:center;gap:12px;color:var(--fg2);font-size:14px;margin:20px 0 14px}
.si .or::before,.si .or::after{content:'';flex:1;height:1px;background:var(--line)}
.si label{display:block;font-size:15px;color:var(--fg2);margin-bottom:6px}
.si input{width:100%;box-sizing:border-box;min-height:48px;font-size:18px;padding:0 14px;background:var(--bg,#0A0A0C);color:var(--fg);border:1px solid var(--line);border-radius:0}
.si input:focus{outline:2px solid var(--fg2);outline-offset:-1px}
.si input.code{font:700 30px/1 'Barlow Condensed',sans-serif;letter-spacing:.3em;text-align:center}
.si .btn{width:100%;min-height:48px;margin-top:12px;font-size:17px;justify-content:center}
.si .note,.si .lead{color:var(--fg2);line-height:1.5}
.si .note{font-size:14px;margin:14px 0 0}
.si .bad{color:#FF453A;font-size:15px;margin:12px 0 0}
.si .bad:empty{display:none}
</style>`;
/** Page script: the pages' shared end: a new driver picks a name, then on to where they were going. */
const DONE_JS = () => `function bad(e){$('bad').textContent=e?e.message||e:''}
function show(id){['s1','s2','s3'].forEach(function(x){var n=$(x);if(n)n.hidden=x!==id});bad('');var i=$(id)&&$(id).querySelector('input');if(i)i.focus()}
function done(r){if(r.fresh){NEXT=r.next||NEXT;show('s3')}else location.replace(r.next||NEXT)}
function busy(b,p){b.disabled=true;bad('');return p.then(function(x){b.disabled=false;return x},function(e){b.disabled=false;bad(e)})}
$('s3').addEventListener('submit',function(ev){ev.preventDefault();busy($('nameb'),api('/api/me/name',{name:$('name').value}).then(function(){location.replace(NEXT)}))});`;
const NAME_FORM = () => `<form id="s3" hidden><label for="name">${esc(t('Choose a name. It is shown on all timing sheets.'))}</label>
  <input id="name" maxlength="20" autocomplete="nickname" required><button class="btn" id="nameb">${esc(t('Done'))}</button></form>`;

/** /login: Steam, or an address and its code. next: where to after. (Built in one go: inLang.) */
export function signInPage(env, next) {
  return shell(`${esc(t('Sign in'))} · ACR Daily`, `${CSS}<div class="si"><div class="top"><h1>${esc(t('Sign in'))}</h1></div><div class="card">
  <div id="s1"><a class="steam" href="/login/steam?next=${encodeURIComponent(next)}">${esc(t('Sign in with Steam'))}</a>
  <div class="or">${esc(t('or by email'))}</div>
  <form id="f1"><label for="email">${esc(t('Your email address'))}</label><input id="email" type="email" autocomplete="email" inputmode="email" maxlength="254" required>
  <button class="btn" id="b1">${esc(t('Send me a code'))}</button></form>
  <p class="note">${esc(t('If you already have an account with Steam, please continue with Steam. Email accounts have the same features, and Steam can be linked later.'))}
  <a href="/privacy">${esc(t('Data we store'))}</a></p></div>
  <form id="s2" hidden><label for="code" id="sent"></label><input class="code" id="code" inputmode="numeric" autocomplete="one-time-code" maxlength="7" required>
  <button class="btn" id="b2">${esc(t('Sign in'))}</button><button class="btn ghost" id="again" type="button">${esc(t('Another address'))}</button>
  <p class="note">${esc(t('Delivery can take a minute. Please also check your spam folder.'))}</p></form>${NAME_FORM()}
  <p class="bad" id="bad" role="alert"></p></div></div>`, `account().catch(function(){});
var NEXT=${JSON.stringify(next).replace(/</g, '\\u003c')},TICKET='';${DONE_JS()}
$('f1').addEventListener('submit',function(ev){ev.preventDefault();var a=$('email').value.trim();
  busy($('b1'),api('/auth/email/start',{email:a,next:NEXT}).then(function(r){TICKET=r.ticket;$('sent').textContent=F(${tq('We sent a code to {0}. Enter it here or use the link in the email.')},a);
    $('code').value='';show('s2');if(r.dev)console.log(r.dev.text)}))});
$('s2').addEventListener('submit',function(ev){ev.preventDefault();busy($('b2'),api('/auth/email/code',{ticket:TICKET,code:$('code').value}).then(done))});
$('code').addEventListener('input',function(){if($('code').value.replace(/\\D/g,'').length===6&&!$('b2').disabled)$('s2').requestSubmit()});
$('again').addEventListener('click',function(){show('s1')});`, env);
}

/** The email's link: who: linkOf. */
export function emailLinkPage(env, link, who) {
  if (!who) {
    return shell(`${esc(t('Sign in'))} · ACR Daily`, `${CSS}<div class="si"><div class="top"><h1>${esc(t('This link has expired'))}</h1>
  <p class="lead">${esc(t('It is valid for 10 minutes and can be used once.'))}</p></div><a class="btn" href="/login?next=%2F">${esc(t('Sign in again'))}</a></div>`, 'account().catch(function(){});', env);
  }
  return shell(`${esc(t('Sign in'))} · ACR Daily`, `${CSS}<div class="si"><div class="top"><h1>${esc(t('Sign in with this browser?'))}</h1>
  <p class="lead">${esc(t('You will be signed in as {0} in this browser. To sign in on another device, enter the code from the email there.', who))}</p></div><div class="card">
  <div id="s1"><button class="btn" id="b1" style="margin-top:0">${esc(t('Sign in'))}</button></div>${NAME_FORM()}<p class="bad" id="bad" role="alert"></p></div></div>`,
  `account().catch(function(){});var NEXT='/';${DONE_JS()}
$('b1').addEventListener('click',function(){busy($('b1'),api('/auth/email/link',{link:'${link}'}).then(done))});`, env);
}

/** /privacy: what is kept about a driver, and how to have it gone. */
export function privacyPage(env) {
  const p = (text) => `<p>${esc(text)}</p>`;
  return shell(`${esc(t('Data we store'))} · ACR Daily`, `<style>.pv{max-width:680px}.pv p{line-height:1.6;color:var(--fg2)}.pv h2{margin-top:28px}</style><div class="pv">
  <div class="top"><h1>${esc(t('Data we store'))}</h1></div>
  ${p(t('ACR Daily shows no advertising and does not sell personal data.'))}
  <h2>${esc(t('Your account'))}</h2>
  ${p(t('Steam accounts: your public Steam ID, name and picture. We never receive your password. Email accounts: your email address, which is used only for signing in and is never shown publicly.'))}
  ${p(t('Profile information you add yourself: name, picture, flag and team.'))}
  <h2>${esc(t('Activity'))}</h2>
  ${p(t('Your runs and results, which are public, and your messages, which administrators can read to review a report. Messages are deleted after 180 days.'))}
  ${p(t('When you drive a mod, the app sends the names, sizes and checksums of its files and the names of other mods that change them. The files themselves are never sent. The event\'s organizer can see whether your version differs from the others.'))}
  ${p(t('If you drive a stage or car that is not in our database, the app sends its ID, its file name and your route so that it can be added. This data is deleted after one year.'))}
  ${p(t('When you request a sign-in email, we store a code derived from your IP address for one day to prevent abuse. Cloudflare hosts our servers and sends the emails.'))}
  ${p(t('If you request the removal of a mod, your name and email are used only to reply and are deleted after 90 days.'))}
  <h2>${esc(t('Deleting your data'))}</h2>
  ${p(t('Email accounts: use DELETE MY ACCOUNT on your driver page. Your email address, name, picture and messages are deleted immediately. Your results remain without your name. Steam accounts: send a request through the report page.'))}
  </div>`, 'account().catch(function(){});', env);
}
