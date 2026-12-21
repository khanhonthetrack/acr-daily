// FREE ROAM in SAPPORO TEINE RALLY SCHOOL (the app's roam.py; the user, 17 Dec 2026: "timed stage challenges, which go
// on some leaderboard for fun"): each activity's board, every driver's best on it. No credits, nothing else hangs on it.
//   GET  /api/roam          {boards: {id: [{rank, steamId, name, value, car, at}] (TOP)}, mine: {id: value}}
//   POST /api/roam/score    {board, value, car}: kept when better than the driver's best (signed in)
// A board's kind: 'kmh' (a speed trap: the higher), 'pts' (a drift zone: the higher), 'ms' (a timed run: the lower),
// 'ms_hi' (airtime: the higher). Values out of what the school's roads allow are refused (BOARDS' lo / hi).

import { payOnce } from './credits.js';
import { N_ } from './i18n.js';

// Credits (the user, 18 Dec 2026: "for driving school daily (putting a time on leaderboard) you get +40 credits, and +20
// for each of small daily task (so +100 in total)"): once a day each, payOnce (credits off: nothing)
export const ROAM_CREDITS = { daily: 40, task: 20 };
//   POST /api/roam/task     {day, task}: one of that day's three tasks done (the app's roam.daily_tasks, mirrored here)

export const BOARDS = {
  'trap-connector': { kind: 'kmh', lo: 20, hi: 320 },
  'trap-tarmac': { kind: 'kmh', lo: 20, hi: 320 },
  'trap-gravel': { kind: 'kmh', lo: 20, hi: 320 },
  'trap-snow': { kind: 'kmh', lo: 20, hi: 320 },
  'drift-tarmac': { kind: 'pts', lo: 1, hi: 200000 },
  'drift-gravel': { kind: 'pts', lo: 1, hi: 200000 },
  'drift-snow': { kind: 'pts', lo: 1, hi: 200000 },
  // (the roads' lengths at 250 km/h are the shortest times allowed: 3965 m, 2472 m, 2939 m, 2000 m)
  climb: { kind: 'ms', lo: 57000, hi: 3600000 },
  // (the hill climb in two from 0.2.25, at the surface's change: 1093 m of tarmac, 2794 m of gravel; the user, 20 Dec 2026)
  'climb-tarmac': { kind: 'ms', lo: 15000, hi: 3600000 },
  'climb-gravel': { kind: 'ms', lo: 40000, hi: 3600000 },
  'lap-tarmac': { kind: 'ms', lo: 35000, hi: 3600000 },
  'lap-gravel': { kind: 'ms', lo: 42000, hi: 3600000 },
  'lap-snow': { kind: 'ms', lo: 28000, hi: 3600000 },
  airtime: { kind: 'ms_hi', lo: 500, hi: 15000 },
};
export const TOP = 10;

// SCHOOL DAILY (the user, 17 Dec 2026: "the daily stage to do ... call it SCHOOL DAILY ... remove other leaderboards"):
// one board a day, 'daily-YYYYMMDD' (UTC), a flying lap of the day's loop in the day's car (the app's roam.daily_stage).
// Today's and yesterday's are taken (a lap ending just past midnight) and shown; the older ones stay in the table.
export const DAILY = { kind: 'ms', lo: 15000, hi: 3600000 };   // (15 s: the TARMAC CLIMB at 250 km/h)
export function dailyIds(now) {
  const day = (ms) => new Date(ms).toISOString().slice(0, 10).replace(/-/g, '');
  return ['daily-' + day(now), 'daily-' + day(now - 86400000)];
}
const defOf = (id, now) => BOARDS[id] || (dailyIds(now).includes(id) ? DAILY : null);
const lower = (b) => (BOARDS[b] || DAILY).kind === 'ms';

export async function roamApi(req, env, path, me, sameOrigin, now, deps) {
  if (path !== '/api/roam' && !path.startsWith('/api/roam/')) return null;
  const { json, err } = deps;
  if (path === '/api/roam' && req.method === 'GET') return json(await boards(env, me, now));
  if (path === '/api/roam/daily' && req.method === 'GET') {
    const q = new URL(req.url).searchParams.get('date') || new Date(now).toISOString().slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(q) || q > new Date(now).toISOString().slice(0, 10)) return err('bad date');
    return json(await dailyDay(env, q));
  }
  if (path === '/api/roam/score' && req.method === 'POST') {
    if (!me) return err('sign in first', 401);
    if (!sameOrigin) return err('forbidden', 403);
    let b;
    try { b = await req.json(); } catch { return err('bad json'); }
    const id = b && typeof b.board === 'string' ? b.board : '';
    const def = defOf(id, now);
    if (!def) return err('no such board', 404);
    const v = Math.round(Number(b.value));
    if (!Number.isFinite(v) || v < def.lo || v > def.hi) return err('not a value this board takes');
    const car = typeof b.car === 'string' ? b.car.slice(0, 48) : '';
    // (the weather and time of day it was driven in, the school's as the app read them: shown on the board, 0095)
    const weather = WEATHERS.includes(b.weather) ? b.weather : null;
    const t = Math.round(Number(b.tod));
    const tod = b.tod != null && Number.isFinite(t) && t >= 0 && t < 1440 ? t : null;
    const better = lower(id) ? 'excluded.value < roam_scores.value' : 'excluded.value > roam_scores.value';
    const r = await env.DB.prepare(`INSERT INTO roam_scores (board, steam_id, value, car, at, weather, tod) VALUES (?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT (board, steam_id) DO UPDATE SET value = excluded.value, car = excluded.car, at = excluded.at,
        weather = excluded.weather, tod = excluded.tod
      WHERE ${better}`).bind(id, me.steam_id, v, car, now, weather, tod).run();
    // (my place on the board now, with my best on it: the app says it as the time goes on the board, the user 17 Dec
    // 2026 "there should be a notification that daily has been submitted/updated and current position")
    const mine = await env.DB.prepare('SELECT value FROM roam_scores WHERE board = ? AND steam_id = ?').bind(id, me.steam_id).first();
    const cmp = lower(id) ? '<' : '>';
    const ahead = await env.DB.prepare(`SELECT COUNT(*) AS n FROM roam_scores r JOIN players p ON p.steam_id = r.steam_id
      WHERE r.board = ? AND p.banned = 0 AND r.value ${cmp} ?`).bind(id, mine ? mine.value : v).first();
    const all = await env.DB.prepare(`SELECT COUNT(*) AS n FROM roam_scores r JOIN players p ON p.steam_id = r.steam_id
      WHERE r.board = ? AND p.banned = 0`).bind(id).first();
    // (SCHOOL DAILY: its first time on the day's board, +40 once)
    const paid = def === DAILY ? await payOnce(env, me.steam_id, ROAM_CREDITS.daily, 'school-daily', id, now) : 0;
    return json({ ok: true, best: (r.meta && r.meta.changes) > 0, rank: ((ahead && ahead.n) || 0) + 1,
      of: (all && all.n) || 1, mine: mine ? mine.value : v, paid });
  }
  if (path === '/api/roam/task' && req.method === 'POST') {
    if (!me) return err('sign in first', 401);
    if (!sameOrigin) return err('forbidden', 403);
    let b;
    try { b = await req.json(); } catch { return err('bad json'); }
    const d = b && typeof b.day === 'string' ? b.day : '';
    const today = new Date(now).toISOString().slice(0, 10), yesterday = new Date(now - 86400000).toISOString().slice(0, 10);
    if (d !== today && d !== yesterday) return err('not a day of these tasks');
    const ids = (await dailyTasks(d)).map((t) => t.id);
    if (!ids.includes(b.task)) return err('not one of that day\'s tasks');
    const paid = await payOnce(env, me.steam_id, ROAM_CREDITS.task, 'school-task', `${d}/${b.task}`, now);
    return json({ ok: true, paid });
  }
  return err('not found', 404);
}

// SCHOOL DAILY's run, car, weather and time of a day, as the app picks them (client/acr_daily/roam.py daily_stage):
// for the website's SCHOOL tab on its dailies (the user, 18 Dec 2026: "a subpage of dailies to show the school daily
// after codriver daily")
export const DAILY_RUNS = [['climb-tarmac', N_('TARMAC CLIMB')], ['climb-gravel', N_('GRAVEL CLIMB')],
  ['lap-tarmac', N_('TARMAC LOOP')], ['lap-gravel', N_('GRAVEL LOOP')], ['lap-snow', N_('SNOW LOOP')]];
// (the hill climb in two from this day, the app's roam.SPLIT_FROM: the days before pick from the runs as they were, as
// the apps before pick them)
export const SPLIT_FROM = '2026-12-22';
export const OLD_DAILY_RUNS = [['climb', N_('HILL CLIMB')], ['lap-tarmac', N_('TARMAC LOOP')], ['lap-gravel', N_('GRAVEL LOOP')],
  ['lap-snow', N_('SNOW LOOP')]];
export const DAILY_CARS = ['Peugeot 208 Rally4', 'VW Polo GTI R5', 'Skoda Fabia RS Rally2', 'Hyundai i20 N Rally2',
  'Subaru Impreza S3', 'Lancia Delta Integrale Evo', 'Peugeot 206 WRC', 'Citroen Xsara WRC', 'Alpine A110 1.8',
  'Fiat 131 Abarth', 'Lancia Stratos HF', 'Audi Quattro Gr.4', 'Lancia Delta S4', 'Mini Cooper S', 'Lancia Fulvia Coupe HF',
  'Peugeot 306 Maxi', 'Lancia 037 Evo2', 'Fiat 124 Abarth'];
export const DAILY_WEATHERS = ['CLEAR', 'OVERCAST', 'LIGHT RAIN', 'RAIN', 'FOG'];   // (the school's own names)
export const DAILY_TIMES = [480, 600, 720, 840, 960, 1050];
// (the school's log's names for them, in that order: a time's weather as the app sends it)
export const WEATHERS = ['clear', 'overcast', 'drizzle', 'rain', 'fog'];
// From this day SCHOOL DAILY counts in any weather and time of day, each time's shown on the board (the user, 18 Dec
// 2026: "School daily should count for any time and weather condition, but in the leaderboard it should give this
// info(so people are free to compare with each other)"; before it, 18 Dec only: the day's own)
export const ANY_CONDITIONS_FROM = '2026-12-19';
const hhmm = (m) => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;

export async function dailyStage(day) {
  const seed = BigInt('0x' + await sha256hex('acr-school-daily|' + day));
  const more = BigInt('0x' + await sha256hex('acr-school-daily-conditions|' + day));
  const runs = day >= SPLIT_FROM ? DAILY_RUNS : OLD_DAILY_RUNS;
  const nr = BigInt(runs.length), nw = BigInt(DAILY_WEATHERS.length);
  const [run, name] = runs[Number(seed % nr)];
  const car = DAILY_CARS[Number((seed / nr) % BigInt(DAILY_CARS.length))];
  const weather = DAILY_WEATHERS[Number(more % nw)];
  const time = DAILY_TIMES[Number((more / nw) % BigInt(DAILY_TIMES.length))];
  // (the day's own weather and time counted on 18 Dec 2026 only, when the app began checking them: none before; any
  // from ANY_CONDITIONS_FROM on, the board saying each time's)
  const set = day >= '2026-12-18' && day < ANY_CONDITIONS_FROM;
  return { day, board: 'daily-' + day.replace(/-/g, ''), run, name, car, weather: set ? weather : null, time: set ? hhmm(time) : null,
    anyConditions: day >= ANY_CONDITIONS_FROM };
}

/** A day's SCHOOL DAILY and its whole board (the best of each driver, the fastest first). */
export async function dailyDay(env, day) {
  const d = await dailyStage(day);
  const rows = (await env.DB.prepare(`SELECT r.steam_id, r.value, r.car, r.at, r.weather, r.tod, p.name, p.country FROM roam_scores r
    JOIN players p ON p.steam_id = r.steam_id WHERE r.board = ? AND p.banned = 0 ORDER BY r.value, r.at`).bind(d.board).all())
    .results || [];
  const best = rows.length ? rows[0].value : 0;
  return { ...d, entries: rows.map((r, i) => ({ rank: i + 1, steamId: r.steam_id, name: r.name, country: r.country || null,
    totalMs: r.value, car: r.car || '', gapMs: r.value - best, ...conditionsOf(r) })) };
}
/** A time's weather ('rain'...) and time of day ('17:30') as it was driven, each null when not known. */
function conditionsOf(r) {
  return { weather: r.weather || null, tod: r.tod != null ? hhmm(r.tod) : null };
}

// the day's three tasks, as the app picks them (client/acr_daily/roam.py DAILY_POOL, daily_tasks): (kind, need) in its
// order; three of different kinds, the order a SHA-256 of the day's seed with each index
export const DAILY_POOL = [['speed', 130], ['speed', 150], ['speed', 165], ['distance', 5], ['distance', 10], ['drift', 20],
  ['drift', 45], ['trap', 120], ['trap', 140], ['lap', 1], ['climb', 1], ['visit', 3], ['air', 1], ['driftzone', 1500],
  ['catmouse', 1]];

async function sha256hex(s) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(h)].map((x) => x.toString(16).padStart(2, '0')).join('');
}

/** The day's three tasks: [{id: 'kind-need', kind, need}]. */
export async function dailyTasks(day) {
  const seed = BigInt('0x' + await sha256hex('acr-roam|' + day)).toString();
  const keyed = await Promise.all(DAILY_POOL.map(async (_p, i) => [await sha256hex(`${seed}|${i}`), i]));
  keyed.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  const out = [], kinds = new Set();
  for (const [, i] of keyed) {
    const [kind, need] = DAILY_POOL[i];
    if (kinds.has(kind)) continue;
    kinds.add(kind);
    out.push({ id: `${kind}-${need}`, kind, need });
    if (out.length === 3) break;
  }
  return out;
}

/** Every board's TOP (the activities' and today's and yesterday's SCHOOL DAILY), in one query, and my own bests. */
export async function boards(env, me, now = Date.now()) {
  const rows = (await env.DB.prepare(`SELECT r.board, r.steam_id, r.value, r.car, r.at, r.weather, r.tod, p.name FROM roam_scores r
    JOIN players p ON p.steam_id = r.steam_id WHERE p.banned = 0`).all()).results || [];
  const out = {};
  const mine = {};
  for (const id of [...Object.keys(BOARDS), ...dailyIds(now)]) out[id] = [];
  for (const r of rows) {
    if (!out[r.board]) continue;
    out[r.board].push(r);
    if (me && r.steam_id === me.steam_id) mine[r.board] = r.value;
  }
  for (const id of Object.keys(out)) {
    out[id] = out[id].sort((a, b) => (lower(id) ? a.value - b.value : b.value - a.value) || a.at - b.at).slice(0, TOP)
      .map((r, i) => ({ rank: i + 1, steamId: r.steam_id, name: r.name, value: r.value, car: r.car || '', at: r.at, ...conditionsOf(r) }));
  }
  return { boards: out, mine };
}
