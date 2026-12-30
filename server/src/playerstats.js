// ACR Daily in numbers, for COMMUNITY's Stats (/stats, src/onlinepage.js; the user, 30 Dec 2026: "Also give stats like how many accounts
// players in total, what countries etc."). Totals only, no names. The countries are the flags drivers picked or the game gave; most have none.

const WEEK = 7 * 86400000, DAY = 86400000;

/** GET /api/numbers -> {players, newWeek, drivers, driversWeek, stages, hours, teams, flags (players with one),
 *  countries: [[code, players]] (most first; the UK's nations as one), growth: [[day (noon UTC, ms), players by then]]} */
export async function playerStats(env, now) {
  const p = (sql, ...b) => env.DB.prepare(sql).bind(...b);
  const [acc, drove, done, teams, flags, days] = await env.DB.batch([
    p('SELECT COUNT(*) AS n, COALESCE(SUM(created >= ?), 0) AS w FROM players WHERE banned = 0', now - WEEK),
    // (each driver once, with their last finish: a daily, a time trial, an event)
    p(`SELECT COUNT(*) AS n, COALESCE(SUM(last >= ?), 0) AS w FROM (SELECT steam_id, MAX(last) AS last FROM (
        SELECT steam_id, MAX(created) AS last FROM runs WHERE status = 'finished' GROUP BY steam_id
        UNION ALL SELECT steam_id, MAX(created) FROM tt_runs WHERE status = 'finished' GROUP BY steam_id
        UNION ALL SELECT steam_id, MAX(created) FROM league_stage_times WHERE retired IS NULL AND time_ms > 0 GROUP BY steam_id) GROUP BY steam_id)`, now - WEEK),
    p(`SELECT SUM(n) AS n, SUM(ms) AS ms FROM (
        SELECT COUNT(*) AS n, SUM(clock_ms) AS ms FROM runs WHERE status = 'finished'
        UNION ALL SELECT COUNT(*), SUM(clock_ms) FROM tt_runs WHERE status = 'finished'
        UNION ALL SELECT COUNT(*), SUM(time_ms) FROM league_stage_times WHERE retired IS NULL AND time_ms > 0)`),
    p('SELECT COUNT(*) AS n FROM teams'),
    p(`SELECT substr(country, 1, 2) AS c, COUNT(*) AS n FROM players WHERE banned = 0 AND country <> '' GROUP BY c ORDER BY n DESC, c`),
    p('SELECT CAST(created / ?1 AS INTEGER) AS d, COUNT(*) AS n FROM players WHERE banned = 0 GROUP BY d ORDER BY d', DAY),
  ]);
  const a = acc.results[0], d = drove.results[0], s = done.results[0], c = flags.results;
  // (every day, the ones nobody came on too)
  const by = new Map(days.results.map((x) => [x.d, x.n])), growth = [], today = Math.floor(now / DAY);
  let sum = 0;
  for (let k = by.size ? days.results[0].d : today + 1; k <= today; k++) growth.push([k * DAY + DAY / 2, sum += by.get(k) || 0]);
  return { players: a.n, newWeek: a.w, drivers: d.n, driversWeek: d.w, stages: s.n || 0, hours: Math.round((s.ms || 0) / 3600000), teams: teams.results[0].n,
    flags: c.reduce((n, x) => n + x.n, 0), countries: c.map((x) => [x.c, x.n]),
    growth };
}
