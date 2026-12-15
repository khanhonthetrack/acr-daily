// Twitch subs, alerts and sounds (the user, 2 Dec 2026: the channel is a Twitch Affiliate; drivers who subscribe get a
// badge everywhere, an achievement that stays and looks of their own; the stream shows subs, gifts, Bits, raids and
// follows with effects (src/twitchalerts.js), and viewers play sounds with Channel Points, as on DLR's stream).
// Nothing here gives credits or changes a time.
//
//   The channel, once: the admin presses CONNECT TWITCH (admin page) and signs in to Twitch as the channel
//   (TWITCH_CHANNEL). Today's subscribers are read, the "Play a sound" Channel Points reward is made, and Twitch's
//   EventSub is set up to tell us of every new sub, gift, cheer, raid, follow and redemption. The channel's sign-in is
//   KEPT (its refresh token, encrypted with a key from TWITCH_CLIENT_SECRET): a redemption is fulfilled or refunded with
//   it, and cancelling it would end Twitch's permission, and EventSub with it. Connect again to read the list afresh.
//   A driver: LINK TWITCH on their driver page, a Twitch sign-in asking for nothing but who they are (thrown away
//   straight after). One Twitch account per driver. Their Twitch name shows on their driver page; UNLINK takes it away.
//
//   GET  /auth/twitch/link            a signed-in driver -> Twitch -> /auth/twitch/callback -> their driver page
//   POST /api/me/twitch/unlink
//   POST /api/twitch/eventsub         Twitch's EventSub (signed with TWITCH_EVENTSUB_SECRET)
//   GET  /api/broadcast/twitch?since=seq  the overlays' alerts and sounds (the last day's), oldest first; under
//                                     /api/broadcast/ so the ACR DAILY app's overlay server passes it through
//   POST /api/admin/twitch/connect    -> {url}: the channel's Twitch sign-in
//   POST /api/admin/twitch/sounds     {sounds: [names], cost}: what viewers may play, and the reward's price
//   POST /api/admin/twitch/test       {kind, sound?}: a pretend alert on the overlays
//   GET  /api/admin/twitch            what is set up
//
//   TWITCH_CHANNEL, TWITCH_CLIENT_ID (wrangler.toml), TWITCH_CLIENT_SECRET, TWITCH_EVENTSUB_SECRET (Worker secrets).
//   The Twitch application needs https://acrdaily.com/auth/twitch/callback as an OAuth Redirect URL.
import { badWord } from './wordfilter.js';
import { checkAchievements } from './achievements.js';

const ID = 'https://id.twitch.tv/oauth2';
const HELIX = 'https://api.twitch.tv/helix';
const TICKET_MS = 600000;
const ALERT_DAYS = 1;
const MAX_ALERTS = 30;
const MAX_SUB_PAGES = 20;                 // 2,000 subscribers read at a connect (EventSub keeps it after that)
export const SOUND_GAP_MS = 12000;        // one sound after another: the sound board plays 10 s at most
export const SOUND_WAIT_MS = 60000;       // a sound that would wait longer than this: refunded ("busy")
export const MAX_SOUNDS = 40;
export const REWARD_TITLE = 'Play a sound';
export const SUB_MARK = '💜';             // by a subscriber's name, wherever names are drawn (src/shop.js lookOf)
// (channel:manage:predictions and user:write:chat: the stream bets, src/streambets.js, 15 Dec 2026)
export const BROADCASTER_SCOPES = ['channel:read:subscriptions', 'bits:read', 'moderator:read:followers', 'channel:manage:redemptions',
  'channel:manage:predictions', 'user:write:chat'];

const utf8 = new TextEncoder();
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
const b64url = (s) => btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const unb64url = (s) => atob(s.replace(/-/g, '+').replace(/_/g, '/'));
const sameStr = (a, b) => {
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
};
async function hmacHex(secret, msg) {
  const key = await crypto.subtle.importKey('raw', utf8.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return hex(await crypto.subtle.sign('HMAC', key, utf8.encode(msg)));
}

const channelOf = (env) => {
  const ch = String(env.TWITCH_CHANNEL || '').trim().toLowerCase();
  return /^[a-z0-9_]{3,25}$/.test(ch) ? ch : null;
};
export const twitchReady = (env) => !!(channelOf(env) && env.TWITCH_CLIENT_ID && env.TWITCH_CLIENT_SECRET);
const tierOf = (t) => ({ 1000: 1, 2000: 2, 3000: 3 })[String(t)] || 1;

/** A name as the overlay and pages show it: short, no control characters, "Someone" for a bad word. */
export function alertName(n, anon = false) {
  if (anon) return 'Anonymous';
  const s = String(n == null ? '' : n).replace(/[\u0000-\u001f\u007f<>]/g, '').trim().slice(0, 25);
  return !s || badWord(s) ? 'Someone' : s;
}

// ---- the channel's refresh token, kept encrypted (AES-GCM; the key from TWITCH_CLIENT_SECRET, without which the token
// is of no use anyway)
async function tokenKey(env) {
  const raw = await crypto.subtle.digest('SHA-256', utf8.encode(`twitch-refresh|${String(env.TWITCH_CLIENT_SECRET || '')}`));
  return crypto.subtle.importKey('raw', raw, { name: 'AES-GCM' }, false, ['encrypt', 'decrypt']);
}
export async function sealToken(env, token) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, await tokenKey(env), utf8.encode(token)));
  return b64url(String.fromCharCode(...iv, ...ct));
}
export async function openToken(env, sealed) {
  try {
    const b = Uint8Array.from(unb64url(String(sealed || '')), (c) => c.charCodeAt(0));
    const pt = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b.slice(0, 12) }, await tokenKey(env), b.slice(12));
    return new TextDecoder().decode(pt);
  } catch {
    return null;
  }
}

// ---- tickets: what a Twitch sign-in needs until Twitch sends the browser back (as index.js's Steam ones), signed with
// a key of their own so a Steam ticket is never a Twitch one
async function ticket(env, t, now) {
  const payload = b64url(JSON.stringify({ ...t, e: now + TICKET_MS, r: crypto.randomUUID().slice(0, 8) }));
  return `${payload}.${await hmacHex(`twitch|${env.ADMIN_KEY || 'dev'}`, payload)}`;
}
export async function readTwitchTicket(env, tk, now = Date.now()) {
  const [payload, sig, extra] = String(tk || '').split('.');
  if (!payload || !sig || extra !== undefined || !sameStr(sig, await hmacHex(`twitch|${env.ADMIN_KEY || 'dev'}`, payload))) return null;
  try {
    const t = JSON.parse(unb64url(payload));
    return t && (t.k === 'link' || t.k === 'bc') && Number(t.e) > now ? t : null;
  } catch {
    return null;
  }
}

export function authorizeUrl(env, origin, state, scopes = []) {
  const p = new URLSearchParams({ response_type: 'code', client_id: env.TWITCH_CLIENT_ID,
    redirect_uri: `${origin}/auth/twitch/callback`, scope: scopes.join(' '), state, force_verify: 'true' });
  return `${ID}/authorize?${p}`;
}

// ---- Twitch's API
const form = (o) => ({ method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams(o).toString() });
/** A sign-in's code -> {access, refresh} | null. */
async function userToken(env, origin, code, fetcher) {
  const r = await fetcher(`${ID}/token`, form({ client_id: env.TWITCH_CLIENT_ID, client_secret: env.TWITCH_CLIENT_SECRET,
    code, grant_type: 'authorization_code', redirect_uri: `${origin}/auth/twitch/callback` }));
  const j = r.ok ? await r.json().catch(() => null) : null;
  return j && j.access_token ? { access: j.access_token, refresh: j.refresh_token || null } : null;
}
const revoke = (env, token, fetcher) => fetcher(`${ID}/revoke`, form({ client_id: env.TWITCH_CLIENT_ID, token })).catch(() => null);
async function appToken(env, fetcher) {
  const r = await fetcher(`${ID}/token`, form({ client_id: env.TWITCH_CLIENT_ID, client_secret: env.TWITCH_CLIENT_SECRET,
    grant_type: 'client_credentials' }));
  const j = r.ok ? await r.json().catch(() => null) : null;
  if (!j || !j.access_token) throw new Error(`Twitch refused the app's credentials (${r.status})`);
  return j.access_token;
}
export const helix = (env, token, fetcher) => (path, init = {}) => fetcher(`${HELIX}${path}`, { ...init,
  headers: { 'Client-Id': env.TWITCH_CLIENT_ID, Authorization: `Bearer ${token}`, ...(init.headers || {}) } });
export const jsonBody = (method, o) => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(o) });
async function twitchUser(env, token, fetcher) {
  const r = await helix(env, token, fetcher)('/users');
  const u = r.ok ? ((await r.json().catch(() => ({}))).data || [])[0] : null;
  return u && u.id ? { id: String(u.id), login: String(u.login || '').toLowerCase(), name: alertName(u.display_name || u.login) } : null;
}

export const channelRow = (env) => env.DB.prepare('SELECT * FROM twitch_channel WHERE id = 1').first();

/** The channel's access token now, from its kept refresh token (Twitch may hand a new refresh token: kept) -> token | null. */
export async function channelToken(env, fetcher, row) {
  row = row || await channelRow(env);
  const refresh = row && await openToken(env, row.refresh);
  if (!refresh) return null;
  const r = await fetcher(`${ID}/token`, form({ client_id: env.TWITCH_CLIENT_ID, client_secret: env.TWITCH_CLIENT_SECRET,
    grant_type: 'refresh_token', refresh_token: refresh }));
  const j = r.ok ? await r.json().catch(() => null) : null;
  if (!j || !j.access_token) {
    if (r.status === 400 || r.status === 401) {
      await env.DB.prepare('UPDATE twitch_channel SET revoked = ? WHERE id = 1').bind('the channel\'s sign-in ended: connect again').run();
    }
    return null;
  }
  if (j.refresh_token && j.refresh_token !== refresh) {
    await env.DB.prepare('UPDATE twitch_channel SET refresh = ? WHERE id = 1').bind(await sealToken(env, j.refresh_token)).run();
  }
  return j.access_token;
}

/** The EventSub subscriptions the channel needs (broadcaster id b; the sound reward's id, when there is one). */
export const eventSubs = (b, rewardId = null) => [
  { type: 'channel.subscribe', version: '1', condition: { broadcaster_user_id: b } },
  { type: 'channel.subscription.end', version: '1', condition: { broadcaster_user_id: b } },
  { type: 'channel.subscription.gift', version: '1', condition: { broadcaster_user_id: b } },
  { type: 'channel.subscription.message', version: '1', condition: { broadcaster_user_id: b } },
  { type: 'channel.cheer', version: '1', condition: { broadcaster_user_id: b } },
  { type: 'channel.raid', version: '1', condition: { to_broadcaster_user_id: b } },
  { type: 'channel.follow', version: '2', condition: { broadcaster_user_id: b, moderator_user_id: b } },
  ...(rewardId ? [{ type: 'channel.channel_points_custom_reward_redemption.add', version: '1',
    condition: { broadcaster_user_id: b, reward_id: rewardId } }] : []),
];

// ---- sounds
const norm = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9]/g, '');
/** A sound list as kept: names of letters, digits, spaces, dashes and underscores, lower case, once each. */
export function cleanSounds(list) {
  const out = [];
  for (const s of Array.isArray(list) ? list : String(list || '').split(/[,\n]/)) {
    const n = String(s).trim().toLowerCase().replace(/\s+/g, ' ');
    if (/^[a-z0-9][a-z0-9 _-]{0,29}$/.test(n) && !out.some((o) => norm(o) === norm(n))) out.push(n);
  }
  return out.slice(0, MAX_SOUNDS);
}
/** What a viewer typed -> the sound's name, or null: the name itself, else the one name it starts, else a word of it. */
export function pickSound(sounds, input) {
  const t = norm(input);
  if (!t) return null;
  const exact = sounds.find((s) => norm(s) === t);
  if (exact) return exact;
  const starts = sounds.filter((s) => norm(s).startsWith(t));
  if (starts.length === 1) return starts[0];
  for (const w of String(input).toLowerCase().split(/\s+/)) {
    const hit = sounds.find((s) => norm(s) === norm(w));
    if (hit) return hit;
  }
  return null;
}
const rewardPrompt = (sounds) => {
  const p = sounds.length ? `Type one: ${sounds.join(', ')}` : 'No sounds yet';
  return p.length > 200 ? `${p.slice(0, 196)}...` : p;
};

/** The "Play a sound" reward, made (or found again) for the channel -> {id} | {error}. */
async function ensureReward(env, h, b, row) {
  const sounds = JSON.parse((row && row.sounds) || '[]');
  const cost = (row && row.sound_cost) || 300;
  if (row && row.reward_id) {
    const r = await h(`/channel_points/custom_rewards?broadcaster_id=${b}&id=${encodeURIComponent(row.reward_id)}&only_manageable_rewards=true`);
    if (r.ok && ((await r.json().catch(() => ({}))).data || []).length) return { id: row.reward_id };
  }
  const r = await h(`/channel_points/custom_rewards?broadcaster_id=${b}`, jsonBody('POST', { title: REWARD_TITLE, cost,
    prompt: rewardPrompt(sounds), is_user_input_required: true, is_global_cooldown_enabled: true, global_cooldown_seconds: 10,
    background_color: '#9146FF' }));
  if (r.ok) {
    const id = (((await r.json().catch(() => ({}))).data || [])[0] || {}).id;
    if (id) return { id };
  }
  if (r.status === 400) {        // (a reward of that title already there, made by hand: it can't be managed by the app)
    return { error: `Channel Points reward (${r.status}: delete any "${REWARD_TITLE}" reward made by hand, then connect again)` };
  }
  return { error: `Channel Points reward (${r.status})` };
}

/** POST /api/admin/twitch/sounds {sounds, cost}: kept, and the reward's prompt and price changed to match. */
export async function setSounds(env, body, { fetcher = fetch, now = Date.now() } = {}) {
  const row = await channelRow(env);
  if (!row) return { error: 'connect Twitch first' };
  const sounds = cleanSounds(body && body.sounds);
  const cost = Math.max(1, Math.min(1000000, Math.round(Number(body && body.cost) || row.sound_cost || 300)));
  await env.DB.prepare('UPDATE twitch_channel SET sounds = ?, sound_cost = ?, updated = ? WHERE id = 1').bind(JSON.stringify(sounds), cost, now).run();
  let reward = 'not changed on Twitch (no reward yet: connect again)';
  if (row.reward_id) {
    const token = await channelToken(env, fetcher, row);
    if (!token) reward = 'not changed on Twitch: the channel\'s sign-in ended, connect again';
    else {
      const r = await helix(env, token, fetcher)(`/channel_points/custom_rewards?broadcaster_id=${row.broadcaster_id}&id=${encodeURIComponent(row.reward_id)}`,
        jsonBody('PATCH', { cost, prompt: rewardPrompt(sounds) }));
      reward = r.ok ? 'changed on Twitch' : `Twitch answered ${r.status}`;
    }
  }
  return { sounds, cost, reward };
}

/** A redemption's end on Twitch: FULFILLED (the points spent) or CANCELED (the points back). */
async function settleRedemption(env, row, e, status, fetcher) {
  const token = await channelToken(env, fetcher, row);
  if (!token) return false;
  const r = await helix(env, token, fetcher)(`/channel_points/custom_rewards/redemptions?broadcaster_id=${row.broadcaster_id}` +
    `&reward_id=${encodeURIComponent(e.reward.id)}&id=${encodeURIComponent(e.id)}`, jsonBody('PATCH', { status }));
  return r.ok;
}

/** A "Play a sound" redemption: the sound found and given its turn (refunded when there is none, or the wait is long). */
async function soundRedeemed(env, msgId, e, now, fetcher) {
  const row = await channelRow(env);
  if (!row || !e || !e.reward || e.reward.id !== row.reward_id) return;
  const sound = pickSound(JSON.parse(row.sounds || '[]'), e.user_input);
  const at = Math.max(now, row.next_sound || 0);
  if (!sound || at - now > SOUND_WAIT_MS) {
    await settleRedemption(env, row, e, 'CANCELED', fetcher);
    return;
  }
  // its turn taken only if nobody took it meanwhile (the next_sound read above still there)
  const r = await env.DB.prepare('UPDATE twitch_channel SET next_sound = ? WHERE id = 1 AND next_sound = ?').bind(at + SOUND_GAP_MS, row.next_sound || 0).run();
  if (!r.meta.changes) {
    await settleRedemption(env, row, e, 'CANCELED', fetcher);
    return;
  }
  await env.DB.prepare('INSERT OR IGNORE INTO twitch_alerts (id, kind, name, sound, at) VALUES (?, ?, ?, ?, ?)')
    .bind(msgId, 'sound', alertName(e.user_name || e.user_login), sound, at).run();
  await settleRedemption(env, row, e, 'FULFILLED', fetcher);
}

// ---- the sub list
const subStmt = (env, s, now) => env.DB.prepare(`INSERT INTO twitch_subs (twitch_id, login, tier, gift, updated) VALUES (?, ?, ?, ?, ?)
  ON CONFLICT (twitch_id) DO UPDATE SET login = excluded.login, tier = excluded.tier, gift = excluded.gift, updated = excluded.updated`)
  .bind(String(s.id), s.login || null, s.tier, s.gift ? 1 : 0, now);

/** The linked drivers among these Twitch ids: their achievements checked (the Twitch one), a few at a time. */
async function checkLinked(env, twitchIds, now) {
  if (!twitchIds.length) return;
  const { results } = await env.DB.prepare('SELECT steam_id FROM twitch_links WHERE twitch_id IN (SELECT value FROM json_each(?)) LIMIT 50')
    .bind(JSON.stringify(twitchIds)).all();
  if (results.length) await checkAchievements(env, results.map((r) => r.steam_id), now);
}

/** Whether this driver subscribes now -> tier (1-3) or 0. */
export async function subTierOf(env, steamId) {
  const r = await env.DB.prepare(`SELECT s.tier FROM twitch_links l JOIN twitch_subs s ON s.twitch_id = l.twitch_id
    WHERE l.steam_id = ?`).bind(steamId).first();
  return r ? r.tier : 0;
}

/** A driver's Twitch for their driver page: {login, name, url, sub} or null. */
export const twitchOfDriverStmt = (env, steamId) => env.DB.prepare(`SELECT l.login, l.name, s.tier FROM twitch_links l
  LEFT JOIN twitch_subs s ON s.twitch_id = l.twitch_id WHERE l.steam_id = ?`).bind(steamId);
export const twitchOut = (r) => (r ? { login: r.login, name: r.name, url: `https://www.twitch.tv/${encodeURIComponent(r.login)}`, sub: r.tier || 0 } : null);
export async function twitchOfDriver(env, steamId) {
  return twitchOut(await twitchOfDriverStmt(env, steamId).first());
}

// ---- EventSub
/** The three headers checked: HMAC-SHA256 of id + timestamp + body; over ten minutes old is refused (a replay). */
export async function eventSubOk(env, headers, raw, now = Date.now()) {
  const secret = String(env.TWITCH_EVENTSUB_SECRET || '').trim();
  const id = headers.get('Twitch-Eventsub-Message-Id'), ts = headers.get('Twitch-Eventsub-Message-Timestamp');
  const sig = String(headers.get('Twitch-Eventsub-Message-Signature') || '').toLowerCase();
  if (!secret || !id || !ts || !sig) return false;
  const at = Date.parse(ts);
  if (!Number.isFinite(at) || Math.abs(now - at) > 600000) return false;
  return sameStr(sig, `sha256=${await hmacHex(secret, id + ts + raw)}`);
}

/** One notification -> {alert?, sub?: {...}|null, end?: id}: what it does, worked out apart from the database. */
export function eventChange(type, e) {
  e = e || {};
  const sub = () => ({ id: String(e.user_id), login: e.user_login || null, tier: tierOf(e.tier), gift: !!e.is_gift });
  switch (type) {
    case 'channel.subscribe':
      return { sub: sub(), alert: e.is_gift ? null : { kind: 'sub', name: alertName(e.user_name || e.user_login), tier: tierOf(e.tier) } };
    case 'channel.subscription.end':
      return { end: String(e.user_id) };
    case 'channel.subscription.message':
      return { sub: { ...sub(), gift: false }, alert: { kind: 'resub', name: alertName(e.user_name || e.user_login),
        amount: Math.max(1, Math.floor(+e.cumulative_months || 1)), tier: tierOf(e.tier) } };
    case 'channel.subscription.gift':
      return { alert: { kind: 'gift', name: alertName(e.user_name || e.user_login, !!e.is_anonymous),
        amount: Math.max(1, Math.floor(+e.total || 1)), tier: tierOf(e.tier) } };
    case 'channel.cheer':
      return { alert: { kind: 'cheer', name: alertName(e.user_name || e.user_login, !!e.is_anonymous), amount: Math.max(1, Math.floor(+e.bits || 1)) } };
    case 'channel.raid':
      return { alert: { kind: 'raid', name: alertName(e.from_broadcaster_user_name || e.from_broadcaster_user_login),
        amount: Math.max(0, Math.floor(+e.viewers || 0)) } };
    case 'channel.follow':
      return { alert: { kind: 'follow', name: alertName(e.user_name || e.user_login) } };
    case 'channel.channel_points_custom_reward_redemption.add':
      return { redeem: true };
    default:
      return {};
  }
}

const alertStmt = (env, id, a, at) => env.DB.prepare('INSERT OR IGNORE INTO twitch_alerts (id, kind, name, amount, tier, sound, at) VALUES (?, ?, ?, ?, ?, ?, ?)')
  .bind(id, a.kind, a.name, a.amount ?? null, a.tier ?? null, a.sound ?? null, at);

/** POST /api/twitch/eventsub. */
export async function eventSubHook(req, env, { now = Date.now(), lookChanged = async () => {}, fetcher = fetch } = {}) {
  const raw = await req.text();
  if (!env.TWITCH_EVENTSUB_SECRET) return new Response('not set up', { status: 503 });
  if (!(await eventSubOk(env, req.headers, raw, now))) return new Response('bad signature', { status: 403 });
  let body;
  try { body = JSON.parse(raw); } catch { return new Response('bad body', { status: 400 }); }
  const kind = req.headers.get('Twitch-Eventsub-Message-Type');
  if (kind === 'webhook_callback_verification') {
    return new Response(String(body.challenge || ''), { headers: { 'Content-Type': 'text/plain' } });
  }
  if (kind === 'revocation') {
    // (shown on the admin page: Twitch stopped sending this; connect again)
    const s = body.subscription || {};
    console.error('twitch eventsub revoked', s.type, s.status);
    await env.DB.prepare('UPDATE twitch_channel SET revoked = ? WHERE id = 1')
      .bind(`${String(s.type || '?').slice(0, 80)}: ${String(s.status || '?').slice(0, 60)}`).run().catch(() => null);
    return new Response(null, { status: 204 });
  }
  if (kind !== 'notification') return new Response(null, { status: 204 });
  const id = String(req.headers.get('Twitch-Eventsub-Message-Id')).slice(0, 80);
  const c = eventChange(body.subscription && body.subscription.type, body.event);
  if (c.redeem) {
    // a redemption sent twice: settled once (the sound's alert is kept under the redemption's own id)
    const rid = `redeem:${String((body.event && body.event.id) || id).slice(0, 80)}`;
    if (!await env.DB.prepare('SELECT 1 AS x FROM twitch_alerts WHERE id = ?').bind(rid).first()) {
      await soundRedeemed(env, rid, body.event, now, fetcher);
    }
    return new Response(null, { status: 204 });
  }
  const stmts = [];
  if (c.alert) stmts.push(alertStmt(env, id, c.alert, now));
  if (c.sub && c.sub.id && c.sub.id !== 'undefined') stmts.push(subStmt(env, c.sub, now));
  if (c.end) stmts.push(env.DB.prepare('DELETE FROM twitch_subs WHERE twitch_id = ?').bind(c.end));
  if (stmts.length) await env.DB.batch(stmts);
  if (c.sub || c.end) {
    const tid = c.sub ? c.sub.id : c.end;
    if (await env.DB.prepare('SELECT 1 AS x FROM twitch_links WHERE twitch_id = ?').bind(tid).first()) {
      if (c.sub) await checkLinked(env, [tid], now);
      await lookChanged();
    }
  }
  return new Response(null, { status: 204 });
}

/**
 * GET /api/broadcast/twitch?since=seq -> {now, seq, alerts: [{seq, kind, name, amount, tier, sound, at}]}, oldest first.
 * seq: the newest there is (an overlay's first look starts from it: nothing old shown). A sound's at: when it plays
 * (now: the server's clock, to play it on time whatever the PC's clock says).
 */
export async function recentAlerts(env, since, now = Date.now()) {
  const from = Math.max(0, Math.floor(Number(since) || 0));
  const [list, top] = await env.DB.batch([
    env.DB.prepare(`SELECT seq, kind, name, amount, tier, sound, at FROM twitch_alerts WHERE seq > ? AND at > ?
      ORDER BY seq DESC LIMIT ?`).bind(from, now - ALERT_DAYS * 86400000, MAX_ALERTS),
    env.DB.prepare('SELECT COALESCE(MAX(seq), 0) AS seq FROM twitch_alerts'),
  ]);
  return { now, seq: top.results[0].seq, alerts: list.results.reverse() };
}

/** The cron's (hourly): alerts over a day old go. */
export const alertsCleanupStmt = (env, now) => env.DB.prepare('DELETE FROM twitch_alerts WHERE at < ?').bind(now - ALERT_DAYS * 86400000);

/** POST /api/admin/twitch/test {kind, sound?}: a pretend alert (a sound: the first on the list, or the one named). */
export const TEST_KINDS = ['follow', 'sub', 'resub', 'gift', 'cheer', 'raid', 'sound'];
export async function testAlert(env, body, now = Date.now()) {
  const kind = TEST_KINDS.includes(body && body.kind) ? body.kind : null;
  if (!kind) return { error: `kind: one of ${TEST_KINDS.join(', ')}` };
  const pick = (a) => a[Math.floor(Math.random() * a.length)];
  const a = { kind, name: pick(['Test Viewer', 'RallyFan_99', 'Gravel Gremlin', 'FlatOutFinn']) };
  if (kind === 'sub') a.tier = pick([1, 1, 2, 3]);
  if (kind === 'resub') Object.assign(a, { tier: 1, amount: pick([2, 6, 13, 24]) });
  if (kind === 'gift') Object.assign(a, { tier: 1, amount: pick([1, 5, 10, 50]) });
  if (kind === 'cheer') a.amount = pick([100, 500, 1000, 5000, 10000]);
  if (kind === 'raid') a.amount = pick([8, 42, 150]);
  if (kind === 'sound') {
    const row = await channelRow(env);
    const sounds = row ? JSON.parse(row.sounds || '[]') : [];
    a.sound = (body.sound && pickSound(sounds, body.sound)) || sounds[0] || String(body.sound || 'test').slice(0, 30);
  }
  await alertStmt(env, `test-${crypto.randomUUID()}`, a, now).run();
  return { ok: true, alert: a };
}

// ---- the sign-ins
/** GET /auth/twitch/link: me signed in (website cookie) -> Twitch. */
export async function linkStart(env, origin, me, now = Date.now()) {
  if (!twitchReady(env)) return { error: 'Twitch is not set up' };
  if (!me) return { login: `/login?next=${encodeURIComponent('/auth/twitch/link')}` };
  return { url: authorizeUrl(env, origin, await ticket(env, { k: 'link', s: me.steam_id }, now)) };
}

/** POST /api/admin/twitch/connect -> {url}. */
export async function connectStart(env, origin, now = Date.now()) {
  if (!twitchReady(env)) return { error: 'set TWITCH_CHANNEL, TWITCH_CLIENT_ID and TWITCH_CLIENT_SECRET first' };
  if (!env.TWITCH_EVENTSUB_SECRET) return { error: 'set the TWITCH_EVENTSUB_SECRET secret first (10 to 100 characters)' };
  return { url: authorizeUrl(env, origin, await ticket(env, { k: 'bc' }, now), BROADCASTER_SCOPES) };
}

/**
 * GET /auth/twitch/callback -> {redirect} | {error, title}. me: the website's signed-in driver.
 * A driver: linked (one Twitch account per driver, one driver per account), Twitch's token revoked straight after.
 * The channel: today's subscribers read, the sound reward made, EventSub set up, the sign-in kept (see the top).
 */
export async function twitchCallback(env, url, me, { fetcher = fetch, now = Date.now(), lookChanged = async () => {} } = {}) {
  const t = await readTwitchTicket(env, url.searchParams.get('state'), now);
  if (!t) return { title: 'Twitch sign-in expired', error: 'Start again from your driver page.' };
  if (url.searchParams.get('error')) {
    return { redirect: t.k === 'link' ? `/d/${t.s}?twitch=cancelled` : '/admin?twitch=cancelled' };
  }
  const code = url.searchParams.get('code');
  if (!code) return { title: 'Twitch sign-in failed', error: 'Twitch sent no answer.' };
  const tok = await userToken(env, url.origin, code, fetcher);
  if (!tok) return { title: 'Twitch sign-in failed', error: 'Twitch did not confirm this sign-in. Try again.' };
  let keep = false;
  try {
    const u = await twitchUser(env, tok.access, fetcher);
    if (!u) return { title: 'Twitch sign-in failed', error: 'Twitch did not say who you are. Try again.' };
    if (t.k === 'link') return await linkDone(env, t, u, me, now, lookChanged);
    const r = await connectDone(env, url.origin, u, tok, fetcher, now, lookChanged);
    keep = !!r.redirect;
    return r;
  } finally {
    // a driver's (or the wrong account's) sign-in is thrown away; the channel's is kept: revoking it would end
    // Twitch's permission for the app, and every EventSub subscription with it
    if (!keep) await revoke(env, tok.access, fetcher);
  }
}
async function linkDone(env, t, u, signedIn, now, lookChanged) {
  if (!signedIn || signedIn.steam_id !== t.s) {
    return { title: 'Signed in as someone else', error: 'Sign in on the website as the driver who pressed LINK TWITCH, then try again.' };
  }
  const other = await env.DB.prepare('SELECT steam_id FROM twitch_links WHERE twitch_id = ? AND steam_id != ?').bind(u.id, t.s).first();
  if (other) return { redirect: `/d/${t.s}?twitch=taken` };
  await env.DB.prepare(`INSERT INTO twitch_links (steam_id, twitch_id, login, name, linked) VALUES (?, ?, ?, ?, ?)
    ON CONFLICT (steam_id) DO UPDATE SET twitch_id = excluded.twitch_id, login = excluded.login, name = excluded.name, linked = excluded.linked`)
    .bind(t.s, u.id, u.login, u.name, now).run();
  await checkAchievements(env, [t.s], now);
  await lookChanged();
  return { redirect: `/d/${t.s}?twitch=linked` };
}

async function connectDone(env, origin, u, tok, fetcher, now, lookChanged) {
  if (u.login !== channelOf(env)) {
    return { title: 'Not the channel', error: `That was ${u.login} on Twitch: sign in as ${channelOf(env)}.` };
  }
  if (!tok.refresh) return { title: 'Twitch sign-in failed', error: 'Twitch sent no refresh token. Try again.' };
  // today's subscribers, in place of the old list
  const subs = [];
  const h = helix(env, tok.access, fetcher);
  let cursor = '';
  for (let page = 0; page < MAX_SUB_PAGES; page++) {
    const r = await h(`/subscriptions?broadcaster_id=${u.id}&first=100${cursor ? `&after=${encodeURIComponent(cursor)}` : ''}`);
    if (!r.ok) return { title: 'Twitch refused the subscriber list', error: `Twitch answered ${r.status}.` };
    const j = await r.json();
    for (const s of j.data || []) subs.push({ id: String(s.user_id), login: s.user_login || null, tier: tierOf(s.tier), gift: !!s.is_gift });
    cursor = j.pagination && j.pagination.cursor;
    if (!cursor) break;
  }
  const failed = [];
  // the channel's row: its sign-in kept, then the sound reward (made by this app, so its redemptions can be settled)
  const before = await channelRow(env);
  await env.DB.prepare(`INSERT INTO twitch_channel (id, broadcaster_id, login, refresh, revoked, updated) VALUES (1, ?, ?, ?, NULL, ?)
    ON CONFLICT (id) DO UPDATE SET broadcaster_id = excluded.broadcaster_id, login = excluded.login, refresh = excluded.refresh,
      revoked = NULL, updated = excluded.updated`).bind(u.id, u.login, await sealToken(env, tok.refresh), now).run();
  const reward = await ensureReward(env, h, u.id, before && before.broadcaster_id === u.id ? before : null);
  if (reward.error) failed.push(reward.error);
  await env.DB.prepare('UPDATE twitch_channel SET reward_id = ? WHERE id = 1').bind(reward.id || null).run();
  await env.DB.batch([
    env.DB.prepare('DELETE FROM twitch_subs WHERE twitch_id NOT IN (SELECT json_extract(value, \'$.id\') FROM json_each(?))').bind(JSON.stringify(subs)),
    env.DB.prepare(`INSERT INTO twitch_subs (twitch_id, login, tier, gift, updated)
        SELECT json_extract(value, '$.id'), json_extract(value, '$.login'), json_extract(value, '$.tier'), json_extract(value, '$.gift'), ?
        FROM json_each(?) WHERE true
      ON CONFLICT (twitch_id) DO UPDATE SET login = excluded.login, tier = excluded.tier, gift = excluded.gift, updated = excluded.updated`)
      .bind(now, JSON.stringify(subs.map((s) => ({ ...s, gift: s.gift ? 1 : 0 })))),
  ]);
  // EventSub: what is missing set up with the app's token (Twitch checks the channel granted the scopes above); a
  // redemption subscription for an old reward deleted
  const app = await appToken(env, fetcher);
  const ha = helix(env, app, fetcher);
  const have = new Set();
  const callback = `${origin}/api/twitch/eventsub`;
  const lr = await ha('/eventsub/subscriptions');
  if (lr.ok) {
    for (const s of (await lr.json()).data || []) {
      if (!s.transport || s.transport.callback !== callback) continue;
      const stale = s.status !== 'enabled' && s.status !== 'webhook_callback_verification_pending';
      const oldReward = s.type === 'channel.channel_points_custom_reward_redemption.add' && (s.condition || {}).reward_id !== reward.id;
      if (stale || oldReward) await ha(`/eventsub/subscriptions?id=${encodeURIComponent(s.id)}`, { method: 'DELETE' });
      else have.add(s.type);
    }
  }
  for (const s of eventSubs(u.id, reward.id || null)) {
    if (have.has(s.type)) continue;
    const r = await ha('/eventsub/subscriptions', jsonBody('POST', { ...s, transport: { method: 'webhook', callback,
      secret: String(env.TWITCH_EVENTSUB_SECRET).trim() } }));
    if (!r.ok && r.status !== 409) failed.push(`${s.type} (${r.status})`);
  }
  await checkLinked(env, subs.map((s) => s.id), now);
  await lookChanged();
  const q = new URLSearchParams({ twitch: 'connected', subs: String(subs.length) });
  if (failed.length) q.set('failed', failed.join(', '));
  return { redirect: `/admin?${q}` };
}

/** POST /api/me/twitch/unlink. */
export async function unlink(env, me, lookChanged = async () => {}) {
  const r = await env.DB.prepare('DELETE FROM twitch_links WHERE steam_id = ?').bind(me.steam_id).run();
  if (r.meta.changes) await lookChanged();
  return { ok: true };
}

/** GET /api/admin/twitch: {ready, channel, subs, linked, linkedSubs, alerts, connected, revoked, reward, sounds, cost,
 *  eventsub: [{type, status}] | null}. */
export async function adminTwitch(env, origin, { fetcher = fetch } = {}) {
  const [n, ch] = await env.DB.batch([env.DB.prepare(`SELECT (SELECT COUNT(*) FROM twitch_subs) AS subs, (SELECT COUNT(*) FROM twitch_links) AS linked,
    (SELECT COUNT(*) FROM twitch_links l JOIN twitch_subs s ON s.twitch_id = l.twitch_id) AS linked_subs,
    (SELECT COUNT(*) FROM twitch_alerts) AS alerts`), env.DB.prepare('SELECT login, refresh IS NOT NULL AS kept, reward_id, sounds, sound_cost, revoked, updated FROM twitch_channel WHERE id = 1')]);
  const c = n.results[0], row = ch.results[0] || null;
  let eventsub = null;
  if (twitchReady(env)) {
    try {
      const r = await helix(env, await appToken(env, fetcher), fetcher)('/eventsub/subscriptions');
      if (r.ok) eventsub = ((await r.json()).data || []).filter((s) => s.transport && s.transport.callback === `${origin}/api/twitch/eventsub`)
        .map((s) => ({ type: s.type, status: s.status }));
    } catch { /* (Twitch not answering: shown as unknown) */ }
  }
  return { ready: twitchReady(env), secret: !!env.TWITCH_EVENTSUB_SECRET, channel: channelOf(env), subs: c.subs, linked: c.linked,
    linkedSubs: c.linked_subs, alerts: c.alerts, eventsub, connected: !!(row && row.kept), connectedAt: row ? row.updated : null,
    revoked: row ? row.revoked : null, reward: !!(row && row.reward_id), sounds: row ? JSON.parse(row.sounds || '[]') : [],
    cost: row ? row.sound_cost : 300, tests: TEST_KINDS };
}
