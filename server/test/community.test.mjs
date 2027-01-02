// Community content (src/community.js): the catalog the app's COMMUNITY page lists, its stages known as the game's,
// and a week's time trial fixed ahead on one (src/timetrial.js setTtSlot).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { catalog, countriesOf, COMMUNITY, COMMUNITY_STAGE_IDS, itemOfStage, STAGE_EXPORTER, itemOfCar } from '../src/community.js';
import { COMMUNITY_EVENT_GROUPS } from '../src/leagues.js';
import { localized } from '../src/i18n.js';
import { menuName } from '../src/stages.js';
import { pickWeek, setTtSlot, ttPicks } from '../src/timetrial.js';
import { CARS } from '../src/cars.js';
import { fakeD1 } from './faked1.mjs';

const hash = (s) => [...s].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7);

test('the catalog: tracks and cars; ACR DAILY London among the tracks, with its release', () => {
  const c = catalog('https://acrdaily.com');
  assert.deepEqual(c.categories.map((x) => x.id), ['tracks', 'cars']);
  const london = c.categories[0].items.find((it) => it.id === 'acrdaily-london');
  assert.ok(london);
  assert.match(london.manifest, /^https:\/\/github\.com\/khanhonthetrack\/acr-daily\/releases\/download\/acrdaily-london\/manifest\.json$/);
  assert.match(london.image, /^https:\/\//);
  assert.deepEqual(c.categories[1].items, []);                       // (an app of unknown version: no car)
  const cars = (app) => catalog('https://acrdaily.com', { app }).categories[1].items.map((it) => it.id);
  assert.deepEqual(cars('0.2.11'), []);                              // (before 0.2.12: no car item known)
  assert.deepEqual(cars('0.2.12'), ['jjsimlab-evo8']);               // (public from 0.2.12)
  assert.deepEqual(cars('0.2.27'), ['jjsimlab-evo8']);               // (two cars need the app's one car list, 0.2.28)
  assert.deepEqual(cars('0.2.28'), ['jjsimlab-evo8', 'x7r1-puma-rally1-nocam', 'danielgonzalez-focus-wrc06']);
  // (the steady view: v1's with the moving helmet camera made a player motion sick, 25 Dec 2026)
  const puma = catalog('', { app: '0.2.28' }).categories[1].items[1];
  assert.equal(puma.name, 'Ford Puma Rally1 2024');
  assert.match(puma.description, /steady/);
});

test('the first car: JJ SimLab\'s Evo VIII, public from 0.2.12, from its own GitHub release, opened in its own installer', () => {
  const cars = catalog('https://acrdaily.com', { app: '0.3.3' }).categories.find((c) => c.id === 'cars').items;
  const evo = cars[0];
  assert.equal(evo.id, 'jjsimlab-evo8');
  assert.equal(evo.kind, 'car');
  assert.equal(evo.install, 'manager');                               // (its maker's installer: backs up saves first)
  assert.match(evo.download.url, /^https:\/\/github\.com\/JJSimLab\/Mitsubishi-Evo-VIII-ACR\/releases\/download\/v3\.1\.0\.4\//);
  assert.equal(evo.download.url.split('/').pop(), evo.download.name);
  assert.match(evo.download.sha256, /^[0-9a-f]{64}$/);
  assert.equal(evo.download.size, 465232993);
  assert.match(evo.download.manager, /^[^/]+\/[^/]+\.exe$/);              // (in one folder of the download)
  assert.equal(evo.download.acrBuild, '26756580');
  assert.ok(evo.carFiles.length && evo.carFiles.every((f) => /^zz_JJSEvo8/.test(f)));
  // (what the installer wrote: over 2.0 another package than in a clean game; 2.0's own is an older version)
  const sets = Object.fromEntries(evo.carSets.map((s) => [s.files[0], s.version]));
  assert.equal(sets['zz_JJSEvo8GroupN_3100_P.pak'], evo.download.version);
  assert.equal(sets['zz_JJSEvo8GroupN_3000_P.pak'], evo.download.version);
  assert.equal(sets['zz_JJSEvo8Standalone2_P.pak'], '2.0');
  assert.ok(evo.carSets.every((s) => s.files.length === 3));
  assert.ok(!evo.stages);                                            // (a car: never a stage, never in a pool)
  assert.match(evo.terms, /offline practice/);
  assert.match(evo.credits, /JJ SimLab/);
  assert.match(evo.credits, /youtube\.com\/@JJ\.SimLab/);
});

test('the Evo without its installer, from the app that puts its script and sounds in place (2 Jan 2027)', () => {
  const cars = (o) => catalog('https://acrdaily.com', o).categories[1].items.filter((x) => x.id === 'jjsimlab-evo8');
  assert.deepEqual(cars({ app: '0.3.3' }).map((x) => x.install), ['manager']);
  for (const o of [{ app: '0.3.4' }, { app: '0.3.3.4', test: true }]) {
    const [evo, other] = cars(o);
    assert.equal(other, undefined, 'one of the two');
    assert.ok(!evo.install && !('before' in evo));
    const p = evo.package;
    assert.ok(p.zip.url.includes(`/v${p.version}/`), 'a fixed version, never "latest": its script runs in the player\'s game');
    assert.equal(p.files.length, 36);
    assert.equal(new Set(p.files.map((f) => f.name.toLowerCase())).size, 36);
    assert.deepEqual(p.extras.map((f) => f.to).sort(), ['FMod/Desktop/JJSEvo8/JJSEvo8_GroupNAfterfire.bank', 'ue4ss/Mods/JJSDriverInput/Scripts/main.lua', 'ue4ss/Mods/JJSDriverInput/enabled.txt']);
    assert.ok([...p.files, ...p.extras].every((f) => /^[0-9a-f]{64}$/.test(f.sha256) && f.from.startsWith('acr/')));
    const mine = new Set(p.files.map((f) => f.name.toLowerCase()));
    assert.ok(p.replaces.files.length === 9 && !p.replaces.files.some((n) => mine.has(n.toLowerCase())));
  }
});

test('X7R1\'s Ford Puma Rally1: V3, from his own Patreon, in the place of v1\'s two', () => {
  const it = catalog('https://acrdaily.com', { app: '0.2.28' }).categories[1].items[1];
  assert.equal(it.kind, 'car');
  assert.ok(!it.install && !it.stages && !it.manifest);                // (the app installs it; never in a pool)
  assert.equal(it.package.version, '3');
  assert.match(it.package.zip.name, /-V3-/);
  assert.match(it.package.zip.url, /^https:\/\/www\.patreon\.com\/file\?h=179370235&m=\d+$/);
  assert.match(it.package.zip.page, /^https:\/\/www\.patreon\.com\/X7R1\/posts\/.*-179370235$/);
  assert.match(it.package.zip.sha256, /^[0-9a-f]{64}$/);
  assert.deepEqual(it.package.replaces, { items: ['x7r1-puma-rally1'], files: [] });    // (no `swap`: an update)
  assert.deepEqual(it.package.files.map((f) => f.name.split('.').pop()), ['pak', 'ucas', 'utoc']);
  assert.ok(it.package.files.every((f) => /^[0-9a-f]{64}$/.test(f.sha256) && f.size > 0));
  assert.match(it.credits, /X7R1/);
  assert.match(it.terms, /never hosted here/);
});

test('Daniel González\'s Ford Focus RS WRC 06: from his own Patreon in one click, never from here', () => {
  const it = catalog('https://acrdaily.com', { app: '0.2.28' }).categories[1].items[2], z = it.package.zip;
  assert.deepEqual([it.name, it.author, it.kind, it.install, it.stages, it.carIds], ['Ford Focus RS WRC 06', 'Daniel González', 'car', undefined, undefined, undefined]);
  assert.match(z.url, /^https:\/\/www\.patreon\.com\/file\?h=179378660&m=811340316$/);
  assert.match(z.page, /^https:\/\/www\.patreon\.com\/DanielGonzalezdesigner\/posts\/.*-179378660$/);
  assert.equal(it.support.url, z.page);
  assert.deepEqual(it.package.files.map((f) => f.from.split('/').pop() === f.name && /^[0-9a-f]{64}$/.test(f.sha256)), [true, true, true]);
  assert.match(it.terms, /never hosted here/);
  assert.equal(itemOfCar('fordfocuswrc06').id, it.id);                 // (events that have it from the pool: DRIVE installs this)
});

test('a community stage: its item (any case), its menu name', () => {
  assert.ok(COMMUNITY_STAGE_IDS.includes('AcrXsLn02r0FullForward'));
  assert.equal(itemOfStage('acrxsln02r0fullforward').id, 'acrdaily-london');
  assert.equal(itemOfStage('WelesS4HafrenSouthFullForward'), null);
  assert.equal(menuName('AcrXsLn02r0FullForward'), 'Westminster');
  assert.equal(menuName('WelesS4HafrenSouthFullForward'), 'Afon Bidno - Severn');
});

test('a week\'s time trial stage fixed ahead: kept when the week is picked, the other slot drawn as usual', async () => {
  const { env } = fakeD1({ TIME_TRIAL_FROM: '2026-11-09' });
  const now = Date.parse('2026-11-11T12:00:00Z');
  const bad = await setTtSlot(env, { week: '2026-11-17', slot: 1, track: 'London Westminster' }, hash, now);
  assert.match(bad.error, /Monday/);
  assert.match((await setTtSlot(env, { week: '2026-11-09', slot: 1, track: 'X' }, hash, now)).error, /started/);
  assert.match((await setTtSlot(env, { week: '2026-11-16', slot: 3, track: 'X' }, hash, now)).error, /slot/);
  const r = await setTtSlot(env, { week: '2026-11-16', slot: 1, track: 'London Westminster', car: '*', weather: 'Clear',
    time: 'midday' }, hash, now);
  assert.equal(r.ok, true);
  assert.ok(CARS.some((c) => c.name === r.car));                       // a car drawn for the week
  assert.equal(r.weather, 'Clear');
  assert.equal(r.time, 'midday');
  assert.equal(r.warning, 'no route for that track yet');
  // as the week starts: TT1 stays London, TT2 is picked from the pool (never the same stage)
  const pool = { byTrack: new Map([['Wales Afon Bidno', []], ['Alsace Obersteigen', []]]), tracks: ['Wales Afon Bidno', 'Alsace Obersteigen'] };
  const fixed = [{ slot: 1, track: 'London Westminster', car: r.car, weather: 'Clear', time: 'midday' }];
  const picks = pickWeek(pool, '2026-11-16', [], fixed, hash);
  assert.equal(picks[0].track, 'London Westminster');
  assert.notEqual(picks[1].track, 'London Westminster');
  const rows = await ttPicks(env, '2026-11-16', { pool: async () => pool, hash }, Date.parse('2026-11-16T00:05:00Z'));
  assert.equal(rows.length, 2);
  assert.equal(rows.find((x) => x.slot === 1).track, 'London Westminster');
  // taken off again
  const env2 = fakeD1({}).env;
  await setTtSlot(env2, { week: '2026-11-23', slot: 1, track: 'London Westminster' }, hash, now);
  assert.equal((await setTtSlot(env2, { week: '2026-11-23', slot: 1, remove: true }, hash, now)).removed, true);
});

test('a community stage is never drawn for the dailies (not everyone has it installed)', async () => {
  const { env, db } = fakeD1({});
  const { dailyPool } = await import('../src/index.js');
  for (const [track, id] of [['London Westminster', 'AcrXsLn02r0FullForward'], ['Wales Afon Bidno', 'WelesS4HafrenSouthFullForward']]) {
    db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, ?, ?, ?, ?)').run(track, '[]', 6000, 0, id);
    db.prepare("INSERT INTO pool (track, car, enabled) VALUES (?, '*', 1)").run(track);
  }
  assert.deepEqual((await dailyPool(env)).tracks, ['Wales Afon Bidno']);
});

test('GET /api/community: the catalog, no sign-in needed', async () => {
  const { default: worker } = await import('../src/index.js');
  const { env } = fakeD1({ SITE_URL: 'https://acrdaily.com' });
  const r = await worker.fetch(new Request('https://acrdaily.com/api/community'), env, { waitUntil() {} });
  assert.equal(r.status, 200);
  const j = await r.json();
  assert.deepEqual(j.categories.map((c) => c.id), ['tracks', 'cars']);
  assert.equal(j.categories[0].items[0].photo, 'london');           // (the app's own copy of its picture)
});

test('a time trial car drawn ("*") is never the car a daily of that week has on the same stage', async () => {
  const { env, db } = fakeD1({ TIME_TRIAL_FROM: '2026-11-09' });
  const now = Date.parse('2026-11-11T12:00:00Z');
  const track = 'Wales Afon Bidno';
  // whatever the draw would give: a daily of the week on that stage with that car
  const first = await setTtSlot(env, { week: '2026-11-16', slot: 1, track, car: '*' }, hash, now);
  db.prepare("INSERT INTO schedule (date, slot, track, car, weather, time) VALUES ('2026-11-18', 1, ?, ?, 'Clear', 'morning')").run(track, first.car);
  const again = await setTtSlot(env, { week: '2026-11-16', slot: 1, track, car: '*' }, hash, now);
  assert.equal(again.ok, true);
  assert.notEqual(again.car, first.car);
  assert.ok(CARS.some((c) => c.name === again.car));
});

test('other tools\' stages: Lousã to an app that installs it (0.1.6 on), WRC Generations\' to no app', async (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: Date.UTC(2026, 11, 25, 4) });       // (from TOUQUET_FROM on: Neyte's pack of five)
  const ids = (c) => c.categories[0].items.map((it) => it.id);
  assert.deepEqual(ids(catalog('')), ['acrdaily-london']);                      // (an app that doesn't say its version)
  assert.deepEqual(ids(catalog('', { app: '0.1.5' })), ['acrdaily-london']);
  const testIds = ids(catalog('', { test: true }));
  assert.deepEqual(testIds, ['acrdaily-london', 'hattori-lousa', 'oxmod-thierache-s1', 'oxmod-chemin-erables',
    'palahi-semetin', 'neyte-rallye-du-touquet', 'seby31-crequy', 'janvi-demo', 'balti-fafe', 'balti-ouninpohja', 'lari-laukaa',
    'acrp-goworow', 'acrp-spalona', 'acrp-spalona-1983', 'acrp-goworow-gravel', 'acrp-goworow-snow', 'acrp-jaszkowa', 'acrp-czarna-gora', 'sknn-rp24-szuter',
    'contour-el-habal', 'contour-panuco', 'contour-free-draw-hairpin', 'pf-fafe', 'vbrdjgreg-giraglia', 'dej-dobka-partecznik']);
  assert.equal(testIds.length, 25);
  for (const app of ['0.1.6', '0.1.7', '0.2.0']) {
    assert.deepEqual(ids(catalog('', { app })), ['acrdaily-london', 'hattori-lousa']);
  }
  // Oxmod's (25 Nov 2026): from the app that takes a zip from its author's link and packs his stage list under its own name
  assert.deepEqual(ids(catalog('', { app: '0.2.2' })), ['acrdaily-london', 'hattori-lousa', 'oxmod-thierache-s1', 'oxmod-chemin-erables']);
  const ox = catalog('', { app: '0.2.2' }).categories[0].items.find((it) => it.id === 'oxmod-chemin-erables');
  assert.ok(ox.package.zip.url.startsWith('https://www.patreon.com/file?'));
  assert.ok(!ox.package.files.some((f) => /coureurs|terre/.test(f.name)), 'not the packs that change the game for every stage');
  assert.ok(ox.credits.includes('Oxmod') && ox.support.url === 'https://www.patreon.com/cw/oxmod');
  assert.equal(Object.keys(ox.package.registry.variants).length, 3);
  assert.equal(catalog('').categories[0].items[0].name, 'London');              // (the user, 19 Nov 2026)
  assert.equal(catalog('').tools, undefined);                                   // (the stage maker: with its stages only)
  assert.equal(catalog('', { app: '0.1.6' }).tools, undefined);
  assert.ok(!(catalog('', { test: true }).tools || {})[STAGE_EXPORTER.id], 'nor its maker');
  assert.ok(!catalog('', { app: '0.1.6' }).categories[0].items.some((it) => 'minApp' in it));
  assert.ok(!catalog('', { test: true }).categories[0].items.some((it) => 'eventsApp' in it || 'minApp' in it), 'the server\'s own');
  const { default: worker } = await import('../src/index.js');
  const { env } = fakeD1({ SITE_URL: 'https://acrdaily.com' });
  const ask = async (ua) => (await (await worker.fetch(new Request('https://acrdaily.com/api/community',
    { headers: { 'User-Agent': ua } }), env, { waitUntil() {} })).json());
  assert.deepEqual(ids(await ask('ACR-Daily/0.1.5 public')), ['acrdaily-london']);
  assert.deepEqual(ids(await ask('ACR-Daily/0.1.6 public')), ['acrdaily-london', 'hattori-lousa']);
  assert.deepEqual(ids(await ask('ACR-Daily/0.1.5.12 public')), testIds);
});

test("Albert Palahí's Semetín (24 Dec 2026): from his public Patreon post, one stage container (his Tossa is ACR Launcher's: tossalauncher.test.mjs)", (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: Date.UTC(2026, 11, 25, 4) });
  const items = (app) => catalog('', { app }).categories[0].items.filter((x) => x.author === 'Albert Palahí');
  assert.deepEqual(items('0.2.28').map((x) => x.id), []);
  const [sem, ...more] = items('0.2.29');
  assert.deepEqual([sem.id, more.length], ['palahi-semetin', 0]);
  for (const [it, stem, n] of [[sem, 'semetin_30_P', 2]]) {
    const p = it.package;
    assert.match(p.zip.url, /^https:\/\/www\.patreon\.com\/file\?h=179189650&m=\d+$/);
    assert.match(p.version, /^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$/, 'a version the app takes');
    assert.deepEqual(p.files.map((f) => f.name), ['pak', 'ucas', 'utoc'].map((x) => `${stem}.${x}`));
    assert.ok(p.files.every((f) => f.sha256.length === 64 && f.from === `${p.zip.name.slice(0, -4)}/paks/${f.name}`));
    assert.equal(it.stages.length, n);
    assert.ok(COMMUNITY_EVENT_GROUPS.includes(it.group) && !('off' in it) && !('changes' in it));
  }
  assert.match(sem.credits, /ČÚZK.*OpenStreetMap/s);
});

test('overtake.gg stages (13 Dec 2026): from their pages, credited, apps from 0.2.15, every file checked', (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: Date.UTC(2026, 11, 25, 4) });       // (from TOUQUET_FROM on: Neyte's pack of five)
  const ids = (c) => c.categories[0].items.map((it) => it.id);
  const ours = ['neyte-rallye-du-touquet', 'seby31-crequy'];
  assert.ok(!ids(catalog('', { app: '0.2.14' })).some((x) => ours.includes(x)), 'an app that would take their lists for Sando\'s');
  assert.deepEqual(ids(catalog('', { app: '0.2.15' })).filter((x) => ours.includes(x)), ['seby31-crequy']);
  const items = catalog('', { app: '0.2.27' }).categories[0].items.filter((x) => ours.includes(x.id));
  assert.deepEqual(items.map((x) => x.id), ours);
  for (const it of items) {
    const z = it.package.zip;
    assert.ok(z.page.startsWith('https://www.overtake.gg/downloads/') && !z.url, `${it.id}: downloaded on its page only`);
    assert.equal(z.sha256.length, 64);
    assert.ok(z.size > 1e8);
    assert.ok(it.package.files.length >= 9 && it.package.files.every((f) => f.sha256.length === 64 && f.size > 0 && f.from));
    assert.equal(new Set(it.package.files.map((f) => f.name)).size, it.package.files.length);
    assert.ok(it.author && it.credits.includes(it.author.split(' ')[0]) && it.support.url.startsWith('https://'), it.id);
    assert.ok(it.stages.length >= 1 && it.stages.every((s) => itemOfStage(s.stageId).id === it.id));
  }
  const all = items.flatMap((it) => it.package.files.map((f) => f.name));
  assert.equal(new Set(all).size, all.length, 'no two items put a file of one name in ~mods');
  // (JAnVi's demo: its packages versioned, which the first ACR Remixer builds stopped on: from the first app with a newer
  // one, 0.2.15)
  const has = (o) => catalog('', o).categories[0].items.some((x) => x.id === 'janvi-demo');
  assert.ok(has({ test: true }));
  assert.ok(has({ app: '0.2.15' }));
  assert.ok(!has({ app: '0.2.14' }));
  assert.equal(itemOfStage('OuninpohjaCut1').id, 'janvi-demo');
  assert.ok(items.find((x) => x.id === 'seby31-crequy').package.zip.name.endsWith('.7z'));
  assert.deepEqual(items.map((x) => x.group), ['neyte', 'crequy']);
});

test('Neyte\'s Rallye du Touquet pack (22 Dec 2026) takes the place of his three single stages, from the app that swaps them', (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: Date.UTC(2026, 11, 25, 4) });       // (from TOUQUET_FROM on: Neyte's pack of five)
  const old = ['neyte-frencq-widehem', 'neyte-camiers-longvilliers', 'neyte-bernieulles-rollez'];
  const ids = (o) => catalog('', o).categories[0].items.map((it) => it.id);
  assert.ok(!ids({ app: '0.2.26' }).includes('neyte-rallye-du-touquet'), 'an app that would leave the old ones in');
  for (const o of [{ app: '0.2.26' }, { app: '0.2.27' }, { test: true }]) assert.ok(!ids(o).some((x) => old.includes(x)));
  const it = catalog('', { app: '0.2.27' }).categories[0].items.find((x) => x.id === 'neyte-rallye-du-touquet');
  assert.deepEqual(it.stages.map((s) => s.name), ['Frencq - Widehem', 'Camiers - Longvilliers', 'Bernieulles - Rollez',
    'Verlincthun - Halinghen', 'Verchocq - Ergny', 'Lebiez - Créquy', 'Bimont - Embry', 'Aix-en-Issart - Sempy']);
  assert.equal(it.package.version, '0.8');
  assert.ok(it.package.zip.name.includes(`_v${it.package.version}_`));
  assert.equal(it.package.files.length, 45);
  assert.ok(it.package.files.every((f) => f.from === `Rallye-du-Touquet/~mods/Rallye-du-Touquet/${f.name}`));
  assert.deepEqual(it.package.replaces.items, old);
  // (the old files by the names we gave them and by their zips' own; none of the pack's)
  const gone = it.package.replaces.files, mine = new Set(it.package.files.map((f) => f.name.toLowerCase()));
  assert.equal(gone.length, 27);
  for (const n of ['CoteOpaleMenu_19_P.utoc', 'CoteOpaleMenu_20_P.utoc', 'CoteOpaleMenu_21_P.utoc', 'frencqwidehem_P.ucas']) assert.ok(gone.includes(n));
  assert.ok(!gone.some((n) => mine.has(n.toLowerCase())));
  // (past events on the old ones still say their names; no new event asks for them)
  assert.equal(itemOfStage('FrencqWidehemNord').id, 'neyte-frencq-widehem');
  // (v0.5's Lebiez - Créquy isn't Seby31's Créquy)
  assert.deepEqual([itemOfStage('LebiezCrequyNord').id, itemOfStage('CrequyFullForward').id], ['neyte-rallye-du-touquet', 'seby31-crequy']);
});

test('Chile BioBio: off the list for now (the game\'s 0.7 update), its stages still known', () => {
  for (const test of [false, true]) {
    const items = catalog('', { test }).categories[0].items;
    assert.ok(!items.some((x) => x.id === 'sando-chile-biobio'));
  }
  assert.equal(menuName('SandoChlBioRevFull'), 'Chile BioBio Reverse');           // (old results keep their names)
});

test('Lousã: Hattori Rally\'s kit, built on the player\'s PC, apps from 0.1.6, a stage list of its own', () => {
  const it = COMMUNITY[0].items.find((x) => x.id === 'hattori-lousa');
  assert.equal(it.off, undefined);                                        // (back for the game's 0.7)
  assert.equal(it.testOnly, undefined);
  assert.equal(it.minApp, '0.1.6');
  assert.equal(it.group, 'lousa');
  assert.equal(it.install, undefined);                                    // (the app's own install: a package with a kit)
  assert.match(it.manifest, /\/releases\/download\/hattori-lousa\/manifest\.json(\?v=[\w.]+)?$/);
  assert.equal(itemOfStage('acrxsptlousafullforward').id, 'hattori-lousa');
  assert.match(it.credits, /^By Hattori Rally \(on Patreon: patreon\.com\/FilipeFerreira\), downloaded from his Patreon\. Built with ACR Extra Stages and acr-rewind \(cherrymcgerry\)/);
  assert.match(it.credits, /Direção-Geral do Território.*CC BY 4\.0.*rally-maps\.com.*the game's own/);
  // (his post with the installer, v0.3: the zip comes from there, the manifest's zip page)
  assert.deepEqual(it.support, { name: 'Patreon', url: 'https://www.patreon.com/FilipeFerreira/posts/lousa-v0-3-176730019' });
});

test('every stage credits who made it and what it was made with, on its card', () => {
  const items = catalog('', { test: true }).categories[0].items;
  for (const it of items) {
    assert.ok(it.author, `${it.id}: its author`);
    assert.ok(it.credits && it.credits.length > 40, `${it.id}: its credits`);
    assert.doesNotMatch(JSON.stringify(it), /stagegen/i);                 // (the track's own tooling: never named)
  }
  const by = (id) => items.find((x) => x.id === id).credits;
  assert.match(by('acrdaily-london'), /ACR Extra Stages \(cherrymcgerry\)/);
  assert.match(COMMUNITY[0].items.find((x) => x.id === 'sando-chile-biobio').credits, /Diego Sandoval & Sando Rally.*Poly Haven/);
  assert.match(COMMUNITY[0].items.find((x) => x.id === 'wrcg-ke-ss1').credits, /WRC Generations by KT Racing.*Stage Exporter \(Albert Palahi\).*Diego Sandoval/);
});

test('WRC Generations\' stages: off every app\'s list, their names still known; made by Stage Exporter (pinned, checked file by file)', () => {
  const wrcg = COMMUNITY[0].items.filter((it) => it.group === 'wrcg');
  assert.ok(wrcg.every((it) => it.off));
  for (const o of [{}, { app: '0.2.32' }, { app: '9.9.9' }, { test: true }]) assert.doesNotMatch(JSON.stringify(catalog('', o)), /WRC Generations|"wrcg-/);
  // (every stage of 1.5's allowed_stages.json it can make: Belgium's, BE_YPRES, can't be)
  assert.equal(wrcg.length, 22);
  assert.ok(!wrcg.some((it) => it.slug.startsWith('be_')));
  const ex = STAGE_EXPORTER;
  assert.equal(ex.name, 'Stage Exporter');
  assert.match(ex.commit, /^[0-9a-f]{40}$/);
  // (1.6.x for the game's 0.7: its release's own zip, the only one with payload/bin, pinned by its digest too)
  assert.equal(ex.url, `https://github.com/Faviogames/Stage-Exporter/releases/download/v${ex.version}/Stage-Exporter-v${ex.version}-Instalar.zip`);
  assert.match(ex.zipSha256, /^[0-9a-f]{64}$/);
  assert.match(ex.payloadSha256, /^[0-9a-f]{64}$/);
  assert.equal(ex.base.version, '0.3.7');
  assert.match(ex.base.page, /^https:\/\/sandorally\.com\//);                    // (Sando's own word on it)
  // (without it on the PC: the Internet Archive's copy of his own file, the file as served (id_), pinned)
  assert.match(ex.base.download.url, /^https:\/\/web\.archive\.org\/web\/\d{14}id_\/https:\/\/sandorally\.com\/downloads\/Sando-Rally-Stage-Export-Tool-0\.3\.7\.zip$/);
  assert.match(ex.base.download.sha256, /^[0-9a-f]{64}$/);
  assert.equal(ex.base.download.size, 84427633);
  for (const it of wrcg) {
    assert.equal(it.install, 'export');
    assert.equal(it.exporter, ex.id);
    assert.match(it.slug, /^[a-z0-9_]+$/);
    assert.equal(it.id, `wrcg-${it.slug.replace(/_/g, '-')}`);
    assert.equal(it.stages.length, 1);
    assert.match(it.stages[0].stageId, /^Wrcg\w+Full$/);
    assert.equal(it.download, undefined);                                       // (nothing of it downloaded from here)
    assert.match(it.subtitle, /^WRC Generations · \w+ · (tarmac|gravel|snow)$/);
  }
  // (each with its country's photo, the app's own: 19 Nov 2026)
  assert.deepEqual([...new Set(wrcg.map((it) => it.photo))].sort(),
    ['corsica', 'germany', 'greece', 'italy', 'kenya', 'livigno', 'mexico', 'portugal', 'spain']);
  const ri = wrcg.find((it) => it.slug === 'es_ss1');
  assert.deepEqual([ri.name, ri.subtitle, ri.stages[0].stageId], ['Riudecanyes', 'WRC Generations · Spain · tarmac', 'WrcgEsSS1Full']);
  assert.equal(itemOfStage('wrcgsess3full').slug, 'se_ss3');
  assert.equal(menuName('WrcgEsSS1RFull'), 'Riudecanyes reverse');
});

test('Sando Rally\'s Chile BioBio: the official download, installed by its own manager; never in the dailies\' pool', async () => {
  const sando = COMMUNITY[0].items.find((it) => it.id === 'sando-chile-biobio');
  assert.equal(sando.install, 'manager');
  assert.match(sando.download.url, /^https:\/\/dl\.sandorally\.com\//);       // (only from sandorally.com: its terms)
  assert.match(sando.download.sha256, /^[0-9a-f]{64}$/);
  assert.ok(sando.download.url.includes(sando.download.sha256.slice(0, 12)));  // (its address names its checksum)
  assert.deepEqual(sando.stages.map((s) => s.stageId), ['SandoChlBioFull', 'SandoChlBioRevFull']);
  assert.equal(itemOfStage('sandochlbiofull').id, 'sando-chile-biobio');
  assert.equal(menuName('SandoChlBioRevFull'), 'Chile BioBio Reverse');
  const { env, db } = fakeD1({});
  const { dailyPool } = await import('../src/index.js');
  for (const [track, id] of [['Chile BioBio', 'SandoChlBioFull'], ['Spain Riudecanyes', 'WrcgEsSS1Full'],
    ['Wales Afon Bidno', 'WelesS4HafrenSouthFullForward']]) {
    db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, ?, ?, ?, ?)').run(track, '[]', 6000, 0, id);
    db.prepare("INSERT INTO pool (track, car, enabled) VALUES (?, '*', 1)").run(track);
  }
  assert.deepEqual((await dailyPool(env)).tracks, ['Wales Afon Bidno']);
});

test('Marcin Steblej\'s stages (22 Dec 2026): .tcacr files from their MEGA, made on the PC, credited, in events', () => {
  const of = (app) => catalog('', { app }).categories[0].items.filter((it) => it.group === 'tcacr'), ours = of('0.2.27');
  assert.deepEqual(ours.map((it) => it.name), ['Goworów', 'Spalona', 'Spalona 1983', 'Goworów Gravel', 'Goworów Snow', 'Jaszkowa Reverse', 'Czarna Góra']);
  // (Goworów Gravel's download is the .tcacr itself, which 0.2.26 can't put in; it doesn't know Goworów Snow's name;
  // Jaszkowa Reverse, a .rar as the first three: from 0.2.26, its name in the game's menu the file's own until the app after 0.2.28)
  assert.deepEqual(of('0.2.26').map((it) => it.name), ['Goworów', 'Spalona', 'Spalona 1983', 'Jaszkowa Reverse', 'Czarna Góra']);
  assert.ok(!catalog('', { app: '0.2.25' }).categories[0].items.some((it) => it.group === 'tcacr'), 'an app that can\'t build them');
  for (const it of ours) {
    const p = it.package;
    assert.match(p.tcacr, /^AcrXs[A-Z][a-z]\d\dx[0-9a-f]{8}$/);
    assert.equal(it.stages[0].stageId, `${p.tcacr}FullForward`);
    assert.match(p.zip.sha256, /^[0-9a-f]{64}$/);
    assert.ok(p.zip.size > 7e8 && /^https:\/\/mega\.nz\/file\/\w+#[\w-]{43}$/.test(p.zip.page) && !p.zip.url);
    assert.match(it.credits, /Marcin Steblej/);
    assert.ok(COMMUNITY_EVENT_GROUPS.includes(it.group));
  }
});

test("SKNN's Olecko (version 5, 26 Dec 2026): a zip on Google Drive, found in the downloads; from the app that knows its files", () => {
  const find = (app) => catalog('', { app }).categories[0].items.find((it) => it.id === 'sknn-rp24-szuter');
  assert.equal(find('0.2.32'), undefined, 'an app that takes its files for Sando\'s');
  const it = find('0.2.33');
  assert.ok(it);
  assert.deepEqual([it.name, it.author, it.surface, it.group, it.stages[0].stageId], ['Rally Poland 24: Olecko', 'SKNN', 'Gravel', 'sknn', 'AcrXsOL01FullForward']);
  const p = it.package;
  assert.equal(p.version, '5', 'the version before is offered the UPDATE');
  assert.equal(p.roadSince, '5', 'the one before hasn\'t this stage: DRIVE asks for the update first');
  assert.equal(p.replaces.files.length, 12);
  assert.ok(p.replaces.files.includes('zz_acrxs_s_acrxslb00_rp24v17_P.ucas') && !p.replaces.items.length, 'older ones put in by hand');
  assert.deepEqual([it.page, it.support.url], [p.zip.page, p.zip.page], 'one page everywhere');
  assert.ok(p.zip.page.startsWith('https://drive.google.com/file/d/') && !p.zip.url, 'opened in the browser: Drive asks first');
  assert.match(p.zip.sha256, /^[0-9a-f]{64}$/);
  assert.equal(p.files.length, 9);
  for (const f of p.files) {
    assert.match(f.name, /^RallyPoland_Olecko(_Menu|_Pilot)?_P\.(pak|ucas|utoc)$/);
    assert.match(f.sha256, /^[0-9a-f]{64}$/);
    assert.ok(f.size > 0);
  }
  assert.match(it.credits, /SKNN/);
  // (in events from the app whose one stage list opens it to the Rally Weekend, stagelist.OPEN: the same 0.2.33)
  const own = COMMUNITY[0].items.find((x) => x.id === 'sknn-rp24-szuter');     // (the server's own: eventsApp isn't sent)
  assert.equal(own.eventsApp, '0.2.33');
  assert.ok(COMMUNITY_EVENT_GROUPS.includes('sknn'));
  assert.doesNotMatch(it.description, /Free Practice/);
});

test("generaljudas' Contour stages: Switchback School R3 and two R2 downloads, every file checked", () => {
  const items = (app) => catalog('', { app }).categories[0].items.filter((x) => x.group === 'contour');
  assert.deepEqual(items('0.2.30'), [], 'an app that takes their lists for Sando\'s');
  const its = items('0.2.31');
  assert.deepEqual(its.map((x) => x.id), ['contour-el-habal', 'contour-panuco', 'contour-free-draw-hairpin']);
  for (const it of its) {
    const z = it.package.zip;
    const practice = it.id === 'contour-free-draw-hairpin';
    const tag = practice ? 'switchback-school-r3' : 'christmas-rally-r2';
    assert.equal(it.package.version, practice ? 'R3' : 'R2');
    assert.equal(z.url, 'https://github.com/generaljudas/contour-track-painter/releases/download/' + tag + '/' + z.name);
    if (practice) {
      assert.equal(z.name, 'Switchback-School-R3.zip');
      assert.equal(it.name, 'Switchback School');
      assert.equal(menuName(it.stages[0].stageId), it.name);
      assert.equal(it.package.files.length, 12);
      assert.ok(it.package.files.every((f) => f.from === 'Contour Switchback School/' + f.name));
    }
    assert.match(z.sha256, /^[0-9a-f]{64}$/);
    // (GitHub takes 2 GB a file: a bigger zip comes in parts that make it up)
    assert.equal(!!z.parts, z.size > 2 ** 31, it.id);
    if (z.parts) assert.equal(z.parts.reduce((a, p) => a + p.size, 0), z.size);
    assert.ok(it.package.files.length >= 9);
    for (const f of it.package.files) {
      assert.match(f.name, /^pakchunk99-Contour(LidarWorld|PaintLidar|MenuLidar|EventCard)[0-9a-f]+_\d+_P\.(pak|ucas|utoc)$/);
      assert.match(f.sha256, /^[0-9a-f]{64}$/);
      assert.ok(f.size > 0 && f.from.endsWith('/' + f.name));
    }
    assert.match(it.stages[0].stageId, /^ContourLidar[0-9a-f]{12}FullForward$/);
    assert.equal(itemOfStage(it.stages[0].stageId).id, it.id);
    assert.match(it.credits, /^By generaljudas/);
    assert.match(it.terms, /offline only/);                      // (what its maker asks)
    assert.ok(!('level' in it) && !('eventsApp' in it));
  }
  const all = its.flatMap((x) => x.package.files.map((f) => f.name));
  assert.equal(new Set(all).size, all.length, 'no two put a file of one name in ~mods');
  assert.ok(COMMUNITY_EVENT_GROUPS.includes('contour'));
});

test("PF track creator's Fafe (25 Dec 2026): a kit on MEGA, found in the downloads, built on the player's PC", () => {
  const find = (app) => catalog('', { app }).categories[0].items.find((x) => x.id === 'pf-fafe');
  assert.equal(find('0.2.30'), undefined, 'an app that takes its zz_acrxs_ files for London\'s and Lousã\'s calendars for its');
  const it = find('0.2.31'), p = it.package;
  assert.deepEqual([it.name, it.author, it.group, it.location], ['PEC de Fafe', 'PF track creator', 'pftrack', 'Portugal']);
  assert.ok(p.zip.page.startsWith('https://mega.nz/file/') && !p.zip.url, 'opened in the browser');
  assert.match(p.zip.sha256, /^[0-9a-f]{64}$/);
  assert.equal(p.kit.registry.name, 'zz_acrxs_fafe_registry_P');
  assert.deepEqual(p.files.map((f) => f.name), ['zz_acrxs_fafe_registry_P', 'zz_acrxs_s_acrxsptfafe_P']
    .flatMap((s) => ['pak', 'ucas', 'utoc'].map((x) => `${s}.${x}`)));
  assert.equal(itemOfStage('AcrXsPtFafeFullForward').id, 'pf-fafe');
  assert.equal(itemOfStage('AcrXsPtLousaFullForward').id, 'hattori-lousa');
  assert.match(it.credits, /PF track creator.*Direção-Geral do Território/s);
  assert.ok(COMMUNITY_EVENT_GROUPS.includes('pftrack'));
});

test('every track says its country, for the filter in DOWNLOADS (25 Dec 2026), named in the player\'s language', async () => {
  for (const it of COMMUNITY[0].items) {
    const cs = countriesOf(it);
    assert.ok(cs, `${it.id}: no country for '${it.location}' (src/community.js COUNTRY_AT / COUNTRY_OF)`);
    for (const c of cs) assert.ok(/^[a-z]{2}$/.test(c.code) && c.name, it.id);
  }
  const body = catalog('', { test: true });
  const of = (b, id) => b.categories[0].items.find((it) => it.id === id).countries;
  assert.deepEqual(of(body, 'sknn-rp24-szuter'), [{ code: 'pl', name: 'Poland' }]);
  assert.deepEqual(of(body, 'contour-free-draw-hairpin'), [], 'drawn by hand: nowhere');
  assert.ok(body.categories[1].items.every((it) => !('countries' in it)), 'cars have none');
  const res = new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } });
  const pl = await (await localized(res, 'pl', new Request('https://acrdaily.com/api/community'))).json();
  assert.deepEqual(of(pl, 'sknn-rp24-szuter'), [{ code: 'pl', name: 'Polska' }]);
});

test("Krzysztof Dej's Dobka - Partecznik (29 Dec 2026): from their own link, its stage list never over London's", () => {
  const find = (app) => catalog('', { app }).categories[0].items.find((x) => x.id === 'dej-dobka-partecznik');
  assert.equal(find('0.2.36'), undefined, 'an app that takes its files for ACR DAILY London');
  const it = find('0.2.37');
  assert.deepEqual([it.name, it.author, it.group, it.location, it.surface], ['Dobka - Partecznik', 'Krzysztof Dej', 'dobka', 'Polska', 'Tarmac']);
  assert.ok(it.package.zip.url.startsWith('https://drive.usercontent.google.com/download?id='));
  assert.deepEqual(it.countries, [{ code: 'pl', name: 'Poland' }]);
  assert.equal(it.package.files.length, 9);
  for (const f of it.package.files) {
    assert.match(f.name, /^zz_acrxs_(dobka_registry|rosliny_10|s_acrxspldobkatest)_P\.(pak|ucas|utoc)$/);
    assert.match(f.sha256, /^[0-9a-f]{64}$/);
  }
  assert.deepEqual(it.package.files.filter((f) => f.renamed).map((f) => f.name), ['zz_acrxs_dobka_registry_P.utoc']);
  assert.equal(itemOfStage('AcrXsPlDobkaTestFullForward').id, it.id);
  assert.ok(COMMUNITY_EVENT_GROUPS.includes('dobka'));
});

test("vbrdjgreg's Macinaggio - Centuri (25 Dec 2026): from their own link, their overtake.gg page behind it, everyone credited", () => {
  const find = (app) => catalog('', { app }).categories[0].items.find((x) => x.id === 'vbrdjgreg-giraglia');
  assert.equal(find('0.2.30'), undefined, "an app that takes its stage list for Sando's");
  const it = find('0.2.31'), z = it.package.zip, page = 'https://www.overtake.gg/threads/giraglia-2006-macinaggio-centuri-corsica.303728/';
  assert.deepEqual([it.name, it.author, it.group, it.location, it.surface], ['Macinaggio - Centuri', 'vbrdjgreg', 'acrmg', 'Giraglia 2006', 'Tarmac']);
  assert.ok(z.url.startsWith('https://drive.usercontent.google.com/download?id='));
  assert.deepEqual([z.page, it.page, it.support.url], [page, page, page]);
  assert.deepEqual(it.countries, [{ code: 'fr', name: 'France' }]);
  assert.equal(it.package.files.length, 12);
  assert.equal(it.package.files.reduce((a, f) => a + f.size, 0), 958814940);
  for (const f of it.package.files) {
    assert.match(f.name, /^(zz_acrmg_|pakchunk99-(GiragliaMenu|PublicCorse)_)[a-z0-9_]*P\.(pak|ucas|utoc)$/);
    assert.match(f.sha256, /^[0-9a-f]{64}$/);
    assert.ok(f.from.endsWith('/COPY INTO ~mods/' + f.name));
  }
  // (its maker's name, the tool as its terms ask, and the open data's)
  assert.match(it.credits, /^By vbrdjgreg.*Made with ACR Map Generator \(github\.com\/icq4ever\/ACRMapGenerator\).*© IGN.*© OpenStreetMap/);
  assert.equal(itemOfStage('AcrMgGiragliaSS1FullForward').id, it.id);
  assert.ok(COMMUNITY_EVENT_GROUPS.includes('acrmg'));
});
