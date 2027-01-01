// ROAD TO PRO's sponsor (docs/career.md; careerdata.js OFFERS): one a season, picked from three offers, and its two goals
// for each championship rally, the target (a place or better) and the rival (finish ahead of them). The user, 15 Dec
// 2026: "cut on management and focus more on rally. I like rivals (beat this rival) and target (set by sponsors btw)".
//
// The place a driver's pace says (expectedPlace: their rating in the group, then the season's results) is kept for each
// rally as it is first looked at or started (career_goals), so a target never gets harder once seen; it gets easier when
// more drivers turn up than it was worked out for (a season's first rally, its groups still filling). The rival is the
// season's: the neighbour by rating in the group, each the other's (dealSeasonGroups; a driver joining later gets the
// closest). A rival who skips a rally is stood in for at its close by the starter closest in rating (settleRound).

import { expectedPlace, GROUPS, OFFERS, offerOf, offerPay, sponsorOf, sponsorOffers, targetOf, tierOf } from './careerdata.js';
import { eur, newsStmt, tierOfChamp } from './careerhooks.js';

const parse = (s, d = null) => { try { return s ? JSON.parse(s) : d; } catch { return d; } };

/** A group as its goals see it: {members: Map sid -> {rating, name, rival, rivalSeason}, shares: Map sid -> [their
 *  results this season as shares of the field], starters (of the season's last settled rally, or null)}. */
export async function groupForm(env, champ, grp, season) {
  const [{ results: drv }, { results: res }] = await env.DB.batch([
    env.DB.prepare(`SELECT d.steam_id, d.rival, d.rival_season, COALESCE(r.rating, 1500) AS rating, p.name,
        EXISTS (SELECT 1 FROM career_results c JOIN career_rounds x ON x.event_id = c.event_id WHERE c.steam_id = d.steam_id
          AND x.kind IN ('round', 'preseason') AND x.season >= ?3 - 1) AS came
      FROM career_drivers d LEFT JOIN ratings r ON r.steam_id = d.steam_id LEFT JOIN players p ON p.steam_id = d.steam_id
      WHERE d.champ = ?1 AND COALESCE(d.grp, 1) = ?2 ORDER BY rating DESC, d.steam_id`).bind(champ, grp, season),
    env.DB.prepare(`SELECT r.steam_id, x.no, r.pos, r.finished, r.facts FROM career_results r JOIN career_rounds x ON x.event_id = r.event_id
      JOIN career_drivers d ON d.steam_id = r.steam_id WHERE x.kind = 'round' AND x.season = ?1 AND x.champ = ?2 AND r.settled IS NOT NULL
      AND d.champ = ?2 AND COALESCE(d.grp, 1) = ?3`).bind(season, champ, grp),
  ]);
  const members = new Map(drv.map((d) => [d.steam_id, { rating: d.rating, name: d.name || 'Driver', rival: d.rival, rivalSeason: d.rival_season, came: !!d.came }]));
  const shares = new Map();
  for (const r of res) {
    const f = parse(r.facts) || {};
    if (!r.finished || !r.pos || !f.finishers) continue;
    if (!shares.has(r.steam_id)) shares.set(r.steam_id, []);
    shares.get(r.steam_id).push(r.pos / f.finishers);
  }
  const last = Math.max(0, ...res.map((r) => r.no));
  return { members, shares, starters: last ? res.filter((r) => r.no === last).length : null };
}
/** {expected, field}: the place a driver's pace says, in the field the last rally had (the season's first: the group). Of Rookie's
 *  thousands only those count who came to a rally this season or the last (the preseason's with them): every ranked driver is in it, most
 *  never drive, and a target among them all would be met by finishing. More come than that: the target is eased (goalOf, settleRound). */
export function expectedIn(form, sid) {
  const all = [...form.members.values()], came = all.length > 2 * GROUPS.max ? all.filter((m) => m.came) : [], those = came.length >= GROUPS.max ? came : all;
  const field = Math.max(1, form.starters || those.length);
  const me = form.members.get(sid);
  return { field, expected: expectedPlace(those.map((m) => m.rating), me ? me.rating : 1500, form.shares.get(sid) || [], field) };
}
/** The driver closest in rating among `sids` (not sid), or null. */
export function closest(form, sid, sids) {
  const me = form.members.get(sid);
  if (!me) return null;
  return sids.filter((s) => s !== sid && form.members.has(s))
    .sort((a, b) => Math.abs(form.members.get(a).rating - me.rating) - Math.abs(form.members.get(b).rating - me.rating) || (a < b ? -1 : 1))[0] || null;
}
/** A driver's rival for a season: theirs if set and still in the group, else the closest (someone without one first).
 *  -> {rival (a steam id or null), stmts (what sets it)} */
export function rivalFor(env, form, sid, season) {
  const me = form.members.get(sid);
  if (!me) return { rival: null, stmts: [] };
  if (me.rival && me.rivalSeason === season && form.members.has(me.rival)) return { rival: me.rival, stmts: [] };
  const all = [...form.members.keys()];
  const free = all.filter((s) => { const m = form.members.get(s); return m.rivalSeason !== season || !form.members.has(m.rival); });
  const rival = closest(form, sid, free) || closest(form, sid, all);
  if (!rival) return { rival: null, stmts: [] };
  const set = (a, b) => env.DB.prepare('UPDATE career_drivers SET rival = ?, rival_season = ? WHERE steam_id = ?').bind(b, season, a);
  return { rival, stmts: [set(sid, rival), ...(free.includes(rival) ? [set(rival, sid)] : [])] };
}

/** A driver's sponsor of a season (career_contracts, its terms {offer}), or null. */
export const sponsorOfSeason = (env, sid, season) => env.DB.prepare(`SELECT * FROM career_contracts WHERE steam_id = ? AND season = ?
  AND kind = 'sponsor' ORDER BY id LIMIT 1`).bind(sid, season).first();
export const offerKeyOf = (contract) => offerOf((parse(contract && contract.terms) || {}).offer).key;
/** The contract's statements (once a season: nothing when there is one). offer: one of sponsorOffers'. */
export function signStmts(env, d, season, offer, now, auto = false) {
  const tier = tierOfChamp(d.champ), o = offerOf(offer.offer), pay = offerPay(offer.offer, tier);
  return [env.DB.prepare(`INSERT INTO career_contracts (steam_id, kind, key, season, champ, terms, state, signed)
      SELECT ?1, 'sponsor', ?2, ?3, ?4, ?5, 'active', ?6 WHERE NOT EXISTS (SELECT 1 FROM career_contracts WHERE steam_id = ?1 AND season = ?3 AND kind = 'sponsor')`)
    .bind(d.steam_id, offer.key, season, d.champ, JSON.stringify({ offer: offer.offer }), now),
  newsStmt(env, d.steam_id, 'deal', `${auto ? `You picked no sponsor, so ${offer.name} signed you` : `Signed with ${offer.name}`} (${o.name}): ${eur(pay.target)} for the target, ${eur(pay.rival)} for the rival`, now)];
}
/** POST /api/career/sign {key}: one of the season's three offers signed (once a season). -> {ok} or {error, status}. */
export async function signSponsor(env, d, season, key, now) {
  if (await sponsorOfSeason(env, d.steam_id, season)) return { error: 'you already have a sponsor for this season', status: 409 };
  const offer = sponsorOffers(d.steam_id, season, tierOfChamp(d.champ)).find((o) => o.key === key);
  if (!offer) return { error: 'no such offer now', status: 404 };
  await env.DB.batch(signStmts(env, d, season, offer, now));
  return { ok: true };
}

/** The goals of a rally for a driver, kept the first time they are asked for: {expected, field, rival} (a rival found
 *  later for a driver who was alone in the group then; a larger field once the group has grown). form: the group's
 *  (groupForm), read when null. */
export async function goalOf(env, d, round, now, form = null) {
  const read = () => env.DB.prepare('SELECT expected, field, rival FROM career_goals WHERE event_id = ? AND steam_id = ?').bind(round.event_id, d.steam_id).first();
  const have = await read();
  if (have && have.rival && !form) return have;
  const f = form || await groupForm(env, d.champ, d.grp || 1, round.season);
  const { expected, field } = expectedIn(f, d.steam_id);
  const eased = have && field > have.field && expected >= have.expected;
  if (have && have.rival && !eased) return have;
  const r = rivalFor(env, f, d.steam_id, round.season);
  await env.DB.batch([...r.stmts, env.DB.prepare('INSERT OR IGNORE INTO career_goals (event_id, steam_id, expected, field, rival, created) VALUES (?, ?, ?, ?, ?, ?)')
    .bind(round.event_id, d.steam_id, expected, field, r.rival, now),
  env.DB.prepare('UPDATE career_goals SET rival = COALESCE(rival, ?), expected = ?, field = ? WHERE event_id = ? AND steam_id = ?')
    .bind(r.rival, eased ? expected : have ? have.expected : expected, eased ? field : have ? have.field : field, round.event_id, d.steam_id)]);
  return read();
}
/** A rally about to start: its goals kept, and the Fair offer signed for a driver who picked none. */
export async function beforeStart(env, d, round, now) {
  if (!(await sponsorOfSeason(env, d.steam_id, round.season))) {
    const offers = sponsorOffers(d.steam_id, round.season, tierOfChamp(d.champ));
    await env.DB.batch(signStmts(env, d, round.season, offers.find((o) => o.offer === 'fair') || offers[0], now, true));
  }
  await goalOf(env, d, round, now);
}

/** The season's score against the rival from a driver's settled facts: {me, them} (draws left out; a rally they didn't drive and I finished: mine; the stand-ins of before 21 Dec 2026 left out). */
export function rivalScore(facts, rival) {
  const mine = facts.filter((f) => f && f.rival === rival && !f.standIn && f.rivalBeaten != null);
  return { me: mine.filter((f) => f.rivalBeaten).length, them: mine.filter((f) => !f.rivalBeaten).length };
}

/** The gap to the rival over the stages both have driven of a rally: {stages, ms (+: behind them)}, or null. view: the
 *  group's results (career.js groupView). */
export function gapTo(view, sid, rival) {
  let stages = 0, ms = 0;
  for (const st of (view && view.stages) || []) {
    if (!st.length) continue;                            // (nobody's times: the shakedown, a cancelled stage)
    const a = st.find((x) => x.steamId === sid), b = st.find((x) => x.steamId === rival);
    if (!a || !b || a.totalMs == null || b.totalMs == null) break;
    ms += a.totalMs - b.totalMs;
    stages++;
  }
  return stages ? { stages, ms } : null;
}

/** The sponsor as a driver sees it: {signed ({key, name, color, offer, offerName, pay}) or null, offers (none signed yet:
 *  the three, each with its pay and the target it would set now), season, goal (this rally's, or the season's so far:
 *  {target, expected, field, rival {steamId, name, score, started}, gap, eventId}), last (my last
 *  rally's goals once settled: {target, targetMet, rivalBeaten, rivalAway (they didn't drive it)})}.
 *  ds: the deal season's index; s: the season; round: the rally open (career_rounds row) or null; view: its group's results;
 *  facts: my settled facts of the season ([{event_id, facts}]). */
export async function sponsorOut(env, d, { ds, dsName, s, round, view, facts, now }) {
  const tier = tierOfChamp(d.champ);
  const contract = await sponsorOfSeason(env, d.steam_id, ds);
  const form = await groupForm(env, d.champ, d.grp || 1, s.index);
  const goal = round ? await goalOf(env, d, round, now, form) : null;
  const est = goal || expectedIn(form, d.steam_id);
  const offerKey = contract ? offerKeyOf(contract) : null;
  const sp = contract ? sponsorOf(contract.key) : null;
  const rivalSid = goal ? goal.rival : d.rival_season === s.index ? d.rival : null;
  const rival = rivalSid && form.members.get(rivalSid);
  const row = rival && view ? view.rows.find((r) => r.steamId === rivalSid) : null;
  const done = round || !facts.length ? null : facts[facts.length - 1].facts;
  return {
    season: dsName, tier: tierOf(tier).name,
    signed: contract ? { key: contract.key, name: sp ? sp.name : contract.key, color: sp ? sp.color : null, offer: offerKey,
      offerName: offerOf(offerKey).name, pay: offerPay(offerKey, tier) } : null,
    offers: contract ? [] : sponsorOffers(d.steam_id, ds, tier).map((o) => ({ ...o, offerName: offerOf(o.offer).name, pay: offerPay(o.offer, tier),
      target: targetOf(o.offer, est.expected, est.field) })),
    goal: { eventId: round ? round.event_id : null, expected: est.expected, field: est.field,
      target: contract && round ? targetOf(offerKey, est.expected, est.field) : null,
      rival: rival ? { steamId: rivalSid, name: rival.name, score: rivalScore(facts.map((r) => r.facts), rivalSid), started: !!row,
        status: row ? row.status : null } : null,
      gap: rival && view ? gapTo(view, d.steam_id, rivalSid) : null },
    last: done ? { target: done.target, targetMet: !!done.targetMet, rivalBeaten: done.rivalBeaten ?? null, rivalAway: !!done.rivalAway } : null,
  };
}
export { OFFERS };
