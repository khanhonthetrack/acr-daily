// A season's team budget (src/teambudget.js through src/leaguesapi.js) on a real SQLite (schema.sql, node:sqlite): each
// team's credits, entries paid as SS1 starts (none left: no start), repairs paid by the minute at the service parks,
// the staff's grants and fines, the app's view (minutes the credits buy) and the league page's table and ledger.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { checkBudget, describeBudget, repairCost, serviceMinutes } from '../src/teambudget.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000;
const NOW = Date.UTC(2026, 11, 5, 12, 0);
const [OWN, ANN, BEN, CAT, DAN] = [sid(1), sid(2), sid(3), sid(4), sid(5)];
const NAMES = { [OWN]: 'Olga', [ANN]: 'Ann', [BEN]: 'Ben', [CAT]: 'Cat', [DAN]: 'Dan' };
const STAGES = [{ track: 'Alsace Obersteigen', day: 1, service: true, weather: 'Clear', time: '14:00' },
  { track: 'Alsace Obersteigen', day: 1, service: true, weather: 'Clear', time: '15:00' }];
const CAR = 'Hyundai i20 N Rally2';
const SEASON = { name: 'ProTeam 2027', points: { table: [10, 8, 6, 5], finisher: 1 }, power: [], drop: 0 };

function setup() {
  const f = fakeD1();
  const { db } = f;
  for (const [s, n] of Object.entries(NAMES)) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  db.prepare("INSERT INTO leagues (id, name, owner, code, created) VALUES ('lg000001', 'ProTeam', ?, 'CODE2345', 0)").run(OWN);
  for (const s of Object.keys(NAMES)) db.prepare('INSERT INTO league_members (league_id, steam_id, joined) VALUES (\'lg000001\', ?, 0)').run(s);
  return f;
}

async function call(env, who, path, body = null, now = NOW) {
  const url = new URL(`https://acrdaily.com${path}`);
  const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body),
    headers: { 'Content-Type': 'application/json', 'User-Agent': 'ACR-Daily/0.2.9 public' } } : { headers: { 'User-Agent': 'ACR-Daily/0.2.9 public' } });
  const res = await leaguesApi(req, env, url.pathname, url, who ? { steam_id: who, name: NAMES[who] } : null, true, now);
  return { status: res.status, body: await res.json() };
}
const ok = async (p) => { const r = await p; assert.ok(r.status < 300, JSON.stringify(r.body)); return r.body; };

/** Teams Red (Ann, Ben, Cat) and Blue (Dan); a season with the budget; events 1 and 2 in it. */
function addEvent(db, name, seasonId) {
  return Number(db.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car, rules, stages, opens, closes, created)
    VALUES ('lg000001', ?, ?, 'Alsace', ?, '{}', ?, ?, ?, 0)`).run(seasonId, name, CAR, JSON.stringify(STAGES), NOW - H, NOW + 48 * H).lastInsertRowid);
}

async function league(env, db, budget = { start: 1000, fee: 400, perMin: 10 }) {
  await ok(call(env, OWN, '/api/leagues/lg000001/teams', { source: 'league', pick: 'admins', max: 5 }));
  const red = (await ok(call(env, OWN, '/api/leagues/lg000001/teamadd', { name: 'Red Racing', tag: 'RED' }))).id;
  const blue = (await ok(call(env, OWN, '/api/leagues/lg000001/teamadd', { name: 'Blue Rally', tag: 'BLU' }))).id;
  for (const [s, t] of [[ANN, red], [BEN, red], [CAT, red], [DAN, blue]]) await ok(call(env, OWN, '/api/leagues/lg000001/teamset', { steamId: s, teamId: t }));
  const season = (await ok(call(env, OWN, '/api/leagues/lg000001/seasons', { ...SEASON, budget }))).id;
  const evs = [addEvent(db, 'Round 1', season), addEvent(db, 'Round 2', season)];
  return { red, blue, season, evs };
}

test('the budget\'s rules: the form, the words, the minutes the credits buy, what repairs cost', () => {
  assert.deepEqual(checkBudget({ start: 5000, fee: 1000, perMin: 25 }), { value: { start: 5000, fee: 1000, perMin: 25 } });
  assert.deepEqual(checkBudget({ start: 5000 }), { value: { start: 5000, fee: 0, perMin: 0 } });
  assert.deepEqual(checkBudget({ off: true }), { value: null });
  assert.deepEqual(checkBudget(null), { value: null });
  assert.match(checkBudget({ start: 50 }).error, /at the start/);
  assert.match(checkBudget({ start: 5000, fee: -1 }).error, /entry fee/);
  assert.match(checkBudget({ start: 5000, perMin: 1.5 }).error, /minute of repairs/);
  assert.match(describeBudget({ start: 5000, fee: 1000, perMin: 25 }), /5,000 credits.*1,000 credits.*25 credits a minute/);
  assert.match(describeBudget({ start: 5000, fee: 0, perMin: 0 }), /Entries are free.*Repairs are free/);
  assert.equal(serviceMinutes(1000, 25), 40);
  assert.equal(serviceMinutes(-10, 25), 0);
  assert.equal(serviceMinutes(1000, 0), null, 'free repairs: the park\'s own time');
  assert.equal(repairCost(90, 10), 15);
  assert.equal(repairCost(-5, 10), 0);
});

test('a budget needs teams; it is set with the season and changed by its edit', async () => {
  const { env, db } = setup();
  const r = await call(env, OWN, '/api/leagues/lg000001/seasons', { ...SEASON, budget: { start: 1000 } });
  assert.equal(r.status, 409);
  assert.match(r.body.error, /needs teams/);
  const { season } = await league(env, db);
  let l = await ok(call(env, OWN, '/api/leagues/lg000001'));
  assert.deepEqual(l.seasons[0].budget.rules, { start: 1000, fee: 400, perMin: 10 });
  await ok(call(env, OWN, `/api/seasons/${season}/edit`, { ...SEASON, budget: { start: 2000, fee: 100, perMin: 5 } }));
  await ok(call(env, OWN, `/api/seasons/${season}/edit`, { ...SEASON }));       // (not in the form: kept)
  l = await ok(call(env, OWN, '/api/leagues/lg000001'));
  assert.deepEqual(l.seasons[0].budget.rules, { start: 2000, fee: 100, perMin: 5 });
  assert.deepEqual(l.seasons[0].budget.teams.map((t) => [t.name, t.balance]), [['Blue Rally', 2000], ['Red Racing', 2000]]);
});

test('entries paid from the team: two cars, then no credits for a third; a driver in no team can\'t enter', async () => {
  const { env, db } = setup();
  const { red, evs: [e1] } = await league(env, db);
  // the app's view before: Red can enter, 1000 credits buy 100 minutes of repairs
  let mine = (await ok(call(env, ANN, '/api/me/events'))).events.find((e) => e.id === e1);
  assert.deepEqual({ ...mine.budget, team: mine.budget.team.name },
    { seasonId: 1, teamId: red, team: 'Red Racing', balance: 1000, fee: 400, perMin: 10, minutes: 100, paid: false, canEnter: true, why: null });
  await ok(call(env, ANN, `/api/events/${e1}/start`, { car: CAR, at: NOW }));
  await ok(call(env, BEN, `/api/events/${e1}/start`, { car: CAR, at: NOW }));
  // 200 left: Cat's start refused, no entry made
  const r = await ok(call(env, CAT, `/api/events/${e1}/start`, { car: CAR, at: NOW }));
  assert.equal(r.status, 'dnf');
  assert.match(r.reason, /can't pay another car's entry: 200 credits left, an entry is 400 credits/);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM league_entries WHERE steam_id = ?').get(CAT).n, 0);
  mine = (await ok(call(env, CAT, '/api/me/events'))).events.find((e) => e.id === e1);
  assert.equal(mine.budget.canEnter, false);
  assert.equal(mine.budget.balance, 200);
  // the same start sent again by Ann's app: paid once
  await ok(call(env, ANN, `/api/events/${e1}/start`, { car: CAR, at: NOW }));
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM league_budget WHERE kind = 'entry'").get().n, 2);
  mine = (await ok(call(env, ANN, '/api/me/events'))).events.find((e) => e.id === e1);
  assert.equal(mine.budget.paid, true);
  // Olga (the owner) is in no team
  const o = await ok(call(env, OWN, `/api/events/${e1}/start`, { car: CAR, at: NOW }));
  assert.match(o.reason, /join one of the league's teams/);
});

test('repairs paid by the minute at each service park, once each; the credits left buy fewer minutes; the ledger', async () => {
  const { env, db } = setup();
  const { red, blue, season, evs: [e1, e2] } = await league(env, db);
  await ok(call(env, DAN, `/api/events/${e1}/start`, { car: CAR, at: NOW }));
  await ok(call(env, DAN, `/api/events/${e1}/stage`, { no: 0, timeMs: 300000, penaltyMs: 0 }));
  // the service park before SS2: 21 minutes of repairs = 210 credits (1000 - 400 - 210 = 390)
  let r = await ok(call(env, DAN, `/api/events/${e1}/repairs`, { no: 1, seconds: 1260 }));
  assert.equal(r.charged, 210);
  assert.equal(r.budget.balance, 390);
  assert.equal(r.budget.minutes, 39);
  r = await ok(call(env, DAN, `/api/events/${e1}/repairs`, { no: 1, seconds: 1260 }));   // (sent again: once)
  assert.equal(r.budget.balance, 390);
  assert.equal((await call(env, DAN, `/api/events/${e1}/repairs`, { no: 9, seconds: 60 })).status, 400);
  assert.equal((await call(env, DAN, `/api/events/${e1}/repairs`, { no: 1, seconds: 99999 })).status, 400);
  assert.equal((await call(env, ANN, `/api/events/${e1}/repairs`, { no: 1, seconds: 60 })).status, 409, 'not started');
  // round 2: Blue has 390, an entry is 400 -> refused
  const s2 = await ok(call(env, DAN, `/api/events/${e2}/start`, { car: CAR, at: NOW }));
  assert.equal(s2.status, 'dnf');
  // a grant from the staff (everyone sees why): Dan can enter now
  assert.equal((await call(env, ANN, `/api/seasons/${season}/budget`, { teamId: blue, credits: 100, reason: 'sponsor' })).status, 403);
  assert.match((await call(env, OWN, `/api/seasons/${season}/budget`, { teamId: blue, credits: 100, reason: '' })).body.error, /reason/);
  const g = await ok(call(env, OWN, `/api/seasons/${season}/budget`, { teamId: blue, credits: 100, reason: 'a new sponsor' }));
  await ok(call(env, OWN, `/api/seasons/${season}/budget`, { teamId: red, credits: -50, reason: 'late to the start' }));
  const s3 = await ok(call(env, DAN, `/api/events/${e2}/start`, { car: CAR, at: NOW }));
  assert.equal(s3.status, 'running');
  const l = await ok(call(env, CAT, '/api/leagues/lg000001'));
  const b = l.seasons[0].budget;
  assert.deepEqual(b.teams.map((t) => [t.name, t.balance, t.entries, t.entryCredits, t.repairCredits, t.repairMinutes, t.adjust]),
    [['Red Racing', 950, 0, 0, 0, 0, -50], ['Blue Rally', 90, 2, 800, 210, 21, 100]]);
  assert.deepEqual(b.ledger.map((x) => [x.kind, x.credits, x.event, x.name, x.stage, x.minutes, x.reason]), [
    ['entry', -400, 'Round 2', 'Dan', null, null, null],
    ['adjust', -50, null, null, null, null, 'late to the start'],
    ['adjust', 100, null, null, null, null, 'a new sponsor'],
    ['repair', -210, 'Round 1', 'Dan', 2, 21, null],
    ['entry', -400, 'Round 1', 'Dan', null, null, null]]);
  // a grant taken back (a paid entry can't be)
  await ok(call(env, OWN, `/api/seasons/${season}/budget`, { remove: g.id }));
  assert.equal((await call(env, OWN, `/api/seasons/${season}/budget`, { remove: b.ledger[0].id })).status, 404);
  // the event's page: my team's credits
  const ev = await ok(call(env, DAN, `/api/events/${e1}`));
  assert.equal(ev.budget.balance, -10);
  assert.equal(ev.budget.minutes, 0, 'in debt: no repairs at all');
  assert.deepEqual(ev.season.budget, { start: 1000, fee: 400, perMin: 10 });
});

test('free repairs (perMin 0): no minutes limit, nothing paid; an event deleted pays its entries back', async () => {
  const { env, db } = setup();
  const { evs: [e1] } = await league(env, db, { start: 1000, fee: 300, perMin: 0 });
  await ok(call(env, ANN, `/api/events/${e1}/start`, { car: CAR, at: NOW }));
  await ok(call(env, ANN, `/api/events/${e1}/stage`, { no: 0, timeMs: 300000, penaltyMs: 0 }));
  const r = await ok(call(env, ANN, `/api/events/${e1}/repairs`, { no: 1, seconds: 600 }));
  assert.equal(r.charged, 0);
  assert.equal(r.budget.minutes, null);
  assert.equal(r.budget.balance, 700);
  await ok(call(env, OWN, `/api/events/${e1}/delete`, {}));
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM league_budget').get().n, 0);
});

test('an event outside a budget season: nothing paid, no budget for the app', async () => {
  const { env, db } = setup();
  await league(env, db);
  const e = addEvent(db, 'One-off', null);
  await ok(call(env, ANN, `/api/events/${e}/start`, { car: CAR, at: NOW }));
  const mine = (await ok(call(env, ANN, '/api/me/events'))).events.find((x) => x.id === e);
  assert.equal(mine.budget, undefined);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM league_budget').get().n, 0);
});
