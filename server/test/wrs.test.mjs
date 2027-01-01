// World Rally Series '27 (src/wrs.js, src/wrsapi.js, its sessions in src/liverallies.js): the calendar (the preseason
// from 18 Dec 2026, Season 1 from Friday 1 January 2027, six sessions a weekend), the scoring (30:00 a stage not
// finished, best of up to 2 starts, the average of 3 or more, points to the top 100, best 8 rounds), a session published
// with its fixed stages (both WRCs in one table, Hardcore, no ABS/TC, the service park's 5 minutes), the API and the
// awards. node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { classify, countedStandings, loadItineraries, placeOfId, roundOf, roundsOf, roundScore, SEASONS, seasonAt, standings, startTotal, withItinerary, WRS, wrsByHolder, wrsListed, wrsSeries } from '../src/wrs.js';
import { breakBefore, liveApi, publish, seriesOf, specialsAt, timingOf, liveSessionOf } from '../src/liverallies.js';
import { wrsApi, wrsTick } from '../src/wrsapi.js';
import { MENU_NAMES } from '../src/stages.js';
import { fakeD1, sid } from './faked1.mjs';

const MIN = 60000, DAY = 86400000;
const PLACE = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
const ROUTES = Object.entries(MENU_NAMES).map(([id, name]) => ({ track: `${PLACE[id.match(/^(Alsace|Greece|MonteCarlo|Weles|Sweden)/)[1]]} ${name}`,
  stage_id: id, length: 7000 }));
const [ANN, BEN, CAT, DAN] = [sid(1), sid(2), sid(3), sid(4)];

// a made-up itinerary for every event (the real ones are secret, off the repository: tools/wrs_itinerary.mjs): in each
// event's places, SS1 a stage, SS2 another, SS3 the first again, SS4-SS6 three more (in the last place)
const idsIn = (place) => Object.keys(MENU_NAMES).filter((id) => placeOfId(id) === place);
function fakeStages(season, no) {
  const places = roundOf(season, no).places, a = idsIn(places[0]), b = idsIn(places[places.length - 1]);
  const pick = [a[0], a[1], a[0], b[2], b[3], b[4]];
  return pick.map((id, k) => ({ id, weather: k % 2 ? 'LightRain' : 'Clear', time: ['09:00', '09:30', '10:00', '14:00', '14:30', '15:00'][k] }));
}
const ITIN = new Map([0, 1].flatMap((s) => roundsOf(s).map((r) => [`${s}:${r.no}`, fakeStages(s, r.no)])));

function world() {
  const f = fakeD1({ LIVE_FROM: '2026-11-17T17:30:00Z', LIVE_PUBLIC: '1', LEAGUES_MIN_APP: '0.0.5' });
  for (const [k, stages] of ITIN) { const [s, r] = k.split(':').map(Number); f.db.prepare('INSERT INTO wrs_itineraries (season, round, stages, updated) VALUES (?, ?, ?, 0)').run(s, r, JSON.stringify(stages)); }
  for (const r of ROUTES) f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', ?, 0, ?)').run(r.track, r.length, r.stage_id);
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben'], [CAT, 'Cat'], [DAN, 'Dan']]) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  return f;
}
const player = (db, s) => (s ? { ...db.prepare('SELECT * FROM players WHERE steam_id = ?').get(s) } : null);
const call = async (fn, f, path, me, now, body = null) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.2.18 public' }, ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await fn(req, f.env, url.pathname, player(f.db, me), now);
  return { status: res.status, body: await res.json() };
};

test('the calendar: three preseason weekends from 18 Dec, Season 1 from Friday 8 January 2027 on Road to Pro\'s weeks, a week off between seasons', () => {
  assert.deepEqual(SEASONS.map((s) => new Date(s.from).toISOString().slice(0, 10)), ['2026-12-18', '2027-01-08', '2027-04-09', '2027-07-09', '2027-10-08']);
  // (Road to Pro's seasons start on Tuesday 5 January 2027, 13 weeks: each event is the Friday of its week, 3 days on)
  for (const s of SEASONS.slice(1)) assert.equal((s.from - Date.UTC(2027, 0, 5)) % (13 * 7 * DAY), 3 * DAY);
  assert.equal(new Date(SEASONS[1].from).getUTCDay(), 5);                 // a Friday
  assert.equal(roundsOf(0).length, 3);
  assert.equal(new Date(roundOf(0, 3).from).toISOString().slice(0, 10), '2027-01-01');
  assert.equal(roundsOf(1).length, 12);
  assert.equal(roundsOf(2).length, 0);                                     // (Season 2's calendar: not out yet)
  const r = roundOf(0, 1);
  assert.deepEqual(r.sessions.map((x) => new Date(x.starts).toISOString().slice(5, 16)),
    ['12-18T12:00', '12-18T20:00', '12-19T12:00', '12-19T20:00', '12-20T12:00', '12-20T20:00']);
  assert.equal(new Date(roundOf(1, 12).sessions[5].starts).toISOString(), '2027-03-28T20:00:00.000Z');
  // (no stages in the code: the itineraries are secret until their Friday; each event's places and days are)
  assert.equal(roundOf(1, 3).stages, null);
  assert.deepEqual(roundOf(0, 1).places, ['Wales', 'Greece']);
  for (const x of [...roundsOf(0, null, ITIN), ...roundsOf(1, null, ITIN)]) {
    assert.equal(x.stages.length, 6, x.name);
    // three days: day 2 opens with the SHORT service park, day 3 with the LONG one and SS6, the power stage
    assert.deepEqual(x.stages.map((s) => s.day), [1, 1, 1, 2, 2, 3], x.name);
    assert.deepEqual(x.stages.map((s) => s.zone), [null, null, null, 'short', null, 'long'], x.name);
    assert.ok(x.stages[5].power && !x.stages[4].power, x.name);
    assert.deepEqual(x.stages.map((s) => s.again), [false, false, true, false, false, false], x.name);
    assert.ok(x.places.length <= 2);
  }
  // a session gets its stages only when drawn (withItinerary): SS6 a rally of its own, the rejoin and the power stage
  const f6 = withItinerary(wrsSeries('wrs001a'), ITIN).fixed;
  assert.deepEqual(f6.stages.map((x) => !!x.leg), [false, false, false, false, false, true]);
  assert.deepEqual([f6.power, f6.rejoin], [5, 5]);
  assert.equal(withItinerary(wrsSeries('wrs001a'), new Map()), null);
  assert.equal(wrsSeries('wrs001a').fixed, undefined);
  assert.equal(seasonAt(Date.UTC(2026, 11, 15)).no, 0);
  assert.equal(seasonAt(Date.UTC(2027, 1, 1)).no, 1);
});

test('a session key is a special event of liverallies, its round fixed; listed from the Monday of its week to its close', () => {
  const s = wrsSeries('wrs001a');
  assert.equal(s.starts, Date.UTC(2026, 11, 18, 12));
  assert.equal(s.signupFrom, s.starts - 30 * MIN);
  assert.deepEqual(s.cars, ['Peugeot 206 WRC', 'Citroen Xsara WRC']);
  assert.deepEqual(s.carClasses, ['WR EVO1', 'WR EVO2']);
  assert.equal(s.wrs.counts, false);
  assert.equal(wrsSeries('wrs112f').wrs.counts, true);
  assert.equal(wrsSeries('wrs113a'), null);
  assert.equal(wrsSeries('wrs001g'), null);
  assert.equal(seriesOf('wrs001c').key, 'wrs001c');
  assert.equal(wrsByHolder('wrs0r01', Date.UTC(2026, 11, 19, 20)).key, 'wrs001d');
  assert.deepEqual(liveSessionOf({ league_id: 'wrs0r01', opens: Date.UTC(2026, 11, 19, 20) }), { series: 'wrs001d', sessionStarts: Date.UTC(2026, 11, 19, 20), special: true });
  assert.equal(wrsListed(Date.UTC(2026, 11, 13, 23, 59)).length, 0);       // (before its week: none)
  assert.equal(wrsListed(Date.UTC(2026, 11, 14)).length, 6);               // (from Monday, before the itinerary)
  assert.deepEqual([...new Set(wrsListed(Date.UTC(2026, 11, 20, 21)).map((x) => x.wrs.id))], ['s0r01']);   // (never two rounds at once)
  assert.deepEqual([...new Set(wrsListed(Date.UTC(2026, 11, 21)).map((x) => x.wrs.id))], ['s0r02']);
  assert.equal(wrsListed(Date.UTC(2026, 11, 18)).length, 6);
  assert.equal(wrsListed(Date.UTC(2026, 11, 19, 15)).length, 3);           // (Saturday afternoon: Sat 20:00 and Sunday's two... and Sat 12:00 till 14:30)
  assert.ok(specialsAt(Date.UTC(2026, 11, 18, 1)).some((x) => x.key === 'wrs001a'));
});

test("a session's own standings count a stage not finished as 30:00 and rank every start over by it (19 Dec 2026)", () => {
  const st = (ms, pos) => ({ totalMs: ms, pos });
  const rows = [
    { steamId: 'a', name: 'A', status: 'finished', done: 3, totalMs: 900, rank: 1, gapMs: 0, stages: [st(300, 1), st(300, 1), st(300, 1)] },
    { steamId: 'b', name: 'B', status: 'dnf', done: 1, reason: 'retired', stages: [st(250, 1), { retired: true, totalMs: null }] },
    { steamId: 'c', name: 'C', status: 'running', done: 1, stages: [st(400, 2)] },
    { steamId: 'd', name: 'D', status: 'dnf', done: 0, reason: 'did not start', stages: [] },
    { steamId: 'e', name: 'E', status: 'dnf', done: 0, reason: 'retired or left the stage', stages: [] },
  ];
  const out = countedStandings(rows, 3);
  assert.deepEqual(out.map((r) => [r.steamId, r.rank, r.totalMs]),
    [['a', 1, 900], ['b', 2, 250 + 2 * WRS.dnfMs], ['e', 3, 3 * WRS.dnfMs], ['c', null, undefined], ['d', null, undefined]]);
  const b = out[1];
  assert.equal(b.status, 'dnf');                      // (still a DNF, with its reason, now with a total and a place)
  assert.ok(b.classified);
  assert.equal(b.gapMs, 250 + 2 * WRS.dnfMs - 900);
  assert.deepEqual(b.stages.map((x) => [x.totalMs, !!x.counted]), [[250, false], [WRS.dnfMs, true], [WRS.dnfMs, true]]);
  assert.equal(rows[1].totalMs, undefined);            // (the rows given are left as they were)
});

test('the scoring: 30:00 a stage not finished; best of 1 or 2 starts, the average of 3 or more; points to the top 100, the power stage to its top 20', () => {
  const st = (ms) => ({ totalMs: ms });
  const fin = (k) => ({ status: 'finished', done: 6, stages: Array.from({ length: 6 }, () => st(k)) });
  assert.equal(startTotal(fin(300000), 6).totalMs, 1800000);
  // a DNF on SS3 after two stages: those two, then 4 x 30:00
  assert.equal(startTotal({ status: 'dnf', done: 2, reason: 'SS3 started again', stages: [st(300000), st(300000), st(310000)] }, 6).totalMs, 600000 + 4 * WRS.dnfMs);
  assert.equal(startTotal({ status: 'dsq', done: 6, stages: Array.from({ length: 6 }, () => st(1)) }, 6).totalMs, 6 * WRS.dnfMs);
  assert.equal(startTotal({ status: 'dnf', done: 0, reason: 'did not start', stages: [] }, 6), null);   // registered, never started
  assert.equal(startTotal({ status: 'running', done: 3, stages: [] }, 6), null);                         // not over yet
  assert.equal(startTotal({ status: 'finished', done: 6, stages: [st(1000), { cancelled: true, totalMs: 0 }, st(1000), st(1000), st(1000), st(1000)] }, 6).totalMs, 5000);
  assert.equal(roundScore([100, 90]), 90);
  assert.equal(roundScore([100, 90, 110]), 100);
  assert.equal(roundScore([100]), 100);
  assert.deepEqual(WRS.points.slice(0, 11), [100, 90, 82, 76, 71, 67, 64, 61, 58, 55, 54]);
  assert.equal(WRS.points.length, 100);
  assert.deepEqual([50, 51, 55, 56, 95, 96, 100].map((p) => WRS.points[p - 1]), [15, 10, 10, 9, 2, 1, 1]);
  assert.ok(WRS.points.every((p, i) => i === 0 || p <= WRS.points[i - 1]));
  assert.deepEqual([WRS.powerPoints.length, WRS.powerPoints[0], WRS.powerPoints[19]], [20, 20, 1]);
  const row = (steamId, k, status = 'finished') => ({ steamId, name: steamId, status, done: 6, stages: Array.from({ length: 6 }, () => st(k)) });
  const cls = classify([
    { key: 'a', label: 'Fri 12:00 UTC', rows: [row('ann', 300000), row('ben', 290000), row('cat', 280000)] },
    { key: 'b', label: 'Fri 20:00 UTC', rows: [row('ann', 270000), row('cat', 400000)] },
    { key: 'c', label: 'Sat 12:00 UTC', rows: [row('cat', 400000)] },
  ]);
  // Ann: best of 2 (27x6); Ben: 29x6; Cat: 3 starts, average (28+40+40)/3 = 36 a stage. The power stage (SS6): each one's best
  // that weekend, Ann 4:30 (20 points), Cat 4:40 (19), Ben 4:50 (18)
  assert.deepEqual(cls.map((d) => [d.steamId, d.place, d.eventPoints, d.powerPoints, d.points, d.average]),
    [['ann', 1, 100, 20, 120, false], ['ben', 2, 90, 18, 108, false], ['cat', 3, 82, 19, 101, true]]);
  assert.deepEqual(WRS.powerPoints.slice(0, 3), [20, 19, 18]);
  assert.equal(WRS.powerPoints.length, 20);
  // a DNF (or a stage counted 30:00) earns no power points
  assert.equal(startTotal({ status: 'dnf', done: 5, stages: [st(1), st(1), st(1), st(1), st(1)] }, 6).powerMs, null);
  const tie = classify([{ key: 'a', label: 'x', rows: [row('a', 1000), row('b', 1000), row('c', 2000)] }]);
  assert.deepEqual(tie.map((d) => d.place), [1, 1, 3]);
});

test('the season: best 8 rounds count; ties by wins, then 2nds', () => {
  const rounds = Array.from({ length: 10 }, (_, k) => ({ no: k + 1, rows: [{ steamId: 'ann', name: 'Ann', place: 2, points: 90 }, { steamId: 'ben', name: 'Ben', place: 1, points: 100 }]
    .filter((x) => !(x.steamId === 'ben' && k >= 8)) }));
  const t = standings(rounds);
  // Ann: 10 x 90, best 8 = 720; Ben: 8 x 100 = 800
  assert.deepEqual(t.map((d) => [d.steamId, d.points, d.place, d.wins]), [['ben', 800, 1, 8], ['ann', 720, 2, 0]]);
  assert.equal(Object.values(t[1].rounds).filter((x) => x.dropped).length, 2);
  const tie = standings([{ no: 1, rows: [{ steamId: 'a', name: 'A', place: 1, points: 100 }, { steamId: 'b', name: 'B', place: 2, points: 90 }] },
    { no: 2, rows: [{ steamId: 'b', name: 'B', place: 1, points: 100 }, { steamId: 'a', name: 'A', place: 3, points: 90 }] }]);
  assert.deepEqual(tie.map((d) => [d.steamId, d.points]), [['b', 190], ['a', 190]]);    // equal points, a win each: B's 2nd beats A's 3rd
  assert.deepEqual(tie.map((d) => d.place), [1, 2]);
});

test('a session published: its round\'s stages, both WRCs in one table, Hardcore with no ABS or TC, 5 minutes at the service park', async () => {
  const f = world();
  const s = wrsSeries('wrs001a'), T = s.starts;
  // registration: 30 minutes before, either WRC, nothing else
  assert.equal((await call(liveApi, f, `/api/liverallies/wrs001a/${T}/signup`, ANN, T - 31 * MIN, { car: 'Peugeot 206 WRC' })).status, 409);
  assert.equal((await call(liveApi, f, `/api/liverallies/wrs001a/${T}/signup`, ANN, T - 20 * MIN, { car: 'Skoda Fabia RS Rally2' })).status, 422);
  assert.equal((await call(liveApi, f, `/api/liverallies/wrs001a/${T}/signup`, ANN, T - 20 * MIN, { car: 'Peugeot 206 WRC' })).status, 200);
  assert.equal((await call(liveApi, f, `/api/liverallies/wrs001a/${T}/signup`, BEN, T - 10 * MIN, { car: 'Citroen Xsara WRC' })).status, 200);
  const evId = await publish(f.env, s, T, T + 1000, () => 0.5);
  assert.ok(evId > 0);
  const ev = f.db.prepare('SELECT * FROM league_events WHERE id = ?').get(evId);
  assert.equal(ev.league_id, 'wrs0r01');
  assert.deepEqual(JSON.parse(ev.cars), ['Peugeot 206 WRC', 'Citroen Xsara WRC']);
  assert.equal(ev.one_table, 1);
  const rules = JSON.parse(ev.rules);
  assert.equal(rules.hardcore, true);
  assert.equal(rules.assists, 'off');
  assert.equal(rules.start, 'complete', 'the Complete start, as every ranked session of ours');
  assert.equal(rules.penalty, 'realistic');
  const stages = JSON.parse(ev.stages);
  assert.deepEqual(stages.map((x) => x.track), ITIN.get('0:1').map((x) => ROUTES.find((r) => r.stage_id === x.id).track));
  assert.deepEqual(stages.map((x) => x.service), [true, false, false, true, false, true]);
  assert.deepEqual(stages.map((x) => x.day), [1, 1, 1, 2, 2, 3]);
  assert.deepEqual(stages.map((x) => x.zone || null), [null, null, null, 'short', null, 'long']);
  assert.deepEqual(stages.map((x) => !!x.leg), [false, false, false, false, false, true]);   // (SS6: a rally of its own in the game)
  assert.ok(stages[5].power);
  assert.equal(rules.rejoin, 5);
  assert.deepEqual(stages.map((x) => x.weather), ITIN.get('0:1').map((x) => x.weather));
  const T2 = timingOf(ev);
  assert.deepEqual([1, 2, 3, 4, 5].map((no) => breakBefore(T2, no) / MIN), [2, 2, 5, 2, 5]);
  // the queue after SS3 (into SS4): 5 minutes; after SS1: 2
  f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated) VALUES (?, ?, 'Peugeot 206 WRC', 'running', 3, 0, ?, ?)`).run(evId, ANN, T, T);
  f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated) VALUES (?, ?, 'Citroen Xsara WRC', 'running', 1, 0, ?, ?)`).run(evId, BEN, T, T);
  const fin = T + 40 * MIN;
  const qa = await call(liveApi, f, `/api/liverallies/wrs001a/${T}/queue`, ANN, fin, { no: 3, finishedAt: fin });
  assert.equal(qa.body.slot.readyAt, fin + 5 * MIN);
  const qb = await call(liveApi, f, `/api/liverallies/wrs001a/${T}/queue`, BEN, fin, { no: 1, finishedAt: fin });
  assert.equal(qb.body.slot.readyAt, fin + 2 * MIN);
  // the session's view: the series' rules for the app
  const v = await call(liveApi, f, `/api/liverallies/wrs001a/${T}`, ANN, fin);
  assert.equal(v.body.live.serviceS, 300);
  assert.equal(v.body.live.breakS, 120);
  assert.equal(v.body.series.wrs.id, 's0r01');
  assert.equal(v.body.series.logoKey, 'wrs');
});

test('the itineraries refused by the database are not "none": nothing kept, the session published with the next look (1 Jan 2027)', async (t) => {
  const said = t.mock.method(console, 'error', () => {});
  const f = world(), s = wrsSeries('wrs001a'), T = s.starts, real = f.env.DB;
  for (const who of [ANN, BEN]) await call(liveApi, f, `/api/liverallies/wrs001a/${T}/signup`, who, T - 10 * MIN, { car: 'Peugeot 206 WRC' });
  let refuse = true;
  const no = () => { throw new Error('D1_ERROR: D1 DB is overloaded. Too many resources consumed within a 10 second window.'); };
  f.env.DB = { batch: real.batch, prepare: (q) => (refuse && /wrs_itineraries/.test(q) ? { all: async () => no() } : real.prepare(q)) };
  await assert.rejects(loadItineraries(f.env, T), /overloaded/);
  await assert.rejects(publish(f.env, s, T, T + 1000), /overloaded/);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM live_sessions').get().n, 0, 'nothing claimed');
  refuse = false;
  assert.ok(await publish(f.env, s, T, T + 3000) > 0);
  // a round that has none, and a database without the table: read, and nothing to draw (said in the log)
  for (const sql of ['DELETE FROM wrs_itineraries', 'DROP TABLE wrs_itineraries']) {
    const g = world();
    for (const who of [ANN, BEN]) await call(liveApi, g, `/api/liverallies/wrs001a/${T}/signup`, who, T - 10 * MIN, { car: 'Peugeot 206 WRC' });
    g.db.exec(sql);
    assert.equal((await loadItineraries(g.env, T)).size, 0);
    assert.equal(await publish(g.env, s, T, T + 1000), 0);
  }
  assert.match(said.mock.calls.map((c) => c.arguments.join(' ')).join('\n'), /no itinerary for wrs001a/);
});

test('a driver who retired comes back for SS6 (the power stage): the stages missed count 30:00, the SS6 queue after the long service', async () => {
  const f = world();
  const s = wrsSeries('wrs001a'), T = s.starts;
  for (const who of [ANN, BEN, CAT]) await call(liveApi, f, `/api/liverallies/wrs001a/${T}/signup`, who, T - 10 * MIN, { car: 'Peugeot 206 WRC' });
  const evId = await publish(f.env, s, T, T + 1000, () => 0.5);
  const put = (who, status, done, reason = null) => f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, reason, done,
    total_ms, started, updated) VALUES (?, ?, 'Peugeot 206 WRC', ?, ?, ?, 0, ?, ?)`).run(evId, who, status, reason, done, T, T);
  put(ANN, 'finished', 6);
  put(BEN, 'dnf', 2, 'SS3 started again');           // (retired on SS3: SS1 and SS2 driven)
  put(CAT, 'dnf', 0, 'did not start');               // (never started: no way back)
  for (let k = 0; k < 2; k++) f.db.prepare('INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created) VALUES (?, ?, ?, 300000, 0, 0)').run(evId, BEN, k);
  // (Ann and Ben started SS1 in their turns)
  f.db.prepare('UPDATE live_slots SET turn_at = slot_at, started = slot_at + 5000 WHERE event_id = ? AND stage_no = 0 AND steam_id IN (?, ?)').run(evId, ANN, BEN);
  const now = T + 30 * MIN;
  // (everyone done but Ben may come back: the session is still under way, not over early)
  const over = await call(liveApi, f, '/api/liverallies', ANN, now);
  assert.ok(over.body.sessions.some((x) => x.series === 'wrs001a' && x.phase === 'running'));
  const v = await call(liveApi, f, `/api/liverallies/wrs001a/${T}`, BEN, now);
  assert.equal(v.body.me.rejoin, 6);
  assert.equal(v.body.resultsOut, false);
  assert.equal((await call(liveApi, f, `/api/liverallies/wrs001a/${T}`, ANN, now)).body.me.rejoin, undefined);
  assert.equal((await call(liveApi, f, `/api/liverallies/wrs001a/${T}/rejoin`, CAT, now, {})).status, 409);
  const r = await call(liveApi, f, `/api/liverallies/wrs001a/${T}/rejoin`, BEN, now, {});
  assert.equal(r.status, 200);
  const e = f.db.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').get(evId, BEN);
  assert.deepEqual([e.status, e.done], ['running', 5]);
  assert.deepEqual(f.db.prepare('SELECT stage_no, time_ms FROM league_stage_times WHERE event_id = ? AND steam_id = ? ORDER BY stage_no').all(evId, BEN)
    .map((x) => [x.stage_no, x.time_ms]), [[0, 300000], [1, 300000], [2, WRS.dnfMs], [3, WRS.dnfMs], [4, WRS.dnfMs]]);
  const slot = f.db.prepare('SELECT * FROM live_slots WHERE event_id = ? AND steam_id = ? AND stage_no = 5').get(evId, BEN);
  assert.equal(slot.slot_at, now + 5 * MIN);          // (the long service park's break)
  // (out of an earlier stage's queue, his row still says so: not OUT any more, SS6 next; in game 15 Dec 2026)
  f.db.prepare("UPDATE live_slots SET out = 'dnf' WHERE event_id = ? AND steam_id = ? AND stage_no = 2").run(evId, BEN);
  const back = (await call(liveApi, f, `/api/liverallies/wrs001a/${T}`, BEN, now + 1000)).body.me;
  assert.equal(back.out, null);
  assert.equal(back.next.no, 5);
  assert.equal((await call(liveApi, f, `/api/liverallies/wrs001a/${T}/rejoin`, BEN, now + MIN, {})).status, 409);   // (once)
});

test('a driver who finished SS5 and missed the SS6 start joins its queue once more, the car as it was; a second miss is the end', async () => {
  const f = world();
  const s = wrsSeries('wrs001a'), T = s.starts, L = `/api/liverallies/wrs001a/${T}`;
  for (const who of [ANN, BEN]) await call(liveApi, f, `${L}/signup`, who, T - 10 * MIN, { car: 'Peugeot 206 WRC' });
  const evId = await publish(f.env, s, T, T + 1000, () => 0.5);
  const put = (who, status, done) => f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated)
    VALUES (?, ?, 'Peugeot 206 WRC', ?, ?, 0, ?, ?)`).run(evId, who, status, done, T, T);
  put(ANN, 'finished', 6);
  put(BEN, 'running', 5);
  for (let k = 0; k < 5; k++) f.db.prepare('INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created) VALUES (?, ?, ?, 300000, 0, 0)').run(evId, BEN, k);
  f.db.prepare('UPDATE live_slots SET turn_at = slot_at, started = slot_at + 5000 WHERE event_id = ? AND stage_no = 0').run(evId);
  const entry = () => f.db.prepare('SELECT status, done, reason, total_ms FROM league_entries WHERE event_id = ? AND steam_id = ?').get(evId, BEN);
  // (nobody starts: their turn passes until the queue takes them out)
  const missAll = async (from) => {
    let at = from;
    for (let k = 0; k < 60 && entry().status === 'running'; k++) { at += 20000; await call(liveApi, f, L, BEN, at); }
    return at;
  };
  const fin = T + 30 * MIN;
  assert.equal((await call(liveApi, f, `${L}/queue`, BEN, fin, { no: 5, finishedAt: fin })).status, 200);
  const out = await missAll(fin + 5 * MIN);
  assert.deepEqual([entry().status, entry().reason], ['dnf', 'did not start SS6']);
  const v = (await call(liveApi, f, L, BEN, out)).body;
  assert.deepEqual([v.me.rejoin, v.me.missed, v.resultsOut], [6, true, false]);
  const list = (await call(liveApi, f, '/api/liverallies', BEN, out)).body.sessions.find((x) => x.series === 'wrs001a');
  assert.equal(list.phase, 'running');                 // (not over: they may come back)
  assert.equal(list.entry.rejoin, 6);
  assert.equal((await call(liveApi, f, `${L}/rejoin`, BEN, out, {})).status, 200);
  assert.deepEqual({ ...entry() }, { status: 'running', done: 5, reason: 'missed the start once: SS6', total_ms: 1500000 });   // (no 30:00: every stage driven)
  assert.doesNotMatch(entry().reason, /^back for SS/);  // (the app would give them a repaired car: leagues.py REJOIN)
  const back = (await call(liveApi, f, L, BEN, out + 1000)).body.me;
  assert.deepEqual([back.out, back.next.no, back.rejoin], [null, 5, undefined]);
  assert.equal(f.db.prepare('SELECT slot_at FROM live_slots WHERE event_id = ? AND steam_id = ? AND stage_no = 5').get(evId, BEN).slot_at, out + 5 * MIN);
  const again = await missAll(out + 5 * MIN);
  assert.deepEqual([entry().status, entry().reason], ['dnf', 'did not start SS6 again']);
  assert.equal((await call(liveApi, f, L, BEN, again)).body.me.rejoin, undefined);
  assert.equal((await call(liveApi, f, `${L}/rejoin`, BEN, again, {})).status, 409);
});

test('the API: the season, its itinerary only from Friday 00:00, a round\'s classification; the awards once a round is over', async () => {
  const f = world();
  const before = await call(wrsApi, f, '/api/wrs?season=1', null, Date.UTC(2027, 0, 7, 12));
  assert.equal(before.status, 200);
  assert.equal(before.body.rounds.length, 12);
  assert.equal(before.body.rounds[0].stages, null);                 // (the itinerary: Friday 8 January 00:00)
  assert.equal(before.body.rounds[0].state, 'upcoming');
  const out = await call(wrsApi, f, '/api/wrs/s1r01', null, Date.UTC(2027, 0, 8, 0, 1));
  assert.equal(out.body.round.stages.length, 6);
  assert.equal(out.body.round.state, 'itinerary');
  assert.equal(out.body.round.km, 42);                             // (6 x 7 km in this world)
  assert.equal((await call(wrsApi, f, '/api/wrs/s1r13', null, Date.UTC(2027, 0, 8))).status, 404);

  // round 1 driven: Ann twice (her best counts), Ben once, Cat a DNF on SS2
  const r = roundOf(1, 1);
  const add = (slot, rows, rr = r) => {
    const x = rr.sessions[slot];
    f.db.prepare(`INSERT INTO league_events (league_id, name, rally, car, car_class, rules, stages, opens, closes, created, only_ids, cars, one_table)
      VALUES (?, 'x', 'Monte Carlo', NULL, 'WR EVO1', '{}', ?, ?, ?, 0, ?, '["Peugeot 206 WRC","Citroen Xsara WRC"]', 1)`)
      .run('wr' + rr.id, JSON.stringify(Array.from({ length: 6 }, () => ({ track: 'x', day: 1, weather: 'Clear', time: '09:00' }))), x.starts, x.starts + WRS.openMs, JSON.stringify(rows.map((y) => y[0])));
    const id = f.db.prepare('SELECT MAX(id) AS id FROM league_events').get().id;
    f.db.prepare('INSERT INTO live_sessions (series, starts, event_id, created) VALUES (?, ?, ?, 0)').run(x.key, x.starts, id);
    for (const [who, stageMs, n, status] of rows) {
      f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, reason, done, total_ms, started, updated) VALUES (?, ?, 'Peugeot 206 WRC', ?, ?, ?, 0, ?, ?)`)
        .run(id, who, status, status === 'dnf' ? 'retired' : null, n, x.starts, x.starts);
      for (let k = 0; k < n; k++) f.db.prepare('INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created) VALUES (?, ?, ?, ?, 0, 0)').run(id, who, k, stageMs);
    }
  };
  add(0, [[ANN, 300000, 6, 'finished'], [CAT, 290000, 1, 'dnf']]);
  add(3, [[ANN, 280000, 6, 'finished'], [BEN, 285000, 6, 'finished']]);
  const now = r.ends + MIN;
  const rd = await call(wrsApi, f, '/api/wrs/s1r01', ANN, now);
  // (points with the power stage's: Ann's best SS6 4:40 = 20, Ben 4:45 = 19, Cat retired = 0)
  assert.deepEqual(rd.body.classification.map((d) => [d.name, d.place, d.points, d.powerPoints, d.starts.length]), [['Ann', 1, 120, 20, 2], ['Ben', 2, 109, 19, 1], ['Cat', 3, 82, 0, 1]]);
  assert.equal(rd.body.classification[2].scoreMs, 290000 + 5 * WRS.dnfMs);
  const season = await call(wrsApi, f, '/api/wrs?season=1', ANN, now);
  assert.deepEqual(season.body.standings.map((d) => [d.name, d.points]), [['Ann', 120], ['Ben', 109], ['Cat', 82]]);
  assert.equal(season.body.rounds[0].state, 'final');
  assert.equal(season.body.rounds[0].podium[0].name, 'Ann');
  assert.equal(season.body.me.place, 1);
  // the awards: the podium once, not twice
  assert.ok(await wrsTick(f.env, now) > 0);
  assert.equal(await wrsTick(f.env, now + MIN), 0);
  assert.deepEqual(f.db.prepare('SELECT steam_id, place FROM wrs_awards ORDER BY place').all().map((x) => [x.steam_id, x.place]), [[ANN, 1], [BEN, 2], [CAT, 3]]);
  // the preseason: points and standings all the same (the user, 21 Dec 2026: "So that we can practice showing
  // standings"), but no trophies or badge
  const pre = await call(wrsApi, f, '/api/wrs?season=0', null, Date.UTC(2026, 11, 16));
  assert.equal(pre.body.season.counts, false);
  assert.equal(pre.body.season.scored, true);
  assert.deepEqual(pre.body.standings, []);
  assert.equal(pre.body.next, 's0r01');
  const p1 = roundOf(0, 1);
  add(5, [[BEN, 280000, 6, 'finished'], [ANN, 290000, 6, 'finished']], p1);
  const pnow = p1.ends + MIN;
  const prd = await call(wrsApi, f, '/api/wrs/s0r01', null, pnow);
  assert.deepEqual(prd.body.classification.map((d) => [d.name, d.place, d.points]), [['Ben', 1, 120], ['Ann', 2, 109]]);
  const pseason = await call(wrsApi, f, '/api/wrs?season=0', null, pnow);
  assert.deepEqual(pseason.body.standings.map((d) => [d.name, d.place, d.points, d.wins]), [['Ben', 1, 120, 1], ['Ann', 2, 109, 0]]);
  assert.equal(await wrsTick(f.env, pnow), 0);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM wrs_awards WHERE season = 0').get().n, 0);
  void DAY; void DAN;
});
