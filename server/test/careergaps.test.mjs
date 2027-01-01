// Two gaps found as the career's seeding was checked (1 Jan 2027): a career championship could be left, with no way back in, and the rallies
// made before SHOWN_BEFORE had no day their itinerary shows (migration 0130).
import { readFileSync } from 'node:fs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { careerApi, makeSeason, SHOWN_BEFORE } from '../src/career.js';
import { CAREER, seasonAt } from '../src/careerdata.js';
import { MENU_NAMES } from '../src/stages.js';
import { APP } from './career-skip.mjs';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, DAY = 24 * H, NOW = CAREER.epoch + 12 * H;
const RALLY_OF = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
const [ANN, BEN] = [sid(1), sid(2)];

async function world() {
  const f = fakeD1();
  for (const [i, [id, name]] of Object.entries(MENU_NAMES).entries()) {
    f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', ?, 0, ?)').run(`${RALLY_OF[id.match(/^[A-Z][a-z]+(?:Carlo)?/)[0]]} ${name}`, 4000 + i * 100, id);
  }
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben']]) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  await makeSeason(f.env, seasonAt(NOW), NOW);
  const call = async (api, who, path, body = null, now = NOW) => {
    const url = new URL(`https://acrdaily.com${path}`), req = new Request(url, { headers: { 'User-Agent': APP }, ...(body ? { method: 'POST', body: JSON.stringify(body) } : {}) });
    const me = { steam_id: who, name: who }, json = (o, status = 200) => Response.json(o, { status }), err = (e, status = 400) => Response.json({ error: e }, { status });
    const r = api === careerApi ? await careerApi(req, f.env, url.pathname, url, me, true, now, { json, err }) : await leaguesApi(req, f.env, url.pathname, url, me, true, now);
    return { status: r.status, body: await r.json() };
  };
  for (const s of [ANN, BEN]) await call(careerApi, s, '/api/career/start', {});
  const league = f.db.prepare("SELECT id FROM leagues WHERE career = 'rookie-m'").get().id;
  const member = (who) => f.db.prepare('SELECT COUNT(*) AS n FROM league_members WHERE league_id = ? AND steam_id = ?').get(league, who).n;
  const listed = async (who) => (await call(leaguesApi, who, '/api/me/events')).body.events.filter((e) => e.name.startsWith('Rally 1')).length;
  // (the migration on the test's clock: its "now" is the day it is run)
  const migrate = (now = NOW) => f.db.exec(readFileSync(new URL('../migrations/0130_career_gaps.sql', import.meta.url), 'utf8').replaceAll("strftime('%s', 'now')", String(now / 1000)));
  return { ...f, call, league, member, listed, migrate };
}

test('a career championship is not left; any other still is', async () => {
  const { db, call, league, member, listed } = await world();
  const r = await call(leaguesApi, ANN, `/api/leagues/${league}/leave`, {});
  assert.equal(r.status, 409);
  assert.match(r.body.error, /^a career championship can't be left/);
  assert.equal(member(ANN), 1);
  assert.equal(await listed(ANN), 1);
  assert.equal((await call(leaguesApi, ANN, `/api/leagues/${league}`)).body.career, true, 'its page shows no Leave');
  db.prepare("INSERT INTO leagues (id, name, owner, public, code, created) VALUES ('plain001', 'Plain', ?, 1, 'PLAIN001', 0)").run(BEN);
  await call(leaguesApi, ANN, '/api/leagues/plain001/join', {});
  assert.equal((await call(leaguesApi, ANN, '/api/leagues/plain001')).body.career, false);
  assert.deepEqual((await call(leaguesApi, ANN, '/api/leagues/plain001/leave', {})).body, { left: true });
});

test('a career ended and begun again is in its championship as before', async () => {
  const { call, member } = await world();
  assert.equal((await call(careerApi, ANN, '/api/career/retire', { confirm: 'RETIRE' })).status, 200);
  assert.equal(member(ANN), 1);
});

test('0130 puts back who has a career and no place, never who is kept out', async () => {
  const { db, league, member, listed, migrate } = await world();
  db.prepare('DELETE FROM league_members WHERE league_id = ?').run(league);
  db.prepare("INSERT INTO league_bans (league_id, steam_id, by, created) VALUES (?, ?, 'x', 0)").run(league, BEN);
  assert.equal(await listed(ANN), 0);
  migrate(); migrate();
  assert.deepEqual([member(ANN), member(BEN), await listed(ANN)], [1, 0, 1]);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM league_members').get().n, 1, 'nobody else, nowhere else');
});

test('0130 gives the rallies still to open the day their itinerary shows, and touches nothing else', async () => {
  const { db, migrate } = await world();
  const all = () => db.prepare("SELECT e.id, e.opens, e.hide, x.kind FROM league_events e LEFT JOIN career_rounds x ON x.event_id = e.id ORDER BY e.id").all().map((r) => ({ ...r }));
  const made = all();
  assert.ok(made.length >= 25);
  db.prepare("UPDATE league_events SET hide = json_remove(hide, '$.until')").run();
  db.prepare("INSERT INTO league_events (league_id, name, rally, rules, stages, opens, closes, created, hide) VALUES ('other001', 'Theirs', 'Wales', '{}', '[]', ?, ?, 0, '{\"stages\":true}')").run(NOW + 9 * DAY, NOW + 10 * DAY);
  const before = all();
  migrate();
  for (const [i, e] of all().entries()) {
    const h = JSON.parse(e.hide), ours = e.kind === 'round' && e.opens > NOW;
    assert.equal(h.until, ours ? e.opens - SHOWN_BEFORE : undefined, `event ${e.id}`);
    if (ours) assert.deepEqual(h, JSON.parse(made[i].hide), 'as one made today');
    else assert.equal(e.hide, before[i].hide);
  }
  const once = all();
  migrate();
  assert.deepEqual(all(), once);
});
