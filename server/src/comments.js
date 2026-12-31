// Drivers' comments on their stages, as on RallySimFans and in RBR's online rallies: after a run the app offers a line
// on how it went ("lost the rear in the hairpin before the split", "the game froze at the finish"). One per driver and
// what it is on, changed or taken back ('') by sending it again:
//   a daily ('2026-11-15/1', the app's challengeId): shown with their time on its timing sheet once the day is over
//     (UTC: no hints for the drivers still to drive it; the driver sees their own meanwhile) and in Discord's results
//     of the day; written until the end of the next day (UTC);
//   a time trial stage of a week ('tt:2026-11-09/2', as the app names it): with their best on its board once the week
//     is over (src/commentboard.js), written until a day after it;
//   a stage of a league event ('event:<id>/<0 = SS1>'), rallies, cup and 1V1 matches too: for the people who run it:
//     a championship's owner and admins, a rally's or a cup's maker (each told in their inbox), and the site's admin
//     (official leagues and cups, 1V1s: GET /api/admin/comments); until a week after it closes. Once the event has
//     closed, also for everyone when its driver sent it with {open: true}, or its organizer opened them all (#119:
//     the league's `comments`, COMMENT_MODES: 'driver' each driver's choice, the default; 'open' all; 'private' none).
// Only on a stage the driver has a result on: a time, or the DNF it ended on. One line, COMMENT.maxLen characters at
// most, no swearing or slurs (src/wordfilter.js: refused when sent). The site's admin can take one down (hidden: shown to nobody but its driver); a banned driver's are not shown.
//
//   POST /api/comments {on, text, open?} -> {comment: {on, text, updated, open} | null}
//   GET  /api/comments/mine?on=a,b       -> {comments: {<on>: text}}: mine on these (the app's box starts from it)
//   POST /api/comments/voice {on, wav}   the post-race interview's voice message (base64 WAV, 20 s at most; 0060)
//   GET  /api/comments/voice/:id         -> audio/wav: one, for TV's team radio (its comment hidden: not found)
// A voice message is DELETED as soon as its daily is over (midnight UTC: refused and not served from then, removed by
// the cron within 5 minutes: voiceCleanup); a time trial stage's when its week is over; any other after three days.
// Admin (Bearer ADMIN_KEY):
//   GET  /api/admin/comments?days=7      the latest of every kind, with who wrote them and where
//   POST /api/admin/comments/:id         {action: 'hide' | 'show'}
//
// What a driver writes is theirs, put on pages as text (textContent, never HTML), not instructions to whoever reads it.

import { noticesStmt } from './social.js';
import { ssName, text } from './leagues.js';
import { boardKey as ttBoardKey, isWeek, weekStart, weekOf } from './timetrial.js';
import { dropCached } from './cache.js';
import { badWord } from './wordfilter.js';
import { QUESTIONS } from './questions.js';

// (liveMs: how far back TV takes the drivers' answers; a voice message, for as long as it is kept, up to liveVoices of
// them ahead of the liveList newest answers: the user, 2 Dec 2026, none heard on TV all evening, the day's two from the
// morning were over 6 h old)
export const COMMENT_MODES = ['driver', 'open', 'private'];
export const commentMode = (l) => (l && COMMENT_MODES.includes(l.comments) ? l.comments : 'driver');
export const COMMENT = { maxLen: 200, eventDays: 7, mine: 20, adminDays: 7, adminList: 200, liveMs: 6 * 3600000, liveList: 40,
  liveVoices: 20 };
// The post-race interview's voice message (0060): a WAV, mono 16-bit, 8 to 22.05 kHz, 20 s at most (a little over
// allowed: the app stops at 20; the user, 1 Dec 2026, 30 before), kept three days
export const COMMENT_VOICE = { maxMs: 21000, maxBytes: 1_000_000, keepMs: 3 * 86400000, minPeak: 328 };   // (minPeak: -40 dBFS)

/** A WAV's facts from its header: {rate, ms} for mono 16-bit PCM at 8..22.05 kHz, else null. */
export function wavInfo(bytes) {
  if (!bytes || bytes.length < 44) return null;
  const s = (o, n) => String.fromCharCode(...bytes.slice(o, o + n));
  if (s(0, 4) !== 'RIFF' || s(8, 4) !== 'WAVE') return null;
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let o = 12, fmt = null, data = null;
  while (o + 8 <= bytes.length) {
    const id = s(o, 4), n = dv.getUint32(o + 4, true);
    if (id === 'fmt ' && n >= 16) fmt = { tag: dv.getUint16(o + 8, true), ch: dv.getUint16(o + 10, true),
      rate: dv.getUint32(o + 12, true), bits: dv.getUint16(o + 22, true) };
    if (id === 'data') { data = Math.min(n, bytes.length - o - 8); break; }
    o += 8 + n + (n & 1);
  }
  if (!fmt || data == null || fmt.tag !== 1 || fmt.ch !== 1 || fmt.bits !== 16 || fmt.rate < 8000 || fmt.rate > 22050) return null;
  // its loudest sample (of 32767): a recording made with a muted or wrong microphone is silence (peak 1), and TV's
  // radio made it static (the user, 2 Dec 2026: "they all sound like some noise")
  let peak = 0;
  const start = o + 8, n = Math.floor(data / 2);
  for (let i = 0; i < n; i++) { const v = Math.abs(dv.getInt16(start + 2 * i, true)); if (v > peak) peak = v; }
  return { rate: fmt.rate, ms: Math.round(data / 2 / fmt.rate * 1000), peak };
}

/** The voice messages to delete now (the user, 1 Dec 2026: "voice recordings are removed immediately after daily
 *  finishes"): a daily's once its day (UTC) is over; a time trial stage's once its week is; any older than keepMs.
 *  -> a DELETE statement (run every 5 minutes by the cron, src/index.js; and refused / not served meanwhile). */
export function voiceCleanup(env, now) {
  return env.DB.prepare(`DELETE FROM comment_voice WHERE created < ?1
      OR (target GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]/*' AND substr(target, 1, 10) < ?2)
      OR (target GLOB 'tt:*' AND substr(target, 4, 10) < ?3)`)
    .bind(now - COMMENT_VOICE.keepMs, dayOf(now), weekOf(now));
}

/** Is a voice message on `t` still to be kept now (its daily not over, its time trial's week not over)? */
function voiceLive(t, now) {
  if (t.kind === 'daily') return t.date >= dayOf(now);
  if (t.kind === 'tt') return t.week >= weekOf(now);
  return true;
}

function b64bytes(s) {
  try {
    const bin = atob(String(s || ''));
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  } catch (e) { return null; }
}

/** The questionnaire's answer sent with a comment (the app's questionnaire.py): {q, a} checked against
 *  src/questions.js, or null (none, or not a real one). */
export function answerOf(b) {
  if (!b || b.q == null || b.a == null) return null;
  const q = QUESTIONS[String(b.q)];
  const a = Number(b.a);
  return q && Number.isInteger(a) && a >= 0 && a < q.a.length ? { q: String(b.q), a } : null;
}

/** A daily's latest answers, for TV (the reporter on the stage, its poll; the app's tvshow.py): the newest first, with
 *  each driver's time on that daily (their best finish) or how their run ended; and the poll of the question answered
 *  most there today. -> {answers: [{id, steamId, name, q, a, updated, ms, status}], poll: {q, counts, n} | null} */
export async function liveAnswers(env, t, now) {
  // (a daily's time: their best finish there; a ranked stage's (t.kind 'event', the user, 2 Dec 2026: "Players should be
  // able to record and upload message for each (daily or ranked) event. And everyone else should be able to hear it"):
  // its stage time with the game's penalties, retired: a DNF)
  const timeSql = t.kind === 'event'
    ? `(SELECT s.time_ms + s.penalty_ms FROM league_stage_times s WHERE s.event_id = ?2 AND s.steam_id = c.steam_id AND s.stage_no = ?3 AND s.retired IS NULL) AS ms,
      (SELECT CASE WHEN s.retired IS NULL THEN 'finished' ELSE 'dnf' END FROM league_stage_times s WHERE s.event_id = ?2 AND s.steam_id = c.steam_id AND s.stage_no = ?3) AS status`
    : `(SELECT MIN(r.total_ms) FROM runs r WHERE r.steam_id = c.steam_id AND r.date = ?2 AND r.slot = ?3 AND r.status = 'finished') AS ms,
      (SELECT r.status FROM runs r WHERE r.steam_id = c.steam_id AND r.date = ?2 AND r.slot = ?3 ORDER BY r.id DESC LIMIT 1) AS status`;
  const sql = (voice) => `SELECT c.id, c.steam_id, p.name, c.q, c.a, c.updated, ${timeSql}
      ${voice ? `, (SELECT v.id FROM comment_voice v WHERE v.target = c.target AND v.steam_id = c.steam_id AND v.created > ?6) AS voice,
      (SELECT v.ms FROM comment_voice v WHERE v.target = c.target AND v.steam_id = c.steam_id AND v.created > ?6) AS voice_ms` : ''}
      FROM comments c JOIN players p ON p.steam_id = c.steam_id
     WHERE c.target = ?1 AND c.hidden = 0 AND p.banned = 0 AND ${voice
       ? `((c.updated > ?4 AND c.q IS NOT NULL) OR EXISTS (SELECT 1 FROM comment_voice v WHERE v.target = c.target AND v.steam_id = c.steam_id AND v.created > ?6))
     ORDER BY voice IS NOT NULL DESC, c.updated DESC LIMIT ?5 + ?7`
       : 'c.updated > ?4 AND c.q IS NOT NULL ORDER BY c.updated DESC LIMIT ?5'}`;
  const binds = [t.target, t.kind === 'event' ? t.eventId : t.date, t.kind === 'event' ? t.no : t.slot,
    now - COMMENT.liveMs, COMMENT.liveList, now - COMMENT_VOICE.keepMs, COMMENT.liveVoices];
  let { results } = await env.DB.prepare(sql(true)).bind(...binds).all().catch(() => ({ results: null }));
  if (!results) {           // (no voice table yet: 0060; no q / a yet: 0059)
    ({ results } = await env.DB.prepare(sql(false)).bind(...binds.slice(0, 5)).all().catch(() => ({ results: [] })));
  }
  // (only the answers, and a voice message the driver recorded for it: what a driver writes is never read out; the
  // reporter's words are recorded in the app)
  const answers = results.map((r) => ({ id: r.id, steamId: r.steam_id, name: r.name, q: r.q, a: r.a,
    updated: r.updated, ms: r.ms, status: r.status, voice: r.voice || null, voiceMs: r.voice_ms || null }));
  const { results: tally } = await env.DB.prepare(`SELECT q, a, COUNT(*) AS n FROM comments
     WHERE target = ? AND q IS NOT NULL AND hidden = 0 GROUP BY q, a`).bind(t.target).all().catch(() => ({ results: [] }));
  const by = {};
  for (const r of tally) {
    if (!QUESTIONS[r.q]) continue;
    const x = by[r.q] || (by[r.q] = { q: r.q, counts: QUESTIONS[r.q].a.map(() => 0), n: 0 });
    if (r.a >= 0 && r.a < x.counts.length) { x.counts[r.a] += r.n; x.n += r.n; }
  }
  const poll = Object.values(by).sort((x, y) => y.n - x.n)[0] || null;
  return { answers, poll };
}
const DAY = 86400000, WEEK = 7 * DAY;
const dayOf = (ms) => new Date(ms).toISOString().slice(0, 10);
const isDay = (d) => { const t = Date.parse(d + 'T00:00:00Z'); return Number.isFinite(t) && dayOf(t) === d; };
const isDriver = (sid) => /^\d{17}$/.test(String(sid || ''));   // (an official league's or cup's owner is 'acr-daily')

/** What a comment is on, from its `on`: {kind: 'daily', date, slot} | {kind: 'tt', week, slot} | {kind: 'event',
 *  eventId, no}, each with its `target` (the `on` itself, as stored), or null. */
export function parseTarget(on) {
  const s = String(on == null ? '' : on);
  let m = /^(\d{4}-\d{2}-\d{2})\/([1-9])$/.exec(s);
  if (m && isDay(m[1])) return { kind: 'daily', date: m[1], slot: +m[2], target: s };
  m = /^tt:(\d{4}-\d{2}-\d{2})\/([1-9])$/.exec(s);
  if (m && isWeek(m[1])) return { kind: 'tt', week: m[1], slot: +m[2], target: s };
  m = /^event:([1-9]\d{0,9})\/(\d{1,2})$/.exec(s);
  if (m) return { kind: 'event', eventId: +m[1], no: +m[2], target: s };
  return null;
}

/** May driver `sid` comment on `t` now? -> {} (yes; for an event {ev}) or {error, status}. */
export async function mayComment(env, t, sid, now) {
  if (t.kind === 'daily') {
    if (t.date > dayOf(now) || t.date < dayOf(now - DAY)) return { error: 'too late to comment on that daily', status: 409 };
    // a run on its board (a time, a DNF, an invalid one: DNF there), or a start (a DNF there after an hour); not a
    // run the admin rejected
    const r = await env.DB.prepare(`SELECT 1 AS x FROM runs WHERE steam_id = ?1 AND date = ?2 AND slot = ?3 AND status != 'rejected'
      UNION SELECT 1 FROM attempts WHERE steam_id = ?1 AND date = ?2 AND slot = ?3 LIMIT 1`).bind(sid, t.date, t.slot).first();
    return r ? {} : { error: 'drive that daily first', status: 409 };
  }
  if (t.kind === 'tt') {
    if (now < weekStart(t.week) || now >= weekStart(t.week) + WEEK + DAY) return { error: 'too late to comment on that time trial', status: 409 };
    const r = await env.DB.prepare("SELECT 1 AS x FROM tt_runs WHERE steam_id = ? AND week = ? AND slot = ? AND status = 'finished' LIMIT 1")
      .bind(sid, t.week, t.slot).first();
    return r ? {} : { error: 'finish that time trial stage first', status: 409 };
  }
  const ev = await env.DB.prepare('SELECT id, league_id, name, closes, stages FROM league_events WHERE id = ?').bind(t.eventId).first();
  if (!ev) return { error: 'no such event', status: 404 };
  if (now > ev.closes + COMMENT.eventDays * DAY) return { error: 'too late to comment on that event', status: 409 };
  const [st, en] = await env.DB.batch([
    env.DB.prepare('SELECT retired FROM league_stage_times WHERE event_id = ? AND steam_id = ? AND stage_no = ?').bind(ev.id, sid, t.no),
    env.DB.prepare('SELECT status, done FROM league_entries WHERE event_id = ? AND steam_id = ?').bind(ev.id, sid)]);
  const time = st.results[0], entry = en.results[0];
  const driven = !!time && time.retired == null;                            // (a retired stage was not driven)
  const endedThere = !!entry && entry.status === 'dnf' && entry.done === t.no;   // the stage its DNF came on
  return driven || endedThere ? { ev } : { error: 'drive that stage first', status: 409 };
}

/** Who runs league `l` (a row with id, owner, kind) and so reads its events' comments, told of each new one: a
 *  championship's owner and admins, a rally's maker (kind 'event'), a cup's maker. Nobody for a 1V1, nor an official
 *  league's or cup's 'acr-daily' (the site's admin reads those: GET /api/admin/comments). -> [steamId] */
export async function readersOf(env, l) {
  if (!l || l.kind === 'h2h') return [];
  const ids = isDriver(l.owner) ? [l.owner] : [];
  if (l.kind === 'league') {
    const { results } = await env.DB.prepare("SELECT steam_id FROM league_members WHERE league_id = ? AND role = 'admin'").bind(l.id).all();
    ids.push(...results.map((r) => r.steam_id).filter(isDriver));
  }
  return [...new Set(ids)];
}

export { boardComments } from './commentboard.js';

/** A league event's comments for its page: every one for whoever runs it (all), else the viewer's own (sid) and, once
 *  it has closed (shown), the ones open to everyone (mode: its league's commentMode). Banned drivers' are left out,
 *  taken-down ones too but for their own driver.
 *  -> [{steamId, name, no (0 = SS1), text, updated, open, hidden?}], stage by stage, oldest first. */
export async function eventComments(env, eventId, all, sid, mode = 'driver', shown = false) {
  const pub = shown && mode !== 'private';
  if (!all && !sid && !pub) return [];
  const { results } = await env.DB.prepare(`SELECT c.steam_id, p.name, c.target, c.body, c.updated, c.hidden, c.open
      FROM comments c JOIN players p ON p.steam_id = c.steam_id
     WHERE c.event_id = ?1 AND c.body != '' AND p.banned = 0 AND (c.hidden = 0 OR c.steam_id = ?3)
       AND (?2 OR c.steam_id = ?3 OR (?4 AND (?5 OR c.open = 1)))
     ORDER BY c.created, c.id`).bind(eventId, all ? 1 : 0, sid || '', pub ? 1 : 0, mode === 'open' ? 1 : 0).all()
    .catch(() => ({ results: [] }));   // (no table yet: 0034)
  return results.map((r) => ({ steamId: r.steam_id, name: r.name, no: +r.target.split('/')[1], text: r.body, updated: r.updated,
    open: mode === 'open' || (mode === 'driver' && !!r.open), ...(r.hidden ? { hidden: true } : {}) })).sort((a, b) => a.no - b.no);
}

/** A comment on a daily or a time trial changed: its board is built again on the next request. */
async function dropBoard(env, t, dropDaily) {
  if (t.kind === 'daily') await dropDaily(t.date, t.slot);
  else if (t.kind === 'tt') await dropCached(env, [ttBoardKey(t.week, t.slot)]);
}

async function setComment(env, me, t, body, now, { json, err, dropDaily }, qa = null, open = null) {
  const ok = await mayComment(env, t, me.steam_id, now);
  if (ok.error) return err(ok.error, ok.status);
  const old = await env.DB.prepare('SELECT id, open FROM comments WHERE target = ? AND steam_id = ?').bind(t.target, me.steam_id).first();
  if (!old && !body && !qa) return json({ comment: null });
  const stmts = [];
  // (a league stage's: for everyone too, once the event has closed; not given: as it was)
  const isOpen = t.kind === 'event' ? (open == null ? !!(old && old.open) : !!open) : false;
  if (t.kind === 'event' && open != null && old) stmts.push(env.DB.prepare('UPDATE comments SET open = ? WHERE id = ?').bind(isOpen ? 1 : 0, old.id));
  if (old && body === null) {   // the questionnaire's answer alone: a line written on this run before is kept
    stmts.push(env.DB.prepare('UPDATE comments SET updated = ?, q = ?, a = ? WHERE id = ?').bind(now, qa.q, qa.a, old.id));
  } else if (old) {     // changed, or taken back (kept as '': written again later, nobody is told of it twice)
    stmts.push(qa
      ? env.DB.prepare('UPDATE comments SET body = ?, updated = ?, q = ?, a = ? WHERE id = ?').bind(body, now, qa.q, qa.a, old.id)
      : env.DB.prepare('UPDATE comments SET body = ?, updated = ? WHERE id = ?').bind(body, now, old.id));
  } else if (qa) {      // (with the questionnaire's answer: src/questions.js; 0059)
    stmts.push(env.DB.prepare(`INSERT INTO comments (steam_id, target, event_id, body, created, updated, q, a, open) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT (target, steam_id) DO UPDATE SET body = excluded.body, updated = excluded.updated, q = excluded.q, a = excluded.a`)
      .bind(me.steam_id, t.target, t.kind === 'event' ? t.eventId : null, body || '', now, now, qa.q, qa.a, isOpen ? 1 : 0));
  } else {
    stmts.push(env.DB.prepare(`INSERT INTO comments (steam_id, target, event_id, body, created, updated, open) VALUES (?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT (target, steam_id) DO UPDATE SET body = excluded.body, updated = excluded.updated`)
      .bind(me.steam_id, t.target, t.kind === 'event' ? t.eventId : null, body, now, now, isOpen ? 1 : 0));
    if (t.kind === 'event') {   // a new one on a league event: whoever runs it is told, in their inbox
      const l = await env.DB.prepare('SELECT id, owner, kind FROM leagues WHERE id = ?').bind(ok.ev.league_id).first();
      const to = (await readersOf(env, l)).filter((x) => x !== me.steam_id);
      // (not its words: they are read on the event's page, where a comment the admin took down, or its driver changed
      // or took back, is as it is now; a notice keeps what it says for good)
      const said = `${me.name} commented on ${ok.ev.name}, ${ssName(JSON.parse(ok.ev.stages || '[]'), t.no)}.`;
      if (to.length) stmts.push(noticesStmt(env, 'comment', to.map((x) => ({ to: x, body: said })), `event:${t.eventId}`, now));
    }
  }
  await env.DB.batch(stmts);
  await dropBoard(env, t, dropDaily);
  return json({ comment: body || qa ? { on: t.target, text: body || '', updated: now, ...(qa || {}), ...(t.kind === 'event' ? { open: isOpen } : {}) } : null });
}

async function adminComments(req, env, path, url, now, { json, err, dropDaily }) {
  if (path === '/api/admin/comments' && req.method === 'GET') {
    const days = Math.min(90, Math.max(1, Math.floor(+url.searchParams.get('days') || COMMENT.adminDays)));
    const { results } = await env.DB.prepare(`SELECT c.id, c.steam_id, p.name, p.banned, c.target, c.body, c.created, c.updated,
        c.hidden, e.name AS event, l.id AS league_id, l.name AS league, l.kind
        FROM comments c JOIN players p ON p.steam_id = c.steam_id
        LEFT JOIN league_events e ON e.id = c.event_id LEFT JOIN leagues l ON l.id = e.league_id
       WHERE c.updated > ? AND c.body != '' ORDER BY c.updated DESC LIMIT ?`).bind(now - days * DAY, COMMENT.adminList).all();
    return json({ days, comments: results.map((r) => ({ id: r.id, steamId: r.steam_id, name: r.name, banned: !!r.banned,
      on: r.target, kind: parseTarget(r.target)?.kind || null, text: r.body, created: r.created, updated: r.updated,
      hidden: !!r.hidden, ...(r.event ? { event: r.event, league: r.league, leagueId: r.league_id, leagueKind: r.kind } : {}) })) });
  }
  const m = path.match(/^\/api\/admin\/comments\/(\d+)$/);
  if (m && req.method === 'POST') {
    const b = await req.json().catch(() => ({}));
    if (!['hide', 'show'].includes(b && b.action)) return err('action: hide or show');
    const c = await env.DB.prepare('SELECT id, target FROM comments WHERE id = ?').bind(+m[1]).first();
    if (!c) return err('no such comment', 404);
    await env.DB.prepare('UPDATE comments SET hidden = ? WHERE id = ?').bind(b.action === 'hide' ? 1 : 0, c.id).run();
    const t = parseTarget(c.target);
    if (t) await dropBoard(env, t, dropDaily);
    return json({ id: c.id, hidden: b.action === 'hide' });
  }
  return err('not found', 404);
}

/** /api/comments and /api/admin/comments, or null for any other path. dropDaily(date, slot): a daily's board is to be
 *  built again (src/index.js); admin: the request carries the admin key. */
export async function commentsApi(req, env, path, url, me, sameOrigin, now, { json, err, admin, dropDaily }) {
  if (path === '/api/admin/comments' || path.startsWith('/api/admin/comments/')) {
    if (!admin) return err('not allowed', 403);
    return adminComments(req, env, path, url, now, { json, err, dropDaily });
  }
  const voiceGet = /^\/api\/comments\/voice\/(\d{1,12})$/.exec(path);
  if (path !== '/api/comments' && path !== '/api/comments/mine' && path !== '/api/comments/live' &&
      path !== '/api/comments/voice' && !voiceGet) return null;
  if (!me) return err('sign in with Steam first', 401);
  if (me.banned) return err('this account is banned', 403);
  if (!sameOrigin) return err('not allowed', 403);

  if (voiceGet && req.method === 'GET') {        // a voice message, for TV (the app plays it as team radio)
    const r = await env.DB.prepare(`SELECT v.data, v.target FROM comment_voice v
        JOIN comments c ON c.target = v.target AND c.steam_id = v.steam_id
        JOIN players p ON p.steam_id = v.steam_id
       WHERE v.id = ? AND v.created > ? AND c.hidden = 0 AND p.banned = 0`).bind(+voiceGet[1], now - COMMENT_VOICE.keepMs)
      .first().catch(() => null);
    const vt = r && parseTarget(r.target);
    if (!r || !vt || !voiceLive(vt, now)) return err('not found', 404);   // (its daily over: gone, the cron deletes it)
    const bytes = r.data instanceof Uint8Array ? r.data : new Uint8Array(r.data);
    return new Response(bytes, { headers: { 'content-type': 'audio/wav', 'cache-control': 'private, max-age=3600' } });
  }
  if (path === '/api/comments/voice' && req.method === 'POST') {   // the post-race interview's voice message
    const b = await req.json().catch(() => null);
    const t = parseTarget(b && b.on);
    if (!t) return err('nothing to comment on: a daily, a time trial stage or a league stage');
    if (!voiceLive(t, now)) return err('that daily is over: voice messages are deleted when it ends', 409);
    const bytes = b64bytes(b.wav);
    if (!bytes || bytes.length > COMMENT_VOICE.maxBytes) return err('a voice message is 20 seconds at most', 413);
    const info = wavInfo(bytes);
    if (!info) return err('a voice message is a mono 16-bit WAV');
    if (info.ms > COMMENT_VOICE.maxMs) return err('a voice message is 20 seconds at most', 413);
    if (info.ms < 500) return err('that recording is empty');
    if (info.peak < COMMENT_VOICE.minPeak) return err('that recording is silent: check the microphone in SETTINGS › Microphone', 422);
    const ok = await mayComment(env, t, me.steam_id, now);
    if (ok.error) return err(ok.error, ok.status);
    const old = await env.DB.prepare('SELECT id FROM comments WHERE target = ? AND steam_id = ?').bind(t.target, me.steam_id).first();
    await env.DB.batch([
      voiceCleanup(env, now),
      env.DB.prepare(`INSERT INTO comment_voice (target, steam_id, ms, data, created) VALUES (?, ?, ?, ?, ?)
          ON CONFLICT (target, steam_id) DO UPDATE SET ms = excluded.ms, data = excluded.data, created = excluded.created`)
        .bind(t.target, me.steam_id, info.ms, bytes, now),
      old ? env.DB.prepare('UPDATE comments SET updated = ? WHERE id = ?').bind(now, old.id)
        : env.DB.prepare(`INSERT INTO comments (steam_id, target, event_id, body, created, updated) VALUES (?, ?, ?, '', ?, ?)`)
          .bind(me.steam_id, t.target, t.kind === 'event' ? t.eventId : null, now, now)]);
    return json({ voice: { on: t.target, ms: info.ms } });
  }

  if (path === '/api/comments/live' && req.method === 'GET') {   // TV's reporter and poll (liveAnswers)
    const t = parseTarget(url.searchParams.get('on'));
    if (!t || (t.kind !== 'daily' && t.kind !== 'event')) return err('a daily (on=YYYY-MM-DD/slot) or a ranked stage (on=event:id/no)');
    if (t.kind === 'event') {     // (a ranked rally's stage only: other events' comments are for whoever runs them)
      const l = await env.DB.prepare('SELECT l.kind FROM league_events e JOIN leagues l ON l.id = e.league_id WHERE e.id = ?')
        .bind(t.eventId).first();
      if (!l || l.kind !== 'live') return err('a ranked stage only', 404);
    }
    return json(await liveAnswers(env, t, now));
  }

  if (path === '/api/comments/mine' && req.method === 'GET') {
    const ons = String(url.searchParams.get('on') || '').split(',').map((x) => x.trim()).filter((x) => parseTarget(x))
      .slice(0, COMMENT.mine);
    if (!ons.length) return json({ comments: {} });
    const { results } = await env.DB.prepare(`SELECT target, body FROM comments WHERE steam_id = ? AND body != ''
      AND target IN (${ons.map(() => '?').join(',')})`).bind(me.steam_id, ...ons).all();
    return json({ comments: Object.fromEntries(results.map((r) => [r.target, r.body])) });
  }
  if (path === '/api/comments' && req.method === 'POST') {
    const b = await req.json().catch(() => null);
    const t = parseTarget(b && b.on);
    if (!t) return err('nothing to comment on: a daily, a time trial stage or a league stage');
    const qa = answerOf(b);
    // (the app's questionnaire sends its answer alone, no text: the driver's line, if any, stays as it was)
    const open = typeof b.open === 'boolean' ? b.open : null;
    if (b.text == null && !qa && open != null) {   // (who may read it, alone: the line stays as it is)
      if (t.kind !== 'event') return err('only a league stage\'s comment can be open to everyone');
      const ok = await mayComment(env, t, me.steam_id, now);
      if (ok.error) return err(ok.error, ok.status);
      const r = await env.DB.prepare('UPDATE comments SET open = ? WHERE target = ? AND steam_id = ?').bind(open ? 1 : 0, t.target, me.steam_id).run();
      return r.meta.changes ? json({ open }) : err('no comment of yours there', 404);
    }
    if (b.text == null && qa) return setComment(env, me, t, null, now, { json, err, dropDaily }, qa, open);
    const body = text(b.text, COMMENT.maxLen + 1);
    if (body.length > COMMENT.maxLen) return err(`a comment is ${COMMENT.maxLen} characters at most`);
    if (badWord(body)) return err('the comment contains offensive language. Please rephrase it', 422);   // (src/wordfilter.js)
    return setComment(env, me, t, body, now, { json, err, dropDaily }, qa, open);
  }
  return err('not found', 404);
}
