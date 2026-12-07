// CAREER (src/careerdata.js, src/careerhooks.js, src/career.js through src/leaguesapi.js) on a real SQLite (schema.sql,
// node:sqlite): the year and the ladder, a season's rounds made (both championships of a tier on the same stages), a
// career started, a car bought, a round driven (the money at the start, the damage kept, the Service Park by the
// minute, the settlement's prize), the refusals, the season's end (promotion with or without the licence, relegation),
// a sanctioned event.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { careerApi, careerTick, endSeason, makeSeason, settleRound, usedListings } from '../src/career.js';
import { CAREER, CHAMPS, champMoved, ECON, entryFee, goalMet, objectiveUnits, PRICES, promotionOf, purseOf, repairQuote,
  roundRep, saleValue, seasonAt, seasonByIndex, serviceRate, slotsOf, slotTries, sponsorOffers, teamOffers, TIERS, weekIndex,
  jobsFor, careerWeather, seeded } from '../src/careerdata.js';
import { LICENCES, testId } from '../src/licences.js';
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
const roundOf = (db, champ, week) => db.prepare(`SELECT r.*, e.stages, e.opens, e.closes, e.name, e.hide, e.rules FROM career_rounds r
  JOIN league_events e ON e.id = r.event_id WHERE r.champ = ? AND r.week = ?`).get(champ, week);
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
/** Every test's gold for a licence (lc_runs). */
function goldLicence(db, s, licId, at = NOW) {
  const lic = LICENCES.find((l) => l.id === licId);
  for (const t of lic.tests) db.prepare('INSERT OR REPLACE INTO lc_runs (test, steam_id, total_ms, at) VALUES (?, ?, ?, ?)').run(testId(lic, t), s, t.gold - 100, at);
}

test('the year: four seasons of 13 weeks, named by the weather; a week\'s index', () => {
  const s = seasonAt(NOW);
  assert.equal(s.name, 'Winter 2027');
  assert.equal(s.week, 1);
  assert.equal(seasonAt(EPOCH + 91 * DAY).name, 'Spring 2027');
  assert.equal(seasonAt(EPOCH + 91 * DAY - 1).week, 13);
  assert.equal(seasonByIndex(4).name, 'Winter 2028');
  assert.equal(seasonByIndex(3).name, 'Autumn 2027');
  assert.equal(weekIndex(NOW + 7 * DAY), 1);
});

test('a round\'s format: the stages over the days, a service each morning and at midday; fewer where the roads run out', () => {
  assert.deepEqual(slotsOf(3, 1).map((s) => [s.day, s.service, s.time]), [[1, true, '08:30'], [1, false, '09:25'], [1, false, '10:20']]);
  assert.deepEqual(slotsOf(8, 2).map((s) => `${s.day}${s.service ? 'S' : ''}${s.time}`),
    ['1S08:30', '109:25', '1S10:50', '111:45', '2S08:30', '209:25', '2S10:50', '211:45']);
  const w = slotTries('world');
  assert.equal(w[0].slots.length, 8);
  assert.equal(w[w.length - 1].slots.length, 3);
  assert.equal(slotTries('world', true)[0].slots.length, 9, 'the Finale: a stage more');
  // no snow outside Winter but in Sweden
  const r = seeded(5);
  for (let i = 0; i < 200; i++) assert.ok(!/Snow|Blizzard/.test(careerWeather('Monte Carlo', 2, r)));
});

test('the money\'s numbers: entry, purse, prizes, service, garage, sale', () => {
  assert.equal(entryFee('rookie'), 500);
  assert.equal(entryFee('world', true), 500 * 16 * 1.5);
  assert.equal(purseOf('rookie', 10), 6000);
  assert.equal(purseOf('rookie', 2), Math.round(6000 * 0.52), 'a small field: less');
  assert.equal(purseOf('club', 10, true), 24000, 'the Finale: double');
  assert.equal(serviceRate('national', 'works'), 100);
  const q = repairQuote({ Engine: 50, GearBox: 90, Radiator: 100 }, null, 'rookie');
  assert.deepEqual(q.lines.map((l) => [l.part, l.cost]), [['Engine', 1200], ['GearBox', 160]]);
  assert.equal(q.total, 1360);
  const ins = repairQuote({ Engine: 50 }, null, 'rookie', 'works', true);
  assert.equal(ins.crew, 360, 'a works crew: 30 % off');
  assert.equal(ins.insurer, Math.round((840 - 150) * 0.75));
  assert.equal(ins.total, 840 - ins.insurer);
  assert.equal(saleValue({ paid: 26000, condition: {}, rounds: 0, source: 'new' }), 20800);
  assert.ok(saleValue({ paid: 26000, condition: { Engine: 20 }, rounds: 20, source: 'new' }) < 15000);
  assert.equal(saleValue({ paid: 0, source: 'rent' }), 0);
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
  assert.equal(roundRep(f), 2 + 3 + 5 + 3);
  const rows = DRIVERS.map((s, i) => ({ steamId: s, rank: i + 1, rounds: i === 6 ? 2 : 5 }));
  const p = promotionOf(rows, 'rookie');
  assert.equal(p.classified.length, 6, 'fewer than 4 rounds: not classified');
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

test('a season\'s rounds: ten championships, 13 weeks, both of a tier on the same stages, hidden, the Finale last', async () => {
  const { env, db } = setup();
  const made = await makeSeason(env, seasonAt(NOW), NOW);
  assert.equal(made, 130);
  assert.equal(await makeSeason(env, seasonAt(NOW), NOW + H), 0, 'once');
  const leagues = db.prepare('SELECT * FROM leagues WHERE career IS NOT NULL').all();
  assert.equal(leagues.length, 10);
  assert.ok(leagues.every((l) => l.official === 1 && l.unlisted === 1 && l.public === 0 && l.owner === 'acr-daily'));
  for (const t of TIERS) {
    const [m, h] = CHAMPS.filter((c) => c.tier === t.id).map((c) => c.key);
    for (let w = 1; w <= 13; w++) {
      const a = roundOf(db, m, w), b = roundOf(db, h, w);
      assert.equal(a.stages, b.stages, `${t.id} week ${w}: the same stages`);
      assert.equal(a.opens, EPOCH + (w - 1) * WEEK);
      assert.equal(a.closes - a.opens, WEEK);
    }
    assert.match(roundOf(db, m, 13).name, /^Season Finale · /);
    assert.equal(JSON.parse(roundOf(db, m, 1).stages).length <= t.format.stages, true);
    assert.deepEqual(JSON.parse(roundOf(db, m, 1).hide), { weather: true, times: false, stages: true });
  }
  const winter = db.prepare(`SELECT e.rally FROM league_events e JOIN career_rounds r ON r.event_id = e.id WHERE r.champ = 'rookie-m' ORDER BY r.week`).all();
  assert.deepEqual(winter.map((r) => r.rally).slice(0, 2), ['Monte Carlo', 'Sweden']);
  assert.equal(JSON.parse(roundOf(db, 'world-m', 13).stages).length, 9, 'Monte Carlo has the roads for the whole Finale');
  const ev = roundOf(db, 'rookie-h', 1);
  assert.deepEqual(JSON.parse(ev.rules).damage, true);
});

test('a career: started, a car bought, a round driven (money, damage, service), settled', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  const o = await ok(career(env, ANN, '/api/career/start', { side: 'modern' }));
  assert.equal(o.me.champ, 'rookie-m');
  assert.equal(o.me.money, CAREER.startMoney);
  assert.equal(o.round.week, 1);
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
  assert.equal(mine.budget.fee, 500);
  assert.equal(mine.budget.perMin, 50);
  assert.equal(mine.budget.canEnter, true);
  assert.equal(mine.career.carId, 'Peugeot208Rally4');
  // another car: refused
  r = await league(env, ANN, `/api/events/${ev.event_id}/start`, { car: 'Mini Cooper S 1275', at: NOW });
  assert.notEqual(r.body.started, true);
  // driven: the entry paid, the engine hurt at SS1's finish, 6 minutes of service before SS2... (rookie: SS1 only)
  await ok(league(env, ANN, `/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW }));
  assert.equal(money(db, ANN), CAREER.startMoney - PRICES.Peugeot208Rally4 - 500);
  await ok(league(env, ANN, `/api/events/${ev.event_id}/stage`, { no: 0, timeMs: 300000, penaltyMs: 0, damage: { Engine: 62.5, Radiator: 80 } }));
  let car = db.prepare('SELECT * FROM career_cars WHERE steam_id = ?').get(ANN);
  assert.deepEqual(JSON.parse(car.condition), { Engine: 62.5, Radiator: 80 });
  assert.equal(car.km, 6);
  assert.equal(car.rounds, 1);
  const rep = await ok(league(env, ANN, `/api/events/${ev.event_id}/repairs`, { no: 0, seconds: 360 }));
  assert.equal(rep.charged, 300);
  assert.equal(rep.budget.kind, 'career');
  assert.equal(money(db, ANN), CAREER.startMoney - PRICES.Peugeot208Rally4 - 500 - 300);
  const again = await ok(league(env, ANN, `/api/events/${ev.event_id}/repairs`, { no: 0, seconds: 360 }));
  assert.equal(money(db, ANN), CAREER.startMoney - PRICES.Peugeot208Rally4 - 800, 'once per service');
  assert.equal(again.charged, 300);
  for (let k = 1; k < 3; k++) {
    await ok(league(env, ANN, `/api/events/${ev.event_id}/begin`, { no: k, at: NOW + k }));
    await ok(league(env, ANN, `/api/events/${ev.event_id}/stage`, { no: k, timeMs: 300000, penaltyMs: 0, damage: { Engine: 60 } }));
  }
  car = db.prepare('SELECT * FROM career_cars WHERE steam_id = ?').get(ANN);
  assert.deepEqual(JSON.parse(car.condition), { Engine: 60 }, 'the radiator mended at the park');
  // Ben drives it too and retires
  await ok(career(env, BEN, '/api/career/start', { side: 'modern' }));
  await ok(career(env, BEN, '/api/career/car/rent', { car: 'Peugeot208Rally4' }));
  const before = money(db, BEN);
  await drive(env, BEN, ev, 'Peugeot 208 Rally4', { dnfAfter: 1, damage: { Engine: 0 } });
  assert.equal(money(db, BEN), before - 500 - 1560 - 300, 'the entry, the rent (6 %), the truck');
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
  assert.equal(money(db, ANN), CAREER.startMoney - PRICES.Peugeot208Rally4 - 800 + res[0].earned);
  assert.equal(db.prepare('SELECT rep FROM career_drivers WHERE steam_id = ?').get(ANN).rep, 2 + 3 + 5 + 5 + 3);
  me = await ok(career(env, ANN, '/api/career', null, after));
  assert.match(me.news[0].text, /Round 1 · Monte Carlo: P1 of 1/);
  assert.equal(me.calendar[0].me.pos, 1);
  assert.equal(me.standings[0].me, true);
  // the garage: the engine put back to new
  const q = me.cars[0].repair.total;
  me = await ok(career(env, ANN, '/api/career/car/repair', { id: car.id }, after));
  assert.deepEqual(me.cars[0].condition, {});
  assert.equal(me.money.ledger[0].amount, -q);
});

test('a sponsor and a works team pay; the team\'s budget pays first', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  let o = await ok(career(env, ANN, '/api/career/start', { side: 'modern' }));
  const offer = o.deals.sponsorOffers[0];
  assert.ok(offer, 'an offer');
  o = await ok(career(env, ANN, '/api/career/sign', { kind: 'sponsor', key: offer.key }));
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
  assert.equal(team.s, -500);
  await careerTick(env, ev.closes + H);
  const kinds = db.prepare('SELECT kind FROM career_ledger WHERE steam_id = ? AND event_id = ? AND amount > 0').all(ANN, ev.event_id).map((r) => r.kind);
  for (const k of ['startmoney', 'prize', 'retainer', 'salary']) assert.ok(kinds.includes(k), `${k} in ${kinds}`);
});

test('the season\'s end: prizes, the top 20 % up (with the licence), a promotion waiting for its licence', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  for (const s of DRIVERS) {
    await ok(career(env, s, '/api/career/start', { side: 'historic' }));
    await ok(career(env, s, '/api/career/car/buy', { car: 'MiniCooperS1275' }));
  }
  // Ann has the Club licence, Ben hasn't; four rounds each, in the order of their number
  goldLicence(db, ANN, 'club');
  for (let w = 1; w <= 4; w++) {
    const ev = roundOf(db, 'rookie-h', w);
    const t = ev.opens + H;
    for (const [i, s] of DRIVERS.entries()) await drive(env, s, ev, 'Mini Cooper S 1275', { timeMs: 200000 + i * 5000, now: t });
  }
  // the season ends (the other rounds settle with nobody in them)
  const end = seasonAt(NOW).ends + H;
  const r = await careerTick(env, end);
  assert.equal(r.ended, true, JSON.stringify(r));
  const d = (s) => db.prepare('SELECT * FROM career_drivers WHERE steam_id = ?').get(s);
  assert.equal(d(ANN).champ, 'club-h', 'the champion, licensed: up');
  assert.equal(d(BEN).champ, 'rookie-h', 'P2, no licence: waiting');
  assert.deepEqual(JSON.parse(d(BEN).promo), { to: 'club-h', until: 1 });
  const seasons = db.prepare('SELECT * FROM career_seasons ORDER BY pos').all();
  assert.deepEqual(seasons.slice(0, 2).map((x) => x.outcome), ['up', 'waiting']);
  assert.ok(db.prepare("SELECT 1 FROM league_members m JOIN leagues l ON l.id = m.league_id WHERE l.career = 'club-h' AND m.steam_id = ?").get(ANN));
  assert.ok(!db.prepare("SELECT 1 FROM league_members m JOIN leagues l ON l.id = m.league_id WHERE l.career = 'rookie-h' AND m.steam_id = ?").get(ANN));
  const prize = db.prepare("SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'season'").get(ANN);
  assert.equal(prize.amount, 10000);
  assert.equal(db.prepare("SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'promotion'").get(ANN).amount, 10000 * 2);
  // Ben earns the licence in the new season's first weeks: up at once
  goldLicence(db, BEN, 'club', end + DAY);
  const o = await ok(career(env, BEN, '/api/career', null, end + 2 * DAY));
  assert.equal(o.me.champ, 'club-h');
  assert.equal(o.me.promo, null);
  assert.equal(await endSeason(env, 0, end + 3 * H), false, 'once');
});

test('relegation, the overdraft and its interest, refusals', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  await ok(career(env, ANN, '/api/career/start', {}));
  db.prepare("UPDATE career_drivers SET champ = 'club-m' WHERE steam_id = ?").run(ANN);
  // spent it all: a car bought with the overdraft is refused, an entry still allowed down to -€4,000 × M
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

test('the used lot: the same three cars all week, each sold once', async () => {
  const { env, db } = setup();
  await ok(career(env, ANN, '/api/career/start', {}));
  const lot = usedListings(ANN, weekIndex(NOW), 'rookie');
  assert.deepEqual(lot, usedListings(ANN, weekIndex(NOW), 'rookie'));
  assert.ok(lot.every((u) => u.condition.Engine >= 70 && u.condition.Engine <= 90));
  const o = await ok(career(env, ANN, '/api/career/car/used', { n: 0 }));
  assert.equal(o.cars[0].source, 'used');
  assert.equal(o.me.money, CAREER.startMoney - lot[0].price);
  assert.equal((await career(env, ANN, '/api/career/car/used', { n: 0 })).status, 409);
  assert.ok(o.dealer.used[0].sold);
  db.prepare('UPDATE career_drivers SET car_id = NULL').run();
  const sold = await ok(career(env, ANN, '/api/career/car/sell', { id: o.cars[0].id }));
  assert.equal(sold.cars.length, 0);
  assert.ok(sold.me.money > CAREER.startMoney - lot[0].price);
});

test('a sanctioned event: by its organizer before it opens, the tier\'s cars and stages; its prize from the career\'s fees', async () => {
  const { env, db } = setup();
  db.prepare("INSERT INTO leagues (id, name, owner, code, created, kind, public) VALUES ('rl000001', 'Rally', ?, 'CODE2345', 0, 'event', 1)").run(DRIVERS[6]);
  const stages = JSON.parse(JSON.stringify(ROUTES.filter((r) => r.track.startsWith('Greece')).slice(0, 4)
    .map((r, k) => ({ track: r.track, day: 1, service: k === 0, weather: 'Clear', time: `0${8 + k}:00` }))));
  const evId = Number(db.prepare(`INSERT INTO league_events (league_id, name, rally, car_class, rules, stages, opens, closes, created)
    VALUES ('rl000001', 'Acropolis Sprint', 'Greece', 'Rally4', ?, ?, ?, ?, 0)`).run(JSON.stringify({ damage: true }), JSON.stringify(stages),
    NOW + DAY, NOW + 3 * DAY).lastInsertRowid);
  assert.equal((await career(env, ANN, '/api/career/sanction', { eventId: evId, tier: 'rookie' })).status, 403);
  assert.match((await career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, tier: 'club' })).body.error, /cars only/);
  assert.match((await career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, tier: 'rookie', fee: 5000 })).body.error, /fee/);
  // the event page's box (GET): not yet, each tier's needs; sanctioned, taken back, sanctioned again
  let g = await ok(career(env, DRIVERS[6], `/api/career/sanction?eventId=${evId}`));
  assert.equal(g.sanctioned, null);
  assert.deepEqual(g.tiers[0], { id: 'rookie', name: 'Rookie', classes: ['Rally4', 'H3'], stages: 3, maxFee: 1000 });
  await ok(career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, tier: 'rookie', fee: 200 }));
  assert.deepEqual((await ok(career(env, DRIVERS[6], `/api/career/sanction?eventId=${evId}`))).sanctioned, { tier: 'rookie', fee: 200 });
  assert.equal((await career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, tier: 'rookie', fee: 300 })).status, 409, 'once');
  assert.equal((await career(env, ANN, '/api/career/sanction', { eventId: evId, remove: true })).status, 403);
  await ok(career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, remove: true }));
  g = await ok(career(env, DRIVERS[6], `/api/career/sanction?eventId=${evId}`));
  assert.equal(g.sanctioned, null);
  await ok(career(env, DRIVERS[6], '/api/career/sanction', { eventId: evId, tier: 'rookie', fee: 300 }));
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
