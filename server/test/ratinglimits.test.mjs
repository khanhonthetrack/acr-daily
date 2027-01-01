// A championship season's rating limits and its staff's exceptions (src/classlock.js, issue #137) through the real API on a real SQLite: the
// daily rating counts as a driver starts their first round, never again; the owner and admins let a driver in, or put one in another class.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { ratingField, ratingRefusal } from '../src/classlock.js';
import { describeSeason } from '../src/leagues.js';
import { leaguesApi } from '../src/leaguesapi.js';
import { CARS } from '../src/cars.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, NOW = Date.UTC(2027, 0, 11, 12, 0);
const [OWN, ANN, BEN, CAL] = [sid(1), sid(2), sid(3), sid(4)];
const NAMES = { [OWN]: 'Olga', [ANN]: 'Ann', [BEN]: 'Ben', [CAL]: 'Cal' };
const STAGE = { track: 'Alsace Obersteigen', day: 1, service: true, weather: 'Clear', time: '14:00' };
const SEASON = { name: 'Cup 2027', points: { table: [10, 8, 6], finisher: 1 }, power: [], drop: 0 };
const by = (cls) => CARS.filter((c) => c.cls === cls).map((c) => c.name);
const [A, B] = [...new Set(CARS.map((c) => c.cls))];

async function call(env, who, path, body = null, headers = {}) {
  const url = new URL(`https://acrdaily.com${path}`), h = { 'User-Agent': 'ACR-Daily/0.3.2 public', 'Content-Type': 'application/json', ...headers };
  const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body), headers: h } : { headers: h });
  const res = await leaguesApi(req, env, url.pathname, url, who ? { steam_id: who, name: NAMES[who] } : null, true, NOW);
  return { status: res.status, body: await res.json() };
}
const ok = async (p) => { const r = await p; assert.ok(r.status < 300, JSON.stringify(r.body)); return r.body; };
function setup(ratings = {}) {
  const f = fakeD1();
  for (const [s, n] of Object.entries(NAMES)) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  f.db.prepare("INSERT INTO leagues (id, name, owner, code, created) VALUES ('lg000001', 'Cup', ?, 'CODE2345', 0)").run(OWN);
  for (const s of Object.keys(NAMES)) f.db.prepare("INSERT INTO league_members (league_id, steam_id, joined) VALUES ('lg000001', ?, 0)").run(s);
  f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES ('Alsace Obersteigen', '[]', 5000, 0, 'AlsaceS4SaverneShort1Forward')").run();
  f.rate = (who, r) => { f.db.prepare('DELETE FROM ratings WHERE steam_id = ?').run(who);
    f.db.prepare('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, ?, 5, ?, 0)').run(who, r, r); };
  for (const [s, r] of Object.entries(ratings)) f.rate(s, r);
  f.round = (name, season, stages = [STAGE, STAGE]) => Number(f.db.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car, car_class,
      car_classes, rules, stages, opens, closes, created) VALUES ('lg000001', ?, ?, 'Alsace', NULL, ?, ?, '{}', ?, ?, ?, 0)`).run(season, name, A,
    JSON.stringify([A, B]), JSON.stringify(stages), NOW - H, NOW + 48 * H).lastInsertRowid);
  return f;
}
const season = (env, more) => ok(call(env, OWN, '/api/leagues/lg000001/seasons', { ...SEASON, ...more })).then((r) => r.id);
const seen = async (env, who, id, headers) => (await ok(call(env, who, '/api/me/events', null, headers))).events.find((e) => e.id === id);
const start = (env, who, id, car = by(A)[0]) => ok(call(env, who, `/api/events/${id}/start`, { car, at: NOW }));
const league = (env, who) => ok(call(env, who, '/api/leagues/lg000001'));

test('outside the limits: said before DRIVE, refused at the start, no entry made; in range and unrated drivers go', async () => {
  const { env, db, round } = setup({ [ANN]: 1620.4, [BEN]: 1400 }), se = await season(env, { ratingMin: '1400', ratingMax: 1600 }), r1 = round('One', se);
  const e = await seen(env, ANN, r1);
  assert.deepEqual([e.budget.canEnter, e.budget.kind], [false, 'rating']);
  assert.equal(e.budget.why, 'this season is for drivers rated 1400 to 1600, and your rating is 1620');
  assert.match((await seen(env, ANN, r1, { 'Accept-Language': 'de' })).budget.why, /Rating von 1400 bis 1600, dein Rating ist 1620/);
  const no = await start(env, ANN, r1);
  assert.deepEqual([no.status, no.budget], ['dnf', true]);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM league_entries').get().n, 0);
  const page = await ok(call(env, ANN, `/api/events/${r1}`));
  assert.deepEqual([page.ratingBar, page.season.ratingMin, page.season.ratingMax], [true, 1400, 1600]);
  assert.match(page.season.about, /daily rating of 1400 to 1600 when they start their first round/);
  for (const who of [BEN, CAL]) {
    assert.equal((await seen(env, who, r1)).budget, undefined);
    assert.equal((await start(env, who, r1)).started, true, NAMES[who]);
  }
});

test('looked at once: a rating that leaves the range later changes nothing, and limits set later don\'t put anybody out', async () => {
  const { env, db, rate, round } = setup({ [ANN]: 1580 }), se = await season(env, { ratingMax: 1600 }), r1 = round('One', se), r2 = round('Two', se);
  await start(env, ANN, r1);
  db.prepare("UPDATE league_entries SET status = 'dnf'").run();                    // (a DNF counts as taken part)
  rate(ANN, 1900);
  assert.equal((await seen(env, ANN, r2)).budget, undefined);
  assert.equal((await ok(call(env, ANN, `/api/events/${r2}`))).ratingBar, undefined);
  assert.equal((await start(env, ANN, r2)).started, true);
  const free = await season(env, { name: 'Free' }), f1 = round('F1', free), f2 = round('F2', free);
  await start(env, ANN, f1);
  await ok(call(env, OWN, `/api/seasons/${free}/edit`, { ...SEASON, name: 'Free', ratingMax: 1000 }));
  assert.equal((await start(env, ANN, f2)).started, true);
  assert.equal((await seen(env, BEN, f2)).budget.canEnter, false);
});

test('a shakedown is no first round, and can\'t be skipped into a season that is out of range', async () => {
  const { env, rate, round } = setup({ [ANN]: 1500, [BEN]: 1700 }), se = await season(env, { ratingMax: 1600 });
  const r1 = round('One', se, [{ ...STAGE, shakedown: true }, STAGE]), r2 = round('Two', se);
  await start(env, ANN, r1);                                                       // (on the shakedown)
  rate(ANN, 1700);
  assert.equal((await seen(env, ANN, r2)).budget.canEnter, false);
  const skip = await call(env, BEN, `/api/events/${r1}/skip`, { car: by(A)[0] });
  assert.equal(skip.status, 409);
  assert.match(skip.body.error, /rated 1600 or lower, and your rating is 1700/);
});

test('the staff let a driver in, and take it back; nobody else can', async () => {
  const { env, round } = setup({ [ANN]: 1900 }), se = await season(env, { ratingMax: 1600 }), r1 = round('One', se);
  const put = (who, body) => call(env, who, `/api/seasons/${se}/driver`, body);
  assert.equal((await put(ANN, { steamId: ANN, allow: true })).status, 403);
  assert.equal((await put(OWN, { steamId: sid(99), allow: true })).status, 404);
  assert.equal((await put(OWN, { steamId: ANN, cls: A })).status, 409, 'no fixed classes in this season');
  const row = async (who = OWN) => { const s = (await league(env, who)).seasons.find((x) => x.id === se); return s.staff && s.staff.drivers.find((d) => d.steamId === ANN); };
  assert.deepEqual(await row(), { steamId: ANN, rating: 1900, started: false, cls: null, put: null, allow: false, out: true });
  assert.equal(await row(ANN), undefined, 'for the staff alone');
  await ok(put(OWN, { steamId: ANN, allow: true }));
  assert.equal((await seen(env, ANN, r1)).budget, undefined);
  assert.equal((await row()).allow, true);
  await ok(put(OWN, { steamId: ANN, allow: false }));
  assert.equal((await seen(env, ANN, r1)).budget.canEnter, false);
  await ok(put(OWN, { steamId: ANN, allow: true }));
  assert.equal((await start(env, ANN, r1)).started, true);
  assert.equal((await row()).started, true);
});

test('the staff put a driver in another class: from the next round, and back to the first round\'s', async () => {
  const { env, db, round } = setup(), se = await season(env, { classLock: true }), r1 = round('One', se), r2 = round('Two', se);
  const put = (body) => call(env, OWN, `/api/seasons/${se}/driver`, { steamId: ANN, ...body });
  await start(env, ANN, r1, by(A)[0]);
  assert.equal((await put({ cls: 'No such class' })).status, 400);
  await ok(put({ cls: B }));
  const two = await seen(env, ANN, r2);
  assert.deepEqual([two.classLock, [...new Set(two.cars.map((c) => c.cls))]], [B, [B]]);
  assert.match((await start(env, ANN, r2, by(A)[0])).reason, new RegExp(`your class in this season is ${B}`));
  assert.equal(db.prepare('SELECT car FROM league_entries WHERE event_id = ?').get(r1).car, by(A)[0], 'the round driven: as it was');
  const S = (await league(env, OWN)).seasons.find((x) => x.id === se).staff, d = S.drivers.find((x) => x.steamId === ANN);
  assert.deepEqual([S.classes, d.cls, d.put], [[A, B].sort(), B, B]);
  await ok(put({ cls: null }));
  assert.equal((await seen(env, ANN, r2)).classLock, A);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM league_season_drivers').get().n, 0);
  await ok(put({ cls: B }));
  assert.equal((await start(env, ANN, r2, by(B)[0])).started, true);
  await ok(put({ steamId: BEN, cls: B }));
  assert.equal((await seen(env, BEN, r2)).classLock, B, 'before their first round too');
});

test('the form: whole numbers, either end, kept when not sent; gone with the season', async () => {
  assert.deepEqual(ratingField({}), { keep: true });
  assert.deepEqual(ratingField({ ratingMin: '', ratingMax: '1600' }), { min: null, max: 1600 });
  for (const b of [{ ratingMin: 1.5 }, { ratingMin: -1 }, { ratingMax: 'x' }, { ratingMax: 9999 }, { ratingMin: 1600, ratingMax: 1400 }]) assert.ok(ratingField(b).error, JSON.stringify(b));
  assert.deepEqual([ratingRefusal(1500, null, null), ratingRefusal(null, 1499, null).error], [null, 'this season is for drivers rated 1499 or lower, and your rating is 1500']);
  assert.equal(ratingRefusal(0, 0, 0), null);
  const { env, db } = setup(), se = await season(env, { ratingMin: 1400, classLock: true });
  await ok(call(env, OWN, `/api/seasons/${se}/edit`, SEASON));
  assert.equal(db.prepare('SELECT rating_min AS n FROM league_seasons').get().n, 1400);
  await ok(call(env, OWN, `/api/seasons/${se}/driver`, { steamId: ANN, allow: true }));
  await ok(call(env, OWN, `/api/seasons/${se}/edit`, { ...SEASON, ratingMin: '', ratingMax: '' }));
  assert.equal(db.prepare('SELECT rating_min AS n FROM league_seasons').get().n, null);
  await ok(call(env, OWN, `/api/seasons/${se}/delete`, {}));
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM league_season_drivers').get().n, 0);
  assert.doesNotMatch(describeSeason({ points: SEASON.points, power: [], drop: 0 }), /rating/);
});

test('the migration gives what the schema has; before it a season still opens', async () => {
  const cols = (d, t) => d.prepare(`SELECT name, type, "notnull", pk FROM pragma_table_info('${t}')`).all();
  const { env, db, round } = setup(), old = new DatabaseSync(':memory:');
  old.exec('CREATE TABLE league_seasons (id INTEGER PRIMARY KEY AUTOINCREMENT, league_id TEXT NOT NULL, name TEXT NOT NULL, points TEXT NOT NULL, power TEXT NOT NULL, drop_worst INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL, team_champ TEXT, budget TEXT, class_lock INTEGER NOT NULL DEFAULT 0)');
  old.exec(readFileSync(new URL('../migrations/0134_rating_limits.sql', import.meta.url), 'utf8'));
  for (const t of ['league_seasons', 'league_season_drivers']) assert.deepEqual(cols(old, t), cols(db, t), t);
  const se = await season(env, {}), r1 = round('One', se);
  db.exec('DROP TABLE league_season_drivers');
  assert.ok(await seen(env, ANN, r1));
});

test('the question stays on indexes: a driver\'s entries by event, never a scan of all', () => {
  const { db } = setup(), src = readFileSync(new URL('../src/classlock.js', import.meta.url), 'utf8');
  const sql = src.match(/const \{ results \} = await env\.DB\.prepare\(`(SELECT s\.id AS season_id[\s\S]*?)`\)/)[1];
  const plan = db.prepare('EXPLAIN QUERY PLAN ' + sql).all().map((r) => r.detail);
  assert.ok(!plan.some((p) => /^SCAN (x|e|d|s)\b/.test(p)), plan.join('\n'));
});
