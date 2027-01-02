// Ranked rallies while the database refuses ("D1 DB is overloaded", 1 Jan 2027: one call in thirteen for hours): publishing
// refused at any one of its calls, for every kind of session; who tries again and how often; sign-ups in the last half
// second; the next stage's queue place without the app's own word; starts that arrive a minute late; a stage's result sent
// twice; turns nobody was shown.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { breakBefore, customOf, LIVE, liveApi, publish, SERIES, seriesOf, timingOf, turnsOf } from '../src/liverallies.js';
import { leaguesApi, routesRows } from '../src/leaguesapi.js';
import { clearMods, setMods } from '../src/modset.js';
import { MENU_NAMES } from '../src/stages.js';
import { fakeD1, sid } from './faked1.mjs';

const MIN = 60000, H = Date.UTC(2026, 10, 18, 8, 0);           // (Wed 18 Nov 2026, 08:00 UTC: a Rally2 session)
const [ANN, BEN, CAT, DAN] = [sid(1), sid(2), sid(3), sid(4)], CAR = 'Skoda Fabia RS Rally2';
const PLACE = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
const ROUTES = Object.entries(MENU_NAMES).map(([id, name]) => ({ track: `${PLACE[id.match(/^(Alsace|Greece|MonteCarlo|Weles|Sweden)/)[1]]} ${name}`, stage_id: id }));
const T0 = H + LIVE.firstStartMs;

function world() {
  const f = fakeD1({ LIVE_FROM: '2026-11-18', LIVE_PUBLIC: '1', LEAGUES_MIN_APP: '0.0.5' });
  for (const r of ROUTES) f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', 7000, 0, ?)').run(r.track, r.stage_id);
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben'], [CAT, 'Cat'], [DAN, 'Dan']]) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  f.env.DB = refusing(f.env.DB, f.calls = { n: 0, sql: [], refuse: () => false });
  return f;
}
/** The database as it was on 1 January: calls.refuse(n, sql) says which call (1.., a batch is one) it refuses. */
function refusing(real, calls) {
  const ask = (sql, go) => {
    calls.n += 1;
    calls.sql.push(sql);
    if (calls.refuse(calls.n, sql)) throw new Error('D1_ERROR: D1 DB is overloaded. Too many resources consumed within a 10 second window.');
    return go();
  };
  const st = (x, sql) => ({ x, sql, bind: (...a) => st(x.bind(...a), sql), ...Object.fromEntries(['first', 'all', 'run'].map((k) => [k, async () => ask(sql, () => x[k]())])) });
  return { prepare: (sql) => st(real.prepare(sql), sql), batch: async (l) => ask(l.map((y) => y.sql).join(';\n'), () => real.batch(l.map((y) => y.x))) };
}
const from = (f, refuse = () => false) => Object.assign(f.calls, { n: 0, sql: [], refuse });
const call = (fn) => async (f, path, me, now, body = null) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.3.2 public' }, ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await fn(req, f, url, me ? { ...f.db.prepare('SELECT * FROM players WHERE steam_id = ?').get(me) } : null, now);
  return { status: res.status, body: await res.json() };
};
const live = call((req, f, url, me, now) => liveApi(req, f.env, url.pathname, me, now, () => 0.3));
const league = call((req, f, url, me, now) => leaguesApi(req, f.env, url.pathname, url, me, true, now));
const S = `/api/liverallies/rally2/${H}`;
const looks = async (f, me, a, b) => { for (let t = a; t <= b; t += 5000) await live(f, S, me, t); };
const signUp = (f, key, starts, who = [ANN, BEN], car = CAR) => who.forEach((w, k) =>
  f.db.prepare('INSERT INTO live_signups (series, starts, steam_id, car, at) VALUES (?, ?, ?, ?, ?)').run(key, starts, w, car, k));
const rowOf = (f, no, who) => f.db.prepare('SELECT * FROM live_slots WHERE stage_no = ? AND steam_id = ?').get(no, who);
const entryOf = (f, who) => f.db.prepare('SELECT * FROM league_entries WHERE steam_id = ?').get(who);
const penalties = (f) => f.db.prepare('SELECT steam_id, stage_no, ms FROM league_penalties ORDER BY id').all().map((p) => [p.steam_id, p.stage_no, p.ms]);
async function published(f, who = [CAT, BEN]) {
  signUp(f, 'rally2', H, who);
  return (await live(f, S, who[0], H + 1000)).body.eventId;
}
const start = (f, id, who, now, at) => league(f, `/api/events/${id}/start`, who, now, { car: CAR, at, serverAt: at });
const begin = (f, id, who, no, now, at) => league(f, `/api/events/${id}/begin`, who, now, { no, at, serverAt: at });
const finish = (f, id, who, no, now, more = {}) => league(f, `/api/events/${id}/stage`, who, now, { no, timeMs: 300000, penaltyMs: 0, ...more });

// ------------------------------------------------------------------ publishing

// every kind of session, with two drivers signed up: -> {s, starts}
const MOD = { name: 'Testcar Mod', id: 'testmod_01', cls: 'Community', events: true, requires: 'mod-1' };
const KINDS = {
  hourly: async (f) => { signUp(f, 'rally2', H); return { s: SERIES[0], starts: H }; },
  special: async (f) => { const s = seriesOf('skoda'); signUp(f, s.key, s.starts); return { s, starts: s.starts }; },
  mystery: async (f) => { const s = seriesOf('santa12'); signUp(f, s.key, s.starts); return { s, starts: s.starts }; },
  wrs: async (f) => {
    const s = seriesOf('wrs001a'), ids = (p) => ROUTES.filter((r) => s.rally.includes(r.track.split(' ')[0]) && r.stage_id.startsWith(p)).map((r) => r.stage_id);
    const all = ids('');
    f.db.prepare('INSERT INTO wrs_itineraries (season, round, stages, updated) VALUES (0, 1, ?, 0)')
      .run(JSON.stringify([0, 1, 0, 2, 3, 4].map((k, i) => ({ id: all[k], weather: 'Clear', time: `${9 + i}:00`.padStart(5, '0') }))));
    signUp(f, s.key, s.starts, [ANN, BEN], 'Peugeot 206 WRC');
    return { s, starts: s.starts };
  },
  // (in a mod car, on a Worker whose first look at the mods was refused: mods.js freshMods goes on as if there were none)
  custom: async (f) => {
    f.db.prepare('INSERT INTO cache (key, body, expires) VALUES (\'mods2\', ?, ?)').run(JSON.stringify({ tracks: [],
      items: [{ id: 'mod-1', kind: 'car', install: 'x', stages: [], mod: { live: true, car: MOD } }] }), Date.now() + 3600000);
    setMods(null, H);
    const stages = ROUTES.filter((r) => r.track.startsWith('Wales')).slice(0, 2).map((r, k) => ({ track: r.track, day: 1, service: !k, weather: 'Clear', time: `1${k}:00` }));
    f.db.prepare(`INSERT INTO custom_events (id, owner, name, spec, starts, signup_from, open_ms, first_ms, turn_ms, gap_ms, break_ms, max_drivers, code, created, updated)
      VALUES (7, ?, 'Mod night', ?, ?, 0, 3600000, 180000, 20000, 0, 120000, 20, 'CODE', 0, 0)`).run(ANN, JSON.stringify({ rally: 'Wales', car: MOD.name, rules: {}, stages }), H);
    signUp(f, 'cu7', H, [ANN, BEN], MOD.name);
    return { s: await customOf(f.env, 'cu7'), starts: H };
  },
};
const sessionOf = (f) => f.db.prepare('SELECT * FROM live_sessions').get();

for (const [kind, make] of Object.entries(KINDS)) {
  test(`publishing refused at any one of its calls (${kind}): never "nobody came", and the next look publishes it`, async (t) => {
    t.after(clearMods);
    t.mock.method(console, 'error', () => {});
    let f = world(), x = await make(f);
    from(f);
    assert.ok(await publish(f.env, x.s, x.starts, x.starts + 1000, () => 0.3) > 0);
    const calls = f.calls.n;
    assert.ok(calls >= 4, `${calls} calls`);
    for (let k = 1; k <= calls; k++) {
      f = world();
      x = await make(f);
      from(f, (n) => n === k);
      const got = await publish(f.env, x.s, x.starts, x.starts + 1000, () => 0.3).catch((e) => { assert.match(String(e), /overloaded/); return null; });
      assert.ok(got == null || /FROM routes/.test(f.calls.sql[k - 1]), `call ${k}: ${got}`);      // (the routes: asked twice)
      assert.notEqual((sessionOf(f) || {}).event_id, 0, `call ${k}: ${f.calls.sql[k - 1].slice(0, 80)}`);
      from(f);                                                   // (5 s on, not the 30 s of a claim nobody gave back)
      const id = await publish(f.env, x.s, x.starts, x.starts + 6000, () => 0.3);
      assert.ok(id > 0, `after call ${k}: ${id}`);
      assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM league_events').get().n, 1);
      assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM live_slots WHERE event_id = ? AND stage_no = 0').get(id).n, 2);
    }
  });
}

test('drivers, and nothing to draw from: not "nobody came", drawn once there is', async (t) => {
  const said = t.mock.method(console, 'error', () => {});
  const f = world();
  signUp(f, 'rally2', H);
  f.db.exec("UPDATE routes SET remix = '{}'");
  const v = (await live(f, S, ANN, H + 1000)).body;
  assert.deepEqual([v.phase, v.publishing, v.pollS, v.eventId], ['running', true, 5, undefined]);
  assert.equal(sessionOf(f).event_id, null);
  assert.match(said.mock.calls.map((c) => c.arguments.join(' ')).join('\n'), /nothing drawn for rally2/);
  assert.equal((await live(f, S, ANN, H + 6 * MIN)).body.pollS, LIVE.pollS.signup);       // (not every 5 s until it closes)
  f.db.exec('UPDATE routes SET remix = NULL');
  assert.ok((await live(f, S, ANN, H + 7 * MIN)).body.eventId > 0);
});

test('published late: two minutes from then to the first turn, the order of the start list as ever', async () => {
  for (const [late, first] of [[30000, T0], [MIN, T0], [5 * MIN, H + 7 * MIN]]) {
    const f = world();
    signUp(f, 'rally2', H, [CAT, BEN]);
    const v = (await live(f, S, CAT, H + late)).body;
    assert.deepEqual(v.queues[0].map((q) => [q.steamId, q.state, q.estAt]), [[CAT, 'break', first], [BEN, 'break', first + LIVE.turnMs]]);
    assert.equal((await live(f, S, CAT, first + 1000)).body.me.next.state, 'turn');
  }
});

test('the routes: without their remix marks only on a database that has none, never after a refusal', async () => {
  const f = world();
  from(f, (n, sql) => /remix/.test(sql));
  await assert.rejects(routesRows(f.env), /overloaded/);
  from(f);
  f.db.exec('DROP INDEX routes_list; ALTER TABLE routes DROP COLUMN remix');
  assert.equal((await routesRows(f.env)).length, ROUTES.length);
});

test('the routes refused once: asked again, their marks with them', async () => {
  const f = world();
  from(f, (n) => n === 1);
  assert.ok((await routesRows(f.env)).every((r) => 'remix' in r));
  assert.equal(f.calls.n, 2);
});

test('at the hour: being published by someone else, nobody else tries; refused, the page still answers and the next look tries again', async (t) => {
  t.mock.method(console, 'error', () => {});
  const f = world();
  signUp(f, 'rally2', H);
  f.db.prepare('INSERT INTO live_sessions (series, starts, event_id, created) VALUES (\'rally2\', ?, NULL, ?)').run(H, H + 1000);
  from(f);
  let v = (await live(f, S, ANN, H + 3000)).body;
  assert.deepEqual([v.publishing, v.pollS, v.entrants.length, v.me.signedUp], [true, 5, 2, true]);
  assert.ok(!f.calls.sql.some((q) => /INSERT INTO live_sessions|FROM routes/.test(q)), f.calls.sql.join('\n'));
  assert.ok(f.calls.n <= 6, `${f.calls.n} calls`);
  assert.ok((await live(f, S, BEN, H + 32000)).body.eventId > 0);          // (stalled: taken over after 30 s)
  // refused in the middle of it
  const g = world();
  signUp(g, 'rally2', H);
  from(g, (n, sql) => /INSERT INTO league_events/.test(sql));
  const r = await live(g, S, ANN, H + 1000);
  assert.deepEqual([r.status, r.body.publishing, r.body.pollS], [200, true, 5]);
  assert.deepEqual([sessionOf(g).event_id, sessionOf(g).created], [null, 0]);
  from(g);
  assert.ok((await live(g, S, BEN, H + 2000)).body.eventId > 0);
  // the claim could not be given back either: 30 s, as before
  const h = world();
  signUp(h, 'rally2', H);
  from(h, (n, sql) => /INSERT INTO league_events|SET created = 0/.test(sql));
  await assert.rejects(publish(h.env, SERIES[0], H, H + 1000), /overloaded/);
  from(h);
  assert.equal(await publish(h.env, SERIES[0], H, H + 6000), null);
  assert.ok(await publish(h.env, SERIES[0], H, H + 32000) > 0);
});

// ------------------------------------------------------------------ registration closing

test('a sign-up or a withdrawal of the last half second, written after the start list was read: closed, nothing written', async () => {
  const f = world(), at = H - 500, all = () => JSON.stringify(['live_signups', 'leagues', 'league_members'].map((t) => f.db.prepare(`SELECT * FROM ${t}`).all()));
  signUp(f, 'rally2', H, [ANN]);
  f.db.prepare('INSERT INTO live_sessions (series, starts, event_id, created) VALUES (\'rally2\', ?, NULL, ?)').run(H, H);
  const before = all();
  const late = await live(f, `${S}/signup`, BEN, at, { car: CAR });
  assert.deepEqual([late.status, late.body.error], [409, 'sign-up closed at the start']);
  const out = await live(f, `${S}/withdraw`, ANN, at, {});
  assert.deepEqual([out.status, out.body.error], [409, 'the start list has been published, so you can no longer withdraw']);
  const car = await live(f, `${S}/signup`, ANN, at, { car: 'VW Polo GTI R5' });          // (in already: in, with the car of the list)
  assert.deepEqual([car.status, car.body.me.signedUp, car.body.me.car], [200, true, CAR]);
  assert.equal(all(), before);
});

test('the same for a CUSTOM event, and nobody made a member of its championship for it', async () => {
  const f = world();
  f.db.prepare("INSERT INTO leagues (id, name, owner, public, code, kind, created) VALUES ('champ001', 'Night Owls', ?, 1, 'NIGHTOWLS', 'league', 0)").run(ANN);
  const stages = ROUTES.filter((r) => r.track.startsWith('Wales')).slice(0, 2).map((r, k) => ({ track: r.track, day: 1, service: !k, weather: 'Clear', time: `1${k}:00` }));
  f.db.prepare(`INSERT INTO custom_events (id, owner, name, spec, starts, signup_from, open_ms, first_ms, turn_ms, gap_ms, break_ms, max_drivers, code, created, updated, league_id)
    VALUES (7, ?, 'Owls live', ?, ?, 0, 3600000, 180000, 20000, 0, 120000, 20, 'CODE', 0, 0, 'champ001')`).run(ANN, JSON.stringify({ rally: 'Wales', car: CAR, rules: {}, stages }), H);
  const C = `/api/liverallies/cu7/${H}`;
  assert.equal((await live(f, `${C}/signup`, CAT, H - MIN, {})).status, 200);
  f.db.prepare('INSERT INTO live_sessions (series, starts, event_id, created) VALUES (\'cu7\', ?, NULL, ?)').run(H, H);
  const late = await live(f, `${C}/signup`, BEN, H - 500, {});
  assert.deepEqual([late.status, late.body.error], [409, 'registration closed at the start']);
  assert.equal((await live(f, `${C}/signup`, CAT, H - 500, {})).status, 200);
  assert.equal((await live(f, `${C}/withdraw`, CAT, H - 500, {})).status, 409);
  assert.deepEqual(f.db.prepare('SELECT steam_id FROM live_signups').all().map((r) => r.steam_id), [CAT]);
  assert.deepEqual(f.db.prepare('SELECT steam_id FROM league_members').all().map((r) => r.steam_id), [CAT]);
});

// ------------------------------------------------------------------ the next stage's queue

test('a stage finished: in the next one\'s queue at once, whatever became of the app\'s own word; paused in the game or not', async () => {
  // (started at T0, 5 minutes on the clock and 5 more paused: over at T0 + 10 min, the result there 2 s later)
  const over = T0 + 10 * MIN, sent = over + 2000, ready = over + LIVE.breakMs;
  const run = async (queue) => {
    const f = world(), id = await published(f);
    await start(f, id, CAT, T0 + 1000, T0);
    if (queue === 'before') assert.equal((await live(f, `${S}/queue`, CAT, over + 300, { no: 1, finishedAt: over })).body.slot.readyAt, ready);
    assert.deepEqual((await finish(f, id, CAT, 0, sent)).body, { done: 1, status: 'running' });
    if (queue === 'after') assert.equal((await live(f, `${S}/queue`, CAT, sent + 40000, { no: 1, finishedAt: over })).body.slot.readyAt, ready);
    const next = (await live(f, S, CAT, sent + 41000)).body.me.next;
    assert.deepEqual([next.no, next.state], [1, 'break']);
    assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM live_slots WHERE stage_no = 1').get().n, 1);
    return [f, id, next.readyAt];
  };
  assert.equal((await run('before'))[2], ready);
  assert.equal((await run('after'))[2], ready);
  const [f, id, never] = await run('never');
  assert.equal(never, sent + LIVE.breakMs);
  // once on turn, or its break over: left alone; a finish told later than two minutes: as well
  const late = await live(f, `${S}/queue`, CAT, over + 2 * MIN + 1000, { no: 1, finishedAt: over });
  assert.equal(late.body.slot.readyAt, never);
  await looks(f, CAT, never + 1000, never + 25000);
  assert.equal(rowOf(f, 1, CAT).moved, 1);
  const at = rowOf(f, 1, CAT).slot_at;
  assert.equal((await live(f, `${S}/queue`, CAT, never + 26000, { no: 1, finishedAt: never - 60000 })).body.slot.readyAt, at);
  // the last stage: no queue after it
  await begin(f, id, CAT, 1, never + 27000, never + 26000);
  await finish(f, id, CAT, 1, never + 6 * MIN);
  const t3 = rowOf(f, 2, CAT).slot_at;
  await begin(f, id, CAT, 2, t3 + 3000, t3 + 2000);
  assert.deepEqual((await finish(f, id, CAT, 2, t3 + 6 * MIN)).body, { done: 3, status: 'finished' });
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM live_slots WHERE steam_id = ?').get(CAT).n, 3);
  assert.deepEqual(penalties(f), []);
});

test('that place: the break of its own stage; none when only cancelled stages are left, or once the session is over', async () => {
  const f = world(), id = await published(f);
  const ev = () => f.db.prepare('SELECT * FROM league_events WHERE id = ?').get(id);
  f.db.prepare('UPDATE league_events SET rules = json_set(rules, \'$.live\', json(?)) WHERE id = ?').run(JSON.stringify({ breakMs: 120000, breaks: { 1: 300000 } }), id);
  await start(f, id, CAT, T0 + 1000, T0);
  await start(f, id, BEN, T0 + 5000, T0 + 4000);
  const at = T0 + 6 * MIN;
  await finish(f, id, CAT, 0, at);
  assert.deepEqual([breakBefore(timingOf(ev()), 1), rowOf(f, 1, CAT).slot_at], [5 * MIN, at + 5 * MIN]);      // (a service park before SS2)
  f.db.prepare("UPDATE league_events SET stages = json_set(stages, '$[1].cancelled', 1, '$[2].cancelled', 1) WHERE id = ?").run(id);
  assert.equal((await finish(f, id, BEN, 0, at)).body.status, 'finished');
  assert.equal(rowOf(f, 1, BEN), undefined);
  const g = world(), id2 = await published(g);
  await start(g, id2, CAT, T0 + 1000, T0);
  assert.equal((await finish(g, id2, CAT, 0, H + LIVE.openMs + 1000)).status, 200);
  assert.equal(rowOf(g, 1, CAT), undefined);
});

// ------------------------------------------------------------------ starts that arrive late

test('a start made in its turn and arriving a minute later: no jump start, looked at meanwhile or not', async () => {
  for (const seen of [true, false]) {
    const f = world(), id = await published(f, [CAT]);
    await live(f, S, CAT, T0 + 1000);
    if (seen) await looks(f, CAT, T0 + 5000, T0 + 64000);
    await live(f, S, CAT, T0 + 64000);
    assert.equal((await start(f, id, CAT, T0 + 65000, T0 + 5000)).body.status, 'running');
    await finish(f, id, CAT, 0, T0 + 6 * MIN);
    const go = rowOf(f, 1, CAT).slot_at;
    if (seen) await looks(f, CAT, go + 1000, go + 69000);
    await live(f, S, CAT, go + 69000);
    assert.equal((await begin(f, id, CAT, 1, go + 70000, go + 3000)).body.status, 'running');
    const v = (await live(f, S, CAT, go + 71000)).body;
    assert.deepEqual([v.queues[0][0].state, v.queues[1][0].state], ['done', 'driving']);
    assert.deepEqual(penalties(f), [], `seen: ${seen}`);
  }
});

test('the same with others in the queue: in the turn it was made in, though another is open for it now', async () => {
  const f = world(), id = await published(f, [CAT, BEN]);
  await live(f, S, CAT, T0 + 500);
  await looks(f, BEN, T0 + 1000, T0 + 41000);                    // (Cat's turn missed, Ben's too, Cat's second open)
  assert.deepEqual([rowOf(f, 0, CAT).moved, rowOf(f, 0, CAT).turn_at], [1, T0 + 40000]);
  await start(f, id, CAT, T0 + 42000, T0 + 4000);
  await live(f, S, BEN, T0 + 43000);
  assert.deepEqual([rowOf(f, 0, CAT).turn_at, rowOf(f, 0, CAT).penalty_ms], [T0, 0]);
  assert.deepEqual(penalties(f), []);
});

test('a later stage started with no place in its queue: in its own turn, not a jump start', async () => {
  const f = world(), id = await published(f, [CAT, BEN]);
  await start(f, id, CAT, T0 + 1000, T0);
  await start(f, id, BEN, T0 + 3000, T0 + 2000);
  const at = T0 + 6 * MIN;
  for (const who of [CAT, BEN]) await finish(f, id, who, 0, at);
  f.db.prepare('DELETE FROM live_slots WHERE stage_no = 1 AND steam_id = ?').run(CAT);
  const go = rowOf(f, 1, BEN).slot_at;
  await live(f, S, BEN, go + 1000);                              // (Ben's turn)
  await begin(f, id, CAT, 1, go + 4000, go + 3000);
  await begin(f, id, BEN, 1, go + 16000, go + 15000);
  await live(f, S, BEN, go + MIN);
  assert.deepEqual(penalties(f), []);
});

test('a stage\'s result held up, and the next stage started meanwhile: its place in the queue came after the start, no jump start', async () => {
  // (POST /queue refused, so the app gave it up; the result refused for four minutes: the driver had no break to wait for.
  // The start made before the result was in, as it came in, and 20 s after, before the app's next good look)
  for (const after of [-30000, 0, 20000]) {
    const f = world(), id = await published(f, [CAT, BEN]);
    await start(f, id, CAT, T0 + 1000, T0);
    const came = T0 + 10 * MIN, go = came + after;
    await finish(f, id, CAT, 0, came);
    assert.equal((await begin(f, id, CAT, 1, Math.max(came, go) + 500, go)).body.status, 'running');
    const v = (await live(f, S, CAT, came + 5 * MIN)).body;
    assert.deepEqual([v.queues[1][0].state, v.queues[1][0].turnAt], ['driving', go]);
    assert.deepEqual(penalties(f), [], `${after} ms`);
  }
  // told of it, and started in the break all the same
  const f = world(), id = await published(f, [CAT]);
  await start(f, id, CAT, T0 + 1000, T0);
  await finish(f, id, CAT, 0, T0 + 6 * MIN);
  await begin(f, id, CAT, 1, T0 + 7 * MIN + 500, T0 + 7 * MIN);
  await live(f, S, CAT, T0 + 10 * MIN);
  assert.deepEqual(penalties(f), [[CAT, 1, 2 * MIN]]);
});

test('a real jump start that arrives at once still gets its seconds', async () => {
  const f = world(), id = await published(f, [CAT, BEN]);
  await live(f, S, BEN, T0 + 1000);
  await start(f, id, BEN, T0 + 3000, T0 + 2500);                 // (Cat's turn; she starts at 08:03:12, his turn then)
  await start(f, id, CAT, T0 + 13000, T0 + 12000);
  await live(f, S, BEN, T0 + 14000);
  assert.deepEqual(penalties(f), [[BEN, 0, 9500]]);
  // on a later stage, during the break; and after one turn missed
  const g = world(), id2 = await published(g, [CAT]);
  await start(g, id2, CAT, T0 + 1000, T0);
  await finish(g, id2, CAT, 0, T0 + 6 * MIN);
  const go = rowOf(g, 1, CAT).slot_at;
  await begin(g, id2, CAT, 1, go - 11000, go - 12000);
  await live(g, S, CAT, go + 1000);
  assert.deepEqual(penalties(g), [[CAT, 1, 12000]]);
});

// ------------------------------------------------------------------ a stage's result sent twice

test('a stage\'s result refused at any one of its calls, then sent again: counted once, a career car\'s km and damage with it', async (t) => {
  t.mock.method(console, 'log', () => {});
  const at = T0 + 6 * MIN, sent = { timeMs: 300000, penaltyMs: 5000, damage: { Engine: 62.5 } };
  const ready = async () => {
    const f = world(), id = await published(f, [CAT]);
    await start(f, id, CAT, T0 + 1000, T0);
    f.db.prepare("INSERT INTO career_cars (id, steam_id, car, source, bought, km) VALUES (5, ?, 'x', 'new', 0, 10)").run(CAT);
    f.db.prepare('INSERT INTO career_results (event_id, steam_id, car_id, started) VALUES (?, ?, 5, 0)').run(id, CAT);
    from(f);
    return [f, id];
  };
  const state = (f) => JSON.stringify(['league_stage_times', 'league_entries', 'career_cars', 'live_slots'].map((x) => f.db.prepare(`SELECT * FROM ${x}`).all()
    .map(({ updated, created, slot_at, ...r }) => r)));
  const [f0, id0] = await ready();
  const first = await finish(f0, id0, CAT, 0, at, sent);
  assert.deepEqual([first.status, first.body], [200, { done: 1, status: 'running' }]);
  const calls = f0.calls.n, whole = state(f0);
  assert.deepEqual(f0.db.prepare('SELECT km, condition FROM career_cars').all().map((c) => [c.km, c.condition]), [[17, '{"Engine":62.5}']]);
  for (let k = 1; k <= calls; k++) {
    const [f, id] = await ready();
    from(f, (n) => n === k);
    await finish(f, id, CAT, 0, at, sent).catch((e) => assert.match(String(e), /overloaded/));
    from(f);
    const again = await finish(f, id, CAT, 0, at + 60000, sent);
    assert.deepEqual([again.status, again.body], [200, first.body], `call ${k}`);
    assert.equal(state(f), whole, `call ${k}: ${f.calls.sql[0].slice(0, 60)}`);
  }
  // answered, the answer lost: the same; another time for it is refused as ever, and so is a stage not driven
  assert.deepEqual((await finish(f0, id0, CAT, 0, at + 60000, sent)).body, first.body);
  for (const other of [{ timeMs: 290000 }, { penaltyMs: 0 }]) {
    const r = await finish(f0, id0, CAT, 0, at + 60000, { ...sent, ...other });
    assert.deepEqual([r.status, r.body.error], [409, 'expected SS2']);
  }
  assert.equal((await finish(f0, id0, CAT, 1, at + 60000, sent)).status, 409);
  assert.equal(state(f0), whole);
});

test('the last stage\'s result sent again: finished, as the first time', async () => {
  const f = world(), id = await published(f, [CAT]);
  await start(f, id, CAT, T0 + 1000, T0);
  f.db.prepare('UPDATE league_entries SET done = 2, on_stage = 2').run();
  const at = T0 + 30 * MIN;
  for (let k = 0; k < 2; k++) assert.deepEqual((await finish(f, id, CAT, 2, at + k * MIN)).body, { done: 3, status: 'finished' });
  assert.equal(entryOf(f, CAT).total_ms, 300000);
  assert.deepEqual((await finish(f, id, CAT, 2, at, { timeMs: 299000 })).body, { error: 'this entry is finished' });
});

// ------------------------------------------------------------------ turns nobody was shown

test('no answer for anybody for 85 s: no driver is out for the turns gone by, they still have theirs', async () => {
  const f = world(), id = await published(f, [CAT]);
  let v = (await live(f, S, CAT, T0 + 85000)).body;              // (four turns gone: out, and a DNF on SS2, until 1 Jan 2027)
  assert.deepEqual([v.me.next.state, v.me.next.turnAt, v.me.next.moved, v.me.out], ['turn', T0 + 80000, 2, null]);
  await start(f, id, CAT, T0 + 90000, T0 + 89000);
  await finish(f, id, CAT, 0, T0 + 7 * MIN);
  const go = rowOf(f, 1, CAT).slot_at;
  v = (await live(f, S, CAT, go + 85000)).body;
  assert.deepEqual([v.me.next.state, v.me.next.turnAt, entryOf(f, CAT).status], ['turn', go + 80000, 'running']);
  // looked at from now on: out five minutes after the first turn gone by
  await looks(f, CAT, go + 90000, go + 315000);
  assert.deepEqual([rowOf(f, 1, CAT).moved, entryOf(f, CAT).status], [3, 'running']);
  await looks(f, CAT, go + 320000, go + 325000);
  assert.deepEqual([rowOf(f, 1, CAT).out, entryOf(f, CAT).status, entryOf(f, CAT).reason], ['dnf', 'dnf', 'did not start SS2']);
  assert.deepEqual(penalties(f), []);
});

test('two looks at the same moment after it: the turns come out the same, written once', async () => {
  const one = world(), two = world();
  for (const f of [one, two]) await published(f, [CAT, BEN, ANN]);
  await live(one, S, CAT, T0 + 85000);
  const [a, b] = await Promise.all([live(two, S, CAT, T0 + 85000), live(two, S, BEN, T0 + 85000)]);
  assert.deepEqual(a.body.queues, b.body.queues);
  const rows = (f) => f.db.prepare('SELECT * FROM live_slots ORDER BY steam_id').all().map(({ told_at, ...r }) => r);
  assert.deepEqual(rows(two), rows(one));
  assert.deepEqual(rows(one).map((r) => [r.steam_id, r.moved, r.out]), [[ANN, 1, null], [BEN, 1, null], [CAT, 1, null]]);   // (Cat's app was heard of 2:59 before her first turn, not since)
});

test('a turn its driver\'s own app was not told of: gone by, not missed; told of it in its first half: missed', async () => {
  const f = world(), id = await published(f, [CAT, BEN]);
  const cat = (no = 0) => { const r = rowOf(f, no, CAT); return [r.slot_at - T0, r.moved, r.out]; };
  await live(f, S, CAT, T0 - 5000);                              // (the last answer her app gets for 85 s; Ben's gets every one)
  await looks(f, BEN, T0 + 1000, T0 + 21000);
  assert.deepEqual([cat(), rowOf(f, 0, BEN).turn_at], [[20000, 0, null], T0 + 20000]);       // (to the end, Ben's turn meanwhile)
  await start(f, id, BEN, T0 + 22000, T0 + 22000);
  await looks(f, BEN, T0 + 23000, T0 + 83000);                   // (hers: :22, :42 and 1:02, each opened and ended before his eyes)
  assert.deepEqual(cat(), [82000, 0, null]);
  let v = (await live(f, S, CAT, T0 + 94000)).body;              // (her next one, told of with 8 s left: too late to start in)
  assert.deepEqual([v.me.next.state, v.me.next.turnAt, v.me.next.moved], ['turn', T0 + 82000, 0]);
  await live(f, S, BEN, T0 + 103000);
  assert.deepEqual(cat(), [102000, 0, null]);
  for (const t of [104000, 106000, 121000]) await live(f, S, CAT, T0 + t);   // (this one shown in time)
  await live(f, S, BEN, T0 + 123000);
  assert.deepEqual(cat(), [122000, 1, null]);
  // nobody at the wheel: her app told of each, out after the fourth
  await looks(f, CAT, T0 + 124000, T0 + 184000);
  assert.deepEqual([rowOf(f, 0, CAT).out, rowOf(f, 0, CAT).moved_at], ['dns', T0 + 182000]);
});

test('told "waiting" when the turn had opened already (the start before it still on its way): not told of the turn', async () => {
  const went = async (...told) => {
    const f = world(), id = await published(f, [BEN, CAT]);
    for (const t of [-20000, 11000]) await live(f, S, CAT, T0 + t);   // (the second: "waiting", Ben on his turn)
    await start(f, id, BEN, T0 + 12000, T0 + 8000);              // (so hers is from :08 to :28)
    for (const t of told) await live(f, S, t[0], T0 + t[1]);
    await live(f, S, BEN, T0 + 29000);
    return [rowOf(f, 0, CAT).moved, rowOf(f, 0, CAT).slot_at - T0];
  };
  assert.deepEqual(await went([BEN, 13000]), [0, 28000]);        // (her looks refused from then on)
  assert.deepEqual(await went(), [0, 28000]);                    // (nobody's got through)
  assert.deepEqual(await went([CAT, 20000]), [0, 28000]);        // (shown with 8 s left)
  assert.deepEqual(await went([BEN, 13000], [CAT, 14000]), [1, 28000]);
  assert.deepEqual(await went([CAT, 14000]), [1, 28000]);
  // (opened by another look between her own one's two questions)
  const f = world(), opened = () => f.db.prepare('UPDATE live_slots SET turn_at = ? WHERE steam_id = ?').run(T0 + 8000, CAT);
  await published(f, [BEN, CAT]);
  await live(f, S, CAT, T0 - 20000);
  from(f, (n, sql) => { if (/SET told_at/.test(sql)) opened(); return false; });
  assert.equal((await live(f, S, CAT, T0 + 11000)).body.me.next.state, 'waiting');
  assert.deepEqual([rowOf(f, 0, CAT).turn_at, rowOf(f, 0, CAT).told_at], [T0 + 8000, T0 - 20000]);
});

test('away: never heard of, out at the fourth turn as ever; the app closed, three minutes and four turns later; no told_at, as ever', async () => {
  const gone = async (f, looks0) => {                            // -> when Cat was out, Ben's app looking on, his start made
    const id = await published(f, [BEN, CAT]);
    for (const t of looks0) await live(f, S, CAT, t);
    await start(f, id, BEN, T0 + 30000, T0 + 21000);
    for (let t = T0 + 30000; t < T0 + 10 * MIN; t += 5000) {
      await live(f, S, BEN, t);
      if (rowOf(f, 0, CAT).out) return rowOf(f, 0, CAT).moved_at - T0;
    }
    return null;
  };
  const without = world();
  without.db.exec('ALTER TABLE live_slots DROP COLUMN told_at');
  const never = await gone(world(), []);
  assert.equal(never, 101000);                                   // (hers from the hour + 3 min, then his until :21, then three of hers)
  assert.equal(await gone(without, [T0 - MIN, T0 - 5000]), never);
  assert.equal(await gone(world(), [T0 - 5000]), 261000);          // (her turns at :00, :21 ... 2:41 within three minutes, then four)
});

test('a gap between the turns (a CUSTOM event): kept after one that did not count', () => {
  const row = (steam_id, rid, more = {}) => ({ steam_id, rid, slot_at: T0, turn_at: null, started: null, moved: 0, moved_at: null, out: null, told_at: T0 - 5000, ...more });
  const opt = { turnMs: 20000, earlyMs: LIVE.earlyMs, gapMs: 30000, maxMoves: LIVE.maxMoves };
  const first = turnsOf([row(CAT, 1, { turn_at: T0 }), row(BEN, 2)], T0, T0 + 21000, 0, opt);
  const cat = first.rows.find((r) => r.steam_id === CAT), ben = first.rows.find((r) => r.steam_id === BEN);
  assert.deepEqual([cat.moved, cat.slot_at, ben.state, ben.estAt], [0, T0 + 20000, 'waiting', T0 + 30000]);
});

test('told_at: the driver\'s own looks alone write it, once a turn and every 30 s while they wait', async () => {
  const f = world(), id = await published(f, [CAT, BEN]), wrote = [];
  const told = () => [CAT, BEN].map((w) => { const t = rowOf(f, 0, w).told_at; return t && (t - T0) / 1000; });
  for (let t = -60; t < 20; t += 2) {
    from(f);
    for (const who of [CAT, CAT, DAN]) await live(f, S, who, T0 + t * 1000);
    if (f.calls.sql.some((q) => /SET told_at/.test(q))) wrote.push(t);
  }
  assert.deepEqual([wrote, told()], [[-60, -30, 0], [0, null]]);
  await start(f, id, CAT, T0 + 20000, T0 + 19000);
  from(f);
  await looks(f, CAT, T0 + 21000, T0 + 2 * MIN);                 // (on the stage: no turn to be told of)
  assert.ok(!f.calls.sql.some((q) => /SET told_at/.test(q)));
});

test('a start made in its turn, arriving after one that did not count: still in its own, no jump start; on red, and a minute late: one as ever', async () => {
  for (const [at, pens] of [[5000, []], [24000, []], [46000, []]]) {
    const f = world(), id = await published(f, [CAT, BEN]);
    for (const t of [-5000, 1000]) await live(f, S, CAT, T0 + t);
    await looks(f, BEN, T0 + 2000, T0 + 64000);                  // (Cat's first turn missed, Ben's, her second: nobody told her)
    assert.deepEqual([rowOf(f, 0, CAT).moved, rowOf(f, 0, CAT).slot_at], [1, T0 + 60000]);
    await start(f, id, CAT, T0 + 65000, T0 + at);
    await live(f, S, BEN, T0 + 66000);
    assert.deepEqual(penalties(f), pens, `${at} ms`);
  }
  const f = world(), id = await published(f, [CAT, BEN]);
  await looks(f, BEN, T0 + 1000, T0 + 41000);                    // (his turn at :20, missed)
  await start(f, id, BEN, T0 + 45000, T0 + 3000);                // (in hers)
  await live(f, S, BEN, T0 + 46000);
  assert.deepEqual(penalties(f), [[BEN, 0, 17000]]);
});

test('"did not start SS2" written with SS1\'s result still on its way: the result taken, and a place in SS2\'s queue again', async () => {
  const f = world(), id = await published(f, [CAT]);
  await start(f, id, CAT, T0 + 1000, T0);
  const fin = T0 + 5 * MIN, go = fin + LIVE.breakMs, out = go + LIVE.turnMs + LIVE.graceMs;
  await live(f, `${S}/queue`, CAT, fin + 300, { no: 1, finishedAt: fin });                  // (this got through, the result didn't)
  await looks(f, CAT, go + 1000, out + 1000);
  assert.deepEqual([entryOf(f, CAT).status, entryOf(f, CAT).reason, rowOf(f, 1, CAT).out], ['dnf', 'did not start SS2', 'dnf']);
  assert.equal((await finish(f, id, CAT, 1, out + 2000)).status, 409);                      // (no other stage's)
  assert.deepEqual((await finish(f, id, CAT, 0, out + 3000)).body, { done: 1, status: 'running' });
  const e = entryOf(f, CAT), v = (await live(f, S, CAT, out + 4000)).body;
  assert.deepEqual([e.status, e.reason, e.done, e.on_stage, e.total_ms], ['running', null, 1, null, 300000]);
  assert.deepEqual([v.me.next.no, v.me.next.state, v.me.next.readyAt, v.me.next.moved, v.me.out], [1, 'break', out + 3000 + LIVE.breakMs, 0, null]);
  assert.deepEqual((await finish(f, id, CAT, 0, out + 5000)).body, { done: 1, status: 'running' });   // (sent again: as the first time)
  // a start of hers made meanwhile, sent after the result: in its own turn
  assert.equal((await begin(f, id, CAT, 1, out + 6000, go + 15000)).body.status, 'running');
  await live(f, S, CAT, out + 5 * MIN);
  assert.deepEqual([penalties(f), rowOf(f, 1, CAT).started], [[], go + 15000]);
  // out for anything else: no result taken
  const g = world(), id2 = await published(g, [CAT]);
  await start(g, id2, CAT, T0 + 1000, T0);
  await live(g, `${S}/dnf`, CAT, T0 + MIN, { no: 0, reason: 'SS1 driven outside the rally' });
  assert.equal((await finish(g, id2, CAT, 0, fin)).status, 409);
});

test('an SS1 start made in time that arrives after "did not start" was written: the entry runs; made too late: it stays', async () => {
  const f = world(), id = await published(f, [CAT, BEN]);
  await start(f, id, CAT, T0 + 1000, T0);
  await looks(f, CAT, T0 + 2000, T0 + 4 * MIN);
  const out = rowOf(f, 0, BEN).moved_at;
  assert.deepEqual([entryOf(f, BEN).status, entryOf(f, BEN).reason, rowOf(f, 0, BEN).out], ['dnf', 'did not start', 'dns']);
  const late = await start(f, id, BEN, T0 + 5 * MIN, out + LIVE.lateMs);
  assert.deepEqual([late.status, entryOf(f, BEN).status], [409, 'dnf']);
  const r = await start(f, id, BEN, T0 + 5 * MIN, out - 5000);
  assert.deepEqual([r.status, r.body.status, r.body.started], [200, 'running', true], JSON.stringify(r.body));
  const e = entryOf(f, BEN), v = (await live(f, S, BEN, T0 + 5 * MIN + 1000)).body;
  assert.deepEqual([e.status, e.reason, e.done, e.on_stage, rowOf(f, 0, BEN).out, rowOf(f, 0, BEN).started], ['running', null, 0, 0, null, out - 5000]);
  assert.deepEqual([v.queues[0].find((q) => q.name === 'Ben').state, v.me.out, penalties(f)], ['driving', null, []]);
  assert.equal((await start(f, id, BEN, T0 + 5 * MIN + 2000, out - 5000)).body.status, 'running');   // (sent again)
  assert.deepEqual((await finish(f, id, BEN, 0, T0 + 9 * MIN)).body, { done: 1, status: 'running' });
});

test('nobody looked until the session was over: it is, and nobody is on turn', async () => {
  const f = world();
  await published(f, [CAT, BEN]);
  const v = (await live(f, S, CAT, H + LIVE.openMs + 1000)).body;
  assert.deepEqual([v.phase, v.me.next, v.queues[0].map((q) => q.state)], ['over', null, ['dns', 'dns']]);
});

test('a game that hung between stages: out five minutes after the first missed turn, not after one (#266)', () => {
  const cat = (more = {}) => [{ steam_id: CAT, rid: 1, slot_at: T0, created: T0 - LIVE.breakMs, turn_at: null, started: null, moved: 0, moved_at: null, out: null, told_at: null, missed_at: null, ...more }];
  // (alone in the queue, looked at every 5 s as the app does: what each look wrote is the next one's row)
  const outAt = (stage, more) => {
    let rows = cat(more);
    for (let t = T0; t < T0 + 20 * MIN; t += 5000) {
      rows = turnsOf(rows, null, t, stage).rows.map(({ state, turnAt, deadline, estAt, ahead, ...r }) => r);
      if (rows[0].out) return [rows[0].out, (rows[0].moved_at - T0) / 1000, rows[0].moved];
    }
    return null;
  };
  assert.deepEqual(outAt(1), ['dnf', 320, 3]);                       // (the first missed at 20 s, and five minutes)
  assert.deepEqual(outAt(0), ['dns', 80, 3], 'the first stage: as before');
  assert.deepEqual(outAt(1, { missed_at: undefined }), ['dnf', 80, 3], 'a database without the column: as before');
  assert.deepEqual(outAt(1, { missed_at: T0 - 20 * MIN }), ['dnf', 320, 3], 'one from before they came back in does not count');
});
test('the first missed turn is kept on the row, and the driver who comes back in time starts', async () => {
  const f = world(), id = await published(f);
  for (const [w, t] of [[CAT, T0 + 1000], [BEN, T0 + 3000]]) { await live(f, S, w, t - 500); await start(f, id, w, t, t); }
  await finish(f, id, CAT, 0, T0 + 301000); await finish(f, id, BEN, 0, T0 + 303000);
  const ready = rowOf(f, 1, CAT).slot_at;
  for (let t = ready; t < ready + 4 * MIN; t += 5000) await live(f, S, DAN, t);    // (neither app is heard of: looked at by somebody else)
  const row = rowOf(f, 1, CAT);
  assert.equal(row.missed_at, ready + 20000);
  assert.deepEqual([row.out, row.moved, entryOf(f, CAT).status], [null, 3, 'running']);
});
