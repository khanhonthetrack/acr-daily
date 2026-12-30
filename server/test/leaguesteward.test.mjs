// The car's damage kept with a stage (0046: the app read it at the finish line; after a crash past the line the driver
// goes on from the next stage with it), and the stewards' decisions on entries: a DNF taken back, an entry retired, a
// stage's time set (24 Nov 2026). On a real SQLite (schema.sql) through a stand-in for D1.
import test from 'node:test';
import assert from 'node:assert/strict';
import { carDamage, leaguesApi } from '../src/leaguesapi.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 10, 24, 18, 0);
const [ANN, BEN, CAT] = [sid(1), sid(2), sid(3)];
const STAGES = [{ track: 'Wales Afon Biga', day: 1, service: true, weather: 'Clear', time: '09:00' },
  { track: 'Wales Sweet Lamb', day: 1, service: false, weather: 'Clear', time: '10:00' },
  { track: 'Wales Afon Biga', day: 1, service: false, weather: 'Clear', time: '11:00' }];

function world() {
  const f = fakeD1();
  const { db } = f;
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben'], [CAT, 'Cat']]) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  db.prepare("INSERT INTO leagues (id, name, owner, public, code, created, kind) VALUES ('club0001', 'Club', ?, 1, 'CODE0001', 0, 'league')").run(ANN);
  db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES ('club0001', ?, 0, 'member'), ('club0001', ?, 0, 'member')").run(BEN, CAT);
  const id = db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created, hide)
    VALUES ('club0001', 'Round 1', 'Wales', 'Skoda Fabia RS Rally2', '{}', ?, ?, ?, 0, NULL)`).run(JSON.stringify(STAGES),
    NOW - 3600000, NOW + 86400000).lastInsertRowid;
  return { ...f, id };
}

const call = async (env, path, me, body = null) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.2.1 public' },
    ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await leaguesApi(req, env, url.pathname, url, { steam_id: me, name: 'x' }, true, NOW);
  return { status: res.status, body: await res.json() };
};
const mine = async (env, id, who) => (await call(env, '/api/me/events', who)).body.events.find((e) => e.id === id).entry;

test('the car at the finish line is kept with the stage, for the next one after a crash', async () => {
  const { env, id } = world();
  await call(env, `/api/events/${id}/start`, BEN, { car: 'Skoda Fabia RS Rally2', at: NOW - 600000 });
  const r = await call(env, `/api/events/${id}/stage`, BEN, { no: 0, timeMs: 250000, penaltyMs: 0,
    damage: { Engine: 40, Radiator: 25.04, 'bad key!': 3, Gearbox: 120, Bodywork: -1 } });
  assert.deepEqual(r.body, { done: 1, status: 'running' });
  assert.deepEqual((await mine(env, id, BEN)).damage, { no: 0, parts: { Engine: 40, Radiator: 25 } });
  // the next stage sent by an app that read none (an older one): no car kept (it would be another stage's)
  await call(env, `/api/events/${id}/begin`, BEN, { no: 1, at: NOW - 300000 });
  await call(env, `/api/events/${id}/stage`, BEN, { no: 1, timeMs: 150000, penaltyMs: 0 });
  assert.equal((await mine(env, id, BEN)).damage, null);
  // a DNF that says where the car was: kept (the stewards may take the DNF back)
  await call(env, `/api/events/${id}/begin`, BEN, { no: 2, at: NOW - 100000 });
  await call(env, `/api/events/${id}/dnf`, BEN, { no: 2, reason: 'left from the results', damage: { Engine: 10 } });
  assert.deepEqual((await mine(env, id, BEN)).damage, { no: 2, parts: { Engine: 10 } });
  assert.equal(carDamage(null, 0), null);
  assert.equal(carDamage({ Engine: 50 }, -1), null);
});

test("a stage's live splits (the app's) are kept with its time; a list that can't be a run's is not", async () => {
  const { env, db, id } = world();
  await call(env, `/api/events/${id}/start`, BEN, { car: 'Skoda Fabia RS Rally2', at: NOW - 600000 });
  await call(env, `/api/events/${id}/stage`, BEN, { no: 0, timeMs: 250000, penaltyMs: 2000, splitsMs: [90000],
    liveSplitsMs: [61000, 125000, 190000] });
  await call(env, `/api/events/${id}/begin`, BEN, { no: 1, at: NOW - 300000 });
  await call(env, `/api/events/${id}/stage`, BEN, { no: 1, timeMs: 150000, penaltyMs: 0, liveSplitsMs: [90000, 40000, 300000] });
  const rows = db.prepare('SELECT stage_no, splits, live_splits FROM league_stage_times WHERE event_id = ? ORDER BY stage_no').all(id);
  assert.deepEqual(rows.map((r) => [r.stage_no, r.splits, r.live_splits]), [[0, '[90000]', '[61000,125000,190000]'], [1, null, null]]);
  const ev = (await call(env, `/api/events/${id}`, CAT)).body;
  const ben = (ev.standings || ev.event.standings).find((r) => r.steamId === BEN);
  assert.deepEqual(ben.stages[0].liveSplits, [61000, 125000, 190000]);
});

test('the whole car at the finish line is kept on the entry too, one per entry, for any PC', async () => {
  const { env, id } = world();
  const Z1 = 'H4sIAAAAAAAAA6tWSkksSVSyUlAqS8wpTVWqBQBJ0Sg0EgAAAA==', Z2 = 'H4sIAAAAAAAAA6tWKkksSlSyUqoFADPSXR8NAAAA';
  await call(env, `/api/events/${id}/start`, BEN, { car: 'Skoda Fabia RS Rally2', at: NOW - 600000 });
  await call(env, `/api/events/${id}/stage`, BEN, { no: 0, timeMs: 250000, penaltyMs: 0, damage: { Engine: 40 }, carState: Z1 });
  assert.deepEqual((await mine(env, id, BEN)).carState, { no: 0, z: Z1 });
  await call(env, `/api/events/${id}/begin`, BEN, { no: 1, at: NOW - 300000 });
  await call(env, `/api/events/${id}/stage`, BEN, { no: 1, timeMs: 150000, penaltyMs: 0, carState: Z2 });
  assert.deepEqual((await mine(env, id, BEN)).carState, { no: 1, z: Z2 });                // (replaced: one per entry)
  // not one: nothing kept, the last one dropped (it would be another stage's)
  await call(env, `/api/events/${id}/begin`, BEN, { no: 2, at: NOW - 100000 });
  await call(env, `/api/events/${id}/stage`, BEN, { no: 2, timeMs: 150000, penaltyMs: 0, carState: 'not base64!' });
  const e = await mine(env, id, BEN);
  assert.equal(e.status, 'finished');
  assert.equal(e.carState, null);                       // (finished: no longer sent, and none kept)
});

test('the stewards take a DNF back, retire an entry, and set a stage\'s time; everyone sees each decision', async () => {
  const { env, id } = world();
  await call(env, `/api/events/${id}/start`, BEN, { car: 'Skoda Fabia RS Rally2', at: NOW - 600000 });
  await call(env, `/api/events/${id}/stage`, BEN, { no: 0, timeMs: 250000, penaltyMs: 0, damage: { Engine: 40 } });
  await call(env, `/api/events/${id}/begin`, BEN, { no: 1, at: NOW - 300000 });
  await call(env, `/api/events/${id}/dnf`, BEN, { no: 1, reason: 'the game closed before saving its official result' });
  // only staff
  assert.equal((await call(env, `/api/events/${id}/steward`, CAT, { steamId: BEN, op: 'reinstate', reason: 'game crash' })).status, 403);
  assert.equal((await call(env, `/api/events/${id}/steward`, ANN, { steamId: BEN, op: 'reinstate', reason: '' })).status, 400);
  // the lost finish entered: the entry moves on, the DNF gone
  const t = await call(env, `/api/events/${id}/steward`, ANN, { steamId: BEN, op: 'time', stage: 2, timeMs: 160000, penaltyMs: 5000,
    reason: 'finish-line time from the driver\'s video' });
  assert.deepEqual(t.body, { done: 2, status: 'running' });
  let e = await mine(env, id, BEN);
  assert.deepEqual([e.status, e.done, e.totalMs], ['running', 2, 415000]);
  // a counted time corrected: the total follows
  await call(env, `/api/events/${id}/steward`, ANN, { steamId: BEN, op: 'time', stage: 1, timeMs: 248000, penaltyMs: 0, reason: 'timing fix' });
  assert.equal((await mine(env, id, BEN)).totalMs, 413000);
  // no time given: refused
  assert.equal((await call(env, `/api/events/${id}/steward`, ANN, { steamId: BEN, op: 'time', stage: 3, timeMs: 0, reason: 'x x x' })).status, 400);
  // retired by the stewards, then taken back
  await call(env, `/api/events/${id}/steward`, ANN, { steamId: BEN, op: 'retire', reason: 'drove off the route' });
  e = await mine(env, id, BEN);
  assert.equal(e.status, 'dnf');
  assert.equal((await call(env, `/api/events/${id}/steward`, ANN, { steamId: BEN, op: 'retire', reason: 'again' })).status, 409);
  const back = await call(env, `/api/events/${id}/steward`, ANN, { steamId: BEN, op: 'reinstate', reason: 'appeal upheld' });
  assert.deepEqual(back.body, { status: 'running', done: 2 });
  // every decision on the event's page, in order
  const d = (await call(env, `/api/events/${id}`, CAT)).body.decisions.filter((x) => x.kind !== 'time');
  assert.deepEqual(d.map((x) => [x.kind, x.stage, x.ms, x.reason]), [
    ['settime', 2, 165000, 'finish-line time from the driver\'s video'], ['settime', 1, 248000, 'timing fix'],
    ['retire', 3, 0, 'drove off the route'], ['reinstate', 3, 0, 'appeal upheld']]);
});

test("a stage's time set by the stewards: the app's old DNF of it, sent again, undoes nothing; a new stage's DNF counts", async () => {
  const { env, id } = world();
  const lost = { no: 1, reason: 'the game closed before saving its official result' };
  await call(env, `/api/events/${id}/start`, BEN, { car: 'Skoda Fabia RS Rally2', at: NOW - 600000 });
  await call(env, `/api/events/${id}/stage`, BEN, { no: 0, timeMs: 250000, penaltyMs: 0 });
  await call(env, `/api/events/${id}/begin`, BEN, { no: 1, at: NOW - 300000 });
  assert.equal((await call(env, `/api/events/${id}/dnf`, BEN, lost)).body.status, 'dnf');
  await call(env, `/api/events/${id}/steward`, ANN, { steamId: BEN, op: 'time', stage: 2, timeMs: 160000, reason: 'the game lost it' });
  assert.deepEqual((await call(env, `/api/events/${id}/dnf`, BEN, lost)).body, { status: 'running', done: 2 });
  let e = await mine(env, id, BEN);
  assert.deepEqual([e.status, e.done, e.totalMs, e.reason || null], ['running', 2, 410000, null]);
  // the stage after it is the driver's own again
  await call(env, `/api/events/${id}/begin`, BEN, { no: 2, at: NOW - 100000 });
  assert.equal((await call(env, `/api/events/${id}/dnf`, BEN, { no: 2, reason: 'retired or left the stage' })).body.status, 'dnf');
  e = await mine(env, id, BEN);
  assert.deepEqual([e.status, e.done], ['dnf', 2]);
});

test('a counted stage restarted after its finish still ends the entry', async () => {
  const { env, id } = world();
  await call(env, `/api/events/${id}/start`, BEN, { car: 'Skoda Fabia RS Rally2', at: NOW - 600000 });
  await call(env, `/api/events/${id}/stage`, BEN, { no: 0, timeMs: 250000, penaltyMs: 0 });
  assert.equal((await call(env, `/api/events/${id}/dnf`, BEN, { no: 0, reason: "SS1 restarted after its finish: a restart doesn't count, the entry ends" })).body.status, 'dnf');
});

test('times go in order: a stage past the next one is refused', async () => {
  const { env, id } = world();
  await call(env, `/api/events/${id}/start`, BEN, { car: 'Skoda Fabia RS Rally2', at: NOW - 600000 });
  const r = await call(env, `/api/events/${id}/steward`, ANN, { steamId: BEN, op: 'time', stage: 3, timeMs: 200000, reason: 'too early' });
  assert.equal(r.status, 409);
  assert.equal((await call(env, `/api/events/${id}/steward`, ANN, { steamId: BEN, op: 'reinstate', reason: 'not a DNF' })).status, 409);
});

test('a stage cancelled by the stewards counts for nobody; its DNFs go on; counted again, they are retired stages (#117)', async () => {
  const { env, db, id } = world();
  const st = (who, body) => call(env, `/api/events/${id}/steward`, who, body);
  const drive = async (who, times, dnfOn = null) => {
    await call(env, `/api/events/${id}/start`, who, { car: 'Skoda Fabia RS Rally2', at: NOW - 900000 });
    for (let no = 0; no < times.length; no++) {
      if (no) await call(env, `/api/events/${id}/begin`, who, { no, at: NOW - 800000 + no });
      await call(env, `/api/events/${id}/stage`, who, { no, timeMs: times[no], penaltyMs: 0 });
    }
    if (dnfOn != null) {
      await call(env, `/api/events/${id}/begin`, who, { no: dnfOn, at: NOW - 100000 });
      await call(env, `/api/events/${id}/dnf`, who, { no: dnfOn, reason: 'the stage broke' });
    }
  };
  await drive(BEN, [200000, 100000], 2);            // (out on SS3, the last)
  await drive(CAT, [210000], 1);                    // (out on SS2)
  assert.equal((await st(BEN, { op: 'cancel', stage: 3, reason: 'broken' })).status, 403, 'a steward only');
  assert.equal((await st(ANN, { op: 'cancel', stage: 3, reason: '' })).status, 400, 'with a reason');
  const c = await st(ANN, { op: 'cancel', stage: 3, reason: 'SS3 broke for everyone' });
  assert.deepEqual([c.status, c.body.moved], [200, 1]);
  const e1 = db.prepare('SELECT steam_id, status, done FROM league_entries WHERE event_id = ? ORDER BY steam_id').all(id);
  assert.deepEqual(e1.map((e) => [e.status, e.done]), [['finished', 3], ['dnf', 1]], 'Ben finished; Cat still out on SS2');
  let ev = (await call(env, `/api/events/${id}`, CAT)).body;
  ev = ev.event || ev;
  assert.deepEqual(ev.stages[2].cancelled.reason, 'SS3 broke for everyone');
  const ben = ev.standings.find((r) => r.steamId === BEN);
  assert.deepEqual([ben.status, ben.rank, ben.totalMs, ben.stages[2].cancelled], ['finished', 1, 300000, true]);
  assert.ok((ev.decisions || []).some((d) => d.kind === 'cancel' && d.stage === 3));
  assert.equal((await st(ANN, { op: 'cancel', stage: 3, reason: 'again' })).status, 409);
  // SS2 cancelled too: only cancelled stages left for Cat, out on it: finished (#126)
  await st(ANN, { op: 'cancel', stage: 2, reason: 'SS2 too' });
  assert.deepEqual(((e) => [e.status, e.done])(db.prepare('SELECT status, done FROM league_entries WHERE event_id = ? AND steam_id = ?').get(id, CAT)),
    ['finished', 3]);
  // SS3 counted again: Ben's stand-in is a retired stage (no retirement rule here: no total), not a 0 s time
  await st(ANN, { op: 'uncancel', stage: 3, reason: 'a mistake' });
  ev = (await call(env, `/api/events/${id}`, ANN)).body;   // (Cat, back in it, sees no SS3 before driving it: hidden.js upTo)
  ev = ev.event || ev;
  const ben2 = ev.standings.find((r) => r.steamId === BEN);
  assert.equal(ben2.stages[2].retired, true);
  assert.notEqual(ben2.totalMs, 300000);
});

test('only cancelled stages left: finished without driving them; counted again, back in with them to drive (#126)', async () => {
  const { env, db, id } = world();
  const st = (body) => call(env, `/api/events/${id}/steward`, ANN, { reason: 'the stage broke', ...body });
  const go = async (who, no, timeMs = 200000) => {
    if (no) await call(env, `/api/events/${id}/begin`, who, { no, at: NOW - 800000 + no });
    else await call(env, `/api/events/${id}/start`, who, { car: 'Skoda Fabia RS Rally2', at: NOW - 900000 });
    return (await call(env, `/api/events/${id}/stage`, who, { no, timeMs, penaltyMs: 0 })).body;
  };
  const at = (who) => { const e = db.prepare('SELECT status, done, total_ms FROM league_entries WHERE event_id = ? AND steam_id = ?').get(id, who);
    return [e.status, e.done, e.total_ms]; };
  await go(BEN, 0); await go(BEN, 1);               // (Ben: SS3 is next)
  await call(env, `/api/events/${id}/begin`, BEN, { no: 2, at: NOW - 100 });   // (... and he is on it)
  await go(CAT, 0);                                  // (Cat: SS2 is next)
  const c = await st({ op: 'cancel', stage: 3 });
  assert.equal(c.body.moved, 1);
  assert.deepEqual(at(BEN), ['finished', 3, 400000], 'nothing left to drive: finished at once');
  const late = await call(env, `/api/events/${id}/stage`, BEN, { no: 2, timeMs: 1000000, penaltyMs: 0 });
  assert.deepEqual([late.status, late.body.status], [200, 'finished'], 'his time on it: no error, and it counts for nothing');
  assert.deepEqual(at(CAT), ['running', 1, 200000], 'SS2 still to drive');
  assert.deepEqual(await go(CAT, 1, 190000), { done: 3, status: 'finished' }, 'finished with SS2, SS3 never started');
  let ev = (await call(env, `/api/events/${id}`, CAT)).body;
  ev = ev.event || ev;
  assert.deepEqual(ev.standings.map((r) => [r.steamId, r.rank, r.totalMs, r.stages[2].cancelled]),
    [[CAT, 1, 390000, true], [BEN, 2, 400000, true]]);
  // counted again: both have it to drive, and can
  await st({ op: 'uncancel', stage: 3 });
  assert.deepEqual([at(BEN), at(CAT)], [['running', 2, 400000], ['running', 2, 390000]]);
  assert.deepEqual(await go(CAT, 2, 100000), { done: 3, status: 'finished' });
  assert.deepEqual(at(CAT), ['finished', 3, 490000]);
});

test('a cancelled stage with one to drive after it is still the next; two cancelled at the end both go; a DNF taken back too (#126)', async () => {
  const { env, db, id } = world();
  const st = (body) => call(env, `/api/events/${id}/steward`, ANN, { reason: 'the stage broke', ...body });
  const at = (who) => { const e = db.prepare('SELECT status, done FROM league_entries WHERE event_id = ? AND steam_id = ?').get(id, who);
    return [e.status, e.done]; };
  const start = (who) => call(env, `/api/events/${id}/start`, who, { car: 'Skoda Fabia RS Rally2', at: NOW - 900000 });
  await start(BEN);
  await st({ op: 'cancel', stage: 2 });
  // (Cat retires on the cancelled SS2: no DNF, on to SS3)
  await start(CAT);
  await call(env, `/api/events/${id}/stage`, CAT, { no: 0, timeMs: 200000, penaltyMs: 0 });
  await call(env, `/api/events/${id}/begin`, CAT, { no: 1, at: NOW - 5000 });
  assert.deepEqual((await call(env, `/api/events/${id}/dnf`, CAT, { no: 1, reason: 'broken' })).body, { done: 2, status: 'running', cancelled: true });
  assert.deepEqual((await call(env, `/api/events/${id}/stage`, BEN, { no: 0, timeMs: 200000, penaltyMs: 0 })).body,
    { done: 1, status: 'running' }, 'SS2 is cancelled, SS3 is not: the game\'s rally goes through SS2');
  await st({ op: 'cancel', stage: 3 });
  assert.deepEqual(at(BEN), ['finished', 3]);
  // SS2 counted again, SS3 still cancelled: SS2 is his next, and with it he is done
  await st({ op: 'uncancel', stage: 2 });
  assert.deepEqual(at(BEN), ['running', 1]);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM league_stage_times WHERE event_id = ? AND steam_id = ?').get(id, BEN).n, 1);
  await call(env, `/api/events/${id}/dnf`, BEN, { no: 1, reason: 'off the road' });
  assert.deepEqual(at(BEN), ['dnf', 1]);
  assert.deepEqual((await st({ op: 'time', steamId: BEN, stage: 2, timeMs: 210000 })).body, { done: 3, status: 'finished' });
  // Cat retired by the stewards on SS3, then SS3 cancelled: finished
  await st({ op: 'uncancel', stage: 3 });
  await st({ op: 'retire', steamId: CAT });
  await st({ op: 'cancel', stage: 3 });
  assert.deepEqual(at(CAT), ['finished', 3]);
});

test('a multi-class event: each driver\'s place in their class, on each stage and after it (#119 class standings)', async () => {
  const { env, db, id } = world();
  db.prepare("UPDATE league_events SET car = NULL, car_classes = ? WHERE id = ?").run(JSON.stringify(['Rally2/R5', 'Rally4']), id);
  db.prepare("INSERT INTO players (steam_id, name, created) VALUES (?, 'Dan', 0)").run(sid(4));
  db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES ('club0001', ?, 0, 'member')").run(sid(4));
  const drive = async (who, car, times) => {
    await call(env, `/api/events/${id}/start`, who, { car, at: NOW - 900000 });
    for (let no = 0; no < times.length; no++) {
      if (no) await call(env, `/api/events/${id}/begin`, who, { no, at: NOW - 800000 + no });
      await call(env, `/api/events/${id}/stage`, who, { no, timeMs: times[no], penaltyMs: 0 });
    }
  };
  await drive(BEN, 'VW Polo GTI R5', [200000, 100000]);
  await drive(CAT, 'Peugeot 208 Rally4', [230000, 90000]);
  await drive(sid(4), 'Peugeot 208 Rally4', [220000, 120000]);
  let ev = (await call(env, `/api/events/${id}`, CAT)).body;
  ev = ev.event || ev;
  const row = (s) => ev.standings.find((r) => r.steamId === s);
  assert.deepEqual(row(CAT).stages.slice(0, 2).map((x) => [x.pos, x.clsPos, x.clsCumPos]), [[3, 2, 2], [1, 1, 1]],
    'Cat: P3 overall on SS1 but P2 in Rally4; fastest on SS2, and ahead in Rally4 after it');
  assert.deepEqual(row(sid(4)).stages[1].clsCumPos, 2);
  assert.deepEqual(row(BEN).stages.slice(0, 2).map((x) => x.clsPos), [1, 1], 'alone in Rally2');
});

test('exact cars (#119: "RWD without the Audi"): only the cars picked; one table when asked, not split by class', async () => {
  const { env, db, id } = world();
  const { checkEvent, catalog } = await import('../src/leagues.js');
  const cat = catalog([{ track: 'Wales Afon Bidno', stage_id: 'WelesS4HafrenSouthFullForward', length: 4793 }]);
  const base = { name: 'Round 2', rally: 'Wales', opens: NOW + 3600000, closes: NOW + 86400000,
    stages: [{ track: 'Wales Afon Bidno', day: 1, service: true, weather: 'Clear', time: '09:00' }] };
  const v = checkEvent({ ...base, cars: ['Lancia Stratos HF', 'Fiat 131 Abarth', 'Alpine A110 1800'] }, cat, NOW).value;
  assert.deepEqual(v.cars, ['Alpine A110 1800', 'Fiat 131 Abarth', 'Lancia Stratos HF'], 'in the catalog\'s order');
  assert.deepEqual([v.car, v.car_class, v.car_classes, v.one_table], [null, null, ['H2', 'H1'].sort((a, b) => cat.classes.findIndex((k) => k.cls === a) - cat.classes.findIndex((k) => k.cls === b)), 0]);
  assert.equal(checkEvent({ ...base, cars: ['Lancia Stratos HF', 'Fiat 131 Abarth'] }, cat, NOW).value.car_class, 'H1', 'one class');
  assert.equal(checkEvent({ ...base, cars: ['Lancia Stratos HF'] }, cat, NOW).value.car, 'Lancia Stratos HF', 'one car');
  assert.match(checkEvent({ ...base, cars: ['Lancia Stratos HF', 'Batmobile'] }, cat, NOW).error, /unknown car/);
  assert.equal(checkEvent({ ...base, cars: ['Lancia Stratos HF', 'Alpine A110 1800'], byClass: false }, cat, NOW).value.one_table, 1);
  assert.equal(checkEvent({ ...base, carClasses: ['H1', 'H2'], byClass: false }, cat, NOW).value.one_table, 1);
  assert.equal(checkEvent({ ...base, carClass: 'H1', byClass: false }, cat, NOW).value.one_table, 0, 'one class: nothing to split');
  // the event: H1 without the Audi, and Rally4, in one table
  db.prepare("UPDATE league_events SET car = NULL, car_classes = ?, cars = ?, one_table = 1 WHERE id = ?")
    .run(JSON.stringify(['H1', 'Rally4']), JSON.stringify(['Fiat 131 Abarth', 'Lancia Stratos HF', 'Peugeot 208 Rally4']), id);
  const view = async () => { const b = (await call(env, `/api/events/${id}`, CAT)).body; return b.event || b; };
  let ev = await view();
  assert.deepEqual(ev.cars.map((c) => c.name), ['Fiat 131 Abarth', 'Lancia Stratos HF', 'Peugeot 208 Rally4']);
  assert.deepEqual([ev.pickedCars.length, ev.byClass], [3, false]);
  assert.equal((await call(env, `/api/events/${id}/start`, BEN, { car: 'Audi Quattro Gr4', at: NOW - 900000 })).status, 422, 'not the Audi');
  assert.equal((await call(env, `/api/events/${id}/start`, BEN, { car: 'Lancia Stratos HF', at: NOW - 900000 })).status, 200);
  await call(env, `/api/events/${id}/stage`, BEN, { no: 0, timeMs: 200000, penaltyMs: 0 });
  await call(env, `/api/events/${id}/start`, CAT, { car: 'Peugeot 208 Rally4', at: NOW - 900000 });
  await call(env, `/api/events/${id}/stage`, CAT, { no: 0, timeMs: 210000, penaltyMs: 0 });
  ev = await view();
  assert.deepEqual(ev.groups.filter((g) => g.kind === 'class'), [], 'no class tables');
  const cat2 = ev.standings.find((r) => r.steamId === CAT);
  assert.equal(cat2.clsRank, undefined);
  assert.equal(cat2.stages[0].clsPos, undefined);
  // split again: each class its own
  db.prepare('UPDATE league_events SET one_table = 0 WHERE id = ?').run(id);
  ev = await view();
  assert.deepEqual(ev.groups.filter((g) => g.kind === 'class').map((g) => g.name), ['H1', 'Rally4']);
  assert.equal(ev.standings.find((r) => r.steamId === CAT).stages[0].clsPos, 1, 'P1 in Rally4 on SS1');
});

test('a rally on community tracks: each track\'s own first app, the newest of the rally\'s (426 before it)', async () => {
  // (14 Dec 2026: the overtake.gg stages in events, from the app whose stage list gives them a Rally Weekend; the old
  // community tracks keep 0.2.8)
  const { env, db, id } = world();
  db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES ('Thiérache S1', '[]', 7634, 0, 'AcrXsThi04FullForward'), ('Rallye du Touquet Créquy - St-Mi', '[]', 15100, 0, 'CrequyFullForward')").run();
  const as = async (ua, eventId) => {
    const url = new URL(`https://acrdaily.com/api/events/${eventId}/start`);
    const req = new Request(url, { method: 'POST', headers: { 'User-Agent': `ACR-Daily/${ua} public` },
      body: JSON.stringify({ car: 'Skoda Fabia RS Rally2', at: NOW - 600000 }) });
    const res = await leaguesApi(req, env, url.pathname, url, { steam_id: BEN, name: 'x' }, true, NOW);
    return { status: res.status, body: await res.json() };
  };
  const on = (...tracks) => db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created, hide)
    VALUES ('club0001', 'Round 2', 'x', 'Skoda Fabia RS Rally2', '{}', ?, ?, ?, 0, NULL)`).run(JSON.stringify(tracks.map((track, k) =>
    ({ track, day: 1, service: k === 0, weather: 'Clear', time: `1${k}:00` }))), NOW - 3600000, NOW + 86400000).lastInsertRowid;
  const thi = on('Wales Afon Biga', 'Thiérache S1');
  const crequy = on('Thiérache S1', 'Rallye du Touquet Créquy - St-Mi');
  assert.equal((await as('0.2.7', thi)).status, 426);
  assert.match((await as('0.2.7', thi)).body.error, /needs ACR Daily 0\.2\.8 or newer/);
  assert.equal((await as('0.2.15', thi)).status, 200, 'the old ones: as before');
  const old = await as('0.2.15', crequy);
  assert.equal(old.status, 426);
  assert.match(old.body.error, /COMMUNITY tracks: it needs ACR Daily 0\.2\.16 or newer/);
  assert.equal((await as('0.2.15.4', crequy)).status, 426, 'a test build before it too');
  assert.equal((await as('0.2.16', crequy)).status, 200);
  assert.equal((await as('0.2.15', id)).status, 200, 'the game\'s own stages: any app');
});

test('a cockpit-only event (PR #102): an app that can\'t check the camera is kept out; a stage needs the check', async () => {
  const { env, db, id } = world();
  db.prepare(`UPDATE league_events SET rules = '{"camera":"cockpit"}' WHERE id = ?`).run(id);
  const as = async (ua, path, body) => {
    const url = new URL('https://acrdaily.com' + path);
    const req = new Request(url, { method: 'POST', headers: { 'User-Agent': `ACR-Daily/${ua} public` }, body: JSON.stringify(body) });
    const res = await leaguesApi(req, env, url.pathname, url, { steam_id: BEN, name: 'x' }, true, NOW);
    return { status: res.status, body: await res.json() };
  };
  assert.equal((await as('0.2.12', `/api/events/${id}/start`, { car: 'Skoda Fabia RS Rally2', at: NOW - 600000 })).status, 426);
  assert.equal((await as('0.2.13', `/api/events/${id}/start`, { car: 'Skoda Fabia RS Rally2', at: NOW - 600000 })).status, 200);
  assert.equal((await as('0.2.13', `/api/events/${id}/stage`, { no: 0, timeMs: 250000, penaltyMs: 0 })).status, 422);
  assert.equal((await as('0.2.13', `/api/events/${id}/stage`, { no: 0, timeMs: 250000, penaltyMs: 0, cameraChecked: true })).status, 200);
});

test("a DNF the stewards took back: the app's old one, sent again, ends nothing; the stage driven again can still end in one", async () => {
  const { env, id } = world();
  await call(env, `/api/events/${id}/start`, BEN, { car: 'Skoda Fabia RS Rally2', at: NOW - 600000 });
  await call(env, `/api/events/${id}/begin`, BEN, { no: 0, at: NOW - 300000 });
  const lost = { no: 0, reason: 'the game closed before saving its official result' };
  assert.equal((await call(env, `/api/events/${id}/dnf`, BEN, { ...lost, ago: 300 })).body.status, 'dnf');
  await call(env, `/api/events/${id}/steward`, ANN, { steamId: BEN, op: 'reinstate', reason: 'the game lost it' });
  // (issue #229: its app sends it once more at its next start; the run began before the decision)
  assert.deepEqual((await call(env, `/api/events/${id}/dnf`, BEN, { ...lost, ago: 360 })).body, { status: 'running', done: 0 });
  assert.equal((await mine(env, id, BEN)).status, 'running');
  // a run begun after it, and an app that doesn't say when: they count
  assert.equal((await call(env, `/api/events/${id}/dnf`, BEN, { no: 0, reason: 'restarted', ago: 0 })).body.status, 'dnf');
});

test("the organizers' message to the event's drivers (issue #132): a group, one an hour, not to who blocks them, on no page", async () => {
  const { env, db, id } = world(), url = `/api/events/${id}/announce`;
  assert.equal((await call(env, url, BEN, { to: 'all', body: 'hi' })).status, 403, 'its staff only');
  await call(env, `/api/events/${id}/start`, BEN, { car: 'Skoda Fabia RS Rally2', at: NOW - 600000 });
  assert.deepEqual((await call(env, url, ANN, {})).body, { counts: { all: 2, waiting: 1, running: 1 }, wait: 0, maxLen: 240 });
  assert.equal((await call(env, url, ANN, { to: 'nobody', body: 'hi' })).status, 400);
  assert.equal((await call(env, url, ANN, { to: 'all', body: ' ' })).status, 400);
  assert.equal((await call(env, url, ANN, { to: 'all', body: 'x'.repeat(241) })).status, 400);
  db.prepare('INSERT INTO blocks (steam_id, blocked, created) VALUES (?, ?, 0)').run(CAT, ANN);
  assert.deepEqual((await call(env, url, ANN, { to: 'all', body: 'SS2 is icy:  take snow tyres' })).body, { sent: 1 });
  const got = db.prepare('SELECT to_id, from_id, kind, body, ref FROM messages').all().map((r) => ({ ...r }));
  assert.deepEqual(got, [{ to_id: BEN, from_id: null, kind: 'event', body: 'x · Round 1: SS2 is icy: take snow tyres', ref: `event:${id}` }]);
  const again = await call(env, url, ANN, { to: 'running', body: 'again' });
  assert.deepEqual([again.status, db.prepare('SELECT COUNT(*) AS n FROM messages').get().n], [429, 1]);
  assert.equal((await call(env, url, ANN, {})).body.wait, 3600000);
  assert.deepEqual((await call(env, `/api/events/${id}`, BEN)).body.decisions, []);
});
