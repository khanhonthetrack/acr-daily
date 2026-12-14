// ROAD TO PRO's sponsor market (docs/career.md; careerdata.js MARKET; the user, 14 Dec 2026: "Design how you attract
// sponsors. Is everyone given a sponsor? Do you have to fight for it with other drivers online?", their pick: a backer
// for everyone, the brands' seats fought for). Each brand has MARKET.seats[tier] seats in each championship group. In a
// pitch window (the off-season week, for the next season; week 6, the seats still free for the rest of the season) a
// driver pitches to up to 3 brands of their tier, in their order. The pitches and their scores are public and move
// until the close (results, reputation, the image the brand wants: interviews, src/careerpress.js). At the close each
// group's pitches are matched (careerdata.js matchPitches: a stable match) and the contracts made.

import { BACKER, brandsOfTier, CAREER, champOf, fitOf, groupName, imageOf, MARKET, matchPitches, nextPitchWindow, OBJECTIVES,
  pitchScore, pitchWindow, seasonAt, seasonByIndex, seatsOf, SLOTS, sponsorOf, SPONSORS, sponsorTerms, tierOf, TRAIT_NAMES } from './careerdata.js';
import { eur, newsStmt, tierOfChamp } from './careerhooks.js';

const DAY = 86400000;
const parse = (s, d = null) => { try { return s ? JSON.parse(s) : d; } catch { return d; } };
const inList = (col) => `${col} IN (SELECT value FROM json_each(?))`;

/** What the scores stand on for a set of drivers in a window: Map sid -> {pos, field, rep, image, days (Set of brands
 *  whose Sponsor Day they finished this season)}. Pre-season: last season's place in its group (career_seasons);
 *  mid-season: this season's rallies so far (their places in the group, a DNF 0). */
async function basisOf(env, season, win, sids, now) {
  const list = JSON.stringify(sids);
  const [{ results: drv }, { results: last }, { results: res }, { results: days }] = await env.DB.batch([
    env.DB.prepare(`SELECT steam_id, rep, showman, professional, fans FROM career_drivers WHERE ${inList('steam_id')}`).bind(list),
    env.DB.prepare(`SELECT steam_id, pos, field FROM career_seasons WHERE season = ? AND ${inList('steam_id')}`).bind(season - 1, list),
    env.DB.prepare(`SELECT r.steam_id, r.facts FROM career_results r JOIN career_rounds x ON x.event_id = r.event_id WHERE x.kind = 'round'
      AND x.season = ? AND r.settled IS NOT NULL AND ${inList('r.steam_id')}`).bind(win ? season : season - 1, list),
    env.DB.prepare(`SELECT DISTINCT x.by AS brand, e.steam_id FROM career_rounds x JOIN league_entries e ON e.event_id = x.event_id
      WHERE x.kind = 'side' AND x.side = 'sponsor' AND x.season = ? AND e.status = 'finished' AND ${inList('e.steam_id')}`).bind(win ? season : season - 1, list),
  ]);
  const out = new Map();
  for (const d of drv) {
    const l = last.find((x) => x.steam_id === d.steam_id);
    const mine = res.filter((x) => x.steam_id === d.steam_id).map((x) => parse(x.facts)).filter(Boolean);
    let pos = null, field = 0;
    if (!win && l && l.pos != null) { pos = l.pos; field = l.field; }
    else if (mine.length) {                            // (an average place: 1 the top of the group, 0 its last, a DNF 0)
      const avg = mine.reduce((a, f) => a + (f.finished && f.pos && f.finishers > 1 ? 1 - (f.pos - 1) / (f.finishers - 1) : f.finished ? 1 : 0), 0) / mine.length;
      pos = 1 + (1 - avg) * 99; field = 100;
    }
    out.set(d.steam_id, { pos, field, rep: d.rep, image: imageOf(d), days: new Set(days.filter((x) => x.steam_id === d.steam_id).map((x) => x.brand)) });
  }
  return out;
}
const scoreOf = (b, brand) => (b ? pitchScore({ pos: b.pos, field: b.field, rep: b.rep, fit: fitOf(sponsorOf(brand), b.image), sponsorDay: b.days.has(brand) }) : 0);

/** The windows closed by now and not settled: settled (one a run). The pre-season window waits for the season's groups.
 *  -> contracts made. */
export async function closePitches(env, now, epoch = CAREER.epoch) {
  const s = seasonAt(now, epoch);
  const wins = [{ season: s.index, win: 0, closes: s.starts }, { season: s.index, win: 1, closes: s.starts + MARKET.midWeek * 7 * DAY }];
  for (const w of wins) {
    if (now < w.closes) continue;
    const key = `pitch:${w.season}:${w.win}`;
    if (await env.DB.prepare('SELECT at FROM career_marks WHERE key = ?').bind(key).first()) continue;
    if (w.win === 0 && !(await env.DB.prepare('SELECT at FROM career_marks WHERE key = ?').bind(`groups:${w.season}`).first())) continue;
    return closeWindow(env, w.season, w.win, now, key);
  }
  return 0;
}

async function closeWindow(env, season, win, now, key) {
  const [{ results: pitches }, { results: drivers }, { results: active }] = await env.DB.batch([
    env.DB.prepare('SELECT * FROM career_pitches WHERE season = ? AND win = ?').bind(season, win),
    env.DB.prepare('SELECT steam_id, champ, COALESCE(grp, 1) AS grp FROM career_drivers'),
    env.DB.prepare(`SELECT steam_id, key FROM career_contracts WHERE kind = 'sponsor' AND state = 'active' AND season = ?`).bind(season),
  ]);
  const stmts = [env.DB.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').bind(key, now)];
  let made = 0;
  if (pitches.length) {
    const where = new Map(drivers.map((d) => [d.steam_id, d]));
    const basis = await basisOf(env, season, win, [...new Set(pitches.map((p) => p.steam_id))], now);
    const groups = new Map();                            // 'champ:grp' -> [pitch]
    for (const p of pitches) {
      const d = where.get(p.steam_id);
      if (!d) continue;
      const k = `${d.champ}:${d.grp}`;
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(p);
    }
    for (const [k, ps] of groups) {
      const [champ, grp] = k.split(':');
      const tier = champOf(champ).tier;
      const members = new Set(drivers.filter((d) => d.champ === champ && String(d.grp) === grp).map((d) => d.steam_id));
      const mine = active.filter((c) => members.has(c.steam_id));
      const seats = new Map(brandsOfTier(tier).map((b) => [b.key, Math.max(0, seatsOf(tier) - mine.filter((c) => c.key === b.key).length)]));
      const slots = new Map([...members].map((sid) => [sid, Math.max(0, SLOTS[tier] - mine.filter((c) => c.steam_id === sid).length)]));
      const ok = ps.filter((p) => seats.has(p.brand) && (basis.get(p.steam_id) || {}).rep >= sponsorOf(p.brand).rep
        && !mine.some((c) => c.steam_id === p.steam_id && c.key === p.brand));
      const won = matchPitches(ok.map((p) => ({ sid: p.steam_id, brand: p.brand, pref: p.pref, score: scoreOf(basis.get(p.steam_id), p.brand) })), seats, slots);
      for (const w of won) {
        const sp = sponsorOf(w.brand), b = basis.get(w.sid);
        const fit = fitOf(sp, b.image);
        const terms = { obj: sp.obj, goal: sp.goal, ...sponsorTerms(sp, tier, fit), fit, wants: sp.wants, score: w.score };
        stmts.push(env.DB.prepare(`INSERT INTO career_contracts (steam_id, kind, key, season, champ, terms, state, signed) VALUES (?, 'sponsor', ?, ?, ?, ?, 'active', ?)`)
          .bind(w.sid, w.brand, season, champ, JSON.stringify(terms), now),
        newsStmt(env, w.sid, 'deal', `${sp.name} chose you (pitch ${w.score}): ${eur(terms.retainer)} a rally, ${eur(terms.bonus)} for "${OBJECTIVES[sp.obj]}"`, now));
        made++;
      }
      for (const p of ok) {
        if (won.some((w) => w.sid === p.steam_id && w.brand === p.brand)) continue;
        if (won.some((w) => w.sid === p.steam_id) && (slots.get(p.steam_id) || 0) <= won.filter((w) => w.sid === p.steam_id).length) continue;   // (their slots filled)
        stmts.push(newsStmt(env, p.steam_id, 'deal', `${sponsorOf(p.brand).name} took other pitches in group ${groupName(+grp)} (yours: ${scoreOf(basis.get(p.steam_id), p.brand)})`, now));
      }
    }
  }
  try { for (let i = 0; i < stmts.length; i += 90) await env.DB.batch(stmts.slice(i, i + 90)); } catch (e) {
    if (/UNIQUE|constraint/i.test(String(e && e.message || e))) return 0;   // (closed by another run)
    throw e;
  }
  return made;
}

/** POST /api/career/pitch {brands: [key, ...] in order (3 at most; [] takes them back)}: a driver's pitches in the
 *  open window. d: their row. -> {ok} or {error, status}. */
export async function placePitches(env, d, b, now, epoch = CAREER.epoch) {
  const w = pitchWindow(now, epoch);
  if (!w) {
    const n = nextPitchWindow(now, epoch);
    return { error: `the sponsor market is closed: it opens ${n ? new Date(n.opens).toUTCString().slice(0, 16) : 'later'}`, status: 409 };
  }
  const tier = tierOfChamp(d.champ);
  const brands = [...new Set((Array.isArray(b.brands) ? b.brands : []).map(String))];
  if (brands.length > MARKET.pitches) return { error: `${MARKET.pitches} brands at most`, status: 400 };
  const can = new Set(brandsOfTier(tier).map((x) => x.key));
  const { results: mine } = await env.DB.prepare(`SELECT key FROM career_contracts WHERE steam_id = ? AND kind = 'sponsor' AND season = ?
    AND state IN ('active', 'dropped')`).bind(d.steam_id, w.season).all();
  for (const k of brands) {
    const sp = sponsorOf(k);
    if (!sp || !can.has(k)) return { error: `${sp ? sp.name : k} doesn't sponsor the ${tierOf(tier).name} tier`, status: 400 };
    if (d.rep < sp.rep) return { error: `${sp.name} looks at drivers with ${sp.rep} reputation or more`, status: 403 };
    if (mine.some((c) => c.key === k)) return { error: `you have had ${sp.name}'s contract this season`, status: 409 };
  }
  await env.DB.batch([
    env.DB.prepare('DELETE FROM career_pitches WHERE season = ? AND win = ? AND steam_id = ?').bind(w.season, w.win, d.steam_id),
    ...brands.map((k, i) => env.DB.prepare('INSERT INTO career_pitches (season, win, steam_id, brand, pref, created) VALUES (?, ?, ?, ?, ?, ?)')
      .bind(w.season, w.win, d.steam_id, k, i + 1, now)),
  ]);
  return { ok: true };
}

/** The sponsor market as a driver sees it: {window (open: {season, win, opens, closes}), next (the next window), backer,
 *  brands: [{key, name, color, wants, wantsName, objective, terms (at your fit now), seats, taken, pitching, mine (your
 *  pref or null), score, rank, board: [{name, score, me}] (the top pitches, public), eligible, why}], pitches (your
 *  brands in order), seats (your sponsor slots)}. d: their row; s: the season. */
export async function marketOut(env, d, s, now, epoch = CAREER.epoch) {
  const tier = tierOfChamp(d.champ);
  const w = pitchWindow(now, epoch), next = w ? null : nextPitchWindow(now, epoch);
  const season = w ? w.season : s.index;
  const grp = d.grp || 1;
  const [{ results: members }, { results: pitches }, { results: active }] = await env.DB.batch([
    env.DB.prepare('SELECT d.steam_id, p.name FROM career_drivers d LEFT JOIN players p ON p.steam_id = d.steam_id WHERE d.champ = ? AND COALESCE(d.grp, 1) = ?')
      .bind(d.champ, grp),
    env.DB.prepare('SELECT * FROM career_pitches WHERE season = ? AND win = ?').bind(season, w ? w.win : -1),
    env.DB.prepare(`SELECT steam_id, key, state FROM career_contracts WHERE kind = 'sponsor' AND season = ? AND state IN ('active', 'dropped')`).bind(season),
  ]);
  const inGroup = new Set(members.map((m) => m.steam_id));
  const names = new Map(members.map((m) => [m.steam_id, m.name || 'Driver']));
  const gp = pitches.filter((p) => inGroup.has(p.steam_id));
  const basis = await basisOf(env, season, w ? w.win : 1, [...new Set([...gp.map((p) => p.steam_id), d.steam_id])], now);
  const meBasis = basis.get(d.steam_id) || { pos: null, field: 0, rep: d.rep, image: imageOf(d), days: new Set() };
  const brands = brandsOfTier(tier).map((sp) => {
    const taken = active.filter((c) => c.key === sp.key && c.state === 'active' && inGroup.has(c.steam_id)).length;
    const board = gp.filter((p) => p.brand === sp.key).map((p) => ({ sid: p.steam_id, name: names.get(p.steam_id), score: scoreOf(basis.get(p.steam_id), sp.key) }))
      .sort((a, b) => b.score - a.score);
    const mineP = gp.find((p) => p.steam_id === d.steam_id && p.brand === sp.key);
    const score = scoreOf(meBasis, sp.key);
    const had = active.some((c) => c.steam_id === d.steam_id && c.key === sp.key);
    const why = d.rep < sp.rep ? `needs ${sp.rep} reputation` : had ? 'yours this season' : seatsOf(tier) - taken <= 0 ? 'no seat left this season' : null;
    return { key: sp.key, name: sp.name, color: sp.color, wants: sp.wants, wantsName: TRAIT_NAMES[sp.wants], objective: OBJECTIVES[sp.obj],
      terms: sponsorTerms(sp, tier, fitOf(sp, meBasis.image)), fit: fitOf(sp, meBasis.image), seats: seatsOf(tier), taken,
      pitching: board.length, mine: mineP ? mineP.pref : null, score, rank: mineP ? board.findIndex((x) => x.sid === d.steam_id) + 1 : null,
      board: board.slice(0, 8).map((x) => ({ name: x.name, score: x.score, me: x.sid === d.steam_id })), eligible: !why, why, rep: sp.rep };
  });
  return { window: w, next, season: seasonByIndex(season, epoch).name, group: groupName(grp),
    backer: { retainer: BACKER.retainer * tierOf(tier).m },
    brands, pitches: gp.filter((p) => p.steam_id === d.steam_id).sort((a, b) => a.pref - b.pref).map((p) => p.brand),
    slots: SLOTS[tier], max: MARKET.pitches, weights: MARKET.weights,
    basis: { results: meBasis.pos != null ? Math.round(100 * (1 - (meBasis.pos - 1) / Math.max(1, meBasis.field - 1))) : 50, rep: Math.min(100, d.rep) } };
}

export { SPONSORS };
