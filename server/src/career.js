// CAREER (docs/career.md): the database side of src/careerdata.js's rules. The cron (careerTick, every 10 minutes)
// keeps the ten championships (official, unlisted leagues: leagues.career), makes each season's five rallies as it
// starts (one route a rally, 20 stages over three days: each tier drives the first 8, 12, 16, 18 or 20 of them, both
// championships of a tier the same), settles each rally once it has closed (start money, prize
// money, sponsors, a team's pay, reputation), ends the season (prizes, promotion and relegation, contracts) and, each
// week, pays the jobs done and charges an overdraft's interest; and runs the auction house (src/careerauction.js: the lots
// closed, the house's own each week). The API (/api/career...) is the app's and the website's: a driver's career, the
// garage, the dealer (each model's numbered run a season) and the auction house, the deals, the money, the standings;
// and a community event sanctioned for a tier. src/careerhooks.js has the money and what an event does for a career driver.

import { CARS, carByName } from './cars.js';
import { drawStages } from './cups.js';
import { SURFACE } from './conditions.js';
import { catalog, checkEvent, eventStatus, LIMITS, newCode, newLeagueId, OFFICIAL_OWNER, seasonStandings, text } from './leagues.js';
import { eventsStandings, routesRows } from './leaguesapi.js';
import { licenceHoldings, LICENCES, MEDALS, testId, medalOf, medalTimes } from './licences.js';
import { CAREER, CHAMPS, champMoved, champOf, carFitsChamp, carsOfChamp, careerWeather, challengeOf, CREWS, ECON, goalMet,
  INSURANCE, JOBS, jobsFor, makeOf, MAKES, objectiveUnits, OBJECTIVES, PRICES, prizeOf, promotionOf, purseOf, repairQuote,
  REP, repLevel, REP_LEVELS, rentPrice, ROTATIONS, roundRep, seasonAt, seasonByIndex, seeded, SLOTS,
  sponsorOf, SPONSORS, sponsorTerms, targetMet, TEAM_TERMS, teamOf, teamOffers, teamTerms, TEAMS, tierIndex,
  tierOf, TIERS, weekIndex, crewFee, premiumOf, overdraftOf, serviceRate, entryFee,
  champsOfTier, carsOfTier, historicOf, HISTORIC, PYRAMID, placesOf, shareOf, START_MONEY, rallyAt, rallyName, rallyWindow, routeLoops, routeSlots, ROUTE_LOOPS, AUCTION, carTier, PRODUCTION,
  runOf, OFF_WEEKS, sideCalendar, sideName, sidePay, sideRep, SIDES, FINALE_POINTS, FINALE_POWER, FINALE_LOOP, finaleSlots,
  isFinale, offSeasonOf, inOffSeason, dealSeason, BACKER, MARKET, GROUPS, groupsFor, groupName, dealGroups, imageOf, fitOf,
  TRAITS, TRAIT_NAMES, IMAGE, HOUSE_STORIES, nextPitchWindow, pitchWindow } from './careerdata.js';
import { applyAnswers, contextsOf, imageStmt, mediaQuestions, pressOut, quotesOf, roundQuestions } from './careerpress.js';
import { closePitches, marketOut, placePitches } from './careermarket.js';
import { calendarLinks } from './careercal.js';
import { makeSides, payText, sidesOut } from './careersides.js';
import { auctionOut, chassisText, closeAuctions, houseWeek, listCar, placeBid, relistHouse, sellToHouse, storiesOf,
  valueOf, withdrawLot } from './careerauction.js';
import { carName, carOf, chargeStmts, driverOf, epochOf, eur, moneyOf, newsStmt, partsOf, payStmt, teamContract, teamOfRow,
  tierOfChamp, wreckOf } from './careerhooks.js';

const DAY = 86400000, WEEK = 7 * DAY, HOUR = 3600000;
const ROUTE_STAGES = TIERS[TIERS.length - 1].stages;     // (a rally's whole route: the World tier's)
const parse = (s, d = null) => { try { return s ? JSON.parse(s) : d; } catch { return d; } };
const mark = (env, key) => env.DB.prepare('SELECT at FROM career_marks WHERE key = ?').bind(key).first();
const markStmt = (env, key, now) => env.DB.prepare('INSERT OR IGNORE INTO career_marks (key, at) VALUES (?, ?)').bind(key, now);
const memberStmt = (env, leagueId, sid, now) => env.DB.prepare(`INSERT OR IGNORE INTO league_members (league_id, steam_id, joined, role)
  VALUES (?, ?, ?, 'member')`).bind(leagueId, sid, now);
export const CAREER_HIDE = { stages: true, weather: true, times: false };   // (the results as they come in)

// ------------------------------------------------------------------ the championships and their rounds

/** The five championships' leagues, made if missing: Map key -> league id. (One query once they are there; the first
 *  time three: the missing ones made in one batch, the free plan's 50 queries a run.) */
export async function careerLeagues(env, now) {
  const all = async () => new Map((await env.DB.prepare('SELECT id, career FROM leagues WHERE career IS NOT NULL').all()).results
    .map((r) => [r.career, r.id]));
  const out = await all();
  const missing = CHAMPS.filter((c) => !out.has(c.key));
  if (!missing.length) return out;
  await env.DB.batch(missing.map((c) => {
    const t = tierOf(c.tier);
    const about = `${c.name}: ACR Daily CAREER's ${t.name} championship (${c.classes.join(', ')}). `
      + `Five rallies a season (${t.stages} stages each), the last the Season Finale; promotion and relegation group by group.`;
    return env.DB.prepare(`INSERT OR IGNORE INTO leagues (id, name, about, owner, public, code, created, official, unlisted, career)
      VALUES (?, ?, ?, ?, 0, ?, ?, 1, 1, ?)`).bind(newLeagueId(), c.name, about, OFFICIAL_OWNER.id, newCode(), now, c.key);
  }));
  return all();
}

/** The championships' season rows for a career season (made if missing, in one batch): Map key -> league_seasons row. */
async function seasonRows(env, leagues, s, now) {
  const ids = CHAMPS.map((c) => leagues.get(c.key));
  const read = async () => {
    const { results } = await env.DB.prepare(`SELECT * FROM league_seasons WHERE name = ? AND league_id IN (SELECT value FROM json_each(?))`)
      .bind(s.name, JSON.stringify(ids)).all();
    const byLeague = new Map(results.map((r) => [r.league_id, r]));
    return new Map(CHAMPS.filter((c) => byLeague.has(leagues.get(c.key))).map((c) => [c.key, byLeague.get(leagues.get(c.key))]));
  };
  const got = await read();
  const missing = CHAMPS.filter((c) => !got.has(c.key));
  if (!missing.length) return got;
  await env.DB.batch(missing.map((c) => env.DB.prepare(`INSERT INTO league_seasons (league_id, name, points, power, drop_worst, created)
    SELECT ?1, ?2, ?3, ?4, 0, ?5 WHERE NOT EXISTS (SELECT 1 FROM league_seasons WHERE league_id = ?1 AND name = ?2)`)
    .bind(leagues.get(c.key), s.name, JSON.stringify(CAREER.points), JSON.stringify(CAREER.power), now)));
  return read();
}

/** A season's rally `no` (1-5): its country (ROTATIONS) and route, the World tier's 20 stages over three days, each day
 *  a loop of stages driven twice (careerdata.js routeSlots): as many different stages as the country has, 10 at most
 *  (a road the other way counts: drawStages' twice), a few driven a third time where it has fewer (routeLoops). The
 *  same for every championship: each tier drives the route's first stages (TIERS[].stages). rand: seeded by season and
 *  rally (the same if drawn again). -> {rally, stages: [{track, day, service, weather, time}]} or null (no roads). */
export function drawRally(cat, s, no, rand = seeded(`rally:${s.index}:${no}`)) {
  const rally = ROTATIONS[s.quarter][no - 1];
  const r = cat.rallies.find((x) => x.name === rally);
  const pool = r ? r.stages.map((x) => ({ track: x.track, stageId: x.stageId, lengthM: x.lengthM })) : [];
  if (isFinale(no)) {                                     // (the Season Finale: one day, a loop of up to 5 roads driven twice)
    for (let k = FINALE_LOOP; k >= 2; k--) {
      const picks = drawStages(pool, Array.from({ length: k }, () => ({})), new Set(), null, rand, { twice: true });
      if (!picks) continue;
      return { rally, stages: finaleSlots().map((x) => ({ track: picks[x.at % k].track, day: 1, service: x.service,
        weather: careerWeather(rally, s.quarter, rand), time: x.time })) };
    }
    return null;
  }
  const most = ROUTE_LOOPS.reduce((a, n) => a + n, 0);
  for (let k = most; k >= ROUTE_LOOPS[0]; k--) {
    const picks = drawStages(pool, Array.from({ length: k }, () => ({})), new Set(), null, rand, { twice: true });
    if (!picks) continue;
    const loops = routeLoops(k);
    return { rally, stages: routeSlots().map((x) => ({ track: picks[loops[x.loop][x.at]].track, day: x.day, service: x.service,
      weather: careerWeather(rally, s.quarter, rand), time: x.time })) };
  }
  return null;
}
export { rallyName };

/** A season's five rallies in every championship, made once (the ones not over yet): each rally in one batch with its
 *  mark ('made:0:1'), so a run cut short never makes one twice. o.one: one rally a call (the cron's: the free plan's 50
 *  queries a run). -> how many events made. */
export async function makeSeason(env, s, now, o = {}) {
  if (await mark(env, `made:${s.index}`)) return 0;
  const { results: done } = await env.DB.prepare('SELECT key FROM career_marks WHERE key LIKE ?').bind(`made:${s.index}:%`).all();
  const have = new Set(done.map((r) => r.key));
  const todo = [];
  for (let no = 1; no <= CAREER.rallies; no++) {
    if (have.has(`made:${s.index}:${no}`)) continue;
    if (rallyWindow(s, no).closes < now + HOUR) continue;   // (over: a season the cron came late to)
    todo.push(no);
  }
  if (!todo.length) { await markStmt(env, `made:${s.index}`, now).run(); return 0; }
  const leagues = o.leagues || await careerLeagues(env, now);
  const cat = catalog(await routesRows(env));
  const seasons = await seasonRows(env, leagues, s, now);
  let made = 0;
  for (const no of todo) {
    const { opens, closes } = rallyWindow(s, no);
    const d = drawRally(cat, s, no);
    if (!d) { console.error('career rally', s.index, no, 'no roads'); continue; }   // (not marked: tried again next run)
    // (the mark first, a plain INSERT: made already, the whole batch fails)
    const stmts = [env.DB.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').bind(`made:${s.index}:${no}`, now)];
    let n = 0;
    for (const tier of TIERS) {
      for (const c of champsOfTier(tier.id)) {
        if (!seasons.get(c.key)) { console.error('career rally', c.key, no, 'no season row'); continue; }
        const k = checkEvent({ name: rallyName(no, d.rally), rally: d.rally, carClasses: c.classes, rules: tier.rules,
          hide: CAREER_HIDE, stages: d.stages.slice(0, isFinale(no) ? tier.finaleStages : tier.stages), opens, closes }, cat, now,
          { maxStages: ROUTE_STAGES });
        if (k.error) { console.error('career rally', c.key, no, k.error); continue; }
        const v = k.value;
        stmts.push(env.DB.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car, car_class, car_classes, rules,
          stages, opens, closes, created, hide) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(leagues.get(c.key), seasons.get(c.key).id,
          v.name, v.rally, v.car, v.car_class, v.car_classes ? JSON.stringify(v.car_classes) : null, JSON.stringify(v.rules),
          JSON.stringify(v.stages), v.opens, v.closes, now, v.hide ? JSON.stringify(v.hide) : null),
        env.DB.prepare(`INSERT INTO career_rounds (event_id, kind, season, tier, champ, no, created)
          VALUES (last_insert_rowid(), 'round', ?, ?, ?, ?, ?)`).bind(s.index, tier.id, c.key, no, now));
        n++;
      }
    }
    try { await env.DB.batch(stmts); } catch (e) {
      if (/UNIQUE|constraint/i.test(String(e && e.message || e))) continue;   // (another run made it)
      throw e;
    }
    made += n;
    if (o.one && n) return made;                          // (the next rally next run)
  }
  if (!o.one || made === 0) await markStmt(env, `made:${s.index}`, now).run();
  return made;
}

/** An event's results among a group's drivers only (sids: a Set): its rows and each stage's, placed again among them. */
export function groupView(x, sids) {
  if (!sids) return x;
  const rows = x.rows.filter((r) => sids.has(r.steamId));
  const placed = rows.filter((r) => r.rank != null && (r.status === 'finished' || r.classified)).sort((a, b) => a.rank - b.rank);
  const rank = new Map(placed.map((r, i) => [r.steamId, i + 1]));
  return { ...x, rows: rows.map((r) => ({ ...r, rank: rank.has(r.steamId) ? rank.get(r.steamId) : r.rank })),
    stages: (x.stages || []).map((st) => {
      const mine = st.filter((y) => sids.has(y.steamId));
      const order = mine.filter((y) => y.pos != null).sort((a, b) => a.pos - b.pos);
      const pos = new Map(order.map((y, i) => [y.steamId, i + 1]));
      return mine.map((y) => ({ ...y, pos: pos.has(y.steamId) ? pos.get(y.steamId) : y.pos }));
    }) };
}
/** A championship's season, or one of its groups' (sids: a Set of its drivers): its events (in order) and standings, the
 *  best 4 of 5 counting, the Finale's points x1.5. -> {season, events: [{id, no, name, rally, opens, closes, status, rows,
 *  stages, finale}], standings: [{steamId, name, country, rank, points, wins, finished, rounds, cells}]} */
export async function champSeason(env, leagueId, s, now, sids = null) {
  const srow = await env.DB.prepare('SELECT * FROM league_seasons WHERE league_id = ? AND name = ?').bind(leagueId, s.name).first();
  if (!srow) return { season: null, events: [], standings: [] };
  const { results: evs } = await env.DB.prepare(`SELECT e.id, r.no FROM league_events e LEFT JOIN career_rounds r ON r.event_id = e.id
    WHERE e.season_id = ? ORDER BY e.opens`).bind(srow.id).all();
  const st = await eventsStandings(env, evs.map((e) => e.id), now);
  const events = evs.map((e) => {
    const x = groupView(st.get(e.id), sids);
    return { id: e.id, no: e.no, name: x.ev.name, rally: x.ev.rally, opens: x.ev.opens, closes: x.ev.closes,
      status: eventStatus(x.ev, now), stagesN: JSON.parse(x.ev.stages).length, days: Math.max(1, ...JSON.parse(x.ev.stages).map((y) => y.day || 1)),
      rows: x.rows, stages: x.stages, finale: isFinale(e.no),
      ...(isFinale(e.no) ? { points: FINALE_POINTS, power: FINALE_POWER } : {}) };
  });
  const standings = seasonStandings({ points: CAREER.points, power: CAREER.power, best: CAREER.best }, events);
  for (const r of standings) r.rounds = events.filter((e) => e.rows.some((x) => x.steamId === r.steamId)).length;
  return { season: srow, events, standings };
}
/** The drivers of a championship's group now: Set of steam ids (grp null: group 1). */
export async function groupSids(env, champ, grp) {
  const { results } = await env.DB.prepare('SELECT steam_id FROM career_drivers WHERE champ = ? AND COALESCE(grp, 1) = ?').bind(champ, grp || 1).all();
  return new Set(results.map((r) => r.steam_id));
}
/** A championship's groups now: [{grp, name, n}]. */
export async function groupsOf(env, champ) {
  const { results } = await env.DB.prepare('SELECT COALESCE(grp, 1) AS g, COUNT(*) AS n FROM career_drivers WHERE champ = ? GROUP BY COALESCE(grp, 1) ORDER BY g')
    .bind(champ).all();
  return results.map((r) => ({ grp: r.g, name: groupName(r.g), n: r.n }));
}
/** The group a driver joining a championship goes into: the smallest there is. Never a new one mid-season (a group
 *  of one would race alone and be promoted for it): a group may grow past GROUPS.max until the next season's start
 *  deals them all again (dealSeasonGroups). */
export async function joinGroupStmt(env, sid, champ) {
  const gs = await groupsOf(env, champ);
  const best = gs.length ? gs.reduce((a, g) => (g.n < a.n ? g : a)).grp : 1;
  return env.DB.prepare('UPDATE career_drivers SET grp = ? WHERE steam_id = ?').bind(best, sid);
}
/** The career's opening (the user, 14 Dec 2026: "build with the seeding"): every driver who has started a career by
 *  the first season's start is placed by ACR Daily driver rating, the best 30 in World, the next 60 in Continental, 120
 *  in National, 240 in Club, the rest (and anyone with no rating) in Rookie; each seeded above Rookie gets the
 *  difference to that tier's start money (START_MONEY: a car of the tier and four rallies). rows: dealSeasonGroups'
 *  (changed in place: their champ). -> statements. */
async function seedStmts(env, rows, now) {
  const leagues = await careerLeagues(env, now);
  const order = [...rows].sort((a, b) => (b.rated != null) - (a.rated != null) || (b.rated || 0) - (a.rated || 0) || a.started - b.started);
  const stmts = [];
  let i = 0;
  for (const t of [...TIERS].reverse()) {
    if (t.id === 'rookie') break;
    const c = champsOfTier(t.id)[0];
    for (let n = 0; n < placesOf(t.id) && i < order.length; n++, i++) {
      const r = order[i];
      if (r.rated == null) { i = order.length; break; }        // (no rating: Rookie)
      if (r.champ !== c.key) {
        stmts.push(env.DB.prepare('UPDATE career_drivers SET champ = ?, grp = NULL, updated = ? WHERE steam_id = ?').bind(c.key, now, r.steam_id),
          env.DB.prepare('DELETE FROM league_members WHERE league_id = ? AND steam_id = ?').bind(leagues.get(r.champ), r.steam_id),
          memberStmt(env, leagues.get(c.key), r.steam_id, now));
      }
      const extra = START_MONEY[t.id] - CAREER.startMoney;
      stmts.push(payStmt(env, r.steam_id, 0, 'start', extra, 'seed', null, `Seeded in the ${c.name}`, now),
        newsStmt(env, r.steam_id, 'career', `The career opens: seeded in the ${c.name} by your driver rating, with ${eur(extra)} more to buy a car of its class`, now, extra));
      r.champ = c.key;
    }
  }
  return stmts;
}

/** A season's groups dealt (once, as it starts): each tier's drivers into its groups (PYRAMID; groups of 30), by driver
 *  rating, the strongest to each group in turn; the first season seeds the tiers first (seedStmts). -> true when dealt now. */
export async function dealSeasonGroups(env, s, now) {
  const key = `groups:${s.index}`;
  if (await mark(env, key)) return false;
  const { results } = await env.DB.prepare(`SELECT d.steam_id, d.champ, d.started, r.rating AS rated, COALESCE(r.rating, 1500) AS rating
    FROM career_drivers d LEFT JOIN ratings r ON r.steam_id = d.steam_id ORDER BY d.champ, rating DESC, d.steam_id`).all();
  const stmts = [env.DB.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').bind(key, now)];
  if (s.index === 0) stmts.push(...await seedStmts(env, results, now));   // (the career's first season: seeded by rating)
  for (const c of CHAMPS) {
    const sids = results.filter((r) => r.champ === c.key).sort((a, b) => b.rating - a.rating || (a.steam_id < b.steam_id ? -1 : 1))
      .map((r) => r.steam_id);
    for (const [sid, g] of dealGroups(sids, groupsFor(sids.length, c.tier))) {
      stmts.push(env.DB.prepare('UPDATE career_drivers SET grp = ? WHERE steam_id = ?').bind(g, sid));
    }
  }
  try { for (let i = 0; i < stmts.length; i += 90) await env.DB.batch(stmts.slice(i, i + 90)); } catch (e) {
    if (/UNIQUE|constraint/i.test(String(e && e.message || e))) return false;
    throw e;
  }
  return true;
}

// ------------------------------------------------------------------ a round settled

const surfaceOf = (rally) => SURFACE[String(rally || '').split(' · ')[0]] || 'Gravel';

/** A rally closed (or an off week's side event): each career driver's facts and money (start money, prize, the backer,
 *  sponsors, a team's pay), reputation, news and, after a championship rally, the press; once. A championship rally is
 *  placed within each driver's group: its own field, positions and purse (ROAD TO PRO, the user, 14 Dec 2026). */
export async function settleRound(env, round, now) {
  const x0 = (await eventsStandings(env, [round.event_id], now)).get(round.event_id);
  if (!x0) { await env.DB.prepare('UPDATE career_rounds SET settled = ? WHERE event_id = ?').bind(now, round.event_id).run(); return 0; }
  const ev = x0.ev;
  const { results: res } = await env.DB.prepare(`SELECT r.*, c.car AS model, c.condition FROM career_results r
    LEFT JOIN career_cars c ON c.id = r.car_id WHERE r.event_id = ? AND r.settled IS NULL`).bind(ev.id).all();
  const tier = tierOf(round.tier), M = tier.m;
  const side = round.kind === 'side' && SIDES[round.side] ? round.side : null;   // (an off week's: src/careersides.js)
  const champRound = round.kind === 'round';
  const inCareer = new Set(res.map((r) => r.steam_id));
  const sids = JSON.stringify([...inCareer]);
  // the drivers' rows (reputation, image, a rival called out) and, for a championship rally, every group's field
  const drivers = inCareer.size ? new Map(((await env.DB.prepare(`SELECT steam_id, rep, showman, professional, fans, rival, rival_season
    FROM career_drivers WHERE steam_id IN (SELECT value FROM json_each(?))`).bind(sids).all()).results).map((d) => [d.steam_id, d])) : new Map();
  const groupOf = new Map();
  const views = new Map();
  if (champRound) {
    const { results: all } = await env.DB.prepare('SELECT steam_id, COALESCE(grp, 1) AS grp FROM career_drivers WHERE champ = ?').bind(round.champ).all();
    for (const d of all) groupOf.set(d.steam_id, d.grp);
    for (const g of new Set(all.map((d) => d.grp))) views.set(g, groupView(x0, new Set(all.filter((d) => d.grp === g).map((d) => d.steam_id))));
  }
  const viewOf = (sid) => (champRound && views.get(groupOf.get(sid))) || x0;
  // (each driver's last finish before this one, and their active contracts with a team's spending: two queries for
  // the whole field, not a few a driver: the free plan's 50 a cron run)
  const prevs = inCareer.size ? new Map(((await env.DB.prepare(`SELECT steam_id, pos FROM (SELECT steam_id, pos, ROW_NUMBER() OVER
    (PARTITION BY steam_id ORDER BY started DESC) AS k FROM career_results WHERE steam_id IN (SELECT value FROM json_each(?1))
    AND settled IS NOT NULL AND finished = 1 AND event_id <> ?2) WHERE k = 1`).bind(sids, ev.id).all()).results)
    .map((p) => [p.steam_id, p.pos])) : new Map();
  const contracts = inCareer.size ? (await env.DB.prepare(`SELECT c.*, CASE WHEN c.kind = 'team' THEN (SELECT COALESCE(SUM(amount), 0)
    FROM career_ledger WHERE contract_id = c.id) END AS spent FROM career_contracts c WHERE c.state = 'active'
    AND c.steam_id IN (SELECT value FROM json_each(?))`).bind(sids).all()).results : [];
  const surface = surfaceOf(ev.rally);
  // the rival (Northwind Air, the press): one called out this season, else the driver just above in the group's
  // standings as the round opened (the leader: P2)
  const before = new Map();                              // group -> standings before this round
  if (champRound && round.no > 1) {
    const { results: prev } = await env.DB.prepare(`SELECT event_id, no FROM career_rounds WHERE kind = 'round' AND season = ? AND champ = ?
      AND no < ?`).bind(round.season, round.champ, round.no).all();
    const ps = await eventsStandings(env, prev.map((p) => p.event_id), now);
    for (const g of views.keys()) {
      const members = new Set([...groupOf].filter(([, k]) => k === g).map(([sid]) => sid));
      before.set(g, seasonStandings({ points: CAREER.points, power: CAREER.power },
        prev.filter((p) => ps.get(p.event_id)).map((p) => { const v = groupView(ps.get(p.event_id), members);
          return { id: p.event_id, status: 'closed', rows: v.rows, stages: v.stages, ...(isFinale(p.no) ? { points: FINALE_POINTS, power: FINALE_POWER } : {}) }; })));
    }
  }
  const s = seasonByIndex(round.season, epochOf(env));
  const pressCloses = champRound ? (round.no < CAREER.rallies ? rallyWindow(s, round.no + 1).opens : s.ends) : null;
  const nextName = champRound && round.no < CAREER.rallies ? rallyName(round.no + 1, ROTATIONS[s.quarter][round.no]) : `the ${seasonByIndex(round.season + 1).name} season`;
  const stmts = [];
  let settled = 0;
  for (const r of res) {
    const sid = r.steam_id;
    const drv = drivers.get(sid) || {};
    const { rows, stages } = viewOf(sid);
    const finishers = rows.filter((y) => y.status === 'finished');
    // (a side event: placed among its career drivers)
    const ranked = side ? finishers.filter((y) => inCareer.has(y.steamId)) : finishers;
    const row = rows.find((y) => y.steamId === sid);
    const finished = !!row && row.status === 'finished';
    const pos = finished ? (side ? ranked.findIndex((y) => y.steamId === sid) + 1 : row.rank) : null;
    const purse = side ? null : purseOf(round.tier, finishers.length, isFinale(round.no));
    const winnerMs = finishers.length ? finishers[0].totalMs : null;
    const last = stages[stages.length - 1] || [];
    const cond = parse(r.condition, {});
    const lives = Object.values(cond).filter((v) => typeof v === 'number');
    const bf = before.get(groupOf.get(sid)) || [];
    const bi = bf.findIndex((y) => y.steamId === sid);
    const called = drv.rival && drv.rival_season === round.season && drv.rival !== sid ? drv.rival : null;
    const rival = called || (bi > 0 ? bf[bi - 1].steamId : bi === 0 && bf[1] ? bf[1].steamId : null);
    const rivalRow = rival && rows.find((y) => y.steamId === rival);
    const myMake = MAKES[r.model];
    const others = finishers.filter((y) => MAKES[(carByName(y.car) || {}).id] !== myMake);
    const f = {
      finished, dnf: !finished, pos, finishers: ranked.length, surface,
      stageWins: stages.filter((st) => (st.find((y) => y.steamId === sid) || {}).pos === 1).length,
      powerPos: (last.find((y) => y.steamId === sid) || {}).pos || null,
      penaltyMs: row ? (row.penaltyMs || 0) + (row.stewardMs || 0) : 0,
      minLife: lives.length ? Math.min(...lives) : 100,
      gapPct: finished && winnerMs ? Math.round((row.totalMs - winnerMs) / winnerMs * 1000) / 10 : null,
      prevPos: prevs.has(sid) ? prevs.get(sid) : null,
      rival: rival || null,
      rivalBeaten: !!(finished && rivalRow && (rivalRow.status !== 'finished' || rivalRow.rank > row.rank)),
      makeBeaten: finished && (!others.length || others[0].rank > row.rank),
      ...(champRound ? { grp: groupOf.get(sid) || null } : {}),
      ...(side ? { side, stagesDone: stages.filter((st) => st.some((y) => y.steamId === sid)).length, rep: drv.rep || 0, started: true } : {}),
    };
    const pays = [];                                     // [{kind, amount, ref, note}]
    if (side) {
      sidePay(side, round.tier, f).forEach((p, i) => pays.push({ ...p, ref: `${p.kind}:${ev.id}:${i}` }));
    } else {
      pays.push({ kind: 'backer', amount: BACKER.retainer * M, ref: `backer:${ev.id}`, note: 'Your backer' });
      if (finished) {
        pays.push({ kind: 'startmoney', amount: ECON.startMoney * M, ref: `startmoney:${ev.id}` });
        const prize = prizeOf(pos, purse);
        if (prize) pays.push({ kind: 'prize', amount: prize, ref: `prize:${ev.id}`, note: `P${pos}` });
      }
    }
    let objectives = 0;
    if (champRound) {
      for (const c of contracts.filter((y) => y.steam_id === sid && y.signed <= r.started)) {
        const t = parse(c.terms, {});
        if (c.kind === 'sponsor') {
          const sp = sponsorOf(c.key);
          const name = sp ? sp.name : c.key;
          pays.push({ kind: 'retainer', amount: t.retainer, ref: `retainer:${ev.id}:${c.id}`, note: name });
          const units = objectiveUnits(t.obj, f);
          if (units && t.bonus) { pays.push({ kind: 'bonus', amount: t.bonus * units, ref: `bonus:${ev.id}:${c.id}`, note: name }); objectives++; }
          // (a warning, then the contract ends: its objective missed MARKET.dropMisses rallies running, or the trait it
          // wants under MARKET.dropFit; the user, 14 Dec 2026: "Warning, then drop")
          t.misses = units ? 0 : (t.misses || 0) + 1;
          const fit = fitOf(sp, imageOf(drv));
          const why = t.misses >= MARKET.dropMisses ? `"${OBJECTIVES[t.obj]}" missed ${t.misses} rallies running`
            : sp && fit < MARKET.dropFit ? `your ${TRAIT_NAMES[sp.wants]} image is down to ${fit}` : null;
          let state = 'active';
          if (why && !t.warned) {
            t.warned = now; t.misses = 0;
            stmts.push(newsStmt(env, sid, 'deal', `${name}: a warning. ${why[0].toUpperCase()}${why.slice(1)}; the next time, they end the contract`, now));
          } else if (why) {
            state = 'dropped';
            stmts.push(newsStmt(env, sid, 'deal', `${name} has ended your contract: ${why}. You keep what it paid`, now));
          }
          stmts.push(env.DB.prepare(`UPDATE career_contracts SET terms = ?, state = ?, ended = CASE WHEN ? = 'dropped' THEN ? ELSE ended END
            WHERE id = ?`).bind(JSON.stringify(t), state, state, now, c.id));
        } else if (c.kind === 'team') {
          const tm = teamOf(c.key);
          if (t.type === 'works' && finished) pays.push({ kind: 'salary', amount: t.salary, ref: `salary:${ev.id}`, note: tm ? tm.name : c.key });
          if (t.podium && finished && pos <= 3) pays.push({ kind: 'podium', amount: t.podium, ref: `podium:${ev.id}`, note: tm ? tm.name : c.key });
          if (t.challenge) {
            const ch = challengeOf(c.id, ev.id);
            if (objectiveUnits(ch, f)) pays.push({ kind: 'challenge', amount: t.challenge, ref: `challenge:${ev.id}`, note: OBJECTIVES[ch] });
          }
        }
      }
    }
    const earned = pays.reduce((a, p) => a + p.amount, 0);
    for (const p of pays) stmts.push(payStmt(env, sid, round.season, p.kind, p.amount, p.ref, ev.id, p.note, now));
    if (!finished) {                                     // (retired, or not finished in time: the truck, if the retirement didn't pay it)
      // left on a stage (no finish, no DNF: the app or the PC gone): the car as the app last saw it there (a DNF used
      // its reading and cleared it: careerDnf)
      const wreck = r.car_id ? wreckOf(parse(r.wreck)) : null;
      if (wreck) stmts.push(env.DB.prepare('UPDATE career_cars SET condition = ? WHERE id = ?').bind(JSON.stringify(wreck), r.car_id));
      const team = teamOfRow(contracts.find((y) => y.steam_id === sid && y.kind === 'team'));
      stmts.push(...chargeStmts(env, sid, round.season, team, [{ kind: 'recovery', amount: ECON.recovery * M, ref: `recovery:${ev.id}` }], ev.id, now));
    }
    const rep = side ? sideRep(side, f) : roundRep(f) + objectives * REP.objective;
    stmts.push(env.DB.prepare('UPDATE career_drivers SET rep = MAX(0, rep + ?), updated = ? WHERE steam_id = ?').bind(rep, now, sid));
    stmts.push(env.DB.prepare('UPDATE career_results SET pos = ?, finished = ?, facts = ?, earned = ?, settled = ? WHERE event_id = ? AND steam_id = ?')
      .bind(pos, finished ? 1 : 0, JSON.stringify(f), earned, now, ev.id, sid));
    stmts.push(newsStmt(env, sid, side ? 'side' : 'round', finished ? `${ev.name}: P${pos} of ${ranked.length}${earned ? `, ${eur(earned)}` : ''}`
      : `${ev.name}: retired${row && row.reason ? ` (${row.reason})` : ''}${earned ? `, ${eur(earned)}` : ''}`, now, earned || null));
    if (champRound && pressCloses > now) {               // the press: 3 questions on how it went (src/careerpress.js)
      const winner = finishers[0] && finishers[0].steamId !== sid ? finishers[0] : null;
      const rivalName = rival ? (rows.find((y) => y.steamId === rival) || {}).name || null : null;
      const ctx = { rally: ev.rally, pos, winner: winner ? winner.name : null, winnerSid: winner ? winner.steamId : null,
        rival: rivalName, rivalSid: rivalName ? rival : null, next: nextName };
      const qs = roundQuestions(`press:${ev.id}:${sid}`, contextsOf(f, { finale: isFinale(round.no), rival: rivalName }), ctx);
      stmts.push(env.DB.prepare(`INSERT OR IGNORE INTO career_press (steam_id, ref, kind, season, title, questions, opened, closes)
        VALUES (?, ?, 'round', ?, ?, ?, ?, ?)`).bind(sid, `round:${ev.id}`, round.season, `After ${ev.name}`, JSON.stringify(qs), now, pressCloses));
    }
    settled++;
  }
  stmts.push(env.DB.prepare('UPDATE career_rounds SET settled = ? WHERE event_id = ?').bind(now, ev.id));
  await env.DB.batch(stmts);
  return settled;
}

// ------------------------------------------------------------------ the season's end

/** A works team's car given back (its contract over): the team sells it through the auction house, as it is, an
 *  ex-works car (the cron puts it up: relistHouse). */
const worksBackStmt = (env, contractId) => env.DB.prepare(`UPDATE career_cars SET steam_id = 'house', source = 'house', origin = 'works',
  listed = NULL, contract_id = NULL WHERE contract_id = ? AND gone IS NULL`).bind(contractId);

/** Ends season k once all its rounds are settled, over a few cron runs (the free plan's 50 queries a run): a
 *  championship with drivers a run, in one batch led by its mark ('ended:0:rookie-m': its prizes, final standings,
 *  promotion and relegation; the empty ones' marks with the next), then the season's own in one batch led by
 *  'ended:0' (a promotion that waited a season for its licence, the contracts' goals and targets). A batch made by
 *  another run meanwhile fails whole. -> true when the season is over, 'partly' when a championship's was, else false. */
export async function endSeason(env, k, now) {
  if (k < 0 || await mark(env, `ended:${k}`)) return false;
  const open = await env.DB.prepare('SELECT COUNT(*) AS n FROM career_rounds WHERE season = ? AND settled IS NULL').bind(k).first();
  if (open && open.n) return false;
  const s = seasonByIndex(k, epochOf(env));
  const leagues = await careerLeagues(env, now);
  const [{ results: marks }, { results: drivers }, { results: finals }] = await env.DB.batch([
    env.DB.prepare('SELECT key FROM career_marks WHERE key LIKE ?').bind(`ended:${k}:%`),
    env.DB.prepare('SELECT * FROM career_drivers'),
    env.DB.prepare('SELECT * FROM career_seasons WHERE season = ?').bind(k)]);
  const champsDone = new Set(marks.map((m) => m.key.split(':')[2]));
  const ended = new Set(finals.map((f) => f.steam_id));  // (a driver moved by a championship ended earlier: not again)
  const batch = async (stmts) => {
    try { await env.DB.batch(stmts); return true; } catch (e) {
      if (/UNIQUE|constraint/i.test(String(e && e.message || e))) return false;   // (another run did it)
      throw e;
    }
  };
  const emptyMarks = [];
  for (const c of CHAMPS) {
    if (champsDone.has(c.key)) continue;
    const here = new Set(drivers.filter((d) => d.champ === c.key && !ended.has(d.steam_id)).map((d) => d.steam_id));
    const markIt = env.DB.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').bind(`ended:${k}:${c.key}`, now);
    if (!here.size) { emptyMarks.push(markIt); continue; }
    const grpOf = new Map(drivers.map((d) => [d.steam_id, d.grp || 1]));
    return await batch([markIt, ...emptyMarks, ...await champEndStmts(env, k, s, c, here, leagues, now, grpOf)]) ? 'partly' : false;   // (the next next run)
  }
  // the season's own: a promotion that waited a season for its licence (from before licences were dropped: taken now,
  // none is needed); the contracts
  const fin = new Map(finals.map((f) => [f.steam_id, f]));
  const moves = new Map();                               // sid -> {champ, rep, promo}
  const moveOf = (d) => { if (!moves.has(d.steam_id)) moves.set(d.steam_id, { from: d.champ, champ: d.champ, rep: 0 }); return moves.get(d.steam_id); };
  const stmts = [env.DB.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').bind(`ended:${k}`, now), ...emptyMarks];
  const waited = drivers.filter((d) => { const pr = parse(d.promo); return pr && pr.until <= k; });
  for (const d of waited) {
    const pr = parse(d.promo), m = moveOf(d);
    m.champ = pr.to; m.rep += REP.promoted; m.promo = null;
    stmts.push(newsStmt(env, d.steam_id, 'season', `Promoted to the ${champOf(pr.to).name}`, now));
  }
  // the seats left empty (no driver, or one who went down for starting no rally) filled from the tier below
  stmts.push(...vacancyStmts(env, k, drivers, finals, moves, now));
  const { results: contracts } = await env.DB.prepare(`SELECT c.*, (SELECT COALESCE(SUM(amount), 0) FROM career_ledger WHERE contract_id = c.id)
    AS spent FROM career_contracts c WHERE c.season = ? AND c.state = 'active'`).bind(k).all();
  const sponsored = JSON.stringify([...new Set(contracts.filter((c) => c.kind === 'sponsor').map((c) => c.steam_id))]);
  const [{ results: facts }, { results: lastSeason }] = contracts.some((c) => c.kind === 'sponsor') ? await env.DB.batch([
    env.DB.prepare(`SELECT r.steam_id, r.started, r.facts FROM career_results r JOIN career_rounds x ON x.event_id = r.event_id
      WHERE x.season = ? AND x.kind = 'round' AND r.steam_id IN (SELECT value FROM json_each(?))`).bind(k, sponsored),
    env.DB.prepare('SELECT steam_id, pos FROM career_seasons WHERE season = ? AND steam_id IN (SELECT value FROM json_each(?))').bind(k - 1, sponsored),
  ]) : [{ results: [] }, { results: [] }];
  for (const c of contracts) {
    const t = parse(c.terms, {});
    const f = fin.get(c.steam_id) || { pos: null, field: 0, rounds: 0 };
    const final = f.rounds >= CAREER.minRounds ? f.pos : null;
    if (c.kind === 'sponsor') {
      const fs = facts.filter((r) => r.steam_id === c.steam_id && r.started >= c.signed).map((r) => parse(r.facts)).filter(Boolean);
      const last = lastSeason.find((r) => r.steam_id === c.steam_id);
      const met = goalMet(t.goal, { final, rounds: fs.length, dnfs: fs.filter((x) => x.dnf).length,
        units: fs.reduce((a, x) => a + objectiveUnits(t.obj, x), 0), lastSeason: last ? last.pos : null });
      const sp = sponsorOf(c.key);
      if (met) stmts.push(payStmt(env, c.steam_id, k, 'goal', t.goalBonus, `goal:${c.id}`, null, sp ? sp.name : c.key, now));
      stmts.push(newsStmt(env, c.steam_id, 'deal', `${sp ? sp.name : c.key}: ${met ? 'the season\'s goal met' : 'the season\'s goal missed'}`, now, met ? t.goalBonus : null));
      t.met = met;
    } else {
      const tm = teamOf(c.key);
      const met = targetMet(t.target, final, Math.max(1, f.field));
      const d = drivers.find((x) => x.steam_id === c.steam_id);
      if (d) moveOf(d).rep += met ? REP.targetMet : REP.targetMissed;
      const left = Math.max(0, (t.budget || 0) + (c.spent || 0));
      if (t.leftover && left) stmts.push(payStmt(env, c.steam_id, k, 'leftover', Math.round(left * t.leftover), `leftover:${c.id}`, null, tm ? tm.name : c.key, now));
      stmts.push(env.DB.prepare('UPDATE career_drivers SET car_id = NULL WHERE steam_id = ? AND car_id IN (SELECT id FROM career_cars WHERE contract_id = ?)')
        .bind(c.steam_id, c.id), worksBackStmt(env, c.id));
      stmts.push(newsStmt(env, c.steam_id, 'deal', `${tm ? tm.name : c.key}: ${met ? 'the target met, they want you back' : 'the target missed'}`, now));
      t.met = met;
    }
    stmts.push(env.DB.prepare('UPDATE career_contracts SET state = \'ended\', ended = ?, terms = ? WHERE id = ?').bind(now, JSON.stringify(t), c.id));
  }
  for (const [sid, m] of moves) stmts.push(...moveStmts(env, leagues, sid, m, now));
  return batch(stmts);
}

/** A driver's move at a season's end: {from, champ, rep, promo (undefined: kept)} -> statements (their championship's
 *  league changed with it). */
function moveStmts(env, leagues, sid, m, now) {
  const out = [env.DB.prepare(`UPDATE career_drivers SET champ = ?, rep = MAX(0, rep + ?)${m.promo !== undefined ? ', promo = ?' : ''}, updated = ?
    WHERE steam_id = ?`).bind(...[m.champ, m.rep, ...(m.promo !== undefined ? [m.promo] : []), now, sid])];
  if (m.from && m.champ !== m.from) {
    // (a new championship: its group dealt as the next season starts, dealSeasonGroups)
    out.push(env.DB.prepare('UPDATE career_drivers SET grp = NULL WHERE steam_id = ?').bind(sid));
    out.push(env.DB.prepare('DELETE FROM league_members WHERE league_id = ? AND steam_id = ?').bind(leagues.get(m.from), sid),
      memberStmt(env, leagues.get(m.champ), sid, now));
  }
  return out;
}

/** A championship's season over, group by group: its drivers' (`here`: in it now) final places in their group, prizes,
 *  promotion and relegation (results only: no licence needed, the user, 14 Dec 2026). -> statements. */
async function champEndStmts(env, k, s, c, here, leagues, now, grpOf = new Map()) {
  const stmts = [];
  const groups = [...new Set([...here].map((sid) => grpOf.get(sid) || 1))].sort((a, b) => a - b);
  // (the tier's up and down shared out between its groups: PYRAMID, 5 a group when the pyramid is full; a tier with
  // empty seats sends that many fewer down: they would only come back up to fill them)
  const empty = Math.max(0, placesOf(c.tier) - here.size);
  const ups = shareOf(PYRAMID[c.tier].up, groups.length), downs = shareOf(Math.max(0, PYRAMID[c.tier].down - empty), groups.length);
  for (const [i, g] of groups.entries()) {
    const members = new Set([...here].filter((sid) => (grpOf.get(sid) || 1) === g));
    stmts.push(...await groupEndStmts(env, k, s, c, members, g, leagues, now, ups[i], downs[i]));
  }
  return stmts;
}
async function groupEndStmts(env, k, s, c, here, grp, leagues, now, nUp = null, nDown = null) {
  const cs = await champSeason(env, leagues.get(c.key), s, now, here);
  const rows = await withAbsent(env, cs.standings.filter((r) => here.has(r.steamId)), here);
  const p = promotionOf(rows, c.tier, nUp, nDown);
  const field = p.classified.length;
  const M = tierOf(c.tier).m;
  const stmts = [];
  for (const [i, r] of rows.entries()) {
    const classified = r.rounds >= CAREER.minRounds;
    const pos = i + 1;
    // (season prizes and the title for drivers who drove; a season not driven: 0 points, and down, past the 10 too)
    const prize = r.rounds && pos <= ECON.seasonPrizes.length ? ECON.seasonPrizes[pos - 1] * M : 0;
    if (prize) stmts.push(payStmt(env, r.steamId, k, 'season', prize, `season:${k}`, null, `${c.name}: P${pos}`, now));
    let outcome = 'stay', champ = c.key, rep = pos === 1 && r.rounds ? REP.champion : 0, promo;
    const below = champMoved(c.key, -1);
    if (p.up.includes(r.steamId) && r.rounds) {
      outcome = 'up'; champ = champMoved(c.key, 1); rep += REP.promoted; promo = null;
    } else if (below && (p.down.includes(r.steamId) || !r.rounds)) { outcome = 'down'; champ = below; rep += REP.relegated; promo = null; }
    stmts.push(env.DB.prepare(`INSERT OR REPLACE INTO career_seasons (season, steam_id, champ, pos, field, points, rounds, outcome, created, grp)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(k, r.steamId, c.key, classified ? pos : null, field, r.points, r.rounds, outcome, now, grp));
    const what = { up: `promoted to the ${champOf(champ).name}`, down: `relegated to the ${champOf(champ).name}`, stay: 'staying' }[outcome];
    stmts.push(newsStmt(env, r.steamId, 'season', `${s.name}, ${c.name} group ${groupName(grp)}: ${r.rounds ? `P${pos} of ${field}` : 'no rally driven, 0 points'}; ${what}`, now, prize || null));
    if (outcome === 'up') {
      const money = ECON.promotion * tierOf(champOf(champ).tier).m;
      stmts.push(payStmt(env, r.steamId, k, 'promotion', money, `promotion:${k}`, null, champOf(champ).name, now));
    }
    stmts.push(...moveStmts(env, leagues, r.steamId, { from: c.key, champ, rep, promo }, now));
  }
  return stmts;
}

/** A group's standings with its drivers who drove no rally added at the bottom, 0 points (their names from players). */
export async function withAbsent(env, rows, members) {
  const missing = [...members].filter((sid) => !rows.some((r) => r.steamId === sid));
  if (!missing.length) return rows;
  const { results } = await env.DB.prepare('SELECT steam_id, name, country FROM players WHERE steam_id IN (SELECT value FROM json_each(?))')
    .bind(JSON.stringify(missing)).all();
  const who = new Map(results.map((r) => [r.steam_id, r]));
  return [...rows, ...missing.map((sid) => ({ steamId: sid, name: (who.get(sid) || {}).name || 'Driver', country: (who.get(sid) || {}).country || null,
    points: 0, wins: 0, finished: 0, rounds: 0, cells: {} })).sort((a, b) => a.name.localeCompare(b.name))];
}

/** A season's empty seats filled (its end, once every championship has ended): from the top down, each tier short of
 *  its seats (PYRAMID: World 30, Continental 60, National 120, Club 240) takes the best of the tier below who stayed
 *  (their places in their groups: every group's P1 still there, then every P2...), promoted as the others were.
 *  drivers: career_drivers as they are now (the championships' moves made); finals: the season's career_seasons rows.
 *  moves: the season's other moves (sid -> {from, champ, rep}), added to. -> statements (news, prize, the row's outcome). */
export function vacancyStmts(env, k, drivers, finals, moves, now) {
  const where = new Map(drivers.map((d) => [d.steam_id, (moves.get(d.steam_id) || {}).champ || d.champ]));
  const stmts = [];
  for (let ti = TIERS.length - 1; ti > 0; ti--) {
    const tier = TIERS[ti], c = champsOfTier(tier.id)[0], from = champsOfTier(TIERS[ti - 1].id)[0];
    let free = placesOf(tier.id) - [...where.values()].filter((x) => x === c.key).length;
    if (free <= 0) continue;
    const best = finals.filter((f) => f.champ === from.key && f.outcome === 'stay' && f.pos != null && where.get(f.steam_id) === from.key)
      .sort((a, b) => a.pos - b.pos || (a.grp || 1) - (b.grp || 1));
    for (const f of best) {
      if (free-- <= 0) break;
      where.set(f.steam_id, c.key);
      const m = moves.get(f.steam_id) || { from: from.key, champ: from.key, rep: 0 };
      m.champ = c.key; m.rep += REP.promoted;
      moves.set(f.steam_id, m);
      stmts.push(env.DB.prepare(`UPDATE career_seasons SET outcome = 'up' WHERE season = ? AND steam_id = ?`).bind(k, f.steam_id),
        payStmt(env, f.steam_id, k, 'promotion', ECON.promotion * tier.m, `promotion:${k}`, null, c.name, now),
        newsStmt(env, f.steam_id, 'season', `A seat free in the ${c.name}: promoted`, now));
    }
  }
  return stmts;
}

// ------------------------------------------------------------------ jobs, licences, interest

const dayStr = (t) => new Date(t).toISOString().slice(0, 10);
/** The activities a week [from, to) had, for the jobs: the rows of each (jobsMap folds them). sids: these drivers
 *  (null: every career driver). */
export async function jobsDone(env, from, to, sids = null) {
  const who = sids ? JSON.stringify(sids) : null;
  const inWho = (col) => (who ? `${col} IN (SELECT value FROM json_each(?3))` : `${col} IN (SELECT steam_id FROM career_drivers)`);
  const q = (sql, a = from, z = to) => (who ? env.DB.prepare(sql).bind(a, z, who) : env.DB.prepare(sql).bind(a, z));
  const [daily, top, tt, remix, co, press, lc] = await env.DB.batch([
    q(`SELECT steam_id AS s, COUNT(*) AS n FROM runs WHERE status = 'finished' AND created >= ?1 AND created < ?2 AND ${inWho('steam_id')} GROUP BY steam_id`),
    // (daily_results by date: the week's seven days)
    q(`SELECT steam_id AS s, COUNT(*) AS n FROM daily_results WHERE place IS NOT NULL AND place * 2 <= field AND date >= ?1 AND date < ?2
      AND ${inWho('steam_id')} GROUP BY steam_id`, dayStr(from), dayStr(to)),
    q(`SELECT steam_id AS s, COUNT(*) AS n FROM tt_runs WHERE status = 'finished' AND created >= ?1 AND created < ?2 AND ${inWho('steam_id')} GROUP BY steam_id`),
    q(`SELECT steam_id AS s, COUNT(*) AS n FROM hc_runs WHERE state = 'finished' AND created >= ?1 AND created < ?2 AND ${inWho('steam_id')} GROUP BY steam_id`),
    q(`SELECT p.s, COUNT(*) AS n FROM (SELECT driver AS s, created, status FROM copilot_runs UNION ALL SELECT codriver AS s, created, status FROM copilot_runs) p
      WHERE p.status = 'finished' AND p.created >= ?1 AND p.created < ?2 AND ${inWho('p.s')} GROUP BY p.s`),
    // (the press answered: src/careerpress.js)
    q(`SELECT steam_id AS s, COUNT(*) AS n FROM career_press WHERE answers IS NOT NULL AND done >= ?1 AND done < ?2 AND ${inWho('steam_id')}
      GROUP BY steam_id`),
    q(`SELECT steam_id AS s, test, total_ms FROM lc_runs WHERE at >= ?1 AND at < ?2 AND ${inWho('steam_id')}`),
  ]);
  return { daily, top, tt, remix, co, press, lc };
}
/** jobsDone's rows -> Map sid -> Set(job keys done). */
export function jobsMap(r) {
  const out = new Map();
  const add = (sid, k) => { if (!out.has(sid)) out.set(sid, new Set()); out.get(sid).add(k); };
  for (const x of r.daily.results) if (x.n >= 3) add(x.s, 'daily3');
  for (const x of r.top.results) if (x.n) add(x.s, 'dailyTop');
  for (const x of r.tt.results) if (x.n) add(x.s, 'tt');
  for (const x of r.remix.results) if (x.n) add(x.s, 'remix');
  for (const x of r.co.results) if (x.n) add(x.s, 'codriver');
  for (const x of r.press.results) if (x.n) add(x.s, 'press');
  for (const x of r.lc.results) {
    const lic = LICENCES.find((l) => x.test.startsWith(`${l.id}-`));
    const t = lic && lic.tests.find((y) => testId(lic, y) === x.test);
    if (t && medalOf(medalTimes(t), x.total_ms) === 'gold') add(x.s, 'licGold');
  }
  return out;
}
const weekJobs = async (env, wk, sids = null) => {
  const from = epochOf(env) + wk * WEEK;
  return jobsMap(await jobsDone(env, from, from + WEEK, sids));
};

/** The licence money a driver is owed (each once: the refs), from their lc_runs rows (their best run of each test) and
 *  the career's start: each test's medal (ECON.licenceMedals: bronze, then silver and gold for the difference), each
 *  licence earned (a medal on all its tests) and earned in gold. Medals already held as the career started don't pay
 *  (d.lic_start: {test: medal}; a career from before it: what was won before its start), only a better one after.
 *  Paid at the licence's tier's M. -> [{kind, amount, ref, note}] */
export function licenceMoney(d, rows) {
  const start = parse(d.lic_start);
  const runs = new Map(rows.map((r) => [r.test, r]));
  const rank = (m) => (m ? 3 - MEDALS.indexOf(m) : 0);             // none 0, bronze 1, silver 2, gold 3
  const out = [];
  for (const lic of LICENCES) {
    if (!lic.tests.length) continue;
    const M = tierOf(lic.id).m;
    let all = true, allGold = true, allBefore = true, allGoldBefore = true;
    for (const t of lic.tests) {
      const id = testId(lic, t), r = runs.get(id);
      const m = r ? medalOf(medalTimes(t), r.total_ms) : null;
      const had = start ? (start[id] || null) : (r && r.at <= d.started ? m : null);
      if (!m) all = false;
      if (m !== 'gold') allGold = false;
      if (!had) allBefore = false;
      if (had !== 'gold') allGoldBefore = false;
      for (const k of ['bronze', 'silver', 'gold']) {
        if (rank(k) > rank(m) || rank(k) <= rank(had)) continue;
        const step = ECON.licenceMedals[k] - (k === 'bronze' ? 0 : ECON.licenceMedals[k === 'gold' ? 'silver' : 'bronze']);
        out.push({ kind: k === 'gold' ? 'gold' : 'medal', amount: step * M, ref: `${k}:${id}`, note: `${lic.prefix}${t.n} ${k}` });
      }
    }
    if (all && !allBefore) out.push({ kind: 'licence', amount: ECON.licence * M, ref: `licence:${lic.id}`, note: `${lic.name} licence` });
    if (allGold && !allGoldBefore) out.push({ kind: 'goldlicence', amount: ECON.goldLicence * M, ref: `goldlicence:${lic.id}`, note: `${lic.name} licence in gold` });
  }
  return out;
}
/** The medals a driver holds now ({test: medal}), kept as their career starts (career_drivers.lic_start). */
export const medalsHeld = (rows) => {
  const out = {};
  for (const lic of LICENCES) for (const t of lic.tests) {
    const r = rows.find((x) => x.test === testId(lic, t));
    const m = r ? medalOf(medalTimes(t), r.total_ms) : null;
    if (m) out[testId(lic, t)] = m;
  }
  return out;
};
const lcRows = async (env, sid) => (await env.DB.prepare('SELECT test, total_ms, at FROM lc_runs WHERE steam_id = ?').bind(sid).all()).results || [];

/** What a driver is owed and not paid yet: this week's and last week's jobs, the licences' medals and licences
 *  (licenceMoney), a promotion that waited for its licence (from before licences were dropped). Each once (the refs). */
export async function catchUp(env, d, now) {
  const s = seasonAt(now, epochOf(env)), wk = weekIndex(now, epochOf(env)), tier = tierOfChamp(d.champ), M = tierOf(tier).m;
  const stmts = [];
  for (const w of [wk - 1, wk]) {
    if (w < 0 || epochOf(env) + (w + 1) * WEEK <= d.started) continue;
    const done = (await weekJobs(env, w, [d.steam_id])).get(d.steam_id) || new Set();
    for (const j of jobsFor(w, tier)) {
      if (done.has(j.key)) stmts.push(payStmt(env, d.steam_id, s.index, 'job', j.pay, `job:${w}:${j.key}`, null, j.name, now));
    }
  }
  for (const x of licenceMoney(d, await lcRows(env, d.steam_id))) {
    stmts.push(payStmt(env, d.steam_id, s.index, x.kind, x.amount, x.ref, null, x.note, now));
  }
  const pr = parse(d.promo);
  if (pr && pr.until === s.index) {
    const leagues = await careerLeagues(env, now);
    stmts.push(env.DB.prepare('UPDATE career_drivers SET champ = ?, promo = NULL, rep = rep + ?, updated = ? WHERE steam_id = ?')
      .bind(pr.to, REP.promoted, now, d.steam_id),
    env.DB.prepare('DELETE FROM league_members WHERE league_id = ? AND steam_id = ?').bind(leagues.get(d.champ), d.steam_id),
    memberStmt(env, leagues.get(pr.to), d.steam_id, now),
    payStmt(env, d.steam_id, s.index, 'promotion', ECON.promotion * tierOf(champOf(pr.to).tier).m, `promotion:${s.index - 1}`, null, champOf(pr.to).name, now),
    newsStmt(env, d.steam_id, 'season', `Promoted to the ${champOf(pr.to).name}`, now));
  }
  if (!stmts.length) return 0;
  const before = await env.DB.prepare('SELECT COUNT(*) AS n FROM career_ledger WHERE steam_id = ?').bind(d.steam_id).first();
  await env.DB.batch(stmts);
  const after = await env.DB.prepare('SELECT COUNT(*) AS n FROM career_ledger WHERE steam_id = ?').bind(d.steam_id).first();
  return after.n - before.n;
}

/** A week over (once): every driver's jobs of it paid, and 4 % of an overdraft charged. */
export async function weekOver(env, wk, now) {
  if (wk < 0 || await mark(env, `week:${wk}`)) return false;
  const { results: drivers } = await env.DB.prepare('SELECT steam_id, champ, started FROM career_drivers').all();
  const done = await weekJobs(env, wk);
  const season = seasonAt(epochOf(env) + wk * WEEK, epochOf(env)).index;
  const stmts = [];
  const { results: bal } = await env.DB.prepare(`SELECT steam_id, SUM(amount) AS m FROM career_ledger WHERE contract_id IS NULL
    GROUP BY steam_id HAVING SUM(amount) < 0`).all();
  for (const d of drivers) {
    const tier = tierOfChamp(d.champ);
    const set = done.get(d.steam_id);
    if (set && epochOf(env) + (wk + 1) * WEEK > d.started) {
      for (const j of jobsFor(wk, tier)) if (set.has(j.key)) stmts.push(payStmt(env, d.steam_id, season, 'job', j.pay, `job:${wk}:${j.key}`, null, j.name, now));
    }
    const b = bal.find((x) => x.steam_id === d.steam_id);
    if (b) {
      const interest = Math.ceil(-b.m * ECON.interest);
      stmts.push(chargeStmts(env, d.steam_id, season, null, [{ kind: 'interest', amount: interest, ref: `interest:${wk}`, note: eur(-b.m) }], null, now)[0]);
      stmts.push(newsStmt(env, d.steam_id, 'money', `Overdraft interest: ${eur(interest)} on ${eur(-b.m)}`, now, -interest));
    }
  }
  // (the image: each trait a step back toward 50, so the latest answers count most: careerdata.js IMAGE)
  const toward = (k) => `${k} = ${k} + (${k} < ${IMAGE.start}) * ${IMAGE.drift} - (${k} > ${IMAGE.start}) * ${IMAGE.drift}`;
  stmts.push(env.DB.prepare(`UPDATE career_drivers SET ${TRAITS.map(toward).join(', ')}`));
  stmts.push(markStmt(env, `week:${wk}`, now));
  for (let i = 0; i < stmts.length; i += 80) await env.DB.batch(stmts.slice(i, i + 80));
  return true;
}

// ------------------------------------------------------------------ the press

/** The media day (once a season, as the off-season starts): 5 questions for every career driver, open until the next
 *  season starts. -> how many. */
export async function mediaDay(env, s, now) {
  const next = seasonByIndex(s.index + 1, epochOf(env));
  const key = `media:${next.index}`;
  if (await mark(env, key)) return 0;
  const { results } = await env.DB.prepare('SELECT steam_id FROM career_drivers').all();
  const stmts = [env.DB.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').bind(key, now),
    ...results.map((d) => mediaStmt(env, d.steam_id, next, now, s.ends))];
  try { for (let i = 0; i < stmts.length; i += 90) await env.DB.batch(stmts.slice(i, i + 90)); } catch (e) {
    if (/UNIQUE|constraint/i.test(String(e && e.message || e))) return 0;
    throw e;
  }
  return results.length;
}
/** A driver's media day for season `next` (its row; INSERT OR IGNORE): closes as given. */
const mediaStmt = (env, sid, next, now, closes) => env.DB.prepare(`INSERT OR IGNORE INTO career_press (steam_id, ref, kind, season, title,
  questions, opened, closes) VALUES (?, ?, 'media', ?, ?, ?, ?, ?)`).bind(sid, `media:${next.index}`, next.index, `Media day · ${next.name}`,
  JSON.stringify(mediaQuestions(`media:${next.index}:${sid}`, { season: next.name })), now, closes);

/** The press not answered by its close: "no comment" (the image's cost), a few a run. -> how many. */
export async function closePress(env, now, limit = 30) {
  const { results } = await env.DB.prepare(`SELECT p.*, d.showman, d.professional, d.fans FROM career_press p JOIN career_drivers d
    ON d.steam_id = p.steam_id WHERE p.done IS NULL AND p.closes <= ? ORDER BY p.closes LIMIT ?`).bind(now, limit).all();
  if (!results.length) return 0;
  const stmts = [];
  const images = new Map();
  for (const r of results) {
    const img = images.get(r.steam_id) || imageOf(r);
    const a = applyAnswers(img, JSON.parse(r.questions || '[]'), []);
    images.set(r.steam_id, a.image);
    stmts.push(env.DB.prepare('UPDATE career_press SET done = ? WHERE id = ? AND done IS NULL').bind(now, r.id));
  }
  for (const [sid, img] of images) stmts.push(imageStmt(env, sid, img, now));
  await env.DB.batch(stmts);
  return results.length;
}

/** POST /api/career/press {id, answers: [index per question, -1: no comment]}: an interview answered (once): the image
 *  moved, a rival called out told (and theirs for the season), the quotes public. -> {ok, image, fx} or {error, status}. */
export async function answerPress(env, d, b, now) {
  const r = await env.DB.prepare('SELECT * FROM career_press WHERE id = ? AND steam_id = ?').bind(Math.round(+b.id) || 0, d.steam_id).first();
  if (!r) return { error: 'no such interview', status: 404 };
  if (r.done || now >= r.closes) return { error: 'this interview is over', status: 409 };
  const qs = JSON.parse(r.questions || '[]');
  const answers = qs.map((_, i) => { const k = Math.round(+((b.answers || [])[i])); return Number.isInteger(k) && k >= -1 ? k : -1; });
  const a = applyAnswers(imageOf(d), qs, answers);
  const res = await env.DB.prepare('UPDATE career_press SET answers = ?, done = ? WHERE id = ? AND done IS NULL').bind(JSON.stringify(answers), now, r.id).run();
  if (!res.meta.changes) return { error: 'this interview is over', status: 409 };
  const stmts = [imageStmt(env, d.steam_id, a.image, now)];
  if (a.rival && a.rival !== d.steam_id) {
    const me = await env.DB.prepare('SELECT name FROM players WHERE steam_id = ?').bind(d.steam_id).first();
    const quote = a.quotes.find((x) => x.t) || {};
    const season = seasonAt(now, epochOf(env)).index;
    stmts.push(env.DB.prepare('UPDATE career_drivers SET rival = ?, rival_season = ? WHERE steam_id = ?').bind(a.rival, season, d.steam_id),
      env.DB.prepare('UPDATE career_drivers SET rival = ?, rival_season = ? WHERE steam_id = ? AND (rival IS NULL OR rival_season IS NOT ?)')
        .bind(d.steam_id, season, a.rival, season),
      newsStmt(env, a.rival, 'press', `${(me && me.name) || 'A driver'} called you out (${r.title.replace(/^After /, 'after ')}): "${quote.t || ''}"`, now));
  }
  await env.DB.batch(stmts);
  return { ok: true, image: a.image, fx: a.fx };
}

/** The cron (every 10 minutes): the rallies closed settled, last season ended, the championships and this season's
 *  rallies made, last week's jobs and interest, the auction house's lots closed and its own put up. One heavy job a
 *  run, in this order (two rounds settled, or a championship's season ended, or a rally made, or side events), the rest
 *  next run: within the free plan's 50 queries a cron run, shared with the other ticks (about 30 at most here). */
export async function careerTick(env, now = Date.now()) {
  if (now < epochOf(env)) return { before: true };
  const s = seasonAt(now, epochOf(env));
  const leagues = await careerLeagues(env, now);
  // (the rounds nobody drove in the career: settled at once)
  await env.DB.prepare(`UPDATE career_rounds SET settled = ?1 WHERE settled IS NULL
    AND NOT EXISTS (SELECT 1 FROM career_results r WHERE r.event_id = career_rounds.event_id)
    AND event_id IN (SELECT id FROM league_events WHERE closes + ?2 < ?1)`).bind(now, LIMITS.graceMs).run();
  const { results: due } = await env.DB.prepare(`SELECT r.* FROM career_rounds r JOIN league_events e ON e.id = r.event_id
    WHERE r.settled IS NULL AND e.closes + ? < ? ORDER BY e.closes LIMIT 2`).bind(LIMITS.graceMs, now).all();   // (about 9 queries a round)
  let settled = 0;
  for (const r of due) settled += await settleRound(env, r, now);
  let busy = due.length > 0;
  // the season's end: as its off-season (week 13) starts, once its Finale is settled; a season the cron came late to,
  // as the next one runs (a championship a run: 'partly')
  let end = busy ? false : await endSeason(env, s.index - 1, now);
  if (!busy && end !== 'partly' && inOffSeason(s, now)) { const e2 = await endSeason(env, s.index, now); if (e2) end = e2; }
  busy = busy || end === 'partly';
  // the season's groups dealt as it starts (last season's moves made first), then the pre-season pitches closed
  const dealt = busy || !(s.index === 0 || await mark(env, `ended:${s.index - 1}`)) ? false : await dealSeasonGroups(env, s, now);
  const pitched = busy ? 0 : await closePitches(env, now, epochOf(env));
  busy = busy || pitched > 0;
  const made = busy ? 0 : await makeSeason(env, s, now, { one: true, leagues });   // (a rally a run until the season is made)
  busy = busy || made > 0;
  const sides = busy ? 0 : await makeSides(env, s, now, leagues);   // (the off weeks' side events, a week ahead)
  busy = busy || sides > 0;
  const media = busy || !inOffSeason(s, now) ? 0 : await mediaDay(env, s, now);   // (the next season's media day)
  busy = busy || media > 0;
  const press = busy ? 0 : await closePress(env, now);
  const week = await weekOver(env, weekIndex(now, epochOf(env)) - 1, now);
  // the auction house: the lots closed, the house's cars put up, its lots of the week
  const closed = busy ? 0 : await closeAuctions(env, now);
  const relisted = await relistHouse(env, now);
  const lots = await houseWeek(env, weekIndex(now, epochOf(env)), now);
  return { season: s.name, week: s.week, made, sides, rounds: due.length, settled, ended: end === true, dealt, pitched, media, press,
    weekOver: week, auctions: { closed, relisted, lots } };
}

// ------------------------------------------------------------------ the API

const SID = /^\d{17}$/;
const LEDGER_SHOWN = 60;

/** A driver's cars as the app shows them: each with its story, its market value (the auction house's estimate, the
 *  house's price at once) and the garage's bill. */
async function carsOut(env, cars, d, tierId, epoch) {
  const stories = await storiesOf(env, cars.map((c) => c.id));
  return cars.map((c) => {
    const info = CARS.find((x) => x.id === c.car) || {};
    const condition = parse(c.condition, {});
    const own = c.source !== 'rent' && c.source !== 'works';
    const v = own ? valueOf(c, stories.get(c.id)) : null;
    return { id: c.id, car: c.car, name: info.name || c.car, cls: info.cls || null, make: MAKES[c.car] || null, source: c.source,
      paid: c.paid, condition, km: Math.round(c.km * 10) / 10, rounds: c.rounds, active: d.car_id === c.id,
      fits: carFitsChamp(c.car, d.champ), chassis: chassisText(c, epoch), origin: c.origin || null, story: stories.get(c.id),
      value: v ? v.guide : 0, estimate: v ? { lo: v.lo, hi: v.hi } : null, house: v ? v.house : 0, listed: c.listed || null,
      rent: c.source === 'rent' ? rentPrice(c.car) : 0,
      repair: repairQuote(condition, null, tierId, d.crew, !!d.insured), contractId: c.contract_id || null };
  });
}
/** The showroom: every tier's cars (any car may be bought: a collection; one of the driver's championship's classes
 *  races), each model's run in the batch on sale (in the off-season, the next season's) and how many are left of it.
 *  tier: the driver's (its cars and the tier above's first). */
async function dealerOut(env, s, tier, now) {
  const bi = dealSeason(s, now), batch = seasonByIndex(bi, epochOf(env));
  const { results } = await env.DB.prepare(`SELECT car, COUNT(*) AS n FROM career_cars WHERE batch = ? AND chassis IS NOT NULL GROUP BY car`)
    .bind(bi).all();
  const sold = new Map(results.map((r) => [r.car, r.n]));
  const ti = tierIndex(tier);
  const order = [ti, ti + 1, ti - 1, ...TIERS.map((_, i) => i)].filter((i, j, a) => TIERS[i] && a.indexOf(i) === j);
  const ids = [...new Set(order.flatMap((i) => carsOfTier(TIERS[i].id).map((x) => x.id)))];
  return ids.map((id) => ({ car: id, name: carName(id), cls: (CARS.find((x) => x.id === id) || {}).cls, make: MAKES[id], price: PRICES[id],
    rent: rentPrice(id), run: runOf(id), left: Math.max(0, runOf(id) - (sold.get(id) || 0)), batch: batch.name, tier: carTier(id),
    locked: false, champs: CHAMPS.filter((c) => carFitsChamp(id, c.key)).map((c) => c.key),
    historic: (HISTORIC.find((h) => carsOfChamp(h.key).some((x) => x.id === id)) || {}).tier || null }));
}
/** Every number the app and the website show the rules with. */
export function rulesOut() {
  return {
    startMoney: CAREER.startMoney, weeks: CAREER.weeks, rallies: CAREER.rallies, rallyWeeks: CAREER.rallyWeeks, rallyDays: CAREER.rallyDays,
    racingWeeks: CAREER.racingWeeks, offWeek: CAREER.offWeek, best: CAREER.best,
    minRounds: CAREER.minRounds, pyramid: PYRAMID, points: CAREER.points, power: CAREER.power, startMoneys: START_MONEY,
    finale: { ...CAREER.finale, points: FINALE_POINTS, power: FINALE_POWER, loop: FINALE_LOOP },
    route: { loops: ROUTE_LOOPS, stages: ROUTE_STAGES, days: ROUTE_LOOPS.length },
    groups: GROUPS, backer: BACKER, market: MARKET, image: { ...IMAGE, traits: TRAITS, names: TRAIT_NAMES }, houseStories: HOUSE_STORIES,
    // the off weeks' side events (src/careersides.js): no points, money; what each pays, a tier's
    offWeeks: OFF_WEEKS, sides: Object.entries(SIDES).map(([kind, x]) => ({ kind, name: x.name, about: x.about, stages: x.stages,
      live: !!x.live, pay: Object.fromEntries(TIERS.map((t) => [t.id, payText(kind, t.id)])) })),
    tiers: TIERS.map((t) => ({ id: t.id, name: t.name, m: t.m, licence: t.licence, stages: t.stages, finaleStages: t.finaleStages,
      rules: t.rules, days: routeSlots()[t.stages - 1].day, backer: BACKER.retainer * t.m, seats: MARKET.seats[t.id],
      entry: entryFee(t.id), finaleEntry: entryFee(t.id, true), purse: purseOf(t.id, 10), finalePurse: purseOf(t.id, 10, true), overdraft: overdraftOf(t.id),
      service: Object.fromEntries(Object.keys(CREWS).map((k) => [k, serviceRate(t.id, k)])),
      crew: Object.fromEntries(Object.keys(CREWS).map((k) => [k, crewFee(t.id, k)])), insurance: premiumOf(t.id),
      slots: SLOTS[t.id], groups: PYRAMID[t.id].groups, places: placesOf(t.id) === Infinity ? null : placesOf(t.id),
      up: PYRAMID[t.id].up, down: PYRAMID[t.id].down, startMoney: START_MONEY[t.id] })),
    champs: CHAMPS.map((c) => ({ ...c, cars: carsOfChamp(c.key).map((x) => ({ id: x.id, name: x.name, cls: x.cls, price: PRICES[x.id],
      run: runOf(x.id), rent: rentPrice(x.id), make: MAKES[x.id] })) })),
    // (each tier's historic class: its off-week side events)
    historic: HISTORIC.map((c) => ({ ...c, cars: carsOfChamp(c.key).map((x) => ({ id: x.id, name: x.name, cls: x.cls, price: PRICES[x.id],
      run: runOf(x.id), rent: rentPrice(x.id), make: MAKES[x.id] })) })),
    econ: ECON, crews: CREWS, insurance: INSURANCE, repLevels: REP_LEVELS, production: PRODUCTION, auction: AUCTION,
    sponsors: SPONSORS.map((s) => ({ key: s.key, name: s.name, color: s.color, objective: OBJECTIVES[s.obj], goal: s.goal,
      retainer: s.retainer, bonus: s.bonus, goalBonus: s.goalBonus, tier: TIERS[s.tier].id, rep: s.rep, wants: s.wants })),
    teams: TEAMS.map((t) => ({ ...t, champs: CHAMPS.filter((c) => carsOfChamp(c.key).some((x) => MAKES[x.id] === t.make)).map((c) => c.key) })),
    teamTerms: Object.fromEntries(Object.entries(TEAM_TERMS).map(([k, v]) => [k, { ...v, rep: TIERS.map((_, i) => v.rep(i)) }])),
    jobs: JOBS, objectives: OBJECTIVES,
  };
}
const sponsorOut = (s, tierId) => ({ key: s.key, name: s.name, color: s.color, objective: OBJECTIVES[s.obj], obj: s.obj, goal: s.goal,
  goalText: goalText(s.goal, s.obj), ...sponsorTerms(s, tierId) });
function goalText(g, obj) {
  if (!g) return '';
  if (g.kind === 'champ') return `top ${g.n} in the championship`;
  if (g.kind === 'noDnf') return `no retirement in ${g.n} rallies or more`;
  if (g.kind === 'lastSeason') return 'a better championship place than last season';
  return `${g.n} × "${OBJECTIVES[obj]}" this season`;
}

/** The teams offering a driver a deal now (sponsors are the market's: src/careermarket.js): {teams}. contracts: theirs of
 *  the deal season (rows); ds: the deal season's index (in the off-season, the next one's). */
async function offersOf(env, d, ds, tier, contracts) {
  const sid = d.steam_id;
  const active = contracts.filter((c) => c.state === 'active');
  const skip = contracts.map((c) => c.key);
  if (active.some((c) => c.kind === 'team')) return { teams: [] };
  const lastSeason = await env.DB.prepare('SELECT * FROM career_seasons WHERE season = ? AND steam_id = ?').bind(ds - 1, sid).first();
  const { results: lapsed } = await env.DB.prepare(`SELECT key, terms FROM career_contracts WHERE steam_id = ? AND season = ? AND kind = 'team'`)
    .bind(sid, ds - 1).all();
  const teamSkip = [...skip, ...lapsed.filter((c) => parse(c.terms, {}).met === false).map((c) => c.key)];
  const teams = teamOffers(sid, ds, d.champ, d.rep,
    lastSeason ? { pos: lastSeason.pos, field: lastSeason.field, promoted: lastSeason.outcome === 'up' } : null, teamSkip)
    .map((o) => ({ ...teamOf(o.key), ...teamTerms(o.type, tier), type: o.type, car: o.type === 'works' ? worksCarOf(o.key, d.champ) : null }));
  return { teams };
}

const siteOf = (env) => (env && env.SITE_URL) || 'https://acrdaily.com';

/** GET /api/career: everything of a driver's career (or, signed out or not started, the rules and the start). */
export async function careerOverview(env, sid, now) {
  const epoch = epochOf(env);
  const s = seasonAt(now, epoch);
  const no = now >= epoch ? rallyAt(s, now) : null;
  const next = [...Array(CAREER.rallies).keys()].map((i) => i + 1).find((n) => rallyWindow(s, n).opens > now) || null;
  const off = offSeasonOf(s);
  const out = { now, epoch, season: { index: s.index, name: s.name, week: s.week, weeks: CAREER.weeks, starts: s.starts, ends: s.ends,
    weekEnds: s.weekEnds, quarter: s.quarter, rally: no, next: next ? { no: next, rally: ROTATIONS[s.quarter][next - 1], ...rallyWindow(s, next) } : null,
    offSeason: { ...off, now: inOffSeason(s, now), next: seasonByIndex(s.index + 1, epoch).name, nextStarts: s.ends },
    rallies: ROTATIONS[s.quarter].map((rally, i) => ({ no: i + 1, rally, name: rallyName(i + 1, rally), finale: isFinale(i + 1), ...rallyWindow(s, i + 1) })),
    // (the off weeks' side events, as everyone's calendar has them: a Sponsor Day's sponsor is each tier's own)
    sides: sideCalendar(s).map((x) => ({ kind: x.kind, name: x.kind === 'sponsor' ? `Sponsor Day · ${x.rally}` : sideName(x), week: x.week,
      opens: x.opens, closes: x.closes, rally: x.rally, ...(x.slots ? { slots: x.slots } : {}) })),
    pitch: pitchWindow(now, epoch), nextPitch: nextPitchWindow(now, epoch) },
  rules: rulesOut(), started: false, calendarLinks: calendarLinks(siteOf(env)),
  legends: (await env.DB.prepare(`SELECT c.season, c.steam_id, c.champ, c.pos, p.name, p.country FROM career_seasons c
    LEFT JOIN players p ON p.steam_id = c.steam_id WHERE c.champ LIKE 'world-%' AND c.pos <= 3 ORDER BY c.season DESC, c.pos LIMIT 30`).all()).results
    .map((r) => ({ season: seasonByIndex(r.season, epoch).name, steamId: r.steam_id, name: r.name || 'Driver', country: r.country || null, champ: r.champ, pos: r.pos })) };
  let d = sid ? await driverOf(env, sid) : null;
  if (!d) {
    if (sid) {                                           // (before a career: the Rookie licence it starts with)
      const p = (await licenceHoldings(env, sid)).progress.get(TIERS[0].licence) || { medalled: 0, golds: 0, total: 0 };
      out.licence = { id: TIERS[0].licence, ...p, earned: p.total > 0 && p.medalled === p.total };
    }
    return out;
  }
  if (await catchUp(env, d, now)) d = await driverOf(env, sid);
  if (await closeAuctions(env, now, 5)) d = await driverOf(env, sid);   // (lots closed since the cron: settled now)
  const tier = tierOfChamp(d.champ), wk = weekIndex(now, epoch), leagues = await careerLeagues(env, now);
  const grp = d.grp || 1, ds = dealSeason(s, now);
  const m = await moneyOf(env, sid, tier);
  const { results: cars } = await env.DB.prepare('SELECT * FROM career_cars WHERE steam_id = ? AND gone IS NULL ORDER BY bought').bind(sid).all();
  const { results: contracts } = await env.DB.prepare(`SELECT c.*, (SELECT COALESCE(SUM(amount), 0) FROM career_ledger WHERE contract_id = c.id) AS spent
    FROM career_contracts c WHERE c.steam_id = ? AND c.season = ?`).bind(sid, ds).all();
  const h = await licenceHoldings(env, sid);
  const members = await groupSids(env, d.champ, grp);
  const cs = await champSeason(env, leagues.get(d.champ), s, now, members);
  const { results: mine } = await env.DB.prepare(`SELECT r.*, x.kind, x.no, x.tier FROM career_results r JOIN career_rounds x ON x.event_id = r.event_id
    WHERE r.steam_id = ? AND x.season = ?`).bind(sid, s.index).all();
  const { results: entries } = await env.DB.prepare(`SELECT event_id, status, done FROM league_entries WHERE steam_id = ? AND event_id IN
    (SELECT value FROM json_each(?))`).bind(sid, JSON.stringify(cs.events.map((e) => e.id))).all();
  // the standings: my group's drivers, the promotion and relegation places
  const rows = await withAbsent(env, cs.standings.filter((r) => members.has(r.steamId)), members);
  const p = await zonesOf(env, d.champ, grp, rows);
  const standings = rows.map((r, i) => ({ steamId: r.steamId, name: r.name, country: r.country || null, pos: i + 1, points: r.points,
    wins: r.wins, finished: r.finished, rounds: r.rounds, zone: p.up.includes(r.steamId) && r.rounds ? 'up' : p.down.includes(r.steamId) ? 'down' : null,
    me: r.steamId === sid, cells: Object.fromEntries(Object.entries(r.cells).map(([k, v]) => [k, { pos: v.pos, pts: v.pts, dnf: !!v.dnf, dropped: !!v.dropped }])) }));
  const myStand = rows.find((r) => r.steamId === sid);
  const calendar = cs.events.map((e) => {
    const res = mine.find((r) => r.event_id === e.id), en = entries.find((x) => x.event_id === e.id);
    const myRow = e.rows.find((r) => r.steamId === sid);
    return { eventId: e.id, no: e.no, name: e.name, rally: e.rally, opens: e.opens, closes: e.closes, status: e.status,
      finale: isFinale(e.no), stages: e.stagesN, days: e.days,
      drivers: e.rows.length,
      me: en ? { status: en.status, done: en.done, pos: res && res.pos != null ? res.pos : myRow && myRow.status === 'finished' ? myRow.rank : null,
        earned: res ? res.earned : null, settled: !!(res && res.settled), points: myStand ? myStand.cells[e.id] || null : null } : null,
      winner: e.status === 'closed' && e.rows[0] && e.rows[0].status === 'finished' ? e.rows[0].name : null };
  });
  const thisRally = calendar.find((c) => c.opens <= now && now < c.closes) || null;
  // deals: the team offers, the sponsor market (src/careermarket.js)
  const active = contracts.filter((c) => c.state === 'active');
  const sponsorsActive = active.filter((c) => c.kind === 'sponsor');
  const { teams: teamOffersOut } = await offersOf(env, d, ds, tier, contracts);
  const image = imageOf(d);
  const contractsOut = contracts.filter((c) => c.state === 'active' || c.state === 'dropped').map((c) => {
    const t = parse(c.terms, {});
    const facts = mine.filter((r) => r.kind === 'round' && r.started >= c.signed && r.facts).map((r) => parse(r.facts));
    const base = { id: c.id, kind: c.kind, key: c.key, signed: c.signed, terms: t, state: c.state };
    if (c.kind === 'sponsor') {
      const sp = sponsorOf(c.key) || {};
      return { ...base, name: sp.name, color: sp.color, objective: OBJECTIVES[t.obj], goalText: goalText(t.goal, t.obj), wants: sp.wants,
        wantsName: TRAIT_NAMES[sp.wants], fit: fitOf(sp, image), warned: !!t.warned, misses: t.misses || 0,
        progress: { rounds: facts.length, met: facts.reduce((a, f) => a + objectiveUnits(t.obj, f), 0), dnfs: facts.filter((f) => f.dnf).length } };
    }
    const tm = teamOf(c.key) || {};
    const ev = thisRally && thisRally.eventId;
    return { ...base, name: tm.name, color: tm.color, make: tm.make, budgetLeft: Math.max(0, (t.budget || 0) + (c.spent || 0)),
      targetText: t.target < 1 ? `the top ${Math.round(t.target * 100)} % of your group` : `the top ${t.target}`,
      challenge: t.challenge && ev ? { text: OBJECTIVES[challengeOf(c.id, ev)], pay: t.challenge } : null };
  });
  // the press: open interviews, the last answered, my public quotes
  const { results: press } = await env.DB.prepare(`SELECT * FROM career_press WHERE steam_id = ? AND (done IS NULL OR done > ?)
    ORDER BY opened DESC LIMIT 6`).bind(sid, now - 21 * DAY).all();
  const { results: answered } = await env.DB.prepare(`SELECT p.*, pl.name FROM career_press p LEFT JOIN players pl ON pl.steam_id = p.steam_id
    WHERE p.steam_id = ? AND p.answers IS NOT NULL ORDER BY p.done DESC LIMIT 4`).bind(sid).all();
  const rival = d.rival && d.rival_season === s.index ? await env.DB.prepare('SELECT steam_id, name FROM players WHERE steam_id = ?').bind(d.rival).first() : null;
  // money
  const { results: ledger } = await env.DB.prepare(`SELECT * FROM career_ledger WHERE steam_id = ? ORDER BY created DESC, id DESC LIMIT ?`)
    .bind(sid, LEDGER_SHOWN).all();
  const { results: sums } = await env.DB.prepare(`SELECT kind, SUM(CASE WHEN contract_id IS NULL THEN amount ELSE 0 END) AS own,
    SUM(CASE WHEN contract_id IS NOT NULL THEN amount ELSE 0 END) AS team FROM career_ledger WHERE steam_id = ? AND season = ? GROUP BY kind`)
    .bind(sid, s.index).all();
  const { results: news } = await env.DB.prepare('SELECT * FROM career_news WHERE steam_id = ? ORDER BY at DESC, id DESC LIMIT 25').bind(sid).all();
  const { results: history } = await env.DB.prepare('SELECT * FROM career_seasons WHERE steam_id = ? ORDER BY season DESC LIMIT 20').bind(sid).all();
  const promo = parse(d.promo);
  const nextTier = TIERS[tierIndex(tier) + 1];
  Object.assign(out, {
    started: true,
    me: { steamId: sid, champ: d.champ, champName: champOf(d.champ).name, tier, tierName: tierOf(tier).name, historic: historicOf(tier),
      grp, group: groupName(grp), rep: d.rep, repLevel: repLevel(d.rep), money: m.money, held: m.held, overdraft: overdraftOf(tier),
      spendable: m.spendable, carMoney: Math.max(0, m.money - m.held), crew: d.crew, insured: !!d.insured, started: d.started, carId: d.car_id || null,
      image, rival: rival ? { steamId: rival.steam_id, name: rival.name || 'Driver' } : null,
      promo: promo ? { to: promo.to, toName: champOf(promo.to).name, until: seasonByIndex(promo.until, epoch).name,
        licence: tierOf(champOf(promo.to).tier).licence, now: promo.until === s.index && s.week <= CAREER.claimWeeks } : null,
      licences: [...h.earned.keys()], nextLicence: nextTier ? nextTier.licence : null,
      hasNextLicence: !!nextTier && h.earned.has(nextTier.licence),
    },
    round: thisRally, calendar, standings, groups: await groupsOf(env, d.champ),
    zones: { up: p.up.length, down: p.down.length, classified: p.classified.length },
    sides: await sidesOut(env, s, d.champ, tier, leagues.get(d.champ), sid, now),
    cars: await carsOut(env, cars, d, tier, epoch),
    dealer: { new: await dealerOut(env, s, tier, now), batch: seasonByIndex(ds, epoch).name },
    auction: await auctionOut(env, d, now),
    deals: { contracts: contractsOut, teamOffers: teamOffersOut, slots: SLOTS[tier], sponsors: sponsorsActive.length, season: seasonByIndex(ds, epoch).name },
    market: await marketOut(env, d, s, now, epoch),
    press: { open: press.filter((r) => !r.done && now < r.closes).map((r) => pressOut(r, now)),
      quotes: quotesOf(answered).slice(0, 6) },
    calendarLinks: calendarLinks(siteOf(env), sid),
    jobs: await jobsOut(env, sid, wk, tier),
    money: { ledger: ledger.map((r) => ({ id: r.id, kind: r.kind, amount: r.amount, team: !!r.contract_id, note: r.note, eventId: r.event_id, at: r.created })),
      season: sums.map((r) => ({ kind: r.kind, own: r.own, team: r.team })) },
    news: news.map((n) => ({ at: n.at, kind: n.kind, text: n.text, amount: n.amount })),
    history: history.map((r) => ({ season: seasonByIndex(r.season, epoch).name, champ: r.champ, champName: (champOf(r.champ) || {}).name,
      group: r.grp ? groupName(r.grp) : null, pos: r.pos, field: r.field, points: r.points, rounds: r.rounds, outcome: r.outcome })),
  });
  return out;
}
async function jobsOut(env, sid, wk, tier) {
  const { results: paid } = await env.DB.prepare(`SELECT ref FROM career_ledger WHERE steam_id = ? AND ref LIKE ?`).bind(sid, `job:${wk}:%`).all();
  return jobsFor(wk, tier).map((j) => ({ ...j, done: paid.some((p) => p.ref === `job:${wk}:${j.key}`) }));
}
/** A works team's car for a championship: the first of its make that races there. */
export const worksCarOf = (teamKey, champ) => {
  const t = teamOf(teamKey);
  const c = t && carsOfChamp(champ).find((x) => MAKES[x.id] === t.make);
  return c ? c.id : null;
};

/** A group's promotion and relegation places as they stand (its share of the tier's: champEndStmts). */
async function zonesOf(env, champ, grp, rows) {
  const c = champOf(champ);
  const gs = await groupsOf(env, champ);
  const i = Math.max(0, gs.findIndex((x) => x.grp === grp));
  const total = gs.reduce((a, x) => a + x.n, 0);
  const empty = Math.max(0, placesOf(c.tier) - total);
  return promotionOf(rows, c.tier, shareOf(PYRAMID[c.tier].up, gs.length || 1)[i], shareOf(Math.max(0, PYRAMID[c.tier].down - empty), gs.length || 1)[i]);
}

/** A career's championship standings (any of the five), a group's: GET /api/career/standings?champ=&group= (1 = A) */
export async function champStandings(env, champ, now, grp = 1) {
  const s = seasonAt(now, epochOf(env));
  const leagues = await careerLeagues(env, now);
  const groups = await groupsOf(env, champ);
  const g = groups.some((x) => x.grp === grp) ? grp : 1;
  const here = await groupSids(env, champ, g);
  const cs = await champSeason(env, leagues.get(champ), s, now, here);
  const rows = await withAbsent(env, cs.standings.filter((r) => here.has(r.steamId)), here);
  const p = await zonesOf(env, champ, g, rows);
  return { champ, name: champOf(champ).name, season: s.name, leagueId: leagues.get(champ), group: groupName(g), grp: g, groups,
    best: CAREER.best,
    rounds: cs.events.map((e) => ({ eventId: e.id, no: e.no, name: e.name, rally: e.rally, status: e.status })),
    standings: rows.map((r, i) => ({ steamId: r.steamId, name: r.name, country: r.country || null, pos: i + 1, points: r.points, wins: r.wins,
      rounds: r.rounds, zone: p.up.includes(r.steamId) && r.rounds ? 'up' : p.down.includes(r.steamId) ? 'down' : null,
      cells: Object.fromEntries(Object.entries(r.cells).map(([k, v]) => [k, { pos: v.pos, pts: v.pts, dnf: !!v.dnf, dropped: !!v.dropped }])) })) };
}

/** Is a car the driver's and in use in a career event not over (its damage still being written)? */
async function carBusy(env, sid, carId) {
  return !!(await env.DB.prepare(`SELECT 1 AS x FROM career_results r JOIN league_entries e ON e.event_id = r.event_id AND e.steam_id = r.steam_id
    WHERE r.steam_id = ? AND r.car_id = ? AND e.status = 'running'`).bind(sid, carId).first());
}
/** Pays a garage bill for a car: the statements (the team's budget first, if it runs this make). */
async function garageStmts(env, d, car, parts, now, refTail) {
  const tier = tierOfChamp(d.champ);
  const q = repairQuote(parse(car.condition, {}), parts, tier, d.crew, !!d.insured);
  if (!q.lines.length) return { q, stmts: [] };
  const team = await teamContract(env, d.steam_id);
  const pays = team && (teamOf(team.key) || {}).make === MAKES[car.car] ? team : null;
  const cond = parse(car.condition, {});
  for (const l of q.lines) delete cond[l.part];
  return { q, stmts: [
    ...chargeStmts(env, d.steam_id, seasonAt(now, epochOf(env)).index, pays, [{ kind: 'garage', amount: q.total, ref: `garage:${car.id}:${refTail}`,
      note: `${carName(car.car)}: ${q.lines.map((l) => l.part).join(', ')}` }], null, now),
    env.DB.prepare('UPDATE career_cars SET condition = ? WHERE id = ?').bind(Object.keys(cond).length ? JSON.stringify(cond) : null, car.id),
  ] };
}

/** /api/career...: the app's and the website's. deps {json, err}; me: the signed-in driver (or null). */
export async function careerApi(req, env, path, url, me, sameOrigin, now, { json, err, admin = false }) {
  if (path !== '/api/career' && !path.startsWith('/api/career/')) return null;
  const post = req.method === 'POST';
  if (!post) {
    if (path === '/api/career') return json(await careerOverview(env, me ? me.steam_id : null, now));
    if (path === '/api/career/quotes') {                 // (the press's public quotes: a driver's, or everyone's latest)
      const who = url.searchParams.get('sid');
      const { results } = await (who && SID.test(who)
        ? env.DB.prepare(`SELECT p.*, pl.name FROM career_press p LEFT JOIN players pl ON pl.steam_id = p.steam_id WHERE p.steam_id = ?
          AND p.answers IS NOT NULL ORDER BY p.done DESC LIMIT 10`).bind(who)
        : env.DB.prepare(`SELECT p.*, pl.name FROM career_press p LEFT JOIN players pl ON pl.steam_id = p.steam_id WHERE p.answers IS NOT NULL
          ORDER BY p.done DESC LIMIT 20`)).all();
      return json({ quotes: quotesOf(results).slice(0, 30) });
    }
    if (path === '/api/career/auctions') {              // (the auction house's lots, as the website shows them: anyone may look)
      await closeAuctions(env, now, 5);
      const d = me ? await env.DB.prepare('SELECT * FROM career_drivers WHERE steam_id = ?').bind(me.steam_id).first() : null;
      return json(await auctionOut(env, d, now));
    }
    if (path === '/api/career/standings') {
      const champ = url.searchParams.get('champ');
      if (!champOf(champ)) return err('no such championship', 404);
      return json(await champStandings(env, champ, now, Math.max(1, Math.round(+url.searchParams.get('group')) || 1)));
    }
    return err('not found', 404);
  }
  if (!me) return err('sign in first', 401);
  if (!sameOrigin) return err('forbidden', 403);
  let b;
  try { b = await req.json(); } catch { b = {}; }
  b = b || {};
  const sid = me.steam_id;
  const s = seasonAt(now, epochOf(env));
  if (path === '/api/career/tick') {                     // (the admin: the cron now, to try things)
    if (!admin) return err('not allowed', 403);
    return json(await careerTick(env, now));
  }
  if (path === '/api/career/start') {
    if (await driverOf(env, sid)) return err('your career has started already', 409);
    // (no licence needed: the user, 14 Dec 2026. The medals held now are kept: only those won from now on pay)
    const held = medalsHeld(await lcRows(env, sid));
    const champ = champsOfTier('rookie')[0].key;          // (everyone starts in Rookie; the first season seeds: seedStmts)
    const leagues = await careerLeagues(env, now);
    // (its first interview: the media day of the season it starts in, or the next one's in the off-season)
    const ms = seasonByIndex(Math.max(0, dealSeason(s, now)), epochOf(env));
    await env.DB.batch([
      env.DB.prepare(`INSERT OR IGNORE INTO career_drivers (steam_id, champ, rep, crew, insured, started, updated, lic_start)
        VALUES (?, ?, 0, 'privateer', 0, ?, ?, ?)`).bind(sid, champ, now, now, JSON.stringify(held)),
      payStmt(env, sid, s.index, 'start', CAREER.startMoney, 'start', null, 'Your savings', now),
      memberStmt(env, leagues.get(champ), sid, now),
      await joinGroupStmt(env, sid, champ),
      mediaStmt(env, sid, ms, now, Math.max(now + 7 * DAY, ms.starts)),
      newsStmt(env, sid, 'career', `Your career starts in the ${champOf(champ).name}, with ${eur(CAREER.startMoney)} of savings and a backer from your home town. Buy a car at the SHOWROOM, a used one at the AUCTION HOUSE, or rent one; then the media day.`, now),
    ]);
    if (now >= epochOf(env)) await makeSeason(env, s, now);
    return json(await careerOverview(env, sid, now));
  }
  const d = await driverOf(env, sid);
  if (!d) return err('start your career first', 409);
  const tier = tierOfChamp(d.champ);
  const done = async () => json(await careerOverview(env, sid, now));
  if (path === '/api/career/retire') {                   // (start again from nothing: the results driven stay on the boards)
    if (b.confirm !== 'RETIRE') return err('send {confirm: "RETIRE"}: this ends your career and its money for good');
    if (await env.DB.prepare(`SELECT 1 AS x FROM career_auctions WHERE state = 'open' AND (seller = ?1 OR top_sid = ?1)`).bind(sid).first()) {
      return err('you have a lot or a leading bid open at the auction house: after it closes', 409);
    }
    const leagues = await careerLeagues(env, now);
    await env.DB.batch([...['career_drivers', 'career_cars', 'career_contracts', 'career_ledger', 'career_news', 'career_seasons']
      .map((t) => env.DB.prepare(`DELETE FROM ${t} WHERE steam_id = ?`).bind(sid)),
    env.DB.prepare('DELETE FROM league_members WHERE steam_id = ? AND league_id IN (SELECT value FROM json_each(?))').bind(sid, JSON.stringify([...leagues.values()]))]);
    return json(await careerOverview(env, sid, now));
  }
  if (path === '/api/career/champ') {                    // (gone: one championship a tier; a tier changes only by promotion and relegation)
    return err('one championship a tier: it changes only by promotion and relegation', 410);
  }
  if (path === '/api/career/pitch') {                    // the sponsor market (src/careermarket.js)
    const r = await placePitches(env, d, b, now, epochOf(env));
    return r.error ? err(r.error, r.status || 400) : done();
  }
  if (path === '/api/career/press') {                    // an interview answered (src/careerpress.js)
    const r = await answerPress(env, d, b, now);
    return r.error ? err(r.error, r.status || 400) : done();
  }
  if (path === '/api/career/settings') {
    const crew = b.crew == null ? d.crew : String(b.crew);
    if (!CREWS[crew]) return err('crew: privateer, semipro or works');
    const insured = b.insured == null ? !!d.insured : !!b.insured;
    await env.DB.prepare('UPDATE career_drivers SET crew = ?, insured = ?, updated = ? WHERE steam_id = ?').bind(crew, insured ? 1 : 0, now, sid).run();
    return done();
  }
  const m = path.match(/^\/api\/career\/car\/(buy|rent|sell|return|select|repair)$/);
  if (m) {
    const act = m[1];
    if (act === 'buy' || act === 'rent') {
      const car = String(b.car || '');
      if (!PRICES[car] || !runOf(car)) return err('no such car at the dealer', 404);
      // (any car may be bought, of any tier and class: a collection, the user, 14 Dec 2026, "allow to buy cars outside
      // of your class, just as collection"; only one of the championship's classes races. A rented car is for racing)
      // (a rented car is for racing: the championship's, or the tier's historic class for the off-week events)
      if (act === 'rent' && !carFitsChamp(car, d.champ) && !carFitsChamp(car, (historicOf(tier) || {}).key)) {
        return err(`a rented car is for racing: the ${carName(car)} is neither the ${champOf(d.champ).name}'s nor your off weeks' historic class`, 403);
      }
      // (the batch on sale: in the off-season, the next season's)
      const bi = dealSeason(s, now), batch = seasonByIndex(bi, epochOf(env));
      const price = act === 'buy' ? PRICES[car] : 0;
      const money = await moneyOf(env, sid, tier);
      if (price && money.money - money.held - price < 0) {
        return err(`not enough money: the car is ${eur(price)}, you have ${eur(Math.max(0, money.money - money.held))}${money.held ? ' not held by your bids' : ''} (no car on the overdraft)`, 402);
      }
      // a new car: the next of this season's numbered run, while there is one (one statement: two buyers can't take the
      // same number, nor one past the run)
      const r = act === 'buy'
        ? await env.DB.prepare(`INSERT INTO career_cars (steam_id, car, source, paid, km, rounds, bought, batch, chassis, origin)
            SELECT ?1, ?2, 'new', ?3, 0, 0, ?4, ?5, (SELECT COUNT(*) FROM career_cars WHERE car = ?2 AND batch = ?5 AND chassis IS NOT NULL) + 1, 'dealer'
            WHERE (SELECT COUNT(*) FROM career_cars WHERE car = ?2 AND batch = ?5 AND chassis IS NOT NULL) < ?6`)
          .bind(sid, car, price, now, bi, runOf(car)).run()
        : await env.DB.prepare(`INSERT INTO career_cars (steam_id, car, source, paid, km, rounds, bought) VALUES (?, ?, 'rent', 0, 0, 0, ?)`)
          .bind(sid, car, now).run();
      if (!r.meta.changes) {
        return err(`sold out: all ${runOf(car)} of ${batch.name}'s ${carName(car)} are gone. The next batch comes with the next off-season; meanwhile, the auction house`, 409);
      }
      const id = r.meta.last_row_id;
      const made = await env.DB.prepare('SELECT chassis FROM career_cars WHERE id = ?').bind(id).first();
      const cur = await carOf(env, d.car_id);
      // (the active car: a car of the championship, when the driver has none that is; a collection car never)
      const activate = carFitsChamp(car, d.champ) && (!cur || !carFitsChamp(cur.car, d.champ));
      await env.DB.batch([
        ...(price ? chargeStmts(env, sid, s.index, null, [{ kind: 'car', amount: price, ref: `car:${id}`, note: carName(car) }], null, now) : []),
        ...(activate ? [env.DB.prepare('UPDATE career_drivers SET car_id = ?, updated = ? WHERE steam_id = ?').bind(id, now, sid)] : []),
        newsStmt(env, sid, 'garage', act === 'rent' ? `Rented a ${carName(car)}: ${eur(rentPrice(car))} each rally started`
          : `Bought a new ${carName(car)}: chassis #${made.chassis} of ${runOf(car)}, ${batch.name}`, now, price ? -price : null),
      ]);
      return done();
    }
    const car = await carOf(env, Math.round(+b.id));
    if (!car || car.steam_id !== sid) return err('no such car', 404);
    if (car.listed) return err('this car is up for auction: withdraw it first (while nobody has bid)', 409);
    if (act === 'select') {
      if (await env.DB.prepare(`SELECT 1 AS x FROM career_results r JOIN league_entries e ON e.event_id = r.event_id AND e.steam_id = r.steam_id
        WHERE r.steam_id = ? AND e.status = 'running'`).bind(sid).first()) return err('finish the rally you are in first', 409);
      await env.DB.prepare('UPDATE career_drivers SET car_id = ?, updated = ? WHERE steam_id = ?').bind(car.id, now, sid).run();
      return done();
    }
    if (await carBusy(env, sid, car.id)) return err('this car is in a rally now: after it', 409);
    if (act === 'repair') {
      const parts = Array.isArray(b.parts) && b.parts.length ? b.parts.map(String) : null;
      const g = await garageStmts(env, d, car, parts, now, now);
      if (!g.stmts.length) return err('nothing to repair', 409);
      const money = await moneyOf(env, sid, tier);
      if (money.spendable < g.q.total) return err(`not enough money: the repairs are ${eur(g.q.total)}, you have ${eur(Math.max(0, money.spendable))} to spend`, 402);
      await env.DB.batch([...g.stmts, newsStmt(env, sid, 'garage', `${carName(car.car)} repaired: ${eur(g.q.total)}${g.q.insurer ? ` (the insurer paid ${eur(g.q.insurer)})` : ''}`, now, -g.q.total)]);
      return done();
    }
    if (act === 'sell') {                                // (to the auction house at once, as it is: it puts the car up)
      if (car.source === 'rent' || car.source === 'works') return err('this car isn\'t yours to sell: give it back', 409);
      await sellToHouse(env, d, car, now);
      return done();
    }
    if (act === 'return') {
      if (car.source !== 'rent') return err('only a rented car goes back (a works car: release the team\'s contract)', 409);
      const g = await garageStmts(env, d, car, null, now, 'return');
      // (its repairs paid before it goes back, the user, 14 Dec 2026: no money for them, it stays, its rent still due)
      const money = await moneyOf(env, sid, tier);
      if (g.q.total && money.spendable < g.q.total) {
        return err(`repair it before it goes back: its damage is ${eur(g.q.total)}, you have ${eur(Math.max(0, money.spendable))} to spend`, 402);
      }
      await env.DB.batch([...g.stmts,
        env.DB.prepare('UPDATE career_cars SET gone = ? WHERE id = ?').bind(now, car.id),
        env.DB.prepare('UPDATE career_drivers SET car_id = NULL WHERE steam_id = ? AND car_id = ?').bind(sid, car.id),
        newsStmt(env, sid, 'garage', `Gave the ${carName(car.car)} back${g.q.total ? `: its damage, ${eur(g.q.total)}` : ''}`, now, g.q.total ? -g.q.total : null)]);
      return done();
    }
  }
  const au = path.match(/^\/api\/career\/auction\/(bid|list|withdraw)$/);
  if (au) {
    if (au[1] === 'list') {
      const r = await listCar(env, d, b, now, (id) => carBusy(env, sid, id));
      return r.error ? err(r.error, r.status || 400) : done();
    }
    await closeAuctions(env, now, 5);
    const r = au[1] === 'bid' ? await placeBid(env, d, b, now) : await withdrawLot(env, d, b, now);
    return r.error ? err(r.error, r.status || 400) : done();
  }
  if (path === '/api/career/sign' || path === '/api/career/decline') {   // a team's offer (sponsors: the market, /api/career/pitch)
    if (b.kind && b.kind !== 'team') return err('sponsors are won in the sponsor market: pitch to them (/api/career/pitch)', 400);
    const kind = 'team', key = String(b.key || '');
    const ds = dealSeason(s, now);                        // (in the off-season, a deal for the next season)
    const { results: cs } = await env.DB.prepare('SELECT * FROM career_contracts WHERE steam_id = ? AND season = ?').bind(sid, ds).all();
    const skip = cs.map((c) => c.key);
    if (skip.includes(key)) return err('you have answered them this season', 409);
    const offers = await offersOf(env, d, ds, tier, cs);
    const offer = offers.teams.find((o) => o.key === key);
    if (!offer) return err('no such offer now', 404);
    if (path === '/api/career/decline') {
      await env.DB.prepare(`INSERT INTO career_contracts (steam_id, kind, key, season, champ, terms, state, signed, ended) VALUES (?, ?, ?, ?, ?, '{}', 'declined', ?, ?)`)
        .bind(sid, kind, key, ds, d.champ, now, now).run();
      return done();
    }
    const terms = teamTerms(offer.type, tier);
    const r = await env.DB.prepare(`INSERT INTO career_contracts (steam_id, kind, key, season, champ, terms, state, signed) VALUES (?, 'team', ?, ?, ?, ?, 'active', ?)`)
      .bind(sid, key, ds, d.champ, JSON.stringify(terms), now).run();
    const cid = r.meta.last_row_id;
    const stmts = [newsStmt(env, sid, 'deal', `Signed for ${offer.name} (${offer.type === 'works' ? 'Works' : 'Supported'}): a budget of ${eur(terms.budget)}`, now)];
    const wcar = offer.type === 'works' ? worksCarOf(key, d.champ) : null;
    if (wcar) {
      const c = await env.DB.prepare(`INSERT INTO career_cars (steam_id, car, source, paid, km, rounds, bought, contract_id) VALUES (?, ?, 'works', 0, 0, 0, ?, ?)`)
        .bind(sid, wcar, now, cid).run();
      stmts.push(env.DB.prepare('UPDATE career_drivers SET car_id = ?, updated = ? WHERE steam_id = ?').bind(c.meta.last_row_id, now, sid));
    }
    await env.DB.batch(stmts);
    return done();
  }
  if (path === '/api/career/release') {
    const c = await env.DB.prepare('SELECT * FROM career_contracts WHERE id = ? AND steam_id = ? AND state = \'active\'').bind(Math.round(+b.id), sid).first();
    if (!c) return err('no such contract', 404);
    await env.DB.batch([
      env.DB.prepare('UPDATE career_contracts SET state = \'released\', ended = ? WHERE id = ?').bind(now, c.id),
      env.DB.prepare('UPDATE career_drivers SET car_id = NULL WHERE steam_id = ? AND car_id IN (SELECT id FROM career_cars WHERE contract_id = ?)').bind(sid, c.id),
      worksBackStmt(env, c.id),
      newsStmt(env, sid, 'deal', `Released from the contract with ${(c.kind === 'team' ? teamOf(c.key) : sponsorOf(c.key) || {}).name || c.key}`, now),
    ]);
    return done();
  }
  return err('not found', 404);
}
