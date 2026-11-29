// Hidden rallies and championships (0058, the user 29 Nov 2026): on no list (the leagues' and rallies' lists, the app's
// events), their pages and events "no such ..." to whoever isn't in them, joined by their code alone. On a real SQLite
// (schema.sql) through a stand-in for D1.
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 10, 29, 18, 0);
const H = 3600000;
const [ANN, BEN, CAT] = [sid(1), sid(2), sid(3)];
const STAGES = [{ track: 'Wales Afon Biga', day: 1, service: true, weather: 'Clear', time: '09:00' }];

function world() {
  const f = fakeD1();
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben'], [CAT, 'Cat']]) {
    f.db.prepare('INSERT INTO players (steam_id, name, created, organizer) VALUES (?, ?, 0, ?)').run(s, n, s === ANN ? 1 : 0);
  }
  f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES ('Wales Afon Biga', '[]', 4800, 0, 'WelesS4HafrenSouthFullForward')").run();
  return f;
}

const call = async (env, path, me, body = null) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.2.4 public', 'X-ACR-Locked': '1' },
    ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await leaguesApi(req, env, url.pathname, url, me ? { steam_id: me, name: 'x', organizer: me === ANN ? 1 : 0 } : null, true, NOW);
  return { status: res.status, body: await res.json() };
};
const rally = (extra = {}) => ({ name: 'Secret rally', rally: 'Wales', car: 'Skoda Fabia RS Rally2', rules: {}, stages: STAGES,
  opens: NOW - H, closes: NOW + 48 * H, ...extra });

test('a hidden rally: on no list, no page without its code, joined by its code', async () => {
  const { env, db } = world();
  const made = await call(env, '/api/rallies', ANN, rally({ hidden: true }));
  assert.equal(made.status, 200);
  const l = db.prepare('SELECT public, unlisted, code FROM leagues WHERE id = ?').get(made.body.holder);
  assert.deepEqual([l.public, l.unlisted], [0, 1], 'hidden is private too');
  await call(env, '/api/rallies', ANN, rally({ name: 'Open rally' }));
  const list = (await call(env, '/api/leagues', BEN)).body;
  assert.deepEqual(list.rallies.map((r) => r.name), ['Open rally']);
  const annList = (await call(env, '/api/leagues', ANN)).body;
  assert.ok(annList.myRallies.some((r) => r.name === 'Secret rally'), 'its maker sees it as theirs');
  const benEvents = (await call(env, '/api/me/events', BEN)).body.events.map((e) => e.name);
  assert.ok(!benEvents.includes('Secret rally'), 'not in the app\'s events');
  const id = made.body.id;
  assert.equal((await call(env, `/api/events/${id}`, BEN)).status, 404);
  assert.equal((await call(env, `/api/events/${id}`, null)).status, 404);
  assert.equal((await call(env, `/api/events/${id}?code=${l.code}`, BEN)).status, 200, 'with its code');
  assert.equal((await call(env, `/api/events/${id}`, ANN)).body.league.hidden, true);
  const join = await call(env, '/api/leagues/join', BEN, { code: l.code });
  assert.deepEqual([join.status, join.body.joined, join.body.eventId], [200, true, id]);
  assert.ok((await call(env, '/api/me/events', BEN)).body.events.some((e) => e.name === 'Secret rally'), 'in: the app has it');
  assert.equal((await call(env, `/api/events/${id}`, BEN)).status, 200);
  assert.ok(!(await call(env, '/api/leagues', CAT)).body.rallies.some((r) => r.name === 'Secret rally'));
});

test('a hidden championship: on no list, its page its members\' and code holders\', its code lets a driver in', async () => {
  const { env, db } = world();
  const made = await call(env, '/api/leagues', ANN, { name: 'Secret Club', hidden: true });
  assert.equal(made.status, 200);
  const l = db.prepare('SELECT public, unlisted, code FROM leagues WHERE id = ?').get(made.body.id);
  assert.deepEqual([l.public, l.unlisted], [0, 1]);
  const open = await call(env, '/api/leagues', ANN, { name: 'Open Club' });
  const list = (await call(env, '/api/leagues', BEN)).body;
  assert.ok(![...list.public, ...list.private].some((x) => x.name === 'Secret Club'));
  assert.ok((await call(env, '/api/leagues', ANN)).body.mine.some((x) => x.name === 'Secret Club'), 'its owner\'s list');
  assert.equal((await call(env, `/api/leagues/${made.body.id}`, BEN)).status, 404);
  const own = (await call(env, `/api/leagues/${made.body.id}`, ANN)).body;
  assert.equal(own.hidden, true);
  assert.match(own.code, /^[A-Z0-9]{4}-[A-Z0-9]{4}$/, 'its staff get the invite');
  assert.equal((await call(env, `/api/leagues/${made.body.id}?code=${l.code}`, BEN)).status, 200);
  const join = await call(env, '/api/leagues/join', BEN, { code: l.code });
  assert.deepEqual([join.status, join.body.joined, join.body.kind], [200, true, 'league']);
  assert.equal((await call(env, `/api/leagues/${made.body.id}`, BEN)).status, 200, 'a member now');
  // an open championship's code still lets nobody in (0043), and its staff get no code
  const oc = db.prepare('SELECT code FROM leagues WHERE id = ?').get(open.body.id).code;
  assert.equal((await call(env, '/api/leagues/join', CAT, { code: oc })).status, 410);
  assert.equal((await call(env, `/api/leagues/${open.body.id}`, ANN)).body.code, undefined);
  // shown again from its settings: listed, private (asked to join) unless it says public
  assert.equal((await call(env, `/api/leagues/${made.body.id}/edit`, ANN, { hidden: false })).status, 200);
  const back = db.prepare('SELECT public, unlisted FROM leagues WHERE id = ?').get(made.body.id);
  assert.deepEqual([back.public, back.unlisted], [0, 0]);
  assert.ok((await call(env, '/api/leagues', CAT)).body.private.some((x) => x.name === 'Secret Club'));
});
