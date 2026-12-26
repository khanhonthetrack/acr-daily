// Stars on every stage and car (src/ratings.js), and on setups (src/setups.js): one a driver, changed and taken back, the
// average; what the app and /mods are told; an app that only knows "I like it"; the migration.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import worker from '../src/index.js';
import { WEIGHT_SQL } from '../src/ratings.js';
import { clearMods } from '../src/modset.js';
import { fakeD1, sid } from './faked1.mjs';

const ANN = sid(1), BEN = sid(2), CAT = sid(3), LONDON = 'acrdaily-london';
function setup() {
  clearMods();
  const { env, db } = fakeD1({ SITE_URL: 'https://acr.example' });
  [ANN, BEN, CAT].forEach((s, i) => {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 1)').run(s, 'Driver ' + i);
    db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 1)').run(createHash('sha256').update(String(i + 1).repeat(64)).digest('hex'), s);
  });
  const call = async (path, who = 0, body, headers = {}) => {
    const r = await worker.fetch(new Request('https://acr.example' + path, { method: body ? 'POST' : 'GET', body: body && JSON.stringify(body),
      headers: { 'Content-Type': 'application/json', ...(who ? { Authorization: 'Bearer ' + String(who).repeat(64) } : {}), 'X-ACR-Version': '9.9.9', ...headers } }), env, { waitUntil() {} });
    return { status: r.status, body: await r.json().catch(() => null) };
  };
  return { env, db, call };
}

test('a stage: one vote a driver, changed, taken back; everyone sees the average, its driver their own', async () => {
  const { call } = setup();
  assert.deepEqual((await call('/api/community')).body.ratings, {});
  assert.deepEqual((await call('/api/rate', 1, { item: LONDON, stars: 5 })).body, { item: LONDON, votes: 1, stars: 5, mine: 5 });
  assert.deepEqual((await call('/api/rate', 2, { item: LONDON, stars: 2 })).body, { item: LONDON, votes: 2, stars: 3.5, mine: 2 });
  assert.deepEqual((await call('/api/rate', 2, { item: LONDON, stars: 4 })).body, { item: LONDON, votes: 2, stars: 4.5, mine: 4 });
  assert.deepEqual((await call('/api/community')).body.ratings, { [LONDON]: { votes: 2, stars: 4.5 } });
  assert.deepEqual((await call('/api/community', 2)).body.ratings, { [LONDON]: { votes: 2, stars: 4.5, mine: 4 } });
  assert.deepEqual((await call('/api/rate', 2, { item: LONDON, stars: 0 })).body, { item: LONDON, votes: 1, stars: 5, mine: 0 });
  assert.deepEqual((await call('/api/community', 2)).body.ratings, { [LONDON]: { votes: 1, stars: 5 } });
  assert.equal((await call('/api/rate', 1, { item: 'uzu', stars: 4 })).body.votes, 1);              // (the school)
});

test('who may, and what', async () => {
  const { call, db } = setup();
  assert.equal((await call('/api/rate', 0, { item: LONDON, stars: 5 })).status, 401);
  for (const stars of [6, -1, 2.5, 'x']) assert.equal((await call('/api/rate', 1, { item: LONDON, stars })).status, 400);
  for (const item of ['nothing', '', 'mod-1', 'pool-x']) assert.equal((await call('/api/rate', 1, { item, stars: 5 })).status, 404, item);
  assert.equal((await call('/api/rate', 1)).status, 404);
  db.prepare('UPDATE players SET banned = 1 WHERE steam_id = ?').run(ANN);
  assert.equal((await call('/api/rate', 1, { item: LONDON, stars: 5 })).status, 403);
  // (the website's cookie: from its own pages only)
  const c = { Cookie: 'acr_session=' + '2'.repeat(64) };
  assert.equal((await call('/api/rate', 0, { item: LONDON, stars: 5 }, { ...c, Origin: 'https://evil.example' })).status, 403);
  assert.equal((await call('/api/rate', 0, { item: LONDON, stars: 5 }, { ...c, Origin: 'https://acr.example' })).status, 200);
});

test('a database without the tables: the catalogue as ever', async () => {
  const { call, db } = setup();
  db.exec('DROP TABLE item_votes; DROP TABLE item_stars');
  const r = await call('/api/community', 1);
  assert.deepEqual([r.status, r.body.ratings, r.body.categories.length > 1], [200, {}, true]);
});

test("ACR Launcher's stages too, and /mods has all of them", async () => {
  const { call, db } = setup();
  db.prepare("INSERT INTO pool_mods (ref, source, kind, title, author, stages, status, created, updated) VALUES ('poland', 'acrlauncher', 'track', 'Poland', 'ACR Launcher', ?, 'listed', 1, 1)")
    .run(JSON.stringify([{ stageId: 'RallyMikolajkiFullForward', name: 'Mikolajki' }]));
  assert.equal((await call('/api/rate', 1, { item: 'pool-poland', stars: 3 })).body.stars, 3);
  await call('/api/rate', 1, { item: LONDON, stars: 4 });
  const shelf = (await call('/api/mods', 1)).body.shelf, by = (id) => shelf.find((x) => x.id === id);
  assert.deepEqual([by('pool-poland'), by(LONDON)].map((x) => [x.votes, x.stars, x.mine]), [[1, 3, 3], [1, 4, 4]]);
  assert.deepEqual([shelf.every((x) => x.votes >= 0 && x.stars >= 0), (await call('/api/mods')).body.shelf.some((x) => x.mine)], [true, false]);
});

test('setups: stars, the best rated first (one five not before many), and an app that only likes', async () => {
  const { call, db } = setup();
  const share = async (title) => (await call('/api/setups', 1, { car: 'HyundaiI20NRally2', title, public: true, data: { id: 'Custom', by: { 'Tyres.Pressure': 1.5 } } })).body.code;
  const one = await share('One five'), many = await share('Liked by many');
  assert.deepEqual((await call(`/api/setups/${one}/vote`, 2, { stars: 5 })).body, { votes: 1, stars: 5, rated: 5, voted: true });
  db.prepare('UPDATE setups SET votes = 20, stars_sum = 92 WHERE code = ?').run(many);
  const list = (await call('/api/setups?sort=top', 2)).body.setups;
  assert.deepEqual(list.map((s) => [s.title, s.stars, s.votes, s.rated]), [['Liked by many', 4.6, 20, undefined], ['One five', 5, 1, 5]]);
  assert.deepEqual((await call(`/api/setups/${one}/vote`, 3, { up: true })).body, { votes: 2, stars: 5, rated: 5, voted: true });
  assert.deepEqual((await call(`/api/setups/${one}/vote`, 3, { stars: 2 })).body, { votes: 2, stars: 3.5, rated: 2, voted: true });
  assert.deepEqual((await call(`/api/setups/${one}/vote`, 3, { up: false })).body, { votes: 1, stars: 5, rated: 0, voted: false });
  assert.equal((await call(`/api/setups/${one}/vote`, 2, { stars: 9 })).status, 400);
  assert.match(WEIGHT_SQL('s'), /^\(s\.stars_sum \+ 10\.5\)/);
});

test('the migration: what drivers liked is five stars', () => {
  const { db } = fakeD1();
  db.exec(`DROP TABLE item_votes; DROP TABLE item_stars; ALTER TABLE setup_votes DROP COLUMN stars; ALTER TABLE setups DROP COLUMN stars_sum;
    INSERT INTO setups (code, steam_id, car, title, data, votes, created, updated) VALUES ('a', '1', 'c', 't', '{}', 3, 1, 1);
    INSERT INTO setup_votes (code, steam_id, created) VALUES ('a', '2', 1)`);
  db.exec(readFileSync(new URL('../migrations/0116_ratings.sql', import.meta.url), 'utf8'));
  assert.deepEqual([db.prepare('SELECT votes, stars_sum FROM setups').get().stars_sum, db.prepare('SELECT stars FROM setup_votes').get().stars], [15, 5]);
  db.prepare("INSERT INTO item_votes VALUES ('x', '1', 4, 1)").run();
});
