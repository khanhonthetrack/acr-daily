// CAREER's side events (docs/career.md, src/careerdata.js SIDES and sideCalendar): the off weeks' Test Day, Fan Show and
// Sponsor Day (single player, open all week) and the Weekend Friendly (live, one car at a time, on a Saturday and on a
// Sunday: a driver in one of the two). Each is made for every championship, a week before it opens (one kind each run
// of the cron: careerTick), in the championship's league with no season, so it never counts in the standings:
//   the single-player ones: a league event and its career_rounds row (kind 'side', side its kind, no its week, by a
//     Sponsor Day's sponsor);
//   the friendly: two championship live rounds (custom_events, owned by ACR Daily, its spec's `career` saying whose), whose
//     rally is made as each session starts (src/liverallies.js publish, which writes its career_rounds row then).
// settleRound (src/career.js) pays them (sidePay); careerStart (src/careerhooks.js) lets a driver in with their career
// car, nothing to pay; the overview lists them (sidesOut).

import { catalog, checkEvent, eventStatus, newCode, OFFICIAL_OWNER } from './leagues.js';
import { drawStages } from './cups.js';
import { autoOpen } from './customrules.js';
import { routesRows } from './leaguesapi.js';
import { CAREER_RULES, careerWeather, champsOfTier, historicOf, seeded, SIDES, sideCalendar, sideName, sidePay, sponsorOf, TIERS,
  tierIndex } from './careerdata.js';

const DAY = 86400000, HOUR = 3600000, MIN = 60000;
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
    const [stmts, made] = x.kind === 'friendly' ? await makeFriendly(env, s, x, now, leagues) : await makeSingle(env, s, x, now, leagues);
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
      // (driven in the tier's historic class: the user, 14 Dec 2026, "have historic events instead")
      const k = checkEvent({ name: sideName(mine), rally: x.rally, carClasses: historicOf(tier.id).classes, rules: CAREER_RULES, stages,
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

/** The Weekend Friendly: its two sessions for every championship (championship live rounds with no season). */
async function makeFriendly(env, s, x, now, leagues) {
  const rows = await routesRows(env);
  const cat = catalog(rows);
  const routes = new Map(rows.map((r) => [r.track, r]));
  const t = SIDES.friendly.timing;
  const stmts = [];
  for (const slot of x.slots) {
    const stages = sideStages(cat, s, x, new Date(slot.starts).getUTCHours(), seeded(`side:${s.index}:${x.week}:friendly:${slot.key}`));
    if (!stages) { console.error('career friendly', s.index, x.week, 'no roads'); continue; }
    const timing = { firstMs: t.firstMin * MIN, turnMs: t.turnS * 1000, gapMs: t.gapS * 1000, breakMs: t.breakMin * MIN, maxDrivers: t.maxDrivers };
    const openMs = autoOpen({ ...timing, lengthsM: stages.map((y) => (routes.get(y.track) || {}).length || 8000) });
    for (const tier of TIERS) {
      for (const c of champsOfTier(tier.id)) {
        // (live, one car at a time on a timed queue: no superrally, a retirement is out)
        const k = checkEvent({ name: sideName(x, slot), rally: x.rally, carClasses: historicOf(tier.id).classes, rules: { ...CAREER_RULES, superrally: 0 }, stages,
          opens: slot.starts, closes: slot.starts + openMs }, cat, now);
        if (k.error) { console.error('career friendly', c.key, k.error); continue; }
        const v = k.value;
        const spec = { rally: v.rally, car: null, car_class: v.car_class, ...(v.car_classes ? { car_classes: v.car_classes } : {}),
          rules: v.rules, stages: v.stages, hide: null, career: { season: s.index, week: x.week, champ: c.key, tier: tier.id, slot: slot.key } };
        stmts.push(env.DB.prepare(`INSERT INTO custom_events (owner, name, about, spec, starts, signup_from, open_ms, first_ms, turn_ms,
          gap_ms, break_ms, max_drivers, public, code, crew, created, updated, league_id, season_id)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 0, ?, ?, ?, NULL)`).bind(OFFICIAL_OWNER.id, v.name, SIDES.friendly.about,
          JSON.stringify(spec), slot.starts, Math.min(x.opens, slot.starts - HOUR), openMs, timing.firstMs, timing.turnMs, timing.gapMs,
          timing.breakMs, timing.maxDrivers, newCode(), now, now, leagues.get(c.key)));
      }
    }
  }
  return [stmts, stmts.length];
}

/** The career_rounds row a Weekend Friendly session's rally gets as it starts (src/liverallies.js publish, in its
 *  batch): spec.career of its custom event; evId: the SQL of its new event's id (bound ?1 its league, ?2 its start). */
export function friendlyRoundStmt(env, career, evId, holder, starts, now) {
  return env.DB.prepare(`INSERT OR IGNORE INTO career_rounds (event_id, kind, side, season, tier, champ, no, created)
    SELECT ${evId}, 'side', 'friendly', ?3, ?4, ?5, ?6, ?7 WHERE ${evId} IS NOT NULL`)
    .bind(holder, starts, career.season, career.tier, career.champ, career.week, now);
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
  const [st, pr] = one('friendly', { finished: true, pos: 1 });
  return `${e(st)} to finish, ${e(pr)} to the winner`;
}

/** The season's side events as a driver of championship `champ` (tier `tierId`) sees them: [{kind, name, about, week,
 *  opens, closes, rally, status, pay, sponsor, eventId, stages, me, slots}] in calendar order. leagueId: the
 *  championship's league. */
export async function sidesOut(env, s, champ, tierId, leagueId, sid, now) {
  const plan = sideCalendar(s, tierIndex(tierId));
  const [rounds, lives] = await env.DB.batch([
    env.DB.prepare(`SELECT x.event_id, x.side, x.no, e.name, e.opens, e.closes, e.stages, le.status AS my_status, le.done AS my_done,
        r.pos AS my_pos, r.earned AS my_earned, r.settled AS my_settled
      FROM career_rounds x JOIN league_events e ON e.id = x.event_id
      LEFT JOIN league_entries le ON le.event_id = x.event_id AND le.steam_id = ?3
      LEFT JOIN career_results r ON r.event_id = x.event_id AND r.steam_id = ?3
      WHERE x.kind = 'side' AND x.season = ?1 AND x.champ = ?2`).bind(s.index, champ, sid || ''),
    env.DB.prepare(`SELECT c.id, c.starts, c.open_ms, json_extract(c.spec, '$.career.slot') AS slot, json_extract(c.spec, '$.career.week') AS week,
        (SELECT COUNT(*) FROM live_signups u WHERE u.series = 'cu' || c.id AND u.starts = c.starts) AS n,
        (SELECT 1 FROM live_signups u WHERE u.series = 'cu' || c.id AND u.starts = c.starts AND u.steam_id = ?3) AS mine
      FROM custom_events c WHERE c.league_id = ?2 AND c.cancelled = 0 AND json_extract(c.spec, '$.career.season') = ?1`)
      .bind(s.index, leagueId || '', sid || ''),
  ]);
  return plan.map((x) => {
    const sp = x.sponsor ? sponsorOf(x.sponsor) : null;
    const base = { kind: x.kind, name: sideName(x), title: x.kind === 'sponsor' && sp ? `${sp.name} Day` : SIDES[x.kind].name,
      about: SIDES[x.kind].about, week: x.week, opens: x.opens, closes: x.closes, rally: x.rally, pay: payText(x.kind, tierId),
      stages: SIDES[x.kind].stages, sponsor: sp ? { key: sp.key, name: sp.name, color: sp.color } : null };
    if (x.kind === 'friendly') {
      const mine = rounds.results.filter((r) => r.side === 'friendly' && r.no === x.week);
      const slots = x.slots.map((sl) => {
        const c = lives.results.find((r) => r.slot === sl.key && r.week === x.week);
        const ev = c ? mine.find((r) => r.opens === c.starts) : null;
        return { key: sl.key, name: sl.name, starts: sl.starts, closes: c ? c.starts + c.open_ms : null, customId: c ? c.id : null,
          series: c ? `cu${c.id}` : null, page: c ? `/c/${c.id}` : null, signups: c ? c.n : 0, registered: !!(c && c.mine),
          eventId: ev ? ev.event_id : null, me: ev && ev.my_status ? meOf(ev) : null };
      });
      const end = Math.max(...slots.map((y) => y.closes || y.starts + 3 * HOUR));
      return { ...base, closes: end, status: now < x.opens ? 'upcoming' : now < end ? 'open' : 'closed', slots,
        me: (slots.find((y) => y.me) || {}).me || null };
    }
    const r = rounds.results.find((y) => y.side === x.kind && y.no === x.week);
    return { ...base, eventId: r ? r.event_id : null, status: r ? eventStatus(r, now) : now < x.opens ? 'upcoming' : now < x.closes ? 'open' : 'closed',
      me: r && r.my_status ? meOf(r) : null };
  });
}
const meOf = (r) => ({ status: r.my_status, done: r.my_done || 0, pos: r.my_pos ?? null, earned: r.my_earned ?? null, settled: !!r.my_settled });
