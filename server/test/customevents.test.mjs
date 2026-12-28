// CUSTOM events (src/customevents.js, the sessions in src/liverallies.js): made on the website, private by code, their
// size, crews of a driver and a co-driver (a driver without one starts alone), the interval between drivers, called off.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { autoOpen, checkCustom, checkLogo, CUSTOM, customApi } from '../src/customevents.js';
import { crewNotesFor, liveApi, timingOf, turnsOf } from '../src/liverallies.js';
import { MENU_NAMES } from '../src/stages.js';
import { crewsOfEvent, leaguesApi } from '../src/leaguesapi.js';
import { fakeD1, sid } from './faked1.mjs';

const MIN = 60000, H = 3600000;
const NOW = Date.UTC(2026, 11, 4, 12, 0);
const START = NOW + 2 * H;
const [ANN, BEN, CAT, DAN, EVE] = [sid(1), sid(2), sid(3), sid(4), sid(5)];
const RALLY_OF = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales' };
const ROUTES = Object.entries(MENU_NAMES).map(([id, name]) => ({ track: `${RALLY_OF[id.match(/^[A-Z][a-z]+(?:Carlo)?/)[0]]} ${name}`,
  stage_id: id, length: 8000 }));
const WALES = ROUTES.filter((r) => r.track.startsWith('Wales ')).slice(0, 2);

function world() {
  const f = fakeD1({ LIVE_FROM: '2026-11-18', LIVE_PUBLIC: '1', LEAGUES_MIN_APP: '0.0.5' });
  for (const r of ROUTES) f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', ?, 0, ?)').run(r.track, r.length, r.stage_id);
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben'], [CAT, 'Cat'], [DAN, 'Dan'], [EVE, 'Eve']]) {
    f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  }
  return f;
}
const player = (db, s) => (s ? { ...db.prepare('SELECT * FROM players WHERE steam_id = ?').get(s) } : null);
const req = (path, body) => {
  const url = new URL('https://acrdaily.com' + path);
  return { url, req: new Request(url, { method: body ? 'POST' : 'GET', ...(body ? { body: JSON.stringify(body) } : {}) }) };
};
const custom = async (f, path, me, now = NOW, body = null) => {
  const { url, req: r } = req(path, body);
  const res = await customApi(r, f.env, url.pathname, url, player(f.db, me), true, now);
  return { status: res.status, body: await res.json() };
};
const live = async (f, path, me, now = NOW, body = null) => {
  const { url, req: r } = req(path, body);
  const res = await liveApi(r, f.env, url.pathname, player(f.db, me), now);
  return { status: res.status, body: await res.json() };
};
const EVENT = { rally: 'Wales', car: 'Skoda Fabia RS Rally2', rules: {},
  stages: WALES.map((r, k) => ({ track: r.track, day: 1, service: k === 0, weather: 'Clear', time: `${9 + k}:00`.padStart(5, '0') })) };
const form = (o = {}) => ({ name: 'Friday Night Rally', starts: START, maxDrivers: 3, gapS: 60, turnS: 20, breakMin: 2, firstMin: 5,
  public: true, crew: false, event: EVENT, ...o });

test('the settings: within their limits; it starts at least 10 minutes on; how long it runs, worked out', () => {
  assert.equal(checkCustom(form({ name: 'x' }), NOW).error, 'give the event a name (3 to 60 characters)');
  assert.match(checkCustom(form({ starts: NOW + 5 * MIN }), NOW).error, /10 minutes/);
  const v = checkCustom(form({ maxDrivers: 500, gapS: -4, turnS: 2, breakMin: 99 }), NOW).value;
  assert.deepEqual([v.maxDrivers, v.gapMs, v.turnMs, v.breakMs], [CUSTOM.drivers[1], 0, 10000, 30 * MIN]);
  assert.equal(v.signupFrom, NOW, 'registration opens now unless set');
  assert.equal(v.openMs, 0, '0: worked out from the stages');
  const ms = autoOpen({ firstMs: 5 * MIN, gapMs: 60000, turnMs: 20000, breakMs: 2 * MIN, maxDrivers: 20, lengthsM: [8000, 8000] });
  assert.ok(ms >= 75 * MIN && ms % (5 * MIN) === 0, String(ms / MIN));
  assert.equal(checkLogo(new Uint8Array(10)).status, 415);
});

test('made on the website, listed; a private one: its code to see and register; a maker has 3 at once', async () => {
  const f = world();
  assert.equal((await custom(f, '/api/custom', null, NOW, form())).status, 401);
  const made = await custom(f, '/api/custom', ANN, NOW, form({ public: false }));
  assert.equal(made.status, 200, JSON.stringify(made.body));
  const id = made.body.id;
  const mine = (await custom(f, `/api/custom/${id}`, ANN)).body;
  assert.equal(mine.canSee, true);
  assert.equal(mine.key, `cu${id}`);
  assert.equal(mine.stagesList.length, 2);
  assert.ok(mine.code && mine.form.event.stages.length === 2);
  assert.ok(mine.openMin >= 60);
  // (someone else: it is there, no more)
  const other = (await custom(f, `/api/custom/${id}`, BEN)).body;
  assert.equal(other.canSee, false);
  assert.equal(other.code, undefined);
  assert.equal((await custom(f, '/api/custom', BEN)).body.upcoming.length, 0, 'a private one: not listed for others');
  assert.equal((await custom(f, `/api/custom/${id}?code=${mine.code}`, BEN)).body.canSee, true);
  assert.equal((await custom(f, `/api/custom/code?code=${mine.code}`, BEN)).body.id, id);
  // registering: its code
  const S = `/api/liverallies/cu${id}/${START}`;
  assert.equal((await live(f, `${S}/signup`, BEN, NOW, { car: 'Skoda Fabia RS Rally2' })).status, 403);
  const ok = await live(f, `${S}/signup`, BEN, NOW, { car: 'Skoda Fabia RS Rally2', code: mine.code });
  assert.equal(ok.status, 200, JSON.stringify(ok.body));
  assert.equal(ok.body.me.signedUp, true);
  assert.equal(ok.body.custom.id, id);
  assert.equal(ok.body.live.gapS, 60);
  // listed for Ben now (he's in), and in his app's RANKED overview as a session of his
  assert.equal((await custom(f, '/api/custom', BEN)).body.upcoming[0].myRole, 'driver');
  const ov = (await live(f, '/api/liverallies', BEN)).body;
  assert.ok(ov.sessions.some((s) => s.series === `cu${id}` && s.signedUp && s.custom));
  assert.ok(ov.series.some((s) => s.key === `cu${id}` && s.custom && s.special));
  // three at once
  for (let k = 0; k < 2; k++) assert.equal((await custom(f, '/api/custom', ANN, NOW, form())).status, 200);
  assert.equal((await custom(f, '/api/custom', ANN, NOW, form())).status, 409);
});

test('its results to its maker\'s website (#153): only the maker sets it and sees it; sent once it has closed', async () => {
  const { createHmac } = await import('node:crypto');
  const { siteHookTick } = await import('../src/sitehooks.js');
  const worker = (await import('../src/index.js')).default;
  const f = world();
  f.env.SITE_URL = 'https://acrdaily.com';
  const got = [];
  const fetchFn = async (u, o) => { got.push({ url: u, headers: o.headers, body: o.body }); return new Response('', { status: 200 }); };
  const hook = async (me, body, now = NOW) => {
    const { url, req: r } = req(`/api/custom/${id}/sitehook`, body);
    const res = await customApi(r, f.env, url.pathname, url, player(f.db, me), true, now, fetchFn);
    return { status: res.status, body: await res.json() };
  };
  const id = (await custom(f, '/api/custom', ANN, NOW, form({ public: false, name: 'Locke Cup R1' }))).body.id;
  assert.deepEqual((await custom(f, `/api/custom/${id}`, ANN)).body.siteHook, { set: false });
  assert.equal((await hook(BEN, { url: 'https://cup.example.org/acr' })).status, 403);
  assert.equal((await hook(ANN, { url: 'http://cup.example.org/acr' })).status, 400);
  const set = await hook(ANN, { url: 'https://cup.example.org/acr' });
  assert.equal(set.status, 200, JSON.stringify(set.body));
  assert.equal(set.body.siteHook.url, 'https://cup.example.org/acr');
  assert.deepEqual((await custom(f, `/api/custom/${id}`, ANN)).body.siteHook, set.body.siteHook);
  assert.equal((await custom(f, `/api/custom/${id}`, BEN)).body.siteHook, undefined, 'nobody else sees it');
  const t = await hook(ANN, { test: true });
  assert.equal(t.status, 200);
  assert.equal(got[0].headers['X-ACR-Signature'], 'sha256=' + createHmac('sha256', set.body.siteHook.key).update(got[0].body).digest('hex'));
  assert.equal(JSON.parse(got[0].body).rally.name, 'Locke Cup R1');
  // run: Ben in, the session published at the start; after its close (and grace) the results go, once
  const code = (await custom(f, `/api/custom/${id}`, ANN)).body.code;
  const S = `/api/liverallies/cu${id}/${START}`;
  assert.equal((await live(f, `${S}/signup`, BEN, NOW, { car: 'Skoda Fabia RS Rally2', code })).status, 200);
  const evId = (await live(f, S, BEN, START + MIN)).body.eventId;
  assert.ok(evId);
  const call = (p) => worker.fetch(new Request('https://acrdaily.com' + p), f.env, { waitUntil() {} });
  assert.deepEqual(await siteHookTick(f.env, START + MIN, call, fetchFn), [], 'still under way');
  f.db.prepare('UPDATE league_events SET closes = ? WHERE id = ?').run(START + MIN, evId);
  const later = START + 4 * H;
  assert.deepEqual(await siteHookTick(f.env, later, call, fetchFn), [{ event: evId, status: 200, done: true }]);
  const d = got.at(-1);
  assert.equal(d.url, 'https://cup.example.org/acr');
  assert.equal(d.headers['X-ACR-Event'], 'event.results');
  assert.equal(JSON.parse(d.body).event.id, evId);
  assert.deepEqual(await siteHookTick(f.env, later + 5 * MIN, call, fetchFn), [], 'once');
});

test('several sessions and a website (#168): one address for all of them, then the results added up after the last', async () => {
  const { customGroupHookTick } = await import('../src/customevents.js');
  const { LIMITS } = await import('../src/leagues.js');
  const f = world();
  const got = [];
  const fetchFn = async (u, o) => { got.push({ url: u, headers: o.headers, body: o.body }); return new Response('', { status: 200 }); };
  const S2 = START + 4 * H;
  const id = (await custom(f, '/api/custom', ANN, NOW, form({ sessions: [S2], count: 'best' }))).body.id;
  const [r1, r2] = f.db.prepare('SELECT id, starts, open_ms FROM custom_events ORDER BY starts').all();
  // set on the second session's page: the first gets it too, the same key
  const { url, req: rq } = req(`/api/custom/${r2.id}/sitehook`, { url: 'https://cup.example.org/acr' });
  const set = await customApi(rq, f.env, url.pathname, url, player(f.db, ANN), true, NOW, fetchFn);
  const body = await set.json();
  assert.equal(set.status, 200, JSON.stringify(body));
  assert.equal(body.sessions, 2);
  const hooks = f.db.prepare('SELECT id, site_hook, site_hook_key FROM leagues WHERE id IN (?, ?) ORDER BY id').all(`cust${r1.id}`, `cust${r2.id}`);
  assert.equal(hooks.length, 2);
  assert.ok(hooks.every((h) => h.site_hook === 'https://cup.example.org/acr' && h.site_hook_key === body.siteHook.key));
  assert.deepEqual((await custom(f, `/api/custom/${r1.id}`, ANN)).body.siteHook, body.siteHook);
  // the first session run: Ben finishes
  const evId = (await live(f, `/api/liverallies/cu${r1.id}/${START}/signup`, BEN, NOW, { car: 'Skoda Fabia RS Rally2' })).status === 200
    && (await live(f, `/api/liverallies/cu${r1.id}/${START}`, BEN, START + MIN)).body.eventId;
  assert.ok(evId);
  f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated)
    VALUES (?, ?, 'Skoda Fabia RS Rally2', 'finished', 2, 610000, 0, 0)`).run(evId, BEN);
  [300000, 310000].forEach((ms, k) => f.db.prepare(`INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created)
    VALUES (?, ?, ?, ?, 0, 0)`).run(evId, BEN, k, ms));
  const end = r2.starts + r2.open_ms + LIMITS.graceMs;
  assert.deepEqual(await customGroupHookTick(f.env, end - MIN, fetchFn), [], 'the last session not over yet');
  assert.deepEqual(await customGroupHookTick(f.env, end + MIN, fetchFn), [{ group: id, status: 200, done: true }]);
  const d = got.at(-1);
  assert.equal(d.url, 'https://cup.example.org/acr');
  assert.equal(d.headers['X-ACR-Event'], 'custom.group.results');
  const p = JSON.parse(d.body);
  assert.equal(p.group.id, id);
  assert.equal(p.group.count, 'best');
  assert.deepEqual(p.group.sessions.map((x) => x.no), [1, 2]);
  assert.deepEqual(p.group.standings.map((x) => [x.place, x.name, x.scoreMs, x.starts.length]), [[1, 'Ben', 610000, 1]]);
  assert.deepEqual(await customGroupHookTick(f.env, end + 10 * MIN, fetchFn), [], 'once');
});

test('several sessions, their results added up (#153): how each driver\'s starts count', async () => {
  const { combine, scoreOf, checkGroup, spacedError } = await import('../src/customgroups.js');
  assert.equal(scoreOf([300, 200], 'best2'), 200);
  assert.equal(scoreOf([300, 200, 400], 'best2'), 300, 'three starts: the average');
  assert.equal(scoreOf([300, 200, 400], 'best'), 200);
  assert.equal(scoreOf([300, 200], 'average'), 250);
  assert.equal(scoreOf([], 'best'), null);
  assert.equal(checkGroup({ sessions: [START - 1] }, START).error, 'each session after the first starts after it');
  assert.match(checkGroup({ sessions: [1, 2, 3, 4, 5, 6].map((k) => START + k * 10 * H) }, START).error, /6 sessions/);
  assert.deepEqual(checkGroup({ sessions: [START + 5 * H, START + 2 * H, ''], count: 'x', dnfMin: 99 }, START).value,
    { more: [START + 2 * H, START + 5 * H], mode: 'best2', dnfMs: 60 * MIN });
  assert.match(spacedError(START, [START + H], 2 * H, NOW, 60), /once the one before is over/);
  assert.equal(spacedError(START, [START + 2 * H], 2 * H, NOW, 60), null);
  const row = (sid, name, status, stages, extra = {}) => ({ steamId: sid, name, status, done: stages.length,
    stages: stages.map((ms) => (ms == null ? null : { totalMs: ms })), ...extra });
  const sessions = [
    { id: 1, no: 1, rows: [row(ANN, 'Ann', 'finished', [100, 100]), row(BEN, 'Ben', 'dnf', [90])] },
    { id: 2, no: 2, rows: [row(ANN, 'Ann', 'finished', [120, 120]), row(CAT, 'Cat', 'finished', [110, 110]),
      row(DAN, 'Dan', 'running', [50]), row(EVE, 'Eve', 'dnf', [], { reason: 'did not start' })] }];
  const out = combine(sessions, 2, 'best2', 1000);
  assert.deepEqual(out.map((d) => [d.place, d.name, d.scoreMs, d.starts.length]),
    [[1, 'Ann', 200, 2], [2, 'Cat', 220, 1], [3, 'Ben', 1090, 1]], 'a stage not finished: its own time; running, never started: no start');
  assert.deepEqual(combine(sessions, 2, 'average', 1000).map((d) => [d.name, d.scoreMs, d.average]),
    [['Ann', 220, true], ['Cat', 220, false], ['Ben', 1090, false]], 'equal: the more starts finished first');
  assert.deepEqual(combine(sessions, 2, 'average', 1000).map((d) => d.place), [1, 1, 3]);
});

test('several sessions through the API (#153): made at once with one code, listed, edited together, results across them', async () => {
  const f = world();
  const S2 = START + 4 * H, S3 = START + 28 * H;
  assert.match((await custom(f, '/api/custom', ANN, NOW, form({ sessions: [START + 30 * MIN] }))).body.error, /once the one before is over/);
  const made = await custom(f, '/api/custom', ANN, NOW, form({ public: false, sessions: [S3, S2], count: 'best', dnfMin: 20 }));
  assert.equal(made.status, 200, JSON.stringify(made.body));
  assert.equal(made.body.sessions, 3);
  const id = made.body.id;
  const rows = f.db.prepare('SELECT id, starts, group_id, code, count_mode, dnf_ms FROM custom_events ORDER BY starts').all();
  assert.deepEqual(rows.map((r) => [r.starts, r.group_id, r.count_mode, r.dnf_ms]),
    [[START, id, 'best', 20 * MIN], [S2, id, 'best', 20 * MIN], [S3, id, 'best', 20 * MIN]]);
  assert.equal(new Set(rows.map((r) => r.code)).size, 1, 'one code for all its sessions');
  const one = (await custom(f, `/api/custom/${rows[1].id}`, ANN)).body;
  assert.deepEqual([one.group.no, one.group.of, one.group.count, one.group.dnfMin], [2, 3, 'best', 20]);
  assert.deepEqual(one.group.sessions.map((x) => x.no), [1, 2, 3]);
  assert.deepEqual([one.form.count, one.form.dnfMin], ['best', 20]);
  assert.equal((await custom(f, `/api/custom/code?code=${rows[0].code}`, BEN)).body.id, id, 'the code: its next session');
  // a maker's limit counts the event once
  for (let k = 0; k < 2; k++) assert.equal((await custom(f, '/api/custom', ANN, NOW, form({ starts: START + (k + 1) * 3 * H }))).status, 200);
  assert.equal((await custom(f, '/api/custom', ANN, NOW, form())).status, 409);
  // edited from its second session: the name and the rules to every session still to come; its own start only its own
  const ed = await custom(f, `/api/custom/${rows[1].id}/edit`, ANN, NOW, { ...form({ name: 'Locke Cup', starts: S2 + H }), count: 'average' });
  assert.equal(ed.status, 200, JSON.stringify(ed.body));
  const after = f.db.prepare('SELECT name, starts, count_mode FROM custom_events WHERE group_id = ? ORDER BY starts').all(id);
  assert.deepEqual(after.map((r) => [r.name, r.starts, r.count_mode]),
    [['Locke Cup', START, 'average'], ['Locke Cup', S2 + H, 'average'], ['Locke Cup', S3, 'average']]);
  // the first two run: Ben in both, Cat in the second; results across them as they stand
  const code = rows[0].code;
  for (const [sess, at, who] of [[rows[0], START, [BEN]], [rows[1], S2 + H, [BEN, CAT]]]) {
    for (const w of who) {
      const r = await live(f, `/api/liverallies/cu${sess.id}/${at}/signup`, w, NOW, { car: 'Skoda Fabia RS Rally2', code });
      assert.equal(r.status, 200, JSON.stringify(r.body));
    }
    const evId = (await live(f, `/api/liverallies/cu${sess.id}/${at}`, BEN, at + MIN)).body.eventId;
    assert.ok(evId);
    const times = { [BEN]: sess === rows[0] ? [300000, 310000] : [290000, 300000], [CAT]: [280000, 285000] };
    for (const w of who) {
      f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated)
        VALUES (?, ?, 'Skoda Fabia RS Rally2', 'finished', 2, ?, 0, 0)`).run(evId, w, times[w][0] + times[w][1]);
      times[w].forEach((ms, k) => f.db.prepare(`INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created)
        VALUES (?, ?, ?, ?, 0, 0)`).run(evId, w, k, ms));
    }
  }
  const g = (await custom(f, `/api/custom/${id}?code=${code}`, DAN, S3 - H)).body.group;
  assert.deepEqual(g.standings.map((d) => [d.place, d.name, d.scoreMs, d.starts.length, d.average]),
    [[1, 'Cat', 565000, 1, false], [2, 'Ben', 600000, 2, true]], 'average: Ben (610 + 590) / 2');
  // a session has run: the stages and how they count stay
  const late = await custom(f, `/api/custom/${rows[2].id}/edit`, ANN, S3 - H, { ...form({ starts: S3 }), count: 'best' });
  assert.equal(late.status, 409);
  assert.match(late.body.error, /a session has run/);
  assert.equal((await custom(f, '/api/custom', ANN, NOW, form({ championship: { id: 'x' }, sessions: [S3] }))).status >= 400, true);
});

test('TV for everyone (the user, 6 Dec 2026): a public one under way in WATCH LIVE; a private one: its code to watch', async () => {
  const f = world();
  const pub = (await custom(f, '/api/custom', ANN, NOW, form())).body.id;
  const made = (await custom(f, '/api/custom', ANN, NOW, form({ public: false, name: 'Secret Night Rally' }))).body;
  const priv = made.id, code = (await custom(f, `/api/custom/${priv}`, ANN)).body.code;
  const P = `/api/liverallies/cu${pub}/${START}`, Q = `/api/liverallies/cu${priv}/${START}`;
  assert.equal((await live(f, `${P}/signup`, BEN, NOW, { car: 'Skoda Fabia RS Rally2' })).status, 200);
  assert.equal((await live(f, `${Q}/signup`, BEN, NOW, { car: 'Skoda Fabia RS Rally2', code })).status, 200);
  const T1 = START + MIN;
  for (const S of [P, Q]) assert.ok((await live(f, S, BEN, T1)).body.eventId);
  // the private one: Cat (not in it) sees a lock, nothing of it; with its code, the whole; its maker and drivers too
  const shut = (await live(f, Q, CAT, T1)).body;
  assert.equal(shut.locked, true);
  assert.equal(shut.event, undefined);
  assert.deepEqual([shut.entrants, shut.queues, shut.standings], [[], [], []]);
  const open = (await live(f, `${Q}?code=${code.toLowerCase()}`, CAT, T1)).body;
  assert.equal(open.locked, undefined);
  assert.equal(open.event.stages.length, 2);
  assert.equal(open.queues[0][0].steamId, BEN);
  for (const who of [ANN, BEN]) assert.ok((await live(f, Q, who, T1)).body.event, who);
  assert.equal((await live(f, `${Q}?code=WRONGCD1`, CAT, T1)).body.locked, true);
  assert.ok((await live(f, P, CAT, T1)).body.event, 'a public one: whole for anyone');
  // RANKED's WATCH LIVE (the overview): the public one under way for Cat, not the private one; Ben's listed once
  const ov = (await live(f, '/api/liverallies', CAT, T1)).body;
  const cu = ov.sessions.filter((s) => s.custom);
  assert.deepEqual(cu.map((s) => [s.series, s.phase, s.signedUp]), [[`cu${pub}`, 'running', false]]);
  assert.ok(cu[0].eventId);
  assert.ok(ov.series.some((s) => s.key === `cu${pub}` && s.special));
  const ben = (await live(f, '/api/liverallies', BEN, T1)).body.sessions.filter((s) => s.series === `cu${pub}`);
  assert.deepEqual(ben.map((s) => s.signedUp), [true]);
  // its driver done: no longer under way to watch
  f.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated)
    VALUES (?, ?, 'Skoda Fabia RS Rally2', 'finished', 2, 1, 0, 0)`).run(cu[0].eventId, BEN);
  assert.equal((await live(f, '/api/liverallies', CAT, T1)).body.sessions.filter((s) => s.custom).length, 0);
  // the plain WATCH list: the private one's driver kept from Cat, shown to its maker and to Ben
  const privEv = open.eventId;
  f.db.prepare(`INSERT INTO event_live (event_id, steam_id, stage_no, progress, state, updated) VALUES (?, ?, 0, 0.5, 'live', ?)`)
    .run(privEv, BEN, T1);
  const watchList = async (me) => {
    const url = new URL('https://acrdaily.com/api/events/live');
    const res = await leaguesApi(new Request(url), f.env, url.pathname, url, me && { steam_id: me, name: 'x' }, true, T1 + 1000);
    return (await res.json()).drivers.map((d) => d.eventId);
  };
  assert.deepEqual(await watchList(CAT), []);
  assert.deepEqual(await watchList(null), []);
  assert.deepEqual(await watchList(ANN), [privEv]);
  assert.deepEqual(await watchList(BEN), [privEv]);
});

test('its size; at the start only the registered drivers start, car 1 after its own wait, the next a set interval on', async () => {
  const f = world();
  const id = (await custom(f, '/api/custom', ANN, NOW, form({ maxDrivers: 2 }))).body.id;
  const S = `/api/liverallies/cu${id}/${START}`;
  for (const who of [BEN, CAT]) assert.equal((await live(f, `${S}/signup`, who, NOW, { car: 'Skoda Fabia RS Rally2' })).status, 200);
  assert.equal((await live(f, `${S}/signup`, DAN, NOW, { car: 'Skoda Fabia RS Rally2' })).status, 409, 'full');
  assert.equal((await live(f, `${S}/signup`, BEN, NOW, { car: 'Lancia Stratos HF' })).body.me.car, 'Skoda Fabia RS Rally2', 'its one car');
  const v = (await live(f, S, BEN, START + 1000)).body;
  assert.ok(v.eventId, JSON.stringify(v).slice(0, 300));
  const ev = f.db.prepare('SELECT * FROM league_events WHERE id = ?').get(v.eventId);
  assert.deepEqual(JSON.parse(ev.only_ids).sort(), [BEN, CAT].sort());
  assert.equal(ev.league_id, `cust${id}`);
  const T = timingOf(ev);
  assert.deepEqual([T.turnMs, T.gapMs, T.breakMs, T.firstStartMs], [20000, 60000, 2 * MIN, 5 * MIN]);
  // car 1's turn 5 minutes after the start (not ranked's 3)
  const v1 = (await live(f, S, BEN, START + 5 * MIN + 1000)).body;
  const q = v1.queues[0];
  assert.equal(q[0].turnAt, START + 5 * MIN);
  // car 1 starts at once: car 2's turn a minute after car 1's opened, not at car 1's start
  f.db.prepare('UPDATE live_slots SET started = ? WHERE event_id = ? AND stage_no = 0 AND steam_id = ?').run(START + 5 * MIN + 2000, v.eventId, q[0].steamId);
  const v2 = (await live(f, S, BEN, START + 5 * MIN + 10000)).body;
  const second = v2.queues[0].find((x) => x.steamId !== q[0].steamId);
  assert.equal(second.state, 'waiting');
  assert.equal(second.estAt, START + 6 * MIN);
});

test('several classes and several countries (the user, 4 Dec 2026): each class its cars and its own places', async () => {
  const f = world();
  const GREECE = ROUTES.filter((r) => r.track.startsWith('Greece ')).slice(0, 1);
  const stages = [...WALES, ...GREECE].map((r, k) => ({ track: r.track, day: 1, service: k === 0, weather: 'Clear', time: `${9 + k}:00`.padStart(5, '0') }));
  const ev = { rally: 'Wales', carClasses: ['Rally2/R5', 'H1'], rules: {}, stages };
  const made = await custom(f, '/api/custom', ANN, NOW, form({ event: ev }));
  assert.equal(made.status, 200, JSON.stringify(made.body));
  const id = made.body.id;
  const one = (await custom(f, `/api/custom/${id}`, ANN)).body;
  assert.deepEqual([...one.carClasses].sort(), ['H1', 'Rally2/R5']);
  assert.deepEqual(one.places, ['Wales', 'Greece']);
  assert.ok(one.cars.some((c) => c.name === 'Lancia Stratos HF') && one.cars.some((c) => c.name === 'Skoda Fabia RS Rally2'));
  assert.ok(!one.cars.some((c) => c.name === 'Peugeot 208 Rally4'));
  assert.deepEqual([...one.form.event.carClasses].sort(), ['H1', 'Rally2/R5'], 'edited as several classes');
  const S = `/api/liverallies/cu${id}/${START}`;
  assert.equal((await live(f, `${S}/signup`, BEN, NOW, { car: 'Skoda Fabia RS Rally2' })).status, 200);
  assert.equal((await live(f, `${S}/signup`, CAT, NOW, { car: 'Lancia Stratos HF' })).status, 200);
  const no = await live(f, `${S}/signup`, DAN, NOW, { car: 'Peugeot 208 Rally4' });
  assert.equal(no.status, 422);
  assert.match(no.body.error, /H1 or Rally2\/R5/);
  const v = (await live(f, S, BEN, START + 1000)).body;
  const row = f.db.prepare('SELECT * FROM league_events WHERE id = ?').get(v.eventId);
  assert.deepEqual(JSON.parse(row.car_classes).sort(), ['H1', 'Rally2/R5'], 'the session\'s event: both classes');
  assert.equal(JSON.parse(row.stages).length, 3);
  assert.match(row.rally, /Wales.*Greece/);
});

test('the interval between turns (turnsOf): none for ranked; a gap from the turn before\'s opening', () => {
  const rows = [{ steam_id: 'a', rid: 1, slot_at: 0 }, { steam_id: 'b', rid: 2, slot_at: 0 }];
  const t0 = 1000;
  const plain = turnsOf(rows.map((r, i) => (i === 0 ? { ...r, turn_at: t0, started: t0 + 500 } : r)), t0, t0 + 600, 0);
  assert.equal(plain.rows.find((r) => r.steam_id === 'b').turnAt, t0 + 500, 'ranked: at the start before');
  const gap = turnsOf(rows.map((r, i) => (i === 0 ? { ...r, turn_at: t0, started: t0 + 500 } : r)), t0, t0 + 600, 0,
    { turnMs: 20000, earlyMs: 2000, gapMs: 30000, maxMoves: 3 });
  const b = gap.rows.find((r) => r.steam_id === 'b');
  assert.equal(b.state, 'waiting', 'not open yet');
  assert.ok(!gap.ops.some((o) => o.op === 'turn' && o.row.steam_id === 'b'));
  assert.equal(b.estAt, t0 + 30000);
  const later = turnsOf(rows.map((r, i) => (i === 0 ? { ...r, turn_at: t0, started: t0 + 500 } : r)), t0, t0 + 31000, 0,
    { turnMs: 20000, earlyMs: 2000, gapMs: 30000, maxMoves: 3 });
  assert.equal(later.rows.find((r) => r.steam_id === 'b').state, 'turn');
  assert.equal(later.rows.find((r) => r.steam_id === 'b').turnAt, t0 + 30000);
});

test('crews: a driver and a co-driver ask and answer; a driver without one starts alone; the co-driver rides along', async () => {
  const f = world();
  const id = (await custom(f, '/api/custom', ANN, NOW, form({ crew: true, maxDrivers: 4 }))).body.id;
  const S = `/api/liverallies/cu${id}/${START}`;
  const car = { car: 'Skoda Fabia RS Rally2', role: 'driver' };
  await live(f, `${S}/signup`, BEN, NOW, car);
  await live(f, `${S}/signup`, CAT, NOW, car);
  let v = (await live(f, `${S}/signup`, DAN, NOW, { role: 'codriver' })).body;
  assert.equal(v.me.signedUp, false, 'a co-driver is not on the start list');
  assert.equal(v.crew.role, 'codriver');
  assert.deepEqual(v.crew.drivers.map((x) => x.steamId).sort(), [BEN, CAT].sort());
  assert.equal(v.entrants.length, 2);
  // Dan asks Ben; Ben sees it and accepts
  assert.equal((await live(f, `${S}/ask`, DAN, NOW, { steamId: CAT === DAN ? BEN : DAN })).status, 404, 'not myself');
  assert.equal((await live(f, `${S}/ask`, DAN, NOW, { steamId: BEN })).status, 200);
  v = (await live(f, S, BEN)).body;
  assert.deepEqual(v.crew.askedMe.map((x) => x.steamId), [DAN]);
  assert.equal((await live(f, `${S}/ask`, BEN, NOW, { steamId: CAT })).status, 409, 'a driver asks a co-driver');
  v = (await live(f, `${S}/answer`, BEN, NOW, { steamId: DAN, accept: true })).body;
  assert.equal(v.crew.paired, true);
  assert.equal(v.crew.partner.steamId, DAN);
  assert.equal(v.entrants.find((x) => x.steamId === BEN).codriver.steamId, DAN);
  // Eve, a co-driver, asks Cat; Cat asks her back: a crew at once; then they split up
  await live(f, `${S}/signup`, EVE, NOW, { role: 'codriver' });
  await live(f, `${S}/ask`, EVE, NOW, { steamId: CAT });
  v = (await live(f, `${S}/ask`, CAT, NOW, { steamId: EVE })).body;
  assert.equal(v.crew.paired, true);
  v = (await live(f, `${S}/unpair`, CAT, NOW, {})).body;
  assert.equal(v.crew.paired, false);
  assert.equal(f.db.prepare('SELECT paired FROM live_signups WHERE steam_id = ?').get(EVE).paired, 0);
  // each driver's private notes link (a co-driver on a phone): theirs only, never a co-driver's, never on the lists
  const cat = (await live(f, S, CAT)).body;
  assert.match(cat.crew.notesUrl, /^\/n\/[a-z0-9]{12}$/);
  assert.equal((await live(f, S, DAN)).body.crew.notesUrl, undefined);
  assert.ok(!JSON.stringify((await live(f, S, ANN)).body).includes(cat.crew.notesUrl.slice(3)));
  const tok = cat.crew.notesUrl.slice(3);
  assert.equal((await crewNotesFor(f.env, tok, NOW)).wait, true, 'before the start: the notes come at the start');
  assert.equal(await crewNotesFor(f.env, 'nosuchtoken1', NOW), null);
  // the start: Ben (with Dan) and Cat alone (4 Dec 2026: drivers without a co-driver start too)
  v = (await live(f, S, DAN, START + 1000)).body;
  const ev = f.db.prepare('SELECT * FROM league_events WHERE id = ?').get(v.eventId);
  assert.deepEqual(JSON.parse(ev.only_ids).sort(), [BEN, CAT].sort());
  const n = await crewNotesFor(f.env, tok, START + 2000);
  assert.deepEqual([n.no, n.cur, n.stages.length], [1, 1, 2]);
  assert.ok(n.notes.length > 10, 'SS1\'s notes');
  assert.equal((await crewNotesFor(f.env, tok, START + 2000, 2)).no, 2, '?ss=2');
  // the event's results page (/e/<id>): each driver's co-driver beside them (the user: "this is a team competition")
  const crews = await crewsOfEvent(f.env, v.eventId);
  assert.equal(crews.get(BEN).name, 'Dan');
  assert.equal(crews.get(CAT), undefined, 'Cat alone');
  assert.equal(await crewsOfEvent(f.env, 999999), null, 'not a crew event');
  // Dan's view: his driver's next turn, the notes of each stage, never his own DRIVE
  v = (await live(f, S, DAN, START + 2 * MIN)).body;
  assert.equal(v.me.signedUp, false);
  assert.equal(v.crew.partner.steamId, BEN);
  assert.equal(v.crew.stages.length, 2);
  assert.ok(v.crew.driverNext && v.crew.driverNext.no === 0);
  const q = v.queues[0];
  assert.equal(q.find((x) => x.steamId === BEN).codriver.steamId, DAN);
  assert.equal(q.find((x) => x.steamId === CAT).codriver, null, 'Cat alone');
  // their link details, for each other (the voice)
  assert.equal((await live(f, `${S}/signal`, DAN, START + 2 * MIN, { signal: { a: 1 } })).status, 200);
  assert.deepEqual((await live(f, S, BEN, START + 2 * MIN)).body.crew.signal, '{"a":1}');
  assert.equal((await live(f, `${S}/queue`, DAN, START + 2 * MIN, { no: 1 })).status, 403, 'a co-driver has no queue of his own');
});

test('called off: nobody registers, it never starts; edited: its start moves its registrations', async () => {
  const f = world();
  const id = (await custom(f, '/api/custom', ANN, NOW, form())).body.id;
  const S = `/api/liverallies/cu${id}/${START}`;
  await live(f, `${S}/signup`, BEN, NOW, { car: 'Skoda Fabia RS Rally2' });
  assert.equal((await custom(f, `/api/custom/${id}/edit`, BEN, NOW, form())).status, 403, 'its maker only');
  const later = START + H;
  const ed = await custom(f, `/api/custom/${id}/edit`, ANN, NOW, form({ starts: later, name: 'Saturday Rally' }));
  assert.equal(ed.status, 200, JSON.stringify(ed.body));
  assert.equal(f.db.prepare('SELECT starts FROM live_signups WHERE steam_id = ?').get(BEN).starts, later);
  assert.equal((await custom(f, `/api/custom/${id}/edit`, ANN, NOW, form({ starts: later, event: { ...EVENT, car: 'Lancia Stratos HF' } }))).status, 409,
    'drivers in: its car stays');
  assert.equal((await custom(f, `/api/custom/${id}/cancel`, ANN, NOW, {})).status, 200);
  const S2 = `/api/liverallies/cu${id}/${later}`;
  assert.equal((await live(f, `${S2}/signup`, CAT, NOW, { car: 'Skoda Fabia RS Rally2' })).status, 410);
  const v = (await live(f, S2, BEN, later + 1000)).body;
  assert.ok(!v.eventId, 'never published');
});

test('a championship\'s live round (the user, 6 Dec 2026): its staff make it; it publishes into the championship, counts in the season', async () => {
  const f = world();
  // Ann's championship, Ben its admin, Cat a member; a season (25-18-15...)
  f.db.prepare("INSERT INTO leagues (id, name, owner, public, code, kind, created) VALUES ('champ001', 'Night Owls', ?, 1, 'NIGHTOWLS', 'league', 0)").run(ANN);
  for (const [s, r] of [[ANN, 'member'], [BEN, 'admin'], [CAT, 'member']]) {
    f.db.prepare('INSERT INTO league_members (league_id, steam_id, joined, role) VALUES (\'champ001\', ?, 0, ?)').run(s, r);
  }
  const se = f.db.prepare(`INSERT INTO league_seasons (league_id, name, points, power, drop_worst, created)
    VALUES ('champ001', 'Season 1', '{"table":[25,18,15],"finisher":1}', '[]', 0, 0)`).run().lastInsertRowid;
  const lg = async (path, me, now = NOW) => {
    const url = new URL('https://acrdaily.com' + path);
    const res = await leaguesApi(new Request(url), f.env, url.pathname, url, me && player(f.db, me), true, now);
    return res.json();
  };
  // its staff only
  assert.equal((await custom(f, '/api/custom', CAT, NOW, form({ championship: { id: 'champ001', season: se } }))).status, 403);
  assert.equal((await custom(f, '/api/custom', BEN, NOW, form({ championship: { id: 'champ001', season: 99999 } }))).status, 400);
  const made = await custom(f, '/api/custom', BEN, NOW, form({ public: false, championship: { id: 'champ001', season: se } }));
  assert.equal(made.status, 200, JSON.stringify(made.body));
  const id = made.body.id;
  const one = (await custom(f, `/api/custom/${id}`, CAT)).body;
  assert.equal(one.public, true, 'seen and entered as its championship is');
  assert.deepEqual([one.championship.id, one.championship.seasonId, one.championship.name], ['champ001', se, 'Night Owls']);
  // on the championship's page, to come
  const page = await lg('/api/leagues/champ001', CAT);
  assert.deepEqual(page.liveRounds.map((r) => [r.id, r.seasonId, r.page]), [[id, se, `/c/${id}`]]);
  // registering: with no code; whoever registers joins the championship
  const S = `/api/liverallies/cu${id}/${START}`;
  for (const who of [CAT, DAN]) assert.equal((await live(f, `${S}/signup`, who, NOW, { car: 'Skoda Fabia RS Rally2' })).status, 200);
  assert.ok(f.db.prepare("SELECT 1 FROM league_members WHERE league_id = 'champ001' AND steam_id = ?").get(DAN), 'a driver in it');
  // at the start: its rally, one of the championship's events in its season, its live timing
  const v = (await live(f, S, CAT, START + 1000)).body;
  assert.ok(v.eventId, JSON.stringify(v).slice(0, 300));
  const ev = f.db.prepare('SELECT * FROM league_events WHERE id = ?').get(v.eventId);
  assert.deepEqual([ev.league_id, ev.season_id], ['champ001', se]);
  assert.equal(JSON.parse(ev.rules).live.series, `cu${id}`);
  assert.equal(JSON.parse(ev.rules).start, undefined, 'a CUSTOM event\'s rules are its maker\'s');
  const after = await lg('/api/leagues/champ001', CAT, START + 1000);
  assert.deepEqual(after.liveRounds, [], 'under way: an event of it now');
  const e = after.events.find((x) => x.id === v.eventId);
  assert.deepEqual(e.live, { series: `cu${id}`, page: `/c/${id}` });
  assert.ok(after.seasons[0].events.includes(v.eventId), 'a round of the season');
  // the app: a live session (its turns), not a club event
  const mine = await lg('/api/me/events', CAT, START + 1000);
  const app = [...(mine.open || []), ...(mine.events || []), ...(mine.upcoming || [])].find((x) => x.id === v.eventId);
  assert.ok(app, JSON.stringify(mine).slice(0, 400));
  assert.equal(app.kind, 'live');
  assert.equal(app.series, `cu${id}`);
  // nobody else's championship
  f.db.prepare("INSERT INTO leagues (id, name, owner, public, code, kind, created) VALUES ('champ002', 'Day Larks', ?, 1, 'DAYLARKS', 'league', 0)").run(EVE);
  assert.equal((await custom(f, `/api/custom/${id}/edit`, BEN, NOW, form({ championship: { id: 'champ001', season: null } }))).status, 200, 'a one-off of it now');
  assert.equal(f.db.prepare('SELECT season_id FROM custom_events WHERE id = ?').get(id).season_id, null);
});

test('its REMIX stages told to a registered driver ahead, to make before the start; hidden stages only from the hour before (#118)', async () => {
  const f = world();
  // (made before 22 Dec 2026: the stage a route already, put in the event as it was then)
  const rx = { track: 'Wales Hafren South · remix 777777 · 4.3 km', stageId: 'SG777777L4300HafrenSouthFullForward',
    remix: { level: 'WalesS4HafrenSouth', seed: 777777, length: 4300, version: '0.4.3' } };
  f.db.prepare("INSERT INTO routes (track, points, length, updated, stage_id, remix) VALUES (?, '[]', 4300, 0, ?, ?)").run(rx.track, rx.stageId, JSON.stringify(rx.remix));
  const old = (id) => { const T = f.db.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all().map((x) => x.name);
    for (const n of T) for (const c of f.db.prepare(`PRAGMA table_info(${n})`).all().map((x) => x.name)) if (['spec', 'stages', 'event'].includes(c)) {
      f.db.prepare(`UPDATE ${n} SET ${c} = replace(${c}, ?, ?) WHERE ${c} IS NOT NULL`).run(EVENT.stages[1].track, rx.track); } return id; };
  const stages = EVENT.stages.slice(0, 2);
  const open = old((await custom(f, '/api/custom', ANN, NOW, form({ event: { ...EVENT, stages, hide: { stages: false } } }))).body.id);
  const S = `/api/liverallies/cu${open}/${START}`;
  assert.equal((await live(f, S, BEN)).body.me.remix, undefined, 'not registered: nothing');
  const reg = (await live(f, `${S}/signup`, BEN, NOW, { car: 'Skoda Fabia RS Rally2' })).body;
  assert.deepEqual(reg.me.remix.map((x) => x.stageId), [rx.stageId]);
  assert.equal(reg.me.remix[0].remix.version, rx.remix.version);
  // its stages hidden: from an hour before its start only
  const hid = old((await custom(f, '/api/custom', ANN, NOW, form({ name: 'Blind Remix', event: { ...EVENT, stages, hide: { stages: true } } }))).body.id);
  const H2 = `/api/liverallies/cu${hid}/${START}`;
  assert.equal((await live(f, `${H2}/signup`, CAT, NOW, { car: 'Skoda Fabia RS Rally2' })).body.me.remix, undefined);
  assert.equal((await live(f, H2, CAT, START - H + 1000)).body.me.remix.length, 1);
});

test('runs for 1:00 at the shortest (hourly sessions: Discord #suggestions, 23 Dec 2026); shorter is raised to it', async () => {
  const { checkCustom } = await import('../src/customrules.js');
  const at = (openMin) => checkCustom({ name: 'Hourly', starts: NOW + 3600000, openMin }, NOW).value.openMs / 60000;
  assert.deepEqual([at(60), at(45), at(0), at(720), at(800)], [60, 60, 0, 720, 720]);
});
