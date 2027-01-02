// The alarm (src/loadalarm.js): each instance's count of failed requests, told to the database by one in a location every two minutes; what the
// cron makes of ten minutes of them; and the staff's channel: once when it begins, once when it is over, never twice in half an hour.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from '../src/index.js';
import { whenBusy } from '../src/dbmeter.js';
import { alarmTick } from '../src/loadalarm.js';
import { setMods } from '../src/modset.js';
import { fakeD1 } from './faked1.mjs';

const SITE = 'https://acrdaily.com', MIN = 60000, T0 = Date.UTC(2027, 0, 8, 12, 0), GUILD = '1000000000000000001', CH = '2000000000000000001';
const BUSY = 'D1_ERROR: D1 DB is overloaded. Too many resources consumed within a 10 second window.';

/** The worker at a time of our own, in one of Cloudflare's locations (its cache, each copy for its max-age), on a database that refuses what refuse(sql) says. */
function world(t, { copies = true } = {}) {
  const f = fakeD1({ ADMIN_KEY: 'k'.repeat(32) }), { prepare, batch } = f.env.DB, kept = new Map(), state = { refuse: () => false }, behind = [];
  const wrap = (st) => ({ ...st, bind: (...a) => wrap(st.bind(...a)), ...Object.fromEntries(['first', 'all', 'run'].map((k) => [k, async () => {
    if (state.refuse(st.sql)) throw new Error(BUSY);
    return st[k]();
  }])) });
  f.env.DB = { prepare: (sql) => wrap(prepare(sql)), batch };
  t.mock.timers.enable({ apis: ['Date'], now: T0 });
  t.mock.method(console, 'error', () => {});
  t.mock.method(console, 'log', () => {});
  if (copies) {
    globalThis.caches = { default: { match: async (k) => { const x = kept.get(String(k.url || k)); return x && x.until > Date.now() ? x.r.clone() : undefined; },
      put: async (k, r) => { kept.set(String(k.url || k), { r, until: Date.now() + 1000 * Number(r.headers.get('Cache-Control').match(/max-age=(\d+)/)[1]) }); },
      delete: async (k) => kept.delete(String(k.url || k)) } };
    t.after(() => { delete globalThis.caches; });
  }
  const ask = async (path, at, method = 'GET') => {
    t.mock.timers.setTime(at);
    setMods(null, at);                                 // (the mods' set, asked for once a minute: no matter here)
    const r = await worker.fetch(new Request(SITE + path, { method }), f.env, { waitUntil: (p) => behind.push(p) });
    await Promise.all(behind.splice(0));
    return r.status;
  };
  const told = () => f.db.prepare("SELECT key, body FROM cache WHERE key LIKE 'state:load:%' ORDER BY expires").all().map((r) => JSON.parse(r.body));
  return Object.assign(f, { ask, told, state });
}

test('an instance counts and tells after a minute; one in a location in two minutes; what failed is in it', async (t) => {
  const w = world(t);
  assert.equal(await w.ask('/api/events/1', T0), 404);
  w.state.refuse = (sql) => !/INSERT INTO cache/.test(sql);
  assert.equal(await w.ask('/api/events/1', T0 + 30000), 503);
  assert.deepEqual(w.told(), []);
  w.state.refuse = () => false;
  assert.equal(await w.ask('/api/events/1', T0 + 200000), 404);
  const [a] = w.told();
  assert.deepEqual([w.told().length, a], [1, { n: 3, bad: 1, busy: 1 }]);
  await w.ask('/api/online', T0 + 201000);
  await w.ask('/api/online', T0 + 265000);
  assert.equal(w.told().length, 1, 'over a minute of counts, and this location told 65 s ago');
  await w.ask('/api/online', T0 + 321000);
  assert.deepEqual(w.told().map((x) => [x.n, x.bad]), [[3, 1], [3, 0]]);
});

test('the count refused: told with the next ones, not lost; counts older than five minutes are', async (t) => {
  const w = world(t), T = T0 + 3600000;
  await w.ask('/api/online', T);
  w.state.refuse = (sql) => /INSERT INTO cache/.test(sql);
  await w.ask('/api/online', T + 61000);
  assert.deepEqual(w.told(), []);
  w.state.refuse = () => false;
  await w.ask('/api/online', T + 183000);
  assert.deepEqual(w.told().map((x) => x.n), [3]);
  await w.ask('/api/online', T + 190000);
  await w.ask('/api/online', T + 190000 + 6 * MIN);
  await w.ask('/api/online', T + 190000 + 7 * MIN + 1000);
  assert.deepEqual(w.told().map((x) => x.n), [3, 2]);
});

test('without Cloudflare\'s copies nobody knows whose turn it is: nothing written', async (t) => {
  const w = world(t, { copies: false }), T = T0 + 2 * 3600000;
  await w.ask('/api/online', T);
  await w.ask('/api/online', T + 2 * MIN);
  assert.deepEqual(w.told(), []);
});

test('an address closed on purpose (SHED) is no failure', async (t) => {
  const w = world(t), T = T0 + 3 * 3600000;
  w.env.SHED = '/api/stats';
  await w.ask('/api/online', T);
  for (let i = 0; i < 5; i++) assert.equal(await w.ask('/api/stats', T + 1000 * i), 503);
  await w.ask('/api/online', T + 61000);
  assert.deepEqual(w.told().map((x) => [x.n, x.bad]), [[2, 0]]);
});

// ------------------------------------------------------------------ the cron

/** The counts of five minutes (from `at`) in the database, from two instances, and what the channel holds. bad: in a hundred, half of them "busy". */
function night(t, { deny = '1024', channel = {}, history = true } = {}) {
  t.mock.method(console, 'error', () => {});
  t.mock.method(console, 'log', () => {});
  const f = fakeD1({ ALARM_CHANNEL: CH, SOURCE_URL: 'https://github.com/x/y' }), said = [];
  const api = { guildId: GUILD, now: 0,
    channel: async (id) => (id === CH ? { ok: true, status: 200, data: { permission_overwrites: [{ id: GUILD, type: 0, deny }], last_message_id: said.length ? '9' : null, ...channel } } : { ok: false, status: 404 }),
    messages: async () => ({ ok: true, status: 200, data: history ? [...said].reverse() : [] }),
    post: async (id, m) => { said.push({ content: m.content, mentions: m.allowed_mentions, timestamp: new Date(api.now).toISOString(), author: { bot: true } }); return { ok: true, status: 200 }; } };
  const count = (at, bad, n = 500) => [1, 2].forEach((k) => f.db.prepare('INSERT INTO cache (key, body, expires) VALUES (?, ?, 0)')
    .run(`state:load:${Math.floor(at / 300000)}:${k}`, JSON.stringify({ n: n / 2, bad: n * bad / 200, busy: n * bad / 400 })));
  const tick = (at, more = {}, busy = (go) => go()) => { api.now = at; return alarmTick({ ...f.env, ...more }, at, api, { busy }); };
  return { ...f, api, said, count, tick };
}

test('over 2 % twice in a row: one message; over again: one more; never two in half an hour', async (t) => {
  const w = night(t), at = (k) => T0 + k * 5 * MIN, run = async (k, bad) => { w.count(at(k - 1), bad); return w.tick(at(k)); };
  assert.equal(await run(1, 1), 'nothing to say', '(only five minutes known)');
  assert.equal(await run(2, 1), 'fine');
  assert.equal(await run(3, 6), 'nothing to say', 'once is no alarm');
  assert.equal(await run(4, 7), 'alarm');
  assert.equal(w.said.length, 1);
  assert.match(w.said[0].content, /^\*\*The site is having trouble\.\*\*\nIn the last 10 minutes 6\.5 % of requests got an error \(3\.3 %: the database was too busy\)\./);
  assert.match(w.said[0].content, /<https:\/\/github\.com\/x\/y\/blob\/main\/docs\/database-load\.md>/);
  assert.deepEqual(w.said[0].mentions, { parse: [] });
  assert.equal(await run(5, 9), 'said already');
  assert.equal(await run(6, 0), 'nothing to say');
  assert.equal(await run(7, 0), 'said something a moment ago');
  assert.equal(await run(8, 0), 'said something a moment ago');
  assert.equal(await run(9, 0), 'said something a moment ago');
  assert.equal(await run(10, 0), 'over', 'half an hour after the first');
  assert.match(w.said[1].content, /^\*\*The site is fine again\.\*\*\n.*0\.0 % of requests/);
  assert.equal(await run(11, 0), 'fine');
  assert.equal(await run(12, 5), 'nothing to say');
  for (const k of [13, 14, 15]) assert.equal(await run(k, 5), 'said something a moment ago');
  assert.equal(await run(16, 5), 'alarm', 'half an hour after "fine again"');
  assert.equal(w.said.length, 3);
});

test('exactly 2 %, or a few requests only: no alarm', async (t) => {
  const w = night(t);
  for (const k of [0, 1]) w.count(T0 + k * 5 * MIN, 2);
  assert.equal(await w.tick(T0 + 10 * MIN), 'fine');
  for (const k of [2, 3]) w.count(T0 + k * 5 * MIN, 50, 40);
  assert.equal(await w.tick(T0 + 20 * MIN), 'nothing to say');
  assert.deepEqual(w.said, []);
});

test('a database that answers nothing at all, whatever it says: told at once, without it; refused once only is no news', async (t) => {
  const broken = (words, times = Infinity) => { let n = 0; return (db) => ({ prepare: (sql) => ({ bind: (...a) => ({ all: async () => { if (++n <= times) throw new Error(words); return db.prepare(sql).bind(...a).all(); } }) }) }); };
  for (const words of [BUSY, 'D1_ERROR: Network connection lost.']) {
    const w = night(t), busy = (go) => whenBusy(go, { sleep: async () => {} });
    assert.equal(await w.tick(T0, { DB: broken(words, 2)(w.env.DB) }, busy), 'nothing to say');
    assert.equal(await w.tick(T0, { DB: broken(words)(w.env.DB) }, busy), 'alarm');
    assert.match(w.said[0].content, /The database answers nothing at all/);
    assert.equal(await w.tick(T0 + 5 * MIN, { DB: broken(words)(w.env.DB) }, busy), 'said already');
  }
});

test('only in a channel everybody can\'t see, with its history to read; no channel, no bot: the log alone', async (t) => {
  const bad = (w) => [0, 1].forEach((k) => w.count(T0 + k * 5 * MIN, 8));
  for (const [how, why] of [[{ deny: '2048' }, /open to everybody/], [{ channel: { permission_overwrites: [] } }, /open to everybody/],
    [{ history: false, channel: { last_message_id: '5' } }, /read its history/]]) {
    const w = night(t, how);
    bad(w);
    assert.match((await w.tick(T0 + 10 * MIN)).wrong, why);
    assert.deepEqual(w.said, []);
  }
  const w = night(t);
  bad(w);
  assert.match((await w.tick(T0 + 10 * MIN, { ALARM_CHANNEL: '123' })).wrong, /Discord answered 404/);
  assert.match((await alarmTick(w.env, T0 + 10 * MIN, null)).wrong, /bot is off/);
  const before = console.error.mock.callCount();
  for (const ALARM_CHANNEL of ['', undefined]) assert.equal(await alarmTick({ ...w.env, ALARM_CHANNEL }, T0 + 10 * MIN, null), 'off');
  assert.equal(console.error.mock.callCount(), before + 2);
  assert.match(console.error.mock.calls.at(-1).arguments[0], /^load \{"n":500,"bad":40,"busy":20\}$/);
  assert.deepEqual(w.said, []);
});

test('the cron asks it every time, the career\'s own runs too', async (t) => {
  const f = fakeD1({ CAREER_FROM: '2026-12-21' }), asked = [], { prepare } = f.env.DB, w = [];
  t.mock.method(console, 'error', () => {});
  t.mock.method(console, 'log', () => {});
  t.mock.method(globalThis, 'fetch', async () => { throw new Error('no net in here'); });
  f.env.DB = { ...f.env.DB, prepare: (sql) => { asked.push(sql); return prepare(sql); } };
  for (const at of [T0 + 5 * MIN, Date.UTC(2027, 0, 5)]) {
    asked.length = 0;
    await worker.scheduled({ scheduledTime: at }, f.env, { waitUntil: (p) => w.push(p) });
    await Promise.allSettled(w);
    assert.equal(asked.filter((q) => /key >= \? AND key < \?/.test(q)).length, 1, String(new Date(at)));
  }
});
