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
