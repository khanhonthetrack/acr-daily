// CAREER's side events (docs/career.md, src/careerdata.js SIDES and sideCalendar): the off weeks' Test Day, Fan Show and
// Sponsor Day (single player, open all week) and Weekend Warriors (single player too, open Friday to Sunday; a live
// Weekend Friendly until 15 Dec 2026). Each is made for every championship, a week before it opens (one kind each run
// of the cron: careerTick), in the championship's league with no season, so it never counts in the standings: a league
// event and its career_rounds row (kind 'side', side its kind, no its week, by a Sponsor Day's sponsor).
// settleRound (src/career.js) pays them (sidePay); careerStart (src/careerhooks.js) lets a driver in with their career
// car; the overview lists them (sidesOut).

import { siteCatalog, checkEvent, eventStatus } from './leagues.js';
import { drawStages } from './cups.js';
import { routesRows } from './leaguesapi.js';
import { carName } from './careerhooks.js';
import { CAREER_RULES, careerWeather, champsOfTier, rentPrice, seeded, SIDES, sideCalendar, sideLegs, sideName, sidePay, sideStageCount,
  sponsorOf, TIERS, tierIndex, TWISTS } from './careerdata.js';

const DAY = 86400000, HOUR = 3600000;
const hhmm = (min) => `${String(Math.floor(min / 60) % 24).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}`;
/** A side event's key in career_marks (made once). */
const sideKey = (s, x) => `side:${s.index}:${x.week}:${x.kind}`;

/** A road and its other way, in a country's pool: Forward/Reverse of one stage (the game's ids; Fredriksberg's first cut
 *  is spelt Cu1Reverse). -> [[a, b]...] */
const reversePairs = (pool) => {
  const byId = new Map(pool.filter((y) => y.stageId).map((y) => [y.stageId, y]));
  const out = [];
  for (const y of pool) {
    if (!/Forward$/.test(y.stageId || '')) continue;
    const back = [y.stageId.replace(/Forward$/, 'Reverse'), y.stageId.replace(/Cut(\d)Forward$/, 'Cu$1Reverse')].map((k) => byId.get(k)).find(Boolean);
    if (back) out.push([y, back]);
  }
  return out;
};
const pickOf = (list, rand) => list[Math.floor(rand() * list.length)];

/** A side event's stages: its legs (careerdata.js sideLegs), each in its country (x.places), all on its day (a Dawn to
 *  Dusk's leg: the day to itself, the next on the next day): a Service Park before each leg (park: false, none), each
 *  leg's weather the country's; a Weekend Double's short-long-short and its Power Stage; a Night Show's two short
 *  stages after dark; a twist's first leg. -> [{track, day, service, weather, time, turnsTo?, power?}] or null (no
 *  roads). */
export function sideStages(cat, s, x, rand = seeded(`side:${s.index}:${x.week}:${x.kind}`)) {
  const def = SIDES[x.kind], out = [];
  let day = 1, min = def.night ? 21 * 60 : 10 * 60;
  for (const [i, leg] of sideLegs(x).entries()) {
    const country = (x.places || [x.rally])[i];
    const r = cat.rallies.find((y) => y.name === country);
    const pool = r ? r.stages.map((y) => ({ track: y.track, stageId: y.stageId, lengthM: y.lengthM })) : [];
    if (!pool.length) return null;
    const weather = careerWeather(country, s.quarter, rand);
    if (i > 0 && leg.park !== false) min += 45;                    // (the Service Park between the countries)
    const at = (k) => (leg.twist === 'dusk' ? [7 * 60, 13 * 60, 19 * 60][k] : min + k * (def.night ? 90 : 25));
    const park = (k) => k === 0 && (i === 0 || leg.park !== false);
    let roads;
    if (leg.twist === 'reverse') {                                 // a road, then the same road the other way
      const pair = pickOf(reversePairs(pool), rand) || [pickOf(pool, rand), null];
      roads = pair[1] ? pair : null;
    }
    if (leg.twist === 'gamble' || (leg.twist === 'reverse' && !roads)) {   // the same stage twice: dry, then turning wet
      const one = pickOf(pool, rand);
      const wet = country === 'Sweden' ? 'LightSnow' : 'LightRain';
      out.push({ track: one.track, day, service: park(0), weather: 'Clear', time: hhmm(at(0)) },
        { track: one.track, day, service: false, weather: 'Clear', turnsTo: wet, time: hhmm(at(1)) });
    } else if (leg.twist === 'dusk') {                             // the same stage at 07:00, 13:00, 19:00
      const one = pickOf(pool, rand);
      for (let k = 0; k < 3; k++) out.push({ track: one.track, day, service: park(k), weather, time: hhmm(at(k)) });
    } else if (roads) {
      roads.forEach((y, k) => out.push({ track: y.track, day, service: park(k), weather, time: hhmm(at(k)) }));
    } else if (leg.shake) {                                        // a short stage twice around a long one
      const byLen = [...pool].sort((a, b) => (a.lengthM || 0) - (b.lengthM || 0));
      const half = Math.max(1, Math.floor(byLen.length / 2));
      const short = pickOf(byLen.slice(0, half), rand);
      const long = pickOf(byLen.slice(half).filter((y) => y.track !== short.track), rand) || pickOf(byLen.filter((y) => y.track !== short.track), rand) || short;
      [short, long, short].forEach((y, k) => out.push({ track: y.track, day, service: park(k), weather, time: hhmm(at(k)) }));
    } else if (def.maxKm) {                                        // short stages (a Night Show)
      const shorts = pool.filter((y) => (y.lengthM || 0) <= def.maxKm * 1000);
      const one = pickOf(shorts.length ? shorts : [...pool].sort((a, b) => (a.lengthM || 0) - (b.lengthM || 0)).slice(0, 2), rand);
      out.push({ track: one.track, day, service: park(0), weather, time: hhmm(at(0)) });
    } else {
      const template = Array.from({ length: leg.n }, (_, k) => ({ day, service: park(k), weather, time: hhmm(at(k)) }));
      const picks = drawStages(pool, template, new Set(), null, rand, { twice: true });
      if (!picks) return null;
      out.push(...picks);
    }
    if (leg.power) out[out.length - 1].power = true;
    // the next leg: after this one's last stage; after a Dawn to Dusk's, on the next day from 10:00 (its park first)
    if (leg.twist === 'dusk') { day += 1; min = 10 * 60 - 45; } else {
      const last = out[out.length - 1].time;
      min = Number(last.slice(0, 2)) * 60 + Number(last.slice(3)) + (def.night ? 90 : 25);
    }
  }
  return out;
}

/** The side events of season s whose week starts within 8 days, made if not yet: one of them each call (a D1 request
 *  stays small). -> how many events made. leagues: careerLeagues(). */
export async function makeSides(env, s, now, leagues) {
  const plan = sideCalendar(s).filter((x) => x.opens - 8 * DAY <= now && x.closes >= now + HOUR);
  if (!plan.length) return 0;
  const { results } = await env.DB.prepare('SELECT key FROM career_marks WHERE key LIKE ?').bind(`side:${s.index}:%`).all();
  const have = new Set(results.map((r) => r.key));
  for (const x of plan) {
    if (have.has(sideKey(s, x))) continue;
    // (made in one batch led by its mark, a plain INSERT: made by another run meanwhile, it fails whole; no roads: not
    // marked, tried again next run)
    const first = env.DB.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').bind(sideKey(s, x), now);
    const [stmts, made] = await makeSingle(env, s, x, now, leagues);
    if (!stmts.length) continue;
    try { await env.DB.batch([first, ...stmts]); } catch (e) {
      if (/UNIQUE|constraint/i.test(String(e && e.message || e))) return 0;
      throw e;
    }
    return made;
  }
  return 0;
}

async function makeSingle(env, s, x, now, leagues) {
  const cat = siteCatalog(await routesRows(env));
  const stages = sideStages(cat, s, x);
  if (!stages) { console.error('career side', s.index, x.week, x.kind, 'no roads'); return [[], 0]; }
  const stmts = [];
  for (const tier of TIERS) {
    const mine = { ...x, ...sideCalendar(s, tierIndex(tier.id)).find((y) => y.week === x.week && y.kind === x.kind) };
    for (const c of champsOfTier(tier.id)) {
      // (driven in the historic car drawn for it: careerdata.js sideCars; the user, 14 Dec 2026, "have historic events instead")
      const k = checkEvent({ name: sideName(mine), rally: x.rally, car: carName(mine.car), rules: CAREER_RULES, stages,
        opens: x.opens, closes: x.closes }, cat, now);
      if (k.error) { console.error('career side', c.key, x.kind, k.error); continue; }
      const v = k.value;
      stmts.push(env.DB.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car, car_class, car_classes, rules,
        stages, opens, closes, created) VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(leagues.get(c.key), v.name, v.rally,
        v.car, v.car_class, v.car_classes ? JSON.stringify(v.car_classes) : null, JSON.stringify(v.rules), JSON.stringify(v.stages),
        v.opens, v.closes, now),
      env.DB.prepare(`INSERT INTO career_rounds (event_id, kind, side, season, tier, champ, no, by, created)
        VALUES (last_insert_rowid(), 'side', ?, ?, ?, ?, ?, ?, ?)`).bind(x.kind, s.index, tier.id, c.key, x.week, mine.sponsor || null, now));
    }
  }
  return [stmts, stmts.length / 2];
}

/** What a side event pays, in words (the app and the website show them). */
export function payText(kind, tierId) {
  const one = (k, f) => sidePay(k, tierId, f).map((p) => p.amount);
  const e = (n) => `€${Math.round(n).toLocaleString('en')}`;
  if (kind === 'test') return `${e(one('test', { stagesDone: 1 })[0])} a stage, ${e(one('test', { finished: true, minLife: 100 })[0])} more for a car with no part under 80 %`;
  if (kind === 'fanshow') {
    const [a, c] = one('fanshow', { finished: true, pos: 1 });
    return `${e(a)} to appear, up to ${e(c)} more for the fastest`;
  }
  if (kind === 'sponsor') {
    const [a, c] = one('sponsor', { finished: true, minLife: 100 });
    return `${e(a)} to finish, ${e(c)} more for a car with no part under ${SIDES.sponsor.pay.cleanLife} %`;
  }
  const [st, pr, pw] = one('weekend', { finished: true, pos: 1, powerPos: 1 });
  return `${e(st)} to finish, ${e(pr)} to the winner, up to ${e(pw)} on the Power Stage`;
}

const titleOf = (x) => (x.kind === 'sponsor' && x.sponsor ? `${sponsorOf(x.sponsor).name} Tour` : SIDES[x.kind].name);
/** A tier's side events of season s still to close: [{kind, title, week, opens, closes, rally, car, carName, rent}]. */
export const sidesLeft = (s, tierId, now) => (s.index < 0 ? [] : sideCalendar(s, tierIndex(tierId))).filter((x) => x.closes > now)
  .map((x) => ({ kind: x.kind, title: titleOf(x), week: x.week, opens: x.opens, closes: x.closes, rally: x.rally, car: x.car, carName: carName(x.car),
    rent: rentPrice(x.car, tierId) }));

/** The season's side events as a driver of championship `champ` (tier `tierId`) sees them: [{kind, name, about, week,
 *  opens, closes, rally, status, pay, sponsor, eventId, stages, car, me}] in calendar order. cars: the driver's
 *  career_cars rows; car: {id, name, rent (to borrow it), have ('own', 'rent' or null)}. */
export async function sidesOut(env, s, champ, tierId, cars, sid, now) {
  const plan = sideCalendar(s, tierIndex(tierId));
  const { results: rounds } = await env.DB.prepare(`SELECT x.event_id, x.side, x.no, e.name, e.opens, e.closes, e.stages, le.status AS my_status, le.done AS my_done,
        r.pos AS my_pos, r.earned AS my_earned, r.settled AS my_settled
      FROM career_rounds x JOIN league_events e ON e.id = x.event_id
      LEFT JOIN league_entries le ON le.event_id = x.event_id AND le.steam_id = ?3
      LEFT JOIN career_results r ON r.event_id = x.event_id AND r.steam_id = ?3
      WHERE x.kind = 'side' AND x.season = ?1 AND x.champ = ?2`).bind(s.index, champ, sid || '').all();
  return plan.map((x) => {
    const sp = x.sponsor ? sponsorOf(x.sponsor) : null;
    const base = { kind: x.kind, name: sideName(x), title: titleOf(x),
      about: SIDES[x.kind].about, week: x.week, opens: x.opens, closes: x.closes, rally: x.rally, places: x.places, pay: payText(x.kind, tierId),
      stages: sideStageCount(x), twist: x.twist ? { key: x.twist, name: TWISTS[x.twist].name, about: TWISTS[x.twist].about } : null,
      car: { id: x.car, name: carName(x.car), rent: rentPrice(x.car, tierId), have: haveOf(cars, x.car) },
      sponsor: sp ? { key: sp.key, name: sp.name, color: sp.color } : null };
    const r = rounds.find((y) => y.side === x.kind && y.no === x.week);
    return { ...base, eventId: r ? r.event_id : null, status: r ? eventStatus(r, now) : now < x.opens ? 'upcoming' : now < x.closes ? 'open' : 'closed',
      me: r && r.my_status ? meOf(r) : null };
  });
}
const haveOf = (cars, id) => { const mine = cars.filter((c) => c.car === id && !c.listed); return !mine.length ? null : mine.some((c) => c.source !== 'rent') ? 'own' : 'rent'; };
const meOf = (r) => ({ status: r.my_status, done: r.my_done || 0, pos: r.my_pos ?? null, earned: r.my_earned ?? null, settled: !!r.my_settled });
