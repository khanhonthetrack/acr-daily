// What keeps the database's answers small (1 Jan 2027, "D1 DB is overloaded"): a kept copy's body asked for once an instance, and never older
// than the table's (src/cache.js); a ghost's trace from the row once (src/traces.js); the entries without their cars (src/leaguesapi.js).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import worker from '../src/index.js';
import { cached, dropCached, dropNearby, nearby } from '../src/cache.js';
import { checkMatchSpec, routesFresh, routesRows } from '../src/leaguesapi.js';
import { clearMods, MODS_KEY, modsRefused, setMods } from '../src/modset.js';
import { forgetCount, liveCount } from '../src/presence.js';
import { worldPlaces } from '../src/rating.js';
import { rateApi, ratings } from '../src/ratings.js';
import { stageNames } from '../src/replays.js';
import { keptTrace, packTrace } from '../src/traces.js';
import { fakeD1, sid } from './faked1.mjs';

/** A database of these statements, as D1 answers, with every question it was asked in `asked`. */
function db(sql) {
  const raw = new DatabaseSync(':memory:'), asked = [];
  raw.exec(sql);
  const prepare = (q) => {
    let args = [];
    const st = { bind: (...a) => { args = a; return st; },
      first: async () => { asked.push(q); return raw.prepare(q).get(...args) || null; },
      run: async () => { asked.push(q); return raw.prepare(q).run(...args); } };
    return st;
  };
  return { raw, asked, prepare };
}
const CACHE = readFileSync(new URL('../migrations/0011_cache.sql', import.meta.url), 'utf8');
const BUSY = 'D1_ERROR: D1 DB is overloaded. Requests queued for too long.';
/** Cloudflare's copies for this test, each for its max-age; the clock is the test's (on(ms) later). */
function edge(t, now = Date.UTC(2027, 0, 1, 20)) {
  const kept = new Map(), had = globalThis.caches;
  const old = (x) => Date.now() - x.at >= 1000 * +/max-age=(\d+)/.exec(x.r.headers.get('Cache-Control'))[1];
  globalThis.caches = { default: { match: async (k) => (kept.has(k) && !old(kept.get(k)) ? kept.get(k).r.clone() : undefined),
    put: async (k, r) => { kept.set(k, { r, at: Date.now() }); }, delete: async (k) => kept.delete(k) } };
  t.after(() => { globalThis.caches = had; clearMods(); });
  t.mock.timers.enable({ apis: ['Date'], now });
  return { kept, on: (ms) => t.mock.timers.tick(ms) };
}
/** fakeD1 that says what it was asked (asked) and refuses what matches state.down, in state.why's words. */
function world(vars) {
  const f = fakeD1(vars), { prepare, batch } = f.env.DB, asked = [], state = { down: null, why: BUSY };
  const ask = (sql) => { asked.push(sql); if (state.down && state.down.test(sql)) throw new Error(state.why); };
  const wrap = (st) => ({ ...st, bind: (...a) => wrap(st.bind(...a)), ...Object.fromEntries(['first', 'all', 'run'].map((k) => [k, async () => { ask(st.sql); return st[k](); }])) });
  f.env.DB = { prepare: (sql) => wrap(prepare(sql)), batch: async (list) => { list.forEach((x) => ask(x.sql)); return batch(list); } };
  return Object.assign(f, { asked, state });
}
const bodies = (d) => d.asked.filter((q) => /^SELECT body/.test(q)).length;

test('a kept copy: its body once an instance, each answer an object of its own', async () => {
  const DB = db(CACHE), env = { DB };
  let built = 0;
  const get = () => cached(env, 'k', 60000, async () => ({ n: ++built, list: [1] }));
  assert.equal((await get()).n, 1);
  const a = await get();
  a.list.push('mine');
  DB.asked.length = 0;
  for (let i = 0; i < 5; i++) assert.deepEqual(await get(), { n: 1, list: [1] });
  assert.equal(bodies(DB), 0);
  assert.equal(built, 1);
});

test('a copy dropped, built again elsewhere or past its time is never answered from memory', async () => {
  const DB = db(CACHE), env = { DB };
  let built = 0;
  const get = () => cached(env, 'k', 60000, async () => ++built);
  await get(); await get();
  await dropCached(env, ['k']);
  assert.equal(await get(), 2);
  await get();
  DB.raw.prepare('UPDATE cache SET body = ?, expires = expires + 1').run('77');        // (another instance built it)
  assert.equal(await get(), 77);
  assert.equal(await get(), 77);
  DB.raw.prepare('UPDATE cache SET expires = 1').run();
  assert.equal(await get(), 3);
  const other = { DB: db(CACHE) };
  assert.equal(await cached(other, 'k', 60000, async () => 'its own'), 'its own');
});

test('a ghost: read from its row once, then from the copy; a corrected run has another', async () => {
  const DB = db('CREATE TABLE runs (id INTEGER, trace TEXT, created INTEGER); CREATE TABLE tt_runs (id INTEGER, trace TEXT, created INTEGER)'), env = { DB };
  DB.raw.prepare('INSERT INTO runs VALUES (1, ?, 0), (2, NULL, 0)').run(await packTrace('[[0,1,2]]'));
  DB.raw.prepare('INSERT INTO tt_runs VALUES (1, ?, 0)').run('[[9]]');
  const kept = new Map(), had = globalThis.caches;
  globalThis.caches = { default: { match: async (k) => (kept.has(k) ? new Response(kept.get(k)) : undefined), put: async (k, r) => { kept.set(k, await r.text()); } } };
  try {
    const row = { id: 1, total_ms: 1000, resets: 0 };
    for (let i = 0; i < 3; i++) assert.deepEqual(await keptTrace(env, 'runs', row), [[0, 1, 2]]);
    assert.equal(DB.asked.length, 1);
    assert.deepEqual(await keptTrace(env, 'tt_runs', row), [[9]], 'a time trial\'s run of the same number is another');
    DB.raw.prepare('UPDATE runs SET trace = ? WHERE id = 1').run('[[5]]');
    assert.deepEqual(await keptTrace(env, 'runs', { ...row, resets: 1 }), [[5]]);
    assert.equal(await keptTrace(env, 'runs', { id: 2, total_ms: 1, resets: 0 }), null);
  } finally { globalThis.caches = had; }
  assert.deepEqual(await keptTrace(env, 'runs', { id: 1, total_ms: 1000, resets: 0 }), [[5]], 'no copies here: from the row');
});

test('an event\'s entries: every column of the table but the car\'s (a new one: into ENTRY, src/leaguesapi.js)', () => {
  const raw = new DatabaseSync(':memory:');
  raw.exec(readFileSync(new URL('../schema.sql', import.meta.url), 'utf8'));
  const listed = readFileSync(new URL('../src/leaguesapi.js', import.meta.url), 'utf8').match(/const ENTRY = \[([\s\S]*?)\];/)[1].match(/\w+/g);
  const cols = raw.prepare('PRAGMA table_info(league_entries)').all().map((x) => x.name);
  assert.deepEqual([...listed, 'car_state', 'damage'].sort(), cols.sort());
});

test('a near copy: built once while it lasts, each asker an object of their own, gone at once for whoever dropped it', async () => {
  const kept = new Map(), had = globalThis.caches;
  let built = 0;
  const get = () => nearby('board:2027-01-01/1', 15, async () => ({ n: ++built, rows: [] }));
  assert.equal((await get()).n, 1);
  assert.equal((await get()).n, 2, 'no copies here: built each time');
  globalThis.caches = { default: { match: async (k) => (kept.has(k) ? kept.get(k).clone() : undefined), put: async (k, r) => { kept.set(k, r); }, delete: async (k) => kept.delete(k) } };
  try {
    const a = await get();
    a.rows.push('mine');
    assert.deepEqual(await get(), { n: 3, rows: [] });
    assert.equal([...kept.values()][0].headers.get('Cache-Control'), 'public, max-age=15');
    await dropNearby(['board:2027-01-01/1']);
    assert.equal((await get()).n, 4);
  } finally { globalThis.caches = had; }
  await dropNearby(['x']);
});

test('the board\'s and a driver\'s day\'s runs: from an index alone, as the live table has slot and started_at behind the traces (0132)', () => {
  const raw = new DatabaseSync(':memory:');
  raw.exec(readFileSync(new URL('../schema.sql', import.meta.url), 'utf8'));
  const plan = (q) => raw.prepare('EXPLAIN QUERY PLAN ' + q).all().map((r) => r.detail).join(' | ');
  assert.match(plan('SELECT id, steam_id, status, started_at, created FROM runs WHERE date = ? AND slot = ? ORDER BY created ASC, id ASC'), /COVERING INDEX runs_day/);
  assert.match(plan('SELECT 1 AS x FROM runs WHERE steam_id = ? AND date = ? AND slot = ? AND COALESCE(started_at, created) < ? LIMIT 1'), /COVERING INDEX runs_driver_day/);
  assert.match(plan('SELECT id, status, reason, clock_ms, flags FROM runs WHERE steam_id = ? AND date = ? AND slot = ? AND created >= ? ORDER BY created LIMIT 10'), /runs_driver_day \(steam_id=\? AND date=\? AND slot=\?/);
});

test('a near copy with a last good one: fresh, built anew once old, and the old one while the database refuses; any other error is an error', async (t) => {
  const { kept, on } = edge(t);
  let n = 0, fail = null;
  const get = () => nearby('k', 15, async () => { if (fail) throw new Error(fail); return { n: ++n }; }, { lastGood: 600 });
  assert.deepEqual([await get(), await get()], [{ n: 1 }, { n: 1 }]);
  const [x] = [...kept.values()];
  assert.equal(x.r.headers.get('Cache-Control'), 'public, max-age=600');
  on(16000);
  assert.deepEqual([await get(), await get()], [{ n: 2 }, { n: 2 }], 'old: built anew, and that one kept');
  on(16000);
  fail = BUSY;
  assert.deepEqual(await get(), { n: 2 }, 'refused: the last good one');
  fail = 'D1_ERROR: no such column: x';
  await assert.rejects(get(), /no such column/);
  fail = null;
  assert.deepEqual(await get(), { n: 3 }, 'and the next that can be built is');
  on(601000);
  fail = BUSY;
  await assert.rejects(get(), /overloaded/, 'nothing that old');
  // (without lastGood: as it was, its seconds and no more; a copy that doesn't say when it was made is good while it is there)
  let m = 0;
  const plain = () => nearby('p', 15, async () => { if (fail) throw new Error(fail); return ++m; });
  fail = null;
  assert.equal(await plain(), 1);
  const p = [...kept.entries()].find(([k]) => k.endsWith('/p'))[1].r;
  assert.deepEqual([p.headers.get('Cache-Control'), p.headers.get('X-At')], ['public, max-age=15', null]);
  assert.equal(await nearby('p', 1, async () => 'anew', { lastGood: 600 }), 1);
  on(16000);
  fail = BUSY;
  await assert.rejects(plain(), /overloaded/);
});

test('the last good copy is read before the next one is built; and it is where the Worker from before does not look', async (t) => {
  const { kept, on } = edge(t);
  await nearby('board:x', 15, async () => 'old', { lastGood: 600 });
  assert.deepEqual([...kept.keys()].filter((k) => /\/_kept\//.test(k)), []);
  on(16000);
  const { match } = globalThis.caches.default, given = [];
  globalThis.caches.default.match = async (k) => { const r = await match(k); given.push(r); return r; };
  assert.equal(await nearby('board:x', 15, async () => { assert.equal(given[0].bodyUsed, true); throw new Error(BUSY); }, { lastGood: 600 }), 'old');
});

test('nothing made is nothing kept', async (t) => {
  const { kept } = edge(t);
  for (const o of [{}, { lastGood: 600 }]) assert.equal(await nearby('none', 15, async () => undefined, o), undefined);
  assert.equal(kept.size, 0);
  assert.equal(await nearby('null', 15, async () => null), null);
  assert.equal(await nearby('null', 15, async () => 'built again'), null, 'null is an answer');
});

test('a kept copy near the askers too: the second look asks the database nothing, a dropped one is built again, a refused one is the last', async (t) => {
  const { on } = edge(t);
  const DB = db(CACHE), env = { DB };
  let built = 0;
  const get = () => cached(env, 'k', 30000, async () => ++built, 60);
  assert.equal(await get(), 1);
  DB.asked.length = 0;
  assert.equal(await get(), 1);
  assert.deepEqual(DB.asked, []);
  await dropCached(env, ['k']);
  assert.equal(await get(), 2);
  on(61000);
  assert.equal(await get(), 3, 'its minute is up, the table\'s copy too');
  on(61000);
  env.DB = { prepare: () => { throw new Error(BUSY); } };
  assert.equal(await get(), 3);
  on(600000);
  await assert.rejects(get(), /overloaded/);
});

test('while the mods are not known nothing made then is kept for anybody, near or in the table; but the mods\' own set is', async (t) => {
  const { kept } = edge(t);
  const DB = db(CACHE), env = { DB };
  const rows = () => DB.raw.prepare('SELECT key FROM cache ORDER BY key').all().map((r) => r.key);
  clearMods();
  modsRefused();
  assert.equal(await nearby('a', 60, async () => 'no names'), 'no names');
  assert.equal(await cached(env, 'b', 60000, async () => 'no names', 60), 'no names');
  assert.deepEqual([kept.size, rows()], [0, []]);
  await cached(env, MODS_KEY, 60000, async () => ({ items: [], tracks: [] }), 60, 3600);
  assert.deepEqual([kept.size, rows()], [1, [MODS_KEY]]);
  // (known while it was being made: made without them all the same)
  assert.equal(await nearby('a', 60, async () => { setMods(null); return 'half'; }), 'half');
  assert.equal(kept.size, 1);
  assert.equal(await nearby('a', 60, async () => 'whole'), 'whole');
  assert.equal(kept.size, 2);
  modsRefused();                                       // (a set is here: a refusal later changes nothing)
  await cached(env, 'b', 60000, async () => 'whole');
  assert.deepEqual(rows(), ['b', MODS_KEY]);
});

test('a run without a trace: asked once, then not for 5 minutes; of one that just came in each time, its trace may be on its way', async (t) => {
  const { on } = edge(t);
  const DB = db('CREATE TABLE runs (id INTEGER, trace TEXT, created INTEGER)'), env = { DB };
  DB.raw.prepare('INSERT INTO runs VALUES (1, NULL, ?), (2, NULL, ?)').run(Date.now() - 3600000, Date.now());
  const look = async (id) => { DB.asked.length = 0; return [await keptTrace(env, 'runs', { id, total_ms: 1, resets: 0 }), DB.asked.length]; };
  assert.deepEqual([await look(1), await look(1), await look(1)], [[null, 1], [null, 0], [null, 0]]);
  on(301000);
  assert.deepEqual([await look(1), await look(1)], [[null, 1], [null, 0]]);
  assert.deepEqual([await look(2), await look(2)], [[null, 1], [null, 1]]);
  DB.raw.prepare('UPDATE runs SET trace = ? WHERE id = 2').run('[[7]]');
  assert.deepEqual([await look(2), await look(2)], [[[[7]], 1], [[[7]], 0]]);
  assert.deepEqual([await look(3), await look(3)], [[null, 1], [null, 1]], 'no such run: nothing to keep');
});

const get = async (env, path) => { const r = await worker.fetch(new Request('https://acrdaily.com' + path), env, { waitUntil() {} }); return [r.status, await r.json()]; };

test('a ghost asked for again: no question to the database, with a trace or without; through a refusal too', async (t) => {
  const { on } = edge(t);
  const f = world(), old = Date.now() - 3600000;
  f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(1), 'Ann');
  const put = f.db.prepare(`INSERT INTO runs (id, date, slot, steam_id, track, car, status, clock_ms, resets, total_ms, created, trace)
    VALUES (?, '2027-01-01', 1, ?, 'Wales Afon Biga', 'c', 'finished', 1000, 0, 1000, ?, ?)`);
  put.run(1, sid(1), old, '[[1]]');
  put.run(2, sid(1), old, null);
  setMods(null);
  const runs = () => f.asked.filter((q) => /FROM runs/.test(q)).length;
  assert.deepEqual(await get(f.env, '/api/runs/1/trace'), [200, { id: 1, track: 'Wales Afon Biga', car: 'c', totalMs: 1000, trace: [[1]] }]);
  assert.equal((await get(f.env, '/api/runs/2/trace'))[0], 404);
  const was = runs();
  assert.equal((await get(f.env, '/api/runs/1/trace'))[0], 200);
  assert.equal((await get(f.env, '/api/runs/2/trace'))[0], 404);
  assert.equal(runs(), was);
  on(61000);
  f.state.down = /FROM runs/;
  assert.equal((await get(f.env, '/api/runs/1/trace'))[0], 200);
});

test('the daily\'s board while the database refuses: the last one, ten minutes old at most', async (t) => {
  const { on } = edge(t);
  const f = world();
  setMods(null);
  const path = '/api/leaderboard?date=2027-01-01&slot=1', first = await get(f.env, path);
  assert.equal(first[0], 200);
  on(20000);
  f.state.down = /./;
  assert.deepEqual(await get(f.env, path), first);
  on(600000);
  assert.ok((await get(f.env, path))[0] >= 500);
});

test('the list of stages: a copy for what shows events, as it is now for what makes them, and theirs is everybody\'s from then on', async (t) => {
  const { on } = edge(t);
  const f = world();
  const add = (track, id, remix = null) => f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id, remix) VALUES (?, '[]', 6000, 0, ?, ?)").run(track, id, remix);
  const tracks = (rows) => rows.map((r) => r.track).sort();
  add('Wales A', 'A');
  assert.deepEqual(tracks(await routesRows(f.env)), ['Wales A']);
  add('Wales B', 'B');
  f.asked.length = 0;
  assert.deepEqual(tracks(await routesRows(f.env)), ['Wales A']);
  assert.deepEqual(f.asked, []);
  assert.deepEqual(tracks(await routesFresh(f.env)), ['Wales A', 'Wales B']);
  f.asked.length = 0;
  assert.deepEqual(tracks(await routesRows(f.env)), ['Wales A', 'Wales B']);
  assert.deepEqual(f.asked, []);
  on(301000);
  add('Wales C', 'C');
  assert.equal((await routesRows(f.env)).length, 3);
  // a stage opened a moment ago: in the form's list, and an event is made on it
  const day = { day: 1, weather: 'Clear', time: '09:00' }, form = { name: 'One stage', rally: 'Wales', car: 'Skoda Fabia RS Rally2', opens: Date.now(), closes: Date.now() + 86400000 };
  add('Wales Afon Biga', 'WelesS3AfonBigaFullForward');
  assert.match(JSON.stringify(await get(f.env, '/api/catalog')), /Wales Afon Biga/);
  add('Wales Hafren South', 'WelesS4HafrenSouthFullForward');
  const made = await checkMatchSpec(f.env, { ...form, stages: [{ track: 'Wales Hafren South', ...day }] }, Date.now());
  assert.deepEqual([made.error, made.value.stages[0].track], [undefined, 'Wales Hafren South']);
  // (whatever checks or offers stages reads the list as it is now: the form, the sheets, several events at once, the official leagues)
  const source = (name) => readFileSync(new URL(`../src/${name}.js`, import.meta.url), 'utf8');
  assert.doesNotMatch(source('leaguesapi'), /catalog\(await routesRows/);
  assert.match(source('officialleagues'), /planRounds\(b\.rounds, await routesFresh\(env\)/);
});

test('the list of stages when the database refuses: the last copy, else the refusal; never the remixed ones as if they were the game\'s own', async (t) => {
  const f = world();
  f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id, remix) VALUES ('Wales R', '[]', 6000, 0, 'R', 'x')").run();
  f.state.down = /remix FROM routes/;                   // (the one question refused; the next would have got through)
  await assert.rejects(routesRows(f.env), /overloaded/);
  await assert.rejects(routesFresh(f.env), /overloaded/);
  const { kept, on } = edge(t);
  f.state.down = null;
  await routesRows(f.env);
  on(301000);
  f.state.down = /remix FROM routes/;
  assert.equal((await routesRows(f.env))[0].remix, 'x');
  assert.equal((await routesFresh(f.env))[0].remix, 'x');
  // (before migration 0063: an answer, and no copy of it)
  kept.clear();
  f.state.down = null;
  f.db.exec('DROP INDEX routes_list; ALTER TABLE routes DROP COLUMN remix');
  assert.deepEqual((await routesRows(f.env)).map((r) => r.track), ['Wales R']);
  assert.equal(kept.size, 0);
});

test('the stars: everybody\'s sums from a copy, a driver\'s own asked each time and in no copy; whoever rated sees it at once', async (t) => {
  const { kept, on } = edge(t);
  const f = world(), now = Date.now(), ann = { steam_id: sid(1) }, ben = { steam_id: sid(2) };
  const rate = (me, stars) => rateApi(new Request('https://acrdaily.com/api/rate', { method: 'POST', body: JSON.stringify({ item: 'uzu', stars }) }), f.env, me, true, now,
    { json: (x) => x, err: (e) => { throw new Error(e); } });
  assert.deepEqual(await ratings(f.env), {});
  await rate(ann, 5);
  assert.deepEqual(await ratings(f.env, ann), { uzu: { votes: 1, stars: 5, mine: 5 } });
  f.asked.length = 0;
  assert.deepEqual(await ratings(f.env), { uzu: { votes: 1, stars: 5 } });
  assert.deepEqual(f.asked, [], 'signed out: no question at all');
  assert.deepEqual(await ratings(f.env, ben), { uzu: { votes: 1, stars: 5 } });
  assert.equal(f.asked.length, 1);
  for (const { r } of kept.values()) assert.doesNotMatch(await r.clone().text(), /mine|7656119/);
  await rate(ben, 2);
  assert.deepEqual(await ratings(f.env, ben), { uzu: { votes: 2, stars: 3.5, mine: 2 } });
  on(61000);
  f.state.down = /FROM item_stars/;
  assert.deepEqual(await ratings(f.env), { uzu: { votes: 2, stars: 3.5 } });
  // (without the tables: none, and that is not kept)
  f.state.down = null;
  kept.clear();
  f.db.exec('ALTER TABLE item_stars RENAME TO later');
  assert.deepEqual(await ratings(f.env, ann), {});
  f.db.exec('ALTER TABLE later RENAME TO item_stars');
  assert.deepEqual(await ratings(f.env), { uzu: { votes: 2, stars: 3.5 } });
});

test('the open apps, the world ranking and the stages\' names: read once for all the Workers of a place', async (t) => {
  edge(t);
  const f = world(), now = Date.now();
  f.db.prepare('INSERT INTO app_presence (id, seen) VALUES (?, ?)').run('a'.repeat(32), now);
  f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(1), 'Ann');
  f.db.prepare('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, 1600, 1, 1600, 0)').run(sid(1));
  const look = async () => { forgetCount(); return [await liveCount(f.env, now), (await worldPlaces(f.env))(1500), await stageNames(f.env)]; };
  const first = await look();
  assert.deepEqual(first, [1, 2, {}]);
  f.asked.length = 0;
  assert.deepEqual(await look(), first);
  assert.deepEqual(f.asked, []);
  forgetCount();
});
