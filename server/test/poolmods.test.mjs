// The pool's stages and cars that ACR Daily doesn't install (src/poolmods.js, src/zipremote.js, docs/acr-launcher.md): ACR
// Launcher's library read into it, its packages' ids read by a few KB of them, the ones only its maker's supporters have, the
// ones found in drivers' games; in the app's catalogue, in the event form, and never where the site picks a stage itself.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { deflateRawSync } from 'node:zlib';
import { crc32, unzip } from '../src/xlsx.js';
import worker from '../src/index.js';
import { LAUNCHER, libraryRow, modCarNames, ownItem, packageIds, poolId, poolRows, stageName, syncLibrary as syncOnce, THEIRS } from '../src/poolmods.js';
import { bytesOfUrl, zipEntries, zipFile } from '../src/zipremote.js';
import { checkMod, modsChanged } from '../src/mods.js';
import { clearMods, modCar, modOfStage, MODS_APP } from '../src/modset.js';
import { catalog, siteCatalog } from '../src/leagues.js';
import { MODES, parseCsv, templateXlsx, importEvents } from '../src/eventsheet.js';
import { CARS } from '../src/cars.js';
import { COMMUNITY } from '../src/community.js';
import { fakeD1, sid } from './faked1.mjs';

/** (every new package at once; the site's own job reads one an hour) */
const syncLibrary = (env, now, o) => syncOnce(env, now, { reads: 3, ...o });
const SHA = (s) => createHash('sha256').update(s).digest('hex');
const MIGRATION = readFileSync(new URL('../migrations/0113_pool_mods.sql', import.meta.url), 'utf8');

/** A zip of {name: bytes}, as big ones are: only the few parts asked for are ever sent. */
function zip(files) {
  const parts = [], dir = [];
  let at = 0;
  for (const [name, data, store] of files) {
    const n = Buffer.from(name), raw = Buffer.from(data), z = store ? raw : deflateRawSync(raw), h = Buffer.alloc(30), d = Buffer.alloc(46);
    h.writeUInt32LE(0x04034b50, 0); d.writeUInt32LE(crc32(raw), 16); h.writeUInt16LE(store ? 0 : 8, 8); h.writeUInt32LE(z.length, 18); h.writeUInt32LE(raw.length, 22); h.writeUInt16LE(n.length, 26);
    d.writeUInt32LE(0x02014b50, 0); d.writeUInt16LE(store ? 0 : 8, 10); d.writeUInt32LE(z.length, 20); d.writeUInt32LE(raw.length, 24); d.writeUInt16LE(n.length, 28); d.writeUInt32LE(at, 42);
    parts.push(h, n, z); dir.push(d, n); at += 30 + n.length + z.length;
  }
  const cd = Buffer.concat(dir), e = Buffer.alloc(22);
  e.writeUInt32LE(0x06054b50, 0); e.writeUInt16LE(files.length, 10); e.writeUInt32LE(cd.length, 12); e.writeUInt32LE(at, 16);
  return Buffer.concat([...parts, cd, e]);
}
/** The web as the sync sees it: {url: bytes or JSON}; a range answered as ACR Launcher's server does (none from the end). */
function web(at, { ranges = true } = {}) {
  const get = async (url, o = {}) => {
    const x = at[url], r = /^bytes=(\d+)-(\d+)$/.exec((o.headers || {}).Range || '');
    get.asked.push([url, (o.headers || {}).Range || null]);
    if (x === undefined) return new Response('no', { status: 404 });
    if (!Buffer.isBuffer(x)) return Response.json(x);
    if (!r || !ranges) return new Response(x, { status: 200 });
    const part = x.subarray(+r[1], +r[2] + 1);
    get.bytes += part.length;
    return new Response(part, { status: 206, headers: { 'Content-Range': `bytes ${r[1]}-${+r[1] + part.length - 1}/${x.length}` } });
  };
  get.asked = []; get.bytes = 0;
  return get;
}
const FILES = 'https://files.example/';
const UTOC = Buffer.from('..DT_PacenoteRallyHillFullForward\0..DT_PacenoteRallyHillFullReverse\0..DT_PacenoteRallyHillCut1Forward\0..');
const HILL = zip([['acr/Content/Paks/~mods/Stages/Hill/Hill_P.pak', 'p'], ['acr/Content/Paks/~mods/Stages/Hill/Hill_P.ucas', Buffer.alloc(3e6, 7), true], ['acr/Content/Paks/~mods/Stages/Hill/Hill_P.utoc', UTOC]]);
const TALBOT = zip([['x/Talbot_P.utoc', '..Vehicles\0TalbotLotus\0BC_TalbotLotus.uasset\0BC_Wheel.uasset\0..'], ['x/Talbot_P.ucas', Buffer.alloc(1e6), true]]);
const dl = (name, b) => ({ url: FILES + name, file: name, size: b.length, sha256: SHA(b) });
const STAGE = { id: 'finland-hill', name: 'Finland - Hill', author: 'ACRLauncher exclusive', author_url: 'https://www.patreon.com/cw/ACRLauncher', kind: 'stage', version: '1.0',
  description: 'A fast gravel road.', image: 'https://x.example/p.jpg', page: '', paks: ['Hill_P'], download: dl('hill.zip', HILL) };
const CAR = { ...STAGE, id: 'talbot-lotus', name: 'Talbot - Lotus', author: 'Ann', author_url: 'https://ann.example/', kind: 'car', description: 'A Group 4 car.', paks: ['Talbot_P'], download: dl('talbot.zip', TALBOT) };
const LIVERY = { ...STAGE, id: 'red-livery', name: 'Red', kind: 'livery' };
const library = (...mods) => ({ [LAUNCHER.library]: { version: 1, mods }, [FILES + 'hill.zip']: HILL, [FILES + 'talbot.zip']: TALBOT });

const ADMIN = 'k'.repeat(40);
function setup() {
  clearMods();
  const { env, db } = fakeD1({ ADMIN_KEY: ADMIN, SITE_URL: 'https://acrdaily.com' });
  const token = (i) => String(i).repeat(64).slice(0, 64);
  for (let i = 1; i <= 6; i++) {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'Driver ' + i);
    db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(SHA(token(i)), sid(i));
  }
  db.prepare('UPDATE players SET banned = 1 WHERE steam_id = ?').run(sid(6));
  const call = async (path, { me = 0, admin = false, body, app = MODS_APP, lang } = {}) => {
    const r = await worker.fetch(new Request('https://acrdaily.com' + path, { method: body === undefined ? 'GET' : 'POST', redirect: 'manual',
      headers: { 'Content-Type': 'application/json', 'User-Agent': `ACR-Daily/${app} public`, ...(lang ? { 'Accept-Language': lang } : {}), ...(me ? { Authorization: 'Bearer ' + token(me) } : {}), ...(admin ? { Authorization: 'Bearer ' + ADMIN } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body) }), env, { waitUntil() {} });
    return { status: r.status, data: /json/.test(r.headers.get('Content-Type') || '') ? await r.json() : await r.text() };
  };
  const items = async (o) => (await call('/api/community', o)).data.categories.flatMap((c) => c.items.map((it) => ({ ...it, cat: c.id }))).filter((it) => it.install === 'launcher');
  const events = async (site = false) => (site ? siteCatalog : catalog)((await env.DB.prepare('SELECT track, stage_id, length FROM routes').all()).results);
  return { env, db, call, items, events };
}
// ~6 km, another road for each n
const road = (n = 0, off = 0) => Array.from({ length: 400 }, (_, k) => [k * 15 + n * 5000, Math.sin(k / 30) * 200 + off]);
const run = (o = {}) => ({ track: 'Finland Hill', car: 'Lancia Rally 037 Evo2', clockMs: 260000, points: road(), ...o });

test('a zip on the web: its list and one small file of it, never the whole', async () => {
  const get = web({ u: HILL }), list = await zipEntries('u', HILL.length, { get });
  assert.deepEqual(list.map((e) => [e.name.split('/').pop(), e.size]), [['Hill_P.pak', 1], ['Hill_P.ucas', 3e6], ['Hill_P.utoc', UTOC.length]]);
  assert.deepEqual(Buffer.from(await zipFile('u', list[2], { get })), UTOC);
  assert.ok(get.bytes < 70000, `${get.bytes} bytes asked for`);
  await assert.rejects(zipFile('u', list[1], { get, max: 1e6 }), 'too big a file is not asked for');
  await assert.rejects(zipEntries('u', HILL.length, { get: web({ u: HILL }, { ranges: false }) }), /no range/, 'a server that sends it all');
  await assert.rejects(zipEntries('u', HILL.length - 5, { get }), /not/, 'another file than the one listed');
  await assert.rejects(zipEntries('u', 9000, { get: web({ u: Buffer.alloc(9000) }) }), /./, 'no zip at all');
  await assert.rejects(bytesOfUrl('gone', 0, 10, { get }));
  assert.deepEqual(await packageIds('u', HILL.length, { get }), { stages: ['RallyHillFullForward', 'RallyHillFullReverse', 'RallyHillCut1Forward'], cars: [], files: [
    ['Hill_P.pak', 1, crc32(Buffer.from('p')).toString(16).padStart(8, '0')], ['Hill_P.ucas', 3e6, crc32(Buffer.alloc(3e6, 7)).toString(16).padStart(8, '0')],
    ['Hill_P.utoc', UTOC.length, crc32(UTOC).toString(16).padStart(8, '0')]] });
  assert.deepEqual((await packageIds('f', TALBOT.length, { get: web({ f: TALBOT }) })).cars, ['TalbotLotus'], "its own blueprint, not a part's");
});

test('what an entry of the library says', () => {
  const s = libraryRow(STAGE);
  assert.deepEqual([s.ref, s.kind, s.title, s.location, s.surface, s.author, s.access], ['finland-hill', 'track', 'Hill', 'Finland', 'Gravel', 'ACR Launcher', null], 'free for anyone: its maker is ACR Launcher');
  const c = libraryRow(CAR);
  assert.deepEqual([c.kind, c.title, c.author, c.location], ['car', 'Talbot Lotus', 'Ann', null]);
  assert.equal(libraryRow(LIVERY), null);
  for (const bad of [null, {}, { ...STAGE, id: '../x' }, { ...STAGE, name: '' }]) assert.equal(libraryRow(bad), null);
  // for supporters only: a field that says so, or a supporters' page and no file
  for (const o of [{ access: 'members' }, { tier: 'Patreon' }, { members: true }, { download: null }]) assert.equal(libraryRow({ ...STAGE, ...o }).access, 'members', JSON.stringify(o));
  assert.equal(libraryRow({ ...CAR, download: null }).access, null, 'no file and an ordinary page: not known to be');
  assert.equal(libraryRow({ ...STAGE, author_url: 'javascript:alert(1)' }).author_url, null);
  assert.deepEqual(['RallyMikolajkiFullForward', 'RallyMikolajkiCut1Reverse', 'WelesHafren_SouthFullReverse', 'hill'].map(stageName), ['Mikolajki', 'Mikolajki 1 Reverse', 'Weles Hafren South Reverse', 'hill']);
  // the very file the catalogue has already (Albert Palahí's Semetín, were it in the library), by its checksum or its containers
  const own = COMMUNITY.flatMap((x) => x.items).find((it) => it.id === 'palahi-semetin');
  assert.equal(ownItem({ sha256: own.package.zip.sha256, paks: [] }), own);
  assert.equal(ownItem({ sha256: null, paks: ['semetin_30_P'] }).kind, 'track');
  assert.equal(ownItem(s), null);
});

test("the library's new stage and car are in the pool by themselves; changed, gone, back", async () => {
  const { env, items } = setup(), get = web(library(STAGE, CAR, LIVERY));
  assert.deepEqual(await syncLibrary(env, 1000, { get }), { listed: 2, added: ['finland-hill', 'talbot-lotus'], changed: [], gone: [], read: ['finland-hill', 'talbot-lotus'], errors: [] });
  assert.ok(get.bytes < 200000);
  const [stage, car] = await items();
  assert.deepEqual([stage.id, stage.cat, stage.kind, stage.name, stage.install, stage.library, stage.members, stage.page], [poolId('finland-hill'), 'tracks', 'track', 'Hill', 'launcher', true, undefined, LAUNCHER.get]);
  assert.deepEqual(stage.stages, [{ stageId: 'RallyHillFullForward', name: 'Hill' }, { stageId: 'RallyHillFullReverse', name: 'Hill Reverse' }, { stageId: 'RallyHillCut1Forward', name: 'Hill 1' }]);
  assert.deepEqual([car.kind, car.name, car.stages, car.carFiles, car.asks], ['car', 'Talbot Lotus', [], ['Talbot_P.pak', 'Talbot_P.ucas', 'Talbot_P.utoc'], true]);
  assert.deepEqual([stage.subtitle, stage.asks], ['ACR Launcher · Finland · gravel', undefined]);
  for (const it of [stage, car]) assert.ok(!it.package && !it.mod && !JSON.stringify(it).includes('files.example'), 'no download of ours, and no link to one');
  assert.deepEqual(await items({ app: '0.2.32' }), [], 'an app that can\'t open ACR Launcher is not told of them');
  // the same list again: nothing read, nothing written
  const again = web(library(STAGE, CAR));
  assert.deepEqual(await syncLibrary(env, 2000, { get: again }), { listed: 2, added: [], changed: [], gone: [], read: [], errors: [] });
  assert.deepEqual([again.asked.length, (await poolRows(env))[0].updated], [1, 1000]);
  // off the library, and back
  assert.deepEqual((await syncLibrary(env, 3000, { get: web(library(CAR)) })).gone, ['finland-hill']);
  assert.equal(modOfStage('RallyHillFullForward', true), null);
  assert.deepEqual((await items()).map((x) => x.name), ['Talbot Lotus']);
  assert.deepEqual((await syncLibrary(env, 4000, { get: web(library(STAGE, CAR)) })).changed, ['finland-hill']);
  assert.equal((await items()).length, 2);
  // a list that can't be read or is empty changes nothing
  for (const bad of [{}, { [LAUNCHER.library]: { mods: [] } }, { [LAUNCHER.library]: { mods: [LIVERY] } }, { [LAUNCHER.library]: Buffer.from('<html>') }]) assert.ok((await syncLibrary(env, 5000, { get: web(bad) })).error);
  assert.equal((await items()).length, 2);
  // a package that can't be read is listed all the same, and tried again the next time
  const next = { ...STAGE, version: '1.1', download: { ...STAGE.download, sha256: SHA('new') } };
  const broken = await syncLibrary(env, 6000, { get: web({ [LAUNCHER.library]: { mods: [next, CAR] } }) });
  assert.deepEqual([broken.changed, broken.errors.length], [['finland-hill'], 1]);
  assert.deepEqual([(await items())[0].version, (await items())[0].stages.length], ['1.1', 3], 'its stages stay known');
  assert.deepEqual((await syncLibrary(env, 7000, { get: web(library(next, CAR)) })).read, ['finland-hill']);
});

test("how the library's reading goes is kept for the admin; a list of another version is read on only while it says the same things", async () => {
  const { env, call, items } = setup(), said = async () => (await call('/api/admin/poolmods', { admin: true })).data.library;
  assert.deepEqual(await said(), {});
  await syncLibrary(env, 1000, { get: web(library(STAGE, CAR, LIVERY)) });
  assert.deepEqual(await said(), { ok: 1000, since: null, error: null, other: [] });
  const v2 = (...mods) => web({ ...library(CAR), [LAUNCHER.library]: { version: 2, mods } });
  assert.match((await syncLibrary(env, 2000, { get: v2(CAR, { ...STAGE, download: undefined, files: [] }) })).error, /version 2/);
  await syncLibrary(env, 3000, { get: web({}) });
  const s = await said();
  assert.deepEqual([s.ok, s.since, /404/.test(s.error), (await items()).length], [1000, 2000, true, 2]);
  // (an admin's action clears the kept boards, not this)
  await call('/api/admin/poolmods/talbot-lotus', { admin: true, body: { action: 'hide' } });
  assert.equal((await said()).since, 2000);
  // a newer list that still says all it did: read on, and what is not in it stays
  const on = await syncLibrary(env, 3500, { get: v2(CAR) });
  assert.deepEqual([on.error, on.gone, (await said()).newer], [undefined, [], '2']);
  // read again, with a kind of mod nobody here knows: the others join as ever, it is named
  await syncLibrary(env, 4000, { get: web(library(STAGE, CAR, { ...LIVERY, id: 'gravel-notes', kind: 'pacenotes' })) });
  assert.deepEqual(await said(), { ok: 4000, since: null, error: null, other: ['pacenotes'] });
});

test("the library's pictures and words on its cards, with its name; none of them once that is switched off", async () => {
  const at = LAUNCHER.library.replace('mods.json', ''), pic = (image) => libraryRow({ ...STAGE, image }).image;
  assert.equal(pic('images/hill-plate.jpg'), at + 'images/hill-plate.jpg');
  for (const bad of ['https://x.example/p.jpg', '//x.example/p.jpg', 'images/../../../x.jpg', 'images/a.svg', 'javascript:1', '', null]) assert.equal(pic(bad), null, String(bad));
  const { env, call } = setup(), hill = { ...STAGE, image: 'images/hill-plate.jpg' };
  const cards = async () => { const x = (await call('/api/community?app=0.2.33')).data.categories.flatMap((c) => c.items).find((i) => i.name === 'Hill'), y = (await call('/api/mods')).data.shelf.find((i) => i.title === 'Hill'); return [x, y]; };
  await syncLibrary(env, 1000, { get: web(library(hill)) });
  const [app, site] = await cards();
  assert.deepEqual([app.image, app.about, app.credits], [at + 'images/hill-plate.jpg', 'A fast gravel road.', 'Picture and description: ACR Launcher']);
  assert.deepEqual([site.shot, site.credit], [at + 'images/hill-plate.jpg', 'Picture and description: ACR Launcher']);
  assert.match(site.description, /^A fast gravel road\. In ACR Launcher's mod library/);
  const pl = (await call('/api/community', { lang: 'pl' })).data.categories.flatMap((c) => c.items).find((i) => i.name === 'Hill');
  assert.deepEqual([pl.about, pl.credits], [app.about, 'Zdjęcie i opis: ACR Launcher']);
  // a no from its maker
  THEIRS.shown = false;
  try {
    await syncLibrary(env, 2000, { get: web(library(hill)) });
    const [a, s] = await cards(), [row] = await poolRows(env);
    assert.deepEqual([a.image, a.about, a.credits, s.shot, s.credit, row.image, row.about], [null, undefined, undefined, null, undefined, null, null]);
    assert.match(s.description, /^In ACR Launcher/);
  } finally { THEIRS.shown = true; }
});

test("a stage's new version: its road is asked of drivers again, and is the new one once two have driven it", async () => {
  const { env, db, call } = setup(), id = 'RallyHillFullForward', wide = (n = 0) => road().map(([x, z]) => [x, z + 90 * Math.sin(Math.PI * Math.min(1, x / 5985)) + n]);
  const estimated = async () => (await call('/api/routes')).data.find((r) => r.stageId === id).estimated, points = () => db.prepare('SELECT points FROM routes WHERE stage_id = ?').get(id).points;
  const drive = async (me, pts) => (await call('/api/routes/contribute', { me, body: run({ stageId: id, points: pts }) })).data;
  await syncLibrary(env, Date.now(), { get: web(library(STAGE)) });
  assert.equal((await drive(1, road())).added, true);
  assert.equal(await estimated(), false);
  const first = points(), next = { ...STAGE, version: '1.1', download: { ...STAGE.download, sha256: SHA('new') } };
  assert.equal((await drive(2, wide())).added, false, 'the same version: its road stays');
  await syncLibrary(env, Date.now(), { get: web(library(next)) });
  assert.equal(await estimated(), true, 'the apps send their first clean run again');
  for (const [me, pts] of [[2, road(0, 3)], [2, wide()], [2, wide(2)], [3, wide(-200)], [6, wide()]]) await drive(me, pts);
  assert.equal(points(), first, 'on the old road, one driver twice, another road, a banned one: nothing yet');
  const r = await drive(4, wide(4));
  assert.deepEqual([r.added, r.pool, await estimated()], [true, 'mods', false]);
  assert.notEqual(points(), first);
  // drivers with the old version still can't put the old road back
  for (const me of [1, 3]) await drive(me, road());
  assert.equal(JSON.parse(points())[200][1], wide(4)[200][1]);
  assert.deepEqual((await poolRows(env))[0].roads.done, [id.toLowerCase()]);
});

test('one package read an hour; one that cut the job short is left until the admin asks', async () => {
  const { env, db } = setup(), get = web(library(STAGE, CAR)), ids = async () => (await poolRows(env)).map((r) => (r.kind === 'car' ? r.car.id : r.stages.length));
  assert.deepEqual((await syncOnce(env, 1000, { get })).read, ['finland-hill']);
  assert.deepEqual((await ids()).sort(), [3, null].sort());
  assert.deepEqual((await syncOnce(env, 2000, { get })).read, ['talbot-lotus']);
  assert.deepEqual((await syncOnce(env, 3000, { get })).read, []);
  // (stopped in the middle of it: the mark is what stays)
  db.prepare("UPDATE pool_mods SET looked = 'tried ' || sha256, stages = '[]' WHERE ref = 'finland-hill'").run();
  assert.deepEqual((await syncOnce(env, 4000, { get })).read, []);
  assert.deepEqual((await syncOnce(env, 5000, { get, force: true })).read, ['finland-hill']);
});

test("a stage of it: its first clean run is its route, whoever's; then in events, never where the site picks", async () => {
  const { env, db, call, events } = setup();
  await syncLibrary(env, 1000, { get: web(library(STAGE)) });
  assert.ok(!(await events()).rallies.some((r) => r.name === 'Finland'), 'no route yet: not in the event form');
  const body = run({ stageId: 'rallyhillfullforward' });
  const r = await call('/api/routes/contribute', { me: 1, body });
  assert.deepEqual([r.status, r.data.added, r.data.pool], [200, true, 'mods'], JSON.stringify(r.data));
  assert.deepEqual({ ...db.prepare("SELECT track, stage_id, contributed_by FROM routes WHERE track = 'Finland Hill'").get() }, { track: 'Finland Hill', stage_id: 'RallyHillFullForward', contributed_by: sid(1) });
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM pool WHERE track = 'Finland Hill'").get().n, 0, 'never one of the dailies\'');
  assert.equal((await call('/api/routes/contribute', { me: 2, body })).data.added, false, 'once');
  const place = (await events()).rallies.find((x) => x.name === 'Finland');
  assert.deepEqual([place.community, place.stages.map((s) => [s.track, s.stageId, s.requires, s.minApp, s.members])], [true, [['Finland Hill', 'RallyHillFullForward', poolId('finland-hill'), MODS_APP, undefined]]]);
  assert.ok(!(await events(true)).rallies.some((x) => x.name === 'Finland'), 'the site\'s own calendars have none');
});

test('ACR Launcher\'s Poland, in with the migration: its route from the files gives way to a driven one, by the name the game says', async () => {
  const { env, db, call, events } = setup();
  db.exec(MIGRATION.replace(/ALTER TABLE mods ADD COLUMN access TEXT;/, ''));
  await modsChanged(env);
  const rows = await poolRows(env);
  assert.deepEqual(rows.map((r) => [r.ref, r.status, r.stages.length]).sort(), [['audi-quattro-s1-e2-1986', 'listed', 0], ['ford-focus-wrc-2001', 'listed', 0], ['poland-gmina-mragowo', 'listed', 6]]);
  const mragowo = async (site) => (await events(site)).rallies.flatMap((r) => (r.community ? r.stages : [])).filter((s) => /Mikolajki/.test(s.stageId)).map((s) => s.track);
  assert.deepEqual(await mragowo(), [], 'nobody has driven one: what the game calls it in a run is only a guess, so no event can be made on it');
  assert.equal((await call('/api/mods')).data.shelf.find((x) => x.title === 'Gmina Mragowo').stages.filter((s) => s.line.length && !s.place).length, 6, 'its maps are on its card');
  const of = db.prepare("SELECT points, length FROM routes WHERE track = 'Poland Zawada'").get(), points = JSON.parse(of.points);
  const drive = (o) => call('/api/routes/contribute', { me: 1, body: { stageId: 'RallyMikolajkiFullReverse', car: 'x', clockMs: Math.round(of.length / 25 * 1000), points, ...o } });
  assert.equal((await drive({ track: 'Poland Zawada', points: points.map((p) => [p[0] + 80, p[1]]) })).status, 422, 'another road');
  const first = (await drive({ track: 'Poland Zawada II' })).data;
  assert.deepEqual([first.replaced, first.pool], ['estimated route', 'mods'], 'told as a mod\'s: never in the dailies');
  assert.deepEqual([await mragowo(), await mragowo(true)], [['Poland Zawada II'], []], 'in events from its first run on, by the name that run said');
  assert.deepEqual(db.prepare("SELECT track, contributed_by FROM routes WHERE stage_id = 'RallyMikolajkiFullReverse'").all().map((x) => ({ ...x })), [{ track: 'Poland Zawada II', contributed_by: sid(1) }]);
  // the sync leaves the names given here (its package was read already)
  const lib = { id: 'poland-gmina-mragowo', name: 'Poland - Gmina Mragowo', author: 'ACRLauncher exclusive', kind: 'stage', version: '1.0', description: 'gravel', paks: ['pakchunk98-PolandMikolajki_P'],
    author_url: 'https://www.patreon.com/cw/ACRLauncher', download: { url: 'https://x.example/p.zip', size: 5, sha256: rows.find((r) => r.kind === 'track').sha256 } };
  assert.deepEqual((await syncLibrary(env, 1, { get: web({ [LAUNCHER.library]: { mods: [lib] } }) })).errors, []);
  assert.deepEqual((await poolRows(env)).find((r) => r.kind === 'track').stages.map((s) => s.name), ['Mikolajki', 'Zawada', 'Gmina Mragowo', 'Czerwonki', 'Kosewo', 'Probark']);
});

test('a car of it: in the pool once a run has said its name', async () => {
  const { env, call, items, events } = setup();
  await syncLibrary(env, 1000, { get: web(library(CAR)) });
  assert.deepEqual((await events()).modCars, []);
  const body = run({ track: 'Galles Hafren South', stageId: 'WelesS4HafrenSouthFullForward', car: 'Talbot Lotus Gr.4', carId: 'TalbotLotus', carPak: 'Talbot_P' });
  assert.equal((await call('/api/pool/run', { body })).status, 401);
  assert.equal((await call('/api/pool/run', { me: 6, body })).status, 403, 'banned');
  assert.equal((await call('/api/pool/run', { me: 1, body: { ...body, clockMs: 1000 } })).status, 422, 'no such run');
  assert.deepEqual((await call('/api/pool/run', { me: 1, body })).data, { added: true, car: { name: 'Talbot Lotus Gr.4', listed: true } });
  assert.deepEqual((await events()).modCars, [{ name: 'Talbot Lotus', id: 'TalbotLotus', cls: 'Community', group: 'Mods', requires: poolId('talbot-lotus'), minApp: MODS_APP }]);
  assert.equal(modCar('Talbot Lotus').telemetry, 'Talbot Lotus Gr.4');
  assert.equal((await items())[0].asks, undefined, 'no app sends it again');
  assert.deepEqual((await call('/api/pool/run', { me: 2, body })).data, { added: false }, 'known now');
  assert.deepEqual((await events(true)).modCars, []);
  // a replay says the car's name alone: its id is on a list of its own (issue #244), one that only waits too, never a hidden one
  assert.deepEqual((await call('/api/mod-cars')).data, [{ id: 'TalbotLotus', name: 'Talbot Lotus', telemetry: 'Talbot Lotus Gr.4' }]);
  assert.ok(!(await call('/api/cars')).data.some((c) => c.id === 'TalbotLotus'), "the game's own cars stay as they are");
  await call('/api/pool/run', { me: 1, body: { ...body, car: 'Toyota GR Yaris Rally1 2026', carId: 'ToyotaGRYarisRally1', carPak: 'Yaris_P' } });
  assert.deepEqual((await modCarNames(env)).map((c) => c.id).sort(), ['TalbotLotus', 'ToyotaGRYarisRally1']);
  await env.DB.prepare("UPDATE pool_mods SET status = 'hidden' WHERE ref = 'talbot-lotus'").run();
  assert.deepEqual((await modCarNames(env)).map((c) => c.id), ['ToyotaGRYarisRally1']);
  // one that kept the name of the game's own car it was made from: two drivers have to say so
  const b = setup();
  await syncLibrary(b.env, 1000, { get: web(library(CAR)) });
  const same = { ...body, car: CARS[0].telemetry || CARS[0].name };
  assert.equal((await b.call('/api/pool/run', { me: 1, body: same })).data.car, undefined);
  assert.equal((await b.call('/api/pool/run', { me: 1, body: same })).data.car, undefined, 'the same driver twice is one');
  assert.equal((await b.call('/api/pool/run', { me: 2, body: same })).data.car.listed, true);
});

test('a stage only drivers have: a note for the admin, shown nowhere until people can get it', async () => {
  const { env, db, call, items, events } = setup();
  const ids = ['AlpsColFullForward', 'AlpsColFullReverse'], body = (o) => run({ track: 'Alps Col', stageId: ids[0], pak: 'pakchunk77-AlpsCol_P', ids, ...o });
  assert.deepEqual((await call('/api/pool/run', { me: 1, body: body() })).data, { added: true }, 'nothing is said of it in the app');
  const [w] = (await call('/api/admin/poolmods', { admin: true })).data.mods;
  assert.deepEqual([w.ref, w.status, w.source, w.title], ['x-alpscol', 'waiting', 'found', 'Alps Col']);
  const nowhere = async () => [(await items()).length, (await events()).rallies.some((r) => r.name === 'Alps Col'), JSON.stringify((await call('/api/mods')).data).includes('Alps Col'), db.prepare("SELECT COUNT(*) AS n FROM routes WHERE track = 'Alps Col'").get().n];
  assert.deepEqual(await nowhere(), [0, false, false, 0]);
  for (const me of [2, 3]) await call('/api/pool/run', { me, body: body() });
  assert.deepEqual(await nowhere(), [0, false, false, 0], 'however many have it');
  const none = await call('/api/admin/poolmods/x-alpscol', { admin: true, body: { action: 'list' } });
  assert.deepEqual([none.status, /nobody could get it/.test(none.data.error)], [409, true]);
  // one listed before that rule, with no page: not shown either
  db.exec("UPDATE pool_mods SET status = 'listed' WHERE ref = 'x-alpscol'"); await modsChanged(env);
  assert.deepEqual(await nowhere(), [0, false, false, 0]);
  await call('/api/admin/poolmods/x-alpscol', { admin: true, body: { action: 'list', author_url: 'https://www.patreon.com/bea' } });
  const [it] = await items();
  assert.deepEqual([it.library, it.stages.map((s) => s.stageId), it.page, it.subtitle], [false, ids, 'https://www.patreon.com/bea', null], 'its other stages too');
  const place = (await events()).rallies.find((r) => r.name === 'Alps Col');
  assert.deepEqual(place.stages.map((s) => s.track), ['Alps Col']);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM pool WHERE track = 'Alps Col'").get().n, 0);
  // its other stage: known by now, so its first clean run is its route
  assert.equal((await call('/api/routes/contribute', { me: 1, body: run({ track: 'Alps Col Reverse', stageId: ids[1], points: road().reverse() }) })).data.added, true);
  assert.deepEqual((await call('/api/pool/run', { me: 5, body: body() })).data, { added: false }, 'nothing left to learn');
  // the game's own and the catalogue's are never found
  assert.deepEqual((await call('/api/pool/run', { me: 5, body: body({ stageId: 'WelesS4HafrenSouthFullForward' }) })).data, { added: false });
  // the admin's own word, and hidden for good
  await call('/api/pool/run', { me: 1, body: body({ stageId: 'LoneFullForward', track: 'Lone', pak: 'Lone_P', ids: [], points: road(7) }) });
  assert.equal((await call('/api/admin/poolmods/x-lone', { body: { action: 'list' } })).status, 403);
  assert.deepEqual((await call('/api/admin/poolmods/x-lone', { admin: true, body: { action: 'list', title: 'Lone Peak', location: 'Norway', surface: 'Snow', author: 'Bea', author_url: 'https://www.patreon.com/bea', stages: [{ stageId: 'LoneFullForward', name: 'Peak' }] } })).data.status, 'listed');
  const no = (await events()).rallies.find((r) => /Norway/.test(r.name));
  assert.deepEqual(no.stages.map((s) => [s.track, s.surface]), [['Lone', 'Snow']], 'its route: the run it was found by');
  await call('/api/admin/poolmods/x-lone', { admin: true, body: { action: 'hide' } });
  assert.ok(!(await events()).rallies.some((r) => /Norway/.test(r.name)));
  assert.equal((await call('/api/pool/run', { me: 2, body: body({ stageId: 'LoneFullForward', track: 'Lone', pak: 'Lone_P', points: road(7) }) })).data.added, false, 'and stays hidden');
});

test('what the admin sets stays when the library is read again, until it is given back; every car is in the one class', async () => {
  const { env, call, events } = setup(), van = { ...CAR, name: 'Talbot Van', description: 'A van.' }, get = () => web(library(STAGE, van));
  await syncLibrary(env, 1000, { get: get() });
  const set = (ref, body) => call(`/api/admin/poolmods/${ref}`, { admin: true, body });
  await set('finland-hill', { action: 'set', title: 'Harju', location: 'Jyvaskyla' });
  assert.deepEqual((await syncLibrary(env, 2000, { get: get() })).changed, []);
  const row = async (kind) => (await poolRows(env)).find((r) => r.kind === kind);
  let s = await row('track'), c = await row('car');
  assert.deepEqual([s.title, s.location, s.held, c.car.telemetry], ['Harju', 'Jyvaskyla', ['title', 'location'], null]);
  await call('/api/pool/run', { me: 1, body: run({ stageId: 'WelesS4HafrenSouthFullForward', car: 'Talbot Van Gr', carId: 'TalbotLotus', carPak: 'Talbot_P' }) });
  assert.deepEqual((await events()).modCars.map((x) => [x.name, x.cls]), [['Talbot Van', 'Community']], 'nothing to wait for');
  await set('talbot-lotus', { action: 'set', car: { cls: 'WR EVO1' } });      // (none of the game's own, whoever asks)
  await syncLibrary(env, 3000, { get: get() });
  assert.deepEqual((await events()).modCars.map((x) => x.cls), ['Community']);
  await set('finland-hill', { action: 'free' });
  await syncLibrary(env, 4000, { get: get() });
  s = await row('track');
  assert.deepEqual([s.title, s.location], ['Hill', 'Finland']);
  await set('finland-hill', { action: 'hide' });
  await syncLibrary(env, 5000, { get: get() });
  assert.equal((await row('track')).status, 'hidden', 'the library doesn\'t bring back what the admin hid');
  assert.equal((await set('nothing-here', { action: 'hide' })).status, 404);
  for (const bad of [{ action: 'x' }, { action: 'set', title: 'x' }, { action: 'set', surface: 'Lava' }, { action: 'set', author_url: 'http://x.com' }, { action: 'set', access: 'gold' }]) assert.equal((await set('finland-hill', bad)).status, 400, JSON.stringify(bad));
});

test('for supporters only: said in the app, in the event form and in a sheet; the mark goes when it is free', async () => {
  const { env, call, items, events } = setup(), paid = { ...STAGE, access: 'members' };
  await syncLibrary(env, 1000, { get: web(library(paid)) });
  const [it] = await items();
  assert.deepEqual([it.members, it.support], [true, { name: 'ACR Launcher', url: STAGE.author_url }]);
  await call('/api/routes/contribute', { me: 1, body: run({ stageId: 'RallyHillFullForward' }) });
  const cat = await events(), st = cat.rallies.find((r) => r.name === 'Finland').stages[0];
  assert.equal(st.members, true);
  const sheet = importEvents([['Name', 'Opens', 'Closes', 'Class', 'Stage', 'Time', 'Weather'], ['Night', '2030-01-01 18:00', '2030-01-03 18:00', CARS[0].cls, `Finland: ${st.name}`, '10:00', 'Clear']],
    cat, { mode: 'rally', tz: 'UTC', now: Date.UTC(2029, 11, 30) });
  assert.deepEqual([sheet.errors, sheet.events.length], [[], 1], 'an organizer may still pick it');
  assert.match(JSON.stringify(sheet.warnings), /only its maker's supporters can get it/, JSON.stringify(sheet.errors).slice(0, 600));
  // its stage shows on /mods with who has it, and the library's public list takes the mark off
  assert.equal((await call('/api/mods')).data.shelf.find((x) => x.id === it.id).members, true);
  await syncLibrary(env, 2000, { get: web(library(STAGE)) });
  assert.equal((await items())[0].members, undefined);
  assert.equal((await events()).rallies.find((r) => r.name === 'Finland').stages[0].members, undefined);
  assert.equal((await call('/api/mods')).data.shelf.find((x) => x.id === it.id).elsewhere, 'launcher');
});

test("a driver's own mod for their supporters: the link is their page, never the file", async () => {
  const f = { kind: 'track', title: 'Paid Road', author: 'Ann', version: '1.0', location: 'Scotland', surface: 'Gravel', link: 'https://www.patreon.com/posts/paid-road-1', access: 'members', rights: true,
    file: { name: 'Paid.zip', size: 5e6, sha256: SHA('paid') }, stages: [{ stageId: 'PaidRoadFullForward', name: 'Paid Road' }] };
  assert.equal(checkMod(f).value.access, 'members');
  assert.match(checkMod({ ...f, link: 'https://github.com/a/b/releases/download/v1/P.zip' }).error, /supporters only/);
  assert.equal(checkMod({ ...f, access: 'gold' }).value.access, null);
  const { db, call } = setup(), shot = 'data:image/jpeg;base64,' + Buffer.from([0xff, 0xd8, 0xff, 0xe0, 0, 16, 74, 70, 73, 70, 0, 1]).toString('base64');
  const id = (await call('/api/mods', { me: 1, body: { ...f, shot } })).data.id;
  await call(`/api/mods/${id}/run`, { me: 1, body: run({ sha256: f.file.sha256, track: 'GB Paid Road', stageId: f.stages[0].stageId, carId: 'LanciaRally037Evo2' }) });
  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } })).data.status, 'published');
  assert.equal(db.prepare('SELECT access FROM mods').get().access, 'members');
  const it = (await call('/api/community')).data.categories.flatMap((c) => c.items).find((x) => x.mod);
  assert.deepEqual([it.members, it.package.zip.url, it.package.zip.page], [true, undefined, f.link]);
  assert.equal((await call('/api/mods')).data.mods[0].members, true);
});

test('what comes into DOWNLOADS by itself is in every template by itself: ACR Launcher\'s library, a stage found in games', async () => {
  // (the user, 26 Dec 2026: "if a mod is added in the downloads, or approved, then it automatically gets included in the template csv etc")
  const { env, call } = setup();
  const inAll = async () => { const out = new Set();
    for (const m of MODES) { const rows = parseCsv((await call(`/api/events/template.csv?for=${m}`)).data), xl = catalog((await env.DB.prepare('SELECT track, stage_id, length FROM routes').all()).results);
      const of = (h) => rows.slice(1).map((r) => r[rows[0].indexOf(h)]).filter((x) => /Finland|Alps|Talbot/.test(x || ''));
      const sheet = Object.values(await unzip(templateXlsx(xl, m))).map((f) => new TextDecoder().decode(f)).join('\n'), got = [...of('List: stages'), ...of('List: cars')];
      for (const x of got) assert.ok(sheet.includes(`>${x}<`), `${m}: ${x} in the Excel one too`);
      out.add(JSON.stringify(got)); }
    assert.equal(out.size, 1, 'the same in every kind'); return JSON.parse([...out][0]); };
  await syncLibrary(env, 1000, { get: web(library(STAGE, CAR)) });
  assert.equal((await call('/api/community')).data.categories.flatMap((c) => c.items).filter((x) => x.install === 'launcher').length, 2, 'both in DOWNLOADS');
  assert.deepEqual(await inAll(), [], 'nobody has driven them: their names in the game are not known yet');
  await call('/api/routes/contribute', { me: 1, body: run({ stageId: 'RallyHillFullForward' }) });
  await call('/api/pool/run', { me: 1, body: run({ stageId: 'WelesS4HafrenSouthFullForward', car: 'Talbot Lotus Gr.4', carId: 'TalbotLotus', carPak: 'Talbot_P' }) });
  const two = await inAll();
  assert.deepEqual([two.length, two[0].startsWith('Finland: '), two[1]], [2, true, 'Talbot Lotus'], 'one clean run each');
  await call('/api/pool/run', { me: 2, body: run({ track: 'Alps Col', stageId: 'AlpsColFullForward', pak: 'AlpsCol_P', ids: ['AlpsColFullForward'], points: road(3) }) });
  assert.equal((await inAll()).length, 2, 'only in a driver\'s game: in none');
  await call('/api/admin/poolmods/x-alpscol', { admin: true, body: { action: 'list', author_url: 'https://www.patreon.com/bea' } });
  const three = await inAll();
  assert.ok(three.length === 3 && three.some((x) => /^Alps Col/.test(x)), JSON.stringify(three));
  // off the library: off the templates
  await syncLibrary(env, 2000, { get: web(library(CAR)) });
  assert.ok(!(await inAll()).some((x) => /^Finland/.test(x)));
});

test('a stage someone shares themselves is that one, once; without the table there is just none of these', async () => {
  const { env, db, call, items } = setup();
  await syncLibrary(env, 1000, { get: web(library(STAGE)) });
  db.prepare(`INSERT INTO mods (id, steam_id, kind, title, author, version, location, surface, description, link, file_name, file_size, sha256, stages, status, created, updated, published)
    VALUES (9, ?, 'track', 'Hill', 'Ann', '1', 'Finland', 'Gravel', '', 'https://x.example/', 'h.zip', 5, ?, ?, 'published', 0, 0, 1)`).run(sid(1), SHA('h'),
    JSON.stringify(['RallyHillFullForward', 'RallyHillFullReverse', 'RallyHillCut1Forward'].map((stageId) => ({ stageId, name: 'x' }))));
  await modsChanged(env);
  assert.deepEqual(await items(), []);
  assert.equal(modOfStage('RallyHillFullForward', true).item.mod.id, 9);
  db.exec('DROP TABLE pool_mods');
  clearMods(); db.prepare("DELETE FROM cache WHERE key = 'mods'").run();
  assert.equal((await call('/api/community')).status, 200);
});

test('a package that can\'t be got waits behind the others; a car in several containers; a change made while one is read stays', async () => {
  const { env, call } = setup(), dead = { ...STAGE, id: 'a-dead-link', name: 'Dead - Link', paks: ['Dead_P'], download: { ...STAGE.download, url: FILES + 'gone.zip', sha256: SHA('gone') } };
  const get = web(library(dead, STAGE, CAR)), at = (t) => syncOnce(env, t, { get });
  const seen = [];
  for (let t = 1; t <= 4; t++) { const r = await at(t * 1000); seen.push(r.errors.length ? 'dead' : r.read[0]); }
  assert.deepEqual(seen, ['dead', 'finland-hill', 'talbot-lotus', 'dead'], 'the others have their turn first');
  assert.deepEqual((await at(5000)).changed, [], 'a try that fails again changes nothing');
  // the id is in one container, the sounds in another
  const two = zip([['x/Talbot_P.utoc', '..Vehicles\0TalbotLotus\0BC_TalbotLotus.uasset\0..'], ['x/TalbotAudio_P.utoc', '..Sounds\0BC_Horn.uasset\0..']]);
  assert.deepEqual((await packageIds('f', two.length, { get: web({ f: two }) })).cars, ['TalbotLotus']);
  // the admin hides it while its new version is being read
  const next = { ...STAGE, version: '2', download: { ...STAGE.download, sha256: SHA('v2') } }, slow = web(library(next));
  const during = async (u, o) => { if (String(u).endsWith('.zip')) await call('/api/admin/poolmods/finland-hill', { admin: true, body: { action: 'hide' } }); return slow(u, o); };
  assert.deepEqual((await syncOnce(env, 6000, { get: during })).read, ['finland-hill']);
  const row = (await poolRows(env)).find((r) => r.ref === 'finland-hill');
  assert.deepEqual([row.status, row.version], ['hidden', '2']);
});

test('a car keeps the name its events know it by, never one of the game\'s own; for supporters only is said of a car too', async () => {
  const { env, call, events } = setup(), own = CARS[0].name, twin = { ...CAR, name: own };
  await syncLibrary(env, 1000, { get: web(library(twin)) });
  await call('/api/pool/run', { me: 1, body: run({ stageId: 'WelesS4HafrenSouthFullForward', car: 'Talbot Lotus Gr.4', carId: 'TalbotLotus', carPak: 'Talbot_P' }) });
  const names = async () => (await events()).modCars.map((c) => c.name);
  assert.deepEqual(await names(), [`${own} (mod)`]);
  assert.equal(modCar(own), null, 'an event in the game\'s own car stays in that one');
  await syncLibrary(env, 2000, { get: web(library({ ...CAR, name: 'Talbot Sunbeam Lotus', access: 'members' })) });
  assert.equal((await call('/api/community')).data.categories.flatMap((c) => c.items).find((x) => x.install === 'launcher').name, 'Talbot Sunbeam Lotus');
  assert.deepEqual((await events()).modCars.map((c) => [c.name, c.members]), [[`${own} (mod)`, true]]);
  // off the library: in no new event, known to those there are
  await syncLibrary(env, 3000, { get: web(library(STAGE)) });
  assert.deepEqual([await names(), modCar(`${own} (mod)`).id], [[], 'TalbotLotus']);
});

test('a new stage of a mod that is in the pool joins it too; a new version\'s container is the same mod; a taken name waits for the admin', async () => {
  const { env, db, call, events } = setup();
  await syncLibrary(env, 1000, { get: web(library(STAGE)) });
  const more = run({ track: 'Hill Night', stageId: 'HillNightFullForward', pak: 'Hill_P', ids: ['HillNightFullForward', 'NeverDrivenFullForward'], points: road(8) });
  assert.deepEqual((await call('/api/pool/run', { me: 1, body: more })).data.stage, { name: 'Hill Night', listed: true });
  assert.deepEqual([(await poolRows(env))[0].stages.map((s) => s.stageId).slice(3), db.prepare("SELECT COUNT(*) AS n FROM routes WHERE track = 'Hill Night'").get().n],
    [['HillNightFullForward'], 1], 'the one driven only');
  const at = (me, o) => call('/api/pool/run', { me, body: run({ track: 'Alps Col', stageId: 'AlpsColFullForward', pak: 'AlpsCol_1_P', ids: ['AlpsColFullForward'], ...o }) });
  assert.equal((await at(1)).data.stage, undefined);
  await call('/api/admin/poolmods/x-alpscol', { admin: true, body: { action: 'list', author_url: 'https://www.patreon.com/bea' } });
  assert.equal((await at(2, { track: 'Alps Col 2', stageId: 'AlpsColTwoFullForward', pak: 'AlpsCol_2_P', ids: ['AlpsColTwoFullForward'], points: road(4) })).data.stage.listed, true);
  const found = (await poolRows(env)).filter((r) => r.source === 'found');
  assert.deepEqual(found.map((r) => [r.ref, r.paks, r.stages.map((s) => s.stageId)]), [['x-alpscol', ['AlpsCol_1_P', 'AlpsCol_2_P'], ['AlpsColFullForward', 'AlpsColTwoFullForward']]]);
  assert.deepEqual((await events()).rallies.find((r) => r.name === 'Alps Col').stages.map((s) => s.track), ['Alps Col', 'Alps Col 2']);
  assert.equal((await at(3, { stageId: 'CopyFullForward', pak: 'Copy_P', ids: ['CopyFullForward'], points: road(9) })).data.stage, undefined, 'another mod, only in a game');
  assert.equal((await poolRows(env)).find((r) => r.ref === 'x-copy').status, 'waiting');
});

test('the admin puts one in: with the road most of its drivers agree on, never a banned one\'s', async () => {
  const { env, db, call } = setup(), at = (me, o) => call('/api/pool/run', { me, body: run({ track: 'Lone', stageId: 'LoneFullForward', pak: 'Fuck_Lone_P', ids: ['LoneFullForward', 'OtherFullForward'], ...o }) });
  await at(1); await at(2);                                // (its file's name has a bad word in it: it waits for the admin)
  await at(3, { track: 'Another Road', points: road(4) });
  await at(4, { track: 'Cheat', points: road(5) });
  db.prepare('UPDATE players SET banned = 1 WHERE steam_id = ?').run(sid(4));
  const r = await call('/api/admin/poolmods/x-fuck-lone', { admin: true, body: { action: 'list', title: 'Lone', author_url: 'https://www.patreon.com/bea', stages: [{ stageId: 'LoneFullForward', name: 'Lone' }] } });
  assert.equal(r.data.status, 'listed', JSON.stringify(r.data));
  assert.deepEqual(db.prepare("SELECT track, contributed_by FROM routes WHERE stage_id = 'LoneFullForward'").all().map((x) => ({ ...x })), [{ track: 'Lone', contributed_by: sid(2) }]);
  assert.deepEqual((await poolRows(env))[0].stages.map((s) => s.stageId), ['LoneFullForward'], 'the line taken out of its list: not one of its stages');
});

test('found in drivers\' games first, then in the library: one mod, its events go on', async () => {
  const { env, call, items, events } = setup();
  const found = (o) => call('/api/pool/run', { me: 1, body: run({ stageId: 'WelesS4HafrenSouthFullForward', car: 'Talbot Lotus Gr.4', carId: 'TalbotLotus', carPak: 'MyTalbot_P', ...o }) });
  await found();
  await call('/api/admin/poolmods/x-mytalbot', { admin: true, body: { action: 'list', title: 'Sunbeam', author_url: 'https://www.patreon.com/bea' } });
  await call('/api/pool/run', { me: 1, body: run({ track: 'Finland Hill', stageId: 'RallyHillFullForward', pak: 'HillEarly_P', ids: ['RallyHillFullForward'] }) });
  await call('/api/admin/poolmods/x-hillearly', { admin: true, body: { action: 'list', access: 'members', author_url: 'https://www.patreon.com/bea' } });
  assert.deepEqual([(await events()).modCars.map((c) => c.name), (await items()).length], [['Sunbeam'], 2]);
  await syncLibrary(env, Date.now() + 1000, { get: web(library(STAGE, CAR)) });
  assert.deepEqual((await items()).map((x) => [x.id, x.members]).sort(), [[poolId('finland-hill'), undefined], [poolId('talbot-lotus'), undefined]], 'once, and no longer only for supporters');
  assert.deepEqual((await events()).modCars.map((c) => [c.name, c.id, c.requires]), [['Sunbeam', 'TalbotLotus', poolId('talbot-lotus')]], 'under the name its events have');
  assert.equal((await events()).rallies.find((r) => r.name === 'Finland').stages[0].requires, poolId('finland-hill'));
});

test("Tossa de Mar is ACR Launcher's now (28 Dec 2026): its names, roads, stars and events go with it, and what the library changes comes in by itself", async () => {
  const { env, db, call, items, events } = setup();
  const PAK = 'tossasantfeliu_P', utoc = (...ids) => Buffer.from(ids.map((x) => `..DT_Pacenote${x}\0`).join('')), pack = (...ids) => zip([[`x/${PAK}.utoc`, utoc(...ids)], [`x/${PAK}.ucas`, Buffer.alloc(1e6), true]]);
  const SIX = { WrcgTossaFull: 'Les 365 Corbes', WrcgTossaRFull: 'Invers', WrcgTossaNord: 'Tram Nord', WrcgTossaPenya: 'Penya-segats', WrcgTossaSud: 'Tram Sud', WrcgTossaPujada: 'Pujada de Tossa' };
  for (const [id, n] of Object.entries(SIX)) db.prepare("INSERT INTO routes (track, points, length, updated, stage_id, contributed_by) VALUES (?, ?, 8000, 0, ?, 'someone')").run(`Costa Brava ${n}`, JSON.stringify(road()), id);
  // (two drivers' stars on our own entry, and a time's files)
  for (const [i, n] of [[1, 5], [2, 4]]) db.prepare("INSERT INTO item_votes (item, steam_id, stars, created) VALUES ('palahi-tossa-full', ?, ?, 0)").run(sid(i), n);
  db.prepare("INSERT INTO item_stars (item, votes, stars_sum) VALUES ('palahi-tossa-full', 2, 9)").run();
  db.prepare("INSERT INTO run_files (kind, id, stage, steam_id, part, item, files, created) VALUES ('event', 1, 0, ?, 'stage', 'palahi-tossa-full', 'x', 0)").run(sid(1));
  const sql = readFileSync(new URL('../migrations/0120_tossa_launcher.sql', import.meta.url), 'utf8');
  db.exec(sql); db.exec(sql);
  await modsChanged(env);
  const id = poolId('tossa-sant-feliu');
  assert.deepEqual(db.prepare('SELECT item, votes, stars_sum FROM item_stars').all().map((r) => ({ ...r })), [{ item: id, votes: 2, stars_sum: 9 }]);
  assert.deepEqual([db.prepare('SELECT COUNT(*) AS n FROM item_votes WHERE item = ?').get(id).n, db.prepare('SELECT item FROM run_files').get().item], [2, id]);
  // in DOWNLOADS: ACR Launcher's, no file of ours; in the event form and the templates with the names it had
  const [it] = await items();
  assert.deepEqual([it.id, it.name, it.author, it.location, it.install, it.library, it.version, it.stages.length, it.package], [id, 'Tossa de Mar / Sant Feliu', 'Albert Palahí', 'Costa Brava', 'launcher', true, '0.9.8', 6, undefined]);
  assert.deepEqual(it.countries.map((c) => c.code), ['es']);
  const costa = async () => (await events()).rallies.find((r) => r.name === 'Costa Brava');
  assert.deepEqual((await costa()).stages.map((s) => [s.stageId, s.requires, s.minApp]).sort(), Object.keys(SIX).map((x) => [x, id, MODS_APP]).sort());
  assert.ok((await costa()).stages.some((s) => s.name === 'Tossa - Sant Feliu (Les 365 Corbes)'));
  const all = (await env.DB.prepare('SELECT track, stage_id, length FROM routes').all()).results;
  const lists = async () => (await unzip(templateXlsx(catalog((await env.DB.prepare('SELECT track, stage_id, length FROM routes').all()).results), 'rally', { now: Date.now() })))['xl/worksheets/sheet3.xml'];
  assert.match(new TextDecoder().decode(await lists()), /Costa Brava: Tossa - Sant Feliu \(Les 365 Corbes\)/);
  assert.equal(all.length, 6);
  assert.match((await call('/api/mods')).data.shelf ? JSON.stringify((await call('/api/mods')).data) : '', /tossa-sant-feliu|Tossa de Mar/);
  // the library as it is today: nothing to change, no package read
  const OLD = { id: 'tossa-sant-feliu', name: 'Costa Brava - Tossa de Mar / Sant Feliu', author: 'Albert Palahí', author_url: 'https://www.patreon.com/AlbertPalahi', kind: 'stage', version: '0.9.8', description: 'Tarmac road on the Costa Brava in Spain: 6 variants, from 7.7 to 19.9 km.',
    image: 'images/tossa-sant-feliu-plate.jpg', page: '', paks: [PAK], download: { url: FILES + 'tossa.zip', file: 'tossa.zip', size: 2382536687, sha256: '246ab4069dd887e8d872180f067a775d08114f5c9eff1061c0817d32066d4ea1' } };
  const same = await syncLibrary(env, 1000, { get: web({ [LAUNCHER.library]: { version: 1, mods: [OLD] } }) });
  assert.deepEqual([same.listed, same.added, same.changed, same.gone, same.read, same.errors], [1, [], [], [], [], []]);
  // a new version, with one more stage: said here, the old names kept, its roads asked for again
  const b = pack(...Object.keys(SIX), 'WrcgTossaNit'), v1 = { ...OLD, version: '1.0', description: 'Now with seven.', download: dl('tossa.zip', b) };
  const up = await syncLibrary(env, 2000, { get: web({ [LAUNCHER.library]: { version: 1, mods: [v1] }, [FILES + 'tossa.zip']: b }) });
  assert.deepEqual([up.changed, up.read, up.errors], [['tossa-sant-feliu'], ['tossa-sant-feliu'], []]);
  const [now] = await items();
  assert.deepEqual([now.id, now.version, now.about, now.stages.length, now.stages[0].name], [id, '1.0', 'Now with seven.', 7, 'Tossa - Sant Feliu (Les 365 Corbes)']);
  assert.ok((await poolRows(env))[0].roads, 'another road, perhaps: the drivers\' runs say');
  assert.equal((await costa()).stages.length, 6, 'the new stage: from the first clean run on it');
  db.prepare("INSERT INTO routes (track, points, length, updated, stage_id, contributed_by) VALUES ('Costa Brava Nit', ?, 5000, 0, 'WrcgTossaNit', 'someone')").run(JSON.stringify(road(1)));
  await modsChanged(env);
  assert.equal((await costa()).stages.length, 7);
  assert.match(new TextDecoder().decode(await lists()), /Costa Brava: [^<]*Nit/);
});
