// LIVE NOW in the app: how many ACR Daily apps are open right now. Each open app says so every EVERY_S (POST
// /api/presence {id}: its own random id, kept in its settings, no sign-in needed) and gets the count back: the apps heard
// from in the last WINDOW_MS. One row per app (app_presence, 0087); a row not heard from for an hour goes (the cron's
// cleanup, presenceCleanup). The count is kept a little while in the isolate, and near the askers for all isolates there
// (src/cache.js nearby), so a busy minute reads the table once.
import { nearby } from './cache.js';

export const EVERY_S = 120;                   // how often an open app says so (it takes the server's word: `every`)
export const WINDOW_MS = 5 * 60000;           // heard from this recently: open (two missed calls and a bit)
const COUNT_KEEP_MS = 30000;                  // the count read from the table at most this often (per isolate)
const ID = /^[0-9a-f]{32}$/;

let counted = { at: -Infinity, n: 0 };

/** (tests) the isolate's kept count forgotten */
export function forgetCount() { counted = { at: -Infinity, n: 0 }; }

/** POST /api/presence {id} -> {live, every}; GET /api/presence -> {live} (the website, anything else: no row) */
export async function presenceApi(req, env, now, { json, err }) {
  if (req.method === 'POST') {
    const b = await req.json().catch(() => null) || {};
    const id = String(b.id || '');
    if (!ID.test(id)) return err('bad id');
    // (written only once its last call is a minute old: an app open twice, or calling early, costs no extra writes)
    await env.DB.prepare(`INSERT INTO app_presence (id, seen) VALUES (?1, ?2)
      ON CONFLICT (id) DO UPDATE SET seen = ?2 WHERE seen < ?2 - 60000`).bind(id, now).run();
  } else if (req.method !== 'GET') {
    return err('method not allowed', 405);
  }
  const n = await liveCount(env, now);
  // (the app asking counts itself, even with a count kept from before it first called)
  return json({ live: req.method === 'POST' ? Math.max(n, 1) : n, every: EVERY_S });
}

export async function liveCount(env, now) {
  if (now - counted.at < COUNT_KEEP_MS) return counted.n;
  const n = await nearby('open-apps', COUNT_KEEP_MS / 1000, async () => {
    const r = await env.DB.prepare('SELECT COUNT(*) AS n FROM app_presence WHERE seen >= ?').bind(now - WINDOW_MS).first();
    return Number(r && r.n) || 0;
  });
  counted = { at: now, n };
  return counted.n;
}

/** the cron's: rows of apps closed for an hour go */
export const presenceCleanup = (env, now) => env.DB.prepare('DELETE FROM app_presence WHERE seen < ?').bind(now - 3600000);

// ---- how many were online (the user, 30 Dec 2026: "a chart of how many simultaneous players"): the cron keeps the count
// every COUNT_MS, the admin page's Online tab shows it (src/adminpage.js)
export const COUNT_MS = 5 * 60000;
const DRIVING_MS = 60000;                      // (a position this recent: on the stage)
const LIVE_TABLES = ['live', 'tt_live', 'event_live'];

/** the cron's: one row for this 5 minutes, the apps open and the drivers on a stage (each once). Run twice: one row. */
export const countOnline = (env, now) => env.DB.prepare(`INSERT OR IGNORE INTO online_counts (at, apps, driving)
  SELECT ?1, (SELECT COUNT(*) FROM app_presence WHERE seen >= ?2),
    (SELECT COUNT(*) FROM (${LIVE_TABLES.map((t) => `SELECT steam_id FROM ${t} WHERE state = 'live' AND updated >= ?3`).join(' UNION ')}))`)
  .bind(Math.floor(now / COUNT_MS) * COUNT_MS, now - WINDOW_MS, now - DRIVING_MS);

// ---- and how many play the game on Steam then (the user, 30 Dec 2026: "comparison or ratio"): Steam's own count, no key needed
const STEAM_URL = 'https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid=3917090';
const STEAM_LEAST = 50;                         // (fewer: Steam itself is down, no number to compare with)
const STEAM_FRESH_MS = 20 * 60000;

/** the cron's, beside countOnline. Steam away or odd: no row, and the chart has a break there. */
export async function countSteam(env, now, get = fetch) {
  // (another address each time: the plain one's kept copy said the same 1539 for over 20 minutes while Steam was at 1457, 30 Dec 2026)
  const r = await get(`${STEAM_URL}&at=${Math.floor(now / COUNT_MS)}`, { signal: AbortSignal.timeout(8000) });
  const x = r.ok ? (await r.json()).response : null, n = x && x.result === 1 ? Number(x.player_count) : 0;
  if (!Number.isInteger(n) || n < STEAM_LEAST) return null;
  await env.DB.prepare('INSERT OR IGNORE INTO steam_counts (at, players) VALUES (?, ?)').bind(Math.floor(now / COUNT_MS) * COUNT_MS, n).run();
  return n;
}

/** The ranges the tab offers, in days (0: everything there is), and how wide a point is in each: its highest count. */
const RANGES = { 1: COUNT_MS, 7: 30 * 60000, 30: 2 * 3600000, 0: 86400000 };
// (the hours before the counts began: online_history, worked out from the results and Cloudflare's samples; src/onlinepage.js says so)
const ALL = `(SELECT at, apps, driving, 0 AS about FROM online_counts UNION ALL
  SELECT at, apps, driving, 1 FROM online_history WHERE at < COALESCE((SELECT MIN(at) FROM online_counts), 9e15))`;

/** A range's chart: {days, stepMs, points: [[at, apps, driving, share, steam]] (oldest first; a point's highest; apps null: not known; share:
 *  the apps in % of the players on Steam at the same moments, steam: those on average, null: not known), since (the first real count;
 *  before it the numbers are worked out)} */
export async function onlineRange(env, days, now) {
  const d = Object.hasOwn(RANGES, days) ? Number(days) : 7, stepMs = RANGES[d], from = d ? now - d * 86400000 : 0;
  const [pts, first] = await env.DB.batch([env.DB.prepare(`SELECT CAST(at / ?2 AS INTEGER) * ?2 AS t, MAX(apps) AS apps, MAX(driving) AS driving,
      100.0 * SUM(CASE WHEN players IS NOT NULL THEN apps END) / SUM(CASE WHEN apps IS NOT NULL THEN players END) AS share, AVG(players) AS steam
    FROM ${ALL} LEFT JOIN steam_counts USING (at) WHERE at >= ?1 GROUP BY t ORDER BY t`).bind(from, stepMs), env.DB.prepare('SELECT MIN(at) AS at FROM online_counts')]);
  return { days: d, stepMs, points: pts.results.map((r) => [r.t, r.apps, r.driving, r.share == null ? null : Math.round(r.share * 10) / 10, r.steam == null ? null : Math.round(r.steam)]), since: first.results[0].at };
}

/** The highest ever, whatever range is looked at: {apps: [count, at, 1: worked out], driving: the same}, or null with nothing kept. */
export async function onlinePeak(env) {
  const top = (c) => env.DB.prepare(`SELECT ${c} AS n, at, about FROM ${ALL} WHERE ${c} IS NOT NULL ORDER BY ${c} DESC, at DESC LIMIT 1`);
  const [apps, driving] = await env.DB.batch([top('apps'), top('driving')]);
  const p = (r) => (r.results[0] ? [r.results[0].n, r.results[0].at, r.results[0].about] : null);
  return p(driving) && { apps: p(apps), driving: p(driving) };
}

/** GET /api/online?days=1|7|30|0 (COMMUNITY's Stats), /api/admin/online the same -> onlineRange's, with now (the apps open), steam (the players on Steam
 *  now, null: not known) and peak: all the same in every range. keep(key, ms, build): the public one's copies. Never `now` in a copy: ALL TIME's said an hour-old number beside
 *  24 HOURS' new one (the user, 30 Dec 2026). */
export async function adminOnline(env, days, now, keep = (key, ms, build) => build()) {
  const d = Object.hasOwn(RANGES, days) ? days : '7';
  const [range, top, n, st] = await Promise.all([keep(`online:${d}`, d === '0' ? COUNT_MS : 60000, () => onlineRange(env, d, now)),
    keep('online:peak', 60000, () => onlinePeak(env)), liveCount(env, now),
    env.DB.prepare('SELECT players FROM steam_counts WHERE at >= ? ORDER BY at DESC LIMIT 1').bind(now - STEAM_FRESH_MS).first()]);
  // (more than ever at this very moment: the next count will say so)
  return { ...range, now: n, steam: st ? st.players : null, peak: top && top.apps && n > top.apps[0] ? { ...top, apps: [n, now, 0] } : top };
}
