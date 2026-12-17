// A co-driver on a phone (docs/party-mode.md): SIT IN on the notes page (/n/<token>) of a CODRIVER daily lobby, a crew
// event's driver and a CASUAL lobby, on a real SQLite (schema.sql) through the D1 stand-in.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { casualApi, casualPage } from '../src/casual.js';
import { CP, copilotApi } from '../src/copilot.js';
import { customApi } from '../src/customevents.js';
import { liveApi } from '../src/liverallies.js';
import { PACENOTES } from '../src/pacenotes.js';
import { MENU_NAMES } from '../src/stages.js';
import { fakeD1, sid } from './faked1.mjs';

const MIN = 60000, H = 3600000;
const DAY = '2026-12-18', T0 = Date.parse(DAY + 'T10:00:00Z');
const NOTED = Object.keys(PACENOTES).slice(0, 3);
const TRACKS = ['Wales A', 'Wales B', 'Alsace A'];
const ROUTE = Array.from({ length: 301 }, (_, i) => [i * 10, 0]);
const hash = (s) => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0; return h; };

function world() {
  const f = fakeD1({ COPILOT_FROM: DAY, CREDITS_FROM: '2026-10-12', LIVE_FROM: '2026-11-18', LIVE_PUBLIC: '1', LEAGUES_MIN_APP: '0.0.5' });
  const { db } = f;
  TRACKS.forEach((t, i) => db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, ?, 3000, 0, ?)')
    .run(t, JSON.stringify(ROUTE), NOTED[i]));
  for (let i = 1; i <= 6; i++) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'Driver ' + i);
  const deps = { json: (data, status = 200) => ({ status, data }), err: (msg, status = 400) => ({ status, data: { error: msg } }), hash,
    splits: [0.25, 0.5, 0.75], timing: { liveSendS: 5 }, pool: async () => ({ tracks: TRACKS, byTrack: new Map(TRACKS.map((t) => [t, []])) }),
    tooOld: () => null, startedMs: (v, now) => (Number(v) > 0 ? Math.round(Number(v) * 1000) : now) };
  const me = (i) => (i ? { ...db.prepare('SELECT * FROM players WHERE steam_id = ?').get(sid(i)) } : null);
  const call = (method, path, { who = null, body, now = T0, same = true } = {}) => {
    const url = new URL('https://acrdaily.test' + path);
    const req = new Request(url, { method, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
    const api = path.startsWith('/api/copilot') ? copilotApi : casualApi;
    return api(req, f.env, url.pathname, url, me(who), same, now, deps);
  };
  const sit = (tok, who, on = true, o = {}) => call('POST', `/api/n/${tok}/sit`, { who, body: { on }, ...o });
  const page = async (tok, who = null, now = T0, L = 'en') => (await casualPage(f.env, tok, now, L, null, me(who))).body;
  return { ...f, deps, me, call, sit, page };
}

const finished = (ch, totalMs) => ({ challengeId: ch.id, track: ch.track, car: ch.car, status: 'finished', clockMs: totalMs, resets: 0,
  official: { timeMs: totalMs, penaltyMs: 0 }, startedAt: T0 / 1000,
  trace: Array.from({ length: 61 }, (_, i) => [Math.round((totalMs * i) / 60), i * 50, 0, 100, 0]) });
const lobbyOf = async (w, who, extra = {}) => {
  const l = (await w.call('POST', '/api/copilot/lobbies', { who, body: { role: 'driver', ...extra } })).data.lobby;
  return { id: l.id, tok: l.notesUrl.slice(3) };
};

test('the CODRIVER daily: scanned, signed in, sat in: named on the board, their go used, credits for both', async () => {
  const w = world();
  const { id, tok } = await lobbyOf(w, 1, { private: true });
  // signed out: the page says why to sign in, and comes back to itself; sitting in needs an account, from our own page
  const out = await w.page(tok);
  assert.ok(out.includes(`/login?next=${encodeURIComponent(`/n/${tok}?lang=en`)}`));
  assert.ok(!out.includes('data-on='));
  assert.equal((await w.sit(tok, null)).status, 401);
  assert.equal((await w.sit(tok, 2, true, { same: false })).status, 403);
  assert.equal((await w.sit('aaaaaaaaaaaa', 2)).status, 404);
  assert.ok((await w.page(tok, 2)).includes('data-on="1"'));
  // in: without the lobby's code (the driver's own link), ready from the start; never the stage before the start
  assert.equal((await w.sit(tok, 2)).status, 200);
  assert.equal((await w.sit(tok, 2)).status, 200, 'twice is once');
  let l = (await w.call('GET', `/api/copilot/lobbies/${id}`, { who: 1 })).data.lobby;
  assert.deepEqual([l.state, l.guest.steamId, l.guest.phone, l.guest.ready, l.host.ready], ['open', sid(2), true, true, false]);
  const mine = await w.page(tok, 2);
  assert.ok(mine.includes('data-on="0"') && !/<li class="n">/.test(mine));
  // the driver's READY starts it (as the apps before this one press it)
  l = (await w.call('POST', `/api/copilot/lobbies/${id}/ready`, { who: 1, body: { ready: true } })).data.lobby;
  assert.equal(l.state, 'started');
  assert.equal(l.alone, undefined);
  assert.deepEqual((await w.call('GET', '/api/copilot', { who: 2 })).data.tries, { driver: null, codriver: id });
  const notes = await w.page(tok, 2);
  assert.ok(/<li class="n">/.test(notes) && notes.includes('Co-driver: Driver 2') && !notes.includes('id="sit"'));
  // nobody sits in, or leaves, after the start
  assert.equal((await w.sit(tok, 3)).status, 409);
  assert.equal((await w.sit(tok, 2, false)).status, 409);
  await w.call('POST', '/api/copilot/runs', { who: 1, body: finished(l.ch, 210000) });
  const e = (await w.call('GET', '/api/copilot/board', { who: 2 })).data.entries[0];
  assert.deepEqual([e.driver.name, e.codriver.name, e.alone], ['Driver 1', 'Driver 2', undefined]);
  assert.deepEqual(w.db.prepare("SELECT steam_id FROM credit_ledger WHERE kind = 'cp-finish' ORDER BY steam_id").all().map((x) => x.steam_id), [sid(1), sid(2)]);
  // once a day as the co-driver: told before they try
  const b = await lobbyOf(w, 3);
  assert.match(await w.page(b.tok, 2), /you have been a co-driver today already/);
  assert.equal((await w.sit(b.tok, 2)).status, 409);
});

test('the CODRIVER daily: who can\'t sit in; out again by themselves or by the driver; the game takes over from the phone', async () => {
  const w = world();
  const { id, tok } = await lobbyOf(w, 1);
  assert.equal((await w.sit(tok, 1)).status, 409, 'not my own co-driver');
  await w.sit(tok, 2);
  assert.equal((await w.sit(tok, 3)).status, 409, 'taken');
  assert.equal((await w.call('POST', '/api/copilot/join', { who: 3, body: { id } })).status, 409);
  // (the driver was ready, the co-driver leaves: not ready any more, for whoever comes next)
  await w.sit(tok, 2, false);
  let l = (await w.call('GET', `/api/copilot/lobbies/${id}`, { who: 1 })).data.lobby;
  assert.deepEqual([l.guest, l.host.ready], [null, false]);
  // the driver sends one away: only the driver, only a phone's
  await w.sit(tok, 3);
  assert.equal((await w.call('POST', `/api/copilot/lobbies/${id}/remove`, { who: 3 })).status, 404);
  assert.equal((await w.call('POST', `/api/copilot/lobbies/${id}/remove`, { who: 1 })).data.lobby.guest, null);
  await w.call('POST', '/api/copilot/join', { who: 4, body: { id } });
  l = (await w.call('POST', `/api/copilot/lobbies/${id}/remove`, { who: 1 })).data.lobby;
  assert.deepEqual([l.guest.steamId, l.guest.phone, l.guest.ready], [sid(4), undefined, false], 'one in the game stays');
  await w.call('POST', `/api/copilot/lobbies/${id}/leave`, { who: 4 });
  // sat in on the phone, then joined in the game: a normal co-driver, who has to press READY
  await w.sit(tok, 5);
  l = (await w.call('POST', '/api/copilot/join', { who: 5, body: { id } })).data.lobby;
  assert.deepEqual([l.guest.phone, l.guest.ready], [undefined, false]);
  await w.call('POST', `/api/copilot/lobbies/${id}/leave`, { who: 5 });
  // nobody sat in: the driver still goes alone
  l = (await w.call('POST', `/api/copilot/lobbies/${id}/alone`, { who: 1 })).data.lobby;
  assert.deepEqual([l.state, l.alone], ['started', true]);
  // a lobby the co-driver made has its co-driver; an old one is closed
  const c = (await w.call('POST', '/api/copilot/lobbies', { who: 2, body: { role: 'codriver' } })).data.lobby;
  const ctok = w.db.prepare('SELECT notes_token FROM copilot_lobbies WHERE id = ?').get(c.id).notes_token;
  assert.equal((await w.sit(ctok, 3)).status, 409);
  const d = await lobbyOf(w, 3);
  assert.equal((await w.sit(d.tok, 4, true, { now: T0 + CP.openMs + 1 })).status, 409);
});

test('a driver\'s go used elsewhere meanwhile: nothing starts, the phone co-driver stays ready', async () => {
  const w = world();
  const { id, tok } = await lobbyOf(w, 1);
  await w.sit(tok, 2);
  w.db.prepare("INSERT INTO copilot_tries (date, steam_id, role, lobby_id, created) VALUES (?, ?, 'driver', 999, 0)").run(DAY, sid(1));
  assert.equal((await w.call('POST', `/api/copilot/lobbies/${id}/ready`, { who: 1, body: {} })).status, 409);
  const l = (await w.call('GET', `/api/copilot/lobbies/${id}`, { who: 1 })).data.lobby;
  assert.deepEqual([l.state, l.guest.ready, l.host.ready], ['open', true, false]);
  assert.equal((await w.call('GET', '/api/copilot', { who: 2 })).data.tries.codriver, null, 'their go is not used');
});

test('CASUAL: a seat from the phone, before the start; the host sends one out; from the game it is a normal seat', async () => {
  const w = world();
  const l = (await w.call('POST', '/api/casual/lobbies', { who: 1, body: { track: 'Wales A', car: 'Mini Cooper S 1275', weather: 'LightRain',
    time: 'evening', private: true } })).data.lobby;
  const tok = l.notesUrl.slice(3);
  assert.equal((await w.sit(tok, 1)).status, 409);
  assert.equal((await w.sit(tok, 2)).status, 200);
  assert.equal((await w.sit(tok, 3)).status, 200);
  let v = (await w.call('GET', `/api/casual/lobbies/${l.id}`, { who: 1 })).data.lobby;
  assert.deepEqual(v.members.map((m) => [m.steamId, !!m.phone, m.ready]), [[sid(1), false, false], [sid(2), true, true], [sid(3), true, true]]);
  assert.match(await w.page(tok, 2), /<nav>[\s\S]*class="sit low"/);
  assert.equal((await w.call('POST', `/api/casual/lobbies/${l.id}/remove`, { who: 2, body: { steamId: sid(3) } })).status, 404);
  v = (await w.call('POST', `/api/casual/lobbies/${l.id}/remove`, { who: 1, body: { steamId: sid(3) } })).data.lobby;
  assert.equal(v.count, 2);
  v = (await w.call('POST', '/api/casual/join', { who: 2, body: { id: l.id, code: l.code } })).data.lobby;
  assert.equal(v.members[1].phone, undefined);
  assert.equal((await w.sit(tok, 4)).status, 200);
  assert.equal((await w.sit(tok, 4, false)).status, 200);
  await w.call('POST', `/api/casual/lobbies/${l.id}/start`, { who: 1 });
  assert.equal((await w.sit(tok, 5)).status, 409);
});

test('a crew event: registered and a crew at once; they go with the driver; not after the start', async () => {
  const w = world();
  const START = T0 + 2 * H;
  const RALLY = { Weles: 'Wales' };
  for (const [id, name] of Object.entries(MENU_NAMES).filter(([x]) => RALLY[x.match(/^[A-Z][a-z]+/)[0]]).slice(0, 2)) {
    w.db.prepare('INSERT OR REPLACE INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', 8000, 0, ?)').run(`Wales ${name}`, id);
  }
  const tracks = w.db.prepare("SELECT track FROM routes WHERE stage_id LIKE 'Weles%' AND track NOT IN ('Wales A', 'Wales B') LIMIT 2").all().map((x) => x.track);
  const event = { rally: 'Wales', car: 'Skoda Fabia RS Rally2', rules: {},
    stages: tracks.map((track, k) => ({ track, day: 1, service: k === 0, weather: 'Clear', time: `${9 + k}:00`.padStart(5, '0') })) };
  const go = async (api, path, who, body, now = T0) => {
    const url = new URL('https://acrdaily.com' + path);
    const req = new Request(url, { method: body ? 'POST' : 'GET', ...(body ? { body: JSON.stringify(body) } : {}) });
    const r = api === 'custom' ? await customApi(req, w.env, url.pathname, url, w.me(who), true, now) : await liveApi(req, w.env, url.pathname, w.me(who), now);
    return { status: r.status, body: await r.json() };
  };
  const made = await go('custom', '/api/custom', 1, { name: 'Friday Night', starts: START, maxDrivers: 3, gapS: 60, turnS: 20, breakMin: 2, firstMin: 5,
    public: false, crew: true, event });
  assert.equal(made.status, 200, JSON.stringify(made.body));
  const id = made.body.id;
  const S = `/api/liverallies/cu${id}/${START}`;
  const code = w.db.prepare('SELECT code FROM custom_events WHERE id = ?').get(id).code;
  const car = { car: 'Skoda Fabia RS Rally2', role: 'driver', code };
  await go('live', `${S}/signup`, 2, car);
  await go('live', `${S}/signup`, 3, car);
  const tok = (await go('live', S, 2)).body.crew.notesUrl.slice(3), tok3 = (await go('live', S, 3)).body.crew.notesUrl.slice(3);
  assert.equal((await w.sit(tok, 3)).status, 409, 'a driver of the event');
  assert.equal((await w.sit(tok, 4)).status, 200);
  let v = (await go('live', S, 2)).body;
  assert.deepEqual([v.crew.paired, v.crew.partner.steamId, v.crew.partner.phone], [true, sid(4), true]);
  assert.equal(v.entrants.find((x) => x.steamId === sid(2)).codriver.steamId, sid(4));
  assert.equal((await w.sit(tok3, 4)).status, 409, 'in another crew');
  assert.equal((await w.sit(tok, 5)).status, 409, 'taken');
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM live_signups WHERE steam_id = ?').get(sid(5)).n, 0, 'and nobody left registered');
  // the driver splits the crew up, or withdraws: the phone's co-driver is out of the event with them
  await go('live', `${S}/unpair`, 2, {});
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM live_signups WHERE steam_id = ?').get(sid(4)).n, 0);
  await w.sit(tok, 4);
  await w.sit(tok, 4, false);
  assert.equal((await go('live', S, 2)).body.crew.paired, false);
  await w.sit(tok, 4);
  await go('live', `${S}/withdraw`, 2, {});
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM live_signups').get().n, 1, 'the other driver only');
  assert.equal((await w.sit(tok3, 5)).status, 200);
  assert.equal((await w.sit(tok3, 5, false, { now: START + MIN })).status, 409);
});

test('the page: names can\'t break it; every script compiles, in every language', async () => {
  const w = world();
  w.db.prepare('UPDATE players SET name = ? WHERE steam_id = ?').run('<img src=x>$&', sid(1));
  const { tok } = await lobbyOf(w, 1);
  for (const L of ['en', 'pl', 'hu', 'ja', 'de', 'fr', 'es', 'it', 'pt', 'zh']) {
    for (const who of [null, 2]) {
      const p = await w.page(tok, who, T0, L);
      assert.ok(p.includes('&lt;img src=x&gt;$&amp;') && !p.includes('<img'), L);
      for (const s of [...p.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1])) assert.doesNotThrow(() => new Function(s));
    }
  }
});
