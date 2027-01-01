// The live relay's rooms (src/relay.js), without a network: who hears whom. The same cases as client/tests/test_livelink.py has for
// live/relay.py; its LiveLink tests run against this Worker too (README.md).   node --test live/cloudflare/test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { FAR_EVERY, FLOOD, MAX_RATE, NEAR_MAX, Relay, nameKey, plain } from '../src/relay.js';
import { LIVE_TICKET_MS, liveKey, liveTicket, readTicketWith } from '../../../server/src/livetickets.js';

const T = 'Monte Carlo St. Geniez - Mézien';
let clock = 1_800_000_000_000;
const relay = (o = {}) => new Relay({ now: () => clock, ...o });

/** A driver's app: got, all it was sent; say, a word of its own. */
function app(r, hello = {}) {
  const got = [];
  const a = { got, closed: false };
  a.c = r.connect({ send: (x) => got.push(JSON.parse(x)), close: () => { a.closed = true; } });
  a.say = (m) => { clock += 100; return r.message(a.c, typeof m === 'string' ? m : JSON.stringify(m)); };
  a.of = (t) => got.filter((m) => m.t === t);
  if (hello) a.say({ t: 'hello', v: 1, name: 'x', ...hello });
  return a;
}
const drive = (x = 0, z = 0, o = {}) => ({ t: 's', track: T, at: [0, 0], run: 1, s: [[100, x, 1, z, 0, 0, 0]], ...o });

test('the others on your stage, and nobody else', () => {
  const r = relay(), a = app(r, { name: 'Alice', car: 'Skoda' }), b = app(r, { name: 'Bob' }), c = app(r, { name: 'Carol' });
  b.say({ t: 'track', track: T, at: [0, 0] });
  c.say({ t: 'track', track: 'Wales Afon Bidno', at: [0, 0] });
  a.say(drive(3, 4, { root: [-0.13, -0.57], d: [100, 88, 3, 6000, 1, 0, 0], g: [[0, 1, 0]] }));
  assert.deepEqual(b.of('s'), [{ t: 's', id: a.c.id, sid: '', name: 'Alice', car: 'Skoda', run: 1, s: [[100, 3, 1, 4, 0, 0, 0]],
    root: [-0.13, -0.57], d: [100, 88, 3, 6000, 1, 0, 0], g: [[0, 1, 0]] }]);
  assert.equal(c.of('s').length + a.of('s').length, 0);
  a.say({ t: 'leave' });
  assert.deepEqual(b.of('bye'), [{ t: 'bye', id: a.c.id }]);
  assert.equal(r.rooms.size, 2);
});

test('an app that closes says bye for its driver, once', () => {
  const r = relay(), a = app(r), b = app(r);
  b.say({ t: 'track', track: T }); a.say(drive());
  r.gone(a.c); r.gone(a.c);
  assert.equal(b.of('bye').length, 1);
  a.say(drive());
  assert.equal(b.of('s').length, 1);
  r.gone(b.c);
  assert.deepEqual([r.rooms.size, r.conns.size], [0, 0]);
});

test('ghost cars off: sends, and hears nobody', () => {
  const r = relay(), a = app(r, { watch: false }), b = app(r);
  a.say(drive()); b.say(drive()); a.say(drive());
  assert.equal(b.of('s').length, 1);
  assert.deepEqual(a.got.map((m) => m.t), ['welcome']);
});

test('one stage in two languages is one room; two stages of one name are two', () => {
  const r = relay(), en = app(r), fr = app(r), far = app(r);
  en.say({ t: 'track', track: 'Greece Elatia Reverse', at: [100, 200] });
  fr.say({ t: 'track', track: 'Grèce Elatia inversé', at: [110, 205] });
  assert.equal(en.c.room, fr.c.room);
  far.say({ t: 'track', track: 'Greece Elatia Reverse', at: [9000, 200] });
  assert.notEqual(far.c.room, en.c.room);
  const zh = app(r);
  zh.say({ t: 'track', track: '希腊 埃拉蒂亚反向' });
  assert.notEqual(zh.c.room, en.c.room);
  r.setStageNames({ '希腊 埃拉蒂亚反向': 'Greece Elatia Reverse' });
  zh.say({ t: 'track', track: '希腊 埃拉蒂亚反向' });
  assert.equal(zh.c.room, en.c.room);
  assert.equal(nameKey(' St. Geniez – Mézien_1 '), 'stgeniezmézien1');
});

test('an event has a room of its own', () => {
  const r = relay(), a = app(r), b = app(r), c = app(r);
  a.say({ t: 'track', track: T, room: 'ev:12' }); b.say({ t: 'track', track: T, room: 'EV:12' }); c.say({ t: 'track', track: T });
  assert.equal(a.c.room, b.c.room);
  assert.notEqual(a.c.room, c.c.room);
});

test('a driver far away comes one message in ten, one of the nearest every time, the one followed always', () => {
  const r = relay(), me = app(r), near = app(r), far = app(r);
  me.say({ t: 'track', track: T, at: [0, 0] });
  near.say(drive(10, 0)); far.say(drive(5000, 0));
  clock += 2000; near.say(drive(10, 0));
  me.got.length = 0;
  const go = () => { for (let i = 0; i < FAR_EVERY * 2; i++) { near.say(drive(10, 0)); far.say(drive(5000, 0)); } };
  go();
  assert.deepEqual([me.of('s').filter((m) => m.id === near.c.id).length, me.of('s').filter((m) => m.id === far.c.id).length], [20, 2]);
  me.say({ t: 'follow', id: far.c.id }); me.got.length = 0;
  go();
  assert.equal(me.of('s').filter((m) => m.id === far.c.id).length, 20);
  for (let i = 0; i < 30; i++) app(r).say(drive(20 + i, 0));
  clock += 2000; near.say(drive(10, 0));
  assert.equal(me.c.near.size, NEAR_MAX + 1);
});

test('a car standing far away comes every 3 s, so no app forgets it (5 s); one driving there still one message in ten', () => {
  const r = relay(), me = app(r), far = app(r);
  me.say({ t: 'track', track: T, at: [0, 0] });
  far.say(drive(5000, 0)); clock += 2000; far.say(drive(5000, 0));
  /** n messages, one every `ms`: the times between those that reach me */
  const gaps = (n, ms, o) => {
    const at = [];
    for (let i = 0; i < n; i++) { const had = me.got.length; clock += ms - 100; far.say(drive(5000, 0, o)); if (me.got.length > had) at.push(clock); }
    return at.slice(1).map((t, i) => t - at[i]);
  };
  assert.deepEqual(gaps(24, 500, { run: -7, s: [[0, 5000, 1, 0, 0, 0, 0]] }), [3000, 3000, 3000]);
  assert.deepEqual(gaps(40, 100), [1000, 1000, 1000]);
});

test('a name in plain letters, which every app can write into the game\'s file', () => {
  for (const [name, want] of [['Jérôme', 'Jerome'], ['Łukasz', 'Lukasz'], ['Søren Ærø', 'Soren Aero'], ['Þór Straße', 'Thor Strasse'], ['Işık đ œ ð', 'Isik d oe d'],
    ['Zoë\u3000 ★  Ｂ', 'Zoe B'], ['Zoe\u0308', 'Zoe'], ['ナナミ 7', '7'], ['ナナミ', 'Driver 1234'], ['ナナ-ミ!', 'Driver 1234'], ['Ana [GER] ^_^', 'Ana [GER] ^_^'], ['^_^', '^_^']]) {
    assert.equal(plain(name, '00001234'), want);
  }
  assert.equal(plain('ナナミ', ''), 'Driver');
  assert.equal(plain('ß'.repeat(32), '1').length, 32);
});

test('the others get a driver\'s name in plain letters, and the real one beside it only when it differs', async () => {
  const r = relay({ check: (t) => t }), me = app(r, null);
  await me.say({ t: 'hello', ticket: { s: '1', n: 'Me' } });
  me.say({ t: 'track', track: T, at: [0, 0] });
  const got = [];
  for (const [s, n] of [['2', 'Jérôme'], ['3', 'Łukasz'], ['00001234', 'ナナミ'], ['5', 'Ana']]) {
    const a = app(r, null);
    await a.say({ t: 'hello', ticket: { s, n } });
    a.say(drive());
    const m = me.of('s').at(-1);
    got.push([m.sid, m.name, m.fullName, 'fullName' in m]);
  }
  assert.deepEqual(got, [['2', 'Jerome', 'Jérôme', true], ['3', 'Lukasz', 'Łukasz', true], ['00001234', 'Driver 1234', 'ナナミ', true], ['5', 'Ana', undefined, false]]);
});

test('WATCH gets the drivers it asks for from any room, each message once', async () => {
  const r = relay({ check: (t) => t }), tv = app(r, null), a = app(r, null);
  await tv.say({ t: 'hello', ticket: { s: '1', n: 'TV' } }); await a.say({ t: 'hello', ticket: { s: '2', n: 'Ana' } });
  tv.say({ t: 'want', sids: ['2', 5, ' '] });
  a.say(drive(0, 0, { room: 'free' })); a.say(drive(0, 0, { room: 'free' }));
  assert.equal(tv.of('s').length, 2);
  tv.say({ t: 'track', track: T, at: [0, 0], room: 'free' });
  a.say(drive(0, 0, { room: 'free' }));
  assert.equal(tv.of('s').length, 3);
  tv.say({ t: 'want', sids: [] }); tv.say({ t: 'leave' }); a.say(drive(0, 0, { room: 'free' }));
  assert.equal(tv.of('s').length, 3);
  assert.equal(r.wanters.size, 0);
});

test('a crew\'s voice goes to its partner only, in the menus too', () => {
  const r = relay(), a = app(r), b = app(r), c = app(r);
  a.say({ t: 'crew', room: 'cp:7' }); b.say({ t: 'crew', room: 'cp:7' }); c.say({ t: 'crew', room: 'cp:8' });
  a.say({ t: 'x', b: 'hi' });
  assert.deepEqual([b.of('x'), c.of('x'), a.of('x')], [[{ t: 'x', id: a.c.id, sid: '', b: 'hi' }], [], []]);
  b.say({ t: 'crew', room: '' }); a.say({ t: 'x', b: 'hi' }); a.say({ t: 'x', b: 'y'.repeat(4001) });
  assert.equal(b.of('x').length, 1);
  c.say({ t: 'crew', room: 'ev:8' });                                        // (no crew's room: none)
  assert.equal(r.crews.size, 1);
  // on a stage: in a crew's or the school's room, not in anyone's
  const d = app(r), e = app(r), f = app(r), g = app(r);
  d.say({ t: 'track', track: T, room: 'school:roam' }); e.say({ t: 'track', track: T, room: 'school:roam' });
  f.say({ t: 'track', track: T }); g.say({ t: 'track', track: T });
  d.say({ t: 'x', b: 'tag' }); f.say({ t: 'x', b: 'no' });
  assert.deepEqual([e.of('x').length, g.of('x').length], [1, 0]);
  assert.deepEqual(r.who('school:roam'), { room: 'school:roam', drivers: [{ name: 'x', car: '' }, { name: 'x', car: '' }] });
  assert.equal(r.who('cp:7'), null);
});

test('only with the server\'s ticket, under its name, one connection a driver; what the app says right behind its hello counts', async () => {
  const env = { ADMIN_KEY: 'k' }, key = await liveKey(env);
  const tk = async (s, n, now) => (await liveTicket(env, { steam_id: s, name: n }, now)).ticket;
  const r = relay({ check: (t) => readTicketWith(key, t) });
  const bad = app(r, null);
  bad.say(drive());                                                          // (before its hello: nothing)
  assert.equal(r.rooms.size, 0);
  await bad.say({ t: 'hello', ticket: await tk('1', 'Old', Date.now() - LIVE_TICKET_MS - 1), name: 'Somebody' });
  assert.deepEqual([bad.of('error'), bad.closed, r.conns.size], [[{ t: 'error', e: 'ticket' }], true, 0]);
  const a = app(r, null), b = app(r, null);
  await b.say({ t: 'hello', ticket: await tk('2', 'Bob') });
  b.say({ t: 'track', track: T, at: [0, 0] });
  const t = await tk('1', 'Alice'), said = a.say({ t: 'hello', ticket: t, name: 'Bob really' });
  a.say({ t: 'track', track: T, at: [0, 0] }); a.say({ t: 'hello', ticket: t, livery: 'Red', liveryId: 5 }); a.say(drive());
  assert.equal(b.of('s').length, 0);
  await said; await new Promise((z) => { setTimeout(z, 20); });
  const [s] = b.of('s');
  assert.deepEqual([s.name, s.sid, s.livery, s.liveryId], ['Alice', '1', 'Red', 5]);
  const again = app(r, null);
  await again.say({ t: 'hello', ticket: t });
  assert.deepEqual([a.closed, again.closed, b.of('bye').length, r.conns.size], [true, false, 1, 2]);
});

test('the key can\'t be asked for: closed without "refused", so the app tries again', async () => {
  const r = relay({ check: async () => { throw new Error('no key'); } }), a = app(r, null);
  await a.say({ t: 'hello', ticket: 't' });
  assert.deepEqual([a.closed, a.of('error').length], [true, 0]);
});

test('bad words are dropped, too many too, and a flood is closed', () => {
  const r = relay(), a = app(r), b = app(r);
  b.say({ t: 'track', track: T, at: [0, 0] });
  for (const m of ['', '{', '[]', 'null', '1', '{"t":"s"}', { t: 's', track: '', s: [] }, { t: 'want', sids: 'x' }, { t: 'follow', id: 'x' }, drive(0, 0, { s: [[1, 2]] }),
    drive(1e7, 0), drive(0, 0, { s: 'x' }), { t: 'crew', room: 5 }, { t: 'x', b: 5 }]) { a.say(m); clock += 1000; }
  assert.equal(b.of('s').length, 0);
  a.say(drive(0, 0, { root: [9, 9], d: [1], g: [[1, 2]] }));
  assert.deepEqual(Object.keys(b.of('s')[0]), ['t', 'id', 'sid', 'name', 'car', 'run', 's']);
  clock = Math.floor(clock / 1000 + 1) * 1000; b.got.length = 0;
  for (let i = 0; i < 100; i++) r.message(a.c, JSON.stringify(drive()));
  assert.equal(b.of('s').length, MAX_RATE);
  for (let i = 0; i < FLOOD; i++) r.message(a.c, '{}');
  assert.equal(a.closed, true);
  r.message(b.c, 'x'.repeat(20000));
  assert.equal(b.closed, true);
});
