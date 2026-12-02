// A league stage the app judged "doesn't count" (POST /api/events/:id/ignored, 0061): kept with why and what the app
// read, for answering "my drives don't count" (2 Dec 2026). Nothing in the event changes: no entry, no DNF. On a real
// SQLite (schema.sql) through a stand-in for D1.
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { LIMITS } from '../src/leagues.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 11, 2, 17, 0);
const [ANN, BEN, CAL] = [sid(1), sid(2), sid(3)];
const STAGES = [{ track: 'Wales Afon Biga', day: 1, service: true, weather: 'Clear', time: '09:00' },
  { track: 'Wales Sweet Lamb', day: 1, service: false, weather: 'Clear', time: '10:00' }];

function world({ pub = 0 } = {}) {
  const f = fakeD1();
  const { db } = f;
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben'], [CAL, 'Cal']]) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  db.prepare("INSERT INTO leagues (id, name, owner, public, code, created, kind) VALUES ('pub00001', 'Club', ?, ?, 'CODE0001', 0, 'league')").run(ANN, pub);
  db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES ('pub00001', ?, 0, 'member'), ('pub00001', ?, 0, 'member')").run(ANN, BEN);
  const id = db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created, hide)
    VALUES ('pub00001', 'Round 1', 'Wales', 'Ford Fiesta Rally2', ?, ?, ?, ?, 0, NULL)`).run(JSON.stringify({ hardcore: true, assists: 'off' }),
    JSON.stringify(STAGES), NOW - 3600000, NOW + 86400000).lastInsertRowid;
  return { ...f, id };
}

const call = async (env, path, me, body = null, ua = 'ACR-Daily/0.2.6 public') => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': ua },
    ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await leaguesApi(req, env, url.pathname, url, { steam_id: me, name: 'x' }, true, NOW);
  return { status: res.status, body: await res.json() };
};

test('kept with its reason and what the app read; no entry is made', async () => {
  const { env, db, id } = world();
  const detail = { ok: true, read: true, aids: { abs: 0, tc: 0, handbrake: 1 }, settings: { hardcore: 1, penalty: 2 } };
  const r = await call(env, `/api/events/${id}/ignored`, BEN, { no: 0, code: 'aids', reason: 'driving aids not allowed', detail });
  assert.deepEqual(r.body, { kept: true });
  const row = db.prepare('SELECT * FROM event_ignored').get();
  assert.equal(row.event_id, id);
  assert.equal(row.steam_id, BEN);
  assert.equal(row.stage_no, 0);
  assert.equal(row.code, 'aids');
  assert.equal(row.reason, 'driving aids not allowed');
  assert.deepEqual(JSON.parse(row.detail), detail);
  assert.equal(row.app_version, '0.2.6');
  assert.equal(row.created, NOW);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM league_entries').get().n, 0);
});

test('an unknown reason is refused; a stage out of range is kept without one', async () => {
  const { env, db, id } = world();
  assert.equal((await call(env, `/api/events/${id}/ignored`, BEN, { no: 0, code: 'nonsense' })).status, 400);
  assert.deepEqual((await call(env, `/api/events/${id}/ignored`, BEN, { no: 9, code: 'rally' })).body, { kept: true });
  assert.equal(db.prepare('SELECT stage_no FROM event_ignored').get().stage_no, null);
});

test('at most ignoredPerEntry per driver and event; a long detail is cut', async () => {
  const { env, db, id } = world();
  const big = { s: 'x'.repeat(LIMITS.ignoredDetail * 2) };
  for (let i = 0; i < LIMITS.ignoredPerEntry; i++) {
    assert.deepEqual((await call(env, `/api/events/${id}/ignored`, BEN, { no: 0, code: 'here', detail: big })).body, { kept: true });
  }
  assert.deepEqual((await call(env, `/api/events/${id}/ignored`, BEN, { no: 0, code: 'here' })).body, { kept: false });
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM event_ignored').get().n, LIMITS.ignoredPerEntry);
  const d = db.prepare('SELECT detail FROM event_ignored LIMIT 1').get().detail;
  assert.ok(d.length <= LIMITS.ignoredDetail);
  assert.ok(JSON.parse(d).cut);
});

test('a driver outside the league is refused, public or not (a league is joined first)', async () => {
  for (const pub of [0, 1]) {
    const w = world({ pub });
    assert.equal((await call(w.env, `/api/events/${w.id}/ignored`, CAL, { no: 0, code: 'rally' })).status, 403);
    assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM event_ignored').get().n, 0);
  }
});
