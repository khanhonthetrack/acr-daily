// Twitch subs and alerts (src/twitchsubs.js): only signed EventSub deliveries kept, a delivery sent twice kept once, subs
// in and out of the list, a linked driver's badge, looks and achievement, the link and the channel's connect.
// node --test test/twitchsubs.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import { fakeD1 } from './faked1.mjs';
import { alertName, eventSubHook, eventSubs, linkStart, connectStart, readTwitchTicket, recentAlerts, twitchCallback,
  twitchOfDriver, unlink } from '../src/twitchsubs.js';
import { lookOf, lookOfRow, LOOK_COLS, lookJoin, SUB_MARK } from '../src/shop.js';

const SECRET = 'eventsub-secret-123';
const NOW = 1795000000000;
const VARS = { TWITCH_EVENTSUB_SECRET: SECRET, TWITCH_CHANNEL: 'acrdaily', TWITCH_CLIENT_ID: 'cid', TWITCH_CLIENT_SECRET: 'csecret',
  ADMIN_KEY: 'k'.repeat(32) };
const SID = '76561190000000001', SID2 = '76561190000000002';

let n = 0;
function delivery(type, event, { id = `m${++n}`, at = NOW, secret = SECRET, kind = 'notification', body } = {}) {
  const ts = new Date(at).toISOString();
  const raw = body ?? JSON.stringify({ subscription: { type, version: '1' }, event });
  const sig = 'sha256=' + createHmac('sha256', secret).update(id + ts + raw).digest('hex');
  return new Request('https://acrdaily.com/api/twitch/eventsub', { method: 'POST', body: raw, headers: {
    'Twitch-Eventsub-Message-Id': id, 'Twitch-Eventsub-Message-Timestamp': ts, 'Twitch-Eventsub-Message-Signature': sig,
    'Twitch-Eventsub-Message-Type': kind } });
}
const hook = (env, req, now = NOW) => eventSubHook(req, env, { now });
const sub = (uid, extra = {}) => ({ user_id: uid, user_login: `u${uid}`, user_name: `User${uid}`, tier: '1000', is_gift: false, ...extra });
function seed(db) {
  for (const s of [SID, SID2]) db.prepare("INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)").run(s, `Driver ${s.slice(-1)}`);
}

test('only signed, fresh deliveries; the challenge answered', async () => {
  const { env, db } = fakeD1(VARS);
  assert.equal((await hook(env, delivery('channel.follow', sub('1'), { secret: 'other' }))).status, 403);
  assert.equal((await hook(env, delivery('channel.follow', sub('1'), { at: NOW - 11 * 60000 }))).status, 403);   // a replay
  assert.equal(db.prepare('SELECT COUNT(*) n FROM twitch_alerts').get().n, 0);
  const v = await hook(env, delivery('channel.follow', null, { kind: 'webhook_callback_verification', body: JSON.stringify({ challenge: 'abc123' }) }));
  assert.equal(v.status, 200);
  assert.equal(await v.text(), 'abc123');
  const { env: none } = fakeD1({ ...VARS, TWITCH_EVENTSUB_SECRET: '' });
  assert.equal((await hook(none, delivery('channel.follow', sub('1')))).status, 503);
});

test('subs in and out, alerts once, gifted subs alerted by the gift only', async () => {
  const { env, db } = fakeD1(VARS);
  const d = delivery('channel.subscribe', sub('10', { tier: '2000' }), { id: 'same' });
  assert.equal((await hook(env, d)).status, 204);
  assert.equal((await hook(env, delivery('channel.subscribe', sub('10', { tier: '2000' }), { id: 'same' }))).status, 204);   // sent twice
  await hook(env, delivery('channel.subscribe', sub('11', { is_gift: true })));
  await hook(env, delivery('channel.subscription.gift', { user_id: '12', user_name: 'Giver', total: 5, tier: '1000', is_anonymous: false }));
  await hook(env, delivery('channel.subscription.gift', { user_id: null, user_name: null, total: 1, tier: '1000', is_anonymous: true }));
  await hook(env, delivery('channel.cheer', { user_name: 'Cheery', bits: 500, is_anonymous: false }));
  await hook(env, delivery('channel.raid', { from_broadcaster_user_name: 'OtherStreamer', viewers: 42 }));
  await hook(env, delivery('channel.subscription.message', { ...sub('13'), cumulative_months: 7 }));
  assert.deepEqual(db.prepare('SELECT twitch_id, tier, gift FROM twitch_subs ORDER BY twitch_id').all().map((r) => ({ ...r })),
    [{ twitch_id: '10', tier: 2, gift: 0 }, { twitch_id: '11', tier: 1, gift: 1 }, { twitch_id: '13', tier: 1, gift: 0 }]);
  const al = (await recentAlerts(env, 0, NOW + 1)).alerts.map((a) => [a.kind, a.name, a.amount, a.tier]);
  assert.deepEqual(al, [['sub', 'User10', null, 2], ['gift', 'Giver', 5, 1], ['gift', 'Anonymous', 1, 1], ['cheer', 'Cheery', 500, null],
    ['raid', 'OtherStreamer', 42, null], ['resub', 'User13', 7, 1]]);
  await hook(env, delivery('channel.subscription.end', sub('10')));
  assert.equal(db.prepare("SELECT COUNT(*) n FROM twitch_subs WHERE twitch_id = '10'").get().n, 0);
  // a day later: gone from the overlay's answer
  assert.equal((await recentAlerts(env, 0, NOW + 2 * 86400000)).alerts.length, 0);
});

test('names: no markup, bad words as Someone', () => {
  assert.equal(alertName('<b>Bob</b>'), 'bBob/b');
  assert.equal(alertName(''), 'Someone');
  assert.equal(alertName('Anyone', true), 'Anonymous');
});

test('looks: the mark for a subscriber, Twitch looks only while subscribed', () => {
  assert.equal(lookOf({ color: 'color:twitch', frame: 'frame:twitch' }), null);
  const l = lookOf({ color: 'color:twitch', badge: 'badge:fire', frame: 'frame:twitch', sub: 1 });
  assert.equal(l.badge, `${SUB_MARK} 🔥`);
  assert.equal(l.sub, 1);
  assert.deepEqual(l.grad, ['#BF94FF', '#9146FF']);
  assert.equal(l.frame.color, '#9146FF');
  assert.equal(lookOf({ sub: 3 }).badge, SUB_MARK);
});

/** A stand-in for Twitch: users by token, subscriber pages, EventSub. */
function fakeTwitch({ user = { id: '900', login: 'speedy', display_name: 'Speedy' }, subs = [], have = [] } = {}) {
  const calls = [];
  const fetcher = async (u, init = {}) => {
    calls.push([init.method || 'GET', String(u)]);
    const url = new URL(u);
    const ok = (j) => new Response(JSON.stringify(j), { status: 200 });
    if (url.pathname === '/oauth2/token') {
      const p = new URLSearchParams(init.body);
      return ok({ access_token: p.get('grant_type') === 'client_credentials' ? 'app-token' : 'user-token', expires_in: 3600 });
    }
    if (url.pathname === '/oauth2/revoke') return new Response(null, { status: 200 });
    if (url.pathname === '/helix/users') return ok({ data: [user] });
    if (url.pathname === '/helix/subscriptions') {
      const page = url.searchParams.get('after') ? 1 : 0;
      return ok({ data: subs.slice(page * 2, page * 2 + 2), pagination: page === 0 && subs.length > 2 ? { cursor: 'next' } : {} });
    }
    if (url.pathname === '/helix/eventsub/subscriptions') {
      if ((init.method || 'GET') === 'GET') return ok({ data: have.map((type) => ({ type, status: 'enabled', transport: { callback: 'https://acrdaily.com/api/twitch/eventsub' } })) });
      return new Response('{}', { status: 202 });
    }
    return new Response('{}', { status: 404 });
  };
  return { fetcher, calls };
}
async function callback(env, me, start, fetcher, extra = '') {
  const state = new URL(start.url).searchParams.get('state');
  return twitchCallback(env, new URL(`https://acrdaily.com/auth/twitch/callback?code=c&state=${encodeURIComponent(state)}${extra}`),
    me, { fetcher, now: NOW });
}

test('a driver links Twitch: badge everywhere, achievement kept, one driver per account, unlink', async () => {
  const { env, db } = fakeD1(VARS);
  seed(db);
  db.prepare("INSERT INTO twitch_subs (twitch_id, login, tier, gift, updated) VALUES ('900', 'speedy', 1, 0, 0)").run();
  assert.equal((await linkStart(env, 'https://acrdaily.com', null)).login, '/login?next=%2Fauth%2Ftwitch%2Flink');
  const start = await linkStart(env, 'https://acrdaily.com', { steam_id: SID }, NOW);
  assert.match(start.url, /^https:\/\/id\.twitch\.tv\/oauth2\/authorize\?.*scope=&/);   // nothing asked but who they are
  const { fetcher, calls } = fakeTwitch();
  // signed in as someone else on the way back: nothing linked
  assert.match((await callback(env, { steam_id: SID2 }, start, fetcher)).title, /someone else/);
  const r = await callback(env, { steam_id: SID }, start, fetcher);
  assert.equal(r.redirect, `/d/${SID}?twitch=linked`);
  assert.ok(calls.some(([m, u]) => u.endsWith('/oauth2/revoke')), 'the token thrown away');
  assert.deepEqual(await twitchOfDriver(env, SID), { login: 'speedy', name: 'Speedy', url: 'https://www.twitch.tv/speedy', sub: 1 });
  assert.equal(db.prepare("SELECT COUNT(*) n FROM achievements WHERE steam_id = ? AND id = 'twitch-supporter'").get(SID).n, 1);
  const row = await env.DB.prepare(`SELECT p.steam_id, ${LOOK_COLS} FROM players p ${lookJoin('p.steam_id')} WHERE p.steam_id = ?`).bind(SID).first();
  assert.equal(lookOfRow(row).badge, SUB_MARK);
  // the same Twitch account for another driver: refused
  const s2 = await linkStart(env, 'https://acrdaily.com', { steam_id: SID2 }, NOW);
  assert.equal((await callback(env, { steam_id: SID2 }, s2, fakeTwitch().fetcher)).redirect, `/d/${SID2}?twitch=taken`);
  // the sub ends: the badge goes, the achievement stays
  await hook(env, delivery('channel.subscription.end', { user_id: '900' }));
  const row2 = await env.DB.prepare(`SELECT p.steam_id, ${LOOK_COLS} FROM players p ${lookJoin('p.steam_id')} WHERE p.steam_id = ?`).bind(SID).first();
  assert.equal(lookOfRow(row2), null);
  await unlink(env, { steam_id: SID });
  assert.equal(await twitchOfDriver(env, SID), null);
  assert.equal(db.prepare("SELECT COUNT(*) n FROM achievements WHERE steam_id = ? AND id = 'twitch-supporter'").get(SID).n, 1);
});

test('a ticket is single-purpose and expires', async () => {
  const { env } = fakeD1(VARS);
  const start = await linkStart(env, 'https://acrdaily.com', { steam_id: SID }, NOW);
  const state = new URL(start.url).searchParams.get('state');
  assert.equal((await readTwitchTicket(env, state, NOW)).s, SID);
  assert.equal(await readTwitchTicket(env, state, NOW + 11 * 60000), null);
  assert.equal(await readTwitchTicket(env, state.replace(/.$/, (c) => (c === 'a' ? 'b' : 'a')), NOW), null);
  assert.equal(await readTwitchTicket({ ...env, ADMIN_KEY: 'x'.repeat(32) }, state, NOW), null);
});

test('the channel connects: subscribers read afresh, EventSub set up, the wrong account refused', async () => {
  const { env, db } = fakeD1(VARS);
  seed(db);
  db.prepare("INSERT INTO twitch_subs (twitch_id, login, tier, gift, updated) VALUES ('old', 'gone', 1, 0, 0)").run();
  db.prepare("INSERT INTO twitch_links (steam_id, twitch_id, login, name, linked) VALUES (?, 's2', 'b', 'B', 0)").run(SID);
  const start = await connectStart(env, 'https://acrdaily.com', NOW);
  assert.match(start.url, /scope=channel%3Aread%3Asubscriptions\+bits%3Aread\+moderator%3Aread%3Afollowers/);
  const wrong = await callback(env, null, start, fakeTwitch().fetcher);
  assert.equal(wrong.title, 'Not the channel');
  const subs = [{ user_id: 's1', user_login: 'a', tier: '1000', is_gift: false }, { user_id: 's2', user_login: 'b', tier: '3000', is_gift: true },
    { user_id: 's3', user_login: 'c', tier: '2000', is_gift: false }];
  const { fetcher, calls } = fakeTwitch({ user: { id: '1', login: 'acrdaily', display_name: 'ACRDaily' }, subs, have: ['channel.cheer'] });
  const r = await callback(env, null, await connectStart(env, 'https://acrdaily.com', NOW), fetcher);
  assert.equal(r.redirect, '/admin?twitch=connected&subs=3');
  assert.deepEqual(db.prepare('SELECT twitch_id, tier, gift FROM twitch_subs ORDER BY twitch_id').all().map((x) => ({ ...x })),
    [{ twitch_id: 's1', tier: 1, gift: 0 }, { twitch_id: 's2', tier: 3, gift: 1 }, { twitch_id: 's3', tier: 2, gift: 0 }]);
  const made = calls.filter(([m, u]) => m === 'POST' && u.endsWith('/helix/eventsub/subscriptions')).length;
  assert.equal(made, eventSubs('1').length - 1);                         // (the one already there not made again)
  assert.equal(db.prepare("SELECT COUNT(*) n FROM achievements WHERE steam_id = ? AND id = 'twitch-supporter'").get(SID).n, 1);
  const { env: noSecret } = fakeD1({ ...VARS, TWITCH_EVENTSUB_SECRET: '' });
  assert.match((await connectStart(noSecret, 'https://acrdaily.com', NOW)).error, /TWITCH_EVENTSUB_SECRET/);
});
