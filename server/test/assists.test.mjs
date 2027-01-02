// What a run was driven with (src/assists.js): ABS, TC, the cockpit view, kept as three characters; the daily's
// detail page and the time trial page with their icons (the user, 20 Dec 2026).
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import worker from '../src/index.js';
import { ASSISTS_JS, packAssists, unpackAssists } from '../src/assists.js';
import { statsPage } from '../src/statspage.js';
import { timeTrialPage } from '../src/timetrialpage.js';
import { fakeD1, sid } from './faked1.mjs';

test('a daily\'s run keeps its assists: on the board with it (its DNF too); an older app\'s: not known', async () => {
  const { env, db } = fakeD1({ OFFICIAL_FROM: '2026-01-01' });
  const today = new Date().toISOString().slice(0, 10), track = 'Monte Carlo Pra d\'Alart', car = 'Lancia Rally 037 Evo2';
  db.prepare('INSERT INTO routes (track, points, length, updated) VALUES (?, ?, 5000, 0)')
    .run(track, JSON.stringify(Array.from({ length: 51 }, (_, k) => [k * 100, 0])));
  db.prepare('INSERT INTO schedule (date, slot, track, car, weather, time) VALUES (?, 1, ?, ?, ?, ?)').run(today, track, car, 'Clear', 'morning');
  const send = async (i, o) => {
    const token = String(i).repeat(64);
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'd' + i);
    db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)')
      .run(createHash('sha256').update(token).digest('hex'), sid(i));
    const r = await worker.fetch(new Request('https://acrdaily.com/api/runs', { method: 'POST',
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json', 'User-Agent': 'ACR-Daily/0.2.25 public' },
      body: JSON.stringify({ challengeId: `${today}/1`, track, car, status: 'finished', clockMs: 295000, resets: 0, trace: [],
        official: { timeMs: 295000 + i * 1000, penaltyMs: 0 }, startedAt: Date.now() / 1000 - 400, appVersion: '0.2.25', ...o }) }),
    env, { waitUntil() {} });
    assert.equal(r.status, 200, JSON.stringify(await r.clone().json()));
  };
  await send(1, { assists: { abs: false, tc: false, cockpit: true, controller: 'gamepad' } });
  await send(2, { assists: { abs: true, tc: true, cockpit: false } });
  await send(3, {});
  await send(4, { status: 'dnf', reason: 'retired', official: null, assists: { abs: true, tc: null, cockpit: null } });
  const b = await (await worker.fetch(new Request(`https://acrdaily.com/api/leaderboard?date=${today}&slot=1`), env,
    { waitUntil() {} })).json();
  assert.deepEqual(b.entries.map((e) => [e.steamId, e.status, e.assists]), [
    [sid(1), 'finished', { abs: false, tc: false, cockpit: true, controller: 'gamepad' }],
    [sid(2), 'finished', { abs: true, tc: true, cockpit: false, controller: null }],
    [sid(3), 'finished', null],
    [sid(4), 'dnf', { abs: true, tc: null, cockpit: null, controller: null }]]);
  assert.equal(db.prepare('SELECT assists FROM runs WHERE steam_id = ?').get(sid(2)).assists, '110');
});

test('the app\'s assists kept as three characters and read back', () => {
  assert.equal(packAssists({ abs: true, tc: false, cockpit: null }), '10-');
  assert.equal(packAssists({ abs: false, tc: true, cockpit: true }), '011');
  assert.equal(packAssists({ abs: null, tc: null, cockpit: null }), null, 'nothing known: none');
  assert.equal(packAssists(undefined), null, 'an older app');
  assert.equal(packAssists('111'), null);
  assert.equal(packAssists({ abs: 1, tc: 'yes' }), null, 'only true / false count');
  assert.deepEqual(unpackAssists('10-'), { abs: true, tc: false, cockpit: null, controller: null });
  assert.equal(unpackAssists(null), null);
  assert.equal(unpackAssists('1'), null);
});

test('the daily\'s page and the time trial page draw the icons, and their scripts parse', () => {
  for (const [name, h] of [['stats', statsPage('2026-12-19', 1, {})], ['time trial', timeTrialPage({})]]) {
    assert.match(h, /function assistIcons/, name);
    const scripts = [...h.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
    for (const s of scripts) assert.doesNotThrow(() => new Function(s), `${name}: a script that doesn't parse`);
  }
});

test('the time trial boards have the dailies\' All / My team / Starred', () => {
  const h = timeTrialPage({}), sheet = h.slice(h.indexOf('function sheet('), h.indexOf('function enter('));
  for (const x of ['starBtn(e.steamId', 'tag:rowTag(e)', 'whoBar(tb', 'whoApply(']) assert.ok(sheet.includes(x), x);
  for (const x of ['function starBtn', 'function whoBar', 'function whoApply', '.whobar{']) assert.ok(h.includes(x), x);
});

test('the controller: a fourth character, known without the assists too, only the three there are', () => {
  for (const [c, s] of [['wheel', '10-w'], ['gamepad', '10-p'], ['keyboard', '10-k'], [null, '10-'], ['constructor', '10-'], [1, '10-']]) {
    assert.equal(packAssists({ abs: true, tc: false, cockpit: null, controller: c }), s);
  }
  assert.equal(packAssists({ abs: null, tc: null, cockpit: null, controller: 'wheel' }), '---w');
  assert.deepEqual(unpackAssists('---k'), { abs: null, tc: null, cockpit: null, controller: 'keyboard' });
  assert.equal(unpackAssists('10-x').controller, null);
  assert.equal(unpackAssists('10-ww'), null);
});

test('one controller only: its drivers placed among themselves, their gaps to the first of them', () => {
  const js = ASSISTS_JS((s) => JSON.stringify(s));
  const { byController, CTLPICK } = new Function('F', js + ';return {byController,CTLPICK}')((s) => s);
  const es = [['wheel', 1, 100], ['gamepad', 2, 130], [null, 3, 140], ['gamepad', 4, 150], ['gamepad', null, null]]
    .map(([controller, rank, totalMs]) => ({ rank, totalMs, gapMs: rank && totalMs - 100, assists: controller && { controller } }));
  assert.deepEqual(byController(es, 'day').map((x) => [x.pos, x.gap]), [[1, 0], [2, 30], [3, 40], [4, 50], [null, null]]);
  CTLPICK.day = 'gamepad';
  assert.deepEqual(byController(es, 'day').map((x) => [x.e.rank, x.pos, x.gap]), [[2, 1, 0], [4, 2, 20], [null, null, null]]);
  assert.equal(byController(es, 'tt').length, 5, 'each board its own');
});
