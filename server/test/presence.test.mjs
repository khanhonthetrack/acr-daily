// LIVE NOW (src/presence.js): open apps say so every 2 minutes; the count is the ones heard from in the last 5.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from '../src/index.js';
import { presenceApi, presenceCleanup, forgetCount, WINDOW_MS } from '../src/presence.js';
import { fakeD1 } from './faked1.mjs';

const json = (data, status = 200) => new Response(JSON.stringify(data), { status });
const err = (msg, status = 400) => new Response(JSON.stringify({ error: msg }), { status });
const id = (i) => String(i).padStart(32, 'a');
const post = (body) => new Request('https://acrdaily.com/api/presence', { method: 'POST', body: JSON.stringify(body) });

test('each open app counted once; gone after 5 minutes; a bad id refused', async () => {
  forgetCount();
  const { env, db } = fakeD1();
  const call = async (req, now) => { const r = await presenceApi(req, env, now, { json, err }); return [r.status, await r.json()]; };
  const t = 1_800_000_000_000;
  assert.deepEqual(await call(post({ id: id(1) }), t), [200, { live: 1, every: 120 }]);
  forgetCount();
  await call(post({ id: id(2) }), t + 1000);
  forgetCount();
  assert.deepEqual((await call(post({ id: id(1) }), t + 2000))[1].live, 2);    // (the same app again: still 2)
  assert.equal(db.prepare('SELECT seen FROM app_presence WHERE id = ?').get(id(1)).seen, t);   // (not rewritten so soon)
  forgetCount();
  assert.deepEqual(await call(new Request('https://acrdaily.com/api/presence'), t + 3000), [200, { live: 2, every: 120 }]);
  forgetCount();
  await call(post({ id: id(2) }), t + WINDOW_MS);                               // app 1 went quiet: 1 left
  forgetCount();
  assert.equal((await call(new Request('https://acrdaily.com/api/presence'), t + WINDOW_MS + 1))[1].live, 1);
  assert.equal((await call(post({ id: 'nope' }), t))[0], 400);
  assert.equal((await call(post({ id: id(3).toUpperCase().replace(/A/g, 'G') }), t))[0], 400);
  await presenceCleanup(env, t + WINDOW_MS + 3600000 - 1).run();               // (an hour quiet: the row goes)
  assert.deepEqual(db.prepare('SELECT id FROM app_presence').all().map((r) => r.id), [id(2)]);
});

test('the count kept for 30 s (one read a busy minute), the caller always in it', async () => {
  forgetCount();
  const { env, count } = fakeD1();
  const t = 1_900_000_000_000;
  const live = async (i, now) => (await (await presenceApi(post({ id: id(i) }), env, now, { json, err })).json()).live;
  assert.equal(await live(1, t), 1);
  const q = count.queries;
  assert.equal(await live(2, t + 1000), 1);                                     // (kept: 1, not 2)
  assert.equal(count.queries, q + 1);                                           // (the write only)
  assert.equal(await live(3, t + 31000), 3);
});

test('through the Worker', async () => {
  forgetCount();
  const { env } = fakeD1();
  const r = await worker.fetch(post({ id: id(9) }), env, { waitUntil() {} });
  assert.equal(r.status, 200);
  assert.equal((await r.json()).live, 1);
});
