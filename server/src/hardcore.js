// REMIX (HARDCORE_FROM in wrangler.toml, the first day; empty = off): the community's hardcore daily, a third one
// beside the two official dailies (the user, 2 Dec 2026: "every day a new stage is picked by remixer, random ... hardcore
// on enforced, assists are OFF, manual respawn is off. 50 credits for finish").
//
// Every day a stage nobody has driven: ACR Remixer (github.com/vale981/acr-remixer, GPL, run by the app as its own
// program: client acr_daily/remix.py) cuts one of the game's stages into pieces and joins them in a new order, on each
// driver's PC from their own game files (nothing of the game's is sent anywhere). The day is three numbers: the level it
// is cut from, a seed and a length (HC_LEVELS); with the same remixer version (`remixer`, kept with the day) every PC
// makes the very same stage, with the same name in the game (stageNames). Its car, weather and time from the date's
// hash, as the other dailies'.
//
// Rules (HC_RULES): Hardcore Mode (damage, wear, failures and penalties at Realistic, as the game locks them), no driving
// aids (the app's start-line check, as a league's 'assists off'), no manual respawn. One go a day: it is yours from
// the moment your app starts making the stage (POST /start: the stage's numbers are sent then, never before, so nobody
// can make it and practise it first), and a go that sends no result within HC.driveMs is a DNF. A stage that couldn't be
// made on the PC (the remixer failed) gives the go back (POST /release), a few times a day at most.
// A finish pays CREDITS.hcFinish (participation, as the time trial's). Not rated.
//
// The stage's name, car and conditions stay hidden ("?") until you have driven it, or the day is over; the board, the
// stage's map and the drivers on it live are everyone's from the start (the map once the first app has made the stage).
//
// API:  GET  /api/hardcore?date=        the day: on, rules, my go, the stage (only once it is revealed to me)
//       GET  /api/hardcore/board?date=  finished by time, then the DNFs
//       POST /api/hardcore/start        my go: the stage for my app (its numbers for the remixer, the car, the rules)
//       POST /api/hardcore/release      {reason}: the stage couldn't be made here: my go back
//       POST /api/hardcore/runs         my run ('hc:<date>'): finished (the game's result) or a DNF
//       GET  /api/hardcore/route?date=  the stage's map (sent by the first app that made it), everyone's
//       POST /api/hardcore/route        {date, route}: the stage's centre line, from an app with a go that day
//       GET  /api/hardcore/live         the drivers on it now; POST: my position (my go's)

import { POOL_CARS as CARS, carByName } from './cars.js';
import { SURFACE, describe, pickConditions } from './conditions.js';
import { validateRun } from './validate.js';
import { timesAt } from './realism.js';
import { cached, dropCached } from './cache.js';
import { CREDITS, payOnce } from './credits.js';

export const NAME = 'REMIX';
export const HC = {
  driveMs: 90 * 60000,          // a go with no result this long after its start: a DNF
  lateMs: 30 * 60000,           // a run finished just before midnight may arrive a bit after
  releases: 3,                  // goes given back a day (the stage couldn't be made on the PC)
  remixer: '0.4.3',             // ACR Remixer's version new days are made with (env.HC_REMIXER over it)
};
export const HC_RULES = { penalty: 'realistic', respawn: false, damage: true, damageIntensity: 'realistic', wear: 'realistic',
  failures: 'realistic', hardcore: true, assists: 'off', startAssist: true };
// (startAssist: the starting handbrake assist allowed, only ABS and TC off (the user, 4 Dec 2026); apps released
// before it read 'off' whole and still forbid it)
// The stages the remixer cuts up, every one checked in the game. min / max: the length asked for, m (the remixer uses
// each piece at most once, and makes the stage up to ~10 % longer than asked). Checked 2 Dec 2026: Elatia asked 6000
// (6.7 km) and Hafren South asked 4500 (4.8 km) load; Elatia asked 8600 (9.5 km) hung the game on its loading screen
// (as the remixer's notes say long stages may). Checked 3 Dec 2026, each asked 5000 with seed 20261203, built, loaded
// in the game (33-40 s) and toured: Munster 5.6 km, Saverne 5.2, Loutraki 5.5, Bollene 5.5, Vargasen 4.5,
// Fredriksberg 5.0, Hafren North 4.6, Elatia 5.4, Hafren South 5.6. Bollene's joins had steps of up to 1.5 m in the
// remixer's own drive check: in events (an organizer picks and previews it), not in the daily (daily: false).
// Monte Carlo Sisteron is not here: remixer 0.4.3 fails to build it ("mesh layout not understood").
export const HC_LEVELS = [
  { level: 'WalesS4HafrenSouth', rally: 'Wales', name: 'Hafren South', min: 3500, max: 5000 },
  { level: 'GreeceS3Elatia', rally: 'Greece', name: 'Elatia', min: 4500, max: 6000 },
  { level: 'WalesS3HafrenNorth', rally: 'Wales', name: 'Hafren North', min: 3500, max: 5000 },
  { level: 'GreeceS4Loutraki', rally: 'Greece', name: 'Loutraki', min: 3500, max: 5000 },
  { level: 'AlsaceS2Munster', rally: 'Alsace', name: 'Munster', min: 3500, max: 5000 },
  { level: 'AlsaceS4Saverne', rally: 'Alsace', name: 'Saverne', min: 3500, max: 5000 },
  { level: 'SwedenS1Vargasen', rally: 'Sweden', name: 'Vargasen', min: 3500, max: 5000 },
  { level: 'SwedenS3Fredriksberg', rally: 'Sweden', name: 'Fredriksberg', min: 3500, max: 5000 },
  { level: 'MonteCarloS1Bollene', rally: 'Monte Carlo', name: 'Bollene', min: 3500, max: 5000, daily: false },
];
const DAILY_LEVELS = HC_LEVELS.filter((l) => l.daily !== false);
const DAY = 86400000;

const dayOf = (ms) => new Date(ms).toISOString().slice(0, 10);
const dayStart = (date) => Date.parse(date + 'T00:00:00Z');
const isDate = (d) => /^\d{4}-\d{2}-\d{2}$/.test(String(d)) && dayOf(dayStart(d) || 0) === d;

/** REMIX's first day (HARDCORE_FROM), or null: off. */
export const firstDay = (env) => (env && isDate(env.HARDCORE_FROM) ? env.HARDCORE_FROM : null);
/** Testers (HARDCORE_TESTERS: Steam ids, commas; HARDCORE_TESTERS_FROM: their first day; the user, 2 Dec 2026: REMIX
 *  tried on the live site by a few before everyone): they see and drive REMIX from that day, the rest only from
 *  HARDCORE_FROM. */
const testersFrom = (env) => (env && isDate(env.HARDCORE_TESTERS_FROM) ? env.HARDCORE_TESTERS_FROM : null);
export const isTester = (env, sid) => !!sid && !!testersFrom(env)
  && String(env.HARDCORE_TESTERS || '').split(',').map((s) => s.trim()).includes(String(sid));
/** REMIX on that day: for everyone, or (with `sid`) for a tester. */
export const hardcoreOn = (env, date, sid = null) => (!!firstDay(env) && date >= firstDay(env))
  || (isTester(env, sid) && date >= testersFrom(env));
const REMIXER_RE = /^\d+\.\d+\.\d+(-[a-z0-9.]+)?$/;
export const remixerOf = (env) => (env && REMIXER_RE.test(String(env.HC_REMIXER || '')) ? env.HC_REMIXER : HC.remixer);
/** The remixer an app's go is made with (11 Dec 2026): the day's own (p.remixer), or from HC_REMIXER_NEXT_FROM on the
 *  next one (HC_REMIXER_NEXT: ACR DAILY's own build of ACR Remixer, remixer/ in the repository: its fixes for invisible
 *  walls, props without collision, gaps at the joins) for an app that can fetch it (it lists the versions it knows in
 *  X-ACR-Remixers). An older app keeps the day's: the same numbers, made as before. */
export function remixerFor(env, date, p, req) {
  // (HC_REMIXER_NEXT may name several, newest first: the newest one the app can fetch. 13 Dec 2026: acrd.12, whose
  // remixed stages take their splits in order (the 12 Dec day's clock ran on past its finish), for the apps that have
  // it, acrd.1 still for the others)
  // (an entry may carry its own first day, 'version@YYYY-MM-DD': a newer build starts with a new day, never in the
  // middle of one. 13 Dec 2026: acrd.14 from the 14 Dec day, acrd.12 kept for the 13th)
  const nexts = String((env && env.HC_REMIXER_NEXT) || '').split(',').map((x) => x.trim())
    .map((x) => { const [v, d] = x.split('@'); return { v, d: d && isDate(d) ? d : null, ok: REMIXER_RE.test(v) && (!d || isDate(d)) }; })
    .filter((x) => x.ok && (!x.d || date >= x.d));
  const from = env && isDate(env.HC_REMIXER_NEXT_FROM) ? env.HC_REMIXER_NEXT_FROM : null;
  if (!nexts.length || !from || date < from) return p.remixer;
  const known = String((req && req.headers && req.headers.get('X-ACR-Remixers')) || '').split(',').map((x) => x.trim());
  const hit = nexts.find((x) => known.includes(x.v));
  return hit ? hit.v : p.remixer;
}

/** 'hc:2026-12-02' -> {date}, else null. */
export function parseHcId(id) {
  const m = String(id || '').match(/^hc:(\d{4}-\d{2}-\d{2})$/);
  return m && isDate(m[1]) ? { date: m[1] } : null;
}

export const levelOf = (level) => HC_LEVELS.find((l) => l.level === level) || null;

/** The day's stage, as the remixer and the game name it (cli.py _own_name, _pretty): the level of its own
 *  ('SG418302L6000Elatia', the game's level and track row), its forward variant (the stage id in the save), and the
 *  start of its name in the game's telemetry (the location, then the remixer's menu name; the game keeps 32 characters
 *  of it, so the stage's length in km after it may be cut: only the start is checked). */
export function stageNames(p) {
  const lv = levelOf(p.level);
  const short = String(p.level).replace(/^[A-Z][a-z]+(?:[A-Z][a-z]+)?S\d+/, '');
  const level = `SG${p.seed}L${p.length | 0}${short}`;
  const prefix = `${lv ? lv.rally : ''} ${lv ? lv.name : short} · seed ${p.seed}`.slice(0, 32);
  return { level, stageId: level + 'FullForward', trackPrefix: prefix };
}

/** Is this the day's stage as the game's telemetry names it ('Wales Hafren South · seed 418302' ...)? */
export const isDayTrack = (p, track) => {
  const pre = stageNames(p).trackPrefix;
  const t = String(track || '');
  return t.length >= pre.length && t.startsWith(pre);
};

/** The day's level, varied (the user, 4 Dec 2026: "it's wales again. Check that for next 30 days it's variety"): the
 *  days run in blocks of one day per rally, each block in its own shuffled order, the first rally of a block never the
 *  last of the one before (so never one rally two days running); a rally's stages take turns block by block (with
 *  two each: every stage once in 8 days). From the date alone, as every pick. */
export function dailyLevel(date, hash) {
  const rallies = [...new Set(DAILY_LEVELS.map((l) => l.rally))];
  const n = rallies.length;
  const day = Math.floor(dayStart(date) / DAY), block = Math.floor(day / n);
  const order = (b) => {
    const o = rallies.slice();
    for (let i = n - 1; i > 0; i--) {
      const j = hash(`${b}|hc-order|${i}`) % (i + 1);
      [o[i], o[j]] = [o[j], o[i]];
    }
    return o;
  };
  const o = order(block);
  if (n > 2 && o[0] === order(block - 1)[n - 1]) [o[0], o[1]] = [o[1], o[0]];   // (only 0 and 1 move: a block's last stays)
  const rally = o[day - block * n];
  const of = DAILY_LEVELS.filter((l) => l.rally === rally);
  return of[(block + hash(rally + '|hc-turn')) % of.length];
}

/** The day's pick from the date's hash: a level, a 6-digit seed, a length in 100 m steps, a car, weather and time. */
export function pickHardcore(date, hash, remixer = HC.remixer) {
  const lv = dailyLevel(date, hash);
  const seed = 100000 + (hash(date + '|hc-seed') % 900000);
  const steps = Math.floor((lv.max - lv.min) / 100) + 1;
  const length = lv.min + (hash(date + '|hc-len') % steps) * 100;
  const car = CARS[hash(date + '|hc-car') % CARS.length].name;
  const cond = pickConditions(`${lv.rally} ${lv.name}`, hash(date + '|hc-w'), hash(date + '|hc-t'));
  return { level: lv.level, seed, length, car, weather: cond.weather, time: cond.time, remixer };
}

const DAY_COLS = 'date, level, seed, length, car, weather, time, remixer';

/** The day's stage as stored; today's (or an earlier day's) picked and stored the first time it is asked for. */
export async function dayPick(env, date, deps, now = Date.now(), sid = null) {
  const row = await env.DB.prepare(`SELECT ${DAY_COLS} FROM hc_days WHERE date = ?`).bind(date).first();
  if (row || date > dayOf(now) || !hardcoreOn(env, date, sid)) return row || null;
  const p = pickHardcore(date, deps.hash, remixerOf(env));
  await env.DB.prepare(`INSERT OR IGNORE INTO hc_days (${DAY_COLS}, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`)
    .bind(date, p.level, p.seed, p.length, p.car, p.weather, p.time, p.remixer, now).run();
  return env.DB.prepare(`SELECT ${DAY_COLS} FROM hc_days WHERE date = ?`).bind(date).first();
}

/** The day in short, once it is revealed: where, the car, the conditions (no seed: the stage itself is only for a go). */
export function revealOut(p) {
  if (!p) return null;
  const lv = levelOf(p.level) || {};
  return { rally: lv.rally || null, stageName: lv.name || p.level, source: p.level, lengthM: p.length, car: p.car,
    carClass: (carByName(p.car) || {}).cls || null, ...describe(p.weather, p.time), surface: SURFACE[lv.rally] || null };
}

/** The stage as the app takes it (a time trial stage's shape, src/timetrial.js stageOut), for my go: and what the remixer
 *  needs to make it (`remix`). No route: the app takes it from the stage it made (the remixer's layout). */
export function stageOut(date, p, deps) {
  const car = carByName(p.car), lv = levelOf(p.level) || {}, names = stageNames(p);
  return {
    id: `hc:${date}`, kind: 'hardcore', name: NAME, date, slot: 0,
    track: names.trackPrefix, trackPrefix: names.trackPrefix, rally: lv.rally || null, stageName: lv.name || p.level,
    surface: SURFACE[lv.rally] || 'Gravel', menuName: `${NAME} · ${lv.name || p.level}`, stageId: names.stageId,
    remix: { level: p.level, seed: p.seed, length: p.length, version: p.remixer, name: names.level, stageId: names.stageId },
    car: p.car, carId: car ? car.id : null, carClass: car ? car.cls : null,
    carAliases: car ? [car.telemetry, ...(car.aliases || [])].filter(Boolean) : [],
    ...describe(p.weather, p.time),
    mode: 'weekend', weekend: HC_RULES, penaltyMs: 0, hardcore: true, oneGo: true,
    splits: deps.splits, timing: deps.timing,
    startsAt: dayStart(date), endsAt: dayStart(date) + DAY, lengthM: p.length,
    reward: CREDITS.hcFinish,
  };
}

// ------------------------------------------------------------------ goes

const runOf = (env, date, sid) => env.DB.prepare('SELECT * FROM hc_runs WHERE date = ? AND steam_id = ?').bind(date, sid).first();

/** A go in the day's terms: {state, reason, totalMs, clockMs, started} or null. */
const goOut = (r) => (r ? { state: r.state, reason: r.reason || null, totalMs: r.total_ms ?? null, clockMs: r.clock_ms ?? null,
  started: r.started, releases: r.releases } : null);

/** Goes started long ago with no result: DNFs (the cron, and lazily on every look at the day). */
export async function tidy(env, now) {
  const r = await env.DB.prepare(`UPDATE hc_runs SET state = 'dnf', reason = 'no result', ended = ?
    WHERE state = 'started' AND started < ? RETURNING date`).bind(now, now - HC.driveMs).all();
  const days = [...new Set((r.results || []).map((x) => x.date))];
  if (days.length) await dropCached(env, days.map(boardKey));
  return days.length;
}

async function start(env, me, now, deps, req = null) {
  const { json, err } = deps;
  const date = dayOf(now);
  if (!hardcoreOn(env, date, me.steam_id)) return err(`no ${NAME} today`, 409);
  const p = await dayPick(env, date, deps, now, me.steam_id);
  if (!p) return err(`no ${NAME} stage today`, 409);
  const had = await runOf(env, date, me.steam_id);
  if (had && (had.state === 'finished' || had.state === 'dnf')) return err(`you have driven today's ${NAME} already`, 409);
  if (!had) {
    await env.DB.prepare(`INSERT OR IGNORE INTO hc_runs (date, steam_id, state, started, created) VALUES (?, ?, 'started', ?, ?)`)
      .bind(date, me.steam_id, now, now).run();
  } else if (had.state === 'released') {
    await env.DB.prepare(`UPDATE hc_runs SET state = 'started', reason = NULL, started = ? WHERE id = ? AND state = 'released'`)
      .bind(now, had.id).run();
  }
  // (state 'started' already: the same go, its stage again: an app restarted while making it or on the stage)
  const go = await runOf(env, date, me.steam_id);
  return json({ ok: true, go: goOut(go), ch: stageOut(date, { ...p, remixer: remixerFor(env, date, p, req) }, deps) });
}

async function release(env, me, b, now, deps) {
  const { json, err } = deps;
  const date = dayOf(now);
  const go = await runOf(env, date, me.steam_id);
  if (!go || go.state !== 'started') return err('no go of yours to give back', 409);
  if (go.releases >= HC.releases) return err('the stage failed too often today: that go stays', 409);
  await env.DB.prepare(`UPDATE hc_runs SET state = 'released', reason = ?, releases = releases + 1 WHERE id = ? AND state = 'started'`)
    .bind(String((b && b.reason) || 'the stage could not be made').slice(0, 200), go.id).run();
  return json({ ok: true, go: goOut(await runOf(env, date, me.steam_id)) });
}

// ------------------------------------------------------------------ the map, live (the user, 2 Dec 2026: "ON the website
// i expect at least a map with live view (of course no satelite)")
// The server can't make the stage, so the first app that makes it sends its centre line (every PC makes the same one);
// the drivers' positions go in the dailies' `live` table under LIVE_SLOT (never 1 or 2: index.js getLive's 'all' takes
// slots below 90 only), as CODRIVER's (90).
export const LIVE_SLOT = 91;
const LIVE_STALE_MS = 15000, LIVE_KEEP_DONE_MS = 60000;

/** A route as an app sends it: [[x, z]...] in m, 20 to 5000 points, a few metres to 100 m apart, its length near the
 *  day's (the remixer makes it within ~10 % of the length asked for). -> {points, length} or null. */
export function checkRoute(raw, wantM) {
  if (!Array.isArray(raw) || raw.length < 20 || raw.length > 5000) return null;
  const pts = [];
  let len = 0;
  for (const p of raw) {
    if (!Array.isArray(p) || p.length < 2) return null;
    const x = +p[0], z = +p[1];
    if (!Number.isFinite(x) || !Number.isFinite(z) || Math.abs(x) > 1e6 || Math.abs(z) > 1e6) return null;
    if (pts.length) {
      const q = pts[pts.length - 1], d = Math.hypot(x - q[0], z - q[1]);
      if (d > 100) return null;
      len += d;
    }
    pts.push([Math.round(x * 10) / 10, Math.round(z * 10) / 10]);
  }
  if (!(len >= wantM * 0.75 && len <= wantM * 1.4)) return null;
  return { points: pts, length: Math.round(len) };
}

/** POST /api/hardcore/route {date, route}: the stage's centre line, from an app that has a go that day (the first one
 *  stays: the same three numbers make the same stage on every PC). */
async function postRoute(env, me, b, now, deps) {
  const { json, err } = deps;
  const date = (b && b.date) || dayOf(now);
  if (!isDate(date) || date > dayOf(now)) return err('bad date');
  const go = await runOf(env, date, me.steam_id);
  if (!go) return err('no go of yours that day', 409);
  const p = await env.DB.prepare('SELECT length, route FROM hc_days WHERE date = ?').bind(date).first();
  if (!p) return err(`no ${NAME} stage`, 409);
  if (p.route) return json({ ok: true, already: true });
  const r = checkRoute(b && b.route, p.length);
  if (!r) return err('invalid route', 422);
  await env.DB.prepare('UPDATE hc_days SET route = ?, route_m = ?, route_by = ? WHERE date = ? AND route IS NULL')
    .bind(JSON.stringify(r.points), r.length, me.steam_id, date).run();
  return json({ ok: true });
}

/** POST /api/hardcore/live: my position on my go's stage (the app's ttui _tt_send_live), today's started go only. */
async function postLive(env, me, b, now, deps) {
  const { json, err } = deps;
  const id = parseHcId(b && b.challengeId);
  if (!id || id.date !== dayOf(now)) return err('bad challenge');
  const go = await runOf(env, id.date, me.steam_id);
  if (!go || !['started', 'finished', 'dnf'].includes(go.state)) return err('no go of yours today', 403);
  const n = (v) => (typeof v === 'number' && Number.isFinite(v) ? v : 0);
  const state = ['live', 'finished', 'dnf'].includes(b.state) ? b.state : 'live';
  await env.DB.prepare(
    `INSERT INTO live (steam_id, date, slot, x, z, progress, total_ms, resets, state, updated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
     ON CONFLICT (steam_id, date, slot) DO UPDATE SET x = excluded.x, z = excluded.z, progress = excluded.progress,
       total_ms = excluded.total_ms, resets = excluded.resets, state = excluded.state, updated = excluded.updated`)
    .bind(me.steam_id, id.date, LIVE_SLOT, n(b.x), n(b.z), Math.max(0, Math.min(1, n(b.progress))), Math.round(n(b.totalMs)),
      n(b.resets) | 0, state, now).run();
  return json({ ok: true });
}

/** The drivers on the day's stage now (GET /api/hardcore/live): everyone's to watch. */
async function liveOn(env, date, now) {
  const { results } = await env.DB.prepare(
    `SELECT l.steam_id AS steamId, p.name, p.country, p.avatar, l.x, l.z, l.progress, l.total_ms AS totalMs, l.resets, l.state,
            l.updated
       FROM live l JOIN players p ON p.steam_id = l.steam_id
      WHERE l.date = ? AND l.slot = ? AND p.banned = 0
        AND ((l.state = 'live' AND l.updated > ?) OR (l.state != 'live' AND l.updated > ?))
      ORDER BY l.progress DESC`).bind(date, LIVE_SLOT, now - LIVE_STALE_MS, now - LIVE_KEEP_DONE_MS).all();
  return results.map((r) => ({ ...r, slot: LIVE_SLOT }));
}

export const boardKey = (date) => `hcboard:${date}`;
const parseSplits = (s) => { try { const a = JSON.parse(s); return Array.isArray(a) ? a : null; } catch { return null; } };

/** The day's drivers: finished ones by time (ties: who finished first), then the DNFs (a go still on: not listed). */
export async function buildBoard(env, date) {
  const { results } = await env.DB.prepare(`SELECT r.id AS runId, r.steam_id AS steamId, r.state, r.reason, r.total_ms AS totalMs,
      r.clock_ms AS clockMs, r.ended, r.splits, p.name, p.avatar, p.country, t.tag, t.color AS tagColor, t.tag_fmt AS tagFmt
    FROM hc_runs r JOIN players p ON p.steam_id = r.steam_id
      LEFT JOIN team_members tm ON tm.steam_id = r.steam_id LEFT JOIN teams t ON t.id = tm.team_id
    WHERE r.date = ? AND r.state IN ('finished', 'dnf') AND p.banned = 0
    ORDER BY CASE r.state WHEN 'finished' THEN 0 ELSE 1 END, r.total_ms, r.ended, r.id`).bind(date).all();
  const lead = results.find((r) => r.state === 'finished');
  let rank = 0;
  const entries = results.map((r) => ({
    runId: r.runId, steamId: r.steamId, name: r.name, avatar: r.avatar || null, country: r.country || null,
    ...(r.tag ? { look: { tag: { text: r.tag, color: r.tagColor, fmt: r.tagFmt || null } } } : {}),
    status: r.state === 'finished' ? 'finished' : 'dnf', reason: r.state === 'finished' ? null : r.reason || 'did not finish',
    rank: r.state === 'finished' ? ++rank : null, totalMs: r.totalMs, clockMs: r.clockMs,
    gapMs: r.state === 'finished' && lead ? r.totalMs - lead.totalMs : null,
    splits: r.state === 'finished' && r.splits ? parseSplits(r.splits) : null,
  }));
  return { date, entries, drivers: entries.length, finished: rank, dnfs: entries.length - rank };
}

export const board = (env, date, now = Date.now()) =>
  cached(env, boardKey(date), now - dayStart(date) < DAY + 2 * 3600000 ? 2 * 60000 : 30 * DAY, () => buildBoard(env, date));

/** Where a finished run passed the split points: the stage clock at each fraction of the day's route (the one the first app
 *  sent; without it, the run's own path, which on the same stage is near enough). -> [ms|null, ...] or null. */
export function splitsOf(trace, routeJson, fracs) {
  if (!Array.isArray(trace) || trace.length < 2 || !Array.isArray(fracs) || !fracs.length) return null;
  let points = null;
  try { points = routeJson ? JSON.parse(routeJson) : null; } catch { points = null; }
  if (!Array.isArray(points) || points.length < 2) points = trace.map((s) => [s[1], s[2]]);
  const out = timesAt(trace, { points }, fracs, 0);
  return out.some((t) => t != null) ? out : null;
}

/** My run ('hc:<date>'): finished with the game's result, or a DNF. Only for my started go, on the day's stage and car. */
async function submit(req, env, me, now, deps) {
  const { json, err } = deps;
  let sub;
  try { sub = await req.json(); } catch { return err('bad json'); }
  const id = parseHcId(sub && sub.challengeId);
  if (!id) return err(`invalid run: not a ${NAME} stage`);
  const old = deps.tooOld(req, sub);
  if (old) return old;
  const go = await runOf(env, id.date, me.steam_id);
  if (!go) return err('invalid run: no go of yours that day', 409);
  if (go.state === 'finished' || go.state === 'dnf') return json({ ok: true, already: true, status: go.state, totalMs: go.total_ms });
  if (go.state !== 'started') return err('invalid run: that go was given back', 409);
  if (now >= dayStart(id.date) + DAY + HC.lateMs) return err('too late: that day is over', 409);
  const p = await env.DB.prepare(`SELECT ${DAY_COLS}, route FROM hc_days WHERE date = ?`).bind(id.date).first();
  if (!p) return err(`no ${NAME} stage`, 409);
  if (!isDayTrack(p, sub.track) || sub.car !== p.car) return err(`invalid: not the ${NAME} stage/car`, 422);
  // (the stage's length: the one asked for; the remixer makes it within a few hundred metres, so a little less is checked)
  const v = validateRun(sub, { length: p.length * 0.8 }, 0, true);
  if (!v.ok) return err('invalid: ' + v.reason, 422);
  const done = v.status === 'finished';
  const splits = done ? splitsOf(v.trace, p.route, deps.splits) : null;
  const r = await env.DB.prepare(`UPDATE hc_runs SET state = ?, reason = ?, clock_ms = ?, resets = ?, total_ms = ?, app_version = ?,
      ended = ?, splits = ? WHERE id = ? AND state = 'started'`)
    .bind(done ? 'finished' : 'dnf', done ? null : String(v.reason || 'DNF').slice(0, 200), v.clockMs ?? null, v.resets || 0,
      done ? v.totalMs : null, String(sub.appVersion || '').slice(0, 20), now, splits ? JSON.stringify(splits) : null, go.id).run();
  await dropCached(env, [boardKey(id.date)]);
  const paid = r.meta.changes && done ? await payOnce(env, me.steam_id, CREDITS.hcFinish, 'hc-finish', `hc:${id.date}`, now) : 0;
  const b = await buildBoard(env, id.date);
  const mine = b.entries.find((e) => e.steamId === me.steam_id);
  return json({ ok: true, status: done ? 'finished' : 'dnf', counted: true, totalMs: done ? v.totalMs : null, credits: paid,
    rank: mine ? mine.rank : null, drivers: b.finished, field: b.drivers });
}

// ------------------------------------------------------------------ the API

/** /api/hardcore...: a Response, or null when the path isn't one. deps: as the time trial's (index.js ttDeps). */
export async function hardcoreApi(req, env, path, url, me, sameOrigin, now, deps) {
  if (path !== '/api/hardcore' && !path.startsWith('/api/hardcore/')) return null;
  const { json, err } = deps;
  const post = req.method === 'POST';
  const today = dayOf(now);
  const sid = me ? me.steam_id : null;
  if (!firstDay(env) && !isTester(env, sid)) return path === '/api/hardcore' && !post ? json({ on: false }) : err(`${NAME} is off on this server`, 404);

  if (path === '/api/hardcore' && !post) {
    const date = url.searchParams.get('date') || today;
    if (!isDate(date)) return err('bad date');
    if (date > today) return err('no peeking', 403);
    if (!hardcoreOn(env, date, sid)) return json({ on: false, date, name: NAME, startsAt: dayStart(firstDay(env) || testersFrom(env)) });
    await tidy(env, now);
    const p = await dayPick(env, date, deps, now, sid);
    const go = me ? await runOf(env, date, me.steam_id) : null;
    const revealed = !!p && (date < today || !!(go && (go.state === 'finished' || go.state === 'dnf')));
    const b = await board(env, date, now);
    return json({ on: true, name: NAME, date, startsAt: dayStart(date), endsAt: dayStart(date) + DAY, signedIn: !!me,
      rules: HC_RULES, reward: CREDITS.hcFinish, ready: !!p, remixer: p ? p.remixer : remixerOf(env),
      go: goOut(go), revealed, ...(revealed ? { stage: revealOut(p) } : {}), drivers: b.drivers, finished: b.finished });
  }
  if (path === '/api/hardcore/board' && !post) {
    const date = url.searchParams.get('date') || today;
    if (!isDate(date) || date > today) return err('bad date');
    const b = await board(env, date, now);
    const mine = me ? b.entries.some((e) => e.steamId === me.steam_id) : false;
    if (date < today || mine) {
      const p = await env.DB.prepare(`SELECT ${DAY_COLS} FROM hc_days WHERE date = ?`).bind(date).first();
      if (p) return json({ ...b, stage: revealOut(p) });
    }
    return json(b);
  }
  if (path === '/api/hardcore/route' && !post) {   // the day's map: everyone's (no satellite: the stage is on no real road)
    const date = url.searchParams.get('date') || today;
    if (!isDate(date) || date > today) return err('bad date');
    const r = await env.DB.prepare('SELECT route, route_m FROM hc_days WHERE date = ?').bind(date).first();
    return r && r.route ? json({ date, route: JSON.parse(r.route), lengthM: r.route_m }) : json({ date, route: null });
  }
  if (path === '/api/hardcore/live' && !post) {
    const date = url.searchParams.get('date') || today;
    if (!isDate(date) || date > today) return err('bad date');
    return json({ date, now, drivers: date === today ? await liveOn(env, date, now) : [] });
  }
  if (!post) return err('not found', 404);
  if (!me) return err('sign in first', 401);
  if (path === '/api/hardcore/route') return postRoute(env, me, await req.json().catch(() => ({})), now, deps);
  if (path === '/api/hardcore/live') return postLive(env, me, await req.json().catch(() => ({})), now, deps);
  if (path === '/api/hardcore/start') return start(env, me, now, deps, req);
  if (path === '/api/hardcore/release') {
    let b = {};
    try { b = await req.json(); } catch { /* (no body: no reason) */ }
    return release(env, me, b, now, deps);
  }
  if (path === '/api/hardcore/runs') return submit(req, env, me, now, deps);
  return err('not found', 404);
}

/** The cron: today's stage picked, goes that never sent a result made DNFs. */
export async function hardcoreTick(env, now, deps) {
  const date = dayOf(now);
  if (hardcoreOn(env, date)) await dayPick(env, date, deps, now);
  else if (!testersFrom(env)) return;
  await tidy(env, now);   // (testers only: the day is picked at their first look)
}
