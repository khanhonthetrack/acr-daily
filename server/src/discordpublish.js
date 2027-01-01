// Discord servers that follow #live-timing (an announcement channel) get only what is published there: a message posted by our webhook stays
// in our own server until somebody presses Publish on it, so followers never saw a thing (a team's report, 1 Jan 2027). The bot account does it,
// once a message: the day's results and the live board. The board's later edits go to the followers with it, by Discord.
// The bot needs Send Messages and Manage Messages in the channel (the message is the webhook's, not its own).

const RETRY_MS = 15 * 60000;                     // after Discord said no, asked again this much later
const ALREADY = 40033, NOT_THIS_KIND = 50024;    // Discord's codes: published before; not an announcement channel

/** hook: src/discord.js webhook(); api: discordfaq.js faqApi(); store: {get(key) -> {id, hash, updated} | null, set(key, id, hash)}; keys: the
 *  messages' keys in the store ('board', 'day:2027-01-01'). What was published is kept under 'pub:<key>' ({id: the message, hash: how it went}).
 *  -> {<key>: 'published' | 'not an announcement channel' | 'error: ...'}, only what was tried now. */
export async function publishPosted({ hook, api, store, keys, now = Date.now() }) {
  const did = {};
  let channel = null;
  for (const key of keys) {
    const m = await store.get(key);
    if (!m || !m.id) continue;                   // (a day nobody drove: nothing posted)
    const pub = await store.get('pub:' + key);
    if (pub && pub.id === m.id && (pub.hash !== 'error' || now - (pub.updated || 0) < RETRY_MS)) continue;
    if (!channel) {
      const w = await hook.about();
      channel = w.ok && w.data && w.data.channel_id;
      if (!channel) return { ...did, [key]: `error: the webhook's channel: Discord answered ${w.status}` };
    }
    const r = await api.publish(channel, m.id), code = r.data && r.data.code;
    if (r.ok || code === ALREADY) did[key] = 'published';
    else if (code === NOT_THIS_KIND) did[key] = 'not an announcement channel';
    else did[key] = `error: Discord answered ${r.status}${code ? ` (${code}: ${r.data.message})` : ''}${r.status === 403 ? '; the bot needs Send Messages and Manage Messages there' : ''}`;
    await store.set('pub:' + key, m.id, did[key].startsWith('error') ? 'error' : did[key]);
  }
  return did;
}
