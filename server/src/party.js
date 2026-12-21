// PARTY: hotseat, several people taking turns on one PC (docs/party-mode.md; the user, 17 Dec 2026). The host's app, in the
// game, runs it; the others join on their phones (/p/<code>, the QR on the host's screen), signed in, or the host types a
// name for a guest without an account.
//
// Two things to drive:
//   a party rally: everyone drives SS1, then everyone SS2...; from SS2 on the last-placed drives first and the leader last.
//     A DNF (or a stage missed) counts as the stage's slowest time + PT.dnfMs, so nobody is out for the evening. It is
//     the party's own: on no board, not rated, no credits.
//   an official event (SS1, SS2, the CODRIVER daily, TT1, TT2), one after another, each on their OWN account: their go of
//     the day, their place on the board, their credits. The results are what the boards say; nothing is kept here.
//
// SEATS. The host's PC never has anyone else's sign-in. The app stays signed in as the host and names the seat it drives
// for (header X-ACR-Seat); seatGate, before any route runs, makes the request that driver's: only for a party of the
// host's own, only for someone who joined it and was let in, only what driving needs (SEAT_PATHS), and only for an event
// they pressed READY for on their own phone. So nobody's one go can be used up by mistake, and no stake is ever paid by
// the host's PC (SS2's and TT2's are paid on the phone, with the driver's own session, before READY).
//
//   POST /api/party                      a new party (the host's earlier one ends) -> {party}
//   GET  /api/party/mine                 the host's app: their party, with the turn to drive (its stage, its route)
//   GET  /api/party/<code>               anyone with the code: who is in, standings, whose turn; my own seat
//   POST /api/party/<code>/join|leave    me, from my phone
//   POST /api/party/<code>/ready         {on}: READY for the official event that is on (or not after all)
//   POST /api/party/<code>/<action>      the host: guest {name}, ok {seat}, remove {seat}, rally {stages | random, car...},
//                                        official {what}, time {seat, no, status, totalMs, penaltyMs}, skip {seat}, end

import { isEmailId, NEEDS_STEAM } from './accounts.js';
import { POOL_CARS, carByName } from './cars.js';
import { MENU_TIMES, TIMES, WEATHER, describe } from './conditions.js';
import { LIVE_SLOT, copilotOn, stageOut } from './copilot.js';
import { feeOf, ttOn, weekOf } from './timetrial.js';
import { creditsOn } from './credits.js';
import { checkName } from './drivers.js';
import { WEEKEND_RULES } from './weekend.js';
import { N_ } from './i18n.js';

export const PT = { seats: 8, stagesMin: 1, stagesMax: 12, dnfMs: 60000, liveMs: 12 * 3600000, sendMs: 24 * 3600000, keepMs: 30 * 86400000,
  repairs: [0, 1, 2, 3, 4] };
const CODE_CHARS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';   // (no 0 / O, 1 / I)
const DAY = 86400000;
const dayOf = (ms) => new Date(ms).toISOString().slice(0, 10);

function newCode() {
  const b = new Uint8Array(8);                        // (32 letters: 40 bits; the host still lets each one in)
  crypto.getRandomValues(b);
  return [...b].map((x) => CODE_CHARS[x % CODE_CHARS.length]).join('');
}
export const cleanCode = (s) => { const c = String(s || '').toUpperCase().replace(/[^A-Z0-9]/g, ''); return /^[A-HJ-NP-Z2-9]{8}$/.test(c) ? c : null; };

// ------------------------------------------------------------------ a party rally's sums (pure: test/party.test.mjs)

/** The standings after stages 1..upTo. seats: [{id, joined}], times: [{seat_id, no, status, total_ms}]. Each stage: the
 *  time, or (a DNF, a stage missed) its slowest time + PT.dnfMs; a stage nobody finished counts for nobody.
 *  -> [{seat, totalMs, gapMs, place, dnfs, stages: [{no, ms, dnf}]}], best first (equal: who was in earlier). */
export function standings(seats, times, upTo) {
  const at = new Map(times.map((t) => [`${t.seat_id}/${t.no}`, t]));
  const rows = seats.map((s) => ({ seat: s.id, totalMs: 0, dnfs: 0, stages: [] }));
  for (let no = 1; no <= upTo; no++) {
    const done = seats.map((s) => at.get(`${s.id}/${no}`)).filter((t) => t && t.status === 'finished');
    const slow = done.length ? Math.max(...done.map((t) => t.total_ms)) + PT.dnfMs : 0;
    seats.forEach((s, i) => {
      const t = at.get(`${s.id}/${no}`), dnf = !(t && t.status === 'finished'), ms = dnf ? slow : t.total_ms;
      rows[i].totalMs += ms;
      rows[i].dnfs += dnf ? 1 : 0;
      rows[i].stages.push({ no, ms: done.length ? ms : null, dnf });
    });
  }
  const order = rows.map((r, i) => i).sort((a, b) => rows[a].totalMs - rows[b].totalMs || a - b);
  const lead = order.length ? rows[order[0]].totalMs : 0;
  return order.map((i, k) => ({ ...rows[i], gapMs: rows[i].totalMs - lead,
    place: k && rows[i].totalMs === rows[order[k - 1]].totalMs ? order.findIndex((j) => rows[j].totalMs === rows[i].totalMs) + 1 : k + 1 }));
}

/** Where the rally is. seats: those still in, in joining order ({id, skipped: the stage they asked to drive later});
 *  everyone: with those who left (they stay in the standings). -> {no (the stage now, 1..; stages + 1: over), over,
 *  queue: [seat id] (who still drives it, first next), standings (after the stages complete)}. */
export function turns(stages, seats, everyone, times) {
  const did = new Set(times.map((t) => `${t.seat_id}/${t.no}`));
  let no = 1;
  while (no <= stages && seats.length && seats.every((s) => did.has(`${s.id}/${no}`))) no++;
  const table = standings(everyone, times, no - 1);
  if (no > stages || !seats.length) return { no, over: no > stages, queue: [], standings: table };
  // the first stage as they joined; then last place first, the leader last
  const rank = new Map(table.map((r, i) => [r.seat, i]));
  const order = no === 1 ? seats.slice() : seats.slice().sort((a, b) => rank.get(b.id) - rank.get(a.id));
  const left = order.filter((s) => !did.has(`${s.id}/${no}`));
  const later = (s) => (s.skipped === no ? 1 : 0);
  return { no, over: false, queue: [...left.filter((s) => !later(s)), ...left.filter(later)].map((s) => s.id), standings: table };
}

// ------------------------------------------------------------------ what may be driven

/** The official events: {what: the challenge id its runs carry (or starts with)}. */
export function officialId(env, what, now) {
  const date = dayOf(now), week = weekOf(now);
  if (what === 'ss1' || what === 'ss2') return `${date}/${what[2]}`;
  if ((what === 'tt1' || what === 'tt2') && ttOn(env, week)) return `tt:${week}/${what[2]}`;
  if (what === 'cp' && copilotOn(env, date)) return `cp:${date}`;
  return null;
}
/** A run's or a lobby's challenge id -> the event it is READY for ('cp:2026-12-18/7' -> 'cp:2026-12-18'). */
const eventOf = (cid) => (/^cp:/.test(cid) ? String(cid).split('/')[0] : String(cid || ''));

/** The rally the host set up -> {value: {stages: [{track, weather, time}], car (null: each their own), damage: 'carry' |
 *  'fresh', repair: a service every n stages}} | {error}. random: n: that many, drawn from the pool. */
export function checkRally(b, tracks, rand = Math.random) {
  const pick = (list) => list[Math.floor(rand() * list.length)];
  const weathers = Object.keys(WEATHER), times = MENU_TIMES.map((t) => t.id);
  let stages = b.stages;
  if (b.random != null) {
    const n = Number(b.random);
    if (!Number.isInteger(n) || n < PT.stagesMin || n > Math.min(PT.stagesMax, tracks.length)) return { error: `${PT.stagesMin} to ${PT.stagesMax} stages` };
    const left = tracks.slice();
    stages = Array.from({ length: n }, () => ({ track: left.splice(Math.floor(rand() * left.length), 1)[0], weather: pick(weathers), time: pick(times) }));
  }
  if (!Array.isArray(stages) || stages.length < PT.stagesMin || stages.length > PT.stagesMax) return { error: `${PT.stagesMin} to ${PT.stagesMax} stages` };
  const out = [];
  for (const s of stages) {
    if (!s || !tracks.includes(s.track)) return { error: 'unknown stage' };
    if (s.weather != null && !Object.hasOwn(WEATHER, s.weather)) return { error: 'unknown weather' };
    if (s.time != null && !TIMES.some((t) => t.id === s.time)) return { error: 'unknown time of day' };
    out.push({ track: s.track, weather: s.weather || 'Clear', time: s.time || 'midday' });
  }
  const car = b.car ? carByName(b.car) || POOL_CARS.find((c) => c.id === b.car) : null;
  if (b.car && !POOL_CARS.includes(car)) return { error: 'unknown car' };
  const repair = b.repair == null ? 3 : Number(b.repair);
  if (!PT.repairs.includes(repair)) return { error: 'a repair every 1 to 4 stages, or none' };
  return { value: { stages: out, car: car ? car.name : null, damage: b.damage === 'fresh' ? 'fresh' : 'carry', repair } };
}

// ------------------------------------------------------------------ reading a party

const live = (p, now) => p.state === 'open' && now < p.expires;
const spec = (p) => { try { return JSON.parse(p.spec) || {}; } catch { return {}; } };
const partyRow = (env, code) => env.DB.prepare('SELECT * FROM parties WHERE code = ?').bind(code).first();

async function seatsOf(env, id) {
  const { results } = await env.DB.prepare(`SELECT s.*, p.name AS pname, p.avatar, p.country FROM party_seats s LEFT JOIN players p ON p.steam_id = s.steam_id
    WHERE s.party_id = ? ORDER BY s.id`).bind(id).all();
  return results;
}
const person = (s) => ({ seat: s.id, name: s.steam_id ? s.pname || s.name : s.name, steamId: s.steam_id || null, avatar: s.avatar || null, country: s.country || null,
  ...(s.car ? { car: s.car } : {}), ...(s.left_at ? { left: true } : {}) });

const DRIVING_MS = 30000;      // a position newer than this: at the wheel now (the app sends one every 5 s)

/** What each seat has done in the official event on now: Map seat id -> {ready, driving, driven, status, totalMs}. The boards'
 *  own rows, asked for by account. */
async function officialState(env, what, cid, seats, now) {
  const people = seats.filter((s) => s.steam_id), ids = JSON.stringify(people.map((s) => s.steam_id));
  const IN = '(SELECT value FROM json_each(?))';
  const { results: ready } = await env.DB.prepare(`SELECT seat_id FROM party_ready WHERE cid = ? AND seat_id IN ${IN}`).bind(cid, JSON.stringify(seats.map((s) => s.id))).all();
  const on = new Set(ready.map((r) => r.seat_id)), got = new Map();
  const take = (rows) => { for (const r of rows) if (!got.has(r.sid)) got.set(r.sid, { driven: true, status: r.status || null, totalMs: r.status === 'finished' ? r.ms ?? null : null }); };
  if (what === 'ss1' || what === 'ss2') {
    const [date, slot] = cid.split('/');
    const [runs, starts] = await env.DB.batch([
      env.DB.prepare(`SELECT steam_id AS sid, status, total_ms AS ms FROM runs WHERE date = ? AND slot = ? AND steam_id IN ${IN} ORDER BY COALESCE(started_at, created), id`).bind(date, +slot, ids),
      env.DB.prepare(`SELECT steam_id AS sid FROM attempts WHERE date = ? AND slot = ? AND steam_id IN ${IN}`).bind(date, +slot, ids)]);
    take(runs.results);
    take(starts.results);
  } else if (what === 'cp') {
    const { results } = await env.DB.prepare(`SELECT t.steam_id AS sid, r.status, r.total_ms AS ms FROM copilot_tries t LEFT JOIN copilot_runs r ON r.lobby_id = t.lobby_id
      WHERE t.date = ? AND t.role = 'driver' AND t.steam_id IN ${IN}`).bind(cid.slice(3), ids).all();
    take(results);
  } else {
    const [, week, slot] = cid.match(/^tt:(.+)\/(\d)$/);
    const { results } = await env.DB.prepare(`SELECT steam_id AS sid, 'finished' AS status, MIN(total_ms) AS ms FROM tt_runs WHERE week = ? AND slot = ? AND status = 'finished'
      AND steam_id IN ${IN} GROUP BY steam_id`).bind(week, +slot, ids).all();
    for (const r of results) got.set(r.sid, { driven: false, status: 'finished', totalMs: r.ms });   // (as often as they like)
  }
  const [, when, slot] = cid.match(/^(?:tt:|cp:)?([^/]+)(?:\/(\d))?$/), tt = /^tt/.test(what);
  const { results: at } = await env.DB.prepare(`SELECT steam_id AS sid FROM ${tt ? 'tt_live' : 'live'} WHERE ${tt ? 'week' : 'date'} = ? AND slot = ?
    AND state = 'live' AND updated > ? AND steam_id IN ${IN}`).bind(when, what === 'cp' ? LIVE_SLOT : +slot, now - DRIVING_MS, ids).all();
  const wheel = new Set(at.map((r) => r.sid));
  return new Map(people.map((s) => {
    const g = got.get(s.steam_id);
    return [s.id, { ready: on.has(s.id), driven: false, status: null, totalMs: null, ...g, driving: wheel.has(s.steam_id) && !(g && g.driven && g.status) }];
  }));
}

/** A party as its page and the host's app show it. me: whoever asks (their own seat). host: the host's app: with the turn
 *  to drive (its stage as the app takes it) and who waits to be let in. */
async function view(env, p, me, now, deps, host = false) {
  const all = await seatsOf(env, p.id), sp = spec(p), open = live(p, now);
  const inn = all.filter((s) => s.ok && !s.left_at), ever = all.filter((s) => s.ok);
  const mine = me ? all.find((s) => s.steam_id === me.steam_id && !s.left_at) : null;
  const out = { code: p.code, state: open ? 'open' : 'over', created: p.created, expires: p.expires, now, max: PT.seats,
    host: person(all.find((s) => s.steam_id === p.host) || { id: 0, name: '?' }).name, seats: inn.map(person),
    waiting: all.filter((s) => !s.ok && !s.left_at).length,
    me: mine ? { seat: mine.id, ok: !!mine.ok, host: p.host === me.steam_id } : null, mode: p.mode || null };
  if (host) out.knocking = all.filter((s) => !s.ok && !s.left_at).map(person);
  if (p.mode === 'rally') {
    const { results: times } = await env.DB.prepare('SELECT seat_id, no, status, total_ms, penalty_ms FROM party_times WHERE party_id = ?').bind(p.id).all();
    const T = turns(sp.stages.length, inn, ever, times);
    const tracks = [...new Set(sp.stages.map((s) => s.track))];
    const { results: routes } = await env.DB.prepare(`SELECT track, length, stage_id${host ? ', points' : ''} FROM routes WHERE track IN (SELECT value FROM json_each(?))`)
      .bind(JSON.stringify(tracks)).all();
    const route = new Map(routes.map((r) => [r.track, r]));
    const ch = (s, i, car, seat) => {
      const r = route.get(s.track), o = stageOut(dayOf(p.created), p.id, { track: s.track, car, weather: s.weather, time: s.time }, r ? { ...r, points: null } : null, deps);
      return { ...o, id: `pt:${p.id}/${i + 1}${seat ? '/' + seat : ''}`, kind: 'party', weekend: WEEKEND_RULES, hardcore: false, no: i + 1, startsAt: p.created, endsAt: p.expires };
    };
    const names = new Map(all.map((s) => [s.id, person(s)]));
    out.rally = { car: sp.car, damage: sp.damage, repair: sp.repair, no: Math.min(T.no, sp.stages.length), over: T.over,
      stages: sp.stages.map((s, i) => { const o = ch(s, i, sp.car || POOL_CARS[0].name); return { no: i + 1, name: o.menuName, rally: o.rally, lengthM: o.lengthM, stageId: o.stageId,
        ...describe(s.weather, s.time), service: sp.damage === 'carry' && sp.repair > 0 && i > 0 && i % sp.repair === 0 }; }),
      queue: T.queue.map((id) => names.get(id)),
      times: times.map((t) => ({ seat: t.seat_id, no: t.no, status: t.status, totalMs: t.status === 'finished' ? t.total_ms : null, penaltyMs: t.penalty_ms })),
      standings: T.standings.map((r) => ({ ...r, ...names.get(r.seat) })) };
    if (host && open && T.queue.length) {
      const seat = inn.find((s) => s.id === T.queue[0]), s = sp.stages[T.no - 1], car = sp.car || seat.car || null;
      const r = route.get(s.track);
      out.turn = { ...person(seat), no: T.no, skipped: seat.skipped === T.no,
        ...(car ? { ch: { ...ch(s, T.no - 1, car, seat.id), ...(r && r.points ? { route: JSON.parse(r.points) } : {}) } } : { needsCar: true }) };
    }
  } else if (p.mode === 'official') {
    const cid = officialId(env, sp.what, now);
    const st = cid ? await officialState(env, sp.what, cid, inn, now) : new Map();
    out.official = { what: sp.what, id: cid, over: !cid, hidden: sp.what === 'cp',
      seats: inn.map((s) => ({ ...person(s), ...(st.get(s.id) || { guest: true }) })) };
    if (mine && mine.ok && cid) out.official.mine = { ...st.get(mine.id), why: await whyNot(env, sp.what, cid, me, now) };
  }
  return out;
}

/** Why this driver can't press READY for an event yet (null: they can): driven already, a stake or a fee to pay first
 *  ({pay}: how much, on their own phone), no Steam account for one that has one. */
async function whyNot(env, what, cid, me, now) {
  if (me.banned) return { text: N_('this account is banned') };
  const q = (sql, ...a) => env.DB.prepare(sql).bind(...a).first();
  const driven = { text: N_('you have driven it already: it counts once') };
  if (what === 'ss1' || what === 'ss2') {
    const [date, slot] = cid.split('/');
    if (await q('SELECT 1 AS x FROM attempts WHERE steam_id = ? AND date = ? AND slot = ?', me.steam_id, date, +slot)) return driven;
    if (what === 'ss2' && creditsOn(env, date)) {
      if (isEmailId(me.steam_id)) return { text: NEEDS_STEAM };
      if (!await q('SELECT 1 AS x FROM wagers WHERE steam_id = ? AND date = ? AND slot = 2', me.steam_id, date)) return { text: N_('place your stake first'), pay: 'wager' };
    }
  } else if (what === 'cp') {
    if (await q("SELECT 1 AS x FROM copilot_tries WHERE steam_id = ? AND date = ? AND role = 'driver'", me.steam_id, cid.slice(3))) return driven;
  } else {
    const [, week, slot] = cid.match(/^tt:(.+)\/(\d)$/), fee = feeOf(env, week, +slot);
    if (fee) {
      if (isEmailId(me.steam_id)) return { text: NEEDS_STEAM };
      if (!await q('SELECT 1 AS x FROM tt_entries WHERE steam_id = ? AND week = ? AND slot = ?', me.steam_id, week, +slot)) return { text: N_('pay the entry fee first'), pay: 'tt', slot: +slot, fee };
    }
  }
  return null;
}

// ------------------------------------------------------------------ a seat's requests

/** What the host's app may send for a seat (X-ACR-Seat). */
const SEAT_PATHS = /^\/api\/(live|runs|tt\/live|tt\/runs|copilot\/live|copilot\/runs|copilot\/lobbies(\/\d+(\/(ready|alone|leave|remove))?)?)$/;
const ACTING = new WeakMap();                        // request -> the seat's player (index.js playerFrom asks for it)
export const actingFor = (req) => ACTING.get(req) || null;

/** Before any route: a request with X-ACR-Seat becomes that driver's, or is refused. host: whoever is signed in.
 *  -> null (go on: actingFor(req) is the driver, if there was a seat) or {error, status}. */
export async function seatGate(req, env, path, host, now) {
  const id = req.headers.get('X-ACR-Seat');
  if (id == null) return null;
  const no = (error) => ({ error, status: 403 });
  if (!/^\d{1,12}$/.test(id) || !SEAT_PATHS.test(path)) return no('not from a party seat');
  if (!host || host.banned) return no('this party is not yours');
  const s = await env.DB.prepare(`SELECT s.id, s.steam_id, s.ok, s.left_at, p.host, p.state, p.expires, p.ended FROM party_seats s JOIN parties p ON p.id = s.party_id WHERE s.id = ?`).bind(+id).first();
  if (!s || s.host !== host.steam_id) return no('this party is not yours');
  if (!s.steam_id || !s.ok) return no('nobody is signed in on this seat');
  // which event: READY pressed for it, on their own phone
  const run = /\/runs$/.test(path);
  let cid = null;
  if (/^\/api\/copilot\/lobbies/.test(path)) cid = `cp:${dayOf(now)}`;
  else { const b = await req.clone().json().catch(() => null); cid = eventOf(b && b.challengeId); }
  const r = await env.DB.prepare('SELECT at FROM party_ready WHERE seat_id = ? AND cid = ?').bind(s.id, cid).first();
  if (!r) return no('they have not pressed READY for this on their phone');
  // after the party (or once they left): only a run that was still to be sent
  const over = s.left_at || (live(s, now) ? null : s.ended || s.expires);
  if (over && !(run && now - over < PT.sendMs)) return no('this party is over');
  const p = await env.DB.prepare('SELECT * FROM players WHERE steam_id = ?').bind(s.steam_id).first();
  if (!p || p.banned) return no('this account is banned');
  ACTING.set(req, { ...p, seat: s.id });
  return null;
}

// ------------------------------------------------------------------ the API

const endStmts = (env, where, args, now) => [
  env.DB.prepare(`UPDATE party_seats SET left_at = ?1 WHERE left_at IS NULL AND party_id IN (SELECT id FROM parties WHERE state = 'open' AND ${where})`).bind(now, ...args),
  env.DB.prepare(`UPDATE parties SET state = 'over', ended = ?1 WHERE state = 'open' AND ${where}`).bind(now, ...args)];
/** Someone in once a party rally is under way: the stages the others are done with count as missed (a DNF's time each),
 *  so they go on with everyone instead of driving them all first. */
async function catchUp(env, p, seatId, now) {
  if (p.mode !== 'rally') return;
  const n = spec(p).stages.length, seats = (await seatsOf(env, p.id)).filter((s) => s.ok && !s.left_at && s.id !== seatId);
  const { results: times } = await env.DB.prepare('SELECT seat_id, no, status, total_ms FROM party_times WHERE party_id = ?').bind(p.id).all();
  const { no } = turns(n, seats, seats, times), missed = [];
  for (let k = 1; k < no; k++) {
    missed.push(env.DB.prepare("INSERT OR IGNORE INTO party_times (party_id, seat_id, no, status, created) VALUES (?, ?, ?, 'dnf', ?)").bind(p.id, seatId, k, now));
  }
  if (missed.length) await env.DB.batch(missed);
}
/** The cron: parties past their time ended, old ones forgotten. */
export async function partyTick(env, now) {
  await env.DB.batch([...endStmts(env, 'expires <= ?2', [now], now),
    ...['party_times', 'party_seats'].map((t) => env.DB.prepare(`DELETE FROM ${t} WHERE party_id IN (SELECT id FROM parties WHERE created < ?)`).bind(now - PT.keepMs)),
    env.DB.prepare('DELETE FROM party_ready WHERE at < ?').bind(now - 8 * DAY),
    env.DB.prepare('DELETE FROM parties WHERE created < ?').bind(now - PT.keepMs)]);
}

/** /api/party...: a Response, or null. deps: index.js ttDeps. */
export async function partyApi(req, env, path, me, sameOrigin, now, deps) {
  if (path !== '/api/party' && !path.startsWith('/api/party/')) return null;
  const { json, err } = deps, post = req.method === 'POST';
  const b = post ? await req.json().catch(() => null) || {} : {};
  if (post) {
    if (!me) return err('sign in first', 401);
    if (!sameOrigin) return err('refused: not from this site', 403);
    if (me.banned) return err('this account is banned', 403);
  }
  if (path === '/api/party') {
    if (!post) return err('not found', 404);
    const code = newCode();
    await env.DB.batch([...endStmts(env, 'host = ?2', [me.steam_id], now),
      env.DB.prepare('UPDATE party_seats SET left_at = ? WHERE steam_id = ? AND left_at IS NULL').bind(now, me.steam_id),
      env.DB.prepare("INSERT INTO parties (code, host, state, created, expires) VALUES (?, ?, 'open', ?, ?)").bind(code, me.steam_id, now, now + PT.liveMs),
      env.DB.prepare('INSERT INTO party_seats (party_id, steam_id, name, joined, ok) SELECT id, ?, ?, ?, 1 FROM parties WHERE code = ?').bind(me.steam_id, me.name, now, code)]);
    return json({ party: await view(env, await partyRow(env, code), me, now, deps, true) });
  }
  if (path === '/api/party/mine') {
    if (!me) return err('sign in first', 401);
    const p = await env.DB.prepare("SELECT * FROM parties WHERE host = ? AND state = 'open' AND expires > ? ORDER BY id DESC LIMIT 1").bind(me.steam_id, now).first();
    return json({ party: p ? await view(env, p, me, now, deps, true) : null });
  }
  const m = path.match(/^\/api\/party\/([A-Za-z0-9-]{8,9})(?:\/([a-z]+))?$/), code = m && cleanCode(m[1]);
  const p = code ? await partyRow(env, code) : null;
  if (!p) return err('no party with that code', 404);
  const hosts = !!me && me.steam_id === p.host, action = m[2] || '';
  if (!post) return action ? err('not found', 404) : json({ party: await view(env, p, me, now, deps, false) });
  const done = async () => json({ ok: true, party: await view(env, await partyRow(env, code), me, now, deps, hosts) });
  if (!live(p, now)) return err('this party is over', 410);
  const q = (sql, ...a) => env.DB.prepare(sql).bind(...a);
  const here = 'party_id = ? AND left_at IS NULL';

  if (action === 'join') {
    const had = await q(`SELECT id FROM party_seats WHERE ${here} AND steam_id = ?`, p.id, me.steam_id).first();
    if (had) return done();
    const back = await q('SELECT id FROM party_seats WHERE party_id = ? AND steam_id = ? ORDER BY id DESC', p.id, me.steam_id).first();
    const [, r] = await env.DB.batch([
      // (one party at a time: out of any other they only joined)
      q('UPDATE party_seats SET left_at = ?1 WHERE steam_id = ?2 AND left_at IS NULL AND party_id != ?3 AND NOT EXISTS (SELECT 1 FROM parties x WHERE x.id = party_seats.party_id AND x.host = ?2)', now, me.steam_id, p.id),
      back ? q(`UPDATE party_seats SET left_at = NULL, ok = ?4 WHERE id = ?1 AND (SELECT COUNT(*) FROM party_seats WHERE party_id = ?2 AND left_at IS NULL) < ?3
          AND NOT EXISTS (SELECT 1 FROM party_seats WHERE steam_id = ?5 AND left_at IS NULL)`, back.id, p.id, PT.seats, hosts ? 1 : 0, me.steam_id)
        : q(`INSERT INTO party_seats (party_id, steam_id, name, joined, ok) SELECT ?1, ?2, ?3, ?4, 0
          WHERE (SELECT COUNT(*) FROM party_seats WHERE party_id = ?1 AND left_at IS NULL) < ?5
            AND NOT EXISTS (SELECT 1 FROM party_seats WHERE steam_id = ?2 AND left_at IS NULL)`, p.id, me.steam_id, me.name, now, PT.seats)]);
    if (!r.meta.changes) {
      return err(await q('SELECT 1 AS x FROM party_seats WHERE steam_id = ? AND left_at IS NULL', me.steam_id).first() ? 'you are hosting another party: end it first' : 'this party is full', 409);
    }
    return done();
  }
  if (action === 'leave') {
    if (hosts) return err('you are the host: end the party on your PC', 409);
    await q(`UPDATE party_seats SET left_at = ? WHERE ${here} AND steam_id = ?`, now, p.id, me.steam_id).run();
    return done();
  }
  if (action === 'ready') {
    const s = await q(`SELECT id, ok FROM party_seats WHERE ${here} AND steam_id = ?`, p.id, me.steam_id).first();
    if (!s || !s.ok) return err('the host has to let you in first', 403);
    const what = p.mode === 'official' ? spec(p).what : null, cid = what && officialId(env, what, now);
    if (!cid) return err('nothing to be ready for', 409);
    if (b.on === false) await q('DELETE FROM party_ready WHERE seat_id = ? AND cid = ?', s.id, cid).run();
    else {
      const why = await whyNot(env, what, cid, me, now);
      if (why) return err(why.text, 409);
      await q('INSERT OR REPLACE INTO party_ready (seat_id, cid, at) VALUES (?, ?, ?)', s.id, cid, now).run();
    }
    return done();
  }

  if (!hosts) return err('only the host does that', 403);
  const seat = Number(b.seat) || 0;
  if (action === 'end') {
    await env.DB.batch(endStmts(env, 'id = ?2', [p.id], now));
    return done();
  }
  if (action === 'guest') {                            // someone without an account: a name, for this party only
    const c = checkName(b.name);
    if (c.error) return err(c.error);
    const r = await q(`INSERT INTO party_seats (party_id, steam_id, name, joined, ok) SELECT ?1, NULL, ?2, ?3, 1
      WHERE (SELECT COUNT(*) FROM party_seats WHERE party_id = ?1 AND left_at IS NULL) < ?4`, p.id, c.value, now, PT.seats).run();
    if (!r.meta.changes) return err('this party is full', 409);
    await catchUp(env, p, r.meta.last_row_id, now);
    return done();
  }
  if (action === 'ok') {
    const r = await q(`UPDATE party_seats SET ok = 1 WHERE ${here} AND id = ? AND ok = 0`, p.id, seat).run();
    if (r.meta.changes) await catchUp(env, p, seat, now);
    return done();
  }
  if (action === 'remove') {
    await q(`UPDATE party_seats SET left_at = ? WHERE ${here} AND id = ? AND (steam_id IS NULL OR steam_id != ?)`, now, p.id, seat, me.steam_id).run();
    return done();
  }
  if (action === 'car') {                              // each their own car: which one
    const c = b.car ? carByName(b.car) || POOL_CARS.find((x) => x.id === b.car) : null;
    if (!POOL_CARS.includes(c)) return err('unknown car');
    await q(`UPDATE party_seats SET car = ? WHERE ${here} AND id = ?`, c.name, p.id, seat).run();
    return done();
  }
  if (action === 'rally') {
    const pool = await deps.pool();
    const { results } = await q('SELECT track FROM routes WHERE stage_id IS NOT NULL AND track IN (SELECT value FROM json_each(?))', JSON.stringify(pool.tracks)).all();
    const c = checkRally(b, results.map((r) => r.track));
    if (c.error) return err(c.error);
    await env.DB.batch([q('DELETE FROM party_times WHERE party_id = ?', p.id), q('UPDATE party_seats SET skipped = NULL WHERE party_id = ?', p.id),
      q("UPDATE parties SET mode = 'rally', spec = ? WHERE id = ?", JSON.stringify(c.value), p.id)]);
    return done();
  }
  if (action === 'official') {
    if (!officialId(env, String(b.what || ''), now)) return err('not on today', 409);
    await q("UPDATE parties SET mode = 'official', spec = ? WHERE id = ?", JSON.stringify({ what: b.what }), p.id).run();
    return done();
  }
  if (action === 'time' || action === 'skip') {
    if (p.mode !== 'rally') return err('no party rally is on', 409);
    const v = await view(env, p, me, now, deps, true), t = v.turn;
    if (action === 'time') {
      const no = Number(b.no), fin = b.status === 'finished', ms = Math.round(Number(b.totalMs)), pen = Math.max(0, Math.round(Number(b.penaltyMs) || 0));
      if (!fin && b.status !== 'dnf') return err('status: finished or dnf');
      if (fin && !(ms >= 10000 && ms < 4 * 3600000)) return err('not a stage time');
      const there = await q('SELECT status FROM party_times WHERE party_id = ? AND seat_id = ? AND no = ?', p.id, seat, no).first();
      if (there) return done();                        // (sent twice: the first stays)
      if (!t || t.seat !== seat || t.no !== no) return err('it is not their turn', 409);
      await q('INSERT OR IGNORE INTO party_times (party_id, seat_id, no, status, total_ms, penalty_ms, created) VALUES (?, ?, ?, ?, ?, ?, ?)',
        p.id, seat, no, fin ? 'finished' : 'dnf', fin ? ms : null, fin ? pen : null, now).run();
      return done();
    }
    if (!t || t.seat !== seat) return err('it is not their turn', 409);
    // (once: to the end of this stage's queue; again, or with nobody else to go: the stage missed)
    if (t.skipped || v.rally.queue.length < 2) {
      await q("INSERT OR IGNORE INTO party_times (party_id, seat_id, no, status, created) VALUES (?, ?, ?, 'dnf', ?)", p.id, seat, t.no, now).run();
    } else await q('UPDATE party_seats SET skipped = ? WHERE id = ?', t.no, seat).run();
    return done();
  }
  return err('not found', 404);
}
