// Built results kept in the database (table cache): the boards and the stage stats are asked for far more
// often than they change (every open app and website tab), and building them reads every run of the day. A copy is
// used until its time is up or something it is built from changes (dropCached: a run, a report, an admin action).

const MAX_BODY = 1_500_000;   // D1 rows hold 2 MB at most; anything bigger is just built every time

// The bodies this Worker instance has read, by key, each with its copy's `expires`. A copy is asked for by its `expires` alone (an index of its
// own, migration 0131) and its body only when that is another one: a board is up to 160 KB, and 33,000 reads an hour of them were a good part
// of what D1 refused questions for ("Too many resources consumed within a 10 second window", 1 Jan 2027). Never older than the table's copy:
// one dropped or built again elsewhere has no `expires`, or another.
const HELD_MAX = 12_000_000;                  // characters held, all keys together (an instance has 128 MB)
const heldOf = new WeakMap();                 // the database -> {size, map: key -> {expires, body}}, the longest unused first
function held(env) {
  const db = env.DB.of || env.DB;             // (a measured request's: src/dbmeter.js)
  if (!heldOf.has(db)) heldOf.set(db, { size: 0, map: new Map() });
  return heldOf.get(db);
}
function hold(env, key, expires, body) {
  const h = held(env), old = h.map.get(key);
  if (old) { h.size -= old.body.length; h.map.delete(key); }
  if (body == null) return;
  h.map.set(key, { expires, body });
  h.size += body.length;
  for (const [k, x] of h.map) {
    if (h.size <= HELD_MAX) break;
    h.map.delete(k);
    h.size -= x.body.length;
  }
}

/** The value under key if it is still good, else build() it and keep it for ttlMs. */
export async function cached(env, key, ttlMs, build) {
  const now = Date.now();
  const have = held(env).map.get(key);
  if (have) {
    const at = await env.DB.prepare('SELECT expires FROM cache WHERE key = ? AND expires > ?').bind(key, now).first();
    if (at && at.expires === have.expires) {
      hold(env, key, have.expires, have.body);         // (used last: let go of last)
      return JSON.parse(have.body);                    // (an object of its own for each: some add to it)
    }
  }
  const hit = await env.DB.prepare('SELECT body, expires FROM cache WHERE key = ? AND expires > ?').bind(key, now).first();
  if (hit) {
    hold(env, key, hit.expires, hit.body);
    return JSON.parse(hit.body);
  }
  hold(env, key, 0, null);
  const value = await build();
  const body = JSON.stringify(value);
  if (body.length <= MAX_BODY) {
    await env.DB.prepare(`INSERT INTO cache (key, body, expires) VALUES (?, ?, ?)
                           ON CONFLICT (key) DO UPDATE SET body = excluded.body, expires = excluded.expires`)
      .bind(key, body, now + ttlMs).run()
      .catch((e) => console.error('cache', key, e));   // a copy that could not be kept is no reason to fail
  }
  return value;
}

const near = () => (typeof caches !== 'undefined' && caches.default ? caches.default : null);
const nearUrl = (key) => `https://acrdaily.com/_kept/${encodeURIComponent(key)}`;
/** What everybody gets the same, for so many seconds from Cloudflare's own copy where the asker is, without a question to the database; else build()
 *  it. Up to that much older than it could be: not for a driver's own turn, start or time. (The daily's board: a third of all the database gave out
 *  on 1 Jan 2027, 170 KB a look, 300 looks a minute, and another board after every run.) */
export async function nearby(key, seconds, build) {
  const cache = near(), hit = cache && await cache.match(nearUrl(key)).catch(() => null);
  if (hit) return hit.json();
  const value = await build();
  if (cache) {
    await cache.put(nearUrl(key), new Response(JSON.stringify(value), { headers: { 'Content-Type': 'application/json', 'Cache-Control': `public, max-age=${seconds}` } }))
      .catch((e) => console.error('near copy', key, e));
  }
  return value;
}
/** Forget nearby's copies where this request is: whoever changed something sees it at once, the rest of the world when its seconds are up. */
export const dropNearby = (keys) => Promise.all(keys.map((k) => near() && near().delete(nearUrl(k)).catch(() => false)));

/** Forget these copies (keys), or every copy (no keys; what is kept under state: is no copy and stays). */
export async function dropCached(env, keys = null) {
  if (!keys) return env.DB.prepare("DELETE FROM cache WHERE key NOT LIKE 'state:%'").run();
  if (!keys.length) return null;
  return env.DB.prepare(`DELETE FROM cache WHERE key IN (${keys.map(() => '?').join(',')})`).bind(...keys).run();
}

/** Copies past their time (the cron, hourly). */
export async function dropExpired(env, now = Date.now()) {
  return env.DB.prepare('DELETE FROM cache WHERE expires < ?').bind(now).run();
}
