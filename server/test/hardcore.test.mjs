// REMIX (src/hardcore.js): the day's remixed stage, its names in the game, and a whole day on a real SQLite
// (schema.sql, node:sqlite) through the D1 stand-in: hidden until driven, one go, the stage's numbers only with the go,
// a go given back, a run, the board, the credits, a go with no result a DNF.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { HC, HC_RULES, NAME, hardcoreApi, hardcoreTick, isDayTrack, parseHcId, pickHardcore, splitsOf } from '../src/hardcore.js';
import { REMIX_LEVELS as HC_LEVELS, stageNames } from '../src/remixstages.js';
import { CREDITS, LABELS } from '../src/credits.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, D = 24 * H;
const DAY = '2026-12-03', T0 = Date.parse(DAY + 'T00:00:00Z');
const hash = (s) => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0; return h; };

test('the rules: Hardcore, no aids, no respawns; 50 credits a finish', () => {
  assert.equal(NAME, 'REMIX');
  assert.equal(HC_RULES.hardcore, true);
  assert.equal(HC_RULES.assists, 'off');
  assert.equal(HC_RULES.startAssist, true, 'only ABS and TC off: the start assist allowed');
  assert.equal(HC_RULES.respawn, false);
  assert.equal(CREDITS.hcFinish, 50);
  assert.ok(LABELS['hc-finish']);
});

test('the day\'s pick: a checked level, a 6-digit seed, a length the road allows; the same each time', () => {
  const seen = new Set();
  for (let d = 1; d <= 60; d++) {
    const date = new Date(Date.UTC(2026, 11, d)).toISOString().slice(0, 10);
    const p = pickHardcore(date, hash);
    const lv = HC_LEVELS.find((l) => l.level === p.level);
    assert.ok(lv, p.level);
    assert.ok(p.seed >= 100000 && p.seed <= 999999, String(p.seed));
    assert.ok(p.length >= lv.min && p.length <= lv.max && p.length % 100 === 0, String(p.length));
    assert.ok(p.car && p.weather && p.time);
    assert.equal(p.remixer, HC.remixer);
    assert.deepEqual(p, pickHardcore(date, hash));
    seen.add(p.level);
  }
  assert.equal(seen.size, HC_LEVELS.filter((l) => l.level !== 'MonteCarloS1Bollene').length, 'every level comes up');
  assert.ok(!seen.has('MonteCarloS1Bollene'), 'Bollene: in events only (steps at its joins)');
});

test('the days vary: never one rally two days running, every stage once in each 8 days', () => {
  const lv = (d) => HC_LEVELS.find((l) => l.level === pickHardcore(new Date(T0 + d * D).toISOString().slice(0, 10), hash).level);
  const days = Array.from({ length: 400 }, (_, d) => lv(d));
  for (let d = 1; d < days.length; d++) assert.notEqual(days[d].rally, days[d - 1].rally, `day ${d}`);
  const daily = HC_LEVELS.filter((l) => l.level !== 'MonteCarloS1Bollene').length;
  const start = days.findIndex((_, d) => Math.floor((T0 / D + d) / 4) % 2 === 0 && (T0 / D + d) % 4 === 0);
  for (let d = start; d + daily <= days.length; d += daily) {
    assert.equal(new Set(days.slice(d, d + daily).map((l) => l.level)).size, daily, `8 days from ${d}`);
  }
});

test('the stage\'s names: the remixer\'s level, its variant, the start of the telemetry\'s name', () => {
  // (as the game named stages the remixer made, checked in the game 2 Dec 2026: 'Wales Hafren South · seed 202612' for
  // seed 20261202, its name cut at 32 characters)
  const w = stageNames({ level: 'WalesS4HafrenSouth', seed: 418302, length: 4500 });
  assert.deepEqual(w, { level: 'SG418302L4500HafrenSouth', stageId: 'SG418302L4500HafrenSouthFullForward',
    trackPrefix: 'Wales Hafren South · seed 418302' });
  assert.equal(w.trackPrefix.length, 32);
  const g = stageNames({ level: 'GreeceS3Elatia', seed: 418302, length: 6000 });
  assert.equal(g.level, 'SG418302L6000Elatia');
  assert.equal(g.trackPrefix, 'Greece Elatia · seed 418302');
  const p = { level: 'GreeceS3Elatia', seed: 418302, length: 6000 };
  assert.ok(isDayTrack(p, 'Greece Elatia · seed 418302 · 6.'));
  assert.ok(!isDayTrack(p, 'Greece Elatia · seed 418303 · 6.'));
  assert.ok(!isDayTrack(p, 'Greece Elatia · seed 41830'));
  assert.ok(!isDayTrack(p, 'Greece Loutraki'));
  assert.deepEqual(parseHcId('hc:2026-12-03'), { date: '2026-12-03' });
  assert.equal(parseHcId('cp:2026-12-03/1'), null);
  assert.equal(parseHcId('hc:2026-13-03'), null);
});

test('splits: where a run passed each split, on the day\'s route or, without it, on its own path', () => {
  // a straight 1000 m road along x, driven at 20 m/s: samples [t ms, x, z, speed, resets] every 250 ms
  const trace = Array.from({ length: 201 }, (_, i) => [i * 250, i * 5, 0, 20, 0]);
  const route = JSON.stringify(Array.from({ length: 101 }, (_, i) => [i * 10, 0]));
  const near = (a, b) => a.forEach((t, k) => assert.ok(Math.abs(t - b[k]) <= 300, `${a} vs ${b}`));
  near(splitsOf(trace, route, [0.25, 0.5, 0.75]), [12500, 25000, 37500]);
  near(splitsOf(trace, null, [0.25, 0.5, 0.75]), [12500, 25000, 37500]);
  near(splitsOf(trace, 'not json', [0.5]), [25000]);
  assert.equal(splitsOf(null, route, [0.5]), null);
  assert.equal(splitsOf(trace, route, []), null);
});

// ------------------------------------------------------------------ a whole day, on SQLite

function world(env = {}) {
  const f = fakeD1({ HARDCORE_FROM: DAY, CREDITS_FROM: '2026-10-12', ...env });
  const { db } = f;
  for (let i = 1; i <= 6; i++) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'Driver ' + i);
  const json = (data, status = 200) => ({ status, data });
  const err = (msg, status = 400) => ({ status, data: { error: msg } });
  const deps = { json, err, hash, splits: [0.25, 0.5, 0.75], timing: { liveSendS: 5 },
    tooOld: () => null, startedMs: (v, now) => (Number(v) > 0 ? Math.round(Number(v) * 1000) : now) };
  const me = (i) => db.prepare('SELECT * FROM players WHERE steam_id = ?').get(sid(i));
  const call = (method, path, { who = null, body, now = T0 + 10 * H, query = '' } = {}) => {
    const url = new URL('https://acrdaily.test' + path + query);
    const req = new Request(url, { method, ...(body !== undefined ? { body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } } : {}) });
    return hardcoreApi(req, f.env, path, url, who ? me(who) : null, true, now, deps);
  };
  const balance = (i) => db.prepare('SELECT COALESCE(SUM(delta), 0) AS b FROM credit_ledger WHERE steam_id = ?').get(sid(i)).b;
  return { ...f, deps, call, balance };
}

const run = (ch, totalMs, { penaltyMs = 0, track = ch.trackPrefix + ' · 6.', status = 'finished', car = ch.car } = {}) => ({
  challengeId: ch.id, track, car, status, clockMs: totalMs - penaltyMs, resets: 0,
  ...(status === 'finished' ? { official: { timeMs: totalMs - penaltyMs, penaltyMs } } : { reason: 'restarted' }),
  startedAt: (T0 + 10 * H) / 1000 });

test('a day: hidden, my go with the stage\'s numbers, the run, the board, the credits, revealed', async () => {
  const w = world();
  assert.equal((await w.call('GET', '/api/hardcore', { now: T0 - 2 * D })).data.on, false, 'off before its first day');
  let day = (await w.call('GET', '/api/hardcore', { who: 1 })).data;
  assert.equal(day.on, true);
  assert.equal(day.name, 'REMIX');
  assert.equal(day.ready, true);
  assert.equal(day.revealed, false);
  assert.equal(day.stage, undefined, 'hidden');
  assert.equal(day.go, null);
  assert.equal(day.reward, 50);
  assert.deepEqual(day.rules, HC_RULES);
  assert.equal(JSON.stringify(day).includes('"seed"'), false, 'no seed before the go');
  const pick = w.db.prepare('SELECT * FROM hc_days WHERE date = ?').get(DAY);
  assert.deepEqual({ ...pickHardcore(DAY, hash) }, { level: pick.level, seed: pick.seed, length: pick.length, car: pick.car,
    weather: pick.weather, time: pick.time, remixer: pick.remixer });

  // signed out: no go
  assert.equal((await w.call('POST', '/api/hardcore/start', { body: {} })).status, 401);
  // driver 1's go: the stage for the remixer, the rules, the car
  const s = await w.call('POST', '/api/hardcore/start', { who: 1, body: {} });
  assert.equal(s.status, 200);
  const ch = s.data.ch;
  assert.equal(ch.id, 'hc:' + DAY);
  assert.equal(ch.kind, 'hardcore');
  assert.deepEqual(ch.remix, { level: pick.level, seed: pick.seed, length: pick.length, version: HC.remixer,
    name: stageNames(pick).level, stageId: stageNames(pick).stageId });
  assert.equal(ch.stageId, stageNames(pick).stageId);
  assert.equal(ch.mode, 'weekend');
  assert.deepEqual(ch.weekend, HC_RULES);
  assert.equal(ch.car, pick.car);
  assert.equal(ch.oneGo, true);
  assert.equal(s.data.go.state, 'started');
  // the same go asked for again (an app restarted): the same stage, still one go
  const again = await w.call('POST', '/api/hardcore/start', { who: 1, body: {} });
  assert.equal(again.status, 200);
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM hc_runs').get().n, 1);
  // a wrong stage or car is refused, the go stays on
  assert.equal((await w.call('POST', '/api/hardcore/runs', { who: 1, body: run(ch, 300000, { track: 'Wales Afon Bidno' }) })).status, 422);
  assert.equal((await w.call('POST', '/api/hardcore/runs', { who: 1, body: run(ch, 300000, { car: 'Mini Cooper S 1275' === ch.car ? 'Lancia Stratos HF' : 'Mini Cooper S 1275' }) })).status, 422);
  // the run: the game's time + penalty
  const r = await w.call('POST', '/api/hardcore/runs', { who: 1, body: run(ch, 330000, { penaltyMs: 10000 }) });
  assert.equal(r.status, 200, JSON.stringify(r.data));
  assert.equal(r.data.status, 'finished');
  assert.equal(r.data.totalMs, 330000);
  assert.equal(r.data.rank, 1);
  assert.equal(r.data.credits, 50);
  assert.equal(w.balance(1), 50);
  assert.ok('splits' in w.db.prepare('SELECT * FROM hc_runs WHERE steam_id = ?').get(sid(1)), 'a splits column');
  // sent again (a retry): nothing changes, no second prize
  const r2 = await w.call('POST', '/api/hardcore/runs', { who: 1, body: run(ch, 300000) });
  assert.equal(r2.data.already, true);
  assert.equal(w.balance(1), 50);
  // one go: no second
  assert.equal((await w.call('POST', '/api/hardcore/start', { who: 1, body: {} })).status, 409);
  // revealed to driver 1 now; still hidden from driver 2
  day = (await w.call('GET', '/api/hardcore', { who: 1 })).data;
  assert.equal(day.revealed, true);
  assert.equal(day.stage.source, pick.level);
  assert.equal(day.stage.car, pick.car);
  assert.equal(day.go.state, 'finished');
  assert.equal((await w.call('GET', '/api/hardcore', { who: 2 })).data.revealed, false);

  // driver 2: a go, the stage failed to build -> given back; then a DNF
  await w.call('POST', '/api/hardcore/start', { who: 2, body: {} });
  const rel = await w.call('POST', '/api/hardcore/release', { who: 2, body: { reason: 'remixer failed' } });
  assert.equal(rel.status, 200);
  assert.equal(rel.data.go.state, 'released');
  assert.equal((await w.call('POST', '/api/hardcore/runs', { who: 2, body: run(ch, 300000) })).status, 409, 'a given-back go sends nothing');
  const s2 = await w.call('POST', '/api/hardcore/start', { who: 2, body: {} });
  assert.equal(s2.data.go.state, 'started');
  assert.equal(s2.data.go.releases, 1);
  const dnf = await w.call('POST', '/api/hardcore/runs', { who: 2, body: run(ch, 0, { status: 'dnf' }) });
  assert.equal(dnf.data.status, 'dnf');
  assert.equal(w.balance(2), 0, 'no prize for a DNF');
  // driver 3 faster than driver 1
  await w.call('POST', '/api/hardcore/start', { who: 3, body: {} });
  await w.call('POST', '/api/hardcore/runs', { who: 3, body: run(ch, 320000) });

  // the board: by time, the DNF last; driver 4's go still on: not listed
  await w.call('POST', '/api/hardcore/start', { who: 4, body: {} });
  const b = (await w.call('GET', '/api/hardcore/board', { who: 5 })).data;
  assert.deepEqual(b.entries.map((e) => [e.name, e.rank, e.status]), [['Driver 3', 1, 'finished'], ['Driver 1', 2, 'finished'],
    ['Driver 2', null, 'dnf']]);
  assert.equal(b.entries[1].gapMs, 10000);
  assert.equal(b.stage, undefined, 'the stage hidden from who hasn\'t driven it');
  assert.ok((await w.call('GET', '/api/hardcore/board', { who: 1 })).data.stage, 'shown to who has');

  // driver 4 never sends a result: a DNF once HC.driveMs has gone by (the cron)
  await hardcoreTick(w.env, T0 + 10 * H + HC.driveMs + 1000, w.deps);
  assert.equal(w.db.prepare('SELECT state FROM hc_runs WHERE steam_id = ?').get(sid(4)).state, 'dnf');

  // the day after: yesterday revealed to everyone, a new stage
  const next = (await w.call('GET', '/api/hardcore', { who: 5, query: '?date=' + DAY, now: T0 + D + H })).data;
  assert.equal(next.revealed, true);
  assert.ok(next.stage);
  assert.equal((await w.call('POST', '/api/hardcore/runs', { who: 3, body: run(ch, 300000), now: T0 + D + H })).data.already, true);
  assert.equal((await w.call('GET', '/api/hardcore', { who: 5, query: '?date=2026-12-09' })).status, 403, 'no peeking ahead');
});

test('a go given back a few times a day at most; off: 404', async () => {
  const w = world();
  for (let i = 0; i < HC.releases; i++) {
    assert.equal((await w.call('POST', '/api/hardcore/start', { who: 1, body: {} })).status, 200);
    assert.equal((await w.call('POST', '/api/hardcore/release', { who: 1, body: {} })).status, 200);
  }
  await w.call('POST', '/api/hardcore/start', { who: 1, body: {} });
  assert.equal((await w.call('POST', '/api/hardcore/release', { who: 1, body: {} })).status, 409);
  const off = world({ HARDCORE_FROM: '' });
  assert.deepEqual((await off.call('GET', '/api/hardcore')).data, { on: false });
  assert.equal((await off.call('POST', '/api/hardcore/start', { who: 1, body: {} })).status, 404);
});

test('testers: REMIX for them before its first day, for nobody else', async () => {
  const w = world({ HARDCORE_FROM: '', HARDCORE_TESTERS: ` ${sid(1)}, ${sid(9)}`, HARDCORE_TESTERS_FROM: DAY });
  assert.deepEqual((await w.call('GET', '/api/hardcore')).data, { on: false }, 'signed out: nothing');
  assert.deepEqual((await w.call('GET', '/api/hardcore', { who: 2 })).data, { on: false }, 'not a tester: nothing');
  assert.equal((await w.call('POST', '/api/hardcore/start', { who: 2, body: {} })).status, 404);
  assert.equal((await w.call('GET', '/api/hardcore/board', { who: 2 })).status, 404);
  assert.equal((await w.call('GET', '/api/hardcore', { who: 1, now: T0 - 2 * D })).data.on, false, 'before the testers\' day');
  const day = (await w.call('GET', '/api/hardcore', { who: 1 })).data;
  assert.equal(day.on, true);
  assert.equal(day.ready, true);
  const s = await w.call('POST', '/api/hardcore/start', { who: 1, body: {} });
  assert.equal(s.status, 200);
  const r = await w.call('POST', '/api/hardcore/runs', { who: 1, body: run(s.data.ch, 300000) });
  assert.equal(r.data.status, 'finished');
  assert.equal(r.data.rank, 1);
  assert.equal((await w.call('GET', '/api/hardcore/board', { who: 1 })).data.finished, 1);
  assert.equal((await w.call('GET', '/api/hardcore', { who: 2 })).data.on, false, 'still nothing for the rest');
  const none = world({ HARDCORE_FROM: '', HARDCORE_TESTERS: sid(1), HARDCORE_TESTERS_FROM: '' });
  assert.equal((await none.call('GET', '/api/hardcore', { who: 1 })).data.on, false, 'no first day: no testers');
});

test('a version of the remixer of its own (HC_REMIXER) for new days', async () => {
  const w = world({ HC_REMIXER: '0.5.0' });
  const s = (await w.call('POST', '/api/hardcore/start', { who: 1, body: {} })).data;
  assert.equal(s.ch.remix.version, '0.5.0');
});

test('the map: the first app\'s route (checked), everyone\'s; the drivers on it live', async () => {
  const w = world();
  const ch = (await w.call('POST', '/api/hardcore/start', { who: 1, body: {} })).data.ch;
  const want = w.db.prepare('SELECT length FROM hc_days WHERE date = ?').get(DAY).length;
  const line = (m, dx = 10) => Array.from({ length: Math.round(m / dx) + 1 }, (_, i) => [1000 + i * dx, -500 + Math.sin(i / 9) * 2]);
  assert.equal((await w.call('GET', '/api/hardcore/route')).data.route, null, 'none yet');
  assert.equal((await w.call('POST', '/api/hardcore/route', { who: 2, body: { date: DAY, route: line(want) } })).status, 409, 'no go: no route');
  assert.equal((await w.call('POST', '/api/hardcore/route', { who: 1, body: { date: DAY, route: line(want / 3) } })).status, 422, 'too short');
  assert.equal((await w.call('POST', '/api/hardcore/route', { who: 1, body: { date: DAY, route: line(want, 300) } })).status, 422, 'points too far apart');
  assert.equal((await w.call('POST', '/api/hardcore/route', { who: 1, body: { date: DAY, route: [[0, 'x']] } })).status, 422);
  assert.equal((await w.call('POST', '/api/hardcore/route', { who: 1, body: { date: DAY, route: line(want * 1.05) } })).status, 200);
  const other = line(want).map(([x, z]) => [x + 5, z]);
  assert.equal((await w.call('POST', '/api/hardcore/route', { who: 1, body: { date: DAY, route: other } })).data.already, true);
  const r = (await w.call('GET', '/api/hardcore/route')).data;   // (signed out too)
  assert.equal(r.route[0][0], 1000, 'the first one stays');
  assert.ok(Math.abs(r.lengthM - want * 1.05) < 20);
  // live: my go's position, everyone sees it; not without a go; not in the dailies' own list
  const pos = { challengeId: ch.id, x: 1200, z: -500, progress: 0.2, totalMs: 61000, resets: 0, state: 'live' };
  assert.equal((await w.call('POST', '/api/hardcore/live', { who: 2, body: pos })).status, 403);
  assert.equal((await w.call('POST', '/api/hardcore/live', { who: 1, body: pos })).status, 200);
  const l = (await w.call('GET', '/api/hardcore/live')).data;
  assert.equal(l.drivers.length, 1);
  assert.equal(l.drivers[0].steamId, sid(1));
  assert.equal(l.drivers[0].progress, 0.2);
  assert.equal(w.db.prepare('SELECT slot FROM live').get().slot, 91);
  assert.equal((await w.call('GET', '/api/hardcore/live', { now: T0 + 10 * H + 60000 })).data.drivers.length, 0, 'stale');
});

test('the next remixer (ACR DAILY\'s own build) from its day, for apps that can fetch it; older apps keep the day\'s', async () => {
  const { remixerFor } = await import('../src/hardcore.js');
  const env = { HC_REMIXER_NEXT: '0.4.5-acrd.1', HC_REMIXER_NEXT_FROM: '2026-12-12' };
  const req = (h) => ({ headers: new Headers(h ? { 'X-ACR-Remixers': h } : {}) });
  const p = { remixer: '0.4.3' };
  assert.equal(remixerFor(env, '2026-12-11', p, req('0.4.3,0.4.5,0.4.5-acrd.1')), '0.4.3', 'not before its day');
  assert.equal(remixerFor(env, '2026-12-12', p, req('0.4.3,0.4.5,0.4.5-acrd.1')), '0.4.5-acrd.1');
  assert.equal(remixerFor(env, '2026-12-12', p, req('0.4.3,0.4.5')), '0.4.3', 'an app that can\'t fetch it');
  assert.equal(remixerFor(env, '2026-12-12', p, req(null)), '0.4.3');
  assert.equal(remixerFor({}, '2026-12-12', p, req('0.4.5-acrd.1')), '0.4.3', 'none set');
  assert.equal(remixerFor({ ...env, HC_REMIXER_NEXT: 'bad version' }, '2026-12-12', p, req('bad version')), '0.4.3');
  // (several, newest first, 13 Dec 2026: acrd.12 for the apps that have it, acrd.1 for the others)
  const two = { ...env, HC_REMIXER_NEXT: '0.4.5-acrd.12, 0.4.5-acrd.1' };
  assert.equal(remixerFor(two, '2026-12-14', p, req('0.4.3,0.4.5-acrd.1,0.4.5-acrd.11,0.4.5-acrd.12')), '0.4.5-acrd.12');
  assert.equal(remixerFor(two, '2026-12-14', p, req('0.4.3,0.4.5-acrd.1,0.4.5-acrd.7')), '0.4.5-acrd.1', 'the 0.2.14 app');
  assert.equal(remixerFor(two, '2026-12-14', p, req('0.4.3')), '0.4.3');
  // (an entry's own first day, 13 Dec 2026: acrd.14 from the 14 Dec day, never in the middle of the 13th's)
  const dated = { ...env, HC_REMIXER_NEXT: '0.4.5-acrd.14@2026-12-14,0.4.5-acrd.12,0.4.5-acrd.1' };
  const newApp = req('0.4.3,0.4.5-acrd.1,0.4.5-acrd.12,0.4.5-acrd.13,0.4.5-acrd.14');
  assert.equal(remixerFor(dated, '2026-12-13', p, newApp), '0.4.5-acrd.12', 'the day under way keeps its build');
  assert.equal(remixerFor(dated, '2026-12-14', p, newApp), '0.4.5-acrd.14');
  assert.equal(remixerFor(dated, '2026-12-14', p, req('0.4.3,0.4.5-acrd.1,0.4.5-acrd.12')), '0.4.5-acrd.12');
  assert.equal(remixerFor({ ...env, HC_REMIXER_NEXT: '0.4.5-acrd.14@not-a-day' }, '2026-12-14', p, newApp), '0.4.3');
});

test('its last day (HARDCORE_UNTIL): on to the end of it, then off by itself, testers too; a run of it still taken for half an hour', async () => {
  const w = world({ HARDCORE_UNTIL: DAY, HARDCORE_TESTERS: sid(1), HARDCORE_TESTERS_FROM: DAY });
  const end = Date.parse(DAY + 'T00:00:00Z') + D;
  assert.equal((await w.call('GET', '/api/hardcore', { who: 1, now: end - 1000 })).data.on, true);
  const ch = (await w.call('POST', '/api/hardcore/start', { who: 1, body: {}, now: end - H / 4 })).data.ch;
  await w.call('POST', '/api/hardcore/start', { who: 2, body: {}, now: end - H / 4 });
  for (const who of [null, 1, 2]) assert.deepEqual((await w.call('GET', '/api/hardcore', { who, now: end })).data, { on: false });
  assert.equal((await w.call('POST', '/api/hardcore/start', { who: 1, body: {}, now: end })).status, 409, 'no new go');
  const r = await w.call('POST', '/api/hardcore/runs', { who: 1, body: run(ch, 300000), now: end + H / 4 });
  assert.equal(r.data.status, 'finished', JSON.stringify(r.data));
  assert.equal((await w.call('POST', '/api/hardcore/runs', { who: 2, body: run(ch, 300000), now: end + H })).status, 409, 'too late');
  await hardcoreTick(w.env, end + 2 * H, {});
  assert.equal(w.db.prepare('SELECT state FROM hc_runs WHERE steam_id = ?').get(sid(2)).state, 'dnf');
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM hc_days WHERE date > ?').get(DAY).n, 0, 'no stage for the day after');
});
