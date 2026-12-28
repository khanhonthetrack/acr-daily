// The shakedown (dg_uba1988 on Discord, 24 Dec 2026): an event's first stage may be one, driven before SS1 to try the car.
// Its time counts for nobody, and retiring on it takes the driver on to SS1.
import test from 'node:test';
import assert from 'node:assert/strict';
import { checkEvent, eventStandings, shakedownOf, ssName } from '../src/leagues.js';
import { leaguesApi } from '../src/leaguesapi.js';
import { exportEvents, importEvents, templateCsv, templateXlsx } from '../src/eventsheet.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 11, 24, 18, 0);
const [ANN, BEN, CAT] = [sid(1), sid(2), sid(3)];
const CAR = 'Skoda Fabia RS Rally2';
const stage = (track, time, x = {}) => ({ track, day: 1, service: false, weather: 'Clear', time, ...x });
const SDN = stage('Wales Shake', '08:00', { shakedown: true, service: true });
const STAGES = [SDN, stage('Wales Afon Biga', '09:00', { service: true, leg: true }), stage('Wales Sweet Lamb', '10:00')];

function world(rules = {}) {
  const f = fakeD1();
  const { db } = f;
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben'], [CAT, 'Cat']]) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  db.prepare("INSERT INTO leagues (id, name, owner, public, code, created, kind) VALUES ('club0001', 'Club', ?, 1, 'CODE0001', 0, 'league')").run(ANN);
  db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES ('club0001', ?, 0, 'member'), ('club0001', ?, 0, 'member')").run(BEN, CAT);
  const id = db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created, hide)
    VALUES ('club0001', 'Round 1', 'Wales', ?, ?, ?, ?, ?, 0, NULL)`).run(CAR, JSON.stringify(rules), JSON.stringify(STAGES),
    NOW - 3600000, NOW + 86400000).lastInsertRowid;
  return { ...f, id };
}
const call = async (env, path, me, body = null, { app = '0.2.29', now = NOW } = {}) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': `ACR-Daily/${app} public` },
    ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await leaguesApi(req, { ...env, SHAKEDOWN_MIN_APP: '0.2.29' }, url.pathname, url, { steam_id: me, name: 'x' }, true, now);
  return { status: res.status, body: await res.json() };
};
const mine = async (env, id, who) => (await call(env, '/api/me/events', who)).body.events.find((e) => e.id === id).entry;
const post = (env, id, who, action, body, o) => call(env, `/api/events/${id}/${action}`, who, body, o);

const CATALOG = { rallies: [{ name: 'Wales', surface: 'gravel', stages: ['Wales Shake', 'Wales Afon Biga', 'Wales Sweet Lamb']
  .map((track) => ({ track, name: track.slice(6), lengthM: 5000 })) }],
classes: [{ cls: 'Rally2/R5', group: 'Modern', cars: [CAR] }], cars: [{ name: CAR, cls: 'Rally2/R5' }], weathers: [{ id: 'Clear', label: 'Clear' }] };
const form = (stages, x = {}) => ({ name: 'Round 1', rally: 'Wales', car: CAR, rules: {}, stages, opens: NOW, closes: NOW + 7 * 86400000, ...x });

test('its place in the stage numbers', () => {
  assert.deepEqual([0, 1, 2].map((k) => ssName(STAGES, k)), ['Shakedown', 'SS1', 'SS2']);
  assert.equal(shakedownOf(STAGES.slice(1)), 0);
  assert.equal(ssName(STAGES.slice(1), 0), 'SS1');
});

test('the form: only the first stage, on a stage of its own, with a rally after it, where it is offered', () => {
  const plain = [stage('Wales Afon Biga', '08:00'), stage('Wales Sweet Lamb', '10:00')];
  const ok = checkEvent(form([{ ...SDN, time: '09:00' }, ...plain]), CATALOG, NOW, { shakedown: true });
  assert.equal(ok.error, undefined);
  assert.deepEqual(ok.value.stages.map((s) => [!!s.shakedown, !!s.leg, s.service]), [[true, false, true], [false, true, true], [false, false, false]]);
  const err = (stages, opts = { shakedown: true }) => checkEvent(form(stages), CATALOG, NOW, opts).error;
  assert.match(err([SDN, ...plain], {}), /only a rally or a championship event/);
  assert.match(err([SDN]), /add a stage after/);
  assert.match(err([plain[0], { ...SDN, time: '09:00' }]), /only the first stage/);
  assert.match(err([{ ...SDN, track: 'Wales Sweet Lamb' }, ...plain]), /doesn't use/);
  assert.match(err([SDN, plain[0], { ...plain[1], time: '07:00' }]), /^SS2 starts after SS1/);
});

test('the road at the start (issue #135): an app before ROAD_MIN_APP is refused at the start; the form offers it once that app is out', async () => {
  const { env, db, id } = world();
  db.prepare('UPDATE league_events SET stages = ? WHERE id = ?').run(JSON.stringify(STAGES.map((s, k) => (k === 1 ? { ...s, road: 'Wet' } : s))), id);
  const e = { ...env, ROAD_MIN_APP: '0.2.30' };
  const no = await post(e, id, BEN, 'start', { car: CAR, at: NOW - 900000 });
  assert.deepEqual([no.status, /road at the start/.test(no.body.error)], [426, true]);
  assert.equal((await post(e, id, BEN, 'start', { car: CAR, at: NOW - 900000 }, { app: '0.2.30' })).status, 200);
  assert.deepEqual((await call({ ...e, LATEST_VERSION: '0.2.29' }, '/api/catalog', BEN)).body.roads, []);
  assert.equal((await call({ ...e, LATEST_VERSION: '0.2.30' }, '/api/catalog', BEN)).body.roads.length, 6);
});

test('driven: its time is in no total and no position', async () => {
  const { env, id } = world();
  assert.equal((await post(env, id, BEN, 'start', { car: CAR, at: NOW - 900000 }, { app: '0.2.28' })).status, 426);
  assert.equal((await post(env, id, BEN, 'start', { car: CAR, at: NOW - 900000 })).status, 200);
  assert.deepEqual((await post(env, id, BEN, 'stage', { no: 0, timeMs: 200000, penaltyMs: 10000 })).body.status, 'running');
  assert.equal((await mine(env, id, BEN)).totalMs, 0);
  await post(env, id, BEN, 'begin', { no: 1, at: NOW - 600000 });
  await post(env, id, BEN, 'stage', { no: 1, timeMs: 300000, penaltyMs: 0 });
  await post(env, id, BEN, 'begin', { no: 2, at: NOW - 200000 });
  assert.equal((await post(env, id, BEN, 'stage', { no: 2, timeMs: 150000, penaltyMs: 0 })).body.status, 'finished');
  const e = (await call(env, `/api/events/${id}`, CAT)).body, r = e.standings[0];
  assert.equal(r.totalMs, 450000);
  assert.deepEqual([r.stages[0].shakedown, r.stages[0].timeMs, r.stages[0].totalMs, r.stages[0].pos], [true, 210000, 0, null]);
  assert.equal(r.stages[1].pos, 1);
  assert.equal(e.stages[0].shakedown, true);
});

test('driven again until SS1 starts, where its maker lets drivers (issue #199): only the last run is kept', async () => {
  const again = (w, who = BEN) => post(w.env, w.id, who, 'again', {});
  const one = world();
  await post(one.env, one.id, BEN, 'start', { car: CAR, at: NOW - 900000 });
  await post(one.env, one.id, BEN, 'stage', { no: 0, timeMs: 200000, penaltyMs: 0 });
  assert.equal((await again(one)).status, 409, 'not in this event');
  assert.equal((await mine(one.env, one.id, BEN)).done, 1);
  const w = world({ shakedownAgain: true }), { env, db, id } = w;
  assert.equal((await again(w)).status, 409, 'not started');
  await post(env, id, BEN, 'start', { car: CAR, at: NOW - 900000 });
  await post(env, id, BEN, 'stage', { no: 0, timeMs: 200000, penaltyMs: 0 });
  assert.deepEqual((await again(w)).body, { done: 0, status: 'running', shakedown: true });
  assert.equal((await again(w)).status, 200, 'sent twice');
  assert.equal((await post(env, id, BEN, 'begin', { no: 0, at: NOW - 700000 })).body.status, 'running');
  await post(env, id, BEN, 'stage', { no: 0, timeMs: 190000, penaltyMs: 0 });
  await again(w);                                                     // (a third time, retired on)
  await post(env, id, BEN, 'begin', { no: 0, at: NOW - 600000 });
  assert.deepEqual((await post(env, id, BEN, 'dnf', { no: 0, reason: 'retired' })).body, { done: 1, status: 'running', shakedown: true });
  await again(w);
  await post(env, id, BEN, 'begin', { no: 0, at: NOW - 500000 });
  await post(env, id, BEN, 'stage', { no: 0, timeMs: 185000, penaltyMs: 0 });
  assert.deepEqual(db.prepare('SELECT time_ms, retired FROM league_stage_times WHERE event_id = ?').all(id).map((r) => ({ ...r })), [{ time_ms: 185000, retired: null }]);
  await post(env, id, BEN, 'begin', { no: 1, at: NOW - 400000 });
  assert.equal((await again(w)).status, 409, 'SS1 started');
  await post(env, id, BEN, 'stage', { no: 1, timeMs: 300000, penaltyMs: 0 });
  assert.equal((await again(w)).status, 409);
  let e = await mine(env, id, BEN);
  assert.deepEqual([e.done, e.totalMs, e.onStage], [2, 300000, undefined], 'nothing of the rally touched');
  await post(env, id, BEN, 'begin', { no: 2, at: NOW - 200000 });
  e = await mine(env, id, BEN);
  assert.equal(e.onStage, 2, 'begun and not finished: the app asks before a second start (issue #202)');
});

test('the rule is kept only with a shakedown', () => {
  const plain = [stage('Wales Afon Biga', '09:00'), stage('Wales Sweet Lamb', '10:00')];
  const rule = (stages) => checkEvent(form(stages, { rules: { shakedownAgain: true } }), CATALOG, NOW, { shakedown: true }).value.rules.shakedownAgain;
  assert.deepEqual([rule([SDN, ...plain]), rule(plain)], [true, undefined]);
});

test('a PC a day ahead: SS1 is no start after the close, and what follows counts (27 Dec 2026: all of a driver\'s stages were lost)', async () => {
  const { env, db, id } = world();
  const AHEAD = 86400000;
  db.prepare('UPDATE league_events SET closes = ? WHERE id = ?').run(NOW + AHEAD / 2, id);
  await post(env, id, BEN, 'start', { car: CAR, at: NOW - 900000 + AHEAD });
  await post(env, id, BEN, 'stage', { no: 0, timeMs: 150000, penaltyMs: 0 });
  assert.equal((await post(env, id, BEN, 'begin', { no: 1, at: NOW - 600000 + AHEAD })).status, 200);
  assert.equal((await post(env, id, BEN, 'stage', { no: 1, timeMs: 200000, penaltyMs: 0 })).status, 200);
  // (its start sent late, after the close: by when it was; one made after the close is refused, whatever its clock)
  db.prepare('UPDATE league_events SET closes = ? WHERE id = ?').run(NOW - 60000, id);
  db.prepare('UPDATE league_entries SET done = 1, on_stage = NULL WHERE event_id = ?').run(id);
  assert.equal((await post(env, id, BEN, 'begin', { no: 1, at: NOW + AHEAD })).status, 409);
  assert.equal((await post(env, id, BEN, 'begin', { no: 1, at: NOW - 600000 })).status, 200);
});

test('retired on it: on to SS1, not out of the rally; sent twice is once', async () => {
  const { env, db, id } = world();
  await post(env, id, BEN, 'start', { car: CAR, at: NOW - 900000 });
  const d = await post(env, id, BEN, 'dnf', { no: 0, reason: 'retired' });
  assert.deepEqual(d.body, { done: 1, status: 'running', shakedown: true });
  assert.deepEqual((await post(env, id, BEN, 'dnf', { no: 0, reason: 'retired' })).body, d.body);
  let e = await mine(env, id, BEN);
  assert.deepEqual([e.status, e.done], ['running', 1]);
  assert.equal((await post(env, id, BEN, 'begin', { no: 1, at: NOW - 600000 })).status, 200);
  await post(env, id, BEN, 'stage', { no: 1, timeMs: 300000, penaltyMs: 0 });
  // (the shakedown's DNF, arriving late, never touches the rally)
  assert.equal((await post(env, id, BEN, 'dnf', { no: 0, reason: 'retired' })).body.status, 'running');
  // a DNF from SS1 on is a DNF
  await post(env, id, BEN, 'begin', { no: 2, at: NOW - 200000 });
  await post(env, id, BEN, 'dnf', { no: 2, reason: 'retired' });
  e = await mine(env, id, BEN);
  assert.equal(e.status, 'dnf');
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM league_stage_times WHERE event_id = ? AND stage_no = 0').get(id).n, 1);
});

test('started again after a crash; nobody is a DNF for the shakedown alone', async () => {
  const { env, id } = world();
  await post(env, id, BEN, 'start', { car: CAR, at: NOW - 900000 });
  assert.equal((await post(env, id, BEN, 'begin', { no: 0, at: NOW - 600000 })).status, 200);
  assert.equal((await mine(env, id, BEN)).status, 'running');
  const ev = { stages: STAGES, closes: NOW };
  const entry = { steam_id: BEN, name: 'Ben', car: CAR, status: 'running', done: 1, on_stage: null, total_ms: 0 };
  const times = [{ steam_id: BEN, stage_no: 0, time_ms: 200000, penalty_ms: 0 }];
  assert.equal(eventStandings(ev, [entry], times, NOW - 1000).rows.length, 1);
  assert.equal(eventStandings(ev, [entry], times, NOW + 30 * 86400000).rows.length, 0);
});

test('the stewards: no time, penalty or cancelling on it', async () => {
  const { env, id } = world();
  await post(env, id, BEN, 'start', { car: CAR, at: NOW - 900000 });
  await post(env, id, BEN, 'stage', { no: 0, timeMs: 200000, penaltyMs: 0 });
  for (const [a, b] of [['steward', { op: 'time', stage: 1, timeMs: 100000 }], ['steward', { op: 'cancel', stage: 1 }], ['penalty', { stage: '1', seconds: '5' }]]) {
    assert.equal((await post(env, id, ANN, a, { steamId: BEN, reason: 'a check', ...b })).status, 400, `${a} ${b.op || ''}`);
  }
  assert.equal((await post(env, id, ANN, 'penalty', { steamId: BEN, reason: 'a check', stage: '2', seconds: '5' })).status, 200);
});

test('a warm-up: its car\'s damage is never kept, SS1\'s is', async () => {
  const { env, id } = world();
  const damage = { Engine: 12.5 };
  await post(env, id, BEN, 'start', { car: CAR, at: NOW - 900000 });
  await post(env, id, BEN, 'stage', { no: 0, timeMs: 200000, penaltyMs: 0, damage, carState: 'eJwDAAAAAAE=' });
  let e = await mine(env, id, BEN);
  assert.deepEqual([e.done, e.damage, e.carState], [1, null, null]);
  await post(env, id, BEN, 'begin', { no: 1, at: NOW - 600000 });
  await post(env, id, BEN, 'stage', { no: 1, timeMs: 300000, penaltyMs: 0, damage });
  e = await mine(env, id, BEN);
  assert.deepEqual([e.damage.no, e.damage.parts], [1, damage]);
});

test('every stage after it cancelled: finished, the shakedown never holds anyone back', async () => {
  const { env, id } = world();
  const cancel = (op, no) => post(env, id, ANN, 'steward', { op, stage: no, reason: 'the stage broke' });
  await post(env, id, BEN, 'start', { car: CAR, at: NOW - 900000 });
  await post(env, id, BEN, 'dnf', { no: 0, reason: 'retired' });
  await post(env, id, CAT, 'start', { car: CAR, at: NOW - 900000 });      // (still on the shakedown)
  await cancel('cancel', 2);
  assert.deepEqual([await mine(env, id, BEN), await mine(env, id, CAT)].map((e) => [e.status, e.done]), [['running', 1], ['running', 0]]);
  await cancel('cancel', 3);
  assert.deepEqual([await mine(env, id, BEN), await mine(env, id, CAT)].map((e) => [e.status, e.done]), [['finished', 3], ['finished', 3]]);
  // SS2 counts again: both have it to drive, nobody the shakedown
  assert.equal((await cancel('uncancel', 3)).status, 200);
  assert.deepEqual([await mine(env, id, BEN), await mine(env, id, CAT)].map((e) => [e.status, e.done]), [['running', 2], ['running', 2]]);
});

test('retired on it with nothing but cancelled stages after it: finished', async () => {
  const { env, db, id } = world();
  const stages = STAGES.map((s, k) => (k ? { ...s, cancelled: { reason: 'broke', by: ANN, at: NOW } } : s));
  await post(env, id, BEN, 'start', { car: CAR, at: NOW - 900000 });
  db.prepare('UPDATE league_events SET stages = ? WHERE id = ?').run(JSON.stringify(stages), id);
  assert.deepEqual((await post(env, id, BEN, 'dnf', { no: 0, reason: 'retired' })).body, { done: 3, status: 'finished', shakedown: true });
});

test('driven without the app watching: on to SS1, whatever the retirement rule', async () => {
  const { env, id } = world();
  await post(env, id, BEN, 'start', { car: CAR, at: NOW - 900000 });
  assert.deepEqual((await post(env, id, BEN, 'missed', { no: 0 })).body, { done: 1, status: 'running', shakedown: true });
});

test('a sheet: "shakedown" in the first row\'s Service park, and back out again', () => {
  const imp = (rows, mode = 'rally') => importEvents(`Event,Opens,Closes,Car,Day,Stage,Time,Service park\n${rows.join('\n')}`.split('\n').map((l) => l.split(',')), CATALOG, { mode, now: NOW, tz: 'UTC' });
  const one = [`Rally,2026-12-25 18:00,2026-12-27 18:00,${CAR},1,Wales: Shake,10:00,shakedown`, ',,,,1,Wales: Afon Biga,09:00,', ',,,,1,Wales: Sweet Lamb,11:00,yes'];
  const r = imp(one);
  assert.deepEqual(r.errors, []);
  const ev = r.events[0];
  assert.equal(ev.summary.stages, 2);
  assert.deepEqual(ev.body.stages.map((s) => !!s.shakedown), [true, false, false]);
  assert.ok(imp(one, 'cup').errors.length);
  const back = exportEvents([{ name: 'Rally', opens: NOW, closes: NOW + 1, car: CAR, rules: {}, stages: ev.body.stages }], CATALOG)[0];
  assert.deepEqual(back.map((x) => x.service), ['shakedown', '', 'yes']);
  assert.ok(templateCsv(CATALOG, 'rally', { now: NOW }).length && templateXlsx(CATALOG, 'rally', { now: NOW }).length);
});
