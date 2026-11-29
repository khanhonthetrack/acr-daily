// SETUPS (src/setups.js): a setup shared from the game, listed for its car and stage (and the stage's surface), reached
// by its code when private, the file to send, votes (not your own, once each), edits and deletes by the author only.
import test from 'node:test';
import assert from 'node:assert/strict';
import { cleanSetup, setupsApi, SETUPS } from '../src/setups.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 10, 29, 12, 0);
const [ANN, BEN] = [sid(1), sid(2)];
const json = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } });
const err = (msg, status = 400) => json({ error: msg }, status);
const DATA = { id: 'Custom', by: { 'Suspension.Front.Spring': '62000', 'Differential.Rear.Preload': '120', 'Brakes.Bias': '0.58' } };

async function env() {
  const e = fakeD1().env;
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben']]) {
    await e.DB.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, ?)').bind(s, n, NOW).run();
  }
  return e;
}
const who = (s) => ({ steam_id: s });
async function call(e, me, method, path, body, admin = false) {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method, ...(body ? { body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } } : {}) });
  const res = await setupsApi(req, e, url.pathname, url, me, NOW, { json, err, admin });
  const text = await res.text();
  let out;
  try { out = JSON.parse(text); } catch { out = text; }
  return { status: res.status, body: out, headers: res.headers };
}
const share = (e, me, extra = {}) => call(e, me, 'POST', '/api/setups', { car: 'HyundaiI20NRally2', track: 'GreeceS4LoutrakiFullForward',
  surface: 'Gravel', title: 'Loutraki safe', notes: 'Soft rear.\nStable on the jumps.', data: DATA, public: true, ...extra });

test('a setup from the game: what is kept of it', () => {
  assert.deepEqual(cleanSetup(DATA), DATA);
  assert.deepEqual(cleanSetup({ by: { a: 5 } }), { by: { a: '5' } });
  for (const bad of [null, {}, { by: [] }, { by: {} }, { by: { a: {} } }, { by: { '': '1' } }]) assert.equal(cleanSetup(bad), null);
  const many = { by: Object.fromEntries(Array.from({ length: SETUPS.maxSettings + 1 }, (_x, i) => ['p' + i, '1'])) };
  assert.equal(cleanSetup(many), null);
});

test('shared, listed for its car and stage, the any-stage ones of its surface too; private ones by code only', async () => {
  const e = await env();
  assert.equal((await share(e, null)).status, 401);
  const a = await share(e, who(ANN));
  assert.equal(a.status, 200);
  assert.match(a.body.code, /^[a-z0-9]{10}$/);
  await share(e, who(ANN), { track: null, title: 'Any gravel', surface: 'Gravel' });
  await share(e, who(ANN), { track: null, title: 'Any tarmac', surface: 'Tarmac' });
  const priv = await share(e, who(BEN), { title: 'Mine only', public: false });
  await share(e, who(BEN), { car: 'Peugeot208Rally4', title: 'Other car' });
  const list = await call(e, null, 'GET', '/api/setups?car=HyundaiI20NRally2&track=GreeceS4LoutrakiFullForward&surface=Gravel');
  assert.deepEqual(list.body.setups.map((s) => s.title).sort(), ['Any gravel', 'Loutraki safe']);
  assert.equal(list.body.setups[0].data, undefined, 'the list leaves the settings out');
  assert.equal(list.body.setups.find((s) => s.title === 'Loutraki safe').author.name, 'Ann');
  const one = await call(e, null, 'GET', '/api/setups/' + priv.body.code);
  assert.equal(one.body.setup.title, 'Mine only');
  assert.deepEqual(one.body.setup.data, DATA);
  const mine = await call(e, who(BEN), 'GET', '/api/setups?mine=1');
  assert.deepEqual(mine.body.setups.map((s) => s.title).sort(), ['Mine only', 'Other car']);
  assert.equal((await call(e, null, 'GET', '/api/setups?mine=1')).status, 401);
  assert.equal((await call(e, null, 'GET', '/api/setups?car=../x')).status, 400);
});

test('the file: what it is for and the settings, a download counted', async () => {
  const e = await env();
  const { body: { code } } = await share(e, who(ANN));
  const f = await call(e, null, 'GET', `/api/setups/${code}/file`);
  assert.match(f.headers.get('Content-Disposition'), new RegExp(`Loutraki-safe-${code}\\.acrsetup`));
  assert.equal(f.body.format, 'acrsetup');
  assert.deepEqual([f.body.car, f.body.track, f.body.author], ['HyundaiI20NRally2', 'GreeceS4LoutrakiFullForward', 'Ann']);
  assert.deepEqual(f.body.setup, DATA);
  assert.equal((await call(e, null, 'GET', '/api/setups/' + code)).body.setup.downloads, 1);
});

test('votes: once each, not your own, taken back; the list by votes', async () => {
  const e = await env();
  const { body: { code } } = await share(e, who(ANN));
  const { body: { code: two } } = await share(e, who(ANN), { title: 'Second' });
  assert.equal((await call(e, who(ANN), 'POST', `/api/setups/${code}/vote`, {})).status, 409);
  assert.equal((await call(e, who(BEN), 'POST', `/api/setups/${two}/vote`, {})).body.votes, 1);
  assert.equal((await call(e, who(BEN), 'POST', `/api/setups/${two}/vote`, {})).body.votes, 1, 'once');
  const list = await call(e, who(BEN), 'GET', '/api/setups?car=HyundaiI20NRally2');
  assert.deepEqual(list.body.setups.map((s) => [s.title, s.votes, !!s.voted]), [['Second', 1, true], ['Loutraki safe', 0, false]]);
  assert.equal((await call(e, who(BEN), 'POST', `/api/setups/${two}/vote`, { up: false })).body.votes, 0);
});

test('edits and deletes: the author only (the admin may delete); names kept clean; a day\'s limit', async () => {
  const e = await env();
  const { body: { code } } = await share(e, who(ANN));
  assert.equal((await call(e, who(BEN), 'POST', `/api/setups/${code}/edit`, { title: 'Hijack' })).status, 403);
  assert.equal((await call(e, who(ANN), 'POST', `/api/setups/${code}/edit`, { title: 'Loutraki v2', public: false })).status, 200);
  const got = (await call(e, null, 'GET', '/api/setups/' + code)).body.setup;
  assert.deepEqual([got.title, got.public], ['Loutraki v2', false]);
  assert.equal((await call(e, who(BEN), 'POST', `/api/setups/${code}/delete`)).status, 403);
  assert.equal((await call(e, who(BEN), 'POST', `/api/setups/${code}/delete`, null, true)).status, 200);
  assert.equal((await call(e, null, 'GET', '/api/setups/' + code)).status, 404);
  const { body: { code: c2 } } = await share(e, who(ANN), { title: 'Admin target' });
  assert.equal((await call(e, null, 'POST', `/api/setups/${c2}/delete`, null, true)).status, 200, 'the admin key alone');
  const { body: { code: c3 } } = await share(e, who(ANN), { title: 'Banned voter' });
  const banned = { steam_id: BEN, banned: 1 };
  assert.equal((await call(e, banned, 'POST', `/api/setups/${c3}/vote`, {})).status, 403);
  assert.equal((await call(e, { steam_id: ANN, banned: 1 }, 'POST', `/api/setups/${c3}/edit`, { title: 'New' })).status, 403);
  assert.equal((await share(e, who(ANN), { title: 'x' })).status, 400);
  assert.equal((await share(e, who(ANN), { data: { by: {} } })).status, 400);
  assert.equal((await share(e, who(ANN), { title: 'fuck this setup' })).status, 422);
  for (let i = 0; i < SETUPS.perDay; i++) await share(e, who(BEN), { title: 'Setup ' + i });
  assert.equal((await share(e, who(BEN))).status, 429);
});
