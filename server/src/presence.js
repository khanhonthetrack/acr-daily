// LIVE NOW in the app: how many ACR Daily apps are open right now. Each open app says so every EVERY_S (POST
// /api/presence {id}: its own random id, kept in its settings, no sign-in needed) and gets the count back: the apps heard
// from in the last WINDOW_MS. One row per app (app_presence, 0087); a row not heard from for an hour goes (the cron's
// cleanup, presenceCleanup). The count is kept a little while in the isolate, so a busy minute reads the table once.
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
  const r = await env.DB.prepare('SELECT COUNT(*) AS n FROM app_presence WHERE seen >= ?').bind(now - WINDOW_MS).first();
  counted = { at: now, n: Number(r && r.n) || 0 };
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

/** The ranges the tab offers, in days, and how wide a point is in each: its highest count. */
const RANGES = { 1: COUNT_MS, 7: 30 * 60000, 30: 2 * 3600000, 365: 86400000 };

/** GET /api/online?days=1|7|30|365 (COMMUNITY's Stats), /api/admin/online the same -> {days, stepMs, points: [[at, apps, driving]] (oldest first; a point's highest),
 *  now (the apps open), peak: {apps: [count, at], driving: [count, at]} over the range, or null with nothing kept} */
export async function adminOnline(env, days, now) {
  const d = Object.hasOwn(RANGES, days) ? Number(days) : 7, stepMs = RANGES[d], from = now - d * 86400000;
  const top = (c) => env.DB.prepare(`SELECT ${c} AS n, at FROM online_counts WHERE at >= ? ORDER BY ${c} DESC, at DESC LIMIT 1`).bind(from);
  const [pts, apps, driving] = await env.DB.batch([env.DB.prepare(`SELECT CAST(at / ?2 AS INTEGER) * ?2 AS t, MAX(apps) AS apps, MAX(driving) AS driving
    FROM online_counts WHERE at >= ?1 GROUP BY t ORDER BY t`).bind(from, stepMs), top('apps'), top('driving')]);
  const p = (r) => (r.results[0] ? [r.results[0].n, r.results[0].at] : null);
  return { days: d, stepMs, points: pts.results.map((r) => [r.t, r.apps, r.driving]), now: await liveCount(env, now),
    peak: p(apps) && { apps: p(apps), driving: p(driving) } };
}
