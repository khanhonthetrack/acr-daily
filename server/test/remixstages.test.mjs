// Remixed stages in what organizers make (src/remixstages.js): a seed (or none: drawn) and the event takes a stage ACR
// Remixer makes on each driver's PC. On a real SQLite (schema.sql) through the D1 stand-in.
import test from 'node:test';
import assert from 'node:assert/strict';
import { checkRemix, ensureRemix, parseRemixTrack, remixTrack, resolveStages } from '../src/remixstages.js';
import { checkMatchSpec, leaguesApi, rallyPool } from '../src/leaguesapi.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 11, 2, 12, 0);
const DAY = 86400000;
const BEN = sid(2);

function world() {
  const f = fakeD1();
  f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(BEN, 'Ben');
  f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES ('Wales Afon Biga', '[]', 5000, 0, 'WelesS4HafrenSouthFullReverse')").run();
  return f;
}
const call = async ({ env, db }, path, me, body = null) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.2.4 public' },
    ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await leaguesApi(req, env, url.pathname, url, me ? db.prepare('SELECT * FROM players WHERE steam_id = ?').get(me) : null, true, NOW);
  return { status: res.status, body: await res.json() };
};

test('a remix from a form: the level, a 6-digit seed (drawn when left out), a length it takes', () => {
  assert.deepEqual(checkRemix({ level: 'GreeceS3Elatia', seed: 418302, length: 6000 }).value, { level: 'GreeceS3Elatia', seed: 418302, length: 6000 });
  assert.equal(checkRemix({ level: 'GreeceS3Elatia', seed: 42 }).value.seed, 100042, 'always 6 digits');
  assert.equal(checkRemix({ level: 'GreeceS3Elatia', length: 20000 }).value.length, 6000, 'no longer than the game loads');
  assert.equal(checkRemix({ level: 'WalesS4HafrenSouth' }, () => 0.5).value.seed, 550000, 'drawn');
  assert.equal(checkRemix({ level: 'WalesS4HafrenSouth', seed: 'random' }, () => 0).value.seed, 100000);
  assert.match(checkRemix({ level: 'MonteCarloS2Sisteron' }).error, /pick a stage/, 'the remixer cannot make it');
  assert.equal(checkRemix({ level: 'AlsaceS2Munster' }).value.level, 'AlsaceS2Munster');
  assert.match(checkRemix({ level: 'GreeceS3Elatia', seed: -3 }).error, /seed/);
  assert.equal(remixTrack({ level: 'GreeceS3Elatia', seed: 418302, length: 6000 }), 'Greece Elatia · remix 418302 · 6.0 km');
  assert.deepEqual(parseRemixTrack('remix:GreeceS3Elatia:418302:6000'), { level: 'GreeceS3Elatia', seed: '418302', length: '6000' });
  assert.deepEqual(parseRemixTrack('remix:WalesS4HafrenSouth'), { level: 'WalesS4HafrenSouth', seed: null, length: null });
  assert.equal(parseRemixTrack('Wales Afon Biga'), null);
});

test('a remix made a route once; the same numbers the same route', async () => {
  const f = world();
  const a = await ensureRemix(f.env, { level: 'GreeceS3Elatia', seed: 418302, length: 6000 }, NOW);
  assert.equal(a.stageId, 'SG418302L6000ElatiaFullForward');
  assert.equal(a.remix.version, '0.4.3');
  const b = await ensureRemix(f.env, { level: 'GreeceS3Elatia', seed: 418302, length: 6000 }, NOW);
  assert.equal(b.track, a.track);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM routes WHERE remix IS NOT NULL').get().n, 1);
  const r = await resolveStages(f.env, [{ track: 'Wales Afon Biga' }, { remix: { level: 'WalesS4HafrenSouth', seed: 777777 } },
    { track: 'remix:GreeceS3Elatia:418302:6000' }], NOW);
  assert.deepEqual(r.value.map((s) => s.track), ['Wales Afon Biga', 'Wales Hafren South · remix 777777 · 4.3 km', a.track]);
  assert.equal((await resolveStages(f.env, [{ remix: { level: 'Nowhere' } }], NOW)).error.startsWith('SS1:'), true);
});

test('a rally of remixed stages: made by seed, its stages with what the app makes them from; never drawn for a cup', async () => {
  const f = world();
  const made = await call(f, '/api/rallies', BEN, { name: 'Blind Greece', rally: 'Greece', car: 'Skoda Fabia RS Rally2',
    stages: [{ remix: { level: 'GreeceS3Elatia', seed: 418302, length: 6000 }, day: 1, weather: 'Clear', time: '09:00' },
      { remix: { level: 'GreeceS3Elatia' }, day: 1, weather: 'Clear', time: '10:00' },
      { track: 'Wales Afon Biga', day: 1, weather: 'Clear', time: '11:00' }],
    opens: NOW, closes: NOW + 3 * DAY });
  assert.equal(made.status, 200, JSON.stringify(made.body));
  const got = (await call(f, `/api/events/${made.body.id}`, BEN)).body;
  const ev = got.event || got;
  assert.equal(ev.stages[0].stageId, 'SG418302L6000ElatiaFullForward');
  assert.deepEqual(ev.stages[0].remix, { level: 'GreeceS3Elatia', seed: 418302, length: 6000, version: '0.4.3' });
  assert.match(ev.stages[1].stageId, /^SG\d{6}L5300ElatiaFullForward$/, 'a seed drawn, the middle length');
  assert.equal(ev.stages[2].remix, undefined, "the game's own stage as it was");
  assert.equal(ev.stages[0].rally, 'Greece');
  // the catalog keeps them apart: the builders' stage lists stay the game's own
  const cat = (await call(f, '/api/catalog', BEN)).body;
  const greece = cat.rallies.find((r) => r.name === 'Greece');
  assert.equal(greece.stages.length, 0);
  assert.equal(greece.remix.length, 2);
  assert.deepEqual(await rallyPool(f.env, 'Greece'), [], 'a cup\'s draw: never a remixed stage');
  // a 1V1 or a cup's match takes one as well
  const m = await checkMatchSpec(f.env, { name: '1V1', rally: 'Wales', car: 'Skoda Fabia RS Rally2',
    stages: [{ track: 'remix:WalesS4HafrenSouth:123456:4000', day: 1, weather: 'Clear', time: '09:00' }], opens: NOW, closes: NOW + DAY }, NOW);
  assert.equal(m.error, undefined, m.error);
  const ms = typeof m.value.stages === 'string' ? JSON.parse(m.value.stages) : m.value.stages;
  assert.equal(ms[0].track, 'Wales Hafren South · remix 123456 · 4.0 km');
});

test('GET /api/remix: the levels and the version; POST: signed in', async () => {
  const { remixApi } = await import('../src/remixstages.js');
  const f = world();
  const deps = { json: (d, s = 200) => ({ status: s, data: d }), err: (m, s = 400) => ({ status: s, data: { error: m } }) };
  const g = await remixApi(new Request('https://x/api/remix'), f.env, '/api/remix', null, NOW, deps);
  assert.deepEqual(g.data.levels.map((l) => l.level), ['WalesS4HafrenSouth', 'GreeceS3Elatia', 'WalesS3HafrenNorth', 'GreeceS4Loutraki', 'AlsaceS2Munster', 'AlsaceS4Saverne',
    'SwedenS1Vargasen', 'SwedenS3Fredriksberg', 'MonteCarloS1Bollene']);
  const post = (me) => remixApi(new Request('https://x/api/remix', { method: 'POST', body: JSON.stringify({ level: 'GreeceS3Elatia', seed: 5 }) }),
    f.env, '/api/remix', me, NOW, deps);
  assert.equal((await post(null)).status, 401);
  assert.equal((await post({ steam_id: BEN })).data.track, 'Greece Elatia · remix 100005 · 5.3 km');
});

test('a database without routes.remix yet (its migration not applied): the routes as before, nothing broken', async () => {
  const { routesRows } = await import('../src/leaguesapi.js');
  const w = world();
  w.db.exec('ALTER TABLE routes DROP COLUMN remix');
  const rows = await routesRows(w.env);
  assert.deepEqual(rows.map((r) => r.track), ['Wales Afon Biga']);
  assert.equal(rows[0].remix, undefined);
});
