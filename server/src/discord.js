// The ACR Daily bot on Discord: a webhook in the server's #live-timing channel (secret DISCORD_WEBHOOK_URL).
// Every 5 minutes (cron) it keeps one message up to date with who is on stage right now and today's two timing
// sheets, editing it only when something changed. Once a day is over and settled (01:05 UTC) it posts that day's
// final results, then the live board again below them, so the channel reads as a history
// with the live board at the bottom. index.js discordTick() decides what to send.

const ACR_RED = 0xE30613, RED = 0xE10600, GREY = 0x2B2B31;
export const SHOW = 10;          // drivers listed per timing sheet

/** Who the posts come from: "ACR Daily" with the logo (served by the website) as the avatar. */
export const identity = (site) => (site ? { username: 'ACR Daily', avatar_url: `${site}/brand/acr-daily-icon-512.png` } : { username: 'ACR Daily' });
export const footer = (site, text) => (site ? { text, icon_url: `${site}/brand/acr-daily-icon-512.png` } : { text });

export const fmt = (ms) => {
  if (ms == null) return '–';
  const m = Math.floor(ms / 60000), s = (ms % 60000) / 1000;
  return `${m}:${s < 10 ? '0' : ''}${s.toFixed(3)}`;
};
const gap = (ms) => `+${(ms / 1000).toFixed(3)}`;
/** A board entry's penalty in seconds: its total - its stage clock. */
const penaltyS = (e) => (e.totalMs != null && e.clockMs != null ? Math.round((e.totalMs - e.clockMs) / 1000) : 0);
// "Sun 11 Oct", as toLocaleDateString('en-GB') writes it, but by hand: the first Intl call in a fresh Worker loads its
// locale data, ~14 ms of CPU, and the bot's minute usually starts in a fresh one (the free plan allows 10 ms a run)
const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sept', 'Oct', 'Nov', 'Dec'];   // (en-GB: "Sept")
export const dayLabel = (date) => {
  const d = new Date(date + 'T00:00:00Z');
  return `${DAYS[d.getUTCDay()]} ${String(d.getUTCDate()).padStart(2, '0')} ${MONTHS[d.getUTCMonth()]}`;
};
// names are shown as plain text: no markdown or mentions from a Steam name, and no link (a name like
// "https://site.example" or "discord.gg/x": an invisible break after each . : / keeps Discord from linking it)
export const unlinked = (s) => String(s).replace(/[.:/]/g, '$&​');
export const clean = (s) => unlinked(String(s || '?').replace(/[\\*_~`|>#@\[\]()]/g, '').slice(0, 32) || '?');

/** A driver's team tag as text, '[GFX] ' ('' without a team): x.look.tag on the timing sheets, x.team elsewhere
 *  (src/drivers.js withTeams). Its codes are dropped: the plain tag is 2 to 4 letters or digits. */
export function tagText(x) {
  const t = x && ((x.look && x.look.tag && x.look.tag.text) || (x.team && x.team.tag));
  return /^[A-Za-z0-9]{2,4}$/.test(t || '') ? `[${t}] ` : '';
}

/** 'fi' -> 🇫🇮 (regional indicator letters); England, Scotland, Wales their own (a black flag with tag letters),
 *  Northern Ireland the UK's; '' without a country. */
export function flag(code) {
  const home = /^gb-(eng|sct|wls|nir)$/i.exec(code || '');
  if (home) {
    if (home[1].toLowerCase() === 'nir') return flag('gb');
    return String.fromCodePoint(0x1F3F4, ...[...('gb' + home[1]).toLowerCase()].map((c) => 0xE0000 + c.charCodeAt(0)), 0xE007F) + ' ';
  }
  if (!/^[a-z]{2}$/i.test(code || '')) return '';
  return String.fromCodePoint(...[...code.toUpperCase()].map((c) => 0x1F1E6 + c.charCodeAt(0) - 65)) + ' ';
}

/** A daily's heading: "SS1 · Forêt de Saverne" and "Hyundai i20 N Rally2 · Light fog · Midday (12:00)". */
function heading(st) {
  const h = st.head || {};
  return {
    title: `SS${st.slot} · ${h.menuName || h.track || '?'}`,
    sub: [h.car, h.weatherLabel, h.timeLabel, h.setBy && `set by ${clean(h.setBy.name)}`].filter(Boolean).join(' · '),
  };
}

/** The timing sheet lines of a daily's board entries (finishers, then how many DNF'd). */
export function sheetLines(entries, show = SHOW) {
  const fin = (entries || []).filter((e) => e.status === 'finished');
  const dnf = (entries || []).filter((e) => e.status === 'dnf').length;
  if (!fin.length && !dnf) return ['No times yet.'];
  const lines = fin.slice(0, show).map((e) => {
    const pen = penaltyS(e) > 0 ? `  (+${penaltyS(e)} s)` : '';
    return `\`${String(e.rank).padStart(2)}\` ${flag(e.country)}**${tagText(e)}${clean(e.name)}**  \`${fmt(e.totalMs)}\`` +
      (e.rank > 1 ? `  ${gap(e.gapMs)}` : '') + pen;
  });
  const more = [fin.length > show ? `${fin.length - show} more` : '', dnf ? `${dnf} DNF` : ''].filter(Boolean);
  if (more.length) lines.push(`*${more.join(' · ')}*`);
  return lines;
}

export const COMMENTS_SHOW = 8, COMMENT_CHARS = 150;
/** The drivers' comments on a daily (src/comments.js), under the day's final results: who said what, in the sheet's
 *  order, the first COMMENTS_SHOW (markdown, mentions and links taken out, as from names). */
export function commentLines(entries, show = COMMENTS_SHOW) {
  const said = (entries || []).filter((e) => e.comment);
  const lines = said.slice(0, show).map((e) => {
    const c = String(e.comment).replace(/[\\*_~`|>#@\[\]()]/g, '').trim();
    return `💬 **${clean(e.name)}**: “${unlinked(c.length > COMMENT_CHARS ? c.slice(0, COMMENT_CHARS - 1) + '…' : c)}”`;
  });
  if (said.length > show) lines.push(`*${said.length - show} more on the website*`);
  return lines;
}

/** The live board: who is on stage right now, then today's timing sheets. stages: [{slot, head, board, live}] */
export function boardMessage({ date, stages, site }) {
  const onStage = [];
  for (const st of stages) {
    for (const d of (st.live || []).filter((x) => x.state === 'live')) {
      // (the stage clock: the game's penalties come with its official time at the finish)
      onStage.push(`🔴 SS${st.slot}  ${flag(d.country)}**${tagText(d)}${clean(d.name)}**  ${Math.round((d.progress || 0) * 100)} %  \`${fmt(d.totalMs)}\``);
    }
  }
  const live = {
    title: onStage.length ? `LIVE · ${onStage.length} on stage` : 'LIVE · nobody on stage',
    color: onStage.length ? RED : GREY,
    description: onStage.length ? onStage.join('\n') : 'Drivers appear here while they are on stage.',
  };
  const sheets = stages.map((st) => {
    const h = heading(st);
    return { title: h.title, url: site ? `${site}/stage/${date}/${st.slot}` : undefined, color: ACR_RED,
      description: [h.sub && `*${h.sub}*`, ...sheetLines(st.board)].filter(Boolean).join('\n') };
  });
  return {
    content: `**Today · ${dayLabel(date)}**` + (site ? `  ·  <${site}>` : ''),
    embeds: [live, ...sheets].map((e) => ({ ...e, footer: footer(site, 'ACR Daily · updated every 5 minutes') })),
    ...identity(site),
  };
}

/** The wrap-up of a finished day: final results of both stages. */
export function dayMessage({ date, stages, site }) {
  const embeds = stages.filter((st) => (st.board || []).length).map((st) => {
    const h = heading(st);
    const win = (st.board || []).find((e) => e.rank === 1);
    return { title: `${h.title} · final`, url: site ? `${site}/stage/${date}/${st.slot}` : undefined, color: ACR_RED,
      sheet: [h.sub && `*${h.sub}*`, win ? `🏆 ${flag(win.country)}**${tagText(win)}${clean(win.name)}**` : null,
        ...sheetLines(st.board)].filter(Boolean), board: st.board };
  });
  // the drivers' comments after the times: as many as fit (Discord refuses a message whose embeds are over 6000
  // characters together, and the live board waits on this post: fewer comments rather than none of it)
  const made = (show) => embeds.map(({ sheet, board, ...e }) => {
    const said = commentLines(board, show);
    return { ...e, description: [...sheet, ...said.map((l, i) => (i ? l : '\n' + l))].join('\n').slice(0, 4096),
      footer: footer(site, 'ACR Daily') };
  });
  const size = (list) => list.reduce((n, e) => n + e.title.length + e.description.length + e.footer.text.length, 0);
  let out = made(COMMENTS_SHOW);
  for (let show = COMMENTS_SHOW - 1; show >= 0 && size(out) > EMBEDS_MAX; show--) out = made(show);
  return { content: `**${dayLabel(date)} · results**`, embeds: out, ...identity(site) };
}
const EMBEDS_MAX = 5800;     // (Discord's 6000 for a message's embeds together, with room to spare)

const TEAMS_SHOW = 25;
/** A day's two timing sheets with the drivers of some teams alone ([{tag}]; null: every driver, the first SHOW), their places and gaps those of
 *  the whole field (src/discordteams.js). final: the day is settled. -> {message, drivers: how many of them are on the sheets} */
export function teamsMessage({ date, stages, site, teams = null, final = false }) {
  const tags = teams && new Set(teams.map((t) => t.tag.toUpperCase()));
  const sheets = stages.map((st) => ({ st, h: heading(st),
    rows: (st.board || []).filter((e) => !tags || tags.has(tagText(e).slice(1, -2).toUpperCase())) }));
  const drivers = sheets.reduce((n, s) => n + s.rows.length, 0);
  const made = (show) => sheets.map(({ st, h, rows }) => ({
    title: h.title + (final ? ' · final' : ''), url: site ? `${site}/stage/${date}/${st.slot}` : undefined, color: ACR_RED,
    description: [h.sub && `*${h.sub}*`, ...(rows.length || !tags ? sheetLines(rows, show) : ['No driver of these teams.'])].filter(Boolean).join('\n'),
    footer: footer(site, tags ? 'ACR Daily · places among all drivers' : 'ACR Daily'),
  }));
  const size = (list) => list.reduce((n, e) => n + e.title.length + e.description.length + e.footer.text.length, 0);
  let show = tags ? TEAMS_SHOW : SHOW, embeds = made(show);
  while (size(embeds) > EMBEDS_MAX && show > 1) embeds = made(--show);
  const who = tags ? ` · ${teams.map((t) => clean(t.tag)).join(', ')}` : '';
  return { drivers, message: { content: `**${dayLabel(date)} · ${final ? 'results' : 'results so far'}${who}**`, embeds } };
}

// ------------------------------------------------------------------ the webhook

const WEBHOOK_RE = /^https:\/\/(?:canary\.|ptb\.)?discord(?:app)?\.com\/api\/webhooks\/\d+\/[\w-]+$/;
const LOCAL_RE = /^http:\/\/127\.0\.0\.1:\d+\/api\/webhooks\/\d+\/[\w-]+$/;   // a stand-in for tests (local server only)

/** Calls on the webhook: post (-> message id), edit, remove. Each returns {ok, status, id?}; a 404 on edit means
 *  the message is gone (someone deleted it). Nothing ever mentions anyone. */
export function webhook(url, fetchFn = fetch, allowLocal = false) {
  if (!WEBHOOK_RE.test(url || '') && !(allowLocal && LOCAL_RE.test(url || ''))) return null;
  const call = async (method, path, body) => {
    let res;
    try {
      res = await fetchFn(url + path, {
        method,
        headers: { 'Content-Type': 'application/json', 'User-Agent': 'DiscordBot (https://github.com/khanhonthetrack/acr-daily, 1.0)' },
        body: body ? JSON.stringify({ ...body, allowed_mentions: { parse: [] } }) : undefined,
      });
    } catch {
      return { ok: false, status: 0, id: null, data: null };   // Discord not reachable: the next minute tries again
    }
    let data = null;
    try { data = res.status === 204 ? null : await res.json(); } catch { data = null; }
    return { ok: res.ok, status: res.status, id: data && data.id ? String(data.id) : null, data };
  };
  return {
    post: (msg) => call('POST', '?wait=true', msg),
    edit: (id, { username, avatar_url, ...msg }) => call('PATCH', `/messages/${id}`, msg),   // the sender is set when posting
    remove: (id) => call('DELETE', `/messages/${id}`),
    about: () => call('GET', ''),                                      // (data.channel_id: where it posts)
  };
}
