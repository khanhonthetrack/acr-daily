// Twitch subs and alerts (the user, 2 Dec 2026: the channel is a Twitch Affiliate; drivers who subscribe get a badge
// everywhere, an achievement that stays and looks of their own; the stream overlay shows subs, gifts, Bits, raids and
// follows). Nothing here gives credits or changes a time.
//
//   The channel, once: the admin presses CONNECT TWITCH (admin page) and signs in to Twitch as the channel
//   (TWITCH_CHANNEL). Its token is used there and then (today's subscribers read, Twitch's EventSub set up to tell us
//   of every new one) and thrown away: no Twitch sign-in is kept. Again whenever the list should be read afresh.
//   A driver: LINK TWITCH on their driver page, a Twitch sign-in asking for nothing but who they are. One Twitch
//   account per driver. Their Twitch name shows on their driver page; UNLINK takes it all away.
//
//   GET  /auth/twitch/link            a signed-in driver -> Twitch -> /auth/twitch/callback -> their driver page
//   POST /api/me/twitch/unlink
//   POST /api/twitch/eventsub         Twitch's EventSub (signed with TWITCH_EVENTSUB_SECRET)
//   GET  /api/twitch/alerts?after=ms  the overlay's alerts (the last day's, newest last)
//   POST /api/admin/twitch/connect    -> {url}: the channel's Twitch sign-in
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
export const SUB_MARK = '💜';             // by a subscriber's name, wherever names are drawn (src/shop.js lookOf)
export const BROADCASTER_SCOPES = ['channel:read:subscriptions', 'bits:read', 'moderator:read:followers'];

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
async function userToken(env, origin, code, fetcher) {
  const r = await fetcher(`${ID}/token`, form({ client_id: env.TWITCH_CLIENT_ID, client_secret: env.TWITCH_CLIENT_SECRET,
    code, grant_type: 'authorization_code', redirect_uri: `${origin}/auth/twitch/callback` }));
  const j = r.ok ? await r.json().catch(() => null) : null;
  return j && j.access_token ? j.access_token : null;
}
const revoke = (env, token, fetcher) => fetcher(`${ID}/revoke`, form({ client_id: env.TWITCH_CLIENT_ID, token })).catch(() => null);
async function appToken(env, fetcher) {
  const r = await fetcher(`${ID}/token`, form({ client_id: env.TWITCH_CLIENT_ID, client_secret: env.TWITCH_CLIENT_SECRET,
    grant_type: 'client_credentials' }));
  const j = r.ok ? await r.json().catch(() => null) : null;
  if (!j || !j.access_token) throw new Error(`Twitch refused the app's credentials (${r.status})`);
  return j.access_token;
}
const helix = (env, token, fetcher) => (path, init = {}) => fetcher(`${HELIX}${path}`, { ...init,
  headers: { 'Client-Id': env.TWITCH_CLIENT_ID, Authorization: `Bearer ${token}`, ...(init.headers || {}) } });
async function twitchUser(env, token, fetcher) {
  const r = await helix(env, token, fetcher)('/users');
  const u = r.ok ? ((await r.json().catch(() => ({}))).data || [])[0] : null;
  return u && u.id ? { id: String(u.id), login: String(u.login || '').toLowerCase(), name: alertName(u.display_name || u.login) } : null;
}

/** The EventSub subscriptions the channel needs (broadcaster id b). */
export const eventSubs = (b) => [
  { type: 'channel.subscribe', version: '1', condition: { broadcaster_user_id: b } },
  { type: 'channel.subscription.end', version: '1', condition: { broadcaster_user_id: b } },
  { type: 'channel.subscription.gift', version: '1', condition: { broadcaster_user_id: b } },
  { type: 'channel.subscription.message', version: '1', condition: { broadcaster_user_id: b } },
  { type: 'channel.cheer', version: '1', condition: { broadcaster_user_id: b } },
  { type: 'channel.raid', version: '1', condition: { to_broadcaster_user_id: b } },
  { type: 'channel.follow', version: '2', condition: { broadcaster_user_id: b, moderator_user_id: b } },
];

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
    default:
      return {};
  }
}

/** POST /api/twitch/eventsub. */
export async function eventSubHook(req, env, { now = Date.now(), lookChanged = async () => {} } = {}) {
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
    console.error('twitch eventsub revoked', body.subscription && body.subscription.type, body.subscription && body.subscription.status);
    return new Response(null, { status: 204 });
  }
  if (kind !== 'notification') return new Response(null, { status: 204 });
  const id = String(req.headers.get('Twitch-Eventsub-Message-Id')).slice(0, 80);
  const c = eventChange(body.subscription && body.subscription.type, body.event);
  const stmts = [];
  if (c.alert) {
    stmts.push(env.DB.prepare('INSERT OR IGNORE INTO twitch_alerts (id, kind, name, amount, tier, at) VALUES (?, ?, ?, ?, ?, ?)')
      .bind(id, c.alert.kind, c.alert.name, c.alert.amount ?? null, c.alert.tier ?? null, now));
  }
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

/** GET /api/twitch/alerts?after=ms -> {alerts: [{id, kind, name, amount, tier, at}]}, oldest first. */
export async function recentAlerts(env, after, now = Date.now()) {
  const since = Math.max(Number(after) || 0, now - ALERT_DAYS * 86400000);
  const { results } = await env.DB.prepare(`SELECT id, kind, name, amount, tier, at FROM twitch_alerts WHERE at > ?
    ORDER BY at DESC LIMIT ?`).bind(since, MAX_ALERTS).all();
  return { alerts: results.reverse() };
}

/** The cron's (hourly): alerts over a day old go. */
export const alertsCleanupStmt = (env, now) => env.DB.prepare('DELETE FROM twitch_alerts WHERE at < ?').bind(now - ALERT_DAYS * 86400000);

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
 * A driver: linked (one Twitch account per driver, one driver per account). The channel: today's subscribers read and
 * EventSub set up. Either way Twitch's token is revoked straight after.
 */
export async function twitchCallback(env, url, me, { fetcher = fetch, now = Date.now(), lookChanged = async () => {} } = {}) {
  const t = await readTwitchTicket(env, url.searchParams.get('state'), now);
  if (!t) return { title: 'Twitch sign-in expired', error: 'Start again from your driver page.' };
  if (url.searchParams.get('error')) {
    return { redirect: t.k === 'link' ? `/d/${t.s}?twitch=cancelled` : '/admin?twitch=cancelled' };
  }
  const code = url.searchParams.get('code');
  if (!code) return { title: 'Twitch sign-in failed', error: 'Twitch sent no answer.' };
  const token = await userToken(env, url.origin, code, fetcher);
  if (!token) return { title: 'Twitch sign-in failed', error: 'Twitch did not confirm this sign-in. Try again.' };
  try {
    const u = await twitchUser(env, token, fetcher);
    if (!u) return { title: 'Twitch sign-in failed', error: 'Twitch did not say who you are. Try again.' };
    if (t.k === 'link') return await linkDone(env, t, u, me, now, lookChanged);
    return await connectDone(env, url.origin, u, token, fetcher, now, lookChanged);
  } finally {
    await revoke(env, token, fetcher);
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

async function connectDone(env, origin, u, token, fetcher, now, lookChanged) {
  if (u.login !== channelOf(env)) {
    return { title: 'Not the channel', error: `That was ${u.login} on Twitch: sign in as ${channelOf(env)}.` };
  }
  // today's subscribers, in place of the old list
  const subs = [];
  const h = helix(env, token, fetcher);
  let cursor = '';
  for (let page = 0; page < MAX_SUB_PAGES; page++) {
    const r = await h(`/subscriptions?broadcaster_id=${u.id}&first=100${cursor ? `&after=${encodeURIComponent(cursor)}` : ''}`);
    if (!r.ok) return { title: 'Twitch refused the subscriber list', error: `Twitch answered ${r.status}.` };
    const j = await r.json();
    for (const s of j.data || []) subs.push({ id: String(s.user_id), login: s.user_login || null, tier: tierOf(s.tier), gift: !!s.is_gift });
    cursor = j.pagination && j.pagination.cursor;
    if (!cursor) break;
  }
  await env.DB.batch([
    env.DB.prepare('DELETE FROM twitch_subs WHERE twitch_id NOT IN (SELECT json_extract(value, \'$.id\') FROM json_each(?))').bind(JSON.stringify(subs)),
    env.DB.prepare(`INSERT INTO twitch_subs (twitch_id, login, tier, gift, updated)
        SELECT json_extract(value, '$.id'), json_extract(value, '$.login'), json_extract(value, '$.tier'), json_extract(value, '$.gift'), ?
        FROM json_each(?) WHERE true
      ON CONFLICT (twitch_id) DO UPDATE SET login = excluded.login, tier = excluded.tier, gift = excluded.gift, updated = excluded.updated`)
      .bind(now, JSON.stringify(subs.map((s) => ({ ...s, gift: s.gift ? 1 : 0 })))),
  ]);
  // EventSub: what is missing set up with the app's token (Twitch checks the channel granted the scopes above)
  const app = await appToken(env, fetcher);
  const ha = helix(env, app, fetcher);
  const have = new Set();
  const lr = await ha('/eventsub/subscriptions?status=enabled');
  if (lr.ok) for (const s of (await lr.json()).data || []) if (s.transport && s.transport.callback === `${origin}/api/twitch/eventsub`) have.add(s.type);
  const failed = [];
  for (const s of eventSubs(u.id)) {
    if (have.has(s.type)) continue;
    const r = await ha('/eventsub/subscriptions', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...s, transport: { method: 'webhook', callback: `${origin}/api/twitch/eventsub`,
        secret: String(env.TWITCH_EVENTSUB_SECRET).trim() } }) });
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

/** GET /api/admin/twitch: {ready, channel, subs, linked, linkedSubs, eventsub: [{type, status}] | null, alerts}. */
export async function adminTwitch(env, origin, { fetcher = fetch } = {}) {
  const [n] = await env.DB.batch([env.DB.prepare(`SELECT (SELECT COUNT(*) FROM twitch_subs) AS subs, (SELECT COUNT(*) FROM twitch_links) AS linked,
    (SELECT COUNT(*) FROM twitch_links l JOIN twitch_subs s ON s.twitch_id = l.twitch_id) AS linked_subs,
    (SELECT COUNT(*) FROM twitch_alerts) AS alerts`)]);
  const c = n.results[0];
  let eventsub = null;
  if (twitchReady(env)) {
    try {
      const r = await helix(env, await appToken(env, fetcher), fetcher)('/eventsub/subscriptions');
      if (r.ok) eventsub = ((await r.json()).data || []).filter((s) => s.transport && s.transport.callback === `${origin}/api/twitch/eventsub`)
        .map((s) => ({ type: s.type, status: s.status }));
    } catch { /* (Twitch not answering: shown as unknown) */ }
  }
  return { ready: twitchReady(env), secret: !!env.TWITCH_EVENTSUB_SECRET, channel: channelOf(env), subs: c.subs, linked: c.linked,
    linkedSubs: c.linked_subs, alerts: c.alerts, eventsub };
}
