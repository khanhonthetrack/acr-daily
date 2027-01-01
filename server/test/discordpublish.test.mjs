// #live-timing's messages published for the servers that follow it (src/discordpublish.js; EXR's followed channel stayed empty, 1 Jan 2027).
import test from 'node:test';
import assert from 'node:assert/strict';
import { publishPosted } from '../src/discordpublish.js';
import { webhook } from '../src/discord.js';
import { faqApi } from '../src/discordfaq.js';

const MIN = 60000, KEYS = ['day:2027-01-01', 'board'];
/** Discord as the two callers see it. answer: (message id) -> [status, body] for a publish. */
function world(answer = () => [200, {}], kept = {}) {
  const calls = [], db = new Map(Object.entries(kept));
  const fetchFn = async (url, init) => {
    calls.push(`${init.method} ${url.replace('https://discord.com/api', '')}${init.headers.Authorization ? ' as the bot' : ''}`);
    const m = url.match(/messages\/(\d+)\/crosspost$/), [status, body] = m ? answer(m[1]) : [200, { id: '1', channel_id: '77' }];
    return new Response(JSON.stringify(body), { status });
  };
  const w = { calls, db, now: 1e12, hook: webhook('https://discord.com/api/webhooks/1/a', fetchFn), api: faqApi('t'.repeat(30), '123456789012345678', fetchFn) };
  w.run = async () => {
    calls.length = 0;
    return publishPosted({ hook: w.hook, api: w.api, keys: KEYS, now: w.now,
      store: { get: async (k) => db.get(k) || null, set: async (k, id, hash) => { db.set(k, { id, hash, updated: w.now }); } } });
  };
  return w;
}

test('each message is published once, by the bot, in the webhook\'s channel; a new one again', async () => {
  const w = world(undefined, { board: { id: '11' }, 'day:2027-01-01': { id: '10' } });
  assert.deepEqual(await w.run(), { 'day:2027-01-01': 'published', board: 'published' });
  assert.deepEqual(w.calls, ['GET /webhooks/1/a', 'POST /v10/channels/77/messages/10/crosspost as the bot', 'POST /v10/channels/77/messages/11/crosspost as the bot']);
  assert.deepEqual(await w.run(), {});
  assert.deepEqual(w.calls, [], 'the board edited every 5 minutes: nothing asked again');
  w.db.set('board', { id: '12' });                             // (the next day\'s, or moved down)
  assert.deepEqual(await w.run(), { board: 'published' });
});

test('one a moderator published by hand counts; a plain channel is left alone', async () => {
  const a = world(() => [400, { code: 40033, message: 'This message has already been crossposted.' }], { board: { id: '11' } });
  assert.deepEqual(await a.run(), { board: 'published' });
  const b = world(() => [400, { code: 50024, message: 'Cannot execute action on this channel type' }], { board: { id: '11' } });
  assert.deepEqual(await b.run(), { board: 'not an announcement channel' });
  b.now += 60 * MIN;
  assert.deepEqual(await b.run(), {});
});

test('not allowed: says what the bot needs, and asks again a quarter of an hour later, not every run', async () => {
  let may = false;
  const w = world(() => (may ? [200, {}] : [403, { code: 50013, message: 'Missing Permissions' }]), { board: { id: '11' } });
  assert.match((await w.run()).board, /^error: Discord answered 403 \(50013: Missing Permissions\); the bot needs Send Messages and Manage Messages there$/);
  w.now += 5 * MIN;
  assert.deepEqual(await w.run(), {});
  may = true; w.now += 10 * MIN;
  assert.deepEqual(await w.run(), { board: 'published' });
});

test('nothing posted, or Discord away: nothing breaks', async () => {
  assert.deepEqual(await world(undefined, { 'day:2027-01-01': { id: null } }).run(), {});
  const w = world(undefined, { board: { id: '11' } });
  w.hook = { about: async () => ({ ok: false, status: 0, data: null }) };
  assert.deepEqual(await w.run(), { board: "error: the webhook's channel: Discord answered 0" });
  assert.equal(w.db.has('pub:board'), false);
});
