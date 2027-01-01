// World Rally Series '27 (src/wrs.js): its data for the pages and the app, its awards.
//
//   GET /api/wrs[?season=n]   the season: its rounds (dates, places, the itinerary once out, each session with how many
//                             registered and whether I did), the standings, my place
//   GET /api/wrs/<s1r03>      a round: the above for it, and its classification (every driver's starts and score)
//
// The results are worked out from the sessions' own standings (src/leaguesapi.js eventsRows) each time they are asked
// for. The awards (wrsTick, the cron): each round's podium in wrs_awards once it is over (a trophy on the winner's driver
// page), the season's top three once its last round is, and the champion's badge (src/shop.js).

import { jsonText } from './nopicture.js';
import { classify, loadItineraries, wrsArt, revealed, roundOf, roundsOf, SEASONS, seasonAt, seasonOf, standings, WRS, wrsSeries } from './wrs.js';
import { eventsRows, routesRows } from './leaguesapi.js';
import { phaseOf, DRIVER_ROW } from './liverallies.js';
import { withTeams } from './drivers.js';
import { awardStmt } from './shop.js';
import { WEATHER } from './conditions.js';

export { wrsArt };

const json = (data, status = 200) => new Response(jsonText(data), {
  status, headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store' } });

/** The stage lengths (game stage id -> m). */
async function lengthsOf(env) {
  return new Map((await routesRows(env)).filter((r) => r.stage_id).map((r) => [r.stage_id, r.length || null]));
}

const timeLabel = (hhmm) => {
  const [h] = String(hhmm).split(':').map(Number);
  return h < 11 ? 'Morning' : h < 15 ? 'Midday' : h < 18 ? 'Afternoon' : 'Evening';
};

/** A round as the pages and the app show it; its stages only once its itinerary is out. */
function roundOut(r, now, art) {
  const open = revealed(r, now);
  const state = now < r.from ? 'upcoming' : now < r.sessions[0].starts ? 'itinerary' : now < r.ends ? 'live' : 'final';
  return { season: r.season, no: r.no, id: r.id, counts: r.counts, scored: r.scored, name: r.name, tag: r.tag, accent: r.accent, about: r.about,
    // (its length and stages only once its itinerary is out: a total says something of them too)
    from: r.from, ends: r.ends, places: r.places, surfaces: r.surfaces, km: open ? r.km : null, state, revealed: open,
    art: `${art}/${r.id}.jpg`, page: `/wrs/${r.id}`,
    stages: open && r.stages ? r.stages.map((x) => ({ no: x.no, name: x.name, place: x.place, surface: x.surface, lengthM: x.lengthM,
      weather: x.weather, weatherLabel: (WEATHER[x.weather] || {}).label || x.weather, time: x.time, timeLabel: timeLabel(x.time),
      service: x.service, zone: x.zone, day: x.day, power: x.power, again: x.again })) : null,
    sessions: r.sessions.map((x) => ({ key: x.key, starts: x.starts, label: x.label, closes: x.starts + WRS.openMs,
      signupOpens: x.starts - WRS.signupMs })) };
}

/** The sessions of these rounds as they stand: live_sessions rows and sign-up counts (mine too). */
async function sessionsState(env, rounds, sid) {
  const keys = rounds.flatMap((r) => r.sessions.map((x) => x.key));
  if (!keys.length) return { pub: new Map(), count: new Map() };
  const [{ results: rows }, { results: counts }] = await Promise.all([
    env.DB.prepare('SELECT series, starts, event_id FROM live_sessions WHERE series IN (SELECT value FROM json_each(?))').bind(JSON.stringify(keys)).all(),
    env.DB.prepare(`SELECT series, starts, SUM(${DRIVER_ROW}) AS n, MAX(steam_id = ? AND ${DRIVER_ROW}) AS mine,
        MAX(CASE WHEN steam_id = ? THEN car END) AS car
      FROM live_signups u WHERE series IN (SELECT value FROM json_each(?)) GROUP BY series, starts`).bind(sid || '', sid || '', JSON.stringify(keys)).all(),
  ]);
  const k = (a, b) => `${a}:${b}`;
  return { pub: new Map(rows.map((r) => [k(r.series, r.starts), r])), count: new Map(counts.map((c) => [k(c.series, c.starts), c])) };
}

/** Each round's classification (rounds over or under way), from its sessions' events. -> Map round no -> rows. */
async function classifyRounds(env, rounds, pub, now) {
  const ids = [];
  for (const r of rounds) for (const x of r.sessions) { const p = pub.get(`${x.key}:${x.starts}`); if (p && p.event_id > 0) ids.push(p.event_id); }
  const table = await eventsRows(env, ids, now);
  const out = new Map();
  for (const r of rounds) {
    const sessions = r.sessions.map((x) => {
      const p = pub.get(`${x.key}:${x.starts}`);
      return { key: x.key, starts: x.starts, label: x.label, eventId: p && p.event_id > 0 ? p.event_id : null,
        rows: p && p.event_id > 0 ? table.get(p.event_id) || [] : [] };
    });
    out.set(r.no, classify(sessions, WRS.stages));
  }
  return out;
}

/** The season's page data. */
export async function seasonData(env, seasonNo, me, now) {
  const season = seasonOf(seasonNo) || seasonAt(now);
  const lengths = await lengthsOf(env);
  const rounds = roundsOf(season.no, lengths, await loadItineraries(env, now));
  const sid = me ? me.steam_id : null;
  const { pub, count } = await sessionsState(env, rounds, sid);
  const started = rounds.filter((r) => now >= r.sessions[0].starts);
  const cls = await classifyRounds(env, started, pub, now);
  const art = wrsArt(env);
  const table = season.scored ? standings(started.map((r) => ({ no: r.no, rows: cls.get(r.no) || [] }))) : [];
  const roundsOut = rounds.map((r) => {
    const o = roundOut(r, now, art);
    for (const x of o.sessions) {
      const c = count.get(`${x.key}:${x.starts}`) || {}, p = pub.get(`${x.key}:${x.starts}`);
      Object.assign(x, { phase: phaseOf(x.starts, now, wrsSeries(x.key)), signups: c.n || 0, signedUp: !!c.mine, car: c.car || null,
        eventId: p && p.event_id > 0 ? p.event_id : null });
    }
    const rows = cls.get(r.no) || [];
    o.drivers = rows.length;
    o.podium = o.state === 'final' || o.state === 'live' ? rows.slice(0, 3).map((x) => ({ steamId: x.steamId, name: x.name,
      country: x.country, scoreMs: x.scoreMs, place: x.place })) : [];
    if (sid) { const m = rows.find((x) => x.steamId === sid); o.me = m ? { place: m.place, points: m.points, scoreMs: m.scoreMs, starts: m.starts.length } : null; }
    return o;
  });
  const next = roundsOut.find((r) => r.state !== 'final') || null;
  const out = {
    now, series: { name: WRS.name, short: WRS.short, cars: WRS.cars, art, logo: `${art}/logo.png`, banner: `${art}/banner.jpg`,
      rules: { slots: WRS.slots.map((x) => x.label), signupMin: WRS.signupMs / 60000, openMin: WRS.openMs / 60000,
        breakMin: WRS.breakMs / 60000, serviceMin: WRS.serviceMs / 60000, serviceAfter: WRS.serviceAfter, dnfMin: WRS.dnfMs / 60000,
        bestOf: WRS.bestOf, countRounds: WRS.countRounds, points: WRS.points, prize: WRS.prize, hardcore: true, assists: 'off',
        powerStage: WRS.power + 1, powerPoints: WRS.powerPoints, zones: WRS.zones, days: 3 } },
    season: { no: season.no, name: season.name, counts: season.counts, scored: !!season.scored, from: season.from,
      to: season.from + (season.weeks - 1) * 7 * 86400000 + 2 * 86400000, calendar: rounds.length > 0 },
    seasons: SEASONS.map((s) => ({ no: s.no, name: s.name, from: s.from, to: s.from + (s.weeks - 1) * 7 * 86400000 + 2 * 86400000,
      counts: s.counts, scored: !!s.scored, calendar: roundsOf(s.no).length > 0 })),
    rounds: roundsOut, next: next ? next.id : null,
    standings: table.slice(0, 300).map((d) => ({ place: d.place, steamId: d.steamId, name: d.name, country: d.country, avatar: d.avatar,
      points: d.points, wins: d.wins, rounds: d.rounds })),
    me: sid ? (() => { const d = table.find((x) => x.steamId === sid); return { signedIn: true, steamId: sid, place: d ? d.place : null, points: d ? d.points : 0 }; })()
      : { signedIn: false },
  };
  return withTeams(env, out);
}

/** A round's page data: the season's view of it, and its whole classification. */
export async function roundData(env, season, no, me, now) {
  const lengths = await lengthsOf(env);
  const r = roundOf(season, no, lengths, await loadItineraries(env, now));
  if (!r) return null;
  const sid = me ? me.steam_id : null;
  const { pub, count } = await sessionsState(env, [r], sid);
  const cls = now >= r.sessions[0].starts ? (await classifyRounds(env, [r], pub, now)).get(r.no) : [];
  const art = wrsArt(env);
  const o = roundOut(r, now, art);
  for (const x of o.sessions) {
    const c = count.get(`${x.key}:${x.starts}`) || {}, p = pub.get(`${x.key}:${x.starts}`);
    Object.assign(x, { phase: phaseOf(x.starts, now, wrsSeries(x.key)), signups: c.n || 0, signedUp: !!c.mine, car: c.car || null,
      eventId: p && p.event_id > 0 ? p.event_id : null });
  }
  const rounds = roundsOf(season);
  return withTeams(env, { now, series: { name: WRS.name, art, logo: `${art}/logo.png`, cars: WRS.cars }, round: o,
    season: { no: season, name: (seasonOf(season) || {}).name, counts: r.counts, scored: r.scored },
    prev: no > 1 ? rounds[no - 2].id : null, next: no < rounds.length ? rounds[no].id : null,
    classification: (cls || []).map((d) => ({ place: d.place, points: r.scored ? d.points : 0, steamId: d.steamId, name: d.name,
      eventPoints: r.scored ? d.eventPoints : 0, powerPoints: r.scored ? d.powerPoints : 0, powerMs: d.powerMs, powerPlace: d.powerPlace,
      country: d.country, avatar: d.avatar, car: d.car, scoreMs: d.scoreMs, average: d.average,
      starts: d.starts.map((x) => ({ label: x.label, totalMs: x.totalMs, stages: x.stages, finished: x.finished, eventId: x.eventId, car: x.car })) })),
    me: { signedIn: !!me } });
}

// What this Worker last answered for each page and viewer. The database refuses questions for seconds at a time when it is overloaded ("D1 DB
// is overloaded", 1 Jan 2027): the page is then given as it was, if that is not long ago, instead of an error.
const LAST_MS = 2 * 60000, LAST_N = 50;
const last = new Map();
async function orLast(key, now, build) {
  let d;
  try { d = await build(); } catch (e) {
    const had = last.get(key);
    if (!/D1 DB is overloaded/.test(String(e && e.message)) || !had || now - had.at > LAST_MS) throw e;
    console.warn('wrs: the last answer given,', String(e.message));
    return { ...had.d, now };
  }
  last.delete(key);
  if (d) last.set(key, { at: now, d });
  if (last.size > LAST_N) last.delete(last.keys().next().value);
  return d;
}

/** /api/wrs... -> a Response, or null (not ours). */
export async function wrsApi(req, env, path, me, now = Date.now()) {
  if (req.method !== 'GET' || (path !== '/api/wrs' && !path.startsWith('/api/wrs/'))) return null;
  const who = me ? me.steam_id : '';
  if (path === '/api/wrs') {
    const q = new URL(req.url).searchParams.get('season');
    const no = q != null && q !== '' ? +q : null;
    return json(await orLast(`${no}:${who}`, now, () => seasonData(env, no, me, now)));
  }
  const m = /^\/api\/wrs\/s(\d)r(\d\d)$/.exec(path);
  const d = m ? await orLast(`${m[0]}:${who}`, now, () => roundData(env, +m[1], +m[2], me, now)) : null;
  return d ? json(d) : json({ error: 'no such round' }, 404);
}

/** The awards, once (the cron): each counted round's podium when it is over, the season's top three and the champion's
 *  badge when its last round is. -> how many rows were written. */
export async function wrsTick(env, now = Date.now()) {
  let n = 0;
  for (const s of SEASONS.filter((x) => x.counts)) {
    const rounds = roundsOf(s.no);
    if (!rounds.length || now < rounds[0].ends) continue;
    const due = rounds.filter((r) => now >= r.ends && now < r.ends + 14 * 86400000);
    const last = rounds[rounds.length - 1];
    const seasonDue = now >= last.ends && now < last.ends + 14 * 86400000;
    if (!due.length && !seasonDue) continue;
    const keys = [...due.map((r) => `wrs:${r.id}`), ...(seasonDue ? [`wrs:s${s.no}`] : [])];
    const { results: marks } = await env.DB.prepare('SELECT key FROM marks WHERE key IN (SELECT value FROM json_each(?))').bind(JSON.stringify(keys)).all();
    const done = new Set(marks.map((x) => x.key));
    const todo = due.filter((r) => !done.has(`wrs:${r.id}`));
    const seasonTodo = seasonDue && !done.has(`wrs:s${s.no}`);
    if (!todo.length && !seasonTodo) continue;
    const need = seasonTodo ? rounds : todo;
    const { pub } = await sessionsState(env, need, null);
    const cls = await classifyRounds(env, need, pub, now);
    const stmts = [];
    const put = (round, d, place) => env.DB.prepare(`INSERT OR IGNORE INTO wrs_awards (season, round, steam_id, place, points, score_ms, at)
      VALUES (?, ?, ?, ?, ?, ?, ?)`).bind(s.no, round, d.steamId, place, d.points ?? 0, d.scoreMs ?? null, now);
    for (const r of todo) {
      for (const d of (cls.get(r.no) || []).filter((x) => x.place <= 3)) stmts.push(put(r.no, d, d.place));
      stmts.push(env.DB.prepare('INSERT OR IGNORE INTO marks (key, at) VALUES (?, ?)').bind(`wrs:${r.id}`, now));
    }
    if (seasonTodo) {
      const table = standings(rounds.map((r) => ({ no: r.no, rows: cls.get(r.no) || [] })));
      for (const d of table.filter((x) => x.place <= 3)) stmts.push(put(0, { ...d, scoreMs: null }, d.place));
      const champs = table.filter((x) => x.place === 1).map((x) => x.steamId);
      if (champs.length) stmts.push(awardStmt(env, WRS.champion, champs, now));
      stmts.push(env.DB.prepare('INSERT OR IGNORE INTO marks (key, at) VALUES (?, ?)').bind(`wrs:s${s.no}`, now));
    }
    if (stmts.length) { await env.DB.batch(stmts); n += stmts.length; }
  }
  return n;
}

/** A driver's World Rally Series trophies (their driver page): one statement for its batch. */
export const driverWrsStmt = (env, sid) => env.DB.prepare(`SELECT season, round, place, points, score_ms, at FROM wrs_awards
  WHERE steam_id = ? ORDER BY season DESC, round DESC LIMIT 60`).bind(sid);
/** Its rows as the page shows them: {season, round (0: the season), name, place, page}. */
export const driverWrs = (rows) => (rows || []).map((x) => {
  const r = x.round ? roundOf(x.season, x.round) : null;
  return { season: x.season, round: x.round, place: x.place, name: r ? r.name : `${WRS.name} · Season ${x.season}`,
    page: r ? `/wrs/${r.id}` : `/wrs?season=${x.season}` };
});

