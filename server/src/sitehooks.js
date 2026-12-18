// Webhooks for community websites (#119): a championship's owner, or a rally's maker, gives the address of their own
// site, and once each of its events has closed (its grace for late stages over) the server POSTs its results there as
// JSON: the event as the public API's /api/v1/events/<id> gives it, and, for a championship's event in a season, that
// season's tables as /api/v1/championships/<id>/standings gives them. The same shapes, so a site reading the API reads
// these too (src/publicapi.js; documented at /developers).
//
//   POST <their address>
//   Content-Type: application/json
//   X-ACR-Event: event.results | test
//   X-ACR-Delivery: <id>                  the same for every try of one delivery
//   X-ACR-Signature: sha256=<hex>         HMAC-SHA256 of the body with the key shown to the owner
//   {type, delivery, sent, event, championship}
//
// A 2xx answer is a delivery. 410 Gone forgets the address. Anything else, or no answer within 10 s, is tried again on
// the next runs (every 5 minutes) for a day, then given up. The cron (src/index.js) runs siteHookTick; the settings are
// leaguesapi.js's 'sitehook' actions (siteHookSetting).
//
// What is sent is what anyone may read on the website after the event (hidden things are shown once it closes), so a
// site gets nothing a visitor couldn't. The address is the owner's: it is shown only to them.

import { LIMITS } from './leagues.js';

export const SITE_HOOK = { maxLen: 500, perRun: 5, timeoutMs: 10000, tryForMs: 24 * 3600000 };

/** An address a site may be given: https, a name (not an IP, not this machine or a private network), no password in
 *  it. -> the URL as text, or null. */
export function hookUrl(raw) {
  const s = String(raw || '').trim();
  if (!s || s.length > SITE_HOOK.maxLen) return null;
  let u;
  try { u = new URL(s); } catch { return null; }
  if (u.protocol !== 'https:' || u.username || u.password || (u.port && u.port !== '443')) return null;
  const h = u.hostname.toLowerCase();
  if (!h.includes('.') || /^[\d.]+$/.test(h) || h.startsWith('[') || /(^|\.)(localhost|local|internal|lan|home|arpa)$/.test(h)) return null;
  return u.toString();
}

const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');

/** A new key: 32 random bytes, hex. */
export function newKey() {
  const b = new Uint8Array(32);
  crypto.getRandomValues(b);
  return hex(b);
}

/** HMAC-SHA256 of body with key, hex: what X-ACR-Signature carries after "sha256=". */
export async function sign(key, body) {
  const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(key), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return hex(await crypto.subtle.sign('HMAC', k, new TextEncoder().encode(body)));
}

/** POST payload to url, signed with key: -> {ok, status} (status 0: not reachable, or too slow). */
export async function deliver(url, key, type, delivery, payload, fetchFn = fetch) {
  const body = JSON.stringify(payload);
  const headers = { 'Content-Type': 'application/json', 'User-Agent': 'ACR-Daily-Webhooks/1 (+https://acrdaily.com/developers)',
    'X-ACR-Event': type, 'X-ACR-Delivery': delivery, 'X-ACR-Signature': `sha256=${await sign(key, body)}` };
  try {
    const signal = typeof AbortSignal !== 'undefined' && AbortSignal.timeout ? AbortSignal.timeout(SITE_HOOK.timeoutMs) : undefined;
    const res = await fetchFn(url, { method: 'POST', headers, body, redirect: 'manual', signal });
    return { ok: res.status >= 200 && res.status < 300, status: res.status };
  } catch {
    return { ok: false, status: 0 };
  }
}

/** The owner's view of the setting: {set, url, key} (only theirs: never shown to anyone else). */
export const hookView = (l) => (l.site_hook ? { set: true, url: l.site_hook, key: l.site_hook_key } : { set: false });

/** The test delivery the owner can send. */
export const testPayload = (l, site, now) => ({ type: 'test', delivery: `test-${l.id}-${now}`, sent: new Date(now).toISOString(),
  message: 'ACR Daily: this address will get each event\'s results once it closes.',
  championship: l.kind === 'league' ? { id: l.id, name: l.name, url: `${site}/l/${l.id}` } : null,
  // (a CUSTOM event's holder, kind 'live': cust<id>, #153)
  rally: l.kind === 'event' || l.kind === 'live' ? { id: l.id, name: l.name } : null });

/** {url} sets the address (a key made the first time; {newKey: true} makes another), {test} sends a test delivery,
 *  {remove} stops them. l: the leagues row (a championship, or a rally's holder). -> [status, body]. */
export async function siteHookSetting(env, l, b, now, site, fetchFn = fetch) {
  if (b.remove) {
    await env.DB.prepare('UPDATE leagues SET site_hook = NULL, site_hook_key = NULL WHERE id = ?').bind(l.id).run();
    return [200, { siteHook: { set: false } }];
  }
  if (b.test) {
    if (!l.site_hook) return [409, { error: 'no website address set' }];
    const p = testPayload(l, site, now);
    const r = await deliver(l.site_hook, l.site_hook_key, 'test', p.delivery, p, fetchFn);
    return r.ok ? [200, { sent: true, status: r.status }]
      : [502, { error: `your site answered ${r.status || 'nothing'}: it should answer 2xx within 10 seconds` }];
  }
  const url = hookUrl(b.url);
  if (!url) return [400, { error: 'give your site\'s https:// address (a name, not an IP address)' }];
  const key = !l.site_hook_key || b.newKey ? newKey() : l.site_hook_key;
  // events already over aren't sent: the deliveries start from now on
  await env.DB.batch([env.DB.prepare('UPDATE leagues SET site_hook = ?, site_hook_key = ? WHERE id = ?').bind(url, key, l.id),
    env.DB.prepare('UPDATE league_events SET hooked_results = ?1 WHERE league_id = ?2 AND hooked_results IS NULL AND closes + ?3 <= ?1')
      .bind(now, l.id, LIMITS.graceMs)]);
  return [200, { siteHook: { set: true, url, key } }];
}

/** Send the results due (events closed, their grace over, not yet sent) to their sites: a few a run.
 *  call(path): the public API at path (/api/v1/...), as anyone reads it -> Response. -> [{event, status}] */
export async function siteHookTick(env, now, call, fetchFn = fetch) {
  const { results: evs } = await env.DB.prepare(`SELECT e.id, e.closes, e.season_id, l.id AS league_id, l.name AS league_name,
    l.kind, l.code, l.public, l.site_hook, l.site_hook_key FROM league_events e JOIN leagues l ON l.id = e.league_id
    WHERE l.site_hook IS NOT NULL AND e.hooked_results IS NULL AND e.closes + ?2 <= ?1 ORDER BY e.closes LIMIT ?3`)
    .bind(now, LIMITS.graceMs, SITE_HOOK.perRun).all();
  const out = [];
  const read = async (path) => {
    const res = await call(path);
    return res.ok ? res.json() : null;
  };
  for (const ev of evs) {
    const code = ev.code ? `?code=${encodeURIComponent(ev.code)}` : '';
    const event = await read(`/api/v1/events/${ev.id}${code}`);
    let championship = null;
    if (event && ev.kind === 'league') {
      const q = ev.season_id ? `?season=${ev.season_id}${ev.code ? `&code=${encodeURIComponent(ev.code)}` : ''}` : code;
      const st = ev.season_id ? await read(`/api/v1/championships/${ev.league_id}/standings${q}`) : null;
      championship = st ? { ...st.championship, season: (st.seasons || [])[0] || null }
        : { id: ev.league_id, name: ev.league_name, season: null };
    }
    let status = null, done = false;
    if (!event) done = now > ev.closes + LIMITS.graceMs + SITE_HOOK.tryForMs;   // (the API didn't answer: later, for a day)
    else {
      const delivery = `event-${ev.id}`;
      const r = await deliver(ev.site_hook, ev.site_hook_key, 'event.results', delivery,
        { type: 'event.results', delivery, sent: new Date(now).toISOString(), event, championship }, fetchFn);
      status = r.status;
      if (r.status === 410) await env.DB.prepare('UPDATE leagues SET site_hook = NULL, site_hook_key = NULL WHERE id = ?').bind(ev.league_id).run();
      done = r.ok || r.status === 410 || now > ev.closes + LIMITS.graceMs + SITE_HOOK.tryForMs;
    }
    out.push({ event: ev.id, status, done });
    if (done) await env.DB.prepare('UPDATE league_events SET hooked_results = ? WHERE id = ?').bind(now, ev.id).run();
  }
  return out;
}
