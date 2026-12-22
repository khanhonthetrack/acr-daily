// CAREER's watchlist (docs/career.md): a driver watches car MODELS (not one lot), at the auction house and the dealer,
// and is told, in the career's news and in their MESSAGES inbox, once each:
//   - a car of a watched model goes up for auction (l:<lot>);
//   - a lot of a watched model ends within the hour (e:<lot>);
//   - a lot of a watched model has new bids (b:<lot>:<hour>: at most one a lot an hour; their own bids aside);
//   - the dealer's new run of a watched model is nearly sold out (s:<batch>:<car>);
//   - the dealer's new season's run of a watched model is on sale (r:<batch>:<car>).
// Sent from the career's cron (careerTick, every 10 minutes): career_alerts keeps what was sent. And for the pages, like
// eBay's and Amazon's: a lot's bid history (bidders' names masked) and what each model sold for lately.
// The user, 22 Dec 2026: "some kind of watchlist so people can mark as watched and there is notification" -> watch a car
// model; ending soon, new bids, listed, low stock / new stock; career news + a count on the tabs, and the inbox.

import { CARS } from './cars.js';
import { dealSeason, runOf, seasonAt } from './careerdata.js';
import { carName, epochOf, newsStmt } from './careerhooks.js';
import { noticeStmt } from './social.js';

export const WATCH = { max: 30, endingMs: 3600000, lowShare: 0.1, lowMin: 2, keepMs: 60 * 86400000, soldDays: 90 };
const isCar = (id) => CARS.some((c) => c.id === id);

/** The models a driver watches (ids). */
export async function watchOf(env, sid) {
  if (!sid) return [];
  const { results } = await env.DB.prepare('SELECT car FROM career_watch WHERE steam_id = ? ORDER BY created').bind(sid).all();
  return results.map((r) => r.car);
}

/** POST /api/career/watch {car, on}: watch a model, or stop. Watching marks what is already there as told (only what
 *  comes after is news): the lots open now and the dealer's run on sale now. */
export async function setWatch(env, sid, b, now) {
  const car = String(b.car || '');
  if (!isCar(car)) return { error: 'no such car', status: 404 };
  if (b.on === false) {
    await env.DB.prepare('DELETE FROM career_watch WHERE steam_id = ? AND car = ?').bind(sid, car).run();
    return { ok: true };
  }
  const n = await env.DB.prepare('SELECT COUNT(*) AS n FROM career_watch WHERE steam_id = ?').bind(sid).first();
  if ((n && n.n) >= WATCH.max) return { error: `you can watch up to ${WATCH.max} cars`, status: 409 };
  const batch = dealSeason(seasonAt(now, epochOf(env)), now);
  await env.DB.batch([
    env.DB.prepare('INSERT OR IGNORE INTO career_watch (steam_id, car, created) VALUES (?, ?, ?)').bind(sid, car, now),
    env.DB.prepare(`INSERT OR IGNORE INTO career_alerts (steam_id, ref, at) SELECT ?1, 'l:' || a.id, ?3 FROM career_auctions a
      JOIN career_cars c ON c.id = a.car_id WHERE a.state = 'open' AND c.car = ?2`).bind(sid, car, now),
    env.DB.prepare('INSERT OR IGNORE INTO career_alerts (steam_id, ref, at) VALUES (?, ?, ?)').bind(sid, `r:${batch}:${car}`, now),
  ]);
  return { ok: true };
}

/** The dealer's run of each model in the batch on sale: Map car -> {run, left}. */
async function stockOf(env, batch, cars) {
  const { results } = await env.DB.prepare(`SELECT car, COUNT(*) AS n FROM career_cars WHERE batch = ? AND chassis IS NOT NULL
    AND car IN (SELECT value FROM json_each(?)) GROUP BY car`).bind(batch, JSON.stringify(cars)).all();
  const sold = new Map(results.map((r) => [r.car, r.n]));
  return new Map(cars.map((c) => [c, { run: runOf(c), left: Math.max(0, runOf(c) - (sold.get(c) || 0)) }]));
}

const lowAt = (run) => Math.max(WATCH.lowMin, Math.ceil(run * WATCH.lowShare));
const left = (ms) => { const m = Math.max(1, Math.round(ms / 60000)); return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`; };

/** The alerts due now, from rows of the database (no I/O: tested alone). lots: open lots of watched models joined with
 *  their watchers [{steam_id, car, watched, id, closes, bids, created, top_sid, seller, last_bid}]; stock: Map car ->
 *  {run, left}; watchers: [{steam_id, car, watched}]; sent: Set of `${sid}|${ref}`. -> [{sid, ref, kind, text}] */
export function dueAlerts({ lots, stock, watchers, sent, batch, now, tickMs = 600000 }) {
  const out = [], seen = new Set();
  const add = (sid, ref, kind, text) => {
    const k = `${sid}|${ref}`;
    if (sent.has(k) || seen.has(k)) return;
    seen.add(k); out.push({ sid, ref, kind, text });
  };
  for (const x of lots) {
    if (x.seller === x.steam_id) continue;                 // (their own lot)
    const name = carName(x.car);
    if (x.created >= x.watched) add(x.steam_id, `l:${x.id}`, 'auction', `A ${name} you watch is up for auction.`);
    if (x.closes - now <= WATCH.endingMs) add(x.steam_id, `e:${x.id}`, 'auction', `The ${name} auction ends in ${left(x.closes - now)}.`);
    if (x.bids && x.top_sid !== x.steam_id && x.last_bid && x.last_bid > now - tickMs) {
      add(x.steam_id, `b:${x.id}:${Math.floor(now / 3600000)}`, 'auction', `New bids on the ${name} you watch: ${x.bids} so far.`);
    }
  }
  for (const w of watchers) {
    const st = stock.get(w.car);
    if (!st || !st.run) continue;
    const name = carName(w.car);
    if (st.left === st.run) add(w.steam_id, `r:${batch}:${w.car}`, 'dealer', `The dealer has new ${name}s: ${st.run} this season.`);
    else if (st.left > 0 && st.left <= lowAt(st.run)) add(w.steam_id, `s:${batch}:${w.car}`, 'dealer', `Only ${st.left} new ${name}${st.left === 1 ? '' : 's'} left at the dealer.`);
  }
  return out;
}

/** The cron's part (careerTick): every alert due, sent. -> how many. */
export async function watchAlerts(env, now) {
  const [{ results: watchers }, { results: lots }] = await env.DB.batch([
    env.DB.prepare('SELECT steam_id, car, created AS watched FROM career_watch'),
    env.DB.prepare(`SELECT w.steam_id, w.car, w.created AS watched, a.id, a.closes, a.bids, a.created, a.top_sid, a.seller,
      (SELECT MAX(b.at) FROM career_bids b WHERE b.auction_id = a.id) AS last_bid
      FROM career_auctions a JOIN career_cars c ON c.id = a.car_id JOIN career_watch w ON w.car = c.car
      WHERE a.state = 'open' AND a.closes > ?`).bind(now),
  ]);
  if (!watchers.length) return 0;
  const batch = dealSeason(seasonAt(now, epochOf(env)), now);
  const stock = await stockOf(env, batch, [...new Set(watchers.map((w) => w.car))]);
  const { results: sentRows } = await env.DB.prepare('SELECT steam_id, ref FROM career_alerts WHERE at > ?').bind(now - WATCH.keepMs).all();
  const due = dueAlerts({ lots, stock, watchers, sent: new Set(sentRows.map((r) => `${r.steam_id}|${r.ref}`)), batch, now });
  if (!due.length) return 0;
  const stmts = due.flatMap((a) => [
    env.DB.prepare('INSERT OR IGNORE INTO career_alerts (steam_id, ref, at) VALUES (?, ?, ?)').bind(a.sid, a.ref, now),
    newsStmt(env, a.sid, a.kind === 'dealer' ? 'watch-dealer' : 'watch-auction', a.text, now),
    noticeStmt(env, a.sid, 'career', a.text, `career:${a.kind === 'dealer' ? 'dealer' : 'auctions'}`, now),
  ]);
  for (let i = 0; i < stmts.length; i += 90) await env.DB.batch(stmts.slice(i, i + 90));
  await env.DB.prepare('DELETE FROM career_alerts WHERE at < ?').bind(now - WATCH.keepMs).run();
  return due.length;
}

/** For the pages' counts: open lots of the watched models, and watched models the dealer has new. */
export async function watchCounts(env, sid, cars, batch) {
  if (!cars.length) return { lots: 0, dealer: 0 };
  const r = await env.DB.prepare(`SELECT COUNT(*) AS n FROM career_auctions a JOIN career_cars c ON c.id = a.car_id
    WHERE a.state = 'open' AND c.car IN (SELECT value FROM json_each(?)) AND a.seller != ?`).bind(JSON.stringify(cars), sid).first();
  const stock = await stockOf(env, batch, cars);
  return { lots: (r && r.n) || 0, dealer: [...stock.values()].filter((s) => s.left > 0).length };
}

const mask = (name) => { const s = String(name || 'Driver'); return s.length <= 2 ? `${s[0]}***` : `${s[0]}***${s[s.length - 1]}`; };

/** GET /api/career/lot?id=: a lot's bids (newest first; others' names masked, as eBay does) and what its model sold for
 *  lately (the auction house's last sales of it). */
export async function lotDetail(env, id, sid) {
  const a = await env.DB.prepare('SELECT a.id, c.car FROM career_auctions a JOIN career_cars c ON c.id = a.car_id WHERE a.id = ?').bind(id).first();
  if (!a) return { error: 'no such lot', status: 404 };
  const [{ results: bids }, { results: sold }] = await env.DB.batch([
    env.DB.prepare(`SELECT b.amount, b.at, b.steam_id, p.name FROM career_bids b LEFT JOIN players p ON p.steam_id = b.steam_id
      WHERE b.auction_id = ? ORDER BY b.at DESC, b.id DESC LIMIT 50`).bind(id),
    soldStmt(env, a.car, 10),
  ]);
  return { id: a.id, car: a.car, bids: bids.map((b) => ({ amount: b.amount, at: b.at, me: !!sid && b.steam_id === sid, who: b.steam_id === sid ? null : mask(b.name) })),
    sold: sold.map(soldOut) };
}

const soldStmt = (env, car, n) => env.DB.prepare(`SELECT a.price, a.settled, c.km, c.condition FROM career_auctions a JOIN career_cars c ON c.id = a.car_id
  WHERE a.state = 'sold' AND c.car = ? ORDER BY a.settled DESC LIMIT ?`).bind(car, n);
const soldOut = (r) => ({ price: r.price, at: r.settled, km: Math.round((r.km || 0) * 10) / 10 });

/** Each model's sales at the auction house over the last WATCH.soldDays days: {car: {n, avg, lo, hi, last}}. */
export async function soldByModel(env, now) {
  const { results } = await env.DB.prepare(`SELECT c.car, COUNT(*) AS n, AVG(a.price) AS avg, MIN(a.price) AS lo, MAX(a.price) AS hi, MAX(a.settled) AS last
    FROM career_auctions a JOIN career_cars c ON c.id = a.car_id WHERE a.state = 'sold' AND a.settled > ? GROUP BY c.car`)
    .bind(now - WATCH.soldDays * 86400000).all();
  return Object.fromEntries(results.map((r) => [r.car, { n: r.n, avg: Math.round(r.avg / 100) * 100, lo: r.lo, hi: r.hi, last: r.last }]));
}
