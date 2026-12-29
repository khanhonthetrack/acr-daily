// Albert Palahí's Semetín v0.8.9 (r4's road, to the centimetre) takes r3's place by itself, on 7 Jan 2027, 07:00 UTC: another road, so its files and its routes together
// (src/community.js SEMETIN_FROM, src/routesnext.js, migration 0117). node --test test/*.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { catalog as items, itemOfStage, SEMETIN_FROM } from '../src/community.js';
import { catalog } from '../src/leagues.js';
import { routesDue } from '../src/routesnext.js';
import { fakeD1 } from './faked1.mjs';

const TAM = 'Barum Czech Rally Zlín Tam', ZPET = 'Barum Czech Rally Zlín Zpět';
const clock = (t, now) => t.mock.timers.enable({ apis: ['Date'], now });
const sql = (f) => readFileSync(new URL(`../migrations/${f}`, import.meta.url), 'utf8');

for (const [when, now, ver, name, post, m] of [['until then', SEMETIN_FROM - 1000, '0.8.1-r3', 'ACR_Semetin_Installer_v0.8.1_r3', 179189650, 810433737],
  ['from then on', SEMETIN_FROM, '0.8.9', 'ACR_Semetin_Installer_v0.8.9', 179738051, 814052466]]) {
  test(`${when}: Semetín ${ver} in DOWNLOADS, once, and DRIVE wants that one`, (t) => {
    clock(t, now);
    const got = items('', { app: '0.2.33' }).categories[0].items.filter((x) => x.id === 'palahi-semetin'), p = got[0].package;
    assert.equal(got.length, 1);
    assert.deepEqual([p.version, p.roadSince, p.zip.name, p.zip.url], [ver, ver, `${name}.zip`, `https://www.patreon.com/file?h=${post}&m=${m}`]);
    assert.deepEqual([got[0].page, p.zip.page], Array(2).fill(`https://www.patreon.com/posts/${post}`));
    assert.deepEqual(p.files.map((f) => [f.name, f.from]), ['pak', 'ucas', 'utoc'].map((x) => [`semetin_30_P.${x}`, `${name}/paks/semetin_30_P.${x}`]));
    assert.equal(got[0].changes, undefined, 'only the event forms say it');
    assert.equal(itemOfStage('SemetinBack').id, 'palahi-semetin');
  });
}

test('the switch: both routes at that moment, once; whoever makes an event before is told', async (t) => {
  clock(t, SEMETIN_FROM - 86400000);
  assert.equal(new Date(SEMETIN_FROM).toISOString(), '2027-01-07T07:00:00.000Z');
  const { env, db } = fakeD1();
  db.exec(sql('0103_touquet_pack_routes.sql').split('INSERT')[0]); db.exec(sql('0107_palahi_tossa_semetin.sql')); await routesDue(env, SEMETIN_FROM - 86400000);
  db.exec(sql('0117_semetin_r4.sql')); db.exec(sql('0117_semetin_r4.sql'));
  const rows = () => db.prepare("SELECT track, stage_id, length, points FROM routes WHERE track LIKE 'Barum%' ORDER BY track").all(), old = rows(), start = (r) => JSON.parse(r.points)[0];
  const told = (now) => catalog(rows(), now).rallies.find((r) => r.name === 'Czechia').stages.map((s) => s.changes);
  assert.deepEqual(told(SEMETIN_FROM - 86400000), [SEMETIN_FROM, SEMETIN_FROM]);
  await routesDue(env, SEMETIN_FROM - 300000);
  assert.deepEqual(rows(), old, 'nothing before its time');
  await routesDue(env, SEMETIN_FROM);
  const now = rows();
  assert.deepEqual(now.map((r) => [r.track, r.stage_id, Math.round(r.length)]), [[TAM, 'SemetinFull', 11564], [ZPET, 'SemetinBack', 11781]]);
  const moved = now.map((r, i) => Math.round(Math.hypot(start(r)[0] - start(old[i])[0], start(r)[1] - start(old[i])[1])));
  assert.deepEqual(moved, [213, 2], 'Tam starts further on');
  assert.deepEqual(told(SEMETIN_FROM), [undefined, undefined]);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM routes_next').get().n, 0);
});
