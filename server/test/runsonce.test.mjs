// A run sent again is stored once and finished properly (index.js submitRun, timetrial.js submit). The app keeps a run until the server took it, so
// an error after the run was already in made a second row: on 1 Jan 2027, the database refusing, 134 of them, and since only the first one counts,
// neither had its trace, its profile for the stats page or its 50 credits. node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import worker from '../src/index.js';
import { TT, weekOf } from '../src/timetrial.js';
import { getTrace } from '../src/traces.js';
import { fakeD1, sid } from './faked1.mjs';

const TRACK = 'Monte Carlo Pra d\'Alart', CAR = 'Lancia Rally 037 Evo2', TOKEN = 'ab'.repeat(32), ME = sid(7);
const today = () => new Date().toISOString().slice(0, 10);
const ROUTE = Array.from({ length: 51 }, (_, k) => [k * 100, 0]);                // 5 km
const trace = (ms) => Array.from({ length: 61 }, (_, i) => [Math.round((ms * i) / 60), Math.round(i * 5000 / 60), 0, 60, 0]);

/** A database that refuses the call state.refuse says (1: the next one), once. In other words than "overloaded": a call refused for that may be asked
 *  again by the server itself, and this is about what happens when it stays refused. */
function world() {
  const week = weekOf(Date.now());
  const f = fakeD1({ OFFICIAL_FROM: '2026-01-01', CREDITS_FROM: '2026-01-01', TIME_TRIAL_FROM: '2026-01-05' });
  const { db } = f, { prepare, batch } = f.env.DB, state = { calls: 0, refuse: 0 };
  const go = (fn) => {
    state.calls++;
    if (state.refuse && state.calls === state.refuse) throw new Error('D1_ERROR: refused (a test)');
    return fn();
  };
  const wrap = (st) => ({ ...st, bind: (...a) => wrap(st.bind(...a)),
    ...Object.fromEntries(['first', 'all', 'run'].map((k) => [k, async () => go(() => st[k]())])) });
  f.env.DB = { prepare: (sql) => wrap(prepare(sql)), batch: async (s) => go(() => batch(s)) };
  db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(ME, 'Ann');
  db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(createHash('sha256').update(TOKEN).digest('hex'), ME);
  db.prepare('INSERT INTO routes (track, points, length, updated) VALUES (?, ?, 5000, 0)').run(TRACK, JSON.stringify(ROUTE));
  db.prepare("INSERT INTO schedule (date, slot, track, car, weather, time) VALUES (?, 1, ?, ?, 'Clear', 'morning')").run(today(), TRACK, CAR);
  for (const slot of [1, 2]) {
    db.prepare("INSERT INTO tt_schedule (week, slot, track, car, weather, time) VALUES (?, ?, ?, ?, 'Clear', 'morning')").run(week, slot, TRACK, CAR);
  }
  const post = async (path, body) => {
    state.calls = 0;
    const r = await worker.fetch(new Request('https://acrdaily.com' + path, { method: 'POST',
      headers: { Authorization: 'Bearer ' + TOKEN, 'Content-Type': 'application/json', 'User-Agent': 'ACR-Daily/0.3.2 public' },
      body: JSON.stringify(body) }), f.env, { waitUntil() {} });
    return [r.status, await r.json()];
  };
  const said = console.error;
  return Object.assign(f, { state, week, post,
    /** Sent with call k refused (0: none), and again: the two answers. */
    twice: async (path, body, k) => {
      state.refuse = k;
      console.error = () => {};
      try {
        const one = await post(path, body);
        state.refuse = 0;
        return [one, await post(path, body)];
      } finally { state.refuse = 0; console.error = said; }
    } });
}
const daily = (o = {}) => ({ challengeId: `${today()}/1`, track: TRACK, car: CAR, status: 'finished', clockMs: 295000, resets: 0, trace: trace(295000),
  official: { timeMs: 295000, penaltyMs: 1000 }, startedAt: Date.now() / 1000 - 400, appVersion: '0.3.2', country: 'Poland', ...o });
const dnf = (o = {}) => daily({ status: 'dnf', reason: 'retired', official: null, trace: [], clockMs: 61000, ...o });
const rows = (f, table = 'runs') => f.db.prepare(`SELECT * FROM ${table} ORDER BY id`).all();
const paid = (f, kind) => f.db.prepare('SELECT delta, ref FROM credit_ledger WHERE steam_id = ? AND kind = ?').all(ME, kind).map((x) => [x.delta, x.ref]);

/** The daily's run as it has to be once its app is told it is in. */
async function whole(f, id, why) {
  const all = rows(f);
  assert.equal(all.length, 1, `${why}: one row`);
  assert.equal(all[0].id, id, why);
  assert.ok(all[0].profile, `${why}: its profile`);
  assert.equal((await getTrace(f.env, all[0])).length, 61, `${why}: its trace`);
  assert.deepEqual(paid(f, 'finish'), [[50, `${today()}/1`]], `${why}: paid once`);
}

for (const [what, o, began] of [['', {}, null], [' without a start time it could use (the PC\'s clock off)', { startedAt: 0 }, 300000]]) {
  test(`a daily's run${what}: whichever of its questions is refused, sent again it is one row, its trace, its 50 credits`, async () => {
    const start = (f) => {
      if (began) f.db.prepare('INSERT INTO attempts (steam_id, date, slot, started) VALUES (?, ?, 1, ?)').run(ME, today(), Date.now() - began);
      return f;
    };
    const body = daily(o), f = start(world());
    const [code, r] = await f.post('/api/runs', body), n = f.state.calls;
    assert.deepEqual([code, r.status, r.totalMs, r.rank, r.counted, r.credits], [200, 'finished', 296000, 1, true, 50], JSON.stringify(r));
    await whole(f, r.id, 'nothing refused');
    assert.ok(n > 10, `${n} calls`);
    let errors = 0;
    for (let k = 1; k <= n; k++) {
      const g = start(world());
      const [[c1, r1], [c2, r2]] = await g.twice('/api/runs', body, k);
      if (c1 === 200) assert.deepEqual([r1.ok, r1.counted, r1.credits], [true, true, 50], `call ${k}: taken, and nothing left to do`);
      else errors++;
      assert.deepEqual([c2, r2.status, r2.totalMs, r2.rank, r2.counted], [200, 'finished', 296000, 1, true], `call ${k}: ${JSON.stringify(r2)}`);
      await whole(g, r2.id, `call ${k}`);
      assert.equal(g.db.prepare('SELECT country FROM players WHERE steam_id = ?').get(ME).country, 'pl', `call ${k}`);
    }
    assert.ok(errors > 5 && errors < n, `${errors} of ${n}`);
  });
}

test('the rank refused: the run is taken all the same, without one', async () => {
  const f = world(), real = f.env.DB.prepare;
  f.env.DB.prepare = (sql) => { if (/FROM runs r JOIN players p/.test(sql)) throw new Error('refused (a test)'); return real(sql); };
  const [[code, r]] = await f.twice('/api/runs', daily(), 0);
  assert.deepEqual([code, r.ok, r.rank, r.counted, r.credits], [200, true, null, true, 50]);
});

test('two runs are two rows: another start, another time; DNFs at the same clock too, unless nothing tells them apart', async () => {
  const f = world(), at = Date.now() / 1000, n = () => rows(f).length;
  await f.post('/api/runs', daily({ startedAt: at - 900 }));
  const [, again] = await f.post('/api/runs', daily({ startedAt: at - 400 }));           // (the very same time, driven again)
  assert.deepEqual([n(), again.counted], [2, false], 'a practice run');
  await f.post('/api/runs', daily({ startedAt: at - 400, official: { timeMs: 295000, penaltyMs: 0 } }));
  assert.equal(n(), 3);
  // two honest DNFs, both at 1:01.000
  await f.post('/api/runs', dnf({ startedAt: at - 300 }));
  await f.post('/api/runs', dnf({ startedAt: at - 200 }));
  assert.equal(n(), 5);
  await f.post('/api/runs', dnf({ startedAt: at - 200 }));
  assert.equal(n(), 5, 'the second one sent again');
  // no start time: never on a clock that didn't run
  const none = { startedAt: null, clockMs: 0 };
  await f.post('/api/runs', dnf(none));
  await f.post('/api/runs', dnf(none));
  assert.equal(n(), 7);
  const late = { startedAt: null, clockMs: 62345 };
  await f.post('/api/runs', dnf(late));
  await f.post('/api/runs', dnf(late));
  assert.equal(n(), 8, 'the same clock to the millisecond, minutes apart: sent again');
  await f.post('/api/runs', dnf({ ...late, clockMs: 62346 }));
  assert.equal(n(), 9);
  f.db.prepare('UPDATE runs SET created = created - 7200001 WHERE clock_ms = 62345').run();
  await f.post('/api/runs', dnf(late));
  assert.equal(n(), 10, 'over 2 h after it: another run');
});

test('in more than once already (1 Jan 2027): the oldest is the one that counts, and it gets what it missed', async () => {
  const f = world(), body = daily();
  const [, r] = await f.post('/api/runs', body);
  const cols = 'date, slot, steam_id, track, car, status, reason, clock_ms, resets, total_ms, flags, started_at';
  f.db.prepare(`INSERT INTO runs (${cols}, created) SELECT ${cols}, created + 60000 FROM runs`).run();
  f.db.prepare(`INSERT INTO runs (${cols}, created) SELECT ${cols}, created - 60000 FROM runs WHERE id = ?`).run(r.id);    // (the last in, the oldest)
  f.db.exec("UPDATE runs SET trace = NULL, profile = NULL; DELETE FROM credit_ledger WHERE kind = 'finish'");
  const [code, s] = await f.post('/api/runs', body);
  assert.deepEqual([code, s.id, s.counted, s.credits, s.rank], [200, r.id + 2, true, 50, 1]);
  assert.deepEqual(rows(f).map((x) => !!(x.profile && x.trace)), [false, false, true]);
});

test('the day\'s last run may be sent again, a new one is too many; a run that is refused stays refused, in one row', async () => {
  const f = world(), body = daily(), bad = daily({ clockMs: 20000, official: { timeMs: 20000, penaltyMs: 0 } });
  for (let i = 0; i < 2; i++) {
    const [code, r] = await f.post('/api/runs', bad);
    assert.equal(code, 422);
    assert.match(r.error, /^invalid: impossibly fast/);
  }
  assert.deepEqual(rows(f).map((x) => x.status), ['invalid']);
  const old = f.db.prepare("INSERT INTO runs (date, slot, steam_id, track, car, status, clock_ms, created, started_at) VALUES (?, 2, ?, ?, ?, 'dnf', 1, ?, ?)");
  for (let i = 0; i < 298; i++) old.run(today(), ME, TRACK, CAR, Date.now(), i);
  const [, r] = await f.post('/api/runs', body);
  assert.equal(rows(f).length, 300);
  const [code, s] = await f.post('/api/runs', body);
  assert.deepEqual([code, s.id], [200, r.id]);
  assert.equal((await f.post('/api/runs', daily({ startedAt: Date.now() / 1000 - 100 })))[0], 429);
  assert.equal((await f.post('/api/runs', { ...bad, clockMs: 21000, startedAt: Date.now() / 1000 - 100 }))[0], 429, 'as before: too many comes first');
  assert.equal(rows(f).length, 300);
});

test('sent again once the app is opened in the evening, over 6 h after its start: still that run', async () => {
  const f = world(), at = Date.now() / 1000, H7 = 7 * 3600;
  const earlier = (t) => f.db.exec(`UPDATE ${t} SET created = created - ${H7 * 1000}, started_at = started_at - ${H7 * 1000}`);
  const body = (ago) => daily({ startedAt: at - ago }), stage = (ago) => tt(f, 296000, { startedAt: at - ago });
  const [, r] = await f.post('/api/runs', body(400)), [, t] = await f.post('/api/tt/runs', stage(400));
  earlier('runs'), earlier('tt_runs');
  f.db.exec("UPDATE runs SET trace = NULL, profile = NULL; DELETE FROM credit_ledger WHERE kind = 'finish'");   // (what its first time missed)
  const [, r2] = await f.post('/api/runs', body(400 + H7)), [, t2] = await f.post('/api/tt/runs', stage(400 + H7));
  assert.deepEqual([r2.id, r2.counted, r2.credits], [r.id, true, 50]);
  await whole(f, r.id, 'in the evening');
  assert.deepEqual([t2.id, t2.best, t2.runs], [t.id, true, 1]);
  // another start that day, the same time: another run
  await f.post('/api/runs', body(900 + H7));
  await f.post('/api/tt/runs', stage(900 + H7));
  assert.deepEqual([rows(f).length, rows(f, 'tt_runs').length], [2, 2]);
});

test('the same run twice at the same moment: one row, paid once, the same id for both', async () => {
  for (const o of [{}, { startedAt: 0 }]) {
    const f = world(), body = daily(o), stage = tt(f, 296000, o), both = (path, b) => Promise.all([f.post(path, b), f.post(path, b)]);
    const [[c1, a], [c2, b]] = await both('/api/runs', body), [[c3, c], [c4, d]] = await both('/api/tt/runs', stage);
    assert.deepEqual([c1, c2, c3, c4, a.id, c.id], [200, 200, 200, 200, b.id, d.id]);
    await whole(f, a.id, 'together');
    assert.deepEqual([rows(f, 'tt_runs').length, c.best, d.best, paid(f, 'tt-finish').length], [1, true, true, 1]);
  }
});

test('looking for the same run reads the driver\'s own runs of that daily or stage, by the index', async () => {
  const f = world(), real = f.env.DB.prepare, asked = [];
  f.env.DB.prepare = (sql) => { asked.push(sql); return real(sql); };
  for (const o of [{}, { startedAt: 0 }]) {
    await f.twice('/api/runs', daily(o), 0);
    await f.twice('/api/tt/runs', tt(f, 300000, o), 0);
    const looked = asked.splice(0).filter((x) => /NOT EXISTS \(SELECT 1 FROM (tt_)?runs|ORDER BY created, id LIMIT 1/.test(x));
    assert.ok(looked.length >= 4, looked.join('\n'));
    for (const q of looked) {
      const plan = f.db.prepare(`EXPLAIN QUERY PLAN ${q}`).all().map((x) => x.detail).filter((x) => /runs/.test(x));
      for (const x of plan) assert.match(x, /INDEX (runs_driver_day \(steam_id=\? AND date=\? AND slot=\?|runs_recent \(date=\? AND steam_id=\?|tt_runs_player \(steam_id=\? AND week=\? AND slot=\?)/, q);
    }
  }
});

// ------------------------------------------------------------------ the time trial

const tt = (f, ms, o = {}) => ({ challengeId: `tt:${f.week}/1`, track: TRACK, car: CAR, status: 'finished', clockMs: ms, resets: 0, trace: trace(ms),
  official: { timeMs: ms, penaltyMs: 0 }, startedAt: Date.now() / 1000 - 60, appVersion: '0.3.2', ...o });

test('a time trial run: whichever of its questions is refused, sent again it is one row, and its answer the first one\'s', async () => {
  const before = { startedAt: Date.now() / 1000 - 90 };
  for (const o of [{}, { startedAt: 0 }]) {
    const first = async () => { const f = world(); assert.equal((await f.post('/api/tt/runs', tt(f, 300000, before)))[0], 200); return f; };
    const f = await first(), body = tt(f, 296000, o);
    const [code, r] = await f.post('/api/tt/runs', body), n = f.state.calls;
    assert.deepEqual([code, r.best, r.improvedMs, r.bestMs, r.rank, r.drivers, r.runs], [200, true, 4000, 296000, 1, 1, 2], JSON.stringify(r));
    for (let k = 1; k <= n; k++) {
      const g = await first();
      const [[c1, r1], [c2, r2]] = await g.twice('/api/tt/runs', body, k);
      // (a board refused leaves the place out, and nothing else)
      if (c1 === 200) assert.deepEqual([r1.best, r1.improvedMs, r1.bestMs, r1.runs], [true, 4000, 296000, 2], `call ${k}`);
      assert.equal(c2, 200, `call ${k}: ${JSON.stringify(r2)}`);
      assert.deepEqual(r2, r, `call ${k}`);
      assert.deepEqual(rows(g, 'tt_runs').map((x) => [x.total_ms, !!x.trace]), [[300000, false], [296000, true]], `call ${k}: the best keeps its trace`);
      assert.deepEqual(paid(g, 'tt-finish'), [[50, `tt:${g.week}/1`]], `call ${k}`);
    }
  }
});

test('a time trial\'s slower run sent again: the best stays, with its trace; another run is another row; the last one allowed may be sent again', async () => {
  const f = world(), at = Date.now() / 1000, max = TT.maxRuns;
  const [, best] = await f.post('/api/tt/runs', tt(f, 296000, { startedAt: at - 90 }));
  for (let i = 0; i < 2; i++) {
    const [code, r] = await f.post('/api/tt/runs', tt(f, 300000, { startedAt: at - 60 }));
    assert.deepEqual([code, r.best, r.improvedMs, r.bestMs, r.runs], [200, false, null, 296000, 2]);
  }
  for (let i = 0; i < 2; i++) {                                                     // (as fast as the best, later: the first one stays on the board)
    const [, r] = await f.post('/api/tt/runs', tt(f, 296000, { startedAt: at - 30 }));
    assert.deepEqual([r.best, r.bestMs, r.runs], [false, 296000, 3]);
  }
  assert.deepEqual(rows(f, 'tt_runs').filter((x) => x.trace).map((x) => x.id), [best.id]);
  TT.maxRuns = 3;
  try {
    assert.equal((await f.post('/api/tt/runs', tt(f, 300000, { startedAt: at - 60 })))[0], 200);
    assert.equal((await f.post('/api/tt/runs', tt(f, 290000, { startedAt: at - 10 })))[0], 429);
  } finally { TT.maxRuns = max; }
  assert.equal(rows(f, 'tt_runs').length, 3);
});
