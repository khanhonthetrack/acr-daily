// The client's CAREER fixtures (client/tests/fixtures/career/*.json): real GET /api/career payloads from a played round.
// node test/career-fixtures.mjs ../client/tests/fixtures/career
import fs from 'node:fs';
import { leaguesApi } from '../src/leaguesapi.js';
import { careerApi, careerTick, makeSeason } from '../src/career.js';
import { CAREER, seasonAt, seeded } from '../src/careerdata.js';
import { buyPack } from '../src/careerpacks.js';
import { MENU_NAMES } from '../src/stages.js';
import { LICENCES, testId } from '../src/licences.js';
import { fakeD1, sid } from './faked1.mjs';
const H = 3600000, DAY = 24 * H;
const NOW = CAREER.epoch + DAY + 12 * H;
const RALLY_OF = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
const ROUTES = Object.entries(MENU_NAMES).map(([id, name]) => ({ track: `${RALLY_OF[id.match(/^[A-Z][a-z]+(?:Carlo)?/)[0]]} ${name}`, stage_id: id, length: 6000 }));
const D = [1, 2, 3, 4, 5].map((n) => sid(n));
const NAMES = Object.fromEntries(D.map((s, i) => [s, `Driver ${i + 1}`]));
const f = fakeD1();
for (const r of ROUTES) f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', ?, 0, ?)').run(r.track, r.length, r.stage_id);
for (const [s, n] of Object.entries(NAMES)) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
// (Rookie licence medals before the career: kept as it starts, they pay nothing; D[0] has 14 of 15)
const rookie = LICENCES.find((l) => l.id === 'rookie');
const medal = (s, tests) => { for (const t of tests) f.db.prepare('INSERT OR REPLACE INTO lc_runs (test, steam_id, total_ms, at) VALUES (?, ?, ?, 0)').run(testId(rookie, t), s, Math.round(t.gold * 1.2)); };
for (const s of D.slice(1)) medal(s, rookie.tests);
medal(D[0], rookie.tests.slice(0, 14));
const env = f.env;
const UA = { 'User-Agent': 'ACR-Daily/0.2.33 public' };
async function call(api, who, path, body, now) {
  const url = new URL(`https://acrdaily.com${path}`);
  const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', ...UA } } : { headers: UA });
  const res = api === 'c'
    ? await careerApi(req, env, url.pathname, url, who ? { steam_id: who, name: NAMES[who] } : null, true, now, { json: (o, status = 200) => Response.json(o, { status }), err: (e, status = 400) => Response.json({ error: e }, { status }) })
    : await leaguesApi(req, env, url.pathname, url, who ? { steam_id: who, name: NAMES[who] } : null, true, now);
  const b = await res.json();
  if (res.status >= 300) throw new Error(path + ' ' + JSON.stringify(b));
  return b;
}
const out = process.argv[2];
fs.mkdirSync(out, { recursive: true });
const save = (n, o) => fs.writeFileSync(`${out}/${n}.json`, JSON.stringify(o, null, 1));
await makeSeason(env, seasonAt(NOW), NOW);
save('none', await call('c', null, '/api/career', null, NOW));   // (signed out: the rules only; signed in, a career begins by itself)
medal(D[0], rookie.tests);
let o = await call('c', D[0], '/api/career/start', {}, NOW);
save('started', o);
o = await call('c', D[0], '/api/career/car/buy', { car: 'Peugeot208Rally4' }, NOW);
// (the Fair offer signed: 'started' has the three)
await call('c', D[0], '/api/career/sign', { key: o.sponsor.offers[1].key }, NOW);
const ev = f.db.prepare("SELECT r.*, e.stages, e.closes FROM career_rounds r JOIN league_events e ON e.id = r.event_id WHERE r.champ = 'rookie-m' AND r.no = 1").get();
const n = JSON.parse(ev.stages).length;
for (const [i, s] of D.entries()) {
  if (i) { await call('c', s, '/api/career/start', {}, NOW); await call('c', s, '/api/career/car/buy', { car: 'Peugeot208Rally4' }, NOW); }
  // (the shakedown, stage 0: driven, but D[3] skips it; D[0] past it and before SS1: 'warming', 'warming-events')
  if (i === 3) await call('l', s, `/api/events/${ev.event_id}/skip`, { car: 'Peugeot 208 Rally4' }, NOW);
  else {
    await call('l', s, `/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW }, NOW);
    await call('l', s, `/api/events/${ev.event_id}/stage`, { no: 0, timeMs: 200000 + i * 3000, penaltyMs: 0, damage: { Engine: 20 } }, NOW);
  }
  if (i === 0) {
    save('warming', await call('c', s, '/api/career', null, NOW));
    save('warming-events', (await call('l', s, '/api/me/events', null, NOW)).events.filter((e) => e.career).slice(0, 1));
  }
  for (let k = 1; k < n; k++) {
    await call('l', s, `/api/events/${ev.event_id}/begin`, { no: k, at: NOW + k, car: 'Peugeot 208 Rally4' }, NOW);
    if (i === 4 && k === 2) { await call('l', s, `/api/events/${ev.event_id}/dnf`, { no: k, reason: 'crashed', damage: { Engine: 0 } }, NOW); break; }
    await call('l', s, `/api/events/${ev.event_id}/stage`, { no: k, timeMs: 300000 + i * 4000 + k * 1000, penaltyMs: 0, damage: { Engine: 70 - i * 5, Radiator: 85 } }, NOW);
  }
}
// (the auction house: D[1] puts a second car up, no reserve, and D[0] buys it at the opening bid; the house's lots of the week)
f.db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 20000, 0)").run(D[1]);
const used = await call('c', D[1], '/api/career/car/buy', { car: 'MiniCooperS1275' }, NOW);
const mini = used.cars.find((c) => c.car === 'MiniCooperS1275');
f.db.prepare('UPDATE career_cars SET condition = ?, rounds = 3 WHERE id = ?').run(JSON.stringify({ Engine: 41, GearBox: 77 }), mini.id);
await call('c', D[1], '/api/career/auction/list', { id: mini.id, hours: 72, reserve: 0 }, NOW);
await careerTick(env, NOW + 1);
const q0 = f.count.queries;
save('driving', await call('c', D[0], '/api/career', null, NOW + H));
console.error('GET /api/career, a driver mid-rally:', f.count.queries - q0, 'D1 queries');
const lot = JSON.parse(fs.readFileSync(`${out}/driving.json`)).auction.lots.find((l) => !l.house);
// (D[0]'s prize money from an earlier season, so the bid can be paid: the 208 left it 3,800)
f.db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 10000, 0)").run(D[0]);
if (lot) await call('c', D[0], '/api/career/auction/bid', { id: lot.id, amount: lot.next }, NOW + H);
save('events', (await call('l', D[0], '/api/me/events', null, NOW + H)).events.filter((e) => e.career).slice(0, 1));
const after = ev.closes + H;
await careerTick(env, after);
for (let k = 0; k < 2; k++) await careerTick(env, after);   // (the off week's side events: one kind a run)
const mid = await call('c', D[0], '/api/career', null, after);
save('settled', mid);
// (the store: a gold pack opened, the same one each time; its cards in hand)
f.db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', 60000, 0)").run(D[0]);
const me = f.db.prepare('SELECT * FROM career_drivers WHERE steam_id = ?').get(D[0]);
const pack = await buyPack(env, me, { pack: 'gold' }, after, false, seeded(process.env.PACK_SEED || 'fixture 1'));
if (!pack.ok) throw new Error(pack.error);
const q1 = f.count.queries;
save('store', await call('c', D[0], '/api/career', null, after));
console.error('with a pack:', f.count.queries - q1, 'D1 queries;', JSON.parse(fs.readFileSync(`${out}/store.json`)).store.last.cards.map((x) => `${x.grade} ${x.kind}`).join(', '));
save('standings', await call('c', D[0], `/api/career/standings?champ=${mid.me.champ}`, null, after));

// THE PRESEASON (src/careerpreseason.js): a world of its own before the first season. D[0] halfway through the Warm-Up
// in the lent car ('preseason', 'preseason-events'), then everyone settled after it closes ('preseason-settled').
{
  const g = fakeD1();
  for (const r of ROUTES) g.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', ?, 0, ?)').run(r.track, r.length, r.stage_id);
  for (const [s, n] of Object.entries(NAMES)) g.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  const PRE = Date.UTC(2026, 11, 22, 12);
  const genv = g.env;
  const call2 = async (api, who, path, body, now) => {
    const url = new URL(`https://acrdaily.com${path}`);
    const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', ...UA } } : { headers: UA });
    const res = api === 'c'
      ? await careerApi(req, genv, url.pathname, url, who ? { steam_id: who, name: NAMES[who] } : null, true, now, { json: (o, status = 200) => Response.json(o, { status }), err: (e, status = 400) => Response.json({ error: e }, { status }) })
      : await leaguesApi(req, genv, url.pathname, url, who ? { steam_id: who, name: NAMES[who] } : null, true, now);
    const b = await res.json();
    if (res.status >= 300) throw new Error(path + ' ' + JSON.stringify(b));
    return b;
  };
  for (const s of D) await call2('c', s, '/api/career/start', {}, PRE);
  await careerTick(genv, PRE);
  const pe = g.db.prepare("SELECT r.*, e.stages, e.closes FROM career_rounds r JOIN league_events e ON e.id = r.event_id WHERE r.kind = 'preseason'").get();
  const pn = JSON.parse(pe.stages).length;
  for (const [i, s] of D.entries()) {
    await call2('l', s, `/api/events/${pe.event_id}/start`, { car: 'Peugeot 208 Rally4', at: PRE }, PRE);
    const upto = i === 0 ? 3 : pn;
    for (let k = 0; k < upto; k++) {
      if (k) await call2('l', s, `/api/events/${pe.event_id}/begin`, { no: k, at: PRE + k }, PRE);
      if (i === 4 && k === 2) { await call2('l', s, `/api/events/${pe.event_id}/dnf`, { no: k, reason: 'crashed', damage: { Engine: 0 } }, PRE); break; }
      await call2('l', s, `/api/events/${pe.event_id}/stage`, { no: k, timeMs: 300000 + i * 4000 + k * 1000, penaltyMs: 0, damage: { Engine: 80 - i * 5 } }, PRE);
    }
  }
  save('preseason', await call2('c', D[0], '/api/career', null, PRE + H));
  save('preseason-events', (await call2('l', D[0], '/api/me/events', null, PRE + H)).events.filter((e) => e.career).slice(0, 1));
  // (settled at 00:35, in the hour before the first season)
  await careerTick(genv, pe.closes + 35 * 60000);
  save('preseason-settled', await call2('c', D[1], '/api/career', null, pe.closes + 40 * 60000));
}
