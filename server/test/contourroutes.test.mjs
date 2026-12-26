// The Contour stages', PEC de Fafe's and Macinaggio - Centuri's and RP24 Szuter's routes, and Lebiez - Créquy's (migrations 0108 to 0113, 25 and 26 Dec 2026): in once, never over a driven one, and
// each track read as its place and stage. node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fakeD1 } from './faked1.mjs';
import { eventAppOf, eventItemOf } from '../src/leagues.js';
import { stageParts } from '../src/conditions.js';
import { GEO_FITS } from '../src/geofits.js';

const sql = (f) => readFileSync(new URL(`../migrations/${f}`, import.meta.url), 'utf8');
const WANT = [
  ['Contour Stages El Habal – La Nor', 6190, 'contour-el-habal', 'Contour Stages', 'El Habal – La Nor'],
  ['Contour Stages Pánuco – Copala (', 13306, 'contour-panuco', 'Contour Stages', 'Pánuco – Copala ('],
  ['Contour Stages Kuri Bush - Deser', 14999, 'contour-kuri-bush', 'Contour Stages', 'Kuri Bush - Deser'],
  ['Contour Stages Free Draw Hairpin', 1298, 'contour-free-draw-hairpin', 'Contour Stages', 'Free Draw Hairpin'],
  ['Giraglia 2006 Macinaggio - Centu', 13416, 'vbrdjgreg-giraglia', 'Giraglia 2006', 'Macinaggio - Centu'],
  ['Portugal - PEC de Fafe Fafe', 11083, 'pf-fafe', 'Portugal', 'PEC de Fafe'],
  ['RALLY POLAND 24 Olecko', 18679, 'sknn-rp24-szuter', 'Poland', 'Olecko', '0.2.33'],
  ['Rallye du Touquet Lebiez - Créqu', 8843, 'neyte-rallye-du-touquet', 'Rallye du Touquet', 'Lebiez - Créqu', '0.2.27'],
];

test('their routes go in once, and a driven one stays', () => {
  const { db } = fakeD1();
  db.exec("INSERT INTO routes (track, points, length, updated, stage_id, contributed_by) VALUES ('Contour Stages Free Draw Hairpin', '[[0,0],[1,1]]', 1300, 1, 'x', '76561198000000001')");
  for (const f of ['0108_contour_stages.sql', '0109_pf_fafe.sql', '0110_giraglia.sql', '0111_olecko.sql', '0112_lebiez_crequy.sql', '0113_olecko_v5.sql']) { db.exec(sql(f)); db.exec(sql(f)); }
  for (const [track, length, item, rally, stageName, app = '0.2.31'] of WANT) {
    const r = db.prepare('SELECT * FROM routes WHERE track = ?').all(track);
    assert.equal(r.length, 1, track);
    assert.ok(track.length <= 32);
    assert.deepEqual([stageParts(track).rally, stageParts(track).stageName], [rally, stageName]);
    if (item === 'contour-free-draw-hairpin') { assert.equal(r[0].contributed_by, '76561198000000001'); continue; }
    assert.equal(r[0].contributed_by, 'game-files');
    assert.equal(Math.round(r[0].length), length);
    const it = eventItemOf(r[0].stage_id);
    assert.deepEqual([it.id, eventAppOf(it)], [item, app]);
    const pts = JSON.parse(r[0].points);
    const m = pts.slice(1).reduce((a, p, i) => a + Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1]), 0);
    assert.ok(Math.abs(m - length) < 25, `${track}: ${m}`);
  }
  // (told apart from Balti Racing's in the same country)
  assert.deepEqual(stageParts('World: Portugal Full').stageName, 'Fafe');
  assert.ok(GEO_FITS['Portugal - PEC de Fafe Fafe'].ok && GEO_FITS['Contour Stages Kuri Bush - Deser'].ok && GEO_FITS['Giraglia 2006 Macinaggio - Centu'].ok && GEO_FITS['RP24 Szuter RP24 Szuter'].ok && GEO_FITS['RALLY POLAND 24 Olecko'].ok && GEO_FITS['Rallye du Touquet Lebiez - Créqu'].ok);
});

test("Olecko's version 5: events still to come go over to its new name, the ones open or over and the old route stay", () => {
  const { db } = fakeD1();
  const OLD = 'RP24 Szuter RP24 Szuter', NEW = 'RALLY POLAND 24 Olecko', now = Date.now();
  const stages = JSON.stringify([{ track: OLD, day: 1 }, { track: 'Wales Afon Bidno', day: 1 }]);
  const add = db.prepare(`INSERT INTO league_events (league_id, name, rally, rules, stages, opens, closes, created) VALUES ('x', ?, 'Poland', '{}', ?, ?, ?, 1)`);
  add.run('open', stages, now - 3600000, now + 3600000);
  add.run('to come', stages, now + 3600000, now + 7200000);
  db.exec(sql('0111_olecko.sql'));
  for (let i = 0; i < 2; i++) db.exec(sql('0113_olecko_v5.sql'));
  const tracks = (name) => JSON.parse(db.prepare('SELECT stages FROM league_events WHERE name = ?').get(name).stages).map((s) => s.track);
  assert.deepEqual(tracks('open'), [OLD, 'Wales Afon Bidno']);
  assert.deepEqual(tracks('to come'), [NEW, 'Wales Afon Bidno']);
  const old = db.prepare('SELECT stage_id FROM routes WHERE track = ?').get(OLD);
  assert.equal(old.stage_id, 'AcrXsLB00FullForward');
  assert.equal(eventItemOf(old.stage_id), null, 'no new event on the old one');
  assert.deepEqual(stageParts(OLD), { rally: 'Poland', stageName: 'RP24 Szuter', surface: null });
});
