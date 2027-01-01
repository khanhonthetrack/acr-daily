// COPILOT (src/copilot.js): the notes in words, the day's pick, and a whole day on a real SQLite (schema.sql,
// node:sqlite) through the D1 stand-in: lobbies, READY, once a day in each role, the hidden stage, runs and the board.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { COPILOT_RULES, CP, copilotApi, copilotTick, crewOf, localNotes, noteText, notesOf, parseCpId, pickCopilot, pointsFor,
  tokenWord } from '../src/copilot.js';
import { PACENOTES } from '../src/pacenotes.js';
import { NOTE_WORDS } from '../src/pacenotewords.js';
import { localized } from '../src/i18n.js';

test('the notes in the app\'s language: every language has every token the game\'s notes use', async () => {
  const used = new Set();
  for (const rows of Object.values(PACENOTES)) {
    for (const [, , toks] of rows) {
      for (const x of toks.split(' ')) if (!/^Pause/.test(x)) used.add(x.replace(/^(Left|Right|Tighten|Dist)\d+$/, '$1#'));
    }
  }
  for (const [code, words] of Object.entries(NOTE_WORDS)) {
    for (const k of used) assert.ok(words[k], `${code}: ${k}`);
    for (const k of Object.keys(words).filter((x) => x.endsWith('#'))) assert.equal(words[k].split('{n}').length, 2, `${code}: ${k}`);
  }
  assert.equal(Object.keys(NOTE_WORDS).sort().join(' '), 'de es fr hu it ja pl pt zh');
  assert.equal(noteText('Left3 Long Dist60', 'fr'), `${NOTE_WORDS.fr['Left#'].replace('{n}', '3')} ${NOTE_WORDS.fr.Long} 60`);
  assert.equal(noteText('Left3 Long Dist60', 'en'), 'left 3 long 60');
  assert.equal(noteText('Left3 SomethingNew', 'de'), `${NOTE_WORDS.de['Left#'].replace('{n}', '3')} something new`);   // (English)
  // an API answer: its notes (any depth) in the request's language, from their tokens
  const body = { lobby: { notes: notesOf('AlsaceS2MunsterFullForward').slice(0, 2) } };
  assert.equal(body.lobby.notes[0].text, 'left 5 into');
  localNotes(body, 'it');
  assert.equal(body.lobby.notes[0].text, noteText('Left5 Into', 'it'));
  assert.notEqual(body.lobby.notes[0].text, 'left 5 into');
  // ... through the server's own path: the request's language, CODRIVER's and CASUAL's answers
  const res = new Response(JSON.stringify({ notes: notesOf('AlsaceS2MunsterFullForward').slice(0, 1) }),
    { headers: { 'Content-Type': 'application/json' } });
  const req = new Request('https://acrdaily.com/api/copilot/lobbies/7', { headers: { 'Accept-Language': 'pl' } });
  const out = await (await localized(res, 'pl', req)).json();
  assert.equal(out.notes[0].text, noteText('Left5 Into', 'pl'));
});
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, D = 24 * H;
const DAY = '2026-11-25', T0 = Date.parse(DAY + 'T00:00:00Z');
const hash = (s) => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0; return h; };

test('the game\'s notes in the co-driver\'s words', () => {
  assert.equal(tokenWord('Right3'), 'right 3');
  assert.equal(tokenWord('LeftHP'), 'left hairpin');
  assert.equal(tokenWord('RightAcuteHP'), 'right acute hairpin');
  assert.equal(tokenWord('LeftFlat'), 'flat left');
  assert.equal(tokenWord('Dist60'), '60');
  assert.equal(tokenWord('Tighten2'), 'tightens 2');
  assert.equal(tokenWord('DontCut'), "don't cut");
  assert.equal(tokenWord('Pause0.5s_Reset'), '', 'the game voice\'s pauses are not read');
  assert.equal(tokenWord('SomethingNew3'), 'something new 3', 'one not known: its own name');
  assert.equal(noteText('Caution OverCrest Into Right4'), 'caution over crest into right 4');
  assert.equal(noteText('Pause0.1s_Reset And Right5'), 'and right 5');
});

test('every stage\'s notes come from the game\'s files, in order, ending at the finish', () => {
  const ids = Object.keys(PACENOTES);
  assert.ok(ids.length >= 50, 'the game\'s stages: ' + ids.length);
  for (const id of ids) {
    const n = notesOf(id);
    assert.ok(n.length > 10, id);
    assert.equal(n[0].at, 0, id + ': from its first note');
    assert.ok(n.every((x, i) => i === 0 || x.at >= n[i - 1].at), id + ': in order along the road');
    assert.ok(n.some((x) => /finish/.test(x.text)), id + ': a finish call');
  }
  assert.equal(notesOf('NoSuchStage'), null);
});

test('ids, crews', () => {
  assert.deepEqual(parseCpId('cp:2026-11-25/12'), { date: '2026-11-25', lobby: 12 });
  assert.equal(parseCpId('tt:2026-11-23/1'), null);
  assert.equal(parseCpId('cp:2026-13-01/1'), null);
  assert.deepEqual(crewOf({ host: 'a', guest: 'b', host_role: 'codriver' }), { driver: 'b', codriver: 'a' });
  assert.equal(COPILOT_RULES.hardcore, true);
  assert.equal(COPILOT_RULES.damageIntensity, 'realistic');
});

const NOTED = Object.keys(PACENOTES).slice(0, 3);       // stages with the game's notes
const TRACKS = ['Wales A', 'Wales B', 'Greece A', 'Alsace A'];

test('the day\'s pick: a stage with notes, never one of the day\'s dailies\' when it can', () => {
  const stageOf = new Map([['Wales A', NOTED[0]], ['Wales B', NOTED[1]], ['Greece A', 'NoNotes'], ['Alsace A', NOTED[2]]]);
  const pool = { tracks: TRACKS, byTrack: new Map(TRACKS.map((t) => [t, []])) };
  for (let d = 1; d <= 20; d++) {
    const date = `2026-12-${String(d).padStart(2, '0')}`;
    const p = pickCopilot(pool, stageOf, date, [{ track: 'Wales A', car: 'x' }], hash);
    assert.ok(['Wales B', 'Alsace A'].includes(p.track), date + ': ' + p.track);
    assert.ok(p.car && p.weather && p.time);
    assert.deepEqual(p, pickCopilot(pool, stageOf, date, [{ track: 'Wales A', car: 'x' }], hash), 'the same each time');
  }
  assert.equal(pickCopilot(pool, new Map(), DAY, [], hash), null, 'no stage with notes: none');
});

// ------------------------------------------------------------------ a whole day, on SQLite

const ROUTE = Array.from({ length: 301 }, (_, i) => [i * 10, 0]);

function world() {
  const f = fakeD1({ COPILOT_FROM: DAY, CREDITS_FROM: '2026-10-12' });
  const { db } = f;
  TRACKS.forEach((t, i) => {
    db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, ?, 3000, 0, ?)')
      .run(t, JSON.stringify(ROUTE), i === 2 ? null : NOTED[i] || NOTED[0]);
    db.prepare("INSERT INTO pool (track, car, enabled) VALUES (?, '*', 1)").run(t);
  });
  for (let i = 1; i <= 6; i++) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), 'Driver ' + i);
  const json = (data, status = 200) => ({ status, data });
  const err = (msg, status = 400) => ({ status, data: { error: msg } });
  const deps = { json, err, hash, splits: [0.25, 0.5, 0.75], timing: { liveSendS: 5 },
    pool: async () => ({ tracks: TRACKS, byTrack: new Map(TRACKS.map((t) => [t, []])) }),
    tooOld: () => null, startedMs: (v, now) => (Number(v) > 0 ? Math.round(Number(v) * 1000) : now) };
  const me = (i) => db.prepare('SELECT * FROM players WHERE steam_id = ?').get(sid(i));
  const call = (method, path, { who = null, body, now = T0 + 10 * H, query = '' } = {}) => {
    const url = new URL('https://acrdaily.test' + path + query);
    const req = new Request(url, { method, ...(body !== undefined ? { body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } } : {}) });
    return copilotApi(req, f.env, path, url, who ? me(who) : null, true, now, deps);
  };
  return { ...f, deps, call };
}

const finished = (ch, totalMs, penaltyMs = 0) => ({ challengeId: ch.id, track: ch.track, car: ch.car, status: 'finished',
  clockMs: totalMs - penaltyMs, resets: 0, official: { timeMs: totalMs - penaltyMs, penaltyMs }, startedAt: (T0 + 10 * H) / 1000,
  trace: Array.from({ length: 61 }, (_, i) => [Math.round((totalMs * i) / 60), i * 50, 0, 100, 0]) });

test('a day: a lobby, its partner, READY, the stage for both (the notes for the co-driver), the run, the board', async () => {
  const w = world();
  // off before its first day, and signed out sees the day without the stage
  assert.deepEqual((await w.call('GET', '/api/copilot', { now: T0 - 2 * D })).data.on, false);
  let day = (await w.call('GET', '/api/copilot')).data;
  assert.equal(day.on, true);
  assert.equal(day.ready, true, 'the day has its stage');
  assert.equal(day.revealed, false);
  assert.equal(day.stage, undefined, 'hidden');
  const pick = w.db.prepare('SELECT * FROM copilot_days WHERE date = ?').get(DAY);
  assert.notEqual(pick.track, 'Greece A', 'a stage without notes is never picked');

  // driver 1 sets up a public lobby as the driver; driver 2 sees it and joins (as the co-driver)
  const made = await w.call('POST', '/api/copilot/lobbies', { who: 1, body: { role: 'driver' } });
  assert.equal(made.status, 200);
  const id = made.data.lobby.id;
  assert.equal(made.data.lobby.myRole, 'driver');
  assert.equal(made.data.lobby.wants, 'codriver');
  day = (await w.call('GET', '/api/copilot', { who: 2 })).data;
  assert.deepEqual(day.lobbies.map((l) => l.id), [id]);
  assert.equal(day.lobbies[0].host.name, 'Driver 1');
  assert.equal(day.lobbies[0].code, undefined);
  const joined = await w.call('POST', '/api/copilot/join', { who: 2, body: { id } });
  assert.equal(joined.data.lobby.myRole, 'codriver');
  assert.equal((await w.call('POST', '/api/copilot/join', { who: 3, body: { id } })).status, 409, 'full');
  const full = (await w.call('GET', '/api/copilot', { who: 3 })).data.lobbies;
  assert.deepEqual(full.map((l) => [l.id, l.guest && l.guest.name, l.wants]), [[id, 'Driver 2', null]], 'listed, full');
  assert.equal((await w.call('GET', '/api/copilot', { who: 1 })).data.lobbies[0].mine, true);

  // the link details: each side's, the other's given back
  await w.call('POST', `/api/copilot/lobbies/${id}/signal`, { who: 1, body: { data: { addr: ['1.2.3.4:5000'] } } });
  assert.equal((await w.call('GET', `/api/copilot/lobbies/${id}`, { who: 2 })).data.lobby.signal, '{"addr":["1.2.3.4:5000"]}');
  assert.equal((await w.call('GET', `/api/copilot/lobbies/${id}`, { who: 3 })).status, 404, 'not a member');

  // READY: one is not enough; both: started, the stage given to both, the notes only to the co-driver
  let r = await w.call('POST', `/api/copilot/lobbies/${id}/ready`, { who: 1, body: { ready: true } });
  assert.equal(r.data.lobby.state, 'open');
  assert.equal(r.data.lobby.ch, undefined);
  r = await w.call('POST', `/api/copilot/lobbies/${id}/ready`, { who: 2, body: { ready: true } });
  assert.equal(r.data.lobby.state, 'started');
  const ch = r.data.lobby.ch;
  assert.equal(ch.id, `cp:${DAY}/${id}`);
  assert.equal(ch.track, pick.track);
  assert.equal(ch.weekend.hardcore, true);
  assert.ok(ch.route.length > 100);
  assert.ok(r.data.lobby.notes.length > 10, 'the co-driver\'s notes');
  assert.equal((await w.call('GET', `/api/copilot/lobbies/${id}`, { who: 1 })).data.lobby.notes, undefined, 'none for the driver');

  // only the driver sends the run: on the board as the crew's; the stage revealed to both now
  assert.equal((await w.call('POST', '/api/copilot/runs', { who: 2, body: finished(ch, 200000) })).status, 403);
  const wrong = finished(ch, 200000);
  wrong.car = 'Another car';
  assert.equal((await w.call('POST', '/api/copilot/runs', { who: 1, body: wrong })).status, 422);
  r = await w.call('POST', '/api/copilot/runs', { who: 1, body: finished(ch, 200000, 5000) });
  assert.equal(r.status, 200);
  assert.equal(r.data.rank, 1);
  assert.equal(r.data.totalMs, 200000);
  r = await w.call('POST', '/api/copilot/runs', { who: 1, body: finished(ch, 150000) });
  assert.equal(r.data.already, true, 'a lobby has one run');
  // a finished CODRIVER daily: 100 credits to each of the crew, once
  const paid = w.db.prepare("SELECT steam_id, delta, ref FROM credit_ledger WHERE kind = 'cp-finish' ORDER BY steam_id").all();
  assert.deepEqual(paid.map((x) => [x.steam_id, x.delta, x.ref]), [[sid(1), 100, `cp:${DAY}/${id}`], [sid(2), 100, `cp:${DAY}/${id}`]]);
  assert.equal(w.db.prepare('SELECT balance FROM credits WHERE steam_id = ?').get(sid(2)).balance, 100);
  const board = (await w.call('GET', '/api/copilot/board', { who: 2 })).data;
  assert.equal(board.entries.length, 1);
  assert.equal(board.entries[0].driver.name, 'Driver 1');
  assert.equal(board.entries[0].codriver.name, 'Driver 2');
  assert.equal(board.stage.track, pick.track, 'revealed to the crew');
  assert.equal((await w.call('GET', '/api/copilot/board', { who: 3 })).data.stage, undefined, 'hidden from the others');
  day = (await w.call('GET', '/api/copilot', { who: 2 })).data;
  assert.equal(day.revealed, true);
  assert.equal(day.stage.track, pick.track);
  assert.deepEqual(day.tries, { driver: null, codriver: id });

  // once a day in each role: driver 1 can't drive again, but can be a co-driver; driver 2 can still drive
  assert.equal((await w.call('POST', '/api/copilot/lobbies', { who: 1, body: { role: 'driver' } })).status, 409);
  assert.equal((await w.call('POST', '/api/copilot/lobbies', { who: 2, body: { role: 'codriver' } })).status, 409);
  const second = await w.call('POST', '/api/copilot/lobbies', { who: 2, body: { role: 'driver', private: true } });
  assert.equal(second.status, 200);
  assert.match(second.data.lobby.code, /^[A-Z2-9]{6}$/);
  const listed = (await w.call('GET', '/api/copilot', { who: 1 })).data.lobbies.find((l) => l.id === second.data.lobby.id);
  assert.equal(listed.private, true, 'a private lobby is listed, locked');
  assert.equal(listed.code, undefined, 'its code never shown');
  const sid2 = second.data.lobby.id;
  assert.equal((await w.call('POST', '/api/copilot/join', { who: 1, body: { id: sid2 } })).status, 403, 'only with its code');
  assert.equal((await w.call('POST', '/api/copilot/join', { who: 1, body: { id: sid2, code: 'ZZZZZZ' } })).status, 403, 'wrong code');
  const j = await w.call('POST', '/api/copilot/join', { who: 1, body: { id: sid2, code: second.data.lobby.code.toLowerCase() } });
  assert.equal(j.data.lobby.myRole, 'codriver');
  await w.call('POST', `/api/copilot/lobbies/${sid2}/leave`, { who: 1 });
  const k = await w.call('POST', '/api/copilot/join', { who: 1, body: { code: second.data.lobby.code } });
  assert.equal(k.data.lobby.id, sid2, 'or by its code alone');
});

test('a try is used as the lobby starts: a driver who leaves is a DNF, a start with no run a DNF later', async () => {
  const w = world();
  const a = (await w.call('POST', '/api/copilot/lobbies', { who: 3, body: { role: 'codriver' } })).data.lobby.id;
  await w.call('POST', '/api/copilot/join', { who: 4, body: { id: a } });
  await w.call('POST', `/api/copilot/lobbies/${a}/ready`, { who: 3, body: {} });
  await w.call('POST', `/api/copilot/lobbies/${a}/ready`, { who: 4, body: {} });
  // the driver (4, the guest) quits: a DNF, the crew on the board as one
  await w.call('POST', `/api/copilot/lobbies/${a}/leave`, { who: 4 });
  let board = (await w.call('GET', '/api/copilot/board')).data;
  assert.equal(board.entries.length, 1);
  assert.equal(board.entries[0].status, 'dnf');
  assert.equal(board.entries[0].driver.steamId, sid(4));
  assert.equal((await w.call('POST', '/api/copilot/lobbies', { who: 4, body: { role: 'driver' } })).status, 409, 'that try is used');

  // a lobby that starts and never sends a run: a DNF once CP.driveMs has passed (the cron)
  const b = (await w.call('POST', '/api/copilot/lobbies', { who: 5, body: { role: 'driver' } })).data.lobby.id;
  await w.call('POST', '/api/copilot/join', { who: 6, body: { id: b } });
  await w.call('POST', `/api/copilot/lobbies/${b}/ready`, { who: 5, body: {} });
  await w.call('POST', `/api/copilot/lobbies/${b}/ready`, { who: 6, body: {} });
  await copilotTick(w.env, T0 + 10 * H + CP.driveMs + 1000, w.deps);
  board = (await w.call('GET', '/api/copilot/board')).data;
  assert.equal(board.entries.length, 2);
  assert.ok(board.entries.every((e) => e.status === 'dnf'));

  // a lobby left open too long is closed; the guest leaving an open one frees its place
  const c = (await w.call('POST', '/api/copilot/lobbies', { who: 1, body: { role: 'driver' } })).data.lobby.id;
  await w.call('POST', '/api/copilot/join', { who: 2, body: { id: c } });
  await w.call('POST', `/api/copilot/lobbies/${c}/leave`, { who: 2 });
  assert.equal(w.db.prepare('SELECT guest FROM copilot_lobbies WHERE id = ?').get(c).guest, null);
  await copilotTick(w.env, T0 + 10 * H + CP.openMs + 1000, w.deps);
  assert.equal(w.db.prepare('SELECT state FROM copilot_lobbies WHERE id = ?').get(c).state, 'closed');
});

test('DRIVE ALONE: the driver starts with nobody, a phone co-driver reads the notes from the lobby\'s private link', async () => {
  const w = world();
  const { notesFor } = await import('../src/casual.js');
  const made = (await w.call('POST', '/api/copilot/lobbies', { who: 1, body: { role: 'driver' } })).data.lobby;
  assert.match(made.notesUrl, /^\/n\/[a-z0-9]{12}$/, 'the driver\'s notes link');
  const tok = made.notesUrl.slice(3);
  // never to anyone else: not on the list, not to a co-driver who joins
  assert.ok(!JSON.stringify((await w.call('GET', '/api/copilot', { who: 3 })).data).includes(tok));
  await w.call('POST', '/api/copilot/join', { who: 2, body: { id: made.id } });
  assert.equal((await w.call('GET', `/api/copilot/lobbies/${made.id}`, { who: 2 })).data.lobby.notesUrl, undefined);
  // the page waits while the lobby is open: the day's stage stays hidden until it is driven
  assert.deepEqual(await notesFor(w.env, tok, T0 + 10 * H), { wait: true, title: 'CODRIVER' });
  // someone joined: alone only once they leave; a co-driver can't drive alone
  assert.equal((await w.call('POST', `/api/copilot/lobbies/${made.id}/alone`, { who: 1 })).status, 409);
  assert.equal((await w.call('POST', `/api/copilot/lobbies/${made.id}/alone`, { who: 2 })).status, 404);
  await w.call('POST', `/api/copilot/lobbies/${made.id}/leave`, { who: 2 });
  const r = await w.call('POST', `/api/copilot/lobbies/${made.id}/alone`, { who: 1 });
  assert.equal(r.data.lobby.state, 'started');
  assert.equal(r.data.lobby.alone, true);
  assert.deepEqual((await w.call('GET', '/api/copilot', { who: 1 })).data.tries, { driver: made.id, codriver: null });
  // the stage's notes on the phone now
  const n = await notesFor(w.env, tok, T0 + 10 * H);
  assert.ok(n.notes.length > 10 && n.stage.track, 'the notes, once started');
  // the run: on the board with no co-driver; credits to the driver only
  const ch = r.data.lobby.ch;
  assert.equal((await w.call('POST', '/api/copilot/runs', { who: 1, body: finished(ch, 210000) })).data.rank, 1);
  const e = (await w.call('GET', '/api/copilot/board', { who: 1 })).data.entries[0];
  assert.deepEqual([e.driver.name, e.codriver, e.alone], ['Driver 1', null, true]);
  assert.deepEqual(w.db.prepare("SELECT steam_id FROM credit_ledger WHERE kind = 'cp-finish'").all().map((x) => x.steam_id), [sid(1)]);
  const month = (await w.call('GET', '/api/copilot/ranking', { query: '?month=2026-11' })).data;
  assert.deepEqual([month.drivers.length, month.codrivers.length], [1, 0]);
  // once a day as the driver, alone or not
  const again = (await w.call('POST', '/api/copilot/lobbies', { who: 1, body: { role: 'driver' } }));
  assert.equal(again.status, 409);
  // a lobby alone that never sends a run: a DNF with no co-driver (the cron)
  const b = (await w.call('POST', '/api/copilot/lobbies', { who: 5, body: { role: 'driver' } })).data.lobby.id;
  await w.call('POST', `/api/copilot/lobbies/${b}/alone`, { who: 5 });
  await copilotTick(w.env, T0 + 10 * H + CP.driveMs + 1000, w.deps);
  const dnf = (await w.call('GET', '/api/copilot/board', { who: 5 })).data.entries.find((x) => x.driver.steamId === sid(5));
  assert.deepEqual([dnf.status, dnf.codriver], ['dnf', null]);
});

test('the month\'s ranking: points for each day\'s place, drivers and co-drivers apart', async () => {
  assert.deepEqual([1, 2, 3, 10, 11, 40].map(pointsFor), [25, 18, 15, 1, 1, 1]);
  const w = world();
  const add = (date, lobby, driver, codriver, totalMs, status = 'finished') => w.db.prepare(`INSERT INTO copilot_runs
      (date, lobby_id, driver, codriver, status, total_ms, created) VALUES (?, ?, ?, ?, ?, ?, ?)`)
    .run(date, lobby, sid(driver), sid(codriver), status, totalMs, lobby);
  add('2026-11-24', 1, 1, 2, 200000);           // day 1: crew 1+2 wins, 3+4 second, 5+6 a DNF
  add('2026-11-24', 2, 3, 4, 210000);
  add('2026-11-24', 3, 5, 6, null, 'dnf');
  add('2026-11-25', 4, 3, 1, 190000);           // day 2: 3 drives again (wins), 1 as the co-driver
  add('2026-11-25', 5, 2, 5, 195000);
  add('2026-10-30', 6, 6, 5, 100000);           // another month: not counted
  const r = (await w.call('GET', '/api/copilot/ranking', { query: '?month=2026-11', now: T0 + 30 * H })).data;
  assert.deepEqual(r.drivers.map((x) => [x.name, x.points, x.days, x.wins, x.best]),
    [['Driver 3', 43, 2, 1, 1], ['Driver 1', 25, 1, 1, 1], ['Driver 2', 18, 1, 0, 2]]);
  assert.deepEqual(r.codrivers.map((x) => [x.name, x.points]), [['Driver 2', 25], ['Driver 1', 25], ['Driver 4', 18], ['Driver 5', 18]],
    'all even: who scored first ahead');
  assert.deepEqual(r.drivers.map((x) => x.rank), [1, 2, 3]);
  assert.equal((await w.call('GET', '/api/copilot/ranking', { query: '?month=2026-13' })).status, 400);
});

test('off on a server without COPILOT_FROM', async () => {
  const { env } = fakeD1({});
  const json = (data, status = 200) => ({ status, data });
  const err = (msg, status = 400) => ({ status, data: { error: msg } });
  const url = new URL('https://acrdaily.test/api/copilot');
  assert.deepEqual((await copilotApi(new Request(url), env, '/api/copilot', url, null, true, Date.now(), { json, err })).data, { on: false });
  assert.equal(await copilotApi(new Request(url), env, '/api/copilotx', url, null, true, Date.now(), { json, err }), null);
});

test('CODRIVER DAILY on the website: the crews on the stage only to those who have driven it, the dailies\' map without them', async () => {
  const w = world();
  // crew 1+2 on the stage (started), crew 3+4 done (the driver left: a DNF)
  const a = (await w.call('POST', '/api/copilot/lobbies', { who: 1, body: { role: 'driver' } })).data.lobby.id;
  await w.call('POST', '/api/copilot/join', { who: 2, body: { id: a } });
  await w.call('POST', `/api/copilot/lobbies/${a}/ready`, { who: 1, body: { ready: true } });
  await w.call('POST', `/api/copilot/lobbies/${a}/ready`, { who: 2, body: { ready: true } });
  const b = (await w.call('POST', '/api/copilot/lobbies', { who: 3, body: { role: 'driver' } })).data.lobby.id;
  await w.call('POST', '/api/copilot/join', { who: 4, body: { id: b } });
  await w.call('POST', `/api/copilot/lobbies/${b}/ready`, { who: 3, body: { ready: true } });
  await w.call('POST', `/api/copilot/lobbies/${b}/ready`, { who: 4, body: { ready: true } });
  await w.call('POST', `/api/copilot/lobbies/${b}/leave`, { who: 3, body: {} });
  const now = T0 + 10 * H + 5000;
  const pos = { challengeId: `cp:${DAY}/${a}`, x: 120, z: 0, progress: 0.4, totalMs: 61000, resets: 0, state: 'live' };
  // only the crew's driver sends it, for their own lobby, today
  assert.equal((await w.call('POST', '/api/copilot/live', { who: 2, body: pos, now })).status, 403, 'the co-driver: no');
  assert.equal((await w.call('POST', '/api/copilot/live', { who: 3, body: pos, now })).status, 403, 'another crew\'s: no');
  assert.equal((await w.call('POST', '/api/copilot/live', { who: 1, body: { ...pos, challengeId: 'cp:2026-11-24/1' }, now })).status, 400);
  assert.equal((await w.call('POST', '/api/copilot/live', { who: 1, body: pos, now })).status, 200);
  // signed out, or not driven yet: hidden (the cars would give the stage away); the standings stay everyone's
  for (const who of [null, 5, 2]) {
    const r = (await w.call('GET', '/api/copilot/live', { who, now })).data;
    assert.equal(r.hidden, true, String(who));
    assert.deepEqual(r.drivers, []);
  }
  assert.equal((await w.call('GET', '/api/copilot/board', { who: 5, now })).data.crews, 1, 'the standings: anyone');
  // driven (crew 3+4's stage over): the crews on it, each with its co-driver
  for (const who of [3, 4]) {
    const r = (await w.call('GET', '/api/copilot/live', { who, now })).data;
    assert.equal(r.hidden, undefined);
    assert.deepEqual(r.drivers.map((d) => [d.steamId, d.name, d.progress, d.state, d.slot]), [[sid(1), 'Driver 1 / Driver 2', 0.4, 'live', 90]]);
  }
  // half a minute without a word: gone from the map
  assert.equal((await w.call('GET', '/api/copilot/live', { who: 3, now: now + 25000 })).data.drivers.length, 1);
  assert.deepEqual((await w.call('GET', '/api/copilot/live', { who: 3, now: now + 31000 })).data.drivers, []);
  // the dailies' map never shows a crew (the same table, its own slot)
  const rows = w.db.prepare("SELECT slot FROM live WHERE date = ?").all(DAY);
  assert.deepEqual(rows.map((r) => r.slot), [90]);
});

test('the website\'s dailies page has the two tabs', async () => {
  const { sitePage } = await import('../src/site.js');
  const html = sitePage({ COPILOT_FROM: DAY });
  for (const w of ['id="dtabs"', 'tab-official', 'tab-codriver', 'id="cpday"', '/api/copilot/live', '/api/copilot/board']) assert.ok(html.includes(w), w);
  const script = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
  assert.doesNotThrow(() => new Function(script), 'its script parses');
});

test('CODRIVER\'s standings: the driver\'s and the co-driver\'s teams', async () => {
  const w = world();
  w.db.prepare("INSERT INTO teams (id, name, tag, tag_key, color, captain, code, created) VALUES ('t1', 'Red Crew', 'RED', 'RED', '#E30613', ?, 'c1', 0)").run(sid(1));
  w.db.prepare("INSERT INTO team_members (steam_id, team_id, joined) VALUES (?, 't1', 0)").run(sid(1));
  const a = (await w.call('POST', '/api/copilot/lobbies', { who: 1, body: { role: 'driver' } })).data.lobby.id;
  await w.call('POST', '/api/copilot/join', { who: 2, body: { id: a } });
  await w.call('POST', `/api/copilot/lobbies/${a}/ready`, { who: 1, body: { ready: true } });
  await w.call('POST', `/api/copilot/lobbies/${a}/ready`, { who: 2, body: { ready: true } });
  await w.call('POST', `/api/copilot/lobbies/${a}/leave`, { who: 1, body: {} });
  const e = (await w.call('GET', '/api/copilot/board')).data.entries[0];
  assert.deepEqual(e.driver.look, { tag: { text: 'RED', color: '#E30613', fmt: null } });
  assert.equal(e.codriver.look, undefined, 'no team: no tag');
});
