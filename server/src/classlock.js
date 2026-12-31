// A championship season's class lock (issue #190; league_seasons.class_lock, set in the season's form): the class a driver starts the
// season in is theirs in every round, whichever car of it they take. Theirs from the moment they start SS1 of their first round, a DNF
// there included; up to then they may pick another. Every round has the same classes, or a driver could be left with none.
//
// The app needs nothing new: of a locked driver's round it is sent the cars of their class alone (narrowCars), its picker shows those,
// and a car that isn't among them is not the event's. The server refuses another class at the start (classBar) and at a live round's
// registration.
import { classInEvent, eventCars, eventClasses, ownClasses, shakedownOf } from './leagues.js';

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

/** The classes a driver is locked to: Map season id -> {cls, eventId, event}, for the seasons (ids) with the lock on. */
export async function classLocks(env, sid, seasonIds) {
  const ids = [...new Set((seasonIds || []).filter((x) => x != null))];
  const out = new Map();
  if (!sid || !ids.length) return out;
  const { results } = await env.DB.prepare(`SELECT e.id, e.season_id, e.name, e.car, e.car_class, e.car_classes, e.cars, e.stages, x.car AS drove,
      x.done, x.on_stage, x.status, x.app_version FROM league_seasons s JOIN league_events e ON e.season_id = s.id
      JOIN league_entries x ON x.event_id = e.id AND x.steam_id = ?1
    WHERE s.class_lock = 1 AND s.id IN (SELECT value FROM json_each(?2)) ORDER BY x.started, e.id`).bind(sid, JSON.stringify(ids)).all()
    // (a server deployed before its migration, 0127: no season has a lock yet; the app's list of events must not be down for it)
    .catch((e) => { if (/no such column/.test(String(e && e.message))) return { results: [] }; throw e; });
  for (const x of results) {
    if (out.has(x.season_id) || !countsFor(x)) continue;
    const cls = classInEvent(x, x.drove);
    if (cls) out.set(x.season_id, { cls, eventId: x.id, event: x.name });
  }
  return out;
}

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
