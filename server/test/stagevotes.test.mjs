// Stage scores and ACR Remixer's ranking (src/stagevotes.js) on a real SQLite (schema.sql) through the D1 stand-in:
// a score only after driving the stage; one per driver per stage, the latest kept; a remixed stage's scores shared by
// REMIX's day and an event with the same numbers; the ranking pulled towards everyone's average; a score changed on
// /remixer only when given before; the page itself.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { stageVotesApi, voteTarget, keyRemix, thin, VOTE } from '../src/stagevotes.js';
import { remixerPage } from '../src/remixerpage.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000;
const DAY = '2026-12-03', T0 = Date.parse(DAY + 'T00:00:00Z'), NOW = T0 + 20 * H;
const REMIX_TRACK = 'Sweden Vargasen · remix 418302 · 4.5 km';

function world() {
  const f = fakeD1({});
  const { db } = f;
  for (let i = 1; i <= 8; i++) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'Driver ' + i);
  // a daily on a game stage; REMIX's day; an event with the same remixed stage and a game stage
  db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES ('Wales Afon Bidno - Severn', '[]', 9000, 0, 'WalesS1AfonBidnoFullForward')").run();
  db.prepare("INSERT INTO schedule (date, slot, track, car) VALUES (?, 1, 'Wales Afon Bidno - Severn', 'x')").run(DAY);
  const route = JSON.stringify(Array.from({ length: 600 }, (_, i) => [i * 8, Math.sin(i / 30) * 200]));
  db.prepare(`INSERT INTO hc_days (date, level, seed, length, car, remixer, created, route, route_m) VALUES (?, 'SwedenS1Vargasen', 418302, 4500, 'x', '0.4.3', 0, ?, 4790)`)
    .run(DAY, route);
  db.prepare(`INSERT INTO hc_days (date, level, seed, length, car, remixer, created) VALUES ('2026-12-02', 'GreeceS4Loutraki', 222222, 4000, 'x', '0.4.3', 0)`).run();
  db.prepare("INSERT INTO routes (track, points, length, updated, stage_id, remix) VALUES (?, '[]', 4500, 0, 'SG418302L4500VargasenFullForward', ?)")
    .run(REMIX_TRACK, JSON.stringify({ level: 'SwedenS1Vargasen', seed: 418302, length: 4500, version: '0.4.3' }));
  db.prepare("INSERT INTO leagues (id, name, owner, code, created, kind) VALUES ('ev000001', 'Mixed', ?, 'CODE3456', 0, 'event')").run(sid(1));
  const ev = db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created)
      VALUES ('ev000001', 'Mixed', 'Wales, Sweden', 'x', '{}', ?, ?, ?, 0)`)
    .run(JSON.stringify([{ track: 'Wales Afon Bidno - Severn', day: 1 }, { track: REMIX_TRACK, day: 1 }]), T0, T0 + 48 * H).lastInsertRowid;
  const json = (data, status = 200) => ({ status, data });
  const err = (msg, status = 400) => ({ status, data: { error: msg } });
  const me = (i) => db.prepare('SELECT * FROM players WHERE steam_id = ?').get(sid(i));
  const call = (method, path, { who = null, body, now = NOW, same = true } = {}) => {
    const req = new Request('https://acrdaily.test' + path, { method, ...(body !== undefined ? { body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } } : {}) });
    return stageVotesApi(req, f.env, path, who ? me(who) : null, same, now, { json, err });
  };
  const drove = {
    daily: (i) => db.prepare("INSERT INTO runs (date, slot, steam_id, track, car, status, created) VALUES (?, 1, ?, 'Wales Afon Bidno - Severn', 'x', 'finished', ?)").run(DAY, sid(i), NOW - H),
    hc: (i, state = 'finished', date = DAY) => db.prepare('INSERT INTO hc_runs (date, steam_id, state, started, created) VALUES (?, ?, ?, ?, ?)').run(date, sid(i), state, NOW - H, NOW - H),
    event: (i, no) => db.prepare('INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created) VALUES (?, ?, ?, 300000, 0, ?)').run(ev, sid(i), no, NOW - H),
  };
  return { ...f, call, drove, ev };
}

test('what a score is on: a comment\'s run, or REMIX\'s day; a remixed stage by its three numbers', () => {
  assert.deepEqual(voteTarget('hc:2026-12-03'), { kind: 'hc', date: '2026-12-03', target: 'hc:2026-12-03' });
  assert.equal(voteTarget('hc:2026-13-03'), null);
  assert.equal(voteTarget('2026-12-03/1').kind, 'daily');
  assert.equal(voteTarget('event:12/0').kind, 'event');
  assert.equal(voteTarget('nope'), null);
  assert.deepEqual(keyRemix('remix:SwedenS1Vargasen:418302:4500'), { level: 'SwedenS1Vargasen', seed: 418302, length: 4500 });
  assert.equal(keyRemix('remix:SwedenS1Vargasen:42:4500'), null);
  const t = thin(Array.from({ length: 1000 }, (_, i) => [i, 0]), 10);
  assert.equal(t.length, 10);
  assert.deepEqual([t[0], t[9]], [[0, 0], [999, 0]], 'the ends kept');
});

test('a score after driving it, 1 to 10, one per driver per stage; REMIX and an event share a remixed stage\'s', async () => {
  const w = world();
  assert.equal((await w.call('POST', '/api/stages/vote', { body: { on: `${DAY}/1`, score: 8 } })).status, 401, 'signed in');
  assert.equal((await w.call('POST', '/api/stages/vote', { who: 1, body: { on: `${DAY}/1`, score: 8 }, same: false })).status, 403);
  assert.equal((await w.call('POST', '/api/stages/vote', { who: 1, body: { on: `${DAY}/1`, score: 8 } })).status, 409, 'not driven');
  w.drove.daily(1);
  for (const bad of [0, 11, 7.5, 'x', null]) {
    assert.equal((await w.call('POST', '/api/stages/vote', { who: 1, body: { on: `${DAY}/1`, score: bad } })).status, 400, String(bad));
  }
  // a game stage (a daily): never scored, driven or not (the user, 4 Dec 2026: "only remixer")
  const r = await w.call('POST', '/api/stages/vote', { who: 1, body: { on: `${DAY}/1`, score: 8 } });
  assert.deepEqual([r.status, r.data.error], [409, 'only remixed stages are scored']);
  assert.equal((await w.call('POST', '/api/stages/vote', { who: 1, body: { stage: 'WalesS1AfonBidnoFullForward', score: 8 } })).status, 409);
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM stage_votes').get().n, 0);
  // REMIX: a go that ended (a DNF too); an event's remixed stage with the same numbers: the same stage
  assert.equal((await w.call('POST', '/api/stages/vote', { who: 2, body: { on: `hc:${DAY}`, score: 9 } })).status, 409);
  w.drove.hc(2, 'dnf');
  await w.call('POST', '/api/stages/vote', { who: 2, body: { on: `hc:${DAY}`, score: 6 } });
  const h = await w.call('POST', '/api/stages/vote', { who: 2, body: { on: `hc:${DAY}`, score: 9 } });
  assert.equal(h.data.stage, 'remix:SwedenS1Vargasen:418302:4500');
  assert.equal(h.data.track, REMIX_TRACK);
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM stage_votes').get().n, 1, 'the latest kept');
  w.drove.event(3, 1);
  const e = await w.call('POST', '/api/stages/vote', { who: 3, body: { on: `event:${w.ev}/1`, score: 7 } });
  assert.equal(e.status, 200, JSON.stringify(e.data));
  assert.deepEqual([e.data.stage, e.data.n, e.data.avg], ['remix:SwedenS1Vargasen:418302:4500', 2, 8]);
  assert.equal((await w.call('POST', '/api/stages/vote', { who: 3, body: { on: `event:${w.ev}/0`, score: 7 } })).status, 409, 'SS1 not driven');
  // a score changed on /remixer: only one given before
  assert.equal((await w.call('POST', '/api/stages/vote', { who: 4, body: { stage: 'remix:SwedenS1Vargasen:418302:4500', score: 10 } })).status, 409);
  const c = await w.call('POST', '/api/stages/vote', { who: 3, body: { stage: 'remix:SwedenS1Vargasen:418302:4500', score: 10 } });
  assert.deepEqual([c.status, c.data.avg], [200, 9.5]);
});

test('the ranking: remixed stages best first (3 scores at least), their maps; NEW; game stages; nothing before its drivers are done', async () => {
  const w = world();
  for (const i of [1, 2, 5]) w.drove.hc(i);
  w.drove.daily(3); w.drove.hc(4, 'finished', '2026-12-02'); w.drove.event(6, 1);
  for (const [i, s] of [[1, 9], [2, 7], [5, 8]]) await w.call('POST', '/api/stages/vote', { who: i, body: { on: `hc:${DAY}`, score: s } });
  await w.call('POST', '/api/stages/vote', { who: 3, body: { on: `${DAY}/1`, score: 10 } });
  await w.call('POST', '/api/stages/vote', { who: 6, body: { on: `event:${w.ev}/1`, score: 2 } });
  // today: REMIX's stage nowhere (its numbers kept until a go), the event's score not shown until it closes
  let d = (await w.call('GET', '/api/remixer')).data;
  assert.deepEqual([d.top.length, d.fresh.length], [0, 1]);
  assert.equal(d.fresh[0].stage, 'remix:GreeceS4Loutraki:222222:4000', 'a past day: driven, no score yet');
  assert.deepEqual(d.games, [], 'the game\'s stages: never listed');
  // the next day: REMIX's 3 scores shown, the event (open 2 days) not yet
  d = (await w.call('GET', '/api/remixer', { now: T0 + 30 * H })).data;
  assert.equal(d.top.length, 1);
  const x = d.top[0];
  assert.deepEqual([x.level, x.seed, x.length, x.name, x.rally, x.n, x.avg], ['SwedenS1Vargasen', 418302, 4500, 'Vargasen', 'Sweden', 3, 8]);
  const m = (9 + 7 + 8 + 2) / 4;                       // (the daily's 10 refused)
  assert.equal(x.score, Math.round(((24 + VOTE.prior * m) / (3 + VOTE.prior)) * 100) / 100);
  assert.equal(x.route.length, VOTE.routePts, 'its map from REMIX\'s day, thinned');
  assert.equal(d.mine, null, 'signed out');
  assert.ok(d.levels.some((l) => l.level === 'AlsaceS2Munster'));
  d = (await w.call('GET', '/api/remixer', { now: T0 + 50 * H })).data;
  assert.equal(d.top[0].n, 4, 'the event over: its score counts');
  // mine, and one I drove and haven't scored: scored here
  const four = (await w.call('GET', '/api/remixer', { who: 4, now: T0 + 30 * H })).data;
  assert.deepEqual([four.fresh[0].drove, four.fresh[0].on], [true, 'hc:2026-12-02']);
  const one = (await w.call('GET', '/api/remixer', { who: 1, now: T0 + 30 * H })).data;
  assert.equal(one.mine['remix:SwedenS1Vargasen:418302:4500'], 9);
  // fewer than 3 scores: in NEW, with its score
  w.db.prepare('UPDATE players SET banned = 1 WHERE steam_id = ?').run(sid(2));
  d = (await w.call('GET', '/api/remixer', { now: T0 + 30 * H })).data;
  assert.equal(d.top.length, 0, 'a banned driver\'s score doesn\'t count');
  assert.deepEqual([d.fresh[0].stage, d.fresh[0].n, d.fresh[0].avg], ['remix:SwedenS1Vargasen:418302:4500', 2, 8.5]);
});

test('/remixer: the banner, its credit, the lists; DRIVE IT makes a rally of the stage', () => {
  const html = remixerPage({});
  assert.match(html, /ACR-<span>REMIXER<\/span>/);
  assert.match(html, /github\.com\/vale981\/acr-remixer/);
  assert.match(html, /\/rallies\/new\?remix=/);
  assert.match(html, /\/api\/remixer/);
});
