// CUSTOM events in several sessions, their results added up (#153, lockekazumaru, 18 Dec 2026: "several scheduled live
// sessions of one event, where each driver's result is their best time or, with enough starts, their average, as WRS
// does"). Each session is a CUSTOM event of its own (src/customevents.js: its sign-up, start list and standings); the
// sessions of one event share custom_events.group_id (the first session's id), their stages, car and rules, and how a
// driver's starts count:
//
//   best     the best start
//   average  the average of all their starts
//   best2    as the World Rally Series (src/wrs.js): one or two starts, the best; three or more, the average of all
//
// A start's total is the World Rally Series' (wrs.startTotal): each stage finished its time with its penalties, a stage
// cancelled by the stewards nothing, any other stage (retired, not driven, a DSQ's) the event's time for a stage not
// finished (dnf_ms, 30 min unless set). A registered driver who never started has no start; a start still under way
// isn't counted until it is over.

import { startTotal } from './wrs.js';

const MIN = 60000, DAY = 24 * 3600000;

export const GROUP = { maxSessions: 6, modes: ['best', 'average', 'best2'], modeDefault: 'best2', bestOf: 2,
  dnfMin: [5, 60], dnfDefault: 30 };

/** The form's sessions (b.sessions: the start times after the first, ms), how they count (b.count) and a stage not
 *  finished (b.dnfMin). -> {value: {more, mode, dnfMs}} or {error}. starts: the first session's start. */
export function checkGroup(b, starts) {
  const raw = Array.isArray(b && b.sessions) ? b.sessions : [];
  const more = [];
  for (const x of raw) {
    if (x == null || x === '') continue;
    const t = Math.round(+x);
    if (!Number.isFinite(t)) return { error: 'set when each session starts' };
    if (t <= starts) return { error: 'each session after the first starts after it' };
    if (!more.includes(t)) more.push(t);
  }
  more.sort((a, c) => a - c);
  if (more.length > GROUP.maxSessions - 1) return { error: `${GROUP.maxSessions} sessions at most` };
  const mode = GROUP.modes.includes(b && b.count) ? b.count : GROUP.modeDefault;
  const m = Math.round(+(b && b.dnfMin));
  const dnfMs = (Number.isFinite(m) ? Math.max(GROUP.dnfMin[0], Math.min(GROUP.dnfMin[1], m)) : GROUP.dnfDefault) * MIN;
  return { value: { more, mode, dnfMs } };
}

/** The sessions' starts apart (each one over before the next starts: a driver may be in all of them) and within the
 *  days a CUSTOM event may be set ahead. -> an error, or null. */
export function spacedError(starts, more, openMs, now, aheadDays) {
  let prev = starts;
  for (const t of more) {
    if (t < prev + openMs) return { error: `each session starts once the one before is over (${Math.round(openMs / MIN)} min)` }.error;
    if (t > now + aheadDays * DAY) return { error: `every session starts within ${aheadDays} days` }.error;
    prev = t;
  }
  return null;
}

/** A driver's result from their starts' totals, as the event counts them. -> ms, or null (no start). */
export function scoreOf(totals, mode) {
  if (!totals.length) return null;
  const best = Math.min(...totals), avg = Math.round(totals.reduce((a, x) => a + x, 0) / totals.length);
  if (mode === 'best') return best;
  if (mode === 'average') return avg;
  return totals.length <= GROUP.bestOf ? best : avg;
}

/** Whether a driver's result is their average (else their best start). */
export const isAverage = (n, mode) => mode === 'average' ? n > 1 : mode === 'best2' && n > GROUP.bestOf;

/** The event's results across its sessions. sessions = [{id, no, starts, eventId, rows: its standings rows (the
 *  website's, leaguesapi eventsRows) | null}], n: its stages. -> [{steamId, name, country, avatar, car, starts: [{id, no,
 *  totalMs, finished}], scoreMs, average, place}], best first; equal results share a place (the more starts finished
 *  first, then the name, in the list). */
export function combine(sessions, n, mode, dnfMs) {
  const by = new Map();
  for (const s of sessions) {
    for (const row of s.rows || []) {
      const t = startTotal(row, n, dnfMs || GROUP.dnfDefault * MIN);
      if (!t) continue;
      const d = by.get(row.steamId) || { steamId: row.steamId, name: row.name, country: row.country || null,
        avatar: row.avatar || null, car: row.car || null, starts: [] };
      d.starts.push({ id: s.id, no: s.no, eventId: s.eventId ?? null, totalMs: t.totalMs, finished: t.finished });
      by.set(row.steamId, d);
    }
  }
  const list = [...by.values()].map((d) => ({ ...d, scoreMs: scoreOf(d.starts.map((x) => x.totalMs), mode),
    average: isAverage(d.starts.length, mode), finishedStarts: d.starts.filter((x) => x.finished).length }));
  list.sort((a, b) => a.scoreMs - b.scoreMs || b.finishedStarts - a.finishedStarts || String(a.name).localeCompare(String(b.name)));
  let place = 0;
  list.forEach((d, i) => {
    if (i === 0 || d.scoreMs !== list[i - 1].scoreMs) place = i + 1;
    d.place = place;
  });
  return list;
}
