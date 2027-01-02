// D1's read replicas (src/replicas.js): with REPLICA_SHARE 0 nothing of it; on, what may be a few seconds old is asked of a copy, and nothing else.
// node --test test/replicas.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import worker from '../src/index.js';
import { cached } from '../src/cache.js';
import { metered, patient } from '../src/dbmeter.js';
import { clearMods, setMods } from '../src/modset.js';
import { mayBeOld, replicated, toPrimary } from '../src/replicas.js';
import { fakeD1, sid } from './faked1.mjs';

const ON = { REPLICA_SHARE: '100' }, hashOf = (token) => createHash('sha256').update(token).digest('hex');
const get = (path, token = null, headers = {}) => new Request('https://acrdaily.com' + path, { headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...headers } });

/** A database and a copy of it, as D1 has them: the copy gets what was written only at sync(). env.DB is the main one; its sessions ask the copy, pass
 *  a write on to the main one, and after that wait until the copy has it. asked: [who answered, the question]; down: {copy / primary: why it refuses}. */
function world(vars = {}) {
  const main = fakeD1(), copy = fakeD1(), asked = [], state = { down: {}, sessions: [] };
  const sync = () => {
    for (const { name } of main.db.prepare("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").all()) {
      copy.db.exec(`DELETE FROM "${name}"`);
      for (const r of main.db.prepare(`SELECT * FROM "${name}"`).all()) {
        const cols = Object.keys(r);
        copy.db.prepare(`INSERT INTO "${name}" (${cols.map((c) => `"${c}"`).join(', ')}) VALUES (${cols.map(() => '?').join(', ')})`).run(...Object.values(r));
      }
    }
  };
  const dbOf = (session) => {
    let wrote = false;
    const ask = async (list) => {
      const write = list.some((x) => !/^\s*(SELECT|WITH)\b/i.test(x.sql)), who = session && !write ? 'copy' : 'primary';
      for (const x of list) asked.push([who, x.sql.replace(/\s+/g, ' ').trim()]);
      if (state.down[who]) throw new Error(state.down[who]);
      if (who === 'copy' && wrote) sync();
      if (write) wrote = true;
      const { DB } = (who === 'copy' ? copy : main).env;
      return (await DB.batch(list.map((x) => DB.prepare(x.sql).bind(...x.args))))
        .map((r) => ({ results: r.results.map((x) => ({ ...x })), meta: { ...r.meta, duration: 1, served_by_region: who === 'copy' ? 'EEUR' : 'WEUR', served_by_primary: who === 'primary' } }));
    };
    const one = (sql, args = []) => ({ sql, args, bind: (...a) => one(sql, a), all: async () => (await ask([{ sql, args }]))[0], run: async () => (await ask([{ sql, args }]))[0],
      raw: async () => (await ask([{ sql, args }]))[0].results.map((r) => Object.values(r)),
      first: async (col) => { const r = (await ask([{ sql, args }]))[0].results[0]; return r === undefined ? null : col === undefined ? r : r[col]; } });
    return { prepare: (sql) => one(sql), batch: ask };
  };
  const DB = { ...dbOf(false), exec: async (sql) => { asked.push(['primary', sql]); main.db.exec(sql); return { count: 1 }; },
    withSession: (from) => { state.sessions.push(from); return dbOf(true); } };
  const env = { SITE_URL: 'https://acrdaily.com', DB, ...vars };
  const driver = (i, name, token = null) => {
    main.db.prepare('INSERT OR REPLACE INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), name);
    if (token) main.db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(hashOf(token), sid(i));
  };
  const ask = async (req) => { const r = await worker.fetch(req, env, { waitUntil() {} }); return { status: r.status, body: await r.json().catch(() => null) }; };
  // (the mods, which every request begins with, aren't what is looked at here; who said what, by a word of the question)
  const by = (re) => [...new Set(asked.filter(([, q]) => re.test(q)).map(([w]) => w))];
  return { main: main.db, copy: copy.db, asked, state, sync, env, driver, ask, by };
}
/** Cloudflare's own copies for this test; the clock is the test's. */
function edge(t) {
  const kept = new Map(), had = globalThis.caches, until = (r) => Date.now() + 1000 * +/max-age=(\d+)/.exec(r.headers.get('Cache-Control'))[1];
  globalThis.caches = { default: { match: async (k) => { const x = kept.get(String(k.url || k)); return x && x.until > Date.now() ? x.r.clone() : undefined; },
    put: async (k, r) => { kept.set(String(k.url || k), { r, until: until(r) }); }, delete: async (k) => kept.delete(String(k.url || k)) } };
  t.after(() => { globalThis.caches = had; });
  t.mock.timers.enable({ apis: ['Date'], now: Date.UTC(2027, 0, 1, 20) });
  return kept;
}
test.beforeEach(() => setMods(null));
test.afterEach(() => clearMods());

const LITE = (i) => `/api/drivers/${sid(i)}?lite=1`, COLD = () => assert.fail('nobody asked who it is');

test('REPLICA_SHARE 0, none or no number: the very same environment, and no session; the setting in wrangler.toml is 0', async () => {
  for (const REPLICA_SHARE of ['0', '', undefined, 'no', '-5']) {
    const f = world({ REPLICA_SHARE });
    assert.equal(await replicated(f.env, get('/api/leaderboard'), '/api/leaderboard', COLD, () => 0), f.env);
    f.driver(1, 'Ann');
    assert.equal((await f.ask(get(LITE(1)))).body.name, 'Ann');
    assert.deepEqual([f.state.sessions, f.by(/./)], [[], ['primary']], String(REPLICA_SHARE));
  }
  assert.match(readFileSync(new URL('../wrangler.toml', import.meta.url), 'utf8'), /^REPLICA_SHARE = "0"$/m);
});

test('so many in a hundred, each request by itself', async () => {
  const f = world({ REPLICA_SHARE: '10' }), at = async (r) => await replicated(f.env, get('/api/live'), '/api/live', async () => null, () => r) !== f.env;
  assert.deepEqual([await at(0), await at(0.0999), await at(0.1), await at(0.9)], [true, true, false, false]);
  const old = { ...f.env, DB: { prepare: f.env.DB.prepare }, ...ON };
  assert.equal(await replicated(old, get('/api/live'), '/api/live', COLD), old, 'a database without sessions: as it is');
});

test('which: boards, live maps, traces, mods, liveries, drivers; never what is one\'s own, ranked, a sign-in, or anything but a GET', () => {
  const S = `/api/liverallies/rally2/1767294000000`, may = (path, method = 'GET', headers = {}) => mayBeOld(new Request('https://x.y' + path, { method, headers }), path);
  for (const p of ['/api/leaderboard', '/api/stats', '/api/live', '/api/runs/12', '/api/runs/12/trace', '/api/community', '/api/mod-cars', '/api/mods', '/api/mods/3/shot', '/api/mods/3/reviews',
    '/api/liveries', '/api/liveries/3/shot', '/api/tt', '/api/tt/board', '/api/tt/live', '/api/tt/runs/9/trace', '/api/events/12/live', '/api/route', `/api/drivers/${sid(1)}`, `/d/${sid(1)}`,
    '/api/ranking', '/api/career/standings', '/api/career/quotes', '/api/copilot/board', '/api/licences/board']) {
    assert.deepEqual([may(p), may(p, 'POST'), may(p, 'HEAD'), may(p, 'GET', { 'X-ACR-Seat': '1' })], [true, false, false, false], p);
  }
  for (const p of ['/', '/api/liverallies', S, `${S}/queue`, `${S}/chat`, '/api/wrs', '/api/custom', '/api/custom/7', '/api/events/12', '/api/events/live', '/api/me', '/api/me/events', '/api/leagues', '/api/credits',
    '/api/inbox/unread', '/api/h2h', '/api/copilot', '/api/copilot/lobbies/3', '/api/casual', '/api/party/mine', '/api/career', '/api/career/auctions', '/api/career/lot', '/api/licences', '/api/mods/mine',
    '/api/mods/3/go', '/api/mods/3/map', '/api/liveries/mine', '/api/liveries/3/go', '/api/setups', '/api/replays/wanted', '/api/replays/mine', '/api/comments/mine', '/api/admin/players', '/api/v1/ranking',
    '/login', '/me', '/auth/steam/callback', '/q/abc', '/api/challenges/today', '/api/version', '/api/leaderboardx', `/api/drivers/${sid(1)}/x`]) assert.equal(may(p), false, p);
});

test('a copy has all the code asks of the database; a write goes through, and is in what is read after it', async () => {
  const f = world(ON), e = await replicated(f.env, get('/api/live'), '/api/live', async () => null), { DB } = e;
  assert.deepEqual([e.SITE_URL, DB.of, DB.primary, f.state.sessions], [f.env.SITE_URL, f.env.DB, f.env.DB, ['first-unconstrained']]);
  f.driver(1, 'Old');
  f.sync();
  f.driver(1, 'New');
  const q = DB.prepare('SELECT name, created FROM players WHERE steam_id = ?'), mine = q.bind(sid(1));
  assert.deepEqual([await mine.first(), await mine.first('name'), (await mine.all()).results, (await mine.run()).results, await mine.raw(), await q.bind('x').first()],
    [{ name: 'Old', created: 0 }, 'Old', [{ name: 'Old', created: 0 }], [{ name: 'Old', created: 0 }], [['Old', 0]], null]);
  assert.deepEqual((await DB.batch([mine, DB.prepare('SELECT 7 AS x')])).map((r) => r.results[0]), [{ name: 'Old', created: 0 }, { x: 7 }]);
  assert.deepEqual(f.by(/./), ['copy']);
  assert.equal((await DB.prepare("UPDATE players SET country = 'pl' WHERE steam_id = ?").bind(sid(1)).run()).meta.changes, 1);
  assert.equal(await mine.first('name'), 'New', 'the session waits for what it has written');
  assert.deepEqual(await DB.exec('SELECT 1'), { count: 1 });
  // from toPrimary on the main one answers, a statement made before it too
  f.driver(1, 'Newest');
  f.asked.length = 0;
  assert.deepEqual([toPrimary(e), toPrimary(e), toPrimary(f.env)], [true, false, false]);
  assert.equal(await mine.first('name'), 'Newest');
  assert.equal((await DB.batch([mine, DB.prepare('SELECT 8 AS x')]))[0].results[0].name, 'Newest');
  assert.deepEqual(f.by(/./), ['primary']);
});

test('measured, and patient: the same answers; the line says which copy answered; what waits for a refused question stays on the primary', async () => {
  const f = world({ ...ON, DB_METER: '1' }), said = [], had = console.log;
  f.driver(1, 'Old');
  f.sync();
  f.driver(1, 'New');
  const m = metered(f.env, 'GET /x', () => 0), e = await replicated(m.env, get('/api/live'), '/api/live', async () => null), q = (D) => D.prepare('SELECT name FROM players WHERE steam_id = ?').bind(sid(1));
  assert.equal(e.DB.of, f.env.DB, 'what is kept in memory for a database is found');
  assert.equal(await q(e.DB).first('name'), 'Old');
  assert.equal((await e.DB.batch([q(e.DB), q(e.DB)]))[1].results[0].name, 'Old');
  assert.equal(await q(e.DB.primary).first('name'), 'New');
  toPrimary(e);
  assert.equal((await e.DB.batch([q(e.DB)]))[0].results[0].name, 'New');
  console.log = (x) => said.push(x);
  try { m.done(); } finally { console.log = had; }
  const o = JSON.parse(said[0].slice(3));
  assert.deepEqual([o.calls, o.asks, o.by, o.session], [4, 5, { EEUR: 3, 'WEUR primary': 2 }, true]);
  const p = patient(f.env, { tries: 3 });
  assert.equal(await replicated(p, get('/api/live'), '/api/live', COLD), p);
});

test('what is kept for everybody: a copy of it is enough; none there, the primary\'s; none at all, built from the primary, never from an old copy', async () => {
  const f = world(ON), on = () => replicated(f.env, get('/api/stats'), '/api/stats', async () => null);
  let built = 0;
  const kept = async (e) => cached(e, 'k', 60000, async () => { built++; return (await e.DB.prepare('SELECT name FROM players').first()).name; });
  f.driver(1, 'Old');
  f.sync();
  f.driver(1, 'New');
  assert.deepEqual([await kept(await on()), built], ['New', 1]);
  assert.equal(f.main.prepare("SELECT body FROM cache WHERE key = 'k'").get().body, '"New"');
  assert.deepEqual(f.by(/^(INSERT|SELECT name)/), ['primary']);
  // (the copy hasn't heard of it, and another Worker, with nothing in memory, asks)
  const other = { ...f.env, DB: { ...f.env.DB } };
  f.env = other;
  assert.deepEqual([await kept(await on()), built], ['New', 1]);
  f.sync();
  f.asked.length = 0;
  assert.deepEqual([await kept(await on()), built, f.by(/./)], ['New', 1, ['copy']]);
});

test('the board of a run only the primary has: in it, and so in what is kept for a month', async () => {
  const f = world(ON), day = '2026-12-01';
  f.driver(1, 'Ann');
  f.main.prepare("INSERT INTO schedule (date, slot, track, car, weather, time) VALUES (?, 1, 'Wales Afon Biga', 'c', 'clear', 'noon')").run(day);
  f.sync();
  f.main.prepare(`INSERT INTO runs (id, steam_id, date, slot, track, car, clock_ms, resets, total_ms, status, created) VALUES (5, ?, ?, 1, 'Wales Afon Biga', 'c', 90000, 0, 90000, 'finished', ?)`)
    .run(sid(1), day, Date.parse(day) + 3600000);
  const { body } = await f.ask(get(`/api/leaderboard?date=${day}&slot=1`));
  assert.deepEqual(body.entries.map((x) => x.runId), [5]);
  assert.match(f.main.prepare("SELECT body FROM cache WHERE key LIKE 'board:%'").get().body, /"runId":5/);
});

test('a look at a driver: asked of the copy; who the asker is, of the primary', async (t) => {
  edge(t);
  const f = world(ON), token = 'a'.repeat(64);
  f.driver(1, 'Old');
  await f.ask(get(LITE(1)));                            // (the rankings' places, kept: made anew they move the request to the primary)
  f.sync();
  f.driver(1, 'New');
  f.driver(2, 'Just signed in', token);
  f.asked.length = 0;
  const r = await f.ask(get(LITE(1), token));
  assert.deepEqual([r.status, r.body.name], [200, 'Old']);
  assert.deepEqual([f.by(/FROM sessions/), f.by(/WHERE p\.steam_id/)], [['primary'], ['copy']]);
  f.asked.length = 0;
  assert.equal((await f.ask(get('/api/me', token))).body.steamId, sid(2));
  assert.deepEqual([f.by(/./), f.state.sessions.length], [['primary'], 2], 'one\'s own: no session of its own (the two: the looks above)');
});

test('whoever has just done something sees it: half a minute on the primary, and nobody else with them', async (t) => {
  edge(t);
  const f = world(ON), me = 'a'.repeat(64), you = 'b'.repeat(64);
  f.driver(1, 'Ann', me);
  f.driver(2, 'Ben', you);
  f.sync();
  const mine = async (token) => (await f.ask(get(LITE(1), token))).body.country;
  const post = await f.ask(new Request('https://acrdaily.com/api/me/country', { method: 'POST', headers: { Authorization: `Bearer ${me}` }, body: JSON.stringify({ country: 'pl' }) }));
  assert.equal(post.status, 200, JSON.stringify(post.body));
  assert.deepEqual([await mine(me), await mine(you), await mine(null)], ['pl', null, null]);
  t.mock.timers.tick(31000);
  assert.equal(await mine(me), null, 'then as everybody');
  // (off: no mark is made)
  f.env.REPLICA_SHARE = '0';
  await f.ask(new Request('https://acrdaily.com/api/me/country', { method: 'POST', headers: { Authorization: `Bearer ${me}` }, body: JSON.stringify({ country: 'de' }) }));
  f.env.REPLICA_SHARE = '100';
  assert.equal(await mine(me), null);
});

test('not in the copy yet: the primary says; nowhere: not found', async (t) => {
  edge(t);
  const f = world(ON);
  f.driver(1, 'Ann');
  f.main.prepare("INSERT INTO runs (id, steam_id, date, slot, track, car, clock_ms, resets, total_ms, status, created, trace) VALUES (5, ?, '2027-01-01', 1, 'x', 'c', 9, 0, 9, 'finished', ?, '[[0,1,2]]')").run(sid(1), Date.now());
  assert.deepEqual((await f.ask(get(LITE(1)))).body.name, 'Ann');
  assert.equal((await worker.fetch(get(`/d/${sid(1)}`), f.env, { waitUntil() {} })).status, 200);
  assert.deepEqual((await f.ask(get('/api/runs/5/trace'))).body.trace, [[0, 1, 2]]);
  assert.deepEqual([(await f.ask(get(LITE(9)))).status, (await f.ask(get('/api/runs/6/trace'))).status], [404, 404]);
  assert.deepEqual(f.by(/./), ['copy', 'primary']);
});

test('the copy cut off: the primary answers. The copy overloaded: busy, and the primary is left alone', async (t) => {
  const f = world(ON), had = console.error;
  console.error = () => {};
  t.after(() => { console.error = had; });
  f.driver(1, 'Ann');
  f.state.down.copy = 'D1_ERROR: Replica disconnected from primary.';
  assert.equal((await f.ask(get(LITE(1)))).body.name, 'Ann');
  f.state.down.copy = 'D1_ERROR: D1 DB is overloaded. Requests queued for too long.';
  f.asked.length = 0;
  assert.equal((await f.ask(get(LITE(1)))).status, 503);
  assert.deepEqual(f.by(/./), ['copy']);
});

test('nothing of them writes but what is kept (and a day\'s or a week\'s picks, the first time)', async () => {
  const f = world({ ...ON, CAREER_FROM: '2026-12-21', TIME_TRIAL_FROM: '2026-11-09', COPILOT_FROM: '2026-11-24', RANK_FROM: '2026-12-23T00:00:00Z' }), token = 'a'.repeat(64);
  f.driver(1, 'Ann', token);
  const track = 'Wales Afon Biga', now = Date.now();
  f.main.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, '[[0,0],[5,5]]', 6100, 0, 'x')").run(track);
  f.main.prepare("INSERT INTO runs (id, steam_id, date, slot, track, car, clock_ms, resets, total_ms, status, created, trace) VALUES (5, ?, '2026-12-01', 1, ?, 'c', 9, 0, 9, 'finished', 1, '[[0]]')").run(sid(1), track);
  f.main.prepare("INSERT INTO tt_runs (id, steam_id, week, slot, track, car, clock_ms, resets, total_ms, status, created, trace) VALUES (9, ?, '2026-12-07', 1, ?, 'c', 9, 0, 9, 'finished', 1, '[[0]]')").run(sid(1), track);
  f.main.prepare("INSERT INTO leagues (id, name, owner, code, created) VALUES ('aaaaaaaa', 'L', ?, 'CODE', 0)").run(sid(1));
  f.main.prepare("INSERT INTO league_events (id, league_id, name, rally, rules, stages, opens, closes, created) VALUES (12, 'aaaaaaaa', 'E', 'Wales', '{}', ?, ?, ?, 0)")
    .run(JSON.stringify([{ track, day: 1, weather: 'clear', time: '12:00' }]), now - 1000, now + 3600000);
  for (const p of ['/api/leaderboard', '/api/live', '/api/live?slot=all', '/api/runs/5', '/api/runs/5/trace', '/api/community', '/api/mod-cars', '/api/mods', '/api/mods/3/reviews', '/api/liveries',
    '/api/tt', '/api/tt/board', '/api/tt/live', '/api/tt/runs/9/trace', '/api/events/12/live', `/api/route?track=${encodeURIComponent(track)}`, `/api/drivers/${sid(1)}`, `/d/${sid(1)}`, '/api/ranking',
    '/api/ranking?kind=rank', '/api/career/standings?champ=rookie-m', '/api/career/quotes', '/api/copilot/board', '/api/copilot/ranking', '/api/copilot/live', '/api/licences/board?test=rookie-01']) {
    f.sync();
    f.asked.length = 0;
    const { status } = await f.ask(get(p, token));
    assert.equal(status, 200, p);
    assert.ok(f.by(/./).includes('copy'), p);
    for (const [, q] of f.asked) if (!/^(SELECT|WITH)\b/.test(q)) assert.match(q, /^INSERT INTO cache |^INSERT OR IGNORE INTO (schedule|tt_schedule|leagues) /, p);
  }
});
