// The cars of an event as its maker wants them (the user, 27 Dec 2026: "Just allow it all"): any cars picked one by one, the
// community's among them, and classes of their own with any cars together. In rallies, championships and CUSTOM events.
import test from 'node:test';
import assert from 'node:assert/strict';
import { carFits, carsForm, catalog, checkEvent, classInEvent, eventCars, eventStandings, groupStandings, ownClasses, siteCatalog } from '../src/leagues.js';
import { eventOut } from '../src/leaguesapi.js';
import { exportEvents, importEvents } from '../src/eventsheet.js';
import { customApi } from '../src/customevents.js';
import { carsOfSeries, customSeries, drawSession, liveApi } from '../src/liverallies.js';
import { modsChanged } from '../src/mods.js';
import { clearMods } from '../src/modset.js';
import { catalog as cards } from '../src/community.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 11, 27, 12), H = 3600000, [ANN, BEN] = [sid(1), sid(2)];
const POLO = 'VW Polo GTI R5', XSARA = 'Citroen Xsara WRC', MINI = 'Mini Cooper S 1275', FOCUS = 'Ford Focus WRC 2001', AUDI = 'Audi Quattro S1 E2 1986';
const ROUTES = [['Wales Afon Bidno', 'WelesS4HafrenSouthFullForward'], ['Wales Severn', 'WelesS4HafrenSouthFullReverse'], ['Mikolajki', 'RallyMikolajkiFullForward']];
async function world() {
  const f = fakeD1({ LIVE_FROM: '2026-11-18', LIVE_PUBLIC: '1', LEAGUES_MIN_APP: '0.0.5' });
  for (const [t, id] of ROUTES) f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, '[]', 6000, 0, ?)").run(t, id);
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben']]) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  const pool = (ref, kind, title, o) => f.db.prepare(`INSERT INTO pool_mods (ref, source, kind, title, author, location, surface, paks, stages, car, status, created, updated)
    VALUES (?, 'acrlauncher', ?, ?, 'Ann', ?, ?, '["X_P"]', ?, ?, 'listed', 1, 1)`).run(ref, kind, title, o.location || null, o.surface || null, JSON.stringify(o.stages || []), o.car ? JSON.stringify(o.car) : null);
  pool('focus', 'car', FOCUS, { car: { id: 'FordFocusWRC01', telemetry: 'Ford Focus WRC', name: FOCUS } });
  pool('audi', 'car', AUDI, { car: { id: 'AudiQuattroS1E2', telemetry: 'Audi Quattro S1 E2', name: AUDI } });
  pool('mikolajki', 'track', 'Mikolajki', { location: 'Poland', surface: 'Gravel', stages: [{ stageId: 'RallyMikolajkiFullForward', name: 'Mikolajki' }] });
  await modsChanged(f.env, NOW);
  return f;
}
const rows = ROUTES.map(([track, stage_id]) => ({ track, stage_id, length: 6000 }));
const event = (o) => ({ name: 'Mixed', rally: 'Wales', rules: {}, stages: [{ track: 'Wales Afon Bidno', day: 1, service: true, weather: 'Clear', time: '09:00' }], opens: NOW, closes: NOW + 48 * H, ...o });
const row = (v, id = 1) => ({ id, league_id: 'x', ...v, car_classes: v.car_classes ? JSON.stringify(v.car_classes) : null, cars: v.cars ? JSON.stringify(v.cars) : null, rules: JSON.stringify(v.rules), stages: JSON.stringify(v.stages) });
const OWN = [{ name: 'Pro', cars: [XSARA, FOCUS] }, { name: 'Am', cars: [POLO, AUDI, MINI] }];
test.afterEach(() => clearMods());

test('community cars picked one by one, beside the game\'s own: in the class Community', async () => {
  await world();
  const cat = catalog(rows, NOW), c = checkEvent(event({ cars: [FOCUS, POLO, XSARA] }), cat, NOW);
  assert.equal(c.error, undefined);
  assert.deepEqual([c.value.cars, c.value.car_classes, c.value.car], [[XSARA, POLO, FOCUS], ['WR EVO2', 'Rally2/R5', 'Community'], null]);
  const ev = row(c.value), out = eventOut(ev, rows, NOW);
  assert.deepEqual(out.cars.map((x) => [x.name, x.cls, x.requires]), [[XSARA, 'WR EVO2', undefined], [POLO, 'Rally2/R5', undefined], [FOCUS, 'Community', 'pool-focus']], 'the app asks for the mod before DRIVE');
  assert.deepEqual(checkEvent(event({ cars: [FOCUS, AUDI] }), cat, NOW).value.car_class, 'Community', 'two of the community\'s: one class');
  // what the site draws by itself never has one
  assert.equal(checkEvent(event({ cars: [FOCUS, POLO] }), siteCatalog(rows, NOW), NOW).error, 'unknown car');
  assert.equal(checkEvent(event({ classes: OWN }), siteCatalog(rows, NOW), NOW).error, 'unknown car');
});

test('classes of their maker\'s own: any cars together, each car in one', async () => {
  await world();
  const cat = catalog(rows, NOW), c = checkEvent(event({ classes: OWN }), cat, NOW);
  assert.equal(c.error, undefined);
  assert.deepEqual([c.value.car_classes, c.value.car_class, c.value.one_table], [['Pro', 'Am'], null, 0]);
  const ev = row(c.value), fits = (name) => carFits(ev, { name, cls: 'WR EVO1' });
  assert.deepEqual([ownClasses(ev), eventCars(ev)], [OWN, OWN.flatMap((k) => k.cars)]);
  assert.deepEqual([fits(FOCUS), fits(MINI), fits('Peugeot 206 WRC')], [true, true, false]);
  assert.deepEqual([classInEvent(ev, FOCUS), classInEvent(ev, AUDI), classInEvent(ev, 'Peugeot 206 WRC')], ['Pro', 'Am', null]);
  assert.deepEqual(eventOut(ev, rows, NOW).cars.map((x) => [x.name, x.cls]), [[XSARA, 'Pro'], [FOCUS, 'Pro'], [POLO, 'Am'], [AUDI, 'Am'], [MINI, 'Am']]);
  // edited: the form gives back what it was given
  const again = checkEvent(event(carsForm(ev)), cat, NOW).value;
  assert.deepEqual([again.cars, again.car_classes], [c.value.cars, c.value.car_classes]);
  assert.equal(checkEvent(event({ classes: OWN, byClass: false }), cat, NOW).value.one_table, 1);
  const bad = (classes) => checkEvent(event({ classes }), cat, NOW).error;
  assert.match(bad([OWN[0]]), /2 to 8/);
  assert.match(bad([OWN[0], { name: ' ', cars: [POLO] }]), /needs a name/);
  assert.match(bad([OWN[0], { name: 'pro', cars: [POLO] }]), /two classes are called/);
  assert.match(bad([OWN[0], { name: 'Am', cars: [] }]), /at least one car for Am/);
  assert.match(bad([OWN[0], { name: 'Am', cars: [FOCUS] }]), /in two classes/);
  assert.match(bad([OWN[0], { name: 'Am', cars: ['Batmobile'] }]), /unknown car/);
});

test('the results by their classes', async () => {
  await world();
  const v = checkEvent(event({ classes: OWN }), catalog(rows, NOW), NOW).value;
  const ev = { ...row(v), stages: v.stages }, entry = (n, car) => ({ steam_id: sid(n), name: 'D' + n, car, status: 'finished', done: 1, started: NOW });
  const entries = [entry(1, FOCUS), entry(2, XSARA), entry(3, MINI), entry(4, AUDI)], times = [[1, 205], [2, 200], [3, 260], [4, 210]]
    .map(([n, s]) => ({ steam_id: sid(n), stage_no: 0, time_ms: s * 1000, penalty_ms: 0, created: NOW }));
  const all = eventStandings(ev, entries, times, NOW + H, []);
  assert.deepEqual(all.rows.map((r) => [r.car, r.cls, r.rank, r.clsRank]), [[XSARA, 'Pro', 1, 1], [FOCUS, 'Pro', 2, 2], [AUDI, 'Am', 3, 1], [MINI, 'Am', 4, 2]]);
  assert.deepEqual(groupStandings(ev, entries, times, NOW + H, [], ['Pro', 'Am'], []).map((g) => [g.name, g.rows.map((r) => r.car)]), [['Pro', [XSARA, FOCUS]], ['Am', [AUDI, MINI]]]);
});

test('a CUSTOM event: the exact cars, a community stage, its session made with them', async () => {
  const f = await world(), me = (s) => ({ ...f.db.prepare('SELECT * FROM players WHERE steam_id = ?').get(s) }), START = NOW + 2 * H;
  const ask = async (api, path, who, body, now = NOW) => {
    const url = new URL('https://acrdaily.com' + path), r = new Request(url, { method: body ? 'POST' : 'GET', ...(body ? { body: JSON.stringify(body) } : {}) });
    const res = await (api === customApi ? customApi(r, f.env, url.pathname, url, me(who), true, now) : liveApi(r, f.env, url.pathname, me(who), now));
    return { status: res.status, body: await res.json() };
  };
  const form = (ev) => ({ name: 'Friday Night', starts: START, maxDrivers: 5, gapS: 60, turnS: 20, breakMin: 2, firstMin: 5, public: true, crew: false, event: event({ opens: undefined, closes: undefined, ...ev }) });
  const series = (id) => customSeries(f.db.prepare('SELECT * FROM custom_events WHERE id = ?').get(id));
  // "Specific cars": those only (every car of their classes got in before)
  const one = await ask(customApi, '/api/custom', ANN, form({ cars: [XSARA, 'Peugeot 206 WRC', POLO] }));
  assert.equal(one.status, 200, JSON.stringify(one.body));
  assert.deepEqual(carsOfSeries(series(one.body.id)).map((c) => c.name).sort(), [XSARA, 'Peugeot 206 WRC', POLO].sort());
  assert.equal((await ask(liveApi, `/api/liverallies/cu${one.body.id}/${START}/signup`, BEN, { car: 'Skoda Fabia RS Rally2' })).status, 422);
  // their own classes, on a community stage
  const two = await ask(customApi, '/api/custom', ANN, form({ classes: OWN, rally: 'Poland', stages: [{ track: 'Mikolajki', day: 1, service: true, weather: 'Clear', time: '09:00' }] }));
  assert.equal(two.status, 200, JSON.stringify(two.body));
  const s = series(two.body.id), key = `/api/liverallies/${s.key}/${START}`;
  assert.deepEqual(carsOfSeries(s).map((c) => [c.name, c.cls]), OWN.flatMap((k) => k.cars.map((c) => [c, k.name])));
  const up = await ask(liveApi, `${key}/signup`, BEN, { car: FOCUS });
  assert.equal(up.status, 200, JSON.stringify(up.body));
  assert.equal(f.db.prepare('SELECT car FROM live_signups WHERE series = ? AND steam_id = ?').get(s.key, BEN).car, FOCUS);
  assert.equal((await ask(liveApi, `${key}/signup`, ANN, { car: 'Peugeot 206 WRC' })).status, 422);
  const drawn = drawSession(s, START, rows);
  assert.ok(drawn, 'the session can be made');
  assert.deepEqual([drawn.stages.map((x) => x.track), Object.keys(drawn.cars), drawn.car_classes], [['Mikolajki'], ['Pro', 'Am'], ['Pro', 'Am']]);
  // its form again, and the cars kept once someone has registered
  const mine = (await ask(customApi, `/api/custom/${two.body.id}`, ANN)).body;
  assert.deepEqual(mine.form.event.classes, OWN);
  const edit = (ev) => ask(customApi, `/api/custom/${two.body.id}/edit`, ANN, form({ rally: 'Poland', stages: [{ track: 'Mikolajki', day: 1, service: true, weather: 'Clear', time: '09:00' }], ...ev }));
  assert.equal((await edit({ classes: OWN })).status, 200);
  assert.equal((await edit({ classes: [{ name: 'Pro', cars: [XSARA, FOCUS, POLO] }, { name: 'Am', cars: [AUDI, MINI] }] })).status, 409, 'drivers have registered');
});

test('a spreadsheet: community cars with others, and "Pro: car; car | Am: car"; written back the same', async () => {
  await world();
  const cat = catalog(rows, NOW), head = ['Event', 'Opens', 'Closes', 'Car', 'Stage', 'Time', 'Weather'];
  const read = (car) => importEvents([head, ['Night', '2030-01-01 18:00', '2030-01-03 18:00', car, 'Wales Afon Bidno', '10:00', 'Clear']], cat, { mode: 'rally', now: NOW });
  const list = read(`${POLO}; ${FOCUS}`);
  assert.deepEqual([list.errors, list.events[0].body.cars], [[], [POLO, FOCUS]]);
  const text = `Pro: ${XSARA}; ${FOCUS} | Am: ${POLO}; ${AUDI}; ${MINI}`, own = read(text);
  assert.deepEqual([own.errors, own.events[0].body.classes], [[], OWN]);
  const v = checkEvent(event({ classes: OWN }), cat, NOW).value;
  assert.ok(JSON.stringify(exportEvents([row(v)], cat)).includes(JSON.stringify(text).slice(1, -1)), 'the same words');
  assert.match(read(`${XSARA} | Am: ${POLO}`).errors.map((e) => e.message || e.text || JSON.stringify(e)).join(), /needs a name/);
});

test('X7R1\'s Pumas in events: DRIVE asks for our own card of them, and DOWNLOADS has them once', async () => {
  const { env, db } = await world();
  for (const [ref, title, id, tel] of [['x-t', 'Ford Puma Rally1 (Tarmac)', 'X7R1Puma2024', 'Ford Puma Rally1 (Tarmac)'], ['x-g', 'Ford Puma Rally1 (Gravel)', 'X7R1PumaGravel2024', 'Ford Puma Rally1 (Gravel)']]) {
    db.prepare("INSERT INTO pool_mods (ref, source, kind, title, author, paks, stages, car, status, created, updated) VALUES (?, 'found', 'car', ?, 'X7R1', '[\"P\"]', '[]', ?, 'listed', 1, 1)").run(ref, title, JSON.stringify({ id, telemetry: tel, name: title }));
  }
  env.DB && db.prepare("DELETE FROM cache").run();
  await modsChanged(env, NOW + 1);
  const cat = catalog(rows, NOW), c = checkEvent(event({ cars: ['Ford Puma Rally1 (Tarmac)', FOCUS] }), cat, NOW);
  assert.equal(c.error, undefined);
  assert.deepEqual(eventOut(row(c.value), rows, NOW).cars.map((x) => [x.id, x.requires]).sort(), [['FordFocusWRC01', 'pool-focus'], ['X7R1Puma2024', 'x7r1-puma-rally1-nocam']]);
  const items = cards('', { app: '0.2.33' }).categories.find((x) => x.id === 'cars').items;
  assert.deepEqual(items.filter((x) => /puma/i.test(x.name)).map((x) => [x.id, x.carIds]), [['x7r1-puma-rally1-nocam', undefined]]);
  assert.ok(items.some((x) => x.id === 'pool-focus'));
});
