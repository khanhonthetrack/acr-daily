// The database refusing questions ("D1 DB is overloaded", 1 Jan 2027), through the worker itself: what a driver does is asked again, what stays refused is
// "busy" and not a server error, the signed-in driver is kept for 30 s, and SHED closes addresses before anything is asked. node --test test/busy.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import worker from '../src/index.js';
import { newEmailId } from '../src/accounts.js';
import { apiMessage, CODES } from '../src/i18n.js';
import { setMods } from '../src/modset.js';
import { fakeD1, sid } from './faked1.mjs';

const SITE = 'https://acrdaily.com', BUSY = 'The server is busy. Please try again in a moment.';
const hash = (t) => createHash('sha256').update(t).digest('hex');
const ANN = 'a'.repeat(64), ANN_WEB = 'b'.repeat(64);

/** The worker on a database that refuses the next `state.refuse` calls (words: how); asked: every call's words. A driver, signed in twice. */
async function world(vars = {}) {
  const f = fakeD1({ ADMIN_KEY: 'k'.repeat(32), ...vars }), asked = [], { prepare, batch } = f.env.DB;
  const state = { refuse: 0, words: 'D1_ERROR: D1 DB is overloaded. Requests queued for too long.', before: null };
  const call = async (sql, go) => {
    asked.push(sql);
    if (state.refuse > 0) { state.refuse -= 1; throw new Error(state.words); }
    if (state.before) await state.before(sql);
    return go();
  };
  const wrap = (st) => ({ ...st, bind: (...a) => wrap(st.bind(...a)), ...Object.fromEntries(['first', 'all', 'run'].map((k) => [k, () => call(st.sql, st[k])])) });
  f.env.DB = { prepare: (sql) => wrap(prepare(sql)), batch: (l) => call(l.map((x) => x.sql).join('; '), () => batch(l)) };
  f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(1), 'Ann');
  for (const t of [ANN, ANN_WEB]) f.db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(hash(t), sid(1));
  const ask = async (path, { body, bearer, cookie, method, headers = {}, lang } = {}) => {
    const r = await worker.fetch(new Request(SITE + path, { method: method || (body ? 'POST' : 'GET'), redirect: 'manual', ...(body ? { body: JSON.stringify(body) } : {}),
      headers: { 'User-Agent': 'ACR-Daily/9.9.9 public', ...(bearer ? { Authorization: `Bearer ${bearer}` } : {}), ...(cookie ? { Cookie: `acr_session=${cookie}` } : {}),
        ...(lang ? { 'Accept-Language': lang } : {}), ...headers } }), f.env, { waitUntil() {} });
    const text = await r.text();
    let data = null;
    try { data = JSON.parse(text); } catch { /* (a page) */ }
    return { status: r.status, data, to: r.headers.get('Location'), retry: r.headers.get('Retry-After'), cors: r.headers.get('Access-Control-Allow-Origin') };
  };
  await ask('/api/online');                               // (the mods' set read: once a minute an instance)
  asked.length = 0;
  return Object.assign(f, { asked, state, ask });
}
/** fn() with no real waiting: -> [its answer, the waits it asked for]. */
async function quick(fn) {
  const had = globalThis.setTimeout, waits = [];
  globalThis.setTimeout = (go, ms, ...a) => { waits.push(ms); return had(go, 0, ...a); };
  try { return [await fn(), waits]; } finally { globalThis.setTimeout = had; }
}
/** fn() with Cloudflare's copies (kept: address -> answer). */
async function withCopies(fn) {
  const kept = new Map(), had = globalThis.caches;
  globalThis.caches = { default: { match: async (k) => (kept.has(String(k.url || k)) ? kept.get(String(k.url || k)).clone() : undefined),
    put: async (k, r) => { kept.set(String(k.url || k), r); }, delete: async (k) => kept.delete(String(k.url || k)) } };
  try { return await fn(kept); } finally { globalThis.caches = had; }
}
const errorsOff = async (fn) => { const had = console.error, said = []; console.error = (...a) => said.push(a); try { return [await fn(), said]; } finally { console.error = had; } };
const lookups = (w) => w.asked.filter((q) => /FROM sessions s JOIN players/.test(q)).length;

test('what a driver does, refused twice: asked again, and done', async () => {
  const w = await world();
  w.state.refuse = 2;
  const [r, waits] = await quick(() => w.ask('/api/me/name', { body: { name: 'Anna' }, bearer: ANN }));
  assert.deepEqual([r.status, r.data.name], [200, 'Anna']);
  assert.equal(w.db.prepare('SELECT name FROM players').get().name, 'Anna');
  assert.equal(waits.length, 2);
  assert.ok(waits[0] >= 490 && waits[0] <= 910 && waits[1] >= 980 && waits[1] <= 1820, String(waits));
});

test('refused to the end: "busy", 503 and when to ask again, in the asker\'s language, after 4 s at most', async () => {
  const w = await world();
  w.state.refuse = 1e9;
  const [[r, waits], said] = await errorsOff(() => quick(() => w.ask('/api/me/name', { body: { name: 'Anna' }, bearer: ANN, lang: 'de' })));
  assert.deepEqual([r.status, r.retry, r.cors, r.data], [503, '2', '*', { error: apiMessage('de', BUSY) }]);
  assert.ok(waits.length === 3 && waits.reduce((a, b) => a + b, 0) <= 4000, String(waits));
  assert.deepEqual(said, [], 'no line in the log for each');
  const again = [];
  for (const code of CODES) {
    const m = apiMessage(code, BUSY);
    if (code !== 'en') assert.notEqual(m, BUSY, code);
    if (/invalid|too late/i.test(m)) again.push(code);      // (client/acr_daily/api.py flush: the run would be dropped)
  }
  assert.deepEqual(again, []);
});

test('a place in the next stage\'s queue: 409, as the apps ask again after one and give up after a 5xx', async () => {
  const w = await world(), S = '/api/liverallies/rally2/1767294000000';
  w.state.refuse = 1e9;
  const [q] = await quick(() => w.ask(`${S}/queue`, { body: { no: 1, finishedAt: 1 }, bearer: ANN }));
  assert.deepEqual([q.status, q.data.error], [409, BUSY]);
  const [s] = await quick(() => w.ask(`${S}/signup`, { body: {}, bearer: ANN }));
  assert.equal(s.status, 503);
});

test('a look, and what an app says by itself: asked once; the ranked looks once more with BUSY_GET_TRIES', async () => {
  const w = await world();
  const once = async (path, o) => {
    w.state.refuse = 1e9;
    w.asked.length = 0;
    const [r, waits] = await quick(() => w.ask(path, { bearer: ANN, ...o }));
    w.state.refuse = 0;
    return [r.status, w.asked.length, waits.length];
  };
  assert.deepEqual(await once('/api/community'), [503, 1, 0]);
  assert.deepEqual(await once('/api/me/events'), [503, 1, 0]);
  assert.deepEqual(await once('/api/tt/live', { body: {} }), [503, 1, 0]);
  w.env.BUSY_GET_TRIES = '1';
  assert.deepEqual(await once('/api/community'), [503, 1, 0]);
  assert.deepEqual(await once('/api/me/events'), [503, 2, 1]);
});

test('a run, a position, presence, a report (their answers go past the route\'s own catch): "busy" too, never an error the worker dies of', async () => {
  const w = await world();
  const all = [['/api/runs', 3], ['/api/live', 0], ['/api/presence', 0], ['/api/runs/1/report', 3], ['/api/routes/contribute', 3]];
  for (const [path, more] of all) {
    w.state.refuse = 1e9;
    const [r, waits] = await quick(() => w.ask(path, { body: { id: 'a'.repeat(32) }, bearer: ANN }));
    assert.deepEqual([r.status, r.retry, r.cors, r.data, waits.length], [503, '2', '*', { error: BUSY }, more], path);
  }
  w.state.words = 'D1_ERROR: Network connection lost.';
  const [[r], said] = await errorsOff(() => quick(() => w.ask('/api/runs', { body: {}, bearer: ANN })));
  assert.deepEqual([r.status, r.data, said.length], [500, { error: 'server error' }, 1]);
});

test('any other error: a server error, asked once', async () => {
  const w = await world();
  Object.assign(w.state, { refuse: 1e9, words: 'D1_ERROR: Network connection lost.' });
  const [[r, waits], said] = await errorsOff(() => quick(() => w.ask('/api/me/name', { body: { name: 'Anna' }, bearer: ANN })));
  assert.deepEqual([r.status, r.data, r.retry, waits, w.asked.length, said.length], [500, { error: 'server error' }, null, [], 1, 1]);
});

test('the signed-in driver: read once in 30 s for what is looked at, by the app and the website; somebody unknown every time', () => withCopies(async (kept) => {
  const w = await world();
  const me = async (o) => (await w.ask('/api/me', o)).data;
  const first = await me({ bearer: ANN });
  assert.deepEqual([first.signedIn, first.name, lookups(w)], [true, 'Ann', 1]);
  assert.deepEqual(await me({ bearer: ANN }), first);
  await w.ask('/api/replays/commit', { body: {}, bearer: ANN });
  assert.equal(lookups(w), 1);
  assert.deepEqual([...kept.keys()], [`${SITE}/_kept/player/${hash(ANN)}`]);
  assert.equal([...kept.values()][0].headers.get('Cache-Control'), 'max-age=30');
  await me({ cookie: ANN_WEB });
  await me({ cookie: ANN_WEB });
  assert.equal(lookups(w), 2, 'another sign-in, another copy');
  const BEN = 'f'.repeat(64);
  w.db.prepare("INSERT INTO players (steam_id, name, created) VALUES (?, 'Ben', 0)").run(sid(2));
  w.db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(hash(BEN), sid(2));
  const two = await Promise.all([BEN, ANN, BEN, ANN].map((bearer) => me({ bearer })));
  assert.deepEqual([...two, await me({ bearer: BEN })].map((x) => x.name), ['Ben', 'Ann', 'Ben', 'Ann', 'Ben'], 'never another driver\'s');
  kept.delete(`${SITE}/_kept/player/${hash(BEN)}`);
  w.asked.length = 0;
  const nobody = 'c'.repeat(64);
  for (let i = 0; i < 2; i++) assert.deepEqual(await me({ bearer: nobody }), { signedIn: false });
  assert.deepEqual([lookups(w), kept.size], [2, 2]);
}));

test('the copy is for nothing else: a page, signing in, a party seat, anything done', () => withCopies(async (kept) => {
  const w = await world();
  await w.ask('/api/me', { bearer: ANN });
  const reads = async (path, o) => { w.asked.length = 0; await w.ask(path, { bearer: ANN, ...o }); return lookups(w); };
  assert.equal(await reads('/auth/link/steam'), 1);
  assert.equal(await reads('/auth/email/mine'), 1);
  assert.equal(await reads('/api/runs', { body: {}, headers: { 'X-ACR-Seat': '1' } }), 1);
  await w.ask('/api/me', { bearer: ANN });
  assert.equal(await reads('/api/live', { headers: { 'X-ACR-Seat': '1' } }), 1);
  assert.equal(await reads('/api/tt/live', { body: {} }), 1);
  assert.equal(kept.size, 1, 'a position sent leaves it');
  assert.equal(await reads('/api/me', { method: 'HEAD' }), 1);
}));

test('something done: the copy goes once it is answered, also one made while it was done', () => withCopies(async () => {
  const w = await world();
  const name = async () => (await w.ask('/api/me', { bearer: ANN })).data.name;
  assert.equal(await name(), 'Ann');
  // (the app looks on meanwhile)
  w.state.before = async (sql) => { if (/UPDATE players SET custom_name/.test(sql)) { w.state.before = null; assert.equal(await name(), 'Ann'); } };
  assert.equal((await w.ask('/api/me/name', { body: { name: 'Anna' }, bearer: ANN })).status, 200);
  assert.equal(w.state.before, null);
  assert.equal(await name(), 'Anna');
}));

test('signed out, in the app or on the website: at once', () => withCopies(async () => {
  const w = await world(), inNow = async (o) => (await w.ask('/api/me', o)).data.signedIn;
  assert.deepEqual([await inNow({ bearer: ANN }), await inNow({ cookie: ANN_WEB })], [true, true]);
  assert.equal((await w.ask('/auth/logout', { method: 'POST', bearer: ANN })).status, 200);
  assert.deepEqual([await inNow({ bearer: ANN }), await inNow({ cookie: ANN_WEB })], [false, true]);
  assert.equal((await w.ask('/logout', { method: 'POST', cookie: ANN_WEB })).status, 303);
  assert.equal(await inNow({ cookie: ANN_WEB }), false);
}));

test('LINK STEAM in the browser: the app signed in to the same account has the new id at once', () => withCopies(async () => {
  const w = await world({ DEV_LOGIN: '1' }), id = newEmailId(), app = 'd'.repeat(64), web = 'e'.repeat(64);
  w.db.prepare("INSERT INTO players (steam_id, name, created) VALUES (?, 'Bea', 0)").run(id);
  for (const t of [app, web]) w.db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(hash(t), id);
  const who = async () => (await w.ask('/api/me', { bearer: app })).data.steamId;
  assert.equal(await who(), id);
  const to = new URL((await w.ask(`/auth/link/steam?dev=${sid(2)}&name=Bea`, { cookie: web })).to);
  assert.equal((await w.ask(to.pathname + to.search, { cookie: web })).to, '/me');
  assert.equal(await who(), sid(2));
}));

test('SHED: "busy" for half a minute without a question to the database; what it may not close goes on', async () => {
  const w = await world({ SHED: '/api/community,/api/stats,/api/runs,/api/me' });
  setMods(null, 1);                                       // (an instance just started: the mods' set would be read first)
  for (const p of ['/api/community', '/api/stats?date=2026-12-01&slot=1']) {
    const r = await w.ask(p, { bearer: ANN, lang: 'pl' });
    assert.deepEqual([r.status, r.retry, r.cors, r.data.error], [503, '30', '*', apiMessage('pl', BUSY)], p);
  }
  assert.deepEqual(w.asked, []);
  assert.equal((await w.ask('/api/community', { method: 'OPTIONS' })).status, 200);
  assert.equal((await w.ask('/api/me', { bearer: ANN })).data.name, 'Ann');
  assert.notEqual((await w.ask('/api/runs', { body: {}, bearer: ANN })).status, 503);
});
