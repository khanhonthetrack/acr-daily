// What keeps the database's answers small (1 Jan 2027, "D1 DB is overloaded"): a kept copy's body asked for once an instance, and never older
// than the table's (src/cache.js); a ghost's trace from the row once (src/traces.js); the entries without their cars (src/leaguesapi.js).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { cached, dropCached } from '../src/cache.js';
import { keptTrace, packTrace } from '../src/traces.js';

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
  const DB = db('CREATE TABLE runs (id INTEGER, trace TEXT); CREATE TABLE tt_runs (id INTEGER, trace TEXT)'), env = { DB };
  DB.raw.prepare('INSERT INTO runs VALUES (1, ?), (2, NULL)').run(await packTrace('[[0,1,2]]'));
  DB.raw.prepare('INSERT INTO tt_runs VALUES (1, ?)').run('[[9]]');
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
