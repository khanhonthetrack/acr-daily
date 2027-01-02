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


import { cached } from './cache.js';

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
 *  new: `start`, RANK's own: src/rankpoints.js). -> Map steamId -> change (rounded to 0.1) */
export function raceDeltas(field, start = RATING.start) {
  const out = new Map();
  const n = field.length;
  if (n < 2) return out;
  const r = field.map((d) => (d.rating == null ? start : d.rating));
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

/** Where each of the two numbers is kept, and what everyone starts at: the dailies' rating and RANK. */
export const DAILY_BOOK = { ratings: 'ratings', history: 'rating_history', start: RATING.start };
export const RANK_BOOK = { ratings: 'rank_ratings', history: 'rank_history', start: 1200 };

/** What drivers have now: Map steamId -> {rating, races} (one query). */
export async function ratingsOf(env, ids, book = DAILY_BOOK) {
  if (!ids.length) return new Map();
  const { results } = await env.DB.prepare(`SELECT steam_id, rating, races FROM ${book.ratings} WHERE steam_id IN (SELECT value FROM json_each(?))`)
    .bind(JSON.stringify(ids)).all();
  return new Map(results.map((x) => [x.steam_id, { rating: x.rating, races: x.races }]));
}

/** The statements applying a race's changes (in the batch with what makes it happen once): ratings, their history.
 *  changes: [{steamId, delta, before}] (before: undefined for someone new). */
export function ratingStmts(env, changes, ref, now, book = DAILY_BOOK) {
  if (!changes.length) return [];
  const rows = changes.map((c) => ({ id: c.steamId, d: c.delta, after: Math.round(10 * ((c.before == null ? book.start : c.before) + c.delta)) / 10 }));
  const j = JSON.stringify(rows);
  return [
    env.DB.prepare(`INSERT INTO ${book.ratings} (steam_id, rating, races, peak, updated)
        SELECT json_extract(j.value, '$.id'), ?2 + json_extract(j.value, '$.d'), 1, MAX(?2, ?2 + json_extract(j.value, '$.d')), ?3
          FROM json_each(?1) j WHERE true
      ON CONFLICT(steam_id) DO UPDATE SET rating = ${book.ratings}.rating + (excluded.rating - ?2), races = ${book.ratings}.races + 1,
        peak = MAX(${book.ratings}.peak, ${book.ratings}.rating + (excluded.rating - ?2)), updated = excluded.updated`).bind(j, book.start, now),
    env.DB.prepare(`INSERT INTO ${book.history} (steam_id, ref, delta, after, created)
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

/** One daily taken: its results kept, rated from RATING_FROM, marked done, all in one batch (a second go: nothing). */
export async function takeDaily(env, date, slot, now, b) {
  const entries = (b && b.entries) || [];
  const rated = ratingOn(env, date) && entries.length >= 2;
  const places = racePlaces(entries);
  const posOf = new Map(places.map((p) => [p.steamId, p.pos]));
  const have = rated ? await ratingsOf(env, entries.map((e) => e.steamId)) : new Map();
  const deltas = rated ? raceDeltas(places.map((p) => ({ ...p, ...(have.get(p.steamId) || {}) }))) : new Map();
  const st = entries.length ? await env.DB.prepare('SELECT track, car FROM runs WHERE date = ? AND slot = ? LIMIT 1').bind(date, slot).first() : null;
  const ref = `daily:${date}/${slot}`;
  const rows = entries.map((e) => {
    const fin = e.status === 'finished' && e.totalMs != null;
    return { id: e.steamId, place: fin ? posOf.get(e.steamId) : null, status: fin ? 'finished' : 'dnf', t: fin ? e.totalMs : null,
      gap: fin ? e.gapMs : null, run: e.runId || null, d: rated ? deltas.get(e.steamId) ?? null : null };
  });
  try {
    await env.DB.batch([
      env.DB.prepare('INSERT INTO daily_done (date, slot, rated, created) VALUES (?, ?, ?, ?)').bind(date, slot, rated ? 1 : 0, now),
      ...(rows.length ? [env.DB.prepare(`INSERT OR REPLACE INTO daily_results (date, slot, steam_id, place, field, status, total_ms, gap_ms,
          run_id, track, car, delta)
        SELECT ?1, ?2, json_extract(j.value, '$.id'), json_extract(j.value, '$.place'), ?3, json_extract(j.value, '$.status'),
          json_extract(j.value, '$.t'), json_extract(j.value, '$.gap'), json_extract(j.value, '$.run'), ?4, ?5, json_extract(j.value, '$.d')
        FROM json_each(?6) j`).bind(date, slot, entries.length, st ? st.track : null, st ? st.car : null, JSON.stringify(rows))] : []),
      ...(rated ? [env.DB.prepare('INSERT INTO rating_done (ref, created) VALUES (?, ?)').bind(ref, now),
        ...ratingStmts(env, entries.map((e) => ({ steamId: e.steamId, delta: deltas.get(e.steamId),
          before: (have.get(e.steamId) || {}).rating })), ref, now)] : []),
    ]);
  } catch (e) {
    if (!/UNIQUE|constraint/i.test(String((e && e.message) || e))) throw e;   // (taken already)
    return { date, slot, drivers: entries.length, rated: false, already: true };
  }
  return { date, slot, drivers: entries.length, rated };
}

/** A run put back on its daily's board after the daily was taken (a lost result reinstated: src/index.js reinstateRun; edk,
 *  26 Dec 2026: the replay sent the morning after, no points for it): its driver is rated as if it had been there in
 *  time, against the field as it was taken, with the ratings everyone had then. A DNF taken for it is made up for. The
 *  others keep their places and points. Their later entries in the history move along with it. The run must be the one
 *  that counts on the board (the caller's to know). Once a run (rating_done). -> {delta, was, place, field} or
 *  {skipped: why} */
export async function rateLate(env, runId, now) {
  const run = await env.DB.prepare(`SELECT r.id, r.date, r.slot, r.steam_id, r.track, r.car, r.total_ms, d.rated, d.created AS taken
      FROM runs r LEFT JOIN daily_done d ON d.date = r.date AND d.slot = r.slot
     WHERE r.id = ? AND r.status = 'finished' AND r.total_ms IS NOT NULL`).bind(runId).first();
  if (!run) return { skipped: 'no finished run' };
  if (run.taken == null) return { skipped: 'the daily is not taken yet' };
  const { date, slot, steam_id: sid } = run, ref = `daily:${date}/${slot}`;
  const [field, mineBefore] = await env.DB.batch([
    env.DB.prepare(`SELECT d.steam_id, d.status, d.total_ms, d.delta, h.after - h.delta AS before FROM daily_results d
        LEFT JOIN rating_history h ON h.steam_id = d.steam_id AND h.ref = ?1 WHERE d.date = ?2 AND d.slot = ?3`).bind(ref, date, slot),
    env.DB.prepare(`SELECT after FROM rating_history WHERE steam_id = ?1 AND (created < ?2 OR (created = ?2 AND ref < ?3))
        ORDER BY created DESC, ref DESC LIMIT 1`).bind(sid, run.taken, ref),
  ]);
  const had = field.results.find((r) => r.steam_id === sid) || null;
  if (had && had.status === 'finished') return { skipped: 'counted already' };
  const others = field.results.filter((r) => r.steam_id !== sid);
  const places = racePlaces([...others.map((r) => ({ steamId: r.steam_id, status: r.status, totalMs: r.total_ms })),
    { steamId: sid, status: 'finished', totalMs: run.total_ms }]);
  const before = mineBefore.results[0] ? mineBefore.results[0].after : RATING.start;
  const was = new Map(others.map((r) => [r.steam_id, r.before]));
  const rated = !!run.rated && places.length >= 2;
  const round = (x) => Math.round(10 * x) / 10;
  const delta = rated ? raceDeltas(places.map((p) => ({ ...p, rating: p.steamId === sid ? before : was.get(p.steamId) }))).get(sid) : null;
  const old = had && had.delta != null ? had.delta : null;
  const more = rated ? round(delta - (old || 0)) : 0;
  const place = places.find((p) => p.steamId === sid).pos;
  const best = Math.min(run.total_ms, ...others.filter((r) => r.status === 'finished' && r.total_ms != null).map((r) => r.total_ms));
  try {
    await env.DB.batch([
      env.DB.prepare('INSERT INTO rating_done (ref, created) VALUES (?, ?)').bind(`late:${run.id}`, now),
      env.DB.prepare(`INSERT INTO daily_results (date, slot, steam_id, place, field, status, total_ms, gap_ms, run_id, track, car, delta)
          VALUES (?1, ?2, ?3, ?4, ?5, 'finished', ?6, ?7, ?8, ?9, ?10, ?11)
        ON CONFLICT(steam_id, date, slot) DO UPDATE SET place = excluded.place, field = excluded.field, status = excluded.status,
          total_ms = excluded.total_ms, gap_ms = excluded.gap_ms, run_id = excluded.run_id, delta = excluded.delta`)
        .bind(date, slot, sid, place, places.length, run.total_ms, run.total_ms - best, run.id, run.track, run.car, delta),
      ...(rated ? [
        env.DB.prepare(`UPDATE rating_history SET after = ROUND(after + ?1, 1)
            WHERE steam_id = ?2 AND (created > ?3 OR (created = ?3 AND ref > ?4))`).bind(more, sid, run.taken, ref),
        env.DB.prepare(`INSERT INTO rating_history (steam_id, ref, delta, after, created) VALUES (?1, ?2, ?3, ?4, ?5)
          ON CONFLICT(steam_id, ref) DO UPDATE SET delta = excluded.delta, after = excluded.after`)
          .bind(sid, ref, delta, round(before + delta), run.taken),
        env.DB.prepare(`INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?1, ?2 + ?3, 1, MAX(?2, ?2 + ?3), ?4)
          ON CONFLICT(steam_id) DO UPDATE SET rating = ratings.rating + ?3, races = ratings.races + ?5, updated = ?4,
            peak = MAX(ratings.peak, ratings.rating + ?3, (SELECT MAX(after) FROM rating_history WHERE steam_id = ?1))`)
          .bind(sid, RATING.start, more, now, old == null ? 1 : 0),
      ] : []),
    ]);
  } catch (e) {
    if (!/UNIQUE|constraint/i.test(String((e && e.message) || e))) throw e;   // (rated late already)
    return { skipped: 'counted already' };
  }
  return { date, slot, steamId: sid, place, field: places.length, delta, was: old, more };
}

// ------------------------------------------------------------------ the world ranking

/** A page of the world ranking (everyone rated, banned drivers left out), by country if asked, of the rating or of RANK
 *  (book): -> {total, rows}. */
export async function rankingPage(env, { country = null, page = 1, size = 100, book = DAILY_BOOK } = {}) {
  const where = `p.banned = 0${country ? ' AND p.country = ?' : ''}`;
  const binds = country ? [country] : [];
  const [rows, total] = await env.DB.batch([
    env.DB.prepare(`SELECT r.steam_id, r.rating, r.races, r.peak, p.name, p.avatar, p.country, t.tag, t.color AS tag_color, t.id AS team_id, t.tag_fmt
        FROM ${book.ratings} r JOIN players p ON p.steam_id = r.steam_id LEFT JOIN team_members m ON m.steam_id = r.steam_id
        LEFT JOIN teams t ON t.id = m.team_id
       WHERE ${where} ORDER BY r.rating DESC, r.races DESC, r.steam_id LIMIT ? OFFSET ?`).bind(...binds, size, (page - 1) * size),
    env.DB.prepare(`SELECT COUNT(*) AS n FROM ${book.ratings} r JOIN players p ON p.steam_id = r.steam_id WHERE ${where}`).bind(...binds),
  ]);
  return { total: total.results[0].n, page, size, rows: rows.results.map((x, i) => ({ rank: (page - 1) * size + i + 1,
    steamId: x.steam_id, name: x.name, avatar: x.avatar || null, country: x.country || null, rating: Math.round(x.rating),
    races: x.races, peak: Math.round(x.peak), team: x.tag ? { id: x.team_id, tag: x.tag, color: x.tag_color, tagFmt: x.tag_fmt || null } : null })) };
}

/** The world ranking's places for many drivers at once: -> (rating) => its place, as placeSql counts it (1 + the drivers rated higher, the
 *  banned left out), null for none. From one list of every rating, a copy kept for WORLD_MS: counted in SQL for each driver of a
 *  list, on every look at it, it read a billion rows a day (28 Dec 2026), and for one driver's own place still one row in six (1 Jan 2027: twice the
 *  drivers, four times the rows). A race just rated shows in the places some minutes later. book: the dailies' ranking or RANK's. */
const WORLD_MS = 5 * 60000, WORLD_NEAR_S = 120;
const short = (x) => Math.round(x * 1e6) / 1e6;        // (kept and compared so: half the size)
// (both rankings in one copy: a driver's page asks for both)
const ratingsKept = (env) => cached(env, 'world-places', WORLD_MS, async () => {
    const books = [DAILY_BOOK, RANK_BOOK], rs = await env.DB.batch(books.map((b) => env.DB.prepare(`SELECT r.rating FROM ${b.ratings} r
      JOIN players p ON p.steam_id = r.steam_id WHERE p.banned = 0 ORDER BY r.rating DESC`)));
    return Object.fromEntries(books.map((b, i) => [b.ratings, rs[i].results.map((r) => short(r.rating))]));
  }, WORLD_NEAR_S);
function placesIn(all) {
  const place = (rating) => {
    if (rating == null) return null;
    const mine = short(rating);
    let lo = 0, hi = all.length;                       // (highest first: how many are above it)
    while (lo < hi) { const mid = (lo + hi) >> 1; if (all[mid] > mine) lo = mid + 1; else hi = mid; }
    return lo + 1;
  };
  place.of = all.length;                               // (how many are in the ranking)
  return place;
}
export const worldPlaces = async (env, book = DAILY_BOOK) => placesIn((await ratingsKept(env))[book.ratings]);
/** ...in the dailies' ranking and in RANK's: [place, place]. */
export const bothPlaces = async (env) => { const kept = await ratingsKept(env); return [DAILY_BOOK, RANK_BOOK].map((b) => placesIn(kept[b.ratings])); };

/** A driver's line in a ranking, without the place (rankOut puts it in, from worldPlaces). */
export const ratingSql = (book) => `SELECT rating, races, peak FROM ${book.ratings} WHERE steam_id = ?`;
/** ...as the pages show it: {rating, races, peak, rank, of}, or null (not rated yet). place: worldPlaces' of the same book. */
export const rankOut = (r, place) => (r ? { rating: Math.round(r.rating), races: r.races, peak: Math.round(r.peak), rank: place(r.rating),
  of: Math.max(place.of, place(r.rating)) } : null);
