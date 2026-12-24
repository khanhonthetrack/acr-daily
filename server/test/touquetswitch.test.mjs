// Neyte's Rallye du Touquet pack takes the place of his three single stages by itself, on 25 Dec 2026, 04:00 UTC
// (src/community.js TOUQUET_FROM, src/routesnext.js, migration 0103): before, at that moment, and who is warned.
// node --test test/*.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { catalog as items, TOUQUET_FROM } from '../src/community.js';
import { catalog, communityAppFor, COMMUNITY_EVENTS_NEWEST } from '../src/leagues.js';
import { importEvents } from '../src/eventsheet.js';
import { BUILDER_JS } from '../src/leaguepages.js';
import { routesDue } from '../src/routesnext.js';
import { fakeD1 } from './faked1.mjs';

const OLD = ['neyte-frencq-widehem', 'neyte-camiers-longvilliers', 'neyte-bernieulles-rollez'], PACK = 'neyte-rallye-du-touquet';
const ROUTES = [{ track: 'Rallye du Touquet Frencq - Wideh', stage_id: 'FrencqWidehemNord', length: 12760 }];
const sql = (f) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');
const clock = (t, now) => t.mock.timers.enable({ apis: ['Date'], now });

test('the moment: 25 Dec 2026, 04:00 UTC', () => assert.equal(new Date(TOUQUET_FROM).toISOString(), '2026-12-25T04:00:00.000Z'));

for (const [when, now, on] of [['a second before', TOUQUET_FROM - 1000, false], ['at that moment', TOUQUET_FROM, true]]) {
  test(`${when}: DOWNLOADS lists ${on ? 'the pack of five' : 'the three single stages'}, never both`, (t) => {
    clock(t, now);
    for (const o of [{ app: '0.2.27' }, { test: true }]) {
      const got = items('', o).categories[0].items;
      assert.deepEqual(got.map((x) => x.id).filter((x) => x === PACK || OLD.includes(x)).sort(), on ? [PACK] : [...OLD].sort());
      assert.ok(got.every((x) => !('off' in x) && !('changes' in x)), 'nothing of the switch goes to the app');
    }
  });
}

test('before: events use the old stages as ever, and their maker is told of the change', (t) => {
  clock(t, TOUQUET_FROM - 3 * 86400e3);
  const cat = catalog(ROUTES), s = cat.rallies.at(-1).stages[0];
  assert.deepEqual([s.requires, s.changes], ['neyte-frencq-widehem', TOUQUET_FROM]);
  assert.equal(communityAppFor([ROUTES[0].track], ROUTES), '0.2.16', 'no newer app asked for yet');
  const sheet = (a, b) => importEvents([['Event', 'Opens', 'Closes', 'Class', 'Day', 'Stage', 'Time', 'Weather'],
    ['Opal', a, b, 'Rally2/R5', '1', `${cat.rallies.at(-1).name}: ${s.name}`, '10:00', 'Clear']], cat, { mode: 'rally', tz: 'UTC', now: Date.now() });
  const over = sheet('2026-12-24 18:00', '2026-12-27 18:00');
  assert.deepEqual(over.errors, []);
  assert.equal(over.warnings.length, 1);
  assert.match(over.warnings[0].message, /Frencq - Widehem: a new version comes on 2026-12-25 04:00 UTC/);
  for (const [a, b] of [['2026-12-23 18:00', '2026-12-25 04:00'], ['2026-12-25 04:00', '2026-12-28 18:00']]) assert.deepEqual(sheet(a, b).warnings, []);
  assert.match(BUILDER_JS(), /g\.changes>Date\.now\(\)/, 'and in the form');
});

test('after: the new stages ask for the pack and its app; no warning any more', (t) => {
  clock(t, TOUQUET_FROM);
  const routes = [{ ...ROUTES[0], stage_id: 'FrencqWidehemV2Nord' }], s = catalog(routes).rallies.at(-1).stages[0];
  assert.equal(s.requires, PACK);
  assert.ok(!('changes' in s));
  assert.equal(communityAppFor([routes[0].track], routes), '0.2.27');
  // (the newest app counts the pack before the switch too; the drivers' own mods, src/mods.js, need 0.2.30: newer still)
  assert.equal(COMMUNITY_EVENTS_NEWEST, '0.2.30');
});

test('the routes wait in routes_next and take the old ones\' place with the first cron run after the moment, once', async () => {
  const { env, db } = fakeD1();
  const m = sql('migrations/0103_touquet_pack_routes.sql');
  db.exec(m); db.exec(m);                                    // (twice: harmless)
  const next = db.prepare('SELECT track, stage_id, length, from_ms FROM routes_next').all();
  assert.equal(next.length, 5);
  assert.ok(next.every((r) => r.from_ms === TOUQUET_FROM));
  const old = next.find((r) => r.stage_id === 'FrencqWidehemV2Nord').track;
  db.prepare("INSERT INTO routes (track, points, length, updated, stage_id, contributed_by) VALUES (?, '[]', 12760, 1, 'FrencqWidehemNord', 'x')").run(old);
  const row = () => db.prepare('SELECT stage_id, length FROM routes WHERE track = ?').get(old);
  await routesDue(env, TOUQUET_FROM - 300000);
  assert.equal(row().stage_id, 'FrencqWidehemNord');
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM routes').get().n, 1);
  await routesDue(env, TOUQUET_FROM);
  assert.equal(row().stage_id, 'FrencqWidehemV2Nord');
  assert.equal(Math.round(row().length / 10), 1115);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM routes').get().n, 5);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM routes_next').get().n, 0);
  db.prepare('UPDATE routes SET length = 11000 WHERE track = ?').run(old);      // (a clean driven run's own, later)
  await routesDue(env, TOUQUET_FROM + 300000);
  assert.equal(row().length, 11000, 'never moved twice');
});
