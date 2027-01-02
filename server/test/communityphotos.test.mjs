// A COMMUNITY item's own photo (client/acr_daily/photos, its credit in photos.json): the key the app looks it up by
// (`photo`) is there, and its `image` is that very file as GitHub serves it, for apps without it bundled (14 Dec 2026:
// the new community stages' banners, shot in the game). node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { COMMUNITY } from '../src/community.js';

const PHOTOS = new URL('../../client/acr_daily/photos/', import.meta.url);
const META = JSON.parse(readFileSync(new URL('photos.json', PHOTOS), 'utf8'));
const RAW = 'https://raw.githubusercontent.com/khanhonthetrack/acr-daily/main/client/acr_daily/photos/';
const ITEMS = COMMUNITY.flatMap((c) => c.items);

test('every item photo is one of the app\'s, credited', () => {
  for (const it of ITEMS.filter((x) => x.photo)) {
    assert.ok(META[it.photo], `${it.id}: photo ${it.photo}`);
    assert.ok(existsSync(new URL(META[it.photo].file, PHOTOS)), `${it.id}: ${META[it.photo].file}`);
    assert.ok(META[it.photo].author && META[it.photo].licence, `${it.id}: credit`);
  }
});

test('the new community stages: a banner of their own, from GitHub for apps without it', () => {
  const ours = ITEMS.filter((x) => typeof x.image === 'string' && x.image.startsWith(RAW));
  assert.deepEqual([...new Set(ours.map((x) => x.id))].sort(), ['acrp-czarna-gora', 'acrp-goworow', 'acrp-goworow-gravel', 'acrp-goworow-snow', 'acrp-jaszkowa', 'acrp-spalona', 'acrp-spalona-1983', 'balti-fafe', 'balti-ouninpohja', 'contour-el-habal', 'contour-free-draw-hairpin',
    'contour-kuri-bush', 'contour-panuco', 'danielgonzalez-focus-wrc06', 'janvi-demo', 'jjsimlab-evo8',
    'lari-laukaa', 'neyte-bernieulles-rollez', 'neyte-camiers-longvilliers', 'neyte-frencq-widehem', 'neyte-rallye-du-touquet', 'pf-fafe', 'seby31-crequy', 'vbrdjgreg-giraglia', 'x7r1-puma-rally1-nocam']);
  for (const it of ours) {
    assert.equal(it.photo, it.id.replace(/-nocam$/, ''));               // (X7R1's Puma: its picture has its plain name)
    assert.equal(it.image, RAW + META[it.photo].file);
    // (the Focus: the real car, a free photo from Commons, its author named on the card)
    if (/^CC BY/.test(META[it.photo].licence)) assert.ok(it.description.includes(META[it.photo].author) && it.description.includes(META[it.photo].licence), it.id);
    else assert.match(META[it.photo].title, /in-game screenshot|the stage file's own picture/);
  }
});
