// CAREER > LICENCES pictures (src/licencemap.js, src/licenceshots.js): each test's road drawn from its pace notes, the
// licence emblems, and the in-game shots of each country served at /career/shot/<country>.webp.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { emblemSvg, mapScaleNote, mapSvg, planOf } from '../src/licencemap.js';
import { LICENCE_SHOTS } from '../src/licenceshots.js';
import { LICENCES } from '../src/licences.js';

test('a road from its pace notes: the same length as ACR Remixer makes it, a picture for every test', () => {
  assert.equal(mapScaleNote('L5 R4 long L4'), 596);
  assert.ok(planOf('200 R3 80').k.length > 0);
  for (const t of LICENCES.flatMap((l) => l.tests)) {
    const svg = mapSvg(t.notes, 400, 200, { labels: true });
    assert.match(svg, /^<svg[^>]*viewBox="0 0 400 200"/, t.title);
    assert.ok(!/NaN|Infinity/.test(svg), t.title);
  }
  for (let tier = 0; tier < 5; tier++) assert.match(emblemSvg(tier, 48), /^<svg/);
});

test('the shots: one per country, webp', () => {
  assert.deepEqual(Object.keys(LICENCE_SHOTS).sort(), ['alsace', 'greece', 'monte-carlo', 'sweden', 'wales']);
  for (const [k, b64] of Object.entries(LICENCE_SHOTS)) {
    const head = atob(b64.slice(0, 16));
    assert.equal(head.slice(0, 4) + head.slice(8, 12), 'RIFFWEBP', k);
  }
});
