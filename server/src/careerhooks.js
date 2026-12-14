// CAREER's money and its hooks in an event (docs/career.md): src/leaguesapi.js calls these as a career driver starts
// a career round (or an off week's side event), finishes a stage, retires and leaves a Service Park, and asks what the app
// shows with each event (its budget: the money the driver has to spend, the entry, a minute of service). No import of
// leaguesapi.js here (it imports this); src/career.js has the cron and the API.
//
// The money is a ledger (career_ledger): a driver's money is the sum of their rows with no contract_id; a team's
// budget (a Supported or Works contract) pays the driver's costs first, its rows carrying the contract's id (what is
// left of it: its terms' budget + the sum of its rows). Each row's `ref` makes it once ('entry:123').

import { carByName, CARS } from './cars.js';
import { CAREER, champOf, teamOf as teamDef, crewFee, entryFee, ECON, historicOf, isFinale, overdraftOf, premiumOf, rentPrice, seasonAt,
  serviceRate, tierOf } from './careerdata.js';

export const epochOf = (env) => (env && Number(env.CAREER_EPOCH)) || CAREER.epoch;
export const seasonNow = (env, now) => seasonAt(now, epochOf(env));
export const tierOfChamp = (key) => (champOf(key) || {}).tier || 'rookie';
const parse = (s, d = null) => { try { return s ? JSON.parse(s) : d; } catch { return d; } };
export const eur = (n) => `€${Math.round(n).toLocaleString('en')}`;
export const carName = (id) => (CARS.find((c) => c.id === id) || {}).name || id;

export const driverOf = (env, sid) => env.DB.prepare('SELECT * FROM career_drivers WHERE steam_id = ?').bind(sid).first();
export const carOf = (env, id) => (id ? env.DB.prepare('SELECT * FROM career_cars WHERE id = ? AND gone IS NULL').bind(id).first() : null);
/** A driver's active car, if it is still theirs and not up for auction. */
export const raceCarOf = async (env, d) => { const c = await carOf(env, d.car_id); return c && c.steam_id === d.steam_id && !c.listed ? c : null; };
/** The car a driver drives in a career event: a championship rally, their active car; an off week's side event (the
 *  tier's historic class: careerdata.js HISTORIC), a historic car of theirs of its class (bought, won or rented; the
 *  newest), not up for auction; or null. */
export async function eventCarOf(env, d, round) {
  if (!round || round.kind !== 'side') return raceCarOf(env, d);
  const h = historicOf(round.tier);
  const { results } = await env.DB.prepare('SELECT * FROM career_cars WHERE steam_id = ? AND gone IS NULL AND listed IS NULL ORDER BY bought DESC, id DESC')
    .bind(d.steam_id).all();
  return results.find((c) => h && h.classes.includes((CARS.find((x) => x.id === c.car) || {}).cls)) || null;
}
/** Why a driver has no car for a career event (the app's and the start's words). */
export const noCarWhy = (round) => (round && round.kind === 'side'
  ? `the off-week events are driven in historic cars: buy or rent a ${(historicOf(round.tier) || {}).name || 'historic'} car (CAREER > SHOWROOM)`
  : 'buy or rent a car for your championship first (CAREER > GARAGE)');

/** A driver's active team contract (Supported or Works) with what is left of its budget, or null. */
export async function teamContract(env, sid) {
  const c = await env.DB.prepare(`SELECT c.*, (SELECT COALESCE(SUM(amount), 0) FROM career_ledger WHERE contract_id = c.id) AS spent
    FROM career_contracts c WHERE c.steam_id = ? AND c.kind = 'team' AND c.state = 'active'`).bind(sid).first();
  return teamOfRow(c);
}
/** teamContract from a career_contracts row with its `spent` (the ledger's sum for it): settleRound reads them in bulk. */
export function teamOfRow(c) {
  if (!c) return null;
  const terms = parse(c.terms, {});
  return { ...c, terms, left: Math.max(0, (terms.budget || 0) + (c.spent || 0)) };
}
/** {money (the driver's own), held (by their top bids at the auction house: src/careerauction.js), team (teamContract),
 *  spendable (money - held + the overdraft + the team's budget left)} */
export async function moneyOf(env, sid, tierId) {
  const r = await env.DB.prepare(`SELECT (SELECT COALESCE(SUM(amount), 0) FROM career_ledger WHERE steam_id = ?1 AND contract_id IS NULL) AS m,
    (SELECT COALESCE(SUM(top), 0) FROM career_auctions WHERE top_sid = ?1 AND state = 'open') AS h`).bind(sid).first();
  const team = await teamContract(env, sid);
  const money = r ? r.m : 0, held = r ? r.h : 0;
  return { money, held, team, spendable: money - held + overdraftOf(tierId) + (team ? team.left : 0) };
}

const ledgerStmt = (env, sid, season, kind, amount, ref, eventId, note, now, contractId = null) => env.DB.prepare(`INSERT OR IGNORE
  INTO career_ledger (steam_id, season, kind, amount, contract_id, event_id, ref, note, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`)
  .bind(sid, season, kind, Math.round(amount), contractId, eventId || null, ref || null, note || null, now);
/** Money in (a prize, a retainer): the statement. */
export const payStmt = (env, sid, season, kind, amount, ref, eventId, note, now) => ledgerStmt(env, sid, season, kind, Math.abs(amount), ref, eventId, note, now);
/** Costs, in order ([{kind, amount (> 0), ref, note}]), paid from the team's budget first (what is left of it), the rest
 *  by the driver: the statements. team: teamContract (null: none). */
export function chargeStmts(env, sid, season, team, costs, eventId, now) {
  let left = team ? team.left : 0;
  const out = [];
  for (const c of costs) {
    if (!(c.amount > 0)) continue;
    const t = Math.min(left, c.amount);
    left -= t;
    if (t > 0) out.push(ledgerStmt(env, sid, season, c.kind, -t, `${c.ref}:team`, eventId, c.note, now, team.id));
    if (c.amount - t > 0) out.push(ledgerStmt(env, sid, season, c.kind, -(c.amount - t), c.ref, eventId, c.note, now));
  }
  return out;
}
export const newsStmt = (env, sid, kind, text, now, amount = null) => env.DB.prepare(
  'INSERT INTO career_news (steam_id, at, kind, text, amount) VALUES (?, ?, ?, ?, ?)').bind(sid, now, kind, text, amount);

/** A career round's or side event's row (career_rounds), or null. */
export const roundOf = (env, eventId) => env.DB.prepare('SELECT * FROM career_rounds WHERE event_id = ?').bind(eventId).first();

/** What a career driver pays as SS1 starts (once a rally): [{kind, amount, ref, note}] (entry, crew, insurance, a rented car's rent).
 *  An off week's side event: nothing (src/careersides.js). */
export function startCosts(round, d, car, eventId) {
  if (round.kind === 'side') {                     // (a historic car rented for it: its rent, nothing else)
    return car && car.source === 'rent' ? [{ kind: 'rent', amount: rentPrice(car.car), ref: `rent:${eventId}`, note: car.car }] : [];
  }
  const tier = round.tier;
  const out = [{ kind: 'entry', amount: entryFee(tier, isFinale(round.no)), ref: `entry:${eventId}` }];
  const crew = crewFee(tier, d.crew);
  if (crew) out.push({ kind: 'crew', amount: crew, ref: `crew:${eventId}`, note: d.crew });
  if (d.insured) out.push({ kind: 'insurance', amount: premiumOf(tier), ref: `insurance:${eventId}` });
  if (car && car.source === 'rent') out.push({ kind: 'rent', amount: rentPrice(car.car), ref: `rent:${eventId}`, note: car.car });
  return out.filter((c) => c.amount > 0);
}

/** Is this event a career event? -> {d (null: no career), round, car (their active car, or null)} or null (not a career
 *  round or side event). */
async function careerCase(env, ev, sid) {
  const round = await roundOf(env, ev.id);
  if (!round) return null;
  const d = await driverOf(env, sid);
  if (!d) return { d: null, round, car: null };
  return { d, round, car: await eventCarOf(env, d, round) };
}

/** SS1 of a career round (or a side event) starting: the checks and the money. -> null (not a career event: nothing to
 *  do), {refuse: why} (no start), {ok: true} (paid; its result row made). car: cars.js's. */
export async function careerStart(env, ev, sid, car, now) {
  const c = await careerCase(env, ev, sid);
  if (!c) return null;
  const { d, round } = c;
  if (!d) return { refuse: 'career rallies are for career drivers: start your career on the CAREER page' };
  if (round.champ !== d.champ) {
    return { refuse: `you race in the ${(champOf(d.champ) || {}).name || d.champ} now, not in this championship` };
  }
  if (round.kind === 'side' && round.side === 'friendly') {          // (one of the weekend's two sessions only)
    const other = await env.DB.prepare(`SELECT 1 AS x FROM career_results r JOIN career_rounds x ON x.event_id = r.event_id
      WHERE r.steam_id = ? AND x.kind = 'side' AND x.side = 'friendly' AND x.season = ? AND x.no = ? AND r.event_id <> ?`)
      .bind(sid, round.season, round.no, ev.id).first();
    if (other) return { refuse: 'you drove the other session of this Weekend Friendly: one a weekend' };
  }
  if (!c.car || !car || c.car.car !== car.id) {
    return { refuse: c.car ? `a career event is driven in your career car: the ${carName(c.car.car)}` : noCarWhy(round) };
  }
  const s = seasonAt(now, epochOf(env));
  const m = await moneyOf(env, sid, round.tier);
  const costs = startCosts(round, d, c.car, ev.id);
  const due = costs.reduce((a, x) => a + x.amount, 0);
  if (m.spendable < due) {
    return { refuse: `not enough money: the start costs ${eur(due)}, you have ${eur(Math.max(0, m.spendable))} to spend (your overdraft included)` };
  }
  await env.DB.batch([
    ...chargeStmts(env, sid, s.index, m.team, costs, ev.id, now),
    env.DB.prepare(`UPDATE career_cars SET rounds = rounds + 1 WHERE id = ? AND NOT EXISTS
      (SELECT 1 FROM career_results WHERE event_id = ? AND steam_id = ?)`).bind(c.car.id, ev.id, sid),
    env.DB.prepare(`INSERT OR IGNORE INTO career_results (event_id, steam_id, car_id, champ, started) VALUES (?, ?, ?, ?, ?)`)
      .bind(ev.id, sid, c.car.id, d.champ, now),
  ]);
  return { ok: true };
}

/** A Weekend Friendly session's sign-up (src/liverallies.js, a custom event whose spec has `career`: src/careersides.js):
 *  why this driver can't, or null. Its championship's career drivers, in their career car, in one of the weekend's two
 *  sessions (pair: the other one's {series, starts}, or null). asked: the car asked for (its name). */
export async function friendlyBars(env, career, sid, asked, pair) {
  const d = await driverOf(env, sid);
  if (!d || d.champ !== career.champ) return `the Weekend Friendly is for the ${(champOf(career.champ) || {}).name || career.champ}'s career drivers`;
  const round = { kind: 'side', tier: career.tier };
  const car = await eventCarOf(env, d, round);
  if (!car) return noCarWhy(round);
  if (asked && asked !== carName(car.car)) return `a career event is driven in your career car: the ${carName(car.car)}`;
  if (pair && await env.DB.prepare('SELECT 1 AS x FROM live_signups WHERE series = ? AND starts = ? AND steam_id = ?')
    .bind(pair.series, pair.starts, sid).first()) return 'you are in the other session of this Weekend Friendly: one a weekend';
  return null;
}

/** The car driven in a career event (its result row's), or null. */
const resultCar = (env, eventId, sid) => env.DB.prepare(`SELECT c.* FROM career_results r JOIN career_cars c ON c.id = r.car_id
  WHERE r.event_id = ? AND r.steam_id = ?`).bind(eventId, sid).first();
/** The parts' life from an entry's damage JSON ({no, parts}): {part: life} (the parts not new), or null (none read). */
export const partsOf = (dmgJson) => { const d = parse(dmgJson); return d && d.parts && typeof d.parts === 'object' ? d.parts : null; };

/** The app's reading of a car on a stage ({part: life}, the parts not new: its worst on the stage so far) -> the same,
 *  checked ({} is an intact car), or null (none, or not a reading). */
export function wreckOf(x) {
  if (!x || typeof x !== 'object' || Array.isArray(x)) return null;
  const out = {};
  for (const [k, v] of Object.entries(x).slice(0, 40)) {
    if (/^[A-Za-z0-9_ .-]{1,40}$/.test(k) && typeof v === 'number' && v >= 0 && v < 100) out[k] = Math.round(v * 10) / 10;
  }
  return out;
}

/** A stage of a career event finished: the car keeps its damage (as the finish line had it) and the km; the stage's
 *  live reading is done with. */
export async function careerStage(env, ev, sid, dmgJson, lengthM) {
  const car = await resultCar(env, ev.id, sid);
  if (!car) return;
  const parts = partsOf(dmgJson);
  await env.DB.batch([
    env.DB.prepare('UPDATE career_cars SET condition = COALESCE(?, condition), km = km + ? WHERE id = ?')
      .bind(parts ? JSON.stringify(parts) : null, Math.max(0, (lengthM || 0) / 1000), car.id),
    env.DB.prepare('UPDATE career_results SET wreck = NULL WHERE event_id = ? AND steam_id = ?').bind(ev.id, sid),
  ]);
}

/** The app's reading of the car on the stage being driven (POST /api/events/:id/live {wreck}), kept for a DNF, or a car
 *  left on the stage (the app or the PC gone: settleRound). Not a career event: nothing (no such row). */
export async function careerWreck(env, ev, sid, wreck) {
  const w = wreckOf(wreck);
  if (!w) return;
  await env.DB.prepare('UPDATE career_results SET wreck = ? WHERE event_id = ? AND steam_id = ? AND settled IS NULL')
    .bind(JSON.stringify(w), ev.id, sid).run();
}

/** A career event retired from (in the game, stuck with no respawn, a restart, the game closed, its settings
 *  changed...): the car keeps the damage it ended with, and the truck that fetches it is paid. Which damage: the app's
 *  reading with the DNF (the worst on the stage: a part's life only drops on a stage, and a restart puts the car back
 *  in the game, so the reading before it counts), else its last live one, else the result's (the finish line of a
 *  stage the game lost), else the car as the last finish line left it. */
export async function careerDnf(env, ev, sid, dmgJson, now, wreck = null) {
  const car = await resultCar(env, ev.id, sid);
  if (!car) return;
  const kept = await env.DB.prepare('SELECT wreck FROM career_results WHERE event_id = ? AND steam_id = ?').bind(ev.id, sid).first();
  const parts = wreckOf(wreck) || wreckOf(parse(kept && kept.wreck)) || partsOf(dmgJson);
  const round = await roundOf(env, ev.id);
  const tier = round.tier;
  const team = await teamContract(env, sid);
  await env.DB.batch([
    env.DB.prepare('UPDATE career_cars SET condition = COALESCE(?, condition) WHERE id = ?').bind(parts ? JSON.stringify(parts) : null, car.id),
    env.DB.prepare('UPDATE career_results SET wreck = NULL WHERE event_id = ? AND steam_id = ?').bind(ev.id, sid),   // (used)
    ...chargeStmts(env, sid, seasonAt(now, epochOf(env)).index, team,
      [{ kind: 'recovery', amount: ECON.recovery * tierOf(tier).m, ref: `recovery:${ev.id}` }], ev.id, now),
  ]);
}

/** A superrally (leaguesapi.js 'superrally') in a career event: the car as the retirement left it (careerDnf kept it),
 *  to go on at the Service Park the driver rejoins at, where its repairs are paid by the minute. -> null (not a career
 *  event for this driver) or {parts: {part: life}, stmts: its news}. */
export async function careerSuperrally(env, ev, sid, at, now) {
  const car = await resultCar(env, ev.id, sid);
  if (!car) return null;
  const parts = parse(car.condition, {}) || {};
  return { parts, stmts: [newsStmt(env, sid, 'rally', `${ev.name}: superrally, back in at SS${at + 1}'s Service Park`, now)] };
}

/** POST /api/events/:id/repairs {no, seconds} of a career event: the Service Park's minutes paid. -> null (not a career
 *  event for this driver: the team budget's, src/teambudget.js) or {charged, budget}. */
export async function careerRepairs(env, ev, entry, b, nStages, now) {
  const res = await env.DB.prepare('SELECT 1 AS x FROM career_results WHERE event_id = ? AND steam_id = ?').bind(ev.id, entry.steam_id).first();
  if (!res) return null;
  const round = await roundOf(env, ev.id);
  const d = await driverOf(env, entry.steam_id);
  if (!round || !d) return null;
  const no = Math.round(+b.no), seconds = Math.round(+b.seconds);
  if (!(no >= 0 && no < nStages) || !(seconds >= 0 && seconds <= 4 * 3600)) return { error: 'which stage, how long?' };
  const charged = Math.round(seconds * serviceRate(round.tier, d.crew) / 60);
  if (charged > 0) {
    const team = await teamContract(env, d.steam_id);
    await env.DB.batch(chargeStmts(env, d.steam_id, seasonAt(now, epochOf(env)).index, team,
      [{ kind: 'service', amount: charged, ref: `service:${ev.id}:${no}`, note: `SS${no + 1}, ${Math.round(seconds / 6) / 10} min` }], ev.id, now));
  }
  const one = await careerForEvents(env, d.steam_id, [ev], [entry], now);
  return { charged, budget: (one.get(ev.id) || {}).budget || null };
}

/** What the app gets with each career event of a driver: Map eventId -> {budget, career}. budget is the shape of
 *  src/teambudget.js budgetForApp (the app's own: the money to spend, the entry, a minute of service), kind 'career',
 *  in €; career: {carId, car, careerCarId, condition: {part: life} (the damage the car starts with), crew, insured,
 *  side, champ, no, finale}. evs: rows of league_events; entries: the driver's league_entries rows of them. */
export async function careerForEvents(env, sid, evs, entries, now) {
  const out = new Map();
  if (!evs.length) return out;
  const { results: rounds } = await env.DB.prepare('SELECT * FROM career_rounds WHERE event_id IN (SELECT value FROM json_each(?))')
    .bind(JSON.stringify(evs.map((e) => e.id))).all();
  if (!rounds.length) return out;
  const d = await driverOf(env, sid);
  if (!d) return out;
  const tier = tierOfChamp(d.champ);
  const race = await raceCarOf(env, d);
  const m = await moneyOf(env, sid, tier);
  const sideCars = new Map();                      // (each tier's historic car, for its side events)
  const { results: mine } = await env.DB.prepare(`SELECT event_id FROM career_results WHERE steam_id = ? AND event_id IN
    (SELECT value FROM json_each(?))`).bind(sid, JSON.stringify(rounds.map((r) => r.event_id))).all();
  const inCareer = new Set(mine.map((r) => r.event_id));
  for (const round of rounds) {
    if (round.champ !== d.champ && !inCareer.has(round.event_id)) continue;
    const ev = evs.find((e) => e.id === round.event_id);
    const entry = entries.find((e) => e && e.event_id === round.event_id) || null;
    if (round.kind === 'side' && !sideCars.has(round.tier)) sideCars.set(round.tier, await eventCarOf(env, d, round));
    const car = round.kind === 'side' ? sideCars.get(round.tier) : race;
    const costs = startCosts(round, d, car, round.event_id);
    const due = costs.reduce((a, x) => a + x.amount, 0);
    const paid = inCareer.has(round.event_id);
    const fits = car && ev && (ev.car ? carName(car.car) === ev.car : (ev.car_classes ? JSON.parse(ev.car_classes) : [ev.car_class]).includes((carByName(car.car) || {}).cls));
    const why = paid || entry ? null : !car ? noCarWhy(round)
      : !fits ? `your career car, the ${carName(car.car)}, is not one of this event's` : m.spendable < due
        ? `not enough money: the start costs ${eur(due)}, you have ${eur(Math.max(0, m.spendable))} to spend` : null;
    const perMin = serviceRate(round.tier, d.crew);
    const left = m.spendable - (paid || entry ? 0 : due);
    out.set(round.event_id, {
      budget: { kind: 'career', team: m.team ? { id: m.team.id, name: (teamDef(m.team.key) || {}).name || m.team.key } : null, balance: m.spendable, money: m.money,
        teamLeft: m.team ? m.team.left : 0, fee: due, perMin, minutes: Math.max(0, Math.min(ECON.serviceMaxMin, Math.floor(left / perMin))),
        paid, canEnter: !why, why },
      career: { carId: car ? car.car : null, car: car ? carName(car.car) : null, careerCarId: car ? car.id : null,
        condition: car ? parse(car.condition, {}) : {}, crew: d.crew, insured: !!d.insured,
        side: round.kind === 'side' ? round.side : null,
        champ: d.champ, no: round.kind === 'round' ? round.no : null, finale: round.kind === 'round' && isFinale(round.no) },
    });
  }
  return out;
}
