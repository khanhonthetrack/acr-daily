// The shared mods' files kept here, when their authors want it (src/modhost.js, docs/mods.md "Where the file is"): sent in parts, gone on with,
// only ever given out while the mod is up or its sender's to drive, deleted with it; the limits; "this is my work".
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import worker from '../src/index.js';
import { filePath, HOST, hostCleanup } from '../src/modhost.js';
import { clearMods, MODS_APP } from '../src/modset.js';
import { modSendPage } from '../src/modsendpage.js';
import { oddJs, oddOne } from '../src/zipcheck.js';
import { CARS } from '../src/cars.js';
import { fakeD1, sid } from './faked1.mjs';
import { fakeR2 } from './faker2.mjs';
import { zip, zipOf } from './zips.mjs';

HOST.part = 1000;                                          // (parts of 48 MB: not in a test)
const DAY = 86400000, SHA = (s) => createHash('sha256').update(s).digest('hex'), ADMIN = 'k'.repeat(40), EMAIL_ID = '10000000000000007';
const JPG = 'data:image/jpeg;base64,' + Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.alloc(3000, 7)]).toString('base64');
const BYTES = zipOf(2500, 7), fileOf = (b, name = 'Hill Road.zip') => ({ name, size: b.length, sha256: SHA(b) });
const FORM = { kind: 'track', title: 'Hill Road', author: 'Ana', version: '1.0', location: 'Scotland', surface: 'Gravel', description: '', link: '', rights: true, shot: JPG,
  stages: [{ stageId: 'HillRoadFullForward', name: 'Hill Road' }], file: fileOf(BYTES) };

function setup({ bucket = true } = {}) {
  clearMods();
  const MODS = bucket ? fakeR2({ minPart: 1000 }) : undefined, { env, db } = fakeD1({ ADMIN_KEY: ADMIN, SITE_URL: 'https://acrdaily.com', ...(MODS ? { MODS } : {}) });
  const token = (i) => SHA('token' + i), who = [sid(1), sid(2), sid(3), EMAIL_ID];
  who.forEach((id, i) => {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(id, 'Driver ' + (i + 1));
    db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(SHA(token(i + 1)), id);
  });
  const call = async (path, { me = 0, admin = false, body, raw, method, headers = {} } = {}) => {
    const r = await worker.fetch(new Request('https://acrdaily.com' + path, { method: method || (body === undefined ? 'GET' : 'POST'), redirect: 'manual', headers: { 'User-Agent': `ACR-Daily/${MODS_APP} public`,
      ...(raw ? { 'Content-Length': String(raw.length) } : { 'Content-Type': 'application/json' }), ...(me ? { Authorization: 'Bearer ' + token(me) } : {}), ...(admin ? { Authorization: 'Bearer ' + ADMIN } : {}), ...headers },
      body: raw || (body === undefined ? undefined : JSON.stringify(body)) }), env, { waitUntil() {} });
    return { status: r.status, headers: r.headers, to: r.headers.get('Location'), data: /json/.test(r.headers.get('Content-Type') || '') ? await r.json() : Buffer.from(await r.arrayBuffer()) };
  };
  /** A file uploaded as the page does it. -> its id */
  const upload = async (bytes, { me = 1, form = {} } = {}) => {
    const u = await call('/api/mods/upload', { me, body: { ...FORM, file: fileOf(bytes), ...form } });
    assert.equal(u.status, 200, JSON.stringify(u.data));
    for (let i = 1; i <= (u.data.parts || 0); i++) if (!u.data.have.includes(i)) assert.equal((await call(`/api/mods/upload/${u.data.id}/${i}`, { me, method: 'PUT', raw: bytes.subarray((i - 1) * 1000, i * 1000) })).status, 200);
    if (!u.data.done) assert.deepEqual((await call(`/api/mods/upload/${u.data.id}/done`, { me, body: {} })).data, { id: u.data.id, done: true });
    return u.data.id;
  };
  const drive = (id, sha, me = 1) => call(`/api/mods/${id}/run`, { me, body: { sha256: sha, stageId: 'HillRoadFullForward', track: 'GB Hill Road', car: 'Lancia 037', carId: 'LanciaRally037Evo2', clockMs: 260000,
    points: Array.from({ length: 400 }, (_, k) => [k * 15, Math.sin(k / 30) * 200]) } });
  const publish = (id) => call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } });
  const item = async (me = 0) => (await call('/api/community', { me })).data.categories.flatMap((c) => c.items).find((it) => it.mod);
  return { env, db, MODS, call, upload, drive, publish, item };
}
const at = (url) => new URL(url).pathname;

test('hosted here, end to end: uploaded, its sender drives it, up, installed from here by everyone, deleted', async () => {
  const { db, MODS, call, upload, drive, publish, item } = setup();
  const up = await upload(BYTES);
  assert.deepEqual(MODS.objects.get('mods/' + up), BYTES);
  assert.equal((await call(filePath(up, 'x.zip'))).status, 404, 'no mod has it yet: nobody gets it');
  const made = await call('/api/mods', { me: 1, body: { ...FORM, upload: up } });
  assert.equal(made.status, 200, JSON.stringify(made.data));
  const id = made.data.id;
  // its sender's app gets it from here, with no page of theirs in the way; nobody else sees the mod or its address
  const mine = await item(1);
  assert.deepEqual([mine.package.zip.url, mine.package.zip.page, mine.package.zip.sha256, mine.support, mine.page], ['https://acrdaily.com' + filePath(up, 'Hill Road.zip'), undefined, SHA(BYTES), null, null]);
  assert.equal(await item(2), undefined);
  assert.deepEqual((await call(at(mine.package.zip.url))).data, BYTES);
  assert.equal((await call(`/api/mods/${id}/go`)).status, 404);
  assert.equal((await drive(id, SHA(BYTES))).data.ready, true);
  const wait = (await call('/api/admin/mods', { admin: true })).data;
  assert.deepEqual([wait.mods[0].hosted, wait.mods[0].fileAt, wait.storage], [true, filePath(up, 'Hill Road.zip'), { on: true, files: 1, bytes: 2500, max: 1000e9 }]);
  assert.equal((await publish(id)).status, 200);
  // up: a card, and one click in the app
  const card = (await call('/api/mods')).data.mods[0];
  assert.deepEqual([card.hosted, card.hostName, card.direct, card.link, JSON.stringify(card).includes(up)], [true, 'ACR Daily', true, '', false]);
  const it = await item();
  assert.equal(it.package.zip.url, `https://acrdaily.com/api/mods/${id}/go?direct=1`);
  const go = await call(`/api/mods/${id}/go?direct=1`);
  assert.deepEqual([go.status, at(go.to)], [302, filePath(up, 'Hill Road.zip')]);
  const whole = await call(at(go.to)), h = (k, r = whole) => r.headers.get(k);
  assert.deepEqual([whole.status, h('Content-Length'), h('Content-Type'), h('X-Content-Type-Options'), h('Content-Disposition'), h('Accept-Ranges')], [200, '2500', 'application/octet-stream', 'nosniff', 'attachment; filename="Hill Road.zip"', 'bytes']);
  // (the app going on with a download that was cut off)
  const rest = await call(at(go.to), { headers: { Range: 'bytes=2000-' } });
  assert.deepEqual([rest.status, h('Content-Range', rest), h('Content-Length', rest), rest.data.equals(BYTES.subarray(2000))], [206, 'bytes 2000-2499/2500', '500', true]);
  assert.equal(db.prepare('SELECT clicks FROM mods WHERE id = ?').get(id).clicks, 1);
  // taken off: not given out, at once; put back: again
  await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'hide', note: 'x' } });
  assert.equal((await call(at(go.to))).status, 404);
  await publish(id);
  assert.equal((await call(at(go.to))).status, 200);
  await call(`/api/mods/${id}/delete`, { me: 1, body: {} });
  assert.deepEqual([(await call(at(go.to))).status, MODS.objects.size, db.prepare('SELECT COUNT(*) AS n FROM mod_uploads').get().n], [404, 0, 0]);
});

test('an upload that was cut off goes on where it was; its parts and who may send them', async () => {
  const { MODS, call } = setup(), begin = (me = 1, o = {}) => call('/api/mods/upload', { me, body: { ...FORM, ...o } });
  const put = (id, n, raw, me = 1) => call(`/api/mods/upload/${id}/${n}`, { me, method: 'PUT', raw });
  const { id, part, parts, have } = (await begin()).data;
  assert.deepEqual([part, parts, have], [1000, 3, []]);
  assert.equal((await put(id, 1, BYTES.subarray(0, 1000), 2)).status, 404, "another driver's");
  assert.equal((await put(id, 1, BYTES.subarray(0, 1000), 0)).status, 401);
  for (const [n, raw] of [[1, BYTES.subarray(0, 999)], [3, BYTES.subarray(0, 1000)], [4, BYTES.subarray(0, 1000)], [0, BYTES.subarray(0, 1000)]]) assert.equal((await put(id, n, raw)).status, 400, `part ${n}`);
  await put(id, 2, BYTES.subarray(1000, 2000)); await put(id, 1, Buffer.alloc(1000)); await put(id, 1, BYTES.subarray(0, 1000));      // (sent again: the last one counts)
  assert.match((await call(`/api/mods/upload/${id}/done`, { me: 1, body: {} })).data.error, /1 of 3 parts are missing/);
  assert.match((await call('/api/mods', { me: 1, body: { ...FORM, upload: id } })).data.error, /isn't finished yet/);
  assert.deepEqual((await begin()).data, { id, part, parts, have: [1, 2] }, 'the same file again: from there');
  await put(id, 3, BYTES.subarray(2000));
  assert.equal((await call(`/api/mods/upload/${id}/done`, { me: 1, body: {} })).data.done, true);
  assert.deepEqual([MODS.objects.get('mods/' + id).equals(BYTES), (await begin()).data], [true, { id, done: true }]);
  assert.equal((await put(id, 1, BYTES.subarray(0, 1000))).status, 409, 'finished: nothing of it can be changed');
  assert.match((await call('/api/mods', { me: 2, body: { ...FORM, upload: id } })).data.error, /can't find that file/, "somebody else's file");
  assert.match((await call('/api/mods', { me: 1, body: { ...FORM, upload: id, file: fileOf(Buffer.from('x')) } })).data.error, /not the file you uploaded/);
  const b = (await begin(1, { file: fileOf(Buffer.alloc(1500, 3)) })).data;
  await call(`/api/mods/upload/${b.id}/cancel`, { me: 1, body: {} });
  assert.deepEqual([MODS.ups.size, (await call(`/api/mods/upload/${b.id}/done`, { me: 1, body: {} })).status], [0, 404]);
});

test('what is refused before anything is uploaded', async () => {
  const { env, db, call, upload } = setup(), begin = (o = {}, me = 1) => call('/api/mods/upload', { me, body: { ...FORM, ...o } }), big = (size, n = 'x') => ({ file: { name: 'A.zip', size, sha256: SHA(n + size) } });
  assert.equal((await begin({}, 0)).status, 401);
  assert.deepEqual([(await begin({}, 4)).status, /Steam account/.test((await begin({}, 4)).data.error)], [403, true], 'an account made with an email address');
  assert.match((await begin({ title: 'x' })).data.error, /a name of 2/, 'the form is looked at first');
  assert.equal((await begin({ rights: false })).status, 422);
  assert.match((await begin({ access: 'members', link: 'https://www.patreon.com/a' })).data.error, /supporters-only mod can't be uploaded/);
  assert.equal((await begin(big(6.1e9))).status, 413);
  assert.equal((await begin(big(6e9, 'a'))).status, 200);
  assert.equal((await begin(big(6e9, 'b'))).status, 200);
  assert.match((await begin(big(1e9))).data.error, /already have an upload running/);
  db.exec("UPDATE mod_uploads SET status = 'done'");
  assert.equal((await begin(big(5e9, 'c'))).status, 200, 'as much as they like: 17 GB of one driver');
  db.exec("DELETE FROM mod_uploads WHERE size = 5e9");
  env.MODS_MAX_GB = '13';
  assert.deepEqual([(await begin(big(2e9), 2)).status, (await begin(big(0.5e9), 2)).status], [507, 200], 'the whole site has its limit');
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM mod_uploads').get().n, 3);
  delete env.MODS_MAX_GB;
  // up already as somebody else's mod: said before 4 GB are on their way
  const f = setup(), a = await f.upload(BYTES), id = (await f.call('/api/mods', { me: 1, body: { ...FORM, upload: a } })).data.id;
  await f.drive(id, SHA(BYTES)); await f.publish(id);
  assert.match((await f.call('/api/mods/upload', { me: 2, body: FORM })).data.error, /on the page already/);
  assert.ok(upload);
});

test('a new version, a link in its place and back; what no mod has any more goes', async () => {
  const f = setup(), { env, db, MODS, call, upload, drive, publish } = f, two = zipOf(1200, 5), a = await upload(BYTES);
  const id = (await call('/api/mods', { me: 1, body: { ...FORM, upload: a } })).data.id;
  await drive(id, SHA(BYTES)); await publish(id);
  // its words changed: the same file, not sent again
  assert.deepEqual((await call('/api/mods/upload', { me: 1, body: { ...FORM, mod: id } })).data, { id: a, done: true });
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...FORM, shot: undefined, description: 'New words.', upload: a } })).data.drive.ready, true);
  await publish(id);
  const v2 = { ...FORM, version: '2.0', file: fileOf(two) }, b = await upload(two, { form: { version: '2.0', mod: id } });
  await call(`/api/mods/${id}`, { me: 1, body: { ...v2, upload: b } });
  assert.deepEqual([(await call(filePath(a, 'x'))).status, (await call(filePath(b, 'x'))).status], [200, 200], 'both: one is up, one is its sender\'s to drive');
  await drive(id, SHA(two)); await publish(id);
  assert.equal((await call(filePath(a, 'x'))).status, 404);
  assert.equal(await hostCleanup(env, Date.now()), 0, 'not before a day');
  assert.equal(await hostCleanup(env, Date.now() + 2 * DAY), 1);
  assert.deepEqual([...MODS.objects.keys()], ['mods/' + b]);
  // at a link of theirs after all: the same file, so nothing to drive again
  const moved = await call(`/api/mods/${id}`, { me: 1, body: { ...v2, upload: null, link: 'https://www.overtake.gg/downloads/hill.1/' } });
  assert.equal(moved.data.drive.ready, true, JSON.stringify(moved.data));
  await publish(id);
  await hostCleanup(env, Date.now() + 2 * DAY);
  assert.deepEqual([MODS.objects.size, db.prepare('SELECT upload, link FROM mods WHERE id = ?').get(id).upload], [0, null]);
  // never sent with a form, and one cut off
  const other = { title: 'Other', stages: [{ stageId: 'OtherFullForward', name: 'Other' }] };
  await upload(zipOf(1100, 9), { form: other }); await call('/api/mods/upload', { me: 1, body: { ...FORM, ...other, file: fileOf(Buffer.alloc(900, 9)) } });
  assert.equal(await hostCleanup(env, Date.now() + 3 * DAY), 2);
  assert.deepEqual([MODS.objects.size, MODS.ups.size, db.prepare('SELECT COUNT(*) AS n FROM mod_uploads').get().n], [0, 0, 0]);
});

test('nobody could get it for a month: its file goes, and its sender is told what to do', async () => {
  const { env, db, MODS, call, upload, drive, publish } = setup(), a = await upload(BYTES), id = (await call('/api/mods', { me: 1, body: { ...FORM, upload: a } })).data.id;
  await drive(id, SHA(BYTES));
  await hostCleanup(env, Date.now() + 40 * DAY);
  assert.equal(MODS.objects.size, 1, 'it waits for the admin: that is not theirs to pay for');
  await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'reject', note: 'no' } });
  await hostCleanup(env, Date.now() + 40 * DAY);
  assert.deepEqual([MODS.objects.size, db.prepare('SELECT status FROM mod_uploads').get().status], [0, 'gone']);
  assert.equal((await call('/api/mods/mine', { me: 1 })).data.mods[0].lost, true);
  assert.match((await publish(id)).data.error, /upload it again/);
  assert.match((await call(`/api/mods/${id}`, { me: 1, body: { ...FORM, upload: a } })).data.error, /30 days: upload it again/);
  const again = await upload(BYTES, { form: { mod: id } });
  assert.notEqual(again, a);
  assert.equal((await call(`/api/mods/${id}`, { me: 1, body: { ...FORM, upload: again } })).data.drive.ready, true);
  assert.equal((await publish(id)).status, 200);
});

test('no bucket: the form asks for a link, as before', async () => {
  const { call } = setup({ bucket: false });
  assert.equal((await call('/api/mods/upload', { me: 1, body: FORM })).status, 409);
  assert.equal((await call('/api/mods', { me: 1, body: FORM })).status, 400);
  assert.equal((await call('/api/mods', { me: 1, body: { ...FORM, upload: 'a'.repeat(32) } })).status, 409);
  assert.equal((await call('/api/mods', { me: 1, body: { ...FORM, link: 'https://example.com/a.zip' } })).status, 200);
  assert.deepEqual([modSendPage({}).includes('id="f-host"'), modSendPage({ MODS: {} }).includes('id="f-host"')], [false, true]);
});

test("somebody else's work: a report says whose, and anyone can ask without an account", async () => {
  const { env, db, call, upload, drive, publish } = setup(), a = await upload(BYTES), id = (await call('/api/mods', { me: 1, body: { ...FORM, upload: a } })).data.id;
  await drive(id, SHA(BYTES)); await publish(id);
  assert.equal((await call(`/api/mods/${id}/flag`, { me: 2, body: { reason: 'stolen' } })).status, 422);
  await call(`/api/mods/${id}/flag`, { me: 2, body: { reason: 'stolen', text: 'By Bea: https://example.com/original' } });
  const m = (await call('/api/admin/mods?status=flagged', { admin: true })).data.mods[0];
  assert.deepEqual([m.reasons, m.said], [{ stolen: 1 }, [{ reason: 'stolen', text: 'By Bea: https://example.com/original', by: { steamId: sid(2), name: 'Driver 2' } }]]);
  const ask = (o = {}, ip = '1.2.3.4') => call('/api/mods/claim', { body: { mod: id, name: 'Bea', email: 'Bea@Example.com', text: 'The road is mine: https://example.com/original', ...o }, headers: { Origin: 'https://acrdaily.com', 'CF-Connecting-IP': ip } });
  for (const bad of [{ name: 'x' }, { email: 'nobody' }, { text: 'mine' }]) assert.equal((await ask(bad)).status, 400, JSON.stringify(bad));
  assert.deepEqual([(await ask()).status, (await ask({ mod: '' })).status, (await ask()).status, (await ask()).status, (await ask({}, '5.6.7.8')).status], [200, 200, 200, 429, 200]);
  assert.equal((await call('/api/admin/mods/claims')).status, 403);
  const { claims } = (await call('/api/admin/mods/claims', { admin: true })).data, one = claims.at(-1);
  assert.deepEqual(claims.map((c) => c.id), [4, 3, 2, 1], 'the newest first, those of one moment too');
  assert.deepEqual([claims.length, one.title, one.mod_status, one.email, one.status, 'ip' in one], [4, 'Hill Road', 'published', 'bea@example.com', 'new', false]);
  assert.equal((await call(`/api/admin/mods/claims/${one.id}`, { admin: true, body: { action: 'done' } })).data.status, 'done');
  await hostCleanup(env, Date.now() + 2 * DAY);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM mod_claims WHERE ip IS NOT NULL').get().n, 0, 'the address\'s code: a day');
  await hostCleanup(env, Date.now() + 100 * DAY);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM mod_claims').get().n, 3, 'an answered one: 90 days');
});

test('its sender is told how many events need it; the migrations give what the schema has', async () => {
  const { call, upload, drive, publish } = setup(), a = await upload(BYTES), id = (await call('/api/mods', { me: 1, body: { ...FORM, upload: a } })).data.id;
  await drive(id, SHA(BYTES)); await publish(id);
  const made = await call('/api/rallies', { me: 2, body: { name: 'Hill Night', rally: 'Scotland', car: CARS[0].name, public: true, hide: { stages: false, weather: false, times: false }, opens: Date.now() - 1000, closes: Date.now() + DAY,
    stages: [{ track: 'GB Hill Road', day: 1, time: '10:00', weather: 'Clear' }] } });
  assert.equal(made.status, 200, JSON.stringify(made.data));
  assert.equal((await call('/api/mods/mine', { me: 1 })).data.mods[0].events, 1);
  const whole = fakeD1().db, db = new DatabaseSync(':memory:'), sql = (n) => readFileSync(new URL(`../migrations/${n}`, import.meta.url), 'utf8'), cols = (d, t) => d.prepare(`SELECT name FROM pragma_table_info('${t}')`).all().map((r) => r.name).sort();
  db.exec(whole.prepare("SELECT sql FROM sqlite_master WHERE name = 'routes'").get().sql);
  for (const n of ['0112_mods.sql', '0113_pool_mods.sql', '0114_mod_files.sql', '0115_mod_uploads.sql']) db.exec(sql(n));
  for (const t of ['mods', 'mod_flags', 'mod_uploads', 'mod_upload_parts', 'mod_claims', 'mod_files', 'run_files', 'file_sets']) assert.deepEqual(cols(db, t), cols(whole, t), t);
});

test('a file two mods of one driver have stays while either is up', async () => {
  const { env, db, MODS, call, upload, drive, publish } = setup(), a = await upload(BYTES), one = (await call('/api/mods', { me: 1, body: { ...FORM, upload: a } })).data.id;
  await call(`/api/admin/mods/${one}`, { admin: true, body: { action: 'reject', note: 'no' } });
  const two = (await call('/api/mods', { me: 1, body: { ...FORM, upload: await upload(BYTES) } })).data.id;
  await drive(two, SHA(BYTES)); assert.equal((await publish(two)).status, 200);
  await hostCleanup(env, Date.now() + 40 * DAY);
  assert.deepEqual([MODS.objects.size, db.prepare('SELECT status FROM mod_uploads').get().status], [1, 'done']);
});

test('put together, but the database never heard: the next try finds it whole', async () => {
  const { env, MODS, call } = setup(), { id } = (await call('/api/mods/upload', { me: 1, body: FORM })).data, batch = env.DB.batch;
  for (const n of [1, 2, 3]) await call(`/api/mods/upload/${id}/${n}`, { me: 1, method: 'PUT', raw: BYTES.subarray((n - 1) * 1000, n * 1000) });
  env.DB.batch = async () => { throw new Error('D1 is down'); };
  await call(`/api/mods/upload/${id}/done`, { me: 1, body: {} }).catch(() => {});
  env.DB.batch = batch;
  assert.equal((await call(`/api/mods/upload/${id}/done`, { me: 1, body: {} })).data.done, true);
  assert.deepEqual(MODS.objects.get('mods/' + id), BYTES);
});

test('no programs in a file kept here: looked at once it is all in, by its list', async () => {
  const { db, MODS, call } = setup();
  let n = 0;
  const send = async (files, { name = 'Hill Road.zip', raw = null } = {}) => {
    const b = raw || zip([...files, ['pad.txt', 'x'.repeat(++n)]], { store: true }), u = await call('/api/mods/upload', { me: 1, body: { ...FORM, title: 'Hill Road ' + n, file: fileOf(b, name) } });
    if (u.status !== 200) return u;
    for (let i = 1; i <= u.data.parts; i++) await call(`/api/mods/upload/${u.data.id}/${i}`, { me: 1, method: 'PUT', raw: b.subarray((i - 1) * 1000, i * 1000) });
    return call(`/api/mods/upload/${u.data.id}/done`, { me: 1, body: {} });
  };
  const pak = ['Mod/HillRoad_P.pak', 'p'], fine = await send([pak, ['Mod/', ''], ['Mod/HillRoad_P.ucas', 'c'], ['Mod/HillRoad_P.utoc', 't'], ['README', 'hi'], ['shots/One.JPG', 'j'], ['__MACOSX/._HillRoad_P.pak', 'm'], ['.DS_Store', 'd']]);
  assert.equal(fine.data.done, true, JSON.stringify(fine.data));
  const kept = MODS.objects.size;
  for (const bad of ['Install.exe', 'Mod/plugin.DLL', 'run.bat', 'Read me.lnk', 'page.html', 'more.zip', 'manual.pdf', 'HillRoad.pak.exe', 'noending', 'desktop.ini', 'a.exe:b.txt', '../up.txt', 'C:/x.txt', 'x.txt. ', 'gpj\u202etxt.txt']) {
    const x = await send([pak, [bad, 'MZ']]);
    assert.deepEqual([x.status, / can't be in it: only mod files, pictures and plain text/.test(x.data.error)], [422, true], bad + ': ' + JSON.stringify(x.data));
  }
  assert.match((await send([pak, ['Mod/plugin.dll', 'MZ']])).data.error, /^Mod\/plugin\.dll can't/, 'which one is said');
  assert.match((await send([['readme.txt', 'hi']])).data.error, /nothing for the game/);
  // a stage bundle has formats of its own, but no programs
  assert.equal((await send([['stage/stage.json', '{}'], ['stage/tex/a.dds', 'd'], ['stage/mesh.glb', 'g']], { name: 'Hill.tcacr' })).data.done, true);
  assert.equal((await send([['stage/stage.json', '{}'], ['stage/a.ps1', 'x']], { name: 'Hill.tcacr' })).status, 422);
  assert.match((await send([['a.dds', 'd']], { name: 'Hill.tcacr' })).data.error, /nothing for the game/);
  // a list that isn't all there is, a program in front of the zip, a password, no zip at all
  const good = zip([pak, ['x.txt', 'x'.repeat(900)]], { store: true }), end = good.length - 22, less = Buffer.from(good), lock = Buffer.from(good), cd = good.readUInt32LE(end + 16);
  less.writeUInt16LE(1, end + 10); lock.writeUInt16LE(1, cd + 8);
  for (const [raw, says] of [[less, /can't look inside/], [Buffer.concat([Buffer.from('MZ'), good]), /can't look inside/], [Buffer.concat([good, Buffer.from('more')]), /can't look inside/], [lock, /has a password/], [Buffer.alloc(1300, 1), /can't look inside/]]) {
    const x = await send([], { raw });
    assert.deepEqual([x.status, says.test(x.data.error)], [422, true], JSON.stringify(x.data));
  }
  // not kept: neither the file nor its row; and one that can't be looked into isn't even begun
  assert.deepEqual([MODS.objects.size, MODS.ups.size, db.prepare('SELECT COUNT(*) AS n FROM mod_uploads').get().n], [kept + 1, 0, kept + 1]);
  for (const name of ['Hill.7z', 'Hill.rar']) assert.equal((await send([pak], { name })).status, 415, name);
});

test('the page goes by the same rules, before anything goes up', async () => {
  const page = new Function(oddJs() + ';return oddOne')(), names = ['a.pak', 'A/B.TXT', 'LICENSE', 'x.exe', 'dir/', 'a/x.dds', 'x.txt ', 'q.pdf', 'stage/m.glb', 'Thumbs.db', 'x.pak.scr', 'a:b.txt'];
  for (const n of names) for (const bundle of [false, true]) assert.equal(page([n], bundle), oddOne([n], bundle), n);
  assert.deepEqual(names.filter((n) => oddOne([n], false)), ['x.exe', 'a/x.dds', 'x.txt ', 'q.pdf', 'stage/m.glb', 'x.pak.scr', 'a:b.txt']);
  const html = modSendPage({ MODS: {} });
  assert.ok(html.includes('function oddOne('));
  for (const [, js] of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) assert.doesNotThrow(() => new Function(js));
});
