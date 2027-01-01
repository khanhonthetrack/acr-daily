// "D1 DB is overloaded" (1 Jan 2027: bursts of 500s on every address during a World Rally Series session): what weighed most on the
// database no longer does, and /api/wrs gives its last answer while the database refuses questions. node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import worker from '../src/index.js';
import { routesRows } from '../src/leaguesapi.js';
import { stageNames } from '../src/replays.js';
import { wrsApi } from '../src/wrsapi.js';
import { fakeD1, sid } from './faked1.mjs';

const MIN = 60000;
const OVERLOADED = 'D1_ERROR: D1 DB is overloaded. Requests queued for too long.';

/** A database that says what it was asked (asked), and refuses everything while down is set (to the error's words). */
function world(vars) {
  const f = fakeD1(vars), asked = [], prepare = f.env.DB.prepare, batch = f.env.DB.batch, state = { down: null };
  const refuse = () => { if (state.down) throw new Error(state.down); };
  const wrap = (st) => ({ ...st, bind: (...a) => wrap(st.bind(...a)),
    ...Object.fromEntries(['first', 'all', 'run'].map((k) => [k, async () => { refuse(); return st[k](); }])) });
  f.env.DB = { prepare: (sql) => { asked.push(sql); return wrap(prepare(sql)); }, batch: async (s) => { refuse(); return batch(s); } };
  return Object.assign(f, { asked, state });
}
const plan = (db, sql) => db.prepare(`EXPLAIN QUERY PLAN ${sql}`).all().map((r) => r.detail).join('; ');

test('the list of stages and the stages\' names are read from an index alone, never the roads or the replays\' rows; the migration may run twice', async () => {
  const f = world();
  const sql = readFileSync(new URL('../migrations/0129_overload_indexes.sql', import.meta.url), 'utf8');
  for (const name of ['routes_list', 'replay_runs_names']) f.db.exec(`DROP INDEX ${name}`);     // (as the live database is before it)
  f.db.exec(sql);
  f.db.exec(sql);
  await routesRows(f.env);
  assert.match(plan(f.db, f.asked.at(-1)), /routes USING COVERING INDEX routes_list/);
  f.asked.length = 0;
  await stageNames(f.env);
  const heads = f.asked.filter((q) => /replay_runs/.test(q));
  assert.equal(heads.length, 2, 'the dailies\' and the events\'');
  for (const q of heads) assert.match(plan(f.db, q), /USING COVERING INDEX replay_runs_names/);
});

test('the stages\' names are kept: the live relay asking again doesn\'t read every replay\'s head again', async () => {
  const f = world();
  f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES ('Wales Afon Biga', '[]', 6100, 0, 'x')").run();
  f.db.prepare("INSERT INTO schedule (date, slot, track, car) VALUES ('2026-12-01', 1, 'Wales Afon Biga', 'c')").run();
  f.db.prepare(`INSERT INTO replay_runs (rid, nonce, steam_id, kind, ref, track, car, key, begin_ms, begin_clock)
    VALUES ('r', 'n', ?, 'daily', '2026-12-01/1', 'Galles Afon Biga', 'c', 'k', 0, 0)`).run(sid(1));
  const names = { 'Galles Afon Biga': 'Wales Afon Biga' };
  assert.deepEqual(await stageNames(f.env), names);
  f.asked.length = 0;
  assert.deepEqual(await stageNames(f.env), names);
  assert.ok(!f.asked.some((q) => /replay_runs/.test(q)), f.asked.join('\n'));
});

test('a road sent for a stage that has one: no other stage\'s road is read; one under another name is still found by its own', async () => {
  const f = world(), token = 'a'.repeat(64);
  f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(1), 'Ann');
  f.db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(createHash('sha256').update(token).digest('hex'), sid(1));
  const road = (n, x = 0) => Array.from({ length: n }, (_, i) => [x + i * 10, Math.round(Math.sin(i / 20) * 50)]);
  const put = (track, pts, length) => f.db.prepare("INSERT INTO routes (track, points, length, updated, contributed_by) VALUES (?, ?, ?, 0, 'x')").run(track, JSON.stringify(pts), length);
  const len = road(600).reduce((n, p, i, a) => (i ? n + Math.hypot(p[0] - a[i - 1][0], p[1] - a[i - 1][1]) : 0), 0);
  put('Wales Long', road(1800), len * 3);
  put('Wales Elsewhere', road(600, 9000), len);
  put('Wales Afon Biga', road(600), len);
  const send = async (track) => {
    f.asked.length = 0;
    const res = await worker.fetch(new Request('https://acrdaily.com/api/routes/contribute', { method: 'POST',
      headers: { Authorization: `Bearer ${token}`, 'User-Agent': 'ACR-Daily/9.9.9 public', 'Content-Type': 'application/json' },
      body: JSON.stringify({ track, points: road(600), clockMs: 240000 }) }), f.env, { waitUntil() {} });
    return { status: res.status, body: await res.json(), roads: f.asked.filter((q) => /SELECT[^;]*\bpoints\b[^;]*FROM routes/.test(q)) };
  };
  const has = { ok: true, added: false, reason: 'this stage already has a route' };
  const known = await send('Wales Afon Biga');
  assert.deepEqual([known.status, known.body, known.roads], [200, has, []]);
  const other = await send('Galles Afon Biga');
  assert.deepEqual([other.status, other.body], [200, has]);
  assert.equal(other.roads.length, 1);
  assert.match(other.roads[0], /WHERE ABS\(length/, 'only the ones about as long');
});

test('/api/wrs while the database is overloaded: the last answer for two minutes, to the same viewer only; any other error is an error', async () => {
  const f = world(), now = Date.UTC(2027, 0, 9, 12, 30);
  const ask = async (path, at, me = null) => (await wrsApi(new Request('https://acrdaily.com' + path), f.env, path, me, at)).json();
  const good = await ask('/api/wrs', now), round = await ask('/api/wrs/s1r01', now);
  assert.equal(good.rounds.length, 12);
  f.state.down = OVERLOADED;
  assert.deepEqual(await ask('/api/wrs', now + MIN), { ...good, now: now + MIN });
  assert.deepEqual(await ask('/api/wrs/s1r01', now + MIN), { ...round, now: now + MIN });
  await assert.rejects(ask('/api/wrs', now + MIN, { steam_id: sid(1) }), /overloaded/, 'nobody is given another\'s page');
  await assert.rejects(ask('/api/wrs', now + 3 * MIN), /overloaded/, 'too long ago');
  f.state.down = 'D1_ERROR: no such column: x';
  await assert.rejects(ask('/api/wrs', now + MIN), /no such column/);
  f.state.down = null;
  assert.equal((await ask('/api/wrs', now + 3 * MIN)).now, now + 3 * MIN);
});
