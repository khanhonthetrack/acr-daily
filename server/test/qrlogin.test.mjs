// Signing in the PC with a phone (src/qrlogin.js): the app shows a QR of a signed code (writes nothing), the phone says
// yes on /q/<code> (signed in, from this site's own page), the app picks up a session of its own with the secret only
// it knows, once.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import worker from '../src/index.js';
import { makeCode, QR, readCode } from '../src/qrlogin.js';
import { fakeD1, sid } from './faked1.mjs';

const ENV = { ADMIN_KEY: 'k'.repeat(32) };
const SITE = 'https://acrdaily.com';
const sha = (s) => createHash('sha256').update(s).digest('hex');
const D = 'd'.repeat(64), H = sha(D);                       // the PC's secret, and what its QR carries

function setup() {
  const t = fakeD1(ENV);
  const phone = 'f'.repeat(64);                             // the phone's own session (the website's cookie)
  t.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(1), 'Ann');
  t.db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(sha(phone), sid(1));
  const call = (method, path, body, headers = {}) => worker.fetch(new Request(SITE + path, {
    method, headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...headers },
    body: body ? JSON.stringify(body) : undefined }), t.env, { waitUntil() {} });
  const asPhone = { Cookie: `acr_session=${phone}`, Origin: SITE };
  return { ...t, call, asPhone };
}

test('a code: what it carries, signed, for five minutes, and small enough for the app\'s QR maker', async () => {
  const c = await makeCode(ENV, H, 'PL', 1000);
  assert.match(c, /^[\w-]{64}$/);
  assert.ok(Buffer.byteLength(`${SITE}/q/${c}`) <= 106, 'qrcode_min.py takes 106 bytes at most');
  const r = await readCode(ENV, c, 2000);
  assert.equal(r.h, H);
  assert.equal(r.country, 'PL');
  assert.match(r.check, /^\d{4}$/);
  assert.equal(r.expires, 1000 + QR.ttlS * 1000);
  assert.equal(await readCode(ENV, c, r.expires), null, 'out of time');
  assert.equal(await readCode({ ADMIN_KEY: 'x'.repeat(32) }, c, 2000), null, 'not signed with our key');
  const b = Buffer.from(c, 'base64url');
  b[0] ^= 1;                                                // another h, its old signature
  assert.equal(await readCode(ENV, b.toString('base64url'), 2000), null);
  for (const bad of ['', 'garbage', c.slice(1), c + 'A']) assert.equal(await readCode(ENV, bad, 2000), null, bad);
  assert.equal((await readCode(ENV, await makeCode(ENV, H, 'nope', 1000), 2000)).country, 'XX');
});

test('starting writes nothing, however often', async () => {
  const { call, db } = setup();
  for (let k = 0; k < 10; k++) {
    const r = await (await call('POST', '/auth/qr/start', { h: H })).json();
    assert.equal(r.url, `${SITE}/q/${r.code}`);
    assert.match(r.check, /^\d{4}$/);
    assert.equal(r.expiresIn, QR.ttlS);
    assert.ok(r.poll >= 1);
  }
  assert.equal((await call('POST', '/auth/qr/start', { h: 'nope' })).status, 400);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM qr_logins').get().n, 0);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM sessions').get().n, 1);
});

test('the phone says yes: the PC gets a session of its own, once; the driver is told', async () => {
  const { call, asPhone, db } = setup();
  const { code, check } = await (await call('POST', '/auth/qr/start', { h: H })).json();
  assert.deepEqual(await (await call('POST', '/auth/qr/poll', { d: D })).json(), { waiting: true });

  let page = await (await call('GET', `/q/${code}`)).text();          // signed out on the phone: Steam first, back here
  assert.ok(page.includes(`/login?next=${encodeURIComponent('/q/' + code)}`));
  assert.ok(!page.includes(`<b>${check}</b>`)); // (its own place: four digits alone are in a page by chance)
  page = await (await call('GET', `/q/${code}`, null, asPhone)).text();
  assert.ok(page.includes(`<b>${check}</b>`) && page.includes('Ann'), 'the check code and who signs in');

  const yes = await call('POST', '/auth/qr/approve', { code }, asPhone);
  assert.deepEqual(await yes.json(), { ok: true, name: 'Ann' });
  assert.equal((await call('POST', '/auth/qr/approve', { code }, asPhone)).status, 409, 'a code is approved once');

  assert.deepEqual(await (await call('POST', '/auth/qr/poll', { d: 'e'.repeat(64) })).json(), { waiting: true }, 'not the secret');
  const got = await (await call('POST', '/auth/qr/poll', { d: D })).json();
  assert.equal(got.steamId, sid(1));
  assert.equal(got.name, 'Ann');
  assert.match(got.token, /^[0-9a-f]{64}$/);
  assert.notEqual(got.token, 'f'.repeat(64), 'never the phone\'s own session');
  assert.equal(db.prepare('SELECT steam_id FROM sessions WHERE token_hash = ?').get(sha(got.token)).steam_id, sid(1));
  assert.deepEqual(await (await call('POST', '/auth/qr/poll', { d: D })).json(), { waiting: true }, 'handed over once');
  assert.equal(db.prepare('SELECT token FROM qr_logins').get().token, null, 'not kept once picked up');

  const note = db.prepare("SELECT to_id, body FROM messages WHERE kind = 'account'").get();
  assert.equal(note.to_id, sid(1));
  assert.match(note.body, /signed in to your account with a QR code/);
});

test('no yes without a signed-in driver, from this site\'s own page, unbanned, on a good code', async () => {
  const { call, asPhone, db } = setup();
  const { code } = await (await call('POST', '/auth/qr/start', { h: H })).json();
  assert.equal((await call('POST', '/auth/qr/approve', { code })).status, 401);
  assert.equal((await call('POST', '/auth/qr/approve', { code }, { ...asPhone, Origin: 'https://evil.example' })).status, 403);
  assert.equal((await call('POST', '/auth/qr/approve', { code: code.slice(0, 63) + (code[63] === 'A' ? 'B' : 'A') }, asPhone)).status, 410);
  db.prepare('UPDATE players SET banned = 1').run();
  assert.equal((await call('POST', '/auth/qr/approve', { code }, asPhone)).status, 403);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM qr_logins').get().n, 0);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM sessions').get().n, 1);
  const old = await (await call('GET', '/q/' + 'A'.repeat(64))).text();
  assert.match(old, /This code has expired/);
});
