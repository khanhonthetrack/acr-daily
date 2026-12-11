// Webhooks for community websites (src/sitehooks.js, #119): a championship's owner (or a rally's maker) gives their
// site's address; once each event has closed its results, and its season's tables, are POSTed there as JSON, signed.
// Through the whole worker (the public API makes the payload), on a real SQLite through a stand-in for D1.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import worker from '../src/index.js';
import { leaguesApi } from '../src/leaguesapi.js';
import { hookUrl, siteHookTick } from '../src/sitehooks.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000;
const SITE = 'https://acrdaily.test';
const STAGES = [{ track: 'Wales Afon Biga', day: 1, service: true, weather: 'Clear', time: '09:00' }];

function seed(now) {
  const { env, db } = fakeD1();
  env.SITE_URL = SITE;
  for (const [i, n] of [[1, 'Ann'], [2, 'Bob']]) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), n);
  db.prepare(`INSERT INTO leagues (id, name, owner, public, code, created, kind) VALUES ('champ001', 'Club Rally', ?, 0, 'CHAMPAAA', 0, 'league')`).run(sid(1));
  db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES ('champ001', ?, 0, 'owner')").run(sid(1));
  db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES ('champ001', ?, 0, 'member')").run(sid(2));
  const season = db.prepare(`INSERT INTO league_seasons (league_id, name, points, power, drop_worst, created) VALUES ('champ001', 'Season 1',
    '{"table":[25,18,15],"finisher":1}', '[]', 0, 0)`).run().lastInsertRowid;
  const ev = (name, opens, closes) => db.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car, rules, stages, opens,
    closes, created) VALUES ('champ001', ?, ?, 'Wales', 'Skoda Fabia RS Rally2', '{}', ?, ?, ?, 0)`)
    .run(season, name, JSON.stringify(STAGES), opens, closes).lastInsertRowid;
  const old = ev('Round 0', now - 30 * 24 * H, now - 20 * 24 * H);
  const r1 = ev('Round 1', now - 72 * H, now + 24 * H);
  for (const [i, t] of [[1, 200000], [2, 201000]]) {
    db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated) VALUES (?, ?, 'Skoda Fabia RS Rally2', 'finished', 1, ?, 0, 0)`).run(r1, sid(i), t);
    db.prepare('INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created) VALUES (?, ?, 0, ?, 0, 0)').run(r1, sid(i), t);
  }
  return { env, db, old, r1 };
}

const api = async (env, path, me, body, fetchFn, now) => {
  const url = new URL(SITE + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.2.1 public' },
    ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await leaguesApi(req, env, url.pathname, url, me ? { steam_id: me, name: 'x' } : null, true, now, fetchFn);
  return { status: res.status, body: await res.json() };
};

function site(status = 200) {
  const got = [];
  const fetchFn = async (u, o) => { got.push({ url: u, headers: o.headers, body: o.body }); return new Response('', { status }); };
  return { got, fetchFn };
}

const call = (env) => (p) => worker.fetch(new Request(SITE + p), env, { waitUntil() {} });

test('an address is https, a name, nothing private', () => {
  assert.equal(hookUrl('https://club.example.org/acr'), 'https://club.example.org/acr');
  for (const bad of ['http://club.example.org/', 'https://127.0.0.1/x', 'https://localhost/x', 'https://router.local/x',
    'https://u:p@club.example.org/', 'https://club.example.org:8443/', 'https://[::1]/', 'ftp://x.org', '', 'https://intranet/x']) {
    assert.equal(hookUrl(bad), null, bad);
  }
});

test("the owner sets their site's address; nobody else can, nor see it; a test delivery is signed", async () => {
  const now = Date.now();
  const { env, db, old } = seed(now);
  const s = site();
  assert.equal((await api(env, '/api/leagues/champ001/sitehook', sid(2), { url: 'https://club.example.org/hook' }, s.fetchFn, now)).status, 403);
  assert.equal((await api(env, '/api/leagues/champ001/sitehook', sid(1), { url: 'http://club.example.org/hook' }, s.fetchFn, now)).status, 400);
  const r = await api(env, '/api/leagues/champ001/sitehook', sid(1), { url: 'https://club.example.org/hook' }, s.fetchFn, now);
  assert.equal(r.status, 200);
  assert.equal(r.body.siteHook.url, 'https://club.example.org/hook');
  assert.match(r.body.siteHook.key, /^[0-9a-f]{64}$/);
  assert.ok(db.prepare('SELECT hooked_results FROM league_events WHERE id = ?').get(old).hooked_results, 'what was over is not sent');
  assert.deepEqual((await api(env, '/api/leagues/champ001', sid(1), null, s.fetchFn, now)).body.siteHook, r.body.siteHook);
  assert.equal((await api(env, '/api/leagues/champ001', sid(2), null, s.fetchFn, now)).body.siteHook, undefined);
  const t = await api(env, '/api/leagues/champ001/sitehook', sid(1), { test: true }, s.fetchFn, now);
  assert.equal(t.status, 200);
  const d = s.got[0];
  assert.equal(d.headers['X-ACR-Event'], 'test');
  assert.equal(d.headers['X-ACR-Signature'], 'sha256=' + createHmac('sha256', r.body.siteHook.key).update(d.body).digest('hex'));
  // the address changed: the same key; a new one when asked
  const r2 = await api(env, '/api/leagues/champ001/sitehook', sid(1), { url: 'https://club.example.org/v2' }, s.fetchFn, now);
  assert.equal(r2.body.siteHook.key, r.body.siteHook.key);
  const r3 = await api(env, '/api/leagues/champ001/sitehook', sid(1), { url: 'https://club.example.org/v2', newKey: true }, s.fetchFn, now);
  assert.notEqual(r3.body.siteHook.key, r.body.siteHook.key);
  assert.deepEqual((await api(env, '/api/leagues/champ001/sitehook', sid(1), { remove: true }, s.fetchFn, now)).body, { siteHook: { set: false } });
  const bad = site(500);
  await api(env, '/api/leagues/champ001/sitehook', sid(1), { url: 'https://club.example.org/hook' }, bad.fetchFn, now);
  assert.equal((await api(env, '/api/leagues/champ001/sitehook', sid(1), { test: true }, bad.fetchFn, now)).status, 502);
});

test('once it has closed, its results and the season table go to the site, once; tried again when the site fails', async () => {
  const now = Date.now();
  const { env, db, r1 } = seed(now);
  const s = site();
  const key = (await api(env, '/api/leagues/champ001/sitehook', sid(1), { url: 'https://club.example.org/hook' }, s.fetchFn, now)).body.siteHook.key;
  assert.deepEqual(await siteHookTick(env, now, call(env), s.fetchFn), [], 'still open');
  db.prepare('UPDATE league_events SET closes = ? WHERE id = ?').run(now - 2 * H, r1);
  const failing = site(503);
  const first = await siteHookTick(env, now, call(env), failing.fetchFn);
  assert.deepEqual(first, [{ event: r1, status: 503, done: false }]);
  const ok = await siteHookTick(env, now + 5 * 60000, call(env), s.fetchFn);
  assert.deepEqual(ok, [{ event: r1, status: 200, done: true }]);
  const d = s.got.at(-1), p = JSON.parse(d.body);
  assert.equal(d.url, 'https://club.example.org/hook');
  assert.equal(d.headers['X-ACR-Event'], 'event.results');
  assert.equal(d.headers['X-ACR-Delivery'], `event-${r1}`);
  assert.equal(failing.got[0].headers['X-ACR-Delivery'], `event-${r1}`, 'the same id for each try');
  assert.equal(d.headers['X-ACR-Signature'], 'sha256=' + createHmac('sha256', key).update(d.body).digest('hex'));
  assert.equal(p.type, 'event.results');
  assert.equal(p.event.id, r1);
  assert.deepEqual(p.event.results.map((x) => [x.rank, x.name]), [[1, 'Ann'], [2, 'Bob']]);
  assert.equal(p.championship.id, 'champ001');
  assert.equal(p.championship.season.name, 'Season 1');
  assert.deepEqual(p.championship.season.drivers.map((x) => [x.name, x.points]), [['Ann', 25], ['Bob', 18]]);
  assert.deepEqual(await siteHookTick(env, now + 10 * 60000, call(env), s.fetchFn), [], 'once');
});

test('a site that keeps failing is given up after a day; 410 Gone forgets the address', async () => {
  const now = Date.now();
  const { env, db, r1 } = seed(now);
  const s = site(500);
  await api(env, '/api/leagues/champ001/sitehook', sid(1), { url: 'https://club.example.org/hook' }, s.fetchFn, now);
  db.prepare('UPDATE league_events SET closes = ? WHERE id = ?').run(now - 2 * H, r1);
  assert.deepEqual((await siteHookTick(env, now + 26 * H, call(env), s.fetchFn)).map((x) => x.done), [true]);
  db.prepare('UPDATE league_events SET hooked_results = NULL WHERE id = ?').run(r1);
  const gone = site(410);
  await siteHookTick(env, now, call(env), gone.fetchFn);
  assert.equal(db.prepare("SELECT site_hook FROM leagues WHERE id = 'champ001'").get().site_hook, null);
});
