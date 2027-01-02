// Hidden events: what a league event, a 1V1 or a cup keeps from its drivers until it ends, so nobody hotlaps it
// beforehand (league_events.hide, JSON {weather, times, stages}; set in the event's form, all three by default since
// migration 0029; events made before it hide nothing):
//   weather  the stages' weather
//   times    the stages' time of day, and the drivers' results (stage times, totals, positions, gaps, splits)
//   stages   the stages' names, lengths and maps (the location stays)
// It ends when the event does: a league event or a 1V1 once it has closed (and its grace for late results is over), or a
// 1V1 when it is settled; a cup's matches when the cup is over (every round races the same stages: src/cups.js clears it).
// Or at a moment set beforehand, for everyone (hide.until, ms): CAREER's rallies show their itinerary 24 hours before they open.
//
// Who sees what before then: the league's owner and admins see everything (they set it up and steward it); a 1V1's
// challenger and a cup's maker see the set-up (not the others' results); a driver sees the set-up once their app has
// asked for it to set the rally up (DRIVE: POST /api/events/:id/reveal, kept in event_reveals) or once they have started
// it, and their own times. Everyone else sees "Hidden". The app needs the stages to set the game's save up, so a
// determined driver can still find them in the save after DRIVE; starting the stage commits them (a restart is a DNF).

import { LIMITS } from './leagues.js';

export const hideOf = (ev) => (ev && ev.hide ? JSON.parse(ev.hide) : null);

/** The event's hide flags while they still hold: null when nothing is hidden (any more). kind: its league's kind. */
export function activeHide(ev, kind, now) {
  const h = hideOf(ev);
  if (!h || !(h.weather || h.times || h.stages) || (h.until && now >= h.until)) return null;
  if (kind !== 'cup' && kind !== 'tcup' && now > ev.closes + LIMITS.graceMs) return null;   // (a cup's, a team cup's: till it is over)
  return h;
}

/** What one viewer doesn't see of an event: h = activeHide(); knows: they see its set-up (staff, its maker, a driver who
 *  revealed or started it); staff: the league's owner or admins (they see the results too). -> {weather, time, stages,
 *  results} (true: kept from them), or null when they see everything. */
export function viewHide(h, { knows = false, staff = false } = {}) {
  if (!h || staff) return null;
  const v = { weather: !!h.weather && !knows, time: !!h.times && !knows, stages: !!h.stages && !knows,
    results: h.results === undefined ? !!h.times : !!h.times && !!h.results };   // (results: false: its round is over, the results show)
  return v.weather || v.time || v.stages || v.results ? v : null;
}

/** An event as eventOut gives it, with what the viewer may not see taken out (null). Sets o.hidden (the event's own
 *  flags, or null) and o.revealed (whether the viewer sees its set-up). */
export function maskEvent(o, h, v) {
  o.hidden = h ? { weather: !!h.weather, times: !!h.times, stages: !!h.stages } : null;
  o.revealed = !v || !(v.weather || v.time || v.stages);
  if (!v) return o;
  o.stages = o.stages.map((s) => maskStage(s, v));
  if (v.stages) o.lengthM = null;
  return o;
}

/** One stage (eventOut's, or a cup's or a 1V1's as they list it) without what v keeps. */
export function maskStage(s, v) {
  if (!v) return s;
  const out = { ...s };
  // (an event in several places: which stage is in which place too; the event's own list of places stays)
  if (v.stages) Object.assign(out, { track: null, name: null, stageId: null, lengthM: null },
    'rally' in out ? { rally: null, surface: null } : {});
  if (v.weather) {
    Object.assign(out, { weather: null, weatherLabel: null, weatherGame: null });
    if ('turnsTo' in out) Object.assign(out, { turnsTo: null, turnsToLabel: null, turnsToGame: null, weatherSeed: null });
    if ('road' in out) out.road = null;
  }
  if (v.time) Object.assign(out, { time: null, startSeconds: null });
  return out;
}

// ---- a rally's results up to the driver's own last stage (NemethR on Discord, 26 Dec 2026: "only see the stage times of the stage you
// completed already, and see the overall times after that stage"): whoever is in the middle of a championship's or a rally's event sees it
// as it stood after the stages they have done. leaguesapi.js upToOf says for whom.

/** An event's entries, times and penalties (leaguesapi resultsOf) as they were after its first k stages: who went on, or retired later,
 *  is still running there. */
export function upTo(res, k) {
  return {
    entries: res.entries.map((e) => (e.done < k ? e
      : { ...e, status: 'running', reason: null, done: k, on_stage: null, superrally: e.superrally != null && e.superrally < k ? e.superrally : null })),
    times: res.times.filter((t) => t.stage_no < k),
    penalties: res.penalties.filter((p) => p.stage_no == null || p.stage_no < k),
  };
}

/** Those standings' rows with the places after stage k (0-based, the next one): everyone who has done as many, by total. The others after them. */
export function placesUpTo(rows, k) {
  const on = rows.filter((r) => r.status === 'running' && r.done >= k && r.driven && r.totalMs != null)
    .sort((a, b) => b.driven - a.driven || a.totalMs - b.totalMs);
  on.forEach((r, i) => { const p = on[i - 1]; r.rank = p && p.driven === r.driven && p.totalMs === r.totalMs ? p.rank : i + 1; });
  return on.concat(rows.filter((r) => !on.includes(r)));
}

const ORDER = { finished: 0, running: 1, dnf: 2, dsq: 3 };

/** Standings rows (eventStandings) without the results: everyone's status and how many stages they have driven, by
 *  name; only `me` keeps their own times (no position: that would tell the others' pace). */
export function maskRows(rows, me) {
  return rows.map((r) => {
    const mine = me && r.steamId === me;
    return { ...r, rank: null, gapMs: null, liveGapMs: null, liveGapAfter: null, ...(mine ? {} : { totalMs: null, penaltyMs: null, stewardMs: null }),
      stages: r.stages.map((x) => (!x || x.retired ? null : mine ? { ...x, pos: null, cumPos: null, cumGapMs: null, ...(x.shakedown ? { place: null } : {}) }
        : { timeMs: null, penaltyMs: null, stewardMs: null, totalMs: null, pos: null, cumPos: null, cumGapMs: null, splits: null })) };
  }).sort((a, b) => ORDER[a.status] - ORDER[b.status] || (a.name || '').localeCompare(b.name || ''));
}

/** The events of `ids` whose set-up `sid` sees, and those whose results too: -> {knows: Set, staff: Set} (one query). */
export async function viewerOf(env, sid, ids) {
  return viewersIn(sid && ids.length ? (await viewerStmt(env, sid, ids).all()).results : []);
}
export const viewersIn = (rows) => ({ knows: new Set(rows.map((r) => r.id)), staff: new Set(rows.filter((r) => r.staff).map((r) => r.id)) });
/** Its question, its rows read by viewersIn: for who asks it with others (GET /api/me/events). */
export const viewerStmt = (env, sid, ids) => env.DB.prepare(`SELECT e.id, (l.kind IN ('league', 'event') AND (l.owner = ?2 OR EXISTS (SELECT 1 FROM league_members m
      WHERE m.league_id = l.id AND m.steam_id = ?2 AND m.role = 'admin'))) AS staff FROM league_events e JOIN leagues l ON l.id = e.league_id
    WHERE e.id IN (SELECT value FROM json_each(?1)) AND (l.owner = ?2
      OR (l.kind = 'league' AND EXISTS (SELECT 1 FROM league_members m WHERE m.league_id = l.id AND m.steam_id = ?2 AND m.role = 'admin'))
      OR EXISTS (SELECT 1 FROM league_entries x WHERE x.event_id = e.id AND x.steam_id = ?2)
      OR EXISTS (SELECT 1 FROM event_reveals r WHERE r.event_id = e.id AND r.steam_id = ?2))`).bind(JSON.stringify(ids), sid);
