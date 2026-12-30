// A submitted run, as the server stores it. The app (client/acr_daily/judge.py) applies the stage rules;
// the server does not re-check runs (its anti-cheat checks DNF'd and flagged real runs, so they were removed).

import { APP_FLAG, appTimeDnf } from './apptime.js';

export const PENALTY_MS = 60000;
// no car averages more over a stage (real runs top out near 120 km/h): a faster time is not a real one
export const MAX_AVG_KMH = 170;
/** What a stage may be called in the game for events to list it. (Brackets: the WRC Generations stages' names, "[MOD] Germany Full"; the
 *  drivers' mods name theirs as they like.) */
export const TRACK_RE = /^[\p{L}\p{N} '’.,:&+/()_\-[\]]{3,60}$/u;
/** Why these points are no road, or null. */
export function badRoad(pts) {
  if (!Array.isArray(pts) || pts.length < 10) return 'route too short';
  if (pts.length > 60000) return 'route: too many points';
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i];
    if (!Array.isArray(p) || p.length < 2 || !Number.isFinite(p[0]) || !Number.isFinite(p[1])) return 'bad points';
    if (i && Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) > 40) return 'the route has a jump (reset?)';
  }
  return null;
}

/** A stage time (ms) on a stage this long (m) faster than any car could do it? */
export const impossiblyFast = (timeMs, lengthM) => lengthM > 0 && timeMs > 0 && (lengthM / 1000) / (timeMs / 3600000) > MAX_AVG_KMH;
const CHECKPOINT_EVERY_M = 100;

const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

export function routeInfo(points) {
  const cum = [0];
  for (let i = 1; i < points.length; i++) cum.push(cum[i - 1] + dist(points[i - 1], points[i]));
  const length = cum[cum.length - 1] || 0;
  const checkpoints = [];
  let next = CHECKPOINT_EVERY_M;
  for (let i = 0; i < cum.length; i++) {
    if (cum[i] >= next && length - cum[i] > CHECKPOINT_EVERY_M / 2) {
      checkpoints.push(points[i]);
      next = cum[i] + CHECKPOINT_EVERY_M;
    }
  }
  return { points, length, checkpoints };
}

// same as the app: a jump no car could drive
export function teleported(d, dtS, kmh) {
  return d > 15 + (kmh / 3.6) * Math.max(dtS, 0) * 1.5;
}

const num = (v) => typeof v === 'number' && Number.isFinite(v);

/**
 * sub: the app's result ({status, clockMs, resets, totalMs, trace, ...}); route: routeInfo(...).
 * official: the daily is a one-stage Rally Weekend (index.js officialDay), so a finished run carries the game's own
 * result, sub.official = {timeMs, penaltyMs}: the stage time and the game's penalty, read from the game's save. The
 * board time is then their sum; the clock stored is the game's time (so penalty = total - clock, as for other runs).
 * Returns {ok, status, reason, clockMs, resets, totalMs, flags}. ok=false means "refuse the upload".
 */
export function validateRun(sub, route, penaltyMs = PENALTY_MS, official = false) {
  const flags = [];
  const fail = (reason) => ({ ok: false, reason });
  if (!sub || typeof sub !== 'object') return fail('empty run');
  const status = sub.status;
  if (!['finished', 'dnf', 'invalid'].includes(status)) return fail('bad status');
  const resets = sub.resets | 0;
  const clockMs = sub.clockMs | 0;
  if (resets < 0 || resets > 99 || clockMs < 0 || clockMs > 4 * 3600 * 1000) return fail('bad numbers');
  if (status !== 'finished') {
    // DNFs and invalid runs only count as attempts
    return { ok: true, status, reason: String(sub.reason || '').slice(0, 200), clockMs, resets, totalMs: null, flags };
  }

  // No checks on finished runs: the app's own result counts as sent (clock + penalty per reset, or the game's result).
  // The trace is kept only for display (splits, maps, the run viewer), without the samples that can't be drawn.
  const trace = (Array.isArray(sub.trace) ? sub.trace : [])
    .filter((s) => Array.isArray(s) && s.length >= 4 && s.slice(0, 4).every(num));
  const tooFast = (ms) => impossiblyFast(ms, route && route.length);
  if (official && sub.appTime === true && !sub.official) {
    // the game lost its result: the app's stage clock, only for a run without respawns (src/apptime.js); with any, the
    // game's penalty can't be known: a DNF, as before app 0.1.4
    if (resets > 0) return { ok: true, status: 'dnf', reason: appTimeDnf(resets), clockMs, resets, totalMs: null, flags };
    if (clockMs <= 0 || tooFast(clockMs)) return fail('impossibly fast for the stage\'s length');
    flags.push(APP_FLAG);
    return { ok: true, status: 'finished', reason: '', clockMs, resets, totalMs: clockMs, flags, trace, appTime: true };
  }
  if (official) {
    const o = sub.official || {};
    const timeMs = Math.round(o.timeMs), gameMs = Math.round(o.penaltyMs);
    if (!num(o.timeMs) || !num(o.penaltyMs) || timeMs <= 0 || timeMs > 4 * 3600 * 1000 || gameMs < 0 || gameMs > 3600 * 1000) {
      return fail('no official result from the game');
    }
    if (tooFast(timeMs)) return fail('impossibly fast for the stage\'s length');
    return { ok: true, status: 'finished', reason: '', clockMs: timeMs, resets, totalMs: timeMs + gameMs, flags, trace };
  }
  if (clockMs <= 0 || tooFast(clockMs)) return fail('impossibly fast for the stage\'s length');
  return { ok: true, status: 'finished', reason: '', clockMs, resets, totalMs: clockMs + resets * penaltyMs, flags, trace };
}
