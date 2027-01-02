// Ranked rallies (src/liverallies.js) on a real SQLite (schema.sql, node:sqlite): the two series in turn every 2 hours,
// registration in the 30 minutes before the hour, the rally drawn and the start list published once at the hour, the
// turns (20 s each, from the hour + 5 minutes, the best rated first), the later stages' queues after a 3-minute break,
// a turn missed sent to the end, a start on red given the seconds it jumped, and the session driven through the
// leagues' own start / begin / stage.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { driverRanked, driverRankedStmt, LIVE, liveApi, phaseOf, publish, rallyOfWeek, SERIES, seriesAt, sessionsBetween, SPECIALS } from '../src/liverallies.js';
import { leaguesApi } from '../src/leaguesapi.js';
import { MENU_NAMES } from '../src/stages.js';
import { fakeD1, sid } from './faked1.mjs';

const H = Date.UTC(2026, 10, 18, 8, 0);              // Wed 18 Nov 2026, 08:00 UTC: a Rally2 session
const MIN = 60000;
const [ANN, BEN, CAT, DAN] = [sid(1), sid(2), sid(3), sid(4)];
const RALLY_OF = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales' };
const ROUTES = Object.entries(MENU_NAMES).map(([id, name]) => ({ track: `${RALLY_OF[id.match(/^[A-Z][a-z]+(?:Carlo)?/)[0]]} ${name}`,
  stage_id: id, length: 8000 }));

function seeded(seed = 1) {
  let s = seed;
  return () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };
}
function world() {
  const f = fakeD1({ LIVE_FROM: '2026-11-18', LEAGUES_MIN_APP: '0.0.5' });
  for (const r of ROUTES) f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', ?, 0, ?)').run(r.track, r.length, r.stage_id);
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben'], [CAT, 'Cat'], [DAN, 'Dan']]) {
    f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  }
  // the dailies' rating: Cat best, then Ben; Ann and Dan have none
  f.db.prepare('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, 1700, 5, 1700, 0), (?, 1600, 5, 1600, 0)').run(CAT, BEN);
  return f;
}
const player = (db, s) => (s ? { ...db.prepare('SELECT * FROM players WHERE steam_id = ?').get(s) } : null);
const live = async (f, path, me, now, body = null, rand = seeded()) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.1.5.30 public' },
    ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await liveApi(req, f.env, url.pathname, player(f.db, me), now, rand);
  return { status: res.status, body: await res.json() };
};
const league = async (f, path, me, now, body = null) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.1.5.30 public' },
    ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await leaguesApi(req, f.env, url.pathname, url, player(f.db, me), true, now);
  return { status: res.status, body: await res.json() };
};
const S = (k = 'rally2', h = H) => `/api/liverallies/${k}/${h}`;
/** The session looked at every 10 s, as the apps of its drivers do: turns are missed one by one, each seen by somebody. */
const looks = async (f, me, from, to) => { let v; for (let t = from; t < to; t += 10000) await live(f, S(), me, t); v = await live(f, S(), me, to); return v; };
const signUp = (f, who, car = 'Skoda Fabia RS Rally2', at = H - 10 * MIN) => live(f, `${S()}/signup`, who, at, { car });

test('the schedule: a session every hour, the four series in turn; each in its own country every week', () => {
  assert.deepEqual([0, 1, 2, 3, 4].map((h) => seriesAt(H + h * 3600000).key), ['rally2', 'junior', 'classic', 'sixties', 'rally2']);
  assert.equal(seriesAt(H + 30 * MIN), null);                    // (half past: none)
  const day = sessionsBetween(Date.UTC(2026, 10, 18), Date.UTC(2026, 10, 18, 23, 59));
  assert.equal(day.length, 24);
  assert.deepEqual(day.filter((x) => x.series.key === 'rally2').map((x) => new Date(x.starts).getUTCHours()), [0, 4, 8, 12, 16, 20]);
  assert.deepEqual(day.filter((x) => x.series.key === 'classic').map((x) => new Date(x.starts).getUTCHours()), [2, 6, 10, 14, 18, 22]);
  assert.deepEqual(day.filter((x) => x.series.key === 'sixties').map((x) => new Date(x.starts).getUTCHours()), [3, 7, 11, 15, 19, 23]);
  for (let w = 0; w < 4; w++) {
    const t = H + w * 7 * 86400000;
    assert.equal(new Set(SERIES.map((s) => rallyOfWeek(s, t))).size, 4);
  }
  assert.deepEqual(SERIES.map((s) => s.carClass), ['Rally2/R5', 'Rally4', 'H1', 'H3']);
  assert.equal(rallyOfWeek(SERIES[0], Date.UTC(2026, 10, 16)), rallyOfWeek(SERIES[0], Date.UTC(2026, 10, 22, 23)));   // Monday to Sunday
  assert.notEqual(rallyOfWeek(SERIES[0], Date.UTC(2026, 10, 16)), rallyOfWeek(SERIES[0], Date.UTC(2026, 10, 23)));
  assert.deepEqual([phaseOf(H, H - 31 * MIN), phaseOf(H, H - 30 * MIN), phaseOf(H, H), phaseOf(H, H + 105 * MIN)],
    ['upcoming', 'signup', 'running', 'over']);
});

test('sign-up: in the 30 minutes before the hour, with a car of the class; withdrawn before it', async () => {
  const f = world();
  assert.equal((await signUp(f, ANN, 'Skoda Fabia RS Rally2', H - 31 * MIN)).status, 409);
  assert.equal((await signUp(f, ANN, 'Lancia Stratos HF')).status, 422);
  const r = await signUp(f, ANN);
  assert.equal(r.status, 200, JSON.stringify(r.body));
  assert.deepEqual([r.body.phase, r.body.me.signedUp, r.body.me.car, r.body.entrants.map((e) => e.name)],
    ['signup', true, 'Skoda Fabia RS Rally2', ['Ann']]);
  assert.equal((await signUp(f, ANN, 'VW Polo GTI R5')).body.me.car, 'VW Polo GTI R5');   // (the car changed)
  // the registered as the start list will have them: the rating, best first (with the world ranking's place), then
  // the drivers without one, by registration
  await signUp(f, BEN, 'VW Polo GTI R5', H - 9 * MIN);
  await signUp(f, CAT, 'VW Polo GTI R5', H - 8 * MIN);
  const all = (await live(f, S(), ANN, H - 7 * MIN)).body.entrants;
  assert.deepEqual(all.map((e) => [e.name, e.rating, e.rank]), [['Cat', 1700, 1], ['Ben', 1600, 2], ['Ann', null, null]]);
  for (const who of [BEN, CAT]) await live(f, `${S()}/withdraw`, who, H - 6 * MIN, {});
  assert.equal((await live(f, `${S()}/signup`, null, H - 5 * MIN, { car: 'VW Polo GTI R5' })).status, 401);
  const w = await live(f, `${S()}/withdraw`, ANN, H - 5 * MIN, {});
  assert.deepEqual([w.body.me.signedUp, w.body.entrants.length], [false, 0]);
  assert.equal((await signUp(f, ANN, 'VW Polo GTI R5', H)).status, 409);                   // (closed at the hour)
  assert.equal((await live(f, `/api/liverallies/classic/${H}`, ANN, H - 5 * MIN)).status, 404);   // (08:00 is Rally2's)
  const holder = f.db.prepare("SELECT * FROM leagues WHERE id = 'liverly2'").get();
  assert.deepEqual([holder.kind, holder.public, holder.owner], ['live', 0, 'acr-daily']);
});

test('at the hour: the rally drawn once, the start list by rating, the first turn 5 minutes on', async () => {
  const f = world();
  for (const [who, at] of [[DAN, 20], [ANN, 15], [BEN, 10], [CAT, 5]]) await signUp(f, who, 'Skoda Fabia RS Rally2', H - at * MIN);
  const before = await live(f, S(), ANN, H - MIN);
  assert.equal(before.body.event, undefined);                   // nothing of the rally before the hour
  const [a, b] = await Promise.all([live(f, S(), ANN, H + 1000), live(f, S(), BEN, H + 1000, null, seeded(7))]);
  assert.equal(a.status, 200, JSON.stringify(a.body));
  // published once: whoever asks meanwhile sees it being published (the app asks again in 5 s), then the same event
  assert.ok(b.body.eventId === a.body.eventId || (b.body.publishing && b.body.pollS === 5), JSON.stringify(b.body));
  assert.equal((await live(f, S(), BEN, H + 3000, null, seeded(7))).body.eventId, a.body.eventId);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM league_events').get().n, 1);
  const ev = a.body.event;
  assert.equal(ev.kind, 'live');
  assert.equal(ev.rules.start, 'complete');                     // the game's Complete start, no Quick one (OWN_RULES)
  assert.equal(ev.rally, rallyOfWeek(SERIES[0], H));
  assert.equal(ev.stages.length, 3);
  assert.deepEqual(ev.stages.map((s) => s.service), [true, false, false]);   // damage carries from SS1 to SS3
  assert.equal(new Set(ev.stages.map((s) => s.weather)).size, 1);
  assert.equal(new Set(ev.stages.map((s) => s.track)).size, 3);
  assert.equal(ev.carClass, 'Rally2/R5');
  // the start list: the best rated first, each turn 20 s at the latest; before 08:05 all getting ready
  const t0 = H + LIVE.firstStartMs;
  assert.deepEqual(a.body.queues[0].map((q) => [q.name, q.state, q.ahead, q.estAt - t0]),
    [['Cat', 'break', 0, 0], ['Ben', 'break', 1, 20000], ['Dan', 'break', 2, 40000], ['Ann', 'break', 3, 60000]]);
  assert.deepEqual(a.body.me.next, { no: 0, state: 'break', at: t0 + 60000, readyAt: t0, turnAt: null, deadline: null,
    estAt: t0 + 60000, ahead: 3, moved: 0, started: null, penaltyMs: 0, out: null });
  assert.deepEqual([a.body.resultsOut, a.body.live.turnS, a.body.live.breakS], [false, 20, 180]);
  // the app's leagues list has it for its drivers, and for nobody else
  const mine = (await league(f, '/api/me/events', ANN, H + 2000)).body.events;
  assert.deepEqual(mine.map((e) => [e.id, e.kind, e.series, e.sessionStarts]), [[a.body.eventId, 'live', 'rally2', H]]);
  f.db.prepare("INSERT INTO players (steam_id, name, created) VALUES (?, 'Eve', 0)").run(sid(5));
  assert.equal((await league(f, '/api/me/events', sid(5), H + 2000)).body.events.length, 0);
  assert.equal((await signUp(f, sid(5), 'Skoda Fabia RS Rally2', H + 2000)).status, 409);
});

test('nobody signed up: the session is empty, nothing is made', async () => {
  const f = world();
  const r = await live(f, S(), ANN, H + MIN);
  assert.deepEqual([r.body.phase, r.body.eventId], ['empty', undefined]);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM league_events').get().n, 0);
});

async function published(f, who = [CAT, BEN]) {
  for (const [k, w] of who.entries()) await signUp(f, w, 'Skoda Fabia RS Rally2', H - (20 - k) * MIN);
  return (await live(f, S(), who[0], H + 1000)).body.eventId;   // the turns: Cat, Ben (, Ann)
}
const start = (f, id, who, now, at) => league(f, `/api/events/${id}/start`, who, now, { car: 'Skoda Fabia RS Rally2', at: 1, serverAt: at });
const rowOf = (f, id, who, no = 0) => f.db.prepare('SELECT * FROM live_slots WHERE event_id = ? AND stage_no = ? AND steam_id = ?').get(id, no, who);

test('turns: the top-ranked first, 20 s each; a start passes the turn on at once; on red, the seconds jumped added', async () => {
  const f = world();
  const id = await published(f, [CAT, BEN, ANN]);
  const t0 = H + LIVE.firstStartMs;
  let v = (await live(f, S(), BEN, t0 + 1000)).body;
  assert.deepEqual(v.queues[0].map((q) => [q.name, q.state, q.ahead, q.turnAt && q.turnAt - t0, q.estAt - t0]),
    [['Cat', 'turn', 0, 0, 0], ['Ben', 'waiting', 1, null, 20000], ['Ann', 'waiting', 2, null, 40000]]);
  assert.equal(v.queues[0][0].deadline, t0 + LIVE.turnMs);
  assert.equal(v.pollS, LIVE.pollS.turn);                       // (next: the app asks every 2 s)
  const cat = await start(f, id, CAT, t0 + 1500, t0 + 1200);
  assert.equal(cat.status, 200, JSON.stringify(cat.body));
  assert.deepEqual(cat.body.slot, { startedAt: t0 + 1200 });
  v = (await live(f, S(), BEN, t0 + 2000)).body;                // Cat away: Ben's turn from her start
  assert.deepEqual(v.queues[0].map((q) => [q.name, q.state, q.turnAt && q.turnAt - t0]),
    [['Cat', 'driving', 0], ['Ben', 'turn', 1200], ['Ann', 'waiting', null]]);
  assert.deepEqual([v.me.next.state, v.me.next.turnAt, v.me.next.deadline], ['turn', t0 + 1200, t0 + 21200]);
  // Ann starts on red (08:05:04.8, Ben's turn): nothing yet; Ben starts at 08:05:09, her turn then: 4.2 s jumped, exact
  await start(f, id, ANN, t0 + 5000, t0 + 4800);
  v = (await live(f, S(), ANN, t0 + 6000)).body;
  assert.deepEqual(v.queues[0].map((q) => [q.name, q.state, q.penaltyMs]), [['Cat', 'driving', 0], ['Ben', 'turn', 0], ['Ann', 'driving', 0]]);
  await start(f, id, BEN, t0 + 9500, t0 + 9000);
  v = (await live(f, S(), ANN, t0 + 10000)).body;
  assert.deepEqual(v.queues[0].map((q) => [q.name, q.state, q.penaltyMs]), [['Cat', 'driving', 0], ['Ben', 'driving', 0], ['Ann', 'driving', 4200]]);
  assert.equal(v.me.next, null);
  const pen = f.db.prepare('SELECT * FROM league_penalties WHERE event_id = ?').all(id);
  assert.deepEqual(pen.map((p) => [p.steam_id, p.stage_no, p.ms, p.by]), [[ANN, 0, 4200, 'acr-daily']]);
  assert.match(pen[0].reason, /jump start: SS1 started 4\.200 s before the turn/);
  // in the standings: on the stage, as a steward's penalty
  await league(f, `/api/events/${id}/stage`, ANN, t0 + 7 * MIN, { no: 0, timeMs: 360000, penaltyMs: 0 });
  const row = (await live(f, S(), ANN, t0 + 7 * MIN)).body.standings.find((r) => r.steamId === ANN);
  assert.deepEqual([row.stages[0].stewardMs, row.stages[0].totalMs], [4200, 364200]);
  // the same start sent again (the app's queue retried), and more looks: no second penalty
  await start(f, id, ANN, t0 + 25000, t0 + 4800);
  await live(f, S(), CAT, t0 + 26000);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM league_penalties').get().n, 1);
});

test('a turn missed: to the end of the queue, the next turn at once; missed too often, out', async () => {
  const f = world();
  const id = await published(f, [CAT, BEN, ANN]);
  const t0 = H + LIVE.firstStartMs;
  // Cat never starts: at 08:05:20 Ben's turn, Cat after Ann (her app told of it: a turn nobody told her of isn't missed)
  await live(f, S(), CAT, t0 + 1000);
  let v = (await live(f, S(), ANN, t0 + 21000)).body;
  assert.deepEqual(v.queues[0].map((q) => [q.name, q.state, q.moved, q.ahead, q.estAt - t0]),
    [['Ben', 'turn', 0, 0, 20000], ['Ann', 'waiting', 0, 1, 40000], ['Cat', 'waiting', 1, 2, 60000]]);
  await start(f, id, BEN, t0 + 25000, t0 + 25000);
  await start(f, id, ANN, t0 + 30000, t0 + 30000);
  // Cat's turns: 08:05:30, :50, 08:06:10, missed each, the last ending 08:06:30: out (did not start)
  v = (await looks(f, CAT, t0 + 31000, t0 + 91000)).body;
  const cat = v.queues[0].find((q) => q.name === 'Cat');
  assert.deepEqual([cat.state, cat.moved], ['dns', LIVE.maxMoves]);
  assert.equal(rowOf(f, id, CAT).moved_at, t0 + 90000);
  assert.deepEqual([v.me.next, v.me.out.out], [null, 'dns']);
  // out is out: a start made after that (and LIVE.lateMs) is refused (the app stops following the session), and no entry is made
  const late = await start(f, id, CAT, t0 + 90000 + LIVE.lateMs + 2000, t0 + 90000 + LIVE.lateMs + 1000);
  assert.deepEqual([late.status, late.body.status], [200, 'dnf']);
  assert.match(late.body.reason, /did not start: missed the turn 4 times/);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM league_entries WHERE steam_id = ?').get(CAT).n, 0);
});

test('a start on its way while the queue moves on: in the turn it was made in', async () => {
  const f = world();
  const id = await published(f);                                // Cat, Ben
  const t0 = H + LIVE.firstStartMs;
  await live(f, S(), CAT, t0 + 1000);
  await live(f, S(), BEN, t0 + 21000);                          // Cat's turn over (her start not in yet): Ben's
  assert.deepEqual([rowOf(f, id, CAT).moved, rowOf(f, id, CAT).moved_at, rowOf(f, id, BEN).turn_at], [1, t0 + 20000, t0 + 20000]);
  // ...it was made at 08:05:10, in her turn, and comes in now: on time, Ben's turn as it was
  const r = await start(f, id, CAT, t0 + 22000, t0 + 10000);
  assert.equal(r.body.status, 'running');
  const v = (await live(f, S(), BEN, t0 + 23000)).body;
  assert.deepEqual(v.queues[0].map((q) => [q.name, q.state, q.turnAt - t0, q.penaltyMs]), [['Cat', 'driving', 0, 0], ['Ben', 'turn', 20000, 0]]);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM league_penalties').get().n, 0);
  // out of the queue the same way: a start made in the last turn still counts
  const g = world();
  const id2 = await published(g);
  await live(g, S(), CAT, t0 + 1000);
  await live(g, S(), BEN, t0 + 21000);
  await start(g, id2, BEN, t0 + 21000, t0 + 21000);            // Cat's turns then: :21, :41, 08:06:01, out at :21
  await looks(g, CAT, t0 + 22000, t0 + 82000);
  const out = rowOf(g, id2, CAT);
  assert.deepEqual([out.out, out.moved_at], ['dns', t0 + 81000]);
  const inTime = await start(g, id2, CAT, t0 + 85000, t0 + 75000);
  assert.equal(inTime.body.status, 'running');
  const v2 = (await live(g, S(), BEN, t0 + 86000)).body;
  assert.deepEqual(v2.queues[0].map((q) => [q.name, q.state, q.turnAt - t0, q.penaltyMs]),
    [['Ben', 'driving', 20000, 0], ['Cat', 'driving', 61000, 0]]);   // (in the order the turns came)
});

test('a start a few seconds after the turn ended: in that turn, no jump start (Secret Santa, 5 Dec 2026)', async () => {
  const f = world();
  const id = await published(f, [CAT, BEN, ANN]);
  const t0 = H + LIVE.firstStartMs;
  // Cat's turn 08:05:00-:20 goes by (the queue writes the miss: Cat to the end, Ben's turn), then her start comes,
  // made at :23.7 (3.7 s late): in her turn, not a jump of Ben's and Ann's turns; the 3.7 s late added, exact
  await live(f, S(), CAT, t0 + 1000);
  await live(f, S(), BEN, t0 + 21000);
  assert.deepEqual([rowOf(f, id, CAT).moved, rowOf(f, id, CAT).moved_at], [1, t0 + 20000]);
  const r = await start(f, id, CAT, t0 + 24000, t0 + 23700);
  assert.equal(r.body.status, 'running');
  await start(f, id, BEN, t0 + 30000, t0 + 30000);
  await start(f, id, ANN, t0 + 40000, t0 + 40000);
  const v = (await live(f, S(), ANN, t0 + 5 * MIN)).body;
  assert.deepEqual(v.queues[0].map((q) => [q.name, q.state, q.penaltyMs]),
    [['Cat', 'driving', 3700], ['Ben', 'driving', 0], ['Ann', 'driving', 0]]);
  const late = f.db.prepare('SELECT * FROM league_penalties').all();
  assert.deepEqual(late.map((p) => [p.steam_id, p.stage_no, p.ms]), [[CAT, 0, 3700]]);
  assert.match(late[0].reason, /late start: SS1 started 3\.700 s after the turn ended/);
  // more looks: no second penalty
  await live(f, S(), BEN, t0 + 6 * MIN);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM league_penalties').get().n, 1);
  // a start on time (within its turn) gets nothing: Ben's and Ann's above
  // later than LIVE.lateMs: still judged against the turn at the end of the queue (a real jump start)
  const g = world();
  const id2 = await published(g, [CAT, BEN, ANN]);
  await live(g, S(), BEN, t0 + 21000);
  await start(g, id2, CAT, t0 + 32000, t0 + 20000 + LIVE.lateMs + 1000);
  await start(g, id2, BEN, t0 + 35000, t0 + 35000);
  await start(g, id2, ANN, t0 + 45000, t0 + 45000);
  await live(g, S(), ANN, t0 + 5 * MIN);
  const pen = g.db.prepare('SELECT * FROM league_penalties').all();
  assert.deepEqual(pen.map((p) => [p.steam_id, p.ms]), [[CAT, 14000]]);
});

test('a later stage: a begin on its way when the queue made the entry a DNF undoes it', async () => {
  const f = world();
  const id = await published(f, [CAT]);
  const t0 = H + LIVE.firstStartMs;
  await start(f, id, CAT, t0, t0);
  const fin = t0 + 6 * MIN;
  const slot = (await live(f, `${S()}/queue`, CAT, fin + 300, { no: 1, finishedAt: fin })).body.slot;
  assert.equal(slot.readyAt, fin + LIVE.breakMs);
  await league(f, `/api/events/${id}/stage`, CAT, fin + 40000, { no: 0, timeMs: 360000, penaltyMs: 0 });
  // SS2 never seen starting: her turns go by, and five minutes after the first one missed she is out, a DNF (#266)
  const t = slot.readyAt + LIVE.turnMs + LIVE.graceMs;
  await looks(f, CAT, slot.readyAt + 1000, t + 1000);
  assert.deepEqual([rowOf(f, id, CAT, 1).out, rowOf(f, id, CAT, 1).moved_at], ['dnf', t]);
  assert.equal(f.db.prepare('SELECT status FROM league_entries WHERE event_id = ? AND steam_id = ?').get(id, CAT).status, 'dnf');
  // a start made later than that (and LIVE.lateMs): still a DNF
  const no = await league(f, `/api/events/${id}/begin`, CAT, t + LIVE.lateMs + 2000, { no: 1, at: 5, serverAt: t + LIVE.lateMs + 1000 });
  assert.equal(no.body.status, 'dnf');
  // one made before it (in its last turn, still on its way): the DNF undone, the stage on
  const yes = await league(f, `/api/events/${id}/begin`, CAT, t + 3000, { no: 1, at: 6, serverAt: t - 5000 });
  assert.equal(yes.body.status, 'running');
  const e = f.db.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').get(id, CAT);
  assert.deepEqual([e.status, e.reason, e.on_stage], ['running', null, 1]);
  const v = (await live(f, S(), CAT, t + 4000)).body;
  assert.deepEqual(v.queues[1].map((q) => [q.name, q.state, q.penaltyMs]), [['Cat', 'driving', 0]]);
});

test('the database refusing in the middle of a start: nothing half written, the same start sent again counts, never "did not start"', async () => {
  // (1 Jan 2027, #258: seven drivers on SS2 were a DNF, "did not start SS2": the entry had their start, the queue not)
  const f = world(), real = f.env.DB, id = await published(f, [CAT, BEN]), t0 = H + LIVE.firstStartMs;
  let refuse = 0;
  const no = () => { if (refuse > 0) { refuse -= 1; throw new Error('D1_ERROR: D1 DB is overloaded. Too many resources consumed within a 10 second window.'); } };
  f.env.DB = { prepare: real.prepare, batch: async (l) => { if (l.some((x) => /live_slots SET started/.test(x.sql))) no(); return real.batch(l); } };
  const entry = (who) => f.db.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').get(id, who);
  refuse = 1;
  await assert.rejects(start(f, id, CAT, t0 + 1000, t0 + 500), /overloaded/);      // (SS1: no entry without its start)
  assert.equal(entry(CAT), undefined);
  assert.equal((await start(f, id, CAT, t0 + 11000, t0 + 500)).body.status, 'running');
  assert.equal(rowOf(f, id, CAT).started, t0 + 500);
  const fin = t0 + 6 * MIN, go = fin + LIVE.breakMs, begin = (now, at = 7) => league(f, `/api/events/${id}/begin`, CAT, now, { no: 1, at, serverAt: go + 3000 });
  await live(f, `${S()}/queue`, CAT, fin + 300, { no: 1, finishedAt: fin });
  await league(f, `/api/events/${id}/stage`, CAT, fin + 40000, { no: 0, timeMs: 360000, penaltyMs: 0 });
  refuse = 2;
  await assert.rejects(begin(go + 3500), /overloaded/);
  assert.deepEqual([entry(CAT).on_stage, rowOf(f, id, CAT, 1).started], [null, null]);
  await assert.rejects(begin(go + 13500), /overloaded/);
  assert.deepEqual((await begin(go + 23500)).body, { status: 'running', slot: { startedAt: go + 3000 } });
  assert.deepEqual([entry(CAT).on_stage, rowOf(f, id, CAT, 1).started], [1, go + 3000]);
  // as it was before: the entry on the stage, the queue never told. Her turns go by, she is not out...
  f.db.prepare('UPDATE live_slots SET started = NULL, turn_at = NULL WHERE stage_no = 1').run();
  await live(f, S(), BEN, go + 5 * LIVE.turnMs);
  assert.deepEqual([entry(CAT).status, entry(CAT).reason], ['running', null]);
  // ...and the app's same start once more puts the queue right, twice as once; another start on that stage is a second one
  for (let k = 0; k < 2; k++) assert.equal((await begin(go + 6 * LIVE.turnMs)).body.status, 'running');
  assert.deepEqual([rowOf(f, id, CAT, 1).started, rowOf(f, id, CAT, 1).out], [go + 3000, null]);
  assert.equal((await league(f, `/api/events/${id}/stage`, CAT, go + 10 * MIN, { no: 1, timeMs: 300000, penaltyMs: 0 })).body.done, 2);
});

test('publishing taken over after a stall makes no second event', async () => {
  const f = world();
  const id = await published(f);
  f.db.prepare('UPDATE live_sessions SET event_id = NULL, created = ?').run(H - MIN);   // (as if it had stalled)
  assert.equal(await publish(f.env, SERIES[0], H, H + 2 * MIN, seeded(3)), id);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM league_events').get().n, 1);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM live_slots WHERE stage_no = 0').get().n, 2);
});

test('the later stages: ready 3 minutes after the finish, whoever is ready first goes first', async () => {
  const f = world();
  const id = await published(f);
  const t0 = H + LIVE.firstStartMs;
  await start(f, id, CAT, t0, t0);
  await start(f, id, BEN, t0 + 3000, t0 + 3000);
  assert.equal((await live(f, `${S()}/queue`, CAT, t0 + 4000, { no: 2 })).status, 409);         // (SS2 not driven)
  // Ben finishes SS1 first (08:11:10), Cat just after (08:11:12): Ben ready 08:14:10, Cat 08:14:12
  const fin = t0 + 6 * MIN + 10000;
  const qb = await live(f, `${S()}/queue`, BEN, fin + 300, { no: 1, finishedAt: fin });
  assert.equal(qb.status, 200, JSON.stringify(qb.body));
  assert.equal(qb.body.slot.readyAt, fin + LIVE.breakMs);
  const qc = await live(f, `${S()}/queue`, CAT, fin + 2500, { no: 1, finishedAt: fin + 2000 });
  assert.equal(qc.body.slot.readyAt, fin + 2000 + LIVE.breakMs);
  assert.equal((await live(f, `${S()}/queue`, CAT, fin + 9000, { no: 1, finishedAt: fin + 8000 })).body.slot.readyAt, qc.body.slot.readyAt);   // (once)
  for (const who of [BEN, CAT]) {
    const s = await league(f, `/api/events/${id}/stage`, who, fin + 40000, { no: 0, timeMs: 370000, penaltyMs: 0 });
    assert.equal(s.status, 200, JSON.stringify(s.body));
  }
  // on the break: both, the turns in readiness order
  let v = (await live(f, S(), CAT, fin + MIN)).body;
  assert.deepEqual(v.queues[1].map((q) => [q.name, q.state, q.ahead, q.estAt - fin]),
    [['Ben', 'break', 0, LIVE.breakMs], ['Cat', 'break', 1, LIVE.breakMs + LIVE.turnMs]]);
  assert.deepEqual([v.me.next.no, v.me.next.state, v.pollS], [1, 'break', LIVE.pollS.far]);      // (2 min and more to her turn)
  assert.equal((await live(f, S(), CAT, fin + LIVE.breakMs - 90000)).body.pollS, LIVE.pollS.wait);
  const T = fin + LIVE.breakMs;
  v = (await live(f, S(), CAT, T + 3000)).body;
  assert.deepEqual(v.queues[1].map((q) => [q.name, q.state]), [['Ben', 'turn'], ['Cat', 'waiting']]);
  const bb = await league(f, `/api/events/${id}/begin`, BEN, T + 5500, { no: 1, at: 5, serverAt: T + 5000 });
  assert.equal(bb.status, 200, JSON.stringify(bb.body));
  const q0 = f.count.queries;
  v = (await live(f, S(), CAT, T + 6000)).body;
  assert.ok(f.count.queries - q0 <= 3, `a session's view: ${f.count.queries - q0} queries`);   // (the free plan: 50 a request)
  assert.deepEqual(v.queues[1].map((q) => [q.name, q.state, q.turnAt - T]), [['Ben', 'driving', 0], ['Cat', 'turn', 5000]]);
  assert.deepEqual(v.queues[0].map((q) => [q.name, q.state, q.timeMs]), [['Cat', 'done', 370000], ['Ben', 'done', 370000]]);
  // Cat never starts SS2: five minutes after her first missed turn, a DNF
  await looks(f, CAT, T + 16000, T + 5000 + LIVE.turnMs + LIVE.graceMs + 1000);
  const entry = f.db.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').get(id, CAT);
  assert.deepEqual([entry.status, entry.reason], ['dnf', 'did not start SS2']);
});

test('nobody there for a long while: the turns go by a few at a time, as they would have; out only for turns somebody saw', async () => {
  const f = world();
  const who = [CAT, BEN, ANN, DAN];
  for (let k = 5; k <= 12; k++) {
    f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(k), `P${k}`);
    who.push(sid(k));
  }
  const id = await published(f, who);
  const t0 = H + LIVE.firstStartMs;
  // 12 drivers, none in the game, and the first look half an hour on: 90 turns gone by (looks of 30 writes at most), two of
  // them counted for each driver, nobody out
  let v;
  const look = async (at) => {
    const q0 = f.count.queries;
    v = (await live(f, S(), CAT, at)).body;
    assert.ok(f.count.queries - q0 <= 50, `${f.count.queries - q0} queries`);
  };
  for (let k = 0; k < 10; k++) await look(t0 + 30 * MIN);
  assert.deepEqual(v.queues[0].map((q) => q.state).sort(), ['turn', ...Array(11).fill('waiting')]);
  assert.ok(v.queues[0].every((q) => q.moved === 2));
  // then looked at as ever: two more turns each, the last over 24 turns on
  for (let at = t0 + 30 * MIN + 10000; at <= t0 + 38 * MIN; at += 10000) await look(at);
  assert.ok(v.queues[0].every((q) => q.state === 'dns'), JSON.stringify(v.queues[0].map((q) => q.state)));
  const ends = f.db.prepare('SELECT moved_at FROM live_slots WHERE event_id = ? ORDER BY moved_at').all(id).map((r) => r.moved_at - t0);
  assert.deepEqual(ends, Array.from({ length: 12 }, (_, k) => 30 * MIN + (12 + k + 1) * LIVE.turnMs));
  assert.equal(v.resultsOut, true);
});

test('the results are out when every driver is done', async () => {
  const f = world();
  const id = await published(f, [CAT, BEN]);
  const t0 = H + LIVE.firstStartMs;
  await start(f, id, CAT, t0, t0);
  let v = (await live(f, S(), CAT, t0 + 1000)).body;
  assert.equal(v.resultsOut, false);
  await live(f, `${S()}/dnf`, BEN, t0 + 2000, { no: 0, reason: 'SS1 driven outside the rally' });
  await live(f, `${S()}/dnf`, CAT, t0 + 3000, { no: 1, reason: 'SS2 driven outside the rally' });
  v = (await live(f, S(), CAT, t0 + 4000)).body;
  assert.deepEqual([v.resultsOut, v.pollS], [true, LIVE.pollS.idle]);
  // ... and in the overview: no longer under way to its close (1:45 after the hour), in RESULTS at once (the user, 24
  // Nov 2026: "UNDER WAY · closes in 30:56" an hour after its only driver's DNS)
  const now = (await live(f, '/api/liverallies', DAN, t0 + 5000)).body;
  assert.ok(!now.sessions.some((x) => x.starts === H), JSON.stringify(now.sessions.filter((x) => x.starts === H)));
  assert.deepEqual(now.recent.map((r) => [r.series, r.starts, r.eventId]), [['rally2', H, id]]);
  // in the RESULTS list once it is over: who won (nobody finished: none) and where I came (from its standings)
  const o = (await live(f, '/api/liverallies', CAT, H + 3 * 3600000)).body;
  assert.deepEqual(o.recent.map((r) => [r.series, r.starts, r.drivers, r.mine, r.winner, r.me && r.me.status, r.me && r.me.rank]),
    [['rally2', H, 2, true, null, 'dnf', null]]);
  assert.equal((await live(f, '/api/liverallies', DAN, H + 3 * 3600000)).body.recent[0].me, null);    // (not in it)
  // its results page (/e/<id>, linked from /ranked): open to anyone, not only its drivers (it said "No such event")
  for (const who of [DAN, null]) {
    const e = await league(f, `/api/events/${id}`, who, H + 3 * 3600000);
    assert.equal(e.status, 200, String(who));
    assert.equal(e.body.league.kind, 'live');
  }
  // and on its drivers' own pages: their ranked rallies (src/drivers.js)
  const rows = (await driverRankedStmt(f.env, CAT, H + 3 * 3600000).all()).results;
  assert.deepEqual((await driverRanked(f.env, CAT, rows, H + 3 * 3600000)).map((r) => [r.series, r.starts, r.eventId, r.drivers,
    r.status, r.rank]), [['rally2', H, id, 2, 'dnf', null]]);
  assert.deepEqual((await driverRankedStmt(f.env, DAN, H + 3 * 3600000).all()).results, []);
});

test('the overview: the series, their sessions with sign-ups; off without LIVE_FROM', async () => {
  const f = world();
  await signUp(f, ANN);
  const o = (await live(f, '/api/liverallies', ANN, H - 10 * MIN)).body;
  assert.equal(o.on, true);
  assert.deepEqual(o.series.map((s) => [s.key, s.carClass, s.cars.length]),
    [['rally2', 'Rally2/R5', 3], ['junior', 'Rally4', 1], ['classic', 'H1', 3], ['sixties', 'H3', 3]]);
  // (the hour before's, which nobody registered for, is over at its hour: not listed as under way)
  assert.ok(!o.sessions.some((x) => x.starts < H), 'no empty session gone by');
  const first = o.sessions[0];
  assert.deepEqual([first.series, first.starts, first.phase, first.signups, first.signedUp, first.car],
    ['rally2', H, 'signup', 1, true, 'Skoda Fabia RS Rally2']);
  assert.deepEqual(o.sessions.slice(0, 5).map((s) => s.series), ['rally2', 'junior', 'classic', 'sixties', 'rally2']);
  // the series in the order of their next session: under way first for its driver; for the others, the next to
  // register for (rally2's next one, 4 hours on, last)
  assert.deepEqual((await live(f, '/api/liverallies', ANN, H + 5 * MIN)).body.series.map((s) => s.key), ['rally2', 'junior', 'classic', 'sixties']);
  assert.deepEqual((await live(f, '/api/liverallies', BEN, H + 5 * MIN)).body.series.map((s) => s.key), ['junior', 'classic', 'sixties', 'rally2']);
  // one with drivers stays under way after its hour, to its close (as long as a session lasts, longer than the hour)
  const mid = (await live(f, '/api/liverallies', BEN, H + 70 * MIN)).body;
  assert.deepEqual(mid.sessions.filter((x) => x.phase === 'running').map((x) => [x.series, x.starts, x.signups]), [['rally2', H, 1]]);
  assert.ok(!mid.sessions.some((x) => x.phase === 'empty'));
  // past the hour, the overview publishes it too
  const after = (await live(f, '/api/liverallies', ANN, H + 3 * MIN)).body;
  assert.ok(after.sessions.find((x) => x.starts === H).eventId);
  assert.deepEqual(after.recent, []);
  // over: among the ones with results, for a week
  const later = (await live(f, '/api/liverallies', ANN, H + 3 * 3600000)).body;
  assert.deepEqual(later.recent.map((r) => [r.series, r.starts, r.drivers, r.mine, r.eventId]),
    [['rally2', H, 1, true, after.sessions.find((x) => x.starts === H).eventId]]);
  // ... a driver who registered and never started is a DNF in it (the user, 26 Nov 2026), so for everyone it is a session
  // with one driver, who did not start, not an empty page
  const dns = (await live(f, '/api/liverallies', BEN, H + 3 * 3600000)).body.recent;
  assert.deepEqual(dns.map((r) => [r.drivers, r.mine, r.winner]), [[1, false, null]]);
  assert.deepEqual((await live(f, '/api/liverallies', ANN, H + 3 * 3600000)).body.recent.map((r) => [r.mine, r.me.status, r.me.rank]), [[true, 'dnf', null]]);
  assert.equal((await live(f, '/api/liverallies', ANN, H + 6 * 24 * 3600000)).body.recent.length, 1);
  assert.deepEqual((await live(f, '/api/liverallies', ANN, H + 8 * 24 * 3600000)).body.recent, []);
  const off = fakeD1();
  const url = new URL('https://acrdaily.com/api/liverallies');
  const r = await liveApi(new Request(url), off.env, url.pathname, null, H);
  assert.deepEqual((await r.json()).on, false);
});

test('a stage driven outside the rally (practice before the start, the wrong mode): a DNF, before the entry too', async () => {
  const f = world();
  const id = await published(f);
  const t0 = H + LIVE.firstStartMs;
  // Ben, not started yet, drives SS2 as a Single Rally Stage at 08:03: out, his entry a DNF with his car
  const r = await live(f, `${S()}/dnf`, BEN, t0 - 2 * MIN, { no: 1, reason: 'SS2 driven before its start' });
  assert.deepEqual(r.body, { status: 'dnf', reason: 'SS2 driven before its start' });
  const e = f.db.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').get(id, BEN);
  assert.deepEqual([e.status, e.car, e.done], ['dnf', 'Skoda Fabia RS Rally2', 0]);
  const v = (await live(f, S(), BEN, t0)).body;
  assert.deepEqual([v.queues[0].find((q) => q.name === 'Ben').state, v.me.next], ['dnf', null]);
  assert.equal(v.standings.find((x) => x.steamId === BEN).status, 'dnf');
  // his start after that: refused as a second start would be (the entry is over)
  const again = await league(f, `/api/events/${id}/start`, BEN, t0 + 31000, { car: 'Skoda Fabia RS Rally2', at: 2, serverAt: t0 + 30000 });
  assert.equal(again.status, 409);
  // once: an entry already over stays as it is; not in the session: refused
  assert.equal((await live(f, `${S()}/dnf`, BEN, t0, { no: 0, reason: 'again' })).body.reason, 'SS2 driven before its start');
  assert.equal((await live(f, `${S()}/dnf`, ANN, t0, { no: 0 })).status, 403);
  // Cat, under way: her running entry ends the same way
  await league(f, `/api/events/${id}/start`, CAT, t0, { car: 'Skoda Fabia RS Rally2', at: 1, serverAt: t0 });
  await live(f, `${S()}/dnf`, CAT, t0 + 3 * MIN, { no: 2, reason: 'SS3 driven before its start' });
  assert.equal(f.db.prepare('SELECT status FROM league_entries WHERE event_id = ? AND steam_id = ?').get(id, CAT).status, 'dnf');
});

test('a stage already started, driven again after the app closed: no DNF "before its start" (reports #772, #773)', async () => {
  const f = world();
  const id = await published(f);
  const t0 = H + LIVE.firstStartMs;
  await league(f, `/api/events/${id}/start`, CAT, t0, { car: 'Skoda Fabia RS Rally2', at: 1, serverAt: t0 });
  assert.equal((await live(f, S(), CAT, t0 + 1000)).body.event.entry.onStage, 0);
  const out = (no, reason) => live(f, `${S()}/dnf`, CAT, t0 + 3 * MIN, { no, reason });
  assert.deepEqual((await out(0, 'SS1 driven outside the rally, before its start')).body, { status: 'running' });
  const row = () => f.db.prepare('SELECT status, reason FROM league_entries WHERE event_id = ? AND steam_id = ?').get(id, CAT);
  assert.deepEqual([row().status, row().reason], ['running', null]);
  // the stage after it, not started: still a DNF
  await out(1, 'SS2 driven outside the rally, before its start');
  assert.deepEqual([row().status, row().reason], ['dnf', 'SS2 driven outside the rally, before its start']);
});

test('for the testers only: a release app, the website or anyone else is told nothing', async () => {
  const f = world();
  await signUp(f, ANN);
  const ask = async (path, ua, body = null) => {
    const url = new URL('https://acrdaily.com' + path);
    const req = new Request(url, { method: body ? 'POST' : 'GET', headers: ua ? { 'User-Agent': ua } : {},
      ...(body ? { body: JSON.stringify(body) } : {}) });
    const res = await liveApi(req, f.env, url.pathname, player(f.db, BEN), H - 5 * MIN, seeded());
    return { status: res.status, body: await res.json() };
  };
  for (const ua of ['ACR-Daily/0.1.6 public', 'ACR-Daily/0.1.5 public', 'Mozilla/5.0', null]) {
    assert.deepEqual((await ask('/api/liverallies', ua)).body, { now: H - 5 * MIN, on: false, series: [], sessions: [] }, ua);
    assert.equal((await ask(S(), ua)).status, 404, ua);
    assert.equal((await ask(`${S()}/signup`, ua, { car: 'VW Polo GTI R5' })).status, 404, ua);
  }
  assert.equal((await ask('/api/liverallies', 'ACR-Daily/0.1.5.32 public')).body.on, true);     // a test build
  f.env.LIVE_PUBLIC = '1';                                                                        // (opened to all)
  assert.equal((await ask('/api/liverallies', 'ACR-Daily/0.1.6 public')).body.on, true);
});

test('the first session at LIVE_FROM\'s time: every hour from it, Rally2 first (its sessions every 2 hours from before, where they were)', async () => {
  const at = Date.UTC(2026, 10, 17, 17, 30);
  assert.deepEqual(sessionsBetween(at - 30 * 60000, at + 4 * 3600000, at).map((x) => [new Date(x.starts).toISOString().slice(11, 16), x.series.key]),
    [['17:30', 'rally2'], ['18:30', 'junior'], ['19:30', 'classic'], ['20:30', 'sixties'], ['21:30', 'rally2']]);
  assert.equal(seriesAt(at + 2 * 3600000, at).key, 'classic');
  assert.equal(seriesAt(at + 30 * 60000, at), null);
  const f = fakeD1({ LIVE_FROM: '2026-11-17T17:30:00Z' });
  for (const r of ROUTES) f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', ?, 0, ?)').run(r.track, r.length, r.stage_id);
  f.db.prepare("INSERT INTO players (steam_id, name, created) VALUES (?, 'Ann', 0)").run(ANN);
  const ask = async (path, now, body = null) => {
    const url = new URL('https://acrdaily.com' + path);
    const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.1.5.34 public' },
      ...(body ? { body: JSON.stringify(body) } : {}) });
    const res = await liveApi(req, f.env, url.pathname, player(f.db, ANN), now, seeded());
    return { status: res.status, body: await res.json() };
  };
  const o = (await ask('/api/liverallies', at - 40 * 60000)).body;   // (16:50: the first one, registration from 17:00)
  assert.deepEqual([o.sessions[0].series, o.sessions[0].starts, o.sessions[0].phase], ['rally2', at, 'upcoming']);
  assert.equal((await ask(`/api/liverallies/rally2/${at}/signup`, at - 20 * 60000, { car: 'VW Polo GTI R5' })).status, 200);
  assert.equal((await ask(`/api/liverallies/rally2/${at - 1800000}`, at)).status, 404);   // (off the grid: none)
});

// ---------------------------------------------------------------- special events (SPECIALS: the Skoda Saturday Challenge)
test('a special event: registration open for days, its one car, four stages of its country drawn at its hour, 50 credits a finisher', async () => {
  const sp = SPECIALS.find((s) => s.key === 'skoda');
  assert.equal(new Date(sp.starts).toISOString(), '2026-11-28T12:00:00.000Z');    // (Saturday, midday in the UK)
  const f = world();
  f.env.CREDITS_FROM = '2026-10-12';
  const P = `/api/liverallies/skoda/${sp.starts}`;
  const early = Date.UTC(2026, 10, 25, 9);
  // listed on RANKED from its announcement: its own card, and first of the series (an older app: a row with REGISTER)
  const o = (await live(f, '/api/liverallies', ANN, early)).body;
  assert.equal(o.series[0].key, 'skoda');
  assert.deepEqual(o.series[0].cars.map((c) => c.name), ['Skoda Fabia RS Rally2']);
  assert.deepEqual(o.specials.map((s) => [s.key, s.phase, s.starts, s.stages, s.prize, s.rally]),
    [['skoda', 'signup', sp.starts, 4, 50, 'Greece']]);
  assert.ok(o.sessions.some((s) => s.series === 'skoda' && s.special && s.phase === 'signup'));
  // registration three days ahead, whatever car is sent: the Skoda
  const r = await live(f, `${P}/signup`, ANN, early, { car: 'VW Polo GTI R5' });
  assert.equal(r.status, 200, JSON.stringify(r.body));
  assert.deepEqual([r.body.me.signedUp, r.body.me.car, r.body.special], [true, 'Skoda Fabia RS Rally2', true]);
  for (const [w, k] of [[BEN, 1], [CAT, 2]]) await live(f, `${P}/signup`, w, early + k * MIN, {});
  assert.equal((await live(f, '/api/liverallies', DAN, early + 5 * MIN)).body.specials[0].signups, 3);
  // nothing of the rally before its hour; no other hour is a session of it
  assert.equal((await live(f, P, ANN, sp.starts - MIN)).body.event, undefined);
  assert.equal((await live(f, `/api/liverallies/skoda/${sp.starts + 3600000}`, ANN, early)).status, 404);
  // at the hour: four stages of Greece, one car, the start list by rating
  const v = (await live(f, P, ANN, sp.starts + 1000)).body;
  assert.equal(v.event.rally, 'Greece');
  assert.equal(v.event.car, 'Skoda Fabia RS Rally2');
  assert.equal(v.event.rules.start, 'complete');
  assert.equal(v.event.stages.length, 4);
  assert.equal(v.live.stages, 4);
  assert.deepEqual(v.queues[0].map((q) => q.name), ['Cat', 'Ben', 'Ann']);
  assert.equal(v.closes - v.starts, sp.openMs);
  // the results: Ann and Cat finished, Ben a DNF: 50 each to Ann and Cat, once, however often it is looked at
  const id = v.eventId;
  for (const [w, st] of [[ANN, 'finished'], [CAT, 'finished'], [BEN, 'dnf']]) {
    f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated)
      VALUES (?, ?, 'Skoda Fabia RS Rally2', ?, 4, 1000, ?, ?)`).run(id, w, st, sp.starts, sp.starts);
  }
  const after = sp.starts + sp.openMs + MIN;
  for (let k = 0; k < 2; k++) await live(f, '/api/liverallies', DAN, after + k * 1000);
  await live(f, P, ANN, after + 5000);
  const paid = f.db.prepare("SELECT steam_id, delta FROM credit_ledger WHERE kind = 'special-prize' ORDER BY steam_id").all();
  assert.deepEqual(paid.map((x) => [x.steam_id, x.delta]), [[ANN, 50], [CAT, 50]]);
  assert.equal(f.db.prepare('SELECT balance FROM credits WHERE steam_id = ?').get(CAT).balance, 50);
  // in RESULTS, by its own name
  const rec = (await live(f, '/api/liverallies', ANN, after)).body.recent.find((x) => x.series === 'skoda');
  assert.deepEqual([rec.special, rec.name, rec.mine], [true, 'Skoda Saturday Challenge', true]);
});

test('the Secret Santa Event: two sessions, a secret car each (never the same), four stages of Sweden, a 🎅 badge for every finisher', async () => {
  const [a, b] = ['santa12', 'santa20'].map((k) => SPECIALS.find((s) => s.key === k));
  assert.deepEqual([a.starts, b.starts].map((t) => new Date(t).toISOString()), ['2026-12-05T12:00:00.000Z', '2026-12-05T20:00:00.000Z']);
  const f = world();
  // (Sweden's stages, by their own names: the world's routes have them under no rally)
  for (const [id, name] of Object.entries(MENU_NAMES).filter(([id]) => id.startsWith('Sweden'))) {
    f.db.prepare('UPDATE routes SET track = ? WHERE stage_id = ?').run(`Sweden ${name}`, id);
  }
  const early = Date.UTC(2026, 10, 29, 10);
  const o = (await live(f, '/api/liverallies', ANN, early)).body;
  const cards = o.specials.filter((s) => s.name === 'Secret Santa Event');
  assert.deepEqual(cards.map((s) => [s.key, s.phase, s.slot, s.mystery, s.award.badge, s.rally, s.stages]),
    [['santa12', 'signup', '12:00 UTC', true, '🎅', 'Sweden', 4], ['santa20', 'signup', '20:00 UTC', true, '🎅', 'Sweden', 4]]);
  assert.deepEqual(o.series.find((s) => s.key === 'santa12').cars, [{ name: 'Mystery car', id: 'mystery' }], 'the app registers with it');
  // registered for both; the car stays a secret until the start
  for (const k of ['santa12', 'santa20']) {
    const s = SPECIALS.find((x) => x.key === k);
    for (const w of [ANN, BEN, CAT]) {
      const r = await live(f, `/api/liverallies/${k}/${s.starts}/signup`, w, early, { car: 'Lancia Delta S4' });
      assert.equal(r.status, 200, JSON.stringify(r.body));
      assert.equal(r.body.me.car, 'Mystery car');
    }
  }
  assert.equal((await live(f, `/api/liverallies/santa12/${a.starts}`, ANN, a.starts - MIN)).body.event, undefined);
  // at 12:00: four stages of Sweden, a car of the game drawn, everyone's sign-up gets it
  const v1 = (await live(f, `/api/liverallies/santa12/${a.starts}`, ANN, a.starts + 1000)).body;
  assert.equal(v1.event.rally, 'Sweden');
  assert.equal(v1.event.stages.length, 4);
  assert.ok(v1.event.car && v1.event.car !== 'Mystery car');
  assert.equal(v1.me.car, v1.event.car);
  assert.match(v1.event.name, /^Secret Santa Event · Sweden · 12:00 UTC$/);
  // at 20:00: another car (whatever the draw: the 12:00 one is out of the pool)
  const v2 = (await live(f, `/api/liverallies/santa20/${b.starts}`, ANN, b.starts + 1000, null, () => 0)).body;
  assert.ok(v2.event.car && v2.event.car !== v1.event.car && v2.event.car !== 'Mystery car');
  // the results of 12:00: Ann and Cat finished, Ben a DNF: the badge to Ann and Cat, once; not sold to anyone
  for (const [w, st] of [[ANN, 'finished'], [CAT, 'finished'], [BEN, 'dnf']]) {
    f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated)
      VALUES (?, ?, ?, ?, 4, 1000, ?, ?)`).run(v1.eventId, w, v1.event.car, st, a.starts, a.starts);
  }
  const after = a.starts + a.openMs + MIN;
  for (let k = 0; k < 2; k++) await live(f, '/api/liverallies', DAN, after + k * 1000);
  const v = (await live(f, `/api/liverallies/santa12/${a.starts}`, ANN, after + 5000)).body;
  assert.deepEqual([v.award.badge, v.award.given], ['🎅', true]);
  assert.deepEqual(f.db.prepare("SELECT steam_id, price FROM shop_owned WHERE item = 'badge:santa' ORDER BY steam_id").all().map((x) => [x.steam_id, x.price]),
    [[ANN, 0], [CAT, 0]]);
  assert.equal(f.db.prepare("SELECT COUNT(*) AS n FROM credit_ledger WHERE ref LIKE 'special:santa%'").get().n, 0, 'no credits');
  // Ann finishes the 20:00 session too: still one 🎅 (one badge a driver, however many sessions; the user, 28 Nov 2026)
  f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated)
    VALUES (?, ?, ?, 'finished', 4, 1000, ?, ?)`).run(v2.eventId, ANN, v2.event.car, b.starts, b.starts);
  await live(f, `/api/liverallies/santa20/${b.starts}`, ANN, b.starts + b.openMs + MIN);
  assert.equal(f.db.prepare("SELECT COUNT(*) AS n FROM shop_owned WHERE item = 'badge:santa' AND steam_id = ?").get(ANN).n, 1);
});

test('registered and never started: a DNF in the results, with the car signed up with; whoever drove is classified', async () => {
  const f = world();
  const id = await published(f, [CAT, BEN]);
  const t0 = H + LIVE.firstStartMs;
  const over = H + 3 * 3600000;
  // (the session is still open: no entry for who has not started yet)
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM league_entries WHERE event_id = ?').get(id).n, 0);
  await live(f, '/api/liverallies', DAN, t0 + 10000);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM league_entries WHERE event_id = ?').get(id).n, 0);
  await start(f, id, CAT, t0, t0);                                   // (Cat drives; Ben does not show up)
  const r = (await live(f, '/api/liverallies', DAN, over)).body.recent;
  assert.deepEqual(r.map((x) => [x.eventId, x.drivers, x.mine]), [[id, 2, false]]);
  const ben = f.db.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').get(id, BEN);
  assert.deepEqual([ben.status, ben.reason, ben.done, ben.total_ms, ben.car], ['dnf', 'did not start', 0, 0, 'Skoda Fabia RS Rally2']);
  const view = (await live(f, '/api/liverallies', BEN, over)).body.recent[0];
  assert.deepEqual([view.mine, view.me.status], [true, 'dnf']);
  // (the event's own results page lists them: the entries are what its standings are made of)
  const e = f.db.prepare('SELECT status FROM league_entries WHERE event_id = ?').all(id).map((x) => x.status).sort();
  assert.deepEqual(e, ['dnf', 'running'], 'Cat is still running (her run never finished here), Ben DNF');
  // once: asked again, no second entry, nothing changed
  await live(f, '/api/liverallies', DAN, over + 60000);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM league_entries WHERE event_id = ?').get(id).n, 2);
});

test('a driver out for missing their turns is a DNF at once, not when the session closes', async () => {
  const f = world();
  const id = await published(f, [CAT, BEN]);
  const t0 = H + LIVE.firstStartMs;
  const late = t0 + 12 * LIVE.turnMs;                                 // (both missed every turn: out, did not start)
  await looks(f, DAN, t0, late);
  const slots = f.db.prepare("SELECT steam_id, out FROM live_slots WHERE event_id = ? AND stage_no = 0 AND out = 'dns'").all(id);
  assert.ok(slots.length >= 1, JSON.stringify(f.db.prepare('SELECT * FROM live_slots WHERE event_id = ?').all(id)));
  await live(f, S(), DAN, late + 3 * MIN);
  const dnf = f.db.prepare("SELECT steam_id, reason FROM league_entries WHERE event_id = ? AND status = 'dnf'").all(id);
  assert.deepEqual(dnf.map((x) => x.steam_id).sort(), slots.map((x) => x.steam_id).sort());
  assert.ok(late + 3 * MIN < H + 105 * MIN, 'the session is still open');
});
