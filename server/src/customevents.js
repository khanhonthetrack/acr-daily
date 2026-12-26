// CUSTOM events (the user, 4 Dec 2026): "In custom, its like a server lobby. People can set up their own custom
// multistage events. So let people via website set it up just like ranked. A logo if needed, time, break interval, time
// interval for drivers, max drivers, public or private, which stages"; "also allow codriver custom events where people
// can sign up in pairs".
//
// Anyone signed in makes one on the website (/custom/new): its stages, car and rules as a rally's (the event builder,
// src/leaguepages.js), and a session's settings: when it starts, from when drivers can register, how many, the interval
// between two drivers' starts, how long each has to start on their turn, the break between stages, when car 1 starts,
// how long it runs, public or private (its code or invite link to register), solo or crews (a driver and a co-driver
// sign up as a pair; a driver without one starts alone), a logo. It then runs as a ranked session does (src/liverallies.js: the same
// sign-up, start list, one car at a time, DRIVE, judging and results), under the series key 'cu<id>' and the hidden
// holder league 'cust<id>' (its event's page /e/<id> has the standings, as a ranked session's).
//
//   GET  /api/custom                    the events to come and under way (public ones, and mine), and the ones over in
//                                       the last 7 days with their winners
//   GET  /api/custom/:id                one: its settings, its stages (unless hidden until the start), mine to edit
//   POST /api/custom                    a new one {name, about, starts, signupFrom, maxDrivers, gapS, turnS, breakMin,
//                                       firstMin, openMin (0: worked out), public, crew, event: the builder's event}
//   POST /api/custom/:id/edit           the same, before its start (with drivers in: not its car or crew)
//   POST /api/custom/:id/cancel         called off, before its start
//   POST /api/custom/:id/logo           a PNG / JPEG / WebP (square-ish, 200 KB at most), or {remove: true}
//   GET  /api/custom/code?code=         a private one's id from its code
//   GET  /c/:id/logo                    the logo
// Registering, pairing, the queues and the standings: /api/liverallies/cu<id>/<starts>/... (src/liverallies.js).

import { anyCar } from './cars.js';
import { stageParts } from './conditions.js';
import { menuName } from './stages.js';
import { LIMITS, newCode, normCode, showCode, sniffImage, text } from './leagues.js';
import { checkForm, eventsRows, routesRows } from './leaguesapi.js';
import { carsOfSeries, classesOf, customLogoUrl, customSeries, DRIVER_ROW, holderStmt, phaseOf, timesOf } from './liverallies.js';
import { deliver, hookView, SITE_HOOK, siteHookSetting } from './sitehooks.js';
import { localNotes } from './copilot.js';
import { lang, registerData, t, tq, tqp, ts } from './i18n.js';
import { BUILDER_JS, IMPORT_JS, shell } from './leaguepages.js';
import { autoOpen, checkCustom, CUSTOM } from './customrules.js';
import { checkGroup, combine, GROUP, spacedError } from './customgroups.js';

const MIN = 60000, DAY = 24 * 3600000;

export { CUSTOM, autoOpen, checkCustom };

/** A logo as sent: -> {value: {type}} or {error, status}. */
export function checkLogo(bytes) {
  const L = CUSTOM.logo;
  if (bytes.length > L.maxBytes) return { status: 413, error: `the picture is ${Math.round(bytes.length / 1000)} KB: ${L.maxBytes / 1000} KB at most` };
  const img = sniffImage(bytes);
  if (!img) return { status: 415, error: 'a PNG, JPEG or WebP picture, please' };
  const r = img.w / img.h;
  if (img.w < L.min || img.h < L.min || img.w > L.max || img.h > L.max || r < L.minRatio || r > L.maxRatio) {
    return { status: 422, error: `a logo of ${L.min} to ${L.max} pixels a side, about square (it is ${img.w} x ${img.h})` };
  }
  return { value: img };
}

/** The event (checkForm: its stages, car, rules) for a custom event's settings: one car, one class or several
 *  classes (each its own results), its stages in one place or several (the user, 4 Dec 2026: "multi stage, multi
 *  country, and multiclass"). */
async function checkSpec(env, ev, v, now) {
  const b = { ...(ev || {}), name: v.name };
  // (its window: from its start; how long, worked out from the stages when left to us)
  const probe = await checkForm(env, { ...b, opens: v.starts, closes: v.starts + (v.openMs || CUSTOM.openMin[1] * MIN) }, v.starts);
  if (probe.error) return probe;
  if (probe.value.stages.length > CUSTOM.stages) return { error: `at most ${CUSTOM.stages} stages` };
  if (!v.openMs) {
    const routes = new Map((await routesRows(env)).map((r) => [r.track, r]));
    v.openMs = autoOpen({ ...v, lengthsM: probe.value.stages.map((s) => (routes.get(s.track) || {}).length || 8000) });
  }
  const { rally, car, car_class: carClass, car_classes: carClasses, rules, stages, hide } = probe.value;
  return { value: { rally, car, car_class: carClass, ...(carClasses ? { car_classes: carClasses } : {}), rules, stages, hide } };
}

// ------------------------------------------------------------------ what the pages and the app get

/** A custom event in a list: its settings, how many registered, whether I'm in, its phase. */
function listOut(s, r, now, sid) {
  const phase = s.cancelled ? 'cancelled' : phaseOf(s.starts, now, s);
  return { id: s.id, key: s.key, name: s.name, about: s.about, logo: customLogoUrl(s), page: `/c/${s.id}`,
    owner: { steamId: s.owner, name: r.owner_name || null }, mine: !!sid && sid === s.owner,
    starts: s.starts, ...timesOf(s.starts, s), phase, rally: s.rally, stages: s.stages, car: s.car, carClass: s.carClass,
    carClasses: s.carClasses || null, places: (s.rally || '').split(' · ').filter(Boolean),
    cars: carsOfSeries(s).map((c) => c.name),
    crew: s.crew, public: s.public, maxDrivers: s.maxDrivers, signups: r.n || 0, myRole: r.my_role || null,
    eventId: r.event_id || null, gapS: s.timing.gapMs / 1000, turnS: s.timing.turnMs / 1000, breakMin: s.timing.breakMs / MIN,
    firstMin: s.timing.firstStartMs / MIN, openMin: Math.round(s.openMs / MIN), cancelled: s.cancelled,
    // (one of an event's sessions, its results added up: src/customgroups.js; its number of how many)
    group: r.group_id ? { id: r.group_id, no: r.group_no || 1, of: r.group_n || 1, count: r.count_mode || GROUP.modeDefault,
      dnfMin: Math.round((r.dnf_ms || GROUP.dnfDefault * MIN) / MIN) } : null,
    // (a championship's live round: whose, and the season it counts in; null: a one-off of the championship)
    championship: s.champ ? { id: s.champ.leagueId, name: r.champ_name || null, seasonId: s.champ.seasonId,
      season: r.season_name || null, page: `/l/${s.champ.leagueId}` } : null };
}

const LIST_SQL = `SELECT c.*, p.name AS owner_name, ls.event_id, cl.name AS champ_name, cs.name AS season_name,
    EXISTS (SELECT 1 FROM league_members cm WHERE cm.league_id = c.league_id AND cm.steam_id = ?1) AS champ_member,
    (SELECT COUNT(*) FROM live_signups u WHERE u.series = 'cu' || c.id AND u.starts = c.starts AND ${DRIVER_ROW}) AS n,
    (SELECT COALESCE(u.role, 'driver') FROM live_signups u WHERE u.series = 'cu' || c.id AND u.starts = c.starts AND u.steam_id = ?1) AS my_role,
    (SELECT COUNT(*) FROM custom_events g WHERE c.group_id IS NOT NULL AND g.group_id = c.group_id AND g.cancelled = 0) AS group_n,
    (SELECT COUNT(*) FROM custom_events g WHERE c.group_id IS NOT NULL AND g.group_id = c.group_id AND g.cancelled = 0
      AND g.starts <= c.starts) AS group_no
  FROM custom_events c LEFT JOIN players p ON p.steam_id = c.owner
    LEFT JOIN live_sessions ls ON ls.series = 'cu' || c.id AND ls.starts = c.starts
    LEFT JOIN leagues cl ON cl.id = c.league_id LEFT JOIN league_seasons cs ON cs.id = c.season_id`;
// (a private championship's live round: its members see it as well)
const SEEN = `(c.public = 1 OR c.owner = ?1 OR EXISTS (SELECT 1 FROM live_signups u WHERE u.series = 'cu' || c.id
    AND u.starts = c.starts AND u.steam_id = ?1)
    OR (c.league_id IS NOT NULL AND EXISTS (SELECT 1 FROM league_members cm WHERE cm.league_id = c.league_id AND cm.steam_id = ?1)))`;

/** GET /api/custom: to come and under way (by start), and the last week's over (newest first) with their winners. */
async function listAll(env, sid, now) {
  const [{ results: ahead }, { results: over }] = await Promise.all([
    env.DB.prepare(`${LIST_SQL} WHERE c.starts + c.open_ms > ?2 AND (c.cancelled = 0 OR c.owner = ?1) AND ${SEEN}
      ORDER BY c.starts LIMIT 100`).bind(sid || '', now).all(),
    env.DB.prepare(`${LIST_SQL} WHERE c.starts + c.open_ms <= ?2 AND c.starts + c.open_ms > ?3 AND c.cancelled = 0 AND ${SEEN}
      AND ls.event_id > 0 ORDER BY c.starts DESC LIMIT 40`).bind(sid || '', now, now - CUSTOM.recentMs).all(),
  ]);
  const upcoming = ahead.map((r) => { const s = customSeries(r); return s && listOut(s, r, now, sid); }).filter(Boolean);
  const table = await eventsRows(env, over.map((r) => r.event_id), now);
  const recent = over.map((r) => {
    const s = customSeries(r);
    if (!s) return null;
    const rows = table.get(r.event_id) || [];
    const won = rows.find((x) => x.rank === 1), me = sid ? rows.find((x) => x.steamId === sid) : null;
    return { ...listOut(s, r, now, sid), phase: 'over', drivers: rows.length,
      winner: won ? { steamId: won.steamId, name: won.name, country: won.country || null, totalMs: won.totalMs } : null,
      me: me ? { rank: me.rank || null, status: me.status, totalMs: me.totalMs ?? null } : null };
  }).filter(Boolean);
  return { now, upcoming, recent, limits: { ...CUSTOM, logo: undefined } };
}

/** GET /api/custom/:id: one, with its stages (their names and lengths, the weather and time of day; hidden until its
 *  start as its maker set it, to everyone but its maker) and its code to its maker. */
async function oneOut(env, id, sid, now, code) {
  const r = await env.DB.prepare(`${LIST_SQL} WHERE c.id = ?2`).bind(sid || '', id).first();
  const s = customSeries(r);
  if (!s) return null;
  const mine = !!sid && sid === s.owner;
  // (private: seen by its maker, its drivers and anyone with its code; the others know it is there)
  const can = s.public || mine || r.my_role || r.champ_member || (code && normCode(code) === s.code);
  const out = { ...listOut(s, r, now, sid), canSee: !!can };
  if (!can) return { id: s.id, name: s.name, public: false, canSee: false, logo: out.logo, owner: out.owner, starts: s.starts, phase: out.phase };
  const hide = s.spec.hide || null;
  const shown = mine || now >= s.starts;
  const routes = new Map((await routesRows(env)).map((x) => [x.track, x]));
  out.stagesList = s.spec.stages.map((st, k) => {
    const rt = routes.get(st.track) || {};
    const hideStage = hide && hide.stages && !shown, hideWx = hide && hide.weather && !shown, hideT = hide && hide.times && !shown;
    return { no: k + 1, day: st.day, name: hideStage ? null : (rt.stage_id && menuName(rt.stage_id)) || stageParts(st.track).stageName,
      lengthM: hideStage ? null : Math.round(rt.length || 0), rally: stageParts(st.track).rally || null,
      weather: hideWx ? null : st.weather, time: hideT ? null : st.time };
  });
  out.rules = s.spec.rules;
  out.hide = hide;
  out.cars = carsOfSeries(s).map((c) => ({ name: c.name, id: c.id, cls: c.cls }));
  if (mine) { out.code = s.code; out.showCode = showCode(s.code); out.form = { event: { name: s.name, ...specForm(s.spec) } }; }
  if (r.group_id) out.group = { ...out.group, ...(await groupOut(env, r, s, now)) };
  if (mine && r.group_id) Object.assign(out.form, { count: r.count_mode || GROUP.modeDefault,
    dnfMin: Math.round((r.dnf_ms || GROUP.dnfDefault * MIN) / MIN) });
  if (mine && !s.champ) {                              // (its results sent to its maker's website: theirs only, #153)
    const l = await env.DB.prepare('SELECT site_hook, site_hook_key FROM leagues WHERE id = ?').bind(s.holder).first();
    out.siteHook = l ? hookView(l) : { set: false };
  }
  return out;
}
/** An event's sessions (src/customgroups.js): each one's start, phase and rally, and the results across them as they
 *  stand (a session's start counted once it is over). r: one session's row. -> {sessions, standings} */
async function groupOut(env, r, s, now) {
  const { results: rows } = await env.DB.prepare(`SELECT c.*, ls.event_id FROM custom_events c
    LEFT JOIN live_sessions ls ON ls.series = 'cu' || c.id AND ls.starts = c.starts
    WHERE c.group_id = ? ORDER BY c.starts, c.id`).bind(r.group_id).all();
  let no = 0;
  const sessions = rows.map((x) => {
    const sx = customSeries(x);
    return { id: x.id, no: x.cancelled ? null : ++no, starts: x.starts, page: `/c/${x.id}`, eventId: x.event_id > 0 ? x.event_id : null,
      phase: x.cancelled ? 'cancelled' : sx ? phaseOf(x.starts, now, sx) : 'over', cancelled: !!x.cancelled };
  });
  const ids = sessions.filter((x) => x.eventId && !x.cancelled).map((x) => x.eventId);
  const table = ids.length ? await eventsRows(env, ids, now) : new Map();
  const standings = combine(sessions.filter((x) => !x.cancelled).map((x) => ({ ...x, rows: x.eventId ? table.get(x.eventId) || [] : [] })),
    s.spec.stages.length, r.count_mode || GROUP.modeDefault, r.dnf_ms || GROUP.dnfDefault * MIN);
  return { sessions, standings };
}

/** An event in several sessions, once its last session has closed (its grace for late stages over): its results added
 *  up across the sessions sent to its maker's website, after each session's own (#168, lockekazumaru, 19 Dec 2026:
 *  "After the last session, send one more webhook with the final aggregated results"). The cron, a few a run; tried for
 *  a day as the others (src/sitehooks.js), then given up. custom_events.hooked_group on the group's first row: sent.
 *  -> [{group, status, done}] */
export async function customGroupHookTick(env, now, fetchFn = fetch) {
  const { results: due } = await env.DB.prepare(`SELECT g.group_id, MAX(g.starts + g.open_ms) AS ends FROM custom_events g
    JOIN custom_events h ON h.id = g.group_id WHERE g.group_id IS NOT NULL AND g.cancelled = 0 AND h.hooked_group IS NULL
    GROUP BY g.group_id HAVING ends + ?2 <= ?1 AND ends + ?2 + ?3 > ?1 ORDER BY ends LIMIT ?4`)
    .bind(now, LIMITS.graceMs, SITE_HOOK.tryForMs, SITE_HOOK.perRun).all();
  const out = [];
  for (const g of due) {
    const [{ results: [head] }, { results: [hook] }] = await env.DB.batch([
      env.DB.prepare('SELECT * FROM custom_events WHERE id = ?').bind(g.group_id),
      env.DB.prepare(`SELECT l.site_hook, l.site_hook_key, l.id FROM custom_events c JOIN leagues l ON l.id = 'cust' || c.id
        WHERE c.group_id = ? AND c.cancelled = 0 AND l.site_hook IS NOT NULL ORDER BY c.starts DESC LIMIT 1`).bind(g.group_id)]);
    const s = head && customSeries(head);
    let status = null, done = !s || !hook;               // (no website: nothing to send)
    if (!done) {
      const { sessions, standings } = await groupOut(env, head, s, now);
      const site = env.SITE_URL || 'https://acrdaily.com';
      const delivery = `group-${g.group_id}`;
      const group = { id: g.group_id, name: s.name, url: `${site}/c/${g.group_id}`, public: !!s.public,
        count: head.count_mode || GROUP.modeDefault, dnfMs: head.dnf_ms || GROUP.dnfDefault * MIN, stages: s.spec.stages.length,
        sessions: sessions.map((x) => ({ no: x.no, id: x.id, starts: new Date(x.starts).toISOString(), url: `${site}${x.page}`,
          eventId: x.eventId, cancelled: x.cancelled })),
        standings: standings.map((d) => ({ place: d.place, steamId: d.steamId, name: d.name, country: d.country, car: d.car,
          scoreMs: d.scoreMs, average: d.average, finishedStarts: d.finishedStarts,
          starts: d.starts.map((x) => ({ session: x.no, eventId: x.eventId, totalMs: x.totalMs, finished: x.finished })) })) };
      const r = await deliver(hook.site_hook, hook.site_hook_key, 'custom.group.results', delivery,
        { type: 'custom.group.results', delivery, sent: new Date(now).toISOString(), group }, fetchFn);
      status = r.status;
      if (r.status === 410) await env.DB.prepare(`UPDATE leagues SET site_hook = NULL, site_hook_key = NULL
        WHERE id IN (SELECT 'cust' || id FROM custom_events WHERE group_id = ?)`).bind(g.group_id).run();
      done = r.ok || r.status === 410 || now > g.ends + LIMITS.graceMs + SITE_HOOK.tryForMs;
    }
    out.push({ group: g.group_id, status, done });
    if (done) await env.DB.prepare('UPDATE custom_events SET hooked_group = ? WHERE id = ?').bind(now, g.group_id).run();
  }
  return out;
}

/** The builder's event from a spec (to edit it). */
const specForm = (sp) => ({ rally: (sp.rally || '').split(' · ')[0],
  ...(sp.car ? { car: sp.car } : sp.car_classes && sp.car_classes.length > 1 ? { carClasses: sp.car_classes } : { carClass: sp.car_class }),
  rules: sp.rules, stages: sp.stages, hide: sp.hide });

// ------------------------------------------------------------------ the API

const json = (data, status = 200) => new Response(JSON.stringify(data), {
  status, headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store' } });
const err = (msg, status = 400) => json({ error: msg }, status);
async function readBody(req) {
  try { const b = await req.json(); return b && typeof b === 'object' ? b : {}; } catch { return {}; }
}

/** GET /c/:id/logo: the picture, kept by browsers for good when asked for with its current version. */
export async function logoResponse(env, id, version) {
  const r = await env.DB.prepare('SELECT type, data, updated FROM custom_logos WHERE id = ?').bind(id).first();
  if (!r) return new Response('no logo', { status: 404, headers: { 'Cache-Control': 'no-store' } });
  const d = r.data;
  const bytes = d instanceof ArrayBuffer ? new Uint8Array(d)
    : ArrayBuffer.isView(d) ? new Uint8Array(d.buffer, d.byteOffset, d.byteLength) : Uint8Array.from(d);
  return new Response(bytes, { headers: {
    'Content-Type': r.type, 'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': "default-src 'none'",
    'Cache-Control': String(r.updated) === version ? 'public, max-age=31536000, immutable' : 'public, max-age=60' } });
}

/** A championship's live round (the user, 6 Dec 2026: "championships allowing multiplayer events which also count"):
 *  b = {id: the championship's, season: a season's id of it, or null: a one-off of the championship}. Its owner and
 *  admins only (they make its events), a championship only (not a rally, a cup...). -> {leagueId, seasonId, public} or
 *  {error, status}. */
export async function champFor(env, sid, b) {
  const id = String((b && b.id) || '');
  const [l, m] = await env.DB.batch([
    env.DB.prepare('SELECT id, kind, owner, public FROM leagues WHERE id = ?').bind(id),
    env.DB.prepare('SELECT role FROM league_members WHERE league_id = ? AND steam_id = ?').bind(id, sid)]);
  const lg = l.results[0];
  if (!lg || lg.kind !== 'league') return { error: 'no such championship', status: 404 };
  if (lg.owner !== sid && (m.results[0] || {}).role !== 'admin') return { error: 'only the championship\'s owner and admins make its rounds', status: 403 };
  let seasonId = null;
  if (b.season != null && b.season !== '') {
    const se = await env.DB.prepare('SELECT id FROM league_seasons WHERE id = ? AND league_id = ?').bind(Math.round(+b.season), id).first();
    if (!se) return { error: 'that season is not this championship\'s' };
    seasonId = se.id;
  }
  return { leagueId: id, seasonId, public: lg.public ? 1 : 0 };
}

/** /api/custom...: a Response, or null when the path isn't one. me: the signed-in player row or null. */
export async function customApi(req, env, path, url, me, sameOrigin, now = Date.now(), fetchFn = fetch) {
  if (path !== '/api/custom' && !path.startsWith('/api/custom/')) return null;
  const post = req.method === 'POST';
  const sid = me ? me.steam_id : null;
  if (post && !sameOrigin) return err('not from this site', 403);
  if (path === '/api/custom' && !post) return json(await listAll(env, sid, now));
  if (path === '/api/custom/code' && !post) {
    const code = normCode(url.searchParams.get('code'));
    // (an event in several sessions has one code: its next session not over, else its first)
    const r = code && await env.DB.prepare(`SELECT id, starts FROM custom_events WHERE code = ? AND cancelled = 0
      ORDER BY CASE WHEN starts + open_ms > ? THEN 0 ELSE 1 END, starts LIMIT 1`).bind(code, now).first();
    return r ? json({ id: r.id, starts: r.starts, code }) : err('no event with that code', 404);
  }
  const m = path.match(/^\/api\/custom(?:\/(\d{1,9}))?(?:\/([a-z]+))?$/);
  if (!m) return err('not found', 404);
  const id = m[1] ? +m[1] : null, action = m[2] || '';
  if (id && !action && !post) {
    const o = await oneOut(env, id, sid, now, url.searchParams.get('code'));
    return o ? json(o) : err('no such event', 404);
  }
  if (!post) return err('not found', 404);
  if (!me) return err('sign in first', 401);
  if (me.banned) return err('banned', 403);
  if (!id) {                                           // a new one
    const b = await readBody(req);
    const c = checkCustom(b, now);
    if (c.error) return err(c.error);
    // (an event in several sessions counts once: its sessions share group_id)
    const n = await env.DB.prepare(`SELECT COUNT(DISTINCT COALESCE(group_id, id)) AS n FROM custom_events WHERE owner = ? AND cancelled = 0
      AND starts + open_ms > ?`).bind(sid, now).first();
    if (n.n >= CUSTOM.perOwner) return err(`you have ${CUSTOM.perOwner} events to come or under way already`, 409);
    const v = c.value;
    const g = checkGroup(b, v.starts);                 // (more sessions, their results added up: src/customgroups.js)
    if (g.error) return err(g.error);
    const ch = b.championship ? await champFor(env, sid, b.championship) : null;
    if (ch && ch.error) return err(ch.error, ch.status || 400);
    if (ch && g.value.more.length) return err('a championship\'s live round is one session: add a round for each', 400);
    if (ch) v.public = ch.public;                      // (seen and entered as its championship is: champBars)
    const sp = await checkSpec(env, b.event, v, now);
    if (sp.error) return err(sp.error);
    const gap = spacedError(v.starts, g.value.more, v.openMs, now, CUSTOM.aheadDays);
    if (gap) return err(gap);
    const several = g.value.more.length > 0, code = newCode();
    const insert = (starts, group) => env.DB.prepare(`INSERT INTO custom_events (owner, name, about, spec, starts, signup_from, open_ms,
        first_ms, turn_ms, gap_ms, break_ms, max_drivers, public, code, crew, created, updated, league_id, season_id, group_id,
        count_mode, dnf_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`)
      .bind(sid, v.name, v.about, JSON.stringify(sp.value), starts, Math.min(v.signupFrom, starts), v.openMs, v.firstMs, v.turnMs,
        v.gapMs, v.breakMs, v.maxDrivers, v.public, code, v.crew, now, now, ch ? ch.leagueId : null, ch ? ch.seasonId : null,
        group, several ? g.value.mode : null, several ? g.value.dnfMs : null);
    const r = await insert(v.starts, null).run();
    const id = r.meta.last_row_id;
    if (several) {                                     // (the others: the same event at their own starts, one code for all)
      await env.DB.batch([env.DB.prepare('UPDATE custom_events SET group_id = ? WHERE id = ?').bind(id, id),
        ...g.value.more.map((t) => insert(t, id))]);
    }
    return json({ id, starts: v.starts, sessions: 1 + g.value.more.length });
  }
  const row = await env.DB.prepare('SELECT * FROM custom_events WHERE id = ?').bind(id).first();
  const s = customSeries(row);
  if (!s) return err('no such event', 404);
  if (s.owner !== sid) return err('only its maker can change it', 403);
  if (action === 'logo') {
    const type = (req.headers.get('Content-Type') || '').split(';')[0].trim().toLowerCase();
    if (type === 'application/json') {
      const b = await readBody(req);
      if (!b.remove) return err('send a picture, or {"remove": true}');
      await env.DB.batch([env.DB.prepare('DELETE FROM custom_logos WHERE id = ?').bind(id),
        env.DB.prepare('UPDATE custom_events SET logo = NULL, updated = ? WHERE id = ?').bind(now, id)]);
      return json({ logo: null });
    }
    if (+(req.headers.get('Content-Length') || 0) > CUSTOM.logo.maxBytes) return err(`${CUSTOM.logo.maxBytes / 1000} KB at most`, 413);
    const bytes = new Uint8Array(await req.arrayBuffer());
    const c = checkLogo(bytes);
    if (c.error) return err(c.error, c.status);
    await env.DB.batch([
      env.DB.prepare('INSERT OR REPLACE INTO custom_logos (id, type, data, updated) VALUES (?, ?, ?, ?)')
        .bind(id, c.value.type, bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), now),
      env.DB.prepare('UPDATE custom_events SET logo = ?, updated = ? WHERE id = ?').bind(now, now, id)]);
    return json({ logo: customLogoUrl({ id, logo: now }) });
  }
  // its results sent to its maker's own website once it closes (#153, lockekazumaru, 18 Dec 2026: "Webhook support for
  // Custom Events"): kept on its holder as a rally's (src/sitehooks.js; siteHookTick sends them), any time, before or
  // after its start. A championship's round goes to the championship's website, set on the championship.
  if (action === 'sitehook') {
    if (s.champ) return err('a championship\'s round: its results go to the championship\'s website (its settings)', 409);
    const b = await readBody(req);
    await holderStmt(env, s, now).run();               // (the holder is made at the start: the setting may come before)
    const l = await env.DB.prepare('SELECT * FROM leagues WHERE id = ?').bind(s.holder).first();
    const [status, body] = await siteHookSetting(env, l, b, now, env.SITE_URL || url.origin, fetchFn);
    // an event in several sessions: one address and key for all of them (#168, lockekazumaru, 19 Dec 2026: "one webhook
    // setup for the whole multi-session event"), whichever session's page it was set on
    if (row.group_id && status === 200 && !b.test) {
      const after = await env.DB.prepare('SELECT site_hook, site_hook_key FROM leagues WHERE id = ?').bind(s.holder).first();
      const { results: rest } = await env.DB.prepare('SELECT * FROM custom_events WHERE group_id = ? AND id != ? AND cancelled = 0').bind(row.group_id, id).all();
      const others = rest.map(customSeries).filter(Boolean);
      if (others.length) {
        await env.DB.batch(others.map((x) => holderStmt(env, x, now)));
        await env.DB.batch(others.flatMap((x) => [
          env.DB.prepare('UPDATE leagues SET site_hook = ?, site_hook_key = ? WHERE id = ?').bind(after.site_hook, after.site_hook_key, x.holder),
          // (sessions already over aren't sent: from now on, as siteHookSetting does)
          env.DB.prepare('UPDATE league_events SET hooked_results = ?1 WHERE league_id = ?2 AND hooked_results IS NULL AND closes + ?3 <= ?1')
            .bind(now, x.holder, LIMITS.graceMs)]));
      }
      body.sessions = 1 + others.length;
    }
    return json(body, status);
  }
  if (now >= s.starts) return err('it has started: nothing can change now', 409);
  if (action === 'cancel') {
    await env.DB.prepare('UPDATE custom_events SET cancelled = 1, updated = ? WHERE id = ?').bind(now, id).run();
    return json({ cancelled: true });
  }
  if (action === 'edit') {
    if (s.cancelled) return err('it was called off', 409);
    const b = await readBody(req);
    // (its start may stay where it is, however soon)
    const c = checkCustom({ ...b, starts: +b.starts === s.starts ? now + CUSTOM.leadMin * MIN : b.starts }, now);
    if (c.error) return err(c.error);
    const v = { ...c.value, starts: +b.starts === s.starts ? s.starts : c.value.starts };
    let seasonId = s.champ ? s.champ.seasonId : null;
    if (s.champ) {                                     // (a championship's round: in it for good; its season may change)
      const ch = await champFor(env, sid, { id: s.champ.leagueId, season: b.championship ? b.championship.season : seasonId });
      if (ch.error) return err(ch.error, ch.status || 400);
      v.public = ch.public;
      seasonId = ch.seasonId;
    }
    const sp = await checkSpec(env, b.event, v, now);
    if (sp.error) return err(sp.error);
    // (one of an event's sessions, src/customgroups.js: what changes goes to every session still to come; once one has
    // run, its stages and how the starts count stay as they are: everyone's starts are counted alike)
    let others = [], mode = row.count_mode, dnfMs = row.dnf_ms;
    if (row.group_id) {
      const { results: rest } = await env.DB.prepare('SELECT * FROM custom_events WHERE group_id = ? AND id != ? AND cancelled = 0 ORDER BY starts')
        .bind(row.group_id, id).all();
      const g = checkGroup({ count: b.count ?? row.count_mode, dnfMin: b.dnfMin ?? (row.dnf_ms || GROUP.dnfDefault * MIN) / MIN }, v.starts).value;
      ({ mode, dnfMs } = g);
      if (rest.some((x) => x.starts <= now) && (JSON.stringify(sp.value) !== row.spec || mode !== row.count_mode || dnfMs !== row.dnf_ms)) {
        return err('a session has run: the stages and how the starts count stay as they are', 409);
      }
      const all = [...rest.map((x) => x.starts), v.starts].sort((a, c2) => a - c2);
      const gap = spacedError(all[0], all.slice(1), v.openMs, now, CUSTOM.aheadDays);
      if (gap) return err(gap);
      others = rest.filter((x) => x.starts > now);
    }
    for (const x of [{ key: s.key, starts: s.starts }, ...others.map((o) => ({ key: `cu${o.id}`, starts: o.starts }))]) {
      const ups = await env.DB.prepare(`SELECT COUNT(*) AS n FROM live_signups u WHERE series = ? AND starts = ? AND ${DRIVER_ROW}`)
        .bind(x.key, x.starts).first();
      if (!ups.n) continue;                            // (drivers in: their cars and their crews stay what they signed up for)
      const carNow = sp.value.car || null;
      const clsNow = (sp.value.car ? [(anyCar(sp.value.car) || {}).cls] : sp.value.car_classes || [sp.value.car_class]).join('|');
      if (carNow !== s.car || clsNow !== classesOf(s).join('|')) return err('drivers have registered: the car stays as it is', 409);
      if (v.crew !== (s.crew ? 1 : 0)) return err('drivers have registered: solo or crews stays as it is', 409);
      if (v.maxDrivers < ups.n) return err(`${ups.n} have registered already`, 409);
    }
    await env.DB.batch([
      env.DB.prepare(`UPDATE custom_events SET name = ?, about = ?, spec = ?, starts = ?, signup_from = ?, open_ms = ?, first_ms = ?,
          turn_ms = ?, gap_ms = ?, break_ms = ?, max_drivers = ?, public = ?, crew = ?, updated = ?, season_id = ?, count_mode = ?,
          dnf_ms = ? WHERE id = ?`)
        .bind(v.name, v.about, JSON.stringify(sp.value), v.starts, v.signupFrom, v.openMs, v.firstMs, v.turnMs, v.gapMs, v.breakMs,
          v.maxDrivers, v.public, v.crew, now, seasonId, mode, dnfMs, id),
      ...others.flatMap((o) => [
        env.DB.prepare(`UPDATE custom_events SET name = ?, about = ?, spec = ?, open_ms = ?, first_ms = ?, turn_ms = ?, gap_ms = ?,
            break_ms = ?, max_drivers = ?, public = ?, crew = ?, count_mode = ?, dnf_ms = ?, updated = ? WHERE id = ?`)
          .bind(v.name, v.about, JSON.stringify(sp.value), v.openMs, v.firstMs, v.turnMs, v.gapMs, v.breakMs, v.maxDrivers, v.public,
            v.crew, mode, dnfMs, now, o.id),
        env.DB.prepare('UPDATE leagues SET name = ? WHERE id = ?').bind(v.name, `cust${o.id}`)]),
      // (a new start: its sign-ups and chat go with it)
      env.DB.prepare('UPDATE live_signups SET starts = ? WHERE series = ? AND starts = ?').bind(v.starts, s.key, s.starts),
      env.DB.prepare('UPDATE live_chat SET starts = ? WHERE series = ? AND starts = ?').bind(v.starts, s.key, s.starts),
      // (its holder named as it: a championship's round is in the championship, never renamed)
      ...(s.champ ? [] : [env.DB.prepare('UPDATE leagues SET name = ? WHERE id = ?').bind(v.name, s.holder)])]);
    return json({ id, starts: v.starts });
  }
  return err('not found', 404);
}

// (a crew event's co-driver's notes, in the app's language: as COPILOT's, src/copilot.js)
registerData(/^\/api\/liverallies\/cu\d+\//, (j) => localNotes(j, lang()));

// ------------------------------------------------------------------ the pages

const CSS = `<style>
.cu h2{margin:30px 0 10px}
.cul{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
@media (max-width:1000px){.cul{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:620px){.cul{grid-template-columns:1fr}}
.cuc{background:var(--panel);border:1px solid var(--line);border-top:3px solid #64D2FF;display:flex;gap:14px;padding:14px;
  text-decoration:none;color:inherit}
.cuc:hover{border-color:#64D2FF}.cuc.run{border-top-color:#30D158}.cuc.off{opacity:.55}
.cuc img.lg,.cuh img.lg{width:72px;height:72px;object-fit:contain;flex:none;background:#0b0b0d}
.cuc .ph{width:72px;height:72px;flex:none;background:#0b0b0d;display:flex;align-items:center;justify-content:center;
  font:700 26px/1 "Barlow Condensed",sans-serif;color:#64D2FF}
.cuc .b{display:flex;flex-direction:column;gap:3px;min-width:0}
.cuc .nm{font:700 20px/1.1 "Barlow Condensed",sans-serif;letter-spacing:.03em;text-transform:uppercase}
.cuc .ln{color:var(--fg2);font-size:14px}
.chip{display:inline-block;font:700 11px/1 Barlow,sans-serif;letter-spacing:.1em;text-transform:uppercase;padding:4px 7px;
  border:1px solid var(--line);color:var(--fg2);margin-right:6px}
.chip.open{border-color:#64D2FF;color:#64D2FF}.chip.run{border-color:#30D158;color:#30D158}.chip.crew{border-color:#FFD60A;color:#FFD60A}
.cuh{display:flex;gap:18px;align-items:center}.cuh img.lg{width:120px;height:120px}
.cut{width:100%;border-collapse:collapse}.cut td,.cut th{border-top:1px solid var(--line);padding:7px 10px 7px 0;text-align:left}
.cut th{color:var(--fg2);font-weight:600;font-size:13px}
.cuf{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
@media (max-width:820px){.cuf{grid-template-columns:1fr}}
.cuf small{display:block;color:var(--fg2);margin-top:4px;font-size:12px}
.pairs button{margin-left:8px}
</style>`;

const LIST_JS = () => `
function opt(sel,v,t,cur){var o=el('option',null,t);o.value=v;if(v===cur)o.selected=true;sel.appendChild(o)}
function PL(e){return (e.places&&e.places.length?e.places:[(e.rally||'').split(' · ')[0]]).map(TD).join(' · ')}
function CR(e){return e.car||(e.carClasses?e.carClasses.join(' · '):e.carClass)||''}
function hm(t){return new Date(t).toLocaleString([], {weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})}
function phaseChip(e){var p=e.phase;return el('span','chip'+(p==='signup'?' open':p==='running'?' run':''),
  p==='signup'?${tq('registration open')}:p==='running'?${tq('under way')}:p==='upcoming'?${tq('registration soon')}:p==='cancelled'?${tq('called off')}:${tq('over')})}
function logoOf(e,cls){if(e.logo){var i=el('img',cls||'lg');i.src=e.logo;i.alt='';return i}var d=el('div','ph','C');return d}
function card(e){var a=el('a','cuc'+(e.phase==='running'?' run':'')+(e.phase==='cancelled'?' off':''));a.href=e.page;
  var b=el('div','b');add(b,add(el('div'),phaseChip(e),e.group&&e.group.of>1?el('span','chip',F(${tq('session {0} of {1}')},e.group.no,e.group.of)):null,
    e.championship?el('span','chip',e.championship.name||${tq('Championship')}):null,e.crew?el('span','chip crew',${tq('crews')}):null,e.public?null:el('span','chip',${tq('private')})),
    el('div','nm',e.name),el('div','ln',hm(e.starts)+' · '+PL(e)),
    el('div','ln',CR(e)+' · '+F(${tq('{0} stages')},e.stages)),
    el('div','ln',F(e.crew?${tq('{0} / {1} crews')}:${tq('{0} / {1} drivers')},e.signups,e.maxDrivers)+(e.owner&&e.owner.name?' · '+F(${tq('by {0}')},e.owner.name):'')));
  add(a,logoOf(e),b);return a}
`;

/** /custom: every custom event to come (public, and mine), the last week's results, a code to type in, CREATE. */
export function customListPage(env) {
  return shell(t('Custom events') + ' · ACR Daily', `${CSS}
  <div class="top cu"><div class="kick">${t('Multiplayer')}</div><h1>${t('Custom events')}</h1>
  <p class="note">${t('Rallies anyone sets up, run like ranked: drivers register, the start list comes out at the start, one car at a time, a set interval between drivers. Solo or crews of a driver and a co-driver.')}</p>
  <div class="row" style="margin-top:16px;gap:10px;display:flex;flex-wrap:wrap;align-items:center">
  <a class="btn" href="/custom/new">${t('Create an event')}</a>
  <input type="text" id="code" maxlength="9" placeholder="${ts('A private event\'s code')}" style="max-width:200px">
  <button class="btn ghost" id="go">${t('Open')}</button><span class="msg" id="cm"></span></div></div>
  <div class="cu"><h2>${t('To come and under way')}</h2><div class="cul" id="up"><div class="empty">${t('Loading…')}</div></div>
  <h2>${t('Results')}</h2><div id="past"></div></div>`, `${LIST_JS()}
  navOn('ranked');
  $('go').onclick=function(){api('/api/custom/code?code='+encodeURIComponent($('code').value)).then(function(j){location.href='/c/'+j.id+'?code='+j.code},function(e){msg('cm',e.message)})};
  function draw(j){var up=$('up');up.innerHTML='';if(!j.upcoming.length)up.appendChild(el('div','empty',${tq('No custom events yet. Create one!')}));
    j.upcoming.forEach(function(e){up.appendChild(card(e))});
    var p=$('past');p.innerHTML='';if(!j.recent.length){p.appendChild(el('div','empty',${tq('No results in the last 7 days.')}));return}
    var tb=el('table','cut');add(tb,add(el('tr'),el('th',null,${tq('When')}),el('th',null,${tq('Event')}),el('th',null,${tq('Drivers')}),el('th',null,${tq('Winner')}),el('th',null,'')));
    j.recent.forEach(function(e){var a=el('a',null,${tq('Results ›')});a.href=e.eventId?'/e/'+e.eventId:e.page;var n=el('a',null,e.name);n.href=e.page;
      add(tb,add(el('tr'),el('td',null,hm(e.starts)),add(el('td'),n),el('td',null,String(e.drivers||0)),el('td',null,e.winner?e.winner.name+' · '+ms(e.winner.totalMs):'–'),add(el('td'),a)))});
    p.appendChild(tb)}
  account().then(function(){return api('/api/custom')}).then(draw).catch(function(e){$('up').innerHTML='';add($('up'),el('div','empty',e.message))});
  `, env);
}

/** /custom/new, /c/:id/edit: the event builder (its stages, car, rules) and the session's settings, then its logo. */
export function customEditPage(env, id = null) {
  return shell((id ? t('Edit custom event') : t('New custom event')) + ' · ACR Daily', `${CSS}
  <div class="top"><div class="kick">${t('Custom event')}</div><h1 id="h">${id ? t('Edit custom event') : t('New custom event')}</h1>
  <p class="note">${t('Your stages, car and rules, then how the session runs. Drivers register in the app or here; at the start the start list comes out and car 1 goes, one car at a time.')}</p>
  <p class="note">${t('Stages from several countries: pick another Location and add its stages; the ones already in stay. Several classes: each class has its own results.')}</p></div>
  <div id="imp"></div>
  <div class="builder" id="b"><div class="empty">${t('Loading…')}</div></div>`, `${BUILDER_JS()}${IMPORT_JS()}
  navOn('ranked');
  var ID=${JSON.stringify(id)},CAT=null,EV=null,B=null,LOGO=null,LG=null,LGID=new URLSearchParams(location.search).get('league');
  function pad2(n){return String(n).padStart(2,'0')}
  function loc(t){var d=new Date(t);return d.getFullYear()+'-'+pad2(d.getMonth()+1)+'-'+pad2(d.getDate())+'T'+pad2(d.getHours())+':'+pad2(d.getMinutes())}
  var start=Math.ceil((Date.now()+3600000)/900000)*900000;
  var C={starts:start,signupFrom:Date.now(),maxDrivers:20,gapS:30,turnS:20,breakMin:3,firstMin:3,openMin:0,public:true,crew:false,about:'',
    sessions:[],count:'best2',dnfMin:30};
  var S={name:'',rally:'Wales',carMode:'car',car:'',carClass:'',carClasses:[],rules:null,days:[[]],hide:{weather:false,times:false,stages:true}};
  function field(box,label,input,note){var l=el('label');add(l,el('span',null,label),input);if(note)add(l,el('small',null,note));box.appendChild(l);return input}
  function choose(values,names,cur,set,unit){var s=el('select');
    if(unit!=null&&values.map(String).indexOf(String(cur))<0){values=values.concat([cur]);names=names.concat([typeof unit==='function'?unit(cur):cur+unit])}   // (a value from a sheet)
    values.forEach(function(v,i){opt(s,String(v),names[i],String(cur))});s.onchange=function(){set(this.value)};return s}
  // (a championship's live round, from its page's "Add a live round": the season it counts in)
  function champ(b){if(!LG)return;add(b,el('h3',null,${tq('Championship')}));var g=el('div','cuf');b.appendChild(g);
    var n=el('a',null,LG.name);n.href='/l/'+LG.id;field(g,${tq('A live round of')},n,${tq('Its results count in the championship\'s standings; its members can register.')});
    var ss=LG.seasons||[];field(g,${tq('Season')},choose([''].concat(ss.map(function(x){return String(x.id)})),[${tq('None: a one-off event of the championship')}].concat(ss.map(function(x){return x.name})),
      C.championship.season==null?'':String(C.championship.season),function(v){C.championship.season=v?+v:null}))}
  // beside the name: the championship, and when it starts
  function starts(b){champ(b);var g=el('div','cuf');g.style.marginTop='14px';b.appendChild(g);
    var st=el('input');st.type='datetime-local';st.id='cu-st';st.value=loc(C.starts);st.onchange=function(){C.starts=new Date(this.value).getTime()};
    field(g,${tq('Starts (your time)')},st,${tq('Registration closes; the start list and the stages come out.')});
    var su=el('input');su.type='datetime-local';su.id='cu-su';su.value=loc(C.signupFrom);su.onchange=function(){C.signupFrom=new Date(this.value).getTime()};
    field(g,${tq('Registration opens (your time)')},su)}
  function startsCheck(){if(!(C.starts>0))return [${tq('Set when it starts.')},$('cu-st')];if(!(C.signupFrom>0))return [${tq('Set when registration opens.')},$('cu-su')]}
  // how the session runs
  function session(b){var g=el('div','cuf');g.style.marginTop='14px';b.appendChild(g);
    field(g,${tq('Interval between drivers')},choose([0,15,30,45,60,90,120,180,300],['0 s','15 s','30 s','45 s','1 min','1 min 30','2 min','3 min','5 min'],C.gapS,function(v){C.gapS=+v},' s'),
      ${tq('The next car can start this long after the one before, at the soonest.')});
    field(g,${tq('Time to start on a turn')},choose([10,15,20,30,45,60,90,120],['10 s','15 s','20 s','30 s','45 s','60 s','90 s','2 min'],C.turnS,function(v){C.turnS=+v},' s'),
      ${tq('Missed: to the end of the queue (out after three).')});
    field(g,${tq('Break between stages')},choose([0,1,2,3,5,10,15,20,30],['0','1 min','2 min','3 min','5 min','10 min','15 min','20 min','30 min'],C.breakMin,function(v){C.breakMin=+v},' min'));
    field(g,${tq('Car 1 starts')},choose([1,2,3,5,10,15,30],['1 min','2 min','3 min','5 min','10 min','15 min','30 min'],C.firstMin,function(v){C.firstMin=+v},' min'),${tq('after the start')});
    field(g,${tq('Runs for')},choose([0,60,75,90,120,150,180,240,300,360,480,720],[${tq('Worked out from the stages')},'1:00','1:15','1:30','2:00','2:30','3:00','4:00','5:00','6:00','8:00','12:00'],C.openMin,function(v){C.openMin=+v},function(m){return Math.floor(m/60)+':'+pad2(m%60)}),
      ${tq('Then whoever has not finished: DNF.')});
    sessions(b)}
  // who drives it, a few words about it, its logo
  function who(b){var g=el('div','cuf');g.style.marginTop='14px';b.appendChild(g);
    var md=el('input');md.type='number';md.min=2;md.max=60;md.value=C.maxDrivers;md.onchange=function(){C.maxDrivers=+this.value};
    field(g,${tq('Most drivers (crews)')},md,${tq('2 to 60')});
    if(!LG)field(g,${tq('Who can register')},choose(['1','0'],[${tq('Public: in everyone\'s app')},${tq('Private: its code or invite link')}],C.public?'1':'0',function(v){C.public=v==='1'}));
    field(g,${tq('Drivers')},choose(['0','1'],[${tq('Solo')},${tq('Crews: a driver and a co-driver sign up as a pair')}],C.crew?'1':'0',function(v){C.crew=v==='1'}),
      ${tq('Crews: a driver and a co-driver sign up as a pair; a driver without one drives alone. The co-driver reads the notes from inside the car, in the app, or from a phone.')});
    var ab=el('textarea');ab.maxLength=600;ab.value=C.about;ab.oninput=function(){C.about=this.value};
    var al=el('label');add(al,el('span',null,${tq('About (optional)')}),ab);al.style.marginTop='12px';b.appendChild(al);
    add(b,el('h3',null,${tq('Logo (optional)')}));var lf=el('input');lf.type='file';lf.accept='image/png,image/jpeg,image/webp';
    lf.onchange=function(){LOGO=lf.files[0]||null};add(b,lf,el('p','note',(LOGO?LOGO.name+' · ':'')+${tq('A PNG, JPEG or WebP, about square, 64 to 1024 pixels, 200 KB at most.')}));
    if(ID&&EV&&EV.logo){var rm=el('button','btn ghost small',${tq('Remove the logo')});rm.onclick=function(){api('/api/custom/'+ID+'/logo',{remove:true}).then(function(){rm.textContent=${tq('Removed')}})};b.appendChild(rm)}}
  function whoCheck(){if(!(C.maxDrivers>=2&&C.maxDrivers<=60))return ${tq('Most drivers (crews)')}+': '+${tq('2 to 60')}}
  // (the same event in more sessions, its results added up across them: src/customgroups.js, #153)
  function sessions(b){if(LG)return;var grouped=EV&&EV.group;if(ID&&!grouped)return;
    add(b,el('h3',null,${tq('Sessions')}));var box=el('div');b.appendChild(box);
    function draw(){box.innerHTML='';
      if(grouped)add(box,el('p','note',F(${tq('One of {0} sessions: what you change goes to every session still to come.')},EV.group.of)));
      else{add(box,el('p','note',${tq('Run it more than once: drivers register for each session, and the results add up across them.')}));
        C.sessions.forEach(function(t,i){var r=el('div','row');r.style.cssText='display:flex;gap:10px;align-items:center;margin:6px 0';
          var x=el('input');x.type='datetime-local';x.value=loc(t);x.onchange=function(){C.sessions[i]=new Date(this.value).getTime()};
          var rm=el('button','btn ghost small',${tq('Remove')});rm.onclick=function(){C.sessions.splice(i,1);draw()};
          add(r,el('span',null,F(${tq('Session {0}')},i+2)),x,rm);box.appendChild(r)});
        if(C.sessions.length<${GROUP.maxSessions - 1}){var ad=el('button','btn ghost small',${tq('Add a session')});
          ad.onclick=function(){var last=C.sessions.length?C.sessions[C.sessions.length-1]:C.starts;C.sessions.push(last+24*3600000);draw()};box.appendChild(ad)}}
      if(grouped||C.sessions.length){var g=el('div','cuf');g.style.marginTop='10px';box.appendChild(g);
        field(g,${tq('Each driver\'s result')},choose(['best2','best','average'],[${tq('Best of 1 or 2 starts, the average of 3 or more (as the World Rally Series)')},
          ${tq('Their best start')},${tq('The average of all their starts')}],C.count,function(v){C.count=v}));
        field(g,${tq('A stage not finished counts as')},choose([10,15,20,30,45,60],['10:00','15:00','20:00','30:00','45:00','60:00'],C.dnfMin,function(v){C.dnfMin=+v},' min'),
          ${tq('Retired, not driven or disqualified: so a start that ends early still counts.')})}}
    draw()}
  function save(){var bt=this;bt.disabled=true;var body=Object.assign({},C,{name:S.name,event:B.body()});
    api(ID?'/api/custom/'+ID+'/edit':'/api/custom',body).then(function(j){var id=ID||j.id;
      if(!LOGO){location.href='/c/'+id;return}
      return fetch('/api/custom/'+id+'/logo',{method:'POST',credentials:'same-origin',headers:{'Content-Type':LOGO.type||'application/octet-stream'},body:LOGO})
        .then(function(r){return r.json().then(function(x){if(!r.ok)throw new Error(x.error||('error '+r.status));location.href='/c/'+id})})})
      .catch(function(e){bt.disabled=false;msg('fm',e.message)})}
  function fail(t){var b=$('b');b.innerHTML='';add(b,el('div','empty',t));if(!ME)b.appendChild(steamBtn())}
  function go(){Promise.all([api('/api/catalog'),ID?api('/api/custom/'+ID):null]).then(function(r){CAT=r[0];EV=r[1];
      if(EV&&EV.championship)LGID=EV.championship.id;
      return LGID?api('/api/leagues/'+LGID).then(function(l){if(!l.me||!l.me.staff)throw new Error(${tq('Only the championship\'s owner and admins add its rounds.')});LG=l;
        C.championship={id:l.id,season:EV&&EV.championship?EV.championship.seasonId:(l.seasons&&l.seasons.length?l.seasons[l.seasons.length-1].id:null)}}):null}).then(function(){
      if(EV){if(!EV.mine){fail(${tq('Only its maker can change it.')});return}
        Object.assign(C,{starts:EV.starts,signupFrom:EV.signupOpens,maxDrivers:EV.maxDrivers,gapS:EV.gapS,turnS:EV.turnS,breakMin:EV.breakMin,
          firstMin:EV.firstMin,openMin:EV.openMin,public:EV.public,crew:EV.crew,about:EV.about||'',
          count:EV.form.count||'best2',dnfMin:EV.form.dnfMin||30});
        builderFrom(S,EV.form.event);S.name=EV.name;var hs=EV.form.event.hide;S.hide=hs?{weather:!!hs.weather,times:!!hs.times,stages:!!hs.stages}:{weather:false,times:false,stages:false}}
      B=eventBuilder($('b'),{cat:CAT,state:S,seasons:null,window:false,multi:true,name:{label:${tq('Event name')},placeholder:${tq('e.g. Friday Night Rally')}},
        basics:starts,basicsCheck:startsCheck,basicsSum:function(){return when(C.starts)+(LG?' · '+LG.name:'')},edit:!!EV,imp:$('imp'),msg:'fm',send:{label:ID?${tq('Save changes')}:${tq('Create the event')},fn:save},
        more:[{id:'session',name:${tq('The session')},title:${tq('How the session runs')},draw:session,sum:function(){return [${tq('Interval between drivers')}+' '+C.gapS+' s · '+${tq('Break between stages')}+' '+C.breakMin+' min',
            C.sessions.length?P(${tqp('{0} session', '{0} sessions')},C.sessions.length+1):'']}},
          {id:'who',name:${tq('Drivers')},title:${tq('Who can drive it')},draw:who,check:whoCheck,sum:function(){return [(LG?LG.name:C.public?${tq('Public: in everyone\'s app')}:${tq('Private: its code or invite link')})+' · '+(C.crew?F(${tq('{0} crews at most.')},C.maxDrivers):F(${tq('{0} drivers at most.')},C.maxDrivers)),C.about]}}]});
      B.draw();
      // (a custom event from a spreadsheet, src/eventsheet.js mode 'custom': its session settings and its event into the form)
      if(!ID)eventImporter($('imp'),{mode:'custom',scroll:$('b'),load:function(ev){var c=ev.custom||{};S.name=ev.name;
        Object.assign(C,{starts:c.starts||C.starts,signupFrom:c.signupFrom||C.signupFrom,maxDrivers:c.maxDrivers||C.maxDrivers,gapS:c.gapS==null?C.gapS:c.gapS,
          turnS:c.turnS||C.turnS,breakMin:c.breakMin==null?C.breakMin:c.breakMin,firstMin:c.firstMin||C.firstMin,openMin:c.openMin||0,
          public:c.public!==false,crew:!!c.crew,about:c.about||''});B.load(ev.body)}})
    }).catch(function(e){fail(e.status===401?${tq('Sign in with Steam first.')}:e.message)})}
  account().then(function(me){if(!me){fail(${tq('Sign in with Steam first.')});return}go()});
  `, env);
}

/** /c/:id: one custom event: what it is, its stages, who registered (the crews), REGISTER here (a car of its class; a
 *  crew event: as a driver or a co-driver, then asking a partner), its maker's tools; once it started, its standings
 *  (/e/<event id>). */
export function customPage(env, id) {
  return shell(t('Custom event') + ' · ACR Daily', `${CSS}
  <div class="cu" id="p"><div class="empty">${t('Loading…')}</div></div>`, `${LIST_JS()}
  navOn('ranked');
  var ID=${JSON.stringify(id)},Q=new URLSearchParams(location.search),CODE=Q.get('code')||'',E=null,V=null,SHD=null;function QC(){return CODE?'?code='+encodeURIComponent(CODE):''}
  function base(){return '/api/liverallies/'+E.key+'/'+E.starts}
  function act(path,body){return api(base()+'/'+path,body).then(function(v){V=v;draw()},function(e){alert(e.message)})}
  function who(p){var s=el('span');if(!p)return s;var a=el('a',null,p.name||'?');a.href='/d/'+p.steamId;s.appendChild(a);return s}
  function draw(){var p=$('p');p.innerHTML='';var e=E;
    var head=el('div','cuh');add(head,logoOf(e),add(el('div'),add(el('div'),phaseChip(e),e.crew?el('span','chip crew',${tq('crews')}):null,e.public?null:el('span','chip',${tq('private')})),
      el('h1',null,e.name),el('div','note',hm(e.starts)+' · '+PL(e)+' · '+CR(e)+(e.owner&&e.owner.name?' · '+F(${tq('by {0}')},e.owner.name):''))));
    p.appendChild(head);
    if(e.championship){var cp=el('p','note');var ca=el('a',null,e.championship.name||${tq('Championship')});ca.href=e.championship.page;
      add(cp,${tq('A live round of')}+' ',ca,(e.championship.season?' · '+e.championship.season:'')+' — '+${tq('its results count in the championship\'s standings.')});p.appendChild(cp)}
    if(!e.canSee){add(p,el('p','note',${tq('A private event: open it with its code or invite link.')}));return}
    if(e.about)add(p,el('p',null,e.about));
    add(p,el('p','note',[F(${tq('Car 1 starts {0} min after the start; then a car every {1} s at the soonest, {2} s to start on a turn; {3} min between stages; it runs {4} min.')},e.firstMin,e.gapS,e.turnS,e.breakMin,e.openMin),
      F(e.crew?${tq('{0} crews at most.')}:${tq('{0} drivers at most.')},e.maxDrivers)].join(' ')));
    if(e.mine){var tools=el('div','row');tools.style.cssText='display:flex;gap:10px;flex-wrap:wrap;margin:10px 0';
      if(e.phase!=='running'&&e.phase!=='over'&&!e.cancelled){var ed=el('a','btn ghost small',${tq('Edit')});ed.href='/c/'+e.id+'/edit';tools.appendChild(ed);
        var cn=el('button','btn ghost small',${tq('Call it off')});cn.onclick=function(){if(confirm(${tq('Call this event off? Nobody can register or drive it.')}))api('/api/custom/'+e.id+'/cancel',{}).then(load)};tools.appendChild(cn)}
      if(!e.public&&e.code){var inv=location.origin+'/c/'+e.id+'?code='+e.code;add(tools,el('span','note',F(${tq('Code {0} · invite link: {1}')},e.showCode,inv)))}
      p.appendChild(tools);if(e.siteHook)siteBox(p,e)}
    if(e.stagesList){add(p,el('h2',null,${tq('Stages')}));var st=el('table','cut');add(st,add(el('tr'),el('th',null,'SS'),el('th',null,${tq('Stage')}),el('th',null,${tq('Length')}),el('th',null,${tq('Weather')}),el('th',null,${tq('Time of day')})));
      e.stagesList.forEach(function(s){add(st,add(el('tr'),el('td',null,'SS'+s.no),el('td',null,s.name||${tq('hidden until the start')}),el('td',null,s.lengthM?km(s.lengthM):'–'),el('td',null,s.weather?TD(s.weather):'–'),el('td',null,s.time||'–')))});p.appendChild(st)}
    if(V&&V.eventId){var r=el('a','btn',${tq('Standings ›')});r.href='/e/'+V.eventId;r.style.marginTop='16px';p.appendChild(r)}
    if(e.group&&e.group.sessions)groupPart(p,e);
    signup(p);people(p)}
  // (the same event in several sessions, src/customgroups.js, #153: each session, and each driver's result across them)
  function groupPart(p,e){var g=e.group;add(p,el('h2',null,${tq('Sessions')}));
    var how={best2:${tq('Each driver\'s result: their best of 1 or 2 starts, the average of 3 or more.')},best:${tq('Each driver\'s result: their best start.')},
      average:${tq('Each driver\'s result: the average of all their starts.')}}[g.count]||'';
    add(p,el('p','note',how+' '+F(${tq('A stage not finished counts as {0}:00.')},g.dnfMin)));
    var st=el('table','cut');add(st,add(el('tr'),el('th',null,'#'),el('th',null,${tq('Starts')}),el('th',null,'')));
    g.sessions.forEach(function(x){var a=el('a',null,x.id===e.id?'› '+hm(x.starts):hm(x.starts));a.href=x.page+QC();
      add(st,add(el('tr'),el('td',null,x.no?String(x.no):'–'),add(el('td'),a),el('td',null,x.cancelled?${tq('called off')}:x.phase==='running'?${tq('under way')}:x.phase==='over'?${tq('over')}:'')))});
    p.appendChild(st);
    var live=g.sessions.filter(function(x){return !x.cancelled});
    add(p,el('h2',null,${tq('Results across the sessions')}));
    if(!g.standings.length){add(p,el('p','note',${tq('None yet: a start counts once its session is over.')}));return}
    var tb=el('table','cut');var hr=add(el('tr'),el('th',null,'#'),el('th',null,${tq('Driver')}));
    live.forEach(function(x){hr.appendChild(el('th',null,F(${tq('Session {0}')},x.no)))});add(hr,el('th',null,${tq('Result')}));tb.appendChild(hr);
    g.standings.forEach(function(d){var tr=add(el('tr'),el('td',null,String(d.place)),add(el('td'),who(d)));
      live.forEach(function(x){var s=d.starts.filter(function(y){return y.id===x.id})[0];tr.appendChild(el('td',null,s?cuMs(s.totalMs)+(s.finished?'':' · DNF'):'–'))});
      add(tr,el('td',null,cuMs(d.scoreMs)+(d.average?' ('+${tq('average')}+')':'')));tb.appendChild(tr)});
    p.appendChild(tb)}
  function cuMs(ms){var t=Math.round(ms/100)/10,h=Math.floor(t/3600),m=Math.floor(t%3600/60),s=(t%60).toFixed(1);
    return (h?h+':'+(m<10?'0':'')+m:m)+':'+(s<10?'0':'')+s}
  // (its maker: its results sent to their own website once it closes, src/sitehooks.js, #153; as a rally's)
  function siteBox(p,e){var h=e.siteHook,to='/api/custom/'+e.id+'/sitehook',c=el('div','card');c.style.margin='14px 0';p.appendChild(c);
    add(c,el('h3',null,${tq('Your website')}),el('p','note',${tq('Sends the rally\'s final results to your site as JSON once it closes. Your site gets a POST signed with the key below.')}));
    // (an event in several sessions: one address for all of them, and the results added up after the last one: #168)
    if(e.group&&e.group.of>1)add(c,el('p','note',F(${tq('One address for all {0} sessions: each session\'s results, then the results added up across them once the last one is over.')},e.group.of)));
    var dl=el('a',null,${tq('How it works')});dl.href='/developers#webhooks';c.appendChild(dl);
    var r=el('div','row');r.style.cssText='display:flex;gap:10px;flex-wrap:wrap;margin-top:8px';var inp=el('input');inp.type='text';inp.placeholder='https://';inp.style.cssText='flex:1;min-width:240px';
    inp.value=SHD!=null?SHD:h.set?h.url:'';inp.oninput=function(){SHD=this.value};   // (kept through the page's redraws)
    var sb=el('button','btn small',h.set?${tq('Save')}:${tq('Connect')});
    sb.onclick=function(){sb.disabled=true;api(to,{url:inp.value}).then(function(){SHD=null;return load()},function(x){sb.disabled=false;msg('shm',x.message)})};add(r,inp,sb);
    if(h.set){var tb=el('button','btn ghost small',${tq('Send a test')});tb.onclick=function(){tb.disabled=true;
        api(to,{test:true}).then(function(){tb.disabled=false;msg('shm',${tq('Sent: your site answered.')},true)},function(x){tb.disabled=false;msg('shm',x.message)})};
      var rm=el('button','btn ghost small',${tq('Disconnect')});rm.onclick=function(){if(!confirm(${tq('Stop sending results to your website?')}))return;
        api(to,{remove:true}).then(load,function(x){msg('shm',x.message)})};add(r,tb,rm)}
    c.appendChild(r);
    if(h.set){var k=el('div','row');k.style.cssText='display:flex;gap:10px;align-items:center;margin-top:8px';add(k,el('span','muted',${tq('Signing key')}),el('code',null,h.key));
      var nk=el('button','btn ghost small',${tq('New key')});nk.onclick=function(){if(!confirm(${tq('Make a new key? Your site must use it from now on.')}))return;
        api(to,{url:h.url,newKey:true}).then(load,function(x){msg('shm',x.message)})};k.appendChild(nk);c.appendChild(k)}
    add(c,el('div','msg'));c.lastChild.id='shm'}
  function signup(p){if(!V||E.phase!=='signup'&&E.phase!=='upcoming')return;var me=V.me||{},c=V.crew||{};add(p,el('h2',null,${tq('Register')}));
    if(!ME){p.appendChild(steamBtn());return}
    if(E.phase==='upcoming'){add(p,el('p','note',F(${tq('Registration opens {0}.')},hm(E.signupOpens))));return}
    var box=el('div');box.style.cssText='display:flex;gap:10px;flex-wrap:wrap;align-items:center';p.appendChild(box);
    var inAs=me.signedUp?'driver':c.role==='codriver'?'codriver':null;
    if(inAs){add(box,el('b',null,inAs==='driver'?F(${tq('You are in, with the {0}.')},me.car||''):${tq('You are in, as a co-driver.')}));
      var w=el('button','btn ghost small',${tq('Withdraw')});w.onclick=function(){act('withdraw',{})};box.appendChild(w)}
    if(inAs!=='driver'){var cars=E.cars||[],cs=el('select');cars.forEach(function(x){opt(cs,x.name,E.carClasses?x.name+' · '+x.cls:x.name,cars[0].name)});if(cars.length>1)box.appendChild(cs);
      var rg=el('button','btn',E.crew?${tq('Register as the driver')}:${tq('Register')});rg.onclick=function(){act('signup',{car:cs.value||cars[0].name,role:'driver',code:CODE})};box.appendChild(rg)}
    if(E.crew&&inAs!=='codriver'){var rc=el('button','btn ghost',${tq('Register as a co-driver')});rc.onclick=function(){act('signup',{role:'codriver',code:CODE})};box.appendChild(rc)}
    if(E.crew&&inAs)pairs(p,c)}
  function pairs(p,c){var box=el('div','pairs');box.style.marginTop='12px';p.appendChild(box);
    // (a driver's private notes link: a co-driver on a phone; the app shows it as a QR code)
    if(c.notesUrl){var nl=el('p','note');add(nl,${tq('Co-driver on a phone:')}+' ');var na=el('a',null,location.host+c.notesUrl);na.href=c.notesUrl;na.target='_blank';na.rel='noreferrer';nl.appendChild(na);p.appendChild(nl)}
    if(c.paired){add(box,el('b',null,${tq('Your crew:')}),' ',who(c.partner));var u=el('button','btn ghost small',${tq('Split up')});u.onclick=function(){act('unpair',{})};box.appendChild(u);return}
    (c.askedMe||[]).forEach(function(x){var r=el('div');add(r,who(x),' '+${tq('asks you to be their partner')});
      var y=el('button','btn small',${tq('Accept')});y.onclick=function(){act('answer',{steamId:x.steamId,accept:true})};
      var n=el('button','btn ghost small',${tq('Decline')});n.onclick=function(){act('answer',{steamId:x.steamId,accept:false})};add(r,y,n);box.appendChild(r)});
    if(c.partner)add(box,el('p','note',F(${tq('You asked {0}: waiting for their answer.')},c.partner.name)));
    var list=c.role==='codriver'?c.drivers:c.codrivers;
    add(box,el('p','note',c.role==='codriver'?${tq('Drivers without a co-driver: ask one.')}:${tq('Co-drivers without a driver: ask one.')}));
    (list||[]).forEach(function(x){var r=el('div');add(r,who(x));var a=el('button','btn ghost small',${tq('Ask')});a.onclick=function(){act('ask',{steamId:x.steamId})};r.appendChild(a);box.appendChild(r)});
    if(!(list||[]).length)add(box,el('p','note',${tq('Nobody yet.')}))}
  function people(p){if(!V)return;var ents=V.entrants;if(!Array.isArray(ents))ents=(V.standings||[]);
    add(p,el('h2',null,E.crew?${tq('Crews')}:${tq('Drivers')}));if(!ents.length){add(p,el('p','note',${tq('Nobody yet.')}));return}
    var tb=el('table','cut');add(tb,add(el('tr'),el('th',null,'#'),el('th',null,${tq('Driver')}),E.crew?el('th',null,${tq('Co-driver')}):null,el('th',null,${tq('Car')})));
    ents.forEach(function(x,i){add(tb,add(el('tr'),el('td',null,String(i+1)),add(el('td'),who(x)),E.crew?add(el('td'),x.codriver?who(x.codriver):el('span','note',V.eventId?${tq('alone')}:${tq('none yet')})):null,el('td',null,x.car||'')))});
    p.appendChild(tb)}
  function load(){return api('/api/custom/'+ID+(CODE?'?code='+encodeURIComponent(CODE):'')).then(function(e){E=e;draw();
      if(!e.canSee||e.cancelled)return;return api('/api/liverallies/'+e.key+'/'+e.starts+QC()).then(function(v){V=v;draw()})})
    .catch(function(e){$('p').innerHTML='';add($('p'),el('div','empty',e.message))})}
  account().then(load);setInterval(function(){if(E&&E.canSee&&!E.cancelled&&E.phase!=='over')api('/api/liverallies/'+E.key+'/'+E.starts+QC()).then(function(v){V=v;draw()},function(){})},30000);
  `, env);
}
