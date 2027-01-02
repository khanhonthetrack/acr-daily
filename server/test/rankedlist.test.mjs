// RANKED's list (GET /api/liverallies): what is the same for everybody kept for 20 s, each driver's own part asked at every look (#257, 1 Jan 2027:
// 15 calls to the database a look, and 49 looks in 69 refused). The answer field by field, built there and then and put together from a copy;
// what a look costs; what is mine is never from the copy; the database refusing. node --test test/rankedlist.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import worker from '../src/index.js';
import { LIVE, liveApi, rallyOfWeek, SERIES, seriesOf, sessionsBetween, timesOf } from '../src/liverallies.js';
import { MENU_NAMES } from '../src/stages.js';
import { fakeD1, sid } from './faked1.mjs';

const MIN = 60000, HOUR = 60 * MIN, H = Date.UTC(2026, 10, 18, 8, 0);      // (Wed 18 Nov 2026, 08:00 UTC: a Rally2 session)
const [ANN, BEN, CAT] = [sid(1), sid(2), sid(3)], CAR = 'Skoda Fabia RS Rally2', LIST = '/api/liverallies';
const PLACE = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
const ROUTES = Object.entries(MENU_NAMES).map(([id, name]) => ({ track: `${PLACE[id.match(/^(Alsace|Greece|MonteCarlo|Weles|Sweden)/)[1]]} ${name}`, stage_id: id }));

/** Three drivers (Ben in a team); calls: what was asked of the database (a batch is one), calls.refuse(sql): which of it is refused, as on 1 January. */
function world() {
  const f = fakeD1({ LIVE_FROM: '2026-11-18', LIVE_PUBLIC: '1', CREDITS_FROM: '2026-10-12' }), real = f.env.DB, calls = f.calls = { n: 0, sql: [], refuse: () => false };
  for (const r of ROUTES) f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', 7000, 0, ?)').run(r.track, r.stage_id);
  for (const [s, n, c] of [[ANN, 'Ann', null], [BEN, 'Ben', 'nl'], [CAT, 'Cat', null]]) f.db.prepare('INSERT INTO players (steam_id, name, country, created) VALUES (?, ?, ?, 0)').run(s, n, c);
  f.db.prepare("INSERT INTO teams (id, name, tag, tag_key, color, captain, code, created) VALUES ('1', 'Team', 'TT', 'TT', '#fff', ?, 'c', 0)").run(BEN);
  f.db.prepare("INSERT INTO team_members (team_id, steam_id, joined) VALUES ('1', ?, 0)").run(BEN);
  const ask = (sql, go) => {
    calls.n += 1;
    calls.sql.push(sql);
    if (calls.refuse(sql)) throw new Error('D1_ERROR: D1 DB is overloaded. Too many resources consumed within a 10 second window.');
    return go();
  };
  const st = (x, sql) => ({ x, sql, bind: (...a) => st(x.bind(...a), sql), ...Object.fromEntries(['first', 'all', 'run'].map((k) => [k, async () => ask(sql, () => x[k]())])) });
  f.env.DB = { prepare: (sql) => st(real.prepare(sql), sql), batch: async (l) => ask(l.map((y) => y.sql).join(';\n'), () => real.batch(l.map((y) => y.x))) };
  return f;
}
const count = (f, refuse = () => false) => Object.assign(f.calls, { n: 0, sql: [], refuse });
async function raw(f, me, now, path = LIST) {
  const r = await liveApi(new Request('https://acrdaily.com' + path), f.env, path, me ? { ...f.db.prepare('SELECT * FROM players WHERE steam_id = ?').get(me) } : null, now, () => 0.3);
  return r.text();
}
const look = async (f, me, now) => JSON.parse(await raw(f, me, now));
/** fn(kept) with Cloudflare's copies: address -> {r, until}, each for as long as it says. */
async function withCopies(fn) {
  const kept = new Map(), had = globalThis.caches;
  globalThis.caches = { default: { match: async (k) => (kept.has(k) && kept.get(k).until > Date.now() ? kept.get(k).r.clone() : undefined),
    put: async (k, r) => { kept.set(k, { r, until: Date.now() + 1000 * /max-age=(\d+)/.exec(r.headers.get('Cache-Control'))[1] }); }, delete: async (k) => kept.delete(k) } };
  try { return await fn(kept); } finally { globalThis.caches = had; }
}
/** The list for me at `now`, built there and then, and the same put together from a copy somebody else's look made. */
async function both(f, me, now) {
  await raw(f, me, now);                                 // (the look that publishes, writes the DNFs, pays)
  const built = await raw(f, me, now);
  f.db.exec('DELETE FROM cache');
  const copied = await withCopies(async () => { await raw(f, null, now); return raw(f, me, now); });
  assert.equal(copied, built);
  return JSON.parse(built);
}

const signUp = (f, key, starts, who, car = CAR, role = null) => who.forEach((w, k) =>
  f.db.prepare('INSERT INTO live_signups (series, starts, steam_id, car, at, role) VALUES (?, ?, ?, ?, ?, ?)').run(key, starts, w, car, k, role));
const entry = (f, ev, who, status, done, total = 0, reason = null) => f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, reason, done, total_ms, started, updated)
  VALUES (?, ?, 'x', ?, ?, ?, ?, 0, 0) ON CONFLICT (event_id, steam_id) DO UPDATE SET status = excluded.status, reason = excluded.reason, done = excluded.done, total_ms = excluded.total_ms`)
  .run(ev, who, status, reason, done, total);
const finished = (f, ev, who, ms, stages = 3) => {
  for (let k = 0; k < stages; k++) f.db.prepare('INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created) VALUES (?, ?, ?, ?, 0, 0)').run(ev, who, k, ms);
  entry(f, ev, who, 'finished', stages, ms * stages);
};
const custom = (f, id, name, pub, starts, more = {}) => f.db.prepare(`INSERT INTO custom_events (id, owner, name, spec, starts, signup_from, open_ms, first_ms, turn_ms, gap_ms, break_ms,
    max_drivers, public, code, crew, created, updated) VALUES (?, ?, ?, ?, ?, 0, 3600000, 180000, 20000, 0, 120000, 20, ?, ?, ?, 0, 0)`)
  .run(id, ANN, name, JSON.stringify({ rally: 'Wales', car: CAR, rules: {}, stages: ROUTES.filter((r) => r.track.startsWith('Wales')).slice(0, 2)
    .map((r, k) => ({ track: r.track, day: 1, service: !k, weather: 'Clear', time: `1${k}:00` })) }), starts, pub, `SECRET${id}`, more.crew ? 1 : 0);
const sessionIn = (o, key, starts) => o.sessions.find((x) => x.series === key && x.starts === starts);
const quiet = (t) => t.mock.method(console, 'error', () => {});

// ------------------------------------------------------------------ the answer, field by field (as it was before the copy)

test('the list: to come, signed up, under way, every driver done; signed out and as each driver', async () => {
  const f = world(), R = SERIES[0], open = H - 10 * MIN;
  signUp(f, 'rally2', H, [ANN, BEN]);
  const is = (more) => ({ series: 'rally2', starts: H, ...timesOf(H, R), phase: 'signup', rally: rallyOfWeek(R, H), signups: 2, signedUp: false, car: null, eventId: null, entry: null, ...more });
  let o = await both(f, null, open);
  assert.deepEqual(Object.keys(o), ['now', 'on', 'series', 'sessions', 'specials', 'recent', 'live', 'pollS']);
  assert.deepEqual([o.now, o.on, o.pollS, o.recent, o.specials], [open, true, LIVE.pollS.idle, [], []]);
  assert.deepEqual(sessionIn(o, 'rally2', H), is({}));
  assert.deepEqual(o.sessions.map((x) => [x.series, x.starts]), sessionsBetween(open, open + LIVE.aheadMs, H - 8 * HOUR).map((x) => [x.series.key, x.starts]));
  assert.deepEqual(o.series.map((s) => s.key), ['rally2', 'junior', 'classic', 'sixties']);
  assert.deepEqual(sessionIn(await both(f, ANN, open), 'rally2', H), is({ signedUp: true, car: CAR }));
  // under way
  o = await both(f, ANN, H + MIN);
  const ev = sessionIn(o, 'rally2', H).eventId;
  assert.ok(ev > 0);
  assert.deepEqual(sessionIn(o, 'rally2', H), is({ phase: 'running', signedUp: true, car: CAR, eventId: ev }));
  assert.deepEqual(o.series.map((s) => s.key), ['rally2', 'junior', 'classic', 'sixties']);
  entry(f, ev, ANN, 'running', 1);
  assert.deepEqual(sessionIn(await both(f, ANN, H + 10 * MIN), 'rally2', H), is({ phase: 'running', signedUp: true, car: CAR, eventId: ev, entry: { status: 'running', done: 1 } }));
  o = await both(f, CAT, H + 10 * MIN);
  assert.deepEqual(sessionIn(o, 'rally2', H), is({ phase: 'running', eventId: ev }));
  assert.deepEqual(o.series.map((s) => s.key), ['junior', 'classic', 'sixties', 'rally2'], '(under way without me: after the ones to register for)');
  // every driver done: in RESULTS at once, not "under way" to its close
  entry(f, ev, ANN, 'dnf', 1, 0, 'retired');
  finished(f, ev, BEN, 200000);
  const done = (more) => ({ series: 'rally2', starts: H, rally: rallyOfWeek(R, H), eventId: ev, drivers: 2, mine: false,
    winner: { steamId: BEN, name: 'Ben', country: 'nl', totalMs: 600000, team: { tag: 'TT', color: '#fff' } }, me: null, ...more });
  for (const at of [H + 30 * MIN, H + 3 * HOUR]) {
    for (const [who, more] of [[null, {}], [CAT, {}], [BEN, { mine: true, me: { rank: 1, status: 'finished', totalMs: 600000 } }], [ANN, { mine: true, me: { rank: null, status: 'dnf', totalMs: 0 } }]]) {
      o = await both(f, who, at);
      assert.equal(sessionIn(o, 'rally2', H), undefined);
      assert.deepEqual(o.recent, [done(more)]);
    }
  }
});

test('the World Rally Series: a retired driver may come back for SS6, and the list says so', async () => {
  const f = world(), s = seriesOf('wrs001a'), ids = ROUTES.filter((r) => s.rally.includes(r.track.split(' ')[0])).map((r) => r.stage_id);
  f.db.prepare('INSERT INTO wrs_itineraries (season, round, stages, updated) VALUES (0, 1, ?, 0)')
    .run(JSON.stringify([0, 1, 0, 2, 3, 4].map((k, i) => ({ id: ids[k], weather: 'Clear', time: `${9 + i}:00`.padStart(5, '0') }))));
  signUp(f, s.key, s.starts, [ANN, BEN], 'Peugeot 206 WRC');
  const ev = sessionIn(await look(f, ANN, s.starts + MIN), s.key, s.starts).eventId;
  entry(f, ev, ANN, 'dnf', 2, 0, 'retired');
  const o = await both(f, ANN, s.starts + 20 * MIN), card = o.specials.find((x) => x.key === s.key);
  assert.deepEqual(sessionIn(o, s.key, s.starts).entry, { status: 'dnf', done: 2, rejoin: 6 });
  assert.deepEqual([card.phase, card.signups, card.signedUp, card.eventId, card.entry], ['running', 2, true, ev, { status: 'dnf', done: 2 }]);
  assert.equal(sessionIn(await both(f, CAT, s.starts + 20 * MIN), s.key, s.starts).entry, null);
});

test('CUSTOM events: mine listed for me, a public one to watch for the others, and no invite code for anybody', async () => {
  const f = world(), at = H + 10 * MIN;
  custom(f, 7, 'Private night', 0, H);
  custom(f, 8, 'Public night', 1, H, { crew: true });
  signUp(f, 'cu7', H, [BEN, CAT]);
  signUp(f, 'cu8', H, [ANN]);
  signUp(f, 'cu8', H, [CAT], '', 'codriver');
  for (const key of ['cu7', 'cu8']) await raw(f, null, H + 1000, `${LIST}/${key}/${H}`);       // (published by their own pages)
  const customs = (o) => o.sessions.filter((x) => x.custom).map((x) => [x.series, x.phase, x.signedUp, x.signups, x.codriver || false]);
  assert.deepEqual(customs(await both(f, CAT, at)), [['cu7', 'running', true, 2, false], ['cu8', 'running', false, 1, true]]);
  assert.deepEqual(customs(await both(f, BEN, at)), [['cu7', 'running', true, 2, false], ['cu8', 'running', false, 1, false]]);
  const o = await both(f, null, at);
  assert.deepEqual(customs(o), [['cu8', 'running', false, 1, false]]);
  assert.deepEqual(o.series.filter((s) => s.custom).map((s) => [s.key, s.name, s.owner]), [['cu8', 'Public night', ANN]]);
  await withCopies(async (kept) => {
    const said = [await raw(f, null, at), await raw(f, CAT, at)];
    const body = f.db.prepare("SELECT body FROM cache WHERE key = 'ranked-list'").get().body, near = await Promise.all([...kept.values()].map((x) => x.r.text()));
    assert.ok(near.length >= 1);
    for (const x of [body, ...near, ...said]) assert.doesNotMatch(x, /SECRET|"code"|only_ids/);
  });
});

test('a special event: its card, and its prize paid once', async () => {
  const f = world(), s = seriesOf('skoda');
  signUp(f, s.key, s.starts, [ANN, BEN]);
  const ev = sessionIn(await look(f, ANN, s.starts + MIN), s.key, s.starts).eventId;
  finished(f, ev, ANN, 300000, 4);
  entry(f, ev, BEN, 'dnf', 1, 0, 'retired');
  for (const at of [s.starts + HOUR, s.starts + 2 * HOUR, s.starts + 20 * HOUR]) {
    const o = await both(f, ANN, at), card = o.specials.find((x) => x.key === 'skoda');
    if (card) assert.deepEqual([card.phase, card.eventId, card.signups, card.signedUp, card.entry, card.prize], ['over', ev, 2, true, { status: 'finished', done: 4 }, 50]);
    assert.deepEqual(o.recent.map((r) => [r.series, r.special, r.name, r.me.rank]), [['skoda', true, 'Skoda Saturday Challenge', 1]]);
  }
  assert.deepEqual(f.db.prepare("SELECT steam_id, delta FROM credit_ledger WHERE kind = 'special-prize'").all().map((x) => ({ ...x })), [{ steam_id: ANN, delta: 50 }]);
});

// ------------------------------------------------------------------ what a look costs

/** n sessions over, one after another from H on, each with these drivers finished: -> when the last one is over. */
function pastSessions(f, n, whoOf) {
  const list = sessionsBetween(H, H + 200 * HOUR, H).slice(0, n);
  list.forEach(({ series: s, starts }, i) => {
    const who = whoOf(i), ev = Number(f.db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created, only_ids)
      VALUES (?, 'x', 'Wales', NULL, '{}', '[{},{},{}]', ?, ?, 0, ?)`).run(s.holder, starts, starts + LIVE.openMs, JSON.stringify(who)).lastInsertRowid);
    signUp(f, s.key, starts, who);
    f.db.prepare('INSERT INTO live_sessions (series, starts, event_id, created) VALUES (?, ?, ?, ?)').run(s.key, starts, ev, starts);
    who.forEach((w, k) => finished(f, ev, w, 200000 + k * 1000));
  });
  return list[n - 1].starts + LIVE.openMs + MIN;
}

test('with a copy near: signed out a look asks nothing, a driver\'s own part is one call, and their results from before everybody\'s last three more, once', async () => {
  const f = world(), now = pastSessions(f, 24, (i) => (i < 2 ? [BEN, CAT] : [ANN, BEN]));
  const built = await raw(f, CAT, now);
  assert.deepEqual(JSON.parse(built).recent.filter((r) => r.mine).map((r) => [r.starts, r.me]), [1, 0].map((i) => [H + i * HOUR, { rank: 2, status: 'finished', totalMs: 603000 }]));
  await withCopies(async () => {
    const cost = async (who) => { count(f); const o = JSON.parse(await raw(f, who, now)); return [f.calls.n, o.recent.length]; };
    await raw(f, BEN, now);
    assert.deepEqual(await cost(null), [0, 20]);
    assert.deepEqual(await cost(ANN), [1, 20]);
    assert.deepEqual(await cost(CAT), [4, 22]);
    assert.deepEqual(await cost(CAT), [1, 22]);
    assert.equal(await raw(f, CAT, now), built);
  });
});

test('my results from before everybody\'s last refused: the list without them, and with them at the next look', async (t) => {
  const f = world(), now = pastSessions(f, 24, (i) => (i < 2 ? [BEN, CAT] : [ANN, BEN])), said = quiet(t);
  await withCopies(async () => {
    await raw(f, BEN, now);
    count(f, (sql) => /FROM league_events WHERE id IN/.test(sql));
    const o = await look(f, CAT, now);
    assert.deepEqual([o.sessions.length > 0, o.recent.length, said.mock.calls.length], [true, 20, 1]);
    count(f);
    assert.equal((await look(f, CAT, now)).recent.length, 22);
  });
});

test('no "did not start" is written when nobody is missing, and it is as soon as somebody is', async () => {
  const f = world(), wrote = () => f.calls.sql.filter((q) => /INSERT INTO league_entries/.test(q)).length;
  signUp(f, 'rally2', H, [ANN, BEN]);
  const ev = sessionIn(await look(f, ANN, H + MIN), 'rally2', H).eventId;
  entry(f, ev, ANN, 'running', 1);
  count(f);
  await look(f, ANN, H + 10 * MIN);
  assert.equal(wrote(), 0);
  f.db.prepare("UPDATE live_slots SET out = 'dns', moved_at = ? WHERE steam_id = ?").run(H + 10 * MIN, BEN);
  await look(f, ANN, H + 11 * MIN);
  assert.equal(wrote(), 0, '(a start on its way then has two minutes)');
  await look(f, ANN, H + 13 * MIN);
  assert.equal(wrote(), 1);
  assert.deepEqual({ ...f.db.prepare('SELECT status, reason, done FROM league_entries WHERE steam_id = ?').get(BEN) }, { status: 'dnf', reason: 'did not start', done: 0 });
  await look(f, ANN, H + 14 * MIN);
  assert.equal(wrote(), 1);
});

// ------------------------------------------------------------------ what is mine, never from the copy

test('signed up since the copy was made: signed up, and counted', async () => {
  const f = world();
  await withCopies(async () => {
    assert.equal(sessionIn(await look(f, null, H - 10 * MIN), 'rally2', H).signups, 0);
    signUp(f, 'rally2', H, [BEN]);
    let x = sessionIn(await look(f, BEN, H - 9 * MIN), 'rally2', H);
    assert.deepEqual([x.signedUp, x.car, x.signups], [true, CAR, 1]);
    x = sessionIn(await look(f, ANN, H - 9 * MIN), 'rally2', H);
    assert.deepEqual([x.signedUp, x.car, x.signups], [false, null, 0], '(the others: from the copy)');
    f.db.exec('DELETE FROM live_signups');
    assert.equal(sessionIn(await look(f, BEN, H - 8 * MIN), 'rally2', H).signedUp, false);
  });
});

test('its hour come since the copy was made: out at its own driver\'s look, with its event; the times and phases are the look\'s', async () => {
  const f = world();
  signUp(f, 'rally2', H, [ANN, BEN]);
  await withCopies(async () => {
    assert.equal(sessionIn(await look(f, null, H - 5000), 'rally2', H).phase, 'signup');
    const seen = await look(f, CAT, H + 1000), x = sessionIn(seen, 'rally2', H);
    assert.deepEqual([seen.now, x.phase, x.eventId, x.signups], [H + 1000, 'running', null, 2]);
    assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM live_sessions').get().n, 0);
    const mine = sessionIn(await look(f, ANN, H + 2000), 'rally2', H), ev = f.db.prepare('SELECT event_id FROM live_sessions').get().event_id;
    assert.ok(ev > 0);
    assert.deepEqual([mine.phase, mine.eventId, mine.entry], ['running', ev, null]);
    entry(f, ev, BEN, 'running', 0);
    assert.deepEqual([sessionIn(await look(f, BEN, H + 3000), 'rally2', H)].map((y) => [y.eventId, y.entry]), [[ev, { status: 'running', done: 0 }]]);
  });
});

test('being published by another look: not tried again while that one is young', async () => {
  const f = world(), tries = () => f.calls.sql.filter((q) => /INSERT INTO live_sessions/.test(q)).length;
  signUp(f, 'rally2', H, [ANN, BEN]);
  f.db.prepare('INSERT INTO live_sessions (series, starts, event_id, created) VALUES (?, ?, NULL, ?)').run('rally2', H, H);
  count(f);
  const x = sessionIn(await look(f, ANN, H + 5000), 'rally2', H);
  assert.deepEqual([x.phase, x.eventId, tries()], ['running', null, 0]);
  assert.ok(sessionIn(await look(f, ANN, H + 31000), 'rally2', H).eventId > 0);
});

test('a DNF of mine taken back since the copy was made: under way again for me', async () => {
  const f = world(), at = H + 30 * MIN;
  signUp(f, 'rally2', H, [ANN, BEN]);
  const ev = sessionIn(await look(f, ANN, H + MIN), 'rally2', H).eventId;
  finished(f, ev, BEN, 200000);
  entry(f, ev, ANN, 'dnf', 1, 0, 'retired');
  await withCopies(async () => {
    const o = await look(f, ANN, at);
    assert.deepEqual([sessionIn(o, 'rally2', H), o.recent.length], [undefined, 1]);
    entry(f, ev, ANN, 'running', 1);
    const mine = await look(f, ANN, at + 1000), theirs = await look(f, CAT, at + 1000);
    assert.deepEqual([sessionIn(mine, 'rally2', H).entry, mine.recent.length], [{ status: 'running', done: 1 }, 0]);
    assert.deepEqual([sessionIn(theirs, 'rally2', H), theirs.recent.length], [undefined, 1]);
  });
});

test('SS1 started just before I was out of its queue, and the copy from in between: under way for me', async () => {
  const f = world(), at = H + 30 * MIN;
  signUp(f, 'rally2', H, [ANN, BEN]);
  const ev = sessionIn(await look(f, ANN, H + MIN), 'rally2', H).eventId, out = f.db.prepare('UPDATE live_slots SET out = ?, moved_at = ? WHERE event_id = ? AND steam_id = ?');
  finished(f, ev, BEN, 200000);
  out.run('dns', at - 1000, ev, ANN);
  await withCopies(async () => {
    assert.equal(sessionIn(await look(f, ANN, at), 'rally2', H), undefined);
    out.run(null, at - 1000, ev, ANN);                     // (liveStart's, as the start comes in)
    entry(f, ev, ANN, 'running', 0);
    const o = await look(f, ANN, at + 2000);
    assert.deepEqual([sessionIn(o, 'rally2', H).entry, o.recent.length], [{ status: 'running', done: 0 }, 0]);
  });
});

// ------------------------------------------------------------------ the database refusing

test('everybody\'s part refused: the last copy, up to two minutes old, with my own sign-up; then "busy"', async (t) => {
  let clock = Date.now();
  t.mock.method(Date, 'now', () => clock);
  const f = world(), shared = (sql) => /FROM cache|GROUP BY series, starts/.test(sql);
  signUp(f, 'rally2', H, [ANN]);
  await withCopies(async () => {
    await look(f, null, H - 10 * MIN);
    signUp(f, 'rally2', H, [BEN]);
    clock += 110000;
    count(f, shared);
    const x = sessionIn(await look(f, BEN, H - 8 * MIN), 'rally2', H);
    assert.deepEqual([x.signedUp, x.signups], [true, 1]);
    count(f);
    assert.equal(sessionIn(await look(f, BEN, H - 8 * MIN), 'rally2', H).signups, 2, '(and a new one as soon as it can be had)');
    clock += 121000;
    count(f, shared);
    await assert.rejects(look(f, BEN, H - 6 * MIN), /overloaded/);
  });
});

test('my own part refused: "busy" (503), never "not signed up"', async () => {
  const f = world(), token = 'a'.repeat(64), now = Date.now();
  f.db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(createHash('sha256').update(token).digest('hex'), ANN);
  const ask = async (auth) => {
    const r = await worker.fetch(new Request('https://acrdaily.com' + LIST, { headers: { 'User-Agent': 'ACR-Daily/0.3.2 public', ...(auth ? { Authorization: `Bearer ${token}` } : {}) } }), f.env, { waitUntil() {} });
    return [r.status, await r.json()];
  };
  const next = sessionsBetween(now + HOUR, now + 3 * HOUR, H)[0];
  signUp(f, next.series.key, next.starts, [ANN]);
  await withCopies(async () => {
    let [status, o] = await ask(true);
    assert.deepEqual([status, sessionIn(o, next.series.key, next.starts).signedUp], [200, true]);
    count(f, (sql) => /u\.steam_id = \?2/.test(sql));
    [status, o] = await ask(true);
    assert.deepEqual([status, o.sessions], [503, undefined]);
    assert.equal((await ask(false))[0], 200);
  });
});

test('my own part refused at the hour: "busy" only once the publishing begun in the same look is done, never a claim left behind', async () => {
  const f = world();
  signUp(f, 'rally2', H, [ANN, BEN]);
  count(f, (sql) => /u\.steam_id = \?2/.test(sql));
  await assert.rejects(look(f, ANN, H + 1000), /overloaded/);
  assert.ok(f.db.prepare('SELECT event_id FROM live_sessions').get().event_id > 0);
});

test('what is done beside the answer refused (publishing, a DNF, a prize, an award): the list comes all the same, and a later look does it', async (t) => {
  const said = quiet(t), refused = async (f, me, now, what) => {
    count(f, (sql) => what.test(sql));
    const n = said.mock.calls.length, o = await look(f, me, now);
    assert.ok(f.calls.sql.some((sql) => what.test(sql)), String(what));
    assert.ok(said.mock.calls.slice(n).some((c) => /ranked list/.test(c.arguments.join(' '))), 'in the log');
    count(f);
    return o;
  };
  // publishing
  let f = world(), s = seriesOf('skoda');
  signUp(f, 'rally2', H, [ANN, BEN]);
  let x = sessionIn(await refused(f, ANN, H + 1000, /INSERT INTO live_sessions/), 'rally2', H);
  assert.deepEqual([x.phase, x.signedUp, x.eventId], ['running', true, null]);
  assert.ok(sessionIn(await look(f, ANN, H + 6000), 'rally2', H).eventId > 0);
  // the ones who never started
  const over = H + LIVE.openMs + MIN, dnf = () => f.db.prepare("SELECT COUNT(*) AS n FROM league_entries WHERE status = 'dnf'").get().n;
  assert.equal((await refused(f, ANN, over, /INSERT INTO league_entries/)).recent.length, 1);
  assert.equal(dnf(), 0);
  assert.equal((await look(f, ANN, over + MIN)).recent[0].me.status, 'dnf');
  assert.equal(dnf(), 2);
  // a prize, an award
  for (const [key, what, paid] of [['skoda', /INSERT INTO credits/, "SELECT COUNT(*) AS n FROM credit_ledger WHERE kind = 'special-prize'"],
    ['santa12', /INSERT OR IGNORE INTO marks/, "SELECT COUNT(*) AS n FROM shop_owned WHERE item = 'badge:santa'"]]) {
    f = world();
    s = seriesOf(key);
    signUp(f, key, s.starts, [ANN]);
    const ev = sessionIn(await look(f, ANN, s.starts + MIN), key, s.starts).eventId;
    finished(f, ev, ANN, 300000, 4);
    x = await refused(f, ANN, s.starts + HOUR, what);
    assert.equal(x.specials.find((c) => c.key === key).phase, 'over');
    assert.equal(f.db.prepare(paid).get().n, 0);
    for (let k = 0; k < 3; k++) await look(f, ANN, s.starts + HOUR + k * MIN);
    assert.equal(f.db.prepare(paid).get().n, 1, `${key}: once`);
  }
});
