// Two kinds of account (docs/party-mode.md): a Steam one, whose id is its Steam id, and one signed in by email only
// (src/emaillogin.js), whose id is our own: 17 digits too, so every table, address and check that holds a Steam id holds
// it, but starting with 1 (Steam's start with 7656119).
//
// Anyone can make several email accounts, so they count everywhere but where a second account would pay: not rated
// (src/rating.js leaves them out of the field: they would hand rating to everyone above them), no stakes and no entry
// fees (1V1s, SS2, TT2, cups). LINK STEAM makes them a Steam account, with everything they have.

export const isSteamId = (id) => /^7656119\d{10}$/.test(String(id || ''));
export const isEmailId = (id) => /^1\d{16}$/.test(String(id || ''));

/** What an email-only driver is told where a stake or a fee is asked for. */
export const NEEDS_STEAM = 'link your Steam account first (your driver page): stakes and entry fees need one';

/** A new email account's id. */
export function newEmailId() {
  const b = new Uint8Array(16);
  crypto.getRandomValues(b);
  return '1' + [...b].map((x) => x % 10).join('');
}

// ------------------------------------------------------------------ an email account becoming a Steam one
// Every place a driver's id is kept. test/emaillogin.test.mjs checks the list against schema.sql: a new table with a
// steam_id column fails it until it is here.

/** Tables with a steam_id of their own: moved; where the Steam account has that row already (the same day, the same
 *  event), its own stays and the email account's goes. */
export const BY_ID = ['live', 'attempts', 'league_members', 'league_bans', 'league_applications', 'event_reveals', 'event_ignored',
  'league_entries', 'league_decisions', 'league_stage_times', 'league_penalties', 'shop_owned', 'looks', 'blocks', 'cup_entries',
  'player_avatars', 'team_members', 'daily_results', 'ratings', 'rating_history', 'rank_ratings', 'rank_history', 'achievements', 'event_live', 'tt_runs', 'tt_entries', 'tt_live',
  'bug_reports', 'comments', 'comment_voice', 'liveries', 'livery_votes', 'livery_flags', 'voided_runs', 'live_signups', 'live_slots',
  'live_chat', 'league_nominations', 'league_budget', 'team_lineups', 'team_cup_roster', 'copilot_tries', 'casual_members', 'replay_keys',
  'replay_runs', 'replay_files', 'replay_requests', 'setups', 'setup_votes', 'hc_runs', 'twitch_links', 'stage_votes', 'lc_runs',
  'career_drivers', 'career_ledger', 'career_cars', 'career_bids', 'career_contracts', 'career_results', 'career_seasons', 'career_news',
  'career_goals', 'career_packs', 'career_perks', 'career_press', 'career_watch', 'career_alerts', 'calendar_feeds', 'wrs_awards', 'emails', 'sessions', 'wagers', 'party_seats', 'roam_scores'];
/** Handled on their own below (runs: a day's first run counts; credits never move to an account that has some). */
export const APART = ['players', 'runs', 'credits', 'credit_ledger', 'logins', 'qr_logins'];
/** The other columns that hold a driver's id. */
export const COLUMNS = [['reports', 'who'], ['leagues', 'owner'], ['league_bans', 'by'], ['league_applications', 'by'], ['league_entries', 'dsq_by'],
  ['league_decisions', 'by'], ['league_penalties', 'by'], ['messages', 'to_id'], ['messages', 'from_id'], ['blocks', 'blocked'],
  ['message_reports', 'by'], ['h2h', 'challenger'], ['h2h', 'opponent'], ['h2h', 'winner'], ['cups', 'owner'], ['cup_matches', 'a'],
  ['cup_matches', 'b'], ['cup_matches', 'winner'], ['teams', 'captain'], ['live_signups', 'partner'], ['custom_events', 'owner'],
  ['league_teams', 'manager'], ['league_nominations', 'by'], ['league_team_penalties', 'by'], ['league_budget', 'by'], ['team_h2h', 'by'],
  ['team_h2h', 'answered_by'], ['team_lineups', 'by'], ['team_cups', 'owner'], ['team_cup_entries', 'by'], ['copilot_lobbies', 'host'],
  ['copilot_lobbies', 'guest'], ['copilot_runs', 'driver'], ['copilot_runs', 'codriver'], ['casual_lobbies', 'host'],
  ['casual_signals', 'from_id'], ['casual_signals', 'to_id'], ['replay_requests', 'by'], ['career_auctions', 'seller'],
  ['career_auctions', 'top_sid'], ['career_drivers', 'rival'], ['career_goals', 'rival'], ['parties', 'host']];

/** The email account `from` becomes the Steam account `to` (prof: {name, avatar} as Steam has them). A Steam account new
 *  here: it is the email account, whole. One that is here already: it gets what it has no row of its own for; not the
 *  credits (spare accounts would collect the daily bonuses for one driver). */
export async function linkSteam(env, from, to, prof, now) {
  if (!isEmailId(from) || !isSteamId(to)) throw new TypeError('linkSteam: an email account and a Steam one');
  const had = !!(await env.DB.prepare('SELECT 1 AS x FROM players WHERE steam_id = ?').bind(to).first());
  const q = (sql, ...a) => env.DB.prepare(sql).bind(...a);
  await env.DB.batch([
    ...(had ? [] : [q(`UPDATE players SET steam_id = ?1, steam_name = ?3, steam_avatar = ?4, name = COALESCE(custom_name, ?3),
      avatar = CASE WHEN avatar_set IS NOT NULL THEN avatar ELSE ?4 END WHERE steam_id = ?2`, to, from, prof.name, prof.avatar || null)]),
    // (a daily driven on both: the Steam account's own counts; asked before the attempts move)
    q(`UPDATE runs SET steam_id = ?1 WHERE steam_id = ?2 AND NOT EXISTS (SELECT 1 FROM attempts a WHERE a.steam_id = ?1 AND a.date = runs.date AND a.slot = runs.slot)
      AND NOT EXISTS (SELECT 1 FROM runs r WHERE r.steam_id = ?1 AND r.date = runs.date AND r.slot = runs.slot)`, to, from),
    q('DELETE FROM runs WHERE steam_id = ?', from),
    ...BY_ID.flatMap((t) => [q(`UPDATE OR IGNORE ${t} SET steam_id = ?1 WHERE steam_id = ?2`, to, from), q(`DELETE FROM ${t} WHERE steam_id = ?`, from)]),
    ...COLUMNS.map(([t, c]) => q(`UPDATE OR IGNORE ${t} SET ${c} = ?1 WHERE ${c} = ?2`, to, from)),
    q(`UPDATE league_events SET only_ids = REPLACE(only_ids, ?2, ?1) WHERE only_ids LIKE '%' || ?2 || '%'`, to, from),
    ...(had ? ['credits', 'credit_ledger', 'players'].map((t) => q(`DELETE FROM ${t} WHERE steam_id = ?`, from))
      : ['credits', 'credit_ledger'].map((t) => q(`UPDATE ${t} SET steam_id = ?1 WHERE steam_id = ?2`, to, from))),
  ]);
  return { had };
}

/** An email account deleted at its driver's word: the address, the sign-ins, the messages and what they set go; their
 *  results stay on the boards under a name that says nothing, or everyone else's places would change. */
export async function deleteEmailAccount(env, id, now) {
  if (!isEmailId(id)) throw new TypeError('deleteEmailAccount: an email account');
  const q = (sql, ...a) => env.DB.prepare(sql).bind(...a);
  await env.DB.batch([
    q('DELETE FROM email_logins WHERE key IN (SELECT key FROM emails WHERE steam_id = ?)', id),
    ...['emails', 'sessions', 'player_avatars', 'calendar_feeds', 'twitch_links', 'looks', 'comment_voice', 'team_members'].map((t) => q(`DELETE FROM ${t} WHERE steam_id = ?`, id)),
    q('DELETE FROM messages WHERE to_id = ?1 OR from_id = ?1', id),
    q('DELETE FROM blocks WHERE steam_id = ?1 OR blocked = ?1', id),
    q(`UPDATE players SET name = ?1, steam_name = ?1, custom_name = NULL, name_key = NULL, avatar = NULL, steam_avatar = NULL, avatar_set = NULL,
      country = NULL, country_set = ?3 WHERE steam_id = ?2`, `Deleted driver ${id.slice(-5)}`, id, now)]);
}
