// Remixed stages are gone (src/remixstages.js; the user, 22 Dec 2026): nothing new takes one; an event made with some
// before keeps them for its results. On a real SQLite (schema.sql) through the D1 stand-in.
import test from 'node:test';
import assert from 'node:assert/strict';
import { REMIX_LEVELS, isRemixed, levelOf } from '../src/remixstages.js';
import { checkMatchSpec, leaguesApi, rallyPool, routesRows } from '../src/leaguesapi.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 11, 22, 12, 0);
const DAY = 86400000;
const BEN = sid(2);
const OLD = 'Greece Elatia · remix 418302 · 6.0 km';
const SPEC = { level: 'GreeceS3Elatia', seed: 418302, length: 6000, version: '0.4.3' };

function world() {
  const f = fakeD1();
  f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(BEN, 'Ben');
  f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES ('Wales Afon Biga', '[]', 5000, 0, 'WelesS4HafrenSouthFullReverse')").run();
  f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id, remix) VALUES (?, '[]', 6000, 0, 'SG418302L6000ElatiaFullForward', ?)")
    .run(OLD, JSON.stringify(SPEC));
  return f;
}
const call = async ({ env, db }, path, me, body = null) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.2.4 public' },
    ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await leaguesApi(req, env, url.pathname, url, me ? db.prepare('SELECT * FROM players WHERE steam_id = ?').get(me) : null, true, NOW);
  return { status: res.status, body: await res.json() };
};
const WAYS = [{ remix: { level: 'GreeceS3Elatia', seed: 418302 } }, { track: 'remix:GreeceS3Elatia:418302:6000' }, { track: OLD }];
const form = (stage) => ({ name: 'Blind Greece', rally: 'Greece', car: 'Skoda Fabia RS Rally2', opens: NOW, closes: NOW + 3 * DAY,
  stages: [{ track: 'Wales Afon Biga', day: 1, weather: 'Clear', time: '09:00' }, { ...stage, day: 1, weather: 'Clear', time: '10:00' }] });

test('a remixed stage known however it is written; the licences keep the stages theirs are made on', () => {
  for (const s of WAYS) assert.ok(isRemixed(s), JSON.stringify(s));
  for (const s of [{ track: 'Wales Afon Biga' }, null, {}, { track: 'Greece Elatia' }]) assert.equal(isRemixed(s), false);
  assert.equal(REMIX_LEVELS.length, 9);
  assert.equal(levelOf('WalesS4HafrenSouth').name, 'Hafren South');
});

test('no new event, 1V1 or cup takes one, and says so; none in the catalog or a cup\'s draw', async () => {
  const f = world();
  for (const s of WAYS) {
    const r = await call(f, '/api/rallies', BEN, form(s));
    assert.equal(r.status, 400);
    assert.match(r.body.error, /^SS2: remixed stages are no longer available/);
    assert.match((await checkMatchSpec(f.env, form(s), NOW)).error, /no longer available/);
  }
  assert.doesNotMatch(JSON.stringify((await call(f, '/api/catalog', BEN)).body), /remix/i);
  assert.deepEqual(await rallyPool(f.env, 'Greece'), []);
});

test('an event made with one before keeps it for its results; nothing more to make it from', async () => {
  const f = world();
  const id = (await call(f, '/api/rallies', BEN, form({ track: 'Wales Afon Biga' }))).body.id;
  assert.ok(id);
  const stages = JSON.parse(f.db.prepare('SELECT stages FROM league_events WHERE id = ?').get(id).stages);
  stages[1].track = OLD;
  f.db.prepare('UPDATE league_events SET stages = ? WHERE id = ?').run(JSON.stringify(stages), id);
  const got = (await call(f, `/api/events/${id}`, BEN)).body;
  const st = (got.event || got).stages;
  assert.equal(st[1].stageId, 'SG418302L6000ElatiaFullForward');
  assert.equal(st[1].remix, undefined);
});

test('a database without routes.remix yet (its migration not applied): the routes as before, nothing broken', async () => {
  const w = world();
  w.db.exec('DROP INDEX routes_list; ALTER TABLE routes DROP COLUMN remix');     // (the index came later: 0129)
  const rows = await routesRows(w.env);
  assert.equal(rows.length, 2);
  assert.equal(rows[0].remix, undefined);
});
