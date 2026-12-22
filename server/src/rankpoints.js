// RANK: a number of its own beside the dailies' rating (the user, 22 Dec 2026: "In the ranking there are 2 tabs: rating and
// rank (new) ... Everyone starts at 1200. IRating style system for ranked events (ranked + wrs events). It is only
// applicable for 6>= people who sign up"). docs/rank.md.
//
// What counts: every hourly RANKED session and every World Rally Series session, each a race of its own, that starts from
// RANK_FROM on (wrangler.toml; nothing before it) and had RANK.min drivers or more signed up when its registration closed.
// CUSTOM and special events never. The maths is the rating's (src/rating.js: iRacing's iRating), from its own start.
//
// The places are the session's own results: RANKED's finishers by their time, everyone else last together; a WRS session as
// its table counts it (a stage not finished 30:00, so a DNF is ranked by how far it got). Signed up and never started:
// last, as a DNF. Email accounts are left out, of the 6 too (src/accounts.js: one person could have several).
//
// The cron (rankTick) takes each session once (rank_done), the first closed first, once late results can no longer
// arrive. A result changed by hand after that doesn't move RANK, as with the dailies.

import { isEmailId } from './accounts.js';
import { LIMITS } from './leagues.js';
import { eventsRows } from './leaguesapi.js';
import { dnsEntries, SERIES, seriesOf } from './liverallies.js';
import { RANK_BOOK, raceDeltas, ratingsOf, ratingStmts } from './rating.js';
import { countedStandings } from './wrs.js';

export const RANK = { start: RANK_BOOK.start, min: 6, settledMs: LIMITS.graceMs + 5 * 60000, perRun: 3 };

/** RANK's first moment (ms), or null: not on. */
export const rankFrom = (env) => { const t = Date.parse((env && env.RANK_FROM) || ''); return Number.isFinite(t) ? t : null; };
/** Has RANK begun? (Until then the pages say it starts soon.) */
export const rankOn = (env, now) => rankFrom(env) != null && now >= rankFrom(env);
const hourly = (key) => SERIES.some((s) => s.key === key);   // (asked, not kept: liverallies.js and this one import each other)
const isWrsKey = (key) => /^wrs\d/.test(String(key));
/** Does a session (its series' key, its start) count for RANK, with enough drivers? */
export const rankable = (env, key, starts) => rankFrom(env) != null && starts >= rankFrom(env) && (hourly(key) || isWrsKey(key));
/** What the app says of it: {min, have} (have: its sign-ups that count), or null: a session that never counts. */
export const rankRule = (env, key, starts, ids) => (rankable(env, key, starts)
  ? { min: RANK.min, have: ids.filter((id) => !isEmailId(id)).length } : null);

/** A session's places for RANK. rows: its standings; ids: everyone signed up; stages: how many (a WRS one's). */
export function sessionPlaces(key, rows, ids, stages) {
  const table = isWrsKey(key) ? countedStandings(rows, stages) : rows;
  const by = new Map(table.map((r) => [r.steamId, r]));
  const placed = ids.filter((id) => { const r = by.get(id); return r && r.status !== 'dsq' && r.totalMs != null && (r.status === 'finished' || r.classified); })
    .map((id) => ({ steamId: id, t: by.get(id).totalMs, fin: by.get(id).status === 'finished' }))
    .sort((a, b) => a.t - b.t);
  const out = [];
  placed.forEach((x, i) => out.push({ steamId: x.steamId, pos: i && x.t === placed[i - 1].t ? out[i - 1].pos : i + 1 }));
  const has = new Set(placed.map((x) => x.steamId));
  for (const id of ids) if (!has.has(id)) out.push({ steamId: id, pos: placed.length + 1 });
  return out;
}

/** The cron's part: the next sessions over and settled, the first closed first. -> [{ref, drivers, rated}] */
export async function rankTick(env, now, { perRun = RANK.perRun } = {}) {
  const from = rankFrom(env);
  if (from == null) return [];
  const { results } = await env.DB.prepare(`SELECT ls.series, ls.starts, e.id, e.only_ids, e.stages FROM live_sessions ls
      JOIN league_events e ON e.id = ls.event_id
    WHERE ls.event_id > 0 AND ls.starts >= ?1 AND e.closes <= ?2 AND (ls.series IN (SELECT value FROM json_each(?3)) OR ls.series GLOB 'wrs[0-9]*')
      AND NOT EXISTS (SELECT 1 FROM rank_done d WHERE d.ref = 'live:' || e.id)
    ORDER BY e.closes, e.id LIMIT 40`).bind(from, now - RANK.settledMs, JSON.stringify(SERIES.map((s) => s.key))).all();
  const out = [], small = [];
  for (const s of results) {
    const ids = JSON.parse(s.only_ids || '[]').filter((id) => !isEmailId(id));
    const ref = `live:${s.id}`;
    if (ids.length < RANK.min) { small.push({ ref, n: ids.length }); out.push({ ref, drivers: ids.length, rated: false }); continue; }
    if (out.filter((x) => x.rated).length >= perRun) break;
    out.push(await takeSession(env, s, ids, ref, now));
  }
  if (small.length) {                                  // (too few: marked, so they are never looked at again)
    await env.DB.prepare(`INSERT OR IGNORE INTO rank_done (ref, rated, drivers, created)
      SELECT json_extract(j.value, '$.ref'), 0, json_extract(j.value, '$.n'), ?2 FROM json_each(?1) j`).bind(JSON.stringify(small), now).run();
  }
  return out;
}

/** One session taken: marked done and its drivers' changes, all in one batch (a second go: nothing). */
async function takeSession(env, s, ids, ref, now) {
  await dnsEntries(env, [s.id], now);
  const rows = (await eventsRows(env, [s.id], now)).get(s.id) || [];
  const places = sessionPlaces(s.series, rows, ids, JSON.parse(s.stages || '[]').length);
  const have = await ratingsOf(env, ids, RANK_BOOK);
  const deltas = raceDeltas(places.map((p) => ({ ...p, rating: (have.get(p.steamId) || {}).rating })), RANK.start);
  try {
    await env.DB.batch([
      env.DB.prepare('INSERT INTO rank_done (ref, rated, drivers, created) VALUES (?, 1, ?, ?)').bind(ref, ids.length, now),
      ...ratingStmts(env, ids.map((id) => ({ steamId: id, delta: deltas.get(id), before: (have.get(id) || {}).rating })), ref, now, RANK_BOOK),
    ]);
  } catch (e) {
    if (!/UNIQUE|constraint/i.test(String((e && e.message) || e))) throw e;   // (taken already)
    return { ref, drivers: ids.length, rated: false, already: true };
  }
  return { ref, drivers: ids.length, rated: true };
}

/** A driver's RANK over time, for their page: the last 60 changes, newest first (one statement; historyOut). */
export const rankHistoryStmt = (env, sid) => env.DB.prepare(`SELECT h.ref, h.delta, h.after, h.created, ls.series, ls.starts FROM rank_history h
    LEFT JOIN live_sessions ls ON ls.event_id = CAST(substr(h.ref, 6) AS INTEGER)
  WHERE h.steam_id = ? ORDER BY h.created DESC, h.ref DESC LIMIT 60`).bind(sid);
export const rankHistoryOut = (rows) => rows.slice().reverse().map((h) => ({ ref: h.ref, delta: h.delta, rating: Math.round(h.after),
  at: h.starts || h.created, name: (seriesOf(h.series) || {}).name || null }));
