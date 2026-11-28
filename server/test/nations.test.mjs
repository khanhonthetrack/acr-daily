// A nations cup (src/nations.js, src/cups.js spec.nations) on a real SQLite (schema.sql, node:sqlite): drivers join for
// their flag's country (none: refused), the country is kept when they change flag, a country short of drivers is out
// with its fees back, countries meet by their drivers' average time (a no-show: the slowest + 60 s), the pot by the
// countries' places, each country's share equally among its drivers.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { cupsApi, cupsTick, roundCars } from '../src/cups.js';
import { LIMITS } from '../src/leagues.js';
import { decideNations, nationPayouts, nationResult, splitNations } from '../src/nations.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000;
const SPEC = { rally: 'Wales', car: 'Mini Cooper S 1275', car_class: null, rules: {}, nations: { min: 2, plusS: 60 },
  hide: { weather: true, times: true, stages: true },
  stages: [{ track: 'wal_1', day: 1, service: false, weather: 'Clear', time: '12:00' }] };
const json = (d, s = 200) => new Response(JSON.stringify(d), { status: s });
const err = (m, s = 400) => json({ error: m }, s);
async function call(env, me, path, body, now) {
  const req = new Request('https://acrdaily.test' + path, body ? { method: 'POST', body: JSON.stringify(body) } : {});
  const r = await cupsApi(req, env, path, me, true, now, { json, err });
  return { status: r.status, body: await r.json() };
}

test('a nations average: every driver counts, a no-show is the slowest finisher + 60 s', () => {
  const driversOf = new Map([['pl', ['a', 'b', 'c']], ['de', ['d', 'e']]]);
  const rows = [
    { steamId: 'a', status: 'finished', totalMs: 100000, done: 1 }, { steamId: 'b', status: 'finished', totalMs: 110000, done: 1 },
    { steamId: 'd', status: 'finished', totalMs: 104000, done: 1 }, { steamId: 'e', status: 'dnf', totalMs: null, done: 0 },
  ];
  // pl: 100 + 110 + (no-show c: slowest 110 + 60 = 170) = 380 / 3 = 126.667; de: 104 + (e: 170) = 274 / 2 = 137
  const res = nationResult(rows, 'pl', 'de', driversOf);
  assert.deepEqual(res.map((t) => [t.id, t.score]), [['pl', 126667], ['de', 137000]]);
  assert.deepEqual(decideNations(rows, 'pl', 'de', driversOf, () => 1), { winner: 'pl', note: 'on average by 10.333 s' });
  // nobody finished: the higher seed
  assert.equal(decideNations([], 'pl', 'de', driversOf, (n) => (n === 'de' ? 1 : 2)).winner, 'de');
});

test('who plays, and a share split in a country', () => {
  const en = [{ steam_id: 'a', nation: 'pl' }, { steam_id: 'b', nation: 'pl' }, { steam_id: 'c', nation: 'fr' }];
  const { teams, out } = splitNations(en, 2);
  assert.deepEqual([...teams.keys()], ['pl']);
  assert.deepEqual(out.map((e) => e.steam_id), ['c']);
  assert.deepEqual([...nationPayouts(new Map([['pl', 101]]), teams)], [['a', 51], ['b', 50]]);
  // a new car each round: the ones not raced first, never the last again
  const cars = ['A', 'B', 'C'];
  assert.ok(!['A', 'B'].includes(roundCars(cars, ['A', 'B'])[0]));
  assert.notEqual(roundCars(cars, ['A', 'B', 'C'])[0], 'C');
});

test('a nations cup from sign-ups to the final', async () => {
  const { env, db } = fakeD1({ CREDITS_FROM: '2026-01-01' });
  const now0 = Date.UTC(2026, 11, 6, 19, 0);
  // Poland 3, Germany 2, Italy 2, United Kingdom 2, France 1 (short: out, refunded), one driver without a flag
  const who = [['pl', 3], ['de', 2], ['it', 2], ['gb', 2], ['fr', 1]].flatMap(([c, n]) => Array.from({ length: n }, () => c));
  const ids = who.map((_, i) => sid(i));
  who.forEach((c, i) => db.prepare('INSERT INTO players (steam_id, name, country, created) VALUES (?, ?, ?, 0)').run(ids[i], `${c.toUpperCase()} ${i}`, c));
  const noFlag = sid(99);
  db.prepare("INSERT INTO players (steam_id, name, created) VALUES (?, 'Nobody', 0)").run(noFlag);
  for (const s of [...ids, noFlag]) db.prepare('INSERT INTO credits (steam_id, balance, streak) VALUES (?, 500, 0)').run(s);
  db.prepare(`INSERT INTO leagues (id, name, owner, code, created, kind) VALUES ('nations1', 'Nations Cup', 'acr-daily', 'CODE2345', 0, 'cup')`).run();
  db.prepare(`INSERT INTO cups (id, name, owner, size, fee, split, spec, starts, round_hours, status, created, official)
    VALUES ('nations1', 'Nations Cup 2026', 'acr-daily', 64, 50, '[50,30,10,10]', ?, ?, 168, 'open', 0, 1)`).run(JSON.stringify(SPEC), now0);
  const me = (i) => db.prepare('SELECT * FROM players WHERE steam_id = ?').get(i);

  assert.match((await call(env, me(noFlag), '/api/cups/nations1/join', {}, now0 - H)).body.error, /flag/);
  for (const s of ids) assert.equal((await call(env, me(s), '/api/cups/nations1/join', {}, now0 - H)).status, 200);
  // a driver changes their flag after joining: still Poland's
  db.prepare("UPDATE players SET country = 'es' WHERE steam_id = ?").run(ids[0]);
  const page0 = (await call(env, me(ids[0]), '/api/cups/nations1', null, now0 - H)).body;
  assert.equal(page0.me.nation, 'pl');
  assert.equal(page0.countries.length, 5);
  assert.equal(db.prepare('SELECT balance FROM credits WHERE steam_id = ?').get(ids[0]).balance, 450);

  // the start: 4 countries (semi-finals), France out with its fee back
  assert.deepEqual(await cupsTick(env, now0), [{ cup: 'nations1', did: 'started' }]);
  const fr = ids[who.indexOf('fr')];
  assert.equal(db.prepare('SELECT balance FROM credits WHERE steam_id = ?').get(fr).balance, 500);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM cup_entries WHERE cup_id = ?').get('nations1').n, 9);
  const r1 = db.prepare("SELECT * FROM cup_matches WHERE cup_id = 'nations1' AND round = 1 ORDER BY slot").all();
  assert.equal(r1.length, 2);
  assert.ok(r1.every((m) => m.a && m.b && m.event_id));
  const evs = r1.map((m) => db.prepare('SELECT * FROM league_events WHERE id = ?').get(m.event_id));
  const drv = (n) => ids.filter((_, i) => who[i] === n);
  for (const [k, m] of r1.entries()) {
    assert.deepEqual(JSON.parse(evs[k].only_ids).sort(), [...drv(m.a), ...drv(m.b)].sort(), 'every driver of both countries drives it');
    assert.match(evs[k].name, /^Semi-final: .+ vs .+$/);
  }
  assert.ok(db.prepare("SELECT COUNT(*) AS n FROM messages WHERE body LIKE '%every driver of your country counts%'").get().n === 9);

  // the app's match card: against the other country
  // round 1: in each match the lower seed's drivers are all faster: it goes through
  const finish = (ev, s, ms) => {
    db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated) VALUES (?, ?, 'Mini Cooper S 1275', 'finished', 1, ?, 0, 0)`).run(ev, s, ms);
    db.prepare('INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created) VALUES (?, ?, 0, ?, 0, 0)').run(ev, s, ms);
  };
  for (const [k, m] of r1.entries()) {
    drv(m.a).forEach((s, i) => finish(evs[k].id, s, 200000 + i * 1000));
    drv(m.b).forEach((s, i) => finish(evs[k].id, s, 190000 + i * 1000));
  }
  // while it runs the times are hidden: each side's average too
  const mid = (await call(env, me(ids[3]), '/api/cups/nations1', null, now0 + H)).body;
  assert.ok(mid.matches.every((m) => m.a.totalMs === null && m.b.totalMs === null));
  assert.equal(mid.matches[0].a.drivers.length + mid.matches[0].b.drivers.length, JSON.parse(evs[0].only_ids).length);
  assert.deepEqual(await cupsTick(env, evs[0].closes + LIMITS.graceMs), [{ cup: 'nations1', did: 'round 2' }]);
  const won = db.prepare("SELECT winner, b, note FROM cup_matches WHERE cup_id = 'nations1' AND round = 1 ORDER BY slot").all();
  assert.ok(won.every((m) => m.winner === m.b && /^on average by/.test(m.note)), JSON.stringify(won));

  // the final: one finisher on one side, nobody on the other: that side wins
  const f = db.prepare("SELECT * FROM cup_matches WHERE cup_id = 'nations1' AND round = 2").get();
  finish(f.event_id, drv(f.b)[0], 250000);
  const fe = db.prepare('SELECT closes FROM league_events WHERE id = ?').get(f.event_id);
  assert.deepEqual(await cupsTick(env, fe.closes + LIMITS.graceMs), [{ cup: 'nations1', did: 'finished', winner: f.b }]);
  // the pot: 9 x 50 = 450: the winner 225 (50 %), the runner-up 135, each losing semi-finalist 45, split in each country
  const bal = (s) => db.prepare('SELECT balance FROM credits WHERE steam_id = ?').get(s).balance;
  const share = (n, amt) => drv(n).map(bal).reduce((a, x) => a + x - 450, 0) === amt;
  assert.ok(share(f.b, 225) && share(f.a, 135), 'winner and runner-up');
  const semis = won.map((m) => (m.winner === m.b ? r1.find((x) => x.b === m.b).a : null));
  assert.ok(semis.every((n) => share(n, 45)), 'the losing semi-finalists');
  assert.deepEqual(db.prepare("SELECT DISTINCT place FROM cup_entries WHERE cup_id = 'nations1' AND nation = ?").all(f.b).map((r) => r.place), [1]);
});
