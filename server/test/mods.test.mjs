// The drivers' mods (src/mods.js, src/modset.js, src/modfile.js, the /mods page): what the form takes, what the browser
// reads of a file, and one from end to end on a real SQLite (test/faked1.mjs): sent, looked at, published, in the app's
// catalogue, rated, reported, changed, then in an online event, taken back; before any of it, every stage of it driven by
// its sender.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import worker from '../src/index.js';
import { checkMod, fileUrl, freshMods, itemId, MOD, modsChanged, placeOf, toDrive } from '../src/mods.js';
import { clearMods, eventModCars, modCar, modOfStage, modsAt, MODS_APP, modsUnknown, stageLike } from '../src/modset.js';
import { modFileJs, TC_OWN, TC_TAKEN } from '../src/modfile.js';
import { modsPage } from '../src/modspage.js';
import { modSendPage } from '../src/modsendpage.js';
import { tidy } from '../src/modcheck.js';
import { checkEarth, placeJs, thinLine } from '../src/modmap.js';
import { EARTH, earthJs } from '../src/earth.js';
import { labMapPage } from '../src/labmap.js';
import { importEvents, parseCsv, templateXlsx } from '../src/eventsheet.js';
import { unzip } from '../src/xlsx.js';
import { adminPage } from '../src/adminpage.js';
import { catalog, checkEvent, siteCatalog, COMMUNITY_EVENTS_NEWEST, olderApp } from '../src/leagues.js';
import { eventOut, rallyPool, routesRows } from '../src/leaguesapi.js';
import { anyCar, carByName, CARS } from '../src/cars.js';
import { COMMUNITY } from '../src/community.js';
import { menuName } from '../src/stages.js';
import { stageParts } from '../src/conditions.js';
import { zip } from './zips.mjs';
import { fakeD1, sid } from './faked1.mjs';

const JPEG = new Uint8Array([0xff, 0xd8, 0xff, 0xe0, 0, 16, 74, 70, 73, 70, 0, 1, 2, 3, 4, 5]);
const SHOT = 'data:image/jpeg;base64,' + Buffer.from(JPEG).toString('base64');
const SHA = (s) => createHash('sha256').update(s).digest('hex');
const FILE = { name: 'HillRoad_1.0.zip', size: 250e6, sha256: SHA('one') };
const ID = 'HillRoadFullForward', ID2 = 'HillRoadFullReverse';
const TRACK = { kind: 'track', title: 'Hill Road', author: 'Ann', version: '1.0', location: 'Scotland', surface: 'Gravel', description: 'Fast.\n\nNarrow.',
  link: 'https://github.com/a/b/releases/download/v1/HillRoad_1.0.zip', file: FILE, rights: true, shot: SHOT,
  stages: [{ stageId: ID, name: 'Hill Road' }, { stageId: ID2, name: 'Hill Road Reverse' }] };
const CAR = { kind: 'car', title: 'Skoda 130 RS', author: 'Ben', version: '0.9', link: 'https://www.overtake.gg/downloads/skoda.99/', description: '',
  file: { name: 'Skoda.zip', size: 90e6, sha256: SHA('car') }, rights: true, shot: SHOT };

test('what the form takes', () => {
  const c = checkMod(TRACK);
  assert.ok(!c.error, c.error);
  assert.deepEqual([c.value.kind, c.value.location, c.value.surface, c.value.stages.length, c.value.sha256, c.value.car], ['track', 'Scotland', 'Gravel', 2, FILE.sha256, null]);
  assert.deepEqual(checkMod(CAR).value.car, { id: null, telemetry: null }, 'its id and name: from its sender\'s run');
  assert.match(checkMod({ ...TRACK, kind: 'other' }).error, /stage or car/, 'nothing else');
  const bad = { kind: { kind: 'virus' }, name: { title: 'x' }, author: { author: '' }, version: { version: '1/0' }, build: { build: 'latest' },
    'no link': { link: '' }, http: { link: 'http://x.com/a.zip' }, script: { link: 'javascript:alert(1)' }, 'a password in it': { link: 'https://a:b@x.com/a.zip' },
    'no file': { file: null }, 'no checksum': { file: { ...FILE, sha256: 'abc' } }, 'a program': { file: { ...FILE, name: 'setup.exe' } }, 'too big': { file: { ...FILE, size: 1e12 } },
    'no place': { location: '' }, 'a place that breaks the lists': { location: 'A · B' }, surface: { surface: 'Lava' }, 'no stages': { stages: [] },
    'a stage\'s id': { stages: [{ stageId: '../x', name: 'Hill' }] }, 'a stage\'s name': { stages: [{ stageId: ID, name: '' }] },
    'the game\'s own stage': { stages: [{ stageId: 'WelesS4HafrenSouthFullForward', name: 'Hafren' }] },
    'one of the catalogue\'s': { stages: [{ stageId: 'AcrXsThi04FullForward', name: 'Thi' }] },
    'twice the same': { stages: [{ stageId: ID, name: 'Hill' }, { stageId: ID.toLowerCase(), name: 'Hill 2' }] },
    'too many': { stages: Array.from({ length: MOD.stages + 1 }, (_, i) => ({ stageId: 'Hill' + i, name: 'Hill ' + i })) },
    'a long story': { description: 'x'.repeat(MOD.description + 1) } };
  for (const [why, b] of Object.entries(bad)) assert.ok(checkMod({ ...TRACK, ...b }).error, why);
  assert.ok(checkMod({ ...CAR, car: { id: CARS[0].id } }).error, 'a car of the game\'s own');
  assert.ok(checkMod({ ...CAR, title: CARS[0].name }).error, 'its name');
  assert.deepEqual(checkMod({ ...CAR, car: { cls: 'WR EVO1' } }).value.car, { id: null, telemetry: null }, 'nobody picks its class');
  assert.ok(checkMod(null).error);
  assert.deepEqual([placeOf('Scotland'), placeOf('wales'), placeOf(null)], ['Scotland', 'wales (mods)', null]);
});

test('the links the app downloads itself, and the ones that are a page', () => {
  for (const [link, to] of [['https://github.com/a/b/releases/download/v1/H.zip', true], ['https://drive.google.com/file/d/1AbCdEfGhIjKlMnOp/view', true],
    ['https://example.com/files/Hill.7z', true], ['https://example.com/files/Hill.tcacr?x=1', true], ['https://www.overtake.gg/downloads/h.1/', false],
    ['https://www.mediafire.com/file/x/H.7z', false], ['https://github.com/a/b/blob/main/H.7z', false], ['https://mega.nz/file/a#k', false],
    ['http://example.com/H.zip', false], ['nonsense', false]]) assert.equal(!!fileUrl(link), to, link);
});

// ------------------------------------------------------------------ what the browser reads of a file
const F = new Function(modFileJs() + ';return {sha256,fileSha,zipList,lookInside,tcId}')();
const file = (name, bytes) => new File([bytes], name);

test('its checksum, a piece at a time, is SHA-256', async () => {
  for (const n of [0, 1, 55, 56, 63, 64, 65, 119, 120, 128, 9999]) {
    const b = Buffer.from(Array.from({ length: n }, (_, i) => (i * 31 + n) & 255)), h = F.sha256();
    for (let o = 0; o < n; o += 37) h.update(new Uint8Array(b.subarray(o, o + 37)));
    assert.equal(h.hex(), SHA(b), n + ' bytes');
  }
  const big = Buffer.alloc(9 * 1048576, 7);                 // (more than two of its 4 MB pieces)
  let last = 0;
  assert.equal(await F.fileSha(file('a.zip', big), (x) => { assert.ok(x > last); last = x; }), SHA(big));
  assert.equal(last, 1);
  await assert.rejects(F.fileSha(file('a.zip', big), null, () => true), 'another file picked: this one is dropped');
});

test('what is in it: the stages by their pace notes, a car, a .tcacr, not a mod at all', async () => {
  const notes = Buffer.from('xx/Game/DT_PacenoteHillRoadForward\0..DT_PacenoteHillRoadReverse\0..DT_PacenoteHillRoadForward\0');
  for (const store of [false, true]) {
    const i = await F.lookInside(file('H.zip', zip([['Mod/HillRoad_P.utoc', notes], ['Mod/HillRoad_P.ucas', 'c'], ['Mod/HillRoad_P.pak', 'p'], ['readme.txt', 'hi']], { store })));
    assert.deepEqual(i, { read: true, game: true, stages: [{ stageId: 'HillRoadForward', name: '' }, { stageId: 'HillRoadReverse', name: '' }], kind: 'track', twice: false, packed: false, entry: 'none' });
  }
  const cars = Buffer.concat([Buffer.from('....'), Buffer.from('299ea20659695f3600000001', 'hex'), Buffer.from('....')]);
  assert.equal((await F.lookInside(file('C.zip', zip([['C_P.utoc', cars], ['C_P.ucas', 'c'], ['C_P.pak', 'p']])))).kind, 'car');
  assert.equal((await F.lookInside(file('T.zip', zip([['4K/T_P.pak', 'a'], ['2K/T_P.pak', 'b']])))).twice, true);
  assert.equal((await F.lookInside(file('R.zip', zip([['readme.txt', 'hi']])))).game, false);
  assert.equal((await F.lookInside(file('N.zip', Buffer.from('not a zip at all, long enough to look for one')))).game, false);
  assert.equal((await F.lookInside(file('S.7z', Buffer.from('7z')))).read, false);
  // an ACR Builder stage: FullForward, and its entry the app's; with the tool's list in it, that list's
  const acrb = Buffer.from('xx DT_PacenoteAcrbSanMiguelLuintra..'), listed = Buffer.concat([Buffer.from('..'), Buffer.from('98a3c36f5f19023e00000001', 'hex')]);
  const one = await F.lookInside(file('L.zip', zip([['acrb_s_acrbsanmiguelluintra_P.utoc', acrb], ['acrb_s_acrbsanmiguelluintra_P.ucas', 'c']])));
  assert.deepEqual([one.stages[0].stageId, one.entry, one.packed], ['AcrbSanMiguelLuintraFullForward', 'app', false]);
  const rev = await F.lookInside(file('O.zip', zip([['acrb_s_o_P.utoc', 'DT_PacenoteAcrbOlympusRallyReverse.'], ['acrb_s_o_P.ucas', 'c']])));
  assert.deepEqual([rev.stages[0].stageId, tidy([{ stageId: 'AcrbOlympusRallyReverse' }])[0].stageId], ['AcrbOlympusRallyReverseFullForward', 'AcrbOlympusRallyReverseFullForward'], 'its name, no direction');
  const two = await F.lookInside(file('L.zip', zip([['acrb_s_x_P.utoc', acrb], ['zz_acrb_registry_9999_P.utoc', listed], ['zz_acrb_registry_9999_P.ucas', '..AcrbSanMiguelLuintraFullForward..']])));
  assert.deepEqual([two.stages[0].stageId, two.entry], ['AcrbSanMiguelLuintraFullForward', 'list']);
  // worldlaps: its list says WLU_4PuertasForward, its pace notes WL_WLU_4Puertas (the game reports the list's: 30 Dec 2026)
  const wl = await F.lookInside(file('4.zip', zip([['w/worldlaps_u_4puertas_P.utoc', 'DT_PacenoteWL_WLU_4Puertas.'], ['w/worldlaps_menu_999_P.utoc', listed], ['w/worldlaps_menu_999_P.ucas', '..WLU_4PuertasForwardWLU_TeldeForward..']])));
  assert.deepEqual([wl.stages[0].stageId, wl.entry], ['WLU_4PuertasForward', 'list']);
  // ACR Map Generator: a variant's notes named by its end alone, and ...Forward where its list has ...FullForward (Goesselsberg, 30 Dec 2026)
  const G = 'AcrMgHillSS1', ends = ['_half1', '_half1_reverse', '_reverse'];
  const mg = (list) => F.lookInside(file('G.zip', zip([['zz_hill_registry_1_P.utoc', listed], ['zz_hill_registry_1_P.ucas', list],
    ['zz_hill_s_P.utoc', `05KRZ9HYVFOTTKX82711CHLY5.umap\0${G}.umap\0${G}ServicePark.umap\0DT_Pacenote${G}Forward.uasset\0${ends.map((e) => `DT_Pacenote${e}.uasset\0`).join('')}`]])));
  assert.deepEqual((await mg(`..${G}_reverse${G}FullForward${G}_half1_reverse${G}_half1..`)).stages.map((s) => s.stageId), [G + 'FullForward', ...ends.map((e) => G + e)]);
  assert.deepEqual((await mg(`..${G}Forward${G}_reverse..`)).stages[0].stageId, G + 'Forward', 'a list that has it so: as it is');
  // Windows' own packing over 2 GB (Deflate64)
  const z = zip([['A_P.utoc', acrb], ['A_P.ucas', 'c']], { store: true }), at = z.indexOf(Buffer.from([0x50, 0x4b, 1, 2]));
  z.writeUInt16LE(9, at + 10);
  assert.equal((await F.lookInside(file('D.zip', z))).packed, true);
  // the id the app gives a .tcacr's stage (client tcstage.stage_id's own answers)
  const json = '{"schema": "acrxs/stage-ir", "name": "Hill Road"}';
  const t = await F.lookInside(file('H.tcacr', zip([['stage/stage.json', json]])));
  assert.deepEqual(t.stages, [{ stageId: 'AcrXsMo08x9b28d5f0FullForward', name: 'Hill Road' }]);
  assert.equal(F.tcId(SHA('a')), 'AcrXsPo20xca978112');
  assert.equal(F.tcId(SHA('hello')), 'AcrXsYk41x2cf24dba');
  assert.deepEqual([TC_TAKEN, Object.keys(TC_OWN).length], [['Ln', 'Pt', 'Th', 'Uz'], 7]);
  // pace notes named without the direction (the Cévennes, 27 Dec 2026): the id from the mod's own stage list, else FullForward, ACR Builder's one way
  const bare = (list) => F.lookInside(file('C.zip', zip([['acrb_s_x_P.utoc', 'x DT_PacenoteAcrbSumene\0'], ['zz_acrb_registry_9999_P.ucas', list]])));
  assert.deepEqual((await bare('AcrbSumeneFullForwardAcrbSumene')).stages.map((s) => s.stageId), ['AcrbSumeneFullForward']);
  assert.deepEqual((await bare('AcrbSumene')).stages.map((s) => s.stageId), ['AcrbSumeneFullForward']);
});

// ------------------------------------------------------------------ the API, through the router
const ADMIN = 'k'.repeat(40);
function setup() {
  clearMods();
  const { env, db } = fakeD1({ ADMIN_KEY: ADMIN, SITE_URL: 'https://acrdaily.com' });
  const token = (i) => String(i).repeat(64).slice(0, 64);
  for (let i = 1; i <= 5; i++) {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'Driver ' + i);
    db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(SHA(token(i)), sid(i));
  }
  db.prepare('UPDATE players SET banned = 1 WHERE steam_id = ?').run(sid(5));
  const call = async (path, { me = 0, admin = false, body, app = '0.2.33', from = null } = {}) => {
    const r = await worker.fetch(new Request('https://acrdaily.com' + path, { method: body === undefined ? 'GET' : 'POST', redirect: 'manual',
      headers: { 'Content-Type': 'application/json', 'User-Agent': `ACR-Daily/${app} public`, ...(me && !from ? { Authorization: 'Bearer ' + token(me) } : {}),
        ...(from ? { Cookie: 'acr_session=' + token(me), Origin: from } : {}), ...(admin ? { Authorization: 'Bearer ' + ADMIN } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body) }), env, { waitUntil() {} });
    const type = r.headers.get('Content-Type') || '';
    return { status: r.status, to: r.headers.get('Location'), headers: r.headers, data: /json/.test(type) ? await r.json() : new Uint8Array(await r.arrayBuffer()) };
  };
  return { env, db, call, notices: (i) => db.prepare('SELECT body, ref FROM messages WHERE to_id = ? ORDER BY id').all(sid(i)) };
}
const inApp = async (call, app, me = 0) => (await call('/api/community', { app, me })).data.categories.flatMap((c) => c.items.map((it) => ({ ...it, cat: c.id }))).filter((it) => it.mod);

// ~6 km, another road for each stage; the clean run the app sends of one
const road = (n = 0) => Array.from({ length: 400 }, (_, k) => [k * 15 + n * 5000, Math.sin(k / 30) * 200]);
const run = (o = {}) => ({ sha256: FILE.sha256, track: 'Hill Road: Full', stageId: ID, car: 'Lancia Rally 037 Evo2', carId: 'LanciaRally037Evo2', clockMs: 260000, points: road(), ...o });
/** A stage mod's every stage driven by its sender, once; a car: once. -> the last answer */
async function driveAll(call, id, b, me = 1) {
  let r;
  for (const [i, s] of (b.stages || [{}]).entries()) {
    r = await call(`/api/mods/${id}/run`, { me, body: run({ sha256: b.file.sha256, points: road(i),
      ...(b.kind === 'car' ? { car: 'Skoda 130 RS Gr2', carId: 'Skoda130RS', stageId: 'WelesS4HafrenSouthFullForward', track: 'Galles Hafren South' } : { stageId: s.stageId, track: 'GB ' + s.name }) }) });
    assert.equal(r.status, 200, JSON.stringify(r.data));
  }
  return r.data;
}
const up = (call, id) => call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } });

test('sent, driven, published, in the app, rated and written about, reported; the sender told', async () => {
  const { call, notices } = setup();
  assert.equal((await call('/api/mods', { body: TRACK })).status, 401);
  assert.equal((await call('/api/mods', { me: 5, body: TRACK })).status, 403, 'banned');
  assert.equal((await call('/api/mods', { me: 1, body: { ...TRACK, rights: false } })).status, 422, 'the box');
  assert.equal((await call('/api/mods', { me: 1, body: { ...TRACK, shot: '' } })).status, 400);
  const r = await call('/api/mods', { me: 1, body: TRACK }), id = r.data.id;
  assert.deepEqual([r.status, r.data.status], [200, 'pending'], JSON.stringify(r.data));
  assert.equal((await call('/api/admin/mods', { admin: true })).data.mods.length, 1, 'a stage: the admin\'s turn at once');
  assert.equal((await driveAll(call, id, TRACK)).ready, true);

  // waiting: nobody else sees it, neither here nor in the app
  assert.deepEqual((await call('/api/mods')).data.mods, []);
  assert.deepEqual([(await call(`/api/mods/${id}/shot`)).status, (await call(`/api/mods/${id}/go`)).status], [404, 404]);
  assert.deepEqual(await inApp(call), []);
  assert.equal((await call('/api/mods/mine', { me: 1 })).data.mods[0].status, 'pending');
  assert.equal((await call('/api/admin/mods')).status, 403);
  const wait = (await call('/api/admin/mods', { admin: true })).data.mods;
  assert.deepEqual(wait.map((m) => [m.id, m.file.sha256, m.direct]), [[id, FILE.sha256, true]]);
  assert.deepEqual(wait[0].runs.map((x) => [x.stageId, x.name, x.track, x.clockMs, x.length > 5000]), [[ID, 'Hill Road', 'GB Hill Road', 260000, true], [ID2, 'Hill Road Reverse', 'GB Hill Road Reverse', 260000, true]]);
  assert.equal((await call(`/api/admin/mods/${id}/shot`, { admin: true })).status, 200);

  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } })).data.status, 'published');
  assert.deepEqual(notices(1).map((n) => n.ref), ['mod:' + id]);
  assert.match(notices(1)[0].body, /^Your mod Hill Road is published/);
  const [m] = (await call('/api/mods')).data.mods;
  assert.deepEqual([m.title, m.by.name, m.direct, m.rally, m.stages.length], ['Hill Road', 'Driver 1', true, true, 2]);
  assert.deepEqual([...(await call(new URL(m.shot).pathname)).data], [...JPEG]);

  // the app's: an item among the tracks, installed from the author's link through our count, checked by its checksum
  const [it] = await inApp(call);
  assert.deepEqual([it.id, it.cat, it.name, it.group, it.author], [itemId(id), 'tracks', 'Hill Road', itemId(id), 'Ann']);
  assert.deepEqual(it.package, { version: '1.0', mod: true, files: [], zip: { name: FILE.name, size: FILE.size, sha256: FILE.sha256, page: TRACK.link,
    url: `https://acrdaily.com/api/mods/${id}/go?direct=1` } });
  assert.equal(it.image, `https://acrdaily.com${new URL(m.shot).pathname}?v=${new URL(m.shot).searchParams.get('v')}`);
  assert.deepEqual([it.mod.id, it.mod.votes, it.mod.sender], [id, 0, 'Driver 1']);
  assert.deepEqual(await inApp(call, '0.2.29'), [], 'an app that can\'t install one is not told of it');
  const go = await call(`/api/mods/${id}/go?direct=1`);
  assert.deepEqual([go.status, go.to], [302, TRACK.link]);
  assert.equal((await call('/api/mods')).data.mods[0].clicks, 1);

  // the stars, with words or without
  assert.equal((await call(`/api/mods/${id}/vote`, { me: 1, body: { stars: 5 } })).status, 403, 'not my own');
  assert.equal((await call(`/api/mods/${id}/vote`, { body: { stars: 5 } })).status, 401);
  assert.equal((await call(`/api/mods/${id}/vote`, { me: 2, body: { stars: 6 } })).status, 400);
  assert.equal((await call(`/api/mods/${id}/vote`, { me: 2, from: 'https://evil.example', body: { stars: 1 } })).status, 403, 'from this site only');
  assert.deepEqual((await call(`/api/mods/${id}/vote`, { me: 2, body: { stars: 5, text: 'Lovely <b>jumps</b>.' } })).data, { votes: 1, stars: 5, mine: 5 });
  assert.deepEqual((await call(`/api/mods/${id}/vote`, { me: 3, body: { stars: 2 } })).data, { votes: 2, stars: 3.5, mine: 2 });
  assert.deepEqual((await call(`/api/mods/${id}/vote`, { me: 2, body: { stars: 4 } })).data, { votes: 2, stars: 3, mine: 4 });
  const rev = (await call(`/api/mods/${id}/reviews`)).data.reviews;
  assert.deepEqual(rev.map((x) => [x.by.name, x.stars, x.text]), [['Driver 2', 4, 'Lovely <b>jumps</b>.']], 'the words stay when only the stars change');
  assert.deepEqual([(await call('/api/mods', { me: 2 })).data.mods[0].mine, (await call('/api/mods', { me: 2 })).data.mods[0].mineText], [4, 'Lovely <b>jumps</b>.']);
  assert.deepEqual((await call(`/api/mods/${id}/vote`, { me: 3, body: { stars: 0 } })).data, { votes: 1, stars: 4, mine: 0 });
  await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'unreview', steamId: sid(2) } });
  assert.deepEqual((await call(`/api/mods/${id}/reviews`)).data.reviews, []);

  // reported: once a driver; the admin sees why, looks, and puts it right
  for (const [who, reason] of [[2, 'changed'], [2, 'link'], [3, 'broken']]) assert.equal((await call(`/api/mods/${id}/flag`, { me: who, body: { reason } })).status, 200);
  const [fl] = (await call('/api/admin/mods?status=flagged', { admin: true })).data.mods;
  assert.deepEqual([fl.flags, fl.reasons], [2, { changed: 1, broken: 1 }]);
  await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'clear' } });
  assert.deepEqual((await call('/api/admin/mods?status=flagged', { admin: true })).data.mods, []);
  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'hide', note: 'The link is dead.' } })).data.status, 'hidden');
  assert.deepEqual([(await call('/api/mods')).data.mods.length, (await inApp(call)).length], [0, 0]);
  assert.match(notices(1).at(-1).body, /taken off the mods page: The link is dead\./);
});

test('a new version waits while the one that is up stays; turned down or published; never another one\'s stage', async () => {
  const { call, notices } = setup();
  const id = (await call('/api/mods', { me: 1, body: TRACK })).data.id;
  await driveAll(call, id, TRACK);
  await up(call, id);
  const file2 = { name: 'HillRoad_1.1.zip', size: 260e6, sha256: SHA('two') };
  assert.equal((await call(`/api/mods/${id}`, { me: 2, body: TRACK })).status, 404, 'not theirs');
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...TRACK, file: file2 } })).status, 422, 'another file, the same version');
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...CAR, version: '1.1' } })).status, 422, 'it stays a stage');
  const v2 = { ...TRACK, version: '1.1', file: file2, shot: undefined };
  const { round, ...sent2 } = (await call(`/api/mods/${id}`, { me: 1, body: v2 })).data;
  assert.ok(round.closes < round.answer);
  assert.deepEqual(sent2, { id, status: 'published', waiting: true,
    drive: { total: 2, done: 0, left: ['Hill Road', 'Hill Road Reverse'], ready: true } }, 'another file: with the admin at once');
  assert.equal((await inApp(call))[0].package.version, '1.0');
  assert.equal((await inApp(call, undefined, 2))[0].package.version, '1.0');
  const [mine] = await inApp(call, undefined, 1);
  assert.deepEqual([mine.id, mine.package.version, mine.package.zip.url, mine.mod.test.left.length], [itemId(id), '1.1', TRACK.link, 2], 'its sender gets the new one, from its own link');
  assert.deepEqual((await call('/api/admin/mods', { admin: true })).data.mods.map((m) => [m.id, m.check.say]), [[id, 'try']]);
  assert.equal((await call('/api/admin/mods?status=testing', { admin: true })).data.mods.length, 0);
  assert.equal((await up(call, id)).status, 409, 'not up without a run, its road or the admin\'s word');
  await driveAll(call, id, v2);
  assert.equal((await call('/api/mods/mine', { me: 1 })).data.mods[0].waiting, '1.1');
  assert.equal((await call('/api/admin/mods', { admin: true })).data.mods[0].next.sha256, file2.sha256);
  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'reject', note: 'It crashes.' } })).data.status, 'published');
  assert.match(notices(1).at(-1).body, /1\.1 was not published: 1\.0 stays: It crashes\./);
  assert.equal((await call('/api/admin/mods', { admin: true })).data.mods.length, 0);
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...v2, shot: SHOT } })).data.drive.ready, true, 'the same file sent again: its runs count');
  await up(call, id);
  const [it] = await inApp(call);
  assert.deepEqual([it.package.version, it.package.zip.sha256], ['1.1', file2.sha256]);
  assert.match(notices(1).at(-1).body, /1\.1 is published/);
  // the same stage or file again, by someone else
  assert.equal((await call('/api/mods', { me: 2, body: { ...TRACK, title: 'My Hill' } })).status, 409);
  assert.equal((await call('/api/mods', { me: 2, body: { ...TRACK, title: 'My Hill', file: file2, stages: [{ stageId: 'MyHillFullForward', name: 'My Hill' }] } })).status, 409);
  // at most five waiting
  for (let i = 0; i < MOD.waiting; i++) {
    const b = { ...TRACK, title: 'Hill ' + i, file: { ...FILE, sha256: SHA('n' + i) }, stages: [{ stageId: `Other${i}FullForward`, name: 'Hill' }] };
    assert.equal((await call('/api/mods', { me: 2, body: b })).status, 200);
  }
  assert.equal((await call('/api/mods', { me: 2, body: { ...TRACK, title: 'Hill 9', file: { ...FILE, sha256: SHA('n9') }, stages: [{ stageId: 'Other9FullForward', name: 'Hill' }] } })).status, 429);
});

test('its sender can drive every stage before it is up: 24 stages, 24 clean runs; a new file of theirs has to be', async () => {
  const { db, call } = setup();
  const file = { ...FILE, sha256: SHA('24') }, stages = Array.from({ length: 24 }, (_, i) => ({ stageId: `Ladder${String.fromCharCode(65 + i)}Forward`, name: `Ladder ${i + 1}` }));
  const b = { ...TRACK, title: 'Ladder', file, stages }, id = (await call('/api/mods', { me: 1, body: b })).data.id;
  const go = (i, o = {}, me = 1) => call(`/api/mods/${id}/run`, { me, body: run({ sha256: file.sha256, stageId: stages[i].stageId, track: 'GB Ladder ' + (i + 1), points: road(i), ...o }) });

  // its sender's app has it, from its own link, and nobody else's
  const [it] = await inApp(call, undefined, 1);
  assert.deepEqual([it.id, it.cat, it.image, it.package.zip.url, it.mod.test.total, it.mod.test.done, it.mod.test.left.length], [itemId(id), 'tracks', null, TRACK.link, 24, 0, 24]);
  assert.deepEqual([(await inApp(call, undefined, 2)).length, (await inApp(call)).length], [0, 0]);
  assert.deepEqual([(await call(`/api/mods/${id}/shot`, { me: 1 })).status, (await call(`/api/mods/${id}/shot`, { me: 2 })).status], [200, 404], 'its preview too');

  // what doesn't count
  assert.equal((await go(0, {}, 2)).status, 404, 'somebody else\'s run');
  assert.equal((await call(`/api/mods/${id}/run`, { body: run() })).status, 401);
  assert.equal((await go(0, { sha256: SHA('other') })).status, 409, 'with another file');
  assert.match((await go(0, { stageId: 'SomewhereElseForward' })).data.error, /the game calls that stage SomewhereElseForward/);
  assert.equal((await go(0, { stageId: null })).status, 422, 'a stage the save did not say');
  assert.match((await go(0, { points: [...road().slice(0, 100), ...road().slice(150)] })).data.error, /does not count: the route has a jump/);
  assert.match((await go(0, { track: 'Hill · 1' })).data.error, /events can't list a stage called that/);
  assert.equal((await call('/api/routes/contribute', { me: 2, body: run({ stageId: stages[0].stageId }) })).status, 422, 'nor as any stage\'s route');

  for (let i = 0; i < 23; i++) { const x = (await go(i)).data; assert.deepEqual([x.done, x.ready], [i + 1, false]); }
  let mine = (await call('/api/mods/mine', { me: 1 })).data.mods[0];
  assert.deepEqual([mine.status, mine.drive], ['pending', { total: 24, done: 23, left: ['Ladder 24'], ready: true }]);
  assert.equal((await go(3)).data.done, 23, 'a stage driven twice is one stage');

  // the save still had another stage in it (its road, its name): that one is to be driven again. Two stages the game calls the same: said
  const again = await go(23, { track: 'GB Ladder 7', points: road(6) });
  assert.deepEqual([again.data.stage, again.data.again, again.data.left], ['Ladder 24', 'Ladder 7', ['Ladder 7']]);
  assert.match((await go(6, { track: 'GB Ladder 7', points: road(20) })).data.error, /the game calls two of its stages GB Ladder 7/);
  assert.equal((await go(23)).data.left.length, 1);
  // (its card spelled that one Forward; the game itself says FullForward: from now on so does the card)
  const last = (await go(6, { stageId: 'LadderGFullForward' })).data;
  assert.deepEqual([last.ready, last.done, last.left], [true, 24, []]);
  mine = (await call('/api/mods/mine', { me: 1 })).data.mods[0];
  assert.deepEqual([mine.status, mine.stages[6].stageId], ['pending', 'LadderGFullForward']);
  assert.deepEqual((await go(0)).data.added, false, 'nothing more to drive');
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM routes').get().n, 0, 'no route before it is up');

  // the admin wants one again, then puts it up: its runs are its routes, all 24, never in the dailies
  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'redrive', stageId: stages[2].stageId, note: 'It ends early.' } })).data.status, 'testing');
  assert.deepEqual((await call('/api/mods/mine', { me: 1 })).data.mods[0].drive.left, ['Ladder 3']);
  assert.equal((await go(2)).data.ready, true);
  assert.equal((await up(call, id)).status, 200);
  assert.deepEqual({ ...db.prepare('SELECT COUNT(*) AS n, COUNT(DISTINCT stage_id) AS ids, MIN(contributed_by) AS who FROM routes').get() }, { n: 24, ids: 24, who: sid(1) });
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM pool WHERE track LIKE ?').get('GB Ladder%').n, 0);
  assert.equal((await inApp(call, undefined, 1))[0].mod.test, undefined, 'its sender sees it as everyone does now');

  // a new file: every stage again, by the names the game had for them; its routes change as it goes up, not before
  const v2 = { ...b, version: '2.0', shot: undefined, file: { ...file, sha256: SHA('24b') } };
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: v2 })).data.drive.done, 0);
  const two = (i, o = {}) => go(i, { sha256: v2.file.sha256, stageId: i === 6 ? 'LadderGFullForward' : stages[i].stageId, points: road(i).slice(0, 300), clockMs: 200000, ...o });
  assert.match((await two(0, { track: 'GB Ladder One' })).data.error, /online rallies know that stage as GB Ladder 1/);
  for (let i = 0; i < 23; i++) assert.equal((await two(i)).status, 200);
  assert.match((await up(call, id)).data.error, /still has to drive 1 of 24 \(Ladder 24\)/, 'open stages: the new file may have another road');
  assert.equal((await two(23)).data.ready, true);
  const len = () => Math.round(db.prepare('SELECT length FROM routes WHERE track = ?').get('GB Ladder 1').length / 100);
  const before = len();
  assert.equal((await up(call, id)).data.status, 'published');
  assert.ok(len() < before, 'the new road');
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM mod_runs').get().n, 24, 'the old file\'s runs are gone');
  // only its words changed: nothing to drive
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...v2, description: 'Faster.' } })).data.drive.ready, true);
});

test('what is left to drive', () => {
  const v = checkMod(TRACK).value, one = { sha256: v.sha256, stage: ID.toLowerCase() };
  assert.deepEqual(toDrive(v, [one]), { total: 2, done: 1, left: ['Hill Road Reverse'], ready: true }, 'a stage: up to them');
  const open = (sha256, ...ids) => Object.assign([one], { open: { sha256, stages: new Set(ids.map((x) => x.toLowerCase())) } });
  assert.equal(toDrive(v, open('old', ID2)).ready, false, 'another file for a stage that is open');
  assert.equal(toDrive(v, open('old', ID)).ready, true, 'that one is driven; the other is not open yet');
  assert.equal(toDrive(v, open(v.sha256, ID, ID2)).ready, true, 'the same file, other words');
  assert.equal(toDrive(v, [{ ...one, sha256: 'x' }]).done, 0);
  assert.deepEqual(toDrive(checkMod(CAR).value, []), { total: 1, done: 0, left: [CAR.title], ready: true });
  assert.equal(toDrive(checkMod(CAR).value, Object.assign([], { open: { sha256: 'old', stages: new Set(['']) } })).ready, false, 'another file for a car that is open');
  assert.equal(stageLike(v.stages, 'HillRoadForward').name, 'Hill Road');
  assert.equal(stageLike(v.stages, 'HillRoadShortForward'), null);
  assert.equal(stageLike([{ stageId: 'AcrbSumene' }], 'AcrbSumeneFullForward').stageId, 'AcrbSumene', 'a card without the direction');
  assert.equal(stageLike([{ stageId: 'AcrbSumene' }], 'AcrbSumeneCut1Forward'), null);
});

test('up, its stages are in online events at once; DRIVE asks for the mod', async () => {
  const { env, db, call } = setup();
  const id = (await call('/api/mods', { me: 1, body: TRACK })).data.id;
  await call(`/api/mods/${id}/run`, { me: 1, body: run() });
  await call(`/api/mods/${id}/run`, { me: 1, body: run({ track: 'Hill Road: Reverse', stageId: ID2, points: road(1) }) });
  assert.equal(modOfStage(ID), null);
  await up(call, id);
  assert.equal(modOfStage(ID).name, 'Hill Road');
  assert.equal((await call('/api/routes/contribute', { me: 3, body: run() })).data.added, false, 'its routes are its sender\'s');

  const [m] = (await call('/api/mods')).data.mods;
  assert.equal(m.rally, true);
  const cat = (await call('/api/catalog', { me: 2 })).data, place = cat.rallies.find((r) => r.name === 'Scotland');
  assert.deepEqual([place.community, place.surface, place.minApp], [true, 'Gravel', MODS_APP]);
  assert.deepEqual(place.stages.map((s) => [s.track, s.name, s.requires]).sort(), [['Hill Road: Full', 'Hill Road', itemId(id)], ['Hill Road: Reverse', 'Hill Road Reverse', itemId(id)]]);
  assert.deepEqual([menuName(ID), stageParts('Hill Road: Full').rally], ['Hill Road', 'Scotland']);

  // an online rally on it: made through the API, and what an app gets of it
  const made = await call('/api/rallies', { me: 3, body: { name: 'Hill Climb Night', rally: 'Scotland', car: CARS[0].name, public: true, hide: { stages: false, weather: false, times: false }, opens: Date.now() - 1000,
    closes: Date.now() + 5 * 86400e3, stages: [{ track: 'Hill Road: Full', day: 1, weather: 'Clear', time: '10:00' }] } });
  assert.equal(made.status, 200, JSON.stringify(made.data));
  const ev = (await call('/api/events/' + made.data.id, { me: 2 })).data;
  assert.deepEqual([ev.rally, ev.stages[0].stageId, ev.stages[0].name, ev.stages[0].requires], ['Scotland', ID, 'Hill Road', itemId(id)]);
  const start = (app) => call(`/api/events/${made.data.id}/start`, { me: 2, app, body: { car: CARS[0].name, entry: 1 } });
  const old = await start('0.2.29');
  assert.deepEqual([old.status, /0\.2\.33/.test(old.data.error)], [426, true], JSON.stringify(old.data));
  assert.equal((await start('0.2.33')).status, 200);

  // taken back by its maker: on no list, in no new event; the event that is on keeps its stage's name
  assert.deepEqual((await call(`/api/mods/${id}/delete`, { me: 1, body: {} })).data, { deleted: true });
  assert.deepEqual([(await call('/api/mods')).data.mods.length, (await inApp(call)).length], [0, 0]);
  assert.equal((await call('/api/catalog', { me: 2 })).data.rallies.some((r) => r.name === 'Scotland'), false);
  assert.deepEqual(await rallyPool(env, 'Scotland'), []);
  assert.deepEqual([menuName(ID), db.prepare('SELECT link, description, status FROM mods WHERE id = ?').get(id)].map((x) => (typeof x === 'object' ? { ...x } : x)),
    ['Hill Road', { link: null, description: null, status: 'removed' }]);
});

test('what is told of a waiting mod by itself: OK, not OK, or needs a try, and why', async () => {
  const { call } = setup();
  const send = async (o, me = 1) => (await call('/api/mods', { me, body: { ...TRACK, ...o } })).data.id;
  const acrb = [{ stageId: 'AcrbSanMiguelLuintra', name: 'San Miguel' }];
  const id = await send({ title: 'San Miguel', stages: acrb, entry: 'app' });
  const look = async (n) => (await call('/api/admin/mods?status=all', { admin: true })).data.mods.find((m) => m.id === n);
  let m = await look(id);
  assert.deepEqual([m.stages[0].stageId, m.check.say], ['AcrbSanMiguelLuintraFullForward', 'try'], 'as the game has it; not driven yet');
  // its sender's own clean run with that very file: all of it is known
  const done = await call(`/api/mods/${id}/run`, { me: 1, body: run({ sha256: FILE.sha256, stageId: 'AcrbSanMiguelLuintraFullForward', track: 'San Miguel San Miguel' }) });
  assert.equal(done.status, 200, JSON.stringify(done.data));
  m = await look(id);
  assert.deepEqual([m.check.say, m.check.why.map((w) => w.ok)], ['ok', [true, true]]);
  assert.equal((await up(call, id)).data.status, 'published');
  assert.deepEqual([(await inApp(call, '0.2.37')).length, (await inApp(call, '0.2.38')).length], [0, 1], 'an app that cannot make its entry is not told of it');
  // nobody would see it in the game
  const bad = await call('/api/mods', { me: 1, body: { ...TRACK, title: 'No List', stages: [{ stageId: 'SomeRoadForward', name: 'Some Road' }], entry: 'none', file: { ...FILE, sha256: 'b'.repeat(64) } } });
  assert.equal(bad.status, 422);
  assert.match(bad.data.error, /stage list/);
  // one the site has already, by its name
  const twin = await send({ title: 'ACRP Czarna Gora v0.5', stages: [{ stageId: 'AcrXsOo82xdfbfe1feFullForward', name: 'Czarna Gora' }], entry: 'list', file: { ...FILE, sha256: 'c'.repeat(64) } });
  assert.match((await look(twin)).check.why.at(-1).text, /same as Czarna Góra/);
  // sent before this: an ACR Builder stage never up before is the app's to list
  const old = await send({ title: 'Old One', stages: [{ stageId: 'AcrbOldOne', name: 'Old One' }], file: { ...FILE, sha256: 'd'.repeat(64) } }, 2);
  assert.equal((await look(old)).check.say, 'try');
  assert.equal((await up(call, old)).data.status, 'published');
  assert.deepEqual((await inApp(call, '0.2.38')).map((x) => x.stages[0].entry), ['app', 'app']);
});

test('up without a run: in DOWNLOADS, in no event; the first clean run of anybody opens a stage, everywhere', async () => {
  const { db, call } = setup();
  // (its card spells the first one without its direction)
  const b = { ...TRACK, stages: [{ stageId: 'AcrbHillRoad', name: 'Hill Road' }, { stageId: ID2, name: 'Hill Road Reverse' }] };
  const id = (await call('/api/mods', { me: 1, body: b })).data.id, places = async () => (await call('/api/catalog', { me: 2 })).data.rallies.filter((r) => r.name === 'Scotland').flatMap((r) => r.stages.map((s) => s.track));
  const go = (me, o) => call('/api/routes/contribute', { me, body: run(o) });
  assert.equal((await go(3, { stageId: 'AcrbHillRoadFullForward' })).status, 422, 'not before it is up');
  assert.equal((await up(call, id)).data.status, 'published');
  assert.deepEqual([(await inApp(call, '0.2.38')).length, (await call('/api/mods')).data.mods[0].rally, await places()], [1, false, []]);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM routes').get().n, 0);

  db.prepare("INSERT INTO routes (track, points, length, updated, stage_id, contributed_by) VALUES ('Taken Name', ?, 6000, 0, 'WelesS4HafrenSouthFullForward', 'x')").run(JSON.stringify(road(9)));
  assert.match((await go(3, { stageId: 'AcrbHillRoadFullForward', track: 'Taken Name' })).data.error, /another stage is called Taken Name/);
  const first = await go(3, { stageId: 'AcrbHillRoadFullForward' });
  assert.deepEqual([first.status, first.data.added, first.data.pool], [200, true, 'mods'], JSON.stringify(first.data));
  assert.deepEqual({ ...db.prepare("SELECT stage_id, contributed_by FROM routes WHERE track = 'Hill Road: Full'").get() }, { stage_id: 'AcrbHillRoadFullForward', contributed_by: sid(3) });
  assert.deepEqual(await places(), ['Hill Road: Full'], 'that stage, not the other');
  const [m] = (await call('/api/mods')).data.mods;
  assert.deepEqual([m.rally, m.stages[0].stageId, m.stages[0].track, m.stages[0].line.length > 2, m.stages[1].track], [true, 'AcrbHillRoadFullForward', 'Hill Road: Full', true, undefined]);
  // (the app is told what the game calls it: the entry it makes for a stage whose package brings none says the same, client stageentry.py)
  assert.deepEqual((await inApp(call, '0.2.38'))[0].stages.map((x) => [x.stageId, x.track]), [['AcrbHillRoadFullForward', 'Hill Road: Full'], [ID2, undefined]]);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM pool WHERE track LIKE 'Hill Road%'").get().n, 0, 'never in the dailies');
  assert.equal((await go(2, { stageId: 'AcrbHillRoadFullForward' })).data.added, false, 'the first one is its route');
  assert.equal((await go(2, { stageId: ID2, track: 'Hill Road: Reverse', points: road(1) })).data.added, true);
  assert.deepEqual((await places()).sort(), ['Hill Road: Full', 'Hill Road: Reverse']);

  // its sender's next version: other words at once, another file only driven
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...b, stages: m.stages.map(({ stageId, name }) => ({ stageId, name })), description: 'Wider.' } })).data.drive.ready, true);
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...b, stages: m.stages.map(({ stageId, name }) => ({ stageId, name })), version: '2.0', file: { ...FILE, sha256: SHA('v2') } } })).data.drive.ready, true);
});

test('an update without its maker\'s run: its road from its files, or the word that it is the same; the first clean run takes the files\' place', async () => {
  const { db, call } = setup();
  const id = (await call('/api/mods', { me: 1, body: TRACK })).data.id, T1 = 'Hill Road: Full', T2 = 'Hill Road: Reverse';
  const act = (body) => call(`/api/admin/mods/${id}`, { admin: true, body }), stored = () => db.prepare('SELECT track, stage_id, length, contributed_by AS by FROM routes ORDER BY track').all().map((r) => ({ ...r }));
  // a new one goes up with its roads: open for events at once
  const roads = [{ stageId: ID, track: T1, points: road(0) }, { stageId: ID2, track: T2, points: road(1) }];
  assert.match((await act({ action: 'publish', roads: [{ stageId: 'NotItsFullForward', track: 'X Y Z', points: road(0) }] })).data.error, /no stage NotIts/);
  assert.match((await act({ action: 'publish', roads: [{ ...roads[0], points: [[0, 0], [900, 0]] }] })).data.error, /Hill Road: route too short/);
  assert.match((await act({ action: 'publish', roads: [{ ...roads[0], track: null }] })).data.error, /what the game calls Hill Road/);
  assert.equal((await act({ action: 'publish', roads })).data.status, 'published');
  assert.deepEqual(stored().map((r) => [r.track, r.stage_id, r.by]), [[T1, ID, 'game-files'], [T2, ID2, 'game-files']]);
  assert.equal((await call('/api/mods')).data.mods[0].rally, true);
  // the first clean run on one takes its place, only on that road; the second changes nothing
  const go = (me, o) => call('/api/routes/contribute', { me, body: run(o) });
  assert.match((await go(2, { stageId: ID, points: road(5) })).data.error, /not the road of/);
  const first = await go(2, { stageId: ID, track: T1 });
  assert.deepEqual([first.data.added, first.data.replaced], [true, 'estimated route'], JSON.stringify(first.data));
  assert.equal(stored()[0].by, sid(2));
  assert.equal((await go(3, { stageId: ID, track: T1 })).data.added, false);

  // an update: its maker isn't asked, the admin has it at once; not up by a slip
  const v = (n) => ({ ...TRACK, version: n, shot: undefined, file: { ...FILE, sha256: SHA('u' + n) } }), mine = async () => (await call('/api/mods/mine', { me: 1 })).data.mods[0];
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: v('1.1') })).data.drive.ready, true);
  assert.deepEqual([(await mine()).waiting, (await mine()).asked], ['1.1', false]);
  assert.match((await act({ action: 'publish' })).data.error, /still has to drive 2 of 2 .*roads.*same/);
  assert.equal((await act({ action: 'publish', roads: [{ stageId: ID, points: road(0) }] })).status, 409, 'every open one');
  const before = stored();
  assert.equal((await act({ action: 'publish', same: true })).data.status, 'published');
  assert.deepEqual(stored(), before, 'nothing moved');
  // one that moved: the new road, whoever had driven the old one; its name stays
  await call(`/api/mods/${id}`, { me: 1, body: v('1.2') });
  assert.equal((await act({ action: 'publish', same: true, roads: [{ stageId: ID, points: road(0).slice(0, 300) }] })).data.status, 'published');
  const now = stored();
  assert.deepEqual([now[0].track, now[0].by, now[0].length < before[0].length, now[1]], [T1, 'game-files', true, before[1]]);
  // asked for all the same: its maker's turn, and off the admin's list until then
  await call(`/api/mods/${id}`, { me: 1, body: v('1.3') });
  await act({ action: 'redrive', all: true });
  assert.equal((await mine()).asked, true);
  assert.equal((await call('/api/admin/mods', { admin: true })).data.mods.length, 0);
});

test('a car: driven once by its sender it is in the pool as it goes up, for events; the game\'s classes and the dailies never have it', async () => {
  const { env, call } = setup();
  const sent = (await call('/api/mods', { me: 1, body: { ...CAR, car: { ...CAR.car, id: CARS[0].id, telemetry: 'Made up' } } })).data, id = sent.id;
  assert.deepEqual([sent.status, sent.drive.left], ['pending', [CAR.title]]);
  assert.match((await call(`/api/mods/${id}/run`, { me: 1, body: run({ sha256: CAR.file.sha256 }) })).data.error, /the game's own Lancia Rally 037 Evo2: only new cars/);
  await driveAll(call, id, CAR);
  assert.deepEqual((await call('/api/admin/mods', { admin: true })).data.mods[0].car, { id: 'Skoda130RS', telemetry: 'Skoda 130 RS Gr2' }, 'the game\'s own words for it');
  await up(call, id);
  const [it] = await inApp(call);
  assert.deepEqual([it.cat, it.package.zip.url, it.package.zip.page], ['cars', undefined, CAR.link], 'a page: the browser gets it');
  assert.equal((await call(`/api/mods/${id}/go?direct=1`)).status, 409);
  assert.deepEqual([anyCar(CAR.title).id, eventModCars().length, carByName(CAR.title) === null || carByName(CAR.title).id !== 'Skoda130RS'], ['Skoda130RS', 1, true]);
  const routes = [{ track: 'Wales Afon Bidno', stage_id: 'WelesS4HafrenSouthFullForward', length: 4793 }];
  const b = { name: 'Skoda Cup', rally: 'Wales', car: CAR.title, opens: Date.now() + 3600e3, closes: Date.now() + 5 * 86400e3,
    stages: [{ track: 'Wales Afon Bidno', day: 1, weather: 'Clear', time: '10:00' }] };
  // (the admin can take it out of the pool, and put it back)
  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'set', events: false } })).data.events, false);
  assert.deepEqual([(await call('/api/mods')).data.mods[0].rally, eventModCars().length], [false, 0]);
  assert.match(checkEvent(b, catalog(routes)).error, /can't be driven in events now/);
  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'set', events: true } })).data.events, true);
  assert.equal((await call('/api/mods')).data.mods[0].rally, true);
  const cat = catalog(routes);
  assert.deepEqual(cat.modCars, [{ name: CAR.title, id: 'Skoda130RS', cls: 'Community', group: 'Mods', requires: itemId(id), minApp: MODS_APP }]);
  assert.ok(!cat.cars.some((c) => c.name === CAR.title));
  const c = checkEvent(b, cat);
  assert.equal(c.value.car, CAR.title);
  assert.deepEqual(checkEvent({ ...b, car: undefined, cars: [CAR.title, CARS[0].name] }, cat).value.cars, [CARS[0].name, CAR.title], 'or one of several (owncars.test.mjs)');
  const ev = { id: 1, ...c.value, stages: JSON.stringify(c.value.stages), rules: JSON.stringify(c.value.rules) };
  assert.deepEqual(eventOut(ev, routes, Date.now()).cars.map((x) => [x.id, x.telemetry, x.requires]), [['Skoda130RS', 'Skoda 130 RS Gr2', itemId(id)]]);
  assert.ok(!olderApp(COMMUNITY_EVENTS_NEWEST, MODS_APP));

  // its name is what its events know it by; a new file is driven again, and the pool has it from then on
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...CAR, title: 'Skoda 200 RS' } })).status, 422);
  const car2 = { ...CAR, version: '1.0', file: { ...CAR.file, sha256: SHA('car2') } };
  await call(`/api/mods/${id}`, { me: 1, body: car2 });
  assert.match((await call(`/api/mods/${id}/run`, { me: 1, body: run({ sha256: SHA('car2'), car: 'Skoda 130', carId: 'Skoda130' }) })).data.error, /know your car as Skoda130RS/);
  await driveAll(call, id, car2);
  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } })).data.events, true);
  assert.equal(eventModCars().length, 1);
  // one the admin has taken out stays out, a new version of it too
  await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'set', events: false } });
  const car3 = { ...CAR, version: '1.1', file: { ...CAR.file, sha256: SHA('car3') } };
  await call(`/api/mods/${id}`, { me: 1, body: car3 });
  await driveAll(call, id, car3);
  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } })).data.events, false);
  assert.equal(eventModCars().length, 0);
  assert.equal(modCar(CAR.title).id, 'Skoda130RS', 'an event that has it goes on');
  await modsChanged(env);
});

test('a car up without a run: in DOWNLOADS, in no event; the first clean run of anybody says what it is, and it is in the pool', async () => {
  const { db, call } = setup();
  const id = (await call('/api/mods', { me: 1, body: CAR })).data.id, item = itemId(id);
  const go = (me, o = {}) => call('/api/pool/run', { me, body: run({ stageId: undefined, track: 'Galles Hafren South', car: 'Skoda 130 RS Gr2', carId: 'Skoda130RS', carPak: 'Skoda130RS_P', carMod: item, ...o }) });
  const inEvents = async () => (await call('/api/catalog', { me: 2 })).data.modCars.map((c) => c.name);
  assert.equal((await go(3)).data.car, undefined, 'not before it is up');
  const r = await up(call, id);
  assert.deepEqual([r.data.status, r.data.events], ['published', false], JSON.stringify(r.data));
  const [it] = await inApp(call);
  assert.deepEqual([it.id, it.asks, it.mod.car || null, await inEvents(), (await call('/api/mods')).data.mods[0].rally], [item, true, null, [], false]);

  // the game's own name for one of its cars: only when two drivers say so; one of the game's own cars: never
  assert.equal((await go(3, { carId: CARS[0].id })).data.car, undefined);
  assert.equal((await go(3, { car: CARS[0].name })).data.car, undefined);
  assert.deepEqual(await inEvents(), []);
  const first = await go(3);
  assert.deepEqual([first.status, first.data.car], [200, { name: CAR.title, listed: true }], JSON.stringify(first.data));
  assert.deepEqual(await inEvents(), [CAR.title]);
  assert.deepEqual([(await inApp(call))[0].asks, (await call('/api/mods')).data.mods[0].rally, JSON.parse(db.prepare('SELECT car FROM mods WHERE id = ?').get(id).car)], [undefined, true, { id: 'Skoda130RS', telemetry: 'Skoda 130 RS Gr2' }]);
  // a later run changes nothing; its next file needs its sender's run or the word that its id is the same, other words don't
  await go(4, { carId: 'Something', car: 'Something Else' });
  assert.equal(modCar(CAR.title).id, 'Skoda130RS');
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...CAR, description: 'Louder.' } })).data.drive.ready, true);
  assert.equal((await up(call, id)).data.events, true);
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...CAR, version: '9.0', file: { ...CAR.file, sha256: SHA('car9') } } })).data.drive.ready, true);
  assert.match((await up(call, id)).data.error, /still has to drive/);
  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish', same: true } })).data.events, true);
  assert.deepEqual([modCar(CAR.title).id, (await inApp(call))[0].package.version], ['Skoda130RS', '9.0'], 'the car events know');
});

test('the pool: community time trials and what organizers make, their spreadsheet template with them; nothing the site draws by itself', async () => {
  // (the user, 24 Dec 2026: "Its only use for community time trials and the templates for organizers. Same do with tracks")
  const { env, db, call } = setup();
  env.TIME_TRIAL_FROM = '2026-01-05';
  const t = (await call('/api/mods', { me: 1, body: TRACK })).data.id, c = (await call('/api/mods', { me: 2, body: CAR })).data.id;
  await driveAll(call, t, TRACK, 1); await driveAll(call, c, CAR, 2);
  const TR = 'GB Hill Road', admin = (path, body) => call(path, { admin: true, body });
  const tt = (car, track = TR) => admin('/api/admin/tt-private', { title: 'Mods night', stages: [{ track, car }] });
  assert.match((await tt(CAR.title)).data.error, /not in the pool now|unknown car/, 'not up yet');
  assert.equal((await tt(CARS[0].name)).data.stages[0].warning, 'no route for that track yet');
  await up(call, t); await up(call, c);
  // a community time trial: its stage, and its car
  const made = await tt(CAR.title);
  assert.equal(made.status, 200, JSON.stringify(made.data));
  const week = made.data.week, out = (await call('/api/tt?week=' + week)).data, st = out.stages[0];
  assert.deepEqual([st.track, st.car, st.requires, st.modCar, out.minApp], [TR, CAR.title, itemId(t), { id: 'Skoda130RS', name: CAR.title, telemetry: 'Skoda 130 RS Gr2', requires: itemId(c) }, MODS_APP]);
  assert.ok(st.carAliases.includes('Skoda 130 RS Gr2'), 'a run in it is matched by the name the game gives it');
  assert.equal((await tt(CAR.title, 'Wales Afon Bidno')).data.minApp, MODS_APP, 'the game\'s own stage in a mod car needs that app too');
  // the week's own, a daily by hand: neither
  const monday = new Date(Date.now() + (15 - (new Date().getUTCDay() || 7)) * 86400e3).toISOString().slice(0, 10);
  for (const x of [{ track: TR, car: CARS[0].name }, { track: 'Wales Afon Bidno', car: CAR.title }]) assert.match((await admin('/api/admin/tt-schedule', { week: monday, slot: 1, ...x })).data.error, /a driver's mod/, JSON.stringify(x));
  const day = new Date(Date.now() + 5 * 86400e3).toISOString().slice(0, 10);
  const daily = await admin('/api/admin/schedule', { date: day, slot: 1, track: TR, car: CARS[0].name });
  assert.match(daily.data.error, /a community stage: never in the dailies/, JSON.stringify(daily.data));
  // one of our own catalogue's neither (the user, 27 Dec 2026: "I dont want community cars to show up in official dailies")
  const ours = COMMUNITY.flatMap((x) => x.items).find((it) => it.stages && it.stages.length && !it.off).stages[0].stageId;
  db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES ('Our Own Road', '[]', 5000, 0, ?)").run(ours);
  assert.match((await admin('/api/admin/schedule', { date: day, slot: 1, track: 'Our Own Road', car: CARS[0].name })).data.error, /a community stage/);
  assert.match((await admin('/api/admin/schedule', { date: day, slot: 1, track: 'Wales Afon Bidno', car: CAR.title })).data.error, /unknown car/, 'nor a car');
  // drawn by the site: a cup's round never has one; picked by hand it is in the catalogue
  assert.deepEqual(await rallyPool(env, 'Scotland'), []);
  const cat = (await call('/api/catalog', { me: 3 })).data;
  assert.deepEqual(cat.rallies.filter((r) => r.name === 'Scotland').map((r) => r.stages.length), [2]);
  const own = siteCatalog([{ track: TR, stage_id: ID, length: 6000 }, { track: 'Wales Afon Bidno', stage_id: 'WelesS4HafrenSouthFullForward', length: 4793 }]);
  assert.deepEqual([own.rallies.filter((r) => r.stages.length).map((r) => r.name), own.modCars], [['Wales'], []], 'ranked, CAREER and the official championships draw from this');
  // the organizers' template: in its lists, its Guide says how to get them, and a sheet with them comes in
  const list = Object.values(await unzip(templateXlsx(cat, 'rally', { now: Date.now() }))).map((f) => new TextDecoder().decode(f)).join('\n');
  for (const w of ['Scotland: Hill Road', CAR.title]) assert.ok(list.includes(w), w);
  assert.match(list, /Cars made by drivers \(Skoda 130 RS\)/);
  const sheet = [['Name', 'Opens', 'Closes', 'Car', 'Stage', 'Time', 'Weather'], ['Hill Night', '2030-01-01 18:00', '2030-01-03 18:00', CAR.title, 'Scotland: Hill Road', '10:00', 'Clear']];
  const got = importEvents(sheet, cat, { mode: 'rally', tz: 'UTC', now: Date.UTC(2029, 11, 30) });
  assert.deepEqual([got.errors, got.events[0].body.car, got.events[0].body.stages[0].track], [[], CAR.title, TR]);
  // out of the pool: in no new time trial
  await admin(`/api/admin/mods/${c}`, { action: 'set', events: false });
  assert.match((await tt(CAR.title)).data.error, /not in the pool now/);
  await admin(`/api/admin/mods/${t}`, { action: 'hide', note: 'x' });
  assert.match((await tt(CARS[0].name)).data.error, /not in the pool now/);
});

test('a mod in every template there is, by itself: in as it goes up, changed with it, out as it comes off', async () => {
  // (the user, 26 Dec 2026: "For submitting a mod, all relevant templates should also be updated, make sure. Make super sure")
  const { call } = setup(), MODES = ['league', 'rally', 'cup', 'custom'], admin = (path, body) => call(path, { admin: true, body });
  // the files as they are downloaded, no sign-in, never from a cache
  const lists = async (mode) => {
    const r = await call(`/api/events/template.xlsx?for=${mode}`);
    assert.equal(r.status, 200, mode);
    const f = await unzip(new Uint8Array(r.data)), text = (n) => new TextDecoder().decode(f[`xl/worksheets/sheet${n}.xml`]);
    // (what each drop-down reaches: Lists!$A$2:$A$n)
    const to = (col) => +new RegExp(`Lists!\\$${col}\\$2:\\$${col}\\$(\\d+)`).exec(text(1))[1];
    const cell = (col, row) => (new RegExp(`<c r="${col}${row}"[^>]*>.*?<t[^>]*>([^<]*)</t>`).exec(text(3)) || [])[1];
    const all = (col) => Array.from({ length: to(col) - 1 }, (_, i) => cell(col, i + 2));
    const out = { stages: all('A'), cars: all('F'), guide: text(2) };
    // the CSV, either separator: the same lists
    for (const sep of [',', ';']) {
      const rows = parseCsv(new TextDecoder().decode((await call(`/api/events/template.csv?for=${mode}&sep=${sep}`)).data)), of = (h) => rows.slice(1).map((r) => r[rows[0].indexOf(h)]).filter(Boolean);
      assert.deepEqual([of('List: stages'), of('List: cars')], [out.stages, out.cars], `${mode} ${sep}`);
    }
    return out;
  };
  const has = async (stages, car, why) => { for (const m of MODES) {
    const x = await lists(m);
    assert.deepEqual([x.stages.filter((s) => /^Scotland/.test(s)), x.cars.includes(CAR.title), x.guide.includes(`Cars made by drivers (${CAR.title})`), x.guide.includes('Community tracks (Scotland)')], [stages, car, car, stages.length > 0], `${m}: ${why}`);
  } };
  const t = (await call('/api/mods', { me: 1, body: TRACK })).data.id, c = (await call('/api/mods', { me: 2, body: CAR })).data.id;
  await has([], false, 'sent only');
  await driveAll(call, t, TRACK, 1); await driveAll(call, c, CAR, 2);
  await has([], false, 'driven, not looked at yet');
  await up(call, t); await up(call, c);
  await has(['Scotland: Hill Road', 'Scotland: Hill Road Reverse'], true, 'up');
  // a sheet with both comes in, in every mode, and the form's own catalogue has them too
  const H = { league: ['Event', 'Opens', 'Closes'], rally: ['Event', 'Opens', 'Closes'], cup: [], custom: ['Event', 'Starts'] };
  const V = { Event: 'Hill Night', Opens: '2030-01-01 18:00', Closes: '2030-01-03 18:00', Starts: '2030-01-01 18:00' };
  const cat = (await call('/api/catalog')).data;
  const sheet = (m) => importEvents([[...H[m], 'Car', 'Stage', 'Time'], [...H[m].map((h) => V[h]), CAR.title, 'Scotland: Hill Road', '10:00']], cat, { mode: m, tz: 'UTC', now: Date.UTC(2029, 11, 30) });
  for (const m of MODES) { const g = sheet(m); assert.deepEqual([g.errors, g.events.map((e) => [e.body.car, e.body.stages[0].track])], [[], [[CAR.title, 'GB Hill Road']]], m); }
  // an event copied out as a sheet names them as the lists do
  assert.match(new TextDecoder().decode((await unzip(templateXlsx(cat, 'rally', { now: Date.now() })))['xl/worksheets/sheet3.xml']), /Scotland: Hill Road Reverse/);
  // its sender changes a name: the templates say the new one once it is let through; off the site: gone from all of them
  await call(`/api/mods/${t}`, { me: 1, body: { ...TRACK, stages: [TRACK.stages[0], { stageId: ID2, name: 'Hill Road Downhill' }] } });
  await admin(`/api/admin/mods/${t}`, { action: 'publish' });
  await has(['Scotland: Hill Road', 'Scotland: Hill Road Downhill'], true, 'a stage renamed');
  await admin(`/api/admin/mods/${c}`, { action: 'set', events: false });
  await has(['Scotland: Hill Road', 'Scotland: Hill Road Downhill'], false, 'the car out of the pool');
  await admin(`/api/admin/mods/${t}`, { action: 'hide', note: 'x' });
  await has([], false, 'off the site');
});

test('a line with few points, its shape kept', () => {
  const p = road(), t = thinLine(p);
  assert.ok(t.length <= 40 && t.length > 8, String(t.length));
  assert.deepEqual([t[0], t.at(-1)], [p[0], p.at(-1)].map((q) => q.map(Math.round)));
  const off = Math.max(...p.map((q) => Math.min(...t.slice(1).map((b, i) => { const a = t[i], dx = b[0] - a[0], dz = b[1] - a[1], k = Math.max(0, Math.min(1, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dz) / (dx * dx + dz * dz)));
    return Math.hypot(q[0] - a[0] - k * dx, q[1] - a[1] - k * dz); }))));
  assert.ok(off < 25, `${off} m`);
  assert.deepEqual([thinLine([[0, 0], [1, 1]]), thinLine(null)], [[[0, 0], [1, 1]], []]);
});

test('on the map: the two ends on the real road give the place the game\'s own stages have', () => {
  // the dialog's own maths (src/modmap.js placeJs), against stages laid on the real roads long ago
  const js = placeJs(), one = (n) => js.match(new RegExp(`  function ${n}\\([\\s\\S]*?\\n(?=  (?:function|//|\\$))`))[0];
  const { fitOf, earthLL } = new Function(one('metres') + one('fitOf') + earthJs() + ';return {fitOf,earthLL}')();
  let n = 0;
  for (const [track, fit] of Object.entries(EARTH)) {
    const a = [120, -340], b = [5200, 2100], got = fitOf(a, b, earthLL(fit, a), earthLL(fit, b));
    for (const p of [a, b, [2500, 3000], [-900, 400]]) { const w = earthLL(fit, p), g = earthLL(got, p); assert.ok(Math.hypot((w[0] - g[0]) * 111133, (w[1] - g[1]) * 111320 * Math.cos(w[0] / 57.2958)) < 2, `${track}: ${w} / ${g}`); }
    n++;
  }
  assert.ok(n > 80);
  assert.deepEqual(checkEarth([41.1234567891, -8.5, -90, 1]), [41.1234568, -8.5, 270, 1]);
  for (const bad of [null, [1, 2, 3], [91, 0, 0, 1], [0, 181, 0, 1], [0, 0, 0, 2], [0, 0, NaN, 1], ['1', 0, 0, 1], { 0: 1 }]) assert.equal(checkEarth(bad), null, JSON.stringify(bad));
});

test('its sender puts its stages on the map once they are driven; the satellite pictures have them from then on', async () => {
  const { db, call } = setup();
  const id = (await call('/api/mods', { me: 1, body: TRACK })).data.id, map = (o) => call(`/api/mods/${id}/map`, o), at = [57.1, -4.2, 270, 1];
  assert.deepEqual((await map({ me: 1 })).data.stages, [], 'nothing driven: no line to put anywhere');
  await call(`/api/mods/${id}/run`, { me: 1, body: run({ track: 'GB Hill Road' }) });
  const j = (await map({ me: 1 })).data;
  assert.deepEqual([j.location, j.stages.map((s) => [s.stageId, s.earth])], ['Scotland', [[ID, null]]]);
  assert.ok(j.stages[0].points.length > 10);
  assert.deepEqual([(await map({ me: 2 })).status, (await map({})).status, (await map({ me: 2, body: { stages: { [ID]: at } } })).status], [404, 401, 404], 'nobody else\'s business');
  for (const stages of [{ [ID]: [200, 0, 0, 1] }, { Other: at }]) assert.equal((await map({ me: 1, body: { stages } })).status, 422);
  assert.deepEqual((await map({ me: 1, body: { stages: { [ID]: at } } })).data, { id, placed: 1, total: 2 });
  assert.doesNotMatch(earthJs(), /GB Hill Road/, 'not up yet');
  await driveAll(call, id, TRACK); await up(call, id);
  assert.match(earthJs(), /"GB Hill Road":\[57\.1,-4\.2,270,1\]/);
  assert.match(labMapPage(), /"GB Hill Road":\{"lat":57\.1/);
  const [m] = (await call('/api/mods')).data.mods;
  assert.deepEqual(m.stages.map((s) => [s.earth || null, s.lengthM > 5000, s.line.length > 5]), [[at, true, true], [null, true, true]]);
  assert.equal((await call('/api/mods/mine', { me: 1 })).data.mods[0].road.filter((s) => s.line).length, 2);
  assert.equal((await inApp(call))[0].mod.earth, undefined, 'the app has no use for it');
  // moved once it is up: at once; a new file of it keeps its place; taken off
  await map({ me: 1, body: { stages: { [ID]: null, [ID2]: at } } });
  assert.match(earthJs(), /"GB Hill Road Reverse":\[57\.1/);
  assert.doesNotMatch(earthJs(), /"GB Hill Road":/);
  await call(`/api/mods/${id}`, { me: 1, body: { ...TRACK, version: '1.1', file: { ...FILE, sha256: SHA('two') } } });
  assert.deepEqual(JSON.parse(db.prepare('SELECT earth FROM mods WHERE id = ?').get(id).earth), { [ID2.toLowerCase()]: at });
  const c = (await call('/api/mods', { me: 1, body: CAR })).data.id;
  assert.equal((await call(`/api/mods/${c}/map`, { me: 1 })).status, 422, 'a car has no place');
});

test('the page has the stages and the cars the site has had all along, with the roads it knows', async () => {
  const { db, call } = setup();
  db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES ('Barum Czech Rally Zlín Tam', ?, 11843, 0, 'SemetinFull')").run(JSON.stringify(road()));
  const { shelf, mods } = (await call('/api/mods')).data, by = new Map(shelf.map((x) => [x.id, x]));
  assert.deepEqual([mods.length, shelf.length > 15], [0, true]);
  const s = by.get('palahi-semetin');
  assert.deepEqual([s.kind, s.stages[0].track, s.stages[0].lengthM, s.stages[0].line.length > 5, s.stages[0].place, s.stages[1].line], ['track', 'Barum Czech Rally Zlín Tam', 11843, true, 'Czechia', undefined]);
  assert.ok(!by.has('contour-kuri-bush'));
  const school = by.get('contour-free-draw-hairpin');
  assert.equal(school.title, 'Switchback School');
  assert.match(school.shot, /\/contour-free-draw-hairpin\.jpg$/);
  assert.match(by.get('contour-panuco').shot, /\/contour-panuco\.jpg$/);
  assert.ok(shelf.every((x) => x.title && x.author && ['track', 'car'].includes(x.kind)));
  assert.equal(shelf.filter((x) => /Puma/.test(x.title)).length, 1, 'X7R1\'s Puma: once');
});

test('without the tables there are just no mods', async () => {
  const { call, db } = setup();
  for (const t of ['mods', 'mod_shots', 'mod_votes', 'mod_flags', 'mod_runs']) db.prepare(`DROP TABLE ${t}`).run();
  db.prepare("DELETE FROM cache WHERE key = 'mods'").run();
  clearMods();
  assert.equal((await call('/api/community')).status, 200);
  assert.deepEqual(await inApp(call), []);
});

// ------------------------------------------------------------------ the set every request starts with

const BUSY = 'D1_ERROR: D1 DB is overloaded. Requests queued for too long.';
/** env's database, its looks at the kept set counted, held until go() and refused while `why` is set. */
function gated(env) {
  const g = { looks: 0, why: null, wait: [], hold: false };
  const wrap = (st) => ({ ...st, bind: (...a) => wrap(st.bind(...a)), ...Object.fromEntries(['first', 'all', 'run'].map((k) => [k, async () => {
    if (/^SELECT (body, )?expires FROM cache/.test(st.sql)) g.looks += 1;
    if (g.hold) await new Promise((r) => g.wait.push(r));
    if (g.why) throw new Error(g.why);
    return st[k]();
  }])) });
  const { prepare } = env.DB;
  return Object.assign(g, { env: { ...env, DB: { ...env.DB, prepare: (q) => wrap(prepare(q)) } }, go: () => { g.hold = false; g.wait.splice(0).forEach((r) => r()); } });
}

test('two requests at once on a new Worker: each waits for its own read, never for the other\'s', async () => {
  const { env, call } = setup();
  const id = (await call('/api/mods', { me: 1, body: TRACK })).data.id;
  await driveAll(call, id, TRACK);
  await up(call, id);
  clearMods();
  const g = gated(env), done = [], ctx = { waitUntil: () => assert.fail('nothing behind the answer: there is no set to answer with') };
  g.hold = true;
  const all = [1, 2].map((n) => freshMods(g.env, ctx).then(() => { done.push(n); assert.ok(modOfStage(ID)); }));
  await new Promise((r) => setTimeout(r, 5));
  assert.deepEqual([g.looks, done], [2, []]);
  // (the first one's read never ends, as when its request is over before it: the other has its answer all the same)
  g.hold = false;
  g.wait[1]();
  await all[1];
  assert.deepEqual(done, [2]);
  g.wait[0]();
  await all[0];
});

test('the database refuses: the set there is stays and is asked for again 10 s later, behind the answer; a new Worker asks at its next request, and takes no mods for the truth', async () => {
  const { env, call } = setup(), now = Date.now();
  const id = (await call('/api/mods', { me: 1, body: TRACK })).data.id;
  await driveAll(call, id, TRACK);
  await up(call, id);
  const g = gated(env), behind = [], ctx = { waitUntil: (p) => behind.push(p) };
  const T = modsAt() + 3600000;
  g.why = BUSY;
  await freshMods(g.env, ctx, T);
  assert.equal(behind.length, 1);
  await behind[0];
  assert.ok(modOfStage(ID), 'the set from before');
  assert.equal(modsUnknown(), false);
  await freshMods(g.env, ctx, T + 9000);
  assert.equal(behind.length, 1, 'somebody asked a moment ago');
  g.why = null;
  await freshMods(g.env, ctx, T + 10000);
  await behind[1];
  assert.equal(modsAt(), T + 10000);
  await freshMods(g.env, ctx, T + 11000);
  assert.equal(behind.length, 2, 'fresh');

  clearMods();
  g.why = BUSY;
  g.looks = 0;
  await freshMods(g.env, ctx, now);
  assert.deepEqual([modsAt(), modsUnknown(), modOfStage(ID)], [0, true, null], 'not known, not none');
  await freshMods(g.env, ctx, now + 1);
  assert.equal(g.looks, 2);
  g.why = null;
  await freshMods(g.env, ctx, now + 2);
  assert.ok(modOfStage(ID));
  assert.equal(modsUnknown(), false);

  // (D1's other words for it)
  for (const why of ['D1_ERROR: internal error; reference = x', 'D1_ERROR: Network connection lost.', 'D1_ERROR: D1 DB storage operation exceeded timeout which caused object to be reset.']) {
    clearMods();
    g.why = why;
    await freshMods(g.env, ctx, now);
    assert.deepEqual([modsAt(), modsUnknown()], [0, true], why);
  }

  // (a fault that stays, its table missing or another: no mods, for a minute, as ever)
  for (const why of ['D1_ERROR: no such table: mods: SQLITE_ERROR', 'x is not a function']) {
    clearMods();
    g.why = why;
    await freshMods(g.env, ctx, now);
    assert.deepEqual([modsAt(), modsUnknown()], [now, false], why);
  }
});

test('the set, the page\'s roads and its shelf from a copy near the askers; a change is in them at once where it was made', async (t) => {
  const kept = new Map(), had = globalThis.caches;
  globalThis.caches = { default: { match: async (k) => kept.get(k)?.clone(), put: async (k, r) => { kept.set(k, r); }, delete: async (k) => kept.delete(k) } };
  t.after(() => { globalThis.caches = had; });
  const { env, call, db } = setup();
  await routesRows(env);
  assert.ok([...kept.keys()].some((k) => /routes-rows/.test(k)));
  const id = (await call('/api/mods', { me: 1, body: TRACK })).data.id;
  await driveAll(call, id, TRACK);
  await up(call, id);
  assert.deepEqual([...kept].filter(([k]) => /mods2/.test(decodeURIComponent(k))).map(([, r]) => r.headers.get('Cache-Control')), ['public, max-age=3600']);
  assert.ok((await routesRows(env)).some((r) => r.stage_id === ID), 'its stages, open with it: on the events\' list');
  const first = (await call('/api/mods')).data;
  assert.ok(first.mods[0].id === id && first.shelf.length > 5);
  clearMods();
  db.exec('DELETE FROM cache');
  const g = gated(env);
  await freshMods(g.env, null);
  assert.ok(modOfStage(ID));
  assert.equal(g.looks, 0, 'another Worker there: no question to the database');
  assert.deepEqual((await call('/api/mods')).data, first);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM cache').get().n, 0, 'the roads and the shelf neither');
  // its stars, and the mod taken down
  await call(`/api/mods/${id}/vote`, { me: 2, body: { stars: 4 } });
  assert.deepEqual((await call('/api/community', { me: 2 })).data.ratings[itemId(id)], { votes: 1, stars: 4, mine: 4 });
  await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'hide', note: 'x' } });
  assert.equal((await inApp(call)).length, 0);
});

test('the page builds and its script parses, signed out too', async () => {
  const { call } = setup();
  const p = await call('/mods');
  assert.equal(p.status, 200);
  const text = new TextDecoder().decode(p.data);
  assert.match(text, /href="\/mods" data-k="mods"/);
  for (const h of [text, modsPage({}), modSendPage({}), modSendPage({ MODS: {} }), adminPage()]) for (const [, s] of h.matchAll(/<script>([\s\S]*?)<\/script>/g)) new Function(s);
});
