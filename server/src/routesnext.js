// Routes that change at a set time (22 Dec 2026: Neyte's Rallye du Touquet pack, whose new stages have the names of the old
// ones, a route's key): each waits in routes_next (migration 0103) and takes the place of the one in `routes` with the
// first cron run after its time, once (src/index.js scheduled, every 5 minutes).

import { GIVEN } from './community.js';
import { modsChanged } from './mods.js';

const DEMO = 'Costa Brava Rally Tram Nord';

/** The routes whose time has come, moved into `routes`. */
export async function routesDue(env, now) {
  // (the full Tossa de Mar over its demo, src/community.js TOSSA_FROM: the game's name for its place is another, so the events
  // still to come go over to it, and the demo's road stays for the past ones, out of the lists: its id is no stage's)
  const tossa = "EXISTS (SELECT 1 FROM routes_next WHERE track = 'Costa Brava Tram Nord' AND from_ms <= ?1)";
  const move = (table, col, start) => env.DB.prepare(`UPDATE ${table} SET ${col} = replace(${col}, '${DEMO}', 'Costa Brava Tram Nord')
      WHERE ${start} > ?1 AND ${col} LIKE '%${DEMO}%' AND ${tossa}`).bind(now);
  // (Semetín is ACR Launcher's from then on, src/community.js SEMETIN_FROM: its stars go with it. The files its times were driven with don't:
  // those are ours, of the old road)
  const sem = "EXISTS (SELECT 1 FROM routes_next WHERE track = 'Barum Czech Rally Zlín Tam' AND from_ms <= ?1)";
  const from = [...GIVEN][0], stars = (sql) => env.DB.prepare(`${sql} AND ${sem}`).bind(now, from[0], `pool-${from[1]}`);
  const done = await env.DB.batch([
    stars('INSERT OR IGNORE INTO item_votes (item, steam_id, stars, created) SELECT ?3, steam_id, stars, created FROM item_votes WHERE item = ?2'),
    stars('INSERT OR REPLACE INTO item_stars (item, votes, stars_sum) SELECT ?3, votes, stars_sum FROM item_stars WHERE item = ?2'),
    stars('DELETE FROM item_votes WHERE item = ?2 AND ?3 = ?3'),
    stars('DELETE FROM item_stars WHERE item = ?2 AND ?3 = ?3'),
    move('league_events', 'stages', 'opens'),
    move('custom_events', 'spec', 'starts'),
    env.DB.prepare(`UPDATE routes SET stage_id = 'WrcgTossaNordDemo' WHERE track = '${DEMO}' AND ${tossa}`).bind(now),
    env.DB.prepare(`INSERT INTO routes (track, points, length, updated, stage_id, contributed_by)
      SELECT track, points, length, ?1, stage_id, contributed_by FROM routes_next WHERE from_ms <= ?1
      ON CONFLICT (track) DO UPDATE SET points = excluded.points, length = excluded.length, updated = excluded.updated,
        stage_id = excluded.stage_id, contributed_by = excluded.contributed_by`).bind(now),
    env.DB.prepare('DELETE FROM routes_next WHERE from_ms <= ?1').bind(now),
  ]);
  if (done[done.length - 1].meta.changes) await modsChanged(env, now);         // (a stage that is the pool's now: on the lists at once)
  return done;
}
