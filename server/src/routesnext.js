// Routes that change at a set time (22 Dec 2026: Neyte's Rallye du Touquet pack, whose new stages have the names of the old
// ones, a route's key): each waits in routes_next (migration 0103) and takes the place of the one in `routes` with the
// first cron run after its time, once (src/index.js scheduled, every 5 minutes).

const DEMO = 'Costa Brava Rally Tram Nord';

/** The routes whose time has come, moved into `routes`. */
export function routesDue(env, now) {
  // (the full Tossa de Mar over its demo, src/community.js TOSSA_FROM: the game's name for its place is another, so the events
  // still to come go over to it, and the demo's road stays for the past ones, out of the lists: its id is no stage's)
  const tossa = "EXISTS (SELECT 1 FROM routes_next WHERE track = 'Costa Brava Tram Nord' AND from_ms <= ?1)";
  const move = (table, col, start) => env.DB.prepare(`UPDATE ${table} SET ${col} = replace(${col}, '${DEMO}', 'Costa Brava Tram Nord')
      WHERE ${start} > ?1 AND ${col} LIKE '%${DEMO}%' AND ${tossa}`).bind(now);
  return env.DB.batch([
    move('league_events', 'stages', 'opens'),
    move('custom_events', 'spec', 'starts'),
    env.DB.prepare(`UPDATE routes SET stage_id = 'WrcgTossaNordDemo' WHERE track = '${DEMO}' AND ${tossa}`).bind(now),
    env.DB.prepare(`INSERT INTO routes (track, points, length, updated, stage_id, contributed_by)
      SELECT track, points, length, ?1, stage_id, contributed_by FROM routes_next WHERE from_ms <= ?1
      ON CONFLICT (track) DO UPDATE SET points = excluded.points, length = excluded.length, updated = excluded.updated,
        stage_id = excluded.stage_id, contributed_by = excluded.contributed_by`).bind(now),
    env.DB.prepare('DELETE FROM routes_next WHERE from_ms <= ?1').bind(now),
  ]);
}
