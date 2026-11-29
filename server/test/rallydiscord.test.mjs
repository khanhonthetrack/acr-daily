// A rally's own Discord posts (testers, 29 Nov 2026: "posts the standings at the end of a rally, like the championships'"):
// its maker connects a channel's webhook on the rally's page, and the cron posts its opening, the day before it closes and
// its final standings there, as a championship's. On a real SQLite (schema.sql) through a stand-in for D1.
import test from 'node:test';
import assert from 'node:assert/strict';
import { leagueDiscordTick, leaguesApi } from '../src/leaguesapi.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 10, 29, 18, 0);
const H = 3600000;
const [ANN, BEN] = [sid(1), sid(2)];
const HOOK = 'https://discord.com/api/webhooks/123456/abcdefTOKEN';
const STAGES = [{ track: 'Wales Afon Biga', day: 1, service: true, weather: 'Clear', time: '09:00' }];

function world() {
  const f = fakeD1();
  const { db } = f;
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben']]) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  db.prepare("INSERT INTO leagues (id, name, owner, public, code, created, kind) VALUES ('rally001', 'Ann''s Rally', ?, 1, 'CODE0001', 0, 'event')").run(ANN);
  db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES ('rally001', ?, 0, 'owner')").run(ANN);
  const id = db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created, hide)
    VALUES ('rally001', 'Ann''s Rally', 'Wales', 'Skoda Fabia RS Rally2', '{}', ?, ?, ?, 0, NULL)`).run(JSON.stringify(STAGES),
    NOW - 48 * H, NOW + 48 * H).lastInsertRowid;
  return { ...f, id };
}

function discord() {
  const posts = [];
  const fetchFn = async (u, o) => { posts.push({ url: u, body: JSON.parse(o.body) }); return new Response('{}', { status: 200 }); };
  return { posts, fetchFn };
}

const call = async (env, path, me, body, fetchFn, now = NOW) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: body ? 'POST' : 'GET', headers: { 'User-Agent': 'ACR-Daily/0.2.1 public' },
    ...(body ? { body: JSON.stringify(body) } : {}) });
  const res = await leaguesApi(req, env, url.pathname, url, me ? { steam_id: me, name: 'x' } : null, true, now, fetchFn);
  return { status: res.status, body: await res.json() };
};

test("a rally's maker connects its Discord; nobody else can, nor see it", async () => {
  const { env, id } = world();
  const d = discord();
  assert.equal((await call(env, `/api/events/${id}/discord`, BEN, { webhook: HOOK }, d.fetchFn)).status, 403);
  assert.equal((await call(env, `/api/events/${id}/discord`, ANN, { webhook: 'https://example.com/x' }, d.fetchFn)).status, 400);
  const r = await call(env, `/api/events/${id}/discord`, ANN, { webhook: HOOK }, d.fetchFn);
  assert.deepEqual(r.body, { discord: { set: true, hint: 'OKEN' } });
  assert.deepEqual((await call(env, `/api/events/${id}`, ANN, null, d.fetchFn)).body.league.discord, { set: true, hint: 'OKEN' });
  assert.equal((await call(env, `/api/events/${id}`, BEN, null, d.fetchFn)).body.league.discord, undefined, 'the webhook is the maker\'s');
  assert.equal((await call(env, `/api/events/${id}/discord`, ANN, { test: true }, d.fetchFn)).status, 200);
  assert.match(d.posts[0].body.embeds[0].description, /the rally's news/);
  assert.equal(d.posts[0].body.embeds[0].footer.text.includes('ACR Daily rallies'), true);
  assert.deepEqual((await call(env, `/api/events/${id}/discord`, ANN, { remove: true }, d.fetchFn)).body, { discord: { set: false } });
});

test('the cron posts its final standings once it has closed, linking the rally\'s page', async () => {
  const { env, db, id } = world();
  env.SITE_URL = 'https://acrdaily.com';
  const d = discord();
  await call(env, `/api/events/${id}/discord`, ANN, { webhook: HOOK }, d.fetchFn);
  await call(env, `/api/events/${id}/start`, BEN, { car: 'Skoda Fabia RS Rally2', at: NOW - 600000 }, d.fetchFn);
  await call(env, `/api/events/${id}/stage`, BEN, { no: 0, timeMs: 250000, penaltyMs: 0 }, d.fetchFn);
  // open (it opened 2 days ago, after the webhook was set: "is open")
  const first = await leagueDiscordTick(env, NOW, d.fetchFn);
  assert.deepEqual(first.map((x) => x.post), ['open']);
  assert.match(d.posts.at(-1).body.embeds[0].description, /RALLIES/);
  assert.equal(d.posts.at(-1).body.embeds[0].author.url, `https://acrdaily.com/e/${id}`);
  // closed, its grace for late results over: the results, once
  const later = NOW + 10 * 24 * H;
  const res = await leagueDiscordTick(env, later, d.fetchFn);
  assert.deepEqual(res.map((x) => x.post), ['results']);
  const e = d.posts.at(-1).body.embeds[0];
  assert.match(e.title, /^Results: Ann's Rally/);
  assert.match(e.description, /Ben/);
  assert.equal(e.footer.text.includes('ACR Daily rallies'), true);
  assert.deepEqual(await leagueDiscordTick(env, later + 60000, d.fetchFn), [], 'once');
  assert.ok(db.prepare('SELECT posted_results FROM league_events WHERE id = ?').get(id).posted_results);
});
