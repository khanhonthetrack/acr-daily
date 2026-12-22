// CAREER's writes for many drivers at once (docs/career.md, The opening): every ranked driver has a career since 1 January
// 2027 (over a thousand), and a season's start and end write to all of them. A statement a driver is thousands in a cron
// run; here one takes its rows as a JSON list (json_each), so a whole championship is a handful, in one batch.

const chunks = (rows, n = 400) => Array.from({ length: Math.ceil(rows.length / n) }, (_, i) => rows.slice(i * n, (i + 1) * n));
const many = (env, sql, rows, binds = [], n = 400) => chunks(rows, n).map((c) => env.DB.prepare(sql).bind(JSON.stringify(c), ...binds));
const V = (k) => `value ->> '${k}'`;

/** Money in, once each (its ref). rows: [{sid, kind, amount, ref, note}] */
export const payMany = (env, season, rows, now) => many(env, `INSERT OR IGNORE INTO career_ledger (steam_id, season, kind, amount, ref, note, created)
  SELECT ${V('sid')}, ?2, ${V('kind')}, ${V('amount')}, ${V('ref')}, ${V('note')}, ?3 FROM json_each(?1)`,
rows.map((r) => ({ ...r, amount: Math.round(Math.abs(r.amount)) })), [season, now]);
/** News. rows: [{sid, kind, text, amount}] */
export const newsMany = (env, rows, now) => many(env, `INSERT INTO career_news (steam_id, at, kind, text, amount)
  SELECT ${V('sid')}, ?2, ${V('kind')}, ${V('text')}, ${V('amount')} FROM json_each(?1)`, rows, [now]);
/** Careers begun (those there already stay as they are). rows: [{sid, champ}] */
export const startMany = (env, rows, now) => many(env, `INSERT OR IGNORE INTO career_drivers (steam_id, champ, started, updated)
  SELECT ${V('sid')}, ${V('champ')}, ?2, ?2 FROM json_each(?1)`, rows, [now]);
/** Drivers in their championship's league, out of the career's others. rows: [{sid, league}]; leagueIds: the career's. */
export const joinMany = (env, rows, leagueIds, now) => [
  ...many(env, `DELETE FROM league_members WHERE league_id IN (SELECT value FROM json_each(?2)) AND steam_id IN (SELECT ${V('sid')} FROM json_each(?1))`,
    rows, [JSON.stringify(leagueIds)]),
  ...many(env, `INSERT OR IGNORE INTO league_members (league_id, steam_id, joined, role) SELECT ${V('league')}, ${V('sid')}, ?2, 'member' FROM json_each(?1)`,
    rows, [now])];
/** Drivers moved to another championship, their group dealt later. rows: [{sid, champ}] */
export const moveMany = (env, rows, now) => many(env, `UPDATE career_drivers SET champ = j.value ->> 'champ', promo = NULL, grp = NULL, updated = ?2
  FROM json_each(?1) AS j WHERE career_drivers.steam_id = j.value ->> 'sid'`, rows, [now]);
/** Groups and rivals. rows: [{sid, grp, rival, season}] */
export const groupMany = (env, rows) => many(env, `UPDATE career_drivers SET grp = j.value ->> 'grp', rival = j.value ->> 'rival', rival_season = j.value ->> 'season'
  FROM json_each(?1) AS j WHERE career_drivers.steam_id = j.value ->> 'sid'`, rows);
/** A season's final places. rows: [{sid, champ, pos, field, points, rounds, outcome, grp}] */
export const finalMany = (env, season, rows, now) => many(env, `INSERT OR REPLACE INTO career_seasons (season, steam_id, champ, pos, field, points, rounds, outcome, created, grp)
  SELECT ?2, ${V('sid')}, ${V('champ')}, ${V('pos')}, ${V('field')}, ${V('points')}, ${V('rounds')}, ${V('outcome')}, ?3, ${V('grp')} FROM json_each(?1)`, rows, [season, now]);
/** Interviews opened (once each: their ref). rows: [{sid, ref, season, title, questions, closes}] */
export const pressMany = (env, rows, now) => many(env, `INSERT OR IGNORE INTO career_press (steam_id, ref, kind, season, title, questions, opened, closes)
  SELECT ${V('sid')}, ${V('ref')}, 'media', ${V('season')}, ${V('title')}, ${V('questions')}, ?2, ${V('closes')} FROM json_each(?1)`, rows, [now], 200);
