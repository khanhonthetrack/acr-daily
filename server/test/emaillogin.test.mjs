// Signing in by email (src/emaillogin.js, src/accounts.js), through the worker itself on a real SQLite (schema.sql).
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from '../src/index.js';
import { APART, BY_ID, COLUMNS, isEmailId, isSteamId, linkSteam, newEmailId } from '../src/accounts.js';
import { EM, readEmail } from '../src/emaillogin.js';
import { takeDaily } from '../src/rating.js';
import { fakeD1, sid } from './faked1.mjs';

const SITE = 'https://acrdaily.com';
function world(vars = {}) {
  const sent = [];
  const EMAIL = { fail: null, async send(m) { if (EMAIL.fail) throw Object.assign(new Error('no'), { code: EMAIL.fail }); sent.push(m); return { messageId: 'x' }; } };
  const f = fakeD1({ ADMIN_KEY: 'k'.repeat(32), EMAIL, EMAIL_FROM: 'signin@acrdaily.com', CREDITS_FROM: '2026-10-12', RATING_FROM: '2026-10-12', ...vars });
  const call = async (path, { body, cookie, bearer, origin = SITE, ip = '1.2.3.4', lang } = {}) => {
    const headers = { 'CF-Connecting-IP': ip, ...(body ? { 'Content-Type': 'application/json' } : {}), ...(origin ? { Origin: origin } : {}),
      ...(cookie ? { Cookie: `acr_session=${cookie}` } : {}), ...(bearer ? { Authorization: `Bearer ${bearer}` } : {}), ...(lang ? { 'Accept-Language': lang } : {}) };
    const r = await worker.fetch(new Request(SITE + path, { method: body ? 'POST' : 'GET', headers, redirect: 'manual', ...(body ? { body: JSON.stringify(body) } : {}) }), f.env, { waitUntil() {} });
    const text = await r.text();
    let data = null;
    try { data = JSON.parse(text); } catch { /* (a page) */ }
    return { status: r.status, data, text, to: r.headers.get('Location'), cookie: ((r.headers.get('Set-Cookie') || '').match(/acr_session=([0-9a-f]{64})/) || [])[1] || null };
  };
  const mail = () => { const m = sent.at(-1); return { ...m, code: m.text.match(/\n(\d{6})\n/)[1], link: m.text.match(/https:\/\/acrdaily\.com(\/auth\/email\/[0-9a-f]{64})/)[1] }; };
  const signIn = async (email, o = {}) => {
    const { data } = await call('/auth/email/start', { body: { email }, ip: email, ...o });
    return call('/auth/email/code', { body: { ticket: data.ticket, code: mail().code, ...(o.app ? { app: true } : {}) }, ip: email });
  };
  const later = (ms) => f.db.prepare('UPDATE email_logins SET created = created - ?').run(ms);
  return { ...f, EMAIL, sent, call, mail, signIn, later };
}

test('addresses: whose account one is', () => {
  assert.deepEqual(readEmail('  Ann.B+acr@Gmail.com '), { email: 'ann.b+acr@gmail.com', key: 'annb@gmail.com' });
  assert.equal(readEmail('annb@googlemail.com').key, 'annb@gmail.com');
  assert.equal(readEmail('ann+x@example.com').key, 'ann+x@example.com', 'elsewhere that can be someone else');
  for (const bad of ['', null, 'ann', 'ann@x', 'a b@x.com', 'ann@x.com\nBcc: y@z.com', '<ann@x.com>', 'ann@@x.com', '.ann@x.com', 'a'.repeat(65) + '@x.com']) {
    assert.equal(readEmail(bad), null, String(bad));
  }
});

test('ids: 17 digits, never one of Steam\'s', () => {
  for (let i = 0; i < 50; i++) { const id = newEmailId(); assert.ok(/^\d{17}$/.test(id) && isEmailId(id) && !isSteamId(id), id); }
  assert.ok(isSteamId(sid(1)) && !isEmailId(sid(1)));
});

test('the code: signed in where it was asked for; the account is the same next time; a name picked once', async () => {
  const w = world();
  const { status, data } = await w.call('/auth/email/start', { body: { email: 'Ann@example.com', next: '/n/abc' } });
  assert.equal(status, 200);
  assert.deepEqual(Object.keys(data).sort(), ['expiresIn', 'ticket'], 'nothing of the email in the answer');
  const m = w.mail();
  assert.equal(m.to, 'ann@example.com');
  assert.deepEqual(m.from, { email: 'signin@acrdaily.com', name: 'ACR Daily' });
  assert.ok(m.subject.startsWith(m.code) && m.html.includes(m.code) && m.html.includes(m.link));
  const kept = JSON.stringify(w.db.prepare('SELECT * FROM email_logins').all());
  for (const secret of [m.code, m.link.slice(12), data.ticket]) assert.ok(!kept.includes(secret), 'only hashes kept');
  assert.equal((await w.call('/auth/email/code', { body: { ticket: data.ticket, code: m.code }, origin: 'https://evil.example' })).status, 403);
  const r = await w.call('/auth/email/code', { body: { ticket: data.ticket, code: ` ${m.code.slice(0, 3)} ${m.code.slice(3)}` } });
  assert.deepEqual([r.status, r.data.fresh, r.data.next], [200, true, '/n/abc']);
  assert.equal(r.data.token, undefined, 'the website\'s is in the cookie only');
  const me = (await w.call('/api/me', { cookie: r.cookie })).data;
  assert.equal(me.signedIn, true);
  assert.equal((await w.call('/auth/email/code', { body: { ticket: data.ticket, code: m.code } })).status, 410, 'once');
  assert.equal((await w.call(m.link)).status, 200);
  assert.match((await w.call(m.link)).text, /This link has expired/, 'the link with it');
  assert.equal((await w.call('/api/me/name', { body: { name: 'Anna' }, cookie: r.cookie })).status, 200);
  const again = await w.signIn('ann@example.com', { app: true });
  assert.deepEqual([again.data.name, again.data.fresh, again.cookie], ['Anna', false, null]);
  assert.ok(isEmailId(again.data.steamId) && /^[0-9a-f]{64}$/.test(again.data.token));
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM players').get().n, 1);
  assert.ok(!JSON.stringify((await w.call(`/api/drivers/${again.data.steamId}`)).data).includes('example.com'), 'the address is on no page');
});

test('five wrong codes and it is over, the right one too; ten minutes and it is over', async () => {
  const w = world();
  const a = (await w.call('/auth/email/start', { body: { email: 'ann@example.com' } })).data.ticket, m = w.mail();
  const wrong = m.code === '000000' ? '111111' : '000000';
  for (let i = 0; i < EM.tries; i++) assert.equal((await w.call('/auth/email/code', { body: { ticket: a, code: wrong } })).status, 400, `try ${i + 1}`);
  assert.equal((await w.call('/auth/email/code', { body: { ticket: a, code: m.code } })).status, 410);
  assert.equal((await w.call('/auth/email/link', { body: { link: m.link.slice(12) } })).status, 410, 'nor the link after that');
  const b = (await w.call('/auth/email/start', { body: { email: 'ann@example.com' } })).data.ticket, n = w.mail();
  w.later(EM.ttlMs);
  assert.equal((await w.call('/auth/email/code', { body: { ticket: b, code: n.code } })).status, 410);
  assert.equal((await w.call('/auth/email/code', { body: { ticket: 'x', code: n.code } })).status, 410);
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM players').get().n, 0, 'no account without the code');
});

test('the link: opening it signs nobody in (mail scanners open links); its button signs in that browser', async () => {
  const w = world();
  await w.call('/auth/email/start', { body: { email: 'ann@example.com', next: '/tt' } });
  const m = w.mail();
  const page = await w.call(m.link);
  assert.ok(page.text.includes('a•••@example.com') && !page.cookie);
  const r = await w.call('/auth/email/link', { body: { link: m.link.slice(12) } });
  assert.deepEqual([r.status, r.data.next], [200, '/tt']);
  assert.equal((await w.call('/api/me', { cookie: r.cookie })).data.signedIn, true);
  assert.equal((await w.call('/auth/email/link', { body: { link: m.link.slice(12) } })).status, 410);
});

test('a Steam account with an email too: added by its code, changed, removed; never anyone else\'s', async () => {
  const w = world();
  const { createHash } = await import('node:crypto');
  const steam = (i) => {
    const token = String(i).repeat(64);
    w.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'S' + i);
    w.db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, ?)').run(createHash('sha256').update(token).digest('hex'), sid(i), Date.now());
    return token;
  };
  const a = steam(1), b = steam(2);
  const code = () => w.sent.at(-1).text.match(/\n(\d{6})\n/)[1];
  const add = async (cookie, email) => {
    const r = await w.call('/auth/email/start', { body: { email, add: true }, cookie, ip: email });
    return r.status !== 200 ? r : w.call('/auth/email/add', { body: { ticket: r.data.ticket, code: code() }, cookie });
  };
  const mine = async (cookie) => (await w.call('/auth/email/mine', { cookie })).data;
  assert.deepEqual(await mine(a), { on: true, email: null });
  assert.equal((await w.call('/auth/email/mine')).status, 401);
  assert.equal((await add(undefined, 'ann@example.com')).status, 401, 'signed in first');
  assert.deepEqual((await add(a, 'Ann@example.com')).data, { ok: true, email: 'ann@example.com' });
  assert.ok(!/https?:/.test(w.sent.at(-1).text), 'no link in that email');
  assert.equal((await mine(a)).email, 'ann@example.com');
  const s = await w.signIn('ann@example.com', { app: true });
  assert.deepEqual([s.data.steamId, s.data.name, s.data.fresh], [sid(1), 'S1', false], 'the address opens the Steam account');
  // its code signs nobody in, a sign-in's adds nothing, and it is good for who asked only
  let t = (await w.call('/auth/email/start', { body: { email: 'x@example.com', add: true }, cookie: a })).data.ticket;
  assert.equal((await w.call('/auth/email/code', { body: { ticket: t, code: code() } })).status, 410);
  assert.equal((await w.call('/auth/email/add', { body: { ticket: t, code: code() }, cookie: b })).status, 410);
  t = (await w.call('/auth/email/start', { body: { email: 'x@example.com' } })).data.ticket;
  assert.equal((await w.call('/auth/email/add', { body: { ticket: t, code: code() }, cookie: a })).status, 410);
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM emails').get().n, 1);
  assert.equal((await w.call('/auth/email/add', { body: { ticket: t, code: code() }, cookie: a, origin: 'https://evil.example' })).status, 403);
  // somebody else's, or one with an account of its own
  let r = await add(b, 'ann@example.com');
  assert.deepEqual([r.status, /on another account/.test(r.data.error)], [409, true]);
  const own = await w.signIn('own@example.com');
  r = await add(b, 'own@example.com');
  assert.deepEqual([r.status, /Link Steam/.test(r.data.error)], [409, true]);
  assert.equal((await w.call('/auth/email/mine', { cookie: own.cookie })).status, 401, 'an email account has no other way in');
  assert.equal((await w.call('/auth/email/remove', { body: {}, cookie: own.cookie })).status, 401);
  // another one instead, then none
  assert.equal((await add(a, 'new@example.com')).status, 200);
  assert.deepEqual(w.db.prepare('SELECT email FROM emails WHERE steam_id = ?').all(sid(1)).map((x) => x.email), ['new@example.com']);
  w.later(EM.hourMs);                                  // (its three emails an hour)
  assert.equal((await add(b, 'ann@example.com')).status, 200, 'the old one is free again');
  assert.deepEqual((await w.call('/auth/email/remove', { body: {}, cookie: a })).data, { ok: true, email: null });
  assert.equal((await mine(a)).email, null);
  assert.ok(isEmailId((await w.signIn('new@example.com', { app: true })).data.steamId), 'it opens the Steam account no more');
});

test('limits: an address, a PC, a day; an address mail can\'t reach; off without an email service', async () => {
  const w = world({ EMAIL_PER_DAY: '12' });
  const ask = (email, ip) => w.call('/auth/email/start', { body: { email }, ip });
  for (let i = 0; i < EM.perAddress; i++) assert.equal((await ask('a.nn@gmail.com', `10.0.0.${i}`)).status, 200);
  assert.equal((await ask('ann+more@gmail.com', '10.0.0.9')).status, 429, 'the same mailbox');
  assert.equal(w.sent.length, EM.perAddress);
  w.later(EM.hourMs);
  assert.equal((await ask('ann@gmail.com', '10.0.0.9')).status, 200, 'an hour on');
  for (let i = 0; i < 8; i++) assert.equal((await ask(`b${i}@example.com`, '10.0.0.8')).status, 200);
  assert.equal((await ask('c@example.com', '10.0.0.7')).status, 429, 'the day\'s');
  w.later(EM.keepMs);
  for (let i = 0; i < EM.perIp; i++) assert.equal((await ask(`d${i}@example.com`, '10.0.0.6')).status, 200);
  assert.equal((await ask('e@example.com', '10.0.0.6')).status, 429, 'one PC\'s');
  assert.ok(!JSON.stringify(w.db.prepare('SELECT ip FROM email_logins').all()).includes('10.0.0'), 'no address of a PC kept');
  for (const [code, word] of [['E_RECIPIENT_SUPPRESSED', /takes no email/], ['E_DAILY_LIMIT_EXCEEDED', /try again later/]]) {
    const x = world();
    x.EMAIL.fail = code;
    const r = await x.call('/auth/email/start', { body: { email: 'f@example.com' } });
    assert.ok(r.status === 503 && word.test(r.data.error), code);
  }
  const off = world({ EMAIL_FROM: '' });
  assert.deepEqual((await off.call('/auth/methods')).data, { steam: true, email: false });
  assert.equal((await off.call('/auth/email/start', { body: { email: 'a@example.com' } })).status, 404);
  assert.match((await off.call('/login?next=/tt')).to, /^https:\/\/steamcommunity\.com\//, 'straight to Steam, as ever');
  assert.deepEqual((await w.call('/auth/methods')).data, { steam: true, email: true });
  assert.ok((await w.call('/login?next=/tt')).text.includes('/login/steam?next=%2Ftt'));
  assert.match((await w.call('/login/steam?next=/tt')).to, /^https:\/\/steamcommunity\.com\//);
});

test('no stakes and no fees without Steam; not in the rating\'s field, but on the board', async () => {
  const w = world();
  const { cookie } = await w.signIn('ann@example.com');
  const id = w.db.prepare('SELECT steam_id FROM emails').get().steam_id;
  const today = new Date().toISOString().slice(0, 10);
  const r = await w.call('/api/credits/wager', { body: { date: today }, cookie });
  assert.deepEqual([r.status, /link your Steam account/.test(r.data.error)], [403, true]);
  for (const i of [1, 2]) w.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'S' + i);
  const entries = [{ steamId: sid(1), status: 'finished', totalMs: 1000, gapMs: 0 }, { steamId: id, status: 'finished', totalMs: 1500, gapMs: 500 },
    { steamId: sid(2), status: 'finished', totalMs: 2000, gapMs: 1000 }];
  assert.equal((await takeDaily(w.env, '2026-12-01', 1, 0, { entries })).rated, true);
  const row = (s) => ({ ...w.db.prepare('SELECT place, delta FROM daily_results WHERE steam_id = ?').get(s) });
  assert.deepEqual(row(id), { place: 2, delta: null });
  assert.equal(row(sid(2)).place, 3);
  const alone = world();
  for (const i of [1, 2]) alone.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'S' + i);
  await takeDaily(alone.env, '2026-12-01', 1, 0, { entries: entries.filter((e) => e.steamId !== id) });
  assert.equal(row(sid(1)).delta, alone.db.prepare('SELECT delta FROM daily_results WHERE steam_id = ?').get(sid(1)).delta, 'as if they had not been there');
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM ratings WHERE steam_id = ?').get(id).n, 0);
  const all = await takeDaily(w.env, '2026-12-02', 1, 0, { entries: entries.slice(0, 2) });
  assert.equal(all.rated, false, 'one Steam driver is no race');
});

test('every place a driver\'s id is kept is in the list that moves an account', () => {
  const { db } = world();
  const cols = db.prepare("SELECT m.name AS t, c.name AS c FROM sqlite_master m, pragma_table_info(m.name) c WHERE m.type = 'table'").all();
  const own = [...new Set(cols.filter((x) => x.c === 'steam_id').map((x) => x.t))].sort();
  assert.deepEqual(own, [...new Set([...BY_ID, ...APART])].sort());
  for (const [t, c] of COLUMNS) assert.ok(cols.some((x) => x.t === t && x.c === c), `${t}.${c}`);
  const people = /^(owner|host|guest|driver|codriver|partner|challenger|opponent|captain|manager|seller|by|from_id|to_id|blocked|dsq_by|answered_by|winner)$/;
  const known = new Set(COLUMNS.map(([t, c]) => `${t}.${c}`));
  // (team_h2h's two sides and the team cups' winners are teams)
  const teams = ['team_h2h.challenger', 'team_h2h.opponent', 'team_h2h.winner', 'team_cup_matches.winner'];
  const left = cols.filter((x) => people.test(x.c) && !known.has(`${x.t}.${x.c}`) && !teams.includes(`${x.t}.${x.c}`)).map((x) => `${x.t}.${x.c}`);
  assert.deepEqual(left.filter((x) => !['lc_stages.by', 'career_rounds.by', 'stream_bets.winner'].includes(x)), []);
});

const give = (db, id, date, slot, ms) => {
  db.prepare('INSERT INTO attempts (steam_id, date, slot, started) VALUES (?, ?, ?, 0)').run(id, date, slot);
  db.prepare("INSERT INTO runs (date, slot, steam_id, track, car, status, clock_ms, resets, total_ms, created) VALUES (?, ?, ?, 't', 'c', 'finished', ?, 0, ?, ?)")
    .run(date, slot, id, ms, ms, ms);
};

test('LINK STEAM: a Steam account new here is the email account, whole', async () => {
  const w = world({ DEV_LOGIN: '1' });
  const { cookie } = await w.signIn('ann@example.com');
  await w.call('/api/me/name', { body: { name: 'Anna' }, cookie });
  const id = w.db.prepare('SELECT steam_id FROM emails').get().steam_id;
  give(w.db, id, '2026-12-10', 1, 100000);
  w.db.prepare("INSERT INTO credits (steam_id, balance, last_day) VALUES (?, 250, '2026-12-10') ON CONFLICT (steam_id) DO UPDATE SET balance = 250").run(id);
  const go = async (c) => {
    const to = new URL((await w.call(`/auth/link/steam?dev=${sid(1)}&name=SteamAnn`, { cookie })).to);
    return w.call(to.pathname + to.search, { cookie: c });
  };
  // finished in a browser that isn't signed in to it (a link sent to someone): nothing moves
  assert.match((await go(null)).text, /email account first/);
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM players WHERE steam_id = ?').get(sid(1)).n, 0);
  const r = await go(cookie);
  assert.deepEqual([r.status, r.to], [302, '/me']);
  const p = w.db.prepare('SELECT * FROM players').all();
  assert.deepEqual(p.map((x) => [x.steam_id, x.name]), [[sid(1), 'Anna']]);
  assert.deepEqual([w.db.prepare('SELECT steam_id FROM runs').get().steam_id, w.db.prepare('SELECT steam_id, balance FROM credits').get().balance], [sid(1), 250]);
  assert.equal((await w.call('/api/me', { cookie })).data.signedIn, true, 'still signed in');
  assert.equal((await w.signIn('ann@example.com', { app: true })).data.steamId, sid(1), 'and by email too');
  assert.equal((await w.call('/auth/link/steam', { cookie })).to, SITE + '/me', 'nothing left to link');
});

test('LINK STEAM to an account with results: it gets the days it has not driven, never the credits', async () => {
  const w = world();
  await w.signIn('ann@example.com');
  const id = w.db.prepare('SELECT steam_id FROM emails').get().steam_id;
  w.db.prepare("INSERT INTO players (steam_id, name, created) VALUES (?, 'Ann S', 0)").run(sid(1));
  w.db.prepare("INSERT INTO credits (steam_id, balance, last_day) VALUES (?, 100, 'x')").run(sid(1));
  w.db.prepare("INSERT INTO credits (steam_id, balance, last_day) VALUES (?, 900, 'x') ON CONFLICT (steam_id) DO UPDATE SET balance = 900").run(id);
  give(w.db, id, '2026-12-10', 1, 100000);
  give(w.db, sid(1), '2026-12-10', 1, 200000);
  give(w.db, id, '2026-12-10', 2, 111000);
  w.db.prepare("INSERT INTO copilot_runs (date, lobby_id, driver, codriver, status, created) VALUES ('2026-12-10', 1, ?, ?, 'finished', 0)").run(sid(2), id);
  await linkSteam(w.env, id, sid(1), { name: 'Ann S', avatar: null }, 1);
  assert.deepEqual(w.db.prepare('SELECT slot, steam_id, total_ms FROM runs ORDER BY slot').all().map((x) => [x.slot, x.steam_id, x.total_ms]),
    [[1, sid(1), 200000], [2, sid(1), 111000]]);
  assert.equal(w.db.prepare('SELECT codriver FROM copilot_runs').get().codriver, sid(1));
  assert.deepEqual(w.db.prepare('SELECT steam_id, balance FROM credits').all().map((x) => [x.steam_id, x.balance]), [[sid(1), 100]]);
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM players WHERE steam_id = ?').get(id).n, 0);
  await assert.rejects(linkSteam(w.env, sid(1), sid(2), {}, 1), /email account/);
});

test('deleted: the address and everything personal gone, the results stay without a name; never a Steam account', async () => {
  const w = world();
  const { cookie } = await w.signIn('ann@example.com');
  await w.call('/api/me/name', { body: { name: 'Anna' }, cookie });
  const id = w.db.prepare('SELECT steam_id FROM emails').get().steam_id;
  give(w.db, id, '2026-12-10', 1, 100000);
  w.db.prepare("INSERT INTO messages (to_id, from_id, kind, body, created) VALUES (?, ?, 'msg', 'hi', 0)").run(sid(1), id);
  assert.equal((await w.call('/auth/email/delete', { body: {}, cookie })).status, 400, 'asked twice');
  assert.equal((await w.call('/auth/email/delete', { body: { sure: true }, cookie })).status, 200);
  const all = JSON.stringify(w.db.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all().map(({ name }) => w.db.prepare(`SELECT * FROM ${name}`).all()));
  assert.ok(!/example\.com|Anna/.test(all));
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM runs').get().n, 1);
  assert.match(w.db.prepare('SELECT name FROM players').get().name, /^Deleted driver/);
  assert.equal((await w.call('/api/me', { cookie })).data.signedIn, false);
  assert.notEqual((await w.signIn('ann@example.com', { app: true })).data.steamId, id, 'the address again: a new account');
});

test('the pages: every script compiles, in every language; the privacy page', async () => {
  const w = world();
  await w.call('/auth/email/start', { body: { email: "o'ann@example.com" } });
  for (const L of ['en', 'pl', 'hu', 'ja', 'de', 'fr', 'es', 'it', 'pt', 'zh']) {
    for (const path of ['/login?next=/tt', w.mail().link, '/privacy']) {
      const r = await w.call(path, { lang: L });
      assert.equal(r.status, 200);
      for (const s of [...r.text.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1])) assert.doesNotThrow(() => new Function(s), `${L} ${path}`);
    }
  }
});
