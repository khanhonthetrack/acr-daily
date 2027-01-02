// A season's team budget (the ProTeam championship idea, 4 Dec 2026): every team of the league starts the season with
// the same credits (league_seasons.budget {start, fee, perMin}). Each car's entry in one of the season's events is paid
// from its team's credits as SS1 starts (no credits left for it: no start), and the repairs at the event's service
// parks by the minute the game's mechanics spend on them. A team that spends too much early, or keeps damaging its
// cars, enters fewer cars later, or none.
// The game's own service park offers only the repairs the team can still pay for: the app gives the game mod the
// minutes the team's credits buy as the park's repair time (drive.lua service_budget: the game hides every repair that
// doesn't fit, probed 4 Dec 2026), then tells the server how long the repairs took (POST /api/events/:id/repairs).
// The league's staff can give credits or take them (a grant, a fine: POST /api/seasons/:id/budget), each with a reason
// everyone sees. These are the championship's own credits, never ACR Daily's credits (src/credits.js).
//
//   league_budget: one row per entry paid, service paid, and the staff's grants and fines (credits: + in, - out)

import { text, LIMITS } from './leagues.js';

export const BUDGET = {
  start: [100, 10000000],       // each team's credits at the season's start
  fee: [0, 1000000],            // a car's entry in one event
  perMin: [0, 100000],          // a minute of repairs at a service park (0: repairs are free)
  adjust: 10000000,             // a staff grant / fine, at most
  ledger: 300,                  // ledger rows shown on the league page (the newest)
  repairS: 4 * 3600,            // one service's repair time, at most (the game's longest park is an hour; penalties on top)
};

/** A season's budget from its form: -> {value: {start, fee, perMin} | null (none)} or {error}. */
export function checkBudget(b) {
  if (!b || b.off || b.start == null || b.start === '') return { value: null };
  const n = (v, d) => (v == null || v === '' ? d : Number(v));
  const start = n(b.start), fee = n(b.fee, 0), perMin = n(b.perMin, 0);
  if (!Number.isInteger(start) || start < BUDGET.start[0] || start > BUDGET.start[1]) {
    return { error: `each team's credits at the start: ${BUDGET.start[0]} to ${BUDGET.start[1].toLocaleString('en')}` };
  }
  if (!Number.isInteger(fee) || fee < BUDGET.fee[0] || fee > BUDGET.fee[1]) return { error: `a car's entry fee: 0 to ${BUDGET.fee[1].toLocaleString('en')} credits` };
  if (!Number.isInteger(perMin) || perMin < BUDGET.perMin[0] || perMin > BUDGET.perMin[1]) {
    return { error: `a minute of repairs: 0 to ${BUDGET.perMin[1].toLocaleString('en')} credits` };
  }
  return { value: { start, fee, perMin } };
}

/** A season's budget from its form (create or edit): -> {value: JSON | null, keep: true (not in the form)} or {error}. */
export function seasonBudgetField(b) {
  if (!b || !('budget' in b)) return { keep: true };
  const c = checkBudget(b.budget);
  return c.error ? c : { value: c.value ? JSON.stringify(c.value) : null };
}

export const budgetOf = (s) => {
  if (!s || !s.budget) return null;
  try { return JSON.parse(s.budget); } catch { return null; }
};

const cr = (n) => `${Math.round(n).toLocaleString('en')} credits`;

/** A season's budget in words (the website). */
export function describeBudget(b) {
  if (!b) return '';
  const parts = [`Each team starts the season with ${cr(b.start)}.`];
  parts.push(b.fee ? `A car's entry in an event costs ${cr(b.fee)}, paid as its SS1 starts: a team without the credits can't enter another car.`
    : 'Entries are free.');
  parts.push(b.perMin ? `Repairs at the service parks cost ${cr(b.perMin)} a minute; the game offers only the repairs the team can still pay for.`
    : 'Repairs are free.');
  return parts.join(' ');
}

/** The repair minutes a team's credits buy at a service park: null when repairs are free (the park's own time). */
export function serviceMinutes(balance, perMin) {
  if (!perMin) return null;
  return Math.max(0, Math.floor(balance / perMin));
}

/** What `seconds` of repairs cost (to the credit, rounded). */
export const repairCost = (seconds, perMin) => Math.round(Math.max(0, seconds) * (perMin || 0) / 60);

/** Each team's credits in a season: Map teamId -> {balance, entries (paid, how many), entryCredits, repairCredits,
 *  repairSeconds, adjust}. teams: the league's team ids (every one listed, those with no row too). */
export async function teamBalances(env, season, budget, teams = []) {
  const { results } = await env.DB.prepare(`SELECT team_id, kind, SUM(credits) AS credits, COUNT(*) AS n, SUM(COALESCE(seconds, 0)) AS seconds
    FROM league_budget WHERE season_id = ? GROUP BY team_id, kind`).bind(season.id).all();
  const out = new Map();
  const of = (id) => {
    if (!out.has(id)) out.set(id, { balance: budget.start, entries: 0, entryCredits: 0, repairCredits: 0, repairSeconds: 0, adjust: 0 });
    return out.get(id);
  };
  for (const id of teams) of(id);
  for (const r of results) {
    const t = of(r.team_id);
    t.balance += r.credits || 0;
    if (r.kind === 'entry') { t.entries += r.n; t.entryCredits += -(r.credits || 0); }
    if (r.kind === 'repair') { t.repairCredits += -(r.credits || 0); t.repairSeconds += r.seconds || 0; }
    if (r.kind === 'adjust') t.adjust += r.credits || 0;
  }
  return out;
}

/** One team's credits now (a single number). */
export async function teamBalance(env, season, budget, teamId) {
  const r = await env.DB.prepare('SELECT COALESCE(SUM(credits), 0) AS s FROM league_budget WHERE season_id = ? AND team_id = ?')
    .bind(season.id, teamId).first();
  return budget.start + ((r && r.s) || 0);
}

/** The league team a driver drives for now (src/leagueteams.js: the league's own, or ACR Daily's team's row), or null. */
export async function teamIdOf(env, l, sid) {
  const s = l && l.teams ? JSON.parse(l.teams) : null;
  if (!s) return null;
  if (s.source === 'site') {
    const r = await env.DB.prepare(`SELECT lt.id FROM league_teams lt JOIN team_members m ON m.team_id = lt.site_team
      WHERE lt.league_id = ? AND m.steam_id = ?`).bind(l.id, sid).first();
    return r ? r.id : null;
  }
  const r = await env.DB.prepare('SELECT team_id FROM league_members WHERE league_id = ? AND steam_id = ?').bind(l.id, sid).first();
  return r && r.team_id != null ? r.team_id : null;
}

/** The season and its budget of an event, or null (no season, no budget, not a championship's event). */
export async function eventBudget(env, ev, l) {
  if (!ev.season_id || !l || l.kind !== 'league') return null;
  const season = await env.DB.prepare('SELECT * FROM league_seasons WHERE id = ?').bind(ev.season_id).first();
  const budget = budgetOf(season);
  return budget ? { season, budget } : null;
}

/** The statement paying a car's entry (before the entry's INSERT, in its batch): written only while the team has the
 *  credits for it (two of its drivers starting at once can't both take the last of them) and only once. */
export const entryFeeStmt = (env, season, budget, teamId, ev, sid, now) => env.DB.prepare(`INSERT OR IGNORE INTO league_budget
    (season_id, team_id, kind, credits, event_id, steam_id, stage_no, created)
  SELECT ?1, ?2, 'entry', ?3, ?4, ?5, -1, ?6
  WHERE ?7 + COALESCE((SELECT SUM(credits) FROM league_budget WHERE season_id = ?1 AND team_id = ?2), 0) >= ?8`)
  .bind(season.id, teamId, -budget.fee, ev.id, sid, now, budget.start, budget.fee);

/** The condition (SQL, appended with AND to the entry's INSERT ... SELECT) that its fee was paid: binds [eventId, sid]. */
export const PAID_SQL = `EXISTS (SELECT 1 FROM league_budget WHERE event_id = ? AND steam_id = ? AND kind = 'entry')`;

/** Why a driver can't enter the event (a team's budget), or null. */
export function refusal(teamId, balance, budget) {
  if (teamId == null) return 'this championship\'s entries are paid from a team\'s budget: join one of the league\'s teams first';
  if (balance < budget.fee) return `your team can't pay another car's entry: ${cr(Math.max(0, balance))} left, an entry is ${cr(budget.fee)}`;
  return null;
}

/** What the app gets with an event of a season with a budget, for the driver: {teamId, team, balance, fee, perMin,
 *  minutes (null: repairs free), paid (this entry's fee), canEnter, why}. */
export async function budgetForApp(env, l, ev, entry, sid, eb = null) {
  eb = eb || await eventBudget(env, ev, l);
  if (!eb) return null;
  const { season, budget } = eb;
  const teamId = entry && entry.team_id != null ? entry.team_id : await teamIdOf(env, l, sid);
  const team = teamId != null ? await env.DB.prepare('SELECT lt.id, COALESCE(t.name, lt.name) AS name, COALESCE(t.tag, lt.tag) AS tag FROM league_teams lt LEFT JOIN teams t ON t.id = lt.site_team WHERE lt.id = ?')
    .bind(teamId).first() : null;
  const balance = teamId != null ? await teamBalance(env, season, budget, teamId) : 0;
  const paid = !!entry && !!(await env.DB.prepare(`SELECT 1 AS x FROM league_budget WHERE event_id = ? AND steam_id = ? AND kind = 'entry'`)
    .bind(ev.id, sid).first());
  return shown(eb, entry, { teamId, team, balance, paid });
}
function shown({ season, budget }, entry, { teamId, team, balance, paid }) {
  const why = entry ? null : refusal(teamId, balance, budget);
  return { seasonId: season.id, teamId, team: team ? { id: team.id, name: team.name, tag: team.tag || null } : null, balance,
    fee: budget.fee, perMin: budget.perMin, minutes: serviceMinutes(balance, budget.perMin), paid, canEnter: !why, why };
}
/** The same for all of a driver's events in seasons with a budget (evs: their rows, league_teams their league's teams), whose questions (askAll's:
 *  dbmeter.js) are four however many events there are. budgetIn: one event's, from the answer. */
export const budgetAsks = (env, sid, evs) => {
  if (!evs.length) return {};
  const of = (k) => JSON.stringify([...new Set(evs.map((ev) => ev[k]))]);
  return {
    budgetMine: env.DB.prepare(`SELECT league_id, team_id, 'league' AS source FROM league_members WHERE steam_id = ?1 AND league_id IN (SELECT value FROM json_each(?2))
      UNION ALL SELECT lt.league_id, lt.id, 'site' FROM league_teams lt JOIN team_members m ON m.team_id = lt.site_team
        WHERE m.steam_id = ?1 AND lt.league_id IN (SELECT value FROM json_each(?2))`).bind(sid, of('league_id')),
    budgetTeams: env.DB.prepare(`SELECT lt.id, COALESCE(t.name, lt.name) AS name, COALESCE(t.tag, lt.tag) AS tag FROM league_teams lt LEFT JOIN teams t ON t.id = lt.site_team
      WHERE lt.league_id IN (SELECT value FROM json_each(?))`).bind(of('league_id')),
    budgetSpent: env.DB.prepare(`SELECT season_id, team_id, SUM(credits) AS s FROM league_budget WHERE season_id IN (SELECT value FROM json_each(?))
      GROUP BY season_id, team_id`).bind(of('season_id')),
    // (both words on its kind: the index league_budget_once is used only when asked for in its own)
    budgetPaid: env.DB.prepare(`SELECT event_id FROM league_budget WHERE steam_id = ? AND kind = 'entry' AND kind IN ('entry', 'repair')
      AND event_id IN (SELECT value FROM json_each(?))`).bind(sid, of('id')),
  };
};
export function budgetIn({ budgetMine, budgetTeams, budgetSpent, budgetPaid }, ev, entry, eb) {
  const s = ev.league_teams ? JSON.parse(ev.league_teams) : null;
  const mine = s && budgetMine.find((r) => r.league_id === ev.league_id && (r.source === 'site') === (s.source === 'site'));
  const teamId = entry && entry.team_id != null ? entry.team_id : mine ? mine.team_id : null;
  const spent = budgetSpent.find((r) => r.season_id === eb.season.id && r.team_id === teamId);
  return shown(eb, entry, { teamId, team: budgetTeams.find((t) => t.id === teamId) || null,
    balance: teamId != null ? eb.budget.start + (spent ? spent.s : 0) : 0, paid: !!entry && budgetPaid.some((r) => r.event_id === ev.id) });
}

/** POST /api/events/:id/repairs {no, seconds}: the repairs at the service park before stage `no` (0 = SS1), as the
 *  game mod read them, paid from the entry's team. Once per service (the same one sent again: nothing more). */
export async function chargeRepairs(env, ev, l, entry, b, nStages, now, { json, err }) {
  const eb = await eventBudget(env, ev, l);
  if (!eb) return json({ charged: 0, budget: null });
  const no = Math.round(+b.no), seconds = Math.round(+b.seconds);
  if (!(no >= 0 && no < nStages)) return err('which stage?');
  if (!(seconds >= 0 && seconds <= BUDGET.repairS)) return err('how long?');
  if (entry.team_id == null) return json({ charged: 0, budget: await budgetForApp(env, l, ev, entry, entry.steam_id, eb) });
  const credits = repairCost(seconds, eb.budget.perMin);
  if (seconds > 0) {
    await env.DB.prepare(`INSERT OR IGNORE INTO league_budget (season_id, team_id, kind, credits, event_id, steam_id, stage_no, seconds, created)
      VALUES (?, ?, 'repair', ?, ?, ?, ?, ?, ?)`).bind(eb.season.id, entry.team_id, -credits, ev.id, entry.steam_id, no, seconds, now).run();
  }
  return json({ charged: credits, budget: await budgetForApp(env, l, ev, entry, entry.steam_id, eb) });
}

/** POST /api/seasons/:id/budget (the staff): {teamId, credits, reason} (credits given; negative: a fine), or {remove: id}
 *  (a grant or fine taken back; a paid entry or repair is not). */
export async function seasonBudgetAdjust(env, s, me, b, now, { json, err }) {
  if (!budgetOf(s)) return err('this season has no team budget', 409);
  if (b.remove != null) {
    const r = await env.DB.prepare(`DELETE FROM league_budget WHERE id = ? AND season_id = ? AND kind = 'adjust'`).bind(Math.round(+b.remove), s.id).run();
    return r.meta.changes ? json({ removed: true }) : err('no such grant or fine', 404);
  }
  const t = await env.DB.prepare('SELECT id FROM league_teams WHERE id = ? AND league_id = ?').bind(Math.round(+b.teamId) || 0, s.league_id).first();
  if (!t) return err('no such team in this league', 404);
  const credits = Number(b.credits);
  if (!Number.isInteger(credits) || !credits || Math.abs(credits) > BUDGET.adjust) {
    return err(`the credits: 1 to ${BUDGET.adjust.toLocaleString('en')} (negative: taken away)`);
  }
  const reason = text(b.reason, LIMITS.reason);
  if (reason.length < 3) return err('give a reason: everyone sees it');
  const r = await env.DB.prepare(`INSERT INTO league_budget (season_id, team_id, kind, credits, reason, by, created)
    VALUES (?, ?, 'adjust', ?, ?, ?, ?)`).bind(s.id, t.id, credits, reason, me.steam_id, now).run();
  return json({ id: r.meta.last_row_id });
}

/** A season's budget for the league page: {rules, about, teams: [{id, name, tag, color, balance, entries, entryCredits,
 *  repairCredits, repairMinutes, adjust}], ledger: [{id, teamId, kind, credits, eventId, event, steamId, name, stage,
 *  minutes, reason, by, at}]} (the newest first), or null. teams: the league's teams (leagueTeamData). */
export async function seasonBudgetOut(env, season, teams, eventNames) {
  const budget = budgetOf(season);
  if (!budget) return null;
  const bal = await teamBalances(env, season, budget, teams.map((t) => t.id));
  const { results } = await env.DB.prepare(`SELECT b.*, p.name AS driver_name, q.name AS by_name FROM league_budget b
      LEFT JOIN players p ON p.steam_id = b.steam_id LEFT JOIN players q ON q.steam_id = b.by
    WHERE b.season_id = ? ORDER BY b.created DESC, b.id DESC LIMIT ?`).bind(season.id, BUDGET.ledger).all();
  return {
    rules: budget, about: describeBudget(budget),
    teams: teams.map((t) => {
      const x = bal.get(t.id);
      return { id: t.id, name: t.name, tag: t.tag || null, color: t.color || null, balance: x.balance, entries: x.entries,
        entryCredits: x.entryCredits, repairCredits: x.repairCredits, repairMinutes: Math.round(x.repairSeconds / 6) / 10, adjust: x.adjust };
    }).sort((a, b) => b.balance - a.balance || a.name.localeCompare(b.name)),
    ledger: results.map((r) => ({ id: r.id, teamId: r.team_id, kind: r.kind, credits: r.credits, eventId: r.event_id || null,
      event: r.event_id ? eventNames.get(r.event_id) || null : null, steamId: r.steam_id || null, name: r.steam_id ? r.driver_name || 'Driver' : null,
      stage: r.kind === 'repair' ? r.stage_no + 1 : null, minutes: r.seconds != null ? Math.round(r.seconds / 6) / 10 : null,
      reason: r.reason || null, by: r.by ? r.by_name || 'a steward' : null, at: r.created })),
  };
}
