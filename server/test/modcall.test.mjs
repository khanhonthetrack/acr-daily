// Submitting a mod, as to a conference (src/modcallpage.js, 31 Dec 2026): the weekly rounds, the template of the zip and what the form reads of it, its
// maker's list, the "Checked" mark and what takes it away (issue #242).
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import worker from '../src/index.js';
import { ANSWERS, modsChanged } from '../src/mods.js';
import { clearMods } from '../src/modset.js';
import { modFileJs } from '../src/modfile.js';
import { roundOf, rounds } from '../src/modrounds.js';
import { templateFiles, templateResponse, zipOf } from '../src/modtemplate.js';
import { oddOne } from '../src/zipcheck.js';
import { fakeD1, sid } from './faked1.mjs';

const at = (s) => Date.parse(s), iso = (ms) => new Date(ms).toISOString().slice(0, 16);
const F = new Function(modFileJs() + ';return {zipList,lookInside,sheetIn,sheetOf}')();
const SHA = (s) => createHash('sha256').update(s).digest('hex');
const SHOT = 'data:image/jpeg;base64,' + Buffer.from([0xff, 0xd8, 0xff, 0xe0, 0, 16, 74, 70, 73, 70, 0, 1]).toString('base64');
const ID = 'HillRoadFullForward', FILE = { name: 'Hill.zip', size: 25e7, sha256: SHA('one') };
const TRACK = { kind: 'track', title: 'Hill Road', author: 'Ann', version: '1.0', location: 'Scotland', surface: 'Gravel', link: 'https://github.com/a/b/releases/download/v1/Hill.zip',
  file: FILE, rights: true, shot: SHOT, stages: [{ stageId: ID, name: 'Hill Road' }] };

test('a round closes each Monday at 23:59 in Poland, summer and winter, its answers are out by Wednesday; none before 4 January 2027', () => {
  const r = (s, env) => { const x = roundOf(at(s), env); return [iso(x.closes), iso(x.answer)]; };
  assert.deepEqual(r('2026-12-31T16:00Z'), ['2027-01-04T22:59', '2027-01-06T22:59'], 'before the first: in the first');
  assert.deepEqual(r('2027-01-04T22:58:30Z'), ['2027-01-04T22:59', '2027-01-06T22:59'], 'the last minute counts');
  assert.deepEqual(r('2027-01-04T22:59Z'), ['2027-01-11T22:59', '2027-01-13T22:59'], 'then: the next');
  assert.deepEqual(r('2027-01-04T23:30Z'), ['2027-01-11T22:59', '2027-01-13T22:59'], 'Tuesday there already, Monday in UTC');
  assert.deepEqual(r('2027-07-08T10:00Z'), ['2027-07-12T21:59', '2027-07-14T21:59'], 'summer time');
  assert.deepEqual(rounds(at('2027-03-20T00:00Z'), 3).map((x) => iso(x.closes)), ['2027-03-22T22:59', '2027-03-29T21:59', '2027-04-05T21:59'], 'across the change of the clocks (28 March)');
  assert.deepEqual(r('2027-01-13T10:00Z', { MODS_ROUND_DAY: '3', MODS_ROUND_ANSWER: '1', MODS_ROUND_ZONE: 'UTC' }), ['2027-01-13T23:59', '2027-01-14T23:59'], 'other days by the settings');
  assert.deepEqual(r('2027-01-13T10:00Z', { MODS_ROUND_DAY: 'x', MODS_ROUND_ANSWER: '9', MODS_ROUND_ZONE: 'Nowhere/At_all' }), ['2027-01-18T22:59', '2027-01-20T22:59'], 'a slip in them: the usual ones');
});

test('the template: a zip that opens, holds nothing the site refuses, and says nothing by itself', async () => {
  for (const kind of ['stage', 'car']) {
    const r = templateResponse(`/mods/template/${kind}.zip`), bytes = new Uint8Array(await r.arrayBuffer()), file = new File([bytes], 'My.zip');
    const list = await F.zipList(file);
    assert.deepEqual(list.map((e) => e.name), templateFiles(kind).map((x) => x[0]));
    assert.equal(oddOne(list.map((e) => e.name), false), '');
    const got = await F.sheetIn(file);
    assert.equal(got.cover, null);
    assert.deepEqual([got.sheet.kind, got.sheet.title, got.sheet.author, got.sheet.location, got.sheet.surface, got.sheet.description, got.sheet.stages], [kind === 'car' ? 'car' : 'track', '', '', '', '', '', []],
      'what stands in < > is nobody\'s words');
    assert.equal((await F.lookInside(file)).game, false, 'the note in "files" is no mod');
  }
  assert.equal(templateResponse('/mods/template/plane.zip'), null);
});

test('a sheet filled in, and the picture beside it, fill in the form; a broken one is as good as none', async () => {
  const sheet = { kind: 'stage', name: 'Hill Road', version: 1.2, made_by: 'Ann', country_or_region: 'Scotland', surface: 'gravel', description: 'Fast.', stages: [{ id: ID, name: 'Hill Road' }, { id: '', name: '' }], page: 'http://x.y', game_build: '26756580' };
  const make = (s) => new File([zipOf([['Hill-1.2/mod.json', s], ['Hill-1.2/cover.jpg', 'picture'], ['Hill-1.2/deep/er/mod.json', '{"name":"another"}']])], 'Hill.zip');
  const got = await F.sheetIn(make('\ufeff' + JSON.stringify(sheet)));
  assert.deepEqual(got.sheet, { kind: 'track', title: 'Hill Road', version: '1.2', author: 'Ann', location: 'Scotland', surface: 'Gravel', description: 'Fast.', link: '', build: '26756580', stages: [{ stageId: ID, name: 'Hill Road' }] });
  assert.deepEqual([got.cover.type, await got.cover.text()], ['image/jpeg', 'picture']);
  const bad = await F.sheetIn(make('{"name": "Hill'));
  assert.equal(bad.sheet, null);
  assert.ok(bad.cover, 'the picture all the same');
  assert.equal(F.sheetOf('text'), null);
  assert.equal(F.sheetOf({ name: 'x'.repeat(61) }).title, '', 'too long for the form');
  assert.deepEqual(await F.sheetIn(new File(['7z'], 'a.7z')), { sheet: null, cover: null });
});

const ADMIN = 'k'.repeat(40);
function world() {
  clearMods();
  const { env, db } = fakeD1({ ADMIN_KEY: ADMIN, SITE_URL: 'https://acrdaily.com' }), token = (i) => String(i).repeat(64).slice(0, 64);
  for (let i = 1; i <= 5; i++) {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'Driver ' + i);
    db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(SHA(token(i)), sid(i));
  }
  const call = async (path, { me = 0, admin = false, body } = {}) => {
    const r = await worker.fetch(new Request('https://acrdaily.com' + path, { method: body === undefined ? 'GET' : 'POST',
      headers: { 'Content-Type': 'application/json', 'User-Agent': 'ACR-Daily/0.2.40 public', ...(me ? { Authorization: 'Bearer ' + token(me) } : {}), ...(admin ? { Authorization: 'Bearer ' + ADMIN } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body) }), env, { waitUntil() {} });
    return { status: r.status, data: /json/.test(r.headers.get('Content-Type') || '') ? await r.json() : await r.text() };
  };
  const site = async (id) => (await call('/api/mods')).data.mods.find((m) => m.id === id), app = async (id) => (await call('/api/community')).data.categories.flatMap((c) => c.items).find((x) => x.id === `mod-${id}`);
  return { env, db, call, site, app, inbox: (i) => db.prepare('SELECT body FROM messages WHERE to_id = ? ORDER BY id').all(sid(i)).map((x) => x.body) };
}
const road = Array.from({ length: 400 }, (_, k) => [k * 15, Math.sin(k / 30) * 200]);
const publish = (call, id) => call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'publish' } });

test('its maker\'s list: every line, for each new file; only what can be looked into, with its stage list', async () => {
  const { call } = world(), send = (o) => call('/api/mods', { me: 1, body: { ...TRACK, ...o } });
  for (const [o, words] of [[{ file: { ...FILE, name: 'Hill.rar' } }, /\.zip/], [{ file: { ...FILE, name: 'Hill.7z' } }, /\.zip/], [{ entry: 'none' }, /stage list/], [{ file: { ...FILE, size: 22 } }, /no game files/],
    [{ answers: [] }, /checklist/], [{ answers: ['driven', 'clear'] }, /checklist/]]) {
    const r = await send(o);
    assert.deepEqual([r.status, words.test(r.data.error)], [422, true], JSON.stringify(r.data));
  }
  const r = await send({ answers: [...ANSWERS.track, 'made up'] }), id = r.data.id;
  assert.equal(r.status, 200, JSON.stringify(r.data));
  assert.deepEqual(r.data.round, roundOf(Date.now()));
  const look = async () => (await call('/api/admin/mods', { admin: true })).data.mods.find((m) => m.id === id);
  assert.deepEqual((await look()).answers, ANSWERS.track);
  assert.ok((await look()).check.why.some((w) => /its maker ticked: driven, clear, notes, alone/.test(w.text)));
  assert.equal((await call('/api/mods/mine', { me: 1 })).data.mods[0].round.closes, r.data.round.closes);
  // new words, the same file: not asked again, and still known
  const words = await call(`/api/mods/${id}`, { me: 1, body: { ...TRACK, description: 'Fast.', shot: undefined } });
  assert.equal(words.status, 200, JSON.stringify(words.data));
  assert.deepEqual((await look()).answers, ANSWERS.track);
  // a page opened before there was a list sends none: taken, and the admin sees that nothing was said
  const old = await send({ title: 'Other Road', stages: [{ stageId: 'OtherRoadFullForward', name: 'Other Road' }], file: { ...FILE, sha256: SHA('old') } });
  assert.equal(old.status, 200);
  assert.equal((await call('/api/admin/mods', { admin: true })).data.mods.find((m) => m.id === old.data.id).answers, null);
});

test('"Checked": driven cleanly to the finish by somebody; two drivers with the same trouble take it away and its maker is told', async () => {
  const { call, site, app, inbox, env } = world(), id = (await call('/api/mods', { me: 1, body: TRACK })).data.id;
  assert.equal((await publish(call, id)).data.status, 'published');
  assert.deepEqual([(await site(id)).checked, (await app(id)).mod.checked], [false, false], 'new: nobody has driven it');
  const run = await call('/api/routes/contribute', { me: 2, body: { track: 'GB Hill Road', stageId: ID, points: road, clockMs: 260000 } });
  assert.deepEqual([run.status, run.data.added], [200, true], JSON.stringify(run.data));
  assert.deepEqual([(await site(id)).checked, (await app(id)).mod.checked], [true, true]);
  const flag = (me, reason, text) => call(`/api/mods/${id}/flag`, { me, body: { reason, text } });
  await flag(2, 'hit', 'The marshal at the stop.');
  assert.equal((await site(id)).checked, true, 'one driver alone');
  await flag(3, 'notes');
  await flag(3, 'hit');
  assert.equal((await site(id)).checked, true, 'two drivers, two different things; a driver says one thing');
  const before = inbox(1).length;
  await flag(4, 'hit');
  assert.deepEqual([(await site(id)).checked, (await app(id)).mod.checked], [false, false]);
  assert.deepEqual([inbox(1).length - before, /2 drivers say it has somebody or something in the way/.test(inbox(1).at(-1))], [1, true]);
  await flag(5, 'hit');
  assert.equal(inbox(1).length - before, 1, 'told once');
  // looked at by the admin: the reports go, the mark is back
  await call(`/api/admin/mods/${id}`, { admin: true, body: { action: 'clear' } });
  await modsChanged(env);
  assert.equal((await site(id)).checked, true);
});

test('the page says when the round closes, and leads to the form and the templates', async () => {
  const { call } = world(), page = (await call('/mods/submit')).data;
  for (const x of ['href="/mods/new"', '/mods/template/stage.zip', '/mods/template/car.zip', String(roundOf(Date.now()).closes)]) assert.ok(page.includes(x), x);
  assert.ok((await call('/mods')).data.includes('href="/mods/submit"'));
});

test("the mods' roads are kept, and right again after each change; a picture comes from the database once", async () => {
  const { call, site, env } = world(), id = (await call('/api/mods', { me: 1, body: TRACK })).data.id, asked = [], db = env.DB;
  env.DB = { ...db, prepare: (q) => { asked.push(q); return db.prepare(q); }, batch: (l) => db.batch(l) };
  const count = (word) => asked.filter((q) => q.includes(word)).length;
  await publish(call, id);
  const cards = async (n) => { for (let i = 0; i < n; i++) await site(id); };
  await cards(1); asked.length = 0; await cards(5);
  assert.equal(count('NOT EXISTS (SELECT 1 FROM mod_runs'), 0, 'worked out once, not for each visitor');
  assert.equal((await site(id)).stages[0].line, undefined);
  await call('/api/routes/contribute', { me: 2, body: { track: 'GB Hill Road', stageId: ID, points: road, clockMs: 260000 } });
  assert.ok((await site(id)).stages[0].line.length > 5, 'its road at once');
  const box = new Map(), shot = new URL((await site(id)).shot, 'https://acrdaily.com'), path = shot.pathname + shot.search;
  globalThis.caches = { default: { match: async (k) => box.get(k)?.clone(), put: async (k, r) => { box.set(k, r); } } };
  try {
    asked.length = 0;
    const get = () => worker.fetch(new Request('https://acrdaily.com' + path), env, { waitUntil() {} });
    const a = await get(), b = await get(), bytes = [Buffer.from(await a.arrayBuffer()), Buffer.from(await b.arrayBuffer())];
    assert.deepEqual([a.status, b.status, bytes[0].equals(bytes[1]), bytes[0].length > 5], [200, 200, true, true]);
    assert.equal(count('FROM mod_shots'), 1);
    assert.deepEqual([a, b].map((x) => [x.headers.get('Content-Type'), x.headers.get('Cache-Control')]), Array(2).fill(['image/jpeg', 'public, max-age=31536000, immutable']));
    assert.equal(box.get([...box.keys()][0]).headers.get('Cache-Control'), 'public, max-age=3600', 'one taken off is gone from there within the hour');
    assert.equal((await worker.fetch(new Request('https://acrdaily.com/api/mods/999/shot?v=x'), env, { waitUntil() {} })).status, 404);
    assert.equal(box.size, 1, 'what is not there is not kept');
  } finally { delete globalThis.caches; }
});
