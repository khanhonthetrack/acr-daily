// CAREER > LICENCES (src/licences.js): five licences, Rookie's fifteen tests (five countries, three each, each with its
// own road written as pace notes), the stage's names as ACR Remixer makes them, medal times from the stage's length,
// and on a real SQLite (schema.sql) through the D1 stand-in: the stage's length kept, runs, each driver's best, the
// board, a licence earned and the next one opened.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { LC, LICENCES, fnvTag, licencesApi, medalOf, medalTimes, stageNames, testOf } from '../src/licences.js';
import { levelOf } from '../src/hardcore.js';
import { carByName } from '../src/cars.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 11, 7, 12, 0);

test('five licences, Rookie first with fifteen tests: five countries, three each, every one its own road and words', () => {
  assert.deepEqual(LICENCES.map((l) => l.id), ['rookie', 'club', 'national', 'continental', 'world']);
  const r = LICENCES[0].tests;
  assert.equal(r.length, 15);
  const rallies = r.map((t) => levelOf(t.level).rally);
  assert.deepEqual([...new Set(rallies)], ['Wales', 'Greece', 'Alsace', 'Sweden', 'Monte Carlo']);
  for (const x of new Set(rallies)) assert.equal(rallies.filter((y) => y === x).length, 3, x);
  assert.equal(new Set(r.map((t) => stageNames(t).level)).size, 15, 'fifteen different stages');
  for (const t of r) {
    assert.ok(carByName(t.car), t.car);
    assert.ok(t.title && t.focus && t.objective && t.learn && t.gold > 40 && t.gold < 160, t.title);
    assert.match(t.notes, /^((\d+|[LR][1-6]|long|short|tightens|opens|into|crest|dip)( |$))+$/, t.notes);
  }
});

test('the stage\'s names as ACR Remixer gives them: SGN + FNV-1a of the notes + the stage', () => {
  assert.equal(fnvTag('150 l4 150 r4 150 l3 150 r3 120'), 'AA0375C8');   // (the remixer's own _fnv_tag, run on it)
  const n = stageNames(testOf('rookie-01').test);
  assert.deepEqual(n, { level: 'SGNAA0375C8HafrenSouth', stageId: 'SGNAA0375C8HafrenSouthFullForward',
    trackPrefix: 'Wales Hafren South · from paceno' });
  assert.equal(LC.remixer, '0.4.5');
});

test('medal times: the stage\'s length at gold\'s average speed; silver +10 %, bronze +25 %', () => {
  const t = { gold: 90 };
  const m = medalTimes(t, 1500);
  assert.deepEqual(m, { gold: 60000, silver: 66000, bronze: 75000 });
  assert.equal(medalTimes(t, null), null);
  assert.deepEqual([medalOf(m, 59000), medalOf(m, 60000), medalOf(m, 65000), medalOf(m, 74000), medalOf(m, 80000)],
    ['gold', 'gold', 'silver', 'bronze', null]);
});

function world() {
  const f = fakeD1();
  for (let i = 1; i <= 3; i++) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'Driver ' + i);
  const json = (data, status = 200) => ({ status, data });
  const err = (msg, status = 400) => ({ status, data: { error: msg } });
  const deps = { json, err, splits: [0.25, 0.5, 0.75], tooOld: () => null };
  const me = (i) => f.db.prepare('SELECT * FROM players WHERE steam_id = ?').get(sid(i));
  const call = (method, path, { who = null, body, query = '' } = {}) => {
    const url = new URL('https://acrdaily.test' + path + query);
    const req = new Request(url, { method, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
    return licencesApi(req, f.env, path, url, who ? me(who) : null, true, NOW, deps);
  };
  return { ...f, call };
}
const ROUTE = Array.from({ length: 160 }, (_, i) => [i * 10, 0]);
const run = (ch, totalMs, o = {}) => ({ challengeId: ch.id, track: ch.trackPrefix + 'tes · 1.6 km', car: ch.car, status: 'finished',
  clockMs: totalMs, resets: 0, totalMs, startedAt: NOW / 1000 - 120, official: { timeMs: totalMs, penaltyMs: 0 },
  trace: Array.from({ length: 161 }, (_, i) => [i * totalMs / 160, i * 10, 0, 60, 0]), ...o });

test('a test driven: its length kept from the first app, runs, each driver\'s best on the board with its medal', async () => {
  const w = world();
  let o = (await w.call('GET', '/api/licences')).data;
  assert.deepEqual(o.licences.map((l) => [l.id, l.open, l.comingSoon]),
    [['rookie', true, false], ['club', false, true], ['national', false, true], ['continental', false, true], ['world', false, true]]);
  const ch = o.licences[0].tests[0];
  assert.equal(ch.id, 'lc:rookie-01');
  assert.equal(ch.medals, null, 'no length yet');
  assert.deepEqual(ch.remix, { level: 'WalesS4HafrenSouth', notes: '150 L4 150 R4 150 L3 150 R3 120', version: '0.4.5',
    name: 'SGNAA0375C8HafrenSouth', stageId: 'SGNAA0375C8HafrenSouthFullForward' });
  assert.equal((await w.call('POST', '/api/licences/route', { body: { test: 'rookie-01', route: ROUTE, lengthM: 1600 } })).status, 401);
  assert.equal((await w.call('POST', '/api/licences/route', { who: 1, body: { test: 'rookie-01', route: ROUTE, lengthM: 1600 } })).data.lengthM, 1600);
  assert.equal((await w.call('POST', '/api/licences/route', { who: 2, body: { test: 'rookie-01', route: ROUTE, lengthM: 1900 } })).data.lengthM, 1600,
    'the first stays');
  o = (await w.call('GET', '/api/licences', { who: 1 })).data;
  const t1 = o.licences[0].tests[0];
  assert.deepEqual(t1.medals, medalTimes(testOf('rookie-01').test, 1600));
  // runs: the wrong car, refused; a slow one, then a faster one
  assert.equal((await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, 90000, { car: 'Lancia Stratos HF' }) })).status, 422);
  let r = (await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, t1.medals.bronze - 1000) })).data;
  assert.deepEqual([r.medal, r.rank, r.best], ['bronze', 1, true]);
  r = (await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, t1.medals.silver + 50000) })).data;
  assert.deepEqual([r.medal, r.best, r.bestMedal], [null, false, 'bronze'], 'slower: the best stays');
  r = (await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, t1.medals.gold - 500) })).data;
  assert.deepEqual([r.medal, r.best], ['gold', true]);
  await w.call('POST', '/api/licences/runs', { who: 2, body: run(t1, t1.medals.silver) });
  const b = (await w.call('GET', '/api/licences/board', { query: '?test=rookie-01' })).data;
  assert.deepEqual(b.entries.map((e) => [e.name, e.rank, e.medal, e.runs]), [['Driver 1', 1, 'gold', 3], ['Driver 2', 2, 'silver', 1]]);
  assert.equal((await w.call('GET', '/api/licences/board', { query: '?test=rookie-99' })).status, 404);
  const mine = (await w.call('GET', '/api/licences', { who: 1 })).data.licences[0];
  assert.deepEqual([mine.passed, mine.golds, mine.earned, mine.tests[0].me.medal, mine.tests[0].me.runs], [1, 1, false, 'gold', 3]);
});

test('Rookie earned with bronze or better on all fifteen; Club opens then (once it has tests)', async () => {
  const w = world();
  const tests = (await w.call('GET', '/api/licences')).data.licences[0].tests;
  for (const ch of tests) {
    await w.call('POST', '/api/licences/route', { who: 1, body: { test: ch.test, route: ROUTE, lengthM: 1600 } });
  }
  const withMedals = (await w.call('GET', '/api/licences')).data.licences[0].tests;
  for (const ch of withMedals) {
    assert.equal((await w.call('POST', '/api/licences/runs', { who: 3, body: run(ch, ch.medals.bronze) })).status, 200, ch.test);
  }
  const l = (await w.call('GET', '/api/licences', { who: 3 })).data.licences;
  assert.deepEqual([l[0].earned, l[0].gold, l[0].passed], [true, false, 15]);
  assert.equal(l[1].open, false, 'Club: no tests yet');
});
