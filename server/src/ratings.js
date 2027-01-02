// Stars, 1 to 5, on every stage and car there is ("introduce a ratings thing so everyone can rate and see rating, up to 5
// stars", the user, 26 Dec 2026). The drivers' own mods and the liveries have theirs in tables of their own (mod_votes,
// livery_votes), and the setups (setup_votes); this is for the rest of DOWNLOADS and /mods: the catalogue's stages and cars
// (src/community.js), ACR Launcher's and the others of the pool (src/poolmods.js), the rally school.
//
//   POST /api/rate {item, stars: 1..5 (0: taken back)} -> {item, votes, stars, mine}
//   GET  /api/community  has `ratings`: {item id: {votes, stars, mine}}, the drivers' mods among them (mine: signed in)
//
// One vote a driver an item; another changes it. item_stars keeps each item's sum, so a list reads a row an item, not a vote.

import { COMMUNITY } from './community.js';
import { dropNearby, nearby } from './cache.js';
import { liveMods } from './modset.js';

/** What the app shows among the tracks and no catalogue has: SAPPORO TEINE RALLY SCHOOL. */
const ELSE = ['uzu'];
export const average = (votes, sum) => (votes ? Math.round((10 * sum) / votes) / 10 : 0);
/** Best rated: one five doesn't beat twenty fours and fives. Each starts with three votes of 3.5 (the pages and the app the
 *  same: src/modcard.js weight, client liveries.weight). In SQL, for a table with votes and stars_sum. */
export const WEIGHT_SQL = (t) => `(${t}.stars_sum + 10.5) / (${t}.votes + 3)`;

export const missing = (e) => /no such table/i.test(String(e && e.message));

/** Can it be rated here? (A driver's mod: at /api/mods/:id/vote.) */
export const rateable = (id) => ELSE.includes(id) || COMMUNITY.some((c) => c.items.some((it) => it.id === id && !it.off))
  || liveMods().some((it) => it.id === id && it.install === 'launcher');

/** Every item's stars, and me's own: {id: {votes, stars, mine?}}. The sums are the same for everybody: a minute's copy (src/cache.js nearby), which
 *  whoever just rated lets go of. me's own are asked each time, and never kept (votes: their rows, votesStmt's, read already). */
export async function ratings(env, me = null, votes = null) {
  const out = {};
  try {
    const [all, mine] = await Promise.all([
      nearby('stars', 60, async () => (await env.DB.prepare("SELECT item, votes, stars_sum FROM item_stars WHERE votes > 0 UNION ALL SELECT 'mod-' || id, votes, stars_sum FROM mods WHERE votes > 0 AND status = 'published'").all()).results, { lastGood: 600 }),
      votes ? { results: votes } : me ? votesStmt(env, me).all() : { results: [] },
    ]);
    for (const r of all) out[r.item] = { votes: r.votes, stars: average(r.votes, r.stars_sum) };
    for (const r of mine.results) (out[r.item] = out[r.item] || { votes: 0, stars: 0 }).mine = r.stars;
  } catch (e) {
    if (!missing(e)) throw e;                    // (a database without the tables yet: no stars)
  }
  return out;
}

export const votesStmt = (env, me) => env.DB.prepare("SELECT item, stars FROM item_votes WHERE steam_id = ?1 UNION ALL SELECT 'mod-' || mod_id, stars FROM mod_votes WHERE steam_id = ?1").bind(me.steam_id);

export async function rateApi(req, env, me, sameOrigin, now, { json, err }) {
  if (req.method !== 'POST') return err('not found', 404);
  if (!me) return err('sign in with Steam first', 401);
  if (me.banned) return err('this account is banned', 403);
  if (!sameOrigin) return err('not allowed', 403);
  const b = await req.json().catch(() => null) || {}, stars = Number(b.stars), item = String(b.item || '');
  if (!Number.isInteger(stars) || stars < 0 || stars > 5) return err('stars: 1 to 5');
  if (!rateable(item)) return err('no such stage or car', 404);
  const got = (await env.DB.batch([
    stars ? env.DB.prepare(`INSERT INTO item_votes (item, steam_id, stars, created) VALUES (?, ?, ?, ?)
        ON CONFLICT (item, steam_id) DO UPDATE SET stars = excluded.stars, created = excluded.created`).bind(item, me.steam_id, stars, now)
      : env.DB.prepare('DELETE FROM item_votes WHERE item = ? AND steam_id = ?').bind(item, me.steam_id),
    env.DB.prepare(`INSERT INTO item_stars (item, votes, stars_sum) SELECT ?1, COUNT(*), COALESCE(SUM(stars), 0) FROM item_votes WHERE item = ?1
        ON CONFLICT (item) DO UPDATE SET votes = excluded.votes, stars_sum = excluded.stars_sum`).bind(item),
    env.DB.prepare('SELECT votes, stars_sum FROM item_stars WHERE item = ?').bind(item),
  ]))[2].results[0];
  await dropNearby(['stars']);
  return json({ item, votes: got.votes, stars: average(got.votes, got.stars_sum), mine: stars });
}
