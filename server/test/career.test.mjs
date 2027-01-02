// CAREER (src/careerdata.js, src/careerhooks.js, src/career.js through src/leaguesapi.js) on a real SQLite (schema.sql,
// node:sqlite): the year and the ladder, a season's five rallies made (one route, each tier its first 8 to 20 stages),
// a career started (no licence needed), a car bought, a rally driven (the
// damage kept, the Service Park by the minute, the settlement's prize), the refusals, the season's end (the pyramid:
// promotion, relegation, empty seats); ROAD TO PRO's 13-week seasons, the one-day Finale, the best 4 of 5, the groups,
// the sponsor with its target and rival (src/careersponsor.js), no money below zero, the press and the calendar feed.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { careerApi, careerLeagues, careerTick, dealSeasonGroups, drawRally, endSeason, makeSeason, settleRound, teamCareer, vacancyStmts } from '../src/career.js';
import { rentPrice, carsOfChamp, placesOf, CAREER, CHAMPS, champMoved, dealGroups, dealSeason, ECON, estimateOf, expectedPlace, finaleSlots, FINALE_POINTS, GROUPS, groupsFor,
  guidePrice, houseLots, inOffSeason, offerPay, offSeasonOf, pairRivals, patchUp, PRICES, promotionOf, purseOf, rallyAt, rallyWindow,
  recoveryOf, repairQuote, routeLoops, routeSlots, runOf, seasonAt, seasonByIndex, serviceRate, slotsOf, sponsorOffers, targetOf,
  TIERS, weekIndex, careerWeather, seeded, ROTATIONS, OFF_WEEKS, sideCalendar, sideName, sidePay, SIDES, sideStageCount, SURFACES, TWISTS, SPONSORS, PYRAMID, shareOf, START_MONEY } from '../src/careerdata.js';
import { CARS } from '../src/cars.js';
import { contextsOf, QUESTIONS, readAnswers, roundQuestions } from '../src/careerpress.js';
import { calendarEvents, careerCalendar, icsOf } from '../src/careercal.js';
import { makeSides } from '../src/careersides.js';
import { customSeries, liveApi, publish } from '../src/liverallies.js';
import { catalog, describeSeason } from '../src/leagues.js';
import { routesRows } from '../src/leaguesapi.js';
import { LICENCES, medalTimes, testId } from '../src/licences.js';
import { MENU_NAMES } from '../src/stages.js';
import { APP, fromSs1, ssStages } from './career-skip.mjs';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, DAY = 24 * H, WEEK = 7 * DAY;
const EPOCH = CAREER.epoch;
const OPENS = CAREER.opens;
const NOW = EPOCH + DAY + 12 * H;                      // Wed 6 Jan 2027, 12:00: Winter 2027, week 1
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
const UA = { 'User-Agent': APP };
async function career(env, who, path, body = null, now = NOW) {
  const url = new URL(`https://acrdaily.com${path}`);
  const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', ...UA } } : { headers: UA });
  const res = await careerApi(req, env, url.pathname, url, who ? { steam_id: who, name: NAMES[who] } : null, true, now, {
    json: (o, status = 200) => Response.json(o, { status }), err: (e, status = 400) => Response.json({ error: e }, { status }) });
  return { status: res.status, body: await res.json() };
}
/** An event's calls by SS number, the shakedown before SS1 skipped (career-skip.mjs). */
const league = (env, who, path, body = null, now = NOW) => fromSs1(env, (p, b) => rawLeague(env, who, p, b, now))(path, body);
async function rawLeague(env, who, path, body = null, now = NOW) {
  const url = new URL(`https://acrdaily.com${path}`);
  const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', ...UA } } : { headers: UA });
  const res = await leaguesApi(req, env, url.pathname, url, who ? { steam_id: who, name: NAMES[who] } : null, true, now);
  return { status: res.status, body: await res.json() };
}
const ok = async (p) => { const r = await p; assert.ok(r.status < 300, JSON.stringify(r.body)); return r.body; };
const money = (db, s) => db.prepare('SELECT COALESCE(SUM(amount), 0) AS m FROM career_ledger WHERE steam_id = ?').get(s).m;
const rawRound = (db, champ, no) => db.prepare(`SELECT r.*, e.stages, e.opens, e.closes, e.name, e.hide, e.rules FROM career_rounds r
  JOIN league_events e ON e.id = r.event_id WHERE r.champ = ? AND r.no = ?`).get(champ, no);
/** A round, its stages from SS1. */
const roundOf = (db, champ, no) => { const r = rawRound(db, champ, no); return r && { ...r, stages: ssStages(r.stages) }; };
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

test('the year: 13-week seasons from Tuesday 5 January 2027; rallies in weeks 1-2, 4-5, 7-8, 10-11, the Finale in 12, 13 off', () => {
  assert.equal(new Date(EPOCH).toISOString(), '2027-01-05T00:00:00.000Z');
  for (let i = 0; i < 8; i++) assert.equal(new Date(seasonByIndex(i).starts).getUTCDay(), 2, `season ${i} starts on a Tuesday`);
  assert.equal(new Date(seasonByIndex(1).starts).toISOString().slice(0, 10), '2027-04-06');
  assert.equal(new Date(seasonByIndex(4).starts).toISOString().slice(0, 10), '2028-01-04');
  const s = seasonAt(NOW);
  assert.equal(s.name, 'Winter 2027');
  assert.equal(s.week, 1);
  assert.equal(seasonAt(EPOCH + 91 * DAY).name, 'Spring 2027');
  assert.equal(seasonAt(EPOCH + 91 * DAY - 1).week, 13);
  assert.equal(seasonByIndex(4).name, 'Winter 2028');
  assert.equal(seasonByIndex(3).name, 'Autumn 2027');
  assert.equal(weekIndex(NOW + 7 * DAY), 1);
  assert.deepEqual([1, 2, 3, 4, 5].map((no) => (rallyWindow(s, no).opens - EPOCH) / WEEK), [0, 3, 6, 9, 11]);
  // the career opens on 1 January at 01:00 UTC (tiers, money, shops), its first rally on Tuesday the 5th (the user, 23 Dec 2026)
  assert.equal(new Date(s.opens).toISOString(), '2027-01-01T01:00:00.000Z');
  assert.equal(new Date(rallyWindow(s, 1).opens).toISOString(), '2027-01-05T00:00:00.000Z');
  assert.equal(rallyWindow(s, 1).closes, EPOCH + 2 * WEEK);
  assert.equal(rallyWindow(seasonByIndex(1), 1).opens, seasonByIndex(1).starts, 'every other season on its Tuesday');
  assert.deepEqual([s.opens - 1, s.opens, EPOCH - 1, EPOCH].map((t) => [seasonAt(t).index, weekIndex(t)]), [[-1, -1], [0, 0], [0, 0], [0, 0]]);
  assert.deepEqual([seasonAt(s.opens).week, rallyAt(seasonAt(s.opens), s.opens), rallyAt(s, EPOCH - 1), rallyAt(s, EPOCH)], [1, null, null, 1]);
  assert.deepEqual([1, 2, 3, 4, 5].map((no) => (rallyWindow(s, no).closes - rallyWindow(s, no).opens) / WEEK), [2, 2, 2, 2, 1]);
  assert.equal(rallyWindow(s, 5).closes, s.ends - WEEK, 'the Finale closes as the off-season starts');
  assert.deepEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((w) => rallyAt(s, EPOCH + w * WEEK + DAY)),
    [1, 1, null, 2, 2, null, 3, 3, null, 4, 4, 5, null]);
  // week 13: the off-season, deals for the next season (before the first season: for it)
  const off = offSeasonOf(s);
  assert.deepEqual([off.opens, off.closes], [EPOCH + 12 * WEEK, s.ends]);
  assert.ok(inOffSeason(s, off.opens + DAY) && !inOffSeason(s, off.opens - 1));
  assert.deepEqual([dealSeason(s, NOW), dealSeason(s, off.opens + DAY), dealSeason(seasonAt(EPOCH - 20 * DAY), EPOCH - 20 * DAY)], [0, 1, 0]);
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
  // the Season Finale: one day, a loop of 4 driven twice, a Service Park before each pass; Rookie the first loop
  const f = finaleSlots();
  assert.equal(f.length, 8);
  assert.ok(f.every((x) => x.day === 1));
  assert.deepEqual(f.filter((x) => x.service).map((x) => f.indexOf(x) + 1), [1, 5]);
  assert.deepEqual(TIERS.map((t) => t.finaleStages), [4, 6, 8, 8, 8]);
  // every finisher of a full group scores, each place more than the next; the Finale's x1.5
  assert.equal(CAREER.points.table.length, GROUPS.max);
  assert.deepEqual(CAREER.points.table.slice(0, 12), [60, 50, 43, 38, 34, 31, 28, 26, 24, 22, 20, 19]);
  assert.equal(CAREER.points.table.at(-1), 1);
  for (const t of [CAREER.points.table, FINALE_POINTS.table]) assert.ok(t.every((x, i) => x > 0 && (!i || x < t[i - 1])), t.join('-'));
  assert.deepEqual(FINALE_POINTS.table.slice(0, 10), [90, 75, 65, 57, 51, 47, 42, 39, 36, 33], 'the Finale\'s points x1.5');
  assert.match(describeSeason({ points: CAREER.points, power: CAREER.power }), /22 points for P1–P10, then 20 for P11 and one less a place to 1 for P30/);
  // no snow outside Winter but in Sweden
  const rand = seeded(5);
  for (let i = 0; i < 200; i++) assert.ok(!/Snow|Blizzard/.test(careerWeather('Monte Carlo', 2, rand)));
});

test('the money\'s numbers: purse, prizes, repairs (Rookie\'s at half price, a little more a tier), the free patch-up, sale', () => {
  assert.equal(purseOf('rookie', 15), 15000);
  assert.equal(purseOf('rookie', 2), Math.round(15000 * 0.48), 'a small field: less');
  assert.equal(purseOf('club', 15, true), 60000, 'the Finale: double');
  assert.equal(ECON.split.length, 15, 'half a full group is paid');
  assert.equal(ECON.split.reduce((a, x) => a + x, 0), 100);
  assert.deepEqual(TIERS.map((t) => serviceRate(t.id)), [25, 55, 120, 260, 560]);
  assert.deepEqual(['rookie', 'club'].map(recoveryOf), [250, 550]);
  const q = repairQuote({ Engine: 50, GearBox: 90, Radiator: 100 }, null, 'rookie');
  assert.deepEqual(q.lines.map((l) => [l.part, l.cost]), [['Engine', 600], ['GearBox', 80]]);
  assert.equal(q.total, 680);
  assert.equal(repairQuote({ Engine: 50 }, null, 'club').total, 1320);
  // the free patch-up: only the parts under 40 %, only when they can't be paid for
  assert.deepEqual(patchUp({ Engine: 5, GearBox: 70 }, 100, 'rookie'), { Engine: 40, GearBox: 70 });
  assert.equal(patchUp({ Engine: 5 }, 1140, 'rookie'), null, 'the money for it is there: the driver\'s own choice');
  assert.equal(patchUp({ Engine: 45 }, 0, 'rookie'), null, 'fit to start as it is');
  // the market: off the dealer's lot 8 % down, 2.5 % a rally, less the garage bill to put it back; a story adds
  const p = PRICES.Peugeot208Rally4;
  assert.equal(guidePrice({ car: 'Peugeot208Rally4', condition: {}, rounds: 0 }), Math.round(p * 0.92 / 100) * 100);
  assert.equal(guidePrice({ car: 'Peugeot208Rally4', condition: { Engine: 20 }, rounds: 4 }), Math.round((p * 0.82 - 80 * 3 * 4) / 100) * 100);
  const wreck = { Engine: 0, GearBox: 0, Radiator: 0 };          // (a bill of 2,400 at Rookie's half price)
  assert.equal(guidePrice({ car: 'Peugeot208Rally4', condition: wreck, rounds: 40 }), p * 0.4 - 2400, 'old: 40 % of new at least');
  assert.equal(guidePrice({ car: 'FiatX', condition: wreck, rounds: 40 }), 0);
  assert.equal(guidePrice({ car: 'Fiat124Abarth', condition: { Engine: 0, GearBox: 0, Radiator: 0 }, rounds: 40 }), Math.round((34000 * 0.4 - 5280) / 100) * 100, 'a wreck: what is left after its bill, its parts at least');
  assert.ok(guidePrice({ car: 'Peugeot208Rally4', rounds: 4 }, { wins: 2, podiums: 3 }) > guidePrice({ car: 'Peugeot208Rally4', rounds: 4 }));
  assert.ok(guidePrice({ car: 'Peugeot208Rally4', rounds: 4, origin: 'works' }) > guidePrice({ car: 'Peugeot208Rally4', rounds: 4 }), 'ex-works');
  assert.deepEqual(estimateOf(20000), { lo: 17000, hi: 22000, start: 8500 });
  assert.deepEqual([runOf('Peugeot208Rally4'), runOf('Peugeot306IIMaxiKitCar'), runOf('CitroenXsaraWRC')], [1000, 300, 20]);
  // (the cars a championship races, together: more than its drivers; every historic car has a run of its own)
  for (const c of CHAMPS) {
    assert.ok(carsOfChamp(c.key).reduce((s, x) => s + runOf(x.id), 0) > Math.min(placesOf(c.tier), 700), c.key);
  }
  assert.deepEqual(['LanciaFulviaHF', 'AlpineA110', 'LanciaStratosHF', 'LanciaDeltaS4', 'LanciaDeltaS4Evo2'].map(runOf), [200, 100, 50, 30, 15]);
  // the house's lots of a week: the same if drawn again, some wrecks
  assert.deepEqual(houseLots(3, 'club'), houseLots(3, 'club'));
  assert.equal(houseLots(3, 'club').length, 3);
  assert.ok(houseLots(3, 'club').every((l) => ['barn', 'writeoff', 'works', 'privateer'].includes(l.persona)), 'each lot its story');
});

test('the sponsor: three offers, the target from the driver\'s pace, rivals paired by rating', () => {
  const o = sponsorOffers(ANN, 0, 'rookie');
  assert.deepEqual(o.map((x) => x.offer), ['safe', 'fair', 'bold']);
  assert.equal(new Set(o.map((x) => x.key)).size, 3);
  assert.deepEqual(o, sponsorOffers(ANN, 0, 'rookie'), 'the same on every look');
  assert.ok(o.every((x) => SPONSORS.find((s) => s.key === x.key).tier === 0), 'brands that look at Rookie');
  assert.deepEqual(['safe', 'fair', 'bold'].map((k) => targetOf(k, 14, 30)), [19, 14, 9]);
  assert.deepEqual(['safe', 'fair', 'bold'].map((k) => targetOf(k, 1, 30)), [6, 2, 1], 'the quickest');
  assert.deepEqual(['safe', 'fair', 'bold'].map((k) => targetOf(k, 30, 30)), [30, 30, 25], 'the slowest: never past the field');
  assert.deepEqual(['safe', 'fair', 'bold'].map((k) => targetOf(k, 2, 3)), [3, 2, 1]);
  assert.deepEqual(offerPay('bold', 'club'), { finish: 2000, target: 4000, rival: 1500 });
  // the pace: the rating's place in the group, ties shared, then the season's results with it
  assert.equal(expectedPlace([1800, 1700, 1600, 1500], 1700, [], 4), 2);
  assert.equal(expectedPlace(Array(20).fill(1500), 1500, [], 20), 11, 'nobody rated yet: the middle');
  assert.equal(expectedPlace([1800, 1700, 1600, 1500], 1500, [0.25, 0.25], 20), 10, 'quicker than the rating said');
  assert.equal(expectedPlace([1500], 1500, [], 1), 1);
  assert.deepEqual([...pairRivals(['a', 'b', 'c', 'd', 'e'])], [['a', 'b'], ['b', 'a'], ['c', 'd'], ['d', 'c'], ['e', 'd']]);
  assert.deepEqual([...pairRivals(['a'])], []);
});

test('promotion and relegation: the pyramid', () => {
  // the pyramid: every group of 30's top 5 up and bottom 10 down (World none up); everyone in a group is in its standings
  const thirty = [...Array(30).keys()].map((i) => ({ steamId: sid(500 + i), rank: i + 1, rounds: i === 29 ? 1 : 5 }));
  const ids = (a, b) => thirty.slice(a, b).map((r) => r.steamId);
  let p = promotionOf(thirty, 'club', 5, 10);
  assert.deepEqual([p.classified.length, p.up, p.down], [30, ids(0, 5), ids(20, 30)]);
  p = promotionOf(thirty, 'world');
  assert.deepEqual([p.up, p.down], [[], ids(20, 30)], 'World: none up, 10 down');
  assert.deepEqual(promotionOf(thirty, 'rookie', 5, 5).down, [], 'none down from Rookie');
  assert.deepEqual(promotionOf(thirty.slice(0, 6), 'club', 5, 5).down, [ids(5, 6)[0]], 'a small group: the rest after the 5 up');
  assert.equal(promotionOf(thirty.map((r) => ({ ...r, rounds: 0 })), 'club').classified.length, 30, 'no rally driven: still in the standings');
  assert.deepEqual([shareOf(40, 8), shareOf(10, 2), shareOf(20, 3), shareOf(10, 1)], [[5, 5, 5, 5, 5, 5, 5, 5], [5, 5], [7, 7, 6], [10]]);
  assert.deepEqual(TIERS.map((t) => groupsFor(400, t.id)), [1, 8, 4, 2, 1], 'Rookie one big group; the rest their own');
  assert.equal(groupsFor(2200, 'rookie'), 1);
  assert.deepEqual(['continental', 'national', 'club'].map((t) => [PYRAMID[t].up / PYRAMID[t].groups, PYRAMID[t].down / PYRAMID[t].groups]),
    [[5, 10], [5, 10], [5, 10]], 'every group: top 5 up, bottom 10 down');
  assert.deepEqual(TIERS.map((t) => groupsFor(20, t.id)), [1, 1, 1, 1, 1], 'groups of 30: one while it is small');
  // (every group of a full pyramid stays at 30: what leaves it, up and down, comes back from above and below)
  const g = (t) => PYRAMID[t].groups;
  for (const [t, above, below] of [['continental', 'world', 'national'], ['national', 'continental', 'club'], ['club', 'national', 'rookie']]) {
    const out = PYRAMID[t].up / g(t) + PYRAMID[t].down / g(t), back = PYRAMID[above].down / g(t) + PYRAMID[below].up / g(t);
    assert.equal(out, back, t);
  }
  assert.equal(champMoved('club-m', 1), 'national-m');
  assert.equal(champMoved('rookie-m', -1), null);
});

test('ROAD TO PRO\'s rules: groups dealt evenly, interviews, the calendar', () => {
  // groups: 30 at most, dealt back and forth by rating so each is as strong as the others
  assert.deepEqual([1, 30, 31, 60, 61, 70].map((n) => groupsFor(n, 'club')), [1, 1, 2, 2, 3, 3]);
  const g = dealGroups(['a', 'b', 'c', 'd', 'e', 'f', 'g'], 3);
  assert.deepEqual(['a', 'b', 'c', 'd', 'e', 'f', 'g'].map((x) => g.get(x)), [1, 2, 3, 3, 2, 1, 1]);
  const sizes = [...dealGroups([...Array(70).keys()].map(String), 3).values()].reduce((m, k) => ({ ...m, [k]: (m[k] || 0) + 1 }), {});
  assert.deepEqual(sizes, { 1: 23, 2: 23, 3: 24 });
  // the press: questions picked for how it went, the same on every look
  assert.deepEqual(contextsOf({ finished: true, pos: 1 }), ['win']);
  assert.deepEqual(contextsOf({ finished: false }, { finale: true }), ['dnf', 'finale']);
  assert.deepEqual(contextsOf({ finished: true, pos: 6, finishers: 20, rivalBeaten: true }, { rival: 'Ben' }), ['points', 'rivalBeat']);
  const qs = roundQuestions('x', ['win', 'rivalBeat'], { rally: 'Wales', rival: 'Ben', rivalSid: BEN });
  assert.equal(qs.length, 3);
  assert.deepEqual(qs, roundQuestions('x', ['win', 'rivalBeat'], { rally: 'Wales', rival: 'Ben', rivalSid: BEN }));
  assert.ok(QUESTIONS[qs[0].id].when.includes('win') && QUESTIONS[qs[1].id].when.includes('rivalBeat'));
  const a = readAnswers(qs, [0, 0, -1]);
  assert.deepEqual(a.calls.map((c) => c.sid), [BEN], 'the rival called out');
  assert.equal(a.quotes.length, 2);
  assert.deepEqual(contextsOf({ finished: false, rivalBeaten: null }, { rival: 'Ben' }), ['dnf'], 'a draw: no word of the rival');
  // the calendar: the season's five rallies, its side events (Weekend Warriors among them), the off-season
  const ev = calendarEvents(0, 'rookie-m');
  assert.equal(ev.filter((x) => x.uid.startsWith('rally-0-')).length, 5);
  assert.equal(ev.filter((x) => x.uid.startsWith('rally-1-')).length, 5, 'and the next season\'s');
  assert.match(ev.find((x) => x.uid === 'rally-0-5').about, /4 stages for the Rookie tier/);
  assert.ok(ev.some((x) => /^side-0-\d+-weekend$/.test(x.uid)) && ev.some((x) => x.uid === 'off-0') && !ev.some((x) => /pitch/.test(x.uid)));
  const ics = icsOf(ev, 'ACR Daily · Road to Pro', NOW);
  assert.match(ics, /^BEGIN:VCALENDAR\r\n/);
  assert.match(ics, /DTSTART;VALUE=DATE:20270105/);                           // (open two weeks: all-day, issue #170)
  assert.match(ics.replace(/\r\n /g, ''), /Opens: Tue\\, 5 Jan 2027\\, 00:00/);
  assert.match(ics, /TRIGGER;VALUE=DATE-TIME:/);
  assert.ok(ics.split('\r\n').every((l) => new TextEncoder().encode(l).length <= 75), 'lines folded at 75 octets');
});

test('a season\'s rallies: five championships, five rallies, one route (each tier its first stages), hidden, the Finale last', async () => {
  const { env, db } = setup();
  const made = await makeSeason(env, seasonAt(NOW), NOW);
  assert.equal(made, 25);
  assert.equal(await makeSeason(env, seasonAt(NOW), NOW + H), 0, 'once');
  const leagues = db.prepare('SELECT * FROM leagues WHERE career IS NOT NULL').all();
  assert.equal(leagues.length, 5);
  assert.ok(leagues.every((l) => l.official === 1 && l.unlisted === 1 && l.public === 0 && l.owner === 'acr-daily'));
  const s = seasonAt(NOW);
  // the Season Finale: one day, a loop driven twice, each tier about half its stages, its week only
  const fin = JSON.parse(roundOf(db, 'world-m', 5).stages);
  assert.equal(fin.length, 8);
  assert.ok(fin.every((x) => x.day === 1));
  assert.deepEqual(fin.slice(4).map((x) => x.track), fin.slice(0, 4).map((x) => x.track));
  for (const t of TIERS) assert.deepEqual(JSON.parse(roundOf(db, `${t.id}-m`, 5).stages), fin.slice(0, t.finaleStages));
  assert.equal(roundOf(db, 'rookie-m', 5).closes - roundOf(db, 'rookie-m', 5).opens, WEEK);
  for (let no = 1; no <= 4; no++) {
    const route = JSON.parse(roundOf(db, 'world-m', no).stages);
    assert.equal(route.length, 20);
    assert.deepEqual([1, 2, 3].map((d) => route.filter((x) => x.day === d).length), [8, 8, 4]);
    // each day a loop driven twice: the afternoon's stages the morning's, in order
    assert.deepEqual(route.slice(4, 8).map((x) => x.track), route.slice(0, 4).map((x) => x.track), `rally ${no}: day 1's loop twice`);
    assert.deepEqual(route.slice(18, 20).map((x) => x.track), route.slice(16, 18).map((x) => x.track));
    for (const t of TIERS) {
      const [m] = CHAMPS.filter((c) => c.tier === t.id).map((c) => c.key);
      const a = roundOf(db, m, no);
      const plain = (l) => l.map(({ leg, ...x }) => x), mine = JSON.parse(a.stages);
      assert.deepEqual(plain(mine), plain(route.slice(0, t.stages)), `${t.id} rally ${no}: the route's first ${t.stages}`);
      // (the app sets up 16 stages in one go: a longer route's last day is a rally of its own in the game)
      const own = mine.findIndex((x, i) => i && x.leg);               // (SS1, after the shakedown, always is one)
      assert.equal(own, t.stages > 16 ? 16 : -1, `${t.id} rally ${no}`);
      if (own > 0) assert.deepEqual([mine[own].day, mine[own].service, mine[own - 1].day], [3, true, 2]);
      assert.equal(a.opens, rallyWindow(s, no).opens);
      assert.equal(a.closes, rallyWindow(s, no).closes);
      assert.deepEqual(JSON.parse(a.hide), { weather: true, times: false, stages: true, until: a.opens - 24 * 3600000 });   // (shown a day before)
    }
  }
  assert.match(roundOf(db, 'rookie-m', 5).name, /^Season Finale · Greece$/);
  assert.match(roundOf(db, 'rookie-m', 1).name, /^Rally 1 · Monte Carlo$/);
  const winter = db.prepare(`SELECT e.rally FROM league_events e JOIN career_rounds r ON r.event_id = e.id WHERE r.champ = 'rookie-m' ORDER BY r.no`).all();
  assert.deepEqual(winter.map((r) => r.rally), ROTATIONS[0]);
  assert.deepEqual(JSON.parse(roundOf(db, 'rookie-m', 1).rules).damage, true);
  // Hardcore Mode, manual respawn on, in every championship's rallies
  for (const e of db.prepare(`SELECT e.rules FROM league_events e JOIN career_rounds r ON r.event_id = e.id`).all()) {
    const r = JSON.parse(e.rules);
    assert.ok(r.hardcore === true && r.respawn === true && r.damage === true && r.damageIntensity === 'realistic', e.rules);
  }
  // Monte Carlo (14 ways through its roads): ten different stages, each in one loop (driven twice); Wales (8 ways, 6
  // that don't overlap one way): a few in a second loop
  const cat = catalog(await routesRows(env));
  for (const [no, rally] of ROTATIONS[0].slice(0, 4).entries()) {
    const d = drawRally(cat, s, no + 1);
    assert.equal(d.rally, rally);
    const n = new Set(d.stages.map((x) => x.track)).size;
    const runs = (x) => d.stages.filter((y) => y.track === x.track).length;
    if (rally === 'Monte Carlo') { assert.equal(n, 10); assert.ok(d.stages.every((x) => runs(x) === 2)); }
    if (rally === 'Wales') assert.equal(n, 6, 'Wales: six');
    assert.ok(d.stages.every((x) => runs(x) <= 4), `${rally}: in two loops at most`);
  }
});

test('a career: started (no licence needed), a car bought, a rally driven (money, damage, service), settled', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  // no licence needed (the user, 14 Dec 2026)
  const o = await ok(career(env, ANN, '/api/career/start', {}));
  assert.equal(o.me.champ, 'rookie-m');
  assert.equal(o.me.money, CAREER.startMoney);
  assert.equal(o.round.no, 1);
  assert.equal(o.round.stages, 8);
  assert.equal(o.season.rally, 1);
  assert.equal(o.season.rallies.length, 5);
  assert.equal((await ok(career(env, ANN, '/api/career/start', {}))).me.money, CAREER.startMoney, 'pressed again: nothing more');
  const ev = roundOf(db, 'rookie-m', 1);
  // no car: no start
  let r = await league(env, ANN, `/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW });
  assert.equal(r.body.status, 'dnf');
  assert.equal(r.body.budget, true);
  assert.match(r.body.reason, /you need a car/);
  // the dealer: a 208, active at once
  let me = await ok(career(env, ANN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  assert.equal(me.me.money, CAREER.startMoney - PRICES.Peugeot208Rally4);
  assert.equal(me.cars.length, 1);
  assert.ok(me.cars[0].active && me.cars[0].fits);
  // the sponsor: three offers, the Safe one signed, once a season
  assert.deepEqual(me.sponsor.offers.map((x) => x.offer), ['safe', 'fair', 'bold']);
  assert.equal(me.sponsor.signed, null);
  assert.equal((await career(env, ANN, '/api/career/sign', { key: 'granite' })).status, 404, 'not one of hers');
  me = await ok(career(env, ANN, '/api/career/sign', { key: me.sponsor.offers[0].key }));
  assert.equal(me.sponsor.signed.offer, 'safe');
  assert.equal(me.sponsor.goal.target, 3);
  assert.equal((await career(env, ANN, '/api/career/sign', { key: me.sponsor.signed.key })).status, 409, 'once');
  // the app's view of the round: the money to spend, a minute of service
  const evs = (await ok(league(env, ANN, '/api/me/events'))).events;
  const mine = evs.find((e) => e.id === ev.event_id);
  assert.equal(mine.budget.kind, 'career');
  assert.equal(mine.budget.fee, 0, 'the entry is the sponsor\'s');
  assert.equal(mine.budget.perMin, 25);
  assert.equal(mine.budget.canEnter, true);
  assert.equal(mine.career.carId, 'Peugeot208Rally4');
  // another car: refused
  r = await league(env, ANN, `/api/events/${ev.event_id}/start`, { car: 'Mini Cooper S 1275', at: NOW });
  assert.notEqual(r.body.started, true);
  // driven: nothing paid to start, the engine hurt at SS1's finish, 6 minutes of service after it
  await ok(league(env, ANN, `/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW }));
  assert.equal(money(db, ANN), CAREER.startMoney - PRICES.Peugeot208Rally4);
  await ok(league(env, ANN, `/api/events/${ev.event_id}/stage`, { no: 0, timeMs: 300000, penaltyMs: 0, damage: { Engine: 62.5, Radiator: 80 } }));
  let car = db.prepare('SELECT * FROM career_cars WHERE steam_id = ?').get(ANN);
  assert.deepEqual(JSON.parse(car.condition), { Engine: 62.5, Radiator: 80 });
  assert.equal(car.km, 6);
  assert.equal(car.rounds, 1);
  const rep = await ok(league(env, ANN, `/api/events/${ev.event_id}/repairs`, { no: 0, seconds: 360 }));
  assert.equal(rep.charged, 150);
  assert.equal(rep.budget.kind, 'career');
  assert.equal(money(db, ANN), CAREER.startMoney - PRICES.Peugeot208Rally4 - 150);
  const again = await ok(league(env, ANN, `/api/events/${ev.event_id}/repairs`, { no: 0, seconds: 360 }));
  assert.equal(money(db, ANN), CAREER.startMoney - PRICES.Peugeot208Rally4 - 150, 'once per service');
  assert.equal(again.charged, 150);
  for (let k = 1; k < 8; k++) {
    await ok(league(env, ANN, `/api/events/${ev.event_id}/begin`, { no: k, at: NOW + k }));
    await ok(league(env, ANN, `/api/events/${ev.event_id}/stage`, { no: k, timeMs: 300000, penaltyMs: 0, damage: { Engine: 60 } }));
  }
  car = db.prepare('SELECT * FROM career_cars WHERE steam_id = ?').get(ANN);
  assert.deepEqual(JSON.parse(car.condition), { Engine: 60 }, 'the radiator mended at the park');
  // Ben drives it too and retires
  rookies(db, BEN);
  await ok(career(env, BEN, '/api/career/start', {}));
  await ok(career(env, BEN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  const before = money(db, BEN);
  await drive(env, BEN, ev, 'Peugeot 208 Rally4', { dnfAfter: 1, damage: { Engine: 0 } });
  assert.equal(money(db, BEN), before - 250, 'the truck, at Rookie\'s half price');
  assert.match((await ok(career(env, BEN, '/api/career'))).news.map((n) => n.text).join('|'), /You picked no sponsor, so .* signed you \(Fair\)/);
  // the round closes: settled by the cron
  const after = ev.closes + H;
  const t = await careerTick(env, after);
  assert.equal(t.settled >= 2, true);
  const res = db.prepare('SELECT * FROM career_results WHERE event_id = ? ORDER BY steam_id').all(ev.event_id);
  assert.equal(res[0].pos, 1);
  assert.equal(res[0].finished, 1);
  assert.equal(res[1].finished, 0);
  const purse = purseOf('rookie', 1);
  assert.equal(res[0].earned, ECON.finish + Math.round(purse * 0.2) + 500 + 750, 'the finish, P1\'s prize, the target, the rival (Ben: out)');
  assert.equal(res[1].earned, 0, 'retired: nothing');
  const facts = JSON.parse(res[0].facts);
  assert.deepEqual([facts.target, facts.targetMet, facts.rivalBeaten], [3, true, true]);
  assert.equal(money(db, ANN), CAREER.startMoney - PRICES.Peugeot208Rally4 - 150 + res[0].earned);
  me = await ok(career(env, ANN, '/api/career', null, after));
  assert.match(me.news[0].text, /Rally 1 · Monte Carlo: P1 of 1\. Target P3: met; Driver 2.* beaten/);
  assert.equal(me.calendar[0].me.pos, 1);
  assert.equal(me.standings[0].me, true);
  assert.deepEqual([me.sponsor.goal.rival.name, me.sponsor.goal.rival.score], ['Driver 2', { me: 1, them: 0 }], 'Ben, who joined after her: her rival');
  // the garage: a part picked, then the rest
  const q = me.cars[0].repair.total;
  me = await ok(career(env, ANN, '/api/career/car/repair', { id: car.id }, after));
  assert.deepEqual(me.cars[0].condition, {});
  assert.equal(me.money.ledger[0].amount, -q);
  assert.equal(q, 40 * 3 * 4);
  // the press after the rally (and the media day from the start): a win's questions; answered, the
  // quotes public; Ben, called out, is told
  const press = me.press.open.find((p) => p.kind === 'round');
  assert.ok(press, JSON.stringify(me.press));
  assert.equal(press.title, 'After Rally 1 · Monte Carlo');
  assert.equal(press.questions.length, 3);
  assert.ok(db.prepare("SELECT 1 FROM career_press WHERE steam_id = ? AND kind = 'media'").get(ANN), 'the media day, made as the career started');
  const pick = press.questions.map((x) => { const i = x.answers.findIndex((a) => a.rival); return i >= 0 ? i : 0; });
  me = await ok(career(env, ANN, '/api/career/press', { id: press.id, answers: pick }, after));
  assert.ok(!me.press.open.some((p) => p.id === press.id));
  assert.ok(me.press.quotes.length >= 2);
  assert.equal((await career(env, ANN, '/api/career/press', { id: press.id, answers: pick }, after)).status, 409, 'once');
  const quotes = await ok(career(env, null, `/api/career/quotes?sid=${ANN}`, null, after));
  assert.ok(quotes.quotes.length >= 2 && quotes.quotes[0].name === 'Driver 1');
  if (pick.some((i, k) => press.questions[k].answers[i].rival)) {
    assert.match((await ok(career(env, BEN, '/api/career', null, after))).news[0].text, /Driver 1 called you out/);
  }
});

/** D1's free plan: 50 queries a request at most (test/faked1.mjs). */
async function within50(count, p) {
  const q = count.queries;
  const r = await p;
  assert.ok(count.queries - q < 50, `${count.queries - q} D1 queries`);
  return r;
}

test('target and rival: paired as the season starts, kept once seen, paid when met; a rival who stays away is beaten by finishing', async () => {
  const { env, db, count } = setup();
  const [, , CAL, DAN] = DRIVERS;
  const four = [ANN, BEN, CAL, DAN];
  rookies(db, ...four);
  for (const s of four) {
    await ok(career(env, s, '/api/career/start', {}, OPENS - 3 * DAY));
    // (a career started before the first season has only what it earned until the seeding pays its savings: these the
    // licences' money and a preseason's, stood in for here by the savings)
    db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, ref, created) VALUES (?, 0, 'start', ?, 'start', ?)").run(s, CAREER.startMoney, OPENS - 3 * DAY);
    await ok(career(env, s, '/api/career/car/buy', { car: 'Peugeot208Rally4' }, OPENS - 3 * DAY));
  }
  // (the opening seeds the rated into the higher tiers, the next test's: this season's groups are dealt as a later one's,
  // so the four stay in Rookie)
  for (const [i, s] of four.entries()) db.prepare('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, ?, 1, 0, 0)').run(s, 1900 - i * 100);
  // before the season: the offers are for it
  let o = await ok(career(env, BEN, '/api/career', null, OPENS - 3 * DAY));
  assert.equal(o.sponsor.season, 'Winter 2027');
  await ok(career(env, BEN, '/api/career/sign', { key: o.sponsor.offers[2].key }, OPENS - 3 * DAY));
  await dealSeasonGroups(env, seasonAt(EPOCH + 91 * DAY), EPOCH + H);
  db.prepare('UPDATE career_drivers SET rival_season = 0').run();
  db.prepare("INSERT INTO career_marks (key, at) VALUES ('groups:0', 0)").run();
  await makeSeason(env, seasonAt(NOW), NOW);
  const rivalOf = (s) => db.prepare('SELECT rival FROM career_drivers WHERE steam_id = ?').get(s).rival;
  assert.deepEqual(four.map(rivalOf), [BEN, ANN, DAN, CAL], 'neighbours by rating, each the other\'s');
  // Ben: Bold, P2 by his rating of 4: P1 or better; Ann his rival. Never harder once seen, whatever the ratings do
  o = await within50(count, ok(career(env, BEN, '/api/career')));
  assert.deepEqual((({ target, expected, field }) => ({ target, expected, field }))(o.sponsor.goal), { target: 1, expected: 2, field: 4 });
  assert.deepEqual(o.sponsor.goal.rival, { steamId: ANN, name: 'Driver 1', score: { me: 0, them: 0 }, started: false, status: null });
  db.prepare('UPDATE ratings SET rating = 900 WHERE steam_id = ?').run(BEN);
  assert.equal((await ok(career(env, BEN, '/api/career'))).sponsor.goal.target, 1);
  db.prepare('UPDATE ratings SET rating = 1800 WHERE steam_id = ?').run(BEN);
  // rally 1: Ben wins from Ann and Cal; Dan, Cal's rival, stays at home
  const ev = roundOf(db, 'rookie-m', 1);
  await drive(env, ANN, ev, 'Peugeot 208 Rally4', { timeMs: 301000 });
  await within50(count, league(env, BEN, `/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW }));
  await ok(league(env, BEN, `/api/events/${ev.event_id}/stage`, { no: 0, timeMs: 300000, penaltyMs: 0 }));
  o = await ok(career(env, BEN, '/api/career'));
  assert.deepEqual(o.sponsor.goal.gap, { stages: 1, ms: -1000 }, 'a second up on the rival after SS1');
  assert.equal(o.sponsor.goal.rival.started, true);
  for (let k = 1; k < 8; k++) {
    await ok(league(env, BEN, `/api/events/${ev.event_id}/begin`, { no: k, at: NOW + k }));
    await ok(league(env, BEN, `/api/events/${ev.event_id}/stage`, { no: k, timeMs: 300000, penaltyMs: 0 }));
  }
  await drive(env, CAL, ev, 'Peugeot 208 Rally4', { timeMs: 320000 });
  await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), ev.closes + H);
  const facts = (s) => JSON.parse(db.prepare('SELECT facts FROM career_results WHERE event_id = ? AND steam_id = ?').get(ev.event_id, s).facts);
  const kinds = (s) => Object.fromEntries(db.prepare("SELECT kind, amount FROM career_ledger WHERE steam_id = ? AND event_id = ? AND amount > 0").all(s, ev.event_id).map((r) => [r.kind, r.amount]));
  assert.deepEqual([facts(BEN).target, facts(BEN).targetMet, facts(BEN).rivalBeaten, !!facts(BEN).rivalAway], [1, true, true, false]);
  assert.deepEqual([kinds(BEN).finish, kinds(BEN).target, kinds(BEN).rival], [1000, 2000, 750]);
  // (Ann: no sponsor picked, the Fair one: P1 by rating, P2 asked; met; beaten by Ben)
  assert.deepEqual([facts(ANN).target, facts(ANN).targetMet, facts(ANN).rivalBeaten], [2, true, false]);
  assert.deepEqual([kinds(ANN).target, kinds(ANN).rival], [1000, undefined]);
  // (Dan, Cal's rival, never started: no one stands in, Cal finished, so beat him and is paid for it; the user, 21 Dec
  // 2026: "no stand in. if you win a rally where the other driver doesnt take part, youre lucky ansd u get money")
  assert.deepEqual([facts(CAL).rival, facts(CAL).rivalAway, facts(CAL).rivalBeaten, facts(CAL).standIn], [DAN, true, true, undefined]);
  assert.equal(kinds(CAL).rival, 750);
  assert.ok(db.prepare("SELECT 1 FROM career_news WHERE steam_id = ? AND text LIKE '%your rival didn''t drive it: beaten%'").get(CAL));
  // the score against the rival; the next rally's field: the three who came
  const e2 = roundOf(db, 'rookie-m', 2);
  o = await ok(career(env, BEN, '/api/career', null, e2.opens + H));
  assert.deepEqual(o.sponsor.goal.rival.score, { me: 1, them: 0 });
  assert.equal(o.sponsor.goal.field, 3);
  const cal = (await ok(career(env, CAL, '/api/career', null, e2.opens + H))).sponsor;
  assert.deepEqual(cal.goal.rival.score, { me: 1, them: 0 }, 'a rally the rival missed: won');
  assert.equal(cal.goal.rival.steamId, DAN, 'the same rival all season');
  // (between the rallies: the last one's goals, the rival not there and beaten)
  const between = (await ok(career(env, CAL, '/api/career', null, ev.closes + 2 * H))).sponsor.last;
  assert.deepEqual([between.rivalBeaten, between.rivalAway], [true, true]);
  // a driver joining now: a rival all the same
  rookies(db, DRIVERS[4]);
  await ok(career(env, DRIVERS[4], '/api/career/start', {}, e2.opens + H));
  o = await ok(career(env, DRIVERS[4], '/api/career', null, e2.opens + H));
  assert.equal(o.sponsor.goal.rival.name, 'Driver 4', 'the closest to 1500');
  assert.equal(rivalOf(DAN), CAL, 'and Dan keeps his');
});

test('a target seen while the group was still filling gets easier as drivers come, never harder', async () => {
  const { env, db } = setup();
  rookies(db);
  await makeSeason(env, seasonAt(NOW), NOW);
  await ok(career(env, ANN, '/api/career/start', {}));
  let o = await ok(career(env, ANN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  o = await ok(career(env, ANN, '/api/career/sign', { key: o.sponsor.offers[1].key }));
  assert.deepEqual([o.sponsor.goal.target, o.sponsor.goal.field, o.sponsor.goal.rival], [2, 1, null], 'alone in the group');
  const ev = roundOf(db, 'rookie-m', 1);
  await drive(env, ANN, ev, 'Peugeot 208 Rally4', { timeMs: 303500 });
  for (const [i, s] of DRIVERS.slice(1).entries()) {
    await ok(career(env, s, '/api/career/start', {}));
    await ok(career(env, s, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
    await drive(env, s, ev, 'Peugeot 208 Rally4', { timeMs: 301000 + i * 1000 });
  }
  // (seven of the same rating: the middle, P4; she finished P4)
  await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), ev.closes + H);
  const r = db.prepare('SELECT pos, facts FROM career_results WHERE event_id = ? AND steam_id = ?').get(ev.event_id, ANN);
  assert.deepEqual([r.pos, JSON.parse(r.facts).target, JSON.parse(r.facts).targetMet], [4, 4, true]);
  // between rallies: how the last one's goals went
  o = await ok(career(env, ANN, '/api/career', null, ev.closes + H));
  assert.deepEqual([o.sponsor.goal.target, o.sponsor.last.target, o.sponsor.last.targetMet], [null, 4, true]);
});

test('nobody goes broke: no bill below zero, a car patched up for free, the sponsor\'s loan car', async () => {
  const { env, db } = setup();
  rookies(db, ANN, BEN);
  await makeSeason(env, seasonAt(NOW), NOW);
  for (const s of [ANN, BEN]) await ok(career(env, s, '/api/career/start', {}));
  let o = await ok(career(env, ANN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  const car = o.cars[0];
  assert.equal((await career(env, ANN, '/api/career/car/loan', {})).status, 409, 'a car of her own');
  // down to €100, the engine nearly gone: patched up to 40 % as she starts, and the app told so before
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', ?, 0)").run(ANN, 100 - money(db, ANN));
  db.prepare('UPDATE career_cars SET condition = ? WHERE id = ?').run(JSON.stringify({ Engine: 5, GearBox: 60 }), car.id);
  o = await ok(career(env, ANN, '/api/career'));
  assert.equal(o.cars[0].patch, true);
  const r = await career(env, ANN, '/api/career/car/repair', { id: car.id, parts: ['Engine'] });
  assert.equal(r.status, 402);
  const ev = roundOf(db, 'rookie-m', 1);
  const mine = (await ok(league(env, ANN, '/api/me/events'))).events.find((e) => e.id === ev.event_id);
  assert.deepEqual(mine.career.condition, { Engine: 40, GearBox: 60 });
  assert.deepEqual([mine.budget.canEnter, mine.budget.minutes], [true, 4]);
  await ok(league(env, ANN, `/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW }));
  assert.deepEqual(JSON.parse(db.prepare('SELECT condition FROM career_cars WHERE id = ?').get(car.id).condition), { Engine: 40, GearBox: 60 });
  // a retirement: the truck takes what there is, never more, and isn't asked for again
  await ok(league(env, ANN, `/api/events/${ev.event_id}/dnf`, { no: 0, reason: 'crashed', damage: { Engine: 0 } }));
  assert.equal(money(db, ANN), 0);
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 600, 0)").run(ANN);
  await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), ev.closes + H);
  assert.equal(money(db, ANN), 600, 'once');
  // part by part: the gearbox only
  db.prepare('UPDATE career_cars SET condition = ? WHERE id = ?').run(JSON.stringify({ Engine: 10, GearBox: 50 }), car.id);
  o = await ok(career(env, ANN, '/api/career/car/repair', { id: car.id, parts: ['GearBox'] }, ev.closes + H));
  assert.deepEqual(o.cars[0].condition, { Engine: 10 });
  assert.equal(o.me.money, 600 - 50 * 2 * 4);
  // Ben has no car and no money for one: the sponsor's, until he buys one
  assert.equal((await ok(career(env, BEN, '/api/career'))).me.loan, null, 'the money for one is there');
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', -20000, 0)").run(BEN);
  o = await ok(career(env, BEN, '/api/career'));
  assert.equal(o.me.loan, 'Peugeot208Rally4');
  o = await ok(career(env, BEN, '/api/career/car/loan', {}));
  assert.deepEqual([o.cars[0].source, o.cars[0].active, o.me.loan], ['loan', true, null]);
  assert.equal((await career(env, BEN, '/api/career/car/sell', { id: o.cars[0].id })).status, 409);
  assert.equal((await career(env, BEN, '/api/career/auction/list', { id: o.cars[0].id })).status, 409);
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 20000, 0)").run(BEN);
  o = await ok(career(env, BEN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  assert.deepEqual(o.cars.map((c) => [c.source, c.active]), [['new', true]], 'given back');
});

test('the 208 sold out: a Rookie with the money for one gets the loan car, until one can be bought', async () => {
  const { env, db } = setup();
  await ok(career(env, ANN, '/api/career/start', {}));
  assert.equal((await ok(career(env, ANN, '/api/career'))).me.loan, null, 'plenty at the dealer');
  db.prepare(`WITH RECURSIVE k(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM k WHERE n < 1000) INSERT INTO career_cars (steam_id, car, source, paid, bought, batch, chassis, origin)
    SELECT ?, 'Peugeot208Rally4', 'new', 0, 0, 0, n, 'dealer' FROM k`).run(DRIVERS[6]);
  assert.equal((await career(env, ANN, '/api/career/car/buy', { car: 'Peugeot208Rally4' })).status, 409, 'sold out');
  assert.equal((await ok(career(env, ANN, '/api/career'))).me.loan, 'Peugeot208Rally4');
  const o = await ok(career(env, ANN, '/api/career/car/loan', {}));
  assert.deepEqual([o.cars[0].source, o.cars[0].active, o.me.loan], ['loan', true, null]);
});

test('a borrowed historic car goes back only with its repairs paid', async () => {
  const { env, db } = setup();
  await ok(career(env, ANN, '/api/career/start', {}));
  const [first, second] = sideCalendar(seasonAt(NOW), 0).map((x) => x.car);   // (the cars drawn for Rookie's off weeks)
  assert.equal((await career(env, ANN, '/api/career/car/borrow', { car: 'Peugeot208Rally4' })).status, 403, 'only an event\'s car');
  let o = await ok(career(env, ANN, '/api/career/car/borrow', { car: first }));
  // (nothing to mend on it: the next one borrowed sends it back by itself)
  o = await ok(career(env, ANN, '/api/career/car/borrow', { car: second }));
  o = await ok(career(env, ANN, '/api/career/car/borrow', { car: first }));
  assert.deepEqual(o.cars.map((c) => c.car), [first]);
  const car = o.cars[0];
  assert.equal(car.active, false, 'for the off weeks: never the car raced');
  assert.equal((await career(env, ANN, '/api/career/car/borrow', { car: first })).status, 409, 'once');
  assert.equal((await career(env, ANN, '/api/career/car/sell', { id: car.id })).status, 409);
  assert.equal(car.source, 'rent');
  db.prepare('UPDATE career_cars SET condition = ? WHERE id = ?').run(JSON.stringify({ Engine: 0 }), car.id);   // (a 1,200 bill at Rookie's price, whatever the car's own tier)
  assert.equal((await career(env, ANN, '/api/career/car/borrow', { car: second })).status, 409, 'one at a time: this one has to be mended first');
  // no money for the repairs: it stays
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', ?, 0)").run(ANN, -CAREER.startMoney + 500);
  const r = await career(env, ANN, '/api/career/car/return', { id: car.id });
  assert.equal(r.status, 402);
  assert.match(r.body.error, /its repairs are €1,200/);
  assert.equal(db.prepare('SELECT gone FROM career_cars WHERE id = ?').get(car.id).gone, null);
  // with the money: paid, and back
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 10000, 0)").run(ANN);
  const before = money(db, ANN);
  o = await ok(career(env, ANN, '/api/career/car/return', { id: car.id }));
  assert.equal(o.cars.length, 0);
  assert.equal(money(db, ANN), before - 1200);
});

/** A season of rallies for a driver at P15 of 30 (docs/career.md's numbers): what the rules leave them. */
test('a Rookie at the back of the points: a season with two retirements costs less than the savings left', () => {
  const clean = ECON.finish - 16 * serviceRate('rookie') - repairQuote({ Engine: 85, GearBox: 92 }, null, 'rookie').total;
  const crash = -16 * serviceRate('rookie') - recoveryOf('rookie') - repairQuote({ Engine: 40, GearBox: 60, Radiator: 30 }, null, 'rookie').total;
  assert.ok(clean > 0, `a clean rally: ${clean}`);
  const left = CAREER.startMoney - PRICES.Peugeot208Rally4;
  assert.ok(3 * clean + 2 * crash > -left, `${3 * clean + 2 * crash} of ${left}`);
});
test('the balance (17 Dec 2026): in every tier a P15 season with a retirement earns money, one with two about breaks even', () => {
  for (const t of TIERS) {
    const pay = offerPay('fair', t.id), tid = t.id;
    // (half the goals met; a full group's purse; the Finale half as long)
    const clean = (finale) => pay.finish + (pay.target + pay.rival) / 2 + Math.round(purseOf(tid, 25, finale) * ECON.split[14] / 100)
      - 16 * serviceRate(tid) - repairQuote({ Engine: 85, GearBox: 92 }, null, tid).total;
    const crash = 16 * serviceRate(tid) + recoveryOf(tid) + repairQuote({ Engine: 40, GearBox: 60, Radiator: 30 }, null, tid).total;
    const season = (dnfs) => ((4 - dnfs) * clean(false) + clean(true) - dnfs * crash) / t.m;
    assert.ok(season(1) > 2000, `${tid}, one retirement: ${season(1)} x M`);
    assert.ok(Math.abs(season(2)) < 2000, `${tid}, two: ${season(2)} x M`);
  }
});

test('the season\'s end: prizes, Rookie\'s top 20 up (all 7 here: no licence needed), a promotion that waited for its licence taken', async () => {
  const { env, db, count } = setup();
  rookies(db);
  await makeSeason(env, seasonAt(NOW), NOW);
  for (const s of DRIVERS) {
    await ok(career(env, s, '/api/career/start', {}));
    await ok(career(env, s, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  }
  // three rallies each, in the order of their number (nobody holds the Club licence: none is needed)
  for (let no = 1; no <= 3; no++) {
    const ev = roundOf(db, 'rookie-m', no);
    const t = ev.opens + H;
    for (const [i, s] of DRIVERS.entries()) await drive(env, s, ev, 'Peugeot 208 Rally4', { timeMs: 200000 + i * 5000, now: t });
  }
  // the season ends as its off-season starts (the other rallies settle with nobody in them)
  // (over a few cron runs, each within the free plan's 50 queries: a championship with drivers a run, then the season's own)
  const end = offSeasonOf(seasonAt(NOW)).opens + H;
  let r, runs = 0;
  do { const q = count.queries; r = await careerTick(env, end + runs * 600000); assert.ok(count.queries - q <= 30, `${count.queries - q} queries`); runs++; }
  while (!r.ended && runs < 6);
  assert.equal(r.ended, true, JSON.stringify(r));
  assert.ok(runs >= 2, 'a championship a run');
  const d = (s) => db.prepare('SELECT * FROM career_drivers WHERE steam_id = ?').get(s);
  const CAL = DRIVERS[2];
  assert.equal(d(ANN).champ, 'club-m', 'the champion: up, no licence needed');
  assert.ok(DRIVERS.every((x) => d(x).champ === 'club-m'), 'Rookie\'s top 20: all seven');
  assert.equal(d(BEN).promo, null);
  const seasons = db.prepare('SELECT * FROM career_seasons ORDER BY pos').all();
  assert.ok(seasons.every((x) => x.outcome === 'up'));
  assert.ok(db.prepare("SELECT 1 FROM league_members m JOIN leagues l ON l.id = m.league_id WHERE l.career = 'club-m' AND m.steam_id = ?").get(ANN));
  assert.ok(!db.prepare("SELECT 1 FROM league_members m JOIN leagues l ON l.id = m.league_id WHERE l.career = 'rookie-m' AND m.steam_id = ?").get(ANN));
  const prize = db.prepare("SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'season'").get(ANN);
  assert.equal(prize.amount, 15000);
  assert.equal(db.prepare("SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'promotion'").get(ANN).amount, 10000 * 2);
  // a promotion that waited for its licence (from before licences were dropped): taken as the next season runs
  const spring = seasonByIndex(1).starts;
  db.prepare('UPDATE career_drivers SET promo = ? WHERE steam_id = ?').run(JSON.stringify({ to: 'national-m', until: 1 }), CAL);
  const o = await ok(career(env, CAL, '/api/career', null, spring + 2 * DAY));
  assert.equal(o.me.champ, 'national-m');
  assert.equal(await endSeason(env, 0, end + 3 * H), false, 'once');
});

test('no car without the money; one championship a tier, changed only by promotion and relegation', async () => {
  const { env, db } = setup();
  rookies(db);
  await makeSeason(env, seasonAt(NOW), NOW);
  await ok(career(env, ANN, '/api/career/start', {}));
  db.prepare("UPDATE career_drivers SET champ = 'club-m' WHERE steam_id = ?").run(ANN);
  // not the money for it
  const r = await career(env, ANN, '/api/career/car/buy', { car: 'Peugeot306IIMaxiKitCar' });
  assert.equal(r.status, 402);
  // one championship a tier: none chosen, a tier changes only by promotion and relegation
  for (const champ of ['national-m', 'rookie-m']) {
    const r2 = await career(env, ANN, '/api/career/champ', { champ });
    assert.equal(r2.status, 410, champ);
    assert.match(r2.body.error, /only by promotion/);
  }
  const o = await ok(career(env, ANN, '/api/career'));
  assert.deepEqual([o.me.champ, o.me.offWeek.car], ['club-m', sideCalendar(seasonAt(NOW), 1)[0].car], 'Club: the Kit Car Cup, its own draw in the off weeks');
  assert.equal(o.me.canChange, undefined);
});

test('the dealer: each model\'s numbered run a season, sold out until the next batch', async () => {
  const { env, db } = setup();
  rookies(db);
  for (const s of [ANN, BEN]) {
    await ok(career(env, s, '/api/career/start', {}));
    db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 1000000, 0)").run(s);
  }
  // all but one of Winter 2027's Xsaras gone already: Ann gets the last one; Ben is too late
  for (let n = 1; n < 20; n++) {
    db.prepare(`INSERT INTO career_cars (steam_id, car, source, paid, bought, batch, chassis, origin) VALUES (?, 'CitroenXsaraWRC', 'new', 0, 0, 0, ?, 'dealer')`)
      .run(DRIVERS[6], n);
  }
  let o = await ok(career(env, ANN, '/api/career/car/buy', { car: 'CitroenXsaraWRC' }));
  const x = o.cars.find((c) => c.car === 'CitroenXsaraWRC');
  assert.equal(x.chassis, '#20 of 20 · Winter 2027');
  assert.match(o.news[0].text, /#20 of 20 \(Winter 2027\)/);
  const r = await career(env, BEN, '/api/career/car/buy', { car: 'CitroenXsaraWRC' });
  assert.equal(r.status, 409);
  assert.match(r.body.error, /sold out/);
  // the 208: 1000 this season, one fewer once bought
  o = await ok(career(env, BEN, '/api/career'));
  assert.deepEqual((({ run, left, batch }) => ({ run, left, batch }))(o.dealer.new.find((c) => c.car === 'Peugeot208Rally4')), { run: 1000, left: 1000, batch: 'Winter 2027' });
  o = await ok(career(env, BEN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  assert.equal(o.dealer.new.find((c) => c.car === 'Peugeot208Rally4').left, 999);
  // the off-season (week 13): next season's batch on sale, from #1
  const off = offSeasonOf(seasonAt(NOW)).opens + DAY;
  o = await ok(career(env, BEN, '/api/career', null, off));
  assert.equal(o.dealer.batch, 'Spring 2027');
  o = await ok(career(env, BEN, '/api/career/car/buy', { car: 'CitroenXsaraWRC' }, off));
  assert.equal(o.cars.find((c) => c.car === 'CitroenXsaraWRC').chassis, '#1 of 20 · Spring 2027');
  // the showroom: every tier's cars, none locked (a collection: the user, 14 Dec 2026); a Rookie's own tier first
  const C = DRIVERS[2];
  await ok(career(env, C, '/api/career/start', {}));
  o = await ok(career(env, C, '/api/career'));
  assert.ok(['AlpineA110', 'LanciaDeltaS4Evo2', 'CitroenXsaraWRC'].every((k) => o.dealer.new.some((c) => c.car === k)), 'every tier');
  assert.equal(o.dealer.new[0].tier, 'rookie');
  // a collection car: bought, never the active car, nor picked; only an off week's car is lent
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 100000, 0)").run(C);
  o = await ok(career(env, C, '/api/career/car/buy', { car: 'AlpineA110' }));
  assert.deepEqual(o.cars.map((c) => [c.car, c.active, c.fits]), [['AlpineA110', false, false]]);
  assert.equal((await career(env, C, '/api/career/car/select', { id: o.cars[0].id })).status, 409);
  assert.match((await career(env, C, '/api/career/car/borrow', { car: 'Peugeot208Rally4' })).body.error, /only the car of an off-week event/);
  o = await ok(career(env, C, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  assert.equal(o.cars.find((c) => c.active).car, 'Peugeot208Rally4', 'the championship\'s car is the active one');
});

test('the auction house: a car up with its damage, bids held, outbid, a late bid moves the close, sold as it is', async () => {
  const { env, db, count } = setup();
  const [, , CAL, DAN] = DRIVERS;
  await makeSeason(env, seasonAt(NOW), NOW);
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
  assert.equal(o.me.spendable, CAREER.startMoney - lot.start);
  assert.ok(o.auction.lots.find((l) => l.id === lot.id).leading);
  assert.equal((await career(env, CAL, '/api/career/auction/bid', { id: lot.id, amount: lot.start + 100 })).status, 409, 'the increment: 250');
  o = await ok(career(env, CAL, '/api/career/auction/bid', { id: lot.id, amount: lot.start + 250 }));
  assert.equal(o.auction.lots.find((l) => l.id === lot.id).next, lot.start + 500);
  const ben = await ok(career(env, BEN, '/api/career'));
  assert.equal(ben.me.held, 0, 'outbid: free again');
  assert.match(ben.news[0].text, /Outbid on the Peugeot 208 Rally4/);
  // Dan has spent his money: no bid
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
  assert.equal(o.cars[0].chassis, '#1 of 1000 · Winter 2027');
  assert.equal(o.auction.recent[0].price, price);
});

test('the auction house: a reserve not met, a lot withdrawn, a car sold to the house, the house\'s weekly lots', async () => {
  const { env, db } = setup();
  rookies(db);
  await makeSeason(env, seasonAt(NOW), NOW);
  for (const s of [ANN, BEN]) await ok(career(env, s, '/api/career/start', {}));
  let o = await ok(career(env, ANN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  const car = o.cars[0];
  // a reserve of twice the estimate's high end at most; not met: back in the garage
  assert.equal((await career(env, ANN, '/api/career/auction/list', { id: car.id, reserve: 3 * car.estimate.hi })).status, 400);
  o = await ok(career(env, ANN, '/api/career/auction/list', { id: car.id, reserve: 2 * car.estimate.hi, hours: 24 }));
  const lot = o.auction.mine[0];
  o = await ok(career(env, BEN, '/api/career/auction/bid', { id: lot.id, amount: lot.start }));
  assert.equal(o.auction.lots.find((l) => l.id === lot.id).reserveMet, false);
  // (the cron: the lot closed; the house's lots of the week, three a tier)
  assert.equal((await careerTick(env, NOW + DAY + H)).auctions.lots, 15);
  let c = db.prepare('SELECT * FROM career_cars WHERE id = ?').get(car.id);
  assert.deepEqual([c.steam_id, c.listed], [ANN, null]);
  assert.match((await ok(career(env, ANN, '/api/career', null, NOW + DAY + H))).news[0].text, /Not sold.*reserve/);
  // (its top bidder is told too, without the reserve's amount; their money free again)
  o = await ok(career(env, BEN, '/api/career', null, NOW + DAY + H));
  assert.match(o.news[0].text, /^Not sold: your €[\d,]+ on the Peugeot 208 Rally4 was below the seller's reserve/);
  assert.ok(!o.news[0].text.includes((2 * car.estimate.hi).toLocaleString('en-US')));
  assert.equal(o.auction.held, 0);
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
  assert.equal(o.auction.lots.filter((l) => l.house).length, 16);
  assert.ok(o.auction.lots.filter((l) => l.house && l.tale).length >= 15, 'the house\'s lots, each with its story');
  assert.ok(o.auction.lots.every((l) => l.lo < l.hi && l.start <= l.lo && l.next === l.start));
});

test('the opening: seeded by driver rating (30 World, 60 Continental...), the start money of the tier; each tier its groups, places, prize money and standings', async () => {
  const { env, db, count } = setup();
  const many = [...Array(100).keys()].map((i) => sid(100 + i));
  for (const [i, s] of many.entries()) {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, `Racer ${i + 1}`);
    if (i < 98) db.prepare('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, ?, 1, 0, 0)').run(s, 3000 - i * 10);
  }
  // careers started before the opening: all in Rookie, one group
  for (const s of many) await ok(career(env, s, '/api/career/start', {}, OPENS - DAY));
  assert.deepEqual(db.prepare('SELECT champ, COUNT(*) AS n FROM career_drivers GROUP BY champ').all().map((r) => [r.champ, r.n]), [['rookie-m', 100]]);
  // the first season starts: seeded by rating, then each tier dealt into its groups back and forth
  const q = count.queries;
  assert.equal(await dealSeasonGroups(env, seasonAt(NOW), EPOCH + H), true);
  assert.ok(count.queries - q <= 40, `${count.queries - q} queries`);
  assert.equal(await dealSeasonGroups(env, seasonAt(NOW), EPOCH + 2 * H), false, 'once a season');
  const d = (s) => db.prepare('SELECT champ, grp FROM career_drivers WHERE steam_id = ?').get(s);
  const tiers = db.prepare('SELECT champ, grp, COUNT(*) AS n FROM career_drivers GROUP BY champ, grp ORDER BY champ, grp').all().map((r) => [r.champ, r.grp, r.n]);
  assert.deepEqual(tiers, [['continental-m', 1, 30], ['continental-m', 2, 30], ['national-m', 1, 8], ['rookie-m', 1, 2], ['world-m', 1, 30]],
    'World the best 30, Continental the next 60 (two groups), National the next 8; no rating: Rookie');
  assert.deepEqual([d(many[30]).grp, d(many[31]).grp, d(many[32]).grp, d(many[33]).grp], [1, 2, 2, 1], 'the strongest to each group in turn');
  assert.deepEqual([d(many[98]).champ, d(many[99]).champ], ['rookie-m', 'rookie-m']);
  // the start money of the tier: the difference paid (a car of its class and its running)
  assert.equal(money(db, many[0]), START_MONEY.world);
  assert.equal(money(db, many[40]), START_MONEY.continental);
  assert.equal(money(db, many[99]), CAREER.startMoney);
  assert.ok(db.prepare("SELECT 1 FROM league_members m JOIN leagues l ON l.id = m.league_id WHERE l.career = 'world-m' AND m.steam_id = ?").get(many[0]));
  assert.ok(!db.prepare("SELECT 1 FROM league_members m JOIN leagues l ON l.id = m.league_id WHERE l.career = 'rookie-m' AND m.steam_id = ?").get(many[0]));
  // rivals: the neighbour by rating in the group
  const rival = (s) => db.prepare('SELECT rival FROM career_drivers WHERE steam_id = ?').get(s).rival;
  assert.deepEqual([rival(many[30]), rival(many[33]), rival(many[0])], [many[33], many[30], many[1]]);
  // one Continental rally, two drivers of each group: each group's winner is its P1, with the purse of its own field
  await makeSeason(env, seasonAt(NOW), NOW);
  const ev = roundOf(db, 'continental-m', 1);
  const four = [many[30], many[31], many[32], many[33]];   // (groups 1, 2, 2, 1)
  for (const [i, s] of four.entries()) {
    await ok(career(env, s, '/api/career/car/buy', { car: 'LanciaDeltaIntegraleEvo' }));
    await drive(env, s, ev, 'Lancia Delta HF Integrale Evo', { timeMs: 200000 + i * 1000 });
  }
  await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), ev.closes + H);
  const pos = (s) => db.prepare('SELECT pos FROM career_results WHERE event_id = ? AND steam_id = ?').get(ev.event_id, s).pos;
  assert.deepEqual(four.map(pos), [1, 1, 2, 2]);
  const prize = (s) => db.prepare("SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'prize'").get(s).amount;
  assert.equal(prize(many[31]), Math.round(purseOf('continental', 2) * 0.2), 'group B\'s P1: a field of two');
  const o = await ok(career(env, many[31], '/api/career', null, ev.closes + H));
  assert.equal(o.me.group, 'B');
  assert.deepEqual(o.standings.slice(0, 2).map((r) => r.steamId), [many[31], many[32]]);
  assert.equal(o.standings.length, 30, 'the whole group: those who drove nothing at 0');
  assert.ok(o.standings.slice(2).every((r) => r.points === 0 && r.rounds === 0));
  assert.deepEqual(o.groups.map((g) => [g.name, g.n]), [['A', 30], ['B', 30]]);
  const a = await ok(career(env, null, '/api/career/standings?champ=continental-m&group=1', null, ev.closes + H));
  assert.deepEqual([a.group, a.standings.slice(0, 2).map((r) => r.steamId)], ['A', [many[30], many[33]]]);
  // a driver joining now: Rookie, no seeding
  await ok(career(env, ANN, '/api/career/start', {}, ev.closes + H));
  assert.equal(d(ANN).champ, 'rookie-m');
  assert.equal(money(db, ANN), CAREER.startMoney);
});

test('the standings a page of 30 at a time: everybody before the first rally too, mine, my team\'s, the starred ones', async () => {
  // (the user, 2 Jan 2027: "show standings already ... for big rookie group show it in groups of 30 like dailies"; Rookie has 2,600 drivers)
  const { env, db, count } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  await careerLeagues(env, NOW);
  const all = [...Array(75).keys()].map((i) => {
    const s = sid(500 + i);
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, `Q${String(i).padStart(2, '0')}`);
    db.prepare("INSERT INTO career_drivers (steam_id, champ, started, updated, grp) VALUES (?, 'rookie-m', ?, ?, 1)").run(s, NOW, NOW);
    if (i >= 70) db.prepare('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, ?, 5, 1700, 0)').run(s, 1500 + i);
    return s;
  });
  db.prepare("INSERT INTO teams (id, name, tag, tag_key, color, captain, code, created) VALUES ('team0007', 'Team', 'TTT', 'TTT', '#FFFFFF', ?, 'CODE', 0)").run(all[3]);
  for (const s of [all[3], all[60]]) db.prepare("INSERT INTO team_members (steam_id, team_id, joined) VALUES (?, 'team0007', 0)").run(s);
  const look = (q, me = null) => ok(career(env, me, `/api/career/standings?champ=rookie-m&group=1${q}`, null, NOW));
  const o = await look('&page=1');
  assert.deepEqual([o.total, o.found, o.pages, o.per, o.page, o.drove, o.me, o.standings.length], [75, 75, 3, 30, 1, 0, null, 30]);
  assert.deepEqual(o.standings.slice(0, 6).map((r) => r.steamId), [all[74], all[73], all[72], all[71], all[70], all[0]], 'the daily ranking\'s best first, then by name');
  assert.ok(o.standings.every((r) => r.pos === null && r.points === 0 && r.zone === null), 'no places, no promotion marks yet');
  assert.equal((await look('&page=3')).standings.length, 15);
  assert.equal((await look('&page=99')).page, 3);
  const mine = await look('&page=me', all[40]);
  assert.deepEqual([mine.page, mine.me, mine.standings.some((r) => r.steamId === all[40])], [2, { pos: null, page: 2 }, true]);
  const team = await look('&page=1&who=team', all[3]);
  assert.deepEqual([team.found, team.standings.map((r) => r.steamId), team.standings[0].team.tag], [2, [all[3], all[60]], 'TTT']);
  assert.equal((await look('&page=1&who=team')).found, 0);                       // (signed out: no team)
  assert.deepEqual((await look(`&page=1&who=starred&ids=${all[9]},x,${all[5]}`)).standings.map((r) => r.steamId), [all[5], all[9]]);
  const q = count.queries;
  await look('&page=2', all[40]);
  assert.ok(count.queries - q <= 14, `${count.queries - q} questions`);          // (the table itself is kept a minute near the asker)
  // apps up to 0.3.2: as before, no page asked
  const old = await look('', all[40]);
  assert.deepEqual([old.standings.map((r) => r.steamId), 'pages' in old], [[all[40]], false]);
});

test('the season\'s end in the pyramid: the tier\'s up and down shared out by group, no rally driven at 0 and down, fewer down where seats are empty, empty seats filled from below', async () => {
  const { env, db, count } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  const leagues = await careerLeagues(env, NOW);
  db.prepare("INSERT INTO career_marks (key, at) VALUES ('groups:0', 0)").run();   // (dealt: as put below)
  // a World of 30, a Continental of 30 (one group), a National of 12; drivers put there directly
  let n = 0;
  const put = (champ, k, grp = 1) => [...Array(k).keys()].map(() => {
    const s = sid(300 + n++);
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, `P${n}`);
    db.prepare(`INSERT INTO career_drivers (steam_id, champ, started, updated, grp) VALUES (?, ?, ?, ?, ?)`)
      .run(s, champ, NOW, NOW, grp);
    db.prepare('INSERT INTO league_members (league_id, steam_id, joined, role) VALUES (?, ?, ?, ?)').run(leagues.get(champ), s, NOW, 'member');
    return s;
  });
  const world = put('world-m', 30), cont = put('continental-m', 30), nat = put('national-m', 12);
  // one rally each, in order of their number; World's last two start none
  const run = async (champ, who, car, carId) => {
    const ev = roundOf(db, champ, 1);
    for (const [i, s] of who.entries()) {
      db.prepare(`INSERT INTO career_cars (steam_id, car, source, paid, km, rounds, bought) VALUES (?, ?, 'new', 0, 0, 0, 0)`).run(s, carId);
      db.prepare('UPDATE career_drivers SET car_id = last_insert_rowid() WHERE steam_id = ?').run(s);
      db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 1000000, 0)").run(s);
      await drive(env, s, ev, car, { timeMs: 200000 + i * 1000, now: ev.opens + H });
    }
  };
  await run('world-m', world.slice(0, 28), 'Citroen Xsara WRC', 'CitroenXsaraWRC');
  await run('continental-m', cont, 'Lancia Delta HF Integrale Evo', 'LanciaDeltaIntegraleEvo');
  await run('national-m', nat, 'Skoda Fabia RS Rally2', 'SkodaFabiaRSRally2');
  const end = offSeasonOf(seasonAt(NOW)).opens + H;
  let r, runs = 0;
  do { const q = count.queries; r = await careerTick(env, end + runs * 600000); assert.ok(count.queries - q <= 40, `${count.queries - q} queries`); runs++; }
  while (!r.ended && runs < 10);
  assert.equal(r.ended, true, JSON.stringify(r));
  const champ = (s) => db.prepare('SELECT champ FROM career_drivers WHERE steam_id = ?').get(s).champ;
  const out = (s) => db.prepare('SELECT outcome FROM career_seasons WHERE season = 0 AND steam_id = ?').get(s).outcome;
  // World: its bottom 10 down: P21-P28 and the two who drove nothing (in the standings at 0)
  assert.ok(world.slice(0, 20).every((s) => champ(s) === 'world-m'));
  assert.ok(world.slice(20, 30).every((s) => champ(s) === 'continental-m'), 'the bottom ten, the two with no rally among them');
  assert.deepEqual([out(world[29]), out(world[20])], ['down', 'down']);
  // Continental (one group of 30): its 10 up, World full again
  assert.ok(cont.slice(0, 10).every((s) => champ(s) === 'world-m'));
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_drivers WHERE champ = 'world-m'").get().n, 30, 'World full again');
  assert.ok(cont.slice(10).every((s) => champ(s) === 'continental-m'), 'none down: Continental (30 of 60) has empty seats');
  // National (12 of 120): all 12 up (its 20 up), to Continental's empty seats
  assert.ok(nat.every((s) => champ(s) === 'continental-m'));
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_drivers WHERE champ = 'continental-m'").get().n, 20 + 10 + 12);
  assert.equal(await endSeason(env, 0, end + 5 * H), false, 'once');
});

test('empty seats: filled from the top down by the best of the tier below who stayed, each group\'s P1 first', () => {
  const { env } = setup();
  // World 28 (two seats empty), Continental two groups (their P1s, P2s... stayed), National one more
  const dr = (sid0, champ) => ({ steam_id: sid0, champ });
  const drivers = [...[...Array(28).keys()].map((i) => dr(`w${i}`, 'world-m')),
    ...[...Array(6).keys()].map((i) => dr(`c${i}`, 'continental-m')), dr('n0', 'national-m')];
  const finals = [
    { steam_id: 'c0', champ: 'continental-m', pos: 1, rounds: 1, grp: 2, outcome: 'stay' }, { steam_id: 'c1', champ: 'continental-m', pos: 1, rounds: 1, grp: 1, outcome: 'stay' },
    { steam_id: 'c2', champ: 'continental-m', pos: 2, rounds: 1, grp: 1, outcome: 'stay' }, { steam_id: 'c3', champ: 'continental-m', pos: 3, rounds: 1, grp: 1, outcome: 'down' },
    { steam_id: 'n0', champ: 'national-m', pos: 1, rounds: 1, grp: 1, outcome: 'stay' }];
  const moves = new Map();
  const stmts = vacancyStmts(env, 0, drivers, finals, moves, NOW);
  assert.deepEqual([...moves].filter(([, m]) => m.champ === 'world-m').map(([k]) => k), ['c1', 'c0'], 'the two P1s, group A\'s first');
  assert.equal(moves.get('n0').champ, 'continental-m', 'Continental short of its 60: National\'s best up');
  assert.ok(!moves.has('c3'), 'one going down is not taken');
  assert.equal(stmts.length, 3, 'their rows, the promotion money and the news, a statement each');
  // a driver who drove no rally takes no empty seat (every ranked driver has a career)
  const none = new Map();
  assert.equal(vacancyStmts(env, 0, drivers, finals.map((x) => ({ ...x, rounds: 0 })), none, NOW).length, 0);
  assert.equal(none.size, 0);
});

test('licences: none needed; every medal pays once, those won before the career too, a better one the difference, x the licence\'s own steps', async () => {
  const { env, db } = setup();
  // the Rookie licence in bronze before the career: paid as it starts, by itself, as they first look at CAREER
  licence(db, ANN, 'rookie', NOW - WEEK);
  const m = ECON.licenceMedals, held = 15 * m.bronze + ECON.licence;
  const o = await ok(career(env, ANN, '/api/career'));
  assert.equal(o.started, true);
  const start = money(db, ANN);
  assert.equal(start, CAREER.startMoney + held);
  assert.equal(o.me.money, start);
  assert.match(o.news[0].text, /Licence money: 15 medals, the Rookie licence/);
  assert.equal(o.news[0].amount, held);
  const gold = (licId, n, at) => {
    const lic = LICENCES.find((l) => l.id === licId), t = lic.tests[n];
    db.prepare('INSERT OR REPLACE INTO lc_runs (test, steam_id, total_ms, at) VALUES (?, ?, ?, ?)').run(testId(lic, t), ANN, medalTimes(t).gold - 100, at);
  };
  // a Rookie test from bronze to gold: silver's and gold's steps (150 + 250, x1)
  gold('rookie', 0, NOW + H);
  await ok(career(env, ANN, '/api/career', null, NOW + 2 * H));
  assert.equal(money(db, ANN) - start, m.gold - m.bronze);
  // the Club licence in bronze, by a Rookie: its 15 medals and the licence at the Club licence's x1.5 (no cap by the driver's tier)
  licence(db, ANN, 'club', NOW + 3 * H);
  await ok(career(env, ANN, '/api/career', null, NOW + 4 * H));
  const club = LICENCES.find((l) => l.id === 'club').tests.length;
  const all = m.gold - m.bronze + 1.5 * (club * m.bronze + ECON.licence);
  assert.equal(money(db, ANN) - start, all);
  // once each
  await ok(career(env, ANN, '/api/career', null, NOW + 5 * H));
  assert.equal(money(db, ANN) - start, all);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_ledger WHERE steam_id = ? AND ref = 'licence:rookie'").get(ANN).n, 1);
  // gold on all 75 before a career: 152,500 and the savings, in one go
  for (const l of LICENCES) licence(db, BEN, l.id, NOW - WEEK, 'gold');
  assert.equal((await ok(career(env, BEN, '/api/career/start', {}))).me.money, CAREER.startMoney + 152500);
});

test('the calendar feed: a driver\'s championship and its next season, for Google Calendar and Outlook', async () => {
  const { env, db } = setup();
  rookies(db, ANN);
  await ok(career(env, ANN, '/api/career/start', {}));
  const o = await ok(career(env, ANN, '/api/career'));
  assert.equal(o.calendarLinks.ics, `https://acrdaily.com/career/cal/${ANN}.ics`);
  assert.match(o.calendarLinks.google, /^https:\/\/calendar\.google\.com\/calendar\/r\?cid=webcal%3A%2F%2Facrdaily\.com%2Fcareer%2Fcal%2F/);
  assert.match(o.calendarLinks.outlook, /^https:\/\/outlook\.live\.com\/calendar\/0\/addfromweb\?url=https%3A%2F%2Facrdaily\.com/);
  const url = new URL(`https://acrdaily.com/career/cal/${ANN}.ics?download=1`);
  const r = await careerCalendar(env, url.pathname, url, NOW);
  assert.equal(r.headers.get('Content-Type'), 'text/calendar; charset=utf-8');
  assert.match(r.headers.get('Content-Disposition'), /road-to-pro\.ics/);
  const ics = await r.text();
  assert.match(ics, /X-WR-CALNAME:ACR Daily · Road to Pro · Driver 1 · Junior Rally Cup\r/);
  assert.match(ics, /SUMMARY:Rally 1 · Monte Carlo · Road to Pro · Junior Rally Cup/);
  assert.match(ics, /SUMMARY:Season Finale · Greece/);
  assert.equal((ics.match(/BEGIN:VEVENT/g) || []).length, calendarEvents(0, 'rookie-m').length);
  assert.equal(await careerCalendar(env, '/career/calendar', url, NOW), null);
});
test('a car\'s last state: the finish line, a DNF (the app\'s worst on the stage), a car left on a stage', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  rookies(db, ANN, BEN, DRIVERS[2]);
  const ev = roundOf(db, 'rookie-m', 1);
  const cond = (s) => JSON.parse(db.prepare(`SELECT c.condition FROM career_cars c JOIN career_drivers d ON d.car_id = c.id WHERE d.steam_id = ?`).get(s).condition);
  const wreckOf = (s) => db.prepare('SELECT wreck FROM career_results WHERE event_id = ? AND steam_id = ?').get(ev.event_id, s).wreck;
  for (const s of [ANN, BEN, DRIVERS[2]]) {
    await ok(career(env, s, '/api/career/start', {}));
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
  // ANN retires on SS2 (stuck for good): the app's worst on the stage, sent with the DNF; the truck paid
  const m0 = money(db, ANN);
  await ok(league(env, ANN, `/api/events/${ev.event_id}/dnf`, { no: 1, reason: 'retired', wreck: { Engine: 62, Radiator: 40 } }));
  assert.deepEqual(cond(ANN), { Engine: 62, Radiator: 40 });
  assert.equal(money(db, ANN), m0 - recoveryOf('rookie'), 'the recovery truck');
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

test('the off weeks\' side events: one of test day, fan show and sponsor day a week, Weekend Warriors in one of them', () => {
  const s = seasonAt(NOW);
  const plan = sideCalendar(s);
  assert.deepEqual(plan, sideCalendar(s), 'the same on every look');
  const singles = plan.filter((x) => x.kind !== 'weekend');
  assert.deepEqual(singles.map((x) => x.week), OFF_WEEKS);
  assert.deepEqual([...singles.map((x) => x.kind)].sort(), ['fanshow', 'sponsor', 'test']);
  for (const x of plan) {
    assert.equal(x.opens, s.starts + (x.week - 1) * WEEK + (x.kind === 'weekend' ? 3 * DAY : 0));
    assert.equal(rallyAt(s, x.opens), null, 'no rally open that week');
    assert.ok(x.places.every((c) => ROTATIONS[s.quarter].includes(c)));
    assert.equal(x.places.length, SIDES[x.kind].legs.length, x.kind);
    assert.equal(x.rally, x.places.join(' · '));
  }
  // Weekend Warriors: no live session, open from its Friday 00:00 to its Monday 00:00 UTC, on the next rally's roads
  const f = plan.filter((x) => x.kind === 'weekend');
  assert.equal(f.length, 1);
  assert.deepEqual([new Date(f[0].opens).getUTCDay(), new Date(f[0].closes).getUTCDay()], [5, 1]);
  assert.equal(f[0].closes - f[0].opens, 3 * DAY);
  assert.equal(f[0].slots, undefined);
  assert.equal(SIDES.weekend.name, 'Weekend Double');
  // across countries, as the Gravel Shakedown (the user, 21 Dec 2026: "rallies with 4 stages, 2 here, 2 there, more
  // experimental"): each event's legs in different countries, a Surface Test's tarmac then gravel, the season's countries
  // spread; one twist a season, never on the Night Show; a sponsor tour's sponsor one who looks at the tier
  for (let i = 0; i < 40; i++) {
    const p = sideCalendar(seasonByIndex(i));
    for (const x of p) assert.equal(new Set(x.places).size, x.places.length, `season ${i}: ${x.rally}`);
    const t = p.find((x) => x.kind === 'test');
    assert.ok(SURFACES.tarmac.includes(t.places[0]) && SURFACES.gravel.includes(t.places[1]), `season ${i}: ${t.rally}`);
    assert.ok(new Set(p.flatMap((x) => x.places)).size >= 4, `season ${i}: the countries spread`);
    const tw = p.filter((x) => x.twist);
    assert.equal(tw.length, 1, `season ${i}: one twist`);
    assert.ok(tw[0].kind !== 'fanshow' && TWISTS[tw[0].twist]);
  }
  assert.equal(sideStageCount({ kind: 'weekend' }), 4);
  assert.equal(sideStageCount({ kind: 'weekend', twist: 'dusk' }), 4, 'the twist in place of short-long-short: 3, and the Power Stage');
  assert.equal(sideStageCount({ kind: 'sponsor', twist: 'gamble' }), 4);
  assert.ok(sideCalendar(s, 0).find((x) => x.kind === 'sponsor').sponsor);
  assert.equal(SPONSORS.find((x) => x.key === sideCalendar(s, 0).find((y) => y.kind === 'sponsor').sponsor).tier, 0);
  // what each pays (× the tier's M): no points, money
  assert.deepEqual(sidePay('test', 'rookie', { finished: true, stagesDone: 3, minLife: 85 }).map((p) => p.amount), [1050, 600]);
  assert.deepEqual(sidePay('test', 'club', { finished: false, stagesDone: 1, minLife: 20 }).map((p) => p.amount), [700]);
  assert.deepEqual(sidePay('fanshow', 'rookie', { finished: true, pos: 2 }).map((p) => p.amount), [1100, 700]);
  assert.deepEqual(sidePay('fanshow', 'rookie', { finished: true, pos: 4 }).map((p) => p.amount), [1100]);
  assert.deepEqual(sidePay('sponsor', 'national', { finished: true, minLife: 60 }).map((p) => p.amount), [6400, 2000], 'and the car back in one piece');
  assert.deepEqual(sidePay('sponsor', 'national', { finished: true, minLife: 40 }).map((p) => p.amount), [6400]);
  assert.deepEqual(sidePay('weekend', 'rookie', { finished: true, pos: 1 }).map((p) => p.amount), [400, 1600]);
  assert.deepEqual(sidePay('weekend', 'rookie', { finished: true, pos: 2, powerPos: 1 }).map((p) => p.amount), [400, 1000, 300], 'the Power Stage too');
  assert.deepEqual(sidePay('weekend', 'rookie', { finished: false, pos: null }), []);
  assert.equal(sideName({ kind: 'sponsor', sponsor: 'kestrel', rally: 'Wales · Greece · Sweden' }), 'Kestrel Fuels Tour · Wales · Greece · Sweden');
});

test('a side event: made a week ahead in every championship, driven in the historic car drawn for it, paid, never in the standings', async () => {
  const { env, db, count } = setup();
  rookies(db, ANN, BEN, DRIVERS[2]);
  const s = seasonAt(NOW);
  await makeSeason(env, s, NOW);
  for (const who of [ANN, BEN, DRIVERS[2]]) {
    await ok(career(env, who, '/api/career/start', {}));
    await ok(career(env, who, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  }
  for (const who of [ANN, BEN, DRIVERS[2]]) db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 20000, 0)").run(who);
  const leagues = await careerLeagues(env, NOW);
  // nothing a week and more ahead
  assert.equal(await makeSides(env, s, NOW, leagues), 0);
  const drawn = sideCalendar(s, 0);
  assert.equal(new Set(drawn.map((x) => x.car)).size, drawn.length, 'a different car each');
  for (const x of drawn) {
    // (Ann and Ben have the car of their own, the 208 staying the active one; the third borrows it)
    const name = CARS.find((c) => c.id === x.car).name;
    for (const who of [ANN, BEN]) db.prepare("INSERT INTO career_cars (steam_id, car, source, paid, km, rounds, bought) VALUES (?, ?, 'new', 0, 0, 0, 0)").run(who, x.car);
    await ok(career(env, DRIVERS[2], '/api/career/car/borrow', { car: x.car }));
    const at = x.opens - 7 * DAY;
    assert.equal(await within50(count, makeSides(env, s, at, leagues)), CHAMPS.length, x.kind);
    const ev = db.prepare(`SELECT r.*, e.stages, e.opens, e.closes, e.name, e.rules, e.season_id FROM career_rounds r
      JOIN league_events e ON e.id = r.event_id WHERE r.kind = 'side' AND r.side = ? AND r.champ = 'rookie-m'`).get(x.kind);
    assert.equal(ev.season_id, null, 'no season: never in the standings');
    assert.equal(ev.no, x.week);
    assert.equal(JSON.parse(ev.stages).length, sideStageCount(x));
    const rules = JSON.parse(ev.rules);
    assert.deepEqual([rules.hardcore, rules.respawn, rules.damage], [true, true, true]);
    if (x.kind === 'sponsor') assert.equal(ev.by, sideCalendar(s, 0).find((y) => y.kind === 'sponsor').sponsor);
    // the overview: its card, open in its week
    const open = x.opens + H;
    const evs = (await ok(league(env, ANN, '/api/me/events', null, open))).events;
    assert.equal(evs.find((e) => e.id === ev.event_id).career.carId, x.car, 'the event\'s car, not the 208');
    assert.equal(evs.find((e) => e.id === ev.event_id).budget.canEnter, true);
    const o = await ok(career(env, ANN, '/api/career', null, open));
    const card = o.sides.find((y) => y.kind === x.kind);
    assert.equal(card.eventId, ev.event_id);
    assert.equal(card.status, 'open');
    assert.deepEqual([card.car.id, card.car.have, card.car.rent], [x.car, 'own', rentPrice(x.car, 'rookie')]);
    assert.match(card.pay, /€/);
    // Ann finishes with a hurt engine, Ben clean, the third retires after SS1: nothing paid to start
    const before = money(db, ANN);
    await drive(env, ANN, ev, name, { damage: { Engine: 70 }, now: open });
    assert.equal(money(db, ANN), before, 'nothing to pay');
    await drive(env, BEN, ev, name, { timeMs: 310000, now: open });
    await drive(env, DRIVERS[2], ev, name, { dnfAfter: 1, damage: { Engine: 10 }, now: open });
    assert.equal(db.prepare(`SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'rent' AND event_id = ?`).get(DRIVERS[2], ev.event_id).amount,
      -rentPrice(x.car, 'rookie'), 'borrowed: 10 % of its price an event, €1,400 at most in Rookie');
    const earned0 = { [ANN]: money(db, ANN), [BEN]: money(db, BEN) };
    await careerTick(env, ev.closes + H);
    const res = Object.fromEntries(db.prepare('SELECT * FROM career_results WHERE event_id = ?').all(ev.event_id).map((r) => [r.steam_id, r]));
    assert.equal(res[ANN].pos, 1);
    assert.equal(res[BEN].pos, 2);
    assert.equal(res[DRIVERS[2]].finished, 0);
    const n = sideStageCount(x);
    const want = {
      test: { [ANN]: 350 * n, [BEN]: 350 * n + 600 },
      fanshow: { [ANN]: 1100 + 1200, [BEN]: 1100 + 700 },
      sponsor: { [ANN]: 1600 + 500, [BEN]: 1600 + 500 },     // (both cars back with no part under 50 %)
      weekend: { [ANN]: 400 + 1600 + 300, [BEN]: 400 + 1000 + 200 },   // (start money, the purse's 40 % and 25 %, the Power Stage)
    }[x.kind];
    assert.equal(res[ANN].earned, want[ANN], x.kind);
    assert.equal(res[BEN].earned, want[BEN], x.kind);
    assert.equal(money(db, ANN) - earned0[ANN], want[ANN]);
    assert.ok(db.prepare(`SELECT 1 FROM career_ledger WHERE steam_id = ? AND kind = 'recovery' AND event_id = ?`).get(DRIVERS[2], ev.event_id),
      'a DNF: the truck paid');
    if (x.kind === 'test') assert.equal(res[DRIVERS[2]].earned, 350, 'a test day: the one stage finished');
    // (its damage mended at Rookie's price, and back)
    const lent = db.prepare("SELECT id FROM career_cars WHERE steam_id = ? AND source = 'rent' AND gone IS NULL").get(DRIVERS[2]);
    await ok(career(env, DRIVERS[2], '/api/career/car/return', { id: lent.id }, ev.closes + H));
  }
  // no points: the championship's standings and calendar have its five rallies only
  const o = await ok(career(env, ANN, '/api/career', null, s.starts + 10 * WEEK));
  assert.equal(o.calendar.length, 5);
  assert.ok(o.standings.every((r) => r.points === 0));
  assert.equal(o.sides.length, 4);
});

test('Weekend Warriors: single player, open Friday to Sunday in every championship, no live session', async () => {
  const { env, db } = setup();
  const s = seasonAt(NOW);
  const leagues = await careerLeagues(env, NOW);
  const x = sideCalendar(s).find((y) => y.kind === 'weekend');
  for (let k = 0; k < 3; k++) await makeSides(env, s, x.opens - 7 * DAY, leagues);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM custom_events').get().n, 0, 'no live session');
  const evs = db.prepare(`SELECT e.* FROM career_rounds r JOIN league_events e ON e.id = r.event_id WHERE r.side = 'weekend'`).all();
  assert.equal(evs.length, CHAMPS.length);
  assert.ok(evs.every((e) => e.opens === x.opens && e.closes === x.closes && e.season_id === null && JSON.parse(e.stages).length === sideStageCount(x)));
  assert.match(evs[0].name, /^Weekend Double · /);
  assert.ok(JSON.parse(evs[0].stages).at(-1).power, 'its last stage the Power Stage');
});

test('the superrally: a retirement back in at the next Service Park, each stage missed 30 minutes, ranked with the finishers', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  for (const s of [ANN, BEN]) {
    await ok(career(env, s, '/api/career/start', {}));
    await ok(career(env, s, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  }
  const ev = roundOf(db, 'rookie-m', 1);
  const stages = JSON.parse(ev.stages);
  assert.equal(JSON.parse(ev.rules).superrally, 30);
  assert.deepEqual(stages.map((x, k) => (x.service ? k : null)).filter((k) => k != null), [0, 4], 'Rookie: Service Parks before SS1 and SS5');
  await drive(env, BEN, ev, 'Peugeot 208 Rally4', { timeMs: 200000 });
  // Ann retires on SS2: the superrally offered, at SS5
  await drive(env, ANN, ev, 'Peugeot 208 Rally4', { timeMs: 190000, dnfAfter: 1, damage: { no: 1, parts: { Engine: 40 } } });
  let mine = (await ok(league(env, ANN, '/api/me/events'))).events.find((e) => e.id === ev.event_id);
  // (the server's own stage numbers: 0 the shakedown, so SS5 is 5)
  assert.deepEqual(mine.entry.superrallyOffer, { at: 5, minutes: 30, park: false });
  const r = await ok(league(env, ANN, `/api/events/${ev.event_id}/superrally`, {}));
  assert.deepEqual([r.status, r.done, r.superrally], ['running', 5, 5]);
  assert.equal(r.damage.no, 4, 'the car as the retirement left it, put on at SS5\'s park (the app\'s leagues.recover)');
  mine = (await ok(league(env, ANN, '/api/me/events'))).events.find((e) => e.id === ev.event_id);
  assert.deepEqual([mine.entry.status, mine.entry.done, mine.entry.superrally, mine.entry.superrallyOffer], ['running', 5, 5, undefined]);
  assert.equal((await league(env, ANN, `/api/events/${ev.event_id}/superrally`, {})).status, 409, 'running: nothing to rejoin');
  // SS5 to SS8 driven: finished, the three stages missed (SS2-SS4) 30 minutes each
  for (let k = 4; k < stages.length; k++) {
    await ok(league(env, ANN, `/api/events/${ev.event_id}/begin`, { no: k, at: NOW + 100 + k }));
    await ok(league(env, ANN, `/api/events/${ev.event_id}/stage`, { no: k, timeMs: 190000 + k * 1000, penaltyMs: 0 }));
  }
  const view = await ok(league(env, ANN, `/api/events/${ev.event_id}`));
  const rows = view.standings || view.rows;
  const ann = rows.find((x) => x.steamId === ANN), ben = rows.find((x) => x.steamId === BEN);
  assert.equal(ann.status, 'finished');
  assert.equal(ann.superrally, 5);
  assert.match(db.prepare("SELECT text FROM career_news WHERE steam_id = ? AND text LIKE '%superrally%'").get(ANN).text, /rejoined at SS5 /);
  const missed = 3 * 30 * 60000;
  const own = 190000 + [4, 5, 6, 7].reduce((a, k) => a + 190000 + k * 1000, 0);
  assert.equal(ann.totalMs, own + missed);
  assert.deepEqual([ben.rank, ann.rank], [1, 2], 'ranked with the finishers by total');
  assert.ok([2, 3, 4].every((k) => ann.stages[k].superrally && ann.stages[k].pos == null));
  // settled: a finisher's money and points (P2)
  await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), ev.closes + H);
  const res = db.prepare('SELECT pos FROM career_results WHERE event_id = ? AND steam_id = ?').get(ev.event_id, ANN);
  assert.equal(res.pos, 2);
  assert.ok(db.prepare("SELECT 1 FROM career_ledger WHERE steam_id = ? AND kind = 'finish'").get(ANN));
});

test('the superrally: once a rally; with no Service Park left, at the Power Stage (a park of its own)', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  await ok(career(env, ANN, '/api/career/start', {}));
  await ok(career(env, ANN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  const ev = roundOf(db, 'rookie-m', 1);
  await drive(env, ANN, ev, 'Peugeot 208 Rally4', { dnfAfter: 0 });
  await ok(league(env, ANN, `/api/events/${ev.event_id}/superrally`, {}));
  await ok(league(env, ANN, `/api/events/${ev.event_id}/begin`, { no: 4, at: NOW + 50 }));
  await ok(league(env, ANN, `/api/events/${ev.event_id}/dnf`, { no: 4, reason: 'crashed again' }));
  const r = await league(env, ANN, `/api/events/${ev.event_id}/superrally`, {});
  assert.equal(r.status, 409);
  assert.match(r.body.error, /one superrally a rally/);
  // retired on SS6 of a Rookie rally (parks before SS1 and SS5 only): back in at the Power Stage, SS8, a park of its own
  const [, , CAL] = DRIVERS;
  for (const s of [BEN, CAL]) {
    await ok(career(env, s, '/api/career/start', {}));
    await ok(career(env, s, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  }
  await drive(env, BEN, ev, 'Peugeot 208 Rally4', { dnfAfter: 5 });
  const mine = (await ok(league(env, BEN, '/api/me/events'))).events.find((e) => e.id === ev.event_id);
  assert.deepEqual(mine.entry.superrallyOffer, { at: 8, minutes: 30, park: true });
  const b = await ok(league(env, BEN, `/api/events/${ev.event_id}/superrally`, {}));
  assert.deepEqual([b.done, b.damage.no], [8, 7]);
  await ok(league(env, BEN, `/api/events/${ev.event_id}/begin`, { no: 7, at: NOW + 60 }));
  assert.equal((await ok(league(env, BEN, `/api/events/${ev.event_id}/stage`, { no: 7, timeMs: 150000, penaltyMs: 0 }))).status, 'finished');
  // retired on the Power Stage itself: nothing left
  await drive(env, CAL, ev, 'Peugeot 208 Rally4', { dnfAfter: 7 });
  const r2 = await league(env, CAL, `/api/events/${ev.event_id}/superrally`, {});
  assert.match(r2.body.error, /no Service Park left/);
  // settled: Ben finished, on the Power Stage too (scores both, as a finisher: the user, 14 Dec 2026)
  await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), ev.closes + H);
  const res = db.prepare('SELECT pos, facts FROM career_results WHERE event_id = ? AND steam_id = ?').get(ev.event_id, BEN);
  assert.ok(res.pos >= 1);
  assert.equal(JSON.parse(res.facts).powerPos, 1, 'fastest on the Power Stage');
});

test("a Rally Team's drivers in ROAD TO PRO (huguis487, 24 Dec 2026): by tier and group, each rally's place, only the team's", async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  const CAT = DRIVERS[2];
  for (const s of [ANN, BEN, CAT]) {
    await ok(career(env, s, '/api/career/start', {}));
    await ok(career(env, s, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  }
  db.prepare("INSERT INTO teams (id, name, tag, tag_key, color, captain, code, created) VALUES ('team0001', 'Blue Boys', 'BBR', 'BBR', '#3366ff', ?, 'CODE1234', 0)").run(ANN);
  db.prepare("INSERT INTO team_members (steam_id, team_id, joined) VALUES (?, 'team0001', 0), (?, 'team0001', 0)").run(ANN, BEN);
  const ev = roundOf(db, 'rookie-m', 1);
  await drive(env, CAT, ev, 'Peugeot 208 Rally4', { timeMs: 200000 });
  await drive(env, ANN, ev, 'Peugeot 208 Rally4', { timeMs: 210000 });
  await drive(env, BEN, ev, 'Peugeot 208 Rally4', { timeMs: 190000, dnfAfter: 1 });
  const c = await teamCareer(env, 'team0001', NOW);
  assert.deepEqual(c.team, { id: 'team0001', name: 'Blue Boys', tag: 'BBR', color: '#3366ff' });
  assert.ok(c.season);
  assert.equal(c.groups.length, 1);
  const g = c.groups[0];
  assert.deepEqual([g.champ, g.tierNo, g.tierName, g.group], ['rookie-m', 1, 'Rookie', 'A']);
  assert.equal(g.size, 3, 'the whole group counted: "P2 of 3"');
  assert.deepEqual(g.drivers.map((d) => d.steamId).sort(), [ANN, BEN].sort(), 'only the team\'s drivers');
  const r1 = g.rounds.find((r) => r.no === 1);
  const ann = g.drivers.find((d) => d.steamId === ANN), ben = g.drivers.find((d) => d.steamId === BEN);
  assert.equal(ann.cells[r1.eventId].pos, 2, 'behind CAT, who isn\'t in the team');
  assert.equal(ben.cells[r1.eventId].dnf, true);
  assert.equal(await teamCareer(env, 'nosuchte', NOW), null);
});
