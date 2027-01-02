// CAREER's auction house (docs/career.md): used cars change hands here, as they are (the user, 7 Dec 2026: "used cars
// can be bought/sold at an auction house ... with potential auction price. When you sell/buy, it keeps the state of
// conditions, so could be broken heavily"). A lot is a career car (career_cars) with its condition, km, rallies and
// story (its results, every owner's); its estimate is the market's guide price (careerdata.js guidePrice); bids open at
// half the estimate's low end, the seller may set a reserve, a bid in the last minutes moves the close on. A bidder's
// top bids are held from their money until they are outbid or the lot closes. Sold:
// the car moves to the winner as it is, the seller is paid less the house's 5 %. The house itself sells: a few lots a
// week for each tier (some wrecks, some ex-works) and the cars drivers sell it at once (60 % of the guide price).
// src/career.js has the API's routes and the cron.

import { CARS } from './cars.js';
import { soldByModel, watchOf } from './careerwatch.js';
import { AUCTION, carFitsChamp, carRating, carTier, champsOfCar, estimateOf, guidePrice, HOUSE_STORIES, houseLots, increment, MAKES, repairQuote, runOf, seasonAt,
  seasonByIndex, tierOf, TIERS } from './careerdata.js';
import { carName, costStmt, epochOf, eur, freeSql, newsStmt, payStmt } from './careerhooks.js';

export const HOUSE = 'house';
const HOUR = 3600000;
const parse = (s, d = null) => { try { return s ? JSON.parse(s) : d; } catch { return d; } };
const r100 = (x) => Math.max(0, Math.round(x / 100) * 100);

/** Cars' stories (their championship rallies, every owner's): Map car id -> {starts, wins, podiums}. */
export async function storiesOf(env, ids) {
  const out = new Map(ids.map((id) => [id, { starts: 0, wins: 0, podiums: 0 }]));
  if (!ids.length) return out;
  const { results } = await env.DB.prepare(`SELECT r.car_id AS id, COUNT(*) AS starts, SUM(CASE WHEN r.pos = 1 THEN 1 ELSE 0 END) AS wins,
    SUM(CASE WHEN r.pos <= 3 THEN 1 ELSE 0 END) AS podiums FROM career_results r JOIN career_rounds x ON x.event_id = r.event_id
    WHERE x.kind = 'round' AND r.settled IS NOT NULL AND r.car_id IN (SELECT value FROM json_each(?)) GROUP BY r.car_id`)
    .bind(JSON.stringify(ids)).all();
  for (const r of results) out.set(r.id, { starts: r.starts, wins: r.wins || 0, podiums: r.podiums || 0 });
  return out;
}
/** A car's market value now: {guide, lo, hi, start, house (what the house pays at once)}. car: a career_cars row. */
export function valueOf(car, story) {
  const guide = guidePrice({ car: car.car, condition: parse(car.condition, {}), rounds: car.rounds, origin: car.origin }, story);
  return { guide, ...estimateOf(guide), house: r100(guide * AUCTION.houseShare) };
}
/** A car's place in its model's run, said: "#7 of 40 · Winter 2027" (a dealer car), "Autumn 2026" (a house car). */
export function chassisText(car, epoch) {
  const when = car.batch != null ? seasonByIndex(car.batch, epoch).name : null;
  return car.chassis ? `#${car.chassis} of ${runOf(car.car)}${when ? ` · ${when}` : ''}` : when || '';
}

const insertLot = (env, carId, seller, v, reserve, closes, now) => env.DB.prepare(`INSERT INTO career_auctions (car_id, seller, lo, hi, start,
  reserve, closes, state, bids, created) SELECT ?, ?, ?, ?, ?, ?, ?, 'open', 0, ? WHERE NOT EXISTS
  (SELECT 1 FROM career_auctions WHERE car_id = ? AND state = 'open')`).bind(carId, seller, v.lo, v.hi, v.start, reserve, closes, now, carId);
/** A car the house owns put up (its own lot: no reserve). -> the auction's id, or null. */
async function houseList(env, car, hours, now) {
  const v = valueOf(car, (await storiesOf(env, [car.id])).get(car.id));
  const r = await insertLot(env, car.id, HOUSE, v, 0, now + hours * HOUR, now).run();
  if (!r.meta.changes) return null;
  await env.DB.prepare('UPDATE career_cars SET listed = ? WHERE id = ?').bind(r.meta.last_row_id, car.id).run();
  return r.meta.last_row_id;
}
/** A car sold to the house: the statement that makes it the house's. */
const toHouseStmt = (env, carId) => env.DB.prepare(`UPDATE career_cars SET steam_id = ?, source = 'house', listed = NULL WHERE id = ?`).bind(HOUSE, carId);
/** The sponsor's loan car given back (careerdata.js: src/career.js lends it to a driver with no car and no money for
 *  one): as they get one of their own, and at each season's end. */
export const loanBackStmts = (env, sid, now) => [
  env.DB.prepare(`UPDATE career_drivers SET car_id = NULL WHERE steam_id = ? AND car_id IN (SELECT id FROM career_cars WHERE source = 'loan' AND steam_id = ?)`).bind(sid, sid),
  env.DB.prepare(`UPDATE career_cars SET gone = ? WHERE source = 'loan' AND gone IS NULL AND steam_id = ?`).bind(now, sid)];
/** The house's cars not up for auction (sold to it): each put up for 72 hours. -> how many. */
export async function relistHouse(env, now) {
  const { results } = await env.DB.prepare(`SELECT * FROM career_cars WHERE steam_id = ? AND gone IS NULL AND listed IS NULL LIMIT 20`)
    .bind(HOUSE).all();
  let n = 0;
  for (const c of results) if (await houseList(env, c, AUCTION.hours[2], now)) n++;
  return n;
}

/** The house's lots of week `wk` (once): AUCTION.lots for each tier, some wrecks, some ex-works. One batch (a D1 batch
 *  is one transaction, and one request of the 50 a cron run may make): every car, its lot and the week's mark, or
 *  nothing. -> how many. */
export async function houseWeek(env, wk, now) {
  const key = `lots:${wk}`;
  if (wk < 0 || await env.DB.prepare('SELECT at FROM career_marks WHERE key = ?').bind(key).first()) return 0;
  const s = seasonAt(now, epochOf(env));
  const stmts = [env.DB.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').bind(key, now)];   // (a second run: fails, nothing made)
  let n = 0;
  for (const t of TIERS) {
    for (const lot of houseLots(wk, t.id)) {
      const batch = s.index - lot.batchBack;
      const v = valueOf({ car: lot.car, condition: JSON.stringify(lot.condition), rounds: lot.rounds, origin: lot.origin },
        { starts: 0, wins: 0, podiums: 0 });
      stmts.push(env.DB.prepare(`INSERT INTO career_cars (steam_id, car, source, paid, condition, km, rounds, bought, batch, origin)
        VALUES (?, ?, 'house', 0, ?, ?, ?, ?, ?, ?)`).bind(HOUSE, lot.car, JSON.stringify(lot.condition), lot.km, lot.rounds, now, batch, lot.origin),
      env.DB.prepare(`INSERT INTO career_auctions (car_id, seller, lo, hi, start, reserve, closes, state, bids, created, note)
        VALUES (last_insert_rowid(), ?, ?, ?, ?, 0, ?, 'open', 0, ?, ?)`).bind(HOUSE, v.lo, v.hi, v.start, now + lot.hours * HOUR, now, lot.persona || null),
      env.DB.prepare(`UPDATE career_cars SET listed = last_insert_rowid()
        WHERE id = (SELECT car_id FROM career_auctions WHERE id = last_insert_rowid())`));
      n++;
    }
  }
  try {
    await env.DB.batch(stmts);
  } catch (e) {
    if (/UNIQUE|constraint/i.test(String(e && e.message))) return 0;   // (another run made them meanwhile)
    throw e;
  }
  return n;
}

/** The lots closed by now, settled (sold: the car and the money move; unsold: back to its owner, a house car scrapped):
 *  each in one batch led by its mark ('lot:12'), so a lot is never settled twice; `limit` a run (the free plan's 50
 *  queries a cron run: the rest next run). -> how many. */
export async function closeAuctions(env, now, limit = 10) {
  const { results } = await env.DB.prepare(`SELECT a.*, c.car, c.chassis, c.batch FROM career_auctions a JOIN career_cars c ON c.id = a.car_id
    WHERE a.state = 'open' AND a.closes <= ? ORDER BY a.closes LIMIT ?`).bind(now, limit).all();
  let n = 0;
  for (const a of results) {
    const sold = !!a.top_sid && a.top >= Math.max(a.reserve, a.start);
    const season = seasonAt(now, epochOf(env)).index, name = carName(a.car), house = a.seller === HOUSE;
    // (a closed lot takes no bid and can't be withdrawn: placeBid, withdrawLot)
    const stmts = [env.DB.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').bind(`lot:${a.id}`, now),
      env.DB.prepare(`UPDATE career_auctions SET state = ?, price = ?, settled = ? WHERE id = ? AND state = 'open'`)
        .bind(sold ? 'sold' : 'unsold', sold ? a.top : null, now, a.id)];
    if (sold) {
      const fee = Math.round(a.top * AUCTION.commission);
      const w = await env.DB.prepare(`SELECT d.champ, (SELECT 1 FROM career_results r JOIN league_entries e ON e.event_id = r.event_id
        AND e.steam_id = r.steam_id WHERE r.steam_id = d.steam_id AND e.status = 'running') AS driving FROM career_drivers d WHERE d.steam_id = ?`).bind(a.top_sid).first();
      stmts.push(env.DB.prepare(`UPDATE career_cars SET steam_id = ?, source = 'auction', paid = ?, bought = ?, listed = NULL
        WHERE id = ?`).bind(a.top_sid, a.top, now, a.car_id),
      costStmt(env, a.top_sid, season, 'auction', a.top, `auction:${a.id}`, null, name, now),
      ...(w && !w.driving && carFitsChamp(a.car, w.champ) ? loanBackStmts(env, a.top_sid, now) : []),
      // (their active car if they have none and it races in their championship; else a car of their collection)
      env.DB.prepare(`UPDATE career_drivers SET car_id = ?, updated = ? WHERE steam_id = ? AND car_id IS NULL
        AND champ IN (SELECT value FROM json_each(?))`).bind(a.car_id, now, a.top_sid, JSON.stringify(champsOfCar(a.car))),
      newsStmt(env, a.top_sid, 'garage', `Won at auction: the ${name}${a.chassis ? ` #${a.chassis}` : ''} for ${eur(a.top)}`, now, -a.top));
      if (!house) {
        stmts.push(payStmt(env, a.seller, season, 'sale', a.top, `auction:${a.id}`, null, name, now),
          costStmt(env, a.seller, season, 'commission', fee, `commission:${a.id}`, null, name, now),
          newsStmt(env, a.seller, 'garage', `Sold at auction: the ${name} for ${eur(a.top)} (fee: ${eur(fee)})`, now, a.top - fee));
      }
    } else if (house) {
      stmts.push(env.DB.prepare('UPDATE career_cars SET listed = NULL, gone = ? WHERE id = ?').bind(now, a.car_id));
    } else {
      stmts.push(env.DB.prepare('UPDATE career_cars SET listed = NULL WHERE id = ?').bind(a.car_id),
        newsStmt(env, a.seller, 'garage', `Not sold: the ${name} (${a.top_sid ? `the reserve of ${eur(a.reserve)} was not met` : 'no bids'}); back in your garage`, now));
      // (and the highest bidder: on 2 Jan 2027 one asked where the car they had "won" was)
      if (a.top_sid) stmts.push(newsStmt(env, a.top_sid, 'garage', `Auction over: the ${name} was not sold. Your highest bid of ${eur(a.top)} was below the seller's reserve, so the money is yours again`, now));
    }
    try { await env.DB.batch(stmts); } catch (e) {
      if (/UNIQUE|constraint/i.test(String(e && e.message || e))) continue;   // (settled by another run)
      throw e;
    }
    n++;
  }
  return n;
}

/** Money held by a driver's top bids (open lots), but `except` (an auction's id). */
export async function heldOf(env, sid, except = 0) {
  const r = await env.DB.prepare(`SELECT COALESCE(SUM(top), 0) AS h FROM career_auctions WHERE top_sid = ? AND state = 'open' AND id <> ?`)
    .bind(sid, except).first();
  return r ? r.h : 0;
}
const ownMoney = async (env, sid) => (await env.DB.prepare(`SELECT COALESCE(SUM(amount), 0) AS m FROM career_ledger WHERE steam_id = ?`).bind(sid).first()).m;

/** POST /api/career/auction/bid {id, amount}. -> {ok} or {error, status}. */
export async function placeBid(env, d, b, now) {
  const sid = d.steam_id;
  const a = await env.DB.prepare('SELECT * FROM career_auctions WHERE id = ?').bind(Math.round(+b.id) || 0).first();
  if (!a) return { error: 'no such lot', status: 404 };
  if (a.state !== 'open' || a.closes <= now) return { error: 'this auction has ended', status: 409 };
  if (a.seller === sid) return { error: 'you can\'t bid on your own car', status: 409 };
  // (any car may be bid on, of any tier: a collection; the user, 14 Dec 2026)
  const amount = Math.round(+b.amount);
  const least = a.top == null ? a.start : a.top + increment(a.top);
  if (!(amount >= least)) return { error: `the lowest bid now is ${eur(least)}`, status: 409 };
  const free = (await ownMoney(env, sid)) - (await heldOf(env, sid, a.id));
  if (amount > free) return { error: `not enough money: you have ${eur(Math.max(0, free))} not held by other bids`, status: 402 };
  const late = a.closes - now < AUCTION.snipeMs;
  const r = await env.DB.prepare(`UPDATE career_auctions SET top = ?1, top_sid = ?2, bids = bids + 1, closes = ?3 WHERE id = ?4 AND state = 'open'
    AND closes > ?5 AND top IS ?6 AND ${freeSql('?2')} + (CASE WHEN top_sid = ?2 THEN top ELSE 0 END) >= ?1`)
    .bind(amount, sid, late ? now + AUCTION.snipeMs : a.closes, a.id, now, a.top).run();
  if (!r.meta.changes) return { error: 'something changed, try again', status: 409 };
  const car = await env.DB.prepare('SELECT car FROM career_cars WHERE id = ?').bind(a.car_id).first();
  const stmts = [env.DB.prepare('INSERT INTO career_bids (auction_id, steam_id, amount, at) VALUES (?, ?, ?, ?)').bind(a.id, sid, amount, now)];
  if (a.top_sid && a.top_sid !== sid) {
    stmts.push(newsStmt(env, a.top_sid, 'garage', `Outbid on the ${carName(car.car)}: ${eur(amount)} now (your ${eur(a.top)} is free again)`, now));
  }
  await env.DB.batch(stmts);
  return { ok: true, top: amount, extended: late };
}

/** POST /api/career/auction/list {id (the car), reserve, hours}: a driver's car put up. busy: is it in a rally now. */
export async function listCar(env, d, b, now, busy) {
  const sid = d.steam_id;
  const car = await env.DB.prepare('SELECT * FROM career_cars WHERE id = ? AND steam_id = ? AND gone IS NULL').bind(Math.round(+b.id) || 0, sid).first();
  if (!car) return { error: 'no such car', status: 404 };
  if (car.source === 'loan' || car.source === 'rent' || car.source === 'preseason') return { error: 'this car isn\'t yours to sell', status: 409 };
  if (car.listed) return { error: 'already up for auction', status: 409 };
  if (await busy(car.id)) return { error: 'this car is in a rally now', status: 409 };
  const open = await env.DB.prepare(`SELECT COUNT(*) AS n FROM career_auctions WHERE seller = ? AND state = 'open'`).bind(sid).first();
  if (open.n >= AUCTION.listings) return { error: `at most ${AUCTION.listings} auctions at once`, status: 409 };
  const hours = AUCTION.hours.includes(Math.round(+b.hours)) ? Math.round(+b.hours) : AUCTION.hours[1];
  const v = valueOf(car, (await storiesOf(env, [car.id])).get(car.id));
  const reserve = b.reserve == null || b.reserve === '' ? v.lo : Math.round(+b.reserve);
  if (!(reserve >= 0 && reserve <= AUCTION.reserveMax * v.hi)) return { error: `the reserve can be €0 to ${eur(AUCTION.reserveMax * v.hi)}` };
  const r = await insertLot(env, car.id, sid, v, reserve, now + hours * HOUR, now).run();
  if (!r.meta.changes) return { error: 'already up for auction', status: 409 };
  await env.DB.batch([
    env.DB.prepare('UPDATE career_cars SET listed = ? WHERE id = ?').bind(r.meta.last_row_id, car.id),
    env.DB.prepare('UPDATE career_drivers SET car_id = NULL, updated = ? WHERE steam_id = ? AND car_id = ?').bind(now, sid, car.id),
    newsStmt(env, sid, 'garage', `The ${carName(car.car)} is up for auction for ${hours} hours: estimate ${eur(v.lo)} to ${eur(v.hi)}${reserve ? `, reserve ${eur(reserve)}` : ', no reserve'}`, now),
  ]);
  return { ok: true, id: r.meta.last_row_id };
}

/** POST /api/career/auction/withdraw {id}: a lot of mine taken back, while nobody has bid. */
export async function withdrawLot(env, d, b, now) {
  const a = await env.DB.prepare('SELECT * FROM career_auctions WHERE id = ? AND seller = ?').bind(Math.round(+b.id) || 0, d.steam_id).first();
  if (!a) return { error: 'no such lot of yours', status: 404 };
  if (a.state !== 'open') return { error: 'this auction has ended', status: 409 };
  if (a.closes <= now) return { error: 'this auction has ended', status: 409 };
  const r = await env.DB.prepare(`UPDATE career_auctions SET state = 'withdrawn', settled = ?1 WHERE id = ?2 AND state = 'open' AND bids = 0
    AND closes > ?1`).bind(now, a.id).run();
  if (!r.meta.changes) return { error: 'someone has bid, so it can\'t be withdrawn', status: 409 };
  await env.DB.prepare('UPDATE career_cars SET listed = NULL WHERE id = ?').bind(a.car_id).run();
  return { ok: true };
}

/** POST /api/career/car/sell {id}: sold to the house at once (AUCTION.houseShare of its guide price), which puts it up. */
export async function sellToHouse(env, d, car, now) {
  const v = valueOf(car, (await storiesOf(env, [car.id])).get(car.id));
  const season = seasonAt(now, epochOf(env)).index;
  // (led by its mark, as a lot's: the same sale sent twice is one)
  const stmts = [env.DB.prepare('INSERT INTO career_marks (key, at) VALUES (?, ?)').bind(`house:${car.id}:${car.bought}`, now),
    toHouseStmt(env, car.id),
    env.DB.prepare('UPDATE career_drivers SET car_id = NULL, updated = ? WHERE steam_id = ? AND car_id = ?').bind(now, d.steam_id, car.id),
    payStmt(env, d.steam_id, season, 'sale', v.house, `sale:${car.id}:${now}`, null, carName(car.car), now),
    newsStmt(env, d.steam_id, 'garage', `Sold the ${carName(car.car)} to the auction house for ${eur(v.house)}`, now, v.house)];
  try { await env.DB.batch(stmts); } catch (e) {
    if (/UNIQUE|constraint/i.test(String(e && e.message || e))) return null;
    throw e;
  }
  await houseList(env, { ...car, steam_id: HOUSE }, AUCTION.hours[2], now);
  return v.house;
}

/** The auction house as a driver sees it: {lots: the open lots (closing first), mine: my lots, recent: the last sold,
 *  held: my money held by my top bids}. d: the driver (or null: signed out / no career). */
export async function auctionOut(env, d, now) {
  const sid = d ? d.steam_id : null, epoch = epochOf(env);
  const { results: open } = await env.DB.prepare(`SELECT a.*, c.car, c.condition, c.km, c.rounds, c.batch, c.chassis, c.origin,
    p.name AS seller_name FROM career_auctions a JOIN career_cars c ON c.id = a.car_id LEFT JOIN players p ON p.steam_id = a.seller
    WHERE a.state = 'open' AND a.closes > ? ORDER BY a.closes LIMIT 60`).bind(now).all();
  const { results: recent } = await env.DB.prepare(`SELECT a.id, a.price, a.lo, a.hi, a.settled, c.car, c.chassis, c.batch FROM career_auctions a
    JOIN career_cars c ON c.id = a.car_id WHERE a.state = 'sold' ORDER BY a.settled DESC LIMIT 12`).all();
  const stories = await storiesOf(env, open.map((a) => a.car_id));
  const lot = (a) => {
    const info = CARS.find((x) => x.id === a.car) || {};
    const condition = parse(a.condition, {});
    const mine = !!sid && a.seller === sid;
    return { id: a.id, carId: a.car_id, car: a.car, name: info.name || a.car, cls: info.cls || null, make: MAKES[a.car] || null,
      chassis: chassisText(a, epoch), origin: a.origin || null, condition, rating: carRating(a.car, condition), km: Math.round(a.km * 10) / 10, rounds: a.rounds,
      story: stories.get(a.car_id), lo: a.lo, hi: a.hi, guide: r100(a.lo / AUCTION.estimate[0]), start: a.start, top: a.top, bids: a.bids,
      next: a.top == null ? a.start : a.top + increment(a.top), reserveMet: a.top != null && a.top >= a.reserve,
      reserve: mine ? a.reserve : undefined, closes: a.closes, seller: a.seller === HOUSE ? null : a.seller_name || 'Driver',
      house: a.seller === HOUSE, tale: a.seller === HOUSE && a.note ? HOUSE_STORIES[a.note] || null : null,
      mine, leading: !!sid && a.top_sid === sid, tier: carTier(a.car), champs: champsOfCar(a.car),
      bill: repairQuote(condition, null, carTier(a.car)).total };
  };
  const lots = open.map(lot);
  // (for the eBay-like page: the watched models, and each model's sales lately; src/careerwatch.js)
  const [watching, soldBy] = await Promise.all([watchOf(env, sid), soldByModel(env, now)]);
  return { lots, watching, soldBy, mine: lots.filter((l) => l.mine), held: lots.filter((l) => l.leading).reduce((s, l) => s + l.top, 0),
    recent: recent.map((r) => ({ id: r.id, car: r.car, name: carName(r.car), price: r.price, lo: r.lo, hi: r.hi, at: r.settled,
      chassis: chassisText(r, epoch) })), rules: AUCTION };
}
