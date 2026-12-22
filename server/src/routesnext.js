// Routes that change at a set time (22 Dec 2026: Neyte's Rallye du Touquet pack, whose new stages have the names of the old
// ones, a route's key): each waits in routes_next (migration 0103) and takes the place of the one in `routes` with the
// first cron run after its time, once (src/index.js scheduled, every 5 minutes).

/** The routes whose time has come, moved into `routes`. */
export function routesDue(env, now) {
  return env.DB.batch([
    env.DB.prepare(`INSERT INTO routes (track, points, length, updated, stage_id, contributed_by)
      SELECT track, points, length, ?1, stage_id, contributed_by FROM routes_next WHERE from_ms <= ?1
      ON CONFLICT (track) DO UPDATE SET points = excluded.points, length = excluded.length, updated = excluded.updated,
        stage_id = excluded.stage_id, contributed_by = excluded.contributed_by`).bind(now),
    env.DB.prepare('DELETE FROM routes_next WHERE from_ms <= ?1').bind(now),
  ]);
}
