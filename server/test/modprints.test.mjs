// Which files a time on a mod was driven with (src/modprints.js, docs/mods.md): kept with an event's stages, a time trial's run and a daily's;
// which version they are known by a mod's sender's runs or its package's list; who drove others than most, for whoever runs the event.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import worker from '../src/index.js';
import { cleanFiles, keepRunFiles, learn, oddOnes, packedFiles } from '../src/modprints.js';
import { clearMods, MODS_APP } from '../src/modset.js';
import { itemId, modsChanged } from '../src/mods.js';
import { CARS } from '../src/cars.js';
import { fakeD1, sid } from './faked1.mjs';

const SHA = (s) => createHash('sha256').update(s).digest('hex'), ADMIN = 'k'.repeat(40);
const JPG = 'data:image/jpeg;base64,' + Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.alloc(3000, 7)]).toString('base64');
const TRACK = { kind: 'track', title: 'Hill Road', author: 'Ana', version: '1.0', location: 'Scotland', surface: 'Gravel', description: 'A narrow gravel road up a hill.', link: 'https://www.overtake.gg/downloads/hill.1/',
  rights: true, shot: JPG, stages: [{ stageId: 'HillRoadFullForward', name: 'Hill Road' }, { stageId: 'HillRoadFullReverse', name: 'Hill Back' }],
  file: { name: 'Hill.zip', size: 5000, sha256: SHA('v1') } };
const set = (stem, seed, size = 5000) => [[`${stem}.pak`, 300, 'aaaaaaaa'], [`${stem}.ucas`, size, SHA(seed).slice(0, 8)], [`${stem}.utoc`, 900, SHA(seed + 'u').slice(0, 8)]];

function setup() {
  clearMods();
  const { env, db } = fakeD1({ ADMIN_KEY: ADMIN, SITE_URL: 'https://acrdaily.com' }), token = (i) => String(i).repeat(64).slice(0, 64);
  for (let i = 1; i <= 7; i++) {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'Driver ' + i);
    db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(SHA(token(i)), sid(i));
  }
  const call = async (path, { me = 0, admin = false, body } = {}) => {
    const r = await worker.fetch(new Request('https://acrdaily.com' + path, { method: body === undefined ? 'GET' : 'POST', headers: { 'Content-Type': 'application/json', 'User-Agent': `ACR-Daily/${MODS_APP} public`,
      ...(me ? { Authorization: 'Bearer ' + token(me) } : {}), ...(admin ? { Authorization: 'Bearer ' + ADMIN } : {}) }, body: body === undefined ? undefined : JSON.stringify(body) }), env, { waitUntil() {} });
    return { status: r.status, data: /json/.test(r.headers.get('Content-Type') || '') ? await r.json() : null };
  };
  return { env, db, call };
}
const road = (n = 0) => Array.from({ length: 400 }, (_, k) => [k * 15 + n * 5000, Math.sin(k / 30) * 200]);
/** The mod sent in, driven by its sender (files: what each stage's run says is in the game) and up. */
async function up(call, files = (i) => set(i ? 'HillBack_P' : 'HillRoad_P', 'v1' + i), body = TRACK, id = null) {
  const r = await call(id ? `/api/mods/${id}` : '/api/mods', { me: 1, body });
  assert.equal(r.status, 200, JSON.stringify(r.data));
  const no = id || r.data.id;
  for (const [i, s] of body.stages.entries()) {
    const x = await call(`/api/mods/${no}/run`, { me: 1, body: { sha256: body.file.sha256, track: 'GB ' + s.name, stageId: s.stageId, car: 'Lancia 037', carId: 'LanciaRally037Evo2', clockMs: 260000, points: road(i),
      modFiles: { stage: { item: itemId(no), version: body.version, files: files(i) } } } });
    assert.equal(x.status, 200, JSON.stringify(x.data));
  }
  assert.equal((await call(`/api/admin/mods/${no}`, { admin: true, body: { action: 'publish' } })).status, 200);
  return no;
}
async function rally(call, me = 2) {
  const st = (track, time) => ({ track, day: 1, time, weather: 'Clear' });
  const r = await call('/api/rallies', { me, body: { name: 'Hill Night', rally: 'Scotland', car: CARS[0].name, public: true, hide: { stages: false, weather: false, times: false }, opens: Date.now() - 1000, closes: Date.now() + 864e5,
    stages: [st('GB Hill Road', '10:00'), st('GB Hill Back', '12:00')] } });
  assert.equal(r.status, 200, JSON.stringify(r.data));
  return r.data.eventId || r.data.id;
}
/** Both its stages driven; sent: what goes with each (a function of the stage). */
async function drive(call, ev, me, sent) {
  for (const no of [0, 1]) {
    const s = await call(`/api/events/${ev}/${no ? 'begin' : 'start'}`, { me, body: { no, car: CARS[0].name, at: Date.now() + no } });
    assert.equal(s.status, 200, JSON.stringify(s.data));
    const r = await call(`/api/events/${ev}/stage`, { me, body: { no, timeMs: 300000 + me * 1000, penaltyMs: 0, splitsMs: [], modFiles: sent && sent(no) } });
    assert.equal(r.status, 200, JSON.stringify(r.data));
  }
}

test('what an app sends, put right', () => {
  assert.deepEqual(cleanFiles([['b.ucas', 5, 'ABCDEF01'], ['A.pak', 1, '00000000'], ['A.PAK', 2, '11111111'], ['../x.pak', 1, '00000000'], ['x.exe', 1, '00000000'], ['y.pak', -1, '00000000'], ['z.pak', 1, 'xyz'], null, 'x']),
    [['A.PAK', 2, '11111111'], ['b.ucas', 5, 'abcdef01']]);
  assert.deepEqual([cleanFiles([]), cleanFiles('x'), cleanFiles(null)], [null, null, null]);
  assert.deepEqual(packedFiles([{ name: 'a/b/Hill_P.pak', size: 3, crc: '0000000a' }, { name: 'readme.txt', size: 3, crc: '0000000a' }]), [['Hill_P.pak', 3, '0000000a']]);
});

test("an event on a mod's stages: whoever runs it sees who drove other files than most; nobody else does", async () => {
  const { db, call } = setup(), no = await up(call), item = itemId(no), ev = await rally(call);
  const as = (seed, more = {}) => (i) => ({ stage: { item, version: '1.0', files: set(i ? 'HillBack_P' : 'HillRoad_P', seed + i), ...more } });
  assert.equal((await call(`/api/events/${ev}`, { me: 2 })).data.modFiles.items.length, 0, 'nobody has driven');
  await drive(call, ev, 3, as('v1'));
  await drive(call, ev, 4, (i) => ({ stage: { item, files: set(i ? 'HillBack_P' : 'HillRoad_P', 'v1' + i) } }));                       // (put in by hand: the same files)
  await drive(call, ev, 5, (i) => (i ? as('mine')(i) : as('v1')(i)));                       // (SS2's changed on their PC)
  await drive(call, ev, 6, (i) => ({ ...as('v1')(i), over: ['zz_more_grip_P'] }));
  await drive(call, ev, 7, null);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM run_files').get().n, 8);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM file_sets').get().n, 3, 'the same files are kept once');
  const { data } = await call(`/api/events/${ev}`, { me: 2 });
  assert.deepEqual(data.modFiles.items, [{ item, name: 'Hill Road', part: 'stage', stages: [1, 2], state: 'version', version: '1.0', drivers: 4 }]);
  const odd = { item, mod: 'Hill Road', part: 'stage', version: '1.0' };
  assert.deepEqual(data.modFiles.odd, [{ steamId: sid(5), name: 'Driver 5', ...odd, stages: [2], state: 'changed', most: '1.0' },
    { steamId: sid(6), name: 'Driver 6', ...odd, stages: [1, 2], state: 'over', by: ['zz_more_grip_P'] }]);
  assert.deepEqual(data.modFiles.silent, [{ steamId: sid(7), name: 'Driver 7', stages: [1, 2] }]);
  for (const me of [0, 5]) assert.equal((await call(`/api/events/${ev}`, { me })).data.modFiles, undefined, 'for its organizer');
  assert.deepEqual((await call(`/api/admin/modfiles?event=${ev}`, { admin: true })).data.odd, data.modFiles.odd);
  assert.equal((await call(`/api/admin/modfiles?event=${ev}`)).status, 403);
  // deleted: what was kept of it too
  await call(`/api/events/${ev}/delete`, { me: 2, body: {} });
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM run_files').get().n, 0);
});

test('a new version while an event runs: the older one is still known by its number', async () => {
  const { env, db, call } = setup(), no = await up(call), item = itemId(no), ev = await rally(call), at = (v, i) => set(i ? 'HillBack_P' : 'HillRoad_P', v + i);
  await drive(call, ev, 3, (i) => ({ stage: { item, version: '1.0', files: at('v1', i) } }));
  await up(call, (i) => at('v2', i), { ...TRACK, version: '2.0', file: { ...TRACK.file, sha256: SHA('v2') } }, no);
  await modsChanged(env, Date.now());
  for (const me of [4, 5]) await drive(call, ev, me, (i) => ({ stage: { item, version: '2.0', files: at('v2', i) } }));
  const { data } = await call(`/api/events/${ev}`, { me: 2 });
  assert.deepEqual(data.modFiles.items.map((x) => [x.state, x.version, x.stages, x.drivers]), [['version', '2.0', [1, 2], 2]]);
  assert.deepEqual(data.modFiles.odd.map((x) => [x.name, x.state, x.version, x.most, x.stages]), [['Driver 3', 'version', '1.0', '2.0', [1, 2]]]);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM mod_files WHERE item = ?').get(item).n, 2);
});

test('no version known, built on each PC, two of each: compared with one another', () => {
  const row = (me, set_, o = {}) => ({ stage: 0, steam_id: sid(me), name: 'D' + me, part: 'stage', item: 'pool-x', set: set_, files: JSON.stringify(set('X_P', set_)), version: null, made: 0, over_by: null, ...o });
  let r = oddOnes([row(1, 'a'), row(2, 'a'), row(3, 'b')], []);
  assert.deepEqual([r.items[0].state, r.items[0].drivers, r.odd.map((x) => [x.name, x.state])], ['other', 2, [['D3', 'other']]]);
  r = oddOnes([row(1, 'a', { made: 1, version: '1.1' }), row(2, 'b', { made: 1, version: '1.1' }), row(3, 'c', { made: 1, version: '1.0' })], []);
  assert.deepEqual([r.items[0].state, r.items[0].version, r.odd.map((x) => [x.name, x.version, x.most])], ['made', '1.1', [['D3', '1.0', '1.1']]]);
  // as many on each: the version known here is what the others are told apart from; the newer of two
  const known = [{ item: 'pool-x', sha256: 'q', version: '1', files: JSON.stringify(set('X_P', 'a')), created: 1 }, { item: 'pool-x', sha256: 'r', version: '2', files: JSON.stringify(set('X_P', 'b')), created: 2 }];
  assert.deepEqual(oddOnes([row(1, 'z'), row(2, 'a')], known).odd.map((x) => x.name), ['D1']);
  assert.deepEqual(oddOnes([row(1, 'a'), row(2, 'b')], known).odd.map((x) => [x.name, x.version, x.most]), [['D1', '1', '2']]);
  assert.deepEqual(oddOnes([], known), { items: [], odd: [] });
});

test("a time trial's and a daily's runs; nothing is lost for it", async () => {
  const { env, db, call } = setup();
  await keepRunFiles(env, { kind: 'tt', id: 5, steamId: sid(1) }, { stage: { item: 'mod-1', files: set('X_P', 'a') }, car: { item: 'mod-2', files: set('C_P', 'c'), made: true } }, 1000);
  assert.deepEqual(db.prepare('SELECT kind, id, stage, part, item, made FROM run_files ORDER BY part').all().map((r) => Object.values(r)), [['tt', 5, 0, 'car', 'mod-2', 1], ['tt', 5, 0, 'stage', 'mod-1', 0]]);
  db.prepare("INSERT INTO tt_runs (id, week, slot, steam_id, track, car, status, created) VALUES (5, 'p-abc', 3, ?, 't', 'c', 'finished', 0), (6, 'p-abc', 3, ?, 't', 'c', 'finished', 0)").run(sid(1), sid(2));
  const r = await call('/api/admin/modfiles?tt=p-abc/3', { admin: true });
  assert.deepEqual([r.data.items.length, r.data.odd, r.data.silent.map((x) => x.name)], [2, [], ['Driver 2']]);
  assert.equal((await call('/api/admin/modfiles?tt=nope', { admin: true })).status, 400);
  for (const bad of [null, 'x', {}, { stage: 5 }, { stage: { files: [['x.exe', 1, '0']] } }]) await keepRunFiles(env, { kind: 'tt', id: 9, steamId: sid(1) }, bad, 1000);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM run_files WHERE id = 9').get().n, 0);
  // a site put up before its migration: the time counts all the same
  for (const t of ['run_files', 'file_sets', 'mod_files']) db.prepare(`DROP TABLE ${t}`).run();
  await keepRunFiles(env, { kind: 'tt', id: 5, steamId: sid(1) }, { stage: { item: 'mod-1', files: set('X_P', 'a') } }, 1000);
  await learn(env, { item: 'mod-1', sha256: 'x', version: '1' }, set('X_P', 'a'), 1000);
  const no = await up(call), ev = await rally(call);
  await drive(call, ev, 3, (i) => ({ stage: { item: itemId(no), files: set('X_P', 'v' + i) } }));
  const { data } = await call(`/api/events/${ev}`, { me: 2 });
  assert.deepEqual([data.standings.length, data.modFiles], [1, undefined]);
});
