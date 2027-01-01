// Stream bets: Twitch Predictions on the dailies, for the ACR DAILY channel's own stream (the user, 15 Dec 2026: "Build a
// custom ACR Daily bets on stream for people to bet ... Focus only on the dailies (daily 1 and daily 2, TV mode is gonna be
// streamed) ... acrdaily is twitch affiliate so use its perks". Picked: Twitch's own Predictions (viewers bet Channel
// Points in Twitch's own box), fully automatic, a card over the game's top right, every kind of bet below).
//
// Only for the channel in TWITCH_CHANNEL (its sign-in kept by src/twitchsubs.js, with channel:manage:predictions). Nothing
// here touches credits, times or the game.
//
// The bets, one at a time (Twitch runs one prediction at a time):
//   where   a driver just away on SS1/SS2: where do they finish? (Top 3 / P4-10 / P11 or lower / No time)
//   line    a driver just away: faster than <the time of the place their rating says>? (Yes / No or no time)
//   clean   a driver just away: a clean run, no reset? (Clean / Reset or no time)
//   h2h     two drivers away on the same stage at once: who is faster?
//   record  nobody on a stage for 3 minutes: a new fastest time on SSn in the next 10 minutes?
//   count   nobody on a stage for 3 minutes: how many new times on SSn in the next 10 minutes (under / over)?
// A driver's bet settles from the official board (their place when their time comes in; a DNF = "no time"), and can
// end early (a reset, a clock already past the line, both cars done). Anything decided before betting closed, a time
// that never comes in, an error: CANCELED on Twitch, which gives everyone their points back.
//
// It runs while the bets card is on the stream: the card (/broadcast/bets?key=) asks every 3 s, and with the key that
// moves the bets on (at most every TICK_MS, whichever request comes first); the cron's every 5 minutes settles a bet
// left open when the stream stopped. The card's page, served by the ACR DAILY app on the streamer's PC (feed=1), says
// which car TV is showing: a new bet is on that driver first.
//
//   GET  /api/broadcast/bets[?key=&cam=<name>&camslot=<1|2>]   the card's: the bet now (or the last, for a while), today's best
//   POST /api/broadcast/bets/control {key, action, kinds?}      pause | resume | skip (refund the bet now) | next (a bet now) | kinds
//   GET  /api/admin/bets                                         the pages' addresses (with the key) and the state
import { channelRow, channelToken, helix, jsonBody, alertName, sealToken, openToken } from './twitchsubs.js';
import { ratingsOf } from './rating.js';
import { roundsOf, SEASONS, WRS } from './wrs.js';
//
// A World Rally Series session (the user, 20 Dec 2026: "bets should still be allowed (and should be adjusted for the
// event)"): while one is under way the bets are on it instead of the dailies. Its stages are the slots (SS1..SS6); a
// driver's bets (where, line, h2h; no 'clean': an event's live positions carry no resets) settle on the session's own
// stage times; no quiet bets (the stages overlap, someone is nearly always on one); and one more kind, 'win': once every
// driver is through SS5, "does the leader win tonight?", settled when SS6, the power stage, is over.

export const KINDS = ['where', 'line', 'clean', 'h2h', 'record', 'count'];
const DRIVER_KINDS = ['where', 'line', 'clean'];
const QUIET_KINDS = ['record', 'count'];
export const TICK_MS = 4000;              // the bets moved on at most this often
const WINDOW_DRIVER_S = 60;               // a driver's bet: betting open this long (Twitch: 30 s at least)
const WINDOW_QUIET_S = 120;
export const QUIET_MIN = 10;              // a quiet bet's time to watch, from when betting closes
const GAP_MS = 25000;                     // after a bet ends: the result on the card, then the next one
const QUIET_AFTER_MS = 180000;            // nobody to bet on for this long: a quiet bet (it blocks driver bets while it runs)
const QUIET_END_MS = 25 * 60000;          // no quiet bet this close to the dailies' end
const FRESH_MS = 30000;                   // a car on the stage: its last word this recent (as the live lists, index.js LIVE_STALE_MS)
export const START_MAX = 0.12;            // a driver's bet only for a car this far into the stage, at most
const CAM_START_MAX = 0.25;               // ... the car TV shows: a little further
export const LOCK_AT = 0.35;              // betting closes when the car is this far (or the window ends)
const SETTLE_WAIT_MS = 10 * 60000;        // a car gone without its time: waited for this long, then "no time"
const LATE_MS = 90000;                    // a quiet bet: times that come in this long after its end still count
const SHOW_MS = 30000;                    // the card shows a bet this long after it ended
const ACCESS_MS = 50 * 60000;             // the channel's access token kept this long
const MAX_TITLE = 45, MAX_OUTCOME = 25;   // Twitch's limits

const enc = new TextEncoder();
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
const dayOf = (t) => new Date(t).toISOString().slice(0, 10);

/** The key in the card's and the control page's address: from ADMIN_KEY, so it never has to be kept anywhere. */
export async function betsKey(env) {
  const k = await crypto.subtle.importKey('raw', enc.encode(String(env.ADMIN_KEY || 'dev')), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return hex(await crypto.subtle.sign('HMAC', k, enc.encode('stream-bets'))).slice(0, 24);
}
export async function keyOk(env, key) {
  const want = await betsKey(env), got = String(key || '');
  if (got.length !== want.length) return false;
  let d = 0;
  for (let i = 0; i < want.length; i++) d |= want.charCodeAt(i) ^ got.charCodeAt(i);
  return d === 0;
}

// ---- words
/** A driver's name for a title: letters, digits and a few marks, at most max characters. */
export function nameFor(n, max = 20) {
  const s = alertName(n).replace(/\$[0-9a-fA-F]{3}|\$[a-zA-Z<>]/g, '').replace(/[^\p{L}\p{N} ._'-]/gu, '').replace(/\s+/g, ' ').trim() || 'Someone';
  return s.length > max ? s.slice(0, max - 1).trimEnd() + '.' : s;
}
/** 4:12.5 (tenths), 59.8 under a minute. */
export function fmtTime(ms) {
  if (ms == null || !Number.isFinite(ms)) return '-';
  const t = Math.floor(ms / 100), m = Math.floor(t / 600), s = Math.floor((t % 600) / 10), d = t % 10;
  return m ? `${m}:${String(s).padStart(2, '0')}.${d}` : `${s}.${d}`;
}
const cut = (s, n) => (s.length > n ? s.slice(0, n) : s);

/** The places a "where" bet splits into, with n times on the board already -> [{key, title, from, to}] (to: null = and
 *  lower), "No time" last; null with nobody on the board. */
export function whereBuckets(n) {
  let cuts;
  if (n >= 15) cuts = [3, 10];
  else if (n >= 8) cuts = [3, Math.ceil((n + 1) * 0.6)];
  else if (n >= 3) cuts = [1, 3];
  else if (n >= 1) cuts = [1];
  else return null;
  const out = [];
  let from = 1;
  cuts.forEach((c, i) => {
    out.push({ key: `b${i + 1}`, title: c === from ? `P${c}` : from === 1 ? `Top ${c}` : `P${from}-${c}`, from, to: c });
    from = c + 1;
  });
  out.push({ key: `b${cuts.length + 1}`, title: `P${from} or lower`, from, to: null });
  out.push({ key: 'dnf', title: 'No time (DNF)' });
  return out;
}

/** The place a driver's rating says among the board's times -> 1..n+1 (unrated drivers: 1500). */
export function expectedPlace(rating, boardRatings) {
  const r = rating == null ? 1500 : rating;
  return 1 + boardRatings.filter((x) => (x == null ? 1500 : x) > r).length;
}

// ---- the world now: today's dailies, who is on them, their boards (asked through the site's own endpoints)
async function ask(call, path) {
  try {
    const r = await call(path);
    return r.ok ? await r.json() : null;
  } catch {
    return null;
  }
}
/** -> {date, slots: {1: {info, endsAt}}, live: [...], board(slot) -> entries} */
async function worldNow(call, now) {
  const ch = await ask(call, '/api/challenges/today');
  if (!ch || !ch.date) return null;
  const slots = {};
  for (const c of ch.challenges || []) {
    const s = +(c.slot || 0);
    if (s === 1 || s === 2) slots[s] = { stage: c.stageName || c.stage || null, endsAt: c.endsAt || null, startsAt: c.startsAt || null };
  }
  const lv = await ask(call, `/api/live?date=${ch.date}&slot=all`);
  const live = ((lv && lv.drivers) || []).filter((d) => (d.slot === 1 || d.slot === 2) && slots[d.slot]);
  const boards = {};
  return {
    date: ch.date, slots, live, now,
    async board(slot) {
      if (!boards[slot]) boards[slot] = ask(call, `/api/leaderboard?date=${ch.date}&slot=${slot}`).then((b) => (b && b.entries) || null);
      return boards[slot];
    },
  };
}

// ---- a World Rally Series session's world (the same shape: slots are its stages)
export const EVENT_KINDS = ['where', 'line', 'h2h'];
const WIN_WINDOW_S = 90;
const QUEUE_DONE = new Set(['done', 'dnf', 'retired']);

/** The WRS session under way at now (from 5 minutes before its hour to its close) -> {key, starts} | null. */
export function wrsSessionAt(now) {
  for (const s of SEASONS) {
    for (const r of roundsOf(s.no)) {
      for (const x of r.sessions) if (now >= x.starts - 5 * 60000 && now < x.starts + WRS.openMs) return { key: x.key, starts: x.starts };
    }
  }
  return null;
}

/** A session's queue for stage k (1-based) all through it (a time, a DNF, retired)? */
export const stageOver = (queues, k) => {
  const q = (queues || [])[k - 1] || [];
  return q.length > 0 && q.every((x) => QUEUE_DONE.has(x.state));
};

/** The session's standings after stage k: drivers with times on stages 1..k (a 30:00 counts, as the series' rules),
 *  fastest first -> [{sid, name, country, ms}] */
export function afterStage(rows, k) {
  const out = [];
  for (const r of rows || []) {
    const st = r.stages || [];
    let ms = 0, ok = true;
    for (let i = 0; i < k; i++) { const x = st[i]; if (!x || x.totalMs == null) { ok = false; break; } ms += x.totalMs; }
    if (ok) out.push({ sid: r.steamId, name: r.name, country: r.country || null, ms });
  }
  return out.sort((a, b) => a.ms - b.ms);
}

/** -> the world (as worldNow's) of a WRS session, or null when it has no event yet. */
export async function eventWorld(call, now, ses) {
  const v = await ask(call, `/api/liverallies/${ses.key}/${ses.starts}`);
  if (!v || !v.eventId) return null;
  const lv = await ask(call, `/api/events/${v.eventId}/live`);
  const rows = v.standings || [];
  const n = (v.live && v.live.stages) || WRS.stages;
  const slots = {};
  for (let k = 1; k <= n; k++) slots[k] = { stage: (((v.event && v.event.stages) || [])[k - 1] || {}).name || null, endsAt: v.closes || null };
  // on the stages now (stageNo from 0 there), and a queue's DNFs / retirements (a driver gone from the live list)
  const live = ((lv && lv.drivers) || []).map((d) => ({ steamId: d.steamId, name: d.name, country: d.country || null,
    slot: (d.stageNo ?? 0) + 1, progress: d.progress, totalMs: d.totalMs, state: d.state, updated: d.updated }));
  (v.queues || []).forEach((q, i) => {
    for (const x of q || []) {
      if ((x.state === 'dnf' || x.state === 'retired') && !live.some((d) => d.steamId === x.steamId && d.slot === i + 1)) {
        live.push({ steamId: x.steamId, name: x.name, country: x.country || null, slot: i + 1, state: 'dnf', updated: now });
      }
    }
  });
  return {
    date: dayOf(now), slots, live, now,
    ev: { id: v.eventId, key: ses.key, starts: ses.starts, stages: n, rows, queues: v.queues || [] },
    async board(k) {
      // the stage's times (a retirement's 30:00 is not a time)
      return rows.map((r) => ({ r, x: (r.stages || [])[k - 1] })).filter((o) => o.x && o.x.totalMs != null && o.x.totalMs < WRS.dnfMs)
        .map((o) => ({ steamId: o.r.steamId, name: o.r.name, status: 'finished', totalMs: o.x.totalMs, resets: 0 }));
    },
  };
}

/** The 'win' bet, when it is time: everyone through SS(n-1), the last stage not over, not made yet. */
export function winBet(w, done) {
  const e = w.ev, n = e.stages;
  // (a driver still on an earlier stage is in no later queue yet: nobody live before SS(n) either)
  if (done.has(`win:${e.id}`) || !stageOver(e.queues, n - 1) || stageOver(e.queues, n)) return null;
  if (w.live.some((d) => d.state === 'live' && d.slot < n && d.updated > w.now - FRESH_MS)) return null;
  const t = afterStage(e.rows, n - 1);
  if (t.length < 2) return null;
  const L = t[0];
  const title = `Does ${nameFor(L.name, 20)} win tonight?`;
  return { kind: 'win', slot: n, title: title.length <= MAX_TITLE ? title : `Does the leader win tonight?`, window: WIN_WINDOW_S,
    outcomes: [{ key: 'yes', title: `Yes, ${nameFor(L.name, 19)}` }, { key: 'no', title: 'No, someone beats them' }],
    subject: { sid: L.sid, name: nameFor(L.name, 24), country: L.country, line: L.ms, gap: t[1].ms - L.ms, seen: null } };
}

const finishedOf = (entries) => (entries || []).filter((e) => e.status === 'finished' && e.totalMs != null).sort((a, b) => a.totalMs - b.totalMs);
const onStage = (w, now) => w.live.filter((d) => d.state === 'live' && d.updated > now - FRESH_MS);

// ---- Twitch
const stateRow = (env) => env.DB.prepare('SELECT * FROM stream_bets_state WHERE id = 1').first();
async function ensureState(env) {
  await env.DB.prepare('INSERT OR IGNORE INTO stream_bets_state (id) VALUES (1)').run();
  return stateRow(env);
}

/** The channel's access token: kept a while (sealed), else from its refresh token. -> {token, b} | {error} */
async function access(env, st, fetcher, now, fresh = false) {
  const row = await channelRow(env);
  if (!row) return { error: 'Twitch is not connected (admin page: CONNECT TWITCH)' };
  if (!fresh && st && st.access && st.access_exp > now) {
    const t = await openToken(env, st.access);
    if (t) return { token: t, b: row.broadcaster_id };
  }
  const t = await channelToken(env, fetcher, row);
  if (!t) return { error: 'the channel\'s Twitch sign-in ended: CONNECT TWITCH again on the admin page' };
  const sealed = await sealToken(env, t);
  await env.DB.prepare('UPDATE stream_bets_state SET access = ?, access_exp = ? WHERE id = 1').bind(sealed, now + ACCESS_MS).run();
  // (kept on this tick's state too: the next call in the same tick uses it)
  if (st) { st.access = sealed; st.access_exp = now + ACCESS_MS; }
  return { token: t, b: row.broadcaster_id };
}
/** One call to Twitch's API as the channel (a refused token: a fresh one, once) -> {ok, status, data, b, error?} */
async function tw(env, st, fetcher, now, path, init) {
  let a = await access(env, st, fetcher, now);
  if (a.error) return { ok: false, status: 0, error: a.error };
  // ({b}: the channel's Twitch id, in the path and the body alike)
  const go = async () => {
    const r = await helix(env, a.token, fetcher)(path.replace('{b}', a.b),
      init && typeof init.body === 'string' ? { ...init, body: init.body.replaceAll('"{b}"', JSON.stringify(a.b)) } : init);
    const j = await r.json().catch(() => null);
    return { ok: r.ok, status: r.status, data: j, b: a.b, error: r.ok ? null : `Twitch ${r.status}: ${(j && j.message) || 'refused'}` };
  };
  let r = await go();
  if (r.status === 401) {
    a = await access(env, st, fetcher, now, true);
    if (a.error) return { ok: false, status: 0, error: a.error };
    r = await go();
  }
  return r;
}
const twError = (env, msg, now) => env.DB.prepare('UPDATE stream_bets_state SET error = ?, error_at = ? WHERE id = 1')
  .bind(msg ? String(msg).slice(0, 300) : null, msg ? now : null).run();

/** A message in the channel's chat, as the channel (user:write:chat); nothing if Twitch refuses. Off unless BETS_CHAT is
 *  'on' (the user, 20 Dec 2026: "i dont want the bot/me to post bets in the chat, as it spams the chat too much": the
 *  prediction box on Twitch and the stream's banner say it all). */
async function chat(env, st, fetcher, now, message) {
  if (env.BETS_CHAT !== 'on') return false;
  const r = await tw(env, st, fetcher, now, '/chat/messages', jsonBody('POST', { broadcaster_id: '{b}', sender_id: '{b}', message: cut(message, 480) }));
  return r.ok;
}

// ---- the bets
const betRow = (r) => (r ? { ...r, outcomes: JSON.parse(r.outcomes), subject: JSON.parse(r.subject), top: r.top ? JSON.parse(r.top) : [] } : null);
const activeBet = async (env) => betRow(await env.DB.prepare(`SELECT * FROM stream_bets WHERE status IN ('open', 'locked') ORDER BY id DESC LIMIT 1`).first());

/** What a bet's driver did, from the board and the stage: {done: 'time', rank, totalMs, resets} | {done: 'dnf'} |
 *  {wait: 'running'|'board', clock, resets, progress} | {cancel: reason}. seen: when they were last on the stage. */
export function driverResult(sid, entries, live, seen, now) {
  const f = finishedOf(entries);
  const i = f.findIndex((e) => e.steamId === sid);
  if (i >= 0) return { done: 'time', rank: i + 1, totalMs: f[i].totalMs, resets: f[i].resets || 0 };
  const l = live.find((d) => d.steamId === sid);
  if (l && l.state === 'dnf') return { done: 'dnf' };
  if (l && l.state === 'live' && l.updated > now - FRESH_MS) return { wait: 'running', clock: l.totalMs, resets: l.resets || 0, progress: l.progress || 0 };
  if (now - (seen || now) < SETTLE_WAIT_MS) return { wait: 'board', resets: l ? l.resets || 0 : 0 };
  // gone, no time: a DNF on the board (a start that never finished), unless the car said it finished
  return l && l.state === 'finished' ? { cancel: 'their time never came in' } : { done: 'dnf' };
}

/** Is this bet decided? -> {win: key, text} | {cancel: reason} | null; also {progress, clock} of its car(s) for the card. */
export async function judge(bet, w, now) {
  const s = bet.subject;
  if (bet.date !== w.date) {
    // (the day turned: the bet's day's board is still there to read)
  }
  const entries = (bet.date === w.date ? await w.board(bet.slot) : null) || [];
  const live = bet.date === w.date ? w.live.filter((d) => d.slot === bet.slot) : [];
  const ss = `SS${bet.slot}`;
  if (bet.kind === 'where' || bet.kind === 'line' || bet.kind === 'clean') {
    const r = driverResult(s.sid, entries, live, s.seen, now);
    if (r.cancel) return { cancel: r.cancel };
    if (bet.kind === 'where') {
      if (r.done === 'dnf') return { win: 'dnf', text: `${s.name}: no time on ${ss}` };
      if (r.done === 'time') {
        const b = bet.outcomes.find((o) => o.from && r.rank >= o.from && (o.to == null || r.rank <= o.to)) || bet.outcomes[bet.outcomes.length - 2];
        return { win: b.key, text: `${s.name}: P${r.rank} on ${ss}, ${fmtTime(r.totalMs)}` };
      }
      return null;
    }
    if (bet.kind === 'line') {
      if (r.done === 'dnf') return { win: 'no', text: `${s.name}: no time on ${ss}` };
      if (r.done === 'time') return { win: r.totalMs < s.line ? 'yes' : 'no', text: `${s.name}: ${fmtTime(r.totalMs)} on ${ss} (line ${fmtTime(s.line)})` };
      if (r.wait === 'running' && r.clock != null && r.clock >= s.line + 1000) return { win: 'no', text: `${s.name}'s clock passed ${fmtTime(s.line)}` };
      return null;
    }
    // clean
    if (r.resets > 0 || (r.done === 'time' && r.resets > 0)) return { win: 'reset', text: `${s.name} reset on ${ss}` };
    if (r.done === 'dnf') return { win: 'reset', text: `${s.name}: no time on ${ss}` };
    if (r.done === 'time') return { win: 'clean', text: `${s.name}: clean run, ${fmtTime(r.totalMs)} on ${ss}` };
    return null;
  }
  if (bet.kind === 'h2h') {
    const [a, b] = s.drivers;
    const ra = driverResult(a.sid, entries, live, a.seen, now), rb = driverResult(b.sid, entries, live, b.seen, now);
    if (ra.cancel || rb.cancel) return { cancel: ra.cancel || rb.cancel };
    const ta = ra.done === 'time' ? ra.totalMs : null, tb = rb.done === 'time' ? rb.totalMs : null;
    if (ra.done && rb.done) {
      if (ta == null && tb == null) return { cancel: 'neither set a time' };
      const win = tb == null || (ta != null && ta < tb) ? 'a' : 'b';
      const x = win === 'a' ? [a, ta, b, tb] : [b, tb, a, ta];
      return { win, text: `${x[0].name} ${fmtTime(x[1])} beats ${x[2].name} ${x[3] == null ? '(no time)' : fmtTime(x[3])}` };
    }
    // one done with a time, the other's clock already past it (or out): settled now
    if (ta != null && (rb.done === 'dnf' || (rb.wait === 'running' && rb.clock > ta + 1000))) return { win: 'a', text: `${a.name} beats ${b.name} on ${ss}` };
    if (tb != null && (ra.done === 'dnf' || (ra.wait === 'running' && ra.clock > tb + 1000))) return { win: 'b', text: `${b.name} beats ${a.name} on ${ss}` };
    return null;
  }
  if (bet.kind === 'win') {
    if (!w.ev || w.ev.id !== s.event) return null;
    const n = w.ev.stages, t = afterStage(w.ev.rows, n), mine = t.find((x) => x.sid === s.sid);
    if (w.live.some((d) => d.steamId === s.sid && d.slot === n && d.state === 'dnf')) return { win: 'no', text: `${s.name} out on SS${n}` };
    const beat = mine ? t.find((x) => x.ms < mine.ms) : null;
    if (beat) return { win: 'no', text: `${nameFor(beat.name)} beats ${s.name} after SS${n}` };
    if (stageOver(w.ev.queues, n) && !w.live.some((d) => d.state === 'live' && d.updated > now - FRESH_MS)) {
      return mine && t[0].sid === s.sid ? { win: 'yes', text: `${s.name} wins tonight, ${fmtTime(mine.ms)}` } : { cancel: 'no final result' };
    }
    return null;
  }
  if (bet.kind === 'record') {
    const beat = finishedOf(entries).find((e) => e.totalMs < s.line && (e.created || 0) > bet.locks - 5000);
    if (beat) return { win: 'yes', text: `${nameFor(beat.name)}: ${fmtTime(beat.totalMs)}, new fastest on ${ss}` };
    if (now >= bet.deadline + LATE_MS) return { win: 'no', text: `${fmtTime(s.line)} still the fastest on ${ss}` };
    return null;
  }
  if (bet.kind === 'count') {
    const n = finishedOf(entries).filter((e) => (e.created || 0) > bet.locks && (e.created || 0) <= bet.deadline).length;
    if (n > s.line) return { win: 'over', text: `${n} new times on ${ss}` };
    if (now >= bet.deadline + LATE_MS) return { win: 'under', text: `${n} new time${n === 1 ? '' : 's'} on ${ss}` };
    return null;
  }
  return { cancel: 'unknown bet' };
}

/** The next bet to make, or null. st: the state row; cam: {name, slot, at}. -> {kind, slot, title, outcomes, subject, window, deadline?} */
export async function pickBet(env, w, st, now, cam, kinds, done) {
  const on = onStage(w, now);
  const already = (sid, slot) => done.has(`${slot}:${sid}`);
  if (w.ev) {
    // a WRS session: the night's big one first, when it is time; then the drivers' (the camera's slot is a daily's: not here)
    const wb = winBet(w, done);
    if (wb) return wb;
    kinds = kinds.filter((k) => EVENT_KINDS.includes(k));
    cam = cam ? { ...cam, slot: null } : cam;
  }
  const camOn = cam && cam.name && now - (cam.at || 0) < 10000
    ? on.find((d) => d.name && d.name.toLowerCase() === cam.name.toLowerCase() && (!cam.slot || d.slot === cam.slot)) : null;
  const fresh = on.filter((d) => (d.progress || 0) < START_MAX && !already(d.steamId, d.slot));
  const first = camOn && (camOn.progress || 0) < CAM_START_MAX && !already(camOn.steamId, camOn.slot) ? camOn
    : fresh.sort((a, b) => (a.progress || 0) - (b.progress || 0))[0];
  const last = st.last_kind || '';
  if (first) {
    // two away on the same stage: head to head (not twice running, when a single bet can be made instead)
    const mate = kinds.includes('h2h') && on.find((d) => d !== first && d.slot === first.slot && (d.progress || 0) < 0.2 && !already(d.steamId, d.slot));
    if (mate && last !== 'h2h') return h2hBet(first, mate);
    const entries = await w.board(first.slot);
    const f = finishedOf(entries);
    const order = DRIVER_KINDS.filter((k) => kinds.includes(k));
    const startAt = Math.max(0, order.indexOf(last) + 1);
    for (let i = 0; i < order.length; i++) {
      const k = order[(startAt + i) % order.length];
      const b = await driverBet(env, k, first, f);
      if (b) return b;
    }
    if (mate) return h2hBet(first, mate);
    return null;
  }
  // nobody to bet on: a quiet bet after a while (not near the dailies' end; never in a WRS session)
  if (w.ev || on.length || now - (st.idle_since || now) < QUIET_AFTER_MS) return null;
  const order = QUIET_KINDS.filter((k) => kinds.includes(k));
  const startAt = Math.max(0, order.indexOf(last) + 1);
  for (let i = 0; i < order.length; i++) {
    const k = order[(startAt + i) % order.length];
    for (const slot of (st.quiet_slot === 1 ? [2, 1] : [1, 2])) {
      const sl = w.slots[slot];
      if (!sl || !sl.endsAt || sl.endsAt - now < QUIET_END_MS) continue;
      const b = await quietBet(k, slot, await w.board(slot), now);
      if (b) return b;
    }
  }
  return null;
}

function h2hBet(a, b) {
  const na = nameFor(a.name, MAX_OUTCOME), nb = nameFor(b.name, MAX_OUTCOME);
  const t = `${nameFor(a.name, 16)} or ${nameFor(b.name, 16)}, faster on SS${a.slot}?`;
  return { kind: 'h2h', slot: a.slot, title: t.length <= MAX_TITLE ? t : `Who's faster on SS${a.slot}?`, window: WINDOW_DRIVER_S,
    outcomes: [{ key: 'a', title: na }, { key: 'b', title: na === nb ? `${cut(nb, MAX_OUTCOME - 2)} 2` : nb }],
    subject: { drivers: [a, b].map((d) => ({ sid: d.steamId, name: nameFor(d.name, 24), country: d.country || null, seen: null })) } };
}

async function driverBet(env, kind, d, f) {
  const name = nameFor(d.name, 20), slot = d.slot;
  const subject = { sid: d.steamId, name: nameFor(d.name, 24), country: d.country || null, seen: null };
  if (kind === 'where') {
    const bk = whereBuckets(f.length);
    if (!bk) return null;
    return { kind, slot, title: `Where does ${name} finish SS${slot}?`, window: WINDOW_DRIVER_S, outcomes: bk, subject };
  }
  if (kind === 'line') {
    if (f.length < 3) return null;
    const rt = await ratingsOf(env, [d.steamId, ...f.map((e) => e.steamId)]);
    const place = Math.min(f.length, expectedPlace((rt.get(d.steamId) || {}).rating, f.map((e) => (rt.get(e.steamId) || {}).rating)));
    const line = f[place - 1].totalMs;
    return { kind, slot, title: `${name} under ${fmtTime(line)} on SS${slot}?`, window: WINDOW_DRIVER_S,
      outcomes: [{ key: 'yes', title: `Yes, under ${fmtTime(line)}` }, { key: 'no', title: 'No (or no time)' }],
      subject: { ...subject, line, place } };
  }
  if (kind === 'clean') {
    return { kind, slot, title: `${name}: a clean run on SS${slot}?`, window: WINDOW_DRIVER_S,
      outcomes: [{ key: 'clean', title: 'Clean, no reset' }, { key: 'reset', title: 'Reset or no time' }], subject };
  }
  return null;
}

/** A quiet bet: record (needs a time on the board) or count (the line from the last two hours' pace). */
export async function quietBet(kind, slot, entries, now) {
  const f = finishedOf(entries);
  if (kind === 'record') {
    if (!f.length) return null;
    return { kind, slot, title: `New fastest time on SS${slot} in ${QUIET_MIN} min?`, window: WINDOW_QUIET_S,
      outcomes: [{ key: 'yes', title: `Yes, under ${fmtTime(f[0].totalMs)}` }, { key: 'no', title: `No, ${nameFor(f[0].name, 14)} holds` }],
      subject: { line: f[0].totalMs, holder: nameFor(f[0].name, 24) }, deadlineMin: QUIET_MIN };
  }
  if (kind === 'count') {
    const recent = f.filter((e) => (e.created || 0) > now - 2 * 3600000).length;
    const per = recent * (QUIET_MIN / 120);
    const line = Math.max(0, Math.round(per)) + 0.5;
    if (!recent && f.length < 3) return null;
    return { kind, slot, title: `New times on SS${slot} in the next ${QUIET_MIN} min?`, window: WINDOW_QUIET_S,
      outcomes: line < 1 ? [{ key: 'under', title: 'None' }, { key: 'over', title: '1 or more' }]
        : [{ key: 'under', title: `${Math.floor(line)} or fewer` }, { key: 'over', title: `${Math.ceil(line)} or more` }],
      subject: { line }, deadlineMin: QUIET_MIN };
  }
  return null;
}

// ---- the tick
/**
 * The bets moved on (with the key, at most every TICK_MS), then what the card shows.
 * deps: {call(path) -> Response (the site's own endpoints), fetcher, now, cam: {name, slot}}
 */
export async function betsTick(env, deps = {}) {
  const now = deps.now || Date.now(), fetcher = deps.fetcher || fetch;
  let st = await ensureState(env);
  if (deps.cam && deps.cam.name) {
    await env.DB.prepare('UPDATE stream_bets_state SET cam = ?, cam_slot = ?, cam_at = ? WHERE id = 1')
      .bind(String(deps.cam.name).slice(0, 60), deps.cam.slot === 1 || deps.cam.slot === 2 ? deps.cam.slot : null, now).run();
    st = { ...st, cam: deps.cam.name, cam_slot: deps.cam.slot, cam_at: now };
  }
  const claim = await env.DB.prepare('UPDATE stream_bets_state SET tick = ? WHERE id = 1 AND tick <= ?').bind(now, now - TICK_MS).run();
  if (!claim.meta.changes) return { moved: false };
  try {
    await move(env, st, now, fetcher, deps.call, deps.settleOnly);
  } catch (e) {
    console.error('stream bets', e);
    await twError(env, `error: ${e && e.message}`, now).catch(() => null);
  }
  return { moved: true };
}

async function move(env, st, now, fetcher, call, settleOnly = false) {
  let bet = await activeBet(env);
  if (!bet && settleOnly) return;
  // the world: a running bet's own (a WRS session's, or the dailies'); else a WRS session under way, else the dailies
  const s = bet && bet.subject;
  const ses = s && s.ekey ? { key: s.ekey, starts: s.estarts } : bet ? null : wrsSessionAt(now);
  // (a session about to start, no event yet: no bets at all, rather than a daily's in its way)
  const w = ses ? await eventWorld(call, now, ses) : await worldNow(call, now);
  if (!w) return;
  if (bet) {
    await keepUp(env, st, bet, w, now, fetcher);
    return;
  }
  // nothing running: a new one, when it is time
  const on = onStage(w, now);
  if (on.length) await env.DB.prepare('UPDATE stream_bets_state SET idle_since = ? WHERE id = 1').bind(now).run();
  else if (!st.idle_since) await env.DB.prepare('UPDATE stream_bets_state SET idle_since = ? WHERE id = 1').bind(now).run();
  if (settleOnly || st.paused || (!st.force && now < (st.next_at || 0))) return;
  const kinds = JSON.parse(st.kinds || '[]').filter((k) => KINDS.includes(k));
  const { results } = await env.DB.prepare(`SELECT kind, slot, subject FROM stream_bets WHERE date = ? AND kind IN ('where', 'line', 'clean', 'h2h', 'win')`).bind(w.date).all();
  const done = new Set();
  for (const r of results) {
    const s = JSON.parse(r.subject);
    // (a daily's SS1 and a session's SS1 are not the same stage: a session's bets are kept apart by its event)
    if (!!w.ev !== !!s.event || (w.ev && s.event !== w.ev.id)) continue;
    if (r.kind === 'win') { done.add(`win:${s.event}`); continue; }
    for (const d of s.drivers || [s]) if (d.sid) done.add(`${r.slot}:${d.sid}`);
  }
  const stIdle = st.force ? { ...st, idle_since: 1 } : st;
  const pick = await pickBet(env, w, stIdle, now, { name: st.cam, slot: st.cam_slot, at: st.cam_at }, kinds, done);
  if (!pick) return;
  await openBet(env, st, w, pick, now, fetcher);
}

async function openBet(env, st, w, pick, now, fetcher) {
  const outcomes = pick.outcomes.map((o) => ({ ...o, title: cut(o.title, MAX_OUTCOME) }));
  const r = await tw(env, st, fetcher, now, '/predictions', jsonBody('POST', { broadcaster_id: '{b}', title: cut(pick.title, MAX_TITLE),
    outcomes: outcomes.map((o) => ({ title: o.title })), prediction_window: pick.window }));
  if (!r.ok) {
    // (another prediction running on Twitch, the channel offline, a scope missing: shown on the control page, tried
    // again in a minute)
    await env.DB.prepare('UPDATE stream_bets_state SET next_at = ?, force = 0 WHERE id = 1').bind(now + 60000).run();
    await twError(env, r.error, now);
    return;
  }
  const p = ((r.data && r.data.data) || [])[0] || {};
  (p.outcomes || []).forEach((o, i) => { if (outcomes[i]) { outcomes[i].id = o.id; outcomes[i].color = o.color || null; } });
  const locks = now + pick.window * 1000;
  const deadline = pick.deadlineMin ? locks + pick.deadlineMin * 60000 : null;
  const subject = { ...pick.subject };
  if (w.ev) Object.assign(subject, { event: w.ev.id, ekey: w.ev.key, estarts: w.ev.starts });
  if (subject.sid) subject.seen = now;
  for (const d of subject.drivers || []) d.seen = now;
  await env.DB.batch([
    env.DB.prepare(`INSERT INTO stream_bets (kind, date, slot, title, outcomes, subject, twitch_id, status, opened, locks, deadline)
      VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?)`).bind(pick.kind, w.date, pick.slot, cut(pick.title, MAX_TITLE), JSON.stringify(outcomes),
      JSON.stringify(subject), p.id || null, now, locks, deadline),
    env.DB.prepare(`UPDATE stream_bets_state SET last_kind = ?, force = 0, error = NULL, error_at = NULL,
      quiet_slot = CASE WHEN ? IN ('record', 'count') THEN ? ELSE quiet_slot END WHERE id = 1`).bind(pick.kind, pick.kind, pick.slot),
  ]);
  await chat(env, st, fetcher, now, openLine(pick, !!w.ev)).catch(() => null);
}

/** What each kind is settled on, said in chat when one opens. */
export const RULES = {
  where: 'Settled on their official place on the daily board; no time = DNF.',
  line: 'Their official stage time against the line; no time = No.',
  clean: 'Clean = no reset all the way to the finish; no time = Reset.',
  h2h: 'Faster official time wins; a driver with no time loses.',
  record: 'Any driver on the daily, official board times.',
  count: 'Times that finish on the daily board in the next minutes.',
};

/** ... in a WRS session */
export const RULES_EVENT = {
  where: "Settled on their place in tonight's session times for that stage; no time = DNF.",
  line: 'Their official stage time tonight against the line; no time = No.',
  h2h: 'Faster official stage time wins; a driver with no time loses.',
  win: "Yes if they top tonight's session after SS6, the power stage; out, or passed by anyone = No.",
};

/** The chat line when a bet opens: what it is, how to bet, the rule. */
export function openLine(pick, event = false) {
  return `🎲 PREDICTION OPEN: ${cut(pick.title, MAX_TITLE)} Bet your Channel Points (free, earned by watching) with the`
    + ` prediction above chat; on the app, tap the banner. Closes in ${pick.window} s. ${(event ? RULES_EVENT : RULES)[pick.kind] || ''}`
    + ' A bet decided before betting closes, or a time that never comes in, refunds everyone.';
}

/** A running bet: Twitch's numbers read, betting closed when its car is far enough, settled when decided. */
async function keepUp(env, st, bet, w, now, fetcher) {
  // Twitch's side: the points so far, and whether the streamer ended it by hand
  if (bet.twitch_id) {
    const r = await tw(env, st, fetcher, now, `/predictions?broadcaster_id={b}&id=${encodeURIComponent(bet.twitch_id)}`);
    const p = r.ok ? (((r.data && r.data.data) || [])[0] || null) : null;
    if (p) {
      for (const o of bet.outcomes) {
        const t = (p.outcomes || []).find((x) => x.id === o.id);
        if (t) { o.points = t.channel_points || 0; o.users = t.users || 0; o.top = (t.top_predictors || []).slice(0, 10); }
      }
      if (p.status === 'RESOLVED' || p.status === 'CANCELED') {
        const win = bet.outcomes.find((o) => o.id === p.winning_outcome_id);
        await finish(env, st, bet, p.status === 'RESOLVED' ? 'resolved' : 'canceled', win ? win.key : null,
          p.status === 'RESOLVED' ? 'settled on Twitch' : 'cancelled on Twitch', now, fetcher, false);
        return;
      }
      if (p.status === 'LOCKED' && bet.status === 'open') bet.status = 'locked';
    }
  }
  // the car(s) still on the stage: when last seen
  const live = bet.date === w.date ? w.live.filter((d) => d.slot === bet.slot) : [];
  const seen = (sid) => live.some((d) => d.steamId === sid && d.updated > now - FRESH_MS);
  let progress = 0;
  if (bet.subject.sid && seen(bet.subject.sid)) { bet.subject.seen = now; progress = (live.find((d) => d.steamId === bet.subject.sid) || {}).progress || 0; }
  for (const d of bet.subject.drivers || []) {
    if (seen(d.sid)) { d.seen = now; progress = Math.max(progress, (live.find((x) => x.steamId === d.sid) || {}).progress || 0); }
  }
  const verdict = await judge(bet, w, now);
  if (bet.status === 'open') {
    if (verdict) {
      // decided while betting was still open: everyone's points back
      await finish(env, st, bet, 'canceled', null, `decided before betting closed (${verdict.text || verdict.cancel})`, now, fetcher, true);
      return;
    }
    if (now >= bet.locks || progress >= LOCK_AT) {
      if (bet.twitch_id && now < bet.locks) {
        await tw(env, st, fetcher, now, '/predictions', jsonBody('PATCH', { broadcaster_id: '{b}', id: bet.twitch_id, status: 'LOCKED' }));
      }
      bet.status = 'locked';
      bet.locks = Math.min(bet.locks, now);
    }
  } else if (verdict) {
    if (verdict.cancel) await finish(env, st, bet, 'canceled', null, verdict.cancel, now, fetcher, true);
    else await finish(env, st, bet, 'resolved', verdict.win, verdict.text, now, fetcher, true);
    return;
  } else if (now - bet.opened > 3 * 3600000) {
    await finish(env, st, bet, 'canceled', null, 'ran too long', now, fetcher, true);
    return;
  }
  await env.DB.prepare('UPDATE stream_bets SET status = ?, locks = ?, outcomes = ?, subject = ? WHERE id = ?')
    .bind(bet.status, bet.locks, JSON.stringify(bet.outcomes), JSON.stringify(bet.subject), bet.id).run();
}

/** A bet ended: on Twitch (when tell), kept, the winners' points added up for today's table, a line in chat. */
async function finish(env, st, bet, status, winKey, text, now, fetcher, tell) {
  const win = winKey ? bet.outcomes.find((o) => o.key === winKey) : null;
  if (tell && bet.twitch_id) {
    let r;
    if (status === 'resolved' && win && win.id) {
      r = await tw(env, st, fetcher, now, '/predictions', jsonBody('PATCH', { broadcaster_id: '{b}', id: bet.twitch_id, status: 'RESOLVED', winning_outcome_id: win.id }));
    } else {
      r = await tw(env, st, fetcher, now, '/predictions', jsonBody('PATCH', { broadcaster_id: '{b}', id: bet.twitch_id, status: 'CANCELED' }));
      status = 'canceled';
    }
    if (!r.ok) {
      await twError(env, r.error, now);
      // (Twitch refused: tried again next time, unless it is already over there)
      if (r.status !== 400 && r.status !== 404) return;
    } else {
      const p = ((r.data && r.data.data) || [])[0];
      for (const o of bet.outcomes) {
        const t = p && (p.outcomes || []).find((x) => x.id === o.id);
        if (t) { o.points = t.channel_points || 0; o.users = t.users || 0; o.top = (t.top_predictors || []).slice(0, 10); }
      }
    }
  }
  const total = bet.outcomes.reduce((a, o) => a + (o.points || 0), 0);
  const winners = status === 'resolved' && win ? (win.top || []).filter((t) => (t.channel_points_won || 0) > 0)
    .map((t) => ({ id: String(t.user_id), name: alertName(t.user_name || t.user_login), won: t.channel_points_won || 0 }))
    .sort((a, b) => b.won - a.won) : [];
  const stmts = [
    env.DB.prepare(`UPDATE stream_bets SET status = ?, winner = ?, result = ?, top = ?, outcomes = ?, subject = ?, settled = ? WHERE id = ?`)
      .bind(status, win ? win.key : null, String(text || '').slice(0, 200), JSON.stringify(winners.slice(0, 5)), JSON.stringify(bet.outcomes),
        JSON.stringify(bet.subject), now, bet.id),
    env.DB.prepare('UPDATE stream_bets_state SET next_at = ?, idle_since = ? WHERE id = 1').bind(now + GAP_MS, now),
  ];
  if (winners.length) {
    stmts.push(env.DB.prepare(`INSERT INTO stream_bet_wins (twitch_id, date, name, won, bets)
        SELECT json_extract(value, '$.id'), ?, json_extract(value, '$.name'), json_extract(value, '$.won'), 1 FROM json_each(?) WHERE true
      ON CONFLICT (twitch_id, date) DO UPDATE SET name = excluded.name, won = won + excluded.won, bets = bets + 1`)
      .bind(dayOf(now), JSON.stringify(winners)));
  }
  await env.DB.batch(stmts);
  if (!tell) return;
  const msg = status === 'resolved' && win
    ? `🏁 ${text}. "${win.title}" wins${total ? ` ${total.toLocaleString('en-US')} points` : ''}!${winners[0] ? ` Top: ${winners[0].name} +${winners[0].won.toLocaleString('en-US')}` : ''}`
    : `↩️ Prediction refunded: ${text}.`;
  await chat(env, st, fetcher, now, msg).catch(() => null);
}

// ---- what the card and the control page see
const viewBet = (b) => (b ? { id: b.id, kind: b.kind, date: b.date, slot: b.slot, title: b.title, status: b.status, opened: b.opened, locks: b.locks,
  deadline: b.deadline, settled: b.settled || null, winner: b.winner || null, result: b.result || null, top: b.top || [],
  outcomes: b.outcomes.map((o) => ({ key: o.key, title: o.title, points: o.points || 0, users: o.users || 0, color: o.color || null })),
  subject: { name: b.subject.name || null, country: b.subject.country || null, line: b.subject.line ?? null, holder: b.subject.holder || null,
    sid: b.subject.sid || null, event: b.subject.event || null, gap: b.subject.gap ?? null, drivers: (b.subject.drivers || []).map((d) => ({ name: d.name, country: d.country || null, sid: d.sid })) } } : null);

/** GET /api/broadcast/bets: the bet on the card now (running, or ended in the last SHOW_MS) and today's best predictors. */
export async function betsView(env, now = Date.now()) {
  const [cur, st, top, all] = await env.DB.batch([
    env.DB.prepare(`SELECT * FROM stream_bets WHERE status IN ('open', 'locked') OR settled > ? ORDER BY id DESC LIMIT 1`).bind(now - SHOW_MS),
    env.DB.prepare('SELECT paused FROM stream_bets_state WHERE id = 1'),
    env.DB.prepare('SELECT name, won, bets FROM stream_bet_wins WHERE date = ? ORDER BY won DESC LIMIT 5').bind(dayOf(now)),
    // (all days: the name of their last win)
    env.DB.prepare(`SELECT (SELECT name FROM stream_bet_wins x WHERE x.twitch_id = w.twitch_id ORDER BY date DESC LIMIT 1) AS name,
      SUM(won) AS won, SUM(bets) AS bets FROM stream_bet_wins w GROUP BY twitch_id ORDER BY SUM(won) DESC LIMIT 5`),
  ]);
  return { now, paused: !!(st.results[0] && st.results[0].paused), bet: viewBet(betRow(cur.results[0])), leaders: top.results,
    allTime: all.results };
}

/** The control page's: the state, the bet, the last bets, the last error. */
export async function betsAdmin(env, origin, now = Date.now()) {
  const st = await ensureState(env);
  const key = await betsKey(env);
  const [last, top] = await env.DB.batch([
    env.DB.prepare('SELECT * FROM stream_bets ORDER BY id DESC LIMIT 12'),
    env.DB.prepare('SELECT name, won, bets FROM stream_bet_wins WHERE date = ? ORDER BY won DESC LIMIT 10').bind(dayOf(now)),
  ]);
  const ch = await channelRow(env);
  return { now, connected: !!(ch && ch.refresh), paused: !!st.paused, kinds: JSON.parse(st.kinds || '[]'), allKinds: KINDS,
    nextAt: st.next_at || 0, tick: st.tick || 0, cam: st.cam ? { name: st.cam, slot: st.cam_slot, at: st.cam_at } : null,
    error: st.error ? { text: st.error, at: st.error_at } : null, bets: last.results.map((r) => viewBet(betRow(r))), leaders: top.results,
    overlay: `${origin}/broadcast/bets?key=${key}`, overlayApp: `http://127.0.0.1:8833/broadcast/bets?feed=1&key=${key}`,
    control: `${origin}/broadcast/bets/control?key=${key}` };
}

/** POST /api/broadcast/bets/control {key, action, kinds?} */
export async function betsControl(env, body, deps = {}) {
  const now = deps.now || Date.now(), fetcher = deps.fetcher || fetch;
  const st = await ensureState(env);
  const a = body && body.action;
  if (a === 'pause' || a === 'resume') {
    await env.DB.prepare('UPDATE stream_bets_state SET paused = ? WHERE id = 1').bind(a === 'pause' ? 1 : 0).run();
  } else if (a === 'next') {
    await env.DB.prepare('UPDATE stream_bets_state SET force = 1, next_at = 0, paused = 0 WHERE id = 1').run();
  } else if (a === 'kinds') {
    const k = (Array.isArray(body.kinds) ? body.kinds : []).filter((x) => KINDS.includes(x));
    await env.DB.prepare('UPDATE stream_bets_state SET kinds = ? WHERE id = 1').bind(JSON.stringify(k)).run();
  } else if (a === 'skip') {
    const bet = await activeBet(env);
    if (!bet) return { error: 'no bet running' };
    await finish(env, st, bet, 'canceled', null, 'stopped by the streamer', now, fetcher, true);
  } else return { error: 'action: pause, resume, next, skip or kinds' };
  return { ok: true };
}

/** The cron's: a bet left running when the stream stopped is settled (nothing new opened). */
export function betsCron(env, call, now = Date.now()) {
  return betsTick(env, { call, now, settleOnly: true });
}
