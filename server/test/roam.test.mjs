// The school's FREE ROAM boards (src/roam.js): a driver's best kept (higher for speeds, points, airtime; lower for
// times), values out of range refused, each board's top with names, mine.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { BOARDS, dailyIds, roamApi } from '../src/roam.js';
import { fakeD1 } from './faked1.mjs';

const json = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { 'content-type': 'application/json' } });
const err = (msg, status = 400) => json({ error: msg }, status);
const post = (body) => new Request('https://x/api/roam/score', { method: 'POST', body: JSON.stringify(body) });
const get = () => new Request('https://x/api/roam');

async function setup() {
  const { env, db } = fakeD1();
  for (const [sid, name] of [['1', 'Ann'], ['2', 'Ben'], ['3', 'Cid']]) {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid, name);
  }
  return env;
}

const call = async (env, req, me, same = true) => {
  const r = await roamApi(req, env, new URL(req.url).pathname, me, same, 1000, { json, err });
  return [r.status, await r.json()];
};

test('bests kept the right way round, refused out of range, the boards with names and mine', async () => {
  const env = await setup();
  const ann = { steam_id: '1' }, ben = { steam_id: '2' };
  assert.deepEqual(await call(env, post({ board: 'trap-tarmac', value: 150, car: 'Polo' }), ann), [200, { ok: true, best: true, rank: 1, of: 1, mine: 150 }]);
  assert.deepEqual(await call(env, post({ board: 'trap-tarmac', value: 140 }), ann), [200, { ok: true, best: false, rank: 1, of: 1, mine: 150 }], 'slower: not kept');
  await call(env, post({ board: 'trap-tarmac', value: 162 }), ben);
  await call(env, post({ board: 'climb', value: 190000 }), ann);
  assert.deepEqual(await call(env, post({ board: 'climb', value: 180000 }), ann), [200, { ok: true, best: true, rank: 1, of: 1, mine: 180000 }], 'faster: kept');
  await call(env, post({ board: 'climb', value: 185000 }), ben);
  assert.equal((await call(env, post({ board: 'climb', value: 20000 }), ben))[0], 400, 'faster than the road allows');
  assert.equal((await call(env, post({ board: 'nope', value: 1 }), ben))[0], 404);
  assert.equal((await call(env, post({ board: 'climb', value: 190000 }), null))[0], 401);
  assert.equal((await call(env, post({ board: 'climb', value: 190000 }), ben, false))[0], 403);
  const [, d] = await call(env, get(), ann);
  assert.deepEqual(d.boards['trap-tarmac'].map((r) => [r.rank, r.name, r.value]), [[1, 'Ben', 162], [2, 'Ann', 150]]);
  assert.deepEqual(d.boards.climb.map((r) => [r.name, r.value]), [['Ann', 180000], ['Ben', 185000]], 'times: the lower first');
  assert.equal(d.boards['trap-tarmac'][1].car, 'Polo');
  assert.deepEqual(d.mine, { 'trap-tarmac': 150, climb: 180000 });
  assert.deepEqual(Object.keys(d.boards).sort(), [...Object.keys(BOARDS), ...dailyIds(1000)].sort(), 'every board, empty ones too');
});

test('the app\'s boards are the server\'s', async () => {
  const { readFileSync } = await import('node:fs');
  const py = readFileSync(new URL('../../client/acr_daily/roam.py', import.meta.url), 'utf8');
  const ids = [...py.matchAll(/'id': '([a-z-]+)'/g)].map((m) => m[1]);
  assert.deepEqual([...new Set(ids)].sort(), Object.keys(BOARDS).sort());
});

test('SCHOOL DAILY: today\'s and yesterday\'s boards taken and shown, the lower time kept, older days refused', async () => {
  const { env, db } = fakeD1();
  for (const [sid, name] of [['1', 'Ann'], ['2', 'Ben']]) {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid, name);
  }
  const now = Date.UTC(2026, 11, 17, 20, 0, 0);
  const at = async (req, me) => {
    const r = await roamApi(req, env, new URL(req.url).pathname, me, true, now, { json, err });
    return [r.status, await r.json()];
  };
  const ann = { steam_id: '1' }, ben = { steam_id: '2' };
  assert.deepEqual(await at(post({ board: 'daily-20261217', value: 120000, car: 'Alpine A110 1.8' }), ann), [200, { ok: true, best: true, rank: 1, of: 1, mine: 120000 }]);
  assert.deepEqual(await at(post({ board: 'daily-20261217', value: 125000 }), ann), [200, { ok: true, best: false, rank: 1, of: 1, mine: 120000 }], 'slower');
  assert.deepEqual(await at(post({ board: 'daily-20261217', value: 110000 }), ben), [200, { ok: true, best: true, rank: 1, of: 2, mine: 110000 }]);
  assert.deepEqual((await at(post({ board: 'daily-20261217', value: 121000 }), ann))[1], { ok: true, best: false, rank: 2, of: 2, mine: 120000 }, 'my place: second');
  assert.equal((await at(post({ board: 'daily-20261216', value: 110000 }), ben))[0], 200, 'yesterday: a lap past midnight');
  assert.equal((await at(post({ board: 'daily-20261215', value: 110000 }), ben))[0], 404, 'older: no');
  assert.equal((await at(post({ board: 'daily-20261217', value: 9000 }), ben))[0], 400, 'too fast');
  const [, d] = await at(get(), ann);
  assert.deepEqual(d.boards['daily-20261217'].map((r) => [r.rank, r.name, r.value]), [[1, 'Ben', 110000], [2, 'Ann', 120000]]);
  assert.equal(d.mine['daily-20261217'], 120000);
  assert.ok('daily-20261216' in d.boards);
});
