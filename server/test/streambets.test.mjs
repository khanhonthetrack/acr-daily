// Stream bets (src/streambets.js): Twitch Predictions opened, locked and settled from the dailies, against a pretend
// Twitch and pretend dailies.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fakeD1, sid } from './faked1.mjs';
import { betsTick, betsView, betsControl, betsAdmin, betsKey, keyOk, whereBuckets, expectedPlace, fmtTime, nameFor, driverResult,
  TICK_MS, QUIET_MIN, wrsSessionAt, afterStage, stageOver } from '../src/streambets.js';
import { sealToken } from '../src/twitchsubs.js';
import { betsCardPage, betsControlPage } from '../src/streambetspage.js';

const DATE = '2026-12-15';
const T0 = Date.parse('2026-12-15T18:00:00Z');
const ENDS = Date.parse('2026-12-16T00:00:00Z');

/** A pretend world: today's dailies, who is on them, their boards; and a pretend Twitch that keeps its predictions. */
async function setup(chatOn = true) {
  const { env, db } = fakeD1({ TWITCH_CLIENT_ID: 'cid', TWITCH_CLIENT_SECRET: 'sec', TWITCH_CHANNEL: 'acrdaily', ADMIN_KEY: 'adm', BETS_CHAT: chatOn ? 'on' : undefined });
  db.prepare(`INSERT INTO twitch_channel (id, broadcaster_id, login, refresh, updated) VALUES (1, '999', 'acrdaily', ?, 0)`)
    .run(await sealToken(env, 'refresh-1'));
  const W = { live: [], boards: { 1: [], 2: [] } };
  const call = async (p) => {
    const u = new URL('https://x' + p);
    let body;
    if (u.pathname === '/api/challenges/today') body = { date: DATE, challenges: [{ slot: 1, stageName: 'A', endsAt: ENDS }, { slot: 2, stageName: 'B', endsAt: ENDS }] };
    else if (u.pathname === '/api/live') body = { drivers: W.live };
    else if (u.pathname === '/api/leaderboard') body = { entries: W.boards[+u.searchParams.get('slot')] };
    else return new Response('{}', { status: 404 });
    return new Response(JSON.stringify(body));
  };
  const TW = { preds: {}, n: 0, calls: [], chat: [], refreshes: 0 };
  const fetcher = async (url, init = {}) => {
    const u = new URL(url), m = init.method || 'GET', b = init.body && init.body[0] === '{' ? JSON.parse(init.body) : null;
    TW.calls.push(`${m} ${u.pathname}`);
    if (u.pathname === '/oauth2/token') { TW.refreshes++; return new Response(JSON.stringify({ access_token: 'acc' })); }
    if (u.pathname === '/helix/predictions' && m === 'POST') {
      assert.equal(b.broadcaster_id, '999');
      assert.ok(b.title.length <= 45, b.title);
      for (const o of b.outcomes) assert.ok(o.title.length <= 25, o.title);
      const id = `p${++TW.n}`;
      TW.preds[id] = { id, title: b.title, status: 'ACTIVE', window: b.prediction_window,
        outcomes: b.outcomes.map((o, i) => ({ id: `${id}o${i}`, title: o.title, users: 0, channel_points: 0, top_predictors: [] })) };
      return new Response(JSON.stringify({ data: [TW.preds[id]] }));
    }
    if (u.pathname === '/helix/predictions' && m === 'GET') return new Response(JSON.stringify({ data: [TW.preds[u.searchParams.get('id')]].filter(Boolean) }));
    if (u.pathname === '/helix/predictions' && m === 'PATCH') {
      const p = TW.preds[b.id];
      p.status = b.status;
      if (b.status === 'RESOLVED') {
        p.winning_outcome_id = b.winning_outcome_id;
        const w = p.outcomes.find((o) => o.id === b.winning_outcome_id);
        w.top_predictors = [{ user_id: '42', user_name: 'GravelGremlin', user_login: 'gravelgremlin', channel_points_used: 500, channel_points_won: 1500 }];
      }
      return new Response(JSON.stringify({ data: [p] }));
    }
    if (u.pathname === '/helix/chat/messages') { assert.equal(b.sender_id, '999'); TW.chat.push(b.message); return new Response('{"data":[{}]}'); }
    return new Response('{}', { status: 404 });
  };
  let now = T0;
  const tick = async (dt = TICK_MS + 1, cam = null) => { now += dt; return betsTick(env, { call, fetcher, now, cam }); };
  const bet = () => db.prepare('SELECT * FROM stream_bets ORDER BY id DESC LIMIT 1').get();
  return { env, db, W, TW, tick, bet, at: () => now, fetcherRef: fetcher };
}
const board = (n, from = 0) => Array.from({ length: n }, (_, i) => ({ steamId: sid(100 + i + from), name: `Driver ${i + from}`, status: 'finished',
  totalMs: 240000 + (i + from) * 1000, created: T0 - 3600000 + i * 60000, resets: 0 }));
const car = (i, slot, progress, at, extra = {}) => ({ steamId: sid(i), name: `Racer ${i}`, country: 'fr', slot, progress, totalMs: progress * 300000,
  state: 'live', updated: at, resets: 0, ...extra });

test('places, lines, names, times', () => {
  assert.equal(whereBuckets(0), null);
  assert.deepEqual(whereBuckets(20).map((b) => b.title), ['Top 3', 'P4-10', 'P11 or lower', 'No time (DNF)']);
  assert.deepEqual(whereBuckets(9).map((b) => b.title), ['Top 3', 'P4-6', 'P7 or lower', 'No time (DNF)']);
  assert.deepEqual(whereBuckets(4).map((b) => b.title), ['P1', 'P2-3', 'P4 or lower', 'No time (DNF)']);
  assert.deepEqual(whereBuckets(1).map((b) => b.title), ['P1', 'P2 or lower', 'No time (DNF)']);
  assert.equal(expectedPlace(1700, [1800, 1600, null, 1750]), 3);
  assert.equal(expectedPlace(null, [1600, 1400]), 2);
  assert.equal(fmtTime(252480), '4:12.4');
  assert.equal(fmtTime(59800), '59.8');
  assert.equal(nameFor('A very very long racing driver name', 20).length, 20);
  assert.equal(nameFor('$f00Red$z Rider'), 'Red Rider');
});

test('the key comes from ADMIN_KEY and is checked', async () => {
  const env = { ADMIN_KEY: 'adm' };
  const k = await betsKey(env);
  assert.match(k, /^[0-9a-f]{24}$/);
  assert.ok(await keyOk(env, k));
  assert.ok(!(await keyOk(env, k.replace(/.$/, (c) => (c === '0' ? '1' : '0')))));
  assert.ok(!(await keyOk(env, '')));
});

test('a driver away: a "where" bet, closed when they are far enough, settled by their place on the board', async () => {
  const s = await setup();
  s.W.boards[1] = board(20);
  await s.tick();                              // nobody on a stage: nothing
  assert.equal(s.bet(), undefined);
  s.W.live = [car(1, 1, 0.03, s.at() + TICK_MS)];
  await s.tick();
  let b = s.bet();
  assert.equal(b.kind, 'where');
  assert.equal(b.status, 'open');
  assert.equal(b.title, 'Where does Racer 1 finish SS1?');
  assert.deepEqual(JSON.parse(b.outcomes).map((o) => o.id), ['p1o0', 'p1o1', 'p1o2', 'p1o3']);
  assert.equal(s.TW.preds.p1.window, 60);
  // a second request at once: nothing moves
  const r = await betsTick(s.env, { call: async () => new Response('{}'), fetcher: async () => { throw new Error('no'); }, now: s.at() + 10 });
  assert.equal(r.moved, false);
  // further on: betting closed
  s.W.live = [car(1, 1, 0.4, s.at() + TICK_MS)];
  await s.tick();
  assert.equal(s.bet().status, 'locked');
  assert.equal(s.TW.preds.p1.status, 'LOCKED');
  // the finish: P6 of 21 -> "P4-10"
  s.W.live = [car(1, 1, 1, s.at() + TICK_MS, { state: 'finished' })];
  s.W.boards[1] = [...board(5), { steamId: sid(1), name: 'Racer 1', status: 'finished', totalMs: 244500, created: s.at(), resets: 0 }, ...board(15, 5)];
  await s.tick();
  b = s.bet();
  assert.equal(b.status, 'resolved');
  assert.equal(b.winner, 'b2');
  assert.equal(s.TW.preds.p1.status, 'RESOLVED');
  assert.equal(s.TW.preds.p1.winning_outcome_id, 'p1o1');
  assert.match(b.result, /Racer 1: P6 on SS1, 4:04\.5/);
  assert.match(s.TW.chat[0], /^🎲 PREDICTION OPEN: Where does Racer 1 finish SS1\? .*prediction above chat.*Closes in 60 s\. Settled on their official place/);
  assert.match(s.TW.chat[1], /"P4-10" wins/);
  const v = await betsView(s.env, s.at());
  assert.equal(v.bet.status, 'resolved');
  assert.deepEqual(v.leaders.map((x) => ({ ...x })), [{ name: 'GravelGremlin', won: 1500, bets: 1 }]);
  // all days: summed per viewer, under their latest name
  s.db.prepare("INSERT INTO stream_bet_wins (twitch_id, date, name, won, bets) VALUES (?, '2026-01-01', 'OldName', 700, 2), ('x9', '2026-01-01', 'Other', 2000, 1)")
    .run(String(JSON.parse(b.top)[0].id));
  const v2 = await betsView(s.env, s.at());
  assert.deepEqual(v2.allTime.map((x) => ({ ...x })), [{ name: 'GravelGremlin', won: 2200, bets: 3 }, { name: 'Other', won: 2000, bets: 1 }]);
  // the same driver never twice on the same daily; and the next bet waits for the result to be seen
  await s.tick();
  assert.equal(s.db.prepare('SELECT COUNT(*) AS n FROM stream_bets').get().n, 1);
  assert.equal((await betsView(s.env, s.at() + 31000)).bet, null);
  // the token is kept: one refresh for all of it
  assert.equal(s.TW.refreshes, 1);
});

test('decided while betting is open: refunded; a DNF settles a driver\'s bet; kinds take turns', async () => {
  const s = await setup();
  s.W.boards[1] = board(20);
  s.W.live = [car(1, 1, 0.02, s.at() + TICK_MS)];
  await s.tick();
  assert.equal(s.bet().kind, 'where');
  s.W.live = [car(1, 1, 0.05, s.at() + TICK_MS, { state: 'dnf' })];
  await s.tick();
  assert.equal(s.bet().status, 'canceled');
  assert.equal(s.TW.preds.p1.status, 'CANCELED');
  assert.match(s.TW.chat[1], /refunded/);
  // the next driver, after the gap: the next kind (line), its line from their rating's place
  s.W.live = [car(2, 1, 0.02, s.at() + 30000)];
  await s.tick(30000);
  let b = s.bet();
  assert.equal(b.kind, 'line');
  const subj = JSON.parse(b.subject);
  assert.equal(subj.place, 1);                 // nobody rated: 1500 each, nobody above
  assert.equal(subj.line, 240000);
  assert.equal(b.title, 'Racer 2 under 4:00.0 on SS1?');
  s.W.live = [car(2, 1, 0.5, s.at() + TICK_MS)];
  await s.tick(61000);
  assert.equal(s.bet().status, 'locked');
  // their clock past the line, still driving: "No" at once
  s.W.live = [car(2, 1, 0.9, s.at() + TICK_MS, { totalMs: 241500 })];
  await s.tick();
  b = s.bet();
  assert.equal(b.status, 'resolved');
  assert.equal(b.winner, 'no');
  // then clean; a reset after betting closed: settled
  s.W.live = [car(3, 1, 0.01, s.at() + 30000)];
  await s.tick(30000);
  assert.equal(s.bet().kind, 'clean');
  s.W.live = [car(3, 1, 0.4, s.at() + 61000)];
  await s.tick(61000);
  s.W.live = [car(3, 1, 0.5, s.at() + TICK_MS, { resets: 1 })];
  await s.tick();
  assert.equal(s.bet().winner, 'reset');
});

test('two cars away on one stage: head to head; the faster time wins, the car still driving past it loses early', async () => {
  const s = await setup();
  s.W.boards[2] = board(10);
  s.W.live = [car(1, 2, 0.02, s.at() + TICK_MS), car(2, 2, 0.05, s.at() + TICK_MS)];
  await s.tick();
  let b = s.bet();
  assert.equal(b.kind, 'h2h');
  assert.equal(b.slot, 2);
  assert.deepEqual(JSON.parse(b.outcomes).map((o) => o.title), ['Racer 1', 'Racer 2']);
  s.W.live = [car(1, 2, 0.5, s.at() + 61000), car(2, 2, 0.5, s.at() + 61000)];
  await s.tick(61000);
  assert.equal(s.bet().status, 'locked');
  s.W.live = [car(1, 2, 0.9, s.at() + TICK_MS, { totalMs: 263000 }), car(2, 2, 1, s.at() + TICK_MS, { state: 'finished' })];
  s.W.boards[2] = [...board(10), { steamId: sid(2), name: 'Racer 2', status: 'finished', totalMs: 261000, created: s.at(), resets: 0 }];
  await s.tick();
  b = s.bet();
  assert.equal(b.status, 'resolved');
  assert.equal(b.winner, 'b');
});

test('the car TV shows comes first; a car gone without a time is a DNF after the wait', async () => {
  const s = await setup();
  s.W.boards[1] = board(20);
  // two cars just away on different stages: TV shows the one a little further on
  s.W.live = [car(1, 1, 0.02, s.at() + TICK_MS), car(5, 2, 0.2, s.at() + TICK_MS)];
  s.W.boards[2] = board(20);
  await s.tick(TICK_MS + 1, { name: 'racer 5', slot: 2 });
  let b = s.bet();
  assert.equal(b.slot, 2);
  assert.equal(JSON.parse(b.subject).sid, sid(5));
  s.W.live = [];
  await s.tick(61000);
  assert.equal(s.bet().status, 'locked');
  await s.tick(5 * 60000);
  assert.equal(s.bet().status, 'locked');      // still waiting for a time
  await s.tick(6 * 60000);
  b = s.bet();
  assert.equal(b.status, 'resolved');
  assert.equal(b.winner, 'dnf');
});

test('nobody on a stage for a while: a quiet bet, settled by a new fastest time or at its end', async () => {
  const s = await setup();
  s.W.boards[1] = board(12);
  s.W.boards[2] = board(12);
  await s.tick();                              // idle from here
  await s.tick(120000);
  assert.equal(s.bet(), undefined);
  await s.tick(70000);
  let b = s.bet();
  assert.equal(b.kind, 'record');
  assert.equal(b.slot, 1);
  assert.equal(b.title, `New fastest time on SS1 in ${QUIET_MIN} min?`);
  assert.equal(s.TW.preds.p1.window, 120);
  await s.tick(121000);
  assert.equal(s.bet().status, 'locked');
  s.W.boards[1] = [{ steamId: sid(9), name: 'Quick', status: 'finished', totalMs: 239000, created: s.at() + 1000, resets: 0 }, ...board(12)];
  await s.tick(60000);
  b = s.bet();
  assert.equal(b.winner, 'yes');
  // the next quiet one (after the result and two quiet minutes): a count, on the other stage, settled at its end
  await s.tick(30000);
  assert.equal(s.bet().kind, 'record');
  await s.tick(160000);
  b = s.bet();
  assert.equal(b.kind, 'count');
  assert.equal(b.slot, 2);
  await s.tick(121000);
  await s.tick(QUIET_MIN * 60000 + 91000);
  b = s.bet();
  assert.equal(b.status, 'resolved');
  assert.equal(b.winner, 'under');
});

test('the control page: pause stops new bets, a bet now, refund the running bet, kinds', async () => {
  const s = await setup();
  s.W.boards[1] = board(20);
  await betsControl(s.env, { action: 'pause' });
  s.W.live = [car(1, 1, 0.02, s.at() + TICK_MS)];
  await s.tick();
  assert.equal(s.bet(), undefined);
  await betsControl(s.env, { action: 'resume' });
  await betsControl(s.env, { action: 'kinds', kinds: ['clean', 'nonsense'] });
  await s.tick();
  assert.equal(s.bet().kind, 'clean');
  const fetcher = async (url, init = {}) => new Response(JSON.stringify({ data: [{ id: 'p1', status: JSON.parse(init.body || '{}').status, outcomes: [] }] }));
  assert.deepEqual(await betsControl(s.env, { action: 'skip' }, { fetcher, now: s.at() }), { ok: true });
  assert.equal(s.bet().status, 'canceled');
  assert.equal((await betsControl(s.env, { action: 'skip' })).error, 'no bet running');
  const a = await betsAdmin(s.env, 'https://acrdaily.com', s.at());
  assert.equal(a.connected, true);
  assert.deepEqual(a.kinds, ['clean']);
  assert.match(a.overlayApp, /^http:\/\/127\.0\.0\.1:8833\/broadcast\/bets\?feed=1&key=[0-9a-f]{24}$/);
});

test('Twitch refusing (another prediction running, offline): no bet kept, the error shown, tried again later', async () => {
  const s = await setup();
  s.W.boards[1] = board(5);
  s.W.live = [car(1, 1, 0.02, s.at() + TICK_MS)];
  const env = s.env;
  await betsTick(env, { call: async (p) => {
    const u = new URL('https://x' + p);
    const body = u.pathname === '/api/challenges/today' ? { date: DATE, challenges: [{ slot: 1, endsAt: ENDS }] }
      : u.pathname === '/api/live' ? { drivers: s.W.live } : { entries: s.W.boards[1] };
    return new Response(JSON.stringify(body));
  }, fetcher: async (url) => (String(url).includes('token') ? new Response('{"access_token":"a"}')
    : new Response('{"message":"prediction already active"}', { status: 400 })), now: s.at() + TICK_MS + 1 });
  assert.equal(s.bet(), undefined);
  const a = await betsAdmin(env, 'https://acrdaily.com');
  assert.match(a.error.text, /Twitch 400: prediction already active/);
  assert.ok(s.db.prepare('SELECT next_at FROM stream_bets_state').get().next_at > s.at() + 50000);
});

test('driverResult: a time, a DNF, still driving, waiting for the board', () => {
  const now = T0;
  assert.deepEqual(driverResult(sid(1), board(3), [], now, now), { wait: 'board', resets: 0 });
  assert.deepEqual(driverResult(sid(101), board(3), [], now, now), { done: 'time', rank: 2, totalMs: 241000, resets: 0 });
  assert.equal(driverResult(sid(1), [], [car(1, 1, 0.5, now)], now, now).wait, 'running');
  assert.deepEqual([25000, 31000].map((ms) => driverResult(sid(1), [], [car(1, 1, 0.5, now - ms)], now, now).wait), ['running', 'board'], 'on the stage for 30 s after the last word, as on the live lists');
  assert.deepEqual(driverResult(sid(1), [], [car(1, 1, 0.5, now, { state: 'dnf' })], now, now), { done: 'dnf' });
  assert.deepEqual(driverResult(sid(1), [], [], now - 11 * 60000, now), { done: 'dnf' });
});

test('the pages', () => {
  const card = betsCardPage(new URLSearchParams('key=0123456789abcdef01234567&feed=1&y=200'));
  assert.match(card, /"feed":true/);
  assert.match(card, /top:200px/);
  assert.match(card, /PREDICTION/);
  assert.doesNotMatch(betsCardPage(new URLSearchParams('key=<script>')), /<script>"/);
  assert.match(betsControlPage(new URLSearchParams('key=0123456789abcdef01234567')), /REFUND THE BET NOW/);
  // their scripts parse
  for (const html of [card, betsControlPage(new URLSearchParams(''))]) {
    const js = html.match(/<script>([\s\S]*?)<\/script>/)[1];
    new Function(js);   // eslint-disable-line no-new-func
  }
});


// ---- a World Rally Series session (wrs001f, Sun 20 Dec 2026 20:00 UTC)
const S0 = Date.parse('2026-12-20T20:00:00Z');
async function eventSetup() {
  const s = await setup();
  const E = { rows: [], queues: [[], [], [], [], [], []], live: [] };
  const call0 = async (p) => {
    const u = new URL('https://x' + p);
    let body;
    if (u.pathname === `/api/liverallies/wrs001f/${S0}`) body = { eventId: 950, closes: S0 + 150 * 60000, live: { stages: 6 }, event: { stages: [] }, standings: E.rows, queues: E.queues };
    else if (u.pathname === '/api/events/950/live') body = { drivers: E.live };
    else if (u.pathname === '/api/challenges/today') body = { date: '2026-12-20', challenges: [{ slot: 1, stageName: 'A', endsAt: S0 + 86400000 }] };
    else if (u.pathname === '/api/live') body = { drivers: [] };
    else if (u.pathname === '/api/leaderboard') body = { entries: [] };
    else return new Response('{}', { status: 404 });
    return new Response(JSON.stringify(body));
  };
  let now = S0 + 10 * 60000;
  const tick = async (dt = TICK_MS + 1) => { now += dt; return betsTick(s.env, { call: call0, fetcher: s.fetcherRef, now }); };
  return { ...s, E, tick, at: () => now };
}
// a session's standings row: its stage times (null: not yet)
const erow = (i, times) => ({ steamId: sid(i), name: `Racer ${i}`, country: 'fr', status: 'running',
  stages: times.map((t) => (t == null ? null : { totalMs: t })) });
const ecar = (i, stageNo, progress, at, extra = {}) => ({ steamId: sid(i), name: `Racer ${i}`, country: 'fr', stageNo: stageNo - 1, progress,
  totalMs: progress * 300000, state: 'live', updated: at, ...extra });

test('the session under way is found by the calendar', () => {
  assert.deepEqual(wrsSessionAt(S0 + 60000), { key: 'wrs001f', starts: S0 });
  assert.deepEqual(wrsSessionAt(S0 - 4 * 60000), { key: 'wrs001f', starts: S0 });
  assert.equal(wrsSessionAt(S0 + 151 * 60000), null);
  assert.equal(wrsSessionAt(Date.parse('2026-12-15T18:00:00Z')), null);
});

test('standings after a stage, a stage over', () => {
  const rows = [erow(1, [100, 200, null]), erow(2, [90, 205, 50]), erow(3, [95, null])];
  assert.deepEqual(afterStage(rows, 2).map((x) => [x.name, x.ms]), [['Racer 2', 295], ['Racer 1', 300]]);
  assert.equal(stageOver([[{ state: 'done' }, { state: 'dnf' }]], 1), true);
  assert.equal(stageOver([[{ state: 'done' }, { state: 'waiting' }]], 1), false);
  assert.equal(stageOver([[]], 1), false);
});

test('a WRS session: bets on its stages (no clean, no quiet ones), and "does the leader win tonight?" before the power stage', async () => {
  const s = await eventSetup();
  // 12 drivers through SS1-SS2, 11 of them through SS3 too; Racer 1 just away on SS3
  s.E.rows = Array.from({ length: 12 }, (_, i) => erow(i + 1, [180000 + i * 1000, 400000 + i * 1000, i ? 200000 + i * 1000 : null]));
  s.E.queues = [s.E.rows.map((r) => ({ steamId: r.steamId, state: 'done' })), s.E.rows.map((r) => ({ steamId: r.steamId, state: 'done' })),
    [{ steamId: sid(1), state: 'started' }], [], [], []];
  s.E.live = [ecar(1, 3, 0.03, s.at() + TICK_MS)];
  await s.tick();
  let b = s.bet();
  assert.ok(['where', 'line', 'h2h'].includes(b.kind), b.kind);
  assert.equal(b.slot, 3);
  assert.equal(JSON.parse(b.subject).event, 950);
  assert.match(s.TW.chat.at(-1), /tonight/);
  s.db.prepare("UPDATE stream_bets SET status = 'canceled', settled = 1 WHERE id = ?").run(b.id);
  s.db.prepare('UPDATE stream_bets_state SET next_at = 0').run();

  // everyone through SS5: Racer 1 leads; the win bet comes first, whoever is on a stage
  s.E.rows = Array.from({ length: 12 }, (_, i) => erow(i + 1, [180000 + i * 1000, 400000, 200000, 220000, 380000]));
  const doneQ = () => s.E.rows.map((r) => ({ steamId: r.steamId, state: 'done' }));
  s.E.queues = [doneQ(), doneQ(), doneQ(), doneQ(), doneQ(), [{ steamId: sid(1), state: 'started' }, { steamId: sid(2), state: 'waiting' }]];
  s.E.live = [ecar(2, 6, 0.02, s.at() + TICK_MS)];
  await s.tick();
  b = s.bet();
  assert.equal(b.kind, 'win');
  assert.equal(b.slot, 6);
  assert.equal(b.title, 'Does Racer 1 win tonight?');
  assert.equal(JSON.parse(b.subject).gap, 1000);
  assert.match(s.TW.chat.at(-1), /power stage/);
  // betting closes; Racer 1 finishes SS6, nobody else yet: not decided
  await s.tick(91000);
  assert.equal(s.bet().status, 'locked');
  s.E.rows[0].stages[5] = { totalMs: 180000 };
  s.E.live = [ecar(2, 6, 0.5, s.at() + TICK_MS)];
  await s.tick();
  assert.equal(s.bet().status, 'locked');
  // Racer 2 is faster by more than the gap: "No"
  s.E.rows[1].stages[5] = { totalMs: 178000 };
  await s.tick();
  b = s.bet();
  assert.equal(b.status, 'resolved');
  assert.equal(b.winner, 'no');
  assert.match(b.result, /Racer 2 beats Racer 1 after SS6/);
  // never twice in a session
  s.db.prepare('UPDATE stream_bets_state SET next_at = 0').run();
  s.E.live = [];
  await s.tick();
  assert.equal(s.db.prepare("SELECT COUNT(*) AS n FROM stream_bets WHERE kind = 'win'").get().n, 1);
});

test('the win bet: the leader holds on when SS6 is over for everyone', async () => {
  const s = await eventSetup();
  s.E.rows = [erow(1, [1, 1, 1, 1, 100]), erow(2, [1, 1, 1, 1, 110])];
  const q = () => [{ steamId: sid(1), state: 'done' }, { steamId: sid(2), state: 'done' }];
  s.E.queues = [q(), q(), q(), q(), q(), [{ steamId: sid(1), state: 'waiting' }, { steamId: sid(2), state: 'waiting' }]];
  await s.tick();
  assert.equal(s.bet().kind, 'win');
  await s.tick(91000);
  s.E.rows[0].stages[5] = { totalMs: 50 };
  s.E.rows[1].stages[5] = { totalMs: 45 };
  s.E.queues[5] = q();
  await s.tick();
  const b = s.bet();
  assert.equal(b.winner, 'yes');
  assert.match(b.result, /Racer 1 wins tonight/);
});

test('no lines in the chat unless BETS_CHAT is on (the bets still open and settle)', async () => {
  const s = await setup(false);
  s.W.boards[1] = board(20);
  s.W.live = [car(1, 1, 0.03, s.at() + TICK_MS)];
  await s.tick();
  assert.equal(s.bet().status, 'open');
  s.W.live = [car(1, 1, 0.4, s.at() + TICK_MS)];
  await s.tick();
  assert.equal(s.bet().status, 'locked');
  s.W.live = [car(1, 1, 1, s.at() + TICK_MS, { state: 'finished' })];
  s.W.boards[1] = [...board(5), { steamId: sid(1), name: 'Racer 1', status: 'finished', totalMs: 244500, created: s.at(), resets: 0 }, ...board(15, 5)];
  await s.tick();
  assert.equal(s.bet().status, 'resolved');
  assert.deepEqual(s.TW.chat, []);
  assert.ok(!s.TW.calls.some((c) => c.endsWith('/chat/messages')));
});