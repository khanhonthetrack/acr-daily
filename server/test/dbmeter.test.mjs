// The database meter (src/dbmeter.js): the same answers as without it, one line a measured request, nobody's id in it.
import test from 'node:test';
import assert from 'node:assert/strict';
import { metered, patienceFor, patient, shed, tells, whenBusy } from '../src/dbmeter.js';

const ID = '76561190000000001';
const st = (sql, args = []) => ({ sql, args, bind: (...a) => st(sql, a), first: async () => ({ id: args[0] }), all: async () => ({ results: /none/.test(sql) ? [] : [{ id: args[0], n: 7 }], meta: { duration: 1.5 } }),
  run: async () => { if (/boom/.test(sql)) throw new Error('D1_ERROR: D1 DB is overloaded. Too many'); return { results: [], meta: { changes: 1, duration: 1 } }; } });
const env = { DB_METER: '20', SITE: 'x', DB: { prepare: (q) => st(q), batch: async (l) => l.map((x) => ({ results: [{ q: x.sql, a: x.args[0] }], meta: { duration: 2 } })) } };

test('off, or not this one: the environment itself', () => {
  assert.equal(metered({ ...env, DB_METER: '' }, 'GET /', () => 0).env.DB, env.DB);
  assert.equal(metered(env, 'GET /', () => 0.06).env, env);
});

test('a measured request: the same answers, and one line', async () => {
  const said = [], had = console.log;
  const m = metered(env, `GET /d/${ID}/x`, () => 0.01), D = m.env.DB;
  assert.equal(m.env.SITE, 'x');
  assert.deepEqual(await D.prepare('SELECT a FROM t WHERE id = ?').bind(ID).first(), { id: ID, n: 7 });
  assert.equal(await D.prepare('SELECT a').bind(1).first('n'), 7);
  assert.equal(await D.prepare('SELECT none').first(), null);
  assert.equal((await D.prepare('UPDATE t').run()).meta.changes, 1);
  assert.deepEqual((await D.batch([D.prepare('A').bind(1), D.prepare('B').bind(2)])).map((r) => r.results[0]), [{ q: 'A', a: 1 }, { q: 'B', a: 2 }]);
  await assert.rejects(D.prepare('boom').run(), /overloaded/);
  console.log = (x) => said.push(x);
  try { m.done(); } finally { console.log = had; }
  assert.equal(said.length, 1);
  const o = JSON.parse(said[0].slice(3));
  assert.deepEqual([o.path, o.calls, o.asks, o.refused, o.ms], ['GET /d/*/x', 6, 6, 1, 9.5]);
  assert.ok(!said[0].includes(ID));
});

test('refused as overloaded: asked again, a few times; anything else is not', async () => {
  let n = 0;
  const waits = [], sleep = async (ms) => { waits.push(ms); }, busy = new Error('D1_ERROR: D1 DB is overloaded. Too many resources');
  assert.equal(await whenBusy(async () => { if (++n < 3) throw busy; return n; }, { sleep }), 3);
  assert.deepEqual(waits, [3000, 6000]);
  n = 0;
  await assert.rejects(whenBusy(async () => { n++; throw busy; }, { sleep }), /overloaded/);
  assert.equal(n, 5);
  n = 0;
  await assert.rejects(whenBusy(async () => { n++; throw new Error('no such table'); }, { sleep }), /no such table/);
  assert.equal(n, 1);
});

/** A database that refuses its first `n` calls with `words`; asked: what it was asked, refused or not. */
function busyDb(n, words = 'D1_ERROR: D1 DB is overloaded. Requests queued for too long.') {
  const asked = [], go = (what, r) => async () => { asked.push(what); if (n-- > 0) throw new Error(words); return r(); };
  const one = (sql, args = []) => ({ sql, args, bind: (...a) => one(sql, a), all: go(sql, () => ({ results: [{ id: args[0], n: 7 }], meta: {} })),
    run: go(sql, () => ({ results: [], meta: { changes: 1 } })), raw: go(sql, () => [[args[0], 7]]), first: (col) => go(sql, () => (col ? 7 : { id: args[0], n: 7 }))() });
  const DB = { prepare: (q) => one(q), batch: (l) => go('batch', () => l.map((x) => ({ results: [{ q: x.sql, a: x.args[0] }], meta: {} })))(), exec: (q) => go(q, () => ({ count: 1 }))() };
  return { env: { SITE: 'x', DB }, asked };
}
const waiting = () => { const waits = []; return { waits, sleep: async (ms) => { waits.push(ms); } }; };

test('patient: a refused call is asked again, each kind with the answer it has without it', async () => {
  for (const [ask, want] of [[(D) => D.prepare('A').bind(1).first(), { id: 1, n: 7 }], [(D) => D.prepare('A').bind(1).first('n'), 7],
    [async (D) => (await D.prepare('A').bind(1).all()).results, [{ id: 1, n: 7 }]], [async (D) => (await D.prepare('A').run()).meta.changes, 1],
    [(D) => D.prepare('A').bind(1).raw(), [[1, 7]]], [(D) => D.exec('A'), { count: 1 }],
    [async (D) => (await D.batch([D.prepare('A').bind(1), D.prepare('B').bind(2)])).map((r) => r.results[0]), [{ q: 'A', a: 1 }, { q: 'B', a: 2 }]]]) {
    const b = busyDb(2), w = waiting(), e = patient(b.env, { tries: 3, rand: () => 0.5, sleep: w.sleep });
    assert.deepEqual(await ask(e.DB), want);
    assert.equal(e.SITE, 'x');
    assert.deepEqual([b.asked.length, w.waits], [3, [700, 1400]], String(ask));
  }
});

test('patient: never after another error; so many tries a call, so much waiting a request', async () => {
  for (const words of ['D1_ERROR: no such table: x', 'Network connection lost.', 'D1_ERROR: storage operation exceeded timeout']) {
    const b = busyDb(1, words), w = waiting();
    await assert.rejects(patient(b.env, { tries: 3, sleep: w.sleep }).DB.prepare('A').run(), new RegExp(words.slice(-10)));
    assert.deepEqual([b.asked.length, w.waits], [1, []], words);
  }
  const all = async (o, rand = () => 0.5) => {
    const b = busyDb(99), w = waiting(), { DB } = patient(b.env, { rand, sleep: w.sleep, now: () => 0, ...o });
    for (let i = 0; i < 2; i++) await assert.rejects(DB.prepare('A').run(), /overloaded/);
    return [b.asked.length, w.waits];
  };
  assert.deepEqual(await all({ tries: 3, budgetMs: 4000 }), [5, [700, 1400, 1900]], 'the last wait cut to what is left, then none');
  assert.deepEqual(await all({ tries: 1, budgetMs: 1000 }), [3, [700]], 'nothing asked again after less than half the first wait');
  assert.deepEqual(await all({ tries: 1 }, () => 0), [4, [490, 490]]);
  assert.deepEqual(await all({ tries: 1 }, () => 1), [4, [910, 910]]);
  let t = 0;
  assert.deepEqual(await all({ tries: 3, budgetMs: 4000, now: () => (t += 2000) }), [3, [700]], 'refusals that take 2 s each: the app is gone after 10');
  const { env: e } = busyDb(0);
  assert.equal(patient(e, { tries: 0 }), e, 'no tries: the environment itself');
  assert.equal(patient(e, { tries: 3 }).DB.of, e.DB, 'what is kept in memory for a database is found (src/cache.js, src/wrs.js)');
});

test('patient on a measured request: the same answers, every call and refusal counted', async () => {
  const b = busyDb(2), w = waiting(), said = [], had = console.log;
  const m = metered({ ...b.env, DB_METER: '1' }, 'POST /x', () => 0), { DB } = patient(m.env, { tries: 3, sleep: w.sleep });
  assert.equal(DB.of, b.env.DB);
  assert.equal(await DB.prepare('SELECT a').bind(1).first('n'), 7);
  assert.deepEqual((await DB.batch([DB.prepare('A').bind(1), DB.prepare('B').bind(2)])).map((r) => r.results[0]), [{ q: 'A', a: 1 }, { q: 'B', a: 2 }]);
  console.log = (x) => said.push(x);
  try { m.done(); } finally { console.log = had; }
  const o = JSON.parse(said[0].slice(3));
  assert.deepEqual([o.calls, o.refused, o.asks], [4, 2, 3]);
});

test('who is asked again: what a driver does, not what an app says or looks at by itself; the ranked looks once switched on', () => {
  const tries = (method, path, env = {}) => patienceFor(env, method, path).tries;
  const S = '/api/liverallies/rally2/1767294000000';
  for (const p of ['/api/runs', `${S}/signup`, `${S}/queue`, '/api/events/12/start', '/api/events/12/stage', '/api/tt/runs', '/api/replays/begin', '/api/live/ticket', '/auth/exchange']) {
    assert.deepEqual(patienceFor({}, 'POST', p), { tries: 3, budgetMs: 4000 }, p);
  }
  for (const p of ['/api/live', '/api/tt/live', '/api/copilot/live', '/api/presence', '/api/replays/commit', '/api/events/12/live']) {
    assert.deepEqual([tries('POST', p), tells('POST', p), tells('GET', p)], [0, true, false], p);
  }
  const on = { BUSY_GET_TRIES: '1' };
  for (const p of ['/api/liverallies', S, '/api/me/events']) assert.deepEqual([tries('GET', p), tries('GET', p, { BUSY_GET_TRIES: '' }), tries('GET', p, on)], [0, 0, 1], p);
  for (const p of ['/', '/api/me', '/api/leaderboard', '/api/me/eventsx', '/api/liveralliesx', '/api/community']) assert.equal(tries('GET', p, on), 0, p);
  assert.equal(tries('HEAD', '/api/liverallies', on), 0);
  assert.equal(patienceFor(on, 'GET', S).budgetMs, 1000);
});

test('SHED: the addresses listed and all under them; never a start, a finish, a session, a sign-up or signing in', () => {
  const env = { SHED: ' /api/career, /api/replays/wanted/,,/,/api/stats,/api/presence' };
  for (const p of ['/api/career', '/api/career/team', '/api/replays/wanted', '/api/stats', '/api/presence']) assert.equal(shed(env, 'GET', p), true, p);
  for (const p of ['/', '/api/careers', '/api/replays', '/api/replays/mine', '/api/me', '/api/leaderboard']) assert.equal(shed(env, 'GET', p), false, p);
  assert.deepEqual([shed(env, 'POST', '/api/presence'), shed(env, 'POST', '/api/career/buy'), shed(env, 'OPTIONS', '/api/career')], [true, false, false]);
  for (const SHED of ['', undefined, ' , ', '/']) assert.equal(shed({ SHED }, 'GET', '/api/career'), false);
  const S = '/api/liverallies/rally2/1767294000000';
  const kept = [['GET', S], ['GET', '/api/liverallies'], ['GET', '/api/wrs/s1r01'], ['GET', '/api/custom/7'], ['GET', '/api/events/12'], ['GET', '/api/me/events'], ['GET', '/api/me'],
    ['GET', '/login'], ['GET', '/auth/steam/callback'], ['GET', '/q/abc'], ['POST', `${S}/signup`], ['POST', `${S}/queue`], ['POST', '/api/events/12/start'], ['POST', '/api/runs'],
    ['POST', '/api/live'], ['POST', '/api/tt/runs'], ['POST', '/api/tt/enter'], ['POST', '/api/replays/commit'], ['POST', '/auth/exchange'], ['POST', '/logout'], ['PUT', '/api/mods/1/file']];
  for (const [method, p] of kept) assert.equal(shed({ SHED: `${p},/api,/auth,/login,/logout,/q` }, method, p), false, `${method} ${p}`);
  assert.equal(shed({ SHED: '/api' }, 'GET', '/api/leagues'), true);
});
