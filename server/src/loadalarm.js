// How many requests got an error, and a word to the staff when it is too many (docs/database-load.md): on 31 Dec 2026 it began at 15:30 and nobody
// knew before 1 January's evening, when one request in five failed (#257, #258).
//
// Each instance of the Worker counts in its memory. About every two minutes one instance in each of Cloudflare's locations writes its own count into
// the database (`cache`, state:load:<the five minutes>:<anything>): a sample, not every request, and less than one write a second from all of them.
// The cron adds up the last five minutes, twice; more than SHARE in both is an alarm. What was said last is read from the channel itself: no state to
// lose, and it works while the database answers nothing at all.
//
//   ALARM_CHANNEL  the channel's id (wrangler.toml): one that @everyone can't see and the bot can (see it, send, read its history). "": only the log

import { whenBusy } from './dbmeter.js';

const RUN_MS = 5 * 60000;                     // (the cron's: wrangler.toml [triggers])
const TELL_MS = 60000, TURN_S = 120;          // an instance has something to say after this long; one at most says it in a location in this long
const LOOK_MS = 15000;                        // ... whether it is its turn: looked at this often
const KEEP_MS = 20 * 60000;                   // the counts' rows (the hourly cleanup, cache.js dropExpired)
const SHARE = 0.02, FEW = 100;                // too many; and fewer requests than this in five minutes say nothing
const GAP_MS = 30 * 60000;                    // between two messages
const VIEW_CHANNEL = 1n << 10n;
const KEY = 'state:load:';

const counts = () => ({ n: 0, bad: 0, busy: 0 });            // requests, those that got an error, those of them the database refused (503)
const add = (to, x) => { for (const k of Object.keys(counts())) to[k] += Number(x[k]) || 0; return to; };

const LOAD = { ...counts(), since: 0, look: 0 };             // (this instance's, not told yet)
const startAnew = (now) => Object.assign(LOAD, counts(), { since: now, look: now + TELL_MS });

/** A request answered with this status: counted, and told to the database behind the answer when it is time. Nothing without Cloudflare's cache
 *  (the tests, a server elsewhere): then nobody can know whose turn it is. */
export function answered(env, ctx, status, now = Date.now()) {
  const cache = typeof caches !== 'undefined' && caches.default;
  if (!cache || !ctx || !ctx.waitUntil) return;
  if (!(now >= LOAD.since && now - LOAD.since < RUN_MS)) startAnew(now);   // (older than a run of the cron: news no more)
  LOAD.n += 1;
  if (status >= 500) LOAD.bad += 1;
  if (status === 503) LOAD.busy += 1;
  if (now < LOAD.look) return;
  LOAD.look = now + LOOK_MS;
  ctx.waitUntil(tell(env, cache, now).catch((e) => { if (!/overloaded/.test(String(e))) console.error('load count', e); }));
}
async function tell(env, cache, now) {
  const turn = 'https://acrdaily.com/_turn/load';
  if (await cache.match(turn)) return;
  await cache.put(turn, new Response('1', { headers: { 'Cache-Control': `max-age=${TURN_S}` } }));
  const mine = add(counts(), LOAD);                    // (what comes in while it is written counts for the next time)
  startAnew(now);
  try {
    await env.DB.prepare('INSERT INTO cache (key, body, expires) VALUES (?, ?, ?)')
      .bind(`${KEY}${Math.floor(now / RUN_MS)}:${crypto.randomUUID()}`, JSON.stringify(mine), now + KEEP_MS).run();
  } catch (e) {
    add(LOAD, mine);                                   // refused: told with the next ones, or the alarm would hear of the good minutes alone
    throw e;
  }
}

const pct = (a, b) => `${b ? (100 * a / b).toFixed(1) : '0.0'} %`;

/** One run of the cron. api: the bot's (discordfaq.js faqApi), or null. -> what it did, in a word; {wrong}: why it couldn't. */
export async function alarmTick(env, now, api, { busy = whenBusy } = {}) {
  const at = Math.floor(now / RUN_MS), two = [counts(), counts()];   // the five minutes before the last five, the last five
  let rows = null;
  try {
    rows = (await busy(() => env.DB.prepare('SELECT key, body FROM cache WHERE key >= ? AND key < ?').bind(`${KEY}${at - 2}:`, `${KEY}${at}:`).all()
      .catch((e) => { throw Error(`overloaded, or worse: ${e}`); }))).results;   // (whatever the error, asked again: it only looks)
  } catch (e) { console.error('load: the database answers nothing', e); }
  const silent = !rows;                                // (five times in half a minute: as bad as it gets, no second run to wait for)
  for (const r of rows || []) add(two[r.key.startsWith(`${KEY}${at - 1}:`) ? 1 : 0], JSON.parse(r.body));
  const both = add(add(counts(), two[0]), two[1]), over = two.map((w) => w.bad > SHARE * w.n), known = two.every((w) => w.n >= FEW);
  const bad = silent || (known && over[0] && over[1]), good = !silent && known && !over[0] && !over[1];
  if (!silent) (over[1] ? console.error : console.log)('load ' + JSON.stringify(two[1]));
  const id = String(env.ALARM_CHANNEL || '').trim();
  if (!id) return 'off';
  if (!bad && !good) return 'nothing to say';
  if (!api) return { wrong: 'the Discord bot is off (DISCORD_BOT_TOKEN)' };
  return say(api, id, bad, bad ? badWords(env, both, silent) : goodWords(both), now);
}

const TROUBLE = '**The site is having trouble.**', FINE = '**The site is fine again.**';
const badWords = (env, w, silent) => [TROUBLE, silent ? 'The database answers nothing at all: even this check got no answer, five times in half a minute.'
  : `In the last 10 minutes ${pct(w.bad, w.n)} of requests got an error (${pct(w.busy, w.n)}: the database was too busy).`,
'Drivers may see "The server is busy". The app sends starts and results again, so they can come in late.',
...(env.SOURCE_URL ? [`What to do: <${env.SOURCE_URL}/blob/main/docs/database-load.md>`] : [])].join('\n');
const goodWords = (w) => `${FINE}\nIn the last 10 minutes ${pct(w.bad, w.n)} of requests got an error.`;

/** In the channel: trouble once, and once that it is over, half an hour between two. */
async function say(api, id, bad, content, now) {
  const ch = await api.channel(id);
  if (!ch.ok) return { wrong: `the alarm's channel: Discord answered ${ch.status}` };
  const all = (ch.data.permission_overwrites || []).find((o) => String(o.id) === String(api.guildId));
  if (!all || !(BigInt(all.deny || 0) & VIEW_CHANNEL)) return { wrong: 'the alarm\'s channel is open to everybody: it takes one that @everyone can\'t see' };
  const r = await api.messages(id);
  // (without the right to read the history Discord answers an empty list: said every five minutes then, all night)
  if (!r.ok || !Array.isArray(r.data) || (!r.data.length && ch.data.last_message_id)) return { wrong: `the alarm's channel: let the bot read its history (Discord answered ${r.status})` };
  const last = r.data.find((m) => m.author && m.author.bot && (m.content.startsWith(TROUBLE) || m.content.startsWith(FINE)));   // (the newest first)
  const was = !!last && last.content.startsWith(TROUBLE);
  if (bad === was) return bad ? 'said already' : 'fine';
  if (last && now - Date.parse(last.timestamp) < GAP_MS) return 'said something a moment ago';
  const p = await api.post(id, { content, allowed_mentions: { parse: [] } });
  return p.ok ? (bad ? 'alarm' : 'over') : { wrong: `the alarm: Discord answered ${p.status}` };
}
