// What the most asked addresses may ask of the database: calls to D1 a request (a batch is one), as upper limits (docs/database-load.md). D1 refuses by calls a
// second, and on 1 January 2027 450 open apps asked for more than it gives: one more call on an address asked ten times a second is ten a second more.
//
// Too many? Ask them together (env.DB.batch), or keep what is the same for everybody near the askers (src/cache.js nearby), before you raise a number here.
// Fewer than before? Write the new number in: what was won stays won (the test names them: "now 9, budget 12").
//
// Two numbers each. first: nothing kept in the asker's location or in this instance of the Worker. next: another driver there a moment later, on another
// instance. The database's own copies (`cache`) are there both times. The world is test/sim/world.mjs's; the two drivers have some of everything: leagues, a
// season, a 1V1, the career, the ranked session under way.
// node --test test/*.test.mjs
import test, { after, before } from 'node:test';
import assert from 'node:assert/strict';
import { liveFrom, sessionsBetween } from '../src/liverallies.js';
import { EVENING, evening, HOUR, MIN, setTime, site } from './sim/world.mjs';

const TWO = [2, 20];                                   // (the drivers)
//                                     first next
const LOOKS = [
  ['the ranked session under way',        5,   3, (w) => w.S],
  ['its chat',                            4,   3, (w) => `${w.S}/chat?after=0`],
  ['/api/liverallies',                    4,   2],
  ['/api/me/events',                      6,   3],     // (first: with how many started each, in one copy for all)
  ['/api/events/<id>, ranked',           13,  11, (w) => `/api/events/${w.ev}`],
  ['/api/events/<id>/live',               7,   6, (w) => `/api/events/${w.ev}/live`],
  ['/api/events/live',                    3,   2],
  ['/api/community',                      4,   2],
  ['/api/leagues',                        4,   3],
  ['/api/leaderboard',                    2,   0, () => '/api/leaderboard?slot=1'],
  ['/api/live',                           2,   0, (w) => `/api/live?date=${w.today}&slot=1`],
  ['/api/tt/live',                        3,   1, (w) => `/api/tt/live?week=${w.week}&slot=1`],
  ['/api/tt',                             7,   6],
  ['/api/tt/board',                       3,   2, (w) => `/api/tt/board?week=${w.week}&slot=1`],
  ["a run's trace",                       3,   0, (w) => `/api/runs/${w.runs[3]}/trace`],
  ['a run without one',                   3,   0, (w) => `/api/runs/${w.runs[4]}/trace`, undefined, 404],
  ["a time trial run's trace",            4,   2, (w) => `/api/tt/runs/${w.ttRuns[3]}/trace`],
  ['/api/challenges/today',               2,   0],
  ['/api/copilot',                        9,   8],
  ['/api/career',                        33,  32],
  ['/api/replays/wanted',                 3,   2],
  ['/api/inbox/unread',                   3,   2],
  ['/api/credits',                        6,   5],
  ['/api/licences',                       5,   4],
  ['/api/me',                             4,   3],
  ["a driver's page",                     4,   2, () => '/api/drivers/76561198000000001'],
  ['a session open for sign-up',          3,   2, (w) => `/api/liverallies/${w.soon.series.key}/${w.soon.starts}`, (w) => w.soon.starts - EVENING - 20 * MIN],
];
/** What an app on the stage sends; here one number, the second driver's. */
const SENDS = [
  ['/api/presence',                       2, () => ['/api/presence', { id: '0'.repeat(32) }]],
  ['a position in an event',              1, (w) => [`/api/events/${w.ev}/live`, { no: 0, x: 5, z: 5, progress: 0.5, totalMs: 9000, state: 'live' }]],
  ['a position in the time trial',        1, (w) => ['/api/tt/live', { challengeId: `tt:${w.week}/1`, x: 1, z: 1, progress: 0.5, totalMs: 1000, state: 'live' }]],
  ['a replay begun',                      4, (w) => ['/api/replays/begin', { kind: 'event', ref: `event:${w.ev}:0`, track: w.view.event.stages[0].track, car: w.view.me.car, clockMs: 0, key: 'ab'.repeat(32) }]],
  ['a replay going on',                   1, (w) => ['/api/replays/commit', { rid: w.rid, n: 1, count: 100, hash: 'cd'.repeat(32), clockMs: 10000 }]],
  ['a ranked stage finished',             8, (w) => [`/api/events/${w.ev}/stage`, { no: 0, timeMs: 250000, penaltyMs: 0 }]],
  ['the queue for the next',              5, (w) => [`${w.S}/queue`, { no: 1, finishedAt: Date.now() }]],
];
const START = 8;                                       // (POST /api/events/<id>/start: a ranked start)

let w, ask, start;
before(async () => {
  setTime(EVENING);
  w = await evening({ apps: 60, sessions: 1, drivers: 20 });
  ask = await site(w);
  const [s] = w.sessions;
  [w.soon] = sessionsBetween(EVENING + 20 * MIN, EVENING + 4 * HOUR, liveFrom(w.env));
  w.S = `/api/liverallies/${s.series}/${s.starts}`;
  for (const t of [5000, ...Array.from({ length: 12 }, (_x, i) => 170000 + 10000 * i)]) {   // (published, then each driver's turn on SS1)
    for (const who of s.drivers) {
      setTime(EVENING + t);
      const { data: v } = await ask(w.S, { who, colo: 'ROAD' }), next = v.me && v.me.next;
      if (!(next && next.state === 'turn')) continue;
      const r = await ask(`/api/events/${v.eventId}/start`, { who, colo: 'ROAD', body: { no: 0, car: v.me.car, at: Date.now(), serverAt: Date.now() } });
      assert.equal(r.status, 200, JSON.stringify(r.data));
      if (who === TWO[1]) { start = r; w.view = v; w.ev = v.eventId; }
    }
  }
  assert.ok(start, 'the driver has started');
});
after(() => { setTime(null); delete globalThis.caches; });

const HOW = 'More calls to D1 than the budget: ask them together (env.DB.batch) or keep what is the same for everybody near the askers (src/cache.js nearby); raise it only for a good reason (docs/database-load.md).';
/** r: what ask gave. Over the budget: which questions they were. Under it: said, to be written in. */
function within(t, name, r, budget, status = 200) {
  assert.equal(r.status, status, `${name}: ${JSON.stringify(r.data)}`);
  assert.ok(r.calls <= budget, `${HOW}\n${name}: ${r.calls}, budget ${budget}\n${r.sql.map((q, i) => `${String(i + 1).padStart(4)}  ${q.replace(/\s+/g, ' ').trim().slice(0, 130)}`).join('\n')}`);
  if (r.calls < budget) t.diagnostic(`${name}: now ${r.calls}, budget ${budget}`);
}

for (const [i, [name, first, next, path = () => name, later = () => 0, status]] of LOOKS.entries()) {
  test(`GET ${name}: ${first} calls, ${next} the next`, async (t) => {
    const colo = 'L' + i, p = path(w), at = EVENING + 5 * MIN + later(w) + 5000 * i;
    setTime(at);
    await ask(p, { who: 1, colo: 'E' + i });           // (the database's own copies filled)
    setTime(at + 300);
    within(t, `${name}, first`, await ask(p, { who: TWO[0], colo, instance: 1 }), first, status);
    setTime(at + 1300);
    within(t, `${name}, next`, await ask(p, { who: TWO[1], colo, instance: 2 }), next, status);
  });
}

test(`POST, each with the sign-in kept near: ${SENDS.map(([name, n]) => `${name} ${n}`).join(', ')}; a ranked start ${START}`, async (t) => {
  within(t, 'a ranked start', start, START);
  for (const [i, [name, budget, what]] of SENDS.entries()) {
    setTime(EVENING + 5 * MIN + 10000 * (1 + i));
    await ask('/api/me', { who: TWO[1], colo: 'ROAD' });
    const [path, body] = what(w), r = await ask(path, { who: TWO[1], colo: 'ROAD', instance: 0, body });
    within(t, name, r, budget);
    if (r.data && r.data.rid) w.rid = r.data.rid;
  }
});
