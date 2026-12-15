// CAREER's side events (docs/career.md, src/careerdata.js SIDES and sideCalendar): the off weeks' Test Day, Fan Show and
// Sponsor Day (single player, open all week) and Weekend Warriors (single player too, open Friday to Sunday; a live
// Weekend Friendly until 15 Dec 2026). Each is made for every championship, a week before it opens (one kind each run
// of the cron: careerTick), in the championship's league with no season, so it never counts in the standings: a league
// event and its career_rounds row (kind 'side', side its kind, no its week, by a Sponsor Day's sponsor).
// settleRound (src/career.js) pays them (sidePay); careerStart (src/careerhooks.js) lets a driver in with their career
// car, nothing to pay; the overview lists them (sidesOut).

import { catalog, checkEvent, eventStatus } from './leagues.js';
import { drawStages } from './cups.js';
import { routesRows } from './leaguesapi.js';
import { CAREER_RULES, careerWeather, champsOfTier, seeded, SIDES, sideCalendar, sideName, sidePay, sponsorOf, TIERS,
  tierIndex } from './careerdata.js';

const DAY = 86400000, HOUR = 3600000;
const hhmm = (min) => `${String(Math.floor(min / 60) % 24).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}`;
/** A side event's key in career_marks (made once). */
const sideKey = (s, x) => `side:${s.index}:${x.week}:${x.kind}`;

/** A side event's stages: `SIDES[kind].stages` different roads of its country, one weather, from hour `h` (UTC), a
 *  Service Park before the first. -> [{track, day, service, weather, time}] or null (no roads). */
export function sideStages(cat, s, x, h = 10, rand = seeded(`side:${s.index}:${x.week}:${x.kind}`)) {
  const r = cat.rallies.find((y) => y.name === x.rally);
  const pool = r ? r.stages.map((y) => ({ track: y.track, stageId: y.stageId, lengthM: y.lengthM })) : [];
  const weather = careerWeather(x.rally, s.quarter, rand);
  for (let k = SIDES[x.kind].stages; k >= 1; k--) {
    const template = Array.from({ length: k }, (_, i) => ({ day: 1, service: i === 0, weather, time: hhmm(h * 60 + i * 20) }));
    const picks = drawStages(pool, template, new Set(), SIDES[x.kind].maxKm || null, rand, { twice: true });
    if (picks) return picks;
  }
  return null;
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
  const cat = catalog(await routesRows(env));
  const stages = sideStages(cat, s, x);
  if (!stages) { console.error('career side', s.index, x.week, x.kind, 'no roads'); return [[], 0]; }
  const stmts = [];
  for (const tier of TIERS) {
    const mine = { ...x, ...sideCalendar(s, tierIndex(tier.id)).find((y) => y.week === x.week && y.kind === x.kind) };
    for (const c of champsOfTier(tier.id)) {
      const k = checkEvent({ name: sideName(mine), rally: x.rally, carClasses: c.classes, rules: CAREER_RULES, stages,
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
    const a = one('fanshow', { finished: true, rep: 0 })[0], b = one('fanshow', { finished: true, rep: 1000 })[0];
    const c = one('fanshow', { finished: true, pos: 1 })[1];
    return `${e(a)} to ${e(b)} to appear (your reputation), up to ${e(c)} more for the fastest`;
  }
  if (kind === 'sponsor') return `${e(one('sponsor', { finished: true })[0])} and 15 more on your next pitch to the sponsor`;
  const [st, pr] = one('weekend', { finished: true, pos: 1 });
  return `${e(st)} to finish, ${e(pr)} to the winner`;
}

/** The season's side events as a driver of championship `champ` (tier `tierId`) sees them: [{kind, name, about, week,
 *  opens, closes, rally, status, pay, sponsor, eventId, stages, me}] in calendar order. leagueId: the
 *  championship's league. */
export async function sidesOut(env, s, champ, tierId, leagueId, sid, now) {
  const plan = sideCalendar(s, tierIndex(tierId));
  const { results: rounds } = await env.DB.prepare(`SELECT x.event_id, x.side, x.no, e.name, e.opens, e.closes, e.stages, le.status AS my_status, le.done AS my_done,
        r.pos AS my_pos, r.earned AS my_earned, r.settled AS my_settled
      FROM career_rounds x JOIN league_events e ON e.id = x.event_id
      LEFT JOIN league_entries le ON le.event_id = x.event_id AND le.steam_id = ?3
      LEFT JOIN career_results r ON r.event_id = x.event_id AND r.steam_id = ?3
      WHERE x.kind = 'side' AND x.season = ?1 AND x.champ = ?2`).bind(s.index, champ, sid || '').all();
  void leagueId;
  return plan.map((x) => {
    const sp = x.sponsor ? sponsorOf(x.sponsor) : null;
    const base = { kind: x.kind, name: sideName(x), title: x.kind === 'sponsor' && sp ? `${sp.name} Day` : SIDES[x.kind].name,
      about: SIDES[x.kind].about, week: x.week, opens: x.opens, closes: x.closes, rally: x.rally, pay: payText(x.kind, tierId),
      stages: SIDES[x.kind].stages, sponsor: sp ? { key: sp.key, name: sp.name, color: sp.color } : null };
    const r = rounds.find((y) => y.side === x.kind && y.no === x.week);
    return { ...base, eventId: r ? r.event_id : null, status: r ? eventStatus(r, now) : now < x.opens ? 'upcoming' : now < x.closes ? 'open' : 'closed',
      me: r && r.my_status ? meOf(r) : null };
  });
}
const meOf = (r) => ({ status: r.my_status, done: r.my_done || 0, pos: r.my_pos ?? null, earned: r.my_earned ?? null, settled: !!r.my_settled });
