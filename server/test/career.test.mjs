// CAREER (src/careerdata.js, src/careerhooks.js, src/career.js through src/leaguesapi.js) on a real SQLite (schema.sql,
// node:sqlite): the year and the ladder, a season's five rallies made (one route, each tier its first 8 to 20 stages,
// both championships of a tier the same), a career started (with the Rookie licence), a car bought, a rally driven (the
// damage kept, the Service Park by the minute, the settlement's prize), the refusals, the season's end (promotion with
// or without the licence, relegation); ROAD TO PRO's 13-week seasons, the one-day Finale, the best 4 of 5, the groups,
// the sponsor with its target and rival (src/careersponsor.js), no money below zero, the press and the calendar feed.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { careerApi, careerLeagues, careerTick, dealSeasonGroups, drawRally, endSeason, makeSeason, settleRound } from '../src/career.js';
import { CAREER, CHAMPS, champMoved, dealGroups, dealSeason, ECON, estimateOf, expectedPlace, finaleSlots, FINALE_POINTS, GROUPS, groupsFor,
  guidePrice, houseLots, inOffSeason, offerPay, offSeasonOf, pairRivals, patchUp, PRICES, promotionOf, purseOf, rallyAt, rallyWindow,
  recoveryOf, repairQuote, routeLoops, routeSlots, runOf, seasonAt, seasonByIndex, serviceRate, slotsOf, sponsorOffers, targetOf,
  TIERS, weekIndex, careerWeather, seeded, ROTATIONS, OFF_WEEKS, sideCalendar, sideName, sidePay, SIDES, SPONSORS } from '../src/careerdata.js';
import { contextsOf, QUESTIONS, readAnswers, roundQuestions } from '../src/careerpress.js';
import { calendarEvents, careerCalendar, icsOf } from '../src/careercal.js';
import { makeSides } from '../src/careersides.js';
import { customSeries, liveApi, publish } from '../src/liverallies.js';
import { catalog, describeSeason } from '../src/leagues.js';
import { routesRows } from '../src/leaguesapi.js';
import { LICENCES, medalTimes, testId } from '../src/licences.js';
import { MENU_NAMES } from '../src/stages.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, DAY = 24 * H, WEEK = 7 * DAY;
const EPOCH = CAREER.epoch;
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
const money = (db, s) => db.prepare('SELECT COALESCE(SUM(amount), 0) AS m FROM career_ledger WHERE steam_id = ?').get(s).m;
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

test('the money\'s numbers: purse, prizes, repairs (Rookie\'s at half price), the free patch-up, sale', () => {
  assert.equal(purseOf('rookie', 10), 15000);
  assert.equal(purseOf('rookie', 2), Math.round(15000 * 0.52), 'a small field: less');
  assert.equal(purseOf('club', 10, true), 60000, 'the Finale: double');
  assert.deepEqual(['rookie', 'club', 'national'].map(serviceRate), [25, 100, 200]);
  assert.deepEqual(['rookie', 'club'].map(recoveryOf), [250, 1000]);
  const q = repairQuote({ Engine: 50, GearBox: 90, Radiator: 100 }, null, 'rookie');
  assert.deepEqual(q.lines.map((l) => [l.part, l.cost]), [['Engine', 600], ['GearBox', 80]]);
  assert.equal(q.total, 680);
  assert.equal(repairQuote({ Engine: 50 }, null, 'club').total, 2400, 'full price from Club');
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
  assert.equal(guidePrice({ car: 'Fiat124Abarth', condition: { Engine: 0, GearBox: 0, Radiator: 0 }, rounds: 40 }), Math.max(3400, 34000 * 0.4 - 9600), 'a wreck: what is left after its bill, its parts at least');
  assert.ok(guidePrice({ car: 'Peugeot208Rally4', rounds: 4 }, { wins: 2, podiums: 3 }) > guidePrice({ car: 'Peugeot208Rally4', rounds: 4 }));
  assert.ok(guidePrice({ car: 'Peugeot208Rally4', rounds: 4, origin: 'works' }) > guidePrice({ car: 'Peugeot208Rally4', rounds: 4 }), 'ex-works');
  assert.deepEqual(estimateOf(20000), { lo: 17000, hi: 22000, start: 8500 });
  assert.deepEqual([runOf('Peugeot208Rally4'), runOf('Peugeot306IIMaxiKitCar'), runOf('CitroenXsaraWRC')], [40, 30, 8]);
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

test('promotion and relegation', () => {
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
});

test('ROAD TO PRO\'s rules: groups dealt evenly, interviews, the calendar', () => {
  // groups: 30 at most, dealt back and forth by rating so each is as strong as the others
  assert.deepEqual([1, 30, 31, 60, 61, 70].map(groupsFor), [1, 1, 2, 2, 3, 3]);
  const g = dealGroups(['a', 'b', 'c', 'd', 'e', 'f', 'g'], 3);
  assert.deepEqual(['a', 'b', 'c', 'd', 'e', 'f', 'g'].map((x) => g.get(x)), [1, 2, 3, 3, 2, 1, 1]);
  const sizes = [...dealGroups([...Array(70).keys()].map(String)).values()].reduce((m, k) => ({ ...m, [k]: (m[k] || 0) + 1 }), {});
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
  assert.equal(a.rival, BEN, 'the rival called out');
  assert.equal(a.quotes.length, 2);
  assert.deepEqual(contextsOf({ finished: false, rivalBeaten: null }, { rival: 'Ben' }), ['dnf'], 'a draw: no word of the rival');
  // the calendar: the season's five rallies, its side events (Weekend Warriors among them), the off-season
  const ev = calendarEvents(0, 'rookie-h');
  assert.equal(ev.filter((x) => x.uid.startsWith('rally-0-')).length, 5);
  assert.equal(ev.filter((x) => x.uid.startsWith('rally-1-')).length, 5, 'and the next season\'s');
  assert.match(ev.find((x) => x.uid === 'rally-0-5').about, /4 stages for the Rookie tier/);
  assert.ok(ev.some((x) => /^side-0-\d+-weekend$/.test(x.uid)) && ev.some((x) => x.uid === 'off-0') && !ev.some((x) => /pitch/.test(x.uid)));
  const ics = icsOf(ev, 'ACR Daily · Road to Pro', NOW);
  assert.match(ics, /^BEGIN:VCALENDAR\r\n/);
  assert.match(ics, /DTSTART:20270105T000000Z/);
  assert.match(ics, /TRIGGER;RELATED=END:-P1D/);
  assert.ok(ics.split('\r\n').every((l) => new TextEncoder().encode(l).length <= 75), 'lines folded at 75 octets');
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
  // the Season Finale: one day, a loop driven twice, each tier about half its stages, its week only
  const fin = JSON.parse(roundOf(db, 'world-m', 5).stages);
  assert.equal(fin.length, 8);
  assert.ok(fin.every((x) => x.day === 1));
  assert.deepEqual(fin.slice(4).map((x) => x.track), fin.slice(0, 4).map((x) => x.track));
  for (const t of TIERS) assert.deepEqual(JSON.parse(roundOf(db, `${t.id}-h`, 5).stages), fin.slice(0, t.finaleStages));
  assert.equal(roundOf(db, 'rookie-m', 5).closes - roundOf(db, 'rookie-m', 5).opens, WEEK);
  for (let no = 1; no <= 4; no++) {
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
  await ok(career(env, BEN, '/api/career/start', { side: 'modern' }));
  await ok(career(env, BEN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  const before = money(db, BEN);
  await drive(env, BEN, ev, 'Peugeot 208 Rally4', { dnfAfter: 1, damage: { Engine: 0 } });
  assert.equal(money(db, BEN), before - 250, 'the truck, at Rookie\'s half price');
  assert.match((await ok(career(env, BEN, '/api/career'))).news.map((n) => n.text).join('|'), /No sponsor picked, so .* signed you \(Fair\)/);
  // the round closes: settled by the cron
  const after = ev.closes + H;
  const t = await careerTick(env, after);
  assert.equal(t.settled >= 2, true);
  const res = db.prepare('SELECT * FROM career_results WHERE event_id = ? ORDER BY steam_id').all(ev.event_id);
  assert.equal(res[0].pos, 1);
  assert.equal(res[0].finished, 1);
  assert.equal(res[1].finished, 0);
  const purse = purseOf('rookie', 1);
  assert.equal(res[0].earned, ECON.finish + Math.round(purse * 0.25) + 500 + 750, 'the finish, P1\'s prize, the target, the rival (Ben: out)');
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

test('target and rival: paired as the season starts, kept once seen, paid when met; a rival who stays away is stood in for', async () => {
  const { env, db, count } = setup();
  const [, , CAL, DAN] = DRIVERS;
  const four = [ANN, BEN, CAL, DAN];
  rookies(db, ...four);
  for (const [i, s] of four.entries()) {
    db.prepare('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, ?, 1, 0, 0)').run(s, 1900 - i * 100);
    await ok(career(env, s, '/api/career/start', { side: 'modern' }, EPOCH - 3 * DAY));
    await ok(career(env, s, '/api/career/car/buy', { car: 'Peugeot208Rally4' }, EPOCH - 3 * DAY));
  }
  // before the season: the offers are for it
  let o = await ok(career(env, BEN, '/api/career', null, EPOCH - 3 * DAY));
  assert.equal(o.sponsor.season, 'Winter 2027');
  await ok(career(env, BEN, '/api/career/sign', { key: o.sponsor.offers[2].key }, EPOCH - 3 * DAY));
  await careerTick(env, EPOCH + H);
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
  assert.deepEqual([facts(BEN).target, facts(BEN).targetMet, facts(BEN).rivalBeaten, !!facts(BEN).standIn], [1, true, true, false]);
  assert.deepEqual([kinds(BEN).finish, kinds(BEN).target, kinds(BEN).rival], [1000, 2000, 750]);
  // (Ann: no sponsor picked, the Fair one: P1 by rating, P2 asked; met; beaten by Ben)
  assert.deepEqual([facts(ANN).target, facts(ANN).targetMet, facts(ANN).rivalBeaten], [2, true, false]);
  assert.deepEqual([kinds(ANN).target, kinds(ANN).rival], [1000, undefined]);
  assert.deepEqual([facts(CAL).rival, facts(CAL).standIn, facts(CAL).rivalBeaten], [BEN, true, false], 'Dan never started: Ben, the closest in rating, stands in');
  // the score against the rival; the next rally's field: the three who came
  const e2 = roundOf(db, 'rookie-m', 2);
  o = await ok(career(env, BEN, '/api/career', null, e2.opens + H));
  assert.deepEqual(o.sponsor.goal.rival.score, { me: 1, them: 0 });
  assert.equal(o.sponsor.goal.field, 3);
  assert.deepEqual((await ok(career(env, CAL, '/api/career', null, e2.opens + H))).sponsor.goal.rival.score, { me: 0, them: 0 }, 'a stand-in doesn\'t count');
  // a driver joining now: a rival all the same
  rookies(db, DRIVERS[4]);
  await ok(career(env, DRIVERS[4], '/api/career/start', { side: 'modern' }, e2.opens + H));
  o = await ok(career(env, DRIVERS[4], '/api/career', null, e2.opens + H));
  assert.equal(o.sponsor.goal.rival.name, 'Driver 4', 'the closest to 1500');
  assert.equal(rivalOf(DAN), CAL, 'and Dan keeps his');
});

test('a target seen while the group was still filling gets easier as drivers come, never harder', async () => {
  const { env, db } = setup();
  rookies(db);
  await makeSeason(env, seasonAt(NOW), NOW);
  await ok(career(env, ANN, '/api/career/start', { side: 'modern' }));
  let o = await ok(career(env, ANN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  o = await ok(career(env, ANN, '/api/career/sign', { key: o.sponsor.offers[1].key }));
  assert.deepEqual([o.sponsor.goal.target, o.sponsor.goal.field, o.sponsor.goal.rival], [2, 1, null], 'alone in the group');
  const ev = roundOf(db, 'rookie-m', 1);
  await drive(env, ANN, ev, 'Peugeot 208 Rally4', { timeMs: 303500 });
  for (const [i, s] of DRIVERS.slice(1).entries()) {
    await ok(career(env, s, '/api/career/start', { side: 'modern' }));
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
  for (const s of [ANN, BEN]) await ok(career(env, s, '/api/career/start', { side: 'modern' }));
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

/** A season of rallies for a driver at P15 of 30 (docs/career.md's numbers): what the rules leave them. */
test('a Rookie at the back of the points: a season with two retirements costs less than the savings left', () => {
  const clean = ECON.finish - 16 * serviceRate('rookie') - repairQuote({ Engine: 85, GearBox: 92 }, null, 'rookie').total;
  const crash = -16 * serviceRate('rookie') - recoveryOf('rookie') - repairQuote({ Engine: 40, GearBox: 60, Radiator: 30 }, null, 'rookie').total;
  assert.ok(clean > 0, `a clean rally: ${clean}`);
  const left = CAREER.startMoney - PRICES.Peugeot208Rally4;
  assert.ok(3 * clean + 2 * crash > -left, `${3 * clean + 2 * crash} of ${left}`);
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
  // the season ends as its off-season starts (the other rallies settle with nobody in them)
  // (over a few cron runs, each within the free plan's 50 queries: a championship with drivers a run, then the season's own)
  const end = offSeasonOf(seasonAt(NOW)).opens + H;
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
  const spring = seasonByIndex(1).starts;
  licence(db, BEN, 'club', spring + DAY);
  const o = await ok(career(env, BEN, '/api/career', null, spring + 2 * DAY));
  assert.equal(o.me.champ, 'club-h');
  assert.equal(o.me.promo, null);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_contracts WHERE season = 0 AND state = 'active'").get().n, 0, 'the sponsors\' contracts over');
  assert.equal(await endSeason(env, 0, end + 3 * H), false, 'once');
});

test('a tier\'s licence for its cars, no car without the money, Modern and Historic at a season\'s beginning', async () => {
  const { env, db } = setup();
  rookies(db);
  await makeSeason(env, seasonAt(NOW), NOW);
  await ok(career(env, ANN, '/api/career/start', {}));
  db.prepare("UPDATE career_drivers SET champ = 'club-m' WHERE steam_id = ?").run(ANN);
  // a Club car needs the Club licence
  assert.equal((await career(env, ANN, '/api/career/car/buy', { car: 'Peugeot306IIMaxiKitCar' })).status, 403);
  licence(db, ANN, 'club');
  // not the money for it
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', ?, 0)").run(ANN, -CAREER.startMoney - 1000);
  const r = await career(env, ANN, '/api/career/car/buy', { car: 'Peugeot306IIMaxiKitCar' });
  assert.equal(r.status, 402);
  // a tier changes only by promotion and relegation: no tier chosen, no stepping down
  for (const champ of ['national-m', 'rookie-m', 'rookie-h']) {
    const r2 = await career(env, ANN, '/api/career/champ', { champ });
    assert.equal(r2.status, 403, champ);
    assert.match(r2.body.error, /only by promotion/);
  }
  // Modern and Historic switch only at the beginning of a season: the first week, before a rally is started
  let o = await ok(career(env, ANN, '/api/career'));
  assert.deepEqual([o.me.canChange, o.me.switchWindow.open], [['club-h'], true]);
  o = await ok(career(env, ANN, '/api/career/champ', { champ: 'club-h' }));
  assert.equal(o.me.champ, 'club-h');
  const week2 = NOW + WEEK;
  const r3 = await career(env, ANN, '/api/career/champ', { champ: 'club-m' }, week2);
  assert.equal(r3.status, 403);
  assert.match(r3.body.error, /all season/);
  o = await ok(career(env, ANN, '/api/career', null, week2));
  assert.deepEqual([o.me.canChange, o.me.switchWindow.open, o.me.switchWindow.next], [[], false, offSeasonOf(seasonAt(NOW)).opens]);
  // the off-season: open again (for the next season)
  const off = offSeasonOf(seasonAt(NOW)).opens + DAY;
  o = await ok(career(env, ANN, '/api/career/champ', { champ: 'club-m' }, off));
  assert.equal(o.me.champ, 'club-m');
});

test('Modern and Historic: a rally started in the first week closes the switch for the season', async () => {
  const { env, db } = setup();
  rookies(db, ANN);
  await makeSeason(env, seasonAt(NOW), NOW);
  await ok(career(env, ANN, '/api/career/start', { side: 'modern' }));
  await ok(career(env, ANN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  await ok(league(env, ANN, `/api/events/${roundOf(db, 'rookie-m', 1).event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW }));
  const r = await career(env, ANN, '/api/career/champ', { champ: 'rookie-h' });
  assert.equal(r.status, 403);
  assert.deepEqual((await ok(career(env, ANN, '/api/career'))).me.canChange, []);
});

test('the dealer: each model\'s numbered run a season, sold out until the next batch', async () => {
  const { env, db } = setup();
  rookies(db);
  for (const s of [ANN, BEN]) {
    await ok(career(env, s, '/api/career/start', {}));
    db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 1000000, 0)").run(s);
  }
  // (a World car needs the World licence: they have it)
  for (const s of [ANN, BEN]) licence(db, s, 'world');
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
  // the off-season (week 13): next season's batch on sale, from #1
  const off = offSeasonOf(seasonAt(NOW)).opens + DAY;
  o = await ok(career(env, BEN, '/api/career', null, off));
  assert.equal(o.dealer.batch, 'Spring 2027');
  o = await ok(career(env, BEN, '/api/career/car/buy', { car: 'CitroenXsaraWRC' }, off));
  assert.equal(o.cars.find((c) => c.car === 'CitroenXsaraWRC').chassis, '#1 of 8 · Spring 2027');
  // the showroom shows the tier above, locked without its licence
  rookies(db, DRIVERS[2]);
  await ok(career(env, DRIVERS[2], '/api/career/start', {}));
  o = await ok(career(env, DRIVERS[2], '/api/career'));
  const a110 = o.dealer.new.find((c) => c.car === 'AlpineA110');
  assert.deepEqual([a110.licence, a110.locked], ['club', true]);
  assert.equal(o.dealer.new.find((c) => c.car === 'MiniCooperS1275').locked, false);
  assert.match((await career(env, DRIVERS[2], '/api/career/car/buy', { car: 'AlpineA110' })).body.error, /Club licence/);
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
  assert.equal(o.cars[0].chassis, '#1 of 40 · Winter 2027');
  assert.equal(o.auction.recent[0].price, price);
});

test('the auction house: a reserve not met, a lot withdrawn, a car sold to the house, the house\'s weekly lots', async () => {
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
  // (the cron: the lot closed; the house's lots of the week, three a tier)
  assert.equal((await careerTick(env, NOW + DAY + H)).auctions.lots, 15);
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
  assert.equal(o.auction.lots.filter((l) => l.house).length, 16);
  assert.ok(o.auction.lots.filter((l) => l.house && l.tale).length >= 15, 'the house\'s lots, each with its story');
  assert.ok(o.auction.lots.every((l) => l.lo < l.hi && l.start <= l.lo && l.next === l.start));
});

test('groups: a championship of more than 30 split evenly by driver rating; each group its own places, prize money and standings', async () => {
  const { env, db } = setup();
  const many = [...Array(34).keys()].map((i) => sid(100 + i));
  for (const [i, s] of many.entries()) {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, `Racer ${i + 1}`);
    db.prepare('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, ?, 1, 0, 0)').run(s, 2500 - i * 10);
    licence(db, s, 'rookie', NOW - WEEK);
  }
  // joining before the season: one group until 30, then the smallest
  for (const s of many) await ok(career(env, s, '/api/career/start', { side: 'historic' }, EPOCH - DAY));
  assert.deepEqual(db.prepare('SELECT grp, COUNT(*) AS n FROM career_drivers GROUP BY grp ORDER BY grp').all().map((r) => [r.grp, r.n]), [[1, 30], [2, 4]]);
  // the season starts: dealt back and forth by rating, 17 and 17
  assert.equal(await dealSeasonGroups(env, seasonAt(NOW), EPOCH + H), true);
  assert.equal(await dealSeasonGroups(env, seasonAt(NOW), EPOCH + 2 * H), false, 'once a season');
  const grp = (s) => db.prepare('SELECT grp FROM career_drivers WHERE steam_id = ?').get(s).grp;
  assert.deepEqual([grp(many[0]), grp(many[1]), grp(many[2]), grp(many[3])], [1, 2, 2, 1], 'the strongest to each in turn');
  assert.deepEqual(db.prepare('SELECT grp, COUNT(*) AS n FROM career_drivers GROUP BY grp ORDER BY grp').all().map((r) => r.n), [17, 17]);
  // one rally, two drivers of each group: each group's winner is its P1, with the purse of its own small field
  await makeSeason(env, seasonAt(NOW), NOW);
  const ev = roundOf(db, 'rookie-h', 1);
  const four = [many[0], many[1], many[2], many[3]];       // (groups 1, 2, 2, 1)
  for (const [i, s] of four.entries()) {
    await ok(career(env, s, '/api/career/car/buy', { car: 'MiniCooperS1275' }));
    await drive(env, s, ev, 'Mini Cooper S 1275', { timeMs: 200000 + i * 1000 });
  }
  await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), ev.closes + H);
  const pos = (s) => db.prepare('SELECT pos FROM career_results WHERE event_id = ? AND steam_id = ?').get(ev.event_id, s).pos;
  assert.deepEqual(four.map(pos), [1, 1, 2, 2]);
  const prize = (s) => db.prepare("SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'prize'").get(s).amount;
  assert.equal(prize(many[1]), Math.round(purseOf('rookie', 2) * 0.25), 'group B\'s P1: a field of two');
  // the standings: mine is my group's; any group's on the API
  const o = await ok(career(env, many[1], '/api/career', null, ev.closes + H));
  assert.equal(o.me.group, 'B');
  assert.deepEqual(o.standings.map((r) => r.steamId), [many[1], many[2]]);
  assert.deepEqual(o.groups.map((g) => [g.name, g.n]), [['A', 17], ['B', 17]]);
  const a = await ok(career(env, null, '/api/career/standings?champ=rookie-h&group=1', null, ev.closes + H));
  assert.deepEqual([a.group, a.standings.map((r) => r.steamId)], ['A', [many[0], many[3]]]);
  // a driver joining now: the smallest group
  rookies(db, ANN);
  await ok(career(env, ANN, '/api/career/start', { side: 'historic' }, ev.closes + H));
  assert.equal(grp(ANN), 1);
});

test('the calendar feed: a driver\'s championship and its next season, for Google Calendar and Outlook', async () => {
  const { env, db } = setup();
  rookies(db, ANN);
  await ok(career(env, ANN, '/api/career/start', { side: 'historic' }));
  const o = await ok(career(env, ANN, '/api/career'));
  assert.equal(o.calendarLinks.ics, `https://acrdaily.com/career/cal/${ANN}.ics`);
  assert.match(o.calendarLinks.google, /^https:\/\/calendar\.google\.com\/calendar\/r\?cid=webcal%3A%2F%2Facrdaily\.com%2Fcareer%2Fcal%2F/);
  assert.match(o.calendarLinks.outlook, /^https:\/\/outlook\.live\.com\/calendar\/0\/addfromweb\?url=https%3A%2F%2Facrdaily\.com/);
  const url = new URL(`https://acrdaily.com/career/cal/${ANN}.ics?download=1`);
  const r = await careerCalendar(env, url.pathname, url, NOW);
  assert.equal(r.headers.get('Content-Type'), 'text/calendar; charset=utf-8');
  assert.match(r.headers.get('Content-Disposition'), /road-to-pro\.ics/);
  const ics = await r.text();
  assert.match(ics, /X-WR-CALNAME:ACR Daily · Road to Pro · Driver 1 · Historic Trophy A/);
  assert.match(ics, /SUMMARY:Rally 1 · Monte Carlo · Road to Pro · Historic Trophy/);
  assert.match(ics, /SUMMARY:Season Finale · Greece/);
  assert.equal((ics.match(/BEGIN:VEVENT/g) || []).length, calendarEvents(0, 'rookie-h').length);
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
    assert.ok(ROTATIONS[s.quarter].includes(x.rally));
  }
  // Weekend Warriors: no live session, open from its Friday 00:00 to its Monday 00:00 UTC, on the next rally's roads
  const f = plan.filter((x) => x.kind === 'weekend');
  assert.equal(f.length, 1);
  assert.deepEqual([new Date(f[0].opens).getUTCDay(), new Date(f[0].closes).getUTCDay()], [5, 1]);
  assert.equal(f[0].closes - f[0].opens, 3 * DAY);
  assert.equal(f[0].slots, undefined);
  assert.equal(SIDES.weekend.name, 'Weekend Warriors');
  // a test day on the next rally's roads; a sponsor day's sponsor one who looks at the tier
  const t = plan.find((x) => x.kind === 'test');
  assert.equal(t.rally, ROTATIONS[s.quarter][CAREER.rallyWeeks.findIndex((w) => w > t.week)]);
  assert.ok(sideCalendar(s, 0).find((x) => x.kind === 'sponsor').sponsor);
  assert.equal(SPONSORS.find((x) => x.key === sideCalendar(s, 0).find((y) => y.kind === 'sponsor').sponsor).tier, 0);
  // what each pays (× the tier's M): no points, money
  assert.deepEqual(sidePay('test', 'rookie', { finished: true, stagesDone: 3, minLife: 85 }).map((p) => p.amount), [1050, 600]);
  assert.deepEqual(sidePay('test', 'club', { finished: false, stagesDone: 1, minLife: 20 }).map((p) => p.amount), [700]);
  assert.deepEqual(sidePay('fanshow', 'rookie', { finished: true, pos: 2 }).map((p) => p.amount), [700, 700]);
  assert.deepEqual(sidePay('fanshow', 'rookie', { finished: true, pos: 4 }).map((p) => p.amount), [700]);
  assert.deepEqual(sidePay('sponsor', 'national', { finished: true }).map((p) => p.amount), [4800]);
  assert.deepEqual(sidePay('weekend', 'rookie', { finished: true, pos: 1 }).map((p) => p.amount), [400, 1600]);
  assert.deepEqual(sidePay('weekend', 'rookie', { finished: false, pos: null }), []);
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
  for (const x of sideCalendar(s)) {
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
    assert.equal(money(db, ANN), before, 'nothing to pay');
    await drive(env, BEN, ev, 'Peugeot 208 Rally4', { timeMs: 310000, now: open });
    await drive(env, DRIVERS[2], ev, 'Peugeot 208 Rally4', { dnfAfter: 1, damage: { Engine: 10 }, now: open });
    const earned0 = { [ANN]: money(db, ANN), [BEN]: money(db, BEN) };
    await careerTick(env, ev.closes + H);
    const res = Object.fromEntries(db.prepare('SELECT * FROM career_results WHERE event_id = ?').all(ev.event_id).map((r) => [r.steam_id, r]));
    assert.equal(res[ANN].pos, 1);
    assert.equal(res[BEN].pos, 2);
    assert.equal(res[DRIVERS[2]].finished, 0);
    const n = SIDES[x.kind].stages;
    const want = {
      test: { [ANN]: 350 * n, [BEN]: 350 * n + 600 },
      fanshow: { [ANN]: 700 + 1200, [BEN]: 700 + 700 },
      sponsor: { [ANN]: 1200, [BEN]: 1200 },
      weekend: { [ANN]: 400 + 1600, [BEN]: 400 + 1000 },     // (start money, and the purse's 40 % and 25 %)
    }[x.kind];
    assert.equal(res[ANN].earned, want[ANN], x.kind);
    assert.equal(res[BEN].earned, want[BEN], x.kind);
    assert.equal(money(db, ANN) - earned0[ANN], want[ANN]);
    assert.ok(db.prepare(`SELECT 1 FROM career_ledger WHERE steam_id = ? AND kind = 'recovery' AND event_id = ?`).get(DRIVERS[2], ev.event_id),
      'a DNF: the truck paid');
    if (x.kind === 'test') assert.equal(res[DRIVERS[2]].earned, 350, 'a test day: the one stage finished');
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
  assert.ok(evs.every((e) => e.opens === x.opens && e.closes === x.closes && e.season_id === null && JSON.parse(e.stages).length === 4));
  assert.match(evs[0].name, /^Weekend Warriors · /);
});
