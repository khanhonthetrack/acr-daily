// Albert Palahí's full Tossa de Mar takes the demo's place by itself, on 25 Dec 2026, 04:00 UTC (src/community.js TOSSA_FROM,
// src/routesnext.js, migration 0107); his Semetín is there from the start. node --test test/*.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { catalog as items, itemOfStage, TOSSA_FROM } from '../src/community.js';
import { catalog, communityAppFor } from '../src/leagues.js';
import { GEO_FITS } from '../src/geofits.js';
import { stageParts } from '../src/conditions.js';
import { routesDue } from '../src/routesnext.js';
import { fakeD1 } from './faked1.mjs';

const DEMO = 'Costa Brava Rally Tram Nord', FULL = 'Costa Brava Tram Nord';
const clock = (t, now) => t.mock.timers.enable({ apis: ['Date'], now });
const sql = (f) => readFileSync(new URL(`../migrations/${f}`, import.meta.url), 'utf8');

for (const [when, now, id, app] of [['before', TOSSA_FROM - 1000, 'palahi-tossa', '0.2.8'], ['from then on', TOSSA_FROM, 'palahi-tossa-full', '0.2.29']]) {
  test(`${when}: one Tossa in DOWNLOADS and in events, ${id}`, (t) => {
    clock(t, now);
    const got = items('', { app: '0.2.29' }).categories[0].items.map((x) => x.id);
    assert.deepEqual(got.filter((x) => x.startsWith('palahi-')), [id, 'palahi-semetin']);
    assert.equal(itemOfStage('WrcgTossaNord').id, id);
    assert.equal(communityAppFor(['x'], [{ track: 'x', stage_id: 'WrcgTossaNord' }]), app);
  });
}

test('the switch: the routes, the events to come, the past ones as they were, once', async (t) => {
  clock(t, TOSSA_FROM);
  const { env, db } = fakeD1();
  db.exec(sql('0070_tossa_route.sql')); db.exec(sql('0103_touquet_pack_routes.sql').split('INSERT')[0]);
  db.exec(sql('0107_palahi_tossa_semetin.sql')); db.exec(sql('0107_palahi_tossa_semetin.sql'));
  const tracks = () => db.prepare('SELECT track FROM routes ORDER BY track').all().map((r) => r.track);
  assert.deepEqual(tracks(), ['Barum Czech Rally Zlín Tam', 'Barum Czech Rally Zlín Zpět', DEMO]);
  const event = (opens) => db.prepare(`INSERT INTO league_events (league_id, name, rally, rules, stages, opens, closes, created)
    VALUES ('l', 'e', 'Costa Brava', '{}', ?, ?, ?, 0)`).run(JSON.stringify([{ track: DEMO, day: 1 }, { track: 'Wales Afon Biga', day: 1 }, { track: DEMO, day: 2 }]),
    opens, opens + 86400000).lastInsertRowid;
  const past = event(TOSSA_FROM - 86400000), next = event(TOSSA_FROM + 86400000);
  const of = (id) => JSON.parse(db.prepare('SELECT stages FROM league_events WHERE id = ?').get(id).stages).map((s) => s.track);
  await routesDue(env, TOSSA_FROM - 300000);
  assert.deepEqual([of(next)[0], tracks().length], [DEMO, 3], 'nothing before its time');
  await routesDue(env, TOSSA_FROM);
  assert.deepEqual(of(next), [FULL, 'Wales Afon Biga', FULL]);
  assert.deepEqual(of(past), [DEMO, 'Wales Afon Biga', DEMO]);
  const rows = db.prepare('SELECT track, stage_id, length FROM routes').all();
  assert.equal(rows.length, 9);
  for (const r of rows) assert.ok(GEO_FITS[r.track], `${r.track}: on the map`);
  const cat = catalog(rows), by = (n) => cat.rallies.find((r) => r.name === n);
  assert.equal(by('Costa Brava').stages.length, 6, 'the demo\'s road is no stage to pick');
  assert.ok(by('Costa Brava').stages.every((s) => s.requires === 'palahi-tossa-full' && s.minApp === '0.2.29' && s.lengthM > 7000));
  assert.deepEqual(by('Czechia').stages.map((s) => [s.name, s.requires]), [['Semetín', 'palahi-semetin'], ['Semetín (zpět)', 'palahi-semetin']]);
  assert.deepEqual([stageParts('Barum Czech Rally Zlín Zpět').rally, stageParts(FULL).stageName, stageParts(DEMO).stageName], ['Czechia', 'Tram Nord', 'Tram Nord']);
  const late = event(TOSSA_FROM + 2 * 86400000);
  await routesDue(env, TOSSA_FROM + 300000);
  assert.equal(of(late)[0], DEMO, 'done once');
});
