// The looks that asked the database one question after the other ("D1 DB is overloaded", 1 Jan 2027: it refuses by the number of calls), through the
// worker itself: how many calls each makes now, and that its answer still has everything. node --test test/fewcalls.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import worker from '../src/index.js';
import { CARS } from '../src/cars.js';
import { clearMods } from '../src/modset.js';
import { budgetAsks } from '../src/teambudget.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, DAY = 24 * H, NOW = Date.UTC(2027, 0, 6, 18), WEEK = '2027-01-04';     // (a Wednesday)
const [ANN, BEN, CAT] = [sid(1), sid(2), sid(3)], TOKEN = { [ANN]: 'a'.repeat(64), [BEN]: 'b'.repeat(64) };
const R4 = CARS.find((c) => c.cls === 'Rally4').name, R2 = CARS.find((c) => c.cls === 'Rally2/R5').name;
const BUSY = 'D1_ERROR: D1 DB is overloaded. Requests queued for too long.';

/** A database with three drivers, Cloudflare's copies (kept) and the clock (on(ms): later). look(path, who): the answer, and in `calls` what it took. */
async function world(t) {
  const kept = new Map(), had = globalThis.caches, old = (x) => Date.now() - x.at >= 1000 * +/max-age=(\d+)/.exec(x.r.headers.get('Cache-Control'))[1];
  globalThis.caches = { default: { match: async (k) => (kept.has(k) && !old(kept.get(k)) ? kept.get(k).r.clone() : undefined),
    put: async (k, r) => { kept.set(k, { r, at: Date.now() }); }, delete: async (k) => kept.delete(k) } };
  t.after(() => { globalThis.caches = had; clearMods(); });
  t.mock.timers.enable({ apis: ['Date'], now: NOW });
  clearMods();
  const f = fakeD1({ ADMIN_KEY: 'k'.repeat(32), SITE_URL: 'https://acrdaily.com', TIME_TRIAL_FROM: '2026-11-09', CREDITS_FROM: '2026-10-12', HIDDEN_MIN_APP: '0.0.25' });
  const put = (table, r) => Number(f.db.prepare(`INSERT INTO ${table} (${Object.keys(r).join(',')}) VALUES (${Object.keys(r).map(() => '?').join(',')})`).run(...Object.values(r)).lastInsertRowid);
  for (const [s, name] of [[ANN, 'Ann'], [BEN, 'Ben'], [CAT, 'Cat']]) put('players', { steam_id: s, name, created: 0 });
  for (const [s, k] of Object.entries(TOKEN)) put('sessions', { token_hash: createHash('sha256').update(k).digest('hex'), steam_id: s, created: 0 });
  const w = { ...f, put, kept, calls: 0, on: (ms) => t.mock.timers.tick(ms), refuse() { f.env.DB = { prepare: () => { throw new Error(BUSY); }, batch: () => { throw new Error(BUSY); } }; },
    async ask(path, who, { ua = 'ACR-Daily/0.3.2 public', headers = {}, body } = {}) {
      const q = f.count.queries;
      const r = await worker.fetch(new Request('https://acrdaily.com' + path, { method: body ? 'POST' : 'GET', ...(body ? { body: JSON.stringify(body) } : {}),
        headers: { 'User-Agent': ua, 'X-ACR-Legs': '1', ...(who ? { Authorization: `Bearer ${TOKEN[who]}` } : {}), ...headers } }), f.env, { waitUntil() {} });
      w.calls = f.count.queries - q;
      return { status: r.status, data: await r.json() };
    },
    async look(...a) { const r = await w.ask(...a); assert.equal(r.status, 200, JSON.stringify(r.data)); return r.data; } };
  return w;
}
const ROUTE = [[0, 0], [9, 9]];
const road = (w, track, stage_id) => { w.put('routes', { track, points: JSON.stringify(ROUTE), length: 6000, updated: 0, stage_id }); w.put('pool', { track, car: '*' }); };

test('a driver\'s events: a championship\'s with its team budget and class lock, a hidden one, 1V1, nations cup, team match and career, in two calls', async (t) => {
  const w = await world(t), { put } = w;
  road(w, 'Wales Afon Biga', 'WelesS3AfonBigaFullForward');
  const league = (id, kind, more = {}) => { put('leagues', { id, name: id, owner: CAT, code: id, created: 0, kind, ...more }); for (const s of [ANN, BEN]) put('league_members', { league_id: id, steam_id: s, joined: 0 }); };
  const event = (league_id, name, more = {}) => put('league_events', { league_id, name, rally: 'Wales', car_class: 'Rally4', rules: '{}', opens: NOW - H, closes: NOW + DAY, created: 0,
    stages: JSON.stringify([{ track: 'Wales Afon Biga', day: 1, service: true, weather: 'Clear', time: '09:00' }, { track: 'Wales Afon Biga', day: 1, service: true, weather: 'Clear', time: '12:00' }]), ...more });
  put('teams', { id: 'tB', name: 'Bravo', tag: 'BRV', tag_key: 'brv', color: '#123456', captain: BEN, code: 'tB', created: 0, tag_fmt: '$f00BRV' });
  put('teams', { id: 'tA', name: 'Alpha', tag: 'ALF', tag_key: 'alf', color: '#abcdef', captain: ANN, code: 'tA', created: 0 });
  put('team_members', { steam_id: BEN, team_id: 'tB', joined: 0 });
  // a championship whose entries a team pays, each driver in one class: Ann has driven a round for the Reds, in a Rally4
  league('champ001', 'league', { teams: '{"source":"league","pick":"admins","max":5}' });
  const red = put('league_teams', { league_id: 'champ001', name: 'Red', tag: 'RED', color: '#f00', created: 0 }), blue = put('league_teams', { league_id: 'champ001', name: 'Blue', color: '#00f', created: 0 });
  w.db.prepare('UPDATE league_members SET team_id = ? WHERE league_id = ? AND steam_id = ?').run(red, 'champ001', ANN);
  const season_id = put('league_seasons', { league_id: 'champ001', name: 'S', points: '{}', power: '[]', created: 0, budget: '{"start":1000,"fee":400,"perMin":10}', class_lock: 1 });
  const both = { season_id, car_class: null, car_classes: '["Rally2/R5","Rally4"]' }, one = event('champ001', 'One', both), two = event('champ001', 'Two', both);
  put('league_entries', { event_id: one, steam_id: ANN, car: R4, status: 'running', done: 1, on_stage: 1, total_ms: 300000, started: NOW - H, updated: NOW, app_version: '0.3.2', team_id: red, car_state: '{"no":0}' });
  for (const [team_id, credits, kind, event_id, steam_id] of [[red, -400, 'entry', one, ANN], [red, -250, 'repair', one, ANN], [blue, 5000, 'adjust', null, null]]) put('league_budget', { season_id, team_id, kind, credits, event_id, steam_id, stage_no: kind === 'entry' ? -1 : 0, created: 0 });
  const secret = event('champ001', 'Secret', { hide: '{"stages":true,"weather":true}' });
  // a 1V1 against Ben, a nations cup's match for Germany, a team match
  league('duel0001', 'h2h'); const duel = event('duel0001', 'Duel', { only_ids: JSON.stringify([ANN, BEN]) });
  league('cup00001', 'cup'); const cup = event('cup00001', 'Match', { only_ids: JSON.stringify([ANN, BEN, CAT]) });
  put('cup_entries', { cup_id: 'cup00001', steam_id: ANN, fee: 0, joined: 0, nation: 'de' });
  put('cup_matches', { cup_id: 'cup00001', round: 1, slot: 0, a: 'fr', b: 'de', event_id: cup });
  league('teams001', 'th2h'); const teams = event('teams001', 'Teams', { only_ids: JSON.stringify([ANN, BEN]) });
  for (const [team_id, steam_id] of [['tA', ANN], ['tB', BEN]]) put('team_lineups', { event_id: teams, team_id, steam_id, at: 0 });
  // CAREER: a round in the car she races, a side event in the best of her historic ones, and the preseason in the car lent for it
  league('career01', 'league'); const side = 'Lancia Delta HF Integrale Evo', idOf = (name) => CARS.find((c) => c.name === name).id;
  const car = (name, more = {}) => put('career_cars', { steam_id: ANN, car: idOf(name), source: 'new', bought: 1, ...more });
  const races = car(R4, { condition: '{"Engine":80}' }), lent = car(R4, { source: 'preseason', condition: '{"Engine":44}' });
  car(side, { source: 'rent', bought: 9 }); car(side, { listed: 1 }); car(side, { gone: 1 }); const own = car(side);
  put('career_drivers', { steam_id: ANN, champ: 'rookie-m', car_id: races, started: 0, updated: 0 });
  put('career_ledger', { steam_id: ANN, season: 0, kind: 'adjust', amount: 20000, created: 0 });
  put('career_auctions', { car_id: 1, seller: 'house', lo: 1, hi: 2, start: 1, closes: NOW + H, state: 'open', top: 1500, top_sid: ANN, created: 0 });
  const rounds = [['round', null], ['side', 'test'], ['preseason', null]].map(([kind, s], i) => {
    const id = event('career01', kind, kind === 'side' ? { car: side, car_class: null } : {});
    put('career_rounds', { event_id: id, kind, side: s, season: 0, tier: 'rookie', champ: 'rookie-m', no: i, created: 0 });
    return id;
  });
  put('career_results', { event_id: rounds[2], steam_id: ANN, champ: 'rookie-m', started: 1, car_id: lent });

  await w.look('/api/me/events', ANN);                    // (the stages' and the driver's copies made: src/cache.js, index.js playerFrom)
  const { events } = await w.look('/api/me/events', ANN), of = (id) => events.find((e) => e.id === id);
  assert.ok(w.calls <= 2, `${w.calls} calls`);
  assert.equal(events.length, 9);
  assert.deepEqual(of(one).budget, { seasonId: season_id, teamId: red, team: { id: red, name: 'Red', tag: 'RED' }, balance: 350, fee: 400, perMin: 10, minutes: 35, paid: true, canEnter: true, why: null });
  assert.deepEqual([of(one).entry.done, of(one).entry.onStage, of(one).entry.carState], [1, 1, { no: 0 }]);
  assert.deepEqual([of(two).budget.canEnter, of(two).budget.paid, of(two).entry], [false, false, null]);
  assert.match(of(two).budget.why, /350 credits left/);
  assert.deepEqual([of(two).classLock, [...new Set(of(two).cars.map((c) => c.cls))], of(one).classLock], ['Rally4', ['Rally4'], undefined]);
  assert.ok(of(secret).hidden);
  assert.doesNotMatch(JSON.stringify(of(secret)), /Afon Biga/);
  assert.deepEqual(of(duel).opponent, { steamId: BEN, name: 'Ben', team: { tag: 'BRV', color: '#123456', tagFmt: '$f00BRV' } });
  assert.deepEqual([of(cup).opponent, of(cup).nationMatch], [{ steamId: null, name: 'France' }, { mine: 'Germany', other: 'France', mineCode: 'de', otherCode: 'fr' }]);
  assert.deepEqual(of(teams).teamMatch, { kind: 'th2h', mine: { id: 'tA', name: 'Alpha', tag: 'ALF', color: '#abcdef' }, other: { id: 'tB', name: 'Bravo', tag: 'BRV', color: '#123456' } });
  assert.deepEqual(rounds.map((id) => of(id).career.careerCarId), [races, own, lent]);
  assert.deepEqual(rounds.map((id) => [of(id).budget.balance, of(id).budget.money, of(id).budget.paid]), [[18500, 20000, false], [18500, 20000, false], [18500, 20000, true]]);
  assert.deepEqual(of(rounds[2]).career.condition, { Engine: 44 });

  // a hidden one shown to her (reveal), and Ben's own: none of Ann's in it
  put('event_reveals', { event_id: secret, steam_id: ANN, at: 0 });
  assert.match(JSON.stringify((await w.look('/api/me/events', ANN)).events.find((e) => e.id === secret).stages), /Afon Biga/);
  const bens = (await w.look('/api/me/events', BEN)).events;
  assert.deepEqual(bens.filter((e) => e.entry || e.career || e.classLock), []);
  assert.deepEqual([bens.find((e) => e.id === one).budget.teamId, bens.find((e) => e.id === duel).opponent], [null, { steamId: ANN, name: 'Ann' }]);
  // the fee's row is found by its index, not by reading every team's ledger
  const paid = budgetAsks(w.env, ANN, [{ id: one, league_id: 'champ001', season_id }]).budgetPaid;
  assert.match(w.db.prepare('EXPLAIN QUERY PLAN ' + paid.sql).all(...paid.args).map((r) => r.detail).join(), /league_budget_once/);
  // a database without the class lock yet (migrations 0127 and 0134): the list all the same, no locks; any other missing column is an error as before
  const before = (await w.look('/api/me/events', ANN)).events;
  w.db.exec('DROP TABLE league_season_drivers; ALTER TABLE league_seasons DROP COLUMN class_lock; ALTER TABLE league_seasons DROP COLUMN rating_min');
  const less = (await w.look('/api/me/events', ANN)).events;
  assert.deepEqual(less.filter((e) => e.id !== two), before.filter((e) => e.id !== two));
  assert.deepEqual([less.find((e) => e.id === two).classLock, less.find((e) => e.id === two).budget], [undefined, of(two).budget]);
  w.db.exec('ALTER TABLE event_reveals RENAME COLUMN steam_id TO later');
  t.mock.method(console, 'error', () => {});
  assert.equal((await w.ask('/api/me/events', ANN)).status, 500);
});

test('DOWNLOADS: signed out no call while the copies are fresh; signed in one for my stars and my mods, which nobody else is sent', async (t) => {
  const w = await world(t), { put } = w;
  put('item_stars', { item: 'uzu', votes: 2, stars_sum: 9 });
  put('item_votes', { item: 'uzu', steam_id: ANN, stars: 5, created: 0 });
  const stages = '[{"stageId":"OwnForward","name":"Own","length":900}]', file = { link: 'https://x.test/a.pak', file_name: 'a.pak', file_size: 9, sha256: 'a'.repeat(64) };
  const id = put('mods', { steam_id: ANN, kind: 'track', title: 'Ann\'s road', author: 'A', version: '1', location: 'Poland', surface: 'Gravel', description: 'about', stages, status: 'testing', created: 0, updated: 0, ...file });
  const items = (d) => JSON.stringify(d.categories).includes('Ann\'s road');
  await w.look('/api/community', null);
  const out = await w.look('/api/community', null);
  assert.equal(w.calls, 0);
  assert.deepEqual([out.ratings, items(out)], [{ uzu: { votes: 2, stars: 4.5 } }, false]);
  await w.look('/api/community', BEN);
  const ben = await w.look('/api/community', BEN);
  assert.ok(w.calls <= 1, `${w.calls} calls`);
  assert.deepEqual([ben.ratings, items(ben)], [out.ratings, false]);
  await w.look('/api/community', ANN);
  const ann = await w.look('/api/community', ANN);
  assert.ok(w.calls <= 2, `${w.calls} calls`);             // (one more for a mod still to be driven: its runs)
  assert.deepEqual([ann.ratings, items(ann)], [{ uzu: { votes: 2, stars: 4.5, mine: 5 } }, true]);
  for (const [k, { r }] of w.kept) if (!k.includes('/player/')) assert.doesNotMatch(await r.clone().text(), /mine|Ann's road|7656119/, k);
  // (a database without the stars' tables: no stars, the mods all the same)
  w.db.exec('ALTER TABLE item_votes RENAME TO later');
  const less = await w.look('/api/community', ANN);
  assert.deepEqual([less.ratings, items(less)], [{ uzu: { votes: 2, stars: 4.5 } }, true]);
  assert.ok(id);
});

test('the dailies: picked as they were, one call for both, none while the copy is fresh; the last ones while the database refuses; the admin\'s at once', async (t) => {
  const w = await world(t), { put } = w;
  for (const [track, id] of [['Wales Afon Biga', 'WelesS3AfonBigaFullForward'], ['Wales Hafren South', 'WelesS4HafrenSouthFullForward']]) road(w, track, id);
  const picked = (await w.look('/api/challenges/today', null)).challenges, rows = w.db.prepare('SELECT slot, track, car FROM schedule WHERE date = ? ORDER BY slot').all('2027-01-06');
  assert.equal(rows.length, 2);
  assert.deepEqual(picked.map((c) => [c.slot, c.track, c.car]), rows.map((r) => [r.slot, r.track, r.car]));
  w.kept.clear();
  w.db.prepare('UPDATE schedule SET set_by = ? WHERE slot = 1').run(BEN);
  const first = await w.look('/api/challenges/today', null);
  assert.equal(w.calls, 1);
  assert.deepEqual(first.challenges[0].setBy, { steamId: BEN, name: 'Ben' });
  assert.deepEqual([first.challenges[1].lengthM, first.challenges[1].route], [6000, ROUTE]);
  assert.deepEqual(first, { date: '2027-01-06', challenges: picked.map((c, i) => (i ? c : { ...c, setBy: { steamId: BEN, name: 'Ben' } })) });
  assert.deepEqual([await w.look('/api/challenges?date=2027-01-06', null), w.calls], [first, 0]);
  // another track put in by the admin is there with the next look
  const other = { date: '2027-01-06', slot: 2, track: picked[1].track === 'Wales Afon Biga' ? 'Wales Hafren South' : 'Wales Afon Biga', car: R4 };
  assert.equal((await w.ask('/api/admin/schedule', null, { body: other, headers: { Authorization: 'Bearer ' + 'k'.repeat(32) } })).status, 200);
  const now = await w.look('/api/challenges/today', null);
  assert.equal(now.challenges[1].track, other.track);
  w.on(10 * 60000);
  t.mock.method(console, 'error', () => {});
  const db = w.env.DB;
  w.refuse();
  assert.deepEqual(await w.look('/api/challenges/today', null), now);
  w.on(H);
  assert.ok((await w.ask('/api/challenges/today', null)).status >= 500);
  w.env.DB = db;
  assert.equal((await w.ask('/api/challenges?date=2027-01-07', null)).status, 403);
});

test('the time trial: the week, my times, the private ones an app may see and the community ones, in one call', async (t) => {
  const w = await world(t), { put } = w;
  for (const [track, id] of [['Wales Afon Biga', 'WelesS3AfonBigaFullForward'], ['Wales Hafren South', 'WelesS4HafrenSouthFullForward'], ['Wales Hafren North', 'WelesS5HafrenNorthFullForward']]) road(w, track, id);
  const first = await w.look('/api/tt', ANN);                // (the week's first look picks its stages)
  assert.deepEqual(first.stages.map((s) => s.track), w.db.prepare('SELECT track FROM tt_schedule WHERE week = ? ORDER BY slot').all(WEEK).map((r) => r.track));
  assert.equal(first.stages.length, 2);
  const run = (week, slot, steam_id, total_ms, status = 'finished') => put('tt_runs', { week, slot, steam_id, track: 't', car: 'c', status, total_ms, created: 0 });
  run(WEEK, 2, ANN, 222000); run(WEEK, 2, ANN, 211000); run(WEEK, 2, ANN, 99000, 'rejected'); run(WEEK, 2, BEN, 200000);
  put('tt_entries', { week: WEEK, slot: 2, steam_id: BEN, fee: 200, created: 0 });
  // three pages: one for a newer app, one listed and open, one listed and over before that opened
  const page = (key, slot, starts_at, ends_at, more = {}) => { put('tt_private', { slot, page: key, title: key, starts_at, ends_at, created: 0, ...more }); put('tt_schedule', { week: key, slot, track: 'Wales Hafren North', car: R2, weather: 'Clear', time: '09:00' }); };
  page('p-newer00000', 3, NOW - H, NOW + H, { min_app: '0.9.0' });
  page('p-open000000', 4, NOW - 2 * DAY, NOW + DAY, { listed: 1 });
  page('p-before0000', 5, NOW - 9 * DAY, NOW - 3 * DAY, { listed: 1 });
  page('p-later00000', 6, NOW - 9 * DAY, NOW - DAY, { listed: 1 });
  run('p-open000000', 4, ANN, 180000);
  const mine = await w.look('/api/tt', ANN);
  assert.ok(w.calls <= 1, `${w.calls} calls`);
  assert.deepEqual(mine.stages.map((s) => s.me), [1, 2].map((slot) => ({ entered: slot === 1 ? mine.stages[0].me.entered : mine.stages[1].me.entered, bestMs: slot === 2 ? 211000 : null, runs: slot === 2 ? 2 : 0 })));
  assert.deepEqual([mine.stages[1].entrants, mine.stages[1].pot, mine.stages[1].lengthM, mine.stages[1].route], [1, 200, 6000, ROUTE]);
  assert.deepEqual(mine.private.map((s) => [s.slot, s.page, s.me, s.route]), [[4, '/tt/p/open000000', { entered: true, bestMs: 180000, runs: 1 }, ROUTE]]);
  assert.deepEqual([mine.also.map((a) => a.page), mine.commPrev], [['/tt/p/open000000'], '/tt/p/before0000']);
  await w.look('/api/tt', ANN, { ua: 'ACR-Daily/0.9.0 public' }).then((d) => assert.deepEqual(d.private.map((s) => s.slot), [3, 4]));
  const web = await w.look('/api/tt?lite=1', null, { ua: 'a browser' });
  assert.ok(w.calls <= 1, `${w.calls} calls`);
  assert.deepEqual([web.signedIn, web.private, web.stages[1].me, web.stages[1].route, web.stages[1].lengthM], [false, undefined, undefined, undefined, 6000]);
});
