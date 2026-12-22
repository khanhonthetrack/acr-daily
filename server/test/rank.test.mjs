// RANK (src/rankpoints.js) on a real SQLite (schema.sql, node:sqlite): which sessions count, their places, each taken once
// after late results are over, everyone from 1200, and the pages' data.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { RANK, rankable, rankRule, rankTick, sessionPlaces } from '../src/rankpoints.js';
import { driversApi } from '../src/drivers.js';
import { fakeD1, sid } from './faked1.mjs';

const MIN = 60000, HOUR = 3600000;
const FROM = '2026-12-23T00:00:00Z', T0 = Date.parse(FROM);
const EMAIL = '1' + '0'.repeat(15) + '7';

function world(n = 8) {
  const f = fakeD1({ RANK_FROM: FROM, RATING_FROM: '2026-10-12', LIVE_FROM: '2026-11-18' });
  for (let i = 0; i < n; i++) f.db.prepare('INSERT INTO players (steam_id, name, created, country) VALUES (?, ?, 0, ?)').run(sid(i), `Driver ${i}`, i % 2 ? 'pl' : 'fi');
  return f;
}
let nextId = 100;
/** A session over: its drivers in order; done: how many finished (the first ones), the rest DNFs (none: no entry). */
function session(f, { series = 'rally2', starts = T0 + HOUR, ids, done = ids.length, entries = ids.length, stages = 1, closes = starts + 105 * MIN }) {
  const id = nextId++;
  f.db.prepare(`INSERT INTO league_events (id, league_id, name, rally, car, car_class, rules, stages, opens, closes, created, only_ids)
    VALUES (?, 'liverly2', 'S', 'Wales', NULL, 'Rally2/R5', '{}', ?, ?, ?, 0, ?)`)
    .run(id, JSON.stringify(Array.from({ length: stages }, () => ({ track: 'Wales X', stageId: 'x' }))), starts, closes, JSON.stringify(ids));
  f.db.prepare('INSERT INTO live_sessions (series, starts, event_id, created) VALUES (?, ?, ?, 0)').run(series, starts, id);
  ids.slice(0, entries).forEach((s, i) => {
    const fin = i < done;
    f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, reason, done, on_stage, total_ms, started, updated)
      VALUES (?, ?, 'Skoda Fabia RS Rally2', ?, ?, ?, NULL, ?, ?, ?)`).run(id, s, fin ? 'finished' : 'dnf', fin ? null : 'retired', fin ? stages : 0, fin ? 100000 + i * 1000 : 0, starts, starts);
    if (fin) for (let k = 0; k < stages; k++) {
      f.db.prepare(`INSERT INTO league_stage_times (event_id, stage_no, steam_id, time_ms, penalty_ms, created) VALUES (?, ?, ?, ?, 0, ?)`)
        .run(id, k, s, (100000 + i * 1000) / stages, starts);
    }
  });
  return { id, closes };
}
const ranks = (f) => new Map(f.db.prepare('SELECT steam_id, rating, races, peak FROM rank_ratings').all().map((r) => [r.steam_id, r]));
const ids = (n, from = 0) => Array.from({ length: n }, (_, i) => sid(i + from));

test('what counts: the hourly and the World Rally Series sessions from RANK_FROM on, never custom or special ones', () => {
  const env = { RANK_FROM: FROM };
  assert.deepEqual(['rally2', 'junior', 'classic', 'sixties', 'wrs002a', 'skoda', 'santa12', 'cuabcd'].map((k) => rankable(env, k, T0)),
    [true, true, true, true, true, false, false, false]);
  assert.equal(rankable(env, 'rally2', T0 - 1), false);
  assert.equal(rankable({}, 'rally2', T0), false);
  assert.deepEqual(rankRule(env, 'rally2', T0, [sid(1), sid(2), EMAIL]), { min: 6, have: 3 });   // (an email account counts too)
  assert.equal(rankRule(env, 'skoda', T0, [sid(1)]), null);
});

test('the places: finishers by time, equal times share one, everyone else last together', () => {
  const [a, b, c, d, e] = ids(5);
  const rows = [{ steamId: b, status: 'finished', totalMs: 100 }, { steamId: a, status: 'finished', totalMs: 100 },
    { steamId: c, status: 'finished', totalMs: 120 }, { steamId: d, status: 'dsq', totalMs: 90 }];      // (e: no row at all)
  assert.deepEqual(Object.fromEntries(sessionPlaces('rally2', rows, [a, b, c, d, e], 3).map((p) => [p.steamId, p.pos])),
    { [a]: 1, [b]: 1, [c]: 3, [d]: 4, [e]: 4 });
});

test('a session of 6: everyone from 1200, the winner up, a no-show down as a DNF; taken once, only when settled', async () => {
  const f = world();
  const s = session(f, { ids: ids(6), done: 4, entries: 5 });               // (4 finish, 1 DNF, 1 never started)
  assert.deepEqual(await rankTick(f.env, s.closes + 34 * MIN), []);         // (late results may still come)
  const got = await rankTick(f.env, s.closes + 35 * MIN);
  assert.deepEqual(got, [{ ref: `live:${s.id}`, drivers: 6, rated: true }]);
  const r = ranks(f);
  assert.equal(r.size, 6);
  assert.ok(r.get(sid(0)).rating > 1200 && r.get(sid(0)).rating > r.get(sid(1)).rating && r.get(sid(3)).rating < r.get(sid(2)).rating);
  assert.equal(r.get(sid(4)).rating, r.get(sid(5)).rating);                 // (the DNF and the no-show: last together)
  assert.ok(r.get(sid(5)).rating < 1200 && r.get(sid(5)).peak === 1200);
  assert.deepEqual(await rankTick(f.env, s.closes + 60 * MIN), []);         // (once)
  assert.equal(ranks(f).get(sid(0)).races, 1);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM ratings').get().n, 0);   // (the dailies' rating is not touched)
});

test('fewer than 6 signed up: marked, nothing moves; 6 with an email account: ranked; before RANK_FROM: not looked at', async () => {
  const f = world();
  f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(EMAIL, 'Mail');
  const a = session(f, { ids: ids(5) }), b = session(f, { series: 'junior', ids: [...ids(5), EMAIL], starts: T0 + 2 * HOUR });
  session(f, { series: 'classic', ids: ids(7), starts: T0 - HOUR });
  const got = await rankTick(f.env, b.closes + 35 * MIN);
  assert.deepEqual(got.map((x) => [x.ref, x.drivers, x.rated]), [[`live:${a.id}`, 5, false], [`live:${b.id}`, 6, true]]);
  assert.deepEqual([ranks(f).size, ranks(f).get(EMAIL).races], [6, 1]);
  assert.deepEqual(await rankTick(f.env, b.closes + 60 * MIN), []);
});

test('the sessions in the order they closed, a few a run; the next one starts from what the last one gave', async () => {
  const f = world();
  const all = [1, 2, 3, 4].map((h) => session(f, { ids: ids(6), starts: T0 + h * HOUR, series: ['rally2', 'junior', 'classic', 'sixties'][h - 1] }));
  const now = all[3].closes + 35 * MIN;
  assert.deepEqual((await rankTick(f.env, now)).map((x) => x.ref), all.slice(0, RANK.perRun).map((s) => `live:${s.id}`));
  assert.deepEqual((await rankTick(f.env, now)).map((x) => x.ref), [`live:${all[3].id}`]);
  const h = f.db.prepare('SELECT delta, after FROM rank_history WHERE steam_id = ? ORDER BY ref').all(sid(0));
  assert.equal(h.length, 4);
  assert.ok(h[1].delta < h[0].delta);                                       // (the same win is worth less from higher up)
  assert.equal(Math.round(h[3].after * 10), Math.round(ranks(f).get(sid(0)).rating * 10));
});

test('a World Rally Series session: a DNF placed by how far it got (30:00 a stage not finished)', () => {
  const [a, b, c] = ids(3);
  const st = (...ms) => ms.map((v) => (v == null ? null : { totalMs: v }));
  const rows = [{ steamId: a, status: 'finished', totalMs: 300000, done: 2, stages: st(150000, 150000) },
    { steamId: b, status: 'dnf', totalMs: 160000, done: 1, stages: st(160000, null) }];              // (c: never started)
  assert.deepEqual(Object.fromEntries(sessionPlaces('wrs002a', rows, [a, b, c], 2).map((p) => [p.steamId, p.pos])), { [a]: 1, [b]: 2, [c]: 3 });
});

test('the pages: /api/ranking?kind=rank, the driver page\'s number, graph and each ranked result\'s change', async () => {
  const f = world();
  const s = session(f, { ids: ids(6) });
  await rankTick(f.env, s.closes + 35 * MIN);
  const call = async (path, now = s.closes + HOUR) => {
    const url = new URL('https://acrdaily.com' + path);
    const j = (o, status = 200) => ({ status, data: o });
    return (await driversApi(new Request(url), f.env, url.pathname, url, { steam_id: sid(1) }, true, now,
      { json: j, err: (m, st) => j({ error: m }, st), site: 'https://acrdaily.com', namesChanged() {} })).data;
  };
  const rk = await call('/api/ranking?kind=rank');
  assert.deepEqual([rk.kind, rk.total, rk.rows[0].steamId, rk.rows[0].rank, rk.me.rank, rk.ratingOn], ['rank', 6, sid(0), 1, 2, true]);
  assert.ok(rk.rows[0].rating > 1200);
  assert.deepEqual((await call('/api/ranking?kind=rank&country=pl')).rows.map((x) => x.steamId), [sid(1), sid(3), sid(5)]);
  assert.deepEqual([(await call('/api/ranking')).kind, (await call('/api/ranking')).total], ['rating', 0]);
  const d = await call(`/api/drivers/${sid(0)}?full=1`);
  assert.deepEqual([d.rankOn, d.rankRating.rank, d.rankRating.of, d.rankRating.races], [true, 1, 6, 1]);
  assert.deepEqual(d.rankHistory.map((h) => [h.ref, h.name, h.at, h.rating]), [[`live:${s.id}`, 'Rally2', T0 + HOUR, d.rankRating.rating]]);
  assert.equal(d.rating, null);
  // (before RANK_FROM: it starts soon)
  assert.equal((await call('/api/ranking?kind=rank', T0 - 1)).ratingOn, false);
  assert.equal((await call(`/api/drivers/${sid(0)}?full=1`, T0 - 1)).rankOn, false);
  assert.equal((await call('/api/ranking?kind=rank', T0)).ratingOn, true);
});
