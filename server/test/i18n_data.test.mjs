import { test } from 'node:test';
import assert from 'node:assert/strict';
import { localized } from '../src/i18n.js';
import { licenceWords, LICENCES } from '../src/licences.js';
import { catalog } from '../src/community.js';

const res = (body) => new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } });
const req = (path, lang) => new Request('https://acrdaily.com' + path, { headers: { 'Accept-Language': lang } });

// (13 Dec 2026: the licences' words went out in English whatever the app's language; the rally, the stage's name, the
// track, menuName, the stage id and the car must stay as they are: the app matches the game's telemetry and menu with
// them, picks the rally's photo by it, and the website its picture)
test("the licences' words in the app's language, the names the app matches by as they are", async () => {
  const lic = LICENCES[0], t0 = lic.tests[0];
  const test0 = { id: 'lc:rookie-01', title: t0.title, focus: t0.focus, objective: t0.objective, learn: t0.learn,
    name: t0.title, track: 'Wales Hafren South · from paceno', trackPrefix: 'Wales Hafren South · from paceno', rally: 'Wales',
    stageName: 'Hafren South', menuName: `R1 · ${t0.title}`, stageId: 'SGN1HafrenSouthFullForward', car: 'Peugeot 208 Rally4',
    weatherLabel: 'Light clouds', timeLabel: 'Morning (08:00)', weatherGame: 'WT_LIGHT_CLOUDS', notes: '200 R3 80',
    remix: { level: 'WalesS4HafrenSouth', name: 'SGN1HafrenSouth' } };
  const body = { licences: [{ id: 'rookie', name: lic.name, about: lic.about, tests: [test0] }], remixer: '0.4.5-acrd.12' };
  const out = await (await localized(res(body), 'pl', req('/api/licences', 'pl'))).json();
  const l = out.licences[0], x = l.tests[0];
  assert.notEqual(l.about, lic.about);
  assert.notEqual(x.title, t0.title);
  assert.notEqual(x.objective, t0.objective);
  assert.notEqual(x.learn, t0.learn);
  assert.notEqual(x.focus, t0.focus);
  assert.equal(x.timeLabel, 'Rano (08:00)');
  assert.equal(x.weatherLabel, 'Lekkie zachmurzenie');
  for (const k of ['name', 'track', 'trackPrefix', 'rally', 'stageName', 'menuName', 'stageId', 'car', 'weatherGame', 'notes']) {
    assert.equal(x[k], test0[k], k);
  }
  assert.deepEqual(x.remix, test0.remix);
  // English: as it was; a test's board: its title
  const en = await (await localized(res(body), 'en', req('/api/licences', 'en'))).json();
  assert.equal(en.licences[0].tests[0].title, t0.title);
  const board = await (await localized(res({ test: 'rookie-01', title: t0.title, entries: [] }), 'de', req('/api/licences/board', 'de'))).json();
  assert.notEqual(board.title, t0.title);
  assert.equal(licenceWords(null), null);
});

test("the COMMUNITY cards' subtitle and description in the app's language; names, stages and terms as they are", async () => {
  const body = catalog('', { test: true, remixers: ['0.4.5-acrd.12'] });
  const before = JSON.parse(JSON.stringify(body));
  const out = await (await localized(res(body), 'fr', req('/api/community', 'fr'))).json();
  const a = before.categories[0].items, b = out.categories[0].items;
  assert.equal(a.length, b.length);
  let changed = 0;
  for (let i = 0; i < a.length; i++) {
    for (const k of ['id', 'name', 'author', 'location', 'terms', 'credits', 'group', 'page']) assert.deepEqual(b[i][k], a[i][k], `${a[i].id} ${k}`);
    assert.deepEqual(b[i].stages, a[i].stages, a[i].id);
    assert.deepEqual(b[i].package, a[i].package, a[i].id);
    if (b[i].description !== a[i].description) changed++;
  }
  assert.equal(changed, a.filter((x) => x.description).length, 'every card with a description says it in French');
});
