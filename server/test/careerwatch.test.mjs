// CAREER's watchlist (src/careerwatch.js) on a real SQLite: watch a model and stop, what is there already is not news,
// a new lot / ending soon / new bids / low stock / new stock each told once (career news + the inbox), the bid history
// with others' names masked, the counts on the tabs.
import test from 'node:test';
import assert from 'node:assert/strict';
import { careerApi } from '../src/career.js';
import { CAREER, dealSeason, runOf, seasonAt } from '../src/careerdata.js';
import { dueAlerts, watchAlerts, WATCH } from '../src/careerwatch.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, DAY = 24 * H, NOW = CAREER.epoch + DAY + 12 * H;
const [ANN, BEN] = [sid(1), sid(2)];
const UA = { 'User-Agent': 'ACR-Daily/0.2.26 public' };
async function career(env, who, path, body = null, now = NOW) {
  const url = new URL(`https://acrdaily.com${path}`);
  const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', ...UA } } : { headers: UA });
  const res = await careerApi(req, env, url.pathname, url, { steam_id: who, name: 'Driver' }, true, now,
    { json: (o, status = 200) => Response.json(o, { status }), err: (e, status = 400) => Response.json({ error: e }, { status }) });
  return { status: res.status, body: await res.json() };
}
function setup() {
  const f = fakeD1();
  for (const s of [ANN, BEN]) {
    f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, s === ANN ? 'Annabel' : 'Benedict');
    f.db.prepare('INSERT INTO career_drivers (steam_id, champ, started, updated) VALUES (?, \'rookie-m\', 0, 0)').run(s);
  }
  return f;
}
const lot = (db, car, { seller = 'house', closes = NOW + 2 * DAY, created = NOW } = {}) => {
  const c = db.prepare(`INSERT INTO career_cars (steam_id, car, source, condition, km, rounds, bought) VALUES ('house', ?, 'house', '{}', 100, 3, 0)`).run(car);
  return Number(db.prepare(`INSERT INTO career_auctions (car_id, seller, lo, hi, start, closes, state, created) VALUES (?, ?, 10000, 14000, 5000, ?, 'open', ?)`)
    .run(c.lastInsertRowid, seller, closes, created).lastInsertRowid);
};
const news = (db, s) => db.prepare("SELECT text FROM career_news WHERE steam_id = ? AND kind LIKE 'watch%' ORDER BY id").all(s).map((r) => r.text);
const inbox = (db, s) => db.prepare("SELECT body FROM messages WHERE to_id = ? AND kind = 'career' ORDER BY id").all(s).map((r) => r.body);

test('watch a model; only what comes after is news; each alert once, in the news and the inbox', async () => {
  const { env, db } = setup();
  const before = lot(db, 'LanciaStratosHF', { created: NOW - H });
  assert.equal((await career(env, ANN, '/api/career/watch', { car: 'LanciaStratosHF' })).status, 200);
  assert.equal((await career(env, ANN, '/api/career/watch', { car: 'NoSuchCar' })).status, 404);
  const o = (await career(env, ANN, '/api/career')).body;
  assert.deepEqual(o.watch.cars, ['LanciaStratosHF']);
  assert.equal(o.watch.lots, 1);
  await watchAlerts(env, NOW);
  assert.deepEqual(news(db, ANN), []);                    // (the lot open as they watched: not news)
  lot(db, 'LanciaStratosHF', { created: NOW + 60000 });
  await watchAlerts(env, NOW + 120000);
  await watchAlerts(env, NOW + 240000);
  assert.deepEqual(news(db, ANN), ['A Lancia Stratos HF you watch is up for auction.']);
  assert.deepEqual(inbox(db, ANN), news(db, ANN));
  // ending within the hour: the first lot too
  db.prepare('UPDATE career_auctions SET closes = ? WHERE id = ?').run(NOW + 3 * H + 40 * 60000, before);
  await watchAlerts(env, NOW + 3 * H);
  await watchAlerts(env, NOW + 3 * H + 600000);
  assert.equal(news(db, ANN).filter((t) => t.startsWith('The Lancia Stratos HF auction ends in')).length, 1);
  assert.deepEqual(news(db, BEN), []);
  // stop watching
  await career(env, ANN, '/api/career/watch', { car: 'LanciaStratosHF', on: false });
  assert.deepEqual((await career(env, ANN, '/api/career')).body.watch.cars, []);
});

test('the bid history masks the others\' names', async () => {
  const { env, db } = setup();
  const id = lot(db, 'AlpineA110');
  db.prepare('INSERT INTO career_bids (auction_id, steam_id, amount, at) VALUES (?, ?, 5000, ?), (?, ?, 5500, ?)').run(id, BEN, NOW, id, ANN, NOW + 1);
  const r = (await career(env, ANN, `/api/career/lot?id=${id}`)).body;
  assert.deepEqual(r.bids.map((b) => [b.amount, b.me, b.who]), [[5500, true, null], [5000, false, 'B***t']]);
  assert.equal((await career(env, ANN, '/api/career/lot?id=999')).status, 404);
});

test('dueAlerts: new bids at most once an hour, never for their own; low stock and new stock', () => {
  const now = NOW, base = { steam_id: ANN, car: 'AlpineA110', watched: 0, id: 7, closes: now + DAY, created: 1, seller: 'house' };
  const a = dueAlerts({ lots: [{ ...base, bids: 3, top_sid: BEN, last_bid: now - 60000 }], stock: new Map(), watchers: [], sent: new Set(), batch: 0, now });
  assert.deepEqual(a.map((x) => x.ref), ['l:7', `b:7:${Math.floor(now / H)}`]);
  assert.equal(dueAlerts({ lots: [{ ...base, bids: 3, top_sid: ANN, last_bid: now - 60000 }], stock: new Map(), watchers: [], sent: new Set(['x|l:7']), batch: 0, now })
    .filter((x) => x.ref.startsWith('b:')).length, 0);
  const run = runOf('AlpineA110'), w = [{ steam_id: ANN, car: 'AlpineA110', watched: 0 }];
  assert.deepEqual(dueAlerts({ lots: [], stock: new Map([['AlpineA110', { run, left: run }]]), watchers: w, sent: new Set(), batch: 4, now }).map((x) => x.ref), ['r:4:AlpineA110']);
  assert.deepEqual(dueAlerts({ lots: [], stock: new Map([['AlpineA110', { run, left: 1 }]]), watchers: w, sent: new Set(), batch: 4, now }).map((x) => x.text),
    ['Only 1 new Alpine A110 1800 left at the dealer.']);
  assert.equal(dueAlerts({ lots: [], stock: new Map([['AlpineA110', { run, left: 0 }]]), watchers: w, sent: new Set(), batch: 4, now }).length, 0);
});

test('watching marks the dealer\'s run on sale now as told; at most WATCH.max models', async () => {
  const { env, db } = setup();
  await career(env, ANN, '/api/career/watch', { car: 'AlpineA110' });
  const batch = dealSeason(seasonAt(NOW, CAREER.epoch), NOW);
  assert.ok(db.prepare('SELECT 1 FROM career_alerts WHERE steam_id = ? AND ref = ?').get(ANN, `r:${batch}:AlpineA110`));
  await watchAlerts(env, NOW + 600000);
  assert.deepEqual(news(db, ANN), []);
  assert.ok(WATCH.max >= 20);
});
