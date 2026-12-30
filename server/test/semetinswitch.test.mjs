// Albert Palahí's Semetín is ACR Launcher's (its Barum Rally Zlín v0.9: r4's road, to the centimetre) from 7 Jan 2027, 07:00 UTC, by itself: another road than our r3's, so the item, the routes and the stars together
// (src/community.js SEMETIN_FROM, src/routesnext.js, migrations 0117 and 0122). node --test test/*.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { catalog as items, itemOfStage, SEMETIN_FROM } from '../src/community.js';
import { catalog } from '../src/leagues.js';
import { routesDue } from '../src/routesnext.js';
import { modsChanged, OWN_STAGES } from '../src/mods.js';
import { ownItem, syncLibrary } from '../src/poolmods.js';
import { fakeD1 } from './faked1.mjs';

const TAM = 'Barum Czech Rally Zlín Tam', ZPET = 'Barum Czech Rally Zlín Zpět';
const clock = (t, now) => t.mock.timers.enable({ apis: ['Date'], now });
const clock2 = (t, now) => t.mock.timers.setTime(now);
const sql = (f) => readFileSync(new URL(`../migrations/${f}`, import.meta.url), 'utf8');

test('until then ours, and only ours; from then on ACR Launcher\'s, and only that', async (t) => {
  clock(t, SEMETIN_FROM - 1000);
  const { env, db } = fakeD1();
  db.exec(sql('0122_semetin_launcher.sql')); db.exec(sql('0122_semetin_launcher.sql'));
  await modsChanged(env);
  const mine = (app) => items('', { app }).categories[0].items.filter((x) => x.stages.some((s) => s.stageId === 'SemetinFull'));
  const [r3, ...more] = mine('0.2.38'), name = 'ACR_Semetin_Installer_v0.8.1_r3';
  assert.deepEqual([r3.id, more.length, r3.package.version, r3.package.roadSince, r3.package.zip.url], ['palahi-semetin', 0, '0.8.1-r3', '0.8.1-r3', 'https://www.patreon.com/file?h=179189650&m=810433737']);
  assert.deepEqual(r3.package.files.map((f) => f.from), ['pak', 'ucas', 'utoc'].map((x) => `${name}/paks/semetin_30_P.${x}`));
  assert.deepEqual([r3.changes, itemOfStage('SemetinBack').id, OWN_STAGES.has('semetinback')], [undefined, 'palahi-semetin', true], 'only the event forms say it changes');
  assert.equal(ownItem({ paks: ['semetin_30_P'] }).id, 'palahi-semetin');
  clock2(t, SEMETIN_FROM);
  await modsChanged(env);
  const [it, ...others] = mine('0.2.38');
  assert.deepEqual([it.id, others.length, it.name, it.author, it.install, it.library, it.version, it.was, it.package], ['pool-barum-rally-zlin', 0, 'Barum Rally Zlín', 'Albert Palahí', 'launcher', true, '0.9', ['palahi-semetin'], undefined]);
  assert.deepEqual([it.stages.map((s) => s.name), it.countries.map((c) => c.code)], [['Semetín', 'Semetín (zpět)'], ['cz']]);
  assert.deepEqual(mine('0.2.37'), [], "an app that wouldn't take our old one out isn't offered it");
  assert.deepEqual([itemOfStage('SemetinBack').id, OWN_STAGES.has('semetinback'), ownItem({ paks: ['semetin_30_P'] })], ['pool-barum-rally-zlin', false, null]);
  // the library read the hour after: the very entry, nothing to change
  const entry = { id: 'barum-rally-zlin', name: 'Barum Rally Zlín', author: 'Albert Palahí', author_url: 'https://www.patreon.com/AlbertPalahi', kind: 'stage', version: '0.9', page: '', paks: ['semetin_30_P', 'tramosmenu_41_P'],
    description: 'One of the most iconic tarmac stages from the Barum Rally and a long-time favorite in Richard Burns Rally (RBR), rebuilt for Assetto Corsa Rally.', image: 'images/barum-rally-zlin-aaa54dfd.jpg',
    download: { url: 'https://files.example/b.zip', file: 'b.zip', size: 974569640, sha256: 'de20db3e18eb2a9d5d191b794f8b08714265cf821a5377cf9e6a5565ca4bf828' } };
  const got = await syncLibrary(env, SEMETIN_FROM + 1, { get: async (u) => { if (!u.endsWith('mods.json')) throw new Error('no'); return new Response(JSON.stringify({ version: 1, mods: [entry] })); } });
  assert.deepEqual([got.listed, got.added, got.changed, got.gone, got.read, got.errors], [1, [], [], [], [], []]);
});

test('the switch: both routes at that moment, once; whoever makes an event before is told', async (t) => {
  clock(t, SEMETIN_FROM - 86400000);
  assert.equal(new Date(SEMETIN_FROM).toISOString(), '2027-01-07T07:00:00.000Z');
  const { env, db } = fakeD1();
  db.exec(sql('0103_touquet_pack_routes.sql').split('INSERT')[0]); db.exec(sql('0107_palahi_tossa_semetin.sql')); await routesDue(env, SEMETIN_FROM - 86400000);
  db.exec(sql('0117_semetin_r4.sql')); db.exec(sql('0117_semetin_r4.sql'));
  db.exec("INSERT INTO item_votes (item, steam_id, stars, created) VALUES ('palahi-semetin', '1', 5, 0), ('palahi-semetin', '2', 4, 0); INSERT INTO item_stars (item, votes, stars_sum) VALUES ('palahi-semetin', 2, 9)");
  const stars = () => ['item_votes', 'item_stars'].map((x) => db.prepare(`SELECT DISTINCT item FROM ${x}`).all().map((r) => r.item)).concat(db.prepare('SELECT stars_sum AS n FROM item_stars').get().n);
  const rows = () => db.prepare("SELECT track, stage_id, length, points FROM routes WHERE track LIKE 'Barum%' ORDER BY track").all(), old = rows(), start = (r) => JSON.parse(r.points)[0];
  const told = (now) => catalog(rows(), now).rallies.find((r) => r.name === 'Czechia').stages.map((s) => s.changes);
  assert.deepEqual(told(SEMETIN_FROM - 86400000), [SEMETIN_FROM, SEMETIN_FROM]);
  await routesDue(env, SEMETIN_FROM - 300000);
  assert.deepEqual([rows(), stars()], [old, [['palahi-semetin'], ['palahi-semetin'], 9]], 'nothing before its time');
  await routesDue(env, SEMETIN_FROM);
  const now = rows();
  assert.deepEqual(now.map((r) => [r.track, r.stage_id, Math.round(r.length)]), [[TAM, 'SemetinFull', 11564], [ZPET, 'SemetinBack', 11781]]);
  const moved = now.map((r, i) => Math.round(Math.hypot(start(r)[0] - start(old[i])[0], start(r)[1] - start(old[i])[1])));
  assert.deepEqual(moved, [213, 2], 'Tam starts further on');
  assert.deepEqual(told(SEMETIN_FROM), [undefined, undefined]);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM routes_next').get().n, 0);
  assert.deepEqual(stars(), [['pool-barum-rally-zlin'], ['pool-barum-rally-zlin'], 9]);
});
