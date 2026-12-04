// COMMUNITY SERVERS (the user, 4 Dec 2026: "Build community relay servers and dedicated servers app for it"). The game
// has lobbies but no server anyone can run; ACR Daily's own part that needs one is the live relay (live/relay.py): the
// ghost cars, WATCH / TV and a crew's voice. A player or a club can now run one (the ACR Daily Server app, or relay.py
// with its server code) and their events send their drivers to it: a championship's (and a rally's), a custom event's.
// Everything else (results, standings, the dailies) stays here; the dailies' ghost cars stay on ACR Daily's relay.
//
// Its own key: each server has a secret (32 random bytes, hex) that signs its drivers' tickets (src/livetickets.js, the
// ticket carries r: its id) and its heartbeat. Its owner gets it once as the SERVER CODE '<id>.<secret>' (a new one
// any time: the old one stops working). It never sees ACR Daily's key, and a ticket for one server is no good on another.
//
// Before events can use it a server is approved: by an admin, or at once when its owner is a community organizer
// (players.organizer). A public one can be picked by any organizer's event, a private one by its owner's only.
//
//   GET  /api/relays                    the approved servers (public, and mine), my own with their state
//   POST /api/relays                    a new one {name, region, url, public} -> {id, code} (the code shown this once)
//   POST /api/relays/:id/edit           {name, region, url, public} (its owner)
//   POST /api/relays/:id/newcode        a new server code -> {code}; the old one stops working
//   POST /api/relays/:id/remove         taken off (events using it go back to ACR Daily's)
//   POST /api/relays/heartbeat          the server itself, each minute: {id, ts, drivers, version, sig}
//   GET  /api/live/relay?room=          the app: the server of a relay room ('ev:<event>', 'live:<event>', 'cu:<custom
//                                       event>') -> {relay: {id, name, url} | null (ACR Daily's)}
//   POST /api/admin/relays/:id/approve  {on} (src/index.js, the admin key)
//   GET  /servers                       the page: the servers, hosting one, mine

import { text } from './leagues.js';
import { t, tq } from './i18n.js';
import { shell } from './leaguepages.js';

export const RELAY = {
  perOwner: 3,
  regions: ['Europe', 'North America', 'South America', 'Asia', 'Oceania', 'Africa', 'Middle East'],
  onlineMs: 3 * 60000,              // a heartbeat this recent: online (the server sends one a minute)
  skewMs: 5 * 60000,                // a heartbeat's own time this near the server's
  name: [3, 40],
};

const json = (data, status = 200) => new Response(JSON.stringify(data), {
  status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });
const err = (msg, status = 400) => json({ error: msg }, status);
const utf8 = new TextEncoder();
const hex = (bytes) => [...bytes].map((b) => b.toString(16).padStart(2, '0')).join('');
export const fromHex = (h) => Uint8Array.from(String(h).match(/../g) || [], (x) => parseInt(x, 16));

/** A new server key: 32 random bytes as 64 hex digits. */
export const newSecret = () => hex(crypto.getRandomValues(new Uint8Array(32)));
export const codeOf = (r) => `${r.id}.${r.secret}`;

/** The heartbeat's signature: hex HMAC-SHA256(key, 'hb|<id>|<ts>|<drivers>|<version>') (live/relay.py heartbeat_sig). */
export async function heartbeatSig(secretHex, id, ts, drivers, version) {
  const key = await crypto.subtle.importKey('raw', fromHex(secretHex), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return hex(new Uint8Array(await crypto.subtle.sign('HMAC', key, utf8.encode(`hb|${id}|${ts}|${drivers}|${version}`))));
}

const PRIVATE = /^(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|169\.254\.|0\.|\[?::1\]?$|.*\.local$|.*\.lan$)/i;

/** Where the apps connect, as its owner wrote it: 'host:port', 'ws://host:port', 'wss://host/path' -> a ws(s) URL
 *  ending /live (or the path given), or {error}. Not an address only its own network reaches. */
export function checkUrl(v) {
  let s = String(v == null ? '' : v).trim();
  if (!s) return { error: 'the address the apps connect to: host:port (e.g. 203.0.113.7:8765) or wss://your.host/live' };
  if (!/^wss?:\/\//i.test(s)) s = 'ws://' + s;
  let u;
  try { u = new URL(s); } catch { return { error: `"${String(v).slice(0, 80)}" is not an address: host:port or wss://your.host/live` }; }
  if (!/^wss?:$/.test(u.protocol) || !u.hostname || u.username || u.password || u.search || u.hash) return { error: 'the address: ws://host:port or wss://host/path' };
  if (PRIVATE.test(u.hostname)) return { error: `${u.hostname} is an address only your own network reaches: give the one other drivers reach (your public IP or a name, the port forwarded to the server)` };
  const path = u.pathname && u.pathname !== '/' ? u.pathname : '/live';
  if (!path.startsWith('/live')) return { error: 'the path must start /live (the relay answers there)' };
  return { value: `${u.protocol}//${u.host}${path}`.slice(0, 200) };
}

/** A server from its form: -> {value: {name, region, url, public}} or {error}. */
export function checkRelay(b) {
  if (!b || typeof b !== 'object') return { error: 'nothing sent' };
  const name = text(b.name, RELAY.name[1]);
  if (name.length < RELAY.name[0]) return { error: `give the server a name (${RELAY.name[0]} to ${RELAY.name[1]} characters)` };
  if (!RELAY.regions.includes(b.region)) return { error: `pick its region: ${RELAY.regions.join(', ')}` };
  const u = checkUrl(b.url);
  if (u.error) return u;
  return { value: { name, region: b.region, url: u.value, public: b.public === false || b.public === 0 ? 0 : 1 } };
}

const COLS = `r.id, r.owner, r.name, r.region, r.url, r.public, r.approved, r.seen, r.drivers, r.version, r.removed, r.created, p.name AS owner_name`;
const online = (r, now) => !!(r.seen && now - r.seen < RELAY.onlineMs);

/** A server as the pages and the apps see it (never its secret). */
export function relayOut(r, sid, now) {
  return { id: r.id, name: r.name, region: r.region, url: r.url, public: !!r.public, approved: !!r.approved,
    online: online(r, now), drivers: online(r, now) ? r.drivers || 0 : 0, version: r.version || null, seen: r.seen || null,
    owner: { steamId: r.owner, name: r.owner_name || '?' }, mine: !!sid && r.owner === sid };
}

/** Can this driver's events use this server? Approved, not removed, and public or theirs. */
export const usableBy = (r, sid) => !!r && !r.removed && !!r.approved && (!!r.public || r.owner === sid);

/** The server an event picks (relayId from its form): -> {value: id or null} or {error}. null / '' / 0: ACR Daily's. */
export async function pickRelay(env, relayId, sid) {
  if (relayId == null || relayId === '' || +relayId === 0) return { value: null };
  const r = await env.DB.prepare('SELECT * FROM relays WHERE id = ?').bind(Math.round(+relayId) || 0).first();
  if (!usableBy(r, sid)) return { error: 'that server is not one your events can use (approved, and public or yours)' };
  return { value: r.id };
}

/** A relay row by id (not removed, approved), as an app connects to it: {id, name, url} or null. */
async function liveRow(env, id) {
  if (!id) return null;
  const r = await env.DB.prepare('SELECT id, name, url, approved, removed FROM relays WHERE id = ?').bind(id).first();
  return r && !r.removed && r.approved ? { id: r.id, name: r.name, url: r.url } : null;
}

/** The server of a relay room (client/acr_daily/eventroom.py's tags): an event's ('ev:<id>', a ranked or custom session's
 *  'live:<id>') its league's or its custom event's; a custom event's own ('cu:<id>'). -> {id, name, url} or null. */
export async function relayForRoom(env, room) {
  const m = /^(ev|live|cu):(\d{1,12})$/.exec(String(room || '').trim().toLowerCase());
  if (!m) return null;
  if (m[1] === 'cu') {
    const c = await env.DB.prepare('SELECT relay_id FROM custom_events WHERE id = ?').bind(+m[2]).first();
    return liveRow(env, c && c.relay_id);
  }
  const ev = await env.DB.prepare('SELECT league_id FROM league_events WHERE id = ?').bind(+m[2]).first();
  if (!ev) return null;
  const cu = /^cust(\d+)$/.exec(String(ev.league_id));
  const row = cu ? await env.DB.prepare('SELECT relay_id FROM custom_events WHERE id = ?').bind(+cu[1]).first()
    : await env.DB.prepare('SELECT relay_id FROM leagues WHERE id = ?').bind(ev.league_id).first();
  return liveRow(env, row && row.relay_id);
}

/** A server's name and owner for an event's page (relay_id), or null. */
export async function relayLabel(env, id) {
  if (!id) return null;
  const r = await env.DB.prepare(`SELECT ${COLS} FROM relays r LEFT JOIN players p ON p.steam_id = r.owner WHERE r.id = ?`).bind(id).first();
  return r && !r.removed ? { id: r.id, name: r.name, region: r.region, owner: { steamId: r.owner, name: r.owner_name || '?' }, online: online(r, Date.now()) } : null;
}

async function readJson(req) {
  try { return await req.json(); } catch { return {}; }
}

export async function relaysApi(req, env, path, url, me, sameOrigin, now = Date.now()) {
  const post = req.method === 'POST';
  if (path === '/api/live/relay' && !post) {
    return json({ relay: await relayForRoom(env, url.searchParams.get('room')) });
  }
  if (path !== '/api/relays' && !path.startsWith('/api/relays/')) return null;
  if (path === '/api/relays/heartbeat' && post) {          // (the server itself: no session, its key)
    const b = await readJson(req);
    const id = Math.round(+b.id), ts = Math.round(+b.ts), drivers = Math.max(0, Math.min(100000, Math.round(+b.drivers) || 0));
    const version = String(b.version || '').replace(/[^\w.+-]/g, '').slice(0, 20);
    const r = Number.isFinite(id) && await env.DB.prepare('SELECT id, secret, removed FROM relays WHERE id = ?').bind(id).first();
    if (!r || r.removed) return err('no such server', 404);
    if (!Number.isFinite(ts) || Math.abs(now - ts) > RELAY.skewMs) return err("the server's clock is off: set it right", 409);
    if (String(b.sig || '') !== await heartbeatSig(r.secret, id, ts, drivers, version)) return err('wrong server code', 403);
    await env.DB.prepare('UPDATE relays SET seen = ?, drivers = ?, version = ? WHERE id = ?').bind(now, drivers, version || null, id).run();
    return json({ ok: true });
  }
  const sid = me ? me.steam_id : null;
  if (path === '/api/relays' && !post) {
    const { results } = await env.DB.prepare(`SELECT ${COLS} FROM relays r LEFT JOIN players p ON p.steam_id = r.owner
      WHERE r.removed = 0 AND ((r.approved IS NOT NULL AND r.public = 1) OR r.owner = ?) ORDER BY r.region, r.name LIMIT 300`).bind(sid || '').all();
    const all = results.map((r) => relayOut(r, sid, now));
    return json({ regions: RELAY.regions, perOwner: RELAY.perOwner, organizer: !!(me && me.organizer),
      relays: all.filter((r) => r.approved && (r.public || r.mine)), mine: all.filter((r) => r.mine) });
  }
  if (!post) return err('not found', 404);
  if (!sameOrigin) return err('not from this site', 403);
  if (!me) return err('sign in with Steam first', 401);
  if (me.banned) return err('this account is banned', 403);
  if (path === '/api/relays') {
    const c = checkRelay(await readJson(req));
    if (c.error) return err(c.error);
    const n = await env.DB.prepare('SELECT COUNT(*) AS n FROM relays WHERE owner = ? AND removed = 0').bind(sid).first();
    if (n.n >= RELAY.perOwner) return err(`you run ${RELAY.perOwner} servers already: remove one first`, 409);
    const v = c.value, secret = newSecret();
    const r = await env.DB.prepare(`INSERT INTO relays (owner, name, region, url, secret, public, approved, created, updated)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(sid, v.name, v.region, v.url, secret, v.public, me.organizer ? now : null, now, now).run();
    const id = r.meta.last_row_id;
    return json({ id, code: `${id}.${secret}`, approved: !!me.organizer });
  }
  const m = path.match(/^\/api\/relays\/(\d{1,9})\/(edit|newcode|remove)$/);
  if (!m) return err('not found', 404);
  const row = await env.DB.prepare('SELECT * FROM relays WHERE id = ?').bind(+m[1]).first();
  if (!row || row.removed) return err('no such server', 404);
  if (row.owner !== sid) return err('only its owner can do that', 403);
  if (m[2] === 'edit') {
    const c = checkRelay(await readJson(req));
    if (c.error) return err(c.error);
    // (a new address: the apps go somewhere else; an admin looks again unless its owner is an organizer)
    const again = c.value.url !== row.url && !me.organizer ? null : row.approved;
    await env.DB.prepare('UPDATE relays SET name = ?, region = ?, url = ?, public = ?, approved = ?, updated = ? WHERE id = ?')
      .bind(c.value.name, c.value.region, c.value.url, c.value.public, again, now, row.id).run();
    return json({ ok: true, approved: !!again });
  }
  if (m[2] === 'newcode') {
    const secret = newSecret();
    await env.DB.prepare('UPDATE relays SET secret = ?, updated = ? WHERE id = ?').bind(secret, now, row.id).run();
    return json({ code: `${row.id}.${secret}` });
  }
  await env.DB.batch([env.DB.prepare('UPDATE relays SET removed = 1, updated = ? WHERE id = ?').bind(now, row.id),
    env.DB.prepare('UPDATE leagues SET relay_id = NULL WHERE relay_id = ?').bind(row.id),
    env.DB.prepare('UPDATE custom_events SET relay_id = NULL WHERE relay_id = ?').bind(row.id)]);
  return json({ ok: true });
}

/** POST /api/admin/relays/:id/approve {on}: (src/index.js, behind the admin key). */
export async function approveRelay(env, id, on, now = Date.now()) {
  const r = await env.DB.prepare('UPDATE relays SET approved = ? WHERE id = ? RETURNING id, name').bind(on === false ? null : now, id).first();
  return r ? { ok: true, name: r.name, approved: on !== false } : null;
}

// ------------------------------------------------------------------ the page

const CSS = `<style>
.sv h2{margin:28px 0 10px}
.svl{width:100%;border-collapse:collapse}.svl td,.svl th{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
.svl th{font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--fg2)}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--fg3);margin-right:6px}.dot.on{background:var(--good)}
.svf{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}@media (max-width:700px){.svf{grid-template-columns:1fr}}
.svf label span{display:block;font-size:13px;color:var(--fg2);margin-bottom:4px}.svf input,.svf select{width:100%}
.code{font-family:Consolas,monospace;word-break:break-all;background:var(--panel);border:1px solid var(--line2);padding:10px;margin:8px 0;user-select:all}
.steps li{margin:6px 0;line-height:1.45}.mine{border:1px solid var(--line2);background:var(--panel);padding:14px 16px;margin:10px 0}
.mine .acts{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
</style>`;

/** /servers: the community servers, how to host one (the app to download, the code), my own. */
export function serversPage(env) {
  return shell(t('Community servers') + ' · ACR Daily', `${CSS}
  <div class="top sv"><div class="kick">${t('Multiplayer')}</div><h1>${t('Community servers')}</h1>
  <p class="note">${t('A community server carries the ghost cars, WATCH and TV, and the crews\' voice of the events that pick it: a championship\'s or a custom event\'s. Results and standings stay on ACR Daily. Host one near your drivers for less delay, for your club\'s events.')}</p></div>
  <div class="sv" id="p"><div class="empty">${t('Loading…')}</div></div>`, `
  navOn('ranked');
  var J=null;
  function opt(sel,v,t,cur){var o=el('option',null,t);o.value=v;if(v===cur)o.selected=true;sel.appendChild(o)}
  function ago(t){if(!t)return ${tq('never')};var s=Math.round((Date.now()-t)/1000);return s<90?${tq('just now')}:s<5400?F(${tq('{0} min ago')},Math.round(s/60)):new Date(t).toLocaleString()}
  function state(r){var d=el('span');add(d,el('span','dot'+(r.online?' on':'')),r.online?F(${tq('online · {0} drivers')},r.drivers):F(${tq('offline · last seen {0}')},ago(r.seen)));return d}
  function list(p){add(p,el('h2',null,${tq('The servers')}));
    if(!J.relays.length){add(p,el('div','empty',${tq('No community servers yet. Host the first one!')}));return}
    var t=el('table','svl'),h=el('tr');[${tq('Server')},${tq('Region')},${tq('Run by')},${tq('State')}].forEach(function(x){h.appendChild(el('th',null,x))});t.appendChild(h);
    J.relays.forEach(function(r){var o=el('a',null,r.owner.name);o.href='/d/'+r.owner.steamId;
      add(t,add(el('tr'),el('td',null,r.name+(r.public?'':' · '+${tq('private')})),el('td',null,TD(r.region)),add(el('td'),o),add(el('td'),state(r))))});
    var w=el('div','tablewrap');w.appendChild(t);p.appendChild(w);
    add(p,el('p','note',${tq('An organizer picks one for a championship (its page, as its owner) or for a custom event (its form). Its drivers’ apps then connect to it on that event’s stages.')}))}
  function codeBox(b,code){add(b,el('p',null,${tq('Your SERVER CODE: paste it into the ACR Daily Server app (or give it to relay.py). Keep it to yourself: it is shown this once. Lost it? Make a new one.')}));
    add(b,el('div','code',code))}
  function host(p){add(p,el('h2',null,${tq('Host a server')}));
    var ol=el('ol','steps');[${tq('Download the ACR Daily Server app (Windows) and run it on a PC that stays on while your events run. On Linux or a Raspberry Pi: python3 relay.py --server-code YOUR-CODE (live/README.md).')},
      ${tq('Let other drivers reach it: forward its TCP port (8765) on your router to that PC, or put it behind a tunnel that gives a wss:// address.')},
      ${tq('Register it below with that address. You get its SERVER CODE: paste it into the app and press START.')},
      ${tq('Once approved (at once for community organizers), pick it for your championship or custom event.')}].forEach(function(x){ol.appendChild(el('li',null,x))});p.appendChild(ol);
    var dl=el('a','btn small',${tq('Download ACR Daily Server (Windows)')});dl.href='/download/ACR-Daily-Server.exe';p.appendChild(dl);
    if(!ME){add(p,el('p','note',${tq('Sign in with Steam to register a server.')}));p.appendChild(steamBtn());return}
    if(J.mine.length>=J.perOwner){add(p,el('p','note',F(${tq('You run {0} servers: the most one driver can.')},J.perOwner)));return}
    var g=el('div','svf');g.style.marginTop='16px';p.appendChild(g);
    var nm=el('input');nm.type='text';nm.maxLength=40;nm.placeholder=${tq('e.g. Nordic Rally Club')};
    var rg=el('select');J.regions.forEach(function(x){opt(rg,x,TD(x),'Europe')});
    var ad=el('input');ad.type='text';ad.placeholder=${tq('203.0.113.7:8765 or wss://your.host/live')};
    var pb=el('select');opt(pb,'1',${tq('Public: any organizer’s events')},'1');opt(pb,'0',${tq('Private: my events only')},'1');
    function f(l,i){var x=el('label');add(x,el('span',null,l),i);g.appendChild(x)}
    f(${tq('Name')},nm);f(${tq('Region')},rg);f(${tq('Address the apps connect to')},ad);f(${tq('Who can use it')},pb);
    var b=el('button','btn',${tq('Register the server')});b.style.marginTop='14px';var m=el('div','msg');add(p,b,m);
    b.onclick=function(){b.disabled=true;api('/api/relays',{name:nm.value,region:rg.value,url:ad.value,public:pb.value==='1'}).then(function(j){
        var box=el('div','mine');codeBox(box,j.code);if(!j.approved)add(box,el('p','note',${tq('An admin approves it before events can use it.')}));
        p.insertBefore(box,b);b.remove();m.remove();load(true)},function(e){b.disabled=false;m.className='msg bad';m.textContent=e.message})}}
  function mine(p){if(!J.mine.length)return;add(p,el('h2',null,${tq('Your servers')}));
    J.mine.forEach(function(r){var b=el('div','mine');add(b,el('b',null,r.name),' · ',TD(r.region),' · ',r.url);add(b,add(el('div'),state(r)));
      add(b,el('p','note',r.approved?${tq('Approved: events can pick it.')}:${tq('Waiting for an admin to approve it.')}));
      var a=el('div','acts'),nc=el('button','btn ghost small',${tq('New server code')}),rm=el('button','btn ghost small',${tq('Remove')});
      nc.onclick=function(){if(!confirm(${tq('Make a new server code? The old one stops working: paste the new one into the server.')}))return;
        api('/api/relays/'+r.id+'/newcode',{}).then(function(j){codeBox(b,j.code);nc.remove()},function(e){alert(e.message)})};
      rm.onclick=function(){if(!confirm(${tq('Remove this server? Events using it go back to ACR Daily’s.')}))return;
        api('/api/relays/'+r.id+'/remove',{}).then(function(){load()},function(e){alert(e.message)})};
      add(a,nc,rm);b.appendChild(a);p.appendChild(b)})}
  function draw(keep){var p=$('p');if(!keep)p.innerHTML='';else{var old=p.querySelector('#lst');if(old)old.remove()}
    var lst=el('div');lst.id='lst';list(lst);mine(lst);if(keep){p.insertBefore(lst,p.firstChild);return}p.appendChild(lst);host(p)}
  function load(keep){return api('/api/relays').then(function(j){J=j;draw(keep)})}
  account().then(function(){return load()}).catch(function(e){$('p').innerHTML='';add($('p'),el('div','empty',e.message))});
  `, env);
}
