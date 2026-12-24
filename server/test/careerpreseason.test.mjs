// THE PRESEASON (src/careerpreseason.js, src/careerdata.js PRESEASON; the user, 21 Dec 2026): one 8-stage rally before
// the first season, Sweden 4, Alsace 3, Greece's longest road the Power Stage, its Service Parks of the game's own
// lengths, open 21 Dec to 1 Jan; every career driver in a Peugeot 208 Rally4 lent for it, repairs and truck free; paid for the
// finish, the top 100 and the Power Stage's top 20; no savings until the first season's seeding pays them.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { careerApi, careerTick, dealSeasonGroups } from '../src/career.js';
import { CAREER, PRESEASON, preseasonPay, seasonAt } from '../src/careerdata.js';
import { preseasonStages } from '../src/careerpreseason.js';
import { catalog } from '../src/leagues.js';
import { routesRows } from '../src/leaguesapi.js';
import { MENU_NAMES } from '../src/stages.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, DAY = 24 * H;
const EPOCH = CAREER.epoch;
const NOW = Date.UTC(2026, 11, 22, 12);                // Tue 22 Dec 2026, 12:00: the preseason open
const RALLY_OF = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
const ROUTES = Object.entries(MENU_NAMES).map(([id, name]) => ({ track: `${RALLY_OF[id.match(/^[A-Z][a-z]+(?:Carlo)?/)[0]]} ${name}`,
  stage_id: id, length: 6000 }));
const [ANN, BEN, CAL, DAN] = [1, 2, 3, 4].map((n) => sid(n));
const NAMES = { [ANN]: 'Ann', [BEN]: 'Ben', [CAL]: 'Cal', [DAN]: 'Dan' };
const UA = { 'User-Agent': 'ACR-Daily/0.2.12 public' };

function setup() {
  const f = fakeD1();
  for (const r of ROUTES) f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', ?, 0, ?)').run(r.track, r.length, r.stage_id);
  for (const [s, n] of Object.entries(NAMES)) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  return f;
}
async function call(api, env, who, path, body, now) {
  const url = new URL(`https://acrdaily.com${path}`);
  const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', ...UA } } : { headers: UA });
  const me = who ? { steam_id: who, name: NAMES[who] } : null;
  const res = api === 'career'
    ? await careerApi(req, env, url.pathname, url, me, true, now, { json: (o, status = 200) => Response.json(o, { status }), err: (e, status = 400) => Response.json({ error: e }, { status }) })
    : await leaguesApi(req, env, url.pathname, url, me, true, now);
  return { status: res.status, body: await res.json() };
}
const career = (env, who, path, body = null, now = NOW) => call('career', env, who, path, body, now);
const league = (env, who, path, body = null, now = NOW) => call('league', env, who, path, body, now);
const ok = async (p) => { const r = await p; assert.ok(r.status < 300, JSON.stringify(r.body)); return r.body; };
const money = (db, s) => db.prepare('SELECT COALESCE(SUM(amount), 0) AS m FROM career_ledger WHERE steam_id = ?').get(s).m;
const pre = (db) => db.prepare(`SELECT r.*, e.stages, e.opens, e.closes, e.name, e.car, e.rules FROM career_rounds r
  JOIN league_events e ON e.id = r.event_id WHERE r.kind = 'preseason'`).get();

/** The preseason driven: each stage at `timeMs` (+1 s a stage), or retired on stage `dnfAfter`. */
async function drive(env, who, ev, { timeMs = 300000, dnfAfter = null, car = 'Peugeot208Rally4', now = NOW } = {}) {
  const n = JSON.parse(ev.stages).length;
  const st = await league(env, who, `/api/events/${ev.event_id}/start`, { car, at: now }, now);
  if (st.status >= 300) return st;
  for (let k = 0; k < n; k++) {
    if (k) await ok(league(env, who, `/api/events/${ev.event_id}/begin`, { no: k, at: now + k }, now));
    if (dnfAfter === k) return ok(league(env, who, `/api/events/${ev.event_id}/dnf`, { no: k, reason: 'crashed', damage: JSON.stringify({ parts: { Engine: 10 } }) }, now));
    await ok(league(env, who, `/api/events/${ev.event_id}/stage`, { no: k, timeMs: timeMs + k * 1000, penaltyMs: 0, damage: JSON.stringify({ parts: { Gearbox: 70 } }) }, now));
  }
  return { finished: true };
}

test('the preseason\'s route: Sweden 4, Alsace 3, Greece\'s longest road the Power Stage; parks of 60 after Sweden and 90 before the Power Stage', async () => {
  const { env } = setup();
  const cat = catalog(await routesRows(env));
  const st = preseasonStages(cat);
  assert.equal(st.length, 8);
  assert.deepEqual(st.map((s) => s.track.split(' ')[0]), ['Sweden', 'Sweden', 'Sweden', 'Sweden', 'Alsace', 'Alsace', 'Alsace', 'Greece']);
  assert.deepEqual(st.map((s) => s.day), [1, 1, 1, 1, 2, 2, 2, 3]);
  // (set by hand, the user's picks: SS1 = SS3 and SS5 = SS7, the same road in other conditions, the stage between on its roads)
  const id = Object.fromEntries(cat.rallies.flatMap((r) => r.stages.map((x) => [x.track, x.stageId])));
  assert.deepEqual(st.map((s) => id[s.track]), ['SwedenS1VargasenCut3Forward', 'SwedenS1VargasenCut2Reverse', 'SwedenS1VargasenCut3Forward',
    'SwedenS3FredriksbergCut2Forward', 'AlsaceS2MunsterShort2Forward', 'AlsaceS2MunsterFullReverse', 'AlsaceS2MunsterShort2Forward', 'GreeceS3ElatiaFullReverse']);
  assert.deepEqual(st.map((s) => s.weather), ['Clear', 'LightCloud', 'LightSnow', 'HeavyCloud', 'Clear', 'HeavyCloud', 'HeavyRain', 'Clear']);
  assert.notEqual(st[0].time, st[2].time, 'SS3 later in the day than SS1');
  assert.notEqual(st[4].time, st[6].time, 'SS7 later in the day than SS5');
  assert.deepEqual(st.map((s, i) => (s.service ? i + 1 : null)).filter(Boolean), [1, 5, 8], 'a park before each day');
  // (the user: 60 after Sweden, 90 after Alsace; before SS1 the short one)
  assert.deepEqual([0, 4, 7].map((i) => st[i].zone || 'default'), ['short', 'default', 'long']);
  assert.equal(st[7].power, true);
  // (Zeli - Elatia, 11.7 km, Greece's longest on the live routes, 21 Dec 2026; this test's roads are all 6 km)
  // (a road set by hand missing from the game's list: no route at all, rather than a wrong one)
  const less = { ...cat, rallies: cat.rallies.map((r) => (r.name === 'Alsace' ? { ...r, stages: r.stages.filter((x) => x.stageId !== 'AlsaceS2MunsterShort2Forward') } : r)) };
  assert.equal(preseasonStages(less), null);
});

test('what it pays: €5,000 to finish, P1 €10,000 down €100 a place to P100, the Power Stage P1 €2,000 to P20 €100', () => {
  const sum = (f) => preseasonPay(f).reduce((a, p) => a + p.amount, 0);
  assert.equal(sum({ finished: true, pos: 1, powerPos: 1 }), 5000 + 10000 + 2000);
  assert.equal(sum({ finished: true, pos: 2, powerPos: 3 }), 5000 + 9900 + 1800);
  assert.equal(sum({ finished: true, pos: 100, powerPos: 20 }), 5000 + 100 + 100);
  assert.equal(sum({ finished: true, pos: 101, powerPos: 21 }), 5000);
  assert.equal(sum({ finished: false, pos: null, powerPos: 1 }), 0, 'a retirement: nothing');
});

test('the preseason driven: made by the cron, a lent 208 for everyone, repairs and truck free, the finish paid at once and the places as it closes, the car back; savings on the seeding', async () => {
  const { env, db } = setup();
  for (const s of [ANN, BEN, CAL, DAN]) {
    await ok(career(env, s, '/api/career/start', {}, NOW));
    assert.equal(money(db, s), 0, 'no savings before the first season');
  }
  // (made by the cron's first run with CAREER on, 21 Dec: open at once, PRESEASON.opens behind it; made before its
  // day, it would wait for it, shown as coming)
  const EVE = Date.UTC(2026, 11, 21, 18);
  const t = await careerTick(env, EVE);
  assert.equal(t.preseason, 1);
  assert.equal((await careerTick(env, NOW)).preseason, 0, 'made once');
  const ev = pre(db);
  assert.equal(ev.opens, EVE, 'open from when it is made, its day 21 Dec');
  assert.equal((await ok(career(env, ANN, '/api/career', null, EVE))).preseason.status, 'open');
  assert.equal(ev.name, PRESEASON.name);
  assert.equal(ev.car, 'Peugeot 208 Rally4');
  assert.equal(ev.closes, Date.UTC(2027, 0, 1));
  const rules = JSON.parse(ev.rules);
  assert.equal(rules.superrally, 30);
  assert.equal(rules.hardcore, true, 'Hardcore Mode');
  assert.equal(rules.respawn, false, 'no respawn');
  const o = await ok(career(env, ANN, '/api/career'));
  assert.equal(o.preseason.eventId, ev.event_id);
  assert.equal(o.preseason.status, 'open');
  assert.equal(o.preseason.stages, 8);
  assert.equal(o.me.loan, null, 'no sponsor\'s loan car before the season: the preseason lends its own');
  // the app's view of it: the lent car, repairs free (perMin 0: the game's own park time)
  const mine = await ok(league(env, ANN, '/api/me/events'));
  const e = (mine.events || mine).find((x) => x.id === ev.event_id);
  assert.ok(e, 'listed for a career driver');
  assert.equal(e.career.carId, 'Peugeot208Rally4');
  assert.equal(e.budget.perMin, 0);
  assert.equal(e.budget.canEnter, true);

  // only in the lent car
  assert.ok((await drive(env, DAN, ev, { car: 'Peugeot306Maxi' })).status >= 400);
  // Ann fastest, Ben second, Cal retires on SS6
  await drive(env, ANN, ev, { timeMs: 290000 });
  assert.equal(money(db, ANN), 5000, 'the money for finishing, at once');
  assert.equal((await ok(career(env, ANN, '/api/career'))).preseason.me.earned, 5000, 'shown (the app: EARNED)');
  await drive(env, BEN, ev, { timeMs: 300000 });
  // (Ben as if finished before it was paid at once, or by the stewards: the cron pays him, once)
  db.prepare("DELETE FROM career_ledger WHERE steam_id = ? AND kind = 'finish'").run(BEN);
  db.prepare("DELETE FROM career_news WHERE steam_id = ? AND kind = 'preseason'").run(BEN);
  await careerTick(env, NOW + H);
  await careerTick(env, NOW + 2 * H);
  const news = (s) => db.prepare("SELECT amount FROM career_news WHERE steam_id = ? AND kind = 'preseason' ORDER BY id").all(s).map((x) => x.amount);
  assert.deepEqual([money(db, ANN), money(db, BEN), news(ANN), news(BEN)], [5000, 5000, [5000], [5000]]);
  const car = db.prepare("SELECT * FROM career_cars WHERE steam_id = ? AND source = 'preseason'").get(ANN);
  assert.ok(car && car.gone == null, 'the car lent');
  assert.equal((await career(env, ANN, '/api/career/car/sell', { id: car.id })).status, 409, 'not theirs to sell');
  assert.equal((await career(env, ANN, '/api/career/car/repair', { id: car.id })).status, 409, 'nor to mend in the garage');
  const repaired = await ok(league(env, BEN, `/api/events/${ev.event_id}/repairs`, { no: 4, seconds: 1800 }));
  assert.equal(repaired.charged, 0, 'the Service Park free');
  await drive(env, CAL, ev, { timeMs: 280000, dnfAfter: 5 });
  assert.equal(money(db, CAL), 0, 'the truck free');
  // Dan finishes and is paid, then the stewards disqualify him: it goes back as the rally is settled
  await drive(env, DAN, ev, { timeMs: 310000 });
  assert.equal(money(db, DAN), 5000);
  db.prepare("UPDATE league_entries SET dsq = 'a cut' WHERE steam_id = ? AND event_id = ?").run(DAN, ev.event_id);

  // closed: settled by the cron (before the first season too)
  const after = PRESEASON.closes + 35 * 60000;            // (00:35, the first run past the half hour's grace; the season opens at 01:00)
  await careerTick(env, after);
  assert.equal(money(db, ANN), 5000 + 10000 + 2000);
  assert.equal(money(db, BEN), 5000 + 9900 + 1900);
  assert.equal(money(db, CAL), 0, 'retired: nothing');
  assert.equal(money(db, DAN), 0, 'disqualified: nothing kept');
  assert.deepEqual(news(ANN), [5000, 12000], 'the bonuses alone, as the rest was paid');
  assert.equal(db.prepare('SELECT earned FROM career_results WHERE steam_id = ?').get(ANN).earned, 17000, 'all of it in the result');
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_cars WHERE source = 'preseason' AND gone IS NULL").get().n, 0, 'every lent car back');
  assert.ok(db.prepare("SELECT 1 FROM career_news WHERE steam_id = ? AND kind = 'preseason'").get(ANN));

  // the first season's start: the savings paid once, with the seeding
  await dealSeasonGroups(env, seasonAt(EPOCH + H), EPOCH + H);
  assert.equal(money(db, ANN), 17000 + CAREER.startMoney);
  assert.equal(money(db, DAN), CAREER.startMoney);
  await dealSeasonGroups(env, seasonAt(EPOCH + H), EPOCH + 2 * H);
  assert.equal(money(db, DAN), CAREER.startMoney, 'once');
});
