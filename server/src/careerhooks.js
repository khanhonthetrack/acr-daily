// CAREER's money and its hooks in an event (docs/career.md): src/leaguesapi.js calls these as a career driver starts
// a career round (or an off week's side event), finishes a stage, retires and leaves a Service Park, and asks what the app
// shows with each event (its budget: the money the driver has to spend, a minute of service). No import of
// leaguesapi.js here (it imports this); src/career.js has the cron and the API.
//
// The money is a ledger (career_ledger): a driver's money is the sum of their rows; each row's `ref` makes it once
// ('service:123:0'). A rally costs its repairs only (the entry is the sponsor's): the Service Park's minutes, the garage's
// work, the truck after a retirement. Nobody goes below zero: a bill takes what there is (billStmt), and a car its driver
// can't pay for is patched up for free as a rally starts (careerdata.js patchUp).

import { carByName, CARS } from './cars.js';
import { CARD_WORTH, CAREER, carTier, champOf, ECON, isFinale, patchUp, PRESEASON, recoveryOf, rentPrice, repairTier, seasonAt, serviceRate } from './careerdata.js';
import { beforeStart } from './careersponsor.js';
import { lendStmts, preseasonCarOf } from './careerpreseason.js';
import { shakedownOf, ssName } from './leagues.js';
import { leftOf, onceStmt, perksOf, perksStmt, useStmts, withCards } from './careerperks.js';
import { askAll } from './dbmeter.js';

export const epochOf = (env) => (env && Number(env.CAREER_EPOCH)) || CAREER.epoch;
export const seasonNow = (env, now) => seasonAt(now, epochOf(env));
export const tierOfChamp = (key) => (champOf(key) || {}).tier || 'rookie';
const parse = (s, d = null) => { try { return s ? JSON.parse(s) : d; } catch { return d; } };
export const eur = (n) => `€${Math.round(n).toLocaleString('en')}`;
export const carName = (id) => (CARS.find((c) => c.id === id) || {}).name || id;

const driverStmt = (env, sid) => env.DB.prepare('SELECT * FROM career_drivers WHERE steam_id = ?').bind(sid);
export const driverOf = (env, sid) => driverStmt(env, sid).first();
export const carOf = (env, id) => (id ? env.DB.prepare('SELECT * FROM career_cars WHERE id = ? AND gone IS NULL').bind(id).first() : null);
/** A driver's active car, if it is still theirs and not up for auction. */
export const raceCarOf = async (env, d) => { const c = await carOf(env, d.car_id); return c && c.steam_id === d.steam_id && !c.listed ? c : null; };
/** The car a driver drives in a career event: a championship rally, their active car; an off week's side event, the
 *  historic car drawn for it (ev.car: careerdata.js sideCars), theirs or else borrowed, not up for auction; or null. */
export async function eventCarOf(env, d, round, ev) {
  if (!round || round.kind !== 'side') return raceCarOf(env, d);
  const want = (carByName(ev && ev.car) || {}).id;
  return want ? env.DB.prepare(`SELECT * FROM career_cars WHERE steam_id = ? AND car = ? AND gone IS NULL AND listed IS NULL
    ORDER BY source = 'rent', bought DESC, id DESC LIMIT 1`).bind(d.steam_id, want).first() : null;
}
/** Why a driver has no car for a career event (the app's and the start's words). */
export const noCarWhy = (round, ev) => (round && round.kind === 'side'
  ? `this event is driven in the ${(ev && ev.car) || 'historic car drawn for it'}: borrow one on its card (CAREER > NEXT RALLY) or use your own`
  : 'you need a car for your championship first (CAREER > GARAGE)');

/** {money, held (by their top bids at the auction house: src/careerauction.js), spendable (money - held)} */
export const moneyOf = async (env, sid) => moneyIn(await moneyStmt(env, sid).first());
const moneyStmt = (env, sid) => env.DB.prepare(`SELECT (SELECT COALESCE(SUM(amount), 0) FROM career_ledger WHERE steam_id = ?1) AS m,
    (SELECT COALESCE(SUM(top), 0) FROM career_auctions WHERE top_sid = ?1 AND state = 'open') AS h`).bind(sid);
function moneyIn(r) {
  const money = r ? r.m : 0, held = r ? r.h : 0;
  return { money, held, spendable: Math.max(0, money - held) };
}

/** What a driver can spend, in a statement (`p`: where their Steam id is bound): the money less their top bids. A purchase asks it
 *  again in the statement that makes it, so two sent at once (a double click) are never both paid with the same money
 *  (found by a run of random careers, 17 Dec 2026: -€33,630 after two cars bought together). */
export const freeSql = (p) => `((SELECT COALESCE(SUM(amount), 0) FROM career_ledger WHERE steam_id = ${p})
    - (SELECT COALESCE(SUM(top), 0) FROM career_auctions WHERE top_sid = ${p} AND state = 'open'))`;

const ledgerStmt = (env, sid, season, kind, amount, ref, eventId, note, now) => env.DB.prepare(`INSERT OR IGNORE
  INTO career_ledger (steam_id, season, kind, amount, event_id, ref, note, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?)`)
  .bind(sid, season, kind, Math.round(amount), eventId || null, ref || null, note || null, now);
/** Money in (a prize, a bonus): the statement. */
export const payStmt = (env, sid, season, kind, amount, ref, eventId, note, now) => ledgerStmt(env, sid, season, kind, Math.abs(amount), ref, eventId, note, now);
/** Money out, checked to be there before (a car, a garage bill). */
export const costStmt = (env, sid, season, kind, amount, ref, eventId, note, now) => ledgerStmt(env, sid, season, kind, -Math.abs(amount), ref, eventId, note, now);
/** A bill that comes whether the driver can pay or not (the Service Park's minutes, the truck): what there is of it, never
 *  below zero nor out of their bids. Its row is made all the same (€0), so it isn't asked for again. */
export const billStmt = (env, sid, season, kind, amount, ref, eventId, note, now) => env.DB.prepare(`INSERT OR IGNORE
  INTO career_ledger (steam_id, season, kind, amount, event_id, ref, note, created)
  SELECT ?1, ?2, ?3, 0 - MIN(?4, MAX(0, (SELECT COALESCE(SUM(amount), 0) FROM career_ledger WHERE steam_id = ?1)
    - (SELECT COALESCE(SUM(top), 0) FROM career_auctions WHERE top_sid = ?1 AND state = 'open'))), ?5, ?6, ?7, ?8`)
  .bind(sid, season, kind, Math.round(amount), eventId || null, ref || null, note || null, now);
/** The recovery truck of a retirement, once an event: less a card for it (careerperks.js), what there is of it. */
export const truckStmts = (env, sid, season, amount, eventId, now) => {
  const ref = `recovery:${eventId}`;
  return [onceStmt(env, sid, 'truck', ref, now), env.DB.prepare(`INSERT OR IGNORE INTO career_ledger (steam_id, season, kind, amount, event_id, ref, note, created)
    SELECT ?1, ?2, 'recovery', 0 - MIN(MAX(0, ?3 - CASE WHEN EXISTS (SELECT 1 FROM career_perks WHERE steam_id = ?1 AND kind = 'truck' AND ref = ?5) THEN ?7 ELSE 0 END), MAX(0, (SELECT COALESCE(SUM(amount), 0) FROM career_ledger WHERE steam_id = ?1)
        - (SELECT COALESCE(SUM(top), 0) FROM career_auctions WHERE top_sid = ?1 AND state = 'open'))), ?4, ?5, NULL, ?6`)
    .bind(sid, season, Math.round(amount), eventId, ref, now, CARD_WORTH.truck)];
};
export const newsStmt = (env, sid, kind, text, now, amount = null) => env.DB.prepare(
  'INSERT INTO career_news (steam_id, at, kind, text, amount) VALUES (?, ?, ?, ?, ?)').bind(sid, now, kind, text, amount);

/** The preseason's money for finishing, paid as its last stage's time comes in (the user, 24 Dec 2026: "everyone who
 *  finishes the rally warm up should get the finishing money immediately"); its bonuses by place wait for the close
 *  (src/career.js settleRound, whose own `finish:` row is then this one: paid once). For one driver (careerStage), or
 *  everyone finished and not paid yet (the cron: finished by the stewards, or before this). -> the statements */
export const finishPayStmts = (env, now, sid = null) => {
  const due = `FROM career_rounds x JOIN league_entries e ON e.event_id = x.event_id
    JOIN career_results r ON r.event_id = e.event_id AND r.steam_id = e.steam_id
    WHERE x.kind = 'preseason' AND x.settled IS NULL AND e.status = 'finished' AND e.dsq IS NULL AND (?1 IS NULL OR e.steam_id = ?1)
      AND NOT EXISTS (SELECT 1 FROM career_ledger l WHERE l.steam_id = e.steam_id AND l.ref = 'finish:' || x.event_id)`;
  return [
    env.DB.prepare(`INSERT INTO career_news (steam_id, at, kind, text, amount) SELECT e.steam_id, ?2, 'preseason', ?3, ?4 ${due}`)
      .bind(sid, now, `You finished the ${PRESEASON.name}: here is your money for finishing. The bonuses for your place and the Power Stage come when it closes`, PRESEASON.pay.finish),
    env.DB.prepare(`INSERT OR IGNORE INTO career_ledger (steam_id, season, kind, amount, event_id, ref, note, created)
      SELECT e.steam_id, x.season, 'finish', ?3, x.event_id, 'finish:' || x.event_id, ?4, ?2 ${due}`)
      .bind(sid, now, PRESEASON.pay.finish, `${PRESEASON.name}, finished`),
  ];
};

/** A career round's or side event's row (career_rounds), or null. */
export const roundOf = (env, eventId) => env.DB.prepare('SELECT * FROM career_rounds WHERE event_id = ?').bind(eventId).first();

/** What an event costs as it starts: a historic car borrowed for an off week's side event (rentPrice); else nothing (the
 *  entry is the sponsor's). */
export const startCost = (round, car) => (round.kind === 'side' && car && car.source === 'rent' ? rentPrice(car.car, round.tier) : 0);

/** Is this event a career event? -> {d (null: no career), round, car (their active car, or null)} or null (not a career
 *  round or side event). */
async function careerCase(env, ev, sid) {
  const round = await roundOf(env, ev.id);
  if (!round) return null;
  const d = await driverOf(env, sid);
  if (!d) return { d: null, round, car: null };
  return { d, round, car: await eventCarOf(env, d, round, ev) };
}

/** Why this driver can't start a championship rally or side event in this car, or null. c: careerCase's; car: cars.js's. */
function refusalOf({ d, round, car: mine }, ev, car) {
  if (round.champ !== d.champ) return `you race in the ${(champOf(d.champ) || {}).name || d.champ} now, not in this championship`;
  if (!mine || !car || mine.car !== car.id) {
    return mine ? `a career event is driven in your career car: the ${carName(mine.car)}` : noCarWhy(round, ev);
  }
  return null;
}
const NO_CAREER = 'career rallies are for career drivers: open the CAREER page once';

/** The shakedown of a career round starting, or skipped (the user, 26 Dec 2026: "The shakedown is free ... no damage
 *  carries"): the checks alone. Nothing is made, paid or kept (no result row: careerStage, careerWreck, careerDnf and the
 *  settlement leave it alone, the car can still be changed or repaired); the career's start is SS1's (careerStart).
 *  -> as careerStart's. */
export async function careerShakedown(env, ev, sid, car) {
  const c = await careerCase(env, ev, sid);
  if (!c) return null;
  const why = c.d ? refusalOf(c, ev, car) : NO_CAREER;
  return why ? { refuse: why } : { ok: true };
}

/** SS1 of a career round (or a side event) starting: the checks, the round's goals (and a sponsor, if none was picked:
 *  src/careersponsor.js), the free patch-up of a car its driver can't pay for. -> null (not a career event: nothing to
 *  do), {refuse: why} (no start), {ok: true} (its result row made). car: cars.js's. */
export async function careerStart(env, ev, sid, car, now) {
  const c = await careerCase(env, ev, sid);
  if (!c) return null;
  const { d, round } = c;
  if (!d) return { refuse: NO_CAREER };
  if (round.kind === 'preseason') {                    // (every career driver, in the car lent for it: src/careerpreseason.js)
    if (!car || car.id !== PRESEASON.car) return { refuse: `the ${PRESEASON.name} is driven in the ${carName(PRESEASON.car)} the career lends you` };
    if (await env.DB.prepare('SELECT 1 AS x FROM career_results WHERE event_id = ? AND steam_id = ?').bind(ev.id, sid).first()) return { ok: true };
    await env.DB.batch([...lendStmts(env, sid, ev.id, d.champ, now),
      newsStmt(env, sid, 'garage', `The career lent you a ${carName(PRESEASON.car)} for the ${PRESEASON.name}: repairs are free`, now)]);
    return { ok: true };
  }
  const why = refusalOf(c, ev, car);
  if (why) return { refuse: why };
  const begun = await env.DB.prepare('SELECT 1 AS x FROM career_results WHERE event_id = ? AND steam_id = ?').bind(ev.id, sid).first();
  const perks = begun ? [] : await perksOf(env, sid), rent = begun ? 0 : startCost(round, c.car);
  const free = rent > 0 && leftOf(perks, 'borrow') > 0, due = free ? Math.max(0, rent - CARD_WORTH.borrow) : rent;   // (a card: so much off, once)
  if (due && (await moneyOf(env, sid)).spendable < due) {
    return { refuse: `borrowing the ${carName(c.car.car)} for this event costs ${eur(due)}: you don't have it` };
  }
  if (round.kind === 'round') await beforeStart(env, d, round, now);
  const patched = begun ? null : patchUp(parse(c.car.condition, {}), (await moneyOf(env, sid)).spendable - due, repairTier(c.car, tierOfChamp(d.champ)), (x) => withCards(perks, 'garage', x).pay);
  await env.DB.batch([
    ...(free ? [onceStmt(env, sid, 'borrow', `rent:${ev.id}`, now)] : []),
    ...(rent ? [costStmt(env, sid, seasonAt(now, epochOf(env)).index, 'rent', due, `rent:${ev.id}`, ev.id, carName(c.car.car), now)] : []),
    ...(patched ? [env.DB.prepare('UPDATE career_cars SET condition = ? WHERE id = ?').bind(JSON.stringify(patched), c.car.id),
      newsStmt(env, sid, 'garage', `The mechanics repaired your ${carName(c.car.car)} for free, enough to start`, now)] : []),
    env.DB.prepare(`UPDATE career_cars SET rounds = rounds + 1 WHERE id = ? AND NOT EXISTS
      (SELECT 1 FROM career_results WHERE event_id = ? AND steam_id = ?)`).bind(c.car.id, ev.id, sid),
    env.DB.prepare(`INSERT OR IGNORE INTO career_results (event_id, steam_id, car_id, champ, started) VALUES (?, ?, ?, ?, ?)`)
      .bind(ev.id, sid, c.car.id, d.champ, now),
  ]);
  return { ok: true };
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
 *  live reading is done with. finished: it was the event's last (the preseason pays its finish now). -> the statements, for
 *  the batch with the stage's time: written after it, a refusal between the two lost the damage and the km for
 *  good (the same stage sent again was refused: 1 Jan 2027). */
export async function careerStage(env, ev, sid, dmgJson, lengthM, finished = false, now = Date.now()) {
  const car = await resultCar(env, ev.id, sid);
  if (!car) return [];
  const parts = partsOf(dmgJson);
  return [
    env.DB.prepare('UPDATE career_cars SET condition = COALESCE(?, condition), km = km + ? WHERE id = ?')
      .bind(parts ? JSON.stringify(parts) : null, Math.max(0, (lengthM || 0) / 1000), car.id),
    env.DB.prepare('UPDATE career_results SET wreck = NULL WHERE event_id = ? AND steam_id = ?').bind(ev.id, sid),
    ...(finished ? finishPayStmts(env, now, sid) : []),
  ];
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
  await env.DB.batch([
    env.DB.prepare('UPDATE career_cars SET condition = COALESCE(?, condition) WHERE id = ?').bind(parts ? JSON.stringify(parts) : null, car.id),
    env.DB.prepare('UPDATE career_results SET wreck = NULL WHERE event_id = ? AND steam_id = ?').bind(ev.id, sid),   // (used)
    // (the preseason's truck is free, as its repairs)
    ...(round && round.kind === 'preseason' ? [] : truckStmts(env, sid, seasonAt(now, epochOf(env)).index, recoveryOf(round.tier), ev.id, now)),
  ]);
}

/** A superrally (leaguesapi.js 'superrally') in a career event: the car as the retirement left it (careerDnf kept it),
 *  to go on at the Service Park the driver rejoins at, where its repairs are paid by the minute. -> null (not a career
 *  event for this driver) or {parts: {part: life}, stmts: its news}. */
export async function careerSuperrally(env, ev, sid, at, now) {
  const car = await resultCar(env, ev.id, sid);
  if (!car) return null;
  const parts = parse(car.condition, {}) || {};
  return { parts, stmts: [newsStmt(env, sid, 'rally', `${ev.name}: rejoined at ${ssName(parse(ev.stages, []), at)} (superrally)`, now)] };
}

/** POST /api/events/:id/repairs {no, seconds} of a career event: the Service Park's minutes paid. -> null (not a career
 *  event for this driver: a league's team budget, src/teambudget.js) or {charged, budget}. */
export async function careerRepairs(env, ev, entry, b, nStages, now) {
  const res = await env.DB.prepare('SELECT 1 AS x FROM career_results WHERE event_id = ? AND steam_id = ?').bind(ev.id, entry.steam_id).first();
  if (!res) return null;
  const round = await roundOf(env, ev.id);
  const d = await driverOf(env, entry.steam_id);
  if (!round || !d) return null;
  const no = Math.round(+b.no), seconds = Math.round(+b.seconds);
  if (!(no >= 0 && no < nStages) || !(seconds >= 0 && seconds <= 4 * 3600)) return { error: 'which stage, how long?' };
  if (round.kind === 'preseason') {                    // (free: the career's car, the career's mechanics)
    const one = await careerForEvents(env, d.steam_id, [ev], [entry], now);
    return { charged: 0, budget: (one.get(ev.id) || {}).budget || null };
  }
  // the driver's cards first (their seconds are at Rookie's rate: `dear` of them for one of this tier's), the rest at the tier's rate; once a park (the ref)
  const ref = `service:${ev.id}:${no}`;
  const dear = serviceRate(round.tier) / CARD_WORTH.service;
  const free = withCards(await perksOf(env, d.steam_id), 'service', seconds * dear);
  const charged = Math.round(free.pay * CARD_WORTH.service / 60), freeS = free.off / dear;
  if (seconds > 0) {
    await env.DB.batch([...useStmts(env, d.steam_id, free.uses, now, ref),
      billStmt(env, d.steam_id, seasonAt(now, epochOf(env)).index, 'service', charged, ref, ev.id,
        `${ssName(parse(ev.stages, []), no)}, ${Math.round(seconds / 6) / 10} min${free.off ? ` (${Math.round(freeS / 6) / 10} free)` : ''}`, now)]);
  }
  const one = await careerForEvents(env, d.steam_id, [ev], [entry], now);
  return { charged, budget: (one.get(ev.id) || {}).budget || null };
}

/** What the app gets with each career event of a driver: Map eventId -> {budget, career}. budget is the shape of
 *  src/teambudget.js budgetForApp (the app's own: the money to spend, no entry, a minute of service), kind 'career',
 *  in €; career: {carId, car, careerCarId, condition: {part: life} (the damage the car starts with: patched up when its
 *  driver can't pay), side, champ, no, finale}. evs: rows of league_events; entries: the driver's league_entries of them. */
export async function careerForEvents(env, sid, evs, entries, now) {
  const { careerRounds, ...rest } = careerAsks(env, sid, evs.map((e) => e.id));
  const rounds = evs.length ? (await careerRounds.all()).results : [];          // (few events are the career's: no more asked of the others)
  return rounds.length ? careerIn({ careerRounds: rounds, ...await askAll(env, rest) }, sid, evs, entries) : new Map();
}
/** Its questions (dbmeter.js askAll), none of them needing another's answer, and the answers read: for who asks them with others (GET /api/me/events:
 *  one after the other they were half of its calls, 1 Jan 2027). Each career event's car is picked as raceCarOf and eventCarOf do. */
export const careerAsks = (env, sid, ids) => ({
  careerRounds: env.DB.prepare('SELECT * FROM career_rounds WHERE event_id IN (SELECT value FROM json_each(?))').bind(JSON.stringify(ids)),
  careerDriver: driverStmt(env, sid),
  careerCars: env.DB.prepare(`SELECT * FROM career_cars WHERE steam_id = ? AND gone IS NULL ORDER BY source = 'rent', bought DESC, id DESC`).bind(sid),
  careerMoney: moneyStmt(env, sid),
  careerPerks: perksStmt(env, sid),
  // (the events under way, each with the car lent for the preseason's)
  careerResults: env.DB.prepare(`SELECT r.event_id, c.* FROM career_results r LEFT JOIN career_cars c ON c.id = r.car_id AND c.source = 'preseason'
    WHERE r.steam_id = ? AND r.event_id IN (SELECT value FROM json_each(?))`).bind(sid, JSON.stringify(ids)),
});
export function careerIn({ careerRounds: rounds, careerDriver: [d], careerCars: cars, careerMoney, careerPerks: perks, careerResults }, sid, evs, entries) {
  const out = new Map();
  if (!d) return out;
  const race = cars.find((c) => c.id === d.car_id && !c.listed) || null;
  const m = moneyIn(careerMoney[0]);
  const cardMin = leftOf(perks, 'service') / 60, garage = (x) => withCards(perks, 'garage', x).pay;
  const inCareer = new Map(careerResults.map((r) => [r.event_id, r]));
  for (const round of rounds) {
    const started = inCareer.has(round.event_id);
    const ev = evs.find((e) => e.id === round.event_id);
    const entry = entries.find((e) => e && e.event_id === round.event_id) || null;
    if (round.kind === 'preseason') {                  // (everyone's, in the car lent for it; repairs free: perMin 0)
      const car = preseasonCarOf(inCareer.get(round.event_id), sid);
      out.set(round.event_id, {
        budget: { kind: 'career', team: null, balance: m.spendable, money: m.money, fee: 0, perMin: 0, freeMin: 0,
          minutes: ECON.serviceMaxMin, paid: started, canEnter: true, why: null, free: true },
        career: { carId: car.car, car: carName(car.car), careerCarId: car.id, condition: parse(car.condition, {}) || {},
          side: null, preseason: true, champ: d.champ, no: null, finale: false },
      });
      continue;
    }
    if (round.champ !== d.champ && !started) continue;
    const drawn = round.kind === 'side' ? (carByName(ev && ev.car) || {}).id : null;
    const car = round.kind === 'side' ? cars.find((c) => c.car === drawn && c.listed == null) || null : race;
    const condition = car ? parse(car.condition, {}) : {};
    const fits = car && ev && (ev.car ? carName(car.car) === ev.car : (ev.car_classes ? JSON.parse(ev.car_classes) : [ev.car_class]).includes((carByName(car.car) || {}).cls));
    // (an entry with only the shakedown behind it: the rally starts at SS1, in the car they have then)
    const begun = started || (!!entry && !shakedownOf(parse(ev && ev.stages, [])));
    const due = begun ? 0 : Math.max(0, startCost(round, car) - (leftOf(perks, 'borrow') ? CARD_WORTH.borrow : 0));
    const why = begun ? null : !car ? noCarWhy(round, ev)
      : !fits ? `your career car, the ${carName(car.car)}, is not one of this event's`
        : due > m.spendable ? `borrowing the ${carName(car.car)} costs ${eur(due)}: you don't have it` : null;
    const perMin = serviceRate(round.tier), freeMin = Math.floor(cardMin * CARD_WORTH.service / perMin);
    out.set(round.event_id, {
      budget: { kind: 'career', team: null, balance: m.spendable, money: m.money, fee: due, perMin, freeMin,
        minutes: Math.min(ECON.serviceMaxMin, freeMin + Math.max(0, Math.floor((m.spendable - due) / perMin))), paid: started, canEnter: !why, why },
      career: { carId: car ? car.car : null, car: car ? carName(car.car) : null, careerCarId: car ? car.id : null,
        condition: (car && !started && patchUp(condition, m.spendable, repairTier(car, tierOfChamp(d.champ)), garage)) || condition,
        side: round.kind === 'side' ? round.side : null,
        champ: d.champ, no: round.kind === 'round' ? round.no : null, finale: round.kind === 'round' && isFinale(round.no) },
    });
  }
  return out;
}
