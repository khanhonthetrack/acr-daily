// A championship season's class lock (src/classlock.js, issue #190) through the real API on a real SQLite: the class of a driver's first
// round is theirs all season; the app is sent the cars of that class alone; every round has the same classes.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { classesIn } from '../src/classlock.js';
import { describeSeason } from '../src/leagues.js';
import { leaguesApi } from '../src/leaguesapi.js';
import { CARS } from '../src/cars.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, NOW = Date.UTC(2027, 0, 11, 12, 0);
const [OWN, ANN, BEN] = [sid(1), sid(2), sid(3)];
const NAMES = { [OWN]: 'Olga', [ANN]: 'Ann', [BEN]: 'Ben' };
const STAGES = [{ track: 'Alsace Obersteigen', day: 1, service: true, weather: 'Clear', time: '14:00' },
  { track: 'Alsace Obersteigen', day: 1, service: true, weather: 'Clear', time: '15:00' }];
const SEASON = { name: 'Cup 2027', points: { table: [10, 8, 6], finisher: 1 }, power: [], drop: 0 };
const by = (cls) => CARS.filter((c) => c.cls === cls).map((c) => c.name);
const count = new Map();
for (const c of CARS) count.set(c.cls, (count.get(c.cls) || 0) + 1);
const [A, B] = [...count].filter(([, n]) => n >= 2).map(([c]) => c);      // (two classes of several cars)
const C = [...count.keys()].find((c) => c !== A && c !== B);

async function call(env, who, path, body = null, now = NOW) {
  const url = new URL(`https://acrdaily.com${path}`), ua = { 'User-Agent': 'ACR-Daily/0.3.1 public' };
  const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', ...ua } } : { headers: ua });
  const res = await leaguesApi(req, env, url.pathname, url, who ? { steam_id: who, name: NAMES[who] } : null, true, now);
  return { status: res.status, body: await res.json() };
}
const ok = async (p) => { const r = await p; assert.ok(r.status < 300, JSON.stringify(r.body)); return r.body; };

function setup() {
  const f = fakeD1();
  for (const [s, n] of Object.entries(NAMES)) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  f.db.prepare("INSERT INTO leagues (id, name, owner, code, created) VALUES ('lg000001', 'Cup', ?, 'CODE2345', 0)").run(OWN);
  for (const s of Object.keys(NAMES)) f.db.prepare("INSERT INTO league_members (league_id, steam_id, joined) VALUES ('lg000001', ?, 0)").run(s);
  f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES ('Alsace Obersteigen', '[]', 5000, 0, 'AlsaceS4SaverneShort1Forward')").run();
  f.round = (name, season, classes, stages = STAGES) => Number(f.db.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car, car_class,
      car_classes, rules, stages, opens, closes, created) VALUES ('lg000001', ?, ?, 'Alsace', NULL, ?, ?, '{}', ?, ?, ?, 0)`).run(season, name, classes[0],
    classes.length > 1 ? JSON.stringify(classes) : null, JSON.stringify(stages), NOW - H, NOW + 48 * H).lastInsertRowid);
  return f;
}
const season = (env, more = {}) => ok(call(env, OWN, '/api/leagues/lg000001/seasons', { ...SEASON, ...more })).then((r) => r.id);
const seen = async (env, who, id) => (await ok(call(env, who, '/api/me/events'))).events.find((e) => e.id === id);
const classes = (e) => [...new Set(e.cars.map((c) => c.cls))].sort();

test('locked: the class of the first round started, another car of it, no other class', async () => {
  const { env, round } = setup(), se = await season(env, { classLock: true });
  const r1 = round('One', se, [A, B]), r2 = round('Two', se, [A, B]);
  assert.deepEqual(classes(await seen(env, ANN, r2)), [A, B].sort(), 'nothing started: any class');
  await ok(call(env, ANN, `/api/events/${r1}/start`, { car: by(A)[0], at: NOW }));
  const two = await seen(env, ANN, r2);
  assert.deepEqual([classes(two), two.classLock], [[A], A], 'the app is sent the cars of her class alone');
  assert.deepEqual(two.carClasses, [A, B], 'the round\'s classes as they are');
  assert.deepEqual(classes(await seen(env, ANN, r1)), [A, B].sort(), 'the round she is in: as it is');
  assert.deepEqual(classes(await seen(env, BEN, r2)), [A, B].sort(), 'another driver: not locked');
  const no = await ok(call(env, ANN, `/api/events/${r2}/start`, { car: by(B)[0], at: NOW }));
  assert.equal(no.budget, true, 'said as a refusal that makes no entry');
  assert.match(no.reason, new RegExp(`your class in this season is ${A}`));
  assert.equal((await seen(env, ANN, r2)).entry, null);
  assert.equal((await ok(call(env, ANN, `/api/events/${r2}`))).classLock, A, 'on the event\'s page');
  assert.equal((await ok(call(env, ANN, `/api/events/${r2}/start`, { car: by(A)[1], at: NOW }))).started, true, 'another car of the class');
});

test('a DNF on SS1 locks; a season without the lock, and a one-off, do not', async () => {
  const { env, db, round } = setup(), se = await season(env, { classLock: true }), free = await season(env, { name: 'Free 2027' });
  const r1 = round('One', se, [A, B]), r2 = round('Two', se, [A, B]), f1 = round('F1', free, [A, B]), f2 = round('F2', free, [A, B]), one = round('Off', null, [A, B]);
  await ok(call(env, BEN, `/api/events/${r1}/start`, { car: by(B)[0], at: NOW }));
  db.prepare("UPDATE league_entries SET status = 'dnf' WHERE steam_id = ?").run(BEN);
  assert.equal((await seen(env, BEN, r2)).classLock, B);
  await ok(call(env, BEN, `/api/events/${f1}/start`, { car: by(A)[0], at: NOW }));
  for (const id of [f2, one]) assert.equal((await ok(call(env, BEN, `/api/events/${id}/start`, { car: by(id === f2 ? B : A)[0], at: NOW }))).started, true);
});

test('what locks nothing: a shakedown, and a live round never started', async () => {
  const { env, db, round } = setup(), se = await season(env, { classLock: true });
  const r1 = round('One', se, [A, B], [{ ...STAGES[0], shakedown: true }, STAGES[1]]), r2 = round('Two', se, [A, B]);
  const put = (done, on, status, app) => { db.prepare('DELETE FROM league_entries').run(); db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, on_stage,
    started, updated, app_version) VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?)`).run(r1, ANN, by(A)[0], status, done, on, app); };
  put(0, 0, 'running', '0.3.1'); assert.equal((await seen(env, ANN, r2)).classLock, undefined, 'on the shakedown');
  put(1, null, 'running', '0.3.1'); assert.equal((await seen(env, ANN, r2)).classLock, undefined, 'the shakedown done');
  put(0, null, 'dnf', null); assert.equal((await seen(env, ANN, r2)).classLock, undefined, 'put down as not started by the server');
  put(1, 1, 'running', '0.3.1'); assert.equal((await seen(env, ANN, r2)).classLock, A, 'SS1 started');
});

test('the same classes in every round: when it is switched on, and for a round added or moved in', async () => {
  const { env, round } = setup(), se = await season(env);
  round('One', se, [A, B]); const r2 = round('Two', se, [B, C]);
  const no = await call(env, OWN, `/api/seasons/${se}/edit`, { ...SEASON, classLock: true });
  assert.equal(no.status, 409);
  assert.match(no.body.error, /same classes in every round: One has .*, Two has /);
  await ok(call(env, OWN, `/api/events/${r2}/start`, { car: by(B)[0], at: NOW }));
  await ok(call(env, OWN, `/api/events/${r2}/edit`, { seasonId: null }));
  await ok(call(env, OWN, `/api/seasons/${se}/edit`, { ...SEASON, classLock: true }));
  assert.equal((await call(env, OWN, `/api/events/${r2}/edit`, { seasonId: se })).status, 409, 'moved in with other classes');
  await ok(call(env, OWN, `/api/seasons/${se}/edit`, SEASON));                 // (not in the form: kept)
  const s = (await ok(call(env, OWN, '/api/leagues/lg000001'))).seasons.find((x) => x.id === se);
  assert.equal(s.classLock, true);
  assert.match(s.about, /keep the class of their first round/);
  const form = { name: 'Three', rally: 'Alsace', stages: STAGES, rules: {}, opens: NOW + H, closes: NOW + 9 * H, seasonId: se };
  const few = await call(env, OWN, '/api/leagues/lg000001/events', { ...form, carClass: A });
  assert.equal(few.status, 409, few.body.error);
  await ok(call(env, OWN, '/api/leagues/lg000001/events', { ...form, carClasses: [B, A] }));
  await ok(call(env, OWN, `/api/seasons/${se}/edit`, { ...SEASON, classLock: false }));
  await ok(call(env, OWN, '/api/leagues/lg000001/events', { ...form, name: 'Four', carClass: C }));
});

test('a round\'s classes: its maker\'s own, its picked cars\', its one car\'s', () => {
  assert.deepEqual(classesIn({ cars: { Two: [by(A)[0]], One: [by(B)[0]] } }), ['One', 'Two']);
  assert.deepEqual(classesIn({ cars: [by(B)[0], by(A)[0], by(A)[1]] }), [A, B].sort());
  assert.deepEqual(classesIn({ car: by(A)[0] }), [A]);
  assert.deepEqual(classesIn({ car_class: A }), [A]);
  assert.doesNotMatch(describeSeason({ points: SEASON.points, power: [], drop: 0 }), /first round/);
});
