// The drivers' mods (src/mods.js, src/modset.js, src/modfile.js, the /mods page): what the form takes, what the browser
// reads of a file, and one from end to end on a real SQLite (test/faked1.mjs): sent, looked at, published, in the app's
// catalogue, rated, reported, changed, its stage driven for the first time and then in an online event, taken back.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { deflateRawSync } from 'node:zlib';
import worker from '../src/index.js';
import { checkMod, fileUrl, itemId, MOD, modsChanged, placeOf } from '../src/mods.js';
import { clearMods, eventModCars, modCar, modOfStage, MODS_APP, modStageLike } from '../src/modset.js';
import { modFileJs, TC_OWN, TC_TAKEN } from '../src/modfile.js';
import { modsPage } from '../src/modspage.js';
import { adminPage } from '../src/adminpage.js';
import { catalog, checkEvent, COMMUNITY_EVENTS_NEWEST, olderApp } from '../src/leagues.js';
import { eventOut, rallyPool } from '../src/leaguesapi.js';
import { catalog as community } from '../src/community.js';
import { anyCar, carByName, CARS } from '../src/cars.js';
import { menuName } from '../src/stages.js';
import { stageParts } from '../src/conditions.js';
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
  file: { name: 'Skoda.7z', size: 90e6, sha256: SHA('car') }, car: { id: 'Skoda130RS', telemetry: 'Skoda 130 RS Gr2', cls: CARS[0].cls }, rights: true, shot: SHOT };

test('what the form takes', () => {
  const c = checkMod(TRACK);
  assert.ok(!c.error, c.error);
  assert.deepEqual([c.value.kind, c.value.location, c.value.surface, c.value.stages.length, c.value.sha256, c.value.car], ['track', 'Scotland', 'Gravel', 2, FILE.sha256, null]);
  assert.deepEqual(checkMod(CAR).value.car, CAR.car);
  assert.equal(checkMod({ ...CAR, car: null }).value.car, null, 'a car without its names: fine, it just is in no event');
  assert.equal(checkMod({ ...TRACK, kind: 'other', stages: [] }).value.stages, null);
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
  assert.ok(checkMod({ ...CAR, car: { ...CAR.car, id: CARS[0].id } }).error, 'a car of the game\'s own');
  assert.ok(checkMod({ ...CAR, title: CARS[0].name }).error, 'its name');
  assert.ok(checkMod({ ...CAR, car: { ...CAR.car, cls: 'Spaceships' } }).error);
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
/** A zip of {name: bytes}, packed or stored. */
function zip(files, { store = false } = {}) {
  const parts = [], dir = [];
  let at = 0;
  for (const [name, data] of files) {
    const n = Buffer.from(name), raw = Buffer.from(data), z = store ? raw : deflateRawSync(raw), h = Buffer.alloc(30), d = Buffer.alloc(46);
    h.writeUInt32LE(0x04034b50, 0); h.writeUInt16LE(store ? 0 : 8, 8); h.writeUInt32LE(z.length, 18); h.writeUInt32LE(raw.length, 22); h.writeUInt16LE(n.length, 26);
    d.writeUInt32LE(0x02014b50, 0); d.writeUInt16LE(store ? 0 : 8, 10); d.writeUInt32LE(z.length, 20); d.writeUInt32LE(raw.length, 24); d.writeUInt16LE(n.length, 28); d.writeUInt32LE(at, 42);
    parts.push(h, n, z); dir.push(d, n); at += 30 + n.length + z.length;
  }
  const cd = Buffer.concat(dir), e = Buffer.alloc(22);
  e.writeUInt32LE(0x06054b50, 0); e.writeUInt16LE(files.length, 10); e.writeUInt32LE(cd.length, 12); e.writeUInt32LE(at, 16);
  return Buffer.concat([...parts, cd, e]);
}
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
    assert.deepEqual(i, { read: true, game: true, stages: [{ stageId: 'HillRoadForward', name: '' }, { stageId: 'HillRoadReverse', name: '' }], kind: 'track', twice: false });
  }
  const cars = Buffer.concat([Buffer.from('....'), Buffer.from('299ea20659695f3600000001', 'hex'), Buffer.from('....')]);
  assert.equal((await F.lookInside(file('C.zip', zip([['C_P.utoc', cars], ['C_P.ucas', 'c'], ['C_P.pak', 'p']])))).kind, 'car');
  assert.equal((await F.lookInside(file('T.zip', zip([['4K/T_P.pak', 'a'], ['2K/T_P.pak', 'b']])))).twice, true);
  assert.equal((await F.lookInside(file('R.zip', zip([['readme.txt', 'hi']])))).game, false);
  assert.equal((await F.lookInside(file('N.zip', Buffer.from('not a zip at all, long enough to look for one')))).game, false);
  assert.equal((await F.lookInside(file('S.7z', Buffer.from('7z')))).read, false);
  // the id the app gives a .tcacr's stage (client tcstage.stage_id's own answers)
  const json = '{"schema": "acrxs/stage-ir", "name": "Hill Road"}';
  const t = await F.lookInside(file('H.tcacr', zip([['stage/stage.json', json]])));
  assert.deepEqual(t.stages, [{ stageId: 'AcrXsMo08x9b28d5f0FullForward', name: 'Hill Road' }]);
  assert.equal(F.tcId(SHA('a')), 'AcrXsPo20xca978112');
  assert.equal(F.tcId(SHA('hello')), 'AcrXsYk41x2cf24dba');
  assert.deepEqual([TC_TAKEN, Object.keys(TC_OWN).length], [['Ln', 'Pt', 'Th', 'Uz'], 6]);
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
  const call = async (path, { me = 0, admin = false, body, app = '0.2.30', from = null } = {}) => {
    const r = await worker.fetch(new Request('https://acrdaily.com' + path, { method: body === undefined ? 'GET' : 'POST', redirect: 'manual',
      headers: { 'Content-Type': 'application/json', 'User-Agent': `ACR-Daily/${app} public`, ...(me && !from ? { Authorization: 'Bearer ' + token(me) } : {}),
        ...(from ? { Cookie: 'acr_session=' + token(me), Origin: from } : {}), ...(admin ? { Authorization: 'Bearer ' + ADMIN } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body) }), env, { waitUntil() {} });
    const type = r.headers.get('Content-Type') || '';
    return { status: r.status, to: r.headers.get('Location'), headers: r.headers, data: /json/.test(type) ? await r.json() : new Uint8Array(await r.arrayBuffer()) };
  };
  return { env, db, call, notices: (i) => db.prepare('SELECT body, ref FROM messages WHERE to_id = ? ORDER BY id').all(sid(i)) };
}
const inApp = async (call, app) => (await call('/api/community', { app })).data.categories.flatMap((c) => c.items.map((it) => ({ ...it, cat: c.id }))).filter((it) => it.mod);

test('sent, published, in the app, rated and written about, reported; the sender told', async () => {
  const { call, notices } = setup();
  assert.equal((await call('/api/mods', { body: TRACK })).status, 401);
  assert.equal((await call('/api/mods', { me: 5, body: TRACK })).status, 403, 'banned');
  assert.equal((await call('/api/mods', { me: 1, body: { ...TRACK, rights: false } })).status, 422, 'the box');
  assert.equal((await call('/api/mods', { me: 1, body: { ...TRACK, shot: '' } })).status, 400);
  const r = await call('/api/mods', { me: 1, body: TRACK }), id = r.data.id;
  assert.deepEqual([r.status, r.data.status], [200, 'pending'], JSON.stringify(r.data));

  // waiting: nobody else sees it, neither here nor in the app
  assert.deepEqual((await call('/api/mods')).data.mods, []);
  assert.deepEqual([(await call(`/api/mods/${id}/shot`)).status, (await call(`/api/mods/${id}/go`)).status], [404, 404]);
  assert.deepEqual(await inApp(call), []);
  assert.equal((await call('/api/mods/mine', { me: 1 })).data.mods[0].status, 'pending');
  assert.equal((await call('/api/admin/mods')).status, 403);
  const wait = (await call('/api/admin/mods', { admin: true })).data.mods;
  assert.deepEqual(wait.map((m) => [m.id, m.file.sha256, m.direct]), [[id, FILE.sha256, true]]);
  assert.equal((await call(`/api/admin/mods/${id}/shot`, { admin: true })).status, 200);

  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } })).data.status, 'published');
  assert.deepEqual(notices(1).map((n) => n.ref), ['mod:' + id]);
  assert.match(notices(1)[0].body, /^Your mod Hill Road is published/);
  const [m] = (await call('/api/mods')).data.mods;
  assert.deepEqual([m.title, m.by.name, m.direct, m.rally, m.stages.length], ['Hill Road', 'Driver 1', true, false, 2]);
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
  await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } });
  const file2 = { name: 'HillRoad_1.1.zip', size: 260e6, sha256: SHA('two') };
  assert.equal((await call(`/api/mods/${id}`, { me: 2, body: TRACK })).status, 404, 'not theirs');
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...TRACK, file: file2 } })).status, 422, 'another file, the same version');
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...TRACK, kind: 'other' } })).status, 422, 'it stays a stage');
  const v2 = { ...TRACK, version: '1.1', file: file2, shot: undefined };
  assert.deepEqual((await call(`/api/mods/${id}`, { me: 1, body: v2 })).data, { id, status: 'published', waiting: true });
  assert.equal((await inApp(call))[0].package.version, '1.0');
  assert.equal((await call('/api/mods/mine', { me: 1 })).data.mods[0].waiting, '1.1');
  assert.equal((await call('/api/admin/mods', { admin: true })).data.mods[0].next.sha256, file2.sha256);
  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'reject', note: 'It crashes.' } })).data.status, 'published');
  assert.match(notices(1).at(-1).body, /1\.1 was not published: 1\.0 stays: It crashes\./);
  assert.equal((await call('/api/admin/mods', { admin: true })).data.mods.length, 0);
  await call(`/api/mods/${id}`, { me: 1, body: { ...v2, shot: SHOT } });
  await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } });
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

const ROAD = Array.from({ length: 400 }, (_, k) => [k * 15, Math.sin(k / 30) * 200]);    // ~6 km
const run = (o = {}) => ({ track: 'Hill Road: Full', stageId: ID, car: 'Lancia Rally 037 Evo2', clockMs: 260000, points: ROAD, ...o });

test('a stage\'s first clean run makes it ready for online events; DRIVE asks for the mod; never in the dailies', async () => {
  const { env, db, call } = setup();
  assert.equal((await call('/api/routes/contribute', { me: 2, body: run() })).status, 422, 'a stage nobody published');
  const id = (await call('/api/mods', { me: 1, body: TRACK })).data.id;
  assert.equal((await call('/api/routes/contribute', { me: 2, body: run() })).status, 422, 'nor one still waiting');
  await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } });
  const got = await call('/api/routes/contribute', { me: 2, body: run() });
  assert.deepEqual([got.status, got.data.added, got.data.mod], [200, true, true], JSON.stringify(got.data));
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM pool WHERE track = ?').get('Hill Road: Full').n, 0);
  assert.equal((await call('/api/routes/contribute', { me: 3, body: run() })).data.added, false, 'the first one counts');
  // another stage at the same coordinates (a level of its own: the other way round here) is not the first one's route
  assert.equal((await call('/api/routes/contribute', { me: 3, body: run({ track: 'Hill Road: Reverse', stageId: ID2.replace('Full', '') }) })).data.added, true);
  assert.equal(modOfStage(ID2.replace('Full', '')).name, 'Hill Road Reverse', 'its id as the game itself has it, from the driver\'s save');
  assert.equal(modStageLike(ID2).stageId, ID2.replace('Full', ''));

  const [m] = (await call('/api/mods')).data.mods;
  assert.deepEqual([m.rally, m.stages.map((s) => s.rally)], [true, [true, true]]);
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
  assert.deepEqual([old.status, /0\.2\.30/.test(old.data.error)], [426, true], JSON.stringify(old.data));
  assert.equal((await start('0.2.30')).status, 200);

  // taken back by its maker: on no list, in no new event; the event that is on keeps its stage's name
  assert.deepEqual((await call(`/api/mods/${id}/delete`, { me: 1, body: {} })).data, { deleted: true });
  assert.deepEqual([(await call('/api/mods')).data.mods.length, (await inApp(call)).length], [0, 0]);
  assert.equal((await call('/api/catalog', { me: 2 })).data.rallies.some((r) => r.name === 'Scotland'), false);
  assert.deepEqual(await rallyPool(env, 'Scotland'), []);
  assert.deepEqual([menuName(ID), db.prepare('SELECT link, description, status FROM mods WHERE id = ?').get(id)].map((x) => (typeof x === 'object' ? { ...x } : x)),
    ['Hill Road', { link: null, description: null, status: 'removed' }]);
});

test('a car: in no event until the admin has cleared it, then as an event\'s one car; the classes and the dailies never have it', async () => {
  const { env, call } = setup();
  const id = (await call('/api/mods', { me: 1, body: CAR })).data.id;
  await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } });
  const [it] = await inApp(call);
  assert.deepEqual([it.cat, it.package.zip.url, it.package.zip.page], ['cars', undefined, CAR.link], 'a page: the browser gets it');
  assert.equal((await call(`/api/mods/${id}/go?direct=1`)).status, 409);
  assert.deepEqual([anyCar(CAR.title).id, eventModCars().length, carByName(CAR.title) === null || carByName(CAR.title).id !== CAR.car.id], ['Skoda130RS', 0, true]);
  const routes = [{ track: 'Wales Afon Bidno', stage_id: 'WelesS4HafrenSouthFullForward', length: 4793 }];
  const b = { name: 'Skoda Cup', rally: 'Wales', car: CAR.title, opens: Date.now() + 3600e3, closes: Date.now() + 5 * 86400e3,
    stages: [{ track: 'Wales Afon Bidno', day: 1, weather: 'Clear', time: '10:00' }] };
  assert.match(checkEvent(b, catalog(routes)).error, /can't be driven in events now/);

  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'set', events: true } })).data.events, true);
  const cat = catalog(routes);
  assert.deepEqual(cat.modCars, [{ name: CAR.title, id: 'Skoda130RS', cls: CAR.car.cls, group: 'Mods', requires: itemId(id), minApp: MODS_APP }]);
  assert.ok(!cat.cars.some((c) => c.name === CAR.title));
  const c = checkEvent(b, cat);
  assert.equal(c.value.car, CAR.title);
  assert.ok(checkEvent({ ...b, car: undefined, cars: [CAR.title, CARS[0].name] }, cat).error, 'not one of several');
  const ev = { id: 1, ...c.value, stages: JSON.stringify(c.value.stages), rules: JSON.stringify(c.value.rules) };
  assert.deepEqual(eventOut(ev, routes, Date.now()).cars.map((x) => [x.id, x.telemetry, x.requires]), [['Skoda130RS', CAR.car.telemetry, itemId(id)]]);
  assert.ok(!olderApp(COMMUNITY_EVENTS_NEWEST, MODS_APP));

  // its name is what its events know it by; a new file has to be cleared again
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...CAR, title: 'Skoda 200 RS' } })).status, 422);
  await call(`/api/mods/${id}`, { me: 1, body: { ...CAR, version: '1.0', file: { ...CAR.file, sha256: SHA('car2') } } });
  assert.equal((await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } })).data.events, false);
  assert.equal(eventModCars().length, 0);
  assert.equal(modCar(CAR.title).id, 'Skoda130RS', 'an event that has it goes on');
  await modsChanged(env);
});

test('something else has a list of its own in the app; without the tables there are just no mods', async () => {
  const { call, db } = setup();
  const id = (await call('/api/mods', { me: 1, body: { ...TRACK, kind: 'other', title: 'Night lights' } })).data.id;
  assert.ok(!community('https://acrdaily.com', Date.now()).categories.some((c) => c.id === 'other'));
  await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } });
  assert.deepEqual((await inApp(call)).map((x) => [x.cat, x.name]), [['other', 'Night lights']]);
  for (const t of ['mods', 'mod_shots', 'mod_votes', 'mod_flags']) db.prepare(`DROP TABLE ${t}`).run();
  db.prepare("DELETE FROM cache WHERE key = 'mods'").run();
  clearMods();
  assert.equal((await call('/api/community')).status, 200);
  assert.deepEqual(await inApp(call), []);
});

test('the page builds and its script parses, signed out too', async () => {
  const { call } = setup();
  const p = await call('/mods');
  assert.equal(p.status, 200);
  const text = new TextDecoder().decode(p.data);
  assert.match(text, /href="\/mods" data-k="mods"/);
  for (const h of [text, modsPage({}), adminPage()]) for (const [, s] of h.matchAll(/<script>([\s\S]*?)<\/script>/g)) new Function(s);
});
