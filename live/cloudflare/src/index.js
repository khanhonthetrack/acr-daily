// The live relay on Cloudflare: ghost cars, WATCH and CODRIVER's voice when two apps can't reach each other directly. The app connects to
// wss://live.acrdaily.com/live. A Worker of its own, apart from the site: if it stops, only these stop.
//
// All drivers are in ONE Durable Object, as WATCH follows a driver into any room. Nothing is stored. When it restarts (a deploy), the apps
// connect again by themselves within seconds.
import { Relay, MAX_CONNS } from './relay.js';
import { readTicketWith } from '../../../server/src/livetickets.js';

const HELLO_MS = 5000;                   // a connection says who it is within this
const BEAT_MS = 15000;                   // a word to every app, so no router on the way drops a quiet connection (a Worker can't send pings)
const NAMES_MS = 3600e3;                 // the stages' names in every language, asked again
const KEY_AGAIN_MS = 60e3;               // a ticket that fails: the key asked again (ADMIN_KEY changed?), at most this often

const unhex = (s) => (/^[0-9a-f]{64}$/i.test(s || '') ? Uint8Array.from(s.match(/../g), (h) => parseInt(h, 16)) : null);

export class LiveRelay {
  constructor(state, env) {
    this.env = env;
    this.key = null; this.keyAt = 0; this.namesAt = 0;
    // (LIVE_OPEN: names not checked, for tests on one PC only; wrangler.toml never sets it)
    this.relay = new Relay({ check: env.LIVE_OPEN === '1' ? null : (t) => this.check(t) });
  }

  /** The tickets' key: LIVE_KEY when it is set, else the site's, over the binding only this Worker has (server/src/index.js liveInternal). */
  async loadKey() {
    this.keyAt = Date.now();
    const own = unhex(this.env.LIVE_KEY);
    if (own) { this.key = own; return; }
    const r = await this.env.SITE.fetch('https://site/key');
    const key = r.ok ? unhex((await r.text()).trim()) : null;
    if (!key) throw new Error(`no key from the site (${r.status})`);
    this.key = key;
  }

  async check(ticket) {
    if (!this.key) await this.loadKey();
    const t = await readTicketWith(this.key, ticket);
    if (t || Date.now() - this.keyAt < KEY_AGAIN_MS) return t;
    await this.loadKey();
    return readTicketWith(this.key, ticket);
  }

  async loadNames() {
    if (Date.now() - this.namesAt < NAMES_MS || !this.env.SITE) return;
    this.namesAt = Date.now();
    try {
      const r = await this.env.SITE.fetch('https://site/stagenames');
      const { names } = r.ok ? await r.json() : {};
      if (names && Object.keys(names).length) this.relay.setStageNames(names);
    } catch (e) {                        // (the site away: the names as they were, asked again in 5 minutes)
      this.namesAt = Date.now() - NAMES_MS + 300e3;
      console.log('stage names not loaded:', String(e));
    }
  }

  beat() {
    if (this.timer) return;
    this.timer = setInterval(() => {
      if (!this.relay.conns.size) { clearInterval(this.timer); this.timer = null; return; }     // (nobody: the object may sleep)
      for (const c of [...this.relay.conns]) c.send('{"t":"ping"}');
      this.loadNames();
    }, BEAT_MS);
  }

  async fetch(req) {
    const url = new URL(req.url);
    if ((req.headers.get('Upgrade') || '').toLowerCase() !== 'websocket') {
      if (url.pathname === '/who') {
        const who = this.relay.who(url.searchParams.get('room') || '');
        return Response.json(who || { drivers: [] }, { status: who ? 200 : 404, headers: { 'Access-Control-Allow-Origin': '*' } });
      }
      return new Response(this.relay.status(), { headers: { 'Content-Type': 'text/plain' } });
    }
    if (this.relay.conns.size >= MAX_CONNS) return new Response(null, { status: 503 });
    const { 0: client, 1: ws } = new WebSocketPair();
    ws.accept();
    const c = this.relay.connect({ send: (text) => ws.send(text), close: () => ws.close(1000) });
    const late = setTimeout(() => { if (!c.hello) this.relay.drop(c); }, HELLO_MS);
    ws.addEventListener('message', (e) => { this.relay.message(c, e.data); });
    const end = () => { clearTimeout(late); this.relay.gone(c); try { ws.close(1000); } catch { /* closed already */ } };
    ws.addEventListener('close', end);
    ws.addEventListener('error', end);
    this.beat();
    this.loadNames();
    return new Response(null, { status: 101, webSocket: client });
  }
}

export default {
  async fetch(req, env) {
    const { pathname } = new URL(req.url), ws = (req.headers.get('Upgrade') || '').toLowerCase() === 'websocket';
    if (ws ? pathname !== '/live' : req.method !== 'GET' || !['/', '/who'].includes(pathname)) return new Response(null, { status: ws ? 403 : 404 });
    // (its home: Western Europe, where most drivers are. The hint counts only the first time it is made)
    return env.RELAY.get(env.RELAY.idFromName('all'), { locationHint: 'weur' }).fetch(req);
  },
};
