// A championship season's class lock (issue #190; league_seasons.class_lock, set in the season's form): the class a driver starts the
// season in is theirs in every round, whichever car of it they take. Theirs from the moment they start SS1 of their first round, a DNF
// there included; up to then they may pick another. Every round has the same classes, or a driver could be left with none.
//
// The app needs nothing new: of a locked driver's round it is sent the cars of their class alone (narrowCars), its picker shows those,
// and a car that isn't among them is not the event's. The server refuses another class at the start (classBar) and at a live round's
// registration.
//
// And its rating limits (issue #137; league_seasons.rating_min / rating_max): the daily rating a driver needs as they start their first round.
// Looked at once: whoever started a round stays in, wherever their rating goes. No rating yet counts as 1500, a new driver's.
//
// The season's owner and admins have the last word on a driver (league_season_drivers): let in outside the limits, or put in another class.
import { classInEvent, eventCars, eventClasses, ownClasses, shakedownOf } from './leagues.js';
import { RATING } from './rating.js';

export const LIMIT = { min: 0, max: 5000 };

/** The classes of a round (a row of league_events, or a custom event's spec), in order: its maker's own, its picked cars', its car's. */
export function classesIn(ev) {
  const own = ownClasses(ev);
  const names = ev.car ? [classInEvent(ev, ev.car)] : own ? own.map((k) => k.name)
    : eventCars(ev) ? eventCars(ev).map((c) => classInEvent(ev, c)) : eventClasses(ev);
  return [...new Set(names.filter(Boolean))].sort();
}

/** Was this entry's SS1 started? (A shakedown before it, and a live round's drivers who never came to its start, lock nothing.) */
const countsFor = (x) => {
  const sd = shakedownOf(typeof x.stages === 'string' ? JSON.parse(x.stages) : x.stages || []);
  return x.done > sd || (x.on_stage != null && x.on_stage >= sd) || (x.status !== 'running' && x.app_version != null);
};

/** What a driver's seasons (ids) ask of them: {locks: Map season id -> {cls, eventId, event}, their class in those with the class lock;
 *  bars: Map season id -> {error}, those whose rating limits keep them out}. One question to the database. */
export async function seasonRules(env, sid, seasonIds) {
  const ids = [...new Set((seasonIds || []).filter((x) => x != null))];
  if (!sid || !ids.length) return rulesIn([]);
  const { results } = await rulesStmt(env, sid, ids).all()
    // (a server deployed before its migrations, 0127 and 0134: no season has any yet)
    .catch((e) => { if (/no such (column|table)/.test(String(e && e.message))) return { results: [] }; throw e; });
  return rulesIn(results);
}
/** Its question, and its rows read (rulesIn): for who asks it with others (GET /api/me/events). */
export const rulesStmt = (env, sid, ids) => env.DB.prepare(`SELECT s.id AS season_id, s.class_lock, s.rating_min, s.rating_max, d.allow, d.cls AS put,
      (SELECT rating FROM ratings WHERE steam_id = ?1) AS rating, x.event_id AS id, x.car AS drove, x.done, x.on_stage, x.status, x.app_version,
      CASE WHEN x.event_id IS NOT NULL THEN e.name END AS name, e.car, e.car_class, e.car_classes, CASE WHEN x.event_id IS NOT NULL THEN e.cars END AS cars,
      CASE WHEN x.event_id IS NOT NULL THEN e.stages END AS stages
    FROM league_seasons s LEFT JOIN league_season_drivers d ON d.season_id = s.id AND d.steam_id = ?1
      LEFT JOIN league_events e ON e.season_id = s.id LEFT JOIN league_entries x ON x.event_id = e.id AND x.steam_id = ?1
    WHERE (s.class_lock = 1 OR s.rating_min IS NOT NULL OR s.rating_max IS NOT NULL) AND s.id IN (SELECT value FROM json_each(?2))
    ORDER BY x.started, x.event_id`).bind(sid, JSON.stringify(ids));
export function rulesIn(results) {
  const locks = new Map(), bars = new Map();
  const started = new Set();
  for (const x of results) {
    if (x.class_lock && x.put && !locks.has(x.season_id)) locks.set(x.season_id, { cls: x.put, eventId: null, event: null });
    if (x.id == null || !countsFor(x)) continue;
    started.add(x.season_id);
    const cls = x.class_lock && !locks.has(x.season_id) ? classInEvent(x, x.drove) : null;
    if (cls) locks.set(x.season_id, { cls, eventId: x.id, event: x.name });
  }
  for (const x of results) {
    const why = started.has(x.season_id) || x.allow ? null : ratingRefusal(x.rating_min, x.rating_max, x.rating);
    if (why) bars.set(x.season_id, why);
  }
  return { locks, bars };
}
export const classLocks = async (env, sid, seasonIds) => (await seasonRules(env, sid, seasonIds)).locks;

/** A driver's rating (null: none yet) against a season's limits: {error}, or null. */
export function ratingRefusal(min, max, rating) {
  const r = Math.round(rating == null ? RATING.start : rating);
  if ((min == null || r >= min) && (max == null || r <= max)) return null;
  if (min == null) return { error: `this season is for drivers rated ${max} or lower, and your rating is ${r}` };
  if (max == null) return { error: `this season is for drivers rated ${min} or higher, and your rating is ${r}` };
  return { error: `this season is for drivers rated ${min} to ${max}, and your rating is ${r}` };
}

/** Why a driver can't start a season's round for their rating: {error}, or null. */
export const ratingBar = async (env, seasonId, sid) => (seasonId ? (await seasonRules(env, sid, [seasonId])).bars.get(seasonId) || null : null);

/** The limits from a season's form: {keep: true} (not in it), {min, max} or {error}. */
export function ratingField(b) {
  if (!('ratingMin' in b) && !('ratingMax' in b)) return { keep: true };
  const one = (v) => (v == null || v === '' ? null : Number(v));
  const min = one(b.ratingMin), max = one(b.ratingMax);
  for (const v of [min, max]) if (v !== null && !(Number.isInteger(v) && v >= LIMIT.min && v <= LIMIT.max)) return { error: `the rating limits: whole numbers from ${LIMIT.min} to ${LIMIT.max}` };
  return min !== null && max !== null && min > max ? { error: 'the lowest rating is above the highest' } : { min, max };
}

/** What the app gets with a round whose season keeps its driver out: what stops its DRIVE for a team without credits (teambudget.js
 *  budgetForApp) stops it here too, with the reason, in every app there is. budget: the season's own, or null. */
export const barredBudget = (budget, why) => ({ kind: 'rating', seasonId: null, teamId: null, team: null, balance: 0, fee: 0, perMin: 0, minutes: null,
  paid: false, ...(budget || {}), canEnter: false, why });

/** Why a driver can't start round ev in this car (a name): {error}, or null. */
export async function classBar(env, ev, sid, car) {
  const lock = ev.season_id ? (await classLocks(env, sid, [ev.season_id])).get(ev.season_id) : null;
  if (!lock || lock.eventId === ev.id || classInEvent(ev, car) === lock.cls) return null;
  return { error: `your class in this season is ${lock.cls}: pick a car of that class` };
}

/** A round as sent to a driver (leaguesapi.js eventOut) with the cars of their class alone, and the class named (classLock). A round
 *  they have started, and one without their class, keep their cars. */
export function narrowCars(o, lock) {
  if (!lock || lock.eventId === o.id) return o;
  o.classLock = lock.cls;
  const cars = (o.cars || []).filter((c) => c.cls === lock.cls);
  if (cars.length) o.cars = cars;
  return o;
}

/** Why the season can't hold these rounds with its lock on: {error}, or null. rounds: rows to be put into it; except: the league event (id) or
 *  live round (custom id) being changed; lock: true as the lock is being switched on. */
export async function classesBar(env, seasonId, rounds, { except = null, exceptLive = null, lock = false } = {}) {
  if (seasonId == null) return null;
  const s = lock ? { class_lock: 1 } : await env.DB.prepare('SELECT class_lock FROM league_seasons WHERE id = ?').bind(seasonId).first();
  if (!s || !s.class_lock) return null;
  const [evs, live] = await env.DB.batch([
    env.DB.prepare('SELECT id, name, car, car_class, car_classes, cars FROM league_events WHERE season_id = ? ORDER BY opens, id').bind(seasonId),
    env.DB.prepare('SELECT id, name, spec FROM custom_events WHERE season_id = ? AND cancelled = 0 ORDER BY starts, id').bind(seasonId)]);
  const all = [...evs.results.filter((e) => e.id !== except),
    ...live.results.filter((e) => e.id !== exceptLive).map((e) => ({ name: e.name, ...JSON.parse(e.spec) })), ...rounds];
  const first = all[0] && classesIn(all[0]);
  const odd = all.find((e) => classesIn(e).join('|') !== first.join('|'));
  return odd ? { error: `the season's class lock needs the same classes in every round: ${all[0].name} has ${first.join(', ')}, ${odd.name} has ${classesIn(odd).join(', ')}` } : null;
}

/** The classes of a season's rounds (with the lock on: every round's the same), its live rounds to come among them. */
async function seasonClasses(env, seasonId) {
  const [evs, live] = await env.DB.batch([
    env.DB.prepare('SELECT car, car_class, car_classes, cars FROM league_events WHERE season_id = ?').bind(seasonId),
    env.DB.prepare('SELECT spec FROM custom_events WHERE season_id = ? AND cancelled = 0').bind(seasonId)]);
  return [...new Set([...evs.results, ...live.results.map((e) => JSON.parse(e.spec))].flatMap(classesIn))].sort();
}

/** POST /api/seasons/:id/driver (its owner and admins): {steamId, allow: true / false, cls: a class or null}, what isn't sent stays. allow: in
 *  the season whatever their rating; cls: their class from the next round they start, null: that of their first round again. */
export async function seasonDriver(env, s, me, b, now, { json, err }) {
  const sid = String(b.steamId || '');
  const [mem, was] = (await env.DB.batch([
    env.DB.prepare('SELECT 1 AS x FROM league_members WHERE league_id = ? AND steam_id = ?').bind(s.league_id, sid),
    env.DB.prepare('SELECT allow, cls FROM league_season_drivers WHERE season_id = ? AND steam_id = ?').bind(s.id, sid)])).map((r) => r.results[0]);
  if (!mem) return err('not a member of this league', 404);
  const allow = 'allow' in b ? (b.allow ? 1 : 0) : was ? was.allow : 0;
  let cls = was ? was.cls : null;
  if ('cls' in b) {
    cls = b.cls == null || b.cls === '' ? null : String(b.cls);
    if (cls && !s.class_lock) return err('this season has no fixed classes', 409);
    if (cls && !(await seasonClasses(env, s.id)).includes(cls)) return err('not a class of this season\'s rounds');
  }
  await (allow || cls ? env.DB.prepare(`INSERT INTO league_season_drivers (season_id, steam_id, allow, cls, by, updated) VALUES (?, ?, ?, ?, ?, ?)
      ON CONFLICT (season_id, steam_id) DO UPDATE SET allow = excluded.allow, cls = excluded.cls, by = excluded.by, updated = excluded.updated`)
    .bind(s.id, sid, allow, cls, me.steam_id, now)
    : env.DB.prepare('DELETE FROM league_season_drivers WHERE season_id = ? AND steam_id = ?').bind(s.id, sid)).run();
  return json({ allow: !!allow, cls });
}

/** For a championship's staff: Map season id -> {classes, drivers: [{steamId, rating, started, cls, put, allow, out}]}, every member in each of
 *  these seasons (rows) with a class lock or rating limits. started: in a round already; cls: their class; put: given by the staff; out: outside
 *  the limits (allow: may enter all the same). */
export async function staffView(env, leagueId, seasons) {
  const ruled = seasons.filter((s) => s.class_lock || s.rating_min != null || s.rating_max != null), out = new Map();
  if (!ruled.length) return out;
  const ids = JSON.stringify(ruled.map((s) => s.id));
  const [mem, own, ent] = (await env.DB.batch([
    env.DB.prepare('SELECT m.steam_id, r.rating FROM league_members m LEFT JOIN ratings r ON r.steam_id = m.steam_id WHERE m.league_id = ? ORDER BY m.joined').bind(leagueId),
    env.DB.prepare('SELECT * FROM league_season_drivers WHERE season_id IN (SELECT value FROM json_each(?))').bind(ids),
    env.DB.prepare(`SELECT e.season_id, e.car, e.car_class, e.car_classes, e.cars, e.stages, x.steam_id, x.car AS drove, x.done, x.on_stage, x.status, x.app_version
      FROM league_events e JOIN league_entries x ON x.event_id = e.id WHERE e.season_id IN (SELECT value FROM json_each(?)) ORDER BY x.started, e.id`).bind(ids),
  ])).map((r) => r.results);
  for (const s of ruled) {
    const first = new Map(), put = new Map(own.filter((d) => d.season_id === s.id).map((d) => [d.steam_id, d]));
    for (const x of ent) if (x.season_id === s.id && !first.has(x.steam_id) && countsFor(x)) first.set(x.steam_id, classInEvent(x, x.drove));
    out.set(s.id, { classes: s.class_lock ? await seasonClasses(env, s.id) : [], drivers: mem.map((m) => {
      const d = put.get(m.steam_id) || {}, started = first.has(m.steam_id);
      return { steamId: m.steam_id, rating: m.rating == null ? null : Math.round(m.rating), started, cls: s.class_lock ? d.cls || first.get(m.steam_id) || null : null,
        put: s.class_lock ? d.cls || null : null, allow: !!d.allow, out: !started && !!ratingRefusal(s.rating_min, s.rating_max, m.rating) };
    }) });
  }
  return out;
}
