// COMMUNITY SERVERS (src/relays.js): registered by a player, approved, its own key (the server code), its heartbeat,
// picked by a custom event or a championship, the apps sent to it with a ticket made for it alone.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import { approveRelay, checkUrl, heartbeatSig, relayForRoom, relaysApi, RELAY, serversPage } from '../src/relays.js';
import { liveTicket, readLiveTicket } from '../src/livetickets.js';
import { customApi, customEditPage, customPage } from '../src/customevents.js';
import { leaguePage } from '../src/leaguepages.js';
import { leaguesApi } from '../src/leaguesapi.js';
import { MENU_NAMES } from '../src/stages.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000;
const NOW = Date.UTC(2026, 11, 4, 12, 0);
const [ANN, BEN, ORG] = [sid(1), sid(2), sid(3)];
const RALLY_OF = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales' };
const ROUTES = Object.entries(MENU_NAMES).map(([id, name]) => ({ track: `${RALLY_OF[id.match(/^[A-Z][a-z]+(?:Carlo)?/)[0]]} ${name}`,
  stage_id: id, length: 8000 }));

function world() {
  const f = fakeD1({ LIVE_FROM: '2026-11-18', LIVE_PUBLIC: '1', LEAGUES_MIN_APP: '0.0.5' });
  for (const r of ROUTES) f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', ?, 0, ?)').run(r.track, r.length, r.stage_id);
  for (const [s, n, o] of [[ANN, 'Ann', null], [BEN, 'Ben', null], [ORG, 'Olga', 1]]) {
    f.db.prepare('INSERT INTO players (steam_id, name, created, organizer) VALUES (?, ?, 0, ?)').run(s, n, o);
  }
  return f;
}
const player = (db, s) => (s ? { ...db.prepare('SELECT * FROM players WHERE steam_id = ?').get(s) } : null);
const call = async (fn, f, path, me, body = null, now = NOW, same = true) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await fn(req, f.env, url.pathname, url, player(f.db, me), same, now);
  return res && { status: res.status, body: await res.json() };
};
const relays = (f, path, me, body, now, same) => call(relaysApi, f, path, me, body, now, same);
const SERVER = { name: 'Nordic Rally Club', region: 'Europe', url: '203.0.113.7:8765', public: true };

test('the address the apps connect to: ws(s), /live, never one only its own network reaches', () => {
  assert.equal(checkUrl('203.0.113.7:8765').value, 'ws://203.0.113.7:8765/live');
  assert.equal(checkUrl('wss://relay.example.org/live').value, 'wss://relay.example.org/live');
  assert.equal(checkUrl('wss://relay.example.org:10000/live/eu').value, 'wss://relay.example.org:10000/live/eu');
  for (const bad of ['', 'http://x.org/live', '192.168.1.20:8765', 'localhost:8765', '10.0.0.5', 'ws://x.org/other', 'ws://a:b@x.org/live']) {
    assert.ok(checkUrl(bad).error, bad);
  }
});

test('registered: its code once, usable at once (anyone), listed; taken off by an admin; the limit; only its owner changes it', async () => {
  const f = world();
  assert.equal((await relays(f, '/api/relays', null, SERVER)).status, 401);
  assert.equal((await relays(f, '/api/relays', ANN, SERVER, NOW, false)).status, 403, 'from this site only');
  assert.match((await relays(f, '/api/relays', ANN, { ...SERVER, region: 'Mars' })).body.error, /region/);
  const a = await relays(f, '/api/relays', ANN, SERVER);
  assert.equal(a.status, 200);
  assert.match(a.body.code, new RegExp(`^${a.body.id}\\.[0-9a-f]{64}$`));
  assert.equal(a.body.approved, true, 'any player: no admin needed (the user, 4 Dec)');
  const o = await relays(f, '/api/relays', ORG, { ...SERVER, name: 'Olga EU' });
  assert.equal(o.body.approved, true);
  // the list: in use and public for everyone, my own whatever their state; never a secret
  await approveRelay(f.env, a.body.id, false, NOW);
  const seen = (await relays(f, '/api/relays', BEN)).body;
  assert.deepEqual(seen.relays.map((r) => r.name), ['Olga EU'], 'taken off by an admin: not listed');
  assert.equal(JSON.stringify(seen).includes(a.body.code.split('.')[1]), false);
  const mine = (await relays(f, '/api/relays', ANN)).body;
  assert.deepEqual([mine.mine.length, mine.mine[0].approved, mine.mine[0].online], [1, false, false]);
  assert.equal((await approveRelay(f.env, a.body.id, true, NOW)).approved, true);
  assert.equal((await relays(f, '/api/relays', BEN)).body.relays.length, 2);
  // its owner only; a new address keeps it in use
  assert.equal((await relays(f, `/api/relays/${a.body.id}/edit`, BEN, SERVER)).status, 403);
  const ed = await relays(f, `/api/relays/${a.body.id}/edit`, ANN, { ...SERVER, url: 'relay.example.org:9000' });
  assert.equal(ed.body.approved, true);
  for (let k = 0; k < RELAY.perOwner - 1; k++) assert.equal((await relays(f, '/api/relays', ANN, { ...SERVER, name: `Ann ${k}` })).status, 200);
  assert.equal((await relays(f, '/api/relays', ANN, SERVER)).status, 409);
  assert.match(serversPage({}), /Community servers/);
});

test('the heartbeat: signed with its key, its clock near ours; online for a few minutes; a new code stops the old', async () => {
  const f = world();
  const { id, code } = (await relays(f, '/api/relays', ORG, SERVER)).body;
  const secret = code.split('.')[1];
  const beat = async (key, o = {}) => {
    const b = { id, ts: NOW, drivers: 7, version: '1.1', ...o };
    b.sig = createHmac('sha256', Buffer.from(key, 'hex')).update(`hb|${b.id}|${b.ts}|${b.drivers}|${b.version}`).digest('hex');
    return relays(f, '/api/relays/heartbeat', null, b, o.now || NOW, false);
  };
  assert.equal(await heartbeatSig(secret, id, NOW, 7, '1.1'), createHmac('sha256', Buffer.from(secret, 'hex')).update(`hb|${id}|${NOW}|7|1.1`).digest('hex'),
    'the same signature as relay.py heartbeat_sig');
  assert.equal((await beat(secret)).status, 200, 'no session, no same-site: the server itself');
  assert.equal((await beat('00'.repeat(32))).status, 403);
  assert.equal((await beat(secret, { ts: NOW - 10 * 60000 })).status, 409, 'its clock off');
  let r = (await relays(f, '/api/relays', BEN)).body.relays[0];
  assert.deepEqual([r.online, r.drivers, r.version], [true, 7, '1.1']);
  r = (await relays(f, '/api/relays', BEN, null, NOW + RELAY.onlineMs + 1)).body.relays[0];
  assert.deepEqual([r.online, r.drivers], [false, 0]);
  const fresh = (await relays(f, `/api/relays/${id}/newcode`, ORG, {})).body.code;
  assert.notEqual(fresh, code);
  assert.equal((await beat(secret)).status, 403, 'the old code: no more');
  assert.equal((await beat(fresh.split('.')[1])).status, 200);
});

test('a ticket for a community server: its own key, its id in it; no good on ACR Daily\'s relay', async () => {
  const f = world();
  const { id, code } = (await relays(f, '/api/relays', ORG, SERVER)).body;
  const row = { id, secret: code.split('.')[1] };
  const t = await liveTicket(f.env, { steam_id: ANN, name: 'Ann' }, NOW, row);
  const [payload, sig] = t.ticket.split('.');
  assert.equal(JSON.parse(Buffer.from(payload, 'base64url').toString()).r, id);
  assert.equal(sig, createHmac('sha256', Buffer.from(row.secret, 'hex')).update(payload).digest('base64url'), 'what relay.py read_ticket checks');
  assert.equal(await readLiveTicket(f.env, t.ticket, NOW), null);
  assert.ok(await readLiveTicket(f.env, (await liveTicket(f.env, { steam_id: ANN, name: 'Ann' }, NOW)).ticket, NOW), 'ACR Daily\'s own: as before');
});

test('picked by a custom event and a championship: the apps of their rooms sent to it; taken off: back to ACR Daily\'s', async () => {
  const f = world();
  const mk = async (me, o = {}) => (await relays(f, '/api/relays', me, { ...SERVER, name: `${me} server`, ...o })).body.id;
  const pub = await mk(ORG), priv = await mk(ORG, { public: false }), off = await mk(BEN);
  await approveRelay(f.env, off, false, NOW);
  const WALES = ROUTES.filter((r) => r.track.startsWith('Wales ')).slice(0, 2);
  const EVENT = { rally: 'Wales', car: 'Skoda Fabia RS Rally2', rules: {},
    stages: WALES.map((r, k) => ({ track: r.track, day: 1, service: k === 0, weather: 'Clear', time: `${9 + k}:00`.padStart(5, '0') })) };
  const form = (o) => ({ name: 'Friday Night Rally', starts: NOW + 2 * H, maxDrivers: 4, public: true, event: EVENT, ...o });
  const cu = (me, body, path = '/api/custom') => call(customApi, f, path, me, body);
  assert.match((await cu(ANN, form({ relayId: priv }))).body.error, /not one your events can use/, "someone else's private server");
  assert.match((await cu(ANN, form({ relayId: off }))).body.error, /not one your events can use/, 'taken off by an admin');
  const id = (await cu(ANN, form({ relayId: pub }))).body.id;
  assert.deepEqual(await relayForRoom(f.env, `cu:${id}`), { id: pub, name: `${ORG} server`, url: 'ws://203.0.113.7:8765/live' });
  const view = (await call(customApi, f, `/api/custom/${id}`, BEN)).body;
  assert.equal(view.relay.name, `${ORG} server`);
  assert.equal((await call(customApi, f, `/api/custom/${id}`, ANN)).body.form.relayId, pub);
  // its session's event (its holder league cust<id>): the same server
  f.db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created) VALUES (?, 'x', 'Wales', 'c', '{}', '[]', 0, 1, 0)`).run(`cust${id}`);
  const evId = f.db.prepare('SELECT MAX(id) AS id FROM league_events').get().id;
  assert.equal((await relayForRoom(f.env, `live:${evId}`)).id, pub);
  // an edit that leaves it out keeps it; null: ACR Daily's
  await cu(ANN, form({ starts: NOW + 2 * H }), `/api/custom/${id}/edit`);
  assert.equal((await relayForRoom(f.env, `cu:${id}`)).id, pub);
  await cu(ANN, form({ relayId: null }), `/api/custom/${id}/edit`);
  assert.equal(await relayForRoom(f.env, `cu:${id}`), null);
  // a championship: its owner picks it; its events' rooms go there
  f.db.prepare(`INSERT INTO leagues (id, name, owner, code, created) VALUES ('lg000001', 'Olga Cup', ?, 'CODE0001', 0)`).run(ORG);
  f.db.prepare(`INSERT INTO league_members (league_id, steam_id, role, joined) VALUES ('lg000001', ?, 'owner', 0)`).run(ORG);
  const lg = (me, body) => call(leaguesApi, f, '/api/leagues/lg000001/relay', me, body);
  assert.equal((await lg(ORG, { relayId: priv })).status, 200, 'its own private one');
  f.db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created) VALUES ('lg000001', 'R1', 'Wales', 'c', '{}', '[]', 0, 1, 0)`).run();
  const ev2 = f.db.prepare('SELECT MAX(id) AS id FROM league_events').get().id;
  assert.equal((await relayForRoom(f.env, `ev:${ev2}`)).id, priv);
  assert.equal(await relayForRoom(f.env, 'daily:2026-12-04'), null, 'the dailies: ACR Daily\'s');
  assert.equal((await call(relaysApi, f, `/api/live/relay?room=ev:${ev2}`, null)).body.relay.id, priv);
  // taken off: nobody sent there any more
  await relays(f, `/api/relays/${priv}/remove`, ORG, {});
  assert.equal(await relayForRoom(f.env, `ev:${ev2}`), null);
  assert.equal(f.db.prepare("SELECT relay_id FROM leagues WHERE id = 'lg000001'").get().relay_id, null);
});

test('the pages with a server in them: their scripts parse', async () => {
  const f = world();
  const pages = [serversPage(f.env), customEditPage(f.env), customEditPage(f.env, 1), customPage(f.env, 1), leaguePage('abc', f.env)];
  for (const p of pages) {
    const html = typeof p === 'string' ? p : await p.text();
    const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
    assert.ok(scripts.length > 0);
    for (const s of scripts) assert.doesNotThrow(() => new Function(s));   // eslint-disable-line no-new-func
  }
  const sp = serversPage(f.env);
  assert.match(typeof sp === 'string' ? sp : await sp.text(), /\/download\/ACR-Daily-Server\.exe/);
});
