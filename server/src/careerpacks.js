// ROAD TO PRO's STORE (docs/career.md): bronze, silver and gold packs, bought with the career's euros and opened at once
// (the user, 17 Dec 2026: "Each pack may contain some form of (broken potentially) random car, some repair discounts, some
// other discount, some better contract, you name it. Its for fun"). The packs, the cards and the odds are careerdata.js
// PACKS, CARDS and PACK_CARS; the odds are shown on the pack. What a card does, and how it is used up: src/careerperks.js.
//
// The cards are drawn here, on the server, as the pack is paid for (one batch: the money, the pack, its cards and its car,
// or nothing), from real randomness: nothing a driver does or reads tells what is next. A few packs a week
// (PACK_WEEK), and only with a car of one's own for the championship: the start money is for a car first.

import { CARDS, carFitsChamp, carTier, carsOfTier, GRADES, guidePrice, PACK_CARS, PACK_WEEK, PACKS, AUCTION, repairQuote, seasonAt, tierIndex,
  tierOf, TIERS, weekIndex } from './careerdata.js';
import { carName, epochOf, eur, newsStmt, tierOfChamp } from './careerhooks.js';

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

/** A pack's car for a driver of a tier: {kind: 'car', grade, car, state, condition, rounds, km, origin, batchBack}. */
export function drawCar(tierId, rand = chance) {
  const step = { own: 0, below: -1, above: 1 }[pickOf(PACK_CARS.tier[tierId], rand)];
  const tier = TIERS[tierIndex(tierId) + step].id;
  const pool = [...new Set(carsOfTier(tier).map((x) => x.id))];
  const car = pool[Math.floor(rand() * pool.length)], state = pickOf(PACK_CARS.state, rand);
  const life = { wreck: [3, 40], worn: [45, 85], good: [85, 99], works: [92, 100] }[state];
  const condition = Object.fromEntries(['Engine', 'GearBox', 'Radiator'].map((p) => [p, between(rand, ...life)]).filter(([, v]) => v < 100));
  return { kind: 'car', grade: step > 0 || state === 'works' ? 'epic' : state === 'wreck' ? 'common' : 'rare', car, state, condition,
    rounds: between(rand, ...PACK_CARS.rounds), km: between(rand, 400, 4200), origin: state === 'works' ? 'works' : 'house', batchBack: 1 + Math.floor(rand() * 3) };
}
/** A card of a grade, at a tier's prices: {kind, grade, pct, left, amount}. */
export function drawCard(grade, tierId, rand = chance) {
  const c = CARDS[grade][Math.floor(rand() * CARDS[grade].length)], m = tierOf(tierId).m;
  return { grade, ...c, ...(c.amount ? { amount: c.amount * m } : {}), ...(['garage', 'dealer'].includes(c.kind) ? { left: c.left * m } : {}) };
}
/** A pack's cards, the car last (what the opening builds up to). */
export function drawPack(key, tierId, rand = chance) {
  const p = PACKS.find((x) => x.key === key);
  const car = rand() < p.car ? drawCar(tierId, rand) : null;
  const grades = Array.from({ length: p.cards - (car ? 1 : 0) }, () => pickOf(p.odds, rand));
  if (p.sure && !grades.some((g) => GRADES.indexOf(g) >= GRADES.indexOf(p.sure))) grades[grades.length - 1] = p.sure;
  grades.sort((a, b) => GRADES.indexOf(a) - GRADES.indexOf(b));
  return [...grades.map((g) => drawCard(g, tierId, rand)), ...(car ? [car] : [])];
}

const hundred = (x) => Math.round(x / 100) * 100;
/** A card as it is shown: with a car's name, guide price, the house's price at once and the bill to mend it. */
function cardOut(c) {
  if (c.kind !== 'car') return c;
  const guide = guidePrice({ car: c.car, condition: c.condition, rounds: c.rounds, origin: c.origin });
  return { ...c, name: carName(c.car), tier: carTier(c.car), guide, house: hundred(guide * AUCTION.houseShare), bill: repairQuote(c.condition, null, carTier(c.car)).total };
}

/** POST /api/career/pack {pack}: a pack paid for and opened. cars: the driver's. -> {ok, id} or {error, status}. */
export async function buyPack(env, d, cars, b, now, driving, rand = chance) {
  const sid = d.steam_id, p = PACKS.find((x) => x.key === String(b.pack || ''));
  if (!p) return { error: 'no such pack', status: 404 };
  if (!ownsRaceCar(cars, d.champ)) return { error: 'buy a car for your championship first: the store is for after it', status: 409 };
  const tier = tierOfChamp(d.champ), price = p.price * tierOf(tier).m, season = seasonAt(now, epochOf(env)).index, week = weekIndex(now, epochOf(env));
  const [{ results: [w] }, { results: [m] }] = await env.DB.batch([
    env.DB.prepare('SELECT COUNT(*) AS n FROM career_packs WHERE steam_id = ? AND week = ?').bind(sid, week),
    env.DB.prepare(`SELECT (SELECT COALESCE(SUM(amount), 0) FROM career_ledger WHERE steam_id = ?1)
      - (SELECT COALESCE(SUM(top), 0) FROM career_auctions WHERE top_sid = ?1 AND state = 'open') AS free`).bind(sid)]);
  if (w.n >= PACK_WEEK) return { error: `${PACK_WEEK} packs a week: the next ones on Tuesday`, status: 409 };
  if (m.free < price) return { error: `not enough money: the pack is ${eur(price)}, you have ${eur(Math.max(0, m.free))}`, status: 402 };
  const cards = drawPack(p.key, tier, rand);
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
    stmts.push(env.DB.prepare(`INSERT INTO career_cars (steam_id, car, source, paid, condition, km, rounds, bought, batch, origin) VALUES (?, ?, 'pack', 0, ?, ?, ?, ?, ?, ?)`)
      .bind(sid, car.car, JSON.stringify(car.condition), car.km, car.rounds, now, season - car.batchBack, car.origin));
    // (the active car, if they have none now and it races in their championship: theirs is up for auction)
    if (!driving && carFitsChamp(car.car, d.champ)) {
      stmts.push(env.DB.prepare('UPDATE career_drivers SET car_id = last_insert_rowid(), updated = ? WHERE steam_id = ? AND car_id IS NULL').bind(now, sid));
    }
  }
  stmts.push(newsStmt(env, sid, 'store', `Opened a ${note}: ${cards.map(cardWords).join('; ')}`, now, -price));
  try {
    const r = await env.DB.batch(stmts);
    return { ok: true, id: r[0].meta.last_row_id };
  } catch (e) {
    if (/UNIQUE|NOT NULL|constraint/i.test(String(e && e.message || e))) return { error: 'something changed meanwhile: look again', status: 409 };
    throw e;
  }
}
const ledger = (env, sid, season, kind, amount, ref, note, now) => env.DB.prepare(`INSERT INTO career_ledger (steam_id, season, kind, amount, ref, note, created)
  VALUES (?, ?, ?, ?, ?, ?, ?)`).bind(sid, season, kind, amount, ref, note, now);
/** A car of one's own for the championship (one up for auction too), not the sponsor's loan car. */
export const ownsRaceCar = (cars, champ) => cars.some((c) => c.source !== 'loan' && c.source !== 'rent' && carFitsChamp(c.car, champ));

const STATE_WORDS = { wreck: 'a wreck', worn: 'worn', good: 'in good shape', works: 'ex-works' };
/** A card in a few words (the news). */
export function cardWords(c) {
  if (c.kind === 'cash') return `${eur(c.amount)} in cash`;
  if (c.kind === 'car') return `a ${carName(c.car)} (${STATE_WORDS[c.state]})`;
  if (c.kind === 'garage') return `${c.pct} % off garage repairs (up to ${eur(c.left)})`;
  if (c.kind === 'dealer') return `${c.pct} % off a new car (up to ${eur(c.left)})`;
  if (c.kind === 'service') return `${c.left} free Service Park minutes`;
  if (c.kind === 'truck') return 'a free recovery truck';
  if (c.kind === 'borrow') return 'a historic car borrowed for nothing, once';
  return `the sponsor's pay +${c.pct} % for ${c.left === 1 ? 'a rally' : `${c.left} rallies`}`;
}

/** The packs' rules as everyone sees them: each pack's price in Rookie, its cards and the odds. */
export const packsOut = () => ({ week: PACK_WEEK, grades: GRADES, packs: PACKS, cards: CARDS, cars: PACK_CARS });

/** A driver's last packs (a week's at most): the statement. */
export const lastPacksStmt = (env, sid) => env.DB.prepare('SELECT id, pack, week, price, cards, opened FROM career_packs WHERE steam_id = ? ORDER BY id DESC LIMIT ?').bind(sid, PACK_WEEK);
/** The store as a driver sees it: {packs: [{key, name, price}], left (this week), resets, open (a car of their own), perks
 *  (the cards in hand), last (the pack opened last, its cards)}. results: their last packs (lastPacksStmt). */
export function storeOut(env, d, cars, perks, results, now) {
  const tier = tierOfChamp(d.champ), m = tierOf(tier).m, week = weekIndex(now, epochOf(env));
  const last = results[0];
  return {
    packs: PACKS.map((p) => ({ key: p.key, name: p.name, price: p.price * m })), tier,
    left: Math.max(0, PACK_WEEK - results.filter((r) => r.week === week).length), resets: epochOf(env) + (week + 1) * 7 * 86400000,
    open: ownsRaceCar(cars, d.champ),
    perks: perks.map((p) => ({ id: p.id, kind: p.kind, grade: p.grade, pct: p.pct, left: p.kind === 'service' ? Math.floor(p.left / 60) : p.left,
      full: p.kind === 'service' ? p.full / 60 : p.full })).filter((p) => p.left > 0),
    last: last ? { id: last.id, pack: last.pack, price: last.price, at: last.opened, cards: JSON.parse(last.cards).map(cardOut) } : null,
  };
}
