// Embeds (src/embeds.js): every kind is a page any site may frame, its script compiles, it reads /api/v1 as anyone does;
// the custom events' API they read (src/publicapi.js): the public ones only, a private one's details only with its code.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from '../src/index.js';
import { embedKind, embedPage } from '../src/embeds.js';
import { customApi } from '../src/customevents.js';
import { MENU_NAMES } from '../src/stages.js';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000;
const get = async (env, path) => {
  const res = await worker.fetch(new Request('https://acrdaily.test' + path), env, { waitUntil() {} });
  const type = res.headers.get('Content-Type') || '';
  return { res, status: res.status, body: type.includes('json') ? await res.json() : await res.text() };
};
const script = (html) => html.split('<script>')[1].split('</script>')[0];

test('every embed\'s address, and none else', () => {
  const ok = { '/embed/event/43': ['event', '43'], '/embed/event/43/live': ['live', '43'], '/embed/championship/champ001': ['championship', 'champ001'],
    '/embed/championships': ['championships', ''], '/embed/ranking': ['ranking', ''], '/embed/daily': ['daily', ''],
    '/embed/timetrial': ['timetrial', ''], '/embed/cup/abcd1234': ['cup', 'abcd1234'], [`/embed/driver/${sid(1)}`]: ['driver', sid(1)],
    '/embed/custom': ['custom', ''], '/embed/custom/7': ['customone', '7'] };
  for (const [p, [kind, id]] of Object.entries(ok)) assert.deepEqual(embedKind(p), { kind, id }, p);
  for (const p of ['/embed/championship/champ001/live', '/embed/driver/123', '/embed/cup/ABC', '/embed/custom/x', '/embed/ranking/2', '/embed/'])
    assert.equal(embedKind(p), null, p);
});

test('each embed is a page: framed by any site, its script compiles, its options read safely', async () => {
  const { env } = fakeD1();
  for (const p of ['/embed/championships', '/embed/ranking?country=IT&limit=10', '/embed/daily?slot=2', '/embed/timetrial?week=2026-12-14',
    '/embed/cup/abcd1234', `/embed/driver/${sid(1)}`, '/embed/custom', '/embed/custom/7?code=ABCD-EFGH&theme=light']) {
    const r = await get(env, p);
    assert.equal(r.status, 200, p);
    assert.match(r.res.headers.get('Content-Security-Policy'), /frame-ancestors \*/);
    assert.doesNotThrow(() => new Function(script(r.body)), p);
  }
  assert.equal((await get(env, '/embed/nothing')).status, 404);
  const page = embedPage('ranking', '', new URLSearchParams('country=it"><script>&limit=9999&date=x</script>'), 'https://acrdaily.test');
  const cfg = JSON.parse(script(page).match(/var C=(\{.*?\}),W=/)[1]);
  assert.deepEqual([cfg.country, cfg.limit, cfg.date], ['', 0, ''], 'none of them: a limit of 1-100 only, the ranking 25 by default');
  assert.equal(JSON.parse(script(embedPage('ranking', '', new URLSearchParams('country=IT&limit=10'), '')).match(/var C=(\{.*?\}),W=/)[1]).country, 'it');
  assert.ok(!/<\/script>.*<\/script>.*<\/script>/s.test(page));
});

test('custom events in the API: the public ones listed, a private one\'s details only with its code', async () => {
  const f = fakeD1({ LIVE_FROM: '2026-11-18', LIVE_PUBLIC: '1', LEAGUES_MIN_APP: '0.0.5' });
  Object.assign(f.env, { SITE_URL: 'https://acrdaily.test' });
  const wales = Object.entries(MENU_NAMES).filter(([id]) => id.startsWith('Weles')).slice(0, 2).map(([id, name]) => ({ track: `Wales ${name}`, stage_id: id }));
  for (const r of wales) f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', 8000, 0, ?)').run(r.track, r.stage_id);
  f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(1), 'Ann');
  const me = { ...f.db.prepare('SELECT * FROM players WHERE steam_id = ?').get(sid(1)) };
  const make = async (o) => {
    const url = new URL('https://acrdaily.test/api/custom');
    const body = { name: 'Friday Night Rally', starts: Date.now() + 2 * H, maxDrivers: 8, gapS: 60, turnS: 20, breakMin: 2, firstMin: 5,
      public: true, crew: false, event: { rally: 'Wales', car: 'Skoda Fabia RS Rally2', rules: {},
        stages: wales.map((r, k) => ({ track: r.track, day: 1, service: k === 0, weather: 'Clear', time: `1${k}:00` })) }, ...o };
    const res = await customApi(new Request(url, { method: 'POST', body: JSON.stringify(body) }), f.env, url.pathname, url, me, true);
    const j = await res.json();
    assert.equal(res.status, 200, JSON.stringify(j));
    return j.id;
  };
  const pub = await make({});
  const priv = await make({ name: 'Secret Night', public: false });
  const list = await get(f.env, '/api/v1/custom');
  assert.equal(list.status, 200);
  assert.deepEqual(list.body.upcoming.map((c) => c.name), ['Friday Night Rally']);
  const c = list.body.upcoming[0];
  assert.equal(c.url, `https://acrdaily.test/c/${pub}`);
  assert.deepEqual([c.car, c.stages, c.signups, c.maxDrivers, c.private], ['Skoda Fabia RS Rally2', 2, 0, 8, false]);
  const one = await get(f.env, `/api/v1/custom/${pub}`);
  assert.equal(one.body.locked, false);
  assert.equal(one.body.stagesList.length, 2);
  const locked = await get(f.env, `/api/v1/custom/${priv}`);
  assert.deepEqual([locked.body.locked, locked.body.name, locked.body.stagesList], [true, 'Secret Night', undefined]);
  const code = f.db.prepare('SELECT code FROM custom_events WHERE id = ?').get(priv).code;
  const open = await get(f.env, `/api/v1/custom/${priv}?code=${code}`);
  assert.equal(open.body.locked, false);
  assert.equal(open.body.code, undefined, 'its code is its maker\'s, never the API\'s');
  assert.equal((await get(f.env, '/api/v1/custom/999')).status, 404);
  assert.ok((await get(f.env, '/api/v1')).body.embeds.includes('https://acrdaily.test/embed/ranking'));
});
