// CAREER (src/careerdata.js, src/careerhooks.js, src/career.js through src/leaguesapi.js) on a real SQLite (schema.sql,
// node:sqlite): the year and the ladder, a season's five rallies made (one route, each tier its first 8 to 20 stages,
// both championships of a tier the same), a career started (with the Rookie licence), a car bought, a rally driven (the
// money at the start, the damage kept, the Service Park by the minute, the settlement's prize), the refusals, the
// season's end (promotion with or without the licence, relegation); ROAD TO PRO's 13-week seasons, the one-day Finale,
// the best 4 of 5, the groups, the sponsor market, the press and the calendar feed.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { careerApi, careerLeagues, careerTick, closePress, dealSeasonGroups, drawRally, endSeason, makeSeason, settleRound, vacancyStmts } from '../src/career.js';
import { CAREER, CHAMPS, champMoved, dealGroups, dealSeason, ECON, entryFee, estimateOf, finaleSlots, FINALE_POINTS, goalMet, groupsFor,
  guidePrice, houseLots, inOffSeason, matchPitches, objectiveUnits, offSeasonOf, pitchScore, pitchWindow, PRICES, promotionOf,
  purseOf, rallyAt, rallyWindow, repairQuote, roundRep, routeLoops, routeSlots, runOf, seasonAt, seasonByIndex, serviceRate, slotsOf,
  sponsorTerms, teamOffers, TIERS, weekIndex, jobsFor, careerWeather, seeded, ROTATIONS, OFF_WEEKS, sideCalendar, sideName, sidePay,
  sideRep, SIDES, SPONSORS, PYRAMID, shareOf, START_MONEY, HISTORIC } from '../src/careerdata.js';
import { applyAnswers, contextsOf, QUESTIONS, roundQuestions } from '../src/careerpress.js';
import { calendarEvents, careerCalendar, icsOf } from '../src/careercal.js';
import { makeSides } from '../src/careersides.js';
import { customSeries, liveApi, publish } from '../src/liverallies.js';
import { catalog } from '../src/leagues.js';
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
  // week 13: the off-season, deals for the next season; the sponsor pitch windows
  const off = offSeasonOf(s);
  assert.deepEqual([off.opens, off.closes], [EPOCH + 12 * WEEK, s.ends]);
  assert.ok(inOffSeason(s, off.opens + DAY) && !inOffSeason(s, off.opens - 1));
  assert.deepEqual([dealSeason(s, NOW), dealSeason(s, off.opens + DAY)], [0, 1]);
  assert.deepEqual((({ season, win }) => ({ season, win }))(pitchWindow(off.opens + DAY)), { season: 1, win: 0 });
  assert.deepEqual((({ season, win }) => ({ season, win }))(pitchWindow(EPOCH + 5 * WEEK + DAY)), { season: 0, win: 1 });
  assert.deepEqual((({ season, win, closes }) => ({ season, win, closes }))(pitchWindow(EPOCH - 20 * DAY)), { season: 0, win: 0, closes: EPOCH });
  assert.equal(pitchWindow(NOW), null);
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
  assert.deepEqual(FINALE_POINTS.table, [38, 27, 23, 18, 15, 12, 9, 6, 3, 2], 'the Finale\'s points x1.5');
  // no snow outside Winter but in Sweden
  const rand = seeded(5);
  for (let i = 0; i < 200; i++) assert.ok(!/Snow|Blizzard/.test(careerWeather('Monte Carlo', 2, rand)));
});

test('the money\'s numbers: entry, purse, prizes, service, garage, sale', () => {
  assert.equal(entryFee('rookie'), 1200);
  assert.equal(entryFee('world', true), 1200 * 16 * 1.5);
  assert.equal(purseOf('rookie', 10), 15000);
  assert.equal(purseOf('rookie', 2), Math.round(15000 * 0.52), 'a small field: less');
  assert.equal(purseOf('club', 10, true), 60000, 'the Finale: double');
  // a sponsor's retainer by the image's fit: x0.8 to x1.2
  const kestrel = SPONSORS.find((x) => x.key === 'kestrel');
  assert.deepEqual([0, 50, 100].map((fit) => sponsorTerms(kestrel, 'rookie', fit).retainer), [600, 750, 900]);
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
  assert.equal(houseLots(3, 'club').length, 3);
  assert.ok(houseLots(3, 'club').every((l) => ['barn', 'writeoff', 'works', 'privateer'].includes(l.persona)), 'each lot its story');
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
  assert.deepEqual(TIERS.map((t) => groupsFor(400, t.id)), [14, 8, 4, 2, 1], 'Rookie as many as it takes; the rest their own');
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
  assert.deepEqual(teamOffers(ANN, 0, 'rookie-m', 0, null), [], 'nobody yet');
  const t = teamOffers(ANN, 0, 'rookie-m', 30, null);
  assert.ok(t.length && t.every((o) => o.key === 'arden' && o.type === 'supported'), 'Peugeot\'s team for a 208 driver');
  assert.equal(jobsFor(3, 'club').length, 3);
  assert.equal(jobsFor(3, 'club')[0].pay % 2, 0, '× the tier');
});

test('ROAD TO PRO\'s rules: groups dealt evenly, a pitch\'s score, the sponsor market\'s stable match, interviews, the calendar', () => {
  // groups: 30 at most, dealt back and forth by rating so each is as strong as the others
  assert.deepEqual([1, 30, 31, 60, 61, 70].map(groupsFor), [1, 1, 2, 2, 3, 3]);
  const g = dealGroups(['a', 'b', 'c', 'd', 'e', 'f', 'g'], 3);
  assert.deepEqual(['a', 'b', 'c', 'd', 'e', 'f', 'g'].map((x) => g.get(x)), [1, 2, 3, 3, 2, 1, 1]);
  const sizes = [...dealGroups([...Array(70).keys()].map(String)).values()].reduce((m, k) => ({ ...m, [k]: (m[k] || 0) + 1 }), {});
  assert.deepEqual(sizes, { 1: 23, 2: 23, 3: 24 });
  // a pitch: 40 % results, 30 % reputation, 30 % the image's fit; a Sponsor Day +15
  assert.equal(pitchScore({ pos: 1, field: 24, rep: 100, fit: 100 }), 100);
  assert.equal(pitchScore({ pos: 24, field: 24, rep: 0, fit: 0 }), 0);
  assert.equal(pitchScore({ rep: 0, fit: 50 }), 35, 'no results yet: 50');
  assert.equal(pitchScore({ pos: 7, field: 24, rep: 34, fit: 68 }), 60, 'the design\'s example');
  assert.equal(pitchScore({ rep: 0, fit: 50, sponsorDay: true }), 50);
  // the match: each brand keeps its best pitches for its seats; a driver gets their first choice that will have them
  const P = (sid, brand, pref, score) => ({ sid, brand, pref, score });
  const won = matchPitches([P('a', 'k', 1, 90), P('a', 'h', 2, 90), P('b', 'k', 1, 80), P('c', 'k', 1, 70), P('c', 'h', 2, 70), P('d', 'h', 1, 60)],
    new Map([['k', 2], ['h', 1]]), new Map([['a', 1], ['b', 1], ['c', 1], ['d', 1]]));
  assert.deepEqual(won.map((w) => `${w.sid}:${w.brand}`).sort(), ['a:k', 'b:k', 'c:h']);
  const two = matchPitches([P('a', 'k', 1, 90), P('a', 'h', 2, 90), P('b', 'h', 1, 50)], new Map([['k', 1], ['h', 2]]), new Map([['a', 2], ['b', 1]]));
  assert.deepEqual(two.map((w) => `${w.sid}:${w.brand}`).sort(), ['a:h', 'a:k', 'b:h'], 'two slots: two brands');
  // the press: questions picked for how it went, the same on every look; answers move the image, "no comment" costs
  assert.deepEqual(contextsOf({ finished: true, pos: 1 }), ['win']);
  assert.deepEqual(contextsOf({ finished: false }, { finale: true }), ['dnf', 'finale']);
  assert.deepEqual(contextsOf({ finished: true, pos: 6, finishers: 20, rivalBeaten: true }, { rival: 'Ben' }), ['points', 'rivalBeat']);
  const qs = roundQuestions('x', ['win', 'rivalBeat'], { rally: 'Wales', rival: 'Ben', rivalSid: BEN });
  assert.equal(qs.length, 3);
  assert.deepEqual(qs, roundQuestions('x', ['win', 'rivalBeat'], { rally: 'Wales', rival: 'Ben', rivalSid: BEN }));
  assert.ok(QUESTIONS[qs[0].id].when.includes('win') && QUESTIONS[qs[1].id].when.includes('rivalBeat'));
  const a = applyAnswers({ showman: 50, professional: 50, fans: 50 }, qs, [0, 0, -1]);
  assert.ok(a.image.showman > 50, JSON.stringify(a));
  assert.equal(a.rival, BEN, 'the rival called out');
  assert.equal(a.quotes.length, 2);
  assert.deepEqual(applyAnswers({ showman: 99, professional: 0, fans: 1 }, [{ id: 'med1', ctx: {} }], [0]).image.showman, 100, 'at most 100');
  assert.equal(applyAnswers({ showman: 50, professional: 50, fans: 1 }, [{ id: 'med1', ctx: {} }], []).image.fans, 0, 'no comment');
  // the calendar: the season's five rallies, its side events, the friendly's two sessions, the pitch window, the off-season
  const ev = calendarEvents(0, 'rookie-m');
  assert.equal(ev.filter((x) => x.uid.startsWith('rally-0-')).length, 5);
  assert.equal(ev.filter((x) => x.uid.startsWith('rally-1-')).length, 5, 'and the next season\'s');
  assert.match(ev.find((x) => x.uid === 'rally-0-5').about, /4 stages for the Rookie tier/);
  assert.ok(ev.some((x) => x.uid.startsWith('friendly-0-')) && ev.some((x) => x.uid === 'off-0') && ev.some((x) => x.uid === 'pitch-0-1'));
  const ics = icsOf(ev, 'ACR Daily · Road to Pro', NOW);
  assert.match(ics, /^BEGIN:VCALENDAR\r\n/);
  assert.match(ics, /DTSTART:20270105T000000Z/);
  assert.match(ics, /TRIGGER;RELATED=END:-P1D/);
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
  assert.deepEqual(JSON.parse(roundOf(db, 'rookie-m', 1).rules).damage, true);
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

test('a career: started (no licence needed), a car bought, a rally driven (money, damage, service), settled', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  // no licence needed (the user, 14 Dec 2026): 14 of the Rookie tests medalled before the career pay nothing
  licence(db, ANN, 'rookie');
  db.prepare('DELETE FROM lc_runs WHERE steam_id = ? AND test = (SELECT MIN(test) FROM lc_runs WHERE steam_id = ?)').run(ANN, ANN);
  const none = await ok(career(env, ANN, '/api/career'));
  assert.deepEqual(none.licence, { id: 'rookie', medalled: 14, golds: 0, total: 15, earned: false });
  const o = await ok(career(env, ANN, '/api/career/start', { side: 'modern' }));
  assert.equal(o.me.champ, 'rookie-m');
  assert.equal(o.me.money, CAREER.startMoney, 'the medals before the career: no licence money');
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
  assert.equal(money(db, BEN), before - 1200 - 2000 - 500, 'the entry, the rent (10 %), the truck');
  // the round closes: settled by the cron
  const after = ev.closes + H;
  const t = await careerTick(env, after);
  assert.equal(t.settled >= 2, true);
  const res = db.prepare('SELECT * FROM career_results WHERE event_id = ? ORDER BY steam_id').all(ev.event_id);
  assert.equal(res[0].pos, 1);
  assert.equal(res[0].finished, 1);
  assert.equal(res[1].finished, 0);
  const purse = purseOf('rookie', 1);
  assert.equal(res[0].earned, ECON.startMoney + Math.round(purse * 0.25) + 300, 'start money, P1\'s prize, the backer');
  assert.equal(res[1].earned, 300, 'retired: the backer still pays');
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
  // the press after the rally (and the media day from the start): a win's questions; answered, the image moves, the
  // quotes public; Ben, called out, is told
  const press = me.press.open.find((p) => p.kind === 'round');
  assert.ok(press, JSON.stringify(me.press));
  assert.equal(press.title, 'After Rally 1 · Monte Carlo');
  assert.equal(press.questions.length, 3);
  assert.ok(db.prepare("SELECT 1 FROM career_press WHERE steam_id = ? AND kind = 'media'").get(ANN), 'the media day, made as the career started');
  const pick = press.questions.map((x) => { const i = x.answers.findIndex((a) => a.rival); return i >= 0 ? i : 0; });
  me = await ok(career(env, ANN, '/api/career/press', { id: press.id, answers: pick }, after));
  assert.ok(!me.press.open.some((p) => p.id === press.id));
  assert.ok(me.me.image.showman > 50, JSON.stringify(me.me.image));
  assert.ok(me.press.quotes.length >= 2);
  assert.equal((await career(env, ANN, '/api/career/press', { id: press.id, answers: pick }, after)).status, 409, 'once');
  const quotes = await ok(career(env, null, `/api/career/quotes?sid=${ANN}`, null, after));
  assert.ok(quotes.quotes.length >= 2 && quotes.quotes[0].name === 'Driver 1');
  if (pick.some((i, k) => press.questions[k].answers[i].rival)) {
    assert.match((await ok(career(env, BEN, '/api/career', null, after))).news[0].text, /Driver 1 called you out/);
    assert.equal(db.prepare('SELECT rival FROM career_drivers WHERE steam_id = ?').get(ANN).rival, BEN);
  }
  // not answered by its close: "no comment"
  const fans = db.prepare('SELECT fans FROM career_drivers WHERE steam_id = ?').get(BEN).fans;
  const benPress = db.prepare("SELECT * FROM career_press WHERE steam_id = ? AND kind = 'round'").get(BEN);
  assert.ok(benPress);
  await closePress(env, benPress.closes + H);
  assert.ok(db.prepare('SELECT done FROM career_press WHERE id = ?').get(benPress.id).done);
  assert.ok(db.prepare('SELECT fans FROM career_drivers WHERE steam_id = ?').get(BEN).fans <= fans - 5, '"no comment"s cost');
});

/** D1's free plan: 50 queries a request at most (test/faked1.mjs). */
async function within50(count, p) {
  const q = count.queries;
  const r = await p;
  assert.ok(count.queries - q < 50, `${count.queries - q} D1 queries`);
  return r;
}

test('the sponsor market: pitches in the pre-season window, the brand\'s seats to the best pitches; a works team; the team\'s budget pays first', async () => {
  const { env, db, count } = setup();
  rookies(db);
  // before the first season: the pre-season window is open; four drivers of the Junior Rally Cup pitch
  const PRE = EPOCH - 3 * DAY;
  const [, , CAL, DAN] = DRIVERS;
  for (const s of [ANN, BEN, CAL, DAN]) await ok(career(env, s, '/api/career/start', { side: 'modern' }, PRE));
  let o = await ok(career(env, ANN, '/api/career', null, PRE));
  assert.equal(o.market.window.win, 0);
  assert.equal(o.market.backer.retainer, 300);
  const halden = o.market.brands.find((b) => b.key === 'halden');
  assert.deepEqual([halden.seats, halden.taken, halden.wants], [2, 0, 'professional']);
  assert.ok(!o.market.brands.some((b) => b.key === 'granite'), 'Granite Bank: National and up');
  assert.equal((await career(env, ANN, '/api/career/pitch', { brands: ['nordlys'] }, PRE)).status, 403, 'Nordlys: reputation 10');
  assert.equal((await career(env, ANN, '/api/career/pitch', { brands: ['halden', 'atlas', 'kestrel', 'bramble'] }, PRE)).status, 400, 'three at most');
  // Ben comes across as a Professional (his interviews): Halden and Atlas want that
  db.prepare('UPDATE career_drivers SET professional = 90 WHERE steam_id = ?').run(BEN);
  await ok(career(env, ANN, '/api/career/pitch', { brands: ['halden', 'bramble'] }, PRE));
  await ok(career(env, BEN, '/api/career/pitch', { brands: ['halden'] }, PRE));
  await ok(career(env, CAL, '/api/career/pitch', { brands: ['halden', 'kestrel'] }, PRE));
  o = await within50(count, ok(career(env, DAN, '/api/career/pitch', { brands: ['halden'] }, PRE)));
  const board = o.market.brands.find((b) => b.key === 'halden');
  assert.equal(board.pitching, 4);
  assert.equal(board.board[0].name, 'Driver 2', 'Ben\'s pitch leads');
  assert.equal(board.board[0].score, pitchScore({ rep: 0, fit: 90 }));
  // the season starts: the groups dealt, then the window closed and the seats given
  await careerTick(env, EPOCH + H);
  await careerTick(env, EPOCH + 2 * H);
  const won = db.prepare("SELECT steam_id, key FROM career_contracts WHERE kind = 'sponsor' AND state = 'active' ORDER BY steam_id").all();
  const by = Object.fromEntries(won.map((c) => [c.steam_id, c.key]));
  // (Ben 47; Ann, Cal and Dan 35 each: Halden's second seat to the first of them to have started; Cal his second choice)
  assert.deepEqual(by, { [ANN]: 'halden', [BEN]: 'halden', [CAL]: 'kestrel' });
  assert.match((await ok(career(env, DAN, '/api/career', null, EPOCH + 3 * H))).news[0].text, /Halden Insurance took other pitches in group A/);
  await makeSeason(env, seasonAt(NOW), NOW);
  const benTerms = JSON.parse(db.prepare("SELECT terms FROM career_contracts WHERE steam_id = ?").get(BEN).terms);
  assert.equal(benTerms.retainer, sponsorTerms(SPONSORS.find((x) => x.key === 'halden'), 'rookie', 90).retainer, 'the retainer by the image\'s fit');
  assert.match((await ok(career(env, BEN, '/api/career', null, EPOCH + 3 * H))).news.map((n) => n.text).join('|'), /Halden Insurance chose you/);
  o = await ok(career(env, ANN, '/api/career', null, NOW));
  assert.equal(o.deals.contracts.length, 1);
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
  for (const k of ['startmoney', 'prize', 'retainer', 'salary', 'backer']) assert.ok(kinds.includes(k), `${k} in ${kinds}`);
});

test('a sponsor\'s warning, then the contract ends: its objective missed rallies running, or the image it wants gone', async () => {
  const { env, db } = setup();
  rookies(db, ANN);
  await makeSeason(env, seasonAt(NOW), NOW);
  await ok(career(env, ANN, '/api/career/start', { side: 'modern' }));
  await ok(career(env, ANN, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  // a Halden contract (no part under 80 %), and an image a long way from Professional
  db.prepare(`INSERT INTO career_contracts (steam_id, kind, key, season, champ, terms, state, signed) VALUES (?, 'sponsor', 'halden', 0, 'rookie-m', ?, 'active', 0)`)
    .run(ANN, JSON.stringify({ obj: 'clean80', goal: { kind: 'noDnf', n: 4 }, retainer: 625, bonus: 1500, goalBonus: 3000 }));
  db.prepare('UPDATE career_drivers SET professional = 20 WHERE steam_id = ?').run(ANN);
  for (const no of [1, 2]) {
    const ev = roundOf(db, 'rookie-m', no);
    await drive(env, ANN, ev, 'Peugeot 208 Rally4', { now: ev.opens + H });
    await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), ev.closes + H);
  }
  const c = db.prepare("SELECT * FROM career_contracts WHERE steam_id = ? AND key = 'halden'").get(ANN);
  assert.equal(c.state, 'dropped', 'warned after the first, ended after the second');
  const news = db.prepare("SELECT text FROM career_news WHERE steam_id = ? AND kind = 'deal' ORDER BY id").all(ANN).map((n) => n.text);
  assert.match(news[0], /a warning\. Your Professional image is down to 20/);
  assert.match(news[1], /has ended your contract/);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_ledger WHERE steam_id = ? AND kind = 'retainer'").get(ANN).n, 2, 'paid what it paid');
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
  // one championship a tier: none chosen, a tier changes only by promotion and relegation
  for (const champ of ['national-m', 'rookie-m']) {
    const r2 = await career(env, ANN, '/api/career/champ', { champ });
    assert.equal(r2.status, 410, champ);
    assert.match(r2.body.error, /only by promotion/);
  }
  const o = await ok(career(env, ANN, '/api/career'));
  assert.deepEqual([o.me.champ, o.me.historic.classes], ['club-m', ['H2']], 'Club: the Kit Car Cup, H2 in the off weeks');
  assert.equal(o.me.canChange, undefined);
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
  // the off-season (week 13): next season's batch on sale, from #1
  const off = offSeasonOf(seasonAt(NOW)).opens + DAY;
  o = await ok(career(env, BEN, '/api/career', null, off));
  assert.equal(o.dealer.batch, 'Spring 2027');
  o = await ok(career(env, BEN, '/api/career/car/buy', { car: 'CitroenXsaraWRC' }, off));
  assert.equal(o.cars.find((c) => c.car === 'CitroenXsaraWRC').chassis, '#1 of 8 · Spring 2027');
  // the showroom: every tier's cars, none locked (a collection: the user, 14 Dec 2026); a Rookie's own tier first
  const C = DRIVERS[2];
  await ok(career(env, C, '/api/career/start', {}));
  o = await ok(career(env, C, '/api/career'));
  assert.ok(o.dealer.new.every((c) => !c.locked));
  assert.ok(['AlpineA110', 'LanciaDeltaS4Evo2', 'CitroenXsaraWRC'].every((k) => o.dealer.new.some((c) => c.car === k)), 'every tier');
  assert.equal(o.dealer.new[0].tier, 'rookie');
  // a collection car: bought, never the active car; renting is for racing only
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 100000, 0)").run(C);
  o = await ok(career(env, C, '/api/career/car/buy', { car: 'AlpineA110' }));
  assert.deepEqual(o.cars.map((c) => [c.car, c.active, c.fits]), [['AlpineA110', false, false]]);
  assert.match((await career(env, C, '/api/career/car/rent', { car: 'AlpineA110' })).body.error, /for racing/);
  o = await ok(career(env, C, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  assert.equal(o.cars.find((c) => c.active).car, 'Peugeot208Rally4', 'the championship\'s car is the active one');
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

test('the opening: seeded by driver rating (30 World, 60 Continental...), the start money of the tier; each tier its groups, places, prize money and standings', async () => {
  const { env, db, count } = setup();
  const many = [...Array(100).keys()].map((i) => sid(100 + i));
  for (const [i, s] of many.entries()) {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, `Racer ${i + 1}`);
    if (i < 98) db.prepare('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, ?, 1, 0, 0)').run(s, 3000 - i * 10);
  }
  // careers started before the opening: all in Rookie, one group
  for (const s of many) await ok(career(env, s, '/api/career/start', {}, EPOCH - DAY));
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
  // the start money of the tier: the difference paid (a car of its class and four rallies)
  assert.equal(money(db, many[0]), START_MONEY.world);
  assert.equal(money(db, many[40]), START_MONEY.continental);
  assert.equal(money(db, many[99]), CAREER.startMoney);
  assert.ok(db.prepare("SELECT 1 FROM league_members m JOIN leagues l ON l.id = m.league_id WHERE l.career = 'world-m' AND m.steam_id = ?").get(many[0]));
  assert.ok(!db.prepare("SELECT 1 FROM league_members m JOIN leagues l ON l.id = m.league_id WHERE l.career = 'rookie-m' AND m.steam_id = ?").get(many[0]));
  // one Continental rally, two drivers of each group: each group's winner is its P1, with the purse of its own field
  await makeSeason(env, seasonAt(NOW), NOW);
  const ev = roundOf(db, 'continental-m', 1);
  const four = [many[30], many[31], many[32], many[33]];   // (groups 1, 2, 2, 1)
  for (const [i, s] of four.entries()) {
    await ok(career(env, s, '/api/career/car/rent', { car: 'LanciaDeltaIntegraleEvo' }));
    await drive(env, s, ev, 'Lancia Delta HF Integrale Evo', { timeMs: 200000 + i * 1000 });
  }
  await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), ev.closes + H);
  const pos = (s) => db.prepare('SELECT pos FROM career_results WHERE event_id = ? AND steam_id = ?').get(ev.event_id, s).pos;
  assert.deepEqual(four.map(pos), [1, 1, 2, 2]);
  const prize = (s) => db.prepare("SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'prize'").get(s).amount;
  assert.equal(prize(many[31]), Math.round(purseOf('continental', 2) * 0.25), 'group B\'s P1: a field of two');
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

test('the season\'s end in the pyramid: the tier\'s up and down shared out by group, no rally driven at 0 and down, fewer down where seats are empty, empty seats filled from below', async () => {
  const { env, db, count } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  const leagues = await careerLeagues(env, NOW);
  // a World of 30, a Continental of 30 (one group), a National of 12; drivers put there directly
  let n = 0;
  const put = (champ, k, grp = 1) => [...Array(k).keys()].map(() => {
    const s = sid(300 + n++);
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, `P${n}`);
    db.prepare(`INSERT INTO career_drivers (steam_id, champ, rep, crew, insured, started, updated, grp) VALUES (?, ?, 0, 'privateer', 0, ?, ?, ?)`)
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

test('a rented car goes back only with its repairs paid', async () => {
  const { env, db } = setup();
  await ok(career(env, ANN, '/api/career/start', {}));
  let o = await ok(career(env, ANN, '/api/career/car/rent', { car: 'Peugeot208Rally4' }));
  const car = o.cars[0];
  assert.equal(car.source, 'rent');
  db.prepare('UPDATE career_cars SET condition = ? WHERE id = ?').run(JSON.stringify({ Engine: 0 }), car.id);   // (a 2,400 bill)
  // no money for the repairs: it stays
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', ?, 0)").run(ANN, -CAREER.startMoney - 5000);
  const r = await career(env, ANN, '/api/career/car/return', { id: car.id });
  assert.equal(r.status, 402);
  assert.match(r.body.error, /repair it before it goes back: its damage is €2,400/);
  assert.equal(db.prepare('SELECT gone FROM career_cars WHERE id = ?').get(car.id).gone, null);
  // with the money: paid, and back
  db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 10000, 0)").run(ANN);
  const before = money(db, ANN);
  o = await ok(career(env, ANN, '/api/career/car/return', { id: car.id }));
  assert.equal(o.cars.length, 0);
  assert.equal(money(db, ANN), before - 2400);
});

test('empty seats: filled from the top down by the best of the tier below who stayed, each group\'s P1 first', () => {
  const { env } = setup();
  // World 28 (two seats empty), Continental two groups (their P1s, P2s... stayed), National one more
  const dr = (sid0, champ) => ({ steam_id: sid0, champ });
  const drivers = [...[...Array(28).keys()].map((i) => dr(`w${i}`, 'world-m')),
    ...[...Array(6).keys()].map((i) => dr(`c${i}`, 'continental-m')), dr('n0', 'national-m')];
  const finals = [
    { steam_id: 'c0', champ: 'continental-m', pos: 1, grp: 2, outcome: 'stay' }, { steam_id: 'c1', champ: 'continental-m', pos: 1, grp: 1, outcome: 'stay' },
    { steam_id: 'c2', champ: 'continental-m', pos: 2, grp: 1, outcome: 'stay' }, { steam_id: 'c3', champ: 'continental-m', pos: 3, grp: 1, outcome: 'down' },
    { steam_id: 'n0', champ: 'national-m', pos: 1, grp: 1, outcome: 'stay' }];
  const moves = new Map();
  const stmts = vacancyStmts(env, 0, drivers, finals, moves, NOW);
  assert.deepEqual([...moves].filter(([, m]) => m.champ === 'world-m').map(([k]) => k), ['c1', 'c0'], 'the two P1s, group A\'s first');
  assert.equal(moves.get('n0').champ, 'continental-m', 'Continental short of its 60: National\'s best up');
  assert.ok(!moves.has('c3'), 'one going down is not taken');
  assert.equal(stmts.length, 3 * 3, 'a row, the promotion money and the news for each of the three');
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
  assert.match(ics, /X-WR-CALNAME:ACR Daily · Road to Pro · Driver 1 · Junior Rally Cup A/);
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

test('a side event: made a week ahead in every championship, driven in a historic car of the tier\'s class for nothing, paid, never in the standings', async () => {
  const { env, db, count } = setup();
  rookies(db, ANN, BEN, DRIVERS[2]);
  const s = seasonAt(NOW);
  await makeSeason(env, s, NOW);
  for (const who of [ANN, BEN, DRIVERS[2]]) {
    await ok(career(env, who, '/api/career/start', {}));
    await ok(career(env, who, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  }
  // (the off weeks: Rookie's historic class, H3; a Mini of their own, the 208 staying the active car)
  for (const who of [ANN, BEN]) {
    db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 20000, 0)").run(who);
    const o = await ok(career(env, who, '/api/career/car/buy', { car: 'MiniCooperS1275' }));
    assert.equal(o.cars.find((c) => c.active).car, 'Peugeot208Rally4');
  }
  await ok(career(env, DRIVERS[2], '/api/career/car/rent', { car: 'MiniCooperS1275' }));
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
    const cls = db.prepare('SELECT car_class, car_classes FROM league_events WHERE id = ?').get(ev.event_id);
    assert.deepEqual(cls.car_classes ? JSON.parse(cls.car_classes) : [cls.car_class], ['H3'], 'Rookie\'s historic class');
    assert.deepEqual([rules.hardcore, rules.respawn, rules.damage], [true, false, true]);
    if (x.kind === 'sponsor') assert.equal(ev.by, sideCalendar(s, 0).find((y) => y.kind === 'sponsor').sponsor);
    // the overview: its card, open in its week
    const open = x.opens + H;
    const o = await ok(career(env, ANN, '/api/career', null, open));
    const card = o.sides.find((y) => y.kind === x.kind);
    assert.equal(card.eventId, ev.event_id);
    assert.equal(card.status, 'open');
    assert.match(card.pay, /€/);
    // the app's view: the Mini, not the 208
    const evs = (await ok(league(env, ANN, '/api/me/events', null, open))).events;
    assert.equal(evs.find((e) => e.id === ev.event_id).career.carId, 'MiniCooperS1275');
    // Ann finishes with a hurt engine, Ben clean, the third (a rented Mini: its rent) retires after SS1: nothing else to pay
    const before = money(db, ANN), before2 = money(db, DRIVERS[2]);
    await drive(env, ANN, ev, 'Mini Cooper S 1275', { damage: { Engine: 70 }, now: open });
    assert.equal(money(db, ANN), before, 'no entry, crew or premium');
    await drive(env, BEN, ev, 'Mini Cooper S 1275', { timeMs: 310000, now: open });
    await drive(env, DRIVERS[2], ev, 'Mini Cooper S 1275', { dnfAfter: 1, damage: { Engine: 10 }, now: open });
    assert.equal(db.prepare(`SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'rent' AND event_id = ?`).get(DRIVERS[2], ev.event_id).amount,
      -PRICES.MiniCooperS1275 * 0.2, 'a historic car borrowed: 20 % of its price an event (a championship car 10 %)');
    assert.ok(money(db, DRIVERS[2]) < before2);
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
    if (x.kind === 'sponsor') {                         // (the host's pitch: 15 more)
      const me = await ok(career(env, BEN, '/api/career', null, ev.closes + H));
      const host = me.market.brands.find((y) => y.key === ev.by);
      assert.equal(host.score, pitchScore({ rep: me.me.rep, fit: host.fit, sponsorDay: true }), 'the sponsor day\'s host: +15');
    }
  }
  // no points: the championship's standings and calendar have its five rallies only
  const o = await ok(career(env, ANN, '/api/career', null, s.starts + 10 * WEEK));
  assert.equal(o.calendar.length, 5);
  assert.ok(o.standings.every((r) => r.points === 0));
  assert.equal(o.sides.length, 4);
});

test('the weekend friendly: two live sessions a championship, its career drivers in one of them, in a historic car', async () => {
  const { env, db } = setup();
  Object.assign(env, { LIVE_FROM: '2026-11-18', LIVE_PUBLIC: '1' });
  rookies(db, ANN, BEN);
  const s = seasonAt(NOW);
  for (const who of [ANN, BEN]) {
    await ok(career(env, who, '/api/career/start', {}));
    await ok(career(env, who, '/api/career/car/buy', { car: 'MiniCooperS1275' }));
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
  assert.equal((await signup(ANN, sat, 'Mini Cooper S 1275')).status, 200);
  const twice = await signup(ANN, sun, 'Mini Cooper S 1275');
  assert.equal(twice.status, 403);
  assert.match(twice.body.error, /one a weekend/);
  rookies(db, DRIVERS[3]);
  await ok(career(env, DRIVERS[3], '/api/career/start', {}));
  await ok(career(env, DRIVERS[3], '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  assert.match((await signup(DRIVERS[3], sun, 'Peugeot 208 Rally4')).body.error, /historic cars/, 'a historic car first');
  assert.equal((await signup(DRIVERS[5], sun, 'Mini Cooper S 1275')).status, 403, 'not a career driver of it');
  assert.equal((await signup(BEN, sun, 'Mini Cooper S 1275')).status, 200);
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

test('licences: none needed; every medal pays once while the career is on, a better one the difference, x the licence\'s tier', async () => {
  const { env, db } = setup();
  // the Rookie licence in bronze before the career: kept as it starts, pays nothing
  licence(db, ANN, 'rookie', NOW - WEEK);
  await ok(career(env, ANN, '/api/career/start', {}));
  const start = money(db, ANN);
  assert.equal(start, CAREER.startMoney);
  const gold = (licId, n, at) => {
    const lic = LICENCES.find((l) => l.id === licId), t = lic.tests[n];
    db.prepare('INSERT OR REPLACE INTO lc_runs (test, steam_id, total_ms, at) VALUES (?, ?, ?, ?)').run(testId(lic, t), ANN, medalTimes(t).gold - 100, at);
  };
  // a Rookie test from bronze to gold: silver's and gold's steps (150 + 250, x1)
  gold('rookie', 0, NOW + H);
  await ok(career(env, ANN, '/api/career', null, NOW + 2 * H));
  const m = ECON.licenceMedals;
  assert.equal(money(db, ANN) - start, m.gold - m.bronze);
  // the Club licence in bronze, by a Rookie: its 15 medals and the licence at the Club's M (2: no cap by the driver's tier)
  licence(db, ANN, 'club', NOW + 3 * H);
  await ok(career(env, ANN, '/api/career', null, NOW + 4 * H));
  const club = LICENCES.find((l) => l.id === 'club').tests.length;
  const all = m.gold - m.bronze + 2 * (club * m.bronze + ECON.licence);
  assert.equal(money(db, ANN) - start, all);
  // once each
  await ok(career(env, ANN, '/api/career', null, NOW + 5 * H));
  assert.equal(money(db, ANN) - start, all);
  // no medal from before pays, the Rookie licence held before neither
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_ledger WHERE steam_id = ? AND ref LIKE 'bronze:rookie-%'").get(ANN).n, 0);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_ledger WHERE steam_id = ? AND ref = 'licence:rookie'").get(ANN).n, 0);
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
  assert.deepEqual(mine.entry.superrallyOffer, { at: 4, minutes: 30, park: false });
  const r = await ok(league(env, ANN, `/api/events/${ev.event_id}/superrally`, {}));
  assert.deepEqual([r.status, r.done, r.superrally], ['running', 4, 4]);
  assert.equal(r.damage.no, 3, 'the car as the retirement left it, put on at SS5\'s park (the app\'s leagues.recover)');
  mine = (await ok(league(env, ANN, '/api/me/events'))).events.find((e) => e.id === ev.event_id);
  assert.deepEqual([mine.entry.status, mine.entry.done, mine.entry.superrally, mine.entry.superrallyOffer], ['running', 4, 4, undefined]);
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
  assert.equal(ann.superrally, 4);
  const missed = 3 * 30 * 60000;
  const own = 190000 + [4, 5, 6, 7].reduce((a, k) => a + 190000 + k * 1000, 0);
  assert.equal(ann.totalMs, own + missed);
  assert.deepEqual([ben.rank, ann.rank], [1, 2], 'ranked with the finishers by total');
  assert.ok([1, 2, 3].every((k) => ann.stages[k].superrally && ann.stages[k].pos == null));
  // settled: a finisher's money and points (P2)
  await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), ev.closes + H);
  const res = db.prepare('SELECT pos FROM career_results WHERE event_id = ? AND steam_id = ?').get(ev.event_id, ANN);
  assert.equal(res.pos, 2);
  assert.ok(db.prepare("SELECT 1 FROM career_ledger WHERE steam_id = ? AND kind = 'startmoney'").get(ANN));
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
  assert.deepEqual(mine.entry.superrallyOffer, { at: 7, minutes: 30, park: true });
  const b = await ok(league(env, BEN, `/api/events/${ev.event_id}/superrally`, {}));
  assert.deepEqual([b.done, b.damage.no], [7, 6]);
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
