// CUSTOM events' session settings (src/customevents.js): their limits and the check of the form. Apart from
// customevents.js so the event sheets (src/eventsheet.js, a custom event from a spreadsheet) read the same limits
// without a circle of imports.

import { LIMITS, text } from './leagues.js';

const MIN = 60000, DAY = 24 * 3600000;

export const CUSTOM = {
  perOwner: 3,                         // events to come or under way at once, a maker's
  drivers: [2, 60], driversDefault: 20,
  gapS: [0, 300], gapDefault: 30,      // the interval between two drivers' starts (a turn opens this long after the one before)
  turnS: [10, 120], turnDefault: 20,   // a driver's turn: this long to start
  breakMin: [0, 30], breakDefault: 3,  // between stages
  firstMin: [1, 30], firstDefault: 3,  // car 1's turn this long after the start
  openMin: [60, 12 * 60],              // how long it runs (left at 0: worked out, autoOpen); 1:00 from 23 Dec 2026
                                       // (Discord #suggestions: hourly sessions at 21, 22 and 23 JST)
  leadMin: 10,                         // it starts this long from now at the soonest
  aheadDays: 60,                       // ...and within this many days
  stages: 12,
  logo: { maxBytes: 200_000, min: 64, max: 1024, minRatio: 0.5, maxRatio: 2.5 },
  recentMs: 7 * DAY,
};

export const clampInt = (v, [lo, hi], d) => {
  const n = Math.round(+v);
  return Number.isFinite(n) ? Math.max(lo, Math.min(hi, n)) : d;
};

/** How long a session runs when its maker leaves it to us: car 1's start, then for each stage every driver's turn (the
 *  interval or the turn, the longer) and its driving (about 1 min a km at a rally's pace, the slowest half as long again),
 *  the breaks, and a quarter of an hour. -> ms, within CUSTOM.openMin. */
export function autoOpen({ firstMs, gapMs, turnMs, breakMs, maxDrivers, lengthsM }) {
  const each = Math.max(gapMs, turnMs);
  let ms = firstMs;
  for (const m of lengthsM) ms += maxDrivers * each + (m / 1000) * MIN * 1.5 + breakMs;
  ms += 15 * MIN;
  return Math.max(CUSTOM.openMin[0] * MIN, Math.min(CUSTOM.openMin[1] * MIN, Math.ceil(ms / (5 * MIN)) * 5 * MIN));
}

/** A custom event's session settings from the form: -> {value} or {error}. now: when it is made. */
export function checkCustom(b, now) {
  if (!b || typeof b !== 'object') return { error: 'nothing sent' };
  const name = text(b.name, LIMITS.name);
  if (name.length < 3) return { error: 'give the event a name (3 to 60 characters)' };
  const about = String(b.about == null ? '' : b.about).replace(/\r\n?/g, '\n').replace(/[\u0000-\u0009\u000b-\u001f\u007f]/g, ' ')
    .replace(/[ \t]+/g, ' ').replace(/\n{3,}/g, '\n\n').trim().slice(0, LIMITS.about);
  const starts = Math.round(+b.starts);
  if (!Number.isFinite(starts)) return { error: 'set when it starts' };
  if (starts < now + CUSTOM.leadMin * MIN) return { error: `it starts ${CUSTOM.leadMin} minutes from now at the soonest` };
  if (starts > now + CUSTOM.aheadDays * DAY) return { error: `it starts within ${CUSTOM.aheadDays} days` };
  let signupFrom = b.signupFrom == null || b.signupFrom === '' ? now : Math.round(+b.signupFrom);
  if (!Number.isFinite(signupFrom)) return { error: 'set when registration opens' };
  signupFrom = Math.max(Math.min(signupFrom, starts - 5 * MIN), Math.min(now, starts - 5 * MIN));
  const maxDrivers = clampInt(b.maxDrivers, CUSTOM.drivers, CUSTOM.driversDefault);
  const gapMs = clampInt(b.gapS, CUSTOM.gapS, CUSTOM.gapDefault) * 1000;
  const turnMs = clampInt(b.turnS, CUSTOM.turnS, CUSTOM.turnDefault) * 1000;
  const breakMs = clampInt(b.breakMin, CUSTOM.breakMin, CUSTOM.breakDefault) * MIN;
  const firstMs = clampInt(b.firstMin, CUSTOM.firstMin, CUSTOM.firstDefault) * MIN;
  const open = Math.round(+b.openMin);
  const openMs = open > 0 ? clampInt(open, CUSTOM.openMin, CUSTOM.openMin[0]) * MIN : 0;   // (0: autoOpen, once the stages are known)
  return { value: { name, about, starts, signupFrom, maxDrivers, gapMs, turnMs, breakMs, firstMs, openMs,
    public: b.public === false || b.public === 0 ? 0 : 1, crew: b.crew === true || b.crew === 1 ? 1 : 0 } };
}
