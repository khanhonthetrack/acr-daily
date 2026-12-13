// CAREER (src/careerdata.js, src/careerhooks.js, src/career.js through src/leaguesapi.js) on a real SQLite (schema.sql,
// node:sqlite): the year and the ladder, a season's five rallies made (one route, each tier its first 8 to 20 stages,
// both championships of a tier the same), a career started (with the Rookie licence), a car bought, a rally driven (the
// money at the start, the damage kept, the Service Park by the minute, the settlement's prize), the refusals, the
// season's end (promotion with or without the licence, relegation), a sanctioned event.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { careerApi, careerLeagues, careerTick, drawRally, endSeason, makeSeason, settleRound } from '../src/career.js';
import { CAREER, CHAMPS, champMoved, ECON, entryFee, estimateOf, goalMet, guidePrice, houseLots, objectiveUnits, PRICES, promotionOf,
  purseOf, rallyAt, rallyWindow, repairQuote, roundRep, routeLoops, routeSlots, runOf, sanctionMin, seasonAt, seasonByIndex, serviceRate, slotsOf,
  sponsorOffers, teamOffers, TIERS, weekIndex, jobsFor, careerWeather, seeded, ROTATIONS, OFF_WEEKS, sideCalendar, sideName, sidePay,
  sideRep, SIDES, SPONSORS } from '../src/careerdata.js';
import { makeSides } from '../src/careersides.js';
import { customSeries, liveApi, publish } from '../src/liverallies.js';
import { catalog } from '../src/leagues.js';
import { routesRows } from '../src/leaguesapi.js';
import { LICENCES, medalTimes, testId } from '../src/licences.js';
import { MENU_NAMES } from '../src/stages.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, DAY = 24 * H, WEEK = 7 * DAY;
const EPOCH = CAREER.epoch;
const NOW = EPOCH + DAY + 12 * H;                      // Tue 8 Dec 2026, 12:00: Winter 2027, week 1
const RALLY_OF = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
const ROUTES = Object.entries(MENU_NAMES).map(([id, name]) => ({ track: `${RALLY_OF[id.match(/^[A-Z][a-z]+(?:Carlo)?/)[0]]} ${name}`,
  stage_id: id, length: 6000 }));
const DRIVERS = [1, 2, 3, 4, 5, 6, 7].map((n) => sid(n));
const [ANN, BEN] = DRIVERS;
const NAMES = Object.fromEntries(DRIVERS.map((s, i) => [s, `Driver ${i + 1}`]));

function setup() {
  const f = fakeD1();
  for (const r of ROUTES) f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', ?, 0, ?)').run(r.track, r.length, r.stage_id);
  for (const [s, n] of Object.entries(NAMES)) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  return f;
}
const UA = { 'User-Agent': 'ACR-Daily/0.2.12 public' };
async function career(env, who, path, body = null, now = NOW) {
  const url = new URL(`https://acrdaily.com${path}`);
  const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', ...UA } } : { headers: UA });
  const res = await careerApi(req, env, url.pathname, url, who ? { steam_id: who, name: NAMES[who] } : null, true, now, {
    json: (o, status = 200) => Response.json(o, { status }), err: (e, status = 400) => Response.json({ error: e }, { status }) });
  return { status: res.status, body: await res.json() };
}
async function league(env, who, path, body = null, now = NOW) {
  const url = new URL(`https://acrdaily.com${path}`);
  const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', ...UA } } : { headers: UA });
  const res = await leaguesApi(req, env, url.pathname, url, who ? { steam_id: who, name: NAMES[who] } : null, true, now);
  return { status: res.status, body: await res.json() };
}
const ok = async (p) => { const r = await p; assert.ok(r.status < 300, JSON.stringify(r.body)); return r.body; };
const money = (db, s) => db.prepare('SELECT COALESCE(SUM(amount), 0) AS m FROM career_ledger WHERE steam_id = ? AND contract_id IS NULL').get(s).m;
const roundOf = (db, champ, no) => db.prepare(`SELECT r.*, e.stages, e.opens, e.closes, e.name, e.hide, e.rules FROM career_rounds r
  JOIN league_events e ON e.id = r.event_id WHERE r.champ = ? AND r.no = ?`).get(champ, no);
/** A whole round driven: start, each stage (its damage at the finish), or a retirement after stage `dnfAfter`. */
async function drive(env, who, ev, car, { timeMs = 300000, damage = null, dnfAfter = null, now = NOW } = {}) {
  const n = JSON.parse(ev.stages).length;
  const st = await league(env, who, `/api/events/${ev.event_id}/start`, { car, at: now }, now);
  if (st.body.status === 'dnf') return st.body;
  for (let k = 0; k < n; k++) {
    if (k) await ok(league(env, who, `/api/events/${ev.event_id}/begin`, { no: k, at: now + k }, now));
    if (dnfAfter === k) return ok(league(env, who, `/api/events/${ev.event_id}/dnf`, { no: k, reason: 'crashed', damage }, now));
    await ok(league(env, who, `/api/events/${ev.event_id}/stage`, { no: k, timeMs: timeMs + k * 1000, penaltyMs: 0, damage }, now));
  }
  return { finished: true };
}
/** A medal on every test of a licence (lc_runs): bronze (the licence) or gold (the licence in gold). */
function licence(db, s, licId, at = NOW, medal = 'bronze') {
  const lic = LICENCES.find((l) => l.id === licId);
  for (const t of lic.tests) {
    db.prepare('INSERT OR REPLACE INTO lc_runs (test, steam_id, total_ms, at) VALUES (?, ?, ?, ?)')
      .run(testId(lic, t), s, medal === 'gold' ? medalTimes(t).gold - 100 : Math.round((medalTimes(t).silver + medalTimes(t).bronze) / 2), at);
  }
}
/** Drivers with the Rookie licence (a career starts with it). */
const rookies = (db, ...who) => { for (const s of who.length ? who : DRIVERS) licence(db, s, 'rookie', NOW - WEEK); };

test('the year: four seasons of 13 weeks, five rallies each (two weeks open, weeks 3, 6 and 9 off); a week\'s index', () => {
  const s = seasonAt(NOW);
  assert.equal(s.name, 'Winter 2027');
  assert.equal(s.week, 1);
  assert.equal(seasonAt(EPOCH + 91 * DAY).name, 'Spring 2027');
  assert.equal(seasonAt(EPOCH + 91 * DAY - 1).week, 13);
  assert.equal(seasonByIndex(4).name, 'Winter 2028');
  assert.equal(seasonByIndex(3).name, 'Autumn 2027');
  assert.equal(weekIndex(NOW + 7 * DAY), 1);
  assert.deepEqual([1, 2, 3, 4, 5].map((no) => (rallyWindow(s, no).opens - EPOCH) / WEEK), [0, 3, 6, 9, 11]);
  assert.ok([1, 2, 3, 4, 5].every((no) => rallyWindow(s, no).closes - rallyWindow(s, no).opens === 2 * WEEK));
  assert.equal(rallyWindow(s, 5).closes, s.ends, 'the Finale closes with the season');
  assert.deepEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((w) => rallyAt(s, EPOCH + w * WEEK + DAY)),
    [1, 1, null, 2, 2, null, 3, 3, null, 4, 4, 5, 5]);
  // every country once a season
  for (const r of ROTATIONS) assert.deepEqual([...r].sort(), ['Alsace', 'Greece', 'Monte Carlo', 'Sweden', 'Wales']);
});

test('a rally\'s route: three days, each a loop driven twice, 20 stages; each tier its first 8, 12, 16, 18 or 20', () => {
  assert.deepEqual(slotsOf(3, 1).map((s) => [s.day, s.service, s.time]), [[1, true, '08:30'], [1, false, '09:25'], [1, false, '10:20']]);
  const r = routeSlots();
  assert.equal(r.length, 20);
  assert.deepEqual([1, 2, 3].map((d) => r.filter((x) => x.day === d).length), [8, 8, 4]);
  assert.deepEqual(r.filter((x) => x.service).map((x) => r.indexOf(x) + 1), [1, 5, 9, 13, 17, 19], 'a Service Park before each loop');
  assert.deepEqual(r.slice(0, 8).map((x) => x.time), ['08:30', '09:25', '10:20', '11:15', '12:40', '13:35', '14:30', '15:25']);
  assert.deepEqual(routeLoops(10), [[0, 1, 2, 3], [4, 5, 6, 7], [8, 9]]);
  for (let k = 4; k <= 10; k++) {
    const loops = routeLoops(k);
    assert.ok(loops.every((l) => new Set(l).size === l.length), `${k}: never twice in a loop`);
    assert.deepEqual([...new Set(loops.flat())].sort((a, b) => a - b), [...Array(k).keys()], `${k}: each stage driven`);
  }
  assert.deepEqual(TIERS.map((t) => t.stages), [8, 12, 16, 18, 20]);
  assert.deepEqual(TIERS.map((t) => r[t.stages - 1].day), [1, 2, 2, 3, 3]);
  assert.deepEqual(TIERS.map((t) => sanctionMin(t.id)), [4, 6, 8, 9, 10]);
  // no snow outside Winter but in Sweden
  const rand = seeded(5);
  for (let i = 0; i < 200; i++) assert.ok(!/Snow|Blizzard/.test(careerWeather('Monte Carlo', 2, rand)));
});

test('the money\'s numbers: entry, purse, prizes, service, garage, sale', () => {
  assert.equal(entryFee('rookie'), 1200);
  assert.equal(entryFee('world', true), 1200 * 16 * 1.5);
  assert.equal(purseOf('rookie', 10), 15000);
  assert.equal(purseOf('rookie', 2), Math.round(15000 * 0.52), 'a small field: less');
  assert.equal(purseOf('club', 10, true), 45000, 'the Finale: half as much again');
  assert.equal(serviceRate('national', 'works'), 100);
  const q = repairQuote({ Engine: 50, GearBox: 90, Radiator: 100 }, null, 'rookie');
  assert.deepEqual(q.lines.map((l) => [l.part, l.cost]), [['Engine', 1200], ['GearBox', 160]]);
  assert.equal(q.total, 1360);
  const ins = repairQuote({ Engine: 50 }, null, 'rookie', 'works', true);
  assert.equal(ins.crew, 360, 'a works crew: 30 % off');
  assert.equal(ins.insurer, Math.round((840 - 150) * 0.75));
  assert.equal(ins.total, 840 - ins.insurer);
  // the market: off the dealer's lot 8 % down, 2.5 % a rally, less the garage bill to put it back; a story adds
  const p = PRICES.Peugeot208Rally4;
  assert.equal(guidePrice({ car: 'Peugeot208Rally4', condition: {}, rounds: 0 }), Math.round(p * 0.92 / 100) * 100);
  assert.equal(guidePrice({ car: 'Peugeot208Rally4', condition: { Engine: 20 }, rounds: 4 }), Math.round((p * 0.82 - 80 * 3 * 8) / 100) * 100);
  const wreck = { Engine: 0, GearBox: 0, Radiator: 0 };          // (a bill of 4,800 at Rookie)
  assert.equal(guidePrice({ car: 'Peugeot208Rally4', condition: wreck, rounds: 40 }), p * 0.4 - 4800, 'old: 40 % of new at least');
  assert.equal(guidePrice({ car: 'MiniCooperS1275', condition: wreck, rounds: 40 }), PRICES.MiniCooperS1275 * 0.1, 'a wreck: its parts');
  assert.ok(guidePrice({ car: 'Peugeot208Rally4', rounds: 4 }, { wins: 2, podiums: 3 }) > guidePrice({ car: 'Peugeot208Rally4', rounds: 4 }));
  assert.ok(guidePrice({ car: 'Peugeot208Rally4', rounds: 4, origin: 'works' }) > guidePrice({ car: 'Peugeot208Rally4', rounds: 4 }), 'ex-works');
  assert.deepEqual(estimateOf(20000), { lo: 17000, hi: 22000, start: 8500 });
  assert.deepEqual([runOf('Peugeot208Rally4'), runOf('Peugeot306IIMaxiKitCar'), runOf('CitroenXsaraWRC')], [40, 30, 8]);
  // the house's lots of a week: the same if drawn again, some wrecks
  assert.deepEqual(houseLots(3, 'club'), houseLots(3, 'club'));
  assert.equal(houseLots(3, 'club').length, 2);
});

test('objectives, goals, reputation, promotion and relegation', () => {
  const f = { finished: true, pos: 2, finishers: 8, stageWins: 4, powerPos: 1, penaltyMs: 0, minLife: 85, gapPct: 3.2, surface: 'Gravel', prevPos: 5 };
  assert.equal(objectiveUnits('top5', f), 1);
  assert.equal(objectiveUnits('stageWins', f), 3, 'three at most');
  assert.equal(objectiveUnits('tarmac5', f), 0);
  assert.equal(objectiveUnits('better', f), 1);
  assert.equal(objectiveUnits('top5', { ...f, finished: false }), 0);
  assert.ok(goalMet({ kind: 'champ', n: 3 }, { final: 2 }));
  assert.ok(!goalMet({ kind: 'noDnf', n: 8 }, { rounds: 9, dnfs: 1 }));
  assert.ok(goalMet({ kind: 'count', n: 3 }, { units: 3 }));
  assert.equal(roundRep(f), 4 + 6 + 10 + 4);
  const rows = DRIVERS.map((s, i) => ({ steamId: s, rank: i + 1, rounds: i === 6 ? 2 : 5 }));
  const p = promotionOf(rows, 'rookie');
  assert.equal(p.classified.length, 6, 'fewer than 3 rallies: not classified');
  assert.deepEqual(p.up, [DRIVERS[0], DRIVERS[1]], 'the top 20 %, rounded up');
  assert.deepEqual(p.down, [], 'none down from Rookie');
  assert.deepEqual(promotionOf(rows, 'club').down, [], 'the bottom 15 % of 6, rounded down: nobody');
  assert.deepEqual(promotionOf(rows.map((r) => ({ ...r, rounds: 5 })), 'club').down, [DRIVERS[6]], 'of 7: one');
  assert.deepEqual(promotionOf(rows, 'world').up, [], 'none up from World');
  assert.equal(champMoved('club-h', 1), 'national-h');
  assert.equal(champMoved('rookie-m', -1), null);
  // offers: the same on every look, none of those signed or turned down
  assert.deepEqual(sponsorOffers(ANN, 0, 'rookie', 0), sponsorOffers(ANN, 0, 'rookie', 0));
  assert.ok(!sponsorOffers(ANN, 0, 'rookie', 0, 0, ['kestrel']).includes('kestrel'));
  assert.ok(sponsorOffers(ANN, 0, 'rookie', 0).every((k) => !['ferrovia', 'marlow', 'granite'].includes(k)), 'the big ones want more');
  assert.deepEqual(teamOffers(ANN, 0, 'rookie-m', 0, null), [], 'nobody yet');
  const t = teamOffers(ANN, 0, 'rookie-m', 30, null);
  assert.ok(t.length && t.every((o) => o.key === 'arden' && o.type === 'supported'), 'Peugeot\'s team for a 208 driver');
  assert.equal(jobsFor(3, 'club').length, 3);
  assert.equal(jobsFor(3, 'club')[0].pay % 2, 0, '× the tier');
});

test('a season\'s rallies: ten championships, five rallies, one route (each tier its first stages), hidden, the Finale last', async () => {
  const { env, db } = setup();
  const made = await makeSeason(env, seasonAt(NOW), NOW);
  assert.equal(made, 50);
  assert.equal(await makeSeason(env, seasonAt(NOW), NOW + H), 0, 'once');
  const leagues = db.prepare('SELECT * FROM leagues WHERE career IS NOT NULL').all();
  assert.equal(leagues.length, 10);
  assert.ok(leagues.every((l) => l.official === 1 && l.unlisted === 1 && l.public === 0 && l.owner === 'acr-daily'));
  const s = seasonAt(NOW);
  for (let no = 1; no <= 5; no++) {
    const route = JSON.parse(roundOf(db, 'world-m', no).stages);
    assert.equal(route.length, 20);
    assert.deepEqual([1, 2, 3].map((d) => route.filter((x) => x.day === d).length), [8, 8, 4]);
    // each day a loop driven twice: the afternoon's stages the morning's, in order
    assert.deepEqual(route.slice(4, 8).map((x) => x.track), route.slice(0, 4).map((x) => x.track), `rally ${no}: day 1's loop twice`);
    assert.deepEqual(route.slice(18, 20).map((x) => x.track), route.slice(16, 18).map((x) => x.track));
    for (const t of TIERS) {
      const [m, h] = CHAMPS.filter((c) => c.tier === t.id).map((c) => c.key);
      const a = roundOf(db, m, no), b = roundOf(db, h, no);
      assert.equal(a.stages, b.stages, `${t.id} rally ${no}: the same stages`);
      assert.deepEqual(JSON.parse(a.stages), route.slice(0, t.stages), `${t.id} rally ${no}: the route's first ${t.stages}`);
      assert.equal(a.opens, rallyWindow(s, no).opens);
      assert.equal(a.closes, rallyWindow(s, no).closes);
      assert.deepEqual(JSON.parse(a.hide), { weather: true, times: false, stages: true });
    }
  }
  assert.match(roundOf(db, 'rookie-m', 5).name, /^Season Finale · Greece$/);
  assert.match(roundOf(db, 'rookie-m', 1).name, /^Rally 1 · Monte Carlo$/);
  const winter = db.prepare(`SELECT e.rally FROM league_events e JOIN career_rounds r ON r.event_id = e.id WHERE r.champ = 'rookie-m' ORDER BY r.no`).all();
  assert.deepEqual(winter.map((r) => r.rally), ROTATIONS[0]);
  assert.deepEqual(JSON.parse(roundOf(db, 'rookie-h', 1).rules).damage, true);
  // Hardcore Mode, no respawn, in every championship's rallies
  for (const e of db.prepare(`SELECT e.rules FROM league_events e JOIN career_rounds r ON r.event_id = e.id`).all()) {
    const r = JSON.parse(e.rules);
    assert.ok(r.hardcore === true && r.respawn === false && r.damage === true && r.damageIntensity === 'realistic', e.rules);
  }
  // Monte Carlo (14 ways through its roads): ten different stages, each in one loop (driven twice); Wales (8 ways, 6
  // that don't overlap one way): a few in a second loop
  const cat = catalog(await routesRows(env));
  for (const [no, rally] of ROTATIONS[0].entries()) {
    const d = drawRally(cat, s, no + 1);
    assert.equal(d.rally, rally);
    const n = new Set(d.stages.map((x) => x.track)).size;
    const runs = (x) => d.stages.filter((y) => y.track === x.track).length;
    if (rally === 'Monte Carlo') { assert.equal(n, 10); assert.ok(d.stages.every((x) => runs(x) === 2)); }
    if (rally === 'Wales') assert.equal(n, 6, 'Wales: six');
    assert.ok(d.stages.every((x) => runs(x) <= 4), `${rally}: in two loops at most`);
  }
});

test('a career: the Rookie licence first, started, a car bought, a rally driven (money, damage, service), settled', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  // no Rookie licence: no career (the overview says how far it is)
  licence(db, ANN, 'rookie');
  db.prepare('DELETE FROM lc_runs WHERE steam_id = ? AND test = (SELECT MIN(test) FROM lc_runs WHERE steam_id = ?)').run(ANN, ANN);
  const none = await ok(career(env, ANN, '/api/career'));
  assert.deepEqual(none.licence, { id: 'rookie', medalled: 14, golds: 0, total: 15, earned: false });
  assert.equal((await career(env, ANN, '/api/career/start', { side: 'modern' })).status, 403);
  licence(db, ANN, 'rookie');
  assert.equal((await ok(career(env, ANN, '/api/career'))).licence.earned, true);
  const o = await ok(career(env, ANN, '/api/career/start', { side: 'modern' }));
  assert.equal(o.me.champ, 'rookie-m');
  assert.equal(o.me.money, CAREER.startMoney, 'the Rookie licence before the career: no licence money');
  assert.equal(o.round.no, 1);
  assert.equal(o.round.stages, 8);
  assert.equal(o.season.rally, 1);
  assert.equal(o.season.rallies.length, 5);
  assert.equal((await career(env, ANN, '/api/career/start', {})).status, 409);
  const ev = roundOf(db, 'rookie-m', 1);
  // no car: no start
  let r = await league(env, ANN, `/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW });
  assert.equal(r.body.status, 'dnf');
  assert.equal(r.body.budget, true);
  assert.match(r.body.reason, /buy or rent a car/);
  // the dealer: a 208, active at once
  let me = await ok(career(env, ANN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  assert.equal(me.me.money, CAREER.startMoney - PRICES.Peugeot208Rally4);
  assert.equal(me.cars.length, 1);
  assert.ok(me.cars[0].active && me.cars[0].fits);
  // the app's view of the round: the money to spend, the entry, a minute of service
  const evs = (await ok(league(env, ANN, '/api/me/events'))).events;
  const mine = evs.find((e) => e.id === ev.event_id);
  assert.equal(mine.budget.kind, 'career');
  assert.equal(mine.budget.fee, 1200);
  assert.equal(mine.budget.perMin, 50);
  assert.equal(mine.budget.canEnter, true);
  assert.equal(mine.career.carId, 'Peugeot208Rally4');
  // another car: refused
  r = await league(env, ANN, `/api/events/${ev.event_id}/start`, { car: 'Mini Cooper S 1275', at: NOW });
  assert.notEqual(r.body.started, true);
  // driven: the entry paid, the engine hurt at SS1's finish, 6 minutes of service after it
  await ok(league(env, ANN, `/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW }));
  assert.equal(money(db, ANN), CAREER.startMoney - PRICES.Peugeot208Rally4 - 1200);
  await ok(league(env, ANN, `/api/events/${ev.event_id}/stage`, { no: 0, timeMs: 300000, penaltyMs: 0, damage: { Engine: 62.5, Radiator: 80 } }));
  let car = db.prepare('SELECT * FROM career_cars WHERE steam_id = ?').get(ANN);
  assert.deepEqual(JSON.parse(car.condition), { Engine: 62.5, Radiator: 80 });
  assert.equal(car.km, 6);
  assert.equal(car.rounds, 1);
  const rep = await ok(league(env, ANN, `/api/events/${ev.event_id}/repairs`, { no: 0, seconds: 360 }));
  assert.equal(rep.charged, 300);
  assert.equal(rep.budget.kind, 'career');
  assert.equal(money(db, ANN), CAREER.startMoney - PRICES.Peugeot208Rally4 - 1200 - 300);
  const again = await ok(league(env, ANN, `/api/events/${ev.event_id}/repairs`, { no: 0, seconds: 360 }));
  assert.equal(money(db, ANN), CAREER.startMoney - PRICES.Peugeot208Rally4 - 1500, 'once per service');
  assert.equal(again.charged, 300);
  for (let k = 1; k < 8; k++) {
    await ok(league(env, ANN, `/api/events/${ev.event_id}/begin`, { no: k, at: NOW + k }));
    await ok(league(env, ANN, `/api/events/${ev.event_id}/stage`, { no: k, timeMs: 300000, penaltyMs: 0, damage: { Engine: 60 } }));
  }
  car = db.prepare('SELECT * FROM career_cars WHERE steam_id = ?').get(ANN);
  assert.deepEqual(JSON.parse(car.condition), { Engine: 60 }, 'the radiator mended at the park');
  // Ben drives it too and retires
  rookies(db, BEN);
  await ok(career(env, BEN, '/api/career/start', { side: 'modern' }));
  await ok(career(env, BEN, '/api/career/car/rent', { car: 'Peugeot208Rally4' }));
  const before = money(db, BEN);
  await drive(env, BEN, ev, 'Peugeot 208 Rally4', { dnfAfter: 1, damage: { Engine: 0 } });
  assert.equal(money(db, BEN), before - 1200 - 2600 - 500, 'the entry, the rent (10 %), the truck');
  // the round closes: settled by the cron
  const after = ev.closes + H;
  const t = await careerTick(env, after);
  assert.equal(t.settled >= 2, true);
  const res = db.prepare('SELECT * FROM career_results WHERE event_id = ? ORDER BY steam_id').all(ev.event_id);
  assert.equal(res[0].pos, 1);
  assert.equal(res[0].finished, 1);
  assert.equal(res[1].finished, 0);
  const purse = purseOf('rookie', 1);
  assert.equal(res[0].earned, ECON.startMoney + Math.round(purse * 0.25));
  assert.equal(money(db, ANN), CAREER.startMoney - PRICES.Peugeot208Rally4 - 1500 + res[0].earned);
  assert.equal(db.prepare('SELECT rep FROM career_drivers WHERE steam_id = ?').get(ANN).rep, 4 + 6 + 10 + 10 + 6);
  me = await ok(career(env, ANN, '/api/career', null, after));
  assert.match(me.news[0].text, /Rally 1 · Monte Carlo: P1 of 1/);
  assert.equal(me.calendar[0].me.pos, 1);
  assert.equal(me.standings[0].me, true);
  // the garage: the engine put back to new
  const q = me.cars[0].repair.total;
  me = await ok(career(env, ANN, '/api/career/car/repair', { id: car.id }, after));
  assert.deepEqual(me.cars[0].condition, {});
  assert.equal(me.money.ledger[0].amount, -q);
});

/** D1's free plan: 50 queries a request at most (test/faked1.mjs). */
async function within50(count, p) {
  const q = count.queries;
  const r = await p;
  assert.ok(count.queries - q < 50, `${count.queries - q} D1 queries`);
  return r;
}

test('a sponsor and a works team pay; the team\'s budget pays first', async () => {
  const { env, db, count } = setup();
  rookies(db);
  await makeSeason(env, seasonAt(NOW), NOW);
  let o = await ok(career(env, ANN, '/api/career/start', { side: 'modern' }));
  const offer = o.deals.sponsorOffers[0];
  assert.ok(offer, 'an offer');
  o = await within50(count, ok(career(env, ANN, '/api/career/sign', { kind: 'sponsor', key: offer.key })));
  assert.equal(o.deals.contracts.length, 1);
  assert.equal((await career(env, ANN, '/api/career/sign', { kind: 'sponsor', key: o.deals.sponsorOffers[0] && o.deals.sponsorOffers[0].key })).status >= 400, true, 'Rookie: one slot');
  // a reputation that interests Peugeot's team, a works deal: its car lent
  db.prepare('UPDATE career_drivers SET rep = 200 WHERE steam_id = ?').run(ANN);
  db.prepare("INSERT INTO career_seasons (season, steam_id, champ, pos, field, points, rounds, outcome, created) VALUES (-1, ?, 'rookie-m', 1, 8, 200, 10, 'stay', 0)").run(ANN);
  o = await ok(career(env, ANN, '/api/career'));
  const works = o.deals.teamOffers.find((t) => t.type === 'works');
  assert.ok(works, JSON.stringify(o.deals.teamOffers));
  o = await ok(career(env, ANN, '/api/career/sign', { kind: 'team', key: works.key }));
  assert.equal(o.cars[0].source, 'works');
  assert.ok(o.cars[0].active);
  const m0 = money(db, ANN);
  const ev = roundOf(db, 'rookie-m', 1);
  await drive(env, ANN, ev, 'Peugeot 208 Rally4');
  assert.equal(money(db, ANN), m0, 'the entry from the team\'s budget');
  const team = db.prepare('SELECT SUM(amount) AS s FROM career_ledger WHERE contract_id IS NOT NULL').get();
  assert.equal(team.s, -1200);
  await careerTick(env, ev.closes + H);
  const kinds = db.prepare('SELECT kind FROM career_ledger WHERE steam_id = ? AND event_id = ? AND amount > 0').all(ANN, ev.event_id).map((r) => r.kind);
  for (const k of ['startmoney', 'prize', 'retainer', 'salary']) assert.ok(kinds.includes(k), `${k} in ${kinds}`);
});

test('the season\'s end: prizes, the top 20 % up (with the licence), a promotion waiting for its licence', async () => {
  const { env, db, count } = setup();
  rookies(db);
  await makeSeason(env, seasonAt(NOW), NOW);
  for (const s of DRIVERS) {
    await ok(career(env, s, '/api/career/start', { side: 'historic' }));
    await ok(career(env, s, '/api/career/car/buy', { car: 'MiniCooperS1275' }));
  }
  // Ann has the Club licence, Ben hasn't; three rallies each, in the order of their number
  licence(db, ANN, 'club');
  for (let no = 1; no <= 3; no++) {
    const ev = roundOf(db, 'rookie-h', no);
    const t = ev.opens + H;
    for (const [i, s] of DRIVERS.entries()) await drive(env, s, ev, 'Mini Cooper S 1275', { timeMs: 200000 + i * 5000, now: t });
  }
  // the season ends (the other rallies settle with nobody in them)
  // (over a few cron runs, each within the free plan's 50 queries: a championship with drivers a run, then the season's own)
  const end = seasonAt(NOW).ends + H;
  let r, runs = 0;
  do { const q = count.queries; r = await careerTick(env, end + runs * 600000); assert.ok(count.queries - q <= 30, `${count.queries - q} queries`); runs++; }
  while (!r.ended && runs < 6);
  assert.equal(r.ended, true, JSON.stringify(r));
  assert.ok(runs >= 2, 'a championship a run');
  const d = (s) => db.prepare('SELECT * FROM career_drivers WHERE steam_id = ?').get(s);
  assert.equal(d(ANN).champ, 'club-h', 'the champion, licensed: up');
  assert.equal(d(BEN).champ, 'rookie-h', 'P2, no licence: waiting');
  assert.deepEqual(JSON.parse(d(BEN).promo), { to: 'club-h', until: 1 });
  const seasons = db.prepare('SELECT * FROM career_seasons ORDER BY pos').all();
  assert.deepEqual(seasons.slice(0, 2).map((x) => x.outcome), ['up', 'waiting']);
  assert.ok(db.prepare("SELECT 1 FROM league_members m JOIN leagues l ON l.id = m.league_id WHERE l.career = 'club-h' AND m.steam_id = ?").get(ANN));
  assert.ok(!db.prepare("SELECT 1 FROM league_members m JOIN leagues l ON l.id = m.league_id WHERE l.career = 'rookie-h' AND m.steam_id = ?").get(ANN));
  const prize = db.prepare("SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'season'").get(ANN);
  assert.equal(prize.amount, 15000);
  assert.equal(db.prepare("SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'promotion'").get(ANN).amount, 10000 * 2);
  // Ben earns the licence in the new season's first weeks: up at once
  licence(db, BEN, 'club', end + DAY);
  const o = await ok(career(env, BEN, '/api/career', null, end + 2 * DAY));
  assert.equal(o.me.champ, 'club-h');
  assert.equal(o.me.promo, null);
  assert.equal(await endSeason(env, 0, end + 3 * H), false, 'once');
});

test('relegation, the overdraft and its interest, refusals', async () => {
  const { env, db } = setup();
  rookies(db);
  await makeSeason(env, seasonAt(NOW), NOW);
  await ok(career(env, ANN, '/api/career/start', {}));
  db.prepare("UPDATE career_drivers SET champ = 'club-m' WHERE steam_id = ?").run(ANN);
  // spent it all: a car bought with the overdraft is refused, an entry still allowed down to -€6,000 × M
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', ?, 0)").run(ANN, -CAREER.startMoney - 1000);
  const r = await career(env, ANN, '/api/career/car/buy', { car: 'Peugeot306IIMaxiKitCar' });
  assert.equal(r.status, 402);
  const t = await careerTick(env, NOW + WEEK);
  assert.equal(t.weekOver, true);
  assert.equal(db.prepare("SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'interest'").get(ANN).amount, -40);
  assert.equal((await careerTick(env, NOW + WEEK + H)).weekOver, false, 'once a week');
  // a higher tier is earned, not chosen; the other side of the tier is
  assert.equal((await career(env, ANN, '/api/career/champ', { champ: 'national-m' })).status, 403);
  const o = await ok(career(env, ANN, '/api/career/champ', { champ: 'club-h' }));
  assert.equal(o.me.champ, 'club-h');
  const down = await ok(career(env, ANN, '/api/career/champ', { champ: 'rookie-m' }));
  assert.equal(down.me.tier, 'rookie');
});

test('the dealer: each model\'s numbered run a season, sold out until the next batch', async () => {
  const { env, db } = setup();
  rookies(db);
  for (const s of [ANN, BEN]) {
    await ok(career(env, s, '/api/career/start', {}));
    db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 1000000, 0)").run(s);
  }
  // seven of Winter 2027's eight Xsaras gone already: Ann gets the last one, #8; Ben is too late
  for (let n = 1; n <= 7; n++) {
    db.prepare(`INSERT INTO career_cars (steam_id, car, source, paid, bought, batch, chassis, origin) VALUES (?, 'CitroenXsaraWRC', 'new', 0, 0, 0, ?, 'dealer')`)
      .run(DRIVERS[6], n);
  }
  let o = await ok(career(env, ANN, '/api/career/car/buy', { car: 'CitroenXsaraWRC' }));
  const x = o.cars.find((c) => c.car === 'CitroenXsaraWRC');
  assert.equal(x.chassis, '#8 of 8 · Winter 2027');
  assert.match(o.news[0].text, /chassis #8 of 8, Winter 2027/);
  const r = await career(env, BEN, '/api/career/car/buy', { car: 'CitroenXsaraWRC' });
  assert.equal(r.status, 409);
  assert.match(r.body.error, /sold out/);
  // the 208: forty this season, one fewer once bought
  o = await ok(career(env, BEN, '/api/career'));
  assert.deepEqual((({ run, left, batch }) => ({ run, left, batch }))(o.dealer.new.find((c) => c.car === 'Peugeot208Rally4')), { run: 40, left: 40, batch: 'Winter 2027' });
  o = await ok(career(env, BEN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  assert.equal(o.dealer.new.find((c) => c.car === 'Peugeot208Rally4').left, 39);
  // next season: a new batch, from #1
  const spring = seasonByIndex(1).starts + DAY;
  o = await ok(career(env, BEN, '/api/career/car/buy', { car: 'CitroenXsaraWRC' }, spring));
  assert.equal(o.cars.find((c) => c.car === 'CitroenXsaraWRC').chassis, '#1 of 8 · Spring 2027');
});

test('the auction house: a car up with its damage, bids held, outbid, a late bid moves the close, sold as it is', async () => {
  const { env, db, count } = setup();
  rookies(db);
  const [, , CAL, DAN] = DRIVERS;
  for (const s of [ANN, BEN, CAL, DAN]) await ok(career(env, s, '/api/career/start', {}));
  let o = await ok(career(env, ANN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  const car = o.cars[0];
  db.prepare('UPDATE career_cars SET condition = ?, rounds = 4, km = 160 WHERE id = ?').run(JSON.stringify({ Engine: 30 }), car.id);
  o = await ok(career(env, ANN, '/api/career'));
  const est = o.cars[0].estimate;
  assert.equal(o.cars[0].value, guidePrice({ car: 'Peugeot208Rally4', condition: { Engine: 30 }, rounds: 4 }));
  assert.deepEqual(est, (({ lo, hi }) => ({ lo, hi }))(estimateOf(o.cars[0].value)));
  // up for 24 hours, the reserve the estimate's low end: locked, not the active car any more
  o = await ok(career(env, ANN, '/api/career/auction/list', { id: car.id, hours: 24 }));
  assert.ok(o.cars[0].listed);
  assert.equal(o.me.carId, null);
  assert.equal((await career(env, ANN, '/api/career/car/select', { id: car.id })).status, 409, 'locked');
  assert.equal((await career(env, ANN, '/api/career/auction/list', { id: car.id })).status, 409, 'once');
  const lot = o.auction.mine[0];
  assert.deepEqual([lot.lo, lot.hi, lot.reserve, lot.start, lot.house, lot.condition], [est.lo, est.hi, est.lo, estimateOf(o.cars[0].value).start, false, { Engine: 30 }]);
  assert.equal((await career(env, ANN, '/api/career/auction/bid', { id: lot.id, amount: lot.start })).status, 409, 'not on my own car');
  // bids: the least is the start, then the top + an increment; held from the bidder's own money
  assert.equal((await career(env, BEN, '/api/career/auction/bid', { id: lot.id, amount: lot.start - 100 })).status, 409);
  o = await within50(count, ok(career(env, BEN, '/api/career/auction/bid', { id: lot.id, amount: lot.start })));
  assert.equal(o.me.held, lot.start);
  assert.equal(o.me.spendable, CAREER.startMoney - lot.start + 6000);
  assert.ok(o.auction.lots.find((l) => l.id === lot.id).leading);
  assert.equal((await career(env, CAL, '/api/career/auction/bid', { id: lot.id, amount: lot.start + 100 })).status, 409, 'the increment: 250');
  o = await ok(career(env, CAL, '/api/career/auction/bid', { id: lot.id, amount: lot.start + 250 }));
  assert.equal(o.auction.lots.find((l) => l.id === lot.id).next, lot.start + 500);
  const ben = await ok(career(env, BEN, '/api/career'));
  assert.equal(ben.me.held, 0, 'outbid: free again');
  assert.match(ben.news[0].text, /Outbid on the Peugeot 208 Rally4/);
  // Dan has spent his money: no bid on the overdraft
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', ?, 0)").run(DAN, -CAREER.startMoney + 1000);
  assert.equal((await career(env, DAN, '/api/career/auction/bid', { id: lot.id, amount: lot.start + 500 })).status, 402);
  // a bid in the last minutes: five more
  const closes = db.prepare('SELECT closes FROM career_auctions WHERE id = ?').get(lot.id).closes;
  const late = closes - 2 * 60000;
  const price = est.lo + 1000;
  await ok(career(env, BEN, '/api/career/auction/bid', { id: lot.id, amount: price }, late));
  assert.equal(db.prepare('SELECT closes FROM career_auctions WHERE id = ?').get(lot.id).closes, late + 5 * 60000);
  assert.equal((await career(env, ANN, '/api/career/auction/withdraw', { id: lot.id }, late)).status, 409, 'bid on: it stays up');
  // closed: Ben has the car as it is, Ann the money less the house's 5 %
  const annBefore = money(db, ANN), benBefore = money(db, BEN);
  const t = await careerTick(env, late + 6 * 60000);
  assert.ok(t.auctions.closed >= 1);
  const c = db.prepare('SELECT * FROM career_cars WHERE id = ?').get(car.id);
  assert.deepEqual([c.steam_id, c.source, c.paid, JSON.parse(c.condition), c.rounds, c.chassis, c.listed], [BEN, 'auction', price, { Engine: 30 }, 4, 1, null]);
  assert.equal(money(db, BEN), benBefore - price);
  assert.equal(money(db, ANN), annBefore + price - Math.round(price * 0.05));
  o = await ok(career(env, BEN, '/api/career', null, late + 7 * 60000));
  assert.equal(o.me.carId, car.id, 'his only car: active');
  assert.equal(o.cars[0].chassis, '#1 of 40 · Winter 2027');
  assert.equal(o.auction.recent[0].price, price);
});

test('the auction house: a reserve not met, a lot withdrawn, a car sold to the house, the house\'s weekly lots, a works car back', async () => {
  const { env, db } = setup();
  rookies(db);
  for (const s of [ANN, BEN]) await ok(career(env, s, '/api/career/start', {}));
  let o = await ok(career(env, ANN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  const car = o.cars[0];
  // a reserve of twice the estimate's high end at most; not met: back in the garage
  assert.equal((await career(env, ANN, '/api/career/auction/list', { id: car.id, reserve: 3 * car.estimate.hi })).status, 400);
  o = await ok(career(env, ANN, '/api/career/auction/list', { id: car.id, reserve: 2 * car.estimate.hi, hours: 24 }));
  const lot = o.auction.mine[0];
  o = await ok(career(env, BEN, '/api/career/auction/bid', { id: lot.id, amount: lot.start }));
  assert.equal(o.auction.lots.find((l) => l.id === lot.id).reserveMet, false);
  // (the cron: the lot closed; the house's lots of the week, two a tier)
  assert.equal((await careerTick(env, NOW + DAY + H)).auctions.lots, 10);
  let c = db.prepare('SELECT * FROM career_cars WHERE id = ?').get(car.id);
  assert.deepEqual([c.steam_id, c.listed], [ANN, null]);
  assert.match((await ok(career(env, ANN, '/api/career', null, NOW + DAY + H))).news[0].text, /Not sold.*reserve/);
  // withdrawn while nobody has bid
  o = await ok(career(env, ANN, '/api/career/auction/list', { id: car.id }, NOW + 2 * DAY));
  await ok(career(env, ANN, '/api/career/auction/withdraw', { id: o.auction.mine[0].id }, NOW + 2 * DAY));
  assert.equal(db.prepare('SELECT listed FROM career_cars WHERE id = ?').get(car.id).listed, null);
  // sold to the house at once (60 % of its guide price): the house puts it up
  const before = money(db, ANN);
  o = await ok(career(env, ANN, '/api/career/car/sell', { id: car.id }, NOW + 2 * DAY));
  assert.equal(o.cars.length, 0);
  assert.equal(money(db, ANN), before + car.house);
  c = db.prepare('SELECT * FROM career_cars WHERE id = ?').get(car.id);
  assert.equal(c.steam_id, 'house');
  assert.ok(c.listed, 'the house\'s lot');
  // the house's lots: once a week
  assert.equal((await careerTick(env, NOW + 2 * DAY + 2 * H)).auctions.lots, 0, 'once a week');
  o = await ok(career(env, BEN, '/api/career', null, NOW + 2 * DAY + 3 * H));
  assert.equal(o.auction.lots.filter((l) => l.house).length, 11);
  assert.ok(o.auction.lots.every((l) => l.lo < l.hi && l.start <= l.lo && l.next === l.start));
  // a works team's car, its contract over: the house sells it, ex-works
  db.prepare('UPDATE career_drivers SET rep = 200 WHERE steam_id = ?').run(BEN);
  db.prepare("INSERT INTO career_seasons (season, steam_id, champ, pos, field, points, rounds, outcome, created) VALUES (-1, ?, 'rookie-m', 1, 8, 100, 5, 'stay', 0)").run(BEN);
  o = await ok(career(env, BEN, '/api/career', null, NOW + 3 * DAY));
  const works = o.deals.teamOffers.find((x) => x.type === 'works');
  o = await ok(career(env, BEN, '/api/career/sign', { kind: 'team', key: works.key }, NOW + 3 * DAY));
  const wcar = o.cars.find((x) => x.source === 'works');
  const contract = o.deals.contracts.find((x) => x.kind === 'team');
  await ok(career(env, BEN, '/api/career/release', { id: contract.id }, NOW + 3 * DAY));
  await careerTick(env, NOW + 3 * DAY + H);
  c = db.prepare('SELECT * FROM career_cars WHERE id = ?').get(wcar.id);
  assert.deepEqual([c.steam_id, c.origin, !!c.listed], ['house', 'works', true]);
});

test('a sanctioned event: by its organizer before it opens, the tier\'s cars and stages; its prize from the career\'s fees', async () => {
  const { env, db } = setup();
  db.prepare("INSERT INTO leagues (id, name, owner, code, created, kind, public) VALUES ('rl000001', 'Rally', ?, 'CODE2345', 0, 'event', 1)").run(DRIVERS[6]);
  const stages = JSON.parse(JSON.stringify(ROUTES.filter((r) => r.track.startsWith('Greece')).slice(0, 4)
    .map((r, k) => ({ track: r.track, day: 1, service: k === 0, weather: 'Clear', time: `0${8 + k}:00` }))));
  const evId = Number(db.prepare(`INSERT INTO league_events (league_id, name, rally, car_class, rules, stages, opens, closes, created)
    VALUES ('rl000001', 'Acropolis Sprint', 'Greece', 'Rally4', ?, ?, ?, ?, 0)`).run(JSON.stringify({ damage: true, hardcore: true, respawn: false }), JSON.stringify(stages),
    NOW + DAY, NOW + 3 * DAY).lastInsertRowid);
  assert.equal((await career(env, ANN, '/api/career/sanction', { eventId: evId, tier: 'rookie' })).status, 403);
  // (CAREER is Hardcore Mode with no respawn throughout: an event with respawn on, or not in Hardcore Mode, can't be)
  for (const rules of [{ damage: true }, { damage: true, hardcore: true, respawn: true }]) {
    db.prepare('UPDATE league_events SET rules = ? WHERE id = ?').run(JSON.stringify(rules), evId);
    assert.match((await career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, tier: 'rookie' })).body.error, /Hardcore Mode/);
  }
  db.prepare('UPDATE league_events SET rules = ? WHERE id = ?').run(JSON.stringify({ damage: true, hardcore: true, respawn: false }), evId);
  assert.match((await career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, tier: 'club' })).body.error, /cars only/);
  assert.match((await career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, tier: 'rookie', fee: 5000 })).body.error, /fee/);
  // the event page's box (GET): not yet, each tier's needs; sanctioned, taken back, sanctioned again
  let g = await ok(career(env, DRIVERS[6], `/api/career/sanction?eventId=${evId}`));
  assert.equal(g.sanctioned, null);
  assert.deepEqual(g.tiers[0], { id: 'rookie', name: 'Rookie', classes: ['Rally4', 'H3'], stages: 4, maxFee: 1000 });
  assert.deepEqual(g.tiers.map((x) => x.stages), [4, 6, 8, 9, 10], 'half the championship\'s');
  await ok(career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, tier: 'rookie', fee: 200 }));
  assert.deepEqual((await ok(career(env, DRIVERS[6], `/api/career/sanction?eventId=${evId}`))).sanctioned, { tier: 'rookie', fee: 200 });
  assert.equal((await career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, tier: 'rookie', fee: 300 })).status, 409, 'once');
  assert.equal((await career(env, ANN, '/api/career/sanction', { eventId: evId, remove: true })).status, 403);
  await ok(career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, remove: true }));
  g = await ok(career(env, DRIVERS[6], `/api/career/sanction?eventId=${evId}`));
  assert.equal(g.sanctioned, null);
  await ok(career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, tier: 'rookie', fee: 300 }));
  rookies(db);
  for (const s of DRIVERS.slice(0, 4)) {
    await ok(career(env, s, '/api/career/start', {}));
    await ok(career(env, s, '/api/career/car/rent', { car: 'Peugeot208Rally4' }));
  }
  const ev = { event_id: evId, stages: JSON.stringify(stages) };
  for (const [i, s] of DRIVERS.slice(0, 4).entries()) await drive(env, s, ev, 'Peugeot 208 Rally4', { timeMs: 200000 + i * 1000, now: NOW + DAY + H });
  const round = db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(evId);
  await settleRound(env, round, NOW + 4 * DAY);
  const pot = Math.round(4 * 300 * 0.8) + 2000;
  assert.equal(db.prepare("SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'prize'").get(ANN).amount, Math.round(pot * 0.4));
  // a week's job: a sanctioned event finished
  const job = jobsFor(weekIndex(NOW + DAY), 'rookie').find((j) => j.key === 'sanctioned');
  if (job) {
    const o = await ok(career(env, ANN, '/api/career', null, NOW + 4 * DAY));
    assert.ok(o.jobs.find((j) => j.key === 'sanctioned').done);
  }
});

test('a car\'s last state: the finish line, a DNF (the app\'s worst on the stage), a car left on a stage', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  rookies(db, ANN, BEN, DRIVERS[2]);
  const ev = roundOf(db, 'rookie-m', 1);
  const cond = (s) => JSON.parse(db.prepare(`SELECT c.condition FROM career_cars c JOIN career_drivers d ON d.car_id = c.id WHERE d.steam_id = ?`).get(s).condition);
  const wreckOf = (s) => db.prepare('SELECT wreck FROM career_results WHERE event_id = ? AND steam_id = ?').get(ev.event_id, s).wreck;
  for (const s of [ANN, BEN, DRIVERS[2]]) {
    await ok(career(env, s, '/api/career/start', { side: 'modern' }));
    await ok(career(env, s, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
    await ok(league(env, s, `/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW }));
    // SS1 finished: the car as the line had it; its live reading done with
    await ok(league(env, s, `/api/events/${ev.event_id}/live`, { no: 0, progress: 0.5, state: 'live', wreck: { Engine: 81 } }));
    assert.equal(wreckOf(s), '{"Engine":81}');
    await ok(league(env, s, `/api/events/${ev.event_id}/stage`, { no: 0, timeMs: 300000, penaltyMs: 0, damage: { Engine: 80 } }));
    assert.deepEqual(cond(s), { Engine: 80 });
    assert.equal(wreckOf(s), null, 'the finish line clears it');
    await ok(league(env, s, `/api/events/${ev.event_id}/begin`, { no: 1, at: NOW + 1 }));
    await ok(league(env, s, `/api/events/${ev.event_id}/live`, { no: 1, progress: 0.3, state: 'live', wreck: { Engine: 70, Radiator: 55, 'bad key!': 3, Gear: 250 } }));
  }
  // ANN retires on SS2 (stuck, no respawn): the app's worst on the stage, sent with the DNF; the truck paid
  const m0 = money(db, ANN);
  await ok(league(env, ANN, `/api/events/${ev.event_id}/dnf`, { no: 1, reason: 'retired', wreck: { Engine: 62, Radiator: 40 } }));
  assert.deepEqual(cond(ANN), { Engine: 62, Radiator: 40 });
  assert.equal(money(db, ANN), m0 - ECON.recovery, 'the recovery truck');
  // BEN's DNF comes without a reading (an older app, or a DNF between stages): the last live one
  await ok(league(env, BEN, `/api/events/${ev.event_id}/dnf`, { no: 1, reason: 'the game closed' }));
  assert.deepEqual(cond(BEN), { Engine: 70, Radiator: 55 }, 'the checked reading (bad parts left out)');
  // the third driver's app is gone mid-stage: at the close, a DNF with the car as the app last saw it
  const after = ev.closes + H;
  await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), after);
  assert.deepEqual(cond(DRIVERS[2]), { Engine: 70, Radiator: 55 });
  assert.ok(db.prepare(`SELECT 1 FROM career_ledger WHERE steam_id = ? AND kind = 'recovery'`).get(DRIVERS[2]), 'its truck too');
  assert.deepEqual(cond(ANN), { Engine: 62, Radiator: 40 }, 'a DNF settled: as it was');
});

// ------------------------------------------------------------------ side events (src/careersides.js)

test('the off weeks\' side events: one of test day, fan show and sponsor day a week, the weekend friendly in one of them', () => {
  const s = seasonAt(NOW);
  const plan = sideCalendar(s);
  assert.deepEqual(plan, sideCalendar(s), 'the same on every look');
  const singles = plan.filter((x) => x.kind !== 'friendly');
  assert.deepEqual(singles.map((x) => x.week), OFF_WEEKS);
  assert.deepEqual([...singles.map((x) => x.kind)].sort(), ['fanshow', 'sponsor', 'test']);
  for (const x of plan) {
    assert.equal(x.opens, s.starts + (x.week - 1) * WEEK);
    assert.equal(rallyAt(s, x.opens), null, 'no rally open that week');
    assert.ok(ROTATIONS[s.quarter].includes(x.rally));
  }
  const f = plan.filter((x) => x.kind === 'friendly');
  assert.equal(f.length, 1);
  const [sat, sun] = f[0].slots;
  assert.equal(new Date(sat.starts).getUTCDay(), 6);
  assert.equal(new Date(sun.starts).getUTCDay(), 0);
  assert.deepEqual([new Date(sat.starts).getUTCHours(), new Date(sun.starts).getUTCHours()], [18, 14]);
  // a test day on the next rally's roads; a sponsor day's sponsor one who looks at the tier
  const t = plan.find((x) => x.kind === 'test');
  assert.equal(t.rally, ROTATIONS[s.quarter][CAREER.rallyWeeks.findIndex((w) => w > t.week)]);
  assert.ok(sideCalendar(s, 0).find((x) => x.kind === 'sponsor').sponsor);
  assert.equal(SPONSORS.find((x) => x.key === sideCalendar(s, 0).find((y) => y.kind === 'sponsor').sponsor).tier, 0);
  // what each pays (× the tier's M): no points, money
  assert.deepEqual(sidePay('test', 'rookie', { finished: true, stagesDone: 3, minLife: 85 }).map((p) => p.amount), [1050, 600]);
  assert.deepEqual(sidePay('test', 'club', { finished: false, stagesDone: 1, minLife: 20 }).map((p) => p.amount), [700]);
  assert.deepEqual(sidePay('fanshow', 'rookie', { finished: true, rep: 30, pos: 2 }).map((p) => p.amount), [700, 700]);
  assert.deepEqual(sidePay('fanshow', 'rookie', { finished: true, rep: 900, pos: 4 }).map((p) => p.amount), [1500]);
  assert.deepEqual(sidePay('sponsor', 'national', { finished: true }).map((p) => p.amount), [2000]);
  assert.deepEqual(sidePay('friendly', 'rookie', { finished: true, pos: 1 }).map((p) => p.amount), [400, 1600]);
  assert.deepEqual(sidePay('friendly', 'rookie', { finished: false, pos: null }), []);
  assert.equal(sideRep('fanshow', { finished: true, pos: 1 }), 6);
  assert.equal(sideRep('test', { finished: false, started: true }), -2);
  assert.equal(sideName({ kind: 'sponsor', sponsor: 'kestrel', rally: 'Wales' }), 'Kestrel Fuels Day · Wales');
});

test('a side event: made a week ahead in every championship, driven in the career car for nothing, paid, never in the standings', async () => {
  const { env, db, count } = setup();
  rookies(db, ANN, BEN, DRIVERS[2]);
  const s = seasonAt(NOW);
  await makeSeason(env, s, NOW);
  for (const who of [ANN, BEN, DRIVERS[2]]) {
    await ok(career(env, who, '/api/career/start', { side: 'modern' }));
    await ok(career(env, who, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  }
  const leagues = await careerLeagues(env, NOW);
  // nothing a week and more ahead
  assert.equal(await makeSides(env, s, NOW, leagues), 0);
  for (const x of sideCalendar(s).filter((y) => y.kind !== 'friendly')) {
    const at = x.opens - 7 * DAY;
    assert.equal(await within50(count, makeSides(env, s, at, leagues)), CHAMPS.length, x.kind);
    const ev = db.prepare(`SELECT r.*, e.stages, e.opens, e.closes, e.name, e.rules, e.season_id FROM career_rounds r
      JOIN league_events e ON e.id = r.event_id WHERE r.kind = 'side' AND r.side = ? AND r.champ = 'rookie-m'`).get(x.kind);
    assert.equal(ev.season_id, null, 'no season: never in the standings');
    assert.equal(ev.no, x.week);
    assert.equal(JSON.parse(ev.stages).length, SIDES[x.kind].stages);
    const rules = JSON.parse(ev.rules);
    assert.deepEqual([rules.hardcore, rules.respawn, rules.damage], [true, false, true]);
    if (x.kind === 'sponsor') assert.equal(ev.by, sideCalendar(s, 0).find((y) => y.kind === 'sponsor').sponsor);
    // the overview: its card, open in its week
    const open = x.opens + H;
    const o = await ok(career(env, ANN, '/api/career', null, open));
    const card = o.sides.find((y) => y.kind === x.kind);
    assert.equal(card.eventId, ev.event_id);
    assert.equal(card.status, 'open');
    assert.match(card.pay, /€/);
    // Ann finishes with a hurt engine, Ben clean, the third retires after SS1: nothing paid to start
    const before = money(db, ANN);
    await drive(env, ANN, ev, 'Peugeot 208 Rally4', { damage: { Engine: 70 }, now: open });
    assert.equal(money(db, ANN), before, 'no entry, crew or premium');
    await drive(env, BEN, ev, 'Peugeot 208 Rally4', { timeMs: 310000, now: open });
    await drive(env, DRIVERS[2], ev, 'Peugeot 208 Rally4', { dnfAfter: 1, damage: { Engine: 10 }, now: open });
    const reps = Object.fromEntries([ANN, BEN].map((w) => [w, db.prepare('SELECT rep FROM career_drivers WHERE steam_id = ?').get(w).rep]));
    const earned0 = { [ANN]: money(db, ANN), [BEN]: money(db, BEN) };
    await careerTick(env, ev.closes + H);
    const res = Object.fromEntries(db.prepare('SELECT * FROM career_results WHERE event_id = ?').all(ev.event_id).map((r) => [r.steam_id, r]));
    assert.equal(res[ANN].pos, 1);
    assert.equal(res[BEN].pos, 2);
    assert.equal(res[DRIVERS[2]].finished, 0);
    const n = SIDES[x.kind].stages;
    const want = {
      test: { [ANN]: 350 * n, [BEN]: 350 * n + 600 },
      fanshow: { [ANN]: 400 + 10 * reps[ANN] + 1200, [BEN]: 400 + 10 * reps[BEN] + 700 },
      sponsor: { [ANN]: 500, [BEN]: 500 },
    }[x.kind];
    assert.equal(res[ANN].earned, want[ANN], x.kind);
    assert.equal(res[BEN].earned, want[BEN], x.kind);
    assert.equal(money(db, ANN) - earned0[ANN], want[ANN]);
    assert.ok(db.prepare(`SELECT 1 FROM career_ledger WHERE steam_id = ? AND kind = 'recovery' AND event_id = ?`).get(DRIVERS[2], ev.event_id),
      'a DNF: the truck paid');
    if (x.kind === 'test') assert.equal(res[DRIVERS[2]].earned, 350, 'a test day: the one stage finished');
    if (x.kind === 'sponsor') {
      const me = await ok(career(env, BEN, '/api/career', null, ev.closes + H));
      const offer = me.deals.sponsorOffers.find((y) => y.key === ev.by);
      assert.ok(offer && offer.sponsorDay, 'the sponsor day\'s sponsor offers');
      await ok(career(env, BEN, '/api/career/sign', { kind: 'sponsor', key: ev.by }, ev.closes + H));
    }
  }
  // no points: the championship's standings and calendar have its five rallies only
  const o = await ok(career(env, ANN, '/api/career', null, s.starts + 10 * WEEK));
  assert.equal(o.calendar.length, 5);
  assert.ok(o.standings.every((r) => r.points === 0));
  assert.equal(o.sides.length, 4);
});

test('the weekend friendly: two live sessions a championship, its career drivers in one of them, in their career car', async () => {
  const { env, db } = setup();
  Object.assign(env, { LIVE_FROM: '2026-11-18', LIVE_PUBLIC: '1' });
  rookies(db, ANN, BEN);
  const s = seasonAt(NOW);
  for (const who of [ANN, BEN]) {
    await ok(career(env, who, '/api/career/start', { side: 'modern' }));
    await ok(career(env, who, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  }
  const leagues = await careerLeagues(env, NOW);
  const x = sideCalendar(s).find((y) => y.kind === 'friendly');
  for (let k = 0; k < 3; k++) await makeSides(env, s, x.opens - 7 * DAY, leagues);
  const rows = db.prepare('SELECT * FROM custom_events ORDER BY id').all();
  assert.equal(rows.length, 2 * CHAMPS.length);
  const mine = rows.filter((r) => r.league_id === leagues.get('rookie-m'));
  assert.deepEqual(mine.map((r) => JSON.parse(r.spec).career.slot), ['sat', 'sun']);
  assert.ok(mine.every((r) => r.public === 0 && r.season_id === null && r.owner === 'acr-daily'));
  const [sat, sun] = mine;
  const signup = async (who, r, car) => {
    const url = new URL(`https://acrdaily.com/api/liverallies/cu${r.id}/${r.starts}/signup`);
    const req = new Request(url, { method: 'POST', body: JSON.stringify({ car }), headers: { 'Content-Type': 'application/json', ...UA } });
    const res = await liveApi(req, env, url.pathname, { steam_id: who, name: NAMES[who] }, x.opens + H);
    return { status: res.status, body: await res.json() };
  };
  assert.equal((await signup(ANN, sat, 'Peugeot 208 Rally4')).status, 200);
  const twice = await signup(ANN, sun, 'Peugeot 208 Rally4');
  assert.equal(twice.status, 403);
  assert.match(twice.body.error, /one a weekend/);
  rookies(db, DRIVERS[3]);
  await ok(career(env, DRIVERS[3], '/api/career/start', { side: 'modern' }));
  assert.match((await signup(DRIVERS[3], sun, 'Peugeot 208 Rally4')).body.error, /buy or rent a car/, 'a career car first');
  assert.equal((await signup(DRIVERS[5], sun, 'Peugeot 208 Rally4')).status, 403, 'not a career driver of it');
  assert.equal((await signup(BEN, sun, 'Peugeot 208 Rally4')).status, 200);
  // the overview: its two sessions, mine marked
  const o = await ok(career(env, ANN, '/api/career', null, x.opens + H));
  const card = o.sides.find((y) => y.kind === 'friendly');
  assert.deepEqual(card.slots.map((y) => [y.key, y.registered, y.signups]), [['sat', true, 1], ['sun', false, 1]]);
  assert.equal(card.slots[0].series, `cu${sat.id}`);
  // Saturday's session starts: its rally a career side event, in the championship with no season
  const s0 = customSeries(sat);
  const evId = await publish(env, s0, sat.starts, sat.starts + 1000, seeded('t'));
  assert.ok(evId);
  const round = db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(evId);
  assert.deepEqual([round.kind, round.side, round.champ, round.no], ['side', 'friendly', 'rookie-m', x.week]);
  assert.equal(db.prepare('SELECT season_id FROM league_events WHERE id = ?').get(evId).season_id, null);
});
