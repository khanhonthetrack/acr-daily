// Hidden events (src/hidden.js): a league event's weather, times and stage names kept from the drivers until it ends;
// shown to the league's staff, and to a driver once their app asks for them on DRIVE (POST /api/events/:id/reveal).
// On a real SQLite (schema.sql, node:sqlite) through a stand-in for D1.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { checkHide } from '../src/leagues.js';
import { leaguesApi } from '../src/leaguesapi.js';
import { maskRows, viewHide } from '../src/hidden.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 10, 8, 18, 0);
const [ANN, BEN, CID] = [sid(1), sid(2), sid(3)];   // Ann runs the league, Ben drives in it, Cid is not in it
const STAGES = [{ track: 'Wales Afon Biga', day: 1, service: true, weather: 'Clear', time: '09:00' },
  { track: 'Wales Sweet Lamb', day: 1, service: false, weather: 'LightRain', time: '10:00' }];
const ALL = { weather: true, times: true, stages: true };

function world(hide = ALL) {
  const f = fakeD1();
  const { db } = f;
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben'], [CID, 'Cid']]) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  db.prepare("INSERT INTO leagues (id, name, owner, public, code, created, kind) VALUES ('pub00001', 'Club', ?, 1, 'CODE0001', 0, 'league')").run(ANN);
  db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES ('pub00001', ?, 0, 'member'), ('pub00001', ?, 0, 'member')").run(ANN, BEN);
  db.prepare(`INSERT INTO routes (track, points, length, updated, stage_id) VALUES ('Wales Sweet Lamb', '[[0,0],[1,0]]', 4321.4, 0, NULL),
    ('Wales Afon Biga', '[[0,0],[1,0]]', 9876.2, 0, NULL)`).run();
  const id = db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created, hide)
    VALUES ('pub00001', 'Round 1', 'Wales', 'Ford Fiesta Rally2', '{}', ?, ?, ?, 0, ?)`).run(JSON.stringify(STAGES), NOW - 3600000,
    NOW + 86400000, hide ? JSON.stringify(hide) : null).lastInsertRowid;
  // Ann has finished it; she is on the live map just after the finish
  db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, on_stage, total_ms, started, updated)
    VALUES (?, ?, 'Ford Fiesta Rally2', 'finished', 2, NULL, 400000, 0, 0)`).run(id, ANN);
  db.prepare(`INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, splits, started, created)
    VALUES (?1, ?2, 0, 250000, 0, NULL, 0, 0), (?1, ?2, 1, 150000, 0, NULL, 0, 0)`).run(id, ANN);
  db.prepare(`INSERT INTO event_live (event_id, steam_id, stage_no, x, z, progress, total_ms, state, updated)
    VALUES (?, ?, 1, 5, 6, 1, 400000, 'finished', ?)`).run(id, ANN, NOW - 1000);
  return { ...f, id };
}

const call = async (env, path, me, { post = false, app = null, now = NOW } = {}) => {
  const url = new URL('https://acrdaily.com' + path);
  const req = new Request(url, { method: post ? 'POST' : 'GET', headers: app ? { 'User-Agent': `ACR-Daily/${app} public` } : {},
    ...(post ? { body: '{}' } : {}) });
  const res = await leaguesApi(req, env, url.pathname, url, me && { steam_id: me, name: 'x' }, true, now);
  return { status: res.status, body: await res.json() };
};

test('the form: everything hidden unless the maker says otherwise', () => {
  assert.deepEqual(checkHide(undefined), ALL);
  assert.deepEqual(checkHide({ weather: false }), { weather: false, times: true, stages: true });
  assert.equal(checkHide({ weather: false, times: false, stages: false }), null);
  assert.equal(viewHide(ALL, { staff: true }), null);
  assert.deepEqual(viewHide(ALL, { knows: true }), { weather: false, time: false, stages: false, results: true });
});

test('WATCH\'s list: who is on a stage now, only where the asker may look', async () => {
  const live = (db, id) => db.prepare(`INSERT INTO event_live (event_id, steam_id, stage_no, x, z, progress, total_ms, state, updated)
    VALUES (?, ?, 1, 5, 6, 0.4, 90000, 'live', ?)`).run(id, BEN, NOW - 2000);   // (SS2: event_live counts from 0, the list from 1)
  const hidden = world();
  live(hidden.db, hidden.id);
  const kept = (await call(hidden.env, '/api/events/live', CID)).body;
  assert.deepEqual(kept.drivers, [], 'its stages kept from Cid');
  assert.deepEqual(kept.hidden.map((k) => [Object.keys(k).sort().join(), k.eventId, k.drivers]), [['drivers,event,eventId,kind,league', hidden.id, 1]],
    'but that somebody is on one, or WATCH looks broken (#240); not who, nor which stage');
  assert.deepEqual((await call(hidden.env, '/api/events/live', BEN)).body.hidden, [], 'Ben himself: nobody else is');
  assert.deepEqual((await call(hidden.env, '/api/events/live', ANN)).body.hidden, []);
  hidden.db.prepare('UPDATE leagues SET unlisted = 1').run();
  assert.deepEqual((await call(hidden.env, '/api/events/live', CID)).body.hidden, [], 'a hidden rally: not even its name');
  const own = (await call(hidden.env, '/api/events/live', ANN)).body.drivers;          // (the league's owner sees them)
  assert.deepEqual(own.map((d) => [d.name, d.stageNo, d.stage.track, d.stage.weather, d.totalMs, d.kind]),
    [['Ben', 2, 'Wales Sweet Lamb', 'LightRain', 90000, 'league']]);   // (staff: times too)
  const open = world(null);
  live(open.db, open.id);
  const any = (await call(open.env, '/api/events/live', CID)).body.drivers;
  assert.deepEqual(any.map((d) => [d.name, d.stage.name, d.totalMs]), [['Ben', 'Sweet Lamb', 90000]]);
  assert.deepEqual((await call(open.env, '/api/events/live', null)).body.drivers.length, 1, 'signed out: the public ones');
});

test('the event page: hidden from a stranger, shown in full to the league\'s owner', async () => {
  const { env, id } = world();
  const out = (await call(env, `/api/events/${id}`, CID)).body;
  assert.deepEqual(out.hidden, ALL);
  assert.equal(out.revealed, false);
  assert.equal(out.lengthM, null);
  assert.deepEqual(out.stages.map((s) => [s.no, s.name, s.track, s.weather, s.time, s.lengthM]),
    [[1, null, null, null, null, null], [2, null, null, null, null, null]]);
  const ann = out.standings.find((r) => r.steamId === ANN);
  assert.equal(ann.status, 'finished');
  assert.equal(ann.totalMs, null);
  assert.equal(ann.rank, null);
  assert.deepEqual(out.stageResults, []);
  const own = (await call(env, `/api/events/${id}`, ANN)).body;          // the owner (and its own time)
  assert.equal(own.revealed, true);
  assert.equal(own.stages[1].name, 'Sweet Lamb');
  assert.equal(own.standings[0].totalMs, 400000);
  assert.equal(own.standings[0].rank, 1);
});

test('the app: masked in the list, in full once DRIVE asks for it; an old app doesn\'t list it', async () => {
  const { env, id, db } = world();
  assert.equal((await call(env, '/api/me/events', BEN, { app: '0.0.24' })).body.events.length, 0);
  const listed = (await call(env, '/api/me/events', BEN, { app: '0.0.25' })).body.events[0];
  assert.equal(listed.revealed, false);
  assert.equal(listed.stages[0].stageId, null);
  assert.equal((await call(env, `/api/events/${id}/reveal`, BEN, { post: true, app: '0.0.24' })).status, 426);
  const full = await call(env, `/api/events/${id}/reveal`, BEN, { post: true, app: '0.0.25' });
  assert.equal(full.status, 200);
  assert.equal(full.body.stages[1].weather, 'LightRain');
  assert.equal(full.body.stages[0].time, '09:00');
  assert.ok(db.prepare('SELECT 1 FROM event_reveals WHERE event_id = ? AND steam_id = ?').get(id, BEN));
  const again = (await call(env, '/api/me/events', BEN, { app: '0.0.25' })).body.events[0];   // (from now on)
  assert.equal(again.revealed, true);
  assert.equal(again.stages[0].track, 'Wales Afon Biga');
  const page = (await call(env, `/api/events/${id}`, BEN)).body;   // the set-up, but still not Ann's time
  assert.equal(page.stages[0].name, 'Afon Biga');
  assert.equal(page.standings[0].totalMs, null);
});

test('over: everything shown; an event made before hidden events shows everything', async () => {
  const { env, id } = world();
  const after = (await call(env, `/api/events/${id}`, CID, { now: NOW + 86400000 + 31 * 60000 })).body;
  assert.equal(after.hidden, null);
  assert.equal(after.stages[0].name, 'Afon Biga');
  assert.equal(after.standings[0].totalMs, 400000);
  const old = world(null);
  const shown = (await call(old.env, `/api/events/${old.id}`, CID)).body;
  assert.equal(shown.hidden, null);
  assert.equal(shown.stages[1].weather, 'LightRain');
  assert.equal((await call(old.env, '/api/me/events', BEN, { app: '0.0.24' })).body.events.length, 1);
});

test('a copy starts from what its source was set to hide: its staff get it, open or over; its drivers see what it says', async () => {
  // (Timo, 21 Nov 2026, issue #111: a copy came up with all three ticked, so its drivers saw no times; fixed 22 Nov)
  const open = world(null);
  assert.deepEqual((await call(open.env, `/api/events/${open.id}`, ANN)).body.hideSet, { weather: false, times: false, stages: false });
  const ben = (await call(open.env, `/api/events/${open.id}`, BEN)).body;
  assert.equal(ben.hideSet, undefined, 'a driver: not theirs');
  assert.equal(ben.hidden, null);
  assert.equal(ben.standings[0].totalMs, 400000, "nothing hidden: the others' times");
  const over = world();                                  // (over: its hidden note gone, what it hid kept for a copy)
  const after = (await call(over.env, `/api/events/${over.id}`, ANN, { now: NOW + 86400000 + 31 * 60000 })).body;
  assert.equal(after.hidden, null);
  assert.deepEqual(after.hideSet, ALL);
});

test('the results kept: by name, only my own time', () => {
  const rows = [{ steamId: 'b', name: 'Zed', status: 'finished', rank: 1, gapMs: 0, totalMs: 1, penaltyMs: 0, stewardMs: 0, stages: [{ timeMs: 1, totalMs: 1, pos: 1, cumPos: 1 }] },
    { steamId: 'a', name: 'Amy', status: 'finished', rank: 2, gapMs: 5, totalMs: 6, penaltyMs: 0, stewardMs: 0, stages: [{ timeMs: 6, totalMs: 6, pos: 2, cumPos: 2 }] }];
  const m = maskRows(rows, 'b');
  assert.deepEqual(m.map((r) => [r.name, r.rank, r.totalMs, r.stages[0].totalMs, r.stages[0].pos]), [['Amy', null, null, null, null], ['Zed', null, 1, 1, null]]);
});

test('a cup: its matches hidden until the whole cup is over (every round races the same stages)', async () => {
  const { cupsApi, cupsTick } = await import('../src/cups.js');
  const { LIMITS } = await import('../src/leagues.js');
  const { env, db } = fakeD1();
  const now0 = Date.UTC(2026, 10, 9, 12, 0);
  const D = [sid(11), sid(12), sid(13), sid(14)];
  D.forEach((s, i) => db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, 'Driver ' + i));
  const spec = { rally: 'Wales', car: 'Ford Fiesta Rally2', car_class: null, rules: {}, hide: ALL,
    stages: [{ track: 'Wales Afon Biga', day: 1, service: true, weather: 'Clear', time: '12:00' }] };
  db.prepare("INSERT INTO leagues (id, name, owner, code, created, kind) VALUES ('hidcup01', 'Mini Cup', ?, 'CODE2346', 0, 'cup')").run(D[0]);
  db.prepare(`INSERT INTO cups (id, name, owner, size, fee, split, spec, starts, round_hours, status, created)
    VALUES ('hidcup01', 'Mini Cup', ?, 4, 0, '[100]', ?, ?, 24, 'open', 0)`).run(D[0], JSON.stringify(spec), now0 - 1);
  D.forEach((s) => db.prepare("INSERT INTO cup_entries (cup_id, steam_id, fee, joined) VALUES ('hidcup01', ?, 0, 0)").run(s));
  await cupsTick(env, now0);
  const evs = db.prepare("SELECT id, hide FROM league_events WHERE league_id = 'hidcup01'").all();
  assert.equal(evs.length, 2);
  assert.ok(evs.every((e) => JSON.parse(e.hide).stages), 'every match carries the cup\'s hide');
  const view = async (me, now) => {
    const url = new URL('https://acrdaily.com/api/cups/hidcup01');
    const res = await cupsApi(new Request(url), env, url.pathname, me && { steam_id: me }, true, now,
      { json: (d) => new Response(JSON.stringify(d)), err: (m, s = 400) => new Response(JSON.stringify({ error: m }), { status: s }) });
    return res.json();
  };
  const stranger = await view(sid(99), now0 + 1000);
  assert.equal(stranger.revealed, false);
  assert.deepEqual([stranger.stages[0].name, stranger.stages[0].weather, stranger.stages[0].time], [null, null, null]);
  assert.equal((await view(D[0], now0 + 1000)).stages[0].name, 'Afon Biga');   // (its maker)
  // round 1 closes: still hidden (round 2 races the same); the final closes: shown to everyone
  let now = now0;
  for (let round = 1; round <= 2; round++) {
    now += 25 * 3600000;
    db.prepare("UPDATE league_events SET closes = ? WHERE league_id = 'hidcup01'").run(now - LIMITS.graceMs - 1);
    await cupsTick(env, now);
    if (round === 1) assert.equal((await view(sid(99), now)).revealed, false);
  }
  assert.equal(db.prepare("SELECT status FROM cups WHERE id = 'hidcup01'").get().status, 'finished');
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM league_events WHERE league_id = 'hidcup01' AND hide IS NOT NULL").get().n, 0);
  const over = await view(sid(99), now);
  assert.equal(over.hidden, null);
  assert.equal(over.stages[0].name, 'Afon Biga');
});

test('a cup that draws each round\'s stages: a round over, its stage names, weather and results shown; the time of day until the cup is over', async () => {
  const { cupsApi, cupsTick } = await import('../src/cups.js');
  const { LIMITS } = await import('../src/leagues.js');
  const { env, db } = fakeD1();
  for (const id of ['S2MunsterFullForward', 'S2MunsterFullReverse', 'S2MunsterShort1Forward', 'S2MunsterShort1Reverse', 'S4SaverneFullForward',
    'S4SaverneFullReverse']) db.prepare("INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, '[]', 6000, 0, ?)").run(`Alsace ${id}`, `Alsace${id}`);
  const now0 = Date.UTC(2026, 10, 22, 18, 0);
  const D = Array.from({ length: 8 }, (_, i) => sid(30 + i));
  D.forEach((s, i) => db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, 'Driver ' + i));
  const slot = (time) => ({ track: 'Alsace S2MunsterFullForward', day: 1, service: false, weather: 'Clear', time });
  const spec = { rally: 'Alsace', car: 'Mini Cooper S 1275', car_class: null, rules: {}, hide: ALL, stages: [slot('09:00'), slot('13:00')],
    draw: { maxKm: 40 } };
  db.prepare("INSERT INTO leagues (id, name, owner, code, created, kind) VALUES ('drawcup1', 'Mini', 'acr-daily', 'CODE4567', 0, 'cup')").run();
  db.prepare(`INSERT INTO cups (id, name, owner, size, fee, split, spec, starts, round_hours, status, created, official)
    VALUES ('drawcup1', 'Mini', 'acr-daily', 8, 0, '[100]', ?, ?, 168, 'open', 0, 1)`).run(JSON.stringify(spec), now0);
  D.forEach((s) => db.prepare("INSERT INTO cup_entries (cup_id, steam_id, fee, joined) VALUES ('drawcup1', ?, 0, 0)").run(s));
  await cupsTick(env, now0);
  const view = async (now) => {
    const url = new URL('https://acrdaily.com/api/cups/drawcup1');
    const res = await cupsApi(new Request(url), env, url.pathname, { steam_id: sid(99) }, true, now,
      { json: (d) => new Response(JSON.stringify(d)), err: (m, s = 400) => new Response(JSON.stringify({ error: m }), { status: s }) });
    return res.json();
  };
  const hideOfRound = (r) => db.prepare(`SELECT DISTINCT e.hide FROM cup_matches m JOIN league_events e ON e.id = m.event_id
    WHERE m.cup_id = 'drawcup1' AND m.round = ?`).all(r).map((x) => JSON.parse(x.hide));
  let v = await view(now0 + 1000);
  assert.equal(v.byRound, true);
  assert.deepEqual(v.roundStages[0].stages.map((s) => [s.name, s.weather, s.time]), [[null, null, null], [null, null, null]], 'round 1 under way: hidden');
  // round 1 over: its names and weather for everyone (round 2 draws its own); its times, and round 2, still hidden
  const now1 = now0 + 169 * 3600000;
  db.prepare("UPDATE league_events SET closes = ? WHERE league_id = 'drawcup1'").run(now1 - LIMITS.graceMs - 1);
  assert.deepEqual((await cupsTick(env, now1)).map((d) => d.did), ['round 2']);
  assert.deepEqual(hideOfRound(1), [null]);   // (the round is over: everything shows)
  assert.deepEqual(hideOfRound(2), [ALL]);
  v = await view(now1 + 1000);
  const [r1, r2] = v.roundStages;
  assert.ok(r1.stages.every((s) => s.name && s.weather && s.time), `round 1 shown in full: ${JSON.stringify(r1.stages)}`);
  assert.ok(r2.stages.every((s) => s.name === null && s.weather === null && s.time === null), 'round 2 still hidden');
  assert.equal(v.revealed, false);
  assert.ok(v.matches.filter((m) => m.round === 1).every((m) => m.a.totalMs !== undefined), 'round 1 matches shown');
  // a cup racing the same stages every round: nothing shown before the end (the test above)
});

// The live maps (src/eventlive.js): an event's or a cup's drivers on its stages, drawn as on the dailies; while it hides
// its stages (the map would show them), only for who sees them, and who is on which stage for the others; hidden weather
// or times don't stop it (nothing on it tells them)
test('an event\'s live map: its stages and everyone on them; hidden stages, a map only for who sees them', async () => {
  const shown = world({ weather: true, times: true, stages: false });
  const j = (await call(shown.env, `/api/events/${shown.id}/live`, CID)).body;
  assert.deepEqual(j.stages, [{ no: 1, track: 'Wales Afon Biga', name: 'Afon Biga', rally: 'Wales' },
    { no: 2, track: 'Wales Sweet Lamb', name: 'Sweet Lamb', rally: 'Wales' }]);
  assert.equal(j.timing.liveSendS, 5);
  assert.deepEqual([j.drivers[0].name, j.drivers[0].stageNo, j.drivers[0].x, j.drivers[0].z], ['Ann', 1, 5, 6]);
  assert.equal(j.drivers[0].totalMs, null, 'times hidden: not on the map either');
  assert.ok(!JSON.stringify(j).includes('LightRain') && !JSON.stringify(j).includes('10:00'), 'no weather, no time of day');
  assert.equal(j.privateMap, false, 'everyone sees this map');
  const hid = world();                                   // stages hidden: no map for a stranger, nor where anyone is
  const st = (await call(hid.env, `/api/events/${hid.id}/live`, CID)).body;
  assert.equal(st.stages, null);
  assert.deepEqual(st.hidden, ALL);
  assert.equal(st.count, 2, 'how many stages: who is on which, without the map');
  assert.equal(st.privateMap, false);
  assert.deepEqual([st.drivers[0].name, st.drivers[0].stageNo, st.drivers[0].x, st.drivers[0].z], ['Ann', 1, null, null]);
  for (const who of [null, BEN]) assert.equal((await call(hid.env, `/api/events/${hid.id}/live`, who)).body.stages, null);
  // its owner sees the map (theirs only): the stages, and where everyone is on them
  const own = (await call(hid.env, `/api/events/${hid.id}/live`, ANN)).body;
  assert.equal(own.stages.length, 2);
  assert.equal(own.privateMap, true);
  assert.deepEqual([own.drivers[0].x, own.drivers[0].z], [5, 6]);
  // a driver once their app has asked for the set-up (DRIVE): the map too, but nobody's time
  assert.equal((await call(hid.env, `/api/events/${hid.id}/reveal`, BEN, { post: true, app: '0.0.25' })).status, 200);
  const ben = (await call(hid.env, `/api/events/${hid.id}/live`, BEN)).body;
  assert.equal(ben.stages.length, 2);
  assert.equal(ben.privateMap, true);
  assert.deepEqual([ben.drivers[0].x, ben.drivers[0].totalMs], [5, null]);
  const open = world(null);                              // nothing hidden: the times too
  assert.equal((await call(open.env, `/api/events/${open.id}/live`, CID)).body.drivers[0].totalMs, 400000);
  assert.equal((await call(open.env, `/api/events/${open.id}/live`, CID)).body.privateMap, false);
  assert.equal((await call(open.env, `/api/events/${open.id}/live`, CID)).body.stages.length, 2);
});

test('a cup\'s live map: the round\'s stages, every match on them; while the cup hides its stages, who is on which', async () => {
  const { cupsApi, cupsTick } = await import('../src/cups.js');
  const live = async (hide, opts = {}) => {
    const { env, db } = fakeD1();
    const now0 = Date.UTC(2026, 10, 9, 12, 0);
    const D = [sid(11), sid(12), sid(13), sid(14)];
    D.forEach((s, i) => db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, 'Driver ' + i));
    const spec = { rally: 'Wales', car: 'Ford Fiesta Rally2', car_class: null, rules: {}, hide,
      stages: [{ track: 'Wales Afon Biga', day: 1, service: true, weather: 'Clear', time: '12:00' }] };
    db.prepare("INSERT INTO leagues (id, name, owner, code, created, kind) VALUES ('livcup01', 'Mini Cup', ?, 'CODE2347', 0, 'cup')").run(D[0]);
    db.prepare(`INSERT INTO cups (id, name, owner, size, fee, split, spec, starts, round_hours, status, created)
      VALUES ('livcup01', 'Mini Cup', ?, 4, 0, '[100]', ?, ?, 24, 'open', 0)`).run(D[0], JSON.stringify(spec), now0 - 1);
    D.forEach((s) => db.prepare("INSERT INTO cup_entries (cup_id, steam_id, fee, joined) VALUES ('livcup01', ?, 0, 0)").run(s));
    if (!opts.notStarted) await cupsTick(env, now0);
    const evs = db.prepare("SELECT id FROM league_events WHERE league_id = 'livcup01' ORDER BY id").all();
    evs.forEach((e, k) => db.prepare(`INSERT INTO event_live (event_id, steam_id, stage_no, x, z, progress, total_ms, state, updated)
      VALUES (?, ?, 0, 7, 8, 0.5, 60000, 'live', ?)`).run(e.id, D[k], now0 + 500));
    const url = new URL('https://acrdaily.com/api/cups/livcup01/live');
    const res = await cupsApi(new Request(url), env, url.pathname, null, true, now0 + 1000,
      { json: (d) => new Response(JSON.stringify(d)), err: (m, s = 400) => new Response(JSON.stringify({ error: m }), { status: s }) });
    return res.json();
  };
  const j = await live({ weather: true, times: true, stages: false });
  assert.equal(j.name, 'Mini Cup');
  assert.deepEqual(j.stages, [{ no: 1, track: 'Wales Afon Biga', name: 'Afon Biga', rally: 'Wales' }]);
  assert.equal(j.drivers.length, 2, 'both matches on the one map');
  assert.ok(j.drivers.every((d) => d.x === 7 && d.z === 8 && d.totalMs === null));
  assert.equal(j.hidden.stages, false);
  const hid = await live(ALL);
  assert.equal(hid.stages, null);
  assert.deepEqual([hid.hidden.stages, hid.count], [true, 1], 'who is on which stage instead: how many, and why');
  assert.ok(hid.drivers.every((d) => d.x === null && d.stageNo === 0));
  assert.deepEqual((await live(null, { notStarted: true })).stages, [], 'no round under way: no stages, nothing hidden');
});

test('the pages: the live maps on an event\'s, a championship\'s and a cup\'s page; the satellite map takes a cup', async () => {
  const { eventPage, leaguePage } = await import('../src/leaguepages.js');
  const { cupPage } = await import('../src/socialpages.js');
  const { labMapPage } = await import('../src/labmap.js');
  for (const [h, url, sat] of [[eventPage(3), "'/api/events/'+id+'/live'", "'/lab/map?event='+id+'&ss='+no"],
    [leaguePage('7'), "'/api/events/'+e.id+'/live'", "'/lab/map?event='+e.id+'&ss='+no"],
    [cupPage('abcd1234'), "'/api/cups/'+id+'/live'", "'/lab/map?cup='+id+'&ss='+no"]]) {
    assert.ok(h.includes('function liveMap(box,o)') && h.includes('function drawMap(') && h.includes('.satbtn'));
    assert.ok(h.includes(url), url);
    assert.ok(h.includes(sat), sat);
  }
  // hidden stages too: the map for who sees them, else who is on which stage and why (the answer says which)
  assert.ok(eventPage(3).includes("if(!LM&&e.status==='open'&&!e.locked)LM=liveMap("));   // (a private rally: with its code, 0043)
  assert.ok(leaguePage('7').includes("if(LMS[e.id]||e.status!=='open')return;"));
  for (const h of [eventPage(3), leaguePage('7'), cupPage('abcd1234')]) {
    assert.ok(h.includes('function secret(j)') && h.includes('j.hidden.stages&&j.count') && h.includes('j.privateMap'));
  }
  assert.ok(eventPage(3).includes('The live map stays hidden with the stage names until the event ends'));
  assert.ok(cupPage('abcd1234').includes('The live map stays hidden with the stage names until the cup is over'));
  const lab = labMapPage();
  assert.ok(lab.includes("'/api/cups/'+CUP+'/live'") && lab.includes("QS.get('ss')"));
});

test('in the middle of a rally: its results as they stood after my last stage, all of them once I am done', async () => {
  const { env, db, id } = world(null);
  const DEE = sid(4);
  db.prepare("INSERT INTO players (steam_id, name, created) VALUES (?, 'Dee', 0)").run(DEE);
  // Ann (250 s, 150 s) has finished, Dee was faster on SS1 and retired on SS2, Ben has done SS1
  const entry = (s, status, done, reason) => db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, on_stage, total_ms, reason, started, updated)
    VALUES (?, ?, 'Ford Fiesta Rally2', ?, ?, NULL, 0, ?, 0, 0)`).run(id, s, status, done, reason);
  const time = (s, no, ms) => db.prepare('INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, splits, started, created) VALUES (?, ?, ?, ?, 0, NULL, 0, 0)').run(id, s, no, ms);
  entry(DEE, 'dnf', 1, 'rolled'); time(DEE, 0, 240000);
  entry(BEN, 'running', 0, null);
  db.prepare(`INSERT INTO league_penalties (event_id, steam_id, stage_no, ms, reason, by, created) VALUES (?, ?, 1, 5000, 'cut', ?, 0)`).run(id, ANN, ANN);
  const see = async (me, o) => (await call(env, `/api/events/${id}`, me, o)).body;
  const table = (b) => b.standings.map((r) => [r.name, r.rank || null, r.status, r.totalMs, r.stages.map((x) => x && x.totalMs)]);
  assert.equal((await see(BEN)).upTo, undefined, 'its organizer has not turned it on');
  const rules = (r) => db.prepare('UPDATE league_events SET rules = ? WHERE id = ?').run(JSON.stringify(r), id);
  rules({ ownStages: true });
  let b = await see(BEN);
  assert.equal(b.upTo, 0);
  assert.ok(b.standings.length === 3 && b.standings.every((r) => r.status === 'running' && !r.rank && r.stages.every((x) => x === null)), 'started, nothing driven: no times');
  time(BEN, 0, 260000);
  db.prepare('UPDATE league_entries SET done = 1 WHERE steam_id = ?').run(BEN);
  b = await see(BEN);
  assert.deepEqual(table(b), [['Dee', 1, 'running', 240000, [240000, null]], ['Ann', 2, 'running', 250000, [250000, null]], ['Ben', 3, 'running', 260000, [260000, null]]]);
  assert.deepEqual([b.upTo, b.decisions, b.stageResults[1], b.standings.map((r) => r.liveGapMs)], [1, [], [], [0, 10000, 20000]]);
  assert.doesNotMatch(JSON.stringify(b), /rolled|150000|400000|405000/, 'nothing of SS2 anywhere');
  const live = async (me) => (await call(env, `/api/events/${id}/live`, me)).body.drivers.map((d) => d.totalMs);
  assert.deepEqual([await live(BEN), await live(CID)], [[null], [400000]]);
  // everyone else sees it all: who isn't in it, signed out, its owner, who has retired
  for (const who of [CID, null, ANN, DEE]) assert.deepEqual([(await see(who)).upTo, (await see(who)).standings[0].totalMs], [undefined, 405000], String(who));
  // CAREER's have it without the rule; once it is over: all of it
  rules({});
  db.prepare("UPDATE leagues SET career = 'rookie-m'").run();
  assert.equal((await see(BEN)).upTo, 1, 'the Warm-Up too, before the first official rally');
  db.prepare('UPDATE league_events SET opens = ?, closes = ? WHERE id = ?').run(Date.UTC(2027, 0, 5), Date.UTC(2027, 0, 12), id);
  assert.equal((await see(BEN, { now: Date.UTC(2027, 0, 6) })).upTo, 1);
  db.prepare('UPDATE league_events SET opens = ?, closes = ? WHERE id = ?').run(NOW - 3600000, NOW + 86400000, id);
  assert.equal((await see(BEN, { now: NOW + 3 * 86400000 })).upTo, undefined);
  time(BEN, 1, 160000);
  db.prepare("UPDATE league_entries SET done = 2, status = 'finished' WHERE steam_id = ?").run(BEN);
  b = await see(BEN);
  assert.deepEqual([b.upTo, table(b)[0]], [undefined, ['Ann', 1, 'finished', 405000, [250000, 155000]]]);
});

test('hidden until a moment set beforehand: CAREER\'s itinerary, for everyone a day before the rally opens', async () => {
  const until = NOW + 3600000, { env, id } = world({ weather: true, times: false, stages: true, until });
  const seen = async (now) => (await call(env, `/api/events/${id}`, CID, { now })).body;
  const before = await seen(until - 1), after = await seen(until);
  assert.deepEqual(before.stages.map((s) => [s.track, s.weather]), [[null, null], [null, null]]);
  assert.deepEqual(after.stages.map((s) => [s.track, s.weather]), STAGES.map((s) => [s.track, s.weather]));
  assert.equal(after.hidden, null);
});
