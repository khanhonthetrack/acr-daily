// 1 January 2027, 01:00 UTC (the user, 22 Dec 2026): the Warm-Up settled, everyone in the world ranking in a career and
// placed by it, their money, groups and rivals, Rally 1 open: by the cron alone, within the free plan's 50 queries a run.
// Then a whole season of it, ended.
import assert from 'node:assert/strict';
import test from 'node:test';
import { careerAlone, careerApi, careerDue, careerTick } from '../src/career.js';
import worker from '../src/index.js';
import { CAREER, PRESEASON, rallyWindow, seasonByIndex, START_MONEY, offSeasonOf } from '../src/careerdata.js';
import { rankingPage } from '../src/rating.js';
import { MENU_NAMES } from '../src/stages.js';
import { fakeD1, sid } from './faked1.mjs';

const MIN = 60000, H = 60 * MIN, DAY = 24 * H;
const RALLY_OF = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
const N = 1113;
function world() {
  const f = fakeD1();
  for (const [id, name] of Object.entries(MENU_NAMES)) {
    f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, '[]', 6000, 0, ?)").run(`${RALLY_OF[id.match(/^[A-Z][a-z]+(?:Carlo)?/)[0]]} ${name}`, id);
  }
  for (let i = 0; i < N; i++) {
    f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), `Driver ${i}`);
    f.db.prepare('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, ?, ?, 0, 0)').run(sid(i), 4600 - Math.floor(i / 2) * 5, 10 + (i % 7));
  }
  return f;
}
const api = async (env, who, now, path = '/api/career', body = null) => {
  const url = new URL(`https://acrdaily.com${path}`);
  const res = await careerApi(new Request(url, body ? { method: 'POST', body: JSON.stringify(body) } : {}), env, url.pathname, url, who ? { steam_id: who, name: who } : null, true, now,
    { json: (o, status = 200) => Response.json(o, { status }), err: (e, status = 400) => Response.json({ error: e }, { status }) });
  const b = await res.json();
  assert.ok(res.status < 300, JSON.stringify(b));
  return b;
};

test('the cron at the opening: every ten minutes, every five in its first hour, the first at 01:00 itself', () => {
  const at = (m) => careerDue({}, CAREER.opens + m * MIN);
  assert.deepEqual([-10, -5, 0, 5, 10, 55, 60, 65].map(at), [false, true, true, true, true, true, false, true]);
});

test('the opening has a cron run to itself: the 50 queries of a run are shared by all its jobs', async () => {
  const at = (m) => careerAlone({}, CAREER.opens + m * MIN);
  assert.deepEqual([-60, -55, -45, -35, -25, -15, -5, 0, 5, 10, 15, 25, 60, 65].map(at),
    [false, true, false, true, false, true, false, true, true, false, false, true, false, false]);
  const tue = Date.UTC(2027, 0, 26);
  assert.deepEqual([5, 15, 25, 35, 45, 65, 125].map((m) => careerAlone({}, tue + m * MIN)), [true, false, true, false, true, true, false]);
  assert.equal(careerAlone({}, tue + DAY + 5 * MIN), false, 'an ordinary day: with the others');
  const f = world();
  Object.assign(f.env, { CAREER_FROM: '2026-12-21' });
  const run = async (t) => {
    const w = [], q = f.count.queries;
    await worker.scheduled({ scheduledTime: t }, f.env, { waitUntil: (p) => w.push(p) });
    await Promise.all(w);
    return f.count.queries - q;
  };
  await careerTick(f.env, CAREER.opens - 15 * MIN);
  const n = await run(CAREER.opens);
  assert.ok(n <= 45, `${n} queries`);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM career_drivers').get().n, N, 'everyone dealt by that one run');
});

test('1 January 2027 by the cron alone, with every ranked driver; then the season ended', async () => {
  const { env, db, count } = world();
  const one = (q, ...a) => db.prepare(q).get(...a);
  const start = Date.UTC(2026, 11, 31, 22, 0);
  // a banned driver at the top of the ratings; one with no rating, one from the middle, who looked at CAREER before
  db.prepare('UPDATE players SET banned = 1 WHERE steam_id = ?').run(sid(0));
  db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(5000), 'Unranked');
  let o = await api(env, sid(5000), start);
  assert.deepEqual([o.started, o.me.money, o.epoch], [true, 0, CAREER.opens], 'a career by itself, no money before the season');
  await api(env, sid(700), start);
  await api(env, sid(700), start + 1);
  assert.equal(one("SELECT COUNT(*) AS n FROM career_news WHERE steam_id = ? AND kind = 'career'", sid(700)).n, 1, 'begun once');
  let worst = 0, first = null;
  for (let t = start; t < CAREER.opens + 3 * H; t += 5 * MIN) {
    if (!careerDue(env, t)) continue;
    const q = count.queries, at = performance.now();
    const r = await careerTick(env, t);
    worst = Math.max(worst, count.queries - q);
    if (t === CAREER.opens) { first = r; assert.ok(performance.now() - at < 3000); }
    if (t < CAREER.opens) assert.equal(one('SELECT COUNT(*) AS n FROM career_drivers').n, 2, 'nobody placed early');
  }
  assert.ok(worst <= 40, `${worst} queries a run at most`);
  assert.equal(first.dealt, true, 'dealt at 01:00');
  assert.ok(one("SELECT settled FROM career_rounds WHERE kind = 'preseason'").settled < CAREER.opens, 'the Warm-Up settled before it');
  // the ranking page's own order, tier by tier
  const order = [];
  for (let page = 1; page <= 12; page++) order.push(...(await rankingPage(env, { page })).rows.map((r) => r.steamId));
  const champ = new Map(db.prepare('SELECT steam_id, champ FROM career_drivers').all().map((r) => [r.steam_id, r.champ]));
  const want = (i) => (i < 30 ? 'world-m' : i < 90 ? 'continental-m' : i < 210 ? 'national-m' : i < 450 ? 'club-m' : 'rookie-m');
  assert.equal(order.length, N - 1);
  assert.ok(order.every((s, i) => champ.get(s) === want(i)));
  assert.equal(champ.get(sid(5000)), 'rookie-m');
  assert.equal(champ.has(sid(0)), false, 'a banned driver has none');
  assert.equal(champ.size, N);
  assert.equal(one('SELECT COUNT(*) AS n FROM league_members').n, N, 'each in one championship');
  assert.equal(one('SELECT COUNT(*) AS n FROM career_drivers WHERE grp IS NULL').n, 0);
  assert.ok(one('SELECT MAX(n) AS n FROM (SELECT COUNT(*) AS n FROM career_drivers WHERE champ <> \'rookie-m\' GROUP BY champ, grp)').n <= 30);
  assert.equal(one('SELECT COUNT(DISTINCT grp) AS n FROM career_drivers WHERE champ = \'rookie-m\'').n, 1, 'all Rookies in one group');
  const money = (s) => one('SELECT SUM(amount) AS m FROM career_ledger WHERE steam_id = ?', s).m;
  assert.deepEqual([money(order[0]), money(order[89]), money(order[449]), money(order[450]), money(sid(5000))],
    [START_MONEY.world, START_MONEY.continental, START_MONEY.club, START_MONEY.rookie, START_MONEY.rookie]);
  assert.match(one("SELECT text FROM career_news WHERE steam_id = ? AND kind = 'career'", order[0]).text, /number 1 in the daily ranking, so you drive in the World Rally Series, with €556,000/);
  // all the season's rallies made, none open before Tuesday 5 January; what a World driver sees, one who never opened CAREER
  assert.equal(one("SELECT COUNT(*) AS n FROM career_rounds WHERE kind = 'round'").n, 25);
  const q = count.queries;
  o = await api(env, order[0], CAREER.opens + 2 * H);
  assert.ok(count.queries - q <= 50, `${count.queries - q}`);
  assert.deepEqual([o.me.champ, o.me.money, o.round, o.season.rally, o.season.next.no, o.season.next.opens, o.racing, o.standings.length, o.season.week],
    ['world-m', START_MONEY.world, null, null, 1, CAREER.epoch, CAREER.epoch, 30, 1]);
  assert.equal(o.sponsor.offers.length, 3);
  assert.equal(o.press.open.length, 0);
  assert.ok(o.auction.lots.length >= 15, 'the house has its lots from the first day');
  assert.equal((await api(env, order[0], CAREER.epoch - 1)).round, null);
  o = await api(env, order[0], CAREER.epoch);
  assert.deepEqual([o.round.no, o.round.rally, o.round.status, o.round.stages], [1, 'Monte Carlo', 'open', 20]);
  // the season's end: a thousand drivers who drove nothing, a championship a run
  const s = seasonByIndex(0), end = offSeasonOf(s).opens;
  assert.ok(rallyWindow(s, 5).closes <= end);
  worst = 0;
  let r, runs = 0;
  for (let t = end + H; runs < 60; t += 10 * MIN, runs++) {
    const q1 = count.queries;
    r = await careerTick(env, t);
    worst = Math.max(worst, count.queries - q1);
    if (one("SELECT 1 AS x FROM career_marks WHERE key = 'media:1'")) break;
  }
  assert.ok(worst <= 40, `${worst} queries a run at most`);
  assert.equal(one('SELECT COUNT(*) AS n FROM career_seasons WHERE season = 0').n, N);
  assert.equal(one("SELECT COUNT(*) AS n FROM career_seasons WHERE outcome = 'up'").n, 0, 'nobody up without a rally');
  assert.equal(one("SELECT COUNT(*) AS n FROM career_drivers WHERE champ = 'world-m'").n, 0, 'no rally driven: down');
  assert.equal(one("SELECT COUNT(*) AS n FROM career_press WHERE ref = 'media:1'").n, N);
  // the next season's groups
  await careerTick(env, seasonByIndex(1).starts + 5 * MIN);
  assert.equal(one('SELECT COUNT(*) AS n FROM career_drivers WHERE grp IS NULL').n, 0);
  assert.ok(PRESEASON.closes < CAREER.opens && DAY);
});
