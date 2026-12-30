// LIVE NOW (src/presence.js): open apps say so every 2 minutes; the count is the ones heard from in the last 5.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from '../src/index.js';
import { adminOnline, countOnline, countSteam, presenceApi, presenceCleanup, forgetCount, WINDOW_MS } from '../src/presence.js';
import { adminPage } from '../src/adminpage.js';
import { playerStats } from '../src/playerstats.js';
import { fakeD1 } from './faked1.mjs';

const json = (data, status = 200) => new Response(JSON.stringify(data), { status });
const err = (msg, status = 400) => new Response(JSON.stringify({ error: msg }), { status });
const id = (i) => String(i).padStart(32, 'a');
const post = (body) => new Request('https://acrdaily.com/api/presence', { method: 'POST', body: JSON.stringify(body) });

test('each open app counted once; gone after 5 minutes; a bad id refused', async () => {
  forgetCount();
  const { env, db } = fakeD1();
  const call = async (req, now) => { const r = await presenceApi(req, env, now, { json, err }); return [r.status, await r.json()]; };
  const t = 1_800_000_000_000;
  assert.deepEqual(await call(post({ id: id(1) }), t), [200, { live: 1, every: 120 }]);
  forgetCount();
  await call(post({ id: id(2) }), t + 1000);
  forgetCount();
  assert.deepEqual((await call(post({ id: id(1) }), t + 2000))[1].live, 2);    // (the same app again: still 2)
  assert.equal(db.prepare('SELECT seen FROM app_presence WHERE id = ?').get(id(1)).seen, t);   // (not rewritten so soon)
  forgetCount();
  assert.deepEqual(await call(new Request('https://acrdaily.com/api/presence'), t + 3000), [200, { live: 2, every: 120 }]);
  forgetCount();
  await call(post({ id: id(2) }), t + WINDOW_MS);                               // app 1 went quiet: 1 left
  forgetCount();
  assert.equal((await call(new Request('https://acrdaily.com/api/presence'), t + WINDOW_MS + 1))[1].live, 1);
  assert.equal((await call(post({ id: 'nope' }), t))[0], 400);
  assert.equal((await call(post({ id: id(3).toUpperCase().replace(/A/g, 'G') }), t))[0], 400);
  await presenceCleanup(env, t + WINDOW_MS + 3600000 - 1).run();               // (an hour quiet: the row goes)
  assert.deepEqual(db.prepare('SELECT id FROM app_presence').all().map((r) => r.id), [id(2)]);
});

test('the count kept for 30 s (one read a busy minute), the caller always in it', async () => {
  forgetCount();
  const { env, count } = fakeD1();
  const t = 1_900_000_000_000;
  const live = async (i, now) => (await (await presenceApi(post({ id: id(i) }), env, now, { json, err })).json()).live;
  assert.equal(await live(1, t), 1);
  const q = count.queries;
  assert.equal(await live(2, t + 1000), 1);                                     // (kept: 1, not 2)
  assert.equal(count.queries, q + 1);                                           // (the write only)
  assert.equal(await live(3, t + 31000), 3);
});

test('through the Worker', async () => {
  forgetCount();
  const { env } = fakeD1();
  const r = await worker.fetch(post({ id: id(9) }), env, { waitUntil() {} });
  assert.equal(r.status, 200);
  assert.equal((await r.json()).live, 1);
});

test('the cron keeps how many are online every 5 minutes; the admin reads a range, each point its highest', async () => {
  forgetCount();
  const { env, db } = fakeD1();
  const t = Date.UTC(2026, 11, 30, 18, 0), app = db.prepare('INSERT OR REPLACE INTO app_presence (id, seen) VALUES (?, ?)');
  assert.deepEqual(await adminOnline(env, '7', t), { days: 7, stepMs: 1800000, points: [], since: null, now: 0, steam: null, peak: null });
  for (let i = 1; i <= 3; i++) app.run(id(i), t - 60000);
  app.run(id(4), t - WINDOW_MS - 1);                                            // (closed a while ago)
  db.prepare("INSERT INTO live (steam_id, date, slot, x, z, progress, total_ms, resets, state, updated) VALUES ('a', 'd', 1, 0, 0, 0, 0, 0, 'live', ?)").run(t - 1000);
  db.prepare("INSERT INTO tt_live (steam_id, week, slot, state, updated) VALUES ('a', 'w', 1, 'live', ?), ('b', 'w', 1, 'live', ?), ('c', 'w', 1, 'finished', ?)").run(t, t, t);
  db.prepare("INSERT INTO event_live (event_id, steam_id, stage_no, state, updated) VALUES (1, 'e', 0, 'live', ?), (1, 'f', 0, 'live', ?)").run(t, t - 90000);
  await countOnline(env, t + 7000).run();
  await countOnline(env, t + 9000).run();                                       // (run twice: one row)
  assert.deepEqual({ ...db.prepare('SELECT * FROM online_counts').get() }, { at: t, apps: 3, driving: 3 });   // (a, b and e: a once)
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM online_counts').get().n, 1);
  const row = db.prepare('INSERT INTO online_counts (at, apps, driving) VALUES (?, ?, ?)');
  row.run(t + 300000, 9, 1); row.run(t - 86400000 * 3, 5, 5); row.run(t - 86400000 * 20, 50, 7);
  const now = t + 600000, week = await adminOnline(env, '7', now);
  assert.deepEqual(week.points, [[t - 86400000 * 3, 5, 5, null, null], [t, 9, 3, null, null]]);
  assert.deepEqual(week.peak, { apps: [50, t - 86400000 * 20, 0], driving: [7, t - 86400000 * 20, 0] });     // (of all time, in every range)
  assert.deepEqual((await adminOnline(env, '1', now)).points, [[t, 3, 3, null, null], [t + 300000, 9, 1, null, null]]);
  assert.equal((await adminOnline(env, '30', now)).peak.apps[0], 50);
  assert.equal((await adminOnline(env, 'x; DROP', now)).days, 7);
});

test('the admin page: its script reads, the Online tab is there; the counts are the admin\'s alone', async () => {
  const html = await (await adminPage({})).text?.() ?? adminPage({});
  const js = String(html).match(/<script>([\s\S]*?)<\/script>/)[1];
  assert.doesNotThrow(() => new Function(js));
  assert.match(js, /\['online','Online'\]/);
  const { env } = fakeD1();
  const r = await worker.fetch(new Request('https://acrdaily.com/api/admin/online?days=7'), { ...env, ADMIN_KEY: 'k'.repeat(30) }, { waitUntil() {} });
  assert.equal(r.status, 403);
});

test('COMMUNITY\'s Stats: the page in the header above Donate, its numbers for everyone, kept a minute', async () => {
  forgetCount();
  const { env, db } = fakeD1(), get = (p) => worker.fetch(new Request('https://acrdaily.com' + p), env, { waitUntil() {} });
  const now = Date.now(), at = Math.floor(now / 300000) * 300000;
  db.prepare('INSERT INTO online_counts (at, apps, driving) VALUES (?, 12, 4)').run(at);
  const page = await (await get('/stats')).text();
  assert.ok(page.indexOf('data-k="stats"') > 0 && page.indexOf('data-k="stats"') < page.indexOf('data-k="donate"'));
  assert.match(page, /onlineView/);
  assert.doesNotMatch(page, /on stage/i);                                       // ("a bit useless": players online is enough)
  for (const [, js] of page.matchAll(/<script>([\s\S]*?)<\/script>/g)) assert.doesNotThrow(() => new Function(js));
  const r = await get('/api/online?days=1');
  assert.equal(r.status, 200);
  const j = await r.json();
  assert.deepEqual([j.points, j.peak.apps], [[[at, 12, 4, null, null]], [12, at, 0]]);
  db.prepare('UPDATE online_counts SET apps = 99').run();
  assert.equal((await (await get('/api/online?days=1')).json()).peak.apps[0], 12);     // (the copy)
  assert.equal((await (await get('/api/online?days=zzz')).json()).days, 7);
});

test('ACR Daily in numbers: players, countries, stages finished; nobody counted twice, no names', async () => {
  const { env, db } = fakeD1(), now = Date.UTC(2026, 11, 30, 18), day = 86400000;
  assert.deepEqual(await playerStats(env, now), { players: 0, newWeek: 0, drivers: 0, driversWeek: 0, stages: 0, hours: 0, teams: 0, flags: 0, countries: [], growth: [] });
  const pl = db.prepare('INSERT INTO players (steam_id, name, created, banned, country) VALUES (?, ?, ?, ?, ?)');
  pl.run('a', 'Ann', now - 20 * day, 0, 'pl'); pl.run('b', 'Bob', now - 20 * day, 0, 'gb-eng'); pl.run('c', 'Cy', now - day, 0, 'gb'); pl.run('d', 'Di', now - day, 0, null);
  pl.run('x', 'Banned', now - day, 1, 'fr');
  const run = db.prepare("INSERT INTO runs (date, slot, steam_id, track, car, status, clock_ms, total_ms, created) VALUES (?, 1, ?, 't', 'c', ?, 1800000, 1800000, ?)");
  run.run('2026-12-10', 'a', 'finished', now - 20 * day); run.run('2026-12-11', 'a', 'dnf', now - day); run.run('2026-12-11', 'b', 'finished', now - 19 * day);
  const st = db.prepare('INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, started, created, retired) VALUES (1, ?, ?, ?, 0, ?, ?, ?)');
  st.run('a', 0, 3600000, now - 2 * day, now - 2 * day, null); st.run('c', 0, 0, now - day, now - day, 'dnf');
  const s = await playerStats(env, now);
  assert.deepEqual({ ...s, growth: s.growth.map((g) => g[1]) }, { players: 4, newWeek: 2, drivers: 2, driversWeek: 1, stages: 3, hours: 2, teams: 0,
    flags: 3, countries: [['gb', 2], ['pl', 1]], growth: [...Array(19).fill(2), 4, 4] });
  assert.equal(s.growth[0][0] % day, day / 2);
  const r = await worker.fetch(new Request('https://acrdaily.com/api/numbers'), env, { waitUntil() {} });
  assert.equal(r.status, 200);
  assert.doesNotMatch(await r.text(), /Ann|Bob|"a"/);
});

test('the hours before the counts began: shown too, said to be worked out, and never in place of a real count', async () => {
  forgetCount();
  const { env, db } = fakeD1(), H = 3600000, t = Date.UTC(2026, 11, 30, 18);
  const old = db.prepare('INSERT INTO online_history (at, apps, driving) VALUES (?, ?, ?)');
  old.run(t - 60 * 24 * H, null, 7); old.run(t - 2 * H, 300, 20); old.run(t, 999, 99);     // (the last: a real count is there)
  assert.deepEqual((await adminOnline(env, '0', t)).peak, { apps: [999, t, 1], driving: [99, t, 1] });     // (no count yet: the history alone)
  db.prepare('INSERT INTO online_counts (at, apps, driving) VALUES (?, 280, 21)').run(t);
  const all = await adminOnline(env, '0', t + 1000);
  assert.equal(all.since, t);
  assert.deepEqual(all.points.map((p) => p.slice(1, 3)), [[null, 7], [300, 21]]);
  assert.deepEqual(all.peak, { apps: [300, t - 2 * H, 1], driving: [21, t, 0] });
  assert.deepEqual((await adminOnline(env, '1', t + 1000)).points.map((p) => p.slice(0, 3)), [[t - 2 * H, 300, 20], [t, 280, 21]]);
  assert.equal((await (await worker.fetch(new Request('https://acrdaily.com/api/online?days=0'), env, { waitUntil() {} })).json()).days, 0);
});

test('online now and the peak are the same in every range, and never an old copy\'s', async () => {
  const { env, db } = fakeD1(), now = Date.now(), app = db.prepare('INSERT OR REPLACE INTO app_presence (id, seen) VALUES (?, ?)');
  const ask = async (d) => { forgetCount(); return (await worker.fetch(new Request(`https://acrdaily.com/api/online?days=${d}`), env, { waitUntil() {} })).json(); };
  db.prepare('INSERT INTO online_counts (at, apps, driving) VALUES (?, 5, 1), (?, 2, 1)').run(now - 20 * 86400000, now - 600000);
  app.run(id(1), now); app.run(id(2), now);
  const first = await ask('0');
  assert.deepEqual([first.now, first.peak.apps], [2, [5, now - 20 * 86400000, 0]]);
  app.run(id(3), now);                                    // (one more since ALL TIME's copy was made)
  for (const d of ['1', '7', '30', '0']) { const j = await ask(d); assert.deepEqual([d, j.now, j.peak.apps[0]], [d, 3, 5]); }
  for (let i = 4; i <= 8; i++) app.run(id(i), now);        // (more than ever)
  const j = await ask('0');
  assert.deepEqual([j.now, j.peak.apps[0]], [8, 8]);
});

test('the share of the players on Steam: Steam\'s count kept beside ours, nothing kept when Steam is away', async () => {
  forgetCount();
  const { env, db } = fakeD1(), t = Date.UTC(2026, 11, 31, 18), m5 = 300000, says = (x, ok = true) => async () => ({ ok, json: async () => ({ response: x }) });
  assert.equal(await countSteam(env, t + 9000, says({ player_count: 2000, result: 1 })), 2000);
  const asked = [];
  for (const k of [2, 3]) await countSteam(env, t + k * m5, async (u) => { asked.push(u); return { ok: false }; });
  assert.notEqual(asked[0], asked[1]);                                         // (never the kept copy of the last one)
  assert.match(asked[0], /appid=3917090&at=\d+$/);
  assert.equal(await countSteam(env, t + 20000, says({ player_count: 1, result: 1 })), null);           // (Steam down for its Tuesday)
  assert.equal(await countSteam(env, t + m5, says({ result: 42 })), null);
  assert.equal(await countSteam(env, t + m5, says({}, false)), null);
  await assert.rejects(countSteam(env, t + m5, async () => { throw new Error('timeout'); }));
  assert.deepEqual(db.prepare('SELECT * FROM steam_counts').all().map((r) => ({ ...r })), [{ at: t, players: 2000 }]);
  const row = db.prepare('INSERT INTO online_counts (at, apps, driving) VALUES (?, ?, 0)');
  row.run(t, 200); row.run(t + m5, 900);                                       // (no Steam count beside the second: not in the share)
  const j = await adminOnline(env, '7', t + m5 + 1000);
  assert.deepEqual(j.points, [[t, 900, 0, 10, 2000]]);
  assert.equal(j.steam, 2000);
  assert.equal((await adminOnline(env, '7', t + 3600000)).steam, null);         // (an hour old: no share now)
});
