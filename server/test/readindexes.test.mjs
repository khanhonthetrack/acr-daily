// The queries that read the most rows use their index (migration 0119, 28 Dec 2026): a scan of the whole ledger on every look at the
// live rally list cost more than everything else together.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { liveApi } from '../src/liverallies.js';
import { worldPlaces } from '../src/rating.js';
import { fakeD1, sid } from './faked1.mjs';

test('the prize check and a driver\'s licence runs go by an index, and the migration may run twice', () => {
  const { db } = fakeD1();
  const sql = readFileSync(new URL('../migrations/0119_read_indexes.sql', import.meta.url), 'utf8');
  db.exec(sql);
  db.exec(sql);
  const plan = (q) => db.prepare(`EXPLAIN QUERY PLAN ${q}`).all('x').map((r) => r.detail).join('; ');
  const src = readFileSync(new URL('../src/liverallies.js', import.meta.url), 'utf8');
  const q = "SELECT 1 AS x FROM credit_ledger WHERE kind = 'special-prize' AND ref = ? LIMIT 1";
  assert.ok(src.includes(q), 'the query as payPrize asks it');
  assert.match(plan(q), /credit_ledger_special/);
  assert.match(plan('SELECT test, total_ms, runs FROM lc_runs WHERE steam_id = ?'), /lc_runs_driver/);
});

test('the sign-up list\'s world ranking places: the same as counted in SQL for each driver, from one list read once every five minutes', async () => {
  const { env, db, count } = fakeD1({ LIVE_FROM: '2026-11-18', LIVE_PUBLIC: '1' });
  let s = 7;
  const rand = () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };
  const starts = Date.UTC(2026, 10, 18, 8), now = starts - 10 * 60000;
  for (let i = 1; i <= 300; i++) {
    // (ties, a fraction in some, some banned, some never rated)
    db.prepare('INSERT INTO players (steam_id, name, created, banned) VALUES (?, ?, 0, ?)').run(sid(i), `D${i}`, rand() < 0.1 ? 1 : 0);
    if (rand() < 0.8) db.prepare('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, ?, 1, 0, 0)').run(sid(i), 1400 + Math.floor(rand() * 60) + (rand() < 0.3 ? rand() : 0));
    if (rand() < 0.3) db.prepare("INSERT INTO live_signups (series, starts, steam_id, car, at) VALUES ('rally2', ?, ?, 'x', ?)").run(starts, sid(i), i);
  }
  const old = db.prepare(`SELECT u.steam_id AS id, CASE WHEN r.rating IS NULL THEN NULL ELSE (SELECT COUNT(*) FROM ratings r2 JOIN players p2
      ON p2.steam_id = r2.steam_id WHERE p2.banned = 0 AND r2.rating > r.rating) + 1 END AS rank FROM live_signups u
      LEFT JOIN ratings r ON r.steam_id = u.steam_id ORDER BY r.rating IS NULL, r.rating DESC, u.at, u.steam_id`).all().map((r) => [r.id, r.rank]);
  const look = async () => {
    const url = new URL(`https://acrdaily.com/api/liverallies/rally2/${starts}`), was = count.queries;
    const res = await liveApi(new Request(url, { headers: { 'User-Agent': 'ACR-Daily/0.2.34 public' } }), env, url.pathname, null, now, rand);
    const b = await res.json();
    assert.ok(b.entrants, JSON.stringify(b));
    return { list: b.entrants.map((e) => [e.steamId, e.rank]), queries: count.queries - was };
  };
  const first = await look(), again = await look();
  assert.ok(old.length > 60 && old.some(([, r]) => r === null) && new Set(old.map(([, r]) => r)).size < old.length - 5, 'ties and unrated ones among them');
  assert.deepEqual(first.list, old);
  assert.deepEqual(again.list, old);
  assert.equal(first.queries - again.queries, 2, 'the list built and kept once');
  // the edges: above everyone, below everyone, nobody rated
  const place = await worldPlaces(env);
  const n = db.prepare('SELECT COUNT(*) AS n FROM ratings r JOIN players p ON p.steam_id = r.steam_id WHERE p.banned = 0').get().n;
  assert.deepEqual([place(9999), place(0), place(null), place(undefined)], [1, n + 1, null, null]);
  assert.equal((await worldPlaces(fakeD1().env))(1500), 1);
});
