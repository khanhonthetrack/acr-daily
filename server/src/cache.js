// Built results kept in the database (table cache): the boards and the stage stats are asked for far more
// often than they change (every open app and website tab), and building them reads every run of the day. A copy is
// used until its time is up or something it is built from changes (dropCached: a run, a report, an admin action).

import { MODS_KEY, modsUnknown } from './modset.js';
import { found } from './replicas.js';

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

// What is made while the mods aren't known may miss them: answered, kept nowhere. (The mods' own set is what ends that.)
const doubtful = (key) => modsUnknown() && key !== MODS_KEY && key !== nearKey(MODS_KEY);

/** The value under key if it is still good, else build() it and keep it for ttlMs. nearS: its copy near the asker too, for so many seconds (nearby), and
 *  that one up to lastGood seconds old while the database refuses questions. */
export async function cached(env, key, ttlMs, build, nearS = 0, lastGood = 600) {
  if (nearS && near()) return nearby(nearKey(key), nearS, () => cached(env, key, ttlMs, build), { lastGood });
  const now = Date.now(), keep = !doubtful(key);
  const have = held(env).map.get(key);
  if (have) {
    const at = await env.DB.prepare('SELECT expires FROM cache WHERE key = ? AND expires > ?').bind(key, now).first();
    if (at && at.expires === have.expires) {
      hold(env, key, have.expires, have.body);         // (used last: let go of last)
      return JSON.parse(have.body);                    // (an object of its own for each: some add to it)
    }
  }
  // (found: none in a read replica, then the primary's, and what is built now to be kept is built from there. src/replicas.js)
  const hit = await found(env, () => env.DB.prepare('SELECT body, expires FROM cache WHERE key = ? AND expires > ?').bind(key, now).first());
  if (hit) {
    hold(env, key, hit.expires, hit.body);
    return JSON.parse(hit.body);
  }
  hold(env, key, 0, null);
  const value = await build();
  const body = JSON.stringify(value);
  if (keep && body.length <= MAX_BODY) {
    await env.DB.prepare(`INSERT INTO cache (key, body, expires) VALUES (?, ?, ?)
                           ON CONFLICT (key) DO UPDATE SET body = excluded.body, expires = excluded.expires`)
      .bind(key, body, now + ttlMs).run()
      .catch((e) => console.error('cache', key, e));   // a copy that could not be kept is no reason to fail
  }
  return value;
}

const near = () => (typeof caches !== 'undefined' && caches.default ? caches.default : null);
const nearKey = (key) => 'c:' + key;                     // (cached's near copies)
// (not /_kept/, as it was: the Worker from before, put back in place of this one, would take a last good copy of ten minutes ago for a new one)
const nearUrl = (key) => `https://acrdaily.com/_near/${encodeURIComponent(key)}`;
/** What everybody gets the same, for so many seconds from Cloudflare's own copy where the asker is, without a question to the database; else build()
 *  it. Up to that much older than it could be: not for a driver's own turn, start or time. (The daily's board: a third of all the database gave out
 *  on 1 Jan 2027, 170 KB a look, 300 looks a minute, and another board after every run.)
 *  lastGood: the copy stays that many seconds (X-At: when it was made). Older than `seconds` it is built anew, and answered only when the database
 *  refuses that: a board a few minutes old, not "server error". */
export async function nearby(key, seconds, build, { lastGood = 0 } = {}) {
  const cache = near(), hit = cache && await cache.match(nearUrl(key)).catch(() => null);
  const at = hit ? Number(hit.headers.get('X-At')) : 0;
  if (hit && (!at || Date.now() - at < seconds * 1000)) return hit.json();
  const keep = cache && !doubtful(key);
  const last = hit ? await hit.text().catch(() => null) : null;   // (now: left open it is one of the six connections a request has, and the first Cloudflare closes)
  let value;
  try { value = await build(); } catch (e) {
    if (last == null || !/overloaded/.test(String(e))) throw e;
    return JSON.parse(last);
  }
  if (keep && value !== undefined) {
    await cache.put(nearUrl(key), new Response(JSON.stringify(value), { headers: { 'Content-Type': 'application/json',
      'Cache-Control': `public, max-age=${lastGood || seconds}`, ...(lastGood ? { 'X-At': String(Date.now()) } : {}) } }))
      .catch((e) => console.error('near copy', key, e));
  }
  return value;
}
/** Forget nearby's copies where this request is: whoever changed something sees it at once, the rest of the world when its seconds are up. */
export const dropNearby = (keys) => Promise.all(keys.map((k) => near() && near().delete(nearUrl(k)).catch(() => false)));

/** Forget these copies (keys; the near ones where this request is, too), or every copy (no keys; what is kept under state: is no copy and stays; near
 *  ones until their seconds are up). */
export async function dropCached(env, keys = null) {
  if (!keys) return env.DB.prepare("DELETE FROM cache WHERE key NOT LIKE 'state:%'").run();
  if (!keys.length) return null;
  const r = await env.DB.prepare(`DELETE FROM cache WHERE key IN (${keys.map(() => '?').join(',')})`).bind(...keys).run();
  await dropNearby(keys.map(nearKey));
  return r;
}

/** Copies past their time (the cron, hourly). */
export async function dropExpired(env, now = Date.now()) {
  return env.DB.prepare('DELETE FROM cache WHERE expires < ?').bind(now).run();
}
