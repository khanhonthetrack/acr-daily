// The school's FREE ROAM boards (src/roam.js): a driver's best kept (higher for speeds, points, airtime; lower for
// times), values out of range refused, each board's top with names, mine.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { BOARDS, ROAM_CREDITS, dailyIds, dailyStage, dailyTasks, roamApi } from '../src/roam.js';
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
  assert.deepEqual(await call(env, post({ board: 'trap-tarmac', value: 150, car: 'Polo' }), ann), [200, { ok: true, best: true, rank: 1, of: 1, mine: 150, paid: 0 }]);
  assert.deepEqual(await call(env, post({ board: 'trap-tarmac', value: 140 }), ann), [200, { ok: true, best: false, rank: 1, of: 1, mine: 150, paid: 0 }], 'slower: not kept');
  await call(env, post({ board: 'trap-tarmac', value: 162 }), ben);
  await call(env, post({ board: 'climb', value: 190000 }), ann);
  assert.deepEqual(await call(env, post({ board: 'climb', value: 180000 }), ann), [200, { ok: true, best: true, rank: 1, of: 1, mine: 180000, paid: 0 }], 'faster: kept');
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
  assert.deepEqual(await at(post({ board: 'daily-20261217', value: 120000, car: 'Alpine A110 1.8' }), ann), [200, { ok: true, best: true, rank: 1, of: 1, mine: 120000, paid: 0 }]);
  assert.deepEqual(await at(post({ board: 'daily-20261217', value: 125000 }), ann), [200, { ok: true, best: false, rank: 1, of: 1, mine: 120000, paid: 0 }], 'slower');
  assert.deepEqual(await at(post({ board: 'daily-20261217', value: 110000 }), ben), [200, { ok: true, best: true, rank: 1, of: 2, mine: 110000, paid: 0 }]);
  assert.deepEqual((await at(post({ board: 'daily-20261217', value: 121000 }), ann))[1], { ok: true, best: false, rank: 2, of: 2, mine: 120000, paid: 0 }, 'my place: second');
  assert.equal((await at(post({ board: 'daily-20261216', value: 110000 }), ben))[0], 200, 'yesterday: a lap past midnight');
  assert.equal((await at(post({ board: 'daily-20261215', value: 110000 }), ben))[0], 404, 'older: no');
  assert.equal((await at(post({ board: 'daily-20261217', value: 9000 }), ben))[0], 400, 'too fast');
  const [, d] = await at(get(), ann);
  assert.deepEqual(d.boards['daily-20261217'].map((r) => [r.rank, r.name, r.value]), [[1, 'Ben', 110000], [2, 'Ann', 120000]]);
  assert.equal(d.mine['daily-20261217'], 120000);
  assert.ok('daily-20261216' in d.boards);
});

test('credits: SCHOOL DAILY +40 the first time on the day\'s board, each daily task +20 once; credits off: none', async () => {
  const { env, db } = fakeD1();
  db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run('1', 'Ann');
  env.CREDITS_FROM = '2026-01-01';
  const now = Date.UTC(2026, 11, 18, 12, 0, 0);
  const at = async (req, me = { steam_id: '1' }) => {
    const r = await roamApi(req, env, new URL(req.url).pathname, me, true, now, { json, err });
    return [r.status, await r.json()];
  };
  const task = (body) => new Request('https://x/api/roam/task', { method: 'POST', body: JSON.stringify(body) });
  assert.equal((await at(post({ board: 'daily-20261218', value: 130000 })))[1].paid, ROAM_CREDITS.daily);
  assert.equal((await at(post({ board: 'daily-20261218', value: 120000 })))[1].paid, 0, 'once a day');
  assert.equal((await at(post({ board: 'trap-tarmac', value: 150 })))[1].paid, 0, 'the other boards: nothing');
  const ids = (await dailyTasks('2026-12-18')).map((t) => t.id);
  assert.deepEqual(ids, ['lap-1', 'air-1', 'catmouse-1'], "the app's own pick (roam.py daily_tasks)");
  for (const id of ids) assert.deepEqual(await at(task({ day: '2026-12-18', task: id })), [200, { ok: true, paid: ROAM_CREDITS.task }]);
  assert.equal((await at(task({ day: '2026-12-18', task: 'lap-1' })))[1].paid, 0, 'each once');
  assert.equal((await at(task({ day: '2026-12-18', task: 'speed-165' })))[0], 400, "not one of the day's");
  assert.equal((await at(task({ day: '2026-12-10', task: 'lap-1' })))[0], 400, 'an old day');
  const total = db.prepare("SELECT SUM(delta) AS n FROM credit_ledger WHERE steam_id = '1'").get().n;
  assert.equal(total, ROAM_CREDITS.daily + 3 * ROAM_CREDITS.task, '+100 in all');
  delete env.CREDITS_FROM;
  assert.equal((await at(post({ board: 'daily-20261217', value: 130000 })))[1].paid, 0, 'credits off');
});

test("SCHOOL DAILY's day for the website: the app's run, car, weather and time; its board, the fastest first", async () => {
  const { env, db } = fakeD1();
  for (const [sid, name] of [['1', 'Ann'], ['2', 'Ben']]) {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid, name);
  }
  assert.deepEqual(await dailyStage('2026-12-18'), { day: '2026-12-18', board: 'daily-20261218', run: 'lap-tarmac',
    name: 'TARMAC LOOP', car: 'Citroen Xsara WRC', weather: 'FOG', time: '10:00', anyConditions: false }, 'as roam.py daily_stage');
  const now = Date.UTC(2026, 11, 18, 12, 0, 0);
  const call = async (req, me) => {
    const r = await roamApi(req, env, new URL(req.url).pathname, me, true, now, { json, err });
    return [r.status, await r.json()];
  };
  await call(post({ board: 'daily-20261218', value: 125000 }), { steam_id: '1' });
  await call(post({ board: 'daily-20261218', value: 120500 }), { steam_id: '2' });
  const [st, d] = await call(new Request('https://x/api/roam/daily?date=2026-12-18'), null);
  assert.equal(st, 200);
  assert.deepEqual(d.entries.map((e) => [e.rank, e.name, e.totalMs, e.gapMs]), [[1, 'Ben', 120500, 0], [2, 'Ann', 125000, 4500]]);
  assert.equal((await call(new Request('https://x/api/roam/daily?date=2026-12-25'), null))[0], 400, 'not a day to come');
});

test('SCHOOL DAILY from 19 Dec 2026: any weather and time of day count, each time\'s on the board', async () => {
  const { env, db } = fakeD1();
  for (const [sid, name] of [['1', 'Ann'], ['2', 'Ben'], ['3', 'Cat']]) {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid, name);
  }
  const d19 = await dailyStage('2026-12-19');
  assert.deepEqual([d19.weather, d19.time, d19.anyConditions], [null, null, true]);
  const now = Date.UTC(2026, 11, 19, 12, 0, 0);
  const call = async (req, me) => {
    const r = await roamApi(req, env, new URL(req.url).pathname, me, true, now, { json, err });
    return [r.status, await r.json()];
  };
  await call(post({ board: 'daily-20261219', value: 125000, weather: 'rain', tod: 1050 }), { steam_id: '1' });
  await call(post({ board: 'daily-20261219', value: 120500, weather: 'clear', tod: 720 }), { steam_id: '2' });
  await call(post({ board: 'daily-20261219', value: 130000, weather: 'snowstorm', tod: 99999 }), { steam_id: '3' });
  await call(post({ board: 'daily-20261219', value: 128000, weather: 'fog', tod: 480 }), { steam_id: '1' });   // (slower: not kept)
  const [, d] = await call(new Request('https://x/api/roam/daily?date=2026-12-19'), null);
  assert.deepEqual(d.entries.map((e) => [e.name, e.totalMs, e.weather, e.tod]),
    [['Ben', 120500, 'clear', '12:00'], ['Ann', 125000, 'rain', '17:30'], ['Cat', 130000, null, null]],
    'the best time\'s own conditions; ones the school has no name for: none');
  const [, b] = await call(new Request('https://x/api/roam'), null);
  assert.deepEqual(b.boards['daily-20261219'].map((r) => [r.name, r.weather, r.tod]), [['Ben', 'clear', '12:00'],
    ['Ann', 'rain', '17:30'], ['Cat', null, null]]);
});

test('the hill climb in two from SPLIT_FROM, as roam.py picks: the days before as the apps before pick', async () => {
  // (the user, 20 Dec 2026: "Maybe split into tarmac part and gravel part")
  const picks = await Promise.all(['2026-12-21', '2026-12-22', '2027-01-05'].map(dailyStage));
  assert.deepEqual(picks.map((d) => [d.run, d.car]), [['climb', 'Citroen Xsara WRC'], ['climb-tarmac', 'Peugeot 208 Rally4'],
    ['lap-tarmac', 'Peugeot 306 Maxi']], 'the app\'s own picks for these days');
  assert.equal(picks[1].name, 'TARMAC CLIMB');
  assert.ok(BOARDS['climb-tarmac'] && BOARDS['climb-gravel'] && BOARDS.climb, 'the old board kept for the apps before');
});
