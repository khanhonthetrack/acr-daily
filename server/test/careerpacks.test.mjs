// ROAD TO PRO's STORE (src/careerpacks.js, src/careerperks.js) on a real SQLite (schema.sql): what is in a pack and how
// often, what it gives back on average (less than it costs), a pack bought and opened (the money, the cards, the car), the
// refusals (no money, two at once for the price of one), a pack's car raced at once by a driver without one, and each card used: the garage, the showroom, the
// Service Park, the truck, a borrowed historic car, a better contract.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { careerApi, careerLeagues, careerTick, makeSeason, settleRound } from '../src/career.js';
import { CARS } from '../src/cars.js';
import { CARD_WORTH, CARDS, CAREER, CHAMPS, carsOfChamp, carTier, guidePrice, offerPay, PACK_CARS, PACKS, PRICES, recoveryOf, rentPrice, seasonAt, seeded,
  serviceRate, sideCalendar, TIERS } from '../src/careerdata.js';
import { buyPack, chance, drawCar, drawPack } from '../src/careerpacks.js';
import { withCards } from '../src/careerperks.js';
import { careerRepairs, truckStmts } from '../src/careerhooks.js';
import { makeSides } from '../src/careersides.js';
import { MENU_NAMES } from '../src/stages.js';
import { APP, fromSs1, ssStages } from './career-skip.mjs';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, DAY = 24 * H;
const NOW = CAREER.epoch + DAY + 12 * H;
const RALLY_OF = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
const [ANN, BEN] = [sid(1), sid(2)];
const UA = { 'User-Agent': APP };
function setup() {
  const f = fakeD1();
  for (const [id, name] of Object.entries(MENU_NAMES)) {
    f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', 6000, 0, ?)').run(`${RALLY_OF[id.match(/^[A-Z][a-z]+(?:Carlo)?/)[0]]} ${name}`, id);
  }
  for (const s of [ANN, BEN]) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, `Driver ${s.slice(-1)}`);
  return f;
}
async function call(api, env, who, path, body, now) {
  const url = new URL(`https://acrdaily.com${path}`);
  const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', ...UA } } : { headers: UA });
  const me = { steam_id: who, name: 'Driver' };
  const res = api === careerApi
    ? await careerApi(req, env, url.pathname, url, me, true, now, { json: (o, status = 200) => Response.json(o, { status }), err: (e, status = 400) => Response.json({ error: e }, { status }) })
    : await leaguesApi(req, env, url.pathname, url, me, true, now);
  return { status: res.status, body: await res.json() };
}
const career = (env, who, path, body = null, now = NOW) => call(careerApi, env, who, path, body, now);
const league = (env, who, path, body = null, now = NOW) => fromSs1(env, (p, b) => call(leaguesApi, env, who, p, b, now))(path, body);   // (from SS1: the shakedown skipped)
const ok = async (p) => { const r = await p; assert.ok(r.status < 300, JSON.stringify(r.body)); return r.body; };
const money = (db, s) => db.prepare('SELECT COALESCE(SUM(amount), 0) AS m FROM career_ledger WHERE steam_id = ?').get(s).m;
const give = (db, s, n) => db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', ?, 0)").run(s, n);
const perk = (db, s, kind, pct, left, created = 0) => Number(db.prepare(`INSERT INTO career_perks (steam_id, kind, grade, pct, full, left, created)
  VALUES (?, ?, 'rare', ?, ?, ?, ?)`).run(s, kind, pct, left, left, created).lastInsertRowid);
const left = (db, id) => db.prepare('SELECT left FROM career_perks WHERE id = ?').get(id).left;
/** A career with a 208 and `extra` euros. */
async function begin(env, db, who, extra = 0) {
  await ok(career(env, who, '/api/career/start', {}));
  await ok(career(env, who, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  if (extra) give(db, who, extra);
}
const rawRound = (db, no) => db.prepare(`SELECT r.*, e.stages, e.opens, e.closes FROM career_rounds r JOIN league_events e ON e.id = r.event_id
  WHERE r.champ = 'rookie-m' AND r.no = ?`).get(no);
const roundOf = (db, no) => { const r = rawRound(db, no); return r && { ...r, stages: ssStages(r.stages) }; };

test('a pack: its cards and its odds, no car sure in any; a silver one has a rare card or better', () => {
  const rand = seeded('packs');
  {
    for (const p of PACKS) {
      const n = 8000, grades = { common: 0, rare: 0, epic: 0 };
      let cars = 0, others = 0;
      for (let i = 0; i < n; i++) {
        const cards = drawPack(p.key, rand);
        assert.equal(cards.length, p.cards);
        const car = cards.filter((c) => c.kind === 'car');
        assert.ok(car.length <= 1);
        if (car.length) {
          cars++;
          assert.equal(cards[cards.length - 1], car[0], 'the car last');
          assert.ok(PRICES[car[0].car]);
          assert.ok(Object.values(car[0].condition).every((v) => v >= 3 && v < 100));
        }
        if (p.sure) assert.ok(cards.some((c) => c.kind !== 'car' && c.grade !== 'common'));
        for (const c of cards) if (c.kind !== 'car') { grades[c.grade]++; others++; }
      }
      assert.ok(Math.abs(cars / n - p.car) < 0.03, `${p.key}: a car in ${cars / n}`);
      if (!p.sure) for (const g of Object.keys(grades)) assert.ok(Math.abs(grades[g] / others - p.odds[g] / 100) < 0.03, `${p.key} ${g}: ${grades[g] / others}`);
    }
  }
  for (const p of PACKS) assert.equal(Object.values(p.odds).reduce((a, x) => a + x, 0), 100);
  for (let i = 0; i < 1000; i++) { const x = chance(); assert.ok(x >= 0 && x < 1); }
});

test('a pack\'s car: any of the game, new or used, modern or historic, at the odds shown', () => {
  const rand = seeded('cars'), n = 20000, modern = new Set(CHAMPS.flatMap((c) => carsOfChamp(c.key).map((x) => x.id)));
  {
    const seen = new Set(), state = {}, tier = {};
    let mod = 0;
    for (let i = 0; i < n; i++) {
      const c = drawCar(rand);
      seen.add(c.car);
      state[c.state] = (state[c.state] || 0) + 1;
      tier[carTier(c.car)] = (tier[carTier(c.car)] || 0) + 1;
      if (modern.has(c.car)) mod++;
      if (c.state === 'new') assert.deepEqual([c.condition, c.rounds, c.km], [{}, 0, 0]);
      else assert.ok(c.rounds >= 4 && c.km > 0);
    }
    assert.equal(seen.size, Object.keys(PRICES).length, 'every car there is');
    assert.ok(Math.abs(mod / n - 0.5) < 0.02, `modern: ${mod / n}`);
    for (const [k, w] of Object.entries(PACK_CARS.state)) assert.ok(Math.abs(state[k] / n - w / 100) < 0.02, `${k}: ${state[k] / n}`);
    TIERS.forEach((x, i) => assert.ok(Math.abs((tier[x.id] || 0) / n - PACK_CARS.tier[i] / 100) < 0.02, x.id));
    assert.equal(Math.round(PACK_CARS.tier.reduce((a, x) => a + x, 0) * 10), 1000);
  }
});

test('a pack gives back less than it costs on average, in every tier: never a way to make money', () => {
  const rand = seeded('worth');
  for (const t of TIERS) {
    const fair = offerPay('fair', t.id), pay = Math.min(CARD_WORTH.contract, fair.finish + (fair.target + fair.rival) / 2);
    // (every card at its most, the car at what the house pays for it at once)
    const worth = (c) => ({ cash: c.amount, garage: c.left, dealer: c.left, service: c.left * CARD_WORTH.service, truck: c.left * CARD_WORTH.truck,
      borrow: c.left * CARD_WORTH.borrow, contract: c.left * c.pct / 100 * pay,
      car: c.kind === 'car' ? guidePrice(c) * 0.6 : 0 })[c.kind];
    for (const p of PACKS) {
      let sum = 0;
      for (let i = 0; i < 60000; i++) sum += drawPack(p.key, rand).reduce((a, c) => a + worth(c), 0);
      const share = sum / 60000 / p.price;   // (many: a World car is 1 in 500, 6,000 packs were 4 % off)
      assert.ok(share > 0.65 && share < 0.95, `${t.id} ${p.key}: ${Math.round(share * 100)} %`);
    }
  }
});

test('a card pays its share of a bill until it has saved all it can', () => {
  const ps = [{ id: 1, kind: 'garage', pct: 100, left: 300 }, { id: 2, kind: 'garage', pct: 50, left: 1000 }, { id: 3, kind: 'dealer', pct: 10, left: 2000 }];
  assert.deepEqual(withCards(ps, 'garage', 200), { pay: 0, off: 200, uses: [{ id: 1, n: 200 }] });
  assert.deepEqual(withCards(ps, 'garage', 1300), { pay: 500, off: 800, uses: [{ id: 1, n: 300 }, { id: 2, n: 500 }] });
  assert.deepEqual(withCards(ps, 'dealer', 52000), { pay: 50000, off: 2000, uses: [{ id: 3, n: 2000 }] });
  // one showroom card a car: no pile of them buys a car for less than the house pays for it
  const pile = [{ id: 1, kind: 'dealer', pct: 20, left: 8000 }, { id: 2, kind: 'dealer', pct: 20, left: 8000 }, { id: 3, kind: 'dealer', pct: 10, left: 4000 }];
  assert.deepEqual(withCards(pile, 'dealer', 20000), { pay: 16000, off: 4000, uses: [{ id: 1, n: 4000 }] });
  for (const [car, price] of Object.entries(PRICES)) {
    assert.ok(withCards(pile.map((p) => ({ ...p, left: 1e9 })), 'dealer', price).pay > guidePrice({ car, condition: {}, rounds: 0 }) * 0.6, car);
  }
  assert.deepEqual(withCards([], 'garage', 80), { pay: 80, off: 0, uses: [] });
});

test('the store: a pack paid for and opened at once, its cards kept; not without the money; no limit', async () => {
  const { env, db, count } = setup();
  await begin(env, db, ANN);
  let o = await ok(career(env, ANN, '/api/career'));
  assert.deepEqual([o.store.last, o.store.perks.length], [null, 0]);
  assert.deepEqual(o.store.packs.map((p) => p.price), [5000, 12000, 25000]);
  assert.equal((await career(env, ANN, '/api/career/pack', { pack: 'platinum' })).status, 404);
  const r = await career(env, ANN, '/api/career/pack', { pack: 'gold' });
  assert.equal(r.status, 402);
  assert.equal(money(db, ANN), 5000, 'nothing paid');
  give(db, ANN, 145000);
  const before = money(db, ANN);
  let q = count.queries;
  o = await ok(career(env, ANN, '/api/career/pack', { pack: 'gold' }));
  for (let i = 0; i < 40 && !o.store.last.cards.some((c) => c.kind === 'car'); i++) {   // (a gold pack has a car three times in four)
    db.prepare('DELETE FROM career_packs WHERE steam_id = ?').run(ANN);
    db.prepare('DELETE FROM career_perks WHERE steam_id = ?').run(ANN);
    db.prepare("DELETE FROM career_ledger WHERE steam_id = ? AND kind IN ('pack', 'packcash')").run(ANN);
    q = count.queries;
    o = await ok(career(env, ANN, '/api/career/pack', { pack: 'gold' }));
  }
  assert.ok(count.queries - q <= 44, `${count.queries - q} D1 queries (the free plan: 50 a request)`);
  const last = o.store.last, cash = last.cards.filter((c) => c.kind === 'cash').reduce((a, c) => a + c.amount, 0);
  assert.deepEqual([last.pack, last.cards.length], ['gold', 5]);
  assert.equal(o.me.money, before - 25000 + cash);
  assert.equal(o.store.perks.length, last.cards.filter((c) => !['cash', 'car'].includes(c.kind)).length);
  const car = last.cards[4], mine = o.cars.find((c) => c.source === 'pack');
  assert.deepEqual([mine.car, mine.condition, mine.active], [car.car, car.condition, false], 'the car as it was drawn, the 208 still raced');
  assert.equal(mine.value, car.guide);
  assert.match(o.news[0].text, /^Opened a Gold pack: /);
  // theirs to sell, as it is
  const m0 = money(db, ANN);
  o = await ok(career(env, ANN, '/api/career/car/sell', { id: mine.id }));
  assert.equal(o.me.money, m0 + car.house);
  for (let i = 0; i < 8; i++) await ok(career(env, ANN, '/api/career/pack', { pack: 'bronze' }));
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM career_packs WHERE steam_id = ?').get(ANN).n, 9, 'nine in a day');
  // a career started again: its packs and cards gone with it
  await ok(career(env, ANN, '/api/career/retire', { confirm: 'RETIRE' }));
  assert.equal(db.prepare('SELECT (SELECT COUNT(*) FROM career_packs) + (SELECT COUNT(*) FROM career_perks) AS n').get().n, 0);
});

test('a pack without a car: one of the championship\'s class is raced at once, the loan car given back; another is kept', async () => {
  const { env, db } = setup();
  await ok(career(env, BEN, '/api/career/start', {}));
  give(db, BEN, -20000);
  await ok(career(env, BEN, '/api/career/car/loan', {}));
  give(db, BEN, 100000);
  const d = () => db.prepare('SELECT * FROM career_drivers WHERE steam_id = ?').get(BEN);
  const has = () => db.prepare('SELECT car, source, id FROM career_cars WHERE steam_id = ? AND gone IS NULL ORDER BY id').all(BEN);
  // (the draws fixed: a seed whose gold pack has a historic Rookie car, then one with the 208)
  const seedFor = (test) => { for (let i = 0; ; i++) if (test(drawPack('gold', seeded(`s${i}`))[4].car)) return seeded(`s${i}`); };
  assert.ok((await buyPack(env, d(), { pack: 'gold' }, NOW, false, seedFor((c) => c === 'MiniCooperS1275'))).ok);
  assert.deepEqual(has().map((c) => c.source), ['loan', 'pack']);
  assert.equal(d().car_id, has()[0].id, 'the Mini is for the off weeks: the loan car still raced');
  assert.ok((await buyPack(env, d(), { pack: 'gold' }, NOW, false, seedFor((c) => c === 'Peugeot208Rally4'))).ok);
  assert.deepEqual(has().map((c) => [c.car, c.source]), [['MiniCooperS1275', 'pack'], ['Peugeot208Rally4', 'pack']], 'the loan car back');
  assert.equal(d().car_id, has()[1].id, 'the 208 raced');
});

test('the store: money held by a bid is not there; packs at once never pay below zero', async () => {
  const { env, db } = setup();
  await begin(env, db, ANN, 1000);                      // (6,000: one bronze pack)
  const d = db.prepare('SELECT * FROM career_drivers WHERE steam_id = ?').get(ANN);
  const no = () => 0.2;                                 // (no car; common cards)
  const all = await Promise.all([1, 2, 3].map(() => buyPack(env, d, { pack: 'bronze' }, NOW, false, no)));
  assert.equal(all.filter((x) => x.ok).length, 1, JSON.stringify(all));
  assert.ok(all.filter((x) => !x.ok).every((x) => [402, 409].includes(x.status)));
  assert.ok(money(db, ANN) >= 0);
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM career_packs WHERE steam_id = ?').get(ANN).n, 1);
  // (the rest of it in a bid: not to spend)
  give(db, ANN, 6000 - money(db, ANN));
  db.prepare("INSERT INTO career_auctions (car_id, seller, lo, hi, start, closes, state, top, top_sid, bids, created) VALUES (0, 'house', 1, 2, 1, ?, 'open', 2000, ?, 1, 0)").run(NOW + DAY, ANN);
  assert.equal((await buyPack(env, d, { pack: 'bronze' }, NOW, false)).status, 402);
});

test('garage and showroom cards: the price shown is the price paid, and what is left stays for the next bill', async () => {
  const { env, db } = setup();
  await begin(env, db, ANN, 40000);
  const car = db.prepare('SELECT id FROM career_cars WHERE steam_id = ?').get(ANN).id;
  const g = perk(db, ANN, 'garage', 50, 500), w = perk(db, ANN, 'dealer', 10, 2000);
  db.prepare('UPDATE career_cars SET condition = ? WHERE id = ?').run(JSON.stringify({ Engine: 50, GearBox: 90 }), car);   // (600 and 80)
  let o = await ok(career(env, ANN, '/api/career'));
  assert.deepEqual(o.cars[0].repair, { lines: [{ part: 'Engine', life: 50, cost: 600, pay: 300 }, { part: 'GearBox', life: 90, cost: 80, pay: 40 }], total: 680, pay: 340 });
  let m = money(db, ANN);
  o = await ok(career(env, ANN, '/api/career/car/repair', { id: car, parts: ['Engine'] }));
  assert.deepEqual([m - o.me.money, left(db, g)], [300, 200]);
  // the showroom: the Mini at 10 % off (1,400), then the Fulvia with the 600 left of it
  assert.equal(o.dealer.new.find((c) => c.car === 'MiniCooperS1275').pay, 12600);
  m = money(db, ANN);
  o = await ok(career(env, ANN, '/api/career/car/buy', { car: 'MiniCooperS1275' }));
  assert.deepEqual([m - o.me.money, left(db, w)], [12600, 600]);
  assert.equal(o.cars.find((c) => c.car === 'MiniCooperS1275').paid, 12600);
  m = money(db, ANN);
  o = await ok(career(env, ANN, '/api/career/car/buy', { car: 'LanciaFulviaHF' }));
  assert.equal(m - o.me.money, 18000 - 600);
  assert.deepEqual(o.store.perks.map((p) => [p.kind, p.left]), [['garage', 200]], 'the used-up one is gone');
  // a wreck the cards make affordable: no free patch-up
  db.prepare('UPDATE career_cars SET condition = ? WHERE id = ?').run(JSON.stringify({ Engine: 30 }), car);      // (840: 640 with the card)
  give(db, ANN, 700 - money(db, ANN));
  o = await ok(career(env, ANN, '/api/career'));
  assert.equal(o.cars.find((c) => c.id === car).patch, false);
});

test('Service Park minutes, the truck and a better contract: used by the rally they are for, once', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  await begin(env, db, ANN);
  await begin(env, db, BEN);
  const ev = roundOf(db, 1), n = JSON.parse(ev.stages).length;
  const free = perk(db, ANN, 'service', 100, 10 * 60), deal = perk(db, ANN, 'contract', 50, 1, NOW - H), truck = perk(db, BEN, 'truck', 100, 1);
  const late = perk(db, BEN, 'contract', 50, 1, NOW + DAY);
  const mine = (await ok(league(env, ANN, '/api/me/events'))).events.find((e) => e.id === ev.event_id);
  assert.deepEqual([mine.budget.freeMin, mine.budget.minutes], [10, 60]);
  for (const [i, who] of [ANN, BEN].entries()) {
    await ok(league(env, who, `/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW }));
    for (let k = 0; k < n; k++) {
      if (k) await ok(league(env, who, `/api/events/${ev.event_id}/begin`, { no: k, at: NOW + k }));
      if (i && k === 2) { await ok(league(env, who, `/api/events/${ev.event_id}/dnf`, { no: k, reason: 'crashed', damage: { Engine: 10 } })); break; }
      await ok(league(env, who, `/api/events/${ev.event_id}/stage`, { no: k, timeMs: 300000, penaltyMs: 0, damage: { Engine: 80 } }));
      if (!i && k === 0) {                                // 14 minutes: 10 free, 4 at 25
        const m = money(db, ANN);
        const r = await ok(league(env, ANN, `/api/events/${ev.event_id}/repairs`, { no: 0, seconds: 14 * 60 }));
        assert.deepEqual([r.charged, m - money(db, ANN), left(db, free)], [100, 100, 0]);
        await league(env, ANN, `/api/events/${ev.event_id}/repairs`, { no: 0, seconds: 14 * 60 });
        assert.equal(m - money(db, ANN), 100, 'once a park');
      }
    }
  }
  // Ben's truck for nothing, and not asked for as the rally settles
  assert.deepEqual([money(db, BEN), left(db, truck)], [5000, 0]);
  await settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), ev.closes + H);
  assert.equal(money(db, BEN), 5000);
  assert.equal(left(db, late), 1, 'a retirement uses no contract card');
  // Ann: the sponsor's finish, target and rival, and half as much again (not of the prize money)
  const paid = Object.fromEntries(db.prepare('SELECT kind, amount FROM career_ledger WHERE steam_id = ? AND event_id = ?').all(ANN, ev.event_id).map((r) => [r.kind, r.amount]));
  assert.equal(paid.bonus, Math.round((paid.finish + (paid.target || 0) + (paid.rival || 0)) / 2));
  assert.ok(paid.prize > 0);
  assert.equal(left(db, deal), 0);
});

test('a contract card bought after the start of a rally is for the next one; a full car is never charged twice', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  await begin(env, db, ANN);
  const ev = roundOf(db, 1), n = JSON.parse(ev.stages).length;
  await ok(league(env, ANN, `/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW }));
  const card = perk(db, ANN, 'contract', 50, 3, NOW + H);
  for (let k = 0; k < n; k++) {
    if (k) await ok(league(env, ANN, `/api/events/${ev.event_id}/begin`, { no: k, at: NOW + k }));
    await ok(league(env, ANN, `/api/events/${ev.event_id}/stage`, { no: k, timeMs: 300000, penaltyMs: 0 }));
  }
  await careerTick(env, ev.closes + H);
  assert.equal(left(db, card), 3);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_ledger WHERE kind = 'bonus'").get().n, 0);
});

test('a historic car borrowed for nothing with a card, once', async () => {
  const { env, db } = setup();
  const s = seasonAt(NOW);
  await makeSeason(env, s, NOW);
  await begin(env, db, ANN, -5000);                     // (no money at all)
  const x = sideCalendar(s, 0)[0], open = x.opens + H;
  await ok(career(env, ANN, '/api/career/car/borrow', { car: x.car }));
  await makeSides(env, s, x.opens - 6 * DAY, await careerLeagues(env, NOW));
  const ev = db.prepare("SELECT event_id FROM career_rounds WHERE kind = 'side' AND side = ? AND champ = 'rookie-m'").get(x.kind).event_id;
  const look = async () => (await ok(league(env, ANN, '/api/me/events', null, open))).events.find((e) => e.id === ev).budget;
  assert.deepEqual([(await look()).canEnter, (await look()).fee], [false, rentPrice(x.car, 'rookie')]);
  const card = perk(db, ANN, 'borrow', 100, 1);
  assert.deepEqual([(await look()).canEnter, (await look()).fee], [true, 0]);
  await ok(league(env, ANN, `/api/events/${ev}/start`, { car: CARS.find((c) => c.id === x.car).name, at: open }, open));
  assert.deepEqual([left(db, card), money(db, ANN)], [0, 0]);
});

test('packs and their cards are the same in every tier: the price, and what a card is worth', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  await begin(env, db, ANN, 1000000);
  const rookie = (await ok(career(env, ANN, '/api/career'))).store.packs;
  db.prepare("UPDATE career_drivers SET champ = 'world-m' WHERE steam_id = ?").run(ANN);
  perk(db, ANN, 'truck', 100, 2); perk(db, ANN, 'service', 100, 30 * 60); perk(db, ANN, 'contract', 50, 2);
  const o = await ok(career(env, ANN, '/api/career'));
  assert.deepEqual(o.store.packs, rookie);
  assert.deepEqual(Object.fromEntries(o.store.perks.map((p) => [p.kind, [p.each, p.save]])), { truck: [250, 500], service: [25, 750], contract: [1375, 2750] });
  // a World truck: €250 off it, once; not asked for twice
  const m = money(db, ANN);
  for (let i = 0; i < 2; i++) await env.DB.batch(truckStmts(env, ANN, 0, recoveryOf('world'), 77, NOW));
  assert.deepEqual([m - money(db, ANN), left(db, 1)], [recoveryOf('world') - 250, 1]);
  // a World Service Park: the 30 minutes at Rookie's rate are €750 of it
  const c = db.prepare('SELECT id FROM career_cars WHERE steam_id = ?').get(ANN).id;
  const ev = db.prepare("SELECT r.event_id, e.stages FROM career_rounds r JOIN league_events e ON e.id = r.event_id WHERE r.champ = 'world-m' AND r.no = 1").get();
  db.prepare('INSERT INTO career_results (event_id, steam_id, car_id, champ, started) VALUES (?, ?, ?, ?, ?)').run(ev.event_id, ANN, c, 'world-m', NOW);
  const row = db.prepare('SELECT * FROM league_events WHERE id = ?').get(ev.event_id);
  const r = await careerRepairs(env, row, { steam_id: ANN, event_id: ev.event_id }, { no: 0, seconds: 600 }, JSON.parse(ev.stages).length, NOW);
  assert.equal(r.charged, 10 * serviceRate('world') - 750);
});

test('every card is one the store knows how to use', () => {
  const known = ['cash', 'garage', 'service', 'truck', 'dealer', 'borrow', 'contract'];
  for (const g of Object.values(CARDS)) for (const c of g) assert.ok(known.includes(c.kind));
});

test('two requests at once (a double click): one purchase, one bid, one sale, one borrowed car, and never below zero', async () => {
  const { env, db } = setup();
  await begin(env, db, ANN, 15000);                                     // (about 20,000 with the savings left: one Mini, not two)
  const cash = money(db, ANN), twice = (path, body) => Promise.all([0, 1].map((i) => career(env, ANN, path, body, NOW + i)));
  assert.ok(cash >= 14000 && cash < 28000, String(cash));
  let r = await twice('/api/career/car/buy', { car: 'MiniCooperS1275' });
  assert.deepEqual(r.map((x) => x.status).sort(), [200, 402]);
  assert.equal(money(db, ANN), cash - 14000);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_cars WHERE steam_id = ? AND car = 'MiniCooperS1275'").get(ANN).n, 1);
  // a showroom card is used once
  give(db, ANN, 50000);
  const p = perk(db, ANN, 'dealer', 20, 2800);
  r = await twice('/api/career/car/buy', { car: 'MiniCooperS1275' });
  assert.equal(left(db, p), 0);
  const paid = db.prepare("SELECT amount FROM career_ledger WHERE steam_id = ? AND kind = 'car' ORDER BY id DESC LIMIT 2").all(ANN).map((x) => -x.amount);
  assert.ok(paid.filter((x) => x === 11200).length === 1, JSON.stringify(paid));
  // a repair, a sale
  const mini = db.prepare("SELECT id FROM career_cars WHERE steam_id = ? AND car = 'MiniCooperS1275' ORDER BY id LIMIT 1").get(ANN).id;
  db.prepare('UPDATE career_cars SET condition = ? WHERE id = ?').run(JSON.stringify({ Engine: 40, SuspensionFrontLeft: 70 }), mini);
  let before = money(db, ANN);
  await twice('/api/career/car/repair', { id: mini });
  const bill = before - money(db, ANN);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_ledger WHERE steam_id = ? AND kind = 'garage'").get(ANN).n, 1);
  assert.ok(bill > 0);
  assert.match(db.prepare("SELECT note FROM career_ledger WHERE steam_id = ? AND kind = 'garage'").get(ANN).note, /Engine, Suspension front left/);
  before = money(db, ANN);
  r = await twice('/api/career/car/sell', { id: mini });
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_ledger WHERE steam_id = ? AND kind = 'sale'").get(ANN).n, 1);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM career_auctions WHERE car_id = ? AND state = 'open'").get(mini).n, 1, 'the house puts it up once');
  // a borrowed car
  r = await twice('/api/career/car/borrow', { car: sideCalendar(seasonAt(NOW), 0)[0].car });
  assert.deepEqual(r.map((x) => x.status).sort(), [200, 409]);
  // two lots bid on with the same money
  await makeSeason(env, seasonAt(NOW, CAREER.epoch), NOW);
  for (let i = 0; i < 4; i++) await careerTick(env, NOW + i);
  const lots = db.prepare("SELECT id, start FROM career_auctions WHERE state = 'open' AND seller <> ? ORDER BY start DESC LIMIT 2").all(ANN);
  assert.equal(lots.length, 2);
  give(db, ANN, lots[0].start + 10 - money(db, ANN));
  r = await Promise.all(lots.map((l) => career(env, ANN, '/api/career/auction/bid', { id: l.id, amount: l.start }, NOW + H)));
  assert.equal(r.filter((x) => x.status === 200).length, 1, JSON.stringify(r.map((x) => [x.status, x.body.error])));
});
