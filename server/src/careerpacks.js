// ROAD TO PRO's STORE (docs/career.md): bronze, silver and gold packs, bought with the career's euros and opened at once
// (the user, 17 Dec 2026: "Each pack may contain some form of (broken potentially) random car, some repair discounts, some
// other discount, some better contract, you name it. Its for fun"). The packs, the cards and the odds are careerdata.js
// PACKS, CARDS and PACK_CARS; the odds are shown on the pack. What a card does, and how it is used up: src/careerperks.js.
//
// The cards are drawn here, on the server, as the pack is paid for (one batch: the money, the pack, its cards and its car,
// or nothing), from real randomness: nothing a driver does or reads tells what is next. No limit on them, and no car needed
// first (the user, 17 Dec 2026: "One may not have enough money to buy a car").

import { CARS } from './cars.js';
import { CARDS, carFitsChamp, carRating, carsOfChamp, carTier, GRADES, guidePrice, PACK_CARS, PACKS, AUCTION, repairQuote, seasonAt,
  TIERS, weekIndex, worthOfCard } from './careerdata.js';
import { carName, epochOf, eur, newsStmt, tierOfChamp } from './careerhooks.js';
import { loanBackStmts } from './careerauction.js';

/** A number in [0, 1) nobody can foresee. */
export function chance() {
  const a = new Uint32Array(1);
  crypto.getRandomValues(a);
  return a[0] / 4294967296;
}
/** One of {key: weight}'s keys. */
function pickOf(weights, rand) {
  const ks = Object.keys(weights);
  let r = rand() * ks.reduce((a, k) => a + weights[k], 0);
  for (const k of ks) { r -= weights[k]; if (r < 0) return k; }
  return ks[ks.length - 1];
}
const between = (rand, lo, hi) => Math.round(lo + (hi - lo) * rand());

/** A pack's car: {kind: 'car', grade, up (tiers above Rookie), car, state, condition, rounds, km, origin, batchBack}. */
export function drawCar(rand = chance) {
  const ti = +pickOf(PACK_CARS.tier, rand), up = ti;
  const pool = carsOfChamp(`${TIERS[ti].id}-${rand() < 0.5 ? 'm' : 'h'}`).map((x) => x.id);   // (its championship's cars, or its historic class's)
  const car = pool[Math.floor(rand() * pool.length)], state = pickOf(PACK_CARS.state, rand);
  const grade = up > 0 || state === 'works' || (state === 'new' && !up) ? 'epic' : state === 'wreck' ? 'common' : 'rare';
  if (state === 'new') return { kind: 'car', grade, up, car, state, condition: {}, rounds: 0, km: 0, origin: 'dealer', batchBack: 0 };
  const life = { wreck: [3, 40], worn: [45, 85], good: [85, 99], works: [92, 100] }[state];
  const condition = Object.fromEntries(['Engine', 'GearBox', 'Radiator'].map((p) => [p, between(rand, ...life)]).filter(([, v]) => v < 100));
  return { kind: 'car', grade, up, car, state, condition,
    rounds: between(rand, ...PACK_CARS.rounds), km: between(rand, 400, 4200), origin: state === 'works' ? 'works' : 'house', batchBack: 1 + Math.floor(rand() * 3) };
}
/** A card of a grade: {kind, grade, pct, left, amount}. */
export const drawCard = (grade, rand = chance) => ({ grade, ...CARDS[grade][Math.floor(rand() * CARDS[grade].length)] });
/** A pack's cards, the car last (what the opening builds up to). The same odds whoever opens it. */
export function drawPack(key, rand = chance) {
  const p = PACKS.find((x) => x.key === key);
  const car = rand() < p.car ? drawCar(rand) : null;
  const grades = Array.from({ length: p.cards - (car ? 1 : 0) }, () => pickOf(p.odds, rand));
  if (p.sure && !grades.some((g) => GRADES.indexOf(g) >= GRADES.indexOf(p.sure))) grades[grades.length - 1] = p.sure;
  grades.sort((a, b) => GRADES.indexOf(a) - GRADES.indexOf(b));
  return [...grades.map((g) => drawCard(g, rand)), ...(car ? [car] : [])];
}

const hundred = (x) => Math.round(x / 100) * 100;
/** A card as it is shown: with a car's name, class, rating, guide price, the house's price at once and the bill to mend it. */
function cardOut(c) {
  if (c.kind !== 'car') return { ...c, ...worthOfCard(c) };
  const guide = guidePrice({ car: c.car, condition: c.condition, rounds: c.rounds, origin: c.origin });
  return { ...c, name: carName(c.car), cls: (CARS.find((x) => x.id === c.car) || {}).cls || null, tier: carTier(c.car), rating: carRating(c.car, c.condition), guide, house: hundred(guide * AUCTION.houseShare), bill: repairQuote(c.condition, null, carTier(c.car)).total };
}

/** POST /api/career/pack {pack}: a pack paid for and opened. driving: in a rally now. -> {ok, id} or {error, status}. */
export async function buyPack(env, d, b, now, driving, rand = chance) {
  const sid = d.steam_id, p = PACKS.find((x) => x.key === String(b.pack || ''));
  if (!p) return { error: 'no such pack', status: 404 };
  const price = p.price, season = seasonAt(now, epochOf(env)).index, week = weekIndex(now, epochOf(env));
  const [{ results: [w] }, { results: [m] }] = await env.DB.batch([
    env.DB.prepare('SELECT COUNT(*) AS n FROM career_packs WHERE steam_id = ? AND week = ?').bind(sid, week),
    env.DB.prepare(`SELECT (SELECT COALESCE(SUM(amount), 0) FROM career_ledger WHERE steam_id = ?1)
      - (SELECT COALESCE(SUM(top), 0) FROM career_auctions WHERE top_sid = ?1 AND state = 'open') AS free`).bind(sid)]);
  if (m.free < price) return { error: `not enough money: the pack is ${eur(price)}, you have ${eur(Math.max(0, m.free))}`, status: 402 };
  const cards = drawPack(p.key, rand);
  const ref = `pack:${week}:${w.n + 1}`, note = `${p.name} pack`;
  const cash = cards.filter((c) => c.kind === 'cash').reduce((a, c) => a + c.amount, 0);
  const car = cards.find((c) => c.kind === 'car');
  // (the pack's row first: two opened at once can't both be number n of the week (its key), and its price is NULL, which
  // the row refuses, when the money went meanwhile: the whole batch is undone, nothing paid, nothing drawn)
  const stmts = [env.DB.prepare(`INSERT INTO career_packs (steam_id, pack, season, week, no, price, cards, opened)
      SELECT ?1, ?2, ?3, ?4, ?5, CASE WHEN (SELECT COALESCE(SUM(amount), 0) FROM career_ledger WHERE steam_id = ?1)
        - (SELECT COALESCE(SUM(top), 0) FROM career_auctions WHERE top_sid = ?1 AND state = 'open') >= ?6 THEN ?6 END, ?7, ?8`)
    .bind(sid, p.key, season, week, w.n + 1, price, JSON.stringify(cards), now),
  ledger(env, sid, season, 'pack', -price, ref, note, now)];
  if (cash) stmts.push(ledger(env, sid, season, 'packcash', cash, `${ref}:cash`, note, now));
  for (const c of cards) {
    if (c.kind === 'cash' || c.kind === 'car') continue;
    stmts.push(env.DB.prepare('INSERT INTO career_perks (steam_id, kind, grade, pct, full, left, created) VALUES (?1, ?2, ?3, ?4, ?5, ?5, ?6)')
      .bind(sid, c.kind, c.grade, c.pct || 100, c.kind === 'service' ? c.left * 60 : c.left, now));
  }
  if (car) {
    // (one that races in their championship: the sponsor's loan car goes back, as when they buy one)
    const races = !driving && carFitsChamp(car.car, d.champ);
    if (races) stmts.push(...loanBackStmts(env, sid, now));
    stmts.push(env.DB.prepare(`INSERT INTO career_cars (steam_id, car, source, paid, condition, km, rounds, bought, batch, origin) VALUES (?, ?, 'pack', 0, ?, ?, ?, ?, ?, ?)`)
      .bind(sid, car.car, JSON.stringify(car.condition), car.km, car.rounds, now, season - car.batchBack, car.origin));
    if (races) {                                         // (the active car, if they have none now)
      stmts.push(env.DB.prepare('UPDATE career_drivers SET car_id = last_insert_rowid(), updated = ? WHERE steam_id = ? AND car_id IS NULL').bind(now, sid));
    }
  }
  stmts.push(newsStmt(env, sid, 'store', `Opened a ${note}: ${cards.map(cardWords).join('; ')}`, now, -price));
  try {
    const r = await env.DB.batch(stmts);
    return { ok: true, id: r[0].meta.last_row_id };
  } catch (e) {
    if (/UNIQUE|NOT NULL|constraint/i.test(String(e && e.message || e))) return { error: 'something changed, try again', status: 409 };
    throw e;
  }
}
const ledger = (env, sid, season, kind, amount, ref, note, now) => env.DB.prepare(`INSERT INTO career_ledger (steam_id, season, kind, amount, ref, note, created)
  VALUES (?, ?, ?, ?, ?, ?, ?)`).bind(sid, season, kind, amount, ref, note, now);

const STATE_WORDS = { new: 'new', wreck: 'a wreck', worn: 'worn', good: 'in good shape', works: 'ex-works' };
/** A card in a few words (the news). */
export function cardWords(c) {
  if (c.kind === 'cash') return `${eur(c.amount)} in cash`;
  if (c.kind === 'car') return `a ${carName(c.car)} (${STATE_WORDS[c.state]})`;
  if (c.kind === 'garage') return `${c.pct} % off garage repairs (up to ${eur(c.left)})`;
  if (c.kind === 'dealer') return `${c.pct} % off a new car (up to ${eur(c.left)})`;
  const w = worthOfCard(c);
  if (c.kind === 'service') return `${eur(w.save)} off the Service Park`;
  if (c.kind === 'truck') return `${eur(w.each)} off ${c.left === 1 ? 'a recovery truck' : `each of ${c.left} recovery trucks`}`;
  if (c.kind === 'borrow') return `${eur(w.each)} off borrowing a historic car, ${c.left === 1 ? 'once' : `${c.left} times`}`;
  return `the sponsor's pay +${c.pct} % for ${c.left === 1 ? 'a rally' : `${c.left} rallies`} (up to ${eur(w.each)} each)`;
}

/** The packs' rules as everyone sees them: each pack's price, its cards and the odds. (cars.tier by the driver's tier: the
 *  same for each, the shape the first test builds of 0.2.26 read.) */
export const packsOut = () => ({ grades: GRADES, packs: PACKS,
  cards: Object.fromEntries(Object.entries(CARDS).map(([g, cs]) => [g, cs.map((c) => ({ ...c, ...worthOfCard(c) }))])),
  cars: { ...PACK_CARS, tier: Object.fromEntries(TIERS.map((t) => [t.id, PACK_CARS.tier])) } });

/** A driver's last pack: the statement. */
export const lastPackStmt = (env, sid) => env.DB.prepare('SELECT id, pack, price, cards, opened FROM career_packs WHERE steam_id = ? ORDER BY id DESC LIMIT 1').bind(sid);
/** The store as a driver sees it: {packs: [{key, name, price}], perks (the cards in hand), last (the pack opened last,
 *  its cards)}. last: its row (lastPackStmt) or undefined. */
export function storeOut(d, perks, last) {
  return {
    packs: PACKS.map((p) => ({ key: p.key, name: p.name, price: p.price })), tier: tierOfChamp(d.champ),
    perks: perks.map((p) => ({ id: p.id, kind: p.kind, grade: p.grade, pct: p.pct, left: p.kind === 'service' ? Math.floor(p.left / 60) : p.left,
      full: p.kind === 'service' ? p.full / 60 : p.full })).filter((p) => p.left > 0).map((p) => ({ ...p, ...worthOfCard(p) })),
    last: last ? { id: last.id, pack: last.pack, price: last.price, at: last.opened, cards: JSON.parse(last.cards).map(cardOut) } : null,
  };
}
