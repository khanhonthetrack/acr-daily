// ACR Daily's own cups on Discord: the bot posts when an official cup opens for entries, a day before it starts, when
// each round opens (with its stages, drawn), a day before a round closes, and the results. Into the channel of the
// webhook DISCORD_CUPS_WEBHOOK_URL (a secret; say #cups), else the bot's own (#live-timing: its live board then moves
// below the post). The cron (index.js) runs cupDiscordTick every 10 minutes: one post a run at most, the most recent
// news first; what went by unposted is marked done too (no "sign-ups open" once the cup has started). What has been
// posted: rows of the discord table, 'cup:<id>:open' | 'start24h' | 'r<n>' | 'r<n>:24h' | 'done'. Drivers' cups
// are not posted. Nothing mentions anyone; names are plain text.

import { clean, flag, footer, identity, tagText, webhook } from './discord.js';
import { stageParts } from './conditions.js';
import { bannerUrl } from './leagues.js';
import { prizeGroups, roundLength, roundName } from './cups.js';
import { nationName, nationsOf } from './nations.js';

const YELLOW = 0xFFD60A, AMBER = 0xFF9F0A, RED = 0xE30613;
const H = 3600000;
const ts = (ms, style) => `<t:${Math.floor(ms / 1000)}:${style}>`;   // Discord shows it in each reader's own time
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
// a cup's name as it is (ACR Daily's own: its brackets kept), less what Discord would read as markdown or a mention
const cupName = (s) => String(s || 'Cup').replace(/[\\*_~`|>#@[\]]/g, '').slice(0, 100);
const num = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');   // (no Intl: the cron's runs start cold)

/** What is due for a cup (a row: status, starts, round, closes of its round, round_hours, posted: [kinds]) at `now`.
 *  -> {post: kind or null, mark: [kinds]}. */
export function duePost(c, now) {
  const has = (k) => c.posted.includes(k);
  if (c.status === 'finished') return has('done') ? { post: null, mark: [] } : { post: 'done', mark: ['done'] };
  if (c.status === 'running') {
    const r = `r${c.round}`, soon = c.closes && c.closes - now <= 24 * H && now < c.closes;
    const early = ['open', 'start24h'].filter((k) => !has(k));
    if (!has(r)) return { post: 'round', mark: [...early, r, ...(soon ? [`${r}:24h`] : [])] };
    if (!has(`${r}:24h`) && soon) return c.round_hours >= 30 ? { post: 'round24h', mark: [`${r}:24h`] } : { post: null, mark: [`${r}:24h`] };
    return { post: null, mark: early };
  }
  if (c.status !== 'open') return { post: null, mark: [] };
  const soon = c.starts - now <= 24 * H;
  if (!has('open')) return { post: 'open', mark: soon ? ['open', 'start24h'] : ['open'] };
  if (!has('start24h') && soon) return { post: 'start24h', mark: ['start24h'] };
  return { post: null, mark: [] };
}

const link = (site, c) => (site ? `${site}/cup/${c.id}` : undefined);
const author = (site, c) => ({ name: 'ACR Daily · Official cup', url: link(site, c) });
/** What every match races: "Monte Carlo · 3 stages, a new draw each round · Rally2/R5 class". */
const raced = (spec) => (spec.draw && spec.draw.rallies ? `${spec.draw.rallies.join(', ')}: a new rally each round, in random order · ` +
  `${plural(spec.stages.length, 'stage', 'stages')} of it drawn · ` : `${spec.rally} · ${plural(spec.stages.length, 'stage', 'stages')}${spec.draw ? ', a new draw each round' : ''} · `) +
  (spec.draw && spec.draw.cars ? `a new car each round: ${spec.draw.cars.join(', ')}` : `${spec.car || `${spec.car_class} class`}`) +
  (spec.hide && spec.hide.stages && spec.hide.weather && spec.hide.times ? ' · stages, weather and times hidden' : '');
const nat = (c) => nationsOf(JSON.parse(c.spec));
const country = (code) => `${flag(code)}${clean(nationName(code))}`;
const shared = (split) => (split.length === 1 ? 'winner takes all'
  : prizeGroups(split).map((g) => `${g.places} ${g.pct}%${g.each ? ' each' : ''}`).join(', '));

/** Sign-ups are open. c: the cup's row (+ banner, entrants). */
export function openMessage(c, site) {
  const spec = JSON.parse(c.spec), split = JSON.parse(c.split);
  const lines = [
    c.about ? String(c.about).replace(/[@`]/g, '').slice(0, 700) : null,
    '',
    `**Starts** ${ts(c.starts, 'F')} (${ts(c.starts, 'R')})`,
    `**Every match** ${raced(spec)}`,
    nat(c) ? `**Rounds** ${roundLength(c.round_hours)} each, a knockout of countries seeded by their drivers' average rating: ` +
      `the better average time of all a country's drivers goes through (a DNF or a missed match: the slowest + ${nat(c).plusS} s)`
      : `**Rounds** ${roundLength(c.round_hours)} each, a knockout of 1V1s seeded ${spec.seeding === 'random' ? 'at random' : 'by driver rating'}`,
    c.prize ? `**Prize** ${num(c.prize)} credits from ACR Daily (${shared(split)})` : null,
    nat(c) ? `**Entry** ${c.fee ? `${num(c.fee)} credits` : 'free'} · you race for your flag's country, kept for the whole cup · a country needs ${nat(c).min} drivers` +
      (c.fee ? ` · the pot shared ${shared(split)}, each country's share equally among its drivers` : '')
      : `**Entry** ${c.fee ? `${num(c.fee)} credits` : 'free'} · ${c.size} drivers at most`,
    '',
    'Join on the cup\'s page, or in the ACR Daily app under CUPS.',
  ].filter((x) => x !== null);
  const banner = bannerUrl(c.id, c.banner);
  return {
    ...identity(site),
    embeds: [{
      author: author(site, c), color: YELLOW, url: link(site, c), title: `${cupName(c.name)}: sign-ups are open`.slice(0, 250),
      description: lines.join('\n').slice(0, 4000),
      ...(banner && site ? { image: { url: `${site}${banner}` } } : {}),
      footer: footer(site, 'ACR Daily cups'),
    }],
  };
}

export function startMessage(c, site) {
  if (nat(c)) {
    return {
      ...identity(site),
      embeds: [{
        author: author(site, c), color: YELLOW, url: link(site, c), title: `${cupName(c.name)} starts in 24 hours`.slice(0, 250),
        description: `${plural(c.entrants, 'driver', 'drivers')} from ${plural(c.nations || 0, 'country', 'countries')} are in. ` +
          `Sign-ups close at the start, ${ts(c.starts, 'F')} (${ts(c.starts, 'R')}); then the draw is made. A country needs ${nat(c).min} drivers to play.` +
          '\nJoin for your country on the cup\'s page, or in the ACR Daily app under CUPS.',
        footer: footer(site, 'ACR Daily cups'),
      }],
    };
  }
  const room = c.size - c.entrants;
  return {
    ...identity(site),
    embeds: [{
      author: author(site, c), color: YELLOW, url: link(site, c), title: `${cupName(c.name)} starts in 24 hours`.slice(0, 250),
      description: `${plural(c.entrants, 'driver is', 'drivers are')} in${room > 0 ? `, room for ${room} more` : ': it is full'}. ` +
        `Sign-ups close at the start, ${ts(c.starts, 'F')} (${ts(c.starts, 'R')}); then the draw is made.` +
        (room > 0 ? '\nJoin on the cup\'s page, or in the ACR Daily app under CUPS.' : ''),
      footer: footer(site, 'ACR Daily cups'),
    }],
  };
}

const SHOW = 12;                 // matches listed in a round's post

/** A round is open. matches: [{a, b, a_name, a_country, a_tag, b_name, b_country, b_tag}] of the round; stages: its event's (the
 *  draw), or null; rally: its event's, when the cup goes to a new rally each round. */
export function roundMessage(c, site, rounds, matches, stages, rally = null, car = null) {
  const games = matches.filter((m) => m.a && m.b), byes = matches.length - games.length;
  const who = (n, cc, tag) => `${flag(cc)}${tagText({ team: { tag } })}${clean(n)}`;
  if (nat(c)) {                                           // countries meet (src/nations.js)
    for (const m of matches) Object.assign(m, { a_name: m.a && nationName(m.a), a_country: m.a, a_tag: null, b_name: m.b && nationName(m.b), b_country: m.b, b_tag: null });
  }
  const lines = [
    `${plural(games.length, 'match', 'matches')}${byes ? `, ${plural(byes, 'bye', 'byes')}` : ''}.` +
      (stages ? ` **The stages${rally ? ` (${rally})` : ''}:** ${stages.map((s) => stageParts(s.track).stageName).join(', ')}.` : ''),
    car ? `**This round's car:** ${clean(car)}.` : null,
    `Drive your match in the ACR Daily app, under CUPS, by ${ts(c.closes, 'F')} (${ts(c.closes, 'R')}).` + (nat(c) ? ' Every driver of your country counts.' : ''),
    '',
    ...games.slice(0, SHOW).map((m) => `${who(m.a_name, m.a_country, m.a_tag)} vs ${who(m.b_name, m.b_country, m.b_tag)}`),
    games.length > SHOW ? `…and ${games.length - SHOW} more on the cup's page` : null,
  ].filter((x) => x !== null);
  return {
    ...identity(site),
    embeds: [{
      author: author(site, c), color: YELLOW, url: link(site, c), title: `${cupName(c.name)}: the ${roundName(c.round, rounds).toLowerCase()} is open`.slice(0, 250),
      description: lines.join('\n').slice(0, 4000), footer: footer(site, 'ACR Daily cups'),
    }],
  };
}

/** A day left in the round. drivers: in its matches; finished: those who have finished theirs. */
export function round24hMessage(c, site, rounds, drivers, finished) {
  return {
    ...identity(site),
    embeds: [{
      author: author(site, c), color: AMBER, url: link(site, c),
      title: `24 hours left in the ${roundName(c.round, rounds).toLowerCase()} of ${cupName(c.name)}`.slice(0, 250),
      description: `${finished} of ${drivers} drivers have driven their match. The round closes ${ts(c.closes, 'F')} (${ts(c.closes, 'R')}).` +
        '\nNot driven yours yet? There is still time: the ACR Daily app, under CUPS.',
      footer: footer(site, 'ACR Daily cups'),
    }],
  };
}

/** The results. top: [{place, name, country, won}] (places 1 to 3). */
export function doneMessage(c, site, top) {
  if (nat(c)) {                                           // the countries, each with its drivers' share
    const ps = [1, 2, 3].map((k) => {
      const at = [...new Set(top.filter((p) => p.place === k).map((p) => p.nation))];
      return at.length ? `\`${k}\` ${at.map((n) => {
        const ds = top.filter((p) => p.nation === n), won = ds.reduce((a, p) => a + (p.won || 0), 0);
        return `**${country(n)}** (${ds.map((p) => clean(p.name)).join(', ')})${won ? ` · ${num(won)} credits` : ''}`;
      }).join(', ')}` : null;
    }).filter(Boolean);
    const w = top.find((p) => p.place === 1);
    return {
      ...identity(site),
      embeds: [{
        author: author(site, c), color: RED, url: link(site, c),
        title: (w ? `${clean(nationName(w.nation))} wins ${cupName(c.name)}` : `${cupName(c.name)} is over`).slice(0, 250),
        description: (ps.join('\n') || 'No places.').slice(0, 4000) + '\n\nThe whole bracket is on the cup\'s page.',
        footer: footer(site, 'ACR Daily cups'),
      }],
    };
  }
  const w = top.find((p) => p.place === 1);
  const line = (p) => `${flag(p.country)}**${tagText(p)}${clean(p.name)}**${p.won ? ` · ${num(p.won)} credits` : ''}`;
  const lines = [1, 2, 3].map((k) => {
    const at = top.filter((p) => p.place === k);
    return at.length ? `\`${k}\` ${at.map(line).join(', ')}` : null;
  }).filter(Boolean);
  return {
    ...identity(site),
    embeds: [{
      author: author(site, c), color: RED, url: link(site, c),
      title: (w ? `${tagText(w)}${clean(w.name)} wins ${cupName(c.name)}` : `${cupName(c.name)} is over`).slice(0, 250),
      description: (lines.join('\n') || 'No places.').slice(0, 4000) + '\n\nThe whole bracket is on the cup\'s page.',
      footer: footer(site, 'ACR Daily cups'),
    }],
  };
}

/** The cron's part (every 10 minutes): one post at most. -> {posted, cup} | {skipped} | {error} | {} */
export async function cupDiscordTick(env, now, fetchFn = fetch) {
  const url = env.DISCORD_CUPS_WEBHOOK_URL || env.DISCORD_WEBHOOK_URL;
  const hook = webhook(url, fetchFn, env.DEV_LOGIN === '1');
  if (!hook) return { skipped: 'no Discord webhook for the cups' };
  const site = (env.SITE_URL || '').replace(/\/+$/, '');
  const { results } = await env.DB.prepare(`SELECT c.*, h.banner,
      (SELECT COUNT(*) FROM cup_entries e WHERE e.cup_id = c.id) AS entrants,
      (SELECT COUNT(DISTINCT e.nation) FROM cup_entries e WHERE e.cup_id = c.id) AS nations,
      (SELECT COUNT(*) FROM cup_matches x WHERE x.cup_id = c.id AND x.round = 1) AS r1,
      (SELECT MAX(e.closes) FROM cup_matches m JOIN league_events e ON e.id = m.event_id WHERE m.cup_id = c.id AND m.round = c.round) AS closes,
      (SELECT json_group_array(substr(d.key, 14)) FROM discord d WHERE d.key LIKE 'cup:' || c.id || ':%') AS posted
    FROM cups c LEFT JOIN leagues h ON h.id = c.id
    WHERE c.official = 1 AND (c.status IN ('open', 'running') OR (c.status = 'finished' AND c.settled > ?)) ORDER BY c.starts`)
    .bind(now - 3 * 86400000).all();
  for (const c of results) {
    c.posted = JSON.parse(c.posted || '[]');
    const due = duePost(c, now);
    if (!due.mark.length) continue;
    const rounds = c.r1 ? Math.log2(2 * c.r1) : 0;
    let msg = null;
    if (due.post === 'open') msg = openMessage(c, site);
    else if (due.post === 'start24h') msg = startMessage(c, site);
    else if (due.post === 'round') {
      const [{ results: ms }, ev] = await env.DB.batch([
        env.DB.prepare(`SELECT m.a, m.b, pa.name AS a_name, pa.country AS a_country, pb.name AS b_name, pb.country AS b_country,
            (SELECT t.tag FROM team_members tm JOIN teams t ON t.id = tm.team_id WHERE tm.steam_id = m.a) AS a_tag,
            (SELECT t.tag FROM team_members tm JOIN teams t ON t.id = tm.team_id WHERE tm.steam_id = m.b) AS b_tag
          FROM cup_matches m LEFT JOIN players pa ON pa.steam_id = m.a LEFT JOIN players pb ON pb.steam_id = m.b
          WHERE m.cup_id = ? AND m.round = ? ORDER BY m.slot`).bind(c.id, c.round),
        env.DB.prepare(`SELECT e.stages, e.rally, e.car FROM cup_matches m JOIN league_events e ON e.id = m.event_id
          WHERE m.cup_id = ? AND m.round = ? LIMIT 1`).bind(c.id, c.round),
      ]);
      const draw = JSON.parse(c.spec).draw, e = ev.results[0];
      const hid = (JSON.parse(c.spec).hide || {}).stages && c.status !== 'finished';   // (hidden stages: src/hidden.js)
      msg = roundMessage(c, site, rounds, ms, draw && e && !hid ? JSON.parse(e.stages) : null, draw && draw.rallies && e ? e.rally : null,
        draw && draw.cars && e ? e.car : null);
    } else if (due.post === 'round24h') {
      // (a nations match: every driver of both countries; a 1V1: two)
      const n = await env.DB.prepare(`SELECT
          (SELECT COALESCE(SUM(json_array_length(e.only_ids)), 0) FROM cup_matches m JOIN league_events e ON e.id = m.event_id
            WHERE m.cup_id = ?1 AND m.round = ?2 AND m.a IS NOT NULL AND m.b IS NOT NULL) AS drivers,
          (SELECT COUNT(*) FROM league_entries le JOIN cup_matches m ON m.event_id = le.event_id
            WHERE m.cup_id = ?1 AND m.round = ?2 AND le.status = 'finished') AS fin`).bind(c.id, c.round).first();
      msg = round24hMessage(c, site, rounds, n.drivers, n.fin);
    } else if (due.post === 'done') {
      const { results: top } = await env.DB.prepare(`SELECT e.place, e.nation, p.name, p.country, t.tag AS team_tag,
          (SELECT SUM(l.delta) FROM credit_ledger l WHERE l.steam_id = e.steam_id AND l.kind = 'cup-prize' AND l.ref = 'cup:' || e.cup_id) AS won
        FROM cup_entries e JOIN players p ON p.steam_id = e.steam_id LEFT JOIN team_members tm ON tm.steam_id = e.steam_id
        LEFT JOIN teams t ON t.id = tm.team_id WHERE e.cup_id = ? AND e.place <= 3 ORDER BY e.place`).bind(c.id).all();
      msg = doneMessage(c, site, top.map((p) => ({ ...p, team: p.team_tag ? { tag: p.team_tag } : null })));
    }
    let id = null;
    if (msg) {
      const r = await hook.post(msg);
      if (!r.ok) return { error: `posting ${c.id} ${due.post}: Discord answered ${r.status}` };
      id = r.id;
    }
    await env.DB.batch([
      ...due.mark.map((k) => env.DB.prepare(`INSERT OR IGNORE INTO discord (key, message_id, hash, date, updated) VALUES (?, ?, NULL, NULL, ?)`)
        .bind(`cup:${c.id}:${k}`, id, now)),
      // in the live board's channel: the board moves below the post (src/index.js discordTick, on its next run)
      ...(msg && !env.DISCORD_CUPS_WEBHOOK_URL ? [env.DB.prepare("UPDATE discord SET date = '' WHERE key = 'board'")] : []),
    ]);
    if (msg) return { posted: due.post, cup: c.id };
  }
  return {};
}

// ------------------------------------------------------------------ official team cups (src/teamcups.js)
// The same posts for ACR Daily's own team cups, in the same channel: posted keys 'tcup:<id>:<kind>', one post a run.

const tlink = (site, c) => (site ? `${site}/tcup/${c.id}` : undefined);
const tauthor = (site, c) => ({ name: 'ACR Daily · Official team cup', url: tlink(site, c) });
const team = (name, tag) => `${tag ? `[${clean(tag)}] ` : ''}${clean(name || 'a team')}`;

/** A team cup's scoring in words (English: Discord). */
function teamScoring(spec) {
  const s = spec.scoring || {};
  const who = s.lineup === 'named' ? (spec.lineupFor === 'cup' ? `each team's ${s.size} signed up drive every match`
    : `each team names ${s.size} of its roster for each match`) : 'any driver on a team\'s roster drives';
  const counts = s.count === 'best' ? `the best ${s.best} count` : 'everyone who drove counts';
  const by = { time: 'times added up', avg: 'their average time', places: 'places added up, lowest wins', points: 'points by place' }[s.by] || '';
  return `${who}; ${counts}, ${by}`;
}

export function teamOpenMessage(c, site) {
  const spec = JSON.parse(c.spec);
  const lines = [
    c.about ? String(c.about).replace(/[@`]/g, '').slice(0, 700) : null,
    '',
    `**Starts** ${ts(c.starts, 'F')} (${ts(c.starts, 'R')})`,
    `**Every match** ${raced(spec)}`,
    `**Scoring** ${teamScoring(spec)}`,
    `**Rounds** ${roundLength(c.round_hours)} each, a knockout of team matches seeded by team rating`,
    `**Teams** ${c.size} at most, ${c.roster_min === c.roster_max ? plural(c.roster_min, 'driver', 'drivers') : `${c.roster_min} to ${c.roster_max} drivers`} each · free`,
    '',
    'A team\'s captain or a manager signs it up on the cup\'s page.',
  ].filter((x) => x !== null);
  const banner = bannerUrl(c.id, c.banner);
  return {
    ...identity(site),
    embeds: [{
      author: tauthor(site, c), color: YELLOW, url: tlink(site, c), title: `${cupName(c.name)}: sign-ups are open`.slice(0, 250),
      description: lines.join('\n').slice(0, 4000), ...(banner && site ? { image: { url: `${site}${banner}` } } : {}),
      footer: footer(site, 'ACR Daily team cups'),
    }],
  };
}

export function teamStartMessage(c, site) {
  const room = c.size - c.entrants;
  return {
    ...identity(site),
    embeds: [{
      author: tauthor(site, c), color: YELLOW, url: tlink(site, c), title: `${cupName(c.name)} starts in 24 hours`.slice(0, 250),
      description: `${plural(c.entrants, 'team is', 'teams are')} in${room > 0 ? `, room for ${room} more` : ': it is full'}. ` +
        `Sign-ups close at the start, ${ts(c.starts, 'F')} (${ts(c.starts, 'R')}); then the draw is made.` +
        (room > 0 ? '\nA team\'s captain or a manager signs it up on the cup\'s page.' : ''),
      footer: footer(site, 'ACR Daily team cups'),
    }],
  };
}

/** A round is open. matches: [{a, b, a_name, a_tag, b_name, b_tag}] of the round. */
export function teamRoundMessage(c, site, rounds, matches) {
  const games = matches.filter((m) => m.a && m.b), byes = matches.length - games.length;
  const named = JSON.parse(c.spec).lineupFor === 'match';
  const lines = [
    `${plural(games.length, 'match', 'matches')}${byes ? `, ${plural(byes, 'bye', 'byes')}` : ''}.` +
      (named ? ' Each team\'s captain or a manager names its drivers on the cup\'s page.' : ''),
    `Drive your team's match in the ACR Daily app, under CUPS, by ${ts(c.closes, 'F')} (${ts(c.closes, 'R')}).`,
    '',
    ...games.slice(0, SHOW).map((m) => `${team(m.a_name, m.a_tag)} vs ${team(m.b_name, m.b_tag)}`),
    games.length > SHOW ? `…and ${games.length - SHOW} more on the cup's page` : null,
  ].filter((x) => x !== null);
  return {
    ...identity(site),
    embeds: [{
      author: tauthor(site, c), color: YELLOW, url: tlink(site, c), title: `${cupName(c.name)}: the ${roundName(c.round, rounds).toLowerCase()} is open`.slice(0, 250),
      description: lines.join('\n').slice(0, 4000), footer: footer(site, 'ACR Daily team cups'),
    }],
  };
}

/** A day left in the round. drivers: in its matches' lineups; finished: those who have finished theirs. */
export function teamRound24hMessage(c, site, rounds, drivers, finished) {
  return {
    ...identity(site),
    embeds: [{
      author: tauthor(site, c), color: AMBER, url: tlink(site, c),
      title: `24 hours left in the ${roundName(c.round, rounds).toLowerCase()} of ${cupName(c.name)}`.slice(0, 250),
      description: `${finished} of ${plural(drivers, 'driver', 'drivers')} in the teams' lineups have driven their match. ` +
        `The round closes ${ts(c.closes, 'F')} (${ts(c.closes, 'R')}).\nNot driven yours yet? There is still time: the ACR Daily app, under CUPS.`,
      footer: footer(site, 'ACR Daily team cups'),
    }],
  };
}

/** The results. top: [{place, name, tag}] (places 1 to 3). */
export function teamDoneMessage(c, site, top) {
  const w = top.find((p) => p.place === 1);
  const lines = [1, 2, 3].map((k) => {
    const at = top.filter((p) => p.place === k);
    return at.length ? `\`${k}\` ${at.map((p) => `**${team(p.name, p.tag)}**`).join(', ')}` : null;
  }).filter(Boolean);
  return {
    ...identity(site),
    embeds: [{
      author: tauthor(site, c), color: RED, url: tlink(site, c),
      title: (w ? `${team(w.name, w.tag)} wins ${cupName(c.name)}` : `${cupName(c.name)} is over`).slice(0, 250),
      description: (lines.join('\n') || 'No places.').slice(0, 4000) + '\n\nThe whole bracket is on the cup\'s page.',
      footer: footer(site, 'ACR Daily team cups'),
    }],
  };
}

/** The cron's part for official team cups (with cupDiscordTick's runs): one post at most. -> {posted, tcup} | {skipped} |
 *  {error} | {} */
export async function teamCupDiscordTick(env, now, fetchFn = fetch) {
  const url = env.DISCORD_CUPS_WEBHOOK_URL || env.DISCORD_WEBHOOK_URL;
  const hook = webhook(url, fetchFn, env.DEV_LOGIN === '1');
  if (!hook) return { skipped: 'no Discord webhook for the cups' };
  const site = (env.SITE_URL || '').replace(/\/+$/, '');
  const { results } = await env.DB.prepare(`SELECT c.*, h.banner,
      (SELECT COUNT(*) FROM team_cup_entries e WHERE e.cup_id = c.id) AS entrants,
      (SELECT COUNT(*) FROM team_cup_matches x WHERE x.cup_id = c.id AND x.round = 1) AS r1,
      (SELECT MAX(e.closes) FROM team_cup_matches m JOIN league_events e ON e.id = m.event_id WHERE m.cup_id = c.id AND m.round = c.round) AS closes,
      (SELECT json_group_array(substr(d.key, 15)) FROM discord d WHERE d.key LIKE 'tcup:' || c.id || ':%') AS posted
    FROM team_cups c LEFT JOIN leagues h ON h.id = c.id
    WHERE c.official = 1 AND (c.status IN ('open', 'running') OR (c.status = 'finished' AND c.settled > ?)) ORDER BY c.starts`)
    .bind(now - 3 * 86400000).all();
  for (const c of results) {
    c.posted = JSON.parse(c.posted || '[]');
    const due = duePost(c, now);
    if (!due.mark.length) continue;
    const rounds = c.r1 ? Math.log2(2 * c.r1) : 0;
    let msg = null;
    if (due.post === 'open') msg = teamOpenMessage(c, site);
    else if (due.post === 'start24h') msg = teamStartMessage(c, site);
    else if (due.post === 'round') {
      const { results: ms } = await env.DB.prepare(`SELECT m.a, m.b, ta.name AS a_name, ta.tag AS a_tag, tb.name AS b_name, tb.tag AS b_tag
        FROM team_cup_matches m LEFT JOIN teams ta ON ta.id = m.a LEFT JOIN teams tb ON tb.id = m.b
        WHERE m.cup_id = ? AND m.round = ? ORDER BY m.slot`).bind(c.id, c.round).all();
      msg = teamRoundMessage(c, site, rounds, ms);
    } else if (due.post === 'round24h') {
      const n = await env.DB.prepare(`SELECT COUNT(*) AS drivers, SUM(le.status = 'finished') AS fin FROM team_cup_matches m
        JOIN team_lineups l ON l.event_id = m.event_id LEFT JOIN league_entries le ON le.event_id = l.event_id AND le.steam_id = l.steam_id
        WHERE m.cup_id = ? AND m.round = ?`).bind(c.id, c.round).first();
      msg = teamRound24hMessage(c, site, rounds, n.drivers || 0, n.fin || 0);
    } else if (due.post === 'done') {
      const { results: top } = await env.DB.prepare(`SELECT e.place, t.name, t.tag FROM team_cup_entries e LEFT JOIN teams t ON t.id = e.team_id
        WHERE e.cup_id = ? AND e.place <= 3 ORDER BY e.place`).bind(c.id).all();
      msg = teamDoneMessage(c, site, top);
    }
    let id = null;
    if (msg) {
      const r = await hook.post(msg);
      if (!r.ok) return { error: `posting team cup ${c.id} ${due.post}: Discord answered ${r.status}` };
      id = r.id;
    }
    await env.DB.batch([
      ...due.mark.map((k) => env.DB.prepare(`INSERT OR IGNORE INTO discord (key, message_id, hash, date, updated) VALUES (?, ?, NULL, NULL, ?)`)
        .bind(`tcup:${c.id}:${k}`, id, now)),
      ...(msg && !env.DISCORD_CUPS_WEBHOOK_URL ? [env.DB.prepare("UPDATE discord SET date = '' WHERE key = 'board'")] : []),
    ]);
    if (msg) return { posted: due.post, tcup: c.id };
  }
  return {};
}
