// The weekly time trial (TIME_TRIAL_FROM in wrangler.toml, the first week; empty = off): a hotlap mode. Every week,
// Monday 00:00 UTC to the next Monday, has two stages (TT1 and TT2), each from the dailies' pool with its own car,
// conditions and board. Each is a one-stage Rally Weekend in the game, set up by the app's DRIVE with the dailies' rules
// (src/weekend.js), and timed by the game: its stage time + penalty. Drive them as often as you like all week: each
// driver's best time is the one on the board.
//
// TT1 (TT.freeSlot) is free, as the free daily is: no entry fee and no prizes, every signed-in driver's runs count.
// Entry to TT2 (credits on for the week, src/credits.js): TT.fee, paid before the first run on it (DRIVE asks; the
// website's Enter button too). Runs from a driver who hasn't entered, or that started before the entry, are refused.
// Once the week is over (TT.settleAfter later, so the last runs are in), the pot (every entry fee) is paid out: the
// top half of the drivers with a time (rounded up) get their fee back plus a share of everyone else's fees, the shares
// rising by place in equal steps (the last place paid 1 share, the one above 2... P1 as many as there are places
// paid: ttPayouts). Entrants without a time get their fee back. No credits are made: the fees only move between the
// drivers. Credits off: both free, no prizes. (Fees paid on TT1 before it went free come back when its week settles.)
//
// Only finished runs are sent (the app keeps DNFs and restarts to itself). Each driver's best run keeps its trace
// (the app's live gap and ghosts against the leader); once the week is settled only the TT.keepTraces fastest do.
// A live map as the dailies': while on a stage the app sends where it is every liveSendS (tt_live), and the /tt page
// draws everyone on each stage (src/stagemap.js), the app's stage strip the others on mine. On a stage with an entry
// fee only entrants show. Not rated (src/rating.js: easy to farm with as many runs as one likes).
//
// API:  GET  /api/tt?week=&lite=1        the week's two stages (each with its fee; its route unless lite), the pots,
//                                        my entries
//       GET  /api/tt/board?week=&slot=   a stage's board: each driver's best run, with the prize it pays now
//       GET  /api/tt/runs/:id/trace      a driver's best run's trace (the app's ghost of the leader)
//       POST /api/tt/enter {slot}        enter this week's TT<slot> (the fee is taken; a free stage: nothing to pay)
//       POST /api/tt/runs                a finished run (the app's result with the game's official one)
//       GET  /api/tt/live?week=&slot=    who is on a stage right now (slot=all: both); POST: the app's position
// Page: /tt (src/timetrialpage.js). The cron: ttTick (the week's stages fixed as it starts, finished weeks settled).
//
// Private time trials (tt_private, migration 0041; made by the admin: setTtPrivate): stages of their own, each open
// from its own start to its own close (a week by default), on a page of their own that nothing links to and search
// engines are told to leave out (/tt/p/<code>: whoever has the link sees it), and in the app's TIME TRIAL tab only
// from their min_app version on (GET /api/tt adds them as `private`; older apps never see them, and their runs are
// refused). Free, no prizes, nothing settled. Their runs, boards and live maps are the weekly ones' (the same tables
// and calls), with the page's key ('p-<code>') for the week and a slot of their own: TT3, TT4... from TT3 on each
// page, after the numbers of any page open at the same time (migration 0047: a stage is its page + its number), so the
// app keeps the open ones by slot beside TT1 and TT2, and next week's community stages are TT3 and TT4 again (the
// user, 24 Nov 2026: "i dont want 6 time trials, i want 4 only"), as TT1 and TT2 are every week. They are where the drivers'
// mods are raced, stages and cars both, beside the events organizers make (24 Dec 2026, leagues.js "The pool"): the
// week's own TT1 and TT2 never have one.

import { anyCar, POOL_CARS as CARS, carByName } from './cars.js';   // (the held cars: never picked, cars.js)
import { describe, pickConditions, stageParts, TIMES, WEATHER } from './conditions.js';
import { menuName } from './stages.js';
import { itemOfStage } from './community.js';
import { communityAppFor, COMMUNITY_EVENTS_APP, olderApp } from './leagues.js';
import { modCar, modOfStage, MODS_APP, poolCar } from './modset.js';
import { keepRunFiles } from './modprints.js';
import { WEEKEND_RULES } from './weekend.js';
import { routeInfo, validateRun } from './validate.js';
import { timesAt } from './realism.js';
import { cached, dropCached, nearby } from './cache.js';
import { keptTrace, packTrace } from './traces.js';
import { LOOK_COLS, lookJoin, lookOfRow, unlooked } from './shop.js';
import { balanceOf, clash, CREDITS, creditsOn, giveManyWhenStmts, payOnce, takeWhenStmts } from './credits.js';
import { noticesStmt } from './social.js';
import { APP_FLAG } from './apptime.js';
import { boardComments, commentsAt } from './commentboard.js';
import { packAssists, unpackAssists } from './assists.js';
import { isRemixed } from './remixstages.js';
import { LIVE_COPY_S } from './glide.js';
import { askAll } from './dbmeter.js';

export const TT = {
  stages: 2,                    // TT1 and TT2
  fee: 200,                     // credits, the entry of a stage that has one (credits on)
  freeSlot: 1,                  // TT1 is free: no entry fee, no prizes (as SS1, the free daily)
  maxRuns: 1000,                // finished runs a driver sends a stage a week (a cap for the database, not a rule)
  lateMs: 30 * 60000,           // a run finished just before the close may arrive a bit after (its official result)
  settleAfterMs: 60 * 60000,    // the week settles an hour after it closes
  keepTraces: 3,                // a settled week's stage keeps the traces of its fastest drivers only
};
const DAY = 86400000, WEEK = 7 * DAY;
const MAX_BODY = 2_000_000;
const ENTRY_SLACK_MS = 2 * 60000;   // the PC's clock against the server's, for a start just after entering
const SAME_RUN_MS = 2 * 3600000;    // a run sent again without a start time it could use (index.js sameRun)
const SETTLE_WEEKS_BACK = 4;        // the weeks the cron looks at (a cron that was down)
const LIVE_STALE_MS = 30000;        // as the dailies' (index.js): a driver leaves the map 30 s after their last update,
const LIVE_KEEP_DONE_MS = 60000;    // a finish or a DNF stays on it for a minute

const dayStr = (ms) => new Date(ms).toISOString().slice(0, 10);
export const weekStart = (week) => Date.parse(week + 'T00:00:00Z');
/** The week (its Monday, YYYY-MM-DD) of a moment (ms). 1970-01-01 was a Thursday: day 4 was a Monday. */
export function weekOf(ms) {
  const d = Math.floor(ms / DAY);
  return dayStr((d - (((d - 4) % 7) + 7) % 7) * DAY);
}
/** A week's id: a Monday as YYYY-MM-DD. */
export const isWeek = (w) => /^\d{4}-\d{2}-\d{2}$/.test(String(w)) && Number.isFinite(weekStart(w)) && weekOf(weekStart(w)) === w;
export const shiftWeek = (week, n) => dayStr(weekStart(week) + n * WEEK);
/** The ISO week number of a week ({year, no}: 2026-11-09 is week 46 of 2026), for its name. */
export function isoWeek(week) {
  const th = new Date(weekStart(week) + 3 * DAY);   // the week's Thursday is in its ISO year
  return { year: th.getUTCFullYear(), no: Math.floor((th.getTime() - Date.UTC(th.getUTCFullYear(), 0, 1)) / WEEK) + 1 };
}
/** Private time trials: their slots start after the week's two, and a new one is open this many days by default. */
export const PRIVATE = { firstSlot: TT.stages + 1, days: 7, codeLength: 10 };
/** A private time trial page's key ('p-' + its code), which its runs, boards and live maps use for the week. */
export const isPrivateWeek = (w) => new RegExp(`^p-[a-z0-9]{${PRIVATE.codeLength}}$`).test(String(w));
/** Its page on the website. */
export const privatePage = (week) => '/tt/p/' + String(week).slice(2);
/** The first week with a time trial (the week TIME_TRIAL_FROM is in), or null when off. */
export function firstWeek(env) {
  const t = Date.parse(String((env && env.TIME_TRIAL_FROM) || '') + 'T00:00:00Z');
  return Number.isFinite(t) ? weekOf(t) : null;
}
/** That week has a time trial. */
export const ttOn = (env, week) => { const f = firstWeek(env); return !!f && week >= f; };
/** The entry fee of a week's stage: TT.fee with credits on, else free; TT.freeSlot is always free, and so is every
 *  private stage. */
export const feeOf = (env, week, slot) => (!isPrivateWeek(week) && creditsOn(env, week) && slot !== TT.freeSlot ? TT.fee : 0);
/** "tt:2026-11-09/2" (a stage's id, the app's challengeId) -> {week, slot}; a private one's, "tt:p-<code>/3" ->
 *  {week, slot, private: true}; else null. */
export function parseTtId(id) {
  const m = String(id || '').match(/^tt:(\d{4}-\d{2}-\d{2}|p-[a-z0-9]+)\/(\d{1,4})$/);
  if (!m) return null;
  const slot = +m[2];
  if (isPrivateWeek(m[1])) return slot >= PRIVATE.firstSlot ? { week: m[1], slot, private: true } : null;
  return isWeek(m[1]) && slot >= 1 && slot <= TT.stages ? { week: m[1], slot } : null;
}

/** A private stage (its tt_private row with its tt_schedule one: slot, page, title, starts_at, ends_at, min_app, listed,
 *  track, car, weather, time), or null. */
export async function privateStage(env, week, slot) {
  return env.DB.prepare(`SELECT p.slot, p.page, p.title, p.starts_at, p.ends_at, p.min_app, p.listed, s.track, s.car, s.weather,
      s.time FROM tt_private p JOIN tt_schedule s ON s.week = p.page AND s.slot = p.slot WHERE p.page = ? AND p.slot = ?`)
    .bind(week, slot).first();
}

/** A private page's stages, by slot ([] when there is no such page). */
export async function privateStages(env, week) {
  return (await env.DB.prepare(`SELECT p.slot, p.page, p.title, p.starts_at, p.ends_at, p.min_app, p.listed, s.track, s.car,
      s.weather, s.time FROM tt_private p JOIN tt_schedule s ON s.week = p.page AND s.slot = p.slot WHERE p.page = ?
    ORDER BY p.slot`).bind(week).all()).results;
}

/** Is this private page public (listed: the main time trial page points to it, search engines may show it)? */
export async function privateListed(env, week) {
  const r = await env.DB.prepare('SELECT MAX(listed) AS listed FROM tt_private WHERE page = ?').bind(week).first();
  return !!(r && r.listed);
}

/** The listed private pages open now, for the main time trial page (its question, and its rows read): [{page, title, startsAt, endsAt,
 *  minApp, stages: [{slot, rally, name}]}]. */
const listedStmt = (env, now) => env.DB.prepare(`SELECT p.slot, p.page, p.title, p.starts_at, p.ends_at, p.min_app, s.track,
      r.stage_id FROM tt_private p JOIN tt_schedule s ON s.week = p.page AND s.slot = p.slot LEFT JOIN routes r ON r.track = s.track
    WHERE p.listed = 1 AND p.starts_at <= ? AND p.ends_at > ? ORDER BY p.slot`).bind(now, now);
function listedOut(rows) {
  const pages = new Map();
  for (const r of rows) {
    if (!pages.has(r.page)) {
      pages.set(r.page, { page: privatePage(r.page), title: r.title || null, startsAt: r.starts_at, endsAt: r.ends_at,
        minApp: r.min_app || null, stages: [] });
    }
    const parts = stageParts(r.track);
    pages.get(r.page).stages.push({ slot: r.slot, rally: parts.rally,
      name: (r.stage_id && menuName(r.stage_id)) || parts.stageName });
  }
  return [...pages.values()];
}

/** The community (listed) time trials either side of one running from startsAt to endsAt, as the official weeks go
 *  one to the next (the user, 26 Nov 2026: "community tt should have the same format as the normal tt"): {commPrev:
 *  the page of the last one closed by its start, commNext: the first one opened since its close, not later than now
 *  (a coming one's stages stay unseen), commNextOpen: that one is open now}. */
async function listedAround(env, startsAt, endsAt, now) {
  const [p, n] = await env.DB.batch([
    env.DB.prepare('SELECT page FROM tt_private WHERE listed = 1 AND ends_at <= ? ORDER BY ends_at DESC LIMIT 1').bind(startsAt),
    env.DB.prepare(`SELECT page, MAX(ends_at) AS ends_at FROM tt_private WHERE listed = 1 AND starts_at >= ? AND starts_at <= ?
      GROUP BY page ORDER BY MIN(starts_at) LIMIT 1`).bind(endsAt, now),
  ]);
  const prev = p.results[0], next = n.results[0];
  return { commPrev: prev ? privatePage(prev.page) : null, commNext: next ? privatePage(next.page) : null,
    commNextOpen: !!(next && next.ends_at > now) };
}

/** The private stages open now (or closed less than TT.lateMs ago: the app's last runs still come in), each with its road (ROAD): an app of some
 *  version sees the ones without a min_app, or with one it is not older than (privateSeen). */
const privateOpenStmt = (env, now, lite) => env.DB.prepare(`SELECT p.slot, p.page, p.title, p.starts_at, p.ends_at, p.min_app, s.track, s.car,
      s.weather, s.time, ${ROAD(lite)} FROM tt_private p JOIN tt_schedule s ON s.week = p.page AND s.slot = p.slot LEFT JOIN routes r ON r.track = s.track
    WHERE p.starts_at <= ? AND p.ends_at > ? ORDER BY p.slot`).bind(now, now - TT.lateMs);
/** A stage's road with its row (routes r, joined): what stageOut takes, or null. */
const ROAD = (lite) => `r.track AS road, ${lite ? '' : 'r.points, '}r.length, r.stage_id`, roadOf = (p) => (p.road ? p : null);

/** Does an app of this version see a private stage with this min_app? From min_app on; a test build's min_app (four
 *  parts, 0.1.5.42: the testers' stages, as community stages only they have) never for a release (0.1.6: the user,
 *  20 Nov 2026, the public release has London alone). */
export function privateSeen(version, minApp, deps) {
  if (!minApp) return true;
  if (!version || deps.olderThan(version, minApp)) return false;
  return String(minApp).split('.').length < 4 || String(version).split('.').length >= 4;
}

/** A stage's prizes. field: the steamIds of the drivers with a time, fastest first; fees: Map steamId -> the fee they
 *  paid (every entrant). The top half of the field (rounded up) get their fee back plus a share of the other fees, in
 *  equal steps by place: with k places paid, P1 k shares, P2 k - 1 ... the last 1 (the rounding to P1). An entrant
 *  without a time gets the fee back; one with a time outside the top half loses it.
 *  -> Map steamId -> credits paid back (0: lost), every entrant. */
export function ttPayouts(field, fees) {
  const out = new Map([...fees.keys()].map((s) => [s, 0]));
  const timed = field.filter((s) => fees.has(s));
  const inField = new Set(timed);
  for (const [s, fee] of fees) if (!inField.has(s)) out.set(s, fee);   // no time: the fee back
  if (!timed.length) return out;
  const k = Math.ceil(timed.length / 2), paid = timed.slice(0, k);
  const rest = timed.slice(k).reduce((a, s) => a + fees.get(s), 0);     // the fees of those outside the top half
  const units = (k * (k + 1)) / 2;
  let given = 0;
  paid.forEach((s, i) => {
    const share = Math.floor((rest * (k - i)) / units);
    out.set(s, fees.get(s) + share);
    given += share;
  });
  out.set(paid[0], out.get(paid[0]) + rest - given);
  return out;
}

// ------------------------------------------------------------------ the week's stages

/** The week's two stages, picked from the dailies' pool (index.js dailyPool: {byTrack: track -> its fixed cars,
 *  tracks: in rotation order}): the rotation moves two stages on each week, preferring stages none of that week's
 *  dailies is on (dailies: [{track, car}]) and, for TT2, another rally than TT1's; never the same stage twice, nor a
 *  car a daily of that week drives on the same stage (the app would take one run for both). fixed: the week's rows
 *  already stored (kept). hash: index.js hashStr. -> [{slot, track, car, weather, time}] */
export function pickWeek({ byTrack, tracks }, week, dailies, fixed, hash) {
  const n = tracks.length, w = Math.floor(weekStart(week) / WEEK), picks = [];
  const dailyTracks = new Set(dailies.map((d) => d.track));
  const dailyPairs = new Set(dailies.map((d) => d.track + '|' + d.car));
  for (let slot = 1; slot <= TT.stages; slot++) {
    const done = fixed.find((r) => r.slot === slot);
    if (done) { picks.push(done); continue; }
    const others = fixed.concat(picks);
    const taken = new Set(others.map((p) => p.track));
    const rallies = new Set(others.map((p) => stageParts(p.track).rally));
    const order = Array.from({ length: n }, (_, k) => tracks[(w * TT.stages + slot - 1 + k) % n]);
    const prefs = [(t) => !taken.has(t) && !dailyTracks.has(t) && !rallies.has(stageParts(t).rally),
      (t) => !taken.has(t) && !dailyTracks.has(t), (t) => !taken.has(t)];
    let track = null;
    for (const ok of prefs) if (!track) track = order.find(ok) || null;
    if (!track) break;                                   // fewer stages in the pool than time trial stages
    const fixedCars = byTrack.get(track) || [];
    let car;
    if (fixedCars.length) car = fixedCars[hash(week + '|tt|' + slot) % fixedCars.length];
    else {
      // from a hashed start: a car neither TT stage nor a daily on this stage has, else one no daily has here
      const cars = new Set(others.map((p) => p.car)), k0 = hash(week + '|tt|' + slot + '|' + track) % CARS.length;
      const round = Array.from({ length: CARS.length }, (_, i) => CARS[(k0 + i) % CARS.length].name);
      const free = (c) => !dailyPairs.has(track + '|' + c);
      car = round.find((c) => free(c) && !cars.has(c)) || round.find(free) || round[0];
    }
    const cond = pickConditions(track, hash(week + '|ttw|' + slot), hash(week + '|ttt|' + slot));
    picks.push({ slot, track, car, weather: cond.weather, time: cond.time });
  }
  return picks;
}

/** (admin) A week's time trial stage fixed ahead, before the week's picks: {week (its Monday), slot, track (the game's
 *  telemetry name: its route there, or the time trial can't time it), car (a name, or '*' for one drawn from the week),
 *  weather?, time? (the stage's own odds when left out)} or {week, slot, remove: true}. The week's other slot is
 *  picked as usual when the week starts (pickWeek keeps the fixed one). A week that has started can't change: its
 *  boards are under way. -> {ok, week, slot, track, car, weather, time} or {error}. */
export async function setTtSlot(env, body, hash, now = Date.now()) {
  const week = String(body.week || ''), slot = +body.slot;
  if (!isWeek(week)) return { error: 'week: a Monday, YYYY-MM-DD' };
  if (!Number.isInteger(slot) || slot < 1 || slot > TT.stages) return { error: `slot: 1 to ${TT.stages}` };
  if (weekStart(week) <= now) return { error: 'that week has started: its stages stay' };
  if (body.remove) {
    await env.DB.prepare('DELETE FROM tt_schedule WHERE week = ? AND slot = ?').bind(week, slot).run();
    return { ok: true, week, slot, removed: true };
  }
  if (!body.track) return { error: 'need track (the game\'s telemetry name, e.g. "Wales Afon Bidno")' };
  if (isRemixed(body)) return { error: 'remixed stages are no longer available: pick another stage' };
  let name = body.car;
  if (!name || name === '*') {               // drawn: never the car a daily of the week has on this stage (pickWeek's rule:
    // the app would take one run for both)
    const { results } = await env.DB.prepare('SELECT car FROM schedule WHERE date BETWEEN ? AND ? AND track = ?')
      .bind(week, dayStr(weekStart(week) + 6 * DAY), String(body.track)).all();
    const taken = new Set(results.map((r) => r.car));
    const h = hash(week + '|tt|' + slot + '|' + body.track);
    name = (CARS.map((_c, i) => CARS[(h + i) % CARS.length]).find((c) => !taken.has(c.name)) || CARS[h % CARS.length]).name;
  }
  if (modCar(name)) return { error: "status: a driver's mod: for a community time trial (tt-private), never the week's own" };
  const car = carByName(name);
  if (!car) return { error: 'unknown car (see /api/cars)' };
  if (body.weather && !WEATHER[body.weather]) return { error: 'weather: ' + Object.keys(WEATHER).join(', ') };
  if (body.time && !TIMES.some((t) => t.id === body.time)) return { error: 'time: ' + TIMES.map((t) => t.id).join(', ') };
  const route = await env.DB.prepare('SELECT stage_id FROM routes WHERE track = ?').bind(String(body.track)).first();
  if (route && modOfStage(route.stage_id)) return { error: "status: a driver's mod: for a community time trial (tt-private), never the week's own" };
  const auto = pickConditions(body.track, hash(week + '|ttw|' + slot), hash(week + '|ttt|' + slot));
  const row = { week, slot, track: String(body.track), car: car.name, weather: body.weather || auto.weather, time: body.time || auto.time };
  await env.DB.prepare(`INSERT INTO tt_schedule (week, slot, track, car, weather, time) VALUES (?, ?, ?, ?, ?, ?)
    ON CONFLICT (week, slot) DO UPDATE SET track = excluded.track, car = excluded.car, weather = excluded.weather, time = excluded.time`)
    .bind(row.week, row.slot, row.track, row.car, row.weather, row.time).run();
  // (a COMMUNITY track only a newer app sets up, 14 Dec 2026: said, as every app gets the week's stages)
  const need = route ? communityAppFor([row.track], [{ track: row.track, stage_id: route.stage_id }]) : null;
  const late = need && olderApp(env.MIN_APP_VERSION || '0.0.0', need) ? { warning: `only ACR Daily ${need} or newer can drive it` } : {};
  return { ok: true, ...row, ...(route ? { stageId: route.stage_id || null, ...late } : { warning: 'no route for that track yet' }) };
}

/** A private page's first app: the one given (none: every app), or the newer one its stages on a COMMUNITY track need
 *  (leagues.js eventAppOf: the overtake.gg ones, 14 Dec 2026, from the app whose stage list gives them a Rally Weekend;
 *  an older one would DRIVE into a Rally Weekend it can't make), or a car that is a driver's mod. The old community
 *  tracks' 0.2.8: as given. */
async function stagesMinApp(env, tracks, given, cars = []) {
  const { results } = await env.DB.prepare('SELECT track, stage_id FROM routes WHERE track IN (SELECT value FROM json_each(?))')
    .bind(JSON.stringify(tracks)).all();
  const track = communityAppFor(tracks, results), need = cars.some(modCar) && (!track || olderApp(track, MODS_APP)) ? MODS_APP : track;
  return need && olderApp(COMMUNITY_EVENTS_APP, need) && (!given || olderApp(given, need)) ? need : given || null;
}

/** (admin) A private time trial page. New: {stages: [{track (the game's telemetry name: its route there), car (a
 *  name), weather?, time? (the stage's own odds when left out)}, ...], title?, startsAt? (ms; now), days? (PRIVATE.days),
 *  minApp? (the first app version that sees it: older ones never do)}: its code drawn, each stage the next free slot.
 *  Changed: {page: its code or key, title?, minApp? ('' for every app), endsAt? (ms)}. hash: index.js hashStr (the
 *  weather and time when left out). -> {ok, week, page (its path), title, startsAt, endsAt, minApp, stages: [{slot,
 *  track, car, weather, time, stageId?, warning?}]} or {error}. */
export async function setTtPrivate(env, body, hash, now = Date.now()) {
  const vers = (v) => v === '' || /^\d+(\.\d+){1,3}$/.test(String(v));
  if (body.minApp != null && !vers(body.minApp)) return { error: 'minApp: a version (0.1.5.42), or empty for every app' };
  const title = body.title == null ? null : String(body.title).trim().slice(0, 80) || null;
  if (body.page) {                                       // a page there is: its title, its apps, its close
    const week = isPrivateWeek(body.page) ? body.page : 'p-' + String(body.page);
    const rows = await privateStages(env, week);
    if (!rows.length) return { error: 'no such private time trial' };
    const ends = body.endsAt == null ? null : Number(body.endsAt);
    if (ends != null && !(Number.isFinite(ends) && ends > rows[0].starts_at)) return { error: 'endsAt: a moment (ms) after it opens' };
    const listed = body.listed == null ? null : (body.listed ? 1 : 0);
    const minApp = body.minApp != null ? await stagesMinApp(env, rows.map((r) => r.track), body.minApp, rows.map((r) => r.car)) : null;
    await env.DB.prepare(`UPDATE tt_private SET title = COALESCE(?, title), min_app = CASE WHEN ? THEN ? ELSE min_app END,
        ends_at = COALESCE(?, ends_at), listed = COALESCE(?, listed) WHERE page = ?`)
      .bind(title, body.minApp != null ? 1 : 0, minApp, ends, listed, week).run();
    await dropCached(env, rows.map((r) => boardKey(week, r.slot)));
    return privateOut(env, week);
  }
  const stages = Array.isArray(body.stages) ? body.stages : [];
  if (stages.some(isRemixed)) return { error: 'remixed stages are no longer available: pick another stage' };
  if (!stages.length || stages.length > 4) return { error: 'stages: 1 to 4, each {track, car, weather?, time?}' };
  const starts = body.startsAt == null ? now : Number(body.startsAt);
  const days = body.days == null ? PRIVATE.days : Number(body.days);
  if (!Number.isFinite(starts) || !(days > 0 && days <= 60)) return { error: 'startsAt: ms; days: more than 0, up to 60' };
  const rows = [];
  for (const s of stages) {
    if (!s || !s.track) return { error: 'each stage needs its track (the game\'s telemetry name)' };
    const car = poolCar(s.car) || carByName(s.car);       // (or a driver's mod, from the pool)
    if (!car) return { error: modCar(s.car) ? `status: ${s.car}: that mod is not in the pool now` : `unknown car ${JSON.stringify(s.car)} (see /api/cars)` };
    if (s.weather && !WEATHER[s.weather]) return { error: 'weather: ' + Object.keys(WEATHER).join(', ') };
    if (s.time && !TIMES.some((t) => t.id === s.time)) return { error: 'time: ' + TIMES.map((t) => t.id).join(', ') };
    rows.push({ track: String(s.track), car: car.name, weather: s.weather, time: s.time });
  }
  const { results: ids } = await env.DB.prepare('SELECT track, stage_id FROM routes WHERE track IN (SELECT value FROM json_each(?))')
    .bind(JSON.stringify(rows.map((r) => r.track))).all();
  const gone = ids.find((r) => modOfStage(r.stage_id) && !modOfStage(r.stage_id, true));
  if (gone) return { error: `status: ${gone.track}: that mod is not in the pool now` };
  const guessed = ids.find((r) => (modOfStage(r.stage_id) || {}).guessed);
  if (guessed) return { error: `status: ${guessed.track}: nobody has driven it yet, so its name in the game isn't sure. One clean run on it first` };
  const minApp = await stagesMinApp(env, rows.map((r) => r.track), body.minApp, rows.map((r) => r.car));
  const bytes = crypto.getRandomValues(new Uint8Array(PRIVATE.codeLength));
  const week = 'p-' + Array.from(bytes, (b) => '0123456789abcdefghijklmnopqrstuvwxyz'[b % 36]).join('');
  // (numbered from TT3, after any page open at the same time: two open at once never share a number)
  const top = await env.DB.prepare('SELECT MAX(slot) AS n FROM tt_private WHERE starts_at < ? AND ends_at > ?')
    .bind(starts + days * DAY, starts).first();
  let slot = Math.max(PRIVATE.firstSlot - 1, (top && top.n) || 0);
  const stmts = [];
  for (const r of rows) {
    r.slot = ++slot;
    const auto = pickConditions(r.track, hash(week + '|ttw|' + r.slot), hash(week + '|ttt|' + r.slot));
    r.weather = r.weather || auto.weather;
    r.time = r.time || auto.time;
    stmts.push(env.DB.prepare(`INSERT INTO tt_private (slot, page, title, starts_at, ends_at, min_app, listed, created)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)`).bind(r.slot, week, title, starts, starts + days * DAY, minApp,
      body.listed ? 1 : 0, now),
    env.DB.prepare('INSERT INTO tt_schedule (week, slot, track, car, weather, time) VALUES (?, ?, ?, ?, ?, ?)')
      .bind(week, r.slot, r.track, r.car, r.weather, r.time));
  }
  await env.DB.batch(stmts);
  return privateOut(env, week);
}

/** (admin) What a private page is now, with each stage's route said (a stage with none can't be timed yet). */
async function privateOut(env, week) {
  const rows = await privateStages(env, week);
  const { results: routes } = await env.DB.prepare('SELECT track, stage_id FROM routes WHERE track IN (SELECT value FROM json_each(?))')
    .bind(JSON.stringify(rows.map((r) => r.track))).all();
  const byTrack = new Map(routes.map((r) => [r.track, r]));
  const f = rows[0];
  return { ok: true, week, page: privatePage(week), title: f.title, startsAt: f.starts_at, endsAt: f.ends_at, minApp: f.min_app,
    listed: !!f.listed, stages: rows.map((r) => ({ slot: r.slot, track: r.track, car: r.car, weather: r.weather, time: r.time,
      ...(byTrack.has(r.track) ? { stageId: byTrack.get(r.track).stage_id || null } : { warning: 'no route for that track yet' }) })) };
}

/** The week's stages as stored ([{slot, track, car, weather, time}]); this week's are picked and stored the first
 *  time they are asked for (the cron does it as the week starts). Past weeks keep what they had; a week ahead is
 *  never picked. deps: {pool, hash} (index.js). */
export async function ttPicks(env, week, deps, now = Date.now()) {
  const read = async () => (await env.DB.prepare('SELECT slot, track, car, weather, time FROM tt_schedule WHERE week = ? ORDER BY slot')
    .bind(week).all()).results;
  const rows = await read();
  if (rows.length >= TT.stages || week !== weekOf(now) || !ttOn(env, week)) return rows;
  const { results: dailies } = await env.DB.prepare('SELECT track, car FROM schedule WHERE date BETWEEN ? AND ?')
    .bind(week, dayStr(weekStart(week) + 6 * DAY)).all();
  const picks = pickWeek(await deps.pool(), week, dailies, rows, deps.hash).filter((p) => !rows.some((r) => r.slot === p.slot));
  if (!picks.length) return rows;
  await env.DB.prepare(`INSERT OR IGNORE INTO tt_schedule (week, slot, track, car, weather, time)
    SELECT ?, json_extract(value, '$.slot'), json_extract(value, '$.track'), json_extract(value, '$.car'),
      json_extract(value, '$.weather'), json_extract(value, '$.time') FROM json_each(?)`).bind(week, JSON.stringify(picks)).run();
  return read();
}

/** A stage as the app and the website take it: what a daily's challenge has (index.js challengeFor), for the time
 *  trial. route: its routes row ({points?, length, stage_id}). */
export function stageOut(env, week, p, route, deps) {
  const car = anyCar(p.car), parts = stageParts(p.track), priv = isPrivateWeek(week);
  const start = priv ? p.starts_at : weekStart(week), end = priv ? p.ends_at : start + WEEK;
  // a community stage (src/community.js): the item the app must have installed to drive it, and where it is
  const item = route ? itemOfStage(route.stage_id) : null;
  return {
    id: `tt:${week}/${p.slot}`, kind: 'tt', week, slot: p.slot,
    track: p.track, ...parts,
    ...(item ? { rally: item.location || item.country || parts.rally, surface: item.surface || parts.surface,
      requires: item.id } : {}),
    ...(priv ? { private: true, page: privatePage(week), title: p.title || null } : {}),
    menuName: (route && menuName(route.stage_id)) || parts.stageName,
    stageId: route ? route.stage_id || null : null,
    car: p.car, carId: car ? car.id : null, carClass: car ? car.cls : null,
    carAliases: car ? [car.telemetry, ...(car.aliases || [])].filter(Boolean) : [],
    // (a car that is a driver's mod: what the app asks for before DRIVE, as an event's: client communityui.community_missing)
    ...(car && car.requires ? { modCar: { id: car.id, name: car.name, telemetry: car.telemetry, requires: car.requires } } : {}),
    ...describe(p.weather, p.time),
    mode: 'weekend', weekend: WEEKEND_RULES, penaltyMs: 0,
    splits: deps.splits, timing: deps.timing,
    startsAt: start, endsAt: end,
    lengthM: route ? Math.round(route.length) : null,
    fee: feeOf(env, week, p.slot),
    ...(env.CREDITS_FROM ? { reward: CREDITS.ttFinish } : {}),   // a finish's credits (once a week a stage)
    ...(route && route.points ? { route: JSON.parse(route.points) } : {}),
  };
}

/** One stage of a week (with its route), or null. */
export async function ttStage(env, week, slot, deps, now = Date.now()) {
  const p = isPrivateWeek(week) ? await privateStage(env, week, slot) : (await ttPicks(env, week, deps, now)).find((r) => r.slot === slot);
  if (!p) return null;
  const route = await env.DB.prepare('SELECT points, length, stage_id FROM routes WHERE track = ?').bind(p.track).first();
  return stageOut(env, week, p, route, deps);
}

// ------------------------------------------------------------------ the boards

export const boardKey = (week, slot) => `ttboard:${week}/${slot}`;

/** A stage's board, built: each driver's best finished run (ties: who set it first), banned drivers left out, with
 *  how many runs they finished and, on a stage with an entry fee (prizes), the credits their place pays: now (as the
 *  pot stands) or, once the week is settled, what it paid (a free stage: prize null). -> {week, slot, entries: [{rank,
 *  runId, steamId, name, avatar, country, totalMs, clockMs, gapMs, resets, splits, runs, created, prize, look?, comment?}],
 *  stats: {drivers, runs, entrants, pot, paidPlaces}, fee, credits, prizes, settled} */
export async function buildBoard(env, week, slot) {
  const [best, ents, done] = await env.DB.batch([
    env.DB.prepare(`SELECT b.id AS runId, b.steam_id AS steamId, p.name, p.avatar, p.country, b.total_ms AS totalMs,
        b.clock_ms AS clockMs, b.resets, b.created, b.splits, b.runs, b.reason, a.assists, ${LOOK_COLS}
      FROM (SELECT id, steam_id, total_ms, clock_ms, resets, created, splits, reason,
                   ROW_NUMBER() OVER (PARTITION BY steam_id ORDER BY total_ms, created, id) AS n,
                   COUNT(*) OVER (PARTITION BY steam_id) AS runs
              FROM tt_runs WHERE week = ? AND slot = ? AND status = 'finished') b
      JOIN players p ON p.steam_id = b.steam_id JOIN tt_runs a ON a.id = b.id ${lookJoin('b.steam_id')}
      WHERE b.n = 1 AND p.banned = 0 ORDER BY b.total_ms, b.created, b.id`).bind(week, slot),
    env.DB.prepare('SELECT steam_id, fee, paid FROM tt_entries WHERE week = ? AND slot = ? ORDER BY created').bind(week, slot),
    env.DB.prepare('SELECT settled FROM tt_weeks WHERE week = ? AND slot = ?').bind(week, slot),
  ]);
  const comments = await boardComments(env, `tt:${week}/${slot}`);   // the drivers' comments, with their best (src/comments.js)
  const settled = done.results[0] ? done.results[0].settled : null;
  const fees = new Map(ents.results.map((e) => [e.steam_id, e.fee]));
  const fee = feeOf(env, week, slot), prizes = fee > 0;
  const pay = !prizes ? null : settled ? new Map(ents.results.map((e) => [e.steam_id, e.paid || 0]))
    : ttPayouts(best.results.map((r) => r.steamId), fees);
  const lead = best.results.length ? best.results[0].totalMs : null;
  const entries = best.results.map((r, i) => {
    const look = lookOfRow(r), { splits, reason, assists, ...e } = unlooked(r);
    return { ...e, rank: i + 1, gapMs: r.totalMs - lead, splits: splits ? JSON.parse(splits) : null,
      assists: unpackAssists(assists),   // (the best run's ABS / TC / cockpit: src/assists.js)
      prize: pay ? pay.get(r.steamId) || 0 : null, ...(look ? { look } : {}),
      ...(comments.has(r.steamId) ? { comment: comments.get(r.steamId) } : {}) };
  });
  return {
    week, slot, entries, fee, credits: !isPrivateWeek(week) && creditsOn(env, week), prizes, settled,
    commentsAt: commentsAt(`tt:${week}/${slot}`),
    stats: { drivers: entries.length, runs: entries.reduce((a, e) => a + e.runs, 0), entrants: fees.size,
      pot: [...fees.values()].reduce((a, x) => a + x, 0), paidPlaces: Math.ceil(entries.length / 2) },
  };
}

/** A stage's board from its kept copy (src/cache.js): a new run or entry drops it; kept 5 minutes until the week is
 *  settled (a private stage: a day after it closes), a month after. */
export async function ttBoard(env, week, slot, now = Date.now()) {
  const priv = isPrivateWeek(week) ? await privateStage(env, week, slot) : null;
  const open = now < (priv ? priv.ends_at : weekStart(week) + WEEK + TT.settleAfterMs) + DAY;
  return cached(env, boardKey(week, slot), open ? 5 * 60000 : 30 * DAY, () => buildBoard(env, week, slot));
}

// ------------------------------------------------------------------ settling a week (cron)

/** A finished week's stage settled, once (tt_weeks, in the same batch as the payouts): the prizes and the refunds
 *  paid, each driver told in the inbox, the traces trimmed to the fastest few. A free stage pays no prizes: a fee paid
 *  on it (before it went free) comes back. -> {week, slot, drivers, paid} or null (settled already). */
export async function settleStage(env, week, slot, now) {
  if (await env.DB.prepare('SELECT 1 AS x FROM tt_weeks WHERE week = ? AND slot = ?').bind(week, slot).first()) return null;
  const b = await buildBoard(env, week, slot);
  const { results: ents } = await env.DB.prepare('SELECT steam_id, fee FROM tt_entries WHERE week = ? AND slot = ? ORDER BY created')
    .bind(week, slot).all();
  const st = await env.DB.prepare(`SELECT t.track, r.stage_id FROM tt_schedule t LEFT JOIN routes r ON r.track = t.track
    WHERE t.week = ? AND t.slot = ?`).bind(week, slot).first();
  const stage = st ? menuName(st.stage_id) || stageParts(st.track).stageName : '';
  const fees = new Map(ents.map((e) => [e.steam_id, e.fee]));
  const free = !b.prizes;                                // every fee back, no prizes
  const pay = free ? new Map(fees) : ttPayouts(b.entries.map((e) => e.steamId), fees);
  const ref = `tt:${week}`, label = `Time trial TT${slot}${stage ? ` (${stage})` : ''}, week ${isoWeek(week).no}`;
  const placed = new Map(b.entries.map((e) => [e.steamId, e]));
  const prizes = [], refunds = [], notes = [];
  for (const [to, amount] of pay) if (amount) (placed.has(to) && !free ? prizes : refunds).push({ to, amount });
  const time = (ms) => `${Math.floor(ms / 60000)}:${String(Math.floor(ms / 1000) % 60).padStart(2, '0')}.${String(ms % 1000).padStart(3, '0')}`;
  const back = (n) => `TT${slot} is free now: your entry fee of ${n} credits is back.`;
  for (const e of b.entries) {
    const won = pay.get(e.steamId);
    notes.push({ to: e.steamId, body: `${label} is over: you placed P${e.rank} of ${b.entries.length} (${time(e.totalMs)}, ` +
      `${e.runs} run${e.runs === 1 ? '' : 's'})` + (!fees.has(e.steamId) ? '.' : free ? `. ${back(won)}`
        : won ? `. Prize: ${won} credits.` : '. Outside the top half: no prize this time.') });
  }
  for (const r of refunds) {
    if (!placed.has(r.to)) notes.push({ to: r.to, body: `${label} is over. ` + (free ? back(r.amount) : `You set no time: your entry fee of ${r.amount} credits is back.`) });
  }
  const top = b.entries.slice(0, TT.keepTraces).map((e) => e.runId);
  const stmts = [
    env.DB.prepare('INSERT INTO tt_weeks (week, slot, settled) VALUES (?, ?, ?)').bind(week, slot, now),
    ...(prizes.length ? giveManyWhenStmts(env, prizes, 'tt-prize', `tt:${week}/${slot}`, null, now, '1', []) : []),
    ...(refunds.length ? giveManyWhenStmts(env, refunds, 'tt-refund', `tt:${week}/${slot}`, free ? 'the stage went free' : 'no time set', now, '1', []) : []),
    env.DB.prepare(`UPDATE tt_entries SET settled = ?1, paid = COALESCE((SELECT json_extract(j.value, '$.n') FROM json_each(?2) j
        WHERE json_extract(j.value, '$.to') = tt_entries.steam_id), 0) WHERE week = ?3 AND slot = ?4`)
      .bind(now, JSON.stringify([...pay].map(([to, n]) => ({ to, n }))), week, slot),
    env.DB.prepare(`UPDATE tt_runs SET trace = NULL WHERE week = ? AND slot = ? AND trace IS NOT NULL
        AND id NOT IN (SELECT value FROM json_each(?))`).bind(week, slot, JSON.stringify(top)),
    ...(notes.length ? [noticesStmt(env, 'tt', notes, ref, now)] : []),
  ];
  try {
    await env.DB.batch(stmts);
  } catch (e) {
    if (clash(e)) return null;                           // settled meanwhile
    throw e;
  }
  await dropCached(env, [boardKey(week, slot)]);
  return { week, slot, drivers: b.entries.length, paid: Object.fromEntries([...pay].filter(([, n]) => n)) };
}

/** The cron (every 5 minutes): this week's stages fixed (stored) as it starts; the weeks before settled once they are
 *  over (TT.settleAfterMs after the close). deps: {pool, hash}. -> {settled: [...]} */
export async function ttTick(env, now, deps) {
  if (!firstWeek(env)) return { settled: [] };
  const cur = weekOf(now);
  if (ttOn(env, cur)) await ttPicks(env, cur, deps, now);
  const weeks = [];
  for (let k = SETTLE_WEEKS_BACK; k >= 1; k--) {
    const w = shiftWeek(cur, -k);
    if (ttOn(env, w) && now >= weekStart(w) + WEEK + TT.settleAfterMs) weeks.push(w);
  }
  if (!weeks.length) return { settled: [] };
  const { results } = await env.DB.prepare('SELECT week, slot FROM tt_weeks WHERE week >= ?').bind(weeks[0]).all();
  const done = new Set(results.map((r) => `${r.week}/${r.slot}`));
  const settled = [];
  for (const w of weeks) {
    for (let slot = 1; slot <= TT.stages; slot++) {
      if (done.has(`${w}/${slot}`)) continue;
      const r = await settleStage(env, w, slot, now);
      if (r) settled.push(r);
    }
  }
  return { settled };
}

// ------------------------------------------------------------------ entering, runs

/** Enter this week's TT<slot>: the fee taken, in the same batch as the entry row (only when the driver has the
 *  credits). A free stage (TT.freeSlot, or credits off) needs no entry: {entered, free}. */
async function enter(env, me, b, now, deps) {
  const { json, err } = deps;
  const week = weekOf(now), slot = +b.slot;
  if (isPrivateWeek(b.week)) return json({ entered: true, free: true, fee: 0, week: b.week, slot });   // (free)
  if (b.week && b.week !== week) return err('only this week\'s time trial takes entries', 409);
  if (![1, 2].includes(slot)) return err('slot: 1 or 2');
  if (!ttOn(env, week)) return err('no time trial this week', 409);
  if (!(await ttPicks(env, week, deps, now)).some((p) => p.slot === slot)) return err('no stage TT' + slot + ' this week', 409);
  const fee = feeOf(env, week, slot);
  if (!fee) return json({ entered: true, free: true, fee: 0, week, slot });
  const pot = async () => env.DB.prepare('SELECT COUNT(*) AS entrants, COALESCE(SUM(fee), 0) AS pot FROM tt_entries WHERE week = ? AND slot = ?')
    .bind(week, slot).first();
  const had = await env.DB.prepare('SELECT created FROM tt_entries WHERE week = ? AND slot = ? AND steam_id = ?').bind(week, slot, me.steam_id).first();
  if (had) return json({ entered: true, already: true, fee, week, slot, ...(await pot()), balance: (await balanceOf(env, me.steam_id)).balance });
  await env.DB.batch([
    env.DB.prepare(`INSERT OR IGNORE INTO tt_entries (week, slot, steam_id, fee, created) SELECT ?1, ?2, ?3, ?4, ?5
      WHERE (SELECT balance FROM credits WHERE steam_id = ?3) >= ?4`).bind(week, slot, me.steam_id, fee, now),
    ...takeWhenStmts(env, me.steam_id, fee, 'tt-fee', `tt:${week}/${slot}`, null, now,
      'EXISTS (SELECT 1 FROM tt_entries WHERE week = ? AND slot = ? AND steam_id = ? AND created = ?)', [week, slot, me.steam_id, now]),
  ]);
  const mine = await env.DB.prepare('SELECT created FROM tt_entries WHERE week = ? AND slot = ? AND steam_id = ?').bind(week, slot, me.steam_id).first();
  const balance = (await balanceOf(env, me.steam_id)).balance;
  if (!mine) return err(`the entry fee is ${fee} credits: you have ${balance}`, 402);
  await dropCached(env, [boardKey(week, slot)]);
  return json({ entered: true, ...(mine.created !== now ? { already: true } : {}), fee, week, slot, ...(await pot()), balance });
}

/** A finished run on a time trial stage: on the board if it is the driver's best. Refused ("invalid": the app drops
 *  it from its queue) when it isn't the stage or car, wasn't finished, has no official result, came from a driver
 *  who hasn't entered a stage with a fee or started before the entry, or started after the close. */
async function submit(req, env, me, now, deps) {
  const { json, err } = deps;
  if (+(req.headers.get('Content-Length') || 0) > MAX_BODY) return err('run too big', 413);
  let sub;
  try { sub = await req.json(); } catch { return err('bad json'); }
  const id = parseTtId(sub && sub.challengeId);
  if (!id) return err('invalid run: not a time trial stage');
  const { week, slot } = id, cur = weekOf(now);
  let opens, closes;
  if (id.private) {                                    // its own dates, and only from its app version on
    const p = await privateStage(env, week, slot);
    if (!p) return err('invalid run: no such time trial stage', 409);
    if (now >= p.ends_at + TT.lateMs) return err('too late: that time trial is over', 409);
    const old = deps.tooOld(req, sub);
    if (old) return old;
    const v = deps.appVersion(req, sub);
    if (!privateSeen(v, p.min_app, deps)) {
      return err(`invalid run: TT${slot} takes runs from ACR Daily ${p.min_app} or newer. Update the app (UPDATE button)`, 426);
    }
    [opens, closes] = [p.starts_at, p.ends_at];
  } else {
    if (week !== cur && !(week === weekOf(now - TT.lateMs) && now - weekStart(cur) < TT.lateMs)) {
      return err('too late: that time trial is over', 409);
    }
    const old = deps.tooOld(req, sub);
    if (old) return old;
    if (!ttOn(env, week)) return err('invalid run: no time trial that week', 409);
    [opens, closes] = [weekStart(week), weekStart(week) + WEEK];
  }
  const started = deps.startedMs(sub.startedAt, now);
  if (started >= closes) return err('invalid run: it started after the time trial closed', 409);
  if (started < opens - ENTRY_SLACK_MS) return err('invalid run: it started before the time trial opened', 409);
  const ch = await ttStage(env, week, slot, deps, now);
  if (!ch || !ch.route) return err('no time trial stage', 409);
  if (sub.track !== ch.track || sub.car !== ch.car) return err('invalid: not the time trial\'s stage/car', 422);
  if (ch.fee) {
    const e = await env.DB.prepare('SELECT created FROM tt_entries WHERE week = ? AND slot = ? AND steam_id = ?').bind(week, slot, me.steam_id).first();
    if (!e) return err(`invalid run: TT${slot} takes runs from drivers who entered (${ch.fee} credits). Enter first: DRIVE in ACR Daily asks`, 402);
    if (started < e.created - ENTRY_SLACK_MS) return err('invalid run: it started before your entry (the runs after it count)', 409);
  }
  if (sub.status !== 'finished') return err('invalid: only finished runs go on the time trial board', 422);
  const mine = await env.DB.prepare(`SELECT COUNT(*) AS n, MIN(total_ms) AS best FROM tt_runs
    WHERE week = ? AND slot = ? AND steam_id = ? AND status = 'finished'`).bind(week, slot, me.steam_id).first();
  const v = validateRun(sub, routeInfo(ch.route), 0, true);
  // (a run sent again, its first answer an error or lost, is stored once: as the dailies', index.js sameRun. started === now: no start it could use)
  const stage = [week, slot, me.steam_id];
  const unsure = started === now, said = deps.startedMs(sub.startedAt, now, Infinity);   // (said: for one sent again the day after)
  const same = `week = ? AND slot = ? AND steam_id = ? AND total_ms = ? AND ${unsure ? '(started_at = ? OR (clock_ms = ? AND created > ?))' : 'started_at = ?'}`;
  const sameArgs = [...stage, v.totalMs, said === now ? null : said, ...(unsure ? [v.clockMs, now - SAME_RUN_MS] : [])];
  // (top: the driver's run on the board; was: their best without this one. +: by the driver's index, not the whole board's)
  const before = () => env.DB.prepare(`SELECT r.id,
      (SELECT id FROM tt_runs WHERE week = ? AND slot = ? AND steam_id = ? AND +status = 'finished' ORDER BY total_ms, created, id LIMIT 1) AS top,
      (SELECT MIN(total_ms) FROM tt_runs WHERE week = ? AND slot = ? AND steam_id = ? AND +status = 'finished' AND id != r.id) AS was
    FROM tt_runs r WHERE ${same} ORDER BY created, id LIMIT 1`).bind(...stage, ...stage, ...sameArgs).first();
  if (mine.n >= TT.maxRuns && !(v.ok && v.status === 'finished' && await before())) return err('too many runs on this stage this week', 429);
  if (!v.ok) return err('invalid: ' + v.reason, 422);
  if (v.status !== 'finished') return err('invalid: ' + v.reason, 422);   // a lost result with respawns (src/apptime.js)
  let best = mine.best == null || v.totalMs < mine.best, was = mine.best;
  // the app's time for a result the game lost (src/apptime.js): taken as it is, marked
  const note = v.appTime ? APP_FLAG : null;
  const splits = v.trace.length ? timesAt(v.trace, { points: ch.route }, deps.splits, 0) : null;
  const trace = best && v.trace.length ? await packTrace(JSON.stringify(v.trace)) : null;
  const res = await env.DB.prepare(`INSERT INTO tt_runs (week, slot, steam_id, track, car, status, reason, clock_ms, resets,
      total_ms, splits, app_version, started_at, created, trace, assists)
      SELECT ?, ?, ?, ?, ?, 'finished', ?, ?, ?, ?, ?, ?, ?, ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM tt_runs WHERE ${same})`)
    .bind(week, slot, me.steam_id, ch.track, ch.car, note, v.clockMs, v.resets, v.totalMs,
      splits ? JSON.stringify(splits) : null, String(sub.appVersion || '').slice(0, 20), started, now, trace,
      packAssists(sub.assists), ...sameArgs).run();
  const had = res.meta.changes ? null : await before();
  const rid = res.meta.changes ? res.meta.last_row_id : had.id;
  if (had) { best = had.top === rid; was = had.was; }
  await keepRunFiles(env, { kind: 'tt', id: rid, steamId: me.steam_id }, sub.modFiles, now);      // (a mod's stage or car: which files they were)
  // only the best run keeps its trace (the leader's is the app's ghost)
  if (best) {
    await env.DB.prepare('UPDATE tt_runs SET trace = NULL WHERE week = ? AND slot = ? AND steam_id = ? AND id != ? AND trace IS NOT NULL')
      .bind(week, slot, me.steam_id, rid).run();
  }
  await dropCached(env, [boardKey(week, slot)]);
  // a participation prize: the stage finished this week (once per driver and stage), any time trial, community ones too
  const credits = await payOnce(env, me.steam_id, CREDITS.ttFinish, 'tt-finish', `tt:${week}/${slot}`, now);
  // (the run is in: its place on the board is the one thing the answer can do without)
  const board = await ttBoard(env, week, slot, now).catch((e) => { console.error('rank of time trial run', rid, e); return null; });
  const me2 = board ? board.entries.find((e) => e.steamId === me.steam_id) : { totalMs: best ? v.totalMs : was, rank: null, prize: null };
  return json({ ok: true, id: rid, status: 'finished', counted: true, totalMs: v.totalMs, best, credits,
    improvedMs: best && was != null ? was - v.totalMs : null, bestMs: me2 ? me2.totalMs : null,
    rank: me2 ? me2.rank : null, drivers: board ? board.entries.length : null, prize: me2 ? me2.prize : null, runs: mine.n + (had ? 0 : 1),
    ...(v.appTime ? { appTime: { counted: best } } : {}) });
}

// ------------------------------------------------------------------ live positions

/** Who is on a week's stage right now (slot null: both, each driver with their slot), as /api/live has the dailies'
 *  (index.js getLive): {week, slot, now, drivers: [{steamId, slot, name, country, avatar, x, z, progress, totalMs,
 *  state, updated, look?}]}. */
export async function ttLive(env, week, slot = null, now = Date.now()) {
  const bySlot = slot == null ? [] : [slot];
  const { results } = await env.DB.prepare(
    `SELECT l.steam_id AS steamId, l.slot, p.name, p.country, p.avatar, l.x, l.z, l.progress, l.total_ms AS totalMs, l.state,
            l.updated, ${LOOK_COLS}
       FROM tt_live l JOIN players p ON p.steam_id = l.steam_id ${lookJoin('l.steam_id')}
      WHERE l.week = ?${bySlot.length ? ' AND l.slot = ?' : ''} AND p.banned = 0
        AND ((l.state = 'live' AND l.updated > ?) OR (l.state != 'live' AND l.updated > ?))
      ORDER BY l.progress DESC`).bind(week, ...bySlot, now - LIVE_STALE_MS, now - LIVE_KEEP_DONE_MS).all();
  return { week, slot, now, drivers: results.map((r) => { const look = lookOfRow(r), d = unlooked(r); return look ? { ...d, look } : d; }) };
}

/** ttLive for whoever asks: one answer for LIVE_COPY_S, as the dailies' (index.js liveNow). A private stage's few drivers: asked each time. */
const ttLiveNow = async (env, week, slot, now) => (isPrivateWeek(week) ? ttLive(env, week, slot, now)
  : { ...await nearby(`ttlive:${week}/${slot ?? 'all'}`, LIVE_COPY_S, () => ttLive(env, week, slot, now)), now });

const TT_LIVE_SET = `ON CONFLICT (steam_id, week, slot) DO UPDATE SET x = excluded.x, z = excluded.z, progress = excluded.progress,
  total_ms = excluded.total_ms, state = excluded.state, updated = excluded.updated`;
/** What the app sends of its car on the stage, as tt_live keeps it: [x, z, progress, total_ms, state]. */
function carAt(b) {
  const n = (v) => (typeof v === 'number' && Number.isFinite(v) ? v : 0);
  return [n(b.x), n(b.z), Math.max(0, Math.min(1, n(b.progress))), Math.round(n(b.totalMs)), ['live', 'finished', 'dnf'].includes(b.state) ? b.state : 'live'];
}

/** A position on this week's stage in one question to the database instead of 3: the row goes in only if postLive has nothing to refuse. Called before
 *  the driver is looked up (index.js). token: the app's, as `sessions` keeps it, or null. -> the answer, or null: not taken here, and postLive
 *  does as ever (its refusals, a private stage). */
export async function ttPosition(req, env, token, now, deps) {
  const b = token && await req.clone().json().catch(() => null), id = parseTtId(b && b.challengeId);
  if (!id || id.private || id.week !== weekOf(now) || !ttOn(env, id.week) || deps.tooOld(req, b)) return null;
  const r = await env.DB.prepare(`INSERT INTO tt_live (steam_id, week, slot, x, z, progress, total_ms, state, updated)
      SELECT p.steam_id, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9 FROM sessions s JOIN players p ON p.steam_id = s.steam_id
      WHERE s.token_hash = ?1 AND p.banned = 0
        AND (?10 = 0 OR EXISTS (SELECT 1 FROM tt_entries e WHERE e.week = ?2 AND e.slot = ?3 AND e.steam_id = p.steam_id)) ${TT_LIVE_SET}`)
    .bind(token, id.week, id.slot, ...carAt(b), now, feeOf(env, id.week, id.slot)).run();
  if (!r.meta.changes) return null;
  return deps.json(b.others ? { ok: true, drivers: (await ttLiveNow(env, id.week, id.slot, now)).drivers } : { ok: true });
}

/** The app's position on this week's stage (every liveSendS while on it, and at its start, finish or DNF): body
 *  {challengeId, x, z, progress, totalMs, state, others}. On a stage with an entry fee, only an entrant's (a 402
 *  "invalid run" otherwise). others: the answer brings who else is on the stage (the app's stage strip). */
async function postLive(req, env, me, now, deps) {
  const { json, err } = deps;
  const b = await req.json().catch(() => null);
  const id = parseTtId(b && b.challengeId);
  if (!id || (!id.private && id.week !== weekOf(now))) return err('bad time trial stage');
  const old = deps.tooOld(req, b);
  if (old) return old;
  if (id.private) {                                    // (open now: on its map)
    const p = await privateStage(env, id.week, id.slot);
    if (!p || now < p.starts_at - ENTRY_SLACK_MS || now >= p.ends_at + TT.lateMs) return err('that time trial is not open', 409);
  } else if (!ttOn(env, id.week)) return err('no time trial this week', 409);
  if (feeOf(env, id.week, id.slot) && !await env.DB.prepare('SELECT 1 AS x FROM tt_entries WHERE week = ? AND slot = ? AND steam_id = ?')
    .bind(id.week, id.slot, me.steam_id).first()) {
    return err(`invalid run: enter TT${id.slot} first (DRIVE in ACR Daily)`, 402);
  }
  await env.DB.prepare(`INSERT INTO tt_live (steam_id, week, slot, x, z, progress, total_ms, state, updated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ${TT_LIVE_SET}`)
    .bind(me.steam_id, id.week, id.slot, ...carAt(b), now).run();
  return json(b.others ? { ok: true, drivers: (await ttLiveNow(env, id.week, id.slot, now)).drivers } : { ok: true });
}

// ------------------------------------------------------------------ the API

/** Private stages ([privateStage rows]) as the app and their page take them: stageOut's, with their routes (unless
 *  lite) and, signed in, my best and runs (free: nothing to enter). */
async function privateStagesOut(env, rows, me, lite, deps) {
  if (!rows.length) return [];
  const [routes, mine] = await env.DB.batch([
    env.DB.prepare(`SELECT track, ${lite ? '' : 'points, '}length, stage_id FROM routes WHERE track IN (SELECT value FROM json_each(?))`)
      .bind(JSON.stringify(rows.map((r) => r.track))),
    env.DB.prepare(`SELECT week, slot, MIN(total_ms) AS best, COUNT(*) AS runs FROM tt_runs WHERE steam_id = ? AND status = 'finished'
        AND week IN (SELECT value FROM json_each(?)) GROUP BY week, slot`)
      .bind(me ? me.steam_id : '', JSON.stringify([...new Set(rows.map((r) => r.page))])),
  ]);
  const byTrack = new Map(routes.results.map((r) => [r.track, r]));
  return stagesWithMine(env, rows, (p) => byTrack.get(p.track) || null, mine.results, me, deps);
}
function stagesWithMine(env, rows, road, mine, me, deps) {
  const meOf = new Map(mine.map((m) => [`${m.week}/${m.slot}`, m]));
  return rows.map((p) => {
    const s = stageOut(env, p.page, p, road(p), deps), m = meOf.get(`${p.page}/${p.slot}`);
    return { ...s, entrants: 0, pot: 0, ...(me ? { me: { entered: true, bestMs: m ? m.best : null, runs: m ? m.runs : 0 } } : {}) };
  });
}

/** /api/tt...: a Response, or null when the path isn't one. deps (index.js): {json, err, pool, hash, timing, splits,
 *  tooOld(req, body), startedMs(v, now)}. */
export async function ttApi(req, env, path, url, me, sameOrigin, now, deps) {
  if (path !== '/api/tt' && !path.startsWith('/api/tt/')) return null;
  const { json, err } = deps;
  const post = req.method === 'POST';
  if (!firstWeek(env)) return path === '/api/tt' && !post ? json({ on: false }) : err('the time trial is off on this server', 404);
  const cur = weekOf(now);
  const qWeek = url.searchParams.get('week') || '';

  if (!post && isPrivateWeek(qWeek)) {                   // a private page's (whoever has its link)
    if (path === '/api/tt') {
      const rows = await privateStages(env, qWeek);
      if (!rows.length) return err('no such time trial', 404);
      const listed = rows.some((r) => r.listed);
      const startsAt = Math.min(...rows.map((r) => r.starts_at)), endsAt = Math.max(...rows.map((r) => r.ends_at));
      return json({ on: true, private: true, week: qWeek, page: privatePage(qWeek), title: rows[0].title || null,
        listed, minApp: rows[0].min_app || null, startsAt, endsAt,
        ...(listed ? await listedAround(env, startsAt, endsAt, now) : {}),   // (a community one: the ones before and after)
        credits: false, signedIn: !!me, stages: await privateStagesOut(env, rows, me, url.searchParams.get('lite') === '1', deps) });
    }
    if (path === '/api/tt/board') {
      const slot = +(url.searchParams.get('slot') || 0);
      if (!(await privateStage(env, qWeek, slot))) return err('no such time trial stage', 404);
      return json(await ttBoard(env, qWeek, slot, now));
    }
    if (path === '/api/tt/live') {
      const s = url.searchParams.get('slot') || 'all';
      if (s !== 'all' && !/^\d{1,4}$/.test(s)) return err('bad slot');
      return json(await ttLive(env, qWeek, s === 'all' ? null : +s, now));
    }
  }

  if (path === '/api/tt' && !post) {
    const week = url.searchParams.get('week') || cur;
    if (!isWeek(week)) return err('bad week: its Monday, YYYY-MM-DD');
    if (week > cur) return err('no peeking', 403);
    const nav = { first: firstWeek(env), current: cur, prev: ttOn(env, shiftWeek(week, -1)) ? shiftWeek(week, -1) : null,
      next: week < cur ? shiftWeek(week, 1) : null };
    if (!ttOn(env, week)) return json({ on: false, week, ...nav, startsAt: weekStart(nav.first) });
    const lite = url.searchParams.get('lite') === '1', version = deps.appVersion(req, null), here = week === cur, sid = me ? me.steam_id : '';
    // (one question for all of it: one after the other they were 7 calls a look, 1 Jan 2027)
    const look = () => askAll(env, {
      rows: env.DB.prepare(`SELECT s.slot, s.track, s.car, s.weather, s.time, ${ROAD(lite)} FROM tt_schedule s LEFT JOIN routes r ON r.track = s.track
        WHERE s.week = ? ORDER BY s.slot`).bind(week),
      pots: env.DB.prepare('SELECT slot, COUNT(*) AS entrants, COALESCE(SUM(fee), 0) AS pot FROM tt_entries WHERE week = ? GROUP BY slot').bind(week),
      mine: me && env.DB.prepare(`SELECT s.slot, (SELECT 1 FROM tt_entries e WHERE e.week = ?1 AND e.slot = s.slot AND e.steam_id = ?2) AS entered,
          (SELECT MIN(total_ms) FROM tt_runs r WHERE r.week = ?1 AND r.slot = s.slot AND r.steam_id = ?2 AND r.status = 'finished') AS best,
          (SELECT COUNT(*) FROM tt_runs r WHERE r.week = ?1 AND r.slot = s.slot AND r.steam_id = ?2 AND r.status = 'finished') AS runs
        FROM tt_schedule s WHERE s.week = ?1`).bind(week, sid),
      // the private stages open now, to an app from their version on (on the website their page is their own: the listed
      // ones open now are pointed to, `also`)
      priv: here && version && privateOpenStmt(env, now, lite),
      privMine: here && version && me && env.DB.prepare(`SELECT week, slot, MIN(total_ms) AS best, COUNT(*) AS runs FROM tt_runs WHERE steam_id = ? AND status = 'finished'
        AND week IN (SELECT page FROM tt_private WHERE starts_at <= ? AND ends_at > ?) GROUP BY week, slot`).bind(sid, now, now - TT.lateMs),
      also: here && listedStmt(env, now),
      ended: here && env.DB.prepare('SELECT page, ends_at FROM tt_private WHERE listed = 1 AND ends_at <= ? ORDER BY ends_at DESC').bind(now),
    });
    let got = await look();
    if (here && got.rows.length < TT.stages) { await ttPicks(env, week, deps, now); got = await look(); }   // (the week's first look: picked now)
    const potOf = new Map(got.pots.map((p) => [p.slot, p]));
    const meOf = new Map(got.mine.map((m) => [m.slot, m]));
    const stages = got.rows.map((p) => {
      const s = stageOut(env, week, p, roadOf(p), deps), pt = potOf.get(p.slot), m = meOf.get(p.slot);
      return { ...s, entrants: pt ? pt.entrants : 0, pot: pt ? pt.pot : 0,
        ...(me ? { me: { entered: !s.fee || !!(m && m.entered), bestMs: m ? m.best : null, runs: m ? m.runs : 0 } } : {}) };
    });
    const priv = stagesWithMine(env, got.priv.filter((r) => privateSeen(version, r.min_app, deps)), roadOf, got.privMine, me, deps);
    const also = listedOut(got.also);
    // (the COMMUNITY tab: the community one before the open ones, as the official week before; none open: the last one)
    const from = Math.min(now, ...also.map((a) => a.startsAt)), before = got.ended.find((p) => p.ends_at <= from);
    return json({ on: true, week, isoWeek: isoWeek(week), startsAt: weekStart(week), endsAt: weekStart(week) + WEEK, ...nav,
      credits: creditsOn(env, week), signedIn: !!me, stages, ...(priv.length ? { private: priv } : {}),
      ...(also.length ? { also } : {}), ...(before ? { commPrev: privatePage(before.page) } : {}) });
  }
  if (path === '/api/tt/board' && !post) {
    const week = url.searchParams.get('week') || cur, slot = +(url.searchParams.get('slot') || 1);
    if (!isWeek(week) || ![1, 2].includes(slot)) return err('bad week or slot');
    if (week > cur || !ttOn(env, week)) return json({ week, slot, entries: [], stats: { drivers: 0, runs: 0, entrants: 0, pot: 0, paidPlaces: 0 } });
    return json(await ttBoard(env, week, slot, now));
  }
  if (path === '/api/tt/live' && !post) {
    const week = url.searchParams.get('week') || cur, s = url.searchParams.get('slot') || 'all';
    if (!isWeek(week) || !['all', '1', '2'].includes(s)) return err('bad week or slot');
    return json(await ttLiveNow(env, week, s === 'all' ? null : +s, now));
  }
  const tm = path.match(/^\/api\/tt\/runs\/(\d+)\/trace$/);
  if (tm && !post) {
    const r = await env.DB.prepare("SELECT id, track, car, total_ms, resets, trace IS NOT NULL AS own FROM tt_runs WHERE id = ? AND status = 'finished'").bind(+tm[1]).first();
    // (only the row's own copy: an R2 object of the same number is a daily's run, src/traces.js)
    const trace = r && r.own ? await keptTrace(env, 'tt_runs', r) : null;
    return trace ? json({ id: r.id, track: r.track, car: r.car, totalMs: r.total_ms, trace }) : err('not found', 404);
  }
  if (!post) return err('not found', 404);
  if (!me) return err('sign in with Steam first', 401);
  if (me.banned) return err('this account is banned', 403);
  if (!sameOrigin) return err('refused: not from this site', 403);
  if (path === '/api/tt/enter') return enter(env, me, (await req.json().catch(() => ({}))) || {}, now, deps);
  if (path === '/api/tt/runs') return submit(req, env, me, now, deps);
  if (path === '/api/tt/live') return postLive(req, env, me, now, deps);
  return err('not found', 404);
}

/** An admin takes a run off the board (POST /api/admin/tt/runs/:id/reject): the driver's next best run counts. A week
 *  already settled keeps its payouts. -> true if there was such a run. */
export async function rejectTtRun(env, id, reason) {
  const r = await env.DB.prepare("UPDATE tt_runs SET status = 'rejected', reason = ?, trace = NULL WHERE id = ? RETURNING week, slot")
    .bind(String(reason || 'rejected by admin').slice(0, 200), id).first();
  if (r) await dropCached(env, [boardKey(r.week, r.slot)]);
  return !!r;
}
