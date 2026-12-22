// CAREER (docs/career.md): the database side of src/careerdata.js's rules. The cron (careerTick, every 10 minutes)
// keeps the five championships (official, unlisted leagues: leagues.career), makes each season's five rallies as it
// starts (one route a rally, 20 stages over three days: each tier drives the first 8, 12, 16, 18 or 20 of them), settles each rally once it has closed (prize money, the sponsor's pay for the
// finish, the target and the rival), ends the season (prizes, promotion and relegation) and runs the auction house
// (src/careerauction.js: the lots closed, the house's own each week). The API (/api/career...) is the app's and the
// website's: a driver's career, the sponsor (src/careersponsor.js), the garage, the dealer (each model's numbered run a
// season) and the auction house, the money, the standings. src/careerhooks.js has the money and what an event does for a
// career driver.

import { CARS, carByName } from './cars.js';
import { drawStages } from './cups.js';
import { SURFACE } from './conditions.js';
import { catalog, checkEvent, eventStatus, LIMITS, newCode, newLeagueId, OFFICIAL_OWNER, seasonStandings, text } from './leagues.js';
import { eventsStandings, routesRows } from './leaguesapi.js';
import { LICENCES, MEDALS, testId, medalOf, medalTimes } from './licences.js';
import { CAREER, CHAMPS, champMoved, champOf, carFitsChamp, carsOfChamp, careerWeather, ECON, expectedPlace, finishPay, MAKES, OFFERS, offerPay, pairRivals,
  partWords, patchUp, PRICES, prizeOf, promotionOf, purseOf, recoveryOf, repairQuote, ROTATIONS, seasonAt, seasonByIndex, seeded, SPONSORS,
  targetOf, tierIndex, tierOf, TIERS, weekIndex, serviceRate,
  champsOfTier, carsOfTier, historicOf, HISTORIC, PYRAMID, placesOf, rentPrice, shareOf, START_MONEY, rallyAt, rallyName, rallyWindow, routeLoops, routeSlots, ROUTE_LOOPS, AUCTION, carTier, PRODUCTION,
  runOf, OFF_WEEKS, sideCalendar, sideName, sidePay, SIDES, FINALE_POINTS, FINALE_POWER, FINALE_LOOP, finaleSlots,
  carRating, isFinale, licenceM, offSeasonOf, inOffSeason, dealSeason, GROUPS, groupsFor, groupName, dealGroups, HOUSE_STORIES,
  PRESEASON, preseasonPay } from './careerdata.js';
import { makePreseason, preseasonOut } from './careerpreseason.js';
import { contextsOf, mediaQuestions, pressOut, promisesOf, promisesPct, quotesOf, readAnswers, roundQuestions } from './careerpress.js';
import { offerKeyOf, signSponsor, sponsorOut } from './careersponsor.js';
import { calendarLinks } from './careercal.js';
import { makeSides, payText, sidesOut } from './careersides.js';
import { auctionOut, chassisText, closeAuctions, houseWeek, listCar, loanBackStmts, placeBid, relistHouse, sellToHouse, storiesOf,
  valueOf, withdrawLot } from './careerauction.js';
import { billStmt, carName, carOf, costStmt, driverOf, epochOf, eur, freeSql, moneyOf, newsStmt, payStmt, tierOfChamp, truckStmts, wreckOf } from './careerhooks.js';
import { buyPack, lastPackStmt, packsOut, storeOut } from './careerpacks.js';
import { lotDetail, setWatch, WATCH, watchAlerts, watchCounts, watchOf } from './careerwatch.js';
import { perksOf, perksStmt, useStmts, withCards } from './careerperks.js';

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
 *  difference to that tier's start money (START_MONEY: a car of the tier and its running). rows: dealSeasonGroups'
 *  (changed in place: their champ). -> statements. */
async function seedStmts(env, rows, now) {
  const leagues = await careerLeagues(env, now);
  const order = [...rows].sort((a, b) => (b.rated != null) - (a.rated != null) || (b.rated || 0) - (a.rated || 0) || a.started - b.started);
  // (everyone's savings, held back through the preseason: /api/career/start; once, its ref 'start')
  const stmts = rows.map((r) => payStmt(env, r.steam_id, 0, 'start', CAREER.startMoney, 'start', null, 'Your savings', now));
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
        newsStmt(env, r.steam_id, 'career', `The career opens. Your driver rating puts you in the ${c.name}, with ${eur(extra)} more to buy a car`, now, extra));
      r.champ = c.key;
    }
  }
  return stmts;
}

/** A season's groups dealt (once, as it starts): each tier's drivers into its groups (PYRAMID; groups of 30), by driver
 *  rating, the strongest to each group in turn; the first season seeds the tiers first (seedStmts). In each group
 *  neighbours by rating are each other's rival for the season. -> true when dealt now. */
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
    const dealt = dealGroups(sids, groupsFor(sids.length, c.tier));
    const rivals = new Map([...new Set(dealt.values())].flatMap((g) => [...pairRivals(sids.filter((x) => dealt.get(x) === g))]));
    for (const [sid, g] of dealt) {
      stmts.push(env.DB.prepare('UPDATE career_drivers SET grp = ?, rival = ?, rival_season = ? WHERE steam_id = ?')
        .bind(g, rivals.get(sid) || null, rivals.has(sid) ? s.index : null, sid));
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

/** A rally closed (or an off week's side event): each career driver's facts and money (prize money; the sponsor's: the
 *  finish, the target, the rival), news and, after a championship rally, the press; once. A championship rally is placed
 *  within each driver's group: its own field, positions and purse (ROAD TO PRO, the user, 14 Dec 2026). A rival who
 *  didn't drive it is beaten by a driver who finished it (no one stands in: the user, 21 Dec 2026). */
export async function settleRound(env, round, now) {
  const x0 = (await eventsStandings(env, [round.event_id], now)).get(round.event_id);
  if (!x0) { await env.DB.prepare('UPDATE career_rounds SET settled = ? WHERE event_id = ?').bind(now, round.event_id).run(); return 0; }
  const ev = x0.ev;
  const { results: res } = await env.DB.prepare(`SELECT r.*, c.condition FROM career_results r
    LEFT JOIN career_cars c ON c.id = r.car_id WHERE r.event_id = ? AND r.settled IS NULL`).bind(ev.id).all();
  const side = round.kind === 'side' && SIDES[round.side] ? round.side : null;   // (an off week's: src/careersides.js)
  const champRound = round.kind === 'round';
  const pre = round.kind === 'preseason';               // (src/careerpreseason.js: one field, everyone)
  const inCareer = new Set(res.map((r) => r.steam_id));
  // a championship rally: every group's field (with the ratings and rivals), each driver's goals and sponsor
  const form = { members: new Map() };
  const groupOf = new Map(), views = new Map();
  let goals = new Map(), offers = new Map();
  const deals = new Map();                              // (each driver's contract cards: careerperks.js)
  const said = new Map();                               // (each driver's answered interviews not counted yet: careerpress.js)
  if (champRound && inCareer.size) {
    const sids = JSON.stringify([...inCareer]);
    const [{ results: all }, { results: gs }, { results: cs }, { results: ks }, { results: ps }] = await env.DB.batch([
      env.DB.prepare(`SELECT d.steam_id, COALESCE(d.grp, 1) AS grp, d.rival, d.rival_season, COALESCE(r.rating, 1500) AS rating FROM career_drivers d
        LEFT JOIN ratings r ON r.steam_id = d.steam_id WHERE d.champ = ?`).bind(round.champ),
      env.DB.prepare('SELECT * FROM career_goals WHERE event_id = ?').bind(ev.id),
      env.DB.prepare(`SELECT steam_id, terms FROM career_contracts WHERE kind = 'sponsor' AND season = ? AND steam_id IN (SELECT value FROM json_each(?))`)
        .bind(round.season, sids),
      env.DB.prepare(`SELECT * FROM career_perks WHERE kind = 'contract' AND left > 0 AND steam_id IN (SELECT value FROM json_each(?)) ORDER BY pct DESC, id`).bind(sids),
      env.DB.prepare('SELECT id, steam_id, questions, answers, done FROM career_press WHERE done IS NOT NULL AND used IS NULL AND steam_id IN (SELECT value FROM json_each(?))').bind(sids)]);
    for (const p of ps) said.set(p.steam_id, [...(said.get(p.steam_id) || []), p]);
    for (const k of ks) deals.set(k.steam_id, [...(deals.get(k.steam_id) || []), k]);
    for (const d of all) { groupOf.set(d.steam_id, d.grp); form.members.set(d.steam_id, { rating: d.rating, rival: d.rival_season === round.season ? d.rival : null }); }
    for (const g of new Set(all.map((d) => d.grp))) views.set(g, groupView(x0, new Set(all.filter((d) => d.grp === g).map((d) => d.steam_id))));
    goals = new Map(gs.map((g) => [g.steam_id, g]));
    offers = new Map(cs.map((c) => [c.steam_id, offerKeyOf(c)]));
  }
  const viewOf = (sid) => (champRound && views.get(groupOf.get(sid))) || x0;
  const s = seasonByIndex(round.season, epochOf(env));
  const pressCloses = champRound ? (round.no < CAREER.rallies ? rallyWindow(s, round.no + 1).opens : s.ends) : null;
  const nextName = champRound && round.no < CAREER.rallies ? rallyName(round.no + 1, ROTATIONS[s.quarter][round.no]) : `the ${seasonByIndex(round.season + 1).name} season`;
  const stmts = [];
  let settled = 0;
  for (const r of res) {
    const sid = r.steam_id;
    const { rows, stages } = viewOf(sid);
    const finishers = rows.filter((y) => y.status === 'finished');
    // (a side event: placed among its career drivers)
    const ranked = side ? finishers.filter((y) => inCareer.has(y.steamId)) : finishers;
    const row = rows.find((y) => y.steamId === sid);
    const finished = !!row && row.status === 'finished';
    const pos = finished ? (side ? ranked.findIndex((y) => y.steamId === sid) + 1 : row.rank) : null;
    const last = stages[stages.length - 1] || [];
    const lives = Object.values(parse(r.condition, {})).filter((v) => typeof v === 'number');
    const f = {
      finished, dnf: !finished, pos, finishers: ranked.length,
      stageWins: stages.filter((st) => (st.find((y) => y.steamId === sid) || {}).pos === 1).length,
      powerPos: (last.find((y) => y.steamId === sid) || {}).pos || null,
      ...(side ? { side, stagesDone: stages.filter((st) => st.some((y) => y.steamId === sid)).length, minLife: lives.length ? Math.min(...lives) : 100 } : {}),
    };
    const pays = [];                                     // [{kind, amount, ref, note}]
    let rivalRow = null, words = '';
    if (pre) {                                           // (the preseason: the finish, the rally's top 100, the Power Stage's top 20)
      preseasonPay(f).forEach((p) => pays.push({ ...p, ref: `${p.kind}:${ev.id}` }));
      // (the car lent for it goes back, as it is)
      if (r.car_id) stmts.push(env.DB.prepare("UPDATE career_cars SET gone = ? WHERE id = ? AND source = 'preseason' AND gone IS NULL").bind(now, r.car_id));
    } else if (side) {
      sidePay(side, round.tier, f).forEach((p, i) => pays.push({ ...p, ref: `${p.kind}:${ev.id}:${i}` }));
    } else {
      const g = goals.get(sid) || { expected: 1, field: 1, rival: null };
      const offer = offers.get(sid) || 'fair', pay = offerPay(offer, round.tier);
      f.grp = groupOf.get(sid) || null;
      // (more drivers than the target was worked out for: the place their pace says among those who came, if that is easier)
      const came = rows.map((y) => form.members.get(y.steamId)).filter(Boolean).map((m) => m.rating);
      const eased = came.length > g.field ? targetOf(offer, expectedPlace(came, (form.members.get(sid) || { rating: 1500 }).rating, [], came.length), came.length) : 0;
      f.target = Math.max(targetOf(offer, g.expected, g.field), eased);
      f.targetMet = finished && pos <= f.target;
      // the season's rival, the same all season, no one standing in (the user, 21 Dec 2026: "no stand in. if you win a
      // rally where the other driver doesnt take part, youre lucky ansd u get money"): ahead of them = finished, and they
      // behind, out or not there at all; neither finished: a draw
      const mine = g.rival || (form.members.get(sid) || {}).rival;
      rivalRow = mine && rows.find((y) => y.steamId === mine);
      f.rival = mine || null;
      f.rivalAway = !!mine && !rivalRow;
      const theyFinished = rivalRow && rivalRow.status === 'finished';
      // what was said to the press before this rally was started: counted here, once
      const words_ = (said.get(sid) || []).filter((p) => p.done <= r.started);
      if (words_.length) {
        stmts.push(env.DB.prepare('UPDATE career_press SET used = ? WHERE id IN (SELECT value FROM json_each(?))').bind(ev.id, JSON.stringify(words_.map((p) => p.id))));
        f.press = promisesPct(promisesOf(words_), f.targetMet, (who) => {
          const y = rows.find((z) => z.steamId === who);
          return !y ? null : finished && (y.status !== 'finished' || y.rank > row.rank);
        });
      }
      // (no rival: nothing to beat; the rival not there: beaten if I finished, else a draw)
      f.rivalBeaten = !f.rival ? null : f.rivalAway ? (finished ? true : null)
        : (!finished && !theyFinished) ? null : finished && (!theyFinished || rivalRow.rank > row.rank);
      if (finished) {
        pays.push({ kind: 'finish', amount: pay.finish, ref: `finish:${ev.id}` });
        const prize = prizeOf(pos, purseOf(round.tier, finishers.length, isFinale(round.no)));
        if (prize) pays.push({ kind: 'prize', amount: prize, ref: `prize:${ev.id}`, note: `P${pos}` });
        if (f.targetMet) pays.push({ kind: 'target', amount: pay.target, ref: `target:${ev.id}`, note: `P${f.target} or better` });
        if (f.rivalBeaten) pays.push({ kind: 'rival', amount: pay.rival, ref: `rival:${ev.id}`, note: rivalRow ? rivalRow.name : 'your rival didn\'t drive it' });
        // the interview's % of the sponsor's pay: more, or less (never more than it: PRESS.max)
        const sum = pays.filter((p) => p.kind !== 'prize').reduce((a, p) => a + p.amount, 0);
        if (f.press) pays.push({ kind: 'press', amount: Math.round(sum * f.press / 100), ref: `press:${ev.id}`, note: `${f.press > 0 ? '+' : ''}${f.press} % of the sponsor's pay` });
        // a better contract from a pack: the sponsor's pay and its %, for a rally started with the card in hand
        const deal = (deals.get(sid) || []).find((k) => k.created <= r.started);
        if (deal) {
          pays.push({ kind: 'bonus', amount: Math.round(sum * deal.pct / 100), ref: `bonus:${ev.id}`, note: `the sponsor's pay +${deal.pct} %` });
          stmts.push(...useStmts(env, sid, [{ id: deal.id, n: 1 }], now, `bonus:${ev.id}`));
        }
      }
      words = `. Target P${f.target}: ${f.targetMet ? 'met' : 'missed'}${f.rivalAway && f.rivalBeaten ? '; your rival didn\'t drive it: beaten'
        : rivalRow && f.rivalBeaten != null ? `; ${rivalRow.name} ${f.rivalBeaten ? 'beaten' : 'was ahead'}` : ''}${finished && f.press ? `. Interview: ${f.press > 0 ? '+' : ''}${f.press} %` : ''}`;
    }
    const earned = pays.reduce((a, p) => a + p.amount, 0);
    for (const p of pays) stmts.push((p.amount < 0 ? costStmt : payStmt)(env, sid, round.season, p.kind, p.amount, p.ref, ev.id, p.note, now));
    if (!finished) {                                     // (retired, or not finished in time: the truck, if the retirement didn't pay it)
      // left on a stage (no finish, no DNF: the app or the PC gone): the car as the app last saw it there (a DNF used
      // its reading and cleared it: careerDnf)
      const wreck = r.car_id ? wreckOf(parse(r.wreck)) : null;
      if (wreck && !pre) stmts.push(env.DB.prepare('UPDATE career_cars SET condition = ? WHERE id = ?').bind(JSON.stringify(wreck), r.car_id));
      if (!pre) stmts.push(...truckStmts(env, sid, round.season, recoveryOf(round.tier), ev.id, now));   // (the preseason's truck: free)
    }
    stmts.push(env.DB.prepare('UPDATE career_results SET pos = ?, finished = ?, facts = ?, earned = ?, settled = ? WHERE event_id = ? AND steam_id = ?')
      .bind(pos, finished ? 1 : 0, JSON.stringify(f), earned, now, ev.id, sid));
    stmts.push(newsStmt(env, sid, pre ? 'preseason' : side ? 'side' : 'round', `${finished ? `${ev.name}: P${pos} of ${ranked.length}` : `${ev.name}: retired${row && row.reason ? ` (${row.reason})` : ''}`}${words}`,
      now, earned || null));
    if (champRound && pressCloses > now) {               // the press: 3 questions on how it went (src/careerpress.js)
      const winner = finishers[0] && finishers[0].steamId !== sid ? finishers[0] : null;
      const ctx = { rally: ev.rally, pos, winner: winner ? winner.name : null, winnerSid: winner ? winner.steamId : null,
        rival: rivalRow ? rivalRow.name : null, rivalSid: rivalRow ? rivalRow.steamId : null, next: nextName };
      const qs = roundQuestions(`press:${ev.id}:${sid}`, contextsOf(f, { finale: isFinale(round.no), rival: ctx.rival }), ctx);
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

/** Ends season k once all its rounds are settled, over a few cron runs (the free plan's 50 queries a run): a
 *  championship with drivers a run, in one batch led by its mark ('ended:0:rookie-m': its prizes, final standings,
 *  promotion and relegation; the empty ones' marks with the next), then the season's own in one batch led by
 *  'ended:0' (a promotion that waited a season for its licence, the sponsors' contracts, the loan cars). A batch made by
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
  // none is needed); the empty seats filled from the tier below; the contracts, the loan cars
  const moves = new Map();                               // sid -> {from, champ, promo}
  const stmts = [env.DB.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').bind(`ended:${k}`, now), ...emptyMarks];
  for (const d of drivers) {
    const pr = parse(d.promo);
    if (!pr || pr.until > k) continue;
    moves.set(d.steam_id, { from: d.champ, champ: pr.to, promo: null });
    stmts.push(newsStmt(env, d.steam_id, 'season', `Promoted to the ${champOf(pr.to).name}`, now));
  }
  stmts.push(...vacancyStmts(env, k, drivers, finals, moves, now));
  for (const [sid, m] of moves) stmts.push(...moveStmts(env, leagues, sid, m, now));
  stmts.push(env.DB.prepare("UPDATE career_contracts SET state = 'ended', ended = ? WHERE season = ? AND state = 'active'").bind(now, k),
    env.DB.prepare("UPDATE career_drivers SET car_id = NULL WHERE car_id IN (SELECT id FROM career_cars WHERE source = 'loan')"),
    env.DB.prepare("UPDATE career_cars SET gone = ? WHERE source = 'loan' AND gone IS NULL").bind(now));
  return batch(stmts);
}

/** A driver's move at a season's end: {from, champ, promo (undefined: kept)} -> statements (their championship's
 *  league changed with it). */
function moveStmts(env, leagues, sid, m, now) {
  const out = [env.DB.prepare(`UPDATE career_drivers SET champ = ?${m.promo !== undefined ? ', promo = ?' : ''}, updated = ?
    WHERE steam_id = ?`).bind(...[m.champ, ...(m.promo !== undefined ? [m.promo] : []), now, sid])];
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
    let outcome = 'stay', champ = c.key, promo;
    const below = champMoved(c.key, -1);
    if (p.up.includes(r.steamId) && r.rounds) {
      outcome = 'up'; champ = champMoved(c.key, 1); promo = null;
    } else if (below && (p.down.includes(r.steamId) || !r.rounds)) { outcome = 'down'; champ = below; promo = null; }
    stmts.push(env.DB.prepare(`INSERT OR REPLACE INTO career_seasons (season, steam_id, champ, pos, field, points, rounds, outcome, created, grp)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(k, r.steamId, c.key, classified ? pos : null, field, r.points, r.rounds, outcome, now, grp));
    const what = { up: `promoted to the ${champOf(champ).name}`, down: `relegated to the ${champOf(champ).name}`, stay: 'staying' }[outcome];
    stmts.push(newsStmt(env, r.steamId, 'season', `${s.name}, ${c.name} group ${groupName(grp)}: ${r.rounds ? `P${pos} of ${field}` : 'no rally driven, 0 points'}; ${what}`, now, prize || null));
    if (outcome === 'up') {
      const money = ECON.promotion * tierOf(champOf(champ).tier).m;
      stmts.push(payStmt(env, r.steamId, k, 'promotion', money, `promotion:${k}`, null, champOf(champ).name, now));
    }
    stmts.push(...moveStmts(env, leagues, r.steamId, { from: c.key, champ, promo }, now));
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
 *  moves: the season's other moves (sid -> {from, champ}), added to. -> statements (news, prize, the row's outcome). */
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
      const m = moves.get(f.steam_id) || { from: from.key };
      m.champ = c.key;
      moves.set(f.steam_id, m);
      stmts.push(env.DB.prepare(`UPDATE career_seasons SET outcome = 'up' WHERE season = ? AND steam_id = ?`).bind(k, f.steam_id),
        payStmt(env, f.steam_id, k, 'promotion', ECON.promotion * tier.m, `promotion:${k}`, null, c.name, now),
        newsStmt(env, f.steam_id, 'season', `Promoted to the ${c.name}: it had a free place`, now));
    }
  }
  return stmts;
}

// ------------------------------------------------------------------ licences

/** The licence money a driver's medals are worth (each paid once: the refs), from their lc_runs rows (their best run of
 *  each test): each test's medal (ECON.licenceMedals: bronze, then silver and gold for the difference), each licence earned
 *  (a medal on all its tests) and earned in gold. Medals won before the career started count too (the user, 17 Dec 2026:
 *  "Medals won before should also count!! To encourage using licence mode"): paid as it starts. x the licence's
 *  ECON.licenceM. -> [{kind, amount, ref, note}] */
export function licenceMoney(rows) {
  const runs = new Map(rows.map((r) => [r.test, r]));
  const rank = (m) => (m ? 3 - MEDALS.indexOf(m) : 0);             // none 0, bronze 1, silver 2, gold 3
  const out = [];
  for (const lic of LICENCES) {
    if (!lic.tests.length) continue;
    const M = licenceM(lic.id);
    let all = true, allGold = true;
    for (const t of lic.tests) {
      const id = testId(lic, t), r = runs.get(id);
      const m = r ? medalOf(medalTimes(t), r.total_ms) : null;
      if (!m) all = false;
      if (m !== 'gold') allGold = false;
      for (const k of ['bronze', 'silver', 'gold']) {
        if (rank(k) > rank(m)) continue;
        const step = ECON.licenceMedals[k] - (k === 'bronze' ? 0 : ECON.licenceMedals[k === 'gold' ? 'silver' : 'bronze']);
        out.push({ kind: k === 'gold' ? 'gold' : 'medal', amount: Math.round(step * M), ref: `${k}:${id}`, note: `${lic.prefix}${t.n} ${k}` });
      }
    }
    if (all) out.push({ kind: 'licence', amount: Math.round(ECON.licence * M), ref: `licence:${lic.id}`, note: `${lic.name} licence` });
    if (allGold) out.push({ kind: 'goldlicence', amount: Math.round(ECON.goldLicence * M), ref: `goldlicence:${lic.id}`, note: `${lic.name} licence in gold` });
  }
  return out;
}
const lcStmt = (env, sid) => env.DB.prepare('SELECT test, total_ms FROM lc_runs WHERE steam_id = ?').bind(sid);

/** What a driver is owed and not paid yet: the licences' medals and licences (licenceMoney), a promotion that waited for
 *  its licence (from before licences were dropped). Each once (the refs). */
export async function catchUp(env, d, now) {
  const s = seasonAt(now, epochOf(env)), stmts = [];
  // (up to 235 rows, as a career starts with every medal won: one statement; nothing written when all are paid already)
  const [{ results: won }, { results: have }] = await env.DB.batch([lcStmt(env, d.steam_id),
    env.DB.prepare(`SELECT ref FROM career_ledger WHERE steam_id = ? AND kind IN ('medal', 'gold', 'licence', 'goldlicence')`).bind(d.steam_id)]);
  const paid = new Set(have.map((r) => r.ref)), owed = licenceMoney(won).filter((x) => !paid.has(x.ref));
  if (owed.length) {
    stmts.push(env.DB.prepare(`INSERT OR IGNORE INTO career_ledger (steam_id, season, kind, amount, ref, note, created)
        SELECT ?1, ?2, value ->> 'kind', value ->> 'amount', value ->> 'ref', value ->> 'note', ?3 FROM json_each(?4)`)
      .bind(d.steam_id, s.index, now, JSON.stringify(owed)),
    newsStmt(env, d.steam_id, 'licence', owed.length === 1 ? `Licence money: ${owed[0].note}` : `Licence money: ${owed.filter((x) => x.kind !== 'licence' && x.kind !== 'goldlicence').length} medals${
      owed.filter((x) => x.kind === 'licence').map((x) => `, the ${x.note}`).join('')}`, now, owed.reduce((a, x) => a + x.amount, 0)));
  }
  const pr = parse(d.promo);
  if (pr && pr.until === s.index) {
    const leagues = await careerLeagues(env, now);
    stmts.push(env.DB.prepare('UPDATE career_drivers SET champ = ?, promo = NULL, updated = ? WHERE steam_id = ?')
      .bind(pr.to, now, d.steam_id),
    await joinGroupStmt(env, d.steam_id, pr.to),
    env.DB.prepare('DELETE FROM league_members WHERE league_id = ? AND steam_id = ?').bind(leagues.get(d.champ), d.steam_id),
    memberStmt(env, leagues.get(pr.to), d.steam_id, now),
    payStmt(env, d.steam_id, s.index, 'promotion', ECON.promotion * tierOf(champOf(pr.to).tier).m, `promotion:${s.index - 1}`, null, champOf(pr.to).name, now),
    newsStmt(env, d.steam_id, 'season', `Promoted to the ${champOf(pr.to).name}`, now));
  }
  if (!stmts.length) return 0;
  await env.DB.batch(stmts);
  return stmts.length;
}

// ------------------------------------------------------------------ the press

/** The media day (once a season, as the off-season starts): 3 questions for every career driver, open until the next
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

/** POST /api/career/press {id, answers: [index per question, -1: no comment]}: an interview answered (once): the quotes
 *  public, a rival or a winner called out told. -> {ok} or {error, status}. */
export async function answerPress(env, d, b, now) {
  const r = await env.DB.prepare('SELECT * FROM career_press WHERE id = ? AND steam_id = ?').bind(Math.round(+b.id) || 0, d.steam_id).first();
  if (!r) return { error: 'no such interview', status: 404 };
  if (r.done || now >= r.closes) return { error: 'this interview is over', status: 409 };
  const qs = JSON.parse(r.questions || '[]');
  const answers = qs.map((_, i) => { const k = Math.round(+((b.answers || [])[i])); return Number.isInteger(k) && k >= -1 ? k : -1; });
  const res = await env.DB.prepare('UPDATE career_press SET answers = ?, done = ? WHERE id = ? AND done IS NULL').bind(JSON.stringify(answers), now, r.id).run();
  if (!res.meta.changes) return { error: 'this interview is over', status: 409 };
  const calls = readAnswers(qs, answers).calls.filter((c) => c.sid !== d.steam_id);
  if (calls.length) {
    const me = await env.DB.prepare('SELECT name FROM players WHERE steam_id = ?').bind(d.steam_id).first();
    await env.DB.batch(calls.map((c) => newsStmt(env, c.sid, 'press', `${(me && me.name) || 'A driver'} called you out (${r.title.replace(/^After /, 'after ')}): "${c.t}"`, now)));
  }
  return { ok: true };
}

/** The cron (every 10 minutes): the rallies closed settled, last season ended, the championships and this season's
 *  rallies made, the auction house's lots closed and its own put up. One heavy job a
 *  run, in this order (two rounds settled, or a championship's season ended, or a rally made, or side events), the rest
 *  next run: within the free plan's 50 queries a cron run, shared with the other ticks (about 30 at most here). */
export async function careerTick(env, now = Date.now()) {
  const leagues = await careerLeagues(env, now);
  // the preseason (src/careerpreseason.js): made while it is still to close, settled once closed (before the first season too)
  const pre = await makePreseason(env, now, leagues);
  if (now < epochOf(env)) {
    const { results: due } = await env.DB.prepare(`SELECT r.* FROM career_rounds r JOIN league_events e ON e.id = r.event_id
      WHERE r.settled IS NULL AND e.closes + ? < ? ORDER BY e.closes LIMIT 1`).bind(LIMITS.graceMs, now).all();
    let settled = 0;
    for (const r of due) settled += await settleRound(env, r, now);
    const closed = pre || due.length ? 0 : await closeAuctions(env, now);   // (the drivers' own lots: the house's come with the seasons)
    const alerts = await watchAlerts(env, now).catch((e) => { console.error('career watch', e); return 0; });
    return { before: true, preseason: pre, rounds: due.length, settled, auctions: { closed }, alerts };
  }
  const s = seasonAt(now, epochOf(env));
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
  // the season's groups (and rivals) dealt as it starts (last season's moves made first)
  const dealt = busy || !(s.index === 0 || await mark(env, `ended:${s.index - 1}`)) ? false : await dealSeasonGroups(env, s, now);
  const made = busy ? 0 : await makeSeason(env, s, now, { one: true, leagues });   // (a rally a run until the season is made)
  busy = busy || made > 0;
  const sides = busy ? 0 : await makeSides(env, s, now, leagues);   // (the off weeks' side events, a week ahead)
  busy = busy || sides > 0;
  const media = busy || !inOffSeason(s, now) ? 0 : await mediaDay(env, s, now);   // (the next season's media day)
  busy = busy || media > 0;
  // the auction house: the lots closed, the house's cars put up, its lots of the week
  const closed = busy ? 0 : await closeAuctions(env, now);
  const relisted = await relistHouse(env, now);
  const lots = await houseWeek(env, weekIndex(now, epochOf(env)), now);
  const alerts = await watchAlerts(env, now).catch((e) => { console.error('career watch', e); return 0; });
  return { season: s.name, week: s.week, made, sides, rounds: due.length, settled, ended: end === true, dealt, media, auctions: { closed, relisted, lots }, alerts };
}

// ------------------------------------------------------------------ the API

const SID = /^\d{17}$/;
const LEDGER_SHOWN = 60;

/** A driver's cars as the app shows them: each with its story, its market value (the auction house's estimate, the
 *  house's price at once) and the garage's bill. */
async function carsOut(env, cars, d, spendable, epoch, perks) {
  const garage = (x) => withCards(perks, 'garage', x).pay;
  const stories = await storiesOf(env, cars.map((c) => c.id));
  return cars.map((c) => {
    const info = CARS.find((x) => x.id === c.car) || {};
    const condition = parse(c.condition, {});
    const own = c.source !== 'loan' && c.source !== 'rent' && c.source !== 'preseason';   // (preseason: lent for it only)
    const v = own ? valueOf(c, stories.get(c.id)) : null;
    return { id: c.id, car: c.car, name: info.name || c.car, cls: info.cls || null, make: MAKES[c.car] || null, source: c.source,
      paid: c.paid, condition, rating: carRating(c.car, condition), km: Math.round(c.km * 10) / 10, rounds: c.rounds, active: d.car_id === c.id,
      fits: carFitsChamp(c.car, d.champ), historic: carFitsChamp(c.car, (historicOf(tierOfChamp(d.champ)) || {}).key), chassis: chassisText(c, epoch), origin: c.origin || null, story: stories.get(c.id),
      value: v ? v.guide : 0, estimate: v ? { lo: v.lo, hi: v.hi } : null, house: v ? v.house : 0, listed: c.listed || null,
      rent: c.source === 'rent' ? rentPrice(c.car) : 0, repair: priced(repairQuote(condition, null, carTier(c.car)), garage), patch: !!patchUp(condition, spendable, carTier(c.car), garage) };
  });
}
/** A garage bill with what the driver pays of it (pay: their garage cards taken off), each part mended alone and all of it. */
const priced = (q, garage) => ({ lines: q.lines.map((l) => ({ ...l, pay: garage(l.cost) })), total: q.total, pay: garage(q.total) });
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
  return ids.map((id) => ({ car: id, name: carName(id), cls: (CARS.find((x) => x.id === id) || {}).cls, make: MAKES[id], price: PRICES[id], rating: carRating(id),
    run: runOf(id), left: Math.max(0, runOf(id) - (sold.get(id) || 0)), batch: batch.name, tier: carTier(id),
    rent: rentPrice(id), champs: CHAMPS.filter((c) => carFitsChamp(id, c.key)).map((c) => c.key),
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
    groups: GROUPS, houseStories: HOUSE_STORIES,
    sponsors: SPONSORS.map((x) => ({ key: x.key, name: x.name, color: x.color, tier: TIERS[x.tier].id })), offers: OFFERS,
    // the off weeks' side events (src/careersides.js): no points, money; what each pays, a tier's
    offWeeks: OFF_WEEKS, sides: Object.entries(SIDES).map(([kind, x]) => ({ kind, name: x.name, about: x.about, stages: x.stages,
      pay: Object.fromEntries(TIERS.map((t) => [t.id, payText(kind, t.id)])) })),
    tiers: TIERS.map((t) => ({ id: t.id, name: t.name, m: t.m, licence: t.licence, stages: t.stages, finaleStages: t.finaleStages,
      rules: t.rules, days: routeSlots()[t.stages - 1].day, purse: purseOf(t.id, GROUPS.max), finalePurse: purseOf(t.id, GROUPS.max, true),
      service: serviceRate(t.id), recovery: recoveryOf(t.id), finish: finishPay(t.id),
      offers: Object.fromEntries(OFFERS.map((o) => [o.key, offerPay(o.key, t.id)])), groups: PYRAMID[t.id].groups,
      places: placesOf(t.id) === Infinity ? null : placesOf(t.id), up: PYRAMID[t.id].up, down: PYRAMID[t.id].down, startMoney: START_MONEY[t.id] })),
    champs: CHAMPS.map((c) => ({ ...c, cars: carsOfChamp(c.key).map((x) => ({ id: x.id, name: x.name, cls: x.cls, price: PRICES[x.id],
      run: runOf(x.id), make: MAKES[x.id] })) })),
    // (each tier's historic class: its off-week side events; rent: borrowing one for an event)
    historic: HISTORIC.map((c) => ({ ...c, cars: carsOfChamp(c.key).map((x) => ({ id: x.id, name: x.name, cls: x.cls, price: PRICES[x.id],
      run: runOf(x.id), rent: rentPrice(x.id), make: MAKES[x.id] })) })),
    econ: ECON, production: PRODUCTION, auction: AUCTION, store: packsOut(),
  };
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
      opens: x.opens, closes: x.closes, rally: x.rally })) },
  rules: rulesOut(), started: false, calendarLinks: calendarLinks(siteOf(env)),
  legends: (await env.DB.prepare(`SELECT c.season, c.steam_id, c.champ, c.pos, p.name, p.country FROM career_seasons c
    LEFT JOIN players p ON p.steam_id = c.steam_id WHERE c.champ LIKE 'world-%' AND c.pos <= 3 ORDER BY c.season DESC, c.pos LIMIT 30`).all()).results
    .map((r) => ({ season: seasonByIndex(r.season, epoch).name, steamId: r.steam_id, name: r.name || 'Driver', country: r.country || null, champ: r.champ, pos: r.pos })) };
  let d = sid ? await driverOf(env, sid) : null;
  out.preseason = await preseasonOut(env, d ? sid : null, now);   // (the rally before the first season: src/careerpreseason.js)
  if (!d) {                                              // (what the medals won so far pay as the career starts)
    const owed = sid ? licenceMoney((await lcStmt(env, sid).all()).results) : [];
    out.medals = { money: owed.reduce((a, x) => a + x.amount, 0), count: owed.filter((x) => x.ref.startsWith('bronze:')).length };
    return out;
  }
  if (await catchUp(env, d, now)) d = await driverOf(env, sid);
  if (await closeAuctions(env, now, 5)) d = await driverOf(env, sid);   // (lots closed since the cron: settled now)
  const tier = tierOfChamp(d.champ), leagues = await careerLeagues(env, now);
  const grp = d.grp || 1, ds = dealSeason(s, now);
  const m = await moneyOf(env, sid);
  const { results: cars } = await env.DB.prepare('SELECT * FROM career_cars WHERE steam_id = ? AND gone IS NULL ORDER BY bought').bind(sid).all();
  // (the cards in hand from the store's packs, and the last pack)
  const [{ results: perks }, { results: [pack] }] = await env.DB.batch([perksStmt(env, sid), lastPackStmt(env, sid)]);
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
  // the sponsor: signed or its three offers, and its goals for the rally open now (the target, the rival)
  const roundRow = thisRally ? { event_id: thisRally.eventId, season: s.index } : null;
  const sponsor = await sponsorOut(env, d, { ds, dsName: seasonByIndex(ds, epoch).name, s, round: roundRow, now,
    view: thisRally ? cs.events.find((e) => e.id === thisRally.eventId) : null,
    facts: mine.filter((r) => r.kind === 'round' && r.facts).sort((a, b) => a.no - b.no).map((r) => ({ event_id: r.event_id, facts: parse(r.facts) })) });
  // the press: open interviews, the last answered, my public quotes
  const { results: press } = await env.DB.prepare(`SELECT * FROM career_press WHERE steam_id = ? AND (done IS NULL OR used IS NULL OR done > ?)
    ORDER BY opened DESC LIMIT 8`).bind(sid, now - 21 * DAY).all();
  // (what I said that counts at the rally open now, or the next one: all that was answered before I started it)
  const going = thisRally && mine.find((r) => r.event_id === thisRally.eventId);
  const promises = promisesOf(press.filter((r) => r.done && r.used == null && (!going || r.done <= going.started)));
  const { results: answered } = await env.DB.prepare(`SELECT p.*, pl.name FROM career_press p LEFT JOIN players pl ON pl.steam_id = p.steam_id
    WHERE p.steam_id = ? AND p.answers IS NOT NULL ORDER BY p.done DESC LIMIT 4`).bind(sid).all();
  // money
  const { results: ledger } = await env.DB.prepare(`SELECT * FROM career_ledger WHERE steam_id = ? AND amount <> 0 ORDER BY created DESC, id DESC LIMIT ?`)
    .bind(sid, LEDGER_SHOWN).all();
  const { results: sums } = await env.DB.prepare('SELECT kind, SUM(amount) AS amount FROM career_ledger WHERE steam_id = ? AND season = ? GROUP BY kind')
    .bind(sid, s.index).all();
  const { results: news } = await env.DB.prepare('SELECT * FROM career_news WHERE steam_id = ? ORDER BY at DESC, id DESC LIMIT 25').bind(sid).all();
  const { results: history } = await env.DB.prepare('SELECT * FROM career_seasons WHERE steam_id = ? ORDER BY season DESC LIMIT 20').bind(sid).all();
  Object.assign(out, {
    started: true,
    me: { steamId: sid, champ: d.champ, champName: champOf(d.champ).name, tier, tierName: tierOf(tier).name, historic: historicOf(tier),
      grp, group: groupName(grp), money: m.money, held: m.held, spendable: m.spendable, started: d.started, carId: d.car_id || null,
      loan: now < epoch ? null : loanFor(d, cars, m.spendable),   // (before the first season: the preseason's car)
    },
    round: thisRally, calendar, standings, groups: await groupsOf(env, d.champ),
    zones: { up: p.up.length, down: p.down.length, classified: p.classified.length },
    sides: await sidesOut(env, s, d.champ, tier, leagues.get(d.champ), sid, now),
    cars: await carsOut(env, cars, d, m.spendable, epoch, perks),
    store: storeOut(d, perks, pack),
    dealer: { new: (await dealerOut(env, s, tier, now)).map((c) => ({ ...c, pay: withCards(perks, 'dealer', c.price).pay })), batch: seasonByIndex(ds, epoch).name },
    auction: await auctionOut(env, d, now),
    watch: await (async () => { const cars = await watchOf(env, sid); return { cars, max: WATCH.max, ...(await watchCounts(env, sid, cars, ds)) }; })(),
    sponsor,
    press: { open: press.filter((r) => !r.done && now < r.closes).map((r) => pressOut(r, now)),
      quotes: quotesOf(answered).slice(0, 6),
      next: { target: promises.target, sure: promises.sure, beat: promises.beat.map((b) => ({ name: b.name, pct: b.pct })) } },
    calendarLinks: calendarLinks(siteOf(env), sid),
    money: { ledger: ledger.map((r) => ({ id: r.id, kind: r.kind, amount: r.amount, note: r.note, eventId: r.event_id, at: r.created })),
      season: sums },
    news: news.map((n) => ({ at: n.at, kind: n.kind, text: n.text, amount: n.amount })),
    history: history.map((r) => ({ season: seasonByIndex(r.season, epoch).name, champ: r.champ, champName: (champOf(r.champ) || {}).name,
      group: r.grp ? groupName(r.grp) : null, pos: r.pos, field: r.field, points: r.points, rounds: r.rounds, outcome: r.outcome })),
  });
  return out;
}
/** The sponsor's loan car a driver may have: nobody is kept from racing by an empty garage (no car of their championship's
 *  class of their own, up for auction ones included, and not the money for its cheapest). -> the car's id, or null. */
export function loanFor(d, cars, spendable) {
  if (cars.some((c) => carFitsChamp(c.car, d.champ))) return null;
  const cheapest = carsOfChamp(d.champ).map((c) => c.id).sort((a, b) => PRICES[a] - PRICES[b])[0];
  return cheapest && spendable < PRICES[cheapest] ? cheapest : null;
}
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
/** The driver in a rally now? (their car can't be changed under them) */
const driving = async (env, sid) => !!(await env.DB.prepare(`SELECT 1 AS x FROM career_results r JOIN league_entries e ON e.event_id = r.event_id
  AND e.steam_id = r.steam_id WHERE r.steam_id = ? AND e.status = 'running'`).bind(sid).first());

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
    if (path === '/api/career/lot') {                   // (a lot's bids and its model's last sales: the lot's own page)
      const r = await lotDetail(env, Math.round(+url.searchParams.get('id')) || 0, me ? me.steam_id : null);
      return r.error ? err(r.error, r.status || 400) : json(r);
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
    // (no licence needed: the user, 14 Dec 2026. The medals held already pay at once: catchUp, in the overview below)
    const champ = champsOfTier('rookie')[0].key;          // (everyone starts in Rookie; the first season seeds: seedStmts)
    const leagues = await careerLeagues(env, now);
    // (its first interview: the media day of the season it starts in, or the next one's in the off-season)
    const ms = seasonByIndex(Math.max(0, dealSeason(s, now)), epochOf(env));
    // (before the first season, the preseason: the savings come as it starts, with the seeding; until then only what
    // the licences and the preseason pay. The user, 21 Dec 2026: "Earned only")
    const early = now < epochOf(env);
    await env.DB.batch([
      env.DB.prepare('INSERT OR IGNORE INTO career_drivers (steam_id, champ, started, updated) VALUES (?, ?, ?, ?)')
        .bind(sid, champ, now, now),
      ...(early ? [] : [payStmt(env, sid, s.index, 'start', CAREER.startMoney, 'start', null, 'Your savings', now)]),
      memberStmt(env, leagues.get(champ), sid, now),
      await joinGroupStmt(env, sid, champ),
      mediaStmt(env, sid, ms, now, Math.max(now + 7 * DAY, ms.starts)),
      newsStmt(env, sid, 'career', early
        ? `Your career starts. Drive the ${PRESEASON.name} in a car the career lends you. When ${seasonByIndex(0, epochOf(env)).name} starts you get your start money: ${eur(CAREER.startMoney)} in Rookie, more if your driver rating places you in a higher tier.`
        : `You start in the ${champOf(champ).name} with ${eur(CAREER.startMoney)}. Pick a sponsor and buy a car.`, now),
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
      return err('you have an auction or a leading bid open: wait until it ends', 409);
    }
    const leagues = await careerLeagues(env, now);
    await env.DB.batch([...['career_drivers', 'career_cars', 'career_contracts', 'career_goals', 'career_packs', 'career_perks', 'career_ledger', 'career_news', 'career_press', 'career_seasons', 'career_watch', 'career_alerts']
      .map((t) => env.DB.prepare(`DELETE FROM ${t} WHERE steam_id = ?`).bind(sid)),
    env.DB.prepare('DELETE FROM league_members WHERE steam_id = ? AND league_id IN (SELECT value FROM json_each(?))').bind(sid, JSON.stringify([...leagues.values()]))]);
    return json(await careerOverview(env, sid, now));
  }
  if (path === '/api/career/champ') {                    // (gone: one championship a tier; a tier changes only by promotion and relegation)
    return err('your championship changes only by promotion and relegation', 410);
  }
  if (path === '/api/career/watch') {                    // a car model watched, or not (src/careerwatch.js)
    const r = await setWatch(env, sid, b, now);
    return r.error ? err(r.error, r.status || 400) : done();
  }
  if (path === '/api/career/sign') {                     // a sponsor for the season (src/careersponsor.js)
    const r = await signSponsor(env, d, dealSeason(s, now), String(b.key || ''), now);
    return r.error ? err(r.error, r.status || 400) : done();
  }
  if (path === '/api/career/pack') {                     // a pack bought and opened (src/careerpacks.js): store.last is it
    const r = await buyPack(env, d, b, now, await driving(env, sid));
    return r.error ? err(r.error, r.status || 400) : done();
  }
  if (path === '/api/career/press') {                    // an interview answered (src/careerpress.js)
    const r = await answerPress(env, d, b, now);
    return r.error ? err(r.error, r.status || 400) : done();
  }
  const m = path.match(/^\/api\/career\/car\/(buy|borrow|return|loan|sell|select|repair)$/);
  if (m) {
    const act = m[1];
    if (act === 'loan') {
      const { results: cars } = await env.DB.prepare('SELECT * FROM career_cars WHERE steam_id = ? AND gone IS NULL').bind(sid).all();
      const id = now < epochOf(env) ? null : loanFor(d, cars, (await moneyOf(env, sid)).spendable);   // (the preseason lends its own)
      if (!id) return err('your sponsor lends a car only if you have none and can\'t buy one', 409);
      if (await driving(env, sid)) return err('finish the rally you are in first', 409);
      await env.DB.batch([...loanBackStmts(env, sid, now),
        env.DB.prepare("INSERT INTO career_cars (steam_id, car, source, paid, km, rounds, bought) VALUES (?, ?, 'loan', 0, 0, 0, ?)").bind(sid, id, now),
        env.DB.prepare('UPDATE career_drivers SET car_id = last_insert_rowid(), updated = ? WHERE steam_id = ?').bind(now, sid),
        newsStmt(env, sid, 'garage', `Your sponsor lent you a ${carName(id)} until you buy a car or the season ends`, now)]);
      return done();
    }
    if (act === 'borrow') {                              // (a historic car of the tier's class, for its off weeks: 10 % of its price an event)
      const car = String(b.car || ''), h = historicOf(tier);
      if (!h || !carFitsChamp(car, h.key)) return err(`only a ${h ? h.name : 'historic'} car can be borrowed for the off weeks`, 403);
      if (await env.DB.prepare("SELECT 1 AS x FROM career_cars WHERE steam_id = ? AND source = 'rent' AND gone IS NULL").bind(sid).first()) {
        return err('return the car you borrowed first', 409);
      }
      const r = await env.DB.prepare(`INSERT INTO career_cars (steam_id, car, source, paid, km, rounds, bought) SELECT ?1, ?2, 'rent', 0, 0, 0, ?3
        WHERE NOT EXISTS (SELECT 1 FROM career_cars WHERE steam_id = ?1 AND source = 'rent' AND gone IS NULL)`).bind(sid, car, now).run();
      if (!r.meta.changes) return err('return the car you borrowed first', 409);
      await env.DB.batch([
        newsStmt(env, sid, 'garage', `Borrowed a ${carName(car)} for the off weeks: ${eur(rentPrice(car))} per event`, now)]);
      return done();
    }
    if (act === 'buy') {
      const car = String(b.car || '');
      if (!PRICES[car] || !runOf(car)) return err('no such car at the dealer', 404);
      // (any car may be bought, of any tier and class: a collection, the user, 14 Dec 2026, "allow to buy cars outside
      // of your class, just as collection"; only one of the championship's classes races)
      // (the batch on sale: in the off-season, the next season's)
      const bi = dealSeason(s, now), batch = seasonByIndex(bi, epochOf(env));
      const deal = withCards(await perksOf(env, sid), 'dealer', PRICES[car]), price = deal.pay;   // (less the driver's showroom cards)
      const money = await moneyOf(env, sid);
      if (money.spendable < price) {
        return err(`not enough money: the car is ${eur(price)}, you have ${eur(money.spendable)}${money.held ? ' not held by your bids' : ''}`, 402);
      }
      // the next of this season's numbered run, while there is one and the money and the card for it are still there (one
      // statement: two buyers can't take the same number, nor one past the run, nor one driver pay two with the same money),
      // and its price in the same batch
      const use = deal.uses[0] || { id: 0, n: 0 };
      const made_ = `EXISTS (SELECT 1 FROM career_cars c WHERE c.id = last_insert_rowid() AND c.steam_id = ?1 AND c.source = 'new' AND c.bought = ?2
          AND NOT EXISTS (SELECT 1 FROM career_ledger l WHERE l.steam_id = ?1 AND l.ref = 'car:' || c.id))`;
      const [r] = await env.DB.batch([
        env.DB.prepare(`INSERT INTO career_cars (steam_id, car, source, paid, km, rounds, bought, batch, chassis, origin)
          SELECT ?1, ?2, 'new', ?3, 0, 0, ?4, ?5, (SELECT COUNT(*) FROM career_cars WHERE car = ?2 AND batch = ?5 AND chassis IS NOT NULL) + 1, 'dealer'
          WHERE (SELECT COUNT(*) FROM career_cars WHERE car = ?2 AND batch = ?5 AND chassis IS NOT NULL) < ?6
          AND ${freeSql('?1')} >= ?3 AND (?7 = 0 OR EXISTS (SELECT 1 FROM career_perks WHERE id = ?7 AND left >= ?8))`)
          .bind(sid, car, price, now, bi, runOf(car), use.id, use.n),
        env.DB.prepare(`UPDATE career_perks SET left = left - ?3, used = ?2, ref = 'car:' || last_insert_rowid() WHERE id = ?4 AND steam_id = ?1 AND ${made_}`)
          .bind(sid, now, use.n, use.id),
        env.DB.prepare(`INSERT INTO career_ledger (steam_id, season, kind, amount, ref, note, created)
          SELECT ?1, ?3, 'car', 0 - ?4, 'car:' || last_insert_rowid(), ?5, ?2 WHERE ${made_}`).bind(sid, now, s.index, price, carName(car)),
      ]);
      if (!r.meta.changes) {
        const left = await moneyOf(env, sid);
        if (left.spendable < price) return err(`not enough money: the car is ${eur(price)}, you have ${eur(left.spendable)}`, 402);
        if (use.id && !(await perksOf(env, sid)).some((p) => p.id === use.id && p.left >= use.n)) return err('something changed, try again', 409);
        return err(`the ${carName(car)} is sold out. New ones come in the next off-season`, 409);
      }
      const id = r.meta.last_row_id;
      const made = await env.DB.prepare('SELECT chassis FROM career_cars WHERE id = ?').bind(id).first();
      const cur = await carOf(env, d.car_id);
      const fits = carFitsChamp(car, d.champ), busy = await driving(env, sid);
      // (the active car: a car of the championship, when the driver has none of their own that is; a collection car never)
      const activate = !busy && fits && (!cur || cur.source === 'loan' || !carFitsChamp(cur.car, d.champ));
      await env.DB.batch([
        ...(fits && !busy ? loanBackStmts(env, sid, now) : []),
        ...(activate ? [env.DB.prepare('UPDATE career_drivers SET car_id = ?, updated = ? WHERE steam_id = ?').bind(id, now, sid)] : []),
        newsStmt(env, sid, 'garage', `Bought a new ${carName(car)}, #${made.chassis} of ${runOf(car)} (${batch.name})`, now, -price),
      ]);
      return done();
    }
    const car = await carOf(env, Math.round(+b.id));
    if (!car || car.steam_id !== sid) return err('no such car', 404);
    if (car.source === 'preseason') return err(`this car is lent for the ${PRESEASON.name} only: it goes back as the rally ends`, 409);
    if (car.listed) return err('this car is up for auction', 409);
    if (act === 'select') {
      if (!carFitsChamp(car.car, d.champ)) return err(`the ${champOf(d.champ).name} isn't raced in the ${carName(car.car)}`, 409);
      if (await driving(env, sid)) return err('finish the rally you are in first', 409);
      await env.DB.prepare('UPDATE career_drivers SET car_id = ?, updated = ? WHERE steam_id = ?').bind(car.id, now, sid).run();
      return done();
    }
    if (await carBusy(env, sid, car.id)) return err('this car is in a rally now', 409);
    if (act === 'repair') {
      const parts = Array.isArray(b.parts) && b.parts.length ? b.parts.map(String) : null;
      const cond = parse(car.condition, {});
      const q = repairQuote(cond, parts, carTier(car.car));
      if (!q.lines.length) return err('nothing to repair', 409);
      const money = await moneyOf(env, sid), deal = withCards(await perksOf(env, sid), 'garage', q.total);   // (less their garage cards)
      if (money.spendable < deal.pay) return err(`not enough money: the repairs are ${eur(deal.pay)}, you have ${eur(money.spendable)}`, 402);
      for (const l of q.lines) delete cond[l.part];
      // (its reference is the damage itself: the same repair sent twice is paid once; billStmt: never below zero)
      const ref = `garage:${car.id}:${car.rounds}:${q.lines.map((l) => `${l.part}=${l.life}`).join('+')}`;
      await env.DB.batch([
        ...useStmts(env, sid, deal.uses, now, ref),
        billStmt(env, sid, s.index, 'garage', deal.pay, ref, null, `${carName(car.car)}: ${partWords(q.lines)}`, now),
        env.DB.prepare('UPDATE career_cars SET condition = ? WHERE id = ?').bind(Object.keys(cond).length ? JSON.stringify(cond) : null, car.id),
        newsStmt(env, sid, 'garage', `${carName(car.car)} repaired: ${partWords(q.lines)}`, now, -deal.pay)]);
      return done();
    }
    if (act === 'sell') {                                // (to the auction house at once, as it is: it puts the car up)
      if (car.source === 'loan' || car.source === 'rent') return err('this car isn\'t yours to sell', 409);
      return await sellToHouse(env, d, car, now) == null ? err('no such car', 404) : done();
    }
    if (act === 'return') {                              // (a borrowed historic car: once its repairs are paid, the user, 14 Dec 2026)
      if (car.source !== 'rent') return err('only a borrowed car can be returned', 409);
      const q = repairQuote(parse(car.condition, {}), null, carTier(car.car));
      const money = await moneyOf(env, sid), deal = withCards(await perksOf(env, sid), 'garage', q.total);
      if (deal.pay > money.spendable) return err(`not enough money: its repairs are ${eur(deal.pay)}, you have ${eur(money.spendable)}`, 402);
      await env.DB.batch([
        ...(q.total ? [...useStmts(env, sid, deal.uses, now, `garage:${car.id}:return`), billStmt(env, sid, s.index, 'garage', deal.pay, `garage:${car.id}:return`, null, carName(car.car), now)] : []),
        env.DB.prepare('UPDATE career_cars SET gone = ? WHERE id = ?').bind(now, car.id),
        newsStmt(env, sid, 'garage', `Returned the ${carName(car.car)}${q.total ? ', repairs paid' : ''}`, now, deal.pay ? -deal.pay : null)]);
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
  return err('not found', 404);
}
