// The driver rating and the world ranking (like iRacing's iRating), and each daily's results kept for the driver
// pages (src/drivers.js).
//
// What counts (the user's choices, 2026-10-11; 2026-12-06: "only the 2 main dailies, no cups, after the Mini Challenge"):
// both dailies; the matches of a cup that started by CUPS_RATED_UNTIL (the MINI CHALLENGE, played to its end), no later
// cup's; not 1V1s, not league events (friends or a second account could farm them). Everyone starts at RATING.start on the day it is switched on (RATING_FROM in
// wrangler.toml: a fresh start, nothing before it is rated). A daily is a race of everyone on its board: the finishers
// by their place, every DNF (retired, invalid, a start that never finished) last, together. The maths is iRacing's
// iRating as the sim-racing community reconstructed it (iRacing never published it; the user asked for it, 2026-10-12):
// each pair of drivers gives the chance one finishes ahead of the other from both ratings (chance(): 3200 v 1600 is
// 3 to 1; a gap counts for less the higher both are, 1600 apart nearing 2 to 1); a driver's change is (drivers beaten
// - expected - fudge) times RATING.perRace / the field. The fudge, (field / 2 - place) / 100, adds about 1 point a race
// in all. A cup match is a
// race of two (+50 / -49 between equals); one that nobody finished, or a dead heat, is not rated. The world ranking
// lists everyone with a rating (banned drivers left out).
//
// Each daily is taken once its day is over and settled (the cron, resultsTick): its results go to daily_results (the
// driver pages; every day since FIRST_DAY, also before RATING_FROM) and, from RATING_FROM, into the ratings. A daily
// or a cup match is taken once (daily_done, rating_done: a second go clashes on their keys and changes nothing). The
// free plan allows 50 D1 queries a cron run: a few dailies a run, each a handful of bulk statements.

export const RATING = { start: 1500, br1: 1600 / Math.LN2, perRace: 200 };
/** The last start of a cup whose matches are rated (the MINI CHALLENGE's): a cup starting later doesn't move ratings. */
export const CUPS_RATED_UNTIL = Date.parse('2026-11-22T18:00:00Z');
/** Are a cup's matches rated (its start, ms)? */
export const cupRated = (starts) => starts != null && starts <= CUPS_RATED_UNTIL;

/** iRacing's chance that a driver rated a finishes ahead of one rated b. */
export function chance(a, b) {
  const ea = Math.exp(-a / RATING.br1), eb = Math.exp(-b / RATING.br1);
  return ((1 - ea) * eb) / ((1 - eb) * ea + (1 - ea) * eb);
}

/** Is the rating on for a day (YYYY-MM-DD)? */
export const ratingOn = (env, date) => !!env.RATING_FROM && date >= env.RATING_FROM;

/** A race's places from a board's entries ({steamId, status, totalMs}): finishers by their time (equal times share a
 *  place), every DNF last together. -> [{steamId, pos}] */
export function racePlaces(entries) {
  const fin = entries.filter((e) => e.status === 'finished' && e.totalMs != null).sort((a, b) => a.totalMs - b.totalMs);
  const out = [];
  fin.forEach((e, i) => out.push({ steamId: e.steamId, pos: i && e.totalMs === fin[i - 1].totalMs ? out[i - 1].pos : i + 1 }));
  const last = fin.length + 1;
  for (const e of entries) if (!(e.status === 'finished' && e.totalMs != null)) out.push({ steamId: e.steamId, pos: last });
  return out;
}

/** The rating changes of one race. field: [{steamId, pos, rating}] (rating: what they have, undefined for someone
 *  new). -> Map steamId -> change (rounded to 0.1) */
export function raceDeltas(field) {
  const out = new Map();
  const n = field.length;
  if (n < 2) return out;
  const r = field.map((d) => (d.rating == null ? RATING.start : d.rating));
  field.forEach((d, i) => {
    let score = 0, expected = 0, same = 0;
    field.forEach((o, j) => {
      if (i === j) return;
      score += d.pos < o.pos ? 1 : d.pos === o.pos ? 0.5 : 0;
      if (d.pos === o.pos) same++;
      expected += chance(r[i], r[j]);
    });
    const fudge = (n / 2 - (d.pos + same / 2)) / 100;     // (a shared place: the middle of the places it takes)
    out.set(d.steamId, Math.round(10 * (score - expected - fudge) * RATING.perRace / n) / 10);
  });
  return out;
}

// ------------------------------------------------------------------ splits (matchmaking), from SPLITS_FROM

// Splits (the user, 11 Dec 2026: "a matchmaking mechanism from tomorrow", as iRacing's): from SPLITS_FROM (wrangler.toml)
// a daily's board is no longer one race of everyone. Its drivers are sorted by their rating as it stood when the day
// began (locked: the day's own first daily doesn't move anyone for its second), best first, and cut into splits of
// about SPLIT.size: as many splits as it takes for none to be bigger (ceil(N / size)), the drivers shared out evenly,
// the higher splits taking the one over. Each split is a race of its own for the rating (its finishers by their place
// in it, its DNFs last), so a driver only gains or loses against the drivers of their split. The board, the overall
// place and everything else stay the whole field's. A split's strength (SOF) is iRacing's: the rating whose chance
// against the field averages out, br1 * ln(n / sum(exp(-r / br1))).
export const SPLIT = { size: 30 };

/** Are a day's dailies (YYYY-MM-DD) split? */
export const splitsOn = (env, date) => !!env.SPLITS_FROM && date >= env.SPLITS_FROM;

/** The sizes of the splits of n drivers: ceil(n / size) of them, even, the first ones a driver bigger. */
export function splitSizes(n, size = SPLIT.size) {
  if (n <= 0) return [];
  const k = Math.ceil(n / size), base = Math.floor(n / k), extra = n % k;
  return Array.from({ length: k }, (_, i) => base + (i < extra ? 1 : 0));
}

/** The splits of a daily's drivers. drivers: [{steamId, locked, races}] (locked: the rating when the day began;
 *  undefined for someone new: RATING.start). Best first; equal ratings: more races first, then by Steam id (always the
 *  same). -> Map steamId -> split (1 = the top split) */
export function makeSplits(drivers, size = SPLIT.size) {
  const r = (d) => (d.locked == null ? RATING.start : d.locked);
  const order = [...drivers].sort((a, b) => r(b) - r(a) || (b.races || 0) - (a.races || 0) || (a.steamId < b.steamId ? -1 : a.steamId > b.steamId ? 1 : 0));
  const out = new Map();
  let i = 0;
  splitSizes(order.length, size).forEach((n, s) => { for (let j = 0; j < n; j++) out.set(order[i++].steamId, s + 1); });
  return out;
}

/** A field's strength (iRacing's SOF) from its ratings, rounded; null for nobody. */
export function strengthOf(ratings) {
  if (!ratings.length) return null;
  const sum = ratings.reduce((s, r) => s + Math.exp(-(r == null ? RATING.start : r) / RATING.br1), 0);
  return Math.round(RATING.br1 * Math.log(ratings.length / sum));
}

/** What drivers have now and had when a day began (its dailies' changes taken off): Map steamId -> {rating, races,
 *  locked} (one query). */
export async function lockedRatingsOf(env, ids, date) {
  if (!ids.length) return new Map();
  const { results } = await env.DB.prepare(`SELECT r.steam_id, r.rating, r.races,
        r.rating - COALESCE((SELECT SUM(h.delta) FROM rating_history h WHERE h.steam_id = r.steam_id AND h.ref LIKE ?2), 0) AS locked,
        r.races - (SELECT COUNT(*) FROM rating_history h WHERE h.steam_id = r.steam_id AND h.ref LIKE ?2) AS locked_races
      FROM ratings r WHERE r.steam_id IN (SELECT value FROM json_each(?1))`).bind(JSON.stringify(ids), `daily:${date}/%`).all();
  return new Map(results.map((x) => [x.steam_id, { rating: x.rating, races: x.races,
    ...(x.locked_races > 0 ? { locked: x.locked, lockedRaces: x.locked_races } : {}) }]));
}

/** What drivers have now: Map steamId -> {rating, races} (one query). */
export async function ratingsOf(env, ids) {
  if (!ids.length) return new Map();
  const { results } = await env.DB.prepare('SELECT steam_id, rating, races FROM ratings WHERE steam_id IN (SELECT value FROM json_each(?))')
    .bind(JSON.stringify(ids)).all();
  return new Map(results.map((x) => [x.steam_id, { rating: x.rating, races: x.races }]));
}

/** The statements applying a race's changes (in the batch with what makes it happen once): ratings, their history.
 *  changes: [{steamId, delta, before}] (before: undefined for someone new). */
export function ratingStmts(env, changes, ref, now) {
  if (!changes.length) return [];
  const rows = changes.map((c) => ({ id: c.steamId, d: c.delta, after: Math.round(10 * ((c.before == null ? RATING.start : c.before) + c.delta)) / 10 }));
  const j = JSON.stringify(rows);
  return [
    env.DB.prepare(`INSERT INTO ratings (steam_id, rating, races, peak, updated)
        SELECT json_extract(j.value, '$.id'), ?2 + json_extract(j.value, '$.d'), 1, MAX(?2, ?2 + json_extract(j.value, '$.d')), ?3
          FROM json_each(?1) j WHERE true
      ON CONFLICT(steam_id) DO UPDATE SET rating = ratings.rating + (excluded.rating - ?2), races = ratings.races + 1,
        peak = MAX(ratings.peak, ratings.rating + (excluded.rating - ?2)), updated = excluded.updated`).bind(j, RATING.start, now),
    env.DB.prepare(`INSERT INTO rating_history (steam_id, ref, delta, after, created)
        SELECT json_extract(j.value, '$.id'), ?2, json_extract(j.value, '$.d'), json_extract(j.value, '$.after'), ?3 FROM json_each(?1) j`)
      .bind(j, ref, now),
  ];
}

/** A cup's decided matches, rated (with RATING_FROM on): the statements for the batch deciding them. decided:
 *  [{id, a, b, winner, note}] (a bye, nobody finishing or a dead heat: not rated). */
export async function cupMatchStmts(env, decided, now) {
  const rated = decided.filter((d) => d.a && d.b && d.winner && !/^(nobody finished|a dead heat)/.test(d.note || ''));
  if (!rated.length) return [];
  const have = await ratingsOf(env, rated.flatMap((d) => [d.a, d.b]));
  const stmts = [env.DB.prepare('INSERT INTO rating_done (ref, created) SELECT value, ? FROM json_each(?)')
    .bind(now, JSON.stringify(rated.map((d) => `cup:${d.id}`)))];
  for (const d of rated) {
    const field = [d.a, d.b].map((sid) => ({ steamId: sid, pos: sid === d.winner ? 1 : 2, ...(have.get(sid) || {}) }));
    const deltas = raceDeltas(field);
    stmts.push(...ratingStmts(env, field.map((f) => ({ steamId: f.steamId, delta: deltas.get(f.steamId), before: f.rating })), `cup:${d.id}`, now));
  }
  return stmts;
}

// ------------------------------------------------------------------ the dailies: results and ratings, once a day

const SETTLED_MS = 24 * 3600000 + 65 * 60000;   // a day's dailies are taken at 01:05 UTC the next day (late runs, DNFs)
const PER_RUN = 2;                               // dailies taken a cron run (the first runs catch up on the past days)
const day = (t) => new Date(t).toISOString().slice(0, 10);

/** The cron's part: the next dailies not taken yet, oldest first (from `first`, the first day ACR Daily had): their
 *  results kept and, from RATING_FROM, rated. board(date, slot): the daily's board (index.js leaderboard).
 *  -> [{date, slot, drivers, rated}] */
export async function resultsTick(env, now, board, { first, slots = 2, perRun = PER_RUN } = {}) {
  const { results } = await env.DB.prepare('SELECT date, slot FROM daily_done WHERE date >= ?').bind(first).all();
  const done = new Set(results.map((r) => `${r.date}/${r.slot}`));
  const out = [];
  for (let t = Date.parse(first + 'T00:00:00Z'); t + SETTLED_MS <= now && out.length < perRun; t += 86400000) {
    for (let slot = 1; slot <= slots && out.length < perRun; slot++) {
      const date = day(t);
      if (done.has(`${date}/${slot}`)) continue;
      out.push(await takeDaily(env, date, slot, now, await board(date, slot)));
    }
  }
  return out;
}

/** One daily taken: its results kept, rated from RATING_FROM (in splits from SPLITS_FROM), marked done, all in one
 *  batch (a second go: nothing). */
export async function takeDaily(env, date, slot, now, b) {
  const entries = (b && b.entries) || [];
  const rated = ratingOn(env, date) && entries.length >= 2;
  const split = rated && splitsOn(env, date);
  const places = racePlaces(entries);
  const posOf = new Map(places.map((p) => [p.steamId, p.pos]));
  const have = !rated ? new Map() : split ? await lockedRatingsOf(env, entries.map((e) => e.steamId), date)
    : await ratingsOf(env, entries.map((e) => e.steamId));
  // the splits (each its own race) or the whole board as one
  const splitOf = split ? makeSplits(entries.map((e) => ({ steamId: e.steamId, ...(have.get(e.steamId) || {}),
    races: (have.get(e.steamId) || {}).lockedRaces || 0 }))) : new Map();
  const deltas = new Map(), splitPos = new Map(), splitField = new Map();
  if (rated) {
    const groups = new Map();
    for (const e of entries) {
      const s = splitOf.get(e.steamId) || 0;
      if (!groups.has(s)) groups.set(s, []);
      groups.get(s).push(e);
    }
    for (const [s, g] of groups) {
      const pl = racePlaces(g);
      for (const [k, v] of raceDeltas(pl.map((p) => ({ ...p, ...(have.get(p.steamId) || {}) })))) deltas.set(k, v);
      if (s) for (const p of pl) { splitPos.set(p.steamId, p.pos); splitField.set(p.steamId, g.length); }
    }
  }
  const st = entries.length ? await env.DB.prepare('SELECT track, car FROM runs WHERE date = ? AND slot = ? LIMIT 1').bind(date, slot).first() : null;
  const ref = `daily:${date}/${slot}`;
  const rows = entries.map((e) => {
    const fin = e.status === 'finished' && e.totalMs != null;
    const h = have.get(e.steamId) || {};
    return { id: e.steamId, place: fin ? posOf.get(e.steamId) : null, status: fin ? 'finished' : 'dnf', t: fin ? e.totalMs : null,
      gap: fin ? e.gapMs : null, run: e.runId || null, d: rated ? deltas.get(e.steamId) : null,
      sp: split ? splitOf.get(e.steamId) : null, spp: split && fin ? splitPos.get(e.steamId) : null, spf: split ? splitField.get(e.steamId) : null,
      lk: split ? (h.locked == null ? RATING.start : Math.round(10 * h.locked) / 10) : null,
      rb: rated ? (h.rating == null ? RATING.start : Math.round(10 * h.rating) / 10) : null };
  });
  try {
    await env.DB.batch([
      env.DB.prepare('INSERT INTO daily_done (date, slot, rated, splits, created) VALUES (?, ?, ?, ?, ?)')
        .bind(date, slot, rated ? 1 : 0, split ? new Set(splitOf.values()).size : null, now),
      ...(rows.length ? [env.DB.prepare(`INSERT OR REPLACE INTO daily_results (date, slot, steam_id, place, field, status, total_ms, gap_ms,
          run_id, track, car, delta, split, split_place, split_field, locked_rating, rating_before)
        SELECT ?1, ?2, json_extract(j.value, '$.id'), json_extract(j.value, '$.place'), ?3, json_extract(j.value, '$.status'),
          json_extract(j.value, '$.t'), json_extract(j.value, '$.gap'), json_extract(j.value, '$.run'), ?4, ?5, json_extract(j.value, '$.d'),
          json_extract(j.value, '$.sp'), json_extract(j.value, '$.spp'), json_extract(j.value, '$.spf'), json_extract(j.value, '$.lk'),
          json_extract(j.value, '$.rb')
        FROM json_each(?6) j`).bind(date, slot, entries.length, st ? st.track : null, st ? st.car : null, JSON.stringify(rows))] : []),
      ...(rated ? [env.DB.prepare('INSERT INTO rating_done (ref, created) VALUES (?, ?)').bind(ref, now),
        ...ratingStmts(env, entries.map((e) => ({ steamId: e.steamId, delta: deltas.get(e.steamId),
          before: (have.get(e.steamId) || {}).rating })), ref, now)] : []),
    ]);
  } catch (e) {
    if (!/UNIQUE|constraint/i.test(String((e && e.message) || e))) throw e;   // (taken already)
    return { date, slot, drivers: entries.length, rated: false, already: true };
  }
  return { date, slot, drivers: entries.length, rated, ...(split ? { splits: new Set(splitOf.values()).size } : {}) };
}

/** A daily's splits, for its page (/splits): {date, slot, track, car, rated, drivers, splits: [{split, sof, drivers,
 *  rows: [...]}]} or null (not taken yet). Without splits (before SPLITS_FROM) the whole board as one, split null. */
export async function dailySplits(env, date, slot) {
  const [done, res] = await env.DB.batch([
    env.DB.prepare('SELECT rated, splits FROM daily_done WHERE date = ? AND slot = ?').bind(date, slot),
    env.DB.prepare(`SELECT d.*, p.name, p.avatar, p.country, t.tag, t.color AS tag_color, t.id AS team_id, t.tag_fmt
        FROM daily_results d JOIN players p ON p.steam_id = d.steam_id LEFT JOIN team_members m ON m.steam_id = d.steam_id
        LEFT JOIN teams t ON t.id = m.team_id
       WHERE d.date = ? AND d.slot = ? ORDER BY COALESCE(d.split, 0), d.place IS NULL, COALESCE(d.split_place, d.place), d.steam_id`).bind(date, slot),
  ]);
  const dn = done.results[0];
  if (!dn) return null;
  const groups = new Map();
  for (const x of res.results) {
    const k = x.split || 0;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(x);
  }
  const first = res.results[0] || {};
  return { date, slot, track: first.track || null, car: first.car || null, rated: !!dn.rated, drivers: res.results.length,
    split: !!dn.splits, splits: [...groups].sort((a, b) => a[0] - b[0]).map(([k, rows]) => ({
      split: k || null,
      // (a daily rated before 0074 kept no ratings: no strength rather than a made-up one)
      sof: dn.rated && rows.some((x) => x.locked_rating != null || x.rating_before != null)
        ? strengthOf(rows.map((x) => (x.locked_rating != null ? x.locked_rating : x.rating_before))) : null,
      drivers: rows.length,
      rows: rows.map((x) => ({ steamId: x.steam_id, name: x.name, avatar: x.avatar || null, country: x.country || null,
        team: x.tag ? { id: x.team_id, tag: x.tag, color: x.tag_color, tagFmt: x.tag_fmt || null } : null,
        place: k ? x.split_place : x.place, overall: x.place, status: x.status, totalMs: x.total_ms, runId: x.run_id,
        before: x.rating_before == null ? null : Math.round(x.rating_before), delta: x.delta,
        after: x.rating_before == null || x.delta == null ? null : Math.round(x.rating_before + x.delta) })),
    })) };
}

/** The last daily taken (YYYY-MM-DD, slot) or null: where /splits opens. */
export async function lastDailyTaken(env) {
  return env.DB.prepare('SELECT date, slot FROM daily_done WHERE rated = 1 ORDER BY date DESC, slot DESC LIMIT 1').first();
}

// ------------------------------------------------------------------ the world ranking

/** A page of the world ranking (everyone rated, banned drivers left out), by country if asked: -> {total, rows}. */
export async function rankingPage(env, { country = null, page = 1, size = 100 } = {}) {
  const where = `p.banned = 0${country ? ' AND p.country = ?' : ''}`;
  const binds = country ? [country] : [];
  const [rows, total] = await env.DB.batch([
    env.DB.prepare(`SELECT r.steam_id, r.rating, r.races, r.peak, p.name, p.avatar, p.country, t.tag, t.color AS tag_color, t.id AS team_id, t.tag_fmt
        FROM ratings r JOIN players p ON p.steam_id = r.steam_id LEFT JOIN team_members m ON m.steam_id = r.steam_id
        LEFT JOIN teams t ON t.id = m.team_id
       WHERE ${where} ORDER BY r.rating DESC, r.races DESC, r.steam_id LIMIT ? OFFSET ?`).bind(...binds, size, (page - 1) * size),
    env.DB.prepare(`SELECT COUNT(*) AS n FROM ratings r JOIN players p ON p.steam_id = r.steam_id WHERE ${where}`).bind(...binds),
  ]);
  return { total: total.results[0].n, page, size, rows: rows.results.map((x, i) => ({ rank: (page - 1) * size + i + 1,
    steamId: x.steam_id, name: x.name, avatar: x.avatar || null, country: x.country || null, rating: Math.round(x.rating),
    races: x.races, peak: Math.round(x.peak), team: x.tag ? { id: x.team_id, tag: x.tag, color: x.tag_color, tagFmt: x.tag_fmt || null } : null })) };
}

/** A driver's place in the world ranking: {rating, races, peak, rank, of} or null (not rated yet). */
export const RANK_SQL = `SELECT x.rating, x.races, x.peak,
    (SELECT COUNT(*) FROM ratings r JOIN players p ON p.steam_id = r.steam_id WHERE p.banned = 0 AND r.rating > x.rating) + 1 AS rank,
    (SELECT COUNT(*) FROM ratings r JOIN players p ON p.steam_id = r.steam_id WHERE p.banned = 0) AS total
  FROM ratings x WHERE x.steam_id = ?`;
export const rankOut = (r) => (r ? { rating: Math.round(r.rating), races: r.races, peak: Math.round(r.peak), rank: r.rank, of: r.total } : null);
