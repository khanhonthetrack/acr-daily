// THE PRESEASON (docs/career.md, src/careerdata.js PRESEASON; the user, 21 Dec 2026): one long rally before the first
// season, "a practice for career". Made once by the cron (careerTick, before and after the epoch while it is open), in
// the Rookie championship's league with no season (it never counts in the standings), with its career_rounds row (kind
// 'preseason'). Every career driver may drive it, whatever their championship, in the Peugeot 208 Rally4 the career
// lends for it: its own career_cars row (source 'preseason'), made as SS1 starts (careerhooks.js careerStart) and given
// back as the rally is settled. Repairs at its Service Parks and the truck after a retirement are free. settleRound
// (src/career.js) pays it: preseasonPay; the money for finishing comes at once, as a driver finishes (careerhooks.js
// finishPayStmts).

import { carName } from './careerhooks.js';
import { CAREER_RULES, careerWeather, champsOfTier, PRESEASON, PRESEASON_STAGES, preseasonOpen, seeded } from './careerdata.js';
import { drawStages } from './cups.js';
import { siteCatalog, checkEvent } from './leagues.js';
import { routesRows } from './leaguesapi.js';

const HOUR = 3600000;
const hhmm = (min) => `${String(Math.floor(min / 60) % 24).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}`;
const parse = (s, d = null) => { try { return s ? JSON.parse(s) : d; } catch { return d; } };
/** The game's Service Parks' repair time, minutes (client rallyweekend.ZONES; DT_PreRaceZoneConfigurations). */
const PARK_MIN = { short: 30, default: 60, long: 90 };
export const CAREER_HIDE_PRE ={ stages: true, weather: true, times: false };   // (as a championship rally: the results as they come in)

/** The preseason's 8 stages: a day a country (PRESEASON.days, in order), its stages different roads (a `longest` day:
 *  the country's longest road), a Service Park of the day's kind before its first, one weather a country (Winter's:
 *  snow only in Sweden); the last stage its Power Stage. -> [{track, day, service, zone?, weather, time, power?}] or
 *  null (a country with no roads). */
export function preseasonStages(cat, rand = seeded(PRESEASON.key)) {
  const out = [];
  for (const [i, day] of PRESEASON.days.entries()) {
    const r = cat.rallies.find((x) => x.name === day.rally);
    const pool = r ? r.stages.map((x) => ({ track: x.track, stageId: x.stageId, lengthM: x.lengthM })) : [];
    if (day.roads) {                                    // (set by hand, by the game's stage id: each road there, else no route)
      const byId = new Map(pool.filter((x) => x.stageId).map((x) => [x.stageId, x.track]));
      if (!day.roads.every((x) => byId.has(x.stageId))) return null;
      const set = day.roads.map((x, j) => ({ track: byId.get(x.stageId), day: i + 1, service: j === 0, weather: x.weather, time: x.time }));
      if (day.zone) set[0].zone = day.zone;
      out.push(...set);
      continue;
    }
    const weather = careerWeather(day.rally, 0, rand);
    const template = Array.from({ length: day.stages }, (_, j) => ({ day: i + 1, service: j === 0, weather, time: hhmm(10 * 60 + j * 25) }));
    const picks = day.longest
      ? (pool.length ? template.map((t, j) => ({ ...t, track: [...pool].sort((a, b) => (b.lengthM || 0) - (a.lengthM || 0) || (a.track < b.track ? -1 : 1))[j % pool.length].track })) : null)
      : drawStages(pool, template, new Set(), null, rand, { twice: true });
    if (!picks) return null;
    if (day.zone) picks[0].zone = day.zone;
    out.push(...picks);
  }
  out[out.length - 1].power = true;
  return out;
}

/** The preseason made, once (its mark, a plain INSERT, leads the batch: made by another run meanwhile, it fails whole).
 *  Opens at once, closes at PRESEASON.closes. -> 1 when made now, else 0. leagues: careerLeagues(). */
export async function makePreseason(env, now, leagues) {
  if (!preseasonOpen(now + HOUR)) return 0;
  if (await env.DB.prepare('SELECT 1 AS x FROM career_marks WHERE key = ?').bind(PRESEASON.key).first()) return 0;
  const champ = champsOfTier('rookie')[0].key;
  const cat = siteCatalog(await routesRows(env));
  const stages = preseasonStages(cat);
  if (!stages) { console.error('career preseason: no roads'); return 0; }
  const k = checkEvent({ name: PRESEASON.name, rally: PRESEASON.rallies[0], car: carName(PRESEASON.car), rules: CAREER_RULES,
    hide: CAREER_HIDE_PRE, stages, opens: Math.max(now, PRESEASON.opens || now), closes: PRESEASON.closes }, cat, now, { maxStages: PRESEASON_STAGES });
  if (k.error) { console.error('career preseason', k.error); return 0; }
  const v = k.value;
  try {
    await env.DB.batch([
      env.DB.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').bind(PRESEASON.key, now),
      env.DB.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car, car_class, car_classes, rules, stages, opens, closes,
        created, hide) VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(leagues.get(champ), v.name, v.rally, v.car, v.car_class,
        v.car_classes ? JSON.stringify(v.car_classes) : null, JSON.stringify(v.rules), JSON.stringify(v.stages), v.opens, v.closes, now,
        v.hide ? JSON.stringify(v.hide) : null),
      // (season -1: before the first; no: none)
      env.DB.prepare(`INSERT INTO career_rounds (event_id, kind, season, tier, champ, no, created)
        VALUES (last_insert_rowid(), 'preseason', -1, 'rookie', ?, 0, ?)`).bind(champ, now),
    ]);
  } catch (e) {
    if (/UNIQUE|constraint/i.test(String(e && e.message || e))) return 0;
    throw e;
  }
  return 1;
}

/** The car lent for the preseason: the driver's row of it (made as SS1 starts), else one to show and start with (no id yet). */
export async function preseasonCarOf(env, sid, eventId) {
  const row = await env.DB.prepare(`SELECT c.* FROM career_results r JOIN career_cars c ON c.id = r.car_id
    WHERE r.event_id = ? AND r.steam_id = ? AND c.source = 'preseason'`).bind(eventId, sid).first();
  return row || { id: null, steam_id: sid, car: PRESEASON.car, source: 'preseason', condition: '{}', km: 0, rounds: 0 };
}

/** The statement that lends it (SS1 starting), and the one that makes the result row with it: the row's car_id is the
 *  new car's (last_insert_rowid()). */
export const lendStmts = (env, sid, eventId, champ, now) => [
  env.DB.prepare(`INSERT INTO career_cars (steam_id, car, source, paid, km, rounds, bought, origin) SELECT ?1, ?2, 'preseason', 0, 0, 1, ?3, 'preseason'
    WHERE NOT EXISTS (SELECT 1 FROM career_results WHERE event_id = ?4 AND steam_id = ?1)`).bind(sid, PRESEASON.car, now, eventId),
  env.DB.prepare(`INSERT OR IGNORE INTO career_results (event_id, steam_id, car_id, champ, started) VALUES (?, ?, last_insert_rowid(), ?, ?)`)
    .bind(eventId, sid, champ, now),
];

/** The preseason as a driver sees it (GET /api/career's preseason): null once it is over and settled for everyone, or
 *  never made. */
export async function preseasonOut(env, sid, now) {
  const r = await env.DB.prepare(`SELECT x.event_id, x.settled AS done, e.name, e.rally, e.opens, e.closes, e.stages,
      (SELECT COUNT(*) FROM league_entries WHERE event_id = x.event_id) AS drivers,
      le.status AS my_status, le.done AS my_done, cr.pos AS my_pos, cr.settled AS my_settled,
      COALESCE(cr.earned, (SELECT amount FROM career_ledger WHERE steam_id = ?1 AND ref = 'finish:' || x.event_id)) AS my_earned   -- (so far)
    FROM career_rounds x JOIN league_events e ON e.id = x.event_id
    LEFT JOIN league_entries le ON le.event_id = x.event_id AND le.steam_id = ?1
    LEFT JOIN career_results cr ON cr.event_id = x.event_id AND cr.steam_id = ?1
    WHERE x.kind = 'preseason' ORDER BY x.event_id DESC LIMIT 1`).bind(sid || '').first();
  if (!r || (r.done && now > r.closes + 14 * 86400000)) return null;
  const stages = parse(r.stages, []);
  const p = PRESEASON.pay;
  return { eventId: r.event_id, name: r.name, rally: r.rally, countries: PRESEASON.rallies, opens: r.opens, closes: r.closes,
    stages: stages.length, days: stages.length ? stages[stages.length - 1].day : 0, drivers: r.drivers,
    status: now < r.opens ? 'soon' : now < r.closes ? 'open' : 'closed', settled: !!r.done,
    car: { id: PRESEASON.car, name: carName(PRESEASON.car) }, about: PRESEASON.about,
    // (a day a country: its stages, the Service Park before it in minutes, the Power Stage on the last)
    route: PRESEASON.days.map((x, i) => ({ day: i + 1, rally: x.rally, stages: x.stages, park: PARK_MIN[x.zone || 'default'],
      power: i === PRESEASON.days.length - 1, longest: !!x.longest })),
    rules: { hardcore: true, respawn: false, superrally: CAREER_RULES.superrally },
    pay: { finish: p.finish, top: p.top, power: p.power },
    me: r.my_status ? { status: r.my_status, done: r.my_done || 0, pos: r.my_pos ?? null, earned: r.my_earned ?? null, settled: !!r.my_settled } : null };
}
