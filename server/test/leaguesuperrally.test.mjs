// An organizer's rally with "back in after a retirement" (rules.superrally, CAREER's superrally offered to every event:
// Discord #general, 23 Dec 2026, e/922: a driver retired on SS3 at night and wanted to restart at day 2's service park):
// the retired entry is offered the next Service Park, rejoins once, and is ranked with the finishers by its total, each
// stage missed counted as the rule's minutes. On a real SQLite (schema.sql) through a stand-in for D1.
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 11, 23, 18, 0);
const [ANN, BEN] = [sid(1), sid(2)];
const STAGES = [{ track: 'Wales Afon Biga', day: 1, service: true, weather: 'Clear', time: '09:00' },
  { track: 'Wales Sweet Lamb', day: 1, service: false, weather: 'Clear', time: '21:00' },
  { track: 'Wales Afon Biga', day: 2, service: true, weather: 'Clear', time: '09:00' },
  { track: 'Wales Sweet Lamb', day: 2, service: false, weather: 'Clear', time: '10:00' }];

function world(rules) {
  const f = fakeD1();
  const { db } = f;
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben']]) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  db.prepare("INSERT INTO leagues (id, name, owner, public, code, created, kind) VALUES ('pub00001', 'Club', ?, 1, 'CODE0001', 0, 'rally')").run(ANN);
  db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES ('pub00001', ?, 0, 'member'), ('pub00001', ?, 0, 'member')").run(ANN, BEN);
  const id = db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created, hide)
    VALUES ('pub00001', 'Round 1', 'Wales', 'Ford Fiesta Rally2', ?, ?, ?, ?, 0, NULL)`).run(JSON.stringify(rules), JSON.stringify(STAGES),
    NOW - 3600000, NOW + 86400000).lastInsertRowid;
  // Ann has driven all four; Ben SS1, then is on SS2
  db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, on_stage, total_ms, started, updated)
    VALUES (?, ?, 'Ford Fiesta Rally2', 'finished', 4, NULL, 800000, 0, 0)`).run(id, ANN);
  db.prepare(`INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, splits, started, created)
    VALUES (?1, ?2, 0, 200000, 0, NULL, 0, 0), (?1, ?2, 1, 200000, 0, NULL, 0, 0), (?1, ?2, 2, 200000, 0, NULL, 0, 0),
    (?1, ?2, 3, 200000, 0, NULL, 0, 0)`).run(id, ANN);
  db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, on_stage, total_ms, started, updated)
    VALUES (?, ?, 'Ford Fiesta Rally2', 'running', 1, NULL, 190000, 0, 0)`).run(id, BEN);
  db.prepare(`INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, splits, started, created)
    VALUES (?, ?, 0, 190000, 0, NULL, 0, 0)`).run(id, BEN);
  return { ...f, id };
}

const call = async (env, path, me, body = null) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.2.28 public' },
    ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await leaguesApi(req, env, url.pathname, url, { steam_id: me, name: 'x' }, true, NOW);
  return { status: res.status, body: await res.json() };
};
const mine = async (env, id) => (await call(env, '/api/me/events', BEN)).body.events.find((e) => e.id === id);

test('retired on SS2 (night): back in at SS3, day 2\'s Service Park, once; ranked with the finishers', async () => {
  const { env, id } = world({ superrally: 10 });
  assert.equal((await call(env, `/api/events/${id}/begin`, BEN, { no: 1, at: NOW - 60000 })).body.status, 'running');
  assert.equal((await call(env, `/api/events/${id}/dnf`, BEN, { no: 1, reason: 'retired or left the stage' })).body.status, 'dnf');
  let e = await mine(env, id);
  assert.deepEqual(e.entry.superrallyOffer, { at: 2, minutes: 10, park: false }, 'SS3 opens day 2 with its own park');
  const r = await call(env, `/api/events/${id}/superrally`, BEN, {});
  assert.equal(r.status, 200, JSON.stringify(r.body));
  assert.deepEqual([r.body.status, r.body.done, r.body.superrally], ['running', 2, 2]);
  e = await mine(env, id);
  assert.deepEqual([e.entry.status, e.entry.done, e.entry.superrallyOffer], ['running', 2, undefined]);
  for (const k of [2, 3]) {
    await call(env, `/api/events/${id}/begin`, BEN, { no: k, at: NOW - 50000 + k });
    await call(env, `/api/events/${id}/stage`, BEN, { no: k, timeMs: 195000, penaltyMs: 0 });
  }
  const st = (await call(env, `/api/events/${id}`, BEN)).body.standings;
  // Ben: 190 + SS2 missed (10 min) + 195 + 195 = 1180 s, behind Ann's 800 s
  assert.deepEqual(st.map((x) => [x.name, x.status, x.rank, x.totalMs]), [['Ann', 'finished', 1, 800000], ['Ben', 'finished', 2, 1180000]]);
  assert.ok(st[1].stages[1].superrally);
  // once a rally (finished now: nothing to rejoin either)
  assert.equal((await call(env, `/api/events/${id}/superrally`, BEN, {})).status, 409);
});

test('without the rule: no offer, and the call is refused', async () => {
  const { env, id } = world({ retire: 5 });
  await call(env, `/api/events/${id}/begin`, BEN, { no: 1, at: NOW - 60000 });
  await call(env, `/api/events/${id}/dnf`, BEN, { no: 1, reason: 'retired or left the stage' });
  assert.equal((await mine(env, id)).entry.superrallyOffer, undefined);
  const r = await call(env, `/api/events/${id}/superrally`, BEN, {});
  assert.equal(r.status, 409);
  assert.match(r.body.error, /no superrally/);
});

test('a missed stage at its slowest time and the minutes, by the organizer\'s choice (issue #233)', async () => {
  const { env, db, id } = world({ superrally: 5, superrallyAs: 'slowest' });
  // (a third driver, slower on SS2 than Ann: 8 minutes, more than the 5 alone)
  const CAT3 = sid(3);
  db.prepare("INSERT INTO players (steam_id, name, created) VALUES (?, 'Cid', 0)").run(CAT3);
  db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, on_stage, total_ms, started, updated)
    VALUES (?, ?, 'Ford Fiesta Rally2', 'running', 2, NULL, 700000, 0, 0)`).run(id, CAT3);
  db.prepare(`INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, splits, started, created)
    VALUES (?1, ?2, 0, 220000, 0, NULL, 0, 0), (?1, ?2, 1, 470000, 10000, NULL, 0, 0)`).run(id, CAT3);
  await call(env, `/api/events/${id}/begin`, BEN, { no: 1, at: NOW - 60000 });
  await call(env, `/api/events/${id}/dnf`, BEN, { no: 1, reason: 'retired or left the stage' });
  assert.deepEqual((await mine(env, id)).entry.superrallyOffer, { at: 2, minutes: 5, slowest: true, park: false }, 'the app says it');
  await call(env, `/api/events/${id}/superrally`, BEN, {});
  for (const k of [2, 3]) {
    await call(env, `/api/events/${id}/begin`, BEN, { no: k, at: NOW - 50000 + k });
    await call(env, `/api/events/${id}/stage`, BEN, { no: k, timeMs: 195000, penaltyMs: 0 });
  }
  const st = (await call(env, `/api/events/${id}`, BEN)).body.standings, ben = st.find((x) => x.name === 'Ben');
  // SS2: Cid's 8:00 (with his penalties) + 5 min = 13 min, never faster than driving it
  assert.deepEqual([ben.stages[1].totalMs, ben.totalMs, ben.status, ben.rank], [780000, 190000 + 780000 + 390000, 'finished', 2]);
});
