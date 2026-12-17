// CAREER > LICENCES (src/licences.js): five licences, Rookie's fifteen tests (five countries, three each, each with its
// own road written as pace notes), the stage's names as ACR Remixer makes them, medal times from the stage's length,
// and on a real SQLite (schema.sql) through the D1 stand-in: the stage's length kept, runs, each driver's best, the
// board, a licence earned (a medal on every test) and the next one opened, the gold licence.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { LC, LICENCES, buildFor, fnvTag, licencesApi, medalOf, medalTimes, sectionTime, stageMs, stageNames, testOf } from '../src/licences.js';
import { levelOf } from '../src/remixstages.js';
import { carByName } from '../src/cars.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 11, 7, 12, 0);

// each licence's gold times (s): short at first, longer as they get harder (the user, 7 Dec 2026)
const GOLD_S = { rookie: [13, 28], club: [18, 36], national: [25, 48], continental: [40, 68], world: [50, 92] };

// (LC.soon: the licences shown as coming soon; none since 12 Dec 2026, every licence open. The last test closes four)
const SOON = ['club', 'national', 'continental', 'world'];
LC.soon.clear();

test('five licences of fifteen tests: five countries, three each, every one its own road and words, longer as they go', () => {
  assert.deepEqual(LICENCES.map((l) => l.id), ['rookie', 'club', 'national', 'continental', 'world']);
  const all = LICENCES.flatMap((l) => l.tests);
  assert.equal(new Set(all.map((t) => stageNames(t).level)).size, 75, 'seventy-five different stages');
  let before = 0;
  for (const lic of LICENCES) {
    const r = lic.tests;
    assert.equal(r.length, 15, lic.id);
    assert.deepEqual(r.map((t) => t.n), Array.from({ length: 15 }, (_, i) => i + 1));
    const rallies = r.map((t) => levelOf(t.level).rally);
    assert.deepEqual([...new Set(rallies)], ['Wales', 'Greece', 'Alsace', 'Sweden', 'Monte Carlo'], lic.id);
    for (const x of new Set(rallies)) assert.equal(rallies.filter((y) => y === x).length, 3, x);
    const [lo, hi] = GOLD_S[lic.id];
    for (const t of r) {
      assert.ok(carByName(t.car), t.car);
      assert.ok(t.title && t.focus && t.objective && t.learn, t.title);
      assert.ok(t.gold >= lo * 1000 && t.gold <= hi * 1000, `${lic.id} ${t.n}: gold ${t.gold}`);
      assert.ok(t.m >= 200 && t.m <= 3500, `${t.n}: ${t.m} m`);
      assert.match(t.notes, /^((\d+|[LR][1-6]|long|short|tightens|opens|into|crest|dip)( |$))+$/, t.notes);
    }
    const mean = r.reduce((a, t) => a + t.gold, 0) / r.length;
    assert.ok(mean > before, `${lic.id}: longer than the licence before`);
    before = mean;
  }
  // the Scandinavian flick: taught in Club, asked for again after
  assert.match(testOf('club-10').test.title, /Scandinavian flick/);
  assert.ok(all.filter((t) => /flick/i.test(t.title + t.focus)).length >= 4);
});

test('the stage\'s names as ACR Remixer gives them: SGN + FNV-1a of the notes + the stage', () => {
  assert.equal(fnvTag('150 l4 150 r4 150 l3 150 r3 120'), 'AA0375C8');   // (the remixer's own _fnv_tag, run on it)
  const n = stageNames({ level: 'WalesS4HafrenSouth', notes: '150 L4 150 R4  150 L3 150 R3 120' });
  assert.deepEqual(n, { level: 'SGNAA0375C8HafrenSouth', stageId: 'SGNAA0375C8HafrenSouthFullForward',
    trackPrefix: 'Wales Hafren South · from paceno' });
  assert.ok(LC.remixer === '0.4.5' || LC.remixer.startsWith('0.4.5-acrd'), 'pace notes from 0.4.5 (ACR DAILY\'s own build of it from 11 Dec 2026)');
});

test('medal times start to finish: gold 4 % over the test\'s time, silver 14 % over, bronze 38 % over; the section driven, from its trace', () => {
  // (timed start line to finish line, 13 Dec 2026: the model's section time with the standing start and the 20 m to
  // the lines, 2.5 s + 20 m at its average speed)
  assert.equal(stageMs({ gold: 60000, m: 1200 }), 60000 + 2500 + 1000);
  assert.equal(stageMs({ gold: 60000, m: 1200, tune: 0.95 }), Math.round(63500 * 0.95), 'a test tuned on real runs (LC.tune)');
  assert.equal(LICENCES[0].tests[0].tune, 0.95, 'R1: quicker than the model');
  const m = medalTimes({ gold: 60000 - 2500 });
  assert.deepEqual(m, { gold: 62400, silver: 68400, bronze: 82800 });
  assert.equal(medalTimes({ gold: 15800 - 2500 }).gold, 16400, 'to 0.1 s');
  // a route of 1600 m along x; the section 400 to 800 m; a run at 20 m/s: 20 s on it
  const stage = { route: JSON.stringify(Array.from({ length: 161 }, (_, i) => [i * 10, 0])), length_m: 1600, section_from: 400, section_to: 800 };
  const tr = Array.from({ length: 321 }, (_, i) => [i * 250, i * 5, 0, 72, 0]);
  assert.ok(Math.abs(sectionTime(tr, stage) - 20000) <= 300, String(sectionTime(tr, stage)));
  assert.equal(sectionTime(tr.slice(0, 100), stage), null, 'never got to its end');
  assert.equal(sectionTime(tr, { ...stage, section_from: null }), null);
  assert.deepEqual([medalOf(m, 61000), medalOf(m, 62400), medalOf(m, 65000), medalOf(m, 68400), medalOf(m, 72000), medalOf(m, 82800), medalOf(m, 90000)],
    ['gold', 'gold', 'silver', 'silver', 'bronze', 'bronze', null]);
});

// (index.js's appVersionOf and olderThan, as its ttDeps gives them)
const appVersion = (req) => ((req.headers.get('User-Agent') || '').match(/ACR-Daily\/(\d+(?:\.\d+)*)/) || [])[1] || null;
const olderThan = (v, min) => {
  const a = v.split('.').map(Number), b = min.split('.').map(Number);
  for (let i = 0; i < Math.max(a.length, b.length); i++) if ((a[i] || 0) !== (b[i] || 0)) return (a[i] || 0) < (b[i] || 0);
  return false;
};

function world() {
  const f = fakeD1();
  for (let i = 1; i <= 3; i++) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'Driver ' + i);
  const json = (data, status = 200) => ({ status, data });
  const err = (msg, status = 400) => ({ status, data: { error: msg } });
  const deps = { json, err, splits: [0.25, 0.5, 0.75], tooOld: () => null, appVersion, olderThan };
  const me = (i) => f.db.prepare('SELECT * FROM players WHERE steam_id = ?').get(sid(i));
  // (as this app: it can fetch the remixer the tests are made with now, LC.build)
  const call = (method, path, { who = null, body, query = '', remixers = `0.4.5-acrd.1,${LC.build}`, app = null } = {}) => {
    const url = new URL('https://acrdaily.test' + path + query);
    const req = new Request(url, { method, headers: { 'X-ACR-Remixers': remixers,
      ...(app ? { 'User-Agent': `ACR-Daily/${app} public` } : {}) },
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
    return licencesApi(req, f.env, path, url, who ? me(who) : null, true, NOW, deps);
  };
  return { ...f, call };
}
// (a test's stage as the remixer makes it: its section the notes' length less 2 m (testOf(id).test.m - 2), here a quarter
// of a straight road along x; a run's time is the game's clock, start line to finish line, the section a quarter of it)
const stageOf = (id) => {
  const s = testOf(id, new Set()).test.m - 2, L = 4 * s, n = Math.ceil(L / 10) + 1;
  return { route: Array.from({ length: n }, (_, i) => [i * L / (n - 1), 0]), lengthM: L, section: [s, 2 * s] };
};
const STAGE = stageOf('rookie-01');
const SECTION = STAGE.section;
const run = (ch, totalMs, o = {}) => {
  const L = stageOf(ch.test).lengthM;
  return { challengeId: ch.id, track: ch.trackPrefix + 'tes · 1.6 km', car: ch.car, status: 'finished',
    clockMs: totalMs, resets: 0, totalMs, startedAt: NOW / 1000 - 120, official: { timeMs: totalMs, penaltyMs: 0 },
    trace: Array.from({ length: 645 }, (_, i) => [i * totalMs / 644, i * L / 644, 0, 60, 0]), ...o };
};

test('a test driven: its length kept from the first app, runs, each driver\'s best on the board with its medal', async () => {
  const w = world();
  let o = (await w.call('GET', '/api/licences')).data;
  assert.deepEqual(o.licences.map((l) => [l.id, l.open, l.comingSoon]),
    [['rookie', true, false], ['club', true, false], ['national', true, false], ['continental', true, false], ['world', true, false]],
    'every licence open from the start (the user, 12 Dec 2026: "Make all 75 tests available")');
  const ch = o.licences[0].tests[0];
  assert.equal(ch.id, 'lc:rookie-01');
  assert.deepEqual(ch.medals, medalTimes(testOf('rookie-01').test), 'known from the start');
  assert.equal(ch.section, null, 'no section yet');
  assert.equal((await w.call('POST', '/api/licences/runs', { who: 1, body: run(ch, 14000) })).status, 409, 'its stage not known yet');
  assert.deepEqual(ch.remix, { level: 'WalesS4HafrenSouth', notes: '200 R3 80', version: LC.build,
    name: stageNames(testOf('rookie-01').test).level, stageId: stageNames(testOf('rookie-01').test).stageId });
  assert.equal((await w.call('POST', '/api/licences/route', { body: { test: 'rookie-01', ...STAGE } })).status, 401);
  assert.equal((await w.call('POST', '/api/licences/route', { who: 1, body: { test: 'rookie-01', ...STAGE, section: [700, 600] } })).status, 400);
  // (not this test's road: a section shorter than its notes, or a line not as long as it says: refused)
  assert.equal((await w.call('POST', '/api/licences/route', { who: 1, body: { test: 'rookie-01', ...STAGE, section: [SECTION[0], SECTION[0] + 100] } })).status, 400);
  assert.equal((await w.call('POST', '/api/licences/route', { who: 1, body: { test: 'rookie-01', ...STAGE, lengthM: STAGE.lengthM + 300 } })).status, 400);
  assert.equal((await w.call('POST', '/api/licences/route', { who: 1, body: { test: 'rookie-01', ...STAGE } })).data.lengthM, STAGE.lengthM);
  assert.equal((await w.call('POST', '/api/licences/route', { who: 2, body: { test: 'rookie-01', ...stageOf('rookie-01'), route: STAGE.route.map(([x, z]) => [x, z + 5]) } })).data.lengthM, STAGE.lengthM,
    'the first stays');
  o = (await w.call('GET', '/api/licences', { who: 1 })).data;
  const t1 = o.licences[0].tests[0];
  assert.deepEqual(t1.section, SECTION);
  // runs: the wrong car, refused; one with a respawn, not counted; a slow one, then a faster one: the game's clock
  assert.equal((await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, 20000, { car: 'Lancia Stratos HF' }) })).status, 422);
  assert.equal((await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, 15000, { resets: 1 }) })).data.counted, false);
  let r = (await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, t1.medals.bronze - 1000) })).data;
  assert.deepEqual([r.medal, r.rank, r.best], ['bronze', 1, true]);
  assert.ok(Math.abs(r.totalMs - (t1.medals.bronze - 1000)) < 400, String(r.totalMs));
  r = (await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, t1.medals.bronze + 5000) })).data;
  assert.deepEqual([r.medal, r.best, r.bestMedal], [null, false, 'bronze'], 'slower: the best stays');
  r = (await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, t1.medals.gold - 1000) })).data;
  assert.deepEqual([r.medal, r.best], ['gold', true]);
  await w.call('POST', '/api/licences/runs', { who: 2, body: run(t1, t1.medals.silver - 500) });
  const b = (await w.call('GET', '/api/licences/board', { query: '?test=rookie-01' })).data;
  assert.deepEqual(b.entries.map((e) => [e.name, e.rank, e.medal, e.runs]), [['Driver 1', 1, 'gold', 3], ['Driver 2', 2, 'silver', 1]]);
  assert.equal((await w.call('GET', '/api/licences/board', { query: '?test=rookie-99' })).status, 404);
  const mine = (await w.call('GET', '/api/licences', { who: 1 })).data.licences[0];
  assert.deepEqual([mine.passed, mine.golds, mine.earned, mine.tests[0].me.medal, mine.tests[0].me.runs], [1, 1, false, 'gold', 3]);
});

test('Rookie earned with a medal on all fifteen (bronze is a pass); gold on all: the gold licence', async () => {
  const w = world();
  const tests = (await w.call('GET', '/api/licences')).data.licences[0].tests;
  for (const ch of tests) {
    await w.call('POST', '/api/licences/route', { who: 1, body: { test: ch.test, ...stageOf(ch.test) } });
  }
  const withMedals = (await w.call('GET', '/api/licences')).data.licences[0].tests;
  for (const ch of withMedals.slice(0, 14)) {
    assert.equal((await w.call('POST', '/api/licences/runs', { who: 3, body: run(ch, ch.medals.bronze - 800) })).data.medal, 'bronze', ch.test);
  }
  let l = (await w.call('GET', '/api/licences', { who: 3 })).data.licences;
  assert.deepEqual([l[0].earned, l[0].passed], [false, 14], 'fourteen medals: not yet');
  await w.call('POST', '/api/licences/runs', { who: 3, body: run(withMedals[14], withMedals[14].medals.bronze - 800) });
  l = (await w.call('GET', '/api/licences', { who: 3 })).data.licences;
  assert.deepEqual([l[0].earned, l[0].gold, l[0].passed, l[0].golds], [true, false, 15, 0], 'bronze everywhere: earned');
  for (const ch of withMedals) await w.call('POST', '/api/licences/runs', { who: 3, body: run(ch, ch.medals.gold - 800) });
  l = (await w.call('GET', '/api/licences', { who: 3 })).data.licences;
  assert.deepEqual([l[0].earned, l[0].gold, l[0].golds], [true, true, 15], 'gold everywhere: the gold licence');
});

test('a few tests start with the car already broken: parts the game knows, a slower gold, sent to the app', () => {
  const all = LICENCES.flatMap((l) => l.tests.map((t) => [l, t]));
  const broken = all.filter(([, t]) => t.damage);
  assert.deepEqual(broken.map(([l, t]) => `${l.id}-${t.n}`), ['club-5', 'national-7', 'continental-5', 'world-9']);
  for (const [l, t] of broken) {
    for (const [k, v] of Object.entries(t.damage)) {
      assert.ok(['Engine', 'GearBox', 'Radiator'].includes(k), k);
      assert.ok(v > 0 && v < 100, `${k} ${v}`);
    }
    assert.doesNotMatch(t.focus, /broken/i, 'never "broken" (it reads as a broken stage): the damage is in its words');
    assert.ok(t.objective.includes('before you start'), t.title);
    const o = testOf(`${l.id}-${String(t.n).padStart(2, '0')}`);
    assert.deepEqual(o.test.damage, t.damage);
  }
  assert.equal(all.filter(([l]) => l.id === 'rookie').some(([, t]) => t.damage), false, 'Rookie: always a whole car');
});

test('a driver\'s licence for their page: the highest earned, gold, the next one\'s progress', async () => {
  const { licenceFrom, holdingsOf, LICENCES, medalTimes, testId } = await import('../src/licences.js');
  assert.deepEqual(licenceFrom(holdingsOf([])), { id: null, name: null, gold: false, tier: 0,
    next: { id: 'rookie', name: LICENCES[0].name, medalled: 0, golds: 0, total: LICENCES[0].tests.length } });
  const rows = LICENCES[0].tests.map((t, i) => ({ test: testId(LICENCES[0], t), total_ms: medalTimes(t).gold - (i ? 0 : 1), at: i }));
  const L = licenceFrom(holdingsOf(rows));
  assert.equal(L.id, 'rookie');
  assert.equal(L.gold, true);
  assert.equal(L.tier, 1);
  assert.equal(L.next.id, 'club');
  assert.equal(L.next.medalled, 0);
});

test('a new remixer version: each test\'s stage made again and sent by the first app that makes it', async () => {
  const w = world();
  w.db.prepare(`INSERT INTO lc_stages (test, remixer, length_m, route, section_from, section_to, by, at)
    VALUES ('rookie-01', '0.4.5', 999, '[]', 100, 300, '9', 0)`).run();
  let o = (await w.call('GET', '/api/licences', { who: 1 })).data;
  assert.equal(o.licences[0].tests[0].section, null, 'another version\'s stage: not this one');
  assert.equal((await w.call('POST', '/api/licences/route', { who: 1, body: { test: 'rookie-01', ...STAGE } })).data.lengthM, STAGE.lengthM);
  assert.equal((await w.call('POST', '/api/licences/route', { who: 2, body: { test: 'rookie-01', ...STAGE, route: STAGE.route.map(([x, z]) => [x, z + 5]) } })).data.lengthM, STAGE.lengthM,
    'then the first of this version stays');
  o = (await w.call('GET', '/api/licences', { who: 1 })).data;
  assert.deepEqual(o.licences[0].tests[0].section, SECTION);
});

test('a Single Rally Stage\'s run: no official result from the game, the clock start to finish all the same; a clock too quick refused', async () => {
  const w = world();
  const t1 = (await w.call('GET', '/api/licences')).data.licences[0].tests[0];
  assert.equal(t1.mode, 'single');
  await w.call('POST', '/api/licences/route', { who: 1, body: { test: 'rookie-01', ...STAGE } });
  const r = (await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, 20000, { official: undefined }) })).data;
  assert.equal(r.counted, true);
  assert.ok(Math.abs(r.totalMs - 20000) <= 300, String(r.totalMs));
  assert.equal((await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, 20000, { official: undefined, clockMs: 0 }) })).status, 422);
  assert.equal((await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, 20000, { official: undefined, clockMs: 3000, totalMs: 3000 }) })).status, 422,
    'quicker than 250 km/h start to finish');
  assert.equal((await w.call('POST', '/api/licences/runs', { who: 1, body: run(t1, 20000, { official: undefined, resets: 2 }) })).data.counted, false);
});

test('licences coming soon (LC.soon): shown without tests, closed, not driven; Rookie open', async () => {
  for (const id of SOON) LC.soon.add(id);
  try {
    assert.deepEqual([...LC.soon], ['club', 'national', 'continental', 'world']);
    const w = world();
    // (an app before LC.openApp: the website sees what the newest public app sees)
    const OLD = { app: '0.2.15', remixers: '0.4.5-acrd.1,0.4.5-acrd.15' };
    const d = (await w.call('GET', '/api/licences', { who: 1, ...OLD })).data;
    const [rookie, club] = d.licences;
    assert.equal(rookie.open, true);
    assert.equal(rookie.tests.length, 15);
    for (const l of d.licences.slice(1)) {
      assert.equal(l.comingSoon, true, l.id);
      assert.equal(l.open, false, l.id);
      assert.deepEqual(l.tests, [], l.id);
    }
    assert.equal(club.total, 15);
    assert.equal(testOf('club-01'), null);
    assert.ok(testOf('rookie-01'));
    assert.equal((await w.call('GET', '/api/licences/board', { query: '?test=club-01', ...OLD })).status, 404);
  } finally {
    LC.soon.clear();
  }
});

test('licences coming soon for the public apps, all 75 open to the test builds (LC.openApp, the user 13 Dec 2026)', async () => {
  const st = stageOf('club-01');
  for (const id of SOON) LC.soon.add(id);
  try {
    assert.equal(LC.openApp, '0.2.16');
    const w = world();
    const opened = async (app, remixers) => (await w.call('GET', '/api/licences', { who: 1, app, ...(remixers ? { remixers } : {}) }))
      .data.licences.map((l) => l.open);
    assert.deepEqual(await opened('0.2.13.3'), [true, true, true, true, true], 'a test build (after the release out now)');
    assert.deepEqual(await opened('0.2.14.1'), [true, true, true, true, true], 'a test build');
    assert.deepEqual(await opened('0.2.15'), [true, false, false, false, false], 'the public 0.2.15: Rookie only (the user, 13 Dec 2026)');
    assert.deepEqual(await opened('0.2.16'), [true, true, true, true, true], 'the next public one');
    assert.deepEqual(await opened('0.2.14'), [true, false, false, false, false], 'the public 0.2.14');
    // (an app that can't make them timed start to finish (LC.stageTimed): every licence coming soon, update first)
    assert.deepEqual(await opened('0.2.13', '0.4.5-acrd.1,0.4.5-acrd.5'), [false, false, false, false, false], 'the public 0.2.13');
    assert.deepEqual(await opened('0.2.14.6', '0.4.5-acrd.1,0.4.5-acrd.12'), [false, false, false, false, false], 'a build timing the section only');
    assert.deepEqual(await opened('0.2.14.1', '0.4.5-acrd.1'), [false, false, false, false, false], 'no remixer that makes them right');
    // (the website: as the newest public app, 0.2.16, sees them; the user 14 Dec 2026: "the licences should already be
    // open for outside of rookies")
    const site = (await w.call('GET', '/api/licences', { who: 1, remixers: '' })).data.licences;   // (no app: no remixers either)
    assert.deepEqual(site.map((l) => l.open), [true, true, true, true, true], 'the website');
    assert.equal(site[1].tests.length, 15, 'the website: Club\'s tests');
    assert.equal((await w.call('GET', '/api/licences/board', { query: '?test=club-01', remixers: '' })).status, 200);
    const t = (await w.call('GET', '/api/licences', { who: 1, app: '0.2.14.1' })).data.licences[1].tests[0];
    assert.equal(t.test, 'club-01');
    assert.equal((await w.call('GET', '/api/licences/board', { query: '?test=club-01', app: '0.2.14.1' })).status, 200);
    assert.equal((await w.call('GET', '/api/licences/board', { query: '?test=club-01', app: '0.2.14' })).status, 404);
    const route = (app) => w.call('POST', '/api/licences/route', { who: 1, app,
      body: { test: 'club-01', route: st.route, lengthM: st.lengthM, section: st.section } });
    assert.equal((await route('0.2.14')).status, 404);
    assert.equal((await route('0.2.14.1')).status, 200);
    assert.equal((await w.call('POST', '/api/licences/runs', { who: 1, app: '0.2.14', body: run(t, 20000) })).status, 400);
    assert.equal((await w.call('POST', '/api/licences/runs', { who: 1, app: '0.2.14.6', remixers: '0.4.5-acrd.1,0.4.5-acrd.12', body: run(t, 20000) })).status, 426,
      'a run timed the old way: update first');
    const r = await w.call('POST', '/api/licences/runs', { who: 1, app: '0.2.14.1', body: run(t, 20000) });
    assert.equal(r.data.counted, true, JSON.stringify(r.data));
  } finally {
    LC.soon.clear();
  }
});

// ACR Remixer's own check on a road written as pace notes (remixer/stagegen/build/synth.py pacenote_plan and
// generate_middle): it refuses one that comes back within 70 m of itself (points more than 210 m apart along it), as
// rookie-03's "100 R1 long 80" did (11 Dec 2026: "can't drive a stage"). Ported here so every test is checked.
const SEV_R = { 1: [14, 25], 2: [25, 40], 3: [40, 60], 4: [60, 100], 5: [100, 160], 6: [160, 280] };
function notesRoad(text, ds = 2) {
  const toks = text.replace(/,/g, ' ').split(/\s+/).filter(Boolean);
  const kap = [];
  let gap = 40, pending = false;
  const straight = (m) => { for (let k = 0; k < Math.floor(m / ds); k++) kap.push(0); };
  const lin = (a, b, n) => Array.from({ length: n }, (_, i) => (n === 1 ? a : a + (b - a) * i / (n - 1)));
  for (let i = 0; i < toks.length;) {
    const t = toks[i++].toLowerCase();
    if (/^\d+(\.\d+)?$/.test(t)) { straight(+t); gap = 0; continue; }
    if (t === 'into') { gap = 0; continue; }
    if (t === 'crest' || t === 'dip') { pending = true; continue; }
    const m = t.match(/^([lr])([1-6])$/);
    assert.ok(m, `pace note ${t} not understood`);
    if (gap) straight(gap);
    gap = 40;
    const d = m[1] === 'l' ? -1 : 1, sev = +m[2], mods = new Set();
    while (i < toks.length && ['long', 'short', 'tightens', 'opens'].includes(toks[i].toLowerCase())) mods.add(toks[i++].toLowerCase());
    const r = (SEV_R[sev][0] + SEV_R[sev][1]) / 2;
    const ang = ((sev <= 2 ? 110 : 60) * Math.PI / 180) * (mods.has('long') ? 1.6 : mods.has('short') ? 0.5 : 1);
    const arc = r * ang, ramp = Math.min(Math.max(0.25 * arc, 10), 60);
    const nR = Math.max(Math.floor(ramp / ds), 1), nC = Math.max(Math.floor((arc - ramp) / ds), 1);
    const f = lin(1, mods.has('tightens') ? 0.7 : mods.has('opens') ? 1.4 : 1, nC);
    kap.push(...lin(0, d / r, nR), ...f.map((x) => d / (r * x)), ...lin(d / (r * f[nC - 1]), 0, nR));
    if (pending) { for (let k = 0; k < 30; k++) kap.push(0); pending = false; }   // (the rise / drop after it)
  }
  straight(40);
  const pts = [[0, 0]];
  let h = 0;
  for (let i = 1; i < kap.length; i++) {
    h += kap[i - 1] * ds;
    const [x, y] = pts[i - 1];
    pts.push([x + Math.cos(h) * ds, y + Math.sin(h) * ds]);
  }
  return pts;
}
const comesBack = (pts, clearance = 70, ds = 2) => {
  const apart = Math.ceil(3 * clearance / ds);
  for (let i = 0; i < pts.length; i++) {
    for (let j = i + apart + 1; j < pts.length; j++) {
      if (Math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]) < clearance) return true;
    }
  }
  return false;
};

test('every test\'s road can be built: ACR Remixer\'s length, and never back within 70 m of itself', () => {
  assert.equal(comesBack(notesRoad('100 R1 long 80')), true, 'the old Rookie 03: refused by the remixer');
  for (const lic of LICENCES) {
    for (const t of lic.tests) {
      const pts = notesRoad(t.notes);
      assert.equal(pts.length * 2, t.m, `${lic.id}-${t.n}: its length as the remixer makes it`);
      assert.equal(comesBack(pts), false, `${lic.id}-${t.n} (${t.notes}): comes back near itself`);
    }
  }
});

test('an app that can fetch the new remixer makes the tests with it; the stages stay keyed by the old one', () => {
  const req = (v) => ({ headers: new Map(v == null ? [] : [['X-ACR-Remixers', v]]) });
  assert.equal(buildFor(req('0.4.3,0.4.5,0.4.5-acrd.1,0.4.5-acrd.2,0.4.5-acrd.3,0.4.5-acrd.4,0.4.5-acrd.5,0.4.5-acrd.6,0.4.5-acrd.7,0.4.5-acrd.8,0.4.5-acrd.9,0.4.5-acrd.10,0.4.5-acrd.11,0.4.5-acrd.12,0.4.5-acrd.13,0.4.5-acrd.14,0.4.5-acrd.15,0.4.5-acrd.16,0.4.5-acrd.17,0.4.5-acrd.18,0.4.5-acrd.19')), LC.build);
  assert.equal(buildFor(req('0.4.5-acrd.1,0.4.5-acrd.14,0.4.5-acrd.15,0.4.5-acrd.16,0.4.5-acrd.17')), '0.4.5-acrd.15',
    'the 0.2.18 app before it fetches acrd.19: its stages, timed all the same');
  assert.equal(buildFor(req('0.4.5-acrd.1,0.4.5-acrd.12,0.4.5-acrd.13,0.4.5-acrd.14')), '0.4.5-acrd.14',
    'the 0.2.15 app before it fetches acrd.15: Fredriksberg stops 9 m after the finish, timed all the same');
  assert.equal(buildFor(req('0.4.5-acrd.1,0.4.5-acrd.12,0.4.5-acrd.13')), '0.4.5-acrd.13', 'an app knowing acrd.13 only: timed start to finish all the same');
  assert.equal(buildFor(req('0.4.5-acrd.1,0.4.5-acrd.12')), '0.4.5-acrd.12', 'v0.2.14.6: the section timed only');
  assert.equal(buildFor(req('0.4.5-acrd.1,0.4.5-acrd.7,0.4.5-acrd.9,0.4.5-acrd.10')), '0.4.5-acrd.10', 'the v0.2.14.3 test build');
  assert.equal(buildFor(req('0.4.5-acrd.1,0.4.5-acrd.5,0.4.5-acrd.6,0.4.5-acrd.7,0.4.5-acrd.8,0.4.5-acrd.9')), '0.4.5-acrd.9',
    'the v0.2.14.1 test build');
  assert.equal(buildFor(req('0.4.5-acrd.1,0.4.5-acrd.5,0.4.5-acrd.6,0.4.5-acrd.7')), '0.4.5-acrd.7', 'the 0.2.14 app');
  assert.equal(buildFor(req('0.4.5-acrd.1,0.4.5-acrd.5,0.4.5-acrd.6')), '0.4.5-acrd.6');
  assert.equal(buildFor(req('0.4.3,0.4.5,0.4.5-acrd.1,0.4.5-acrd.2,0.4.5-acrd.3,0.4.5-acrd.4,0.4.5-acrd.5')), '0.4.5-acrd.5',
    'the 0.2.13 app: the newest build it knows');
  assert.equal(buildFor(req('0.4.3,0.4.5,0.4.5-acrd.1,0.4.5-acrd.2,0.4.5-acrd.3,0.4.5-acrd.4')), LC.remixer, 'an app without it: as before');
  assert.equal(buildFor(req(null)), LC.remixer);
  assert.equal(LC.build, '0.4.5-acrd.19');
  assert.deepEqual(LC.stageTimed, ['0.4.5-acrd.13', '0.4.5-acrd.14', '0.4.5-acrd.15', '0.4.5-acrd.18', '0.4.5-acrd.19']);
  assert.deepEqual(LC.older, ['0.4.5-acrd.18', '0.4.5-acrd.15', '0.4.5-acrd.14', '0.4.5-acrd.13', '0.4.5-acrd.12', '0.4.5-acrd.11', '0.4.5-acrd.10', '0.4.5-acrd.9', '0.4.5-acrd.8', '0.4.5-acrd.7', '0.4.5-acrd.6', '0.4.5-acrd.5']);
  assert.equal(LC.remixer, '0.4.5-acrd.1');
});
test('an app without the new remixer sees Rookie only, built as before', async () => {
  const w = world();
  const o = (await w.call('GET', '/api/licences', { remixers: '0.4.3,0.4.5,0.4.5-acrd.1,0.4.5-acrd.2' })).data;
  assert.deepEqual(o.licences.map((l) => [l.id, l.open]), [['rookie', true], ['club', false], ['national', false],
    ['continental', false], ['world', false]]);
  assert.equal(o.licences[0].tests[0].remix.version, LC.remixer);
});