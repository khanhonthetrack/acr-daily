// Stage scores and ACR Remixer's community page (the user, 3 Dec 2026: "a space (in community i guess, call it ACR
// Remixer) where they can vote for seeds they like ... after community trying they can share what seeds (stages) they
// enjoy, give scores" and "for any acr stage driven in acr daily in the post-race interview ... a question how would
// you vote this stage from 1 to 10 ... and then acr remixer has a ranking and possibility to drive").
//
// A driver scores a REMIXED stage 1 to 10 in the post-race interview of a run on it (the app's questionnaire.py): an
// event's remixed stage, or REMIX's daily ('hc:<date>', 2 to 15 Dec 2026: its past days only). The game's own stages are never scored (the user, 4 Dec 2026:
// "only remixer. Not for daily stages"), and no longer listed: `games` stays, empty, for the apps that read it.
// Only after driving it (the comments' rule, comments.js mayComment; REMIX: a go that ended). One score per driver per
// stage, the latest kept, whichever run it came after: a remixed stage is its three numbers ('remix:<level>:<seed>:
// <length>'), so REMIX's daily and every event that has the same numbers share their scores; a game stage is its stage
// id. On /remixer (src/remixerpage.js) the remixed stages ranked, each with its map and a way to drive it (a rally
// made from it, /rallies/new?remix=...), the ones driven but not scored yet, and the game's stages ranked too.
//
// API: POST /api/stages/vote {on, score}      (signed in) after a run: on as the interview's (comments.js parseTarget,
//                                              or 'hc:<date>')
//      POST /api/stages/vote {stage, score}   (signed in) a score of mine changed (on /remixer): only one given before
//      GET  /api/remixer                      the ranking: {top, fresh, games, levels, version, me?}

import { parseTarget, mayComment } from './comments.js';
import { REMIX_LEVELS, levelOf, remixerOf, remixTrack } from './remixstages.js';

export const VOTE = {
  prior: 3,          // the ranking's score: the average pulled towards everyone's by 3 scores of it (a stage with one 10
                     // isn't above one with forty 9s)
  list: 30,          // stages on each list (my scores of the three lists: one query, at most 100 values)
  fresh: 12,         // NEW: remixed stages with fewer scores than minTop, and as many driven with none yet
  minTop: 3,         // TOP: a remixed stage with 3 scores at least
  routePts: 160,     // a map's points at most (a route has up to 5000)
};

const isDay = (d) => { const t = Date.parse(d + 'T00:00:00Z'); return /^\d{4}-\d{2}-\d{2}$/.test(d) && Number.isFinite(t) && new Date(t).toISOString().slice(0, 10) === d; };

/** What a vote is given after: a comment's target, or REMIX's daily {kind 'hc', date}. -> target or null. */
export function voteTarget(on) {
  const m = /^hc:(\d{4}-\d{2}-\d{2})$/.exec(String(on || ''));
  if (m) return isDay(m[1]) ? { kind: 'hc', date: m[1], target: `hc:${m[1]}` } : null;
  return parseTarget(on);
}

export const remixKey = (p) => `remix:${p.level}:${p.seed}:${p.length}`;

/** A remixed stage's key back to its numbers, or null. */
export function keyRemix(k) {
  const m = /^remix:([A-Za-z0-9]+):(\d{6}):(\d{3,5})$/.exec(String(k || ''));
  return m ? { level: m[1], seed: +m[2], length: +m[3] } : null;
}

/** The stage a run was on -> {stage, track, rally, level?, seed?, length?} or null. A track is ACR DAILY's name
 *  (routes.track): a remixed one has its numbers in routes.remix, a game stage its id in routes.stage_id. */
export async function stageOf(env, t) {
  if (t.kind === 'hc') {
    const d = await env.DB.prepare('SELECT level, seed, length FROM hc_days WHERE date = ?').bind(t.date).first();
    return d && levelOf(d.level) ? remixInfo({ level: d.level, seed: d.seed, length: d.length }) : null;
  }
  let track = null;
  if (t.kind === 'daily') {
    track = (await env.DB.prepare('SELECT track FROM schedule WHERE date = ? AND slot = ?').bind(t.date, t.slot).first())?.track;
  } else if (t.kind === 'tt') {
    track = (await env.DB.prepare('SELECT track FROM tt_schedule WHERE week = ? AND slot = ?').bind(t.week, t.slot).first())?.track;
  } else if (t.kind === 'event') {
    const ev = await env.DB.prepare('SELECT stages FROM league_events WHERE id = ?').bind(t.eventId).first();
    try { track = ev ? (JSON.parse(ev.stages)[t.no] || {}).track : null; } catch { track = null; }
  }
  if (!track) return null;
  const r = await env.DB.prepare('SELECT stage_id, remix FROM routes WHERE track = ?').bind(track).first();
  let rx = null;
  try { rx = r && r.remix ? JSON.parse(r.remix) : null; } catch { rx = null; }
  if (rx && levelOf(rx.level)) return remixInfo(rx);
  return { stage: r && r.stage_id ? r.stage_id : `track:${track}`, track, rally: rallyOfTrack(track) };
}

function remixInfo(p) {
  const lv = levelOf(p.level);
  return { stage: remixKey(p), track: remixTrack(p), rally: lv.rally, level: p.level, seed: +p.seed, length: +p.length };
}

const RALLIES = ['Monte Carlo', 'Alsace', 'Greece', 'Wales', 'Sweden', 'Portugal', 'Livigno', 'London'];
const rallyOfTrack = (track) => RALLIES.find((r) => String(track).startsWith(r + ' ')) || null;

/** May driver sid score the stage of t? (driven: the comments' rule; REMIX: a go of theirs that ended) */
async function mayVote(env, t, sid, now) {
  if (t.kind === 'hc') {
    const r = await env.DB.prepare("SELECT 1 AS x FROM hc_runs WHERE date = ? AND steam_id = ? AND state IN ('finished', 'dnf') LIMIT 1")
      .bind(t.date, sid).first();
    return r ? {} : { error: 'drive that stage first', status: 409 };
  }
  return mayComment(env, t, sid, now);
}

/** From when a score after t may be on /remixer (a review, 3 Dec 2026: a stage must not get out before its drivers have
 *  driven it): a daily's or a time trial's at once (their stages are public); REMIX's once its day is over (its numbers
 *  are kept from drivers until their go); an event's once the last event of its championship, cup or rally closes (its
 *  stages may be hidden until then, and a cup's rounds drive the same ones). */
async function shownAt(env, t, now) {
  if (t.kind === 'hc') return Date.parse(t.date + 'T00:00:00Z') + 86400000;
  if (t.kind !== 'event') return now;
  const r = await env.DB.prepare(`SELECT MAX(e2.closes) AS c FROM league_events e JOIN league_events e2 ON e2.league_id = e.league_id WHERE e.id = ?`)
    .bind(t.eventId).first();
  return Math.max(now, (r && r.c) || 0);
}

const scoreOf = (x) => { const n = Number(x); return Number.isInteger(n) && n >= 1 && n <= 10 ? n : null; };

async function summary(env, stage) {
  const r = await env.DB.prepare(`SELECT COUNT(*) AS n, AVG(v.score) AS avg FROM stage_votes v JOIN players p ON p.steam_id = v.steam_id
     WHERE v.stage = ? AND p.banned = 0`).bind(stage).first();
  return { n: r ? r.n : 0, avg: r && r.avg != null ? Math.round(r.avg * 10) / 10 : null };
}

/** POST /api/stages/vote */
async function vote(req, env, me, now, { json, err }) {
  const b = await req.json().catch(() => null);
  const score = scoreOf(b && b.score);
  if (!score) return err('a score from 1 to 10');
  if (b.on != null) {                                   // after a run (the interview)
    const t = voteTarget(b.on);
    if (!t) return err('nothing to score: a daily, a time trial stage, an event stage or REMIX');
    const ok = await mayVote(env, t, me.steam_id, now);
    if (ok.error) return err(ok.error, ok.status);
    const st = await stageOf(env, t);
    if (!st) return err('no such stage', 404);
    // (remixed stages alone: the user, 4 Dec 2026, "mark a stage from 1 to 10 only remixer. Not for daily stages")
    if (!st.level) return err('only remixed stages are scored', 409);
    const shown = await shownAt(env, t, now);
    // (given again after another run of it: the score the latest, on the list from the later of the two)
    await env.DB.batch([
      env.DB.prepare(`INSERT OR IGNORE INTO voted_stages (stage, track, rally, level, seed, length, first_on, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?)`)
        .bind(st.stage, st.track, st.rally, st.level || null, st.seed || null, st.length || null, t.target, now),
      env.DB.prepare(`INSERT INTO stage_votes (stage, steam_id, score, target, created, updated, shown_at) VALUES (?, ?, ?, ?, ?, ?, ?)
          ON CONFLICT (stage, steam_id) DO UPDATE SET score = excluded.score, target = excluded.target, updated = excluded.updated,
            shown_at = MAX(stage_votes.shown_at, excluded.shown_at)`)
        .bind(st.stage, me.steam_id, score, t.target, now, now, shown)]);
    return json({ stage: st.stage, track: st.track, score, ...(await summary(env, st.stage)) });
  }
  const stage = String(b.stage || '');                  // changed on /remixer: one of mine
  if (!keyRemix(stage)) return err('only remixed stages are scored', 409);
  const old = await env.DB.prepare('SELECT 1 AS x FROM stage_votes WHERE stage = ? AND steam_id = ?').bind(stage, me.steam_id).first();
  if (!old) return err('score a stage after driving it: in the post-race interview', 409);
  await env.DB.prepare('UPDATE stage_votes SET score = ?, updated = ? WHERE stage = ? AND steam_id = ?').bind(score, now, stage, me.steam_id).run();
  return json({ stage, score, ...(await summary(env, stage)) });
}

/** A route's points thinned to a map's (every k-th, the last kept). */
export function thin(pts, max = VOTE.routePts) {
  if (!Array.isArray(pts) || pts.length <= max) return Array.isArray(pts) ? pts : null;
  const k = (pts.length - 1) / (max - 1);
  return Array.from({ length: max }, (_, i) => pts[Math.round(i * k)]);
}

/** A remixed stage's map: REMIX's day of the same numbers (its first app's route), or its route's own points. */
async function routesOf(env, list) {
  const rx = list.filter((x) => x.level);
  if (!rx.length) return;
  // (by REMIX's date: a fresh one's own, a scored one's first score's if it came after REMIX; D1 takes 100 values a query)
  const dateOf = (x) => x.date || (/^hc:(\d{4}-\d{2}-\d{2})$/.exec(x.firstOn || '') || [])[1];
  const dates = [...new Set(rx.map(dateOf).filter(Boolean))];
  const [{ results }, { results: rr }] = await Promise.all([
    dates.length ? env.DB.prepare(`SELECT level, seed, length, route FROM hc_days WHERE route IS NOT NULL AND date IN (${dates.map(() => '?').join(',')})`)
      .bind(...dates).all().catch(() => ({ results: [] })) : { results: [] },
    env.DB.prepare(`SELECT track, points FROM routes WHERE track IN (${rx.map(() => '?').join(',')}) AND points != '[]'`)
      .bind(...rx.map((x) => x.track)).all().catch(() => ({ results: [] }))]);
  for (const x of rx) {
    const d = results.find((r) => r.level === x.level && +r.seed === +x.seed && +r.length === +x.length);
    const r = rr.find((y) => y.track === x.track);
    try { x.route = thin(JSON.parse((d && d.route) || (r && r.points) || 'null')); } catch { x.route = null; }
  }
}

const out = (r, m) => ({ stage: r.stage, track: r.track, rally: r.rally, ...(r.level ? { level: r.level, seed: r.seed, length: r.length,
  name: (levelOf(r.level) || {}).name || r.level } : {}), n: r.n, avg: Math.round(r.avg * 10) / 10,
  score: Math.round(((r.s + VOTE.prior * m) / (r.n + VOTE.prior)) * 100) / 100, firstOn: r.first_on });

/** GET /api/remixer */
export async function ranking(env, me, now) {
  const g = await env.DB.prepare(`SELECT AVG(v.score) AS m FROM stage_votes v JOIN players p ON p.steam_id = v.steam_id WHERE p.banned = 0`)
    .first().catch(() => null);
  const m = g && g.m != null ? g.m : 6;
  const today = new Date(now).toISOString().slice(0, 10);
  // (only scores already shown: shownAt; the sum as a real, or SQLite divides whole numbers to a whole number)
  const sql = (remixed, having, order) => `SELECT s.stage, s.track, s.rally, s.level, s.seed, s.length, s.first_on, COUNT(*) AS n,
      SUM(v.score) AS s, AVG(v.score) AS avg
      FROM stage_votes v JOIN voted_stages s ON s.stage = v.stage JOIN players p ON p.steam_id = v.steam_id
     WHERE p.banned = 0 AND v.shown_at <= ?4 AND s.level IS ${remixed ? 'NOT ' : ''}NULL
     GROUP BY s.stage HAVING ${having} ORDER BY ${order} LIMIT ?3`;
  const BEST = '(SUM(v.score) * 1.0 + ?1 * ?2) / (COUNT(*) + ?1) DESC, COUNT(*) DESC';
  const [a, few, soon] = await env.DB.batch([
    // TOP: VOTE.minTop scores at least (one 10 from a rally's own maker isn't the best stage there is)
    env.DB.prepare(sql(true, 'COUNT(*) >= ?5', BEST)).bind(VOTE.prior, m, VOTE.list, now, VOTE.minTop),
    env.DB.prepare(sql(true, 'COUNT(*) < ?5', 'MAX(v.updated) DESC')).bind(VOTE.prior, m, VOTE.fresh, now, VOTE.minTop),
    // REMIX's today and the days ahead: never listed, whatever scored them (its numbers kept until a go)
    env.DB.prepare('SELECT level, seed, length FROM hc_days WHERE date >= ?').bind(today)])
    .catch(() => [{ results: [] }, { results: [] }, { results: [] }]);
  const ahead = new Set(soon.results.map((d) => remixKey(d)));
  const top = a.results.map((r) => out(r, m)).filter((x) => !ahead.has(x.stage));
  // (the game's own stages: no longer on ACR Remixer's page, the user 4 Dec 2026; kept empty for apps that read it)
  const games = [];
  // NEW: remixed stages with a score or two, then REMIX's past days driven and not scored yet, newest first
  const { results: days } = await env.DB.prepare(`SELECT d.date, d.level, d.seed, d.length,
      (SELECT COUNT(DISTINCT steam_id) FROM hc_runs r WHERE r.date = d.date AND r.state IN ('finished', 'dnf')) AS drivers
      FROM hc_days d WHERE d.date < ? ORDER BY d.date DESC LIMIT 40`).bind(today).all()
    .catch(() => ({ results: [] }));
  const fresh = few.results.map((r) => out(r, m)).filter((x) => !ahead.has(x.stage));
  const listed = new Set(top.concat(fresh).map((x) => x.stage));
  const known = new Set(a.results.concat(few.results).map((r) => r.stage));   // (scored, if not shown yet)
  let unscored = 0;
  for (const d of days) {
    if (!levelOf(d.level) || !d.drivers) continue;
    const x = { ...remixInfo(d), name: levelOf(d.level).name, drivers: d.drivers, on: `hc:${d.date}`, date: d.date };
    if (listed.has(x.stage) || known.has(x.stage) || ahead.has(x.stage)) continue;
    fresh.push(x);
    listed.add(x.stage);
    if (++unscored >= VOTE.fresh) break;
  }
  await routesOf(env, top.concat(fresh));
  let mine = null;
  if (me) {
    const keys = top.concat(games, fresh).map((x) => x.stage);
    const { results } = keys.length ? await env.DB.prepare(`SELECT stage, score FROM stage_votes WHERE steam_id = ? AND stage IN (${keys.map(() => '?').join(',')})`)
      .bind(me.steam_id, ...keys).all() : { results: [] };
    mine = Object.fromEntries(results.map((r) => [r.stage, r.score]));
    // (a remixed stage I drove on REMIX and haven't scored, listed or not yet: scored here, as after the go)
    const { results: goes } = await env.DB.prepare(`SELECT d.date, d.level, d.seed, d.length FROM hc_runs r JOIN hc_days d ON d.date = r.date
       WHERE r.steam_id = ? AND r.state IN ('finished', 'dnf') AND r.date < ? ORDER BY r.date DESC LIMIT 400`)
      .bind(me.steam_id, today).all().catch(() => ({ results: [] }));
    const drove = new Map();
    for (const d of goes) if (!drove.has(remixKey(d))) drove.set(remixKey(d), `hc:${d.date}`);
    for (const x of top.concat(fresh)) {
      if (drove.has(x.stage)) { x.drove = true; x.on = drove.get(x.stage); }
    }
  }
  return { version: remixerOf(env), prior: VOTE.prior, mean: Math.round(m * 10) / 10, top, fresh, games, mine,
    levels: REMIX_LEVELS.map((l) => ({ level: l.level, rally: l.rally, name: l.name, min: l.min, max: l.max })) };
}

/** /api/stages/vote, /api/remixer: a Response, or null. */
export async function stageVotesApi(req, env, path, me, sameOrigin, now, deps) {
  const { json, err } = deps;
  if (path === '/api/remixer' && req.method === 'GET') return json(await ranking(env, me, now));
  if (path !== '/api/stages/vote') return null;
  if (req.method !== 'POST') return err('POST', 405);
  if (!me) return err('sign in with Steam first', 401);
  if (me.banned) return err('this account is banned', 403);
  if (!sameOrigin) return err('not allowed', 403);
  return vote(req, env, me, now, deps);
}
