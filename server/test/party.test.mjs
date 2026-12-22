// PARTY (src/party.js): a party rally's turns and standings, seats, READY, and above all what a host's PC may do for
// someone else: through the worker itself on a real SQLite (schema.sql).
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import worker from '../src/index.js';
import { PT, checkRally, cleanCode, partyTick, standings, turns } from '../src/party.js';
import { weekOf } from '../src/timetrial.js';
import { PACENOTES } from '../src/pacenotes.js';
import { fakeD1, sid } from './faked1.mjs';

const SITE = 'https://acrdaily.com';
const today = () => new Date().toISOString().slice(0, 10);
const seats = (...ids) => ids.map((id) => ({ id }));
const T = (seat_id, no, ms) => ({ seat_id, no, status: ms == null ? 'dnf' : 'finished', total_ms: ms });

// ------------------------------------------------------------------ the sums

test('standings: totals, gaps, shared places; a DNF is the stage\'s slowest + a minute', () => {
  const t = [T(1, 1, 100000), T(2, 1, 110000), T(3, 1, null), T(1, 2, 105000), T(2, 2, 95000), T(3, 2, 90000)];
  const s = standings(seats(1, 2, 3), t, 2);
  assert.deepEqual(s.map((r) => [r.seat, r.place, r.totalMs, r.gapMs, r.dnfs]), [[1, 1, 205000, 0, 0], [2, 1, 205000, 0, 0], [3, 3, 260000, 55000, 1]]);
  assert.deepEqual(s[2].stages[0], { no: 1, ms: 110000 + PT.dnfMs, dnf: true });
  assert.deepEqual(standings(seats(1, 2), [T(1, 1, null), T(2, 1, null)], 1).map((r) => [r.totalMs, r.stages[0].ms]), [[0, null], [0, null]], 'a stage nobody finished counts for nobody');
});

test('turns: SS1 as they joined, then last place first and the leader last; a skip, a late one, someone leaving', () => {
  const all = seats(1, 2, 3);
  assert.deepEqual(turns(2, all, all, []).queue, [1, 2, 3]);
  const ss1 = [T(1, 1, 100000), T(2, 1, 120000), T(3, 1, 110000)];
  assert.deepEqual([turns(2, all, all, ss1.slice(0, 1)).no, turns(2, all, all, ss1.slice(0, 1)).queue], [1, [2, 3]]);
  assert.deepEqual([turns(2, all, all, ss1).no, turns(2, all, all, ss1).queue], [2, [2, 3, 1]]);
  assert.deepEqual(turns(2, [{ id: 1 }, { id: 2, skipped: 2 }, { id: 3 }], all, ss1).queue, [3, 1, 2], 'later on this stage');
  assert.deepEqual(turns(2, [{ id: 1 }, { id: 2, skipped: 1 }, { id: 3 }], all, ss1).queue, [2, 3, 1], 'only on the one they skipped');
  // a fourth joins after SS1: they drive SS1's queue first (its time still to set), then go on with everyone
  assert.deepEqual([turns(2, seats(1, 2, 3, 4), seats(1, 2, 3, 4), ss1).no, turns(2, seats(1, 2, 3, 4), seats(1, 2, 3, 4), ss1).queue], [1, [4]]);
  // one leaves: not waited for, still in the standings
  const t = turns(2, seats(1, 3), all, ss1.concat(T(1, 2, 90000), T(3, 2, 95000)));
  assert.deepEqual([t.over, t.queue, t.standings.map((r) => r.seat)], [true, [], [1, 3, 2]]);
  assert.deepEqual(turns(2, [], all, ss1).over, false, 'nobody left is not a finish');
});

test('a rally\'s set-up: within its limits; a random one has no stage twice', () => {
  const tracks = Array.from({ length: 14 }, (_, i) => 'S' + i);
  const r = checkRally({ random: 12 }, tracks).value;
  assert.equal(new Set(r.stages.map((s) => s.track)).size, 12);
  assert.deepEqual([r.car, r.damage, r.repair], [null, 'carry', 3]);
  assert.deepEqual(checkRally({ stages: [{ track: 'S1' }], car: 'Skoda Fabia RS Rally2', damage: 'fresh', repair: 0 }, tracks).value,
    { stages: [{ track: 'S1', weather: 'Clear', time: 'midday' }], car: 'Skoda Fabia RS Rally2', damage: 'fresh', repair: 0 });
  for (const bad of [{}, { random: 0 }, { random: 13 }, { random: 1.5 }, { stages: [] }, { stages: [{ track: 'X' }] }, { stages: [{ track: 'S1', weather: 'constructor' }] },
    { stages: [{ track: 'S1', time: 'never' }] }, { stages: [{ track: 'S1' }], car: 'A bus' }, { stages: [{ track: 'S1' }], repair: 9 }]) {
    assert.ok(checkRally(bad, tracks).error, JSON.stringify(bad));
  }
});

test('codes as people type them', () => {
  assert.equal(cleanCode('abcd-2345'), 'ABCD2345');
  for (const bad of ['', 'ABC', 'ABCDEFGHJ', 'ABCD10OI']) assert.equal(cleanCode(bad), null);
});

// ------------------------------------------------------------------ a party, through the worker

function world(vars = {}) {
  const f = fakeD1({ ADMIN_KEY: 'k'.repeat(32), COPILOT_FROM: '2026-11-24', TIME_TRIAL_FROM: '2026-11-09', CREDITS_FROM: '2026-10-12', CREDITS_MIN_APP: '0.0.9', ...vars });
  const { db } = f, tok = {};
  const pts = JSON.stringify(Array.from({ length: 301 }, (_, i) => [i * 10, 0]));
  Object.keys(PACENOTES).slice(0, 6).forEach((id, i) => {
    db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, ?, 3000, 0, ?)').run('Wales ' + i, pts, id);
    db.prepare("INSERT INTO pool (track, car, enabled) VALUES (?, '*', 1)").run('Wales ' + i);
  });
  const person = (i, id = sid(i)) => {
    tok[i] = String(i).repeat(64).slice(0, 64);
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(id, 'Driver ' + i);
    db.prepare("INSERT INTO credits (steam_id, balance, last_day) VALUES (?, 500, 'x')").run(id);
    db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)').run(createHash('sha256').update(tok[i]).digest('hex'), id);
  };
  for (let i = 1; i <= 5; i++) person(i);
  const call = async (path, who, body, { seat, web = true } = {}) => {
    const headers = { 'User-Agent': 'ACR-Daily/0.2.19 public', ...(body ? { 'Content-Type': 'application/json' } : {}), ...(seat != null ? { 'X-ACR-Seat': String(seat) } : {}),
      ...(who ? (web ? { Cookie: 'acr_session=' + tok[who], Origin: SITE } : { Authorization: 'Bearer ' + tok[who] }) : {}) };
    const r = await worker.fetch(new Request(SITE + path, { method: body ? 'POST' : 'GET', headers, ...(body ? { body: JSON.stringify(body) } : {}) }), f.env, { waitUntil() {} });
    const text = await r.text();
    let data = null;
    try { data = JSON.parse(text); } catch { /* (a page) */ }
    return { status: r.status, data, text };
  };
  const party = async (...others) => {
    const p = (await call('/api/party', 1, {})).data.party, P = `/api/party/${p.code}`;
    const seat = { 1: p.seats[0].seat };
    for (const i of others) {
      await call(`${P}/join`, i, {});
      const k = (await call('/api/party/mine', 1)).data.party.knocking[0];
      await call(`${P}/ok`, 1, { seat: k.seat });
      seat[i] = k.seat;
    }
    return { code: p.code, P, seat };
  };
  return { ...f, call, party, person, tok };
}

test('in: asked on the phone, let in by the host; a guest by name; full; one party at a time', async () => {
  const w = world();
  const { code, P } = await w.party();
  assert.equal((await w.call(`${P}/join`, null, {})).status, 401);
  let v = (await w.call(`${P}/join`, 2, {})).data.party;
  assert.deepEqual([v.me.ok, v.seats.length, v.waiting], [false, 1, 1]);
  assert.equal(v.knocking, undefined, 'who waits is the host\'s to see');
  assert.equal((await w.call(`${P}/ok`, 2, { seat: v.me.seat })).status, 403, 'nobody lets themselves in');
  assert.equal((await w.call(`${P}/ready`, 2, {})).status, 403);
  await w.call(`${P}/ok`, 1, { seat: v.me.seat });
  v = (await w.call(P, 2)).data.party;
  assert.deepEqual([v.me.ok, v.seats.map((s) => s.name)], [true, ['Driver 1', 'Driver 2']]);
  assert.equal((await w.call(`${P}/guest`, 1, { name: '<b>' })).status, 400);
  for (let i = 0; i < PT.seats - 2; i++) assert.equal((await w.call(`${P}/guest`, 1, { name: `Guest ${i}` })).status, 200);
  assert.equal((await w.call(`${P}/guest`, 1, { name: 'Too many' })).status, 409);
  assert.equal((await w.call(`${P}/join`, 3, {})).status, 409);
  assert.equal((await w.call(`${P}/remove`, 1, { seat: v.seats[0].seat })).data.party.seats[0].name, 'Driver 1', 'the host stays');
  // another party: out of the first, but a host has to end theirs
  const b = (await w.call('/api/party', 3, {})).data.party.code;
  assert.equal((await w.call(`/api/party/${b}/join`, 2, {})).status, 200);
  assert.ok(!(await w.call(P, 2)).data.party.seats.some((s) => s.name === 'Driver 2'));
  assert.equal((await w.call(`/api/party/${b}/join`, 1, {})).status, 409);
  // and back: the same seat, let in again
  await w.call(`${P}/join`, 2, {});
  assert.equal((await w.call(P, 2)).data.party.me.ok, false);
  await w.call(`${P}/end`, 1, {});
  assert.equal((await w.call(P, 2)).data.party.state, 'over');
  assert.equal((await w.call(`${P}/join`, 4, {})).status, 410);
  assert.equal((await w.call('/api/party/mine', 1)).data.party, null);
  assert.equal((await w.call(`/p/${code.toLowerCase()}`, null)).status, 200);
  assert.equal((await w.call('/p/ZZZZ2222', null)).status, 404);
});

test('a party rally, driven to its end', async () => {
  const w = world();
  const { P, seat } = await w.party(2);
  const guest = (await w.call(`${P}/guest`, 1, { name: 'Gran' })).data.party.seats[2].seat;
  assert.equal((await w.call(`${P}/rally`, 2, { random: 2 })).status, 403);
  let p = (await w.call(`${P}/rally`, 1, { stages: [{ track: 'Wales 0' }, { track: 'Wales 1', weather: 'LightRain', time: 'evening' }], car: 'Skoda Fabia RS Rally2', repair: 1 })).data.party;
  assert.deepEqual([p.turn.name, p.turn.no, p.turn.ch.track, p.turn.ch.route.length, p.turn.ch.id.split('/').slice(1).join('/')], ['Driver 1', 1, 'Wales 0', 301, `1/${seat[1]}`]);
  assert.equal((await w.call(P, 2)).data.party.turn, undefined, 'the stage to drive is the host\'s app\'s');
  assert.deepEqual(p.rally.stages.map((s) => s.service), [false, true]);
  const time = (s, no, ms, o = {}) => w.call(`${P}/time`, 1, { seat: s, no, status: ms == null ? 'dnf' : 'finished', totalMs: ms, ...o });
  assert.equal((await time(seat[2], 1, 100000)).status, 409, 'not their turn');
  assert.equal((await time(seat[1], 1, 5)).status, 400);
  await time(seat[1], 1, 100000, { penaltyMs: 5000 });
  assert.equal((await time(seat[1], 1, 90000)).status, 200, 'sent again: the first stays');
  p = (await w.call(`${P}/skip`, 1, { seat: seat[2] })).data.party;
  assert.deepEqual([p.turn.name, p.rally.queue.map((q) => q.name)], ['Gran', ['Gran', 'Driver 2']]);
  await time(guest, 1, 130000);
  p = (await w.call(`${P}/skip`, 1, { seat: seat[2] })).data.party;
  assert.deepEqual([p.rally.no, p.turn.name], [2, 'Driver 2'], 'a second skip is a DNF: last, so first on SS2');
  assert.deepEqual(p.rally.standings.map((r) => [r.name, r.totalMs]), [['Driver 1', 100000], ['Gran', 130000], ['Driver 2', 190000]]);
  await time(seat[2], 2, 80000);
  await time(guest, 2, null);
  p = (await time(seat[1], 2, 85000)).data.party;
  assert.deepEqual([p.rally.over, p.turn, p.rally.standings.map((r) => [r.place, r.name, r.totalMs])],
    [true, undefined, [[1, 'Driver 1', 185000], [2, 'Driver 2', 270000], [3, 'Gran', 275000]]]);
  assert.equal(w.db.prepare('SELECT (SELECT COUNT(*) FROM runs) + (SELECT COUNT(*) FROM credit_ledger) AS n').get().n, 0, 'on no board, no credits');
  // someone in after SS1: SS1 counts as missed, and they drive SS2 with everyone (last: so first)
  await w.call(`${P}/rally`, 1, { random: 2, car: 'Skoda Fabia RS Rally2' });
  for (const s of [seat[1], seat[2], guest]) await time(s, 1, 100000);
  p = (await w.call(`${P}/guest`, 1, { name: 'Late' })).data.party;
  assert.deepEqual([p.rally.no, p.turn.name, p.rally.standings.at(-1).totalMs], [2, 'Late', 160000]);
  await w.call(`${P}/join`, 3, {});
  const k = (await w.call('/api/party/mine', 1)).data.party.knocking[0].seat;
  p = (await w.call(`${P}/ok`, 1, { seat: k })).data.party;
  assert.deepEqual([p.rally.no, p.rally.queue.length], [2, 5]);
  // each their own car: no turn until it is picked
  p = (await w.call(`${P}/rally`, 1, { random: 1 })).data.party;
  assert.deepEqual([p.turn.needsCar, p.turn.ch, p.rally.times], [true, undefined, []]);
  p = (await w.call(`${P}/car`, 1, { seat: seat[1], car: 'Skoda Fabia RS Rally2' })).data.party;
  assert.equal(p.turn.ch.car, 'Skoda Fabia RS Rally2');
});

const liveBody = (cid) => ({ challengeId: cid, x: 1, z: 1, progress: 0, totalMs: 0, resets: 0, state: 'live', startedAt: Date.now() / 1000, country: 'Poland' });

test('the host\'s PC drives for a seat: only once they pressed READY, only that event, on their account', async () => {
  const w = world();
  const { P, seat } = await w.party(2);
  const ss1 = `${today()}/1`, go = (cid, s, o) => w.call('/api/live', 1, liveBody(cid), { seat: s, web: false, ...o });
  await w.call(`${P}/official`, 1, { what: 'ss1' });
  const no = await go(ss1, seat[2]);
  assert.deepEqual([no.status, /not pressed READY/.test(no.data.error)], [403, true]);
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM attempts').get().n, 0, 'their go is safe');
  await w.call(`${P}/ready`, 2, {});
  assert.equal((await go(`${today()}/2`, seat[2])).status, 403, 'READY for SS1 is not for SS2');
  assert.equal((await go(ss1, seat[2])).status, 200);
  assert.deepEqual(w.db.prepare('SELECT steam_id, slot FROM attempts').all().map((x) => [x.steam_id, x.slot]), [[sid(2), 1]]);
  assert.equal(w.db.prepare('SELECT country FROM players WHERE steam_id = ?').get(sid(2)).country, null, 'the host\'s in-game flag is not theirs');
  const v = (await w.call(P, 2)).data.party;
  assert.deepEqual(v.official.seats.map((s) => [s.name, s.ready, s.driven]), [['Driver 1', false, false], ['Driver 2', true, true]]);
  assert.match(v.official.mine.why.text, /driven it already/);
  assert.equal((await w.call(`${P}/ready`, 2, {})).status, 409);
  // (what their phone says: at the wheel, then on its way, then the time)
  const mine = async () => { const m = (await w.call(P, 2)).data.party.official.mine; return [m.driving, m.driven, m.totalMs]; };
  assert.deepEqual(await mine(), [true, true, null]);
  assert.equal(v.official.seats[0].driving, false);
  w.db.exec('UPDATE live SET updated = updated - 40000');
  assert.deepEqual(await mine(), [false, true, null]);
  w.db.exec('UPDATE live SET updated = updated + 40000');
  w.db.prepare("INSERT INTO runs (date, slot, steam_id, track, car, status, total_ms, created) VALUES (?, 1, ?, 'T', 'C', 'finished', 391623, 1)").run(today(), sid(2));
  assert.deepEqual(await mine(), [false, true, 391623], 'the time, though the last position is fresh');
});

test('a seat is never more than driving, and never anyone else\'s', async () => {
  const w = world();
  const { P, seat } = await w.party(2);
  const other = (await w.call('/api/party', 3, {})).data.party;
  const guest = (await w.call(`${P}/guest`, 1, { name: 'Gran' })).data.party.seats[2].seat;
  await w.call(`${P}/official`, 1, { what: 'ss1' });
  await w.call(`${P}/ready`, 2, {});
  const as = (path, who, body, s = seat[2]) => w.call(path, who, body, { seat: s, web: false });
  // nothing but driving: not their money, messages, name, team, account
  for (const [path, body] of [['/api/credits/wager', {}], ['/api/credits'], ['/api/me'], ['/api/me/name', { name: 'Hacked' }], ['/api/inbox'], ['/api/shop/buy', { item: 'x' }], ['/api/tt/enter', { slot: 2 }],
    ['/auth/email/delete', { sure: true }], ['/auth/qr/approve', { code: 'x' }], ['/api/teams', {}], ['/api/live/ticket', {}], ['/api/party', {}], [P, undefined]]) {
    const r = await as(path, 1, body);
    assert.equal(r.status, 403, path);
  }
  const ss1 = liveBody(`${today()}/1`);
  assert.equal((await as('/api/live', 3, ss1)).status, 403, 'another host');
  assert.equal((await as('/api/live', 2, ss1)).status, 403, 'nor the driver themselves from another PC: the host\'s app only');
  assert.equal((await as('/api/live', null, ss1)).status, 403);
  assert.equal((await as('/api/live', 1, ss1, other.seats[0].seat)).status, 403);
  assert.equal((await as('/api/live', 1, ss1, guest)).status, 403, 'a guest has no account');
  for (const bad of ['', '1 OR 1=1', '99999']) assert.equal((await as('/api/live', 1, ss1, bad)).status, 403, `seat "${bad}"`);
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM attempts').get().n, 0);
  // they leave: it is over at once, but for a run still on its way
  await w.call(`${P}/leave`, 2, {});
  assert.equal((await as('/api/live', 1, ss1)).status, 403);
  const late = await as('/api/runs', 1, { challengeId: `${today()}/1`, track: 'x', car: 'x', status: 'dnf' });
  assert.notEqual(late.status, 403, 'looked at as theirs: ' + JSON.stringify(late.data));
  w.db.prepare('UPDATE party_seats SET left_at = left_at - ?').run(PT.sendMs + 1);
  assert.equal((await as('/api/runs', 1, { challengeId: `${today()}/1` })).status, 403);
});

test('stakes and fees: on the driver\'s own phone before READY; an email account\'s as everyone\'s, 1V1s and cups too', async () => {
  const w = world();
  w.person(7, '1' + '0'.repeat(16));
  const { P } = await w.party(2, 7);
  await w.call(`${P}/official`, 1, { what: 'ss2' });
  let mine = (await w.call(P, 2)).data.party.official.mine;
  assert.equal(mine.why.pay, 'wager');
  assert.equal((await w.call(`${P}/ready`, 2, {})).status, 409);
  assert.equal((await w.call('/api/credits/wager', 2, {})).status, 200);
  assert.equal((await w.call(`${P}/ready`, 2, {})).status, 200);
  assert.equal((await w.call(P, 7)).data.party.official.mine.why.pay, 'wager');
  assert.equal((await w.call('/api/credits/wager', 7, {})).status, 200);
  assert.equal((await w.call(`${P}/ready`, 7, {})).status, 200);
  await w.call(`${P}/official`, 1, { what: 'tt2' });
  mine = (await w.call(P, 2)).data.party.official;
  assert.deepEqual([mine.id, mine.mine.why.pay, mine.mine.why.slot], [`tt:${weekOf(Date.now())}/2`, 'tt', 2]);
  assert.equal((await w.call(P, 7)).data.party.official.mine.why.pay, 'tt');
  const paid = (await w.call('/api/tt/enter', 7, { slot: 2 })).data;
  assert.ok(paid.entered && paid.fee > 0, JSON.stringify(paid));
  // a 1V1 with a stake between two email accounts, and a cup with a fee
  w.person(8, '1' + '0'.repeat(15) + '8');
  const H = 3600000, now = Date.now();
  const made = await w.call('/api/h2h', 7, { opponent: '1' + '0'.repeat(15) + '8', stake: 50, event: { rally: 'Wales', car: 'Skoda Fabia RS Rally2', stages: [{ day: 1, track: 'Wales 0', weather: 'Clear', time: '12:00' }], opens: now + H, closes: now + 48 * H } });
  assert.equal(made.status, 200, JSON.stringify(made.data));
  const yes = await w.call(`/api/h2h/${made.data.id}/accept`, 8, {});
  assert.equal(yes.data.status, 'accepted', JSON.stringify(yes.data));
  assert.equal(w.db.prepare('SELECT balance FROM credits WHERE steam_id = ?').get('1' + '0'.repeat(15) + '8').balance, 450);
  const cup = await w.call('/api/cups', 1, { name: 'Paid cup', size: 4, fee: 100, split: 'all', roundHours: 24, starts: now + 2 * H, event: { rally: 'Wales', car: 'Skoda Fabia RS Rally2', stages: [{ day: 1, track: 'Wales 0', weather: 'Clear', time: '12:00' }] } });
  assert.equal(cup.status, 200, JSON.stringify(cup.data));
  const inCup = await w.call(`/api/cups/${cup.data.id}/join`, 8, {});
  assert.equal(inCup.data.entered, true, JSON.stringify(inCup.data));
  assert.equal(w.db.prepare('SELECT fee FROM cup_entries WHERE steam_id = ?').get('1' + '0'.repeat(15) + '8').fee, 100);
  await w.call(`${P}/official`, 1, { what: 'tt1' });
  assert.equal((await w.call(`${P}/ready`, 7, {})).status, 200, 'the free one is for everyone');
  const off = await w.call(`${P}/ready`, 7, { on: false });
  assert.equal(off.data.party.official.mine.ready, false);
});

test('the CODRIVER daily from a seat: the lobby is the driver\'s, their go, once READY', async () => {
  const w = world();
  const { P, seat } = await w.party(2);
  await w.call(`${P}/official`, 1, { what: 'cp' });
  const make = () => w.call('/api/copilot/lobbies', 1, { role: 'driver' }, { seat: seat[2], web: false });
  assert.equal((await make()).status, 403);
  await w.call(`${P}/ready`, 2, {});
  const l = (await make()).data.lobby;
  assert.equal(l.host.steamId, sid(2));
  assert.equal((await w.call(`/api/copilot/lobbies/${l.id}/alone`, 1, {}, { seat: seat[2], web: false })).data.lobby.state, 'started');
  assert.deepEqual(w.db.prepare('SELECT steam_id, role FROM copilot_tries').all().map((x) => [x.steam_id, x.role]), [[sid(2), 'driver']]);
  assert.equal((await w.call(P, null)).data.party.official.hidden, true);
});

test('past its time: over by itself; the pages compile in every language', async () => {
  const w = world();
  const { code, P } = await w.party(2);
  for (const L of ['en', 'pl', 'hu', 'ja', 'de', 'fr', 'es', 'it', 'pt', 'zh']) {
    const r = await w.call(`/p/${code}?lang=${L}`, 2);
    for (const s of [...r.text.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1])) assert.doesNotThrow(() => new Function(s), L);
    assert.ok(!/\\\\'/.test(r.text), 'no stray backslashes');
  }
  w.db.prepare('UPDATE parties SET expires = ?').run(Date.now() - 1);
  assert.equal((await w.call(P, 2)).data.party.state, 'over');
  await partyTick(w.env, Date.now());
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM party_seats WHERE left_at IS NULL').get().n, 0);
  assert.equal((await w.call('/api/party', 2, {})).status, 200, 'free for another');
  await partyTick(w.env, Date.now() + PT.keepMs + 1000);
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM parties').get().n, 0);
});
