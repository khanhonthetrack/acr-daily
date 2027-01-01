// A car's position on a stage (POST /api/events/:id/live, /api/tt/live, /api/live): one question to the database when nothing is unusual, and word
// for word what the long way answers when something is. "D1 DB is overloaded", 1 Jan 2027: 6 to 8 questions each, every 5 s from every car.
// The website's cookie always goes the long way (index.js appSession), so each case is asked both ways on two databases made the same.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import worker from '../src/index.js';
import { freshMods } from '../src/mods.js';
import { LIMITS } from '../src/leagues.js';
import { LIVE_COPY_S, liveTiming, livePlayback } from '../src/glide.js';
import { weekOf } from '../src/timetrial.js';
import { fakeD1, sid } from './faked1.mjs';

const SITE = 'https://acrdaily.com', H = 3600000;
const [ANN, BEN, CAT, DAN] = [1, 2, 3, 4];
const today = () => new Date().toISOString().slice(0, 10);
const STAGES = JSON.stringify(['Wales Afon Bidno', 'Wales Severn'].map((track) => ({ track, day: 1, weather: 'Clear', time: '09:00' })));
const VARS = { CREDITS_FROM: '2026-10-12', CREDITS_MIN_APP: '0.0.9', TIME_TRIAL_FROM: '2026-11-09', MIN_APP_VERSION: '0.3.1', LEAGUES_MIN_APP: '0.0.5' };
const token = (i) => String(i).repeat(64);

/** Ann owns a private rally, Ben is in it, both have started; Cat is not in it; Dan is banned. The mods are read before the first count. */
async function world(vars = {}) {
  const f = fakeD1({ ...VARS, ...vars }), { db } = f;
  for (const i of [ANN, BEN, CAT, DAN]) {
    db.prepare('INSERT INTO players (steam_id, name, created, banned) VALUES (?, ?, 0, ?)').run(sid(i), 'Driver ' + i, i === DAN ? 1 : 0);
    db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(createHash('sha256').update(token(i)).digest('hex'), sid(i));
  }
  db.prepare("INSERT INTO leagues (id, name, owner, code, created, kind, public) VALUES ('ral00001', 'Friday', ?, 'CODE2345', 0, 'event', 0)").run(sid(ANN));
  for (const i of [BEN, DAN]) db.prepare("INSERT INTO league_members (league_id, steam_id, joined) VALUES ('ral00001', ?, 0)").run(sid(i));
  db.prepare(`INSERT INTO league_events (id, league_id, name, rally, car, rules, stages, opens, closes, created)
    VALUES (1, 'ral00001', 'Friday', 'Wales', 'Hyundai i20 N Rally2', '{}', ?, ?, ?, 0)`).run(STAGES, Date.now() - H, Date.now() + H);
  for (const i of [ANN, BEN, DAN]) enter(db, i);
  await freshMods(f.env);
  f.count.queries = 0;
  return f;
}
const enter = (db, i) => db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated)
  VALUES (1, ?, 'Hyundai i20 N Rally2', 'running', 0, 0, 0, 0)`).run(sid(i));

/** POST as the app (its token), or the long way (the cookie). -> {status, body, asked: how many questions it took} */
async function post(f, path, who, body, { app = '0.3.2', long = false, headers = {} } = {}) {
  const before = f.count.queries;
  const r = await worker.fetch(new Request(SITE + path, { method: 'POST', body: typeof body === 'string' ? body : JSON.stringify(body), headers: {
    'Content-Type': 'application/json', ...(app ? { 'User-Agent': `ACR-Daily/${app} public` } : {}),
    ...(who == null ? {} : long ? { Cookie: 'acr_session=' + token(who) } : { Authorization: 'Bearer ' + token(who) }), ...headers } }), f.env, { waitUntil() {} });
  return { status: r.status, body: await r.json(), asked: f.count.queries - before };
}
const get = async (f, path) => (await worker.fetch(new Request(SITE + path), f.env, { waitUntil() {} })).json();
const rows = (f, table) => f.db.prepare(`SELECT * FROM ${table} ORDER BY steam_id`).all().map(({ updated, ...r }) => r);

/** The same request both ways, each on its own world put as `set` says: the same status, the same words, the same rows kept. -> the app's */
async function bothWays(path, table, name, { who = BEN, body, set = () => {}, opts = {}, vars = {} }) {
  const out = [];
  for (const long of [false, true]) {
    const f = await world(vars);
    set(f.db);
    out.push({ ...await post(f, path, who, body, { ...opts, long }), rows: rows(f, table), f });
  }
  const [quick, old] = out;
  assert.deepEqual([quick.status, quick.body, quick.rows], [old.status, old.body, old.rows], name);
  return quick;
}

const EV = '/api/events/1/live';
const AT = { no: 0, x: 12.34, z: -5, progress: 0.42, totalMs: 61000.4, state: 'live' };

test('an event\'s stage: a position is one question, the next one the same row', async () => {
  const f = await world();
  const a = await post(f, EV, BEN, AT);
  assert.deepEqual([a.status, a.body, a.asked], [200, { shown: true }, 1]);
  assert.deepEqual(rows(f, 'event_live').map((r) => ({ ...r })), [{ event_id: 1, steam_id: sid(BEN), stage_no: 0, x: 12.3, z: -5, progress: 0.42, total_ms: 61000, state: 'live' }]);
  const b = await post(f, EV, BEN, { no: 1, progress: 3, state: 'finished', totalMs: null });
  assert.deepEqual([b.body, b.asked], [{ shown: true }, 1]);
  assert.deepEqual(rows(f, 'event_live').map((r) => [r.stage_no, r.x, r.progress, r.total_ms, r.state]), [[1, null, 1, null, 'finished']]);
  assert.equal((await post(f, EV, ANN, AT)).asked, 1, 'its maker drives too, in no list of members');
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM event_live').get().n, 2);
});

test('an event\'s stage: whatever is unusual is answered as before', async () => {
  const E = (name, o) => bothWays(EV, 'event_live', name, { body: AT, ...o });
  const sql = (q, ...a) => (db) => db.prepare(q).run(...a);
  const is = (r, status, body) => { assert.equal(r.status, status); if (body) assert.deepEqual(r.body, body); assert.equal(r.rows.length, 0); };
  is(await E('disqualified', { set: sql("UPDATE league_entries SET dsq = 'cut' WHERE steam_id = ?", sid(BEN)) }), 200, { shown: false });
  is(await E('closed', { set: sql('UPDATE league_events SET closes = ?', Date.now() - LIMITS.graceMs - 5000) }), 200, { shown: false });
  is(await E('not started', { set: sql('DELETE FROM league_entries WHERE steam_id = ?', sid(BEN)) }), 409);
  // a private rally's: whoever is not in it, with or without a start of theirs there
  is(await E('not a member', { who: CAT }), 403, { error: 'enter the rally\'s code first' });
  is(await E('not a member, an entry', { who: CAT, set: (db) => enter(db, CAT) }), 403, { error: 'enter the rally\'s code first' });
  is(await E('not one of the match', { set: sql('UPDATE league_events SET only_ids = ?', JSON.stringify([sid(ANN), sid(CAT)])) }), 403);
  is(await E('banned', { who: DAN }), 403, { error: 'this account is banned' });
  is(await E('signed out', { who: null }), 401);
  is(await E('a token of nobody', { who: 9 }), 401);
  for (const no of [2, -1, 'x', undefined]) is(await E('stage ' + no, { body: { ...AT, no } }), 400, { error: 'which stage?' });
  is(await E('no JSON', { body: '{' }), 400);
  is(await E('no such event', { set: sql('DELETE FROM league_events') }), 404);
  is(await E('no version', { opts: { app: null } }), 426);
  is(await E('an app the leagues don\'t take', { opts: { app: '0.3.1' }, vars: { LEAGUES_MIN_APP: '0.3.2' } }), 426);
  const seat = await E('a party\'s seat', { opts: { headers: { 'X-ACR-Seat': '1' } } });
  is(seat, 403);
  // taken, the long way
  const old = await E('an old app', { opts: { app: '0.2.9' } });
  assert.deepEqual([old.body, old.rows.length, old.asked > 1], [{ shown: true }, 1, true]);
  // a career car's wreck goes on to careerWreck (test/career.test.mjs has what it does)
  const wreck = await E('a wreck', { body: { ...AT, wreck: { Engine: 81 } } });
  assert.deepEqual([wreck.body, wreck.asked > 1], [{ shown: true }, true]);
  // and nothing unusual: the same row as the long way's
  for (const body of [AT, { ...AT, x: '7', z: '', progress: 'much', totalMs: 'x', state: 'odd' }, { ...AT, no: '1', x: null, progress: -2 }]) {
    const r = await E('as ever', { body, set: sql('UPDATE league_events SET only_ids = ?', JSON.stringify([sid(BEN), sid(CAT)])) });
    assert.deepEqual([r.body, r.rows.length, r.asked], [{ shown: true }, 1, 1]);
  }
});

test('a position the database refuses: an error the app can read, and one question, not the long way\'s on top', async () => {
  for (const at of [() => [EV, AT], () => [TTL, ttAt(1)], () => ['/api/live', dayAt(1)]]) {
    const f = await world(), { prepare } = f.env.DB, [path, body] = at();
    let asked = 0;
    const no = async () => { asked++; throw new Error('D1_ERROR: D1 DB is overloaded. Requests queued for too long.'); };
    f.env.DB.prepare = (q) => { const st = prepare(q), x = { bind: () => x, run: no, all: no, first: no }; return st && x; };
    const error = console.error;
    console.error = () => {};
    // (a daily's went past route's catch until 1 Jan 2027: a promise handed back without its await)
    try { const r = await post(f, path, BEN, body); assert.ok(r.status >= 500 && r.body.error, path); } finally { console.error = error; }
    assert.equal(asked, 1, path);
  }
});

// ---- the time trial

const TTL = '/api/tt/live';
const ttAt = (slot, more = {}) => ({ challengeId: `tt:${weekOf(Date.now())}/${slot}`, x: 100, z: 0, progress: 0.25, totalMs: 50000, state: 'live', ...more });
const paid = (i) => (db) => db.prepare('INSERT INTO tt_entries (week, slot, steam_id, fee, created) VALUES (?, 2, ?, 200, 0)').run(weekOf(Date.now()), sid(i));

test('a time trial\'s stage: one question, the others with it one more; refusals as before', async () => {
  const T = (name, o) => bothWays(TTL, 'tt_live', name, o);
  let r = await T('the free one', { body: ttAt(1) });
  assert.deepEqual([r.status, r.body, r.rows.length, r.asked], [200, { ok: true }, 1, 1]);
  r = await T('entered', { body: ttAt(2, { x: 'x', progress: 7, state: 'odd' }), set: paid(BEN) });
  assert.deepEqual([r.body, r.rows.map((x) => [x.x, x.progress, x.total_ms, x.state]), r.asked], [{ ok: true }, [[0, 1, 50000, 'live']], 1]);
  const f = await world();
  r = await post(f, TTL, BEN, ttAt(1, { others: true }));
  assert.deepEqual([r.body.drivers.map((d) => [d.steamId, d.slot]), r.asked], [[[sid(BEN), 1]], 2]);
  for (const [name, status, o] of [['not entered', 402, { body: ttAt(2), set: paid(ANN) }], ['banned', 403, { body: ttAt(1), who: DAN }], ['signed out', 401, { body: ttAt(1), who: null }],
    ['a token of nobody', 401, { body: ttAt(1), who: 9 }], ['last week\'s', 400, { body: ttAt(1, { challengeId: `tt:${weekOf(Date.now() - 7 * 24 * H)}/1` }) }], ['no stage', 400, { body: {} }],
    ['an old app', 426, { body: ttAt(1), opts: { app: '0.3.0' } }], ['a private one that is none', 409, { body: ttAt(1, { challengeId: 'tt:p-abcd123456/3' }) }],
    ['a party\'s seat', 403, { body: ttAt(1), opts: { headers: { 'X-ACR-Seat': '1' } } }]]) {
    r = await T(name, o);
    assert.deepEqual([r.status, r.rows.length], [status, 0], name);
  }
});

// ---- the dailies

const START = Date.now() - 60000;
const dayAt = (slot, more = {}) => ({ challengeId: `${today()}/${slot}`, x: 1, z: 2, progress: 0.3, totalMs: 60000, resets: 1, state: 'live', startedAt: START / 1000, country: 'Poland', ...more });
const begun = (slot, { at = START, flag = 'pl', stake = null } = {}) => (db) => {
  db.prepare('INSERT INTO attempts (steam_id, date, slot, started) VALUES (?, ?, ?, ?)').run(sid(BEN), today(), slot, at);
  db.prepare('UPDATE players SET country = ? WHERE steam_id = ?').run(flag, sid(BEN));
  if (stake != null) db.prepare('INSERT INTO wagers (date, slot, steam_id, stake, created) VALUES (?, ?, ?, 100, ?)').run(today(), slot, sid(BEN), stake);
};

test('a daily: its start the long way, then one question a position', async () => {
  const f = await world();
  const first = await post(f, '/api/live', BEN, dayAt(1));
  assert.ok(first.status === 200 && first.asked > 1);
  assert.deepEqual([f.db.prepare('SELECT COUNT(*) AS n FROM attempts').get().n, f.db.prepare('SELECT country FROM players WHERE steam_id = ?').get(sid(BEN)).country], [1, 'pl']);
  const next = await post(f, '/api/live', BEN, dayAt(1, { progress: 0.4, totalMs: 65000 }));
  assert.deepEqual([next.body, next.asked, rows(f, 'live').map((r) => [r.slot, r.progress, r.total_ms, r.resets, r.state])], [{ ok: true }, 1, [[1, 0.4, 65000, 1, 'live']]]);
  const others = await post(f, '/api/live', BEN, dayAt(1, { others: true, state: 'finished', progress: 1 }));
  assert.deepEqual([others.body.drivers.map((d) => [d.steamId, d.state]), others.asked], [[[sid(BEN), 'finished']], 2]);
});

test('a daily: whatever is unusual is answered, and kept, as before', async () => {
  const D = (name, o) => bothWays('/api/live', 'live', name, { body: dayAt(1), ...o });
  const one = (r) => assert.deepEqual([r.status, r.body, r.rows.length, r.asked], [200, { ok: true }, 1, 1]);
  one(await D('under way', { set: begun(1) }));
  one(await D('the wager daily, staked', { body: dayAt(2), set: begun(2, { stake: START - 60000 }) }));
  one(await D('a flag picked on their page', { set: (db) => { begun(1, { flag: 'gb-sct' })(db); db.prepare('UPDATE players SET country_set = 1').run(); } }));
  one(await D('no country sent', { body: dayAt(1, { country: null }), set: begun(1, { flag: null }) }));
  const long = async (name, status, n, o, body) => {
    const r = await D(name, o);
    assert.deepEqual([r.status, r.rows.length, r.asked > 1 || status !== 200], [status, n, true], name);
    if (body) assert.deepEqual(r.body, body, name);
  };
  await long('another flag', 200, 1, { set: begun(1, { flag: 'de' }) }, { ok: true });
  await long('practice: a run after the first start', 200, 0, { set: begun(1, { at: START - 600000 }) }, { ok: true, practice: true });
  await long('practice: a run in before it', 200, 0, { set: (db) => { begun(1)(db); db.prepare(`INSERT INTO runs (date, slot, steam_id, track, car, status, created, started_at)
    VALUES (?, 1, ?, 'T', 'C', 'finished', ?, ?)`).run(today(), sid(BEN), START - 100000, START - 400000); } }, { ok: true, practice: true });
  await long('no start time sent', 200, 1, { body: dayAt(1, { startedAt: undefined }), set: begun(1) }, { ok: true });
  await long('no stake', 402, 0, { body: dayAt(2), set: begun(2) });
  await long('started before the stake', 409, 0, { body: dayAt(2), set: begun(2, { stake: Date.now() + H }) });
  await long('staked a minute after the start, by the PC\'s clock', 200, 1, { body: dayAt(2), set: begun(2, { stake: START + 60000 }) }, { ok: true });
  await long('an old app', 426, 0, { set: begun(1), opts: { app: '0.3.0' } });
  await long('yesterday\'s', 400, 0, { body: dayAt(1, { challengeId: new Date(Date.now() - 24 * H).toISOString().slice(0, 10) + '/1' }), set: begun(1) });
  await long('signed out', 401, 0, { who: null });
  await long('a token of nobody', 401, 0, { who: 9 });
});

// ---- the lists

test('a driver is listed for 30 s after their last position, on every list', async () => {
  const f = await world(), t = weekOf(Date.now());
  f.db.prepare('UPDATE leagues SET public = 1').run();
  f.db.prepare("INSERT INTO event_live (event_id, steam_id, stage_no, progress, state, updated) VALUES (1, ?, 0, 0.5, 'live', 0)").run(sid(BEN));
  f.db.prepare("INSERT INTO tt_live (steam_id, week, slot, x, z, progress, total_ms, state, updated) VALUES (?, ?, 1, 0, 0, 0.5, 1, 'live', 0)").run(sid(BEN), t);
  f.db.prepare("INSERT INTO live (steam_id, date, slot, x, z, progress, total_ms, resets, state, updated) VALUES (?, ?, 1, 0, 0, 0.5, 1, 0, 'live', 0)").run(sid(BEN), today());
  for (const [age, n] of [[25000, 1], [31000, 0]]) {
    for (const table of ['event_live', 'tt_live', 'live']) f.db.prepare(`UPDATE ${table} SET updated = ?`).run(Date.now() - age);
    for (const path of ['/api/live?slot=all', '/api/live?slot=1', '/api/tt/live', '/api/tt/live?slot=1', EV, '/api/events/live']) {
      assert.equal((await get(f, path)).drivers.length, n, `${path} after ${age / 1000} s`);
    }
  }
});

test('who is on a daily\'s or a time trial\'s stage: one copy for everybody for 4 s, its clock this moment\'s', async () => {
  const f = await world(), kept = new Map(), had = globalThis.caches;
  globalThis.caches = { default: { match: async (k) => (kept.has(k) ? kept.get(k).clone() : undefined), put: async (k, r) => { kept.set(k, r); }, delete: async (k) => kept.delete(k) } };
  const ask = async (path) => { const n = f.count.queries, b = await get(f, path); return { ...b, asked: f.count.queries - n }; };
  try {
    f.db.prepare("INSERT INTO live (steam_id, date, slot, x, z, progress, total_ms, resets, state, updated) VALUES (?, ?, 1, 0, 0, 0.5, 1, 0, 'live', ?)").run(sid(BEN), today(), Date.now());
    for (const path of ['/api/live?slot=1', '/api/live?slot=all', '/api/tt/live', '/api/tt/live?slot=1']) {
      const a = await ask(path);
      await new Promise((r) => setTimeout(r, 5));
      const b = await ask(path);
      assert.deepEqual([a.asked, b.asked, b.drivers], [1, 0, a.drivers], path);
      assert.ok(b.now > a.now, path);
    }
    assert.deepEqual([...kept.values()].map((r) => r.headers.get('Cache-Control')), Array(4).fill(`public, max-age=${LIVE_COPY_S}`));
    // the others with my position: the same copy
    begun(1)(f.db);
    const mine = await post(f, '/api/live', BEN, dayAt(1, { others: true }));
    assert.deepEqual([mine.asked, mine.body.drivers.length], [1, 1]);
    // an address's date that is none makes no copy, and answers as before
    const n = kept.size, odd = await get(f, '/api/live?slot=1&date=x%2F../y');
    assert.deepEqual([odd.date, odd.drivers, kept.size], ['x/../y', [], n]);
  } finally { globalThis.caches = had; }
});

test('the maps\' cars glide on with a copy that old: no stop, no jump', async () => {
  const tm = liveTiming({}), busy = Math.max(Math.min(tm.livePollS, Math.ceil(tm.liveSendS / 2)), 2 * tm.liveSendS - 2);
  const pages = (await Promise.all(['/', '/tt', '/lab/map'].map(async (p) => (await worker.fetch(new Request(SITE + p), (await world()).env, { waitUntil() {} })).text()))).join('\n');
  const delay = pages.match(/DELAY=\((tm\.liveSendS\+(?:LIVE_)?BUSY\+1\+\d)\)\*1000;(?:LIVE_)?GAP=\(3\*tm\.liveSendS\+(\d)\)\*1000/g);
  assert.equal(delay.length, 3, 'all three pages play that much later');
  const late = (tm.liveSendS + busy + 1 + LIVE_COPY_S) * 1000, gap = (3 * tm.liveSendS + LIVE_COPY_S) * 1000;
  for (let shift = 0; shift < 5000; shift += 500) {                 // (the app's updates against the page's checks)
    const pb = livePlayback(late, gap), at = (t) => Math.floor((t - shift) / 5000) * 5000 + shift;
    let copy = null, last = null;
    for (let now = 100000; now <= 200000; now += 100) {
      if ((now - 100000) % (busy * 1000) === 0) {
        // (now and then somebody else has just had the answer: theirs, up to 4 s old)
        const old = now - ((now / 1000) % 3) * (LIVE_COPY_S * 500);
        copy = [{ steamId: '7', progress: at(old) / 300000, state: 'live', updated: at(old) }];
        pb.feed(copy, now, now);
      }
      const p = now > 130000 ? pb.at('7', now).p : null;
      if (last != null) assert.ok(Math.abs(p - last - 100 / 300000) < 1e-9, `steady at ${now} (${shift})`);
      last = p;
    }
  }
});
