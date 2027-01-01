// The live relay's rooms: who hears whom. The same words and rules as live/relay.py (its top describes the protocol; the app's side is
// client/acr_daily/livelink.py), without its mesh of several relays. No network here: src/index.js gives it connections.
//
// A connection's socket is {send(text), close()}. Everything runs on one thread, a message at a time.

export const MAX_MSG = 16 * 1024;
export const MAX_RATE = 25;              // messages a second
export const MAX_CREW_RATE = 260;        // a crew's own ('x': voices when the apps can't reach each other directly)
export const FLOOD = 1000;               // messages in one second: no app of ours; closed (each message that comes in is paid for)
export const MAX_CONNS = 3000;
const MAX_WANT = 128, MAX_CREW_B = 4000, MAX_SAMPLES = 30, MAX_PENDING = 32;
export const NEAR_M = 600, NEAR_MAX = 12, FAR_EVERY = 10;
const STAND_EVERY = 6;                   // ... and of a standing car's: it sends every 0.5 s, so one in ten came just after the apps had
                                         // forgotten it (5 s, livelink.py STALE_S), again and again in a full room (relay.py: one in ten)
const SAME_START_M = 60, ANCHOR_M = 1500;
const CREW_ROOM = /^cp:[0-9]{1,12}$/;
const X_ROOMS = ['cp:', 'school:roam'];
const ROOM_TAGS_PUBLIC = ['school:roam'];

const cut = (s, n) => (s.length <= n ? s : [...s].slice(0, n).join(''));            // (whole characters, as Python counts them)
// eslint-disable-next-line no-control-regex
export const clean = (s, n) => cut(String(s || '').replace(/[\x00-\x1f\x7f]/g, ''), n);

const LETTERS = { ł: 'l', Ł: 'L', ø: 'o', Ø: 'O', đ: 'd', Đ: 'D', ß: 'ss', ẞ: 'SS', æ: 'ae', Æ: 'Ae', œ: 'oe', Œ: 'Oe', ı: 'i', ð: 'd', Ð: 'D', þ: 'th', Þ: 'Th' };
/** A name in plain letters (ASCII). Apps up to 0.3.2 write the others' names into the game's file as ASCII: with one é among the nearest
 *  the write failed and ALL their ghosts were gone (1 Jan 2027). No letter or digit left (ナナミ): "Driver" and the Steam id's last four. */
export function plain(name, sid) {
  const p = cut(name.normalize('NFKD').replace(/[^\x20-\x7e]/gu, (ch) => LETTERS[ch] || '').replace(/ +/g, ' ').trim(), 32).trim();
  return /[a-z0-9]/i.test(p) || p === name ? p : `Driver ${sid.slice(-4)}`.trim();
}

const num = (v) => typeof v === 'number' && Number.isFinite(v);
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

/** A stage name as compared: case, accents' forms, spaces and signs set aside, in any script. */
export const nameKey = (s) => clean(typeof s === 'string' ? s : '', 80).normalize('NFKC').replace(/[^\p{L}\p{N}]+/gu, '').toLowerCase();

/** The words of a stage's name that the game does not translate: its places, five letters or more, accents off. */
export const stageWords = (track) => new Set(clean(track, 80).normalize('NFD').toLowerCase().split(/[^\p{L}\p{N}]+/u).filter((w) => [...w].length >= 5));

export const goodAt = (at) => Array.isArray(at) && at.length === 2 && at.every((v) => num(v) && Math.abs(v) < 1e6);
const goodSample = (x) => Array.isArray(x) && x.length === 7 && x.every(num) && x[0] >= 0 && x[0] < 3600e3 * 3 && x.slice(1, 4).every((v) => Math.abs(v) < 1e6);
const goodDash = (x) => Array.isArray(x) && x.length === 7 && x.every(num) && x[0] >= 0 && x[0] < 3600e3 * 3 && x[1] >= 0 && x[1] < 1000
  && x[2] >= -1 && x[2] < 20 && x[3] >= 0 && x[3] < 30000 && x.slice(4).every((v) => v >= -1.5 && v <= 1.5);
const goodG = (x) => Array.isArray(x) && x.length === 3 && x.every((v) => num(v) && Math.abs(v) <= 50);

class Conn {
  constructor(id, socket, now) {
    this.id = id; this.socket = socket; this.at = now;
    this.name = this.plain = 'Driver'; this.car = ''; this.sid = ''; this.livery = ''; this.liveryId = null;
    this.hello = false; this.open = true;
    this.watch = true;                   // false: sends only (ghost cars off)
    this.room = null; this.track = ''; this.tag = '';
    this.pos = null;                     // where they are [x, z]
    this.sent = 0;                       // their sample messages so far (one in FAR_EVERY or STAND_EVERY goes to the far ones)
    this.near = null;                    // the ids of the drivers they get in full (null: not known, all)
    this.follow = null; this.crew = null; this.want = new Set();
    this.n = 0; this.xn = 0; this.second = 0;
    this.pending = null;                 // messages kept while the ticket is being checked
  }

  send(text) {
    if (!this.open) return;
    try { this.socket.send(text); } catch { /* gone: its close event follows */ }
  }
}

export class Relay {
  /** check(ticket) -> {s: Steam id, n: name} or null (no good ticket); it throws when it can't tell now. null: names not checked (tests). */
  constructor({ check = null, now = Date.now } = {}) {
    this.check = check; this.now = now;
    this.conns = new Set();
    this.rooms = new Map();              // id -> {id, name, at: where the stage starts, words, conns, nearAt}
    this.crews = new Map();              // 'cp:<n>' -> Set of Conn
    this.wanters = new Map();            // Steam id -> Set of Conn
    this.stageNames = new Map();
    this.nextRoom = 0;
    this.nextId = 10_000_000 + (Math.floor(now() / 1000) % 9000) * 1000;     // (other ids after a restart, below 2^31)
  }

  setStageNames(names) {
    this.stageNames = new Map(Object.entries(names || {}).filter(([k, v]) => typeof v === 'string' && nameKey(k)).map(([k, v]) => [nameKey(k), v]));
  }

  // ---- connections
  connect(socket) {
    const c = new Conn(++this.nextId, socket, this.now());
    this.conns.add(c);
    c.send(JSON.stringify({ t: 'welcome', id: c.id, node: 1 }));
    return c;
  }

  /** The connection is over (closed by either side). */
  gone(c) {
    if (!c.open) return;
    c.open = false; c.pending = null;
    this.conns.delete(c);
    this.crewLeave(c);
    this.setWant(c, []);
    this.leaveStage(c);
  }

  drop(c) {
    this.gone(c);
    try { c.socket.close(); } catch { /* closed already */ }
  }

  /** One text message. A promise only while a ticket is being checked. */
  message(c, data) {
    if (!c.open || typeof data !== 'string') return undefined;
    if (data.length > MAX_MSG) return this.drop(c);
    const second = Math.floor(this.now() / 1000);
    if (second !== c.second) { c.second = second; c.n = 0; c.xn = 0; }
    if (c.n + c.xn >= FLOOD) return this.drop(c);
    let m;
    try { m = JSON.parse(data); } catch { m = null; }
    if (m && m.t === 'x') { if (++c.xn > MAX_CREW_RATE) return undefined; } else if (++c.n > MAX_RATE) return undefined;
    if (!m || typeof m !== 'object' || Array.isArray(m)) return undefined;
    if (c.pending) { if (c.pending.length < MAX_PENDING) c.pending.push(m); return undefined; }   // (the app says hello and goes on at once)
    return this.handle(c, m);
  }

  handle(c, m) {
    if (m.t === 'hello') return this.hello(c, m);
    if (!c.hello) return undefined;
    if (m.t === 's' || m.t === 'track') this.onStage(c, m);
    else if (m.t === 'x') this.crewWord(c, m);
    else if (m.t === 'leave') this.leaveStage(c);
    else if (m.t === 'follow') {
      c.follow = Number.isInteger(m.id) && m.id > 0 ? m.id : null;
      if (c.follow !== null && c.near) c.near.add(c.follow);
    } else if (m.t === 'want') {
      if (Array.isArray(m.sids)) this.setWant(c, m.sids.slice(0, MAX_WANT).filter((s) => typeof s === 'string' && s.trim()).map((s) => clean(s, 32)));
    } else if (m.t === 'crew') {
      this.crewLeave(c);
      if (typeof m.room === 'string' && CREW_ROOM.test(m.room)) {
        c.crew = m.room;
        if (!this.crews.has(m.room)) this.crews.set(m.room, new Set());
        this.crews.get(m.room).add(c);
      }
    }
    return undefined;
  }

  async hello(c, m) {
    if (this.check) {
      c.pending = [];
      let tk;
      try { tk = await this.check(m.ticket); } catch { this.drop(c); return; }    // (can't tell now: the app tries again)
      if (!c.open) return;
      if (!tk) { c.send('{"t":"error","e":"ticket"}'); this.drop(c); return; }
      if (c.sid !== tk.s) for (const o of [...this.conns]) if (o !== c && o.sid === tk.s) this.drop(o);   // (the same driver again: the old one goes)
      c.sid = tk.s;
      c.name = clean(tk.n, 32).trim() || 'Driver';
    } else c.name = clean(m.name, 24).trim() || 'Driver';
    c.plain = plain(c.name, c.sid);
    c.car = clean(m.car, 48);
    c.livery = typeof m.livery === 'string' ? clean(m.livery, 80) : '';
    c.liveryId = Number.isInteger(m.liveryId) && m.liveryId > 0 && m.liveryId < 1e9 ? m.liveryId : null;
    c.watch = m.watch !== false;
    c.hello = true;
    const kept = c.pending || [];
    c.pending = null;
    for (let i = 0; i < kept.length && c.open; i++) {
      if (kept[i].t === 'hello') {                              // (another hello behind it: checked too, the rest after that)
        const p = this.hello(c, kept[i]);
        if (c.pending) c.pending.push(...kept.slice(i + 1));
        else for (const x of kept.slice(i + 1)) this.handle(c, x);
        await p;
        return;
      }
      this.handle(c, kept[i]);
    }
  }

  // ---- rooms
  roomName(track, tag) {
    const t = clean(track, 80), name = cut(nameKey(this.stageNames.get(nameKey(t)) ?? t), 48);
    const own = typeof tag === 'string' ? clean(tag, 40).toLowerCase().replace(/[^a-z0-9:_-]/g, '') : '';
    return name && own ? `${own}|${name}` : name;
  }

  /** The room for a driver on `track` whose stage starts at `at`: theirs if it still fits, else one of that name starting within ANCHOR_M
   *  ("Alsace Forêt" is two stages), else the same start line under a name in another language, else a new one. */
  roomFor(c, track, at, tag) {
    const name = this.roomName(track, tag);
    if (!name) return null;
    const start = goodAt(at) ? at : null;
    const fits = (r) => r.name === name && (!start || !r.at || dist(start, r.at) <= ANCHOR_M);
    if (c.room && fits(c.room)) { if (start && !c.room.at) c.room.at = start; return c.room; }
    for (const r of this.rooms.values()) if (fits(r)) return r;
    const words = stageWords(track), own = (n) => (n.includes('|') ? n.split('|')[0] : '');
    if (start && words.size) {
      for (const r of this.rooms.values()) {
        if (own(r.name) === own(name) && r.at && dist(start, r.at) <= SAME_START_M && [...words].some((w) => r.words.has(w))) return r;
      }
    }
    return { id: ++this.nextRoom, name, at: start, words, conns: new Set(), nearAt: -Infinity };
  }

  enter(c, room) {
    if (room === c.room) return;
    if (c.room) { const old = c.room; this.out(c); this.broadcast(old, JSON.stringify({ t: 'bye', id: c.id })); }
    c.room = room;
    this.rooms.set(room.id, room);
    room.conns.add(c);
    room.nearAt = -Infinity;
  }

  out(c) {
    const room = c.room;
    if (!room) return null;
    c.room = null;
    room.conns.delete(c);
    if (!room.conns.size) this.rooms.delete(room.id);
    return room;
  }

  leaveStage(c) {
    const room = this.out(c);
    if (!room) return;
    c.track = ''; c.tag = '';
    const bye = JSON.stringify({ t: 'bye', id: c.id });
    this.broadcast(room, bye);
    this.toWanters(c, room, bye, true);
  }

  onStage(c, m) {
    const track = clean(m.track, 80), tag = typeof m.room === 'string' ? clean(m.room, 40) : '';
    const room = this.roomFor(c, track, m.at, tag);
    if (!room) return;
    c.track = track; c.tag = tag;
    this.enter(c, room);
    if (m.t === 'track') { if (goodAt(m.at)) c.pos = m.at; return; }     // (on this stage, not driving yet: hears the others)
    const raw = Array.isArray(m.s) ? m.s.slice(0, MAX_SAMPLES) : [], samples = raw.filter(goodSample);
    if (!samples.length) return;
    const last = samples[samples.length - 1];
    c.pos = [last[1], last[3]];
    this.nearest(room);
    const o = { t: 's', id: c.id, sid: c.sid, name: c.plain, car: c.car, run: Number.isInteger(m.run) ? m.run : 0, s: samples };
    if (c.plain !== c.name) o.fullName = c.name;                         // (for apps that can write it)
    if (goodAt(m.root) && m.root.every((v) => Math.abs(v) < 3)) o.root = m.root;
    if (goodDash(m.d)) o.d = m.d;
    // (their g-forces, one per sample: only when every sample was kept, so the two lists still line up)
    if (samples.length === raw.length && Array.isArray(m.g) && m.g.length === raw.length && m.g.every(goodG)) o.g = m.g;
    if (c.livery) { o.livery = c.livery; if (c.liveryId) o.liveryId = c.liveryId; }
    const text = JSON.stringify(o), every = c.sent % (o.run < 0 ? STAND_EVERY : FAR_EVERY) === 0;
    this.broadcast(room, text, c, every);
    this.toWanters(c, room, text, every);
    c.sent++;
  }

  /** Each driver in the room: the ids of the NEAR_MAX nearest to them within NEAR_M, worked out once a second. */
  nearest(room) {
    const now = this.now();
    if (now - room.nearAt < 1000) return;
    room.nearAt = now;
    const placed = [...room.conns].filter((c) => c.pos);
    for (const o of room.conns) {
      if (!o.watch) continue;
      if (!o.pos) { o.near = null; continue; }
      o.near = new Set(placed.filter((c) => c !== o).map((c) => [dist(o.pos, c.pos), c.id]).filter(([d]) => d <= NEAR_M)
        .sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, NEAR_MAX).map(([, id]) => id));
      if (o.follow !== null) o.near.add(o.follow);              // (WATCH: the one followed, however far)
    }
  }

  /** To everyone in the room who watches, but `from`; its samples (every: false) only to those it is one of the nearest of. */
  broadcast(room, text, from = null, every = true) {
    for (const o of room.conns) {
      if (o === from || !o.watch || (!every && o.near && !o.near.has(from.id))) continue;
      o.send(text);
    }
  }

  /** ... and to those who asked for this driver by Steam id and did not get it from the room. */
  toWanters(c, room, text, every) {
    if (!c.sid) return;
    for (const o of this.wanters.get(c.sid) || []) {
      if (o === c || !o.watch || (o.room === room && (every || !o.near || o.near.has(c.id)))) continue;
      o.send(text);
    }
  }

  setWant(c, sids) {
    for (const s of c.want) {
      const w = this.wanters.get(s);
      if (w) { w.delete(c); if (!w.size) this.wanters.delete(s); }
    }
    c.want = new Set(sids);
    for (const s of c.want) { if (!this.wanters.has(s)) this.wanters.set(s, new Set()); this.wanters.get(s).add(c); }
  }

  // ---- crews (CODRIVER) and the school's free drive
  crewLeave(c) {
    const crew = c.crew && this.crews.get(c.crew);
    if (crew) { crew.delete(c); if (!crew.size) this.crews.delete(c.crew); }
    c.crew = null;
  }

  crewWord(c, m) {
    if (typeof m.b !== 'string' || !m.b || m.b.length > MAX_CREW_B) return;
    const to = c.crew ? this.crews.get(c.crew) : c.room && X_ROOMS.some((r) => c.room.name.startsWith(r)) ? c.room.conns : null;
    if (!to) return;
    const text = JSON.stringify({ t: 'x', id: c.id, sid: c.sid, b: m.b });
    for (const o of to) if (o !== c) o.send(text);
  }

  // ---- asked over HTTP
  /** Who is in one of the rooms anyone may ask about, or null. */
  who(room) {
    const want = clean(room, 40).toLowerCase();
    if (!ROOM_TAGS_PUBLIC.includes(want)) return null;
    const drivers = [...this.conns].filter((c) => c.hello && c.track && c.tag.toLowerCase() === want).slice(0, 64);
    return { room: want, drivers: drivers.map((c) => ({ name: c.name, car: c.car })) };
  }

  status() {
    const all = [...this.conns];
    return `ACR Daily live relay: ${all.length} drivers (${all.filter((c) => c.watch).length} with ghost cars on, ${all.filter((c) => c.want.size).length} watching by id), ${this.rooms.size} stages\n`;
  }
}
