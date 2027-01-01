// A look at a ranked session in two questions to the database (1 Jan 2027: twelve, a fifth of all it was asked, and half the
// looks failed on one of them): how many it asks, a sign-up written and answered together or not at all, "did not start"
// entries written when one is due and never before.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { LIVE, liveApi } from '../src/liverallies.js';
import { leaguesApi } from '../src/leaguesapi.js';
import { MENU_NAMES } from '../src/stages.js';
import { fakeD1, sid } from './faked1.mjs';

const MIN = 60000, H = Date.UTC(2026, 10, 18, 8, 0), T0 = H + LIVE.firstStartMs, CAR = 'Skoda Fabia RS Rally2', POLO = 'VW Polo GTI R5';
const [ANN, BEN, CAT, EVE] = [sid(1), sid(2), sid(3), sid(4)];
const PLACE = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };

/** Three drivers and a watcher, two of them rated and in a team; f.asked: every call since from(f) (a batch is one), its SQL. */
function world() {
  const f = fakeD1({ LIVE_FROM: '2026-11-18', LIVE_PUBLIC: '1', LEAGUES_MIN_APP: '0.0.5' });
  for (const [id, name] of Object.entries(MENU_NAMES)) {
    f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, '[]', 7000, 0, ?)")
      .run(`${PLACE[id.match(/^(Alsace|Greece|MonteCarlo|Weles|Sweden)/)[1]]} ${name}`, id);
  }
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben'], [CAT, 'Cat'], [EVE, 'Eve']]) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  f.db.prepare('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, 1700, 5, 1700, 0), (?, 1600, 5, 1600, 0)').run(CAT, BEN);
  f.db.prepare("INSERT INTO teams (id, name, tag, tag_key, color, captain, code, created) VALUES ('t1', 'Team', 'TT', 'TT', '#ffffff', ?, 'c', 0)").run(CAT);
  f.db.prepare("INSERT INTO team_members (steam_id, team_id, joined) VALUES (?, 't1', 0), (?, 't1', 0)").run(CAT, BEN);
  const real = f.env.DB;
  const ask = (sql, go) => {
    f.asked.push(sql);
    if (f.refuse(sql)) throw new Error('D1_ERROR: D1 DB is overloaded. Too many resources consumed within a 10 second window.');
    return go();
  };
  const st = (x, sql) => ({ x, sql, bind: (...a) => st(x.bind(...a), sql), ...Object.fromEntries(['first', 'all', 'run'].map((k) => [k, async () => ask(sql, () => x[k]())])) });
  f.env.DB = { prepare: (sql) => st(real.prepare(sql), sql), batch: async (l) => ask(l.map((y) => y.sql).join(';\n'), () => real.batch(l.map((y) => y.x))) };
  from(f);
  return f;
}
const from = (f, refuse = () => false) => Object.assign(f, { asked: [], refuse });
const call = (fn) => async (f, path, me, now, body = null) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.3.2 public' }, ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await fn(req, f, url, me ? { ...f.db.prepare('SELECT * FROM players WHERE steam_id = ?').get(me) } : null, now);
  return { status: res.status, body: await res.json() };
};
const live = call((req, f, url, me, now) => liveApi(req, f.env, url.pathname, me, now, () => 0.3));
const league = call((req, f, url, me, now) => leaguesApi(req, f.env, url.pathname, url, me, true, now));
const S = `/api/liverallies/rally2/${H}`;
const signUp = (f, who, at = H - 10 * MIN, car = CAR) => live(f, `${S}/signup`, who, at, { car });
const signups = (f) => f.db.prepare('SELECT steam_id, car FROM live_signups ORDER BY steam_id').all().map((r) => [r.steam_id, r.car]);
const entries = (f) => f.db.prepare('SELECT steam_id, status, reason FROM league_entries ORDER BY steam_id').all().map((r) => [r.steam_id, r.status, r.reason]);

test('a look, and a sign-up with its answer: three calls to the database at most (the stages\' list, the world ranking: kept near the asker live)', async () => {
  const f = world();
  await signUp(f, CAT);
  const asks = async (want, path, who, now, body) => {
    from(f);
    const r = await live(f, path, who, now, body);
    assert.equal(r.status, 200, JSON.stringify(r.body));
    assert.ok(f.asked.length <= want, `${path} at ${(now - H) / 1000} s: ${f.asked.length} calls\n${f.asked.join('\n--\n')}`);
    return r.body;
  };
  assert.equal((await asks(3, `${S}/signup`, BEN, H - 9 * MIN, { car: CAR })).entrants.length, 2);
  await asks(3, `${S}/signup`, ANN, H - 8 * MIN, { car: CAR });
  assert.equal((await asks(3, `${S}/withdraw`, ANN, H - 7 * MIN, {})).entrants.length, 2);
  await asks(3, `${S}/signup`, ANN, H - 6 * MIN, { car: CAR });
  const before = await asks(3, S, ANN, H - 5 * MIN);
  assert.deepEqual(before.entrants.map((e) => [e.name, e.rating, e.rank, e.team && e.team.tag]), [['Cat', 1700, 1, 'TT'], ['Ben', 1600, 2, 'TT'], ['Ann', null, null, undefined]]);
  const id = (await live(f, S, ANN, H + 1000)).body.eventId;
  for (const who of [ANN, EVE, null]) await asks(3, S, who, H + 5000);
  await asks(3, S, CAT, T0 + 1000);                                         // (her turn written in it)
  assert.match(f.asked.at(-1), /UPDATE live_slots SET turn_at/);
  await league(f, `/api/events/${id}/start`, CAT, T0 + 3000, { car: CAR, at: 1, serverAt: T0 + 2000 });
  const v = await asks(3, S, BEN, T0 + 4000);
  assert.deepEqual([v.queues[0].map((q) => [q.name, q.state]), v.standings.map((r) => [r.name, r.status, r.team.tag]), v.me.next.state],
    [[['Cat', 'driving'], ['Ben', 'turn'], ['Ann', 'waiting']], [['Cat', 'running', 'TT']], 'turn']);
  // being published by somebody else: one
  const g = world();
  await signUp(g, ANN);
  g.db.prepare("INSERT INTO live_sessions (series, starts, event_id, created) VALUES ('rally2', ?, NULL, ?)").run(H, H + 1000);
  from(g);
  const p = (await live(g, S, ANN, H + 3000)).body;
  assert.deepEqual([p.publishing, p.pollS, p.entrants.length, g.asked.length], [true, 5, 1, 1]);
});

test('a sign-up refused by the database: not registered either; sent again: once. The world ranking refused: registered and told so', async () => {
  const f = world();
  for (const path of ['signup', 'withdraw']) {
    from(f, () => true);
    await assert.rejects(live(f, `${S}/${path}`, CAT, H - 9 * MIN, { car: CAR }), /overloaded/);
    assert.deepEqual(signups(f), path === 'signup' ? [] : [[CAT, CAR]]);
    from(f);
    assert.equal((await live(f, `${S}/${path}`, CAT, H - 8 * MIN, { car: CAR })).body.me.signedUp, path === 'signup');
    assert.deepEqual(signups(f), path === 'signup' ? [[CAT, CAR]] : []);
  }
  from(f, (sql) => /cache|^SELECT r\.rating/.test(sql));
  const r = await signUp(f, CAT);
  assert.deepEqual([r.status, r.body.me.signedUp, r.body.entrants.map((e) => [e.rating, e.rank])], [200, true, [[1700, null]]]);
  assert.ok(!f.asked.slice(1).some((sql) => /live_signups/.test(sql)), 'the sign-up and its session in one batch');
});

test('a sign-up sent again after the hour: who is in gets the session, with the car of the list; anyone else is too late', async () => {
  const f = world();
  await signUp(f, CAT);
  const late = await signUp(f, CAT, H + 2000, POLO);
  assert.deepEqual([late.status, late.body.me.signedUp, late.body.me.car], [200, true, CAR]);
  assert.deepEqual([(await signUp(f, BEN, H + 3000)).body, signups(f)], [{ error: 'sign-up closed at the start' }, [[CAT, CAR]]]);
  // one of the last second that waited for the database until the list was out: the same
  const g = world();
  await signUp(g, CAT);
  const id = (await live(g, S, CAT, H + 1000)).body.eventId;
  const r = await signUp(g, CAT, H - 500, POLO);
  assert.deepEqual([r.status, r.body.eventId, r.body.me.car, r.body.queues[0].length], [200, id, CAR, 1]);
  assert.equal((await signUp(g, BEN, H - 500)).status, 409);
  assert.equal((await live(g, `${S}/withdraw`, CAT, H - 500, {})).status, 409);
});

test('"did not start": written two minutes after they are out, or as the session closes, asked for in no look before or after', async () => {
  const f = world(), asked = () => f.asked.some((sql) => /INSERT INTO league_entries/.test(sql));
  for (const who of [CAT, BEN]) await signUp(f, who);
  const id = (await live(f, S, CAT, H + 1000)).body.eventId;
  await league(f, `/api/events/${id}/start`, CAT, T0 + 3000, { car: CAR, at: 1, serverAt: T0 + 2000 });
  const out = T0 + 2000 + 4 * LIVE.turnMs;                                  // (Ben's fourth turn over)
  from(f);
  for (let t = T0 + 10000; t <= out + 2 * MIN; t += 10000) assert.equal((await live(f, S, CAT, t)).status, 200);
  assert.equal(f.db.prepare('SELECT out FROM live_slots WHERE steam_id = ?').get(BEN).out, 'dns');
  assert.ok(!asked());
  const v = (await live(f, S, CAT, out + 2 * MIN + 1)).body;
  assert.ok(asked());
  assert.deepEqual(entries(f), [[CAT, 'running', null], [BEN, 'dnf', 'did not start']].sort());
  assert.deepEqual(v.standings.map((r) => [r.name, r.status]), [['Cat', 'running'], ['Ben', 'dnf']]);      // (in the same look)
  from(f);
  for (let t = out + 3 * MIN; t <= H + LIVE.openMs + 10 * MIN; t += 5 * MIN) await live(f, S, CAT, t);
  assert.ok(!asked());
  // nobody looked until it was over: all of them then, once; the first look also finds them out of time long ago
  const g = world();
  for (const who of [CAT, BEN]) await signUp(g, who);
  await live(g, S, CAT, H + 1000);
  const w = (await live(g, S, CAT, H + LIVE.openMs)).body;
  assert.deepEqual([w.resultsOut, w.standings.map((r) => r.reason)], [true, ['did not start', 'did not start']]);
  from(g);
  await live(g, S, CAT, H + LIVE.openMs + 1000);
  assert.ok(!g.asked.some((sql) => /INSERT INTO league_entries/.test(sql)));
});

test('a driver on the start list whose sign-up is gone: their name and their team\'s tag all the same', async () => {
  const f = world();
  for (const who of [CAT, BEN]) await signUp(f, who);
  const id = (await live(f, S, CAT, H + 1000)).body.eventId;
  for (const [who, at] of [[CAT, 1000], [BEN, 3000]]) await league(f, `/api/events/${id}/start`, who, T0 + at + 500, { car: CAR, at: 1, serverAt: T0 + at });
  f.db.prepare('DELETE FROM live_signups WHERE steam_id = ?').run(BEN);
  const v = (await live(f, S, CAT, T0 + 5000)).body;
  assert.deepEqual([v.queues[0].map((q) => q.name), v.standings.map((r) => [r.name, r.team.tag])], [['Cat', 'Ben'], [['Ben', 'TT'], ['Cat', 'TT']]]);
});
