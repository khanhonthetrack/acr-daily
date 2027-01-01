// The daily results of chosen teams on Discord:
// - /results teams:EXR VBR day:Yesterday shows the two dailies' timing sheets with those teams' drivers alone, their places those of the whole
//   field. The teams are kept for the member: /results by itself shows them again. Nobody named yet: every driver, as in #live-timing.
// - /results-channel teams:EXR VBR (Manage Channels) has the bot post each day's final results of those teams in that channel, once the day is
//   settled (01:05 UTC); stop:True ends it. A day none of them drove is left out.
// Both are global commands: they work in every Discord server the bot is in (GET /discord/bot adds it). Data: discord_teams (migration 0133).

import { teamsMessage } from './discord.js';
import { tmPlain } from './tmtext.js';

const COMMAND = 2, MESSAGE = 4, DEFERRED = 5, EPHEMERAL = 1 << 6;
const MANAGE_CHANNELS = 1n << 4n, VIEW_CHANNEL = 1n << 10n, SEND_MESSAGES = 1n << 11n, EMBED_LINKS = 1n << 14n;
export const TEAMS_MAX = 10;
const CHANNELS_A_RUN = 10;                // posts in one run of the cron; the rest with the next one, 5 minutes later

const TEAMS_OPTION = { type: 3, name: 'teams', max_length: 100 };
/** The commands, as registered with Discord (src/discordrsvp.js syncCommands). contexts 0: in a server, not in direct messages. */
export const TEAM_COMMANDS = [
  { name: 'results', type: 1, contexts: [0], integration_types: [0], description: 'Daily results of the teams you follow',
    options: [
      { ...TEAMS_OPTION, description: `Up to ${TEAMS_MAX} team tags, for example: EXR VBR GFX 0BAD. Kept for the next time.` },
      { type: 3, name: 'day', description: 'Today, if not given', choices: [{ name: 'Today', value: 'today' }, { name: 'Yesterday', value: 'yesterday' }] },
      { type: 5, name: 'private', description: 'Only you see the answer' },
    ] },
  { name: 'results-channel', type: 1, contexts: [0], integration_types: [0], description: 'Post the daily results of chosen teams in this channel every day',
    default_member_permissions: MANAGE_CHANNELS.toString(),
    options: [
      { ...TEAMS_OPTION, description: `Up to ${TEAMS_MAX} team tags, for example: EXR VBR GFX 0BAD` },
      { type: 5, name: 'stop', description: 'End the daily post in this channel' },
    ] },
];

/** The table (as migration 0133), made by the server itself before the commands are registered. */
export const TEAM_TABLES = [
  `CREATE TABLE IF NOT EXISTS discord_teams (scope TEXT NOT NULL, id TEXT NOT NULL, guild_id TEXT NOT NULL DEFAULT '', teams TEXT NOT NULL,
    posted TEXT, created_by TEXT NOT NULL DEFAULT '', updated INTEGER NOT NULL, PRIMARY KEY (scope, id))`,
];

/** The address that adds the bot to a server: View Channel, Send Messages and Embed Links, and the commands. */
export const addBotUrl = (appId) => (/^\d{17,20}$/.test(appId || '')
  ? `https://discord.com/oauth2/authorize?client_id=${appId}&scope=bot+applications.commands&permissions=${VIEW_CHANNEL | SEND_MESSAGES | EMBED_LINKS}` : null);

/** What was typed -> the tags in it, in capitals, each once: "EXR, VBR", "[exr] [vbr]", "only EXR and VBR". */
export function tagsIn(text) {
  const words = String(text || '').toUpperCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean);
  return [...new Set(words)];
}
const FILLERS = new Set(['AND', 'ONLY', 'TEAM', 'TEAMS']);   // (left out unless a team has that tag)
/** Letters and digits that look the same by a driver's name read as one: 0BAD's own captain typed OBAD (2 Jan 2027). */
const alike = (tag) => tag.toUpperCase().replace(/O/g, '0').replace(/[IL]/g, '1');
const ALIKE_SQL = "REPLACE(REPLACE(REPLACE(tag_key, 'O', '0'), 'I', '1'), 'L', '1')";

/** The teams behind what was typed: {teams: [{id, tag}]} in the order typed, or {error}. A tag nobody has: the one team whose tag looks the
 *  same, or the team of that whole name; its $ colour codes, as a captain pastes them from the team's page, are taken off first.
 *  byTags(tags) -> [{id, tag, tag_key}]; near(alike tags, names) -> [{id, tag, tag_key, name}]. */
async function teamsFor(typed, { byTags, near }) {
  const text = /\$/.test(typed) ? tmPlain(String(typed)) : String(typed), tags = tagsIn(text);
  if (!tags.length) return { error: 'Please name at least one team by its tag, for example `EXR VBR GFX`.' };
  if (tags.length > 40) return { error: `Please name ${TEAMS_MAX} teams at most.` };
  const found = new Map((await byTags(tags)).map((t) => [t.tag_key, t]));
  let missing = tags.filter((t) => !found.has(t) && !FILLERS.has(t));
  if (missing.length) {
    const pieces = text.split(/[,;\n]/).map((x) => x.trim()).filter(Boolean), others = await near(missing.map(alike), pieces);
    for (const p of pieces) {
      const named = others.filter((t) => t.name.toLowerCase() === p.toLowerCase()), words = tagsIn(p);
      if (named.length === 1 && words.some((w) => missing.includes(w))) for (const w of words) found.set(w, named[0]);
    }
    for (const t of missing) {
      const same = others.filter((x) => alike(x.tag_key) === alike(t));
      if (!found.has(t) && same.length === 1) found.set(t, same[0]);
    }
    missing = missing.filter((t) => !found.has(t));
  }
  if (missing.length || !found.size) {
    return { error: `No team has the tag ${(missing.length ? missing : tags).slice(0, TEAMS_MAX).map((t) => `\`${t.slice(0, 20)}\``).join(', ')}. ` +
      'Please use the tag shown in front of the drivers\' names.' };
  }
  const teams = [...new Map(tags.filter((t) => found.has(t)).map((t) => [found.get(t).id, { id: found.get(t).id, tag: found.get(t).tag }])).values()];
  return teams.length > TEAMS_MAX ? { error: `Please name ${TEAMS_MAX} teams at most.` } : { teams };
}

const list = (teams) => teams.map((t) => `**${t.tag}**`).join(', ');
const quiet = (content) => ({ response: { type: MESSAGE, data: { content, flags: EPHEMERAL, allowed_mentions: { parse: [] } } } });

/**
 * A call of one of the two commands (signed by Discord) -> {response, after?}; null: it is another one's.
 * store: teamStore() below; results(day, teams) -> the message; days: {today, yesterday}, settled: the last day whose results are final;
 * edit(appId, token, msg) -> {ok, status}.
 * /results answers "thinking" at once and the sheets follow: Discord waits 3 seconds, a busy database can take longer.
 */
export async function handleTeamCommand(it, { store, results, edit, days, settled, now = Date.now() }) {
  if (it.type !== COMMAND || !it.data || !TEAM_COMMANDS.some((c) => c.name === it.data.name)) return null;
  const opt = Object.fromEntries((it.data.options || []).map((o) => [o.name, o.value]));
  const user = String(((it.member && it.member.user) || it.user || {}).id || '');
  const channel = String(it.channel_id || (it.channel && it.channel.id) || '');
  if (!it.guild_id || !user || !channel) return quiet('Please use this command in a channel of a server.');
  try {
    return it.data.name === 'results' ? await showResults() : await setChannel();
  } catch (e) {
    console.error('discord teams', e);
    return quiet('The server is busy. Please try again in a minute.');
  }

  async function showResults() {
    let teams;
    if (opt.teams != null) {
      const r = await teamsFor(opt.teams, store);
      if (r.error) return quiet(r.error);
      teams = r.teams;
    } else teams = await store.teamsOf('user', user);        // (none kept, or none of them left: every driver)
    const day = opt.day === 'yesterday' ? days.yesterday : days.today;
    return {
      response: { type: DEFERRED, data: opt.private ? { flags: EPHEMERAL } : {} },
      after: async () => {
        let msg;
        try { msg = await results(day, teams.length ? teams : null); } catch (e) {
          console.error('discord results', e);
          msg = { content: 'The results could not be loaded. Please try again in a minute.' };
        }
        const r = await edit(it.application_id, it.token, { ...msg, allowed_mentions: { parse: [] } });
        if (opt.teams != null) await store.keep({ scope: 'user', id: user, teams, now });
        return r.ok ? 'shown' : `not shown: Discord answered ${r.status}`;
      },
    };
  }

  async function setChannel() {
    if (opt.stop) {
      return quiet(await store.drop('channel', channel) ? 'The daily results are no longer posted in this channel.'
        : 'No daily results are posted in this channel.');
    }
    if (opt.teams == null) {
      const teams = await store.teamsOf('channel', channel);
      return quiet(teams.length ? `This channel receives the daily results of ${list(teams)}. To end it: \`/results-channel stop:True\`.`
        : 'This channel receives no daily results. To set them up, with up to 10 teams: `/results-channel teams:EXR VBR GFX`.');
    }
    const r = await teamsFor(opt.teams, store);
    if (r.error) return quiet(r.error);
    // what the bot may do in this channel comes with the call
    const may = BigInt(it.app_permissions || 0), need = [[VIEW_CHANNEL, 'View Channel'], [SEND_MESSAGES, 'Send Messages'], [EMBED_LINKS, 'Embed Links']];
    const lacks = may & (1n << 3n) ? [] : need.filter(([bit]) => !(may & bit)).map(([, name]) => name);   // (1 << 3: Administrator)
    if (lacks.length) return quiet(`The bot needs these permissions in this channel first: ${lacks.join(', ')}.`);
    await store.keep({ scope: 'channel', id: channel, guild: String(it.guild_id), teams: r.teams, posted: settled, by: user, now });
    return quiet(`The final daily results of ${list(r.teams)} will be posted in this channel every day shortly after 01:00 UTC. ` +
      'Days on which none of their drivers took part are left out.');
  }
}

/** The kept teams in D1. A team that is gone is left out; one that changed its tag is still followed. */
export function teamStore(env) {
  const named = (ids) => env.DB.prepare('SELECT id, tag FROM teams WHERE id IN (SELECT value FROM json_each(?))').bind(JSON.stringify(ids));
  return {
    byTags: async (tags) => (await env.DB.prepare('SELECT id, tag, tag_key FROM teams WHERE tag_key IN (SELECT value FROM json_each(?))')
      .bind(JSON.stringify(tags)).all()).results,
    near: async (tags, names) => (await env.DB.prepare(`SELECT id, tag, tag_key, name FROM teams WHERE ${ALIKE_SQL} IN (SELECT value FROM json_each(?))
      OR name COLLATE NOCASE IN (SELECT value FROM json_each(?))`).bind(JSON.stringify(tags), JSON.stringify(names)).all()).results,
    teamsOf: async (scope, id) => {
      const row = await env.DB.prepare('SELECT teams FROM discord_teams WHERE scope = ? AND id = ?').bind(scope, id).first();
      if (!row) return [];
      const ids = JSON.parse(row.teams), by = new Map((await named(ids).all()).results.map((t) => [t.id, t]));
      return ids.map((x) => by.get(x)).filter(Boolean);
    },
    keep: ({ scope, id, guild = '', teams, posted = null, by = '', now }) => env.DB.prepare(`INSERT INTO discord_teams
        (scope, id, guild_id, teams, posted, created_by, updated) VALUES (?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT (scope, id) DO UPDATE SET guild_id = excluded.guild_id, teams = excluded.teams, posted = excluded.posted,
        created_by = excluded.created_by, updated = excluded.updated`)
      .bind(scope, id, guild, JSON.stringify(teams.map((t) => t.id)), posted, by, now).run(),
    drop: async (scope, id) => (await env.DB.prepare('DELETE FROM discord_teams WHERE scope = ? AND id = ?').bind(scope, id).run()).meta.changes > 0,
    /** The channels still to get this day, those tried longest ago first. */
    due: async (day, limit) => {
      const { results } = await env.DB.prepare(`SELECT id, teams FROM discord_teams WHERE scope = 'channel' AND (posted IS NULL OR posted < ?)
        ORDER BY updated, id LIMIT ?`).bind(day, limit).all();
      if (!results.length) return [];
      const rows = results.map((r) => ({ id: r.id, ids: JSON.parse(r.teams) }));
      const by = new Map((await named([...new Set(rows.flatMap((r) => r.ids))]).all()).results.map((t) => [t.id, t]));
      return rows.map((r) => ({ id: r.id, teams: r.ids.map((x) => by.get(x)).filter(Boolean) }));
    },
    done: (id, day, now) => env.DB.prepare("UPDATE discord_teams SET posted = ?, updated = ? WHERE scope = 'channel' AND id = ?").bind(day, now, id).run(),
    /** Not delivered: due again, behind the others. */
    again: (id, now) => env.DB.prepare("UPDATE discord_teams SET posted = NULL, updated = ? WHERE scope = 'channel' AND id = ?").bind(now, id).run(),
  };
}

/**
 * The channels' posts for a settled day, CHANNELS_A_RUN at a time. stages(): the day's [{slot, head, board}], read only when a channel waits.
 * A day is marked as done before its post goes out: a post missed is better than one twice. Discord not reachable or busy: the next run tries
 * again. A channel that is gone is forgotten; one the bot may not write in waits for the next day. -> {<channel id>: what became of it}
 */
export async function postTeamResults({ api, store, day, stages, site, now = Date.now() }) {
  const out = {}, due = await store.due(day, CHANNELS_A_RUN);
  if (!due.length) return out;
  const sheets = await stages();
  for (const ch of due) {
    const msg = ch.teams.length ? teamsMessage({ date: day, stages: sheets, site, teams: ch.teams, final: true }) : null;
    await store.done(ch.id, day, now);
    if (!msg || !msg.drivers) { out[ch.id] = 'nobody drove'; continue; }
    const r = await api.post(ch.id, { ...msg.message, allowed_mentions: { parse: [] } });
    const code = r.data && r.data.code;
    if (r.ok) out[ch.id] = 'posted';
    else if (code === 10003) {                              // Unknown Channel
      await store.drop('channel', ch.id);
      out[ch.id] = 'the channel is gone: forgotten';
    } else {
      if (r.status === 0 || r.status === 429 || r.status >= 500) await store.again(ch.id, now);
      out[ch.id] = `error: Discord answered ${r.status}${code ? ` (${code}: ${r.data.message})` : ''}`;
    }
  }
  return out;
}
