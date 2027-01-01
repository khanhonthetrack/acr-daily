// The database meter (src/dbmeter.js): the same answers as without it, one line a measured request, nobody's id in it.
import test from 'node:test';
import assert from 'node:assert/strict';
import { metered, whenBusy } from '../src/dbmeter.js';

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
