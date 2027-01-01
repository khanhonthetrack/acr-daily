// The shakedown before a championship rally's SS1 (the user, 26 Dec 2026: "Put this in career as well, starting from first
// official one. The shakedown is free, single stage, you can skip or take part and retire. Its free, no damage carries.
// There are still results from it"): src/career.js drawShakedown, src/careerhooks.js careerShakedown, src/leaguesapi.js.
import { readFileSync } from 'node:fs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { addShakedowns, careerApi, careerTick, makeSeason, settleRound } from '../src/career.js';
import { CAREER, seasonAt, TIERS } from '../src/careerdata.js';
import { MENU_NAMES } from '../src/stages.js';
import { APP } from './career-skip.mjs';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, DAY = 24 * H, NOW = CAREER.epoch + DAY + 12 * H;
const RALLY_OF = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
const [ANN, BEN, CAT] = [sid(1), sid(2), sid(3)];
const CAR = 'Peugeot 208 Rally4';

function setup() {
  const f = fakeD1();
  for (const [i, [id, name]] of Object.entries(MENU_NAMES).entries()) {
    f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', ?, 0, ?)').run(`${RALLY_OF[id.match(/^[A-Z][a-z]+(?:Carlo)?/)[0]]} ${name}`, 4000 + i * 100, id);
  }
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben'], [CAT, 'Cat']]) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  return f;
}
async function call(api, env, who, path, body = null, now = NOW, app = APP) {
  const url = new URL(`https://acrdaily.com${path}`);
  const req = new Request(url, { headers: { 'User-Agent': app }, ...(body ? { method: 'POST', body: JSON.stringify(body) } : {}) });
  const me = { steam_id: who, name: who };
  const res = api === careerApi
    ? await careerApi(req, env, url.pathname, url, me, true, now, { json: (o, status = 200) => Response.json(o, { status }), err: (e, status = 400) => Response.json({ error: e }, { status }) })
    : await leaguesApi(req, env, url.pathname, url, me, true, now);
  return { status: res.status, body: await res.json() };
}
const ok = async (p) => { const r = await p; assert.ok(r.status < 300, JSON.stringify(r.body)); return r.body; };
const career = (env, who, path = '/api/career', body = null, now = NOW) => ok(call(careerApi, env, who, path, body, now));
/** A season with three drivers in the Rookie championship, each in a 208 with a worn engine. */
async function world() {
  const f = setup(), { env, db } = f;
  await makeSeason(env, seasonAt(NOW), NOW);
  for (const s of [ANN, BEN, CAT]) {
    await career(env, s, '/api/career/start', {});
    await career(env, s, '/api/career/car/buy', { car: 'Peugeot208Rally4' });
  }
  db.prepare("UPDATE career_cars SET condition = '{\"Engine\":90}'").run();
  const id = db.prepare("SELECT event_id FROM career_rounds WHERE champ = 'rookie-m' AND no = 1").get().event_id;
  const post = (who, action, body = {}, now = NOW, app = APP) => call(leaguesApi, env, who, `/api/events/${id}/${action}`, body, now, app);
  const mine = async (who) => (await ok(call(leaguesApi, env, who, '/api/me/events'))).events.find((e) => e.id === id);
  const kept = (who) => ({ money: db.prepare('SELECT SUM(amount) AS m FROM career_ledger WHERE steam_id = ?').get(who).m,
    car: { ...db.prepare('SELECT condition, km, rounds FROM career_cars WHERE steam_id = ?').get(who) },
    results: db.prepare('SELECT COUNT(*) AS n FROM career_results WHERE steam_id = ?').get(who).n,
    news: db.prepare('SELECT COUNT(*) AS n FROM career_news WHERE steam_id = ?').get(who).n });
  return { ...f, id, post, mine, kept };
}
const rounds = (db) => db.prepare(`SELECT x.*, e.stages, e.opens FROM career_rounds x JOIN league_events e ON e.id = x.event_id WHERE x.kind = 'round' ORDER BY x.no, e.id`).all()
  .map((r) => ({ ...r, stages: JSON.parse(r.stages) }));

test('every championship rally from the first opens with one: the same for every tier, a road nobody drives', async () => {
  const { env, db } = setup();
  await careerTick(env, CAREER.opens - DAY);           // (the preseason: none)
  await makeSeason(env, seasonAt(NOW), CAREER.opens);
  const all = rounds(db);
  assert.equal(all.length, 25);
  for (let no = 1; no <= 5; no++) {
    const evs = all.filter((r) => r.no === no);
    assert.equal(new Set(evs.map((r) => JSON.stringify(r.stages[0]))).size, 1, `rally ${no}: one shakedown`);
    const [sd] = evs[0].stages;
    assert.deepEqual([sd.shakedown, sd.service, sd.day, sd.weather], [true, true, 1, evs[0].stages[1].weather]);
    for (const r of evs) {
      assert.equal(r.stages[1].leg, true);
      assert.ok(r.stages.slice(1).every((x) => !x.shakedown && x.track !== sd.track));
      assert.equal(r.stages.length - 1, TIERS.find((t) => t.id === r.tier)[no === 5 ? 'finaleStages' : 'stages']);
    }
  }
  assert.ok(!JSON.parse(db.prepare("SELECT e.stages FROM career_rounds x JOIN league_events e ON e.id = x.event_id WHERE x.kind = 'preseason'").get().stages)[0].shakedown);
});

test('free: driven with a wreck of a car, nothing is paid, kept or used up; the career starts at SS1', async () => {
  const { env, db, post, mine, kept } = await world();
  const before = kept(ANN);
  await ok(post(ANN, 'start', { car: CAR, at: NOW }));
  await ok(post(ANN, 'live', { no: 0, progress: 0.5, wreck: { Engine: 3 } }));
  assert.deepEqual(await ok(post(ANN, 'repairs', { no: 0, seconds: 900 })), { charged: 0, budget: null });
  assert.deepEqual(await ok(post(ANN, 'stage', { no: 0, timeMs: 200000, penaltyMs: 5000, damage: { Engine: 5 } })), { done: 1, status: 'running' });
  assert.deepEqual(kept(ANN), before);
  let e = await mine(ANN);
  assert.deepEqual([e.entry.done, e.entry.damage, e.career.condition, e.budget.canEnter, e.budget.paid], [1, null, { Engine: 90 }, true, false]);
  // the car is not tied to the rally yet: it can be repaired
  const carId = db.prepare('SELECT car_id FROM career_drivers WHERE steam_id = ?').get(ANN).car_id;
  await career(env, ANN, '/api/career/car/repair', { id: carId, parts: ['Engine'] });
  await ok(post(ANN, 'begin', { no: 1, at: NOW + 1, car: CAR }));
  assert.equal(kept(ANN).car.rounds, 1);
  assert.equal(kept(ANN).results, 1);
  await ok(post(ANN, 'stage', { no: 1, timeMs: 300000, penaltyMs: 0, damage: { Engine: 70 } }));
  const now = kept(ANN);
  assert.deepEqual(JSON.parse(now.car.condition), { Engine: 70 });
  const ss1 = JSON.parse(db.prepare("SELECT e.stages FROM career_rounds x JOIN league_events e ON e.id = x.event_id WHERE x.champ = 'rookie-m' AND x.no = 1").get().stages)[1];
  assert.ok(Math.abs(now.car.km - db.prepare('SELECT length FROM routes WHERE track = ?').get(ss1.track).length / 1000) < 1e-6, 'SS1\'s km only');
  e = await mine(ANN);
  assert.equal(e.budget.paid, true);
});

test('retired from, or skipped: on to SS1, nothing owed', async () => {
  const { post, mine, kept } = await world();
  const before = [ANN, BEN].map(kept);
  await ok(post(ANN, 'start', { car: CAR, at: NOW }));
  assert.deepEqual(await ok(post(ANN, 'dnf', { no: 0, reason: 'crashed', wreck: { Engine: 0 } })), { done: 1, status: 'running', shakedown: true });
  assert.deepEqual(await ok(post(BEN, 'skip', { car: CAR })), { done: 1, status: 'running', shakedown: true, car: CAR });
  assert.deepEqual(await ok(post(BEN, 'skip', { car: CAR })), { done: 1, status: 'running', shakedown: true }, 'twice is once');
  assert.deepEqual([ANN, BEN].map(kept), before);
  for (const s of [ANN, BEN]) await ok(post(s, 'begin', { no: 1, at: NOW + 1 }));
  assert.equal((await mine(BEN)).entry.status, 'running');
  assert.equal((await post(BEN, 'stage', { no: 1, timeMs: 300000, penaltyMs: 0 })).status, 200);
  // started, then skipped
  await ok(post(CAT, 'start', { car: CAR, at: NOW }));
  assert.equal((await ok(post(CAT, 'skip', { car: CAR }))).done, 1);
});

test('refused: another car, an older app, before it opens; SS1 without a car or after the close', async () => {
  const { db, id, post, mine } = await world();
  assert.match((await post(ANN, 'skip', { car: 'Mini Cooper S 1275' })).body.error, /not a car of this event/);
  assert.equal((await post(ANN, 'skip', { car: CAR }, NOW, 'ACR-Daily/0.2.32 public')).status, 426);
  assert.equal((await post(ANN, 'skip', { car: CAR }, CAREER.epoch - H)).status, 409);
  await ok(post(ANN, 'skip', { car: CAR }));
  db.prepare('UPDATE career_drivers SET car_id = NULL WHERE steam_id = ?').run(ANN);
  const r = await ok(post(ANN, 'begin', { no: 1, at: NOW }));
  assert.deepEqual([r.status, r.budget], ['dnf', true]);
  const e = await mine(ANN);
  assert.deepEqual([e.entry.status, e.entry.done, e.budget.canEnter], ['running', 1, false], 'still before SS1: a car, and on');
  await ok(post(BEN, 'skip', { car: CAR }));
  assert.equal((await ok(post(BEN, 'begin', { no: 1, at: NOW, car: 'Mini Cooper S 1275' }))).budget, true, 'not the career car: no start');
  assert.equal((await post(BEN, 'stage', { no: 1, timeMs: 1000, penaltyMs: 0 })).status, 409, 'and no time without one');
  const { closes } = db.prepare('SELECT closes FROM league_events WHERE id = ?').get(id);
  assert.equal((await post(BEN, 'begin', { no: 1, at: closes }, closes + 1)).status, 409);
});

test('its own results: by time, in no total, no start of the rally; whoever only drove it owes nothing at the close', async () => {
  const { env, db, id, post, kept } = await world();
  for (const [s, ms] of [[ANN, 210000], [BEN, 200000], [CAT, 205000]]) {
    await ok(post(s, 'start', { car: CAR, at: NOW }));
    await ok(post(s, 'stage', { no: 0, timeMs: ms, penaltyMs: 0 }));
  }
  let o = await career(env, ANN);
  assert.deepEqual(o.round.shakedownResults.map((r) => [r.name, r.pos, r.totalMs, r.me]), [['Ben', 1, 200000, false], ['Cat', 2, 205000, false], ['Ann', 3, 210000, true]]);
  assert.deepEqual([o.round.stages, o.round.drivers, o.round.me.done, o.round.me.warming], [8, 0, 0, 'over']);
  assert.ok(o.standings.every((r) => r.points === 0 && r.rounds === 0));
  await ok(post(ANN, 'begin', { no: 1, at: NOW + 1 }));
  for (let k = 1; k <= 8; k++) {
    if (k > 1) await ok(post(ANN, 'begin', { no: k, at: NOW + k }));
    await ok(post(ANN, 'stage', { no: k, timeMs: 300000, penaltyMs: 0 }));
  }
  const e = await ok(call(leaguesApi, env, ANN, `/api/events/${id}`));
  assert.deepEqual(e.shakedownResults.map((r) => [r.name, r.pos]), [['Ben', 1], ['Cat', 2], ['Ann', 3]]);
  const row = e.standings.find((r) => r.steamId === ANN);
  assert.deepEqual([row.rank, row.totalMs, row.stages[0].timeMs, row.stages[0].place, row.warming], [1, 2400000, 210000, 3, undefined]);
  assert.equal(e.standings.find((r) => r.steamId === BEN).warming, true);
  // the close: Ann is paid; Ben never started SS1, so there is no truck, no result, no news
  const before = kept(BEN), closed = e.closes + H;
  assert.equal(await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(id), closed), 1);
  assert.deepEqual(kept(BEN), before);
  const facts = JSON.parse(db.prepare('SELECT facts FROM career_results WHERE steam_id = ?').get(ANN).facts);
  assert.deepEqual([facts.pos, facts.finishers, facts.stageWins, facts.powerPos], [1, 1, 8, 1]);
  const after = await ok(call(leaguesApi, env, ANN, `/api/events/${id}`, null, closed));
  assert.deepEqual([after.standings.length, after.shakedownResults.length], [1, 3], 'the shakedown\'s times stay');
});

test('rallies made without one get it before they open; one open already, or with a driver in it, stays as it is', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), CAREER.opens);
  const want = rounds(db).map((r) => r.stages);
  for (const r of rounds(db)) db.prepare('UPDATE league_events SET stages = ? WHERE id = ?').run(JSON.stringify(r.stages.slice(1).map(({ leg, ...x }, i) => (i && leg ? { ...x, leg } : x))), r.event_id);   // (SS1's own)
  const n = [];
  for (let k = 0; k < 7; k++) n.push(await addShakedowns(env, seasonAt(NOW), CAREER.opens));
  assert.deepEqual(n, [5, 5, 5, 5, 5, 0, 0]);
  assert.deepEqual(rounds(db).map((r) => r.stages), want, 'as if made with it');
  for (const r of rounds(db)) db.prepare('UPDATE league_events SET stages = ? WHERE id = ?').run(JSON.stringify(r.stages.slice(1)), r.event_id);
  db.prepare("INSERT INTO league_entries (event_id, steam_id, car, status, started, updated) SELECT event_id, ?, 'x', 'running', 0, 0 FROM career_rounds WHERE champ = 'rookie-m' AND no = 2").run(ANN);
  for (let k = 0; k < 7; k++) await addShakedowns(env, seasonAt(NOW), NOW);
  const bare = rounds(db).filter((r) => !r.stages[0].shakedown).map((r) => `${r.no} ${r.tier}`);
  assert.deepEqual(bare, ['1 rookie', '1 club', '1 national', '1 continental', '1 world', '2 rookie']);
});

test('0114: the rounds of December\'s calendar taken away, Season 1 made by today\'s rules', async () => {
  const { env, db } = setup();
  const old = Date.UTC(2026, 11, 7, 8), one = (q) => db.prepare(q).get().n;
  await careerTick(env, CAREER.opens - 10 * DAY);      // (the preseason and the championships' leagues)
  const lid = db.prepare("SELECT id FROM leagues WHERE career = 'rookie-m'").get().id;
  const season = db.prepare("INSERT INTO league_seasons (league_id, name, points, power, drop_worst, created) VALUES (?, 'Winter 2027', '{}', '[]', 0, ?)").run(lid, old).lastInsertRowid;
  for (let no = 1; no <= 5; no++) {
    const id = db.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car_class, rules, stages, opens, closes, created)
      VALUES (?, ?, ?, 'Sweden', 'Rally4', '{}', '[]', ?, ?, ?)`).run(lid, season, `Rally ${no}`, CAREER.opens - 4 * DAY, CAREER.opens + 9 * DAY, old).lastInsertRowid;
    db.prepare("INSERT INTO career_rounds (event_id, kind, season, tier, champ, no, created) VALUES (?, 'round', 0, 'rookie', 'rookie-m', ?, ?)").run(id, no, old);
    db.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').run(`made:0:${no}`, old);
  }
  db.prepare("INSERT INTO career_marks (key, at) VALUES ('made:0', ?), ('lots:0', ?)").run(old, old);
  assert.equal(await makeSeason(env, seasonAt(NOW), CAREER.opens + H), 0, 'the bug: the season is never made');
  const sql = readFileSync(new URL('../migrations/0114_career_season1.sql', import.meta.url), 'utf8');
  db.exec(sql);
  assert.deepEqual([one("SELECT COUNT(*) AS n FROM career_rounds WHERE kind = 'round'"), one("SELECT COUNT(*) AS n FROM career_rounds WHERE kind = 'preseason'"),
    one("SELECT COUNT(*) AS n FROM career_marks WHERE key LIKE 'made:%'"), one("SELECT COUNT(*) AS n FROM career_marks WHERE key = 'lots:0'"), one('SELECT COUNT(*) AS n FROM league_seasons')], [0, 1, 0, 1, 0]);
  assert.equal(await makeSeason(env, seasonAt(NOW), CAREER.opens + H), 25);
  db.exec(sql);
  assert.equal(rounds(db).length, 25, 'run again: nothing of the new season');
  assert.deepEqual([rounds(db)[0].opens, rounds(db)[0].stages[0].shakedown], [CAREER.epoch, true]);
});
