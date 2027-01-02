// Rows read (D1 is paid by them): the lists everybody is shown the same are counted once for all (src/leaguesapi.js leagueLists, startersOf), who
// changes one sees it at once, and the open events and lobbies are found by an index (0136).
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2027, 0, 2, 12, 0);
const call = async ({ env, db }, path, me, body = null) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.3.3 public' }, ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await leaguesApi(req, env, url.pathname, url, me ? { ...db.prepare('SELECT * FROM players WHERE steam_id = ?').get(me) } : null, true, NOW);
  return { status: res.status, body: await res.json() };
};

test('the leagues: counted once for everybody; whoever makes or hides one sees it at once, my own always', async () => {
  const f = fakeD1(), [ANN, BEN] = [sid(1), sid(2)];
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben']]) f.db.prepare('INSERT INTO players (steam_id, name, created, organizer) VALUES (?, ?, 0, 1)').run(s, n);
  const names = async (me) => { const b = (await call(f, '/api/leagues', me)).body; return [b.public.map((l) => l.name), b.mine.map((l) => [l.name, l.members, l.role])]; };
  assert.deepEqual(await names(BEN), [[], []]);
  assert.equal((await call(f, '/api/leagues', ANN, { name: 'Ann League', public: true })).status, 200);
  assert.deepEqual(await names(ANN), [['Ann League'], [['Ann League', 1, 'owner']]]);
  // (behind the API's back: not counted again within the two minutes, but one I am in is mine at once)
  const id = f.db.prepare('SELECT id FROM leagues').get().id;
  f.db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES (?, ?, 0, 'member')").run(id, BEN);
  assert.deepEqual(await names(BEN), [['Ann League'], [['Ann League', 1, 'member']]]);
  f.db.exec('DELETE FROM cache');
  assert.deepEqual((await names(BEN))[1], [['Ann League', 2, 'member']]);
  // hidden: on nobody's list but its members', with its numbers
  f.db.exec('UPDATE leagues SET unlisted = 1; DELETE FROM cache');
  assert.deepEqual(await names(BEN), [[], [['Ann League', 2, 'member']]]);
  assert.deepEqual(await names(null), [[], []]);
});

test('0136: the open events and the lobbies under way are found by an index', () => {
  const { db } = fakeD1(), plan = (q) => db.prepare(`EXPLAIN QUERY PLAN ${q}`).all().map((r) => r.detail).join('; ');
  assert.match(plan('SELECT id FROM league_events e WHERE e.closes > 1 AND e.opens < 5 ORDER BY e.closes'), /league_events_closes/);
  assert.match(plan("UPDATE copilot_lobbies SET state = 'dnf' WHERE state = 'started' AND started < 5"), /copilot_lobbies_state/);
});
