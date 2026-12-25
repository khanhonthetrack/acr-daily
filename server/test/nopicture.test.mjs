// A driver without a picture is a "?" in every API answer (src/nopicture.js), and the picture is served.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import worker from '../src/index.js';
import { jsonText, NO_FLAG, NO_PICTURE, pictureSite } from '../src/nopicture.js';
import { fakeD1 } from './faked1.mjs';

const SITE = 'https://acr.example.dev';
const sid = (n) => '7656119800000000' + n;

test('null is the "?", a picture stays, nothing else changes', () => {
  pictureSite(SITE + '/');
  const said = '"avatar":null';
  const data = { avatar: null, steamAvatar: null, x: [{ avatar: 'https://a/b.jpg' }, { avatar: null, country: null }], comment: said, [said]: 1 };
  assert.deepEqual(JSON.parse(jsonText(data)), { ...data, avatar: SITE + NO_PICTURE,
    x: [{ avatar: 'https://a/b.jpg' }, { avatar: SITE + NO_PICTURE, country: null }] });
  assert.equal(jsonText(undefined), undefined);
});

test('a driver page\'s answer and the picture itself, through the worker', async () => {
  const w = fakeD1({ SITE_URL: SITE });
  w.db.exec(`INSERT INTO players (steam_id, name, avatar, created) VALUES ('${sid(1)}', 'Ann', NULL, 1), ('${sid(2)}', 'Bob', 'https://a/bob.jpg', 1)`);
  const get = (path) => worker.fetch(new Request(SITE + path), w.env, { waitUntil() {}, passThroughOnException() {} });
  assert.equal((await (await get('/api/drivers/' + sid(1))).json()).avatar, SITE + NO_PICTURE);
  assert.equal((await (await get('/api/drivers/' + sid(2))).json()).avatar, 'https://a/bob.jpg');
  assert.equal((await (await get('/api/drivers/' + sid(1))).json()).country, null, 'no flag stays none in the API');
  for (const path of [NO_PICTURE, NO_FLAG]) {
    const r = await get(path);
    assert.equal(r.headers.get('Content-Type'), 'image/png');
    assert.deepEqual(Buffer.from(await r.arrayBuffer()), readFileSync(new URL('../..' + path, import.meta.url)));
  }
});

test('every page that draws flags draws the "?" for none', () => {
  const dir = new URL('../src/', import.meta.url);
  const pages = readdirSync(dir).filter((f) => f.endsWith('.js') && readFileSync(new URL(f, dir), 'utf8').includes("'https://flagcdn.com/w"));
  assert.ok(pages.length >= 10, String(pages));
  for (const f of pages) assert.ok(readFileSync(new URL(f, dir), 'utf8').includes(`'${NO_FLAG}'`), f);
});
