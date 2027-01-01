// Rookie is one big group (the user, 1 Jan 2027: "all rookies are in one group lets go. Adjust points so its nice"): its own points, the prize
// money for the best half, the sponsor's target among those who come, the long standings, promotion, and a whole rally at the real size.
// node --test test/careerrookie.test.mjs   (ROOKIES=2200 DRIVE=1000 for a larger one)
import test from 'node:test';
import assert from 'node:assert/strict';
import { aroundMe, careerApi, careerLeagues, careerTick, champStandings, makeSeason, settleRound, teamCareer } from '../src/career.js';
import { CAREER, ECON, finaleOf, offSeasonOf, OFFERS, pointsOfTier, PRICES, prizeOf, prizePlace, purseOf, ROOKIE_POINTS, ROOKIE_POWER, seasonAt, targetOf } from '../src/careerdata.js';
import { expectedIn } from '../src/careersponsor.js';
import { leaguesApi } from '../src/leaguesapi.js';
import { MENU_NAMES } from '../src/stages.js';
import { APP, fromSs1, ssStages } from './career-skip.mjs';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, NOW = CAREER.epoch + 36 * H;
const ROOKIES = +process.env.ROOKIES || 900, DRIVE = +process.env.DRIVE || 300;

test('Rookie\'s points: every place worth one more than the next, to P410; the Finale x1.5', () => {
  const { table, finisher } = ROOKIE_POINTS;
  assert.deepEqual([table[0], table[9], table[10], table[11], table.length, table.at(-1), finisher], [500, 405, 400, 399, 410, 1, 1]);
  assert.ok(table.every((x, i) => !i || x < table[i - 1]) && ROOKIE_POWER.every((x, i) => !i || x < ROOKIE_POWER[i - 1]));
  const f = finaleOf(pointsOfTier('rookie'));
  assert.deepEqual([f.points.table[0], f.points.table[10], f.power[0], f.points.finisher], [750, 600, 75, 1]);
  assert.equal(pointsOfTier('club').points.table[0], 60);
});

test('the prize money of a big field: the best half paid, a podium\'s extra; a group\'s as it was', () => {
  const purse = purseOf('rookie', 300);
  assert.deepEqual([1, 10, 11, 150, 151].map((p) => prizePlace(p, 300)), [1, 1, 2, 15, 16]);
  assert.deepEqual([1, 2, 3, 4].map((p) => prizeOf(p, purse, 300) - purse * ECON.split[0] / 100), [...ECON.podium, 0]);
  assert.ok(prizeOf(150, purse, 300) > 0 && prizeOf(151, purse, 300) === 0);
  const all = [...Array(300).keys()].map((i) => prizeOf(i + 1, purse, 300));
  assert.ok(all.every((x, i) => !i || x <= all[i - 1]));
  for (let p = 1; p <= 30; p++) assert.equal(prizeOf(p, purse, 30), prizeOf(p, purse), 'a field of 30: the same');
});

test('the sponsor\'s target: of thousands only those who come count', () => {
  const members = new Map([...Array(2000).keys()].map((i) => [`d${i}`, { rating: 3000 - i, came: i % 5 === 0 }]));
  const e = expectedIn({ members, shares: new Map(), starters: null }, 'd1000');
  assert.deepEqual([e.field, e.expected], [400, 201], 'the middle of the 400 who come, not of 2,000');
  assert.ok(targetOf(OFFERS[2].key, e.expected, e.field) < e.expected);
  assert.equal(expectedIn({ members: new Map([...members].slice(0, 30)), shares: new Map(), starters: null }, 'd0').field, 30, 'a group: all of it');
});

test('long standings: the top, and five on either side of mine', () => {
  const rows = [...Array(500).keys()].map((i) => ({ steamId: `d${i}` }));
  const at = aroundMe(rows, ['d300']).map(([, i]) => i);
  assert.deepEqual([at.length, at[49], at[50], at.at(-1)], [61, 49, 295, 305]);
  assert.equal(aroundMe(rows, [null]).length, 50);
  assert.equal(aroundMe(rows.slice(0, 30), ['d3']).length, 30);
});

test('a whole season of the one big group: a rally settled, the standings, the top 80 up', async () => {
  const { env, db, count } = fakeD1();
  const rally = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
  for (const [id, name] of Object.entries(MENU_NAMES)) db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, '[]', 6000, 0, ?)")
    .run(`${rally[id.match(/^[A-Z][a-z]+(?:Carlo)?/)[0]]} ${name}`, id);
  await makeSeason(env, seasonAt(NOW), NOW);
  const leagues = await careerLeagues(env, NOW), lid = leagues.get('rookie-m');
  db.prepare("INSERT INTO career_marks (key, at) VALUES ('groups:0', 0)").run();
  db.exec('BEGIN');
  for (let i = 0; i < ROOKIES; i++) {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), `R${i}`);
    db.prepare("INSERT INTO career_drivers (steam_id, champ, started, updated, grp) VALUES (?, 'rookie-m', 0, 0, 1)").run(sid(i));
    db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES (?, ?, 0, 'member')").run(lid, sid(i));
  }
  db.exec('COMMIT');
  const srow = db.prepare('SELECT points, power FROM league_seasons WHERE league_id = ?').get(lid);
  assert.deepEqual([JSON.parse(srow.points), JSON.parse(srow.power)], [ROOKIE_POINTS, ROOKIE_POWER]);
  // one drives it through the API, the others' runs are copies of it, each a second a stage slower
  const ev = db.prepare("SELECT r.*, e.stages, e.opens, e.closes FROM career_rounds r JOIN league_events e ON e.id = r.event_id WHERE r.champ = 'rookie-m' AND r.no = 1").get();
  const call = (api) => async (path, body, now) => {
    const url = new URL(`https://acrdaily.com${path}`);
    const req = new Request(url, { ...(body ? { method: 'POST', body: JSON.stringify(body) } : {}), headers: { 'Content-Type': 'application/json', 'User-Agent': APP } });
    const r = await api(req, env, url.pathname, url, { steam_id: sid(0), name: 'R0' }, true, now, { json: (o, status = 200) => Response.json(o, { status }), err: (e, status = 400) => Response.json({ error: e }, { status }) });
    const out = await r.json();
    assert.ok(r.status < 300, JSON.stringify(out));
    return { status: r.status, body: out };
  };
  const at = ev.opens + H, career = call(careerApi), raw = call(leaguesApi), league = fromSs1(env, (p, b) => raw(p, b, at));
  db.prepare("INSERT INTO career_cars (steam_id, car, source, paid, km, rounds, bought) VALUES (?, 'Peugeot208Rally4', 'new', 0, 0, 0, 0)").run(sid(0));
  db.prepare('UPDATE career_drivers SET car_id = last_insert_rowid() WHERE steam_id = ?').run(sid(0));
  await league(`/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at });
  const n = ssStages(ev.stages);
  for (let k = 0; k < JSON.parse(n).length; k++) {
    if (k) await league(`/api/events/${ev.event_id}/begin`, { no: k, at: at + k });
    await league(`/api/events/${ev.event_id}/stage`, { no: k, timeMs: 300000, penaltyMs: 0 });
  }
  const copy = (t, set) => {
    const cols = db.prepare(`PRAGMA table_info(${t})`).all().map((c) => c.name).filter((c) => c !== 'id');
    db.prepare(`WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < ?) INSERT INTO ${t} (${cols.join(', ')})
      SELECT ${cols.map((c) => (c === 'steam_id' ? 'd.steam_id' : set[c] || `t.${c}`)).join(', ')} FROM n JOIN players d ON d.name = 'R' || n.i JOIN ${t} t ON t.event_id = ? AND t.steam_id = ?`)
      .run(DRIVE - 1, ev.event_id, sid(0));
  };
  const stages = db.prepare('SELECT COUNT(*) AS n FROM league_stage_times WHERE event_id = ?').get(ev.event_id).n;
  copy('league_entries', { total_ms: `t.total_ms + n.i * ${stages * 1000}` });
  copy('league_stage_times', { time_ms: 't.time_ms + n.i * 1000', total_ms: 't.total_ms + n.i * 1000' });
  copy('career_results', {});
  const round = db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id);
  let ms = performance.now();
  assert.equal(await settleRound(env, round, ev.closes + H), DRIVE);
  ms = performance.now() - ms;
  const res = (i) => db.prepare('SELECT pos, earned, facts FROM career_results WHERE event_id = ? AND steam_id = ?').get(ev.event_id, sid(i));
  assert.deepEqual([res(0).pos, res(99).pos, res(DRIVE - 1).pos], [1, 100, DRIVE]);
  const prize = (i) => (db.prepare("SELECT SUM(amount) AS a FROM career_ledger WHERE steam_id = ? AND kind = 'prize'").get(sid(i)).a || 0);
  assert.deepEqual([prize(0), prize(DRIVE / 2 - 1) > 0, prize(DRIVE / 2)], [3000 + ECON.podium[0], true, 0]);
  const t = ev.closes + 2 * H;
  let st = await champStandings(env, 'rookie-m', t, 1, [sid(DRIVE - 10)]);
  assert.deepEqual([st.total, st.groups.length, st.standings[0].points, st.standings[10].points, st.standings[199].pos, st.standings.at(-1).pos],
    [DRIVE, 1, 550, 400, 200, DRIVE - 4]);
  assert.equal(st.standings.filter((r) => r.zone === 'up').length, 80);
  // the app's page of one who drove nothing: the top 50, and them at the end
  const q = count.queries; let one = performance.now();
  const url = new URL('https://acrdaily.com/api/career');
  const o = await (await careerApi(new Request(url, { headers: { 'User-Agent': APP } }), env, url.pathname, url, { steam_id: sid(ROOKIES - 1), name: 'x' }, true, t, { json: (x) => Response.json(x), err: (e) => Response.json({ error: e }) })).json();
  one = performance.now() - one;
  assert.equal(o.standings.find((r) => r.me).pos, DRIVE + 1);
  assert.deepEqual([o.groups ? o.groups.length : 1, o.rules.points.table[0], o.rules.power[0], o.standings.length], [1, 500, 50, 56]);
  assert.ok(count.queries - q <= 50, `${count.queries - q} queries`);
  // a team's drivers, however far down
  db.prepare("INSERT INTO teams (id, name, tag, tag_key, color, captain, code, created) VALUES ('t1', 'T', 'T', 'T', 'FFFFFF', ?, 'c1', 0)").run(sid(0));
  for (const i of [5, 250]) db.prepare("INSERT INTO team_members (team_id, steam_id, joined, role) VALUES ('t1', ?, 0, 'member')").run(sid(i));
  const team = await teamCareer(env, 't1', t);
  assert.deepEqual([team.groups[0].size, team.groups[0].drivers.map((d) => d.pos)], [DRIVE, [6, 251]]);
  const end = offSeasonOf(seasonAt(NOW)).opens + H;
  let r, runs = 0;
  do r = await careerTick(env, end + runs++ * 600000); while (!r.ended && runs < 12);
  assert.equal(r.ended, true);
  const up = db.prepare("SELECT COUNT(*) AS n FROM career_drivers WHERE champ <> 'rookie-m'").get().n;
  assert.ok(up >= 80 && up <= DRIVE, `${up} up`);
  assert.equal(db.prepare('SELECT champ FROM career_drivers WHERE steam_id = ?').get(sid(ROOKIES - 1)).champ, 'rookie-m', 'who drove nothing stays');
  console.log(`# ${ROOKIES} Rookies, ${DRIVE} drove: settled in ${ms.toFixed(0)} ms, a driver's page ${one.toFixed(0)} ms, ${up} up`);
});
