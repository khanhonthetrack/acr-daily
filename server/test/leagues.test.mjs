// Leagues: invite codes, the event builder's checks (the game's Rally Weekend rules), event standings with the
// stewards' decisions, seasons and their championships, banners, the league's Discord posts.
// node --test test/*.test.mjs
import { GEO_FITS } from '../src/geofits.js';
import test from 'node:test';
import assert from 'node:assert/strict';
import { BANNER, catalog, checkBanner, checkDivisions, checkEvent, checkLeague, checkPenalty, checkSeason, DEFAULT_SEASON,
  describeSeason, eventClasses, eventStandings, groupStandings, LIMITS, newCode, normCode, seasonStandings, showCode,
  sniffImage, COMMUNITY_EVENTS_APP, COMMUNITY_EVENTS_NEWEST, communityAppFor, eventAppOf, eventItemOf, olderApp } from '../src/leagues.js';
import { CAREER_RULES } from '../src/careerdata.js';
import { itemOfStage } from '../src/community.js';
import { stageParts } from '../src/conditions.js';
import { duePosts, openMessage, resultsMessage } from '../src/leaguediscord.js';
import { CARS } from '../src/cars.js';
import { eventOut } from '../src/leaguesapi.js';
import { maskStage } from '../src/hidden.js';

const ROUTES = [
  { track: 'Wales Afon Bidno', stage_id: 'WelesS4HafrenSouthFullForward', length: 4793 },
  { track: 'Wales Severn', stage_id: 'WelesS4HafrenSouthFullReverse', length: 4800 },
  { track: 'Wales Cwmbiga', stage_id: 'WelesS3HafrenNorthFullForward', length: 11300 },
  { track: 'Greece Elatia', stage_id: 'GreeceS3ElatiaCut1Forward', length: 4900 },
  { track: 'Alsace Forêt', stage_id: null, length: 9000 },               // no game id: not offered
];
const CAT = catalog(ROUTES);
const NOW = Date.parse('2026-10-09T12:00:00Z');
const H = 3600000;

function ev(over = {}) {
  return { name: 'Round 1', rally: 'Wales', car: 'Hyundai i20 N Rally2', rules: { damageIntensity: 'severe' },
    stages: [{ track: 'Wales Afon Bidno', day: 1, weather: 'Clear', time: '08:00' },
      { track: 'Wales Cwmbiga', day: 1, service: true, weather: 'LightCloud', time: '11:30' },
      { track: 'Wales Severn', day: 2, weather: 'LightRain', time: '09:15' }],
    opens: NOW, closes: NOW + 72 * H, ...over };
}

test('invite codes: typed any way, no look-alike characters', () => {
  for (let i = 0; i < 50; i++) {
    const c = newCode();
    assert.match(c, /^[A-HJ-NP-Z2-9]{8}$/);
    assert.equal(normCode(showCode(c).toLowerCase() + ' '), c);
  }
  assert.equal(showCode('ABCDEFGH'), 'ABCD-EFGH');
  assert.equal(normCode('abcd-efgh'), 'ABCDEFGH');
  assert.equal(normCode('ABCD-EFG0'), null);           // 0 is not in codes
  assert.equal(normCode('ABC'), null);
});

test('the catalog: the stages with a game id, per location, and the classes', () => {
  const wales = CAT.rallies.find((r) => r.name === 'Wales');
  assert.deepEqual(wales.stages.map((s) => s.name), ['Afon Bidno - Severn', 'Cwmbiga - Afon Biga', 'Severn - Afon Bidno']);
  assert.equal(CAT.rallies.find((r) => r.name === 'Alsace').stages.length, 0);
  assert.ok(CAT.classes.some((k) => k.cls === 'Rally2/R5'));
  assert.ok(CAT.weathers.some((w) => w.id === 'Clear' && w.game === 'WT_CLEAR'));
});

test('dynamic weather: what a stage turns to, its seed the same for everyone, hidden with the weather', () => {
  const st = ev().stages.map((s, k) => (k === 1 ? { ...s, turnsTo: 'Storm' } : k === 2 ? { ...s, turnsTo: 'LightRain' } : s));
  const v = checkEvent(ev({ stages: st }), CAT, NOW).value;
  assert.equal(v.stages[0].turnsTo, undefined);
  assert.equal(v.stages[1].turnsTo, 'Storm');
  assert.equal(v.stages[2].turnsTo, undefined, 'turning into the weather it has: no change');
  assert.match(checkEvent(ev({ stages: st.map((s) => ({ ...s, turnsTo: 'Hail' })) }), CAT, NOW).error, /unknown weather to turn to/);
  const row = { id: 41, league_id: 'x', name: 'R', rally: 'Wales', car: 'Hyundai i20 N Rally2', rules: '{}', stages: JSON.stringify(v.stages),
    opens: NOW, closes: NOW + H };
  const o = eventOut(row, ROUTES, NOW);
  assert.deepEqual([o.stages[1].turnsTo, o.stages[1].turnsToGame], ['Storm', 'WT_STORM']);
  assert.ok(Number.isInteger(o.stages[1].weatherSeed) && o.stages[1].weatherSeed > 0);
  assert.equal(eventOut(row, ROUTES, NOW).stages[1].weatherSeed, o.stages[1].weatherSeed, 'the same every time');
  assert.notEqual(eventOut({ ...row, id: 42 }, ROUTES, NOW).stages[1].weatherSeed, o.stages[1].weatherSeed);
  assert.equal(o.stages[0].weatherSeed, undefined);
  const m = maskStage(o.stages[1], { weather: true });
  assert.deepEqual([m.turnsTo, m.turnsToGame, m.weatherSeed], [null, null, null]);
});

test('a league: a name, public unless said otherwise', () => {
  assert.deepEqual(checkLeague({ name: '  Friday   Night  ', about: 'x'.repeat(900) }).value,
    { name: 'Friday Night', about: 'x'.repeat(LIMITS.about), public: 1, hidden: 0 });
  assert.equal(checkLeague({ name: 'FN', public: false }).error, 'give the league a name (3 to 60 characters)');
  assert.equal(checkLeague({ name: 'Secret', public: false }).value.public, 0);
  assert.equal(checkLeague({ name: 'Club', about: ' Weekly rallies. \r\n\r\n\r\n\r\nAll  welcome!\u0007 ' }).value.about,
    'Weekly rallies.\n\nAll welcome!');
});

test('an event the game can run: days, service parks, times', () => {
  const v = checkEvent(ev(), CAT, NOW).value;
  assert.deepEqual(v.stages.map((s) => [s.day, s.service, s.time]), [[1, true, '08:00'], [1, true, '11:30'], [2, true, '09:15']]);
  assert.equal(v.car, 'Hyundai i20 N Rally2');
  assert.equal(v.car_class, null);
  assert.deepEqual(v.rules, { penalty: 'light', respawn: true, damage: true, damageIntensity: 'severe', wear: 'light', failures: 'off',
    hardcore: false, assists: 'any' });
  // Hardcore Mode locks what the game locks; driving aids off (the app checks them in the game, 0.1.5.52 on)
  const hc = checkEvent(ev({ rules: { hardcore: 1, damage: false, wear: 'off', penalty: 'light', respawn: false, assists: 'off' } }), CAT, NOW).value;
  assert.deepEqual(hc.rules, { penalty: 'realistic', respawn: false, damage: true, damageIntensity: 'realistic', wear: 'realistic',
    failures: 'realistic', hardcore: true, assists: 'off', startAssist: true });
  assert.equal(checkEvent(ev({ rules: { assists: 'maybe' } }), CAT, NOW).value.rules.assists, 'any');
  // cockpit-only camera rule: omitted when 'any'/invalid, kept when 'cockpit'
  assert.equal(checkEvent(ev({ rules: { camera: 'cockpit' } }), CAT, NOW).value.rules.camera, 'cockpit');
  assert.equal(checkEvent(ev({ rules: { camera: 'any' } }), CAT, NOW).value.rules.camera, undefined);
  assert.equal(checkEvent(ev({ rules: { camera: 'bumper' } }), CAT, NOW).value.rules.camera, undefined);
  // a day's first stage always has its service park; between stages only if asked
  const noSp = checkEvent(ev({ stages: ev().stages.map((s) => ({ ...s, service: false })) }), CAT, NOW).value;
  assert.deepEqual(noSp.stages.map((s) => s.service), [true, false, true]);
  // a class instead of a car
  assert.equal(checkEvent(ev({ car: null, carClass: 'Rally2/R5' }), CAT, NOW).value.car_class, 'Rally2/R5');
});

test('live splits: off unless the admins turn them on; on, the stage times are not hidden', () => {
  const off = checkEvent(ev(), CAT, NOW).value;
  assert.equal(off.rules.splits, undefined);
  assert.deepEqual(off.hide, { weather: true, times: true, stages: true });
  const on = checkEvent(ev({ rules: { splits: true }, hide: { weather: true, times: true, stages: false } }), CAT, NOW).value;
  assert.equal(on.rules.splits, true);
  assert.deepEqual(on.hide, { weather: true, times: false, stages: false });
  assert.equal(checkEvent(ev({ rules: { splits: 'yes please' } }), CAT, NOW).value.rules.splits, undefined);
  // the results up to each driver's own stage: the same, and never together with live splits
  const own = checkEvent(ev({ rules: { ownStages: true }, hide: { weather: true, times: true, stages: false } }), CAT, NOW).value;
  assert.deepEqual([own.rules.ownStages, own.hide.times, off.rules.ownStages], [true, false, undefined]);
  assert.equal(checkEvent(ev({ rules: { ownStages: true, splits: true } }), CAT, NOW).value.rules.ownStages, undefined);
  // each stage's live splits (the app's) in the standings, beside the game's
  const st = eventStandings({ stages: [{}, {}], opens: NOW - H, closes: NOW + H },
    [{ steam_id: 'a', name: 'A', status: 'running', done: 1, started: NOW - H }],
    [{ steam_id: 'a', stage_no: 0, time_ms: 100000, penalty_ms: 0, splits: '[40000]', live_splits: '[25000,50000,75000]' }], NOW);
  assert.deepEqual(st.rows[0].stages[0].liveSplits, [25000, 50000, 75000]);
  assert.deepEqual(st.rows[0].stages[0].splits, [40000]);
});

test('an event in several places: its stages from any location, its rally their names in order', () => {
  const st = ev().stages;
  const v = checkEvent(ev({ stages: [st[0], { ...st[1], track: 'Greece Elatia' }, st[2]] }), CAT, NOW).value;
  assert.equal(v.rally, 'Wales · Greece');
  assert.deepEqual(v.stages.map((s) => s.track), ['Wales Afon Bidno', 'Greece Elatia', 'Wales Severn']);
  assert.equal(checkEvent(ev(), CAT, NOW).value.rally, 'Wales');          // (one place: as before)
  // (the location the builder starts from is only that: an event all in Greece is Greece's)
  assert.equal(checkEvent(ev({ stages: [{ ...st[0], track: 'Greece Elatia' }] }), CAT, NOW).value.rally, 'Greece');
  // what the app and the pages get: each stage its own place and surface, the event's surface only when one
  const out = eventOut({ id: 1, league_id: 1, name: 'Tour', rally: v.rally, car: v.car, car_class: null, car_classes: null,
    rules: JSON.stringify(v.rules), stages: JSON.stringify(v.stages), opens: NOW, closes: NOW + H }, ROUTES, NOW);
  assert.deepEqual(out.stages.map((s) => [s.rally, s.surface]), [['Wales', 'Gravel'], ['Greece', 'Gravel'], ['Wales', 'Gravel']]);
  assert.equal(out.surface, 'Gravel');
  const snow = { ...out.stages[1], rally: 'Sweden', surface: 'Snow' };
  assert.equal(maskStage(snow, { stages: true }).rally, null);            // (hidden stages: which place each is in too)
});

test('an event the game could not run is refused', () => {
  const st = ev().stages;
  const bad = {
    'pick a location': { rally: 'Atlantis', stages: [{ ...st[0], track: 'Atlantis Deep' }] },
    'pick a car or a car class': { car: null },
    'unknown car class': { car: null, carClass: 'Group Z' },
    'add at least one stage': { stages: [] },
    'SS2: pick a stage of Wales': { stages: [st[0], { ...st[1], track: 'Wales Nowhere' }] },
    'the days come in order, from day 1': { stages: [st[0], { ...st[2], day: 3 }] },
    'SS2 starts after SS1 on the same day': { stages: [st[0], { ...st[1], time: '07:00' }] },
    'SS1: pick the weather': { stages: [{ ...st[0], weather: 'Sunny' }] },
    'SS1: the start time is HH:MM': { stages: [{ ...st[0], time: '25:00' }] },
    'the event closes after it opens': { closes: NOW - H },
    'the event must stay open for at least another hour': { opens: NOW - 10 * H, closes: NOW + H / 2 },
  };
  for (const [msg, over] of Object.entries(bad)) assert.equal(checkEvent(ev(over), CAT, NOW).error, msg, msg);
  const many = Array.from({ length: LIMITS.stages + 1 }, (_, k) => ({ ...st[0], day: 1, time: `${String(Math.floor(k / 2)).padStart(2, '0')}:${k % 2 ? 30 : 10}` }));
  assert.match(checkEvent(ev({ stages: many }), CAT, NOW).error, /at most/);
  const days = Array.from({ length: LIMITS.days + 1 }, (_, k) => ({ ...st[0], day: k + 1 }));
  assert.equal(checkEvent(ev({ stages: days }), CAT, NOW).error, `at most ${LIMITS.days} days`);
  assert.match(checkEvent(ev({ closes: NOW + 100 * 86400000 }), CAT, NOW).error, /at most \d+ days/);
});

const E = { stages: [{}, {}, {}], opens: NOW - 10 * H, closes: NOW + 10 * H };
const entry = (id, name, status, done, reason = null) => ({ steam_id: id, name, status, done, reason, car: 'Hyundai i20 N Rally2', country: 'pl' });
const time = (id, k, t, p = 0) => ({ steam_id: id, stage_no: k, time_ms: t, penalty_ms: p, splits: null });

test('event standings: finished by total, then running, then DNF; stage and overall positions', () => {
  const entries = [entry('a', 'Ann', 'finished', 3), entry('b', 'Ben', 'finished', 3), entry('c', 'Cy', 'running', 2),
    entry('d', 'Di', 'dnf', 1, 'retired'), entry('e', 'Ed', 'finished', 3)];
  const times = [time('a', 0, 100000), time('a', 1, 200000, 10000), time('a', 2, 150000),
    time('b', 0, 101000), time('b', 1, 205000), time('b', 2, 149000),
    time('c', 0, 99000), time('c', 1, 230000),
    time('d', 0, 120000),
    time('e', 0, 102000), time('e', 1, 205000), time('e', 2, 148000)];
  const { rows, stages } = eventStandings(E, entries, times, NOW);
  // Ben and Ed tie on 455 s: both P1, then Ann P3
  assert.deepEqual(rows.map((r) => [r.name, r.status, r.rank, r.totalMs]),
    [['Ben', 'finished', 1, 455000], ['Ed', 'finished', 1, 455000], ['Ann', 'finished', 3, 460000],
      ['Cy', 'running', undefined, 329000], ['Di', 'dnf', undefined, 120000]]);
  assert.equal(rows[2].gapMs, 5000);
  assert.equal(rows[2].penaltyMs, 10000);
  // SS1: Cy fastest; SS2: Ann's 200 + 10 s penalty = 210 s, behind Ben and Ed (205, a tie)
  assert.deepEqual(stages[0].map((s) => [s.steamId, s.pos]), [['c', 1], ['a', 2], ['b', 3], ['e', 4], ['d', 5]]);
  assert.deepEqual(stages[1].map((s) => [s.steamId, s.pos]), [['b', 1], ['e', 1], ['a', 3], ['c', 4]]);
  const ann = rows.find((r) => r.name === 'Ann');
  assert.deepEqual(ann.stages.map((s) => [s.pos, s.cumPos]), [[2, 2], [3, 3], [3, 3]]);
  assert.deepEqual(rows.find((r) => r.name === 'Cy').stages[2], null);
});

test('several classes: each driver picks a car of one; each class (and each division) has its own standings', () => {
  // made in the catalog's order, once each; one class alone is a class event; a match (1V1, cup) is never multi-class
  const v = checkEvent(ev({ car: null, carClasses: ['Rally4', 'Rally2/R5', 'Rally4'] }), CAT, NOW).value;
  assert.deepEqual([v.car, v.car_class, v.car_classes], [null, null, ['Rally2/R5', 'Rally4']]);
  assert.deepEqual(eventClasses({ car_classes: JSON.stringify(v.car_classes) }), ['Rally2/R5', 'Rally4']);
  assert.deepEqual(eventClasses({ car_class: 'Rally4' }), ['Rally4']);
  assert.deepEqual(eventClasses({ car: 'x' }), []);
  const one = checkEvent(ev({ car: null, carClasses: ['Rally4'] }), CAT, NOW).value;
  assert.deepEqual([one.car_class, one.car_classes], ['Rally4', null]);
  // every class at once (the cap is the number of classes the game has, src/cars.js)
  const all = CAT.classes.map((k) => k.cls);
  assert.equal(LIMITS.classes, new Set(CARS.map((c) => c.cls)).size);
  assert.deepEqual(checkEvent(ev({ car: null, carClasses: [...all].reverse() }), CAT, NOW).value.car_classes, all);
  assert.equal(checkEvent(ev({ car: null, carClasses: ['Rally4', 'Group Z'] }), CAT, NOW).error, 'unknown car class');
  assert.equal(checkEvent(ev({ car: null, carClasses: [] }), CAT, NOW).error, 'pick a car or a car class');
  // the standings: everyone, then within each class and division (positions, stage positions and gaps among them)
  const r4 = (id, name, status, done) => ({ ...entry(id, name, status, done), car: 'Peugeot 208 Rally4' });
  const entries = [{ ...entry('a', 'Ann', 'finished', 1), division: 'PRO' }, { ...r4('b', 'Ben', 'finished', 1), division: 'AM' },
    { ...entry('c', 'Cy', 'finished', 1), division: 'AM' }, r4('d', 'Di', 'finished', 1)];
  const times = [time('a', 0, 100000), time('b', 0, 120000), time('c', 0, 110000), time('d', 0, 125000)];
  const ev1 = { stages: [{}], opens: NOW - H, closes: NOW + H };
  assert.deepEqual(eventStandings(ev1, entries, times, NOW).rows.map((r) => [r.name, r.rank, r.cls, r.division]),
    [['Ann', 1, 'Rally2/R5', 'PRO'], ['Cy', 2, 'Rally2/R5', 'AM'], ['Ben', 3, 'Rally4', 'AM'], ['Di', 4, 'Rally4', null]]);
  const g = groupStandings(ev1, entries, times, NOW, [], ['Rally2/R5', 'Rally4'], ['PRO', 'AM']);
  assert.deepEqual(g.map((x) => [x.kind, x.name, x.rows.map((r) => [r.name, r.rank, r.gapMs, r.stages[0].pos])]), [
    ['class', 'Rally2/R5', [['Ann', 1, 0, 1], ['Cy', 2, 10000, 2]]],
    ['class', 'Rally4', [['Ben', 1, 0, 1], ['Di', 2, 5000, 2]]],
    ['division', 'PRO', [['Ann', 1, 0, 1]]],
    ['division', 'AM', [['Cy', 1, 0, 1], ['Ben', 2, 10000, 2]]]]);
  // one class (or a car): no class groups; no divisions: none of those
  assert.deepEqual(groupStandings(ev1, entries, times, NOW, [], ['Rally4'], []), []);
  // a season's championship within a class: its points by the class's positions
  const s = { points: { table: [10, 6], finisher: 1 }, power: [], drop: 0 };
  assert.deepEqual(seasonStandings(s, [{ id: 1, status: 'closed', rows: g[1].rows, stages: g[1].stages }]).map((p) => [p.name, p.points]),
    [['Ben', 10], ['Di', 6]]);
});

test('a league\'s divisions: typed with commas, short names, no two the same', () => {
  assert.deepEqual(checkDivisions(' PRO,  AM ,'), { value: ['PRO', 'AM'] });
  assert.deepEqual(checkDivisions(['Gold', 'Silver']), { value: ['Gold', 'Silver'] });
  assert.deepEqual(checkDivisions(''), { value: [] });
  assert.match(checkDivisions('PRO, pro').error, /same name/);
  assert.match(checkDivisions('x'.repeat(LIMITS.division + 1)).error, /characters/);
  assert.match(checkDivisions(Array.from({ length: LIMITS.divisions + 1 }, (_, i) => 'D' + i)).error, /at most/);
});

test('the retirement rule: a DNF stays classified, each stage missed at its slowest time + N minutes', () => {
  const entries = [entry('a', 'Ann', 'finished', 3), entry('b', 'Ben', 'finished', 3), entry('d', 'Di', 'dnf', 1, 'retired'),
    entry('f', 'Fe', 'dnf', 2, 'retired'), entry('g', 'Gil', 'dnf', 0, 'retired')];
  const times = [time('a', 0, 100000), time('a', 1, 200000), time('a', 2, 150000),
    time('b', 0, 101000), time('b', 1, 205000, 10000), time('b', 2, 149000),
    time('d', 0, 120000), time('f', 0, 90000), time('f', 1, 300000)];
  // off (rules.retire left out): out of the event, as before
  const off = eventStandings(E, entries, times, NOW).rows;
  assert.deepEqual(off.filter((r) => r.status === 'dnf').map((r) => [r.name, r.rank, !!r.classified]), [['Fe', undefined, false], ['Di', undefined, false], ['Gil', undefined, false]]);
  // 5 minutes: Fe (2 stages) before Di (1), both after the finishers. The slowest: SS1 Di's 120 s, SS2 Fe's 300 s,
  // SS3 Ann's 150 s
  const { rows } = eventStandings({ ...E, retireMs: 5 * 60000 }, entries, times, NOW);
  assert.deepEqual(rows.map((r) => [r.name, r.status, r.rank, r.totalMs, !!r.classified]),
    [['Ann', 'finished', 1, 450000, false], ['Ben', 'finished', 2, 465000, false],
      ['Fe', 'dnf', 3, 90000 + 300000 + 450000, true], ['Di', 'dnf', 4, 120000 + 600000 + 450000, true],
      ['Gil', 'dnf', 5, 420000 + 600000 + 450000, true]]);
  assert.deepEqual(rows[3].stages.map((s) => [s.totalMs, !!s.retired]), [[120000, false], [600000, true], [450000, true]]);
  assert.equal(rows[2].gapMs, 840000 - 450000);
  // a stage nobody has a time on yet: not classified (yet)
  const early = eventStandings({ ...E, retireMs: 60000 }, [entry('d', 'Di', 'dnf', 1, 'retired'), entry('a', 'Ann', 'running', 1)],
    [time('d', 0, 120000), time('a', 0, 100000)], NOW).rows;
  assert.deepEqual(early.map((r) => [r.name, r.rank, !!r.classified]), [['Ann', undefined, false], ['Di', undefined, false]]);
  // the season scores a classified retirement for its position
  const ch = seasonStandings(DEFAULT_SEASON, [{ id: 1, status: 'closed', rows, stages: [[], [], []] }]);
  assert.deepEqual(ch.map((p) => [p.name, p.points, p.finished]), [['Ann', 25, 1], ['Ben', 18, 1], ['Fe', 15, 0], ['Di', 12, 0], ['Gil', 10, 0]]);
  assert.equal(ch[2].cells[1].classified, true);
  // ... unless the season says a retirement scores nothing (#162): 0 points, still a DNF; its text says which
  const none = { ...DEFAULT_SEASON, points: { ...DEFAULT_SEASON.points, retired: false } };
  const ch0 = seasonStandings(none, [{ id: 1, status: 'closed', rows, stages: [[], [], []] }]);
  assert.deepEqual(ch0.map((p) => [p.name, p.points]), [['Ann', 25], ['Ben', 18], ['Di', 0], ['Fe', 0], ['Gil', 0]]);
  assert.equal(ch0.find((p) => p.name === 'Fe').cells[1].dnf, true);
  assert.match(describeSeason(none), /\. A DNF or DSQ scores nothing\.$/);
  assert.match(describeSeason(DEFAULT_SEASON), /retirement rule keeps it in the results: then it scores for its place\.$/);
  assert.equal(checkSeason({ name: 'Season 1', points: { table: '25, 18', retired: 'no' } }).value.points.retired, false);
  assert.equal(checkSeason({ name: 'Season 1', points: { table: '25, 18', retired: 'yes' } }).value.points.retired, true);
  // the event's rule: minutes in rules.retire, at most an hour; 0 or none = off
  assert.equal(checkEvent(ev({ rules: { retire: 5 } }), CAT, NOW).value.rules.retire, 5);
  assert.equal('retire' in checkEvent(ev({ rules: { retire: 0 } }), CAT, NOW).value.rules, false);
  assert.match(checkEvent(ev({ rules: { retire: 61 } }), CAT, NOW).error, /at most 60 minutes/);
  // back in after a retirement (rules.superrally: every organizer's event, Discord 23 Dec 2026)
  assert.equal(checkEvent(ev({ rules: { superrally: 10 } }), CAT, NOW).value.rules.superrally, 10);
  assert.equal('superrally' in checkEvent(ev({ rules: { superrally: 0 } }), CAT, NOW).value.rules, false);
  assert.match(checkEvent(ev({ rules: { superrally: 61 } }), CAT, NOW).error, /at most 60 minutes/);
  // ... and what a missed stage counts as (issue #233): the minutes alone unless the organizer says the slowest time and them
  const as = (r) => { const v = checkEvent(ev({ rules: r }), CAT, NOW).value.rules; return [v.superrally, v.superrallyAs]; };
  assert.deepEqual([as({ superrally: 5, superrallyAs: 'slowest' }), as({ superrally: 5, superrallyAs: 'minutes' }), as({ superrally: 5, superrallyAs: 'x' }), as({ superrallyAs: 'slowest' })],
    [[5, 'slowest'], [5, undefined], [5, undefined], [undefined, undefined]]);
});

test('still running when the event has closed: a DNF', () => {
  const late = eventStandings({ ...E, closes: NOW - 2 * H }, [entry('c', 'Cy', 'running', 2)], [time('c', 0, 1000), time('c', 1, 1000)], NOW);
  assert.deepEqual([late.rows[0].status, late.rows[0].reason], ['dnf', 'not finished in time']);
});

// the first bytes of each kind of picture, as files start (the rest: zeros)
const bytes = (...parts) => {
  const out = [];
  for (const p of parts) out.push(...(typeof p === 'string' ? [...p].map((c) => c.charCodeAt(0)) : p));
  return new Uint8Array([...out, ...new Array(64).fill(0)]);
};
const be32 = (n) => [n >>> 24, (n >>> 16) & 255, (n >>> 8) & 255, n & 255];
const png = (w, h) => bytes([0x89], 'PNG\r\n\x1a\n', [0, 0, 0, 13], 'IHDR', be32(w), be32(h));
const jpeg = (w, h) => bytes([0xff, 0xd8, 0xff, 0xe0, 0, 16], 'JFIF\0', new Array(9).fill(0),     // APP0, then a frame header
  [0xff, 0xc0, 0, 17, 8, h >> 8, h & 255, w >> 8, w & 255]);
const webp = (w, h) => bytes('RIFF', [0, 0, 0, 0], 'WEBPVP8X', [10, 0, 0, 0, 0, 0, 0, 0],
  [(w - 1) & 255, ((w - 1) >> 8) & 255, 0, (h - 1) & 255, ((h - 1) >> 8) & 255, 0]);

test('banners: a PNG, JPEG or WebP read from its bytes, nothing else', () => {
  assert.deepEqual(sniffImage(png(1200, 400)), { type: 'image/png', w: 1200, h: 400 });
  assert.deepEqual(sniffImage(jpeg(1200, 400)), { type: 'image/jpeg', w: 1200, h: 400 });
  assert.deepEqual(sniffImage(webp(1500, 500)), { type: 'image/webp', w: 1500, h: 500 });
  for (const other of [bytes('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'), bytes('GIF89a'),
    bytes('<html><body>'), bytes([0xff, 0xd8, 0xff, 0xda, 0, 4])]) assert.equal(sniffImage(other), null);
});

test('banners: wide, not too small, not too big', () => {
  assert.deepEqual(checkBanner(jpeg(1200, 400)).value, { type: 'image/jpeg', w: 1200, h: 400 });
  assert.equal(checkBanner(jpeg(800, 800)).status, 422);            // square
  assert.equal(checkBanner(png(300, 100)).status, 422);             // too small
  assert.equal(checkBanner(bytes('GIF89a')).status, 415);
  const big = new Uint8Array(BANNER.maxBytes + 1);
  big.set(jpeg(1200, 400));
  assert.equal(checkBanner(big).status, 413);
});

test('the position after each stage counts a missed stage at its price, as the result does', () => {
  const missed = (id, k, why) => ({ ...time(id, k, 0), penalty_ms: 0, retired: why });
  const entries = [entry('a', 'Ann', 'finished', 3), entry('b', 'Ben', 'finished', 3), entry('c', 'Cat', 'finished', 3)];
  // Cat, the fastest, out on SS2 and back in at SS3 (a superrally: 5 minutes for it)
  const times = [time('a', 0, 100000), time('a', 1, 200000), time('a', 2, 150000), time('b', 0, 101000), time('b', 1, 205000), time('b', 2, 151000),
    time('c', 0, 90000), missed('c', 1, 'superrally'), time('c', 2, 140000)];
  const after = (ev, t = times) => eventStandings(ev, entries, t, NOW).rows.map((r) => [r.name, r.rank, r.stages.map((s) => s.cumPos)]);
  assert.deepEqual(after({ ...E, superMs: 300000 }), [['Ann', 1, [2, 1, 1]], ['Ben', 2, [3, 2, 2]], ['Cat', 3, [1, null, 3]]]);
  // the slowest time on it + 5 minutes, by the organizer's choice (issue #233): 205 s (Ben's) + 300 s
  const slow = (t, at = NOW) => eventStandings({ ...E, superMs: 300000, superSlowest: true }, entries, t, at).rows.find((r) => r.name === 'Cat');
  assert.deepEqual([slow(times).stages[1].totalMs, slow(times).totalMs, slow(times).rank], [505000, 735000, 3]);
  // nobody's time on it yet: no price; nobody's when it is all over: the 5 minutes alone
  const nobody = times.filter((t) => t.stage_no !== 1 || t.retired);
  assert.equal(slow(nobody).stages[1].totalMs, null);
  assert.equal(slow(nobody, E.closes + 3600000).stages[1].totalMs, 300000);
  // CAREER and the World Rally Series keep their fixed time (the user, 30 Dec 2026: "for WRS it stays as fixed")
  assert.deepEqual([CAREER_RULES.superrally, CAREER_RULES.superrallyAs], [30, undefined]);
  // the retirement rule's price: the slowest on it + 5 minutes
  const kept = times.map((t) => (t.retired ? missed('c', 1, 'driven without ACR Daily') : t));
  assert.deepEqual(after({ ...E, retireMs: 300000 }, kept).find((r) => r[0] === 'Cat')[2], [1, null, 3]);
  // no price for it yet: no position after it, and nobody is behind a total that says too little
  assert.deepEqual(after(E, kept).map((r) => [r[0], r[2][2]]).sort(), [['Ann', 1], ['Ben', 2], ['Cat', null]]);
});

test('the stewards: a penalty on a stage moves its positions, one on the total moves the result, a DSQ takes none', () => {
  const entries = [entry('a', 'Ann', 'finished', 3), entry('b', 'Ben', 'finished', 3), { ...entry('e', 'Ed', 'finished', 3), dsq: 'wrong car' }];
  const times = [time('a', 0, 100000), time('a', 1, 200000), time('a', 2, 150000),
    time('b', 0, 101000), time('b', 1, 205000), time('b', 2, 149000),
    time('e', 0, 90000), time('e', 1, 190000), time('e', 2, 140000)];
  const pen = (id, stage, ms) => ({ steam_id: id, stage_no: stage, ms, reason: 'x' });
  // Ann +10 s on SS1 (a cut) and 2 s back on the total (a game glitch)
  const { rows, stages } = eventStandings(E, entries, times, NOW, [pen('a', 0, 10000), pen('a', null, -2000)]);
  assert.deepEqual(rows.map((r) => [r.name, r.status, r.rank, r.totalMs, r.stewardMs]),
    [['Ben', 'finished', 1, 455000, 0], ['Ann', 'finished', 2, 458000, 8000], ['Ed', 'dsq', undefined, 420000, 0]]);
  assert.equal(rows[2].reason, 'wrong car');
  assert.deepEqual(stages[0].map((s) => [s.steamId, s.pos, s.totalMs]), [['b', 1, 101000], ['a', 2, 110000]]);   // Ed: no place
  assert.deepEqual(rows[1].stages[0], { timeMs: 100000, penaltyMs: 0, stewardMs: 10000, totalMs: 110000, pos: 2, cumPos: 2, splits: null, cumGapMs: 9000 });
  assert.equal(rows[2].stages[0].pos, null);
});

test('a penalty: seconds either way, a stage or the total, always a reason', () => {
  assert.deepEqual(checkPenalty({ seconds: '10', stage: 2, reason: ' cut at the hairpin ' }, 3).value, { ms: 10000, stage: 1, reason: 'cut at the hairpin' });
  assert.deepEqual(checkPenalty({ seconds: -2.5, stage: '', reason: 'game glitch' }, 3).value, { ms: -2500, stage: null, reason: 'game glitch' });
  assert.match(checkPenalty({ seconds: 10, reason: '' }, 3).error, /reason/);
  assert.match(checkPenalty({ seconds: 0, reason: 'none' }, 3).error, /seconds/);
  assert.match(checkPenalty({ seconds: 4000, reason: 'long' }, 3).error, /hour/);
  assert.match(checkPenalty({ seconds: 5, stage: 4, reason: 'no SS4' }, 3).error, /stage/);
});

// an event's standings as seasonStandings() takes them: rows (status, rank) and its last stage's positions
const round = (id, finishers, others = [], power = finishers, status = 'closed') => ({
  id, status,
  rows: [...finishers.map(([sid, name], i) => ({ steamId: sid, name, status: 'finished', rank: i + 1 })),
    ...others.map(([sid, name, st]) => ({ steamId: sid, name, status: st }))],
  stages: [[], power.map(([sid, name], i) => ({ steamId: sid, name, pos: i + 1 }))],
});
const A = ['a', 'Ann'], B = ['b', 'Ben'], C = ['c', 'Cy'];

test('a season: points per event, a DNF or DSQ scores nothing, ties to wins', () => {
  const evs = [round(1, [A, B], [[...C, 'dnf']]), round(2, [B, A, C], [], [B, A, C]), round(3, [C, A], [], [C], 'upcoming')];
  const ch = seasonStandings(DEFAULT_SEASON, evs.map((e) => (e.id === 2 ? { ...e, rows: e.rows.map((r) => (r.steamId === 'c' ? { ...r, rank: 12 } : r)) } : e)));
  assert.deepEqual(ch.map((p) => [p.name, p.points, p.wins, p.rank]), [['Ann', 43, 1, 1], ['Ben', 43, 1, 1], ['Cy', 1, 0, 3]]);
  assert.deepEqual(ch[2].cells, { 1: { pos: null, pts: 0, dnf: true, dsq: false, running: false }, 2: { pos: 12, pts: 1, power: 0 } });
  assert.match(describeSeason(DEFAULT_SEASON), /^25-18-15-12-10-8-6-4-2-1 points for P1–P10, then 1 for every finisher/);
});

test('a season: the Power Stage bonus and the worst rounds dropped', () => {
  const s = { points: { table: [10, 6, 4], finisher: 0 }, power: [3, 2, 1], drop: 1 };
  // R1: Ann wins, Cy fastest on the last stage; R2: Ben wins, Ann DNF; R3: Ann wins, Ben P2 (Ben fastest at the end)
  const evs = [round(1, [A, B, C], [], [C, A, B]), round(2, [B, C], [[...A, 'dnf']]), round(3, [A, B], [], [B, A])];
  const ch = seasonStandings(s, evs);
  // Ann: 10+2, 0 (dropped), 10+2 = 24; Ben: 6+1 (dropped), 10+3, 6+3 = 22; Cy: 4+3, 6+2, missed R3 (dropped) = 15
  assert.deepEqual(ch.map((p) => [p.name, p.points]), [['Ann', 24], ['Ben', 22], ['Cy', 15]]);
  assert.deepEqual(ch[0].cells[2], { pos: null, pts: 0, dnf: true, dsq: false, running: false, dropped: true });
  assert.equal(ch[0].cells[1].power, 2);
  assert.equal(ch[1].cells[1].dropped, true);
  assert.equal(ch[2].cells[3].dropped, true);
  assert.equal(ch[2].cells[3].absent, true);
  // no more rounds run than dropped: nothing dropped (Ben's 7 now counts: he leads)
  assert.deepEqual(seasonStandings({ ...s, drop: 3 }, evs).map((p) => [p.name, p.points]), [['Ben', 29], ['Ann', 24], ['Cy', 15]]);
});

test('a season from its form', () => {
  assert.deepEqual(checkSeason({ name: ' 2026 Spring ', points: { table: '25, 18 15;12', finisher: '1' }, power: [5, 4, 3, 0, 0], drop: '1' }).value,
    { name: '2026 Spring', points: { table: [25, 18, 15, 12], finisher: 1, retired: false }, power: [5, 4, 3], drop: 1 });
  assert.match(checkSeason({ name: 'S1', points: { table: '25' } }).error, /name/);
  assert.match(checkSeason({ name: 'Season', points: { table: '' } }).error, /points/);
  assert.match(checkSeason({ name: 'Season', points: { table: '25, -1' } }).error, /points/);
  assert.match(checkSeason({ name: 'Season', points: { table: '25' }, drop: 11 }).error, /dropped/);
  assert.match(checkSeason({ name: 'Season', points: { table: '25' }, power: '1,2,3,4,5,6,7,8,9,10,11' }).error, /Power Stage/);
});

test('the league\'s Discord: one post at a time, nothing late or twice', () => {
  const ev = { opens: 10 * H, closes: 82 * H };            // open three days
  assert.deepEqual(duePosts(ev, 9 * H), { post: null, mark: [] });
  assert.deepEqual(duePosts(ev, 10 * H), { post: 'open', mark: ['open'] });
  assert.deepEqual(duePosts({ ...ev, posted_open: 1 }, 60 * H), { post: '24h', mark: ['24h'] });
  assert.deepEqual(duePosts({ ...ev, posted_open: 1, posted_24h: 1 }, 82 * H + 10 * 60000), { post: null, mark: [] });   // the grace
  assert.deepEqual(duePosts({ ...ev, posted_open: 1, posted_24h: 1 }, 83 * H), { post: 'results', mark: ['results', 'open', '24h'] });
  // opened with less than a day to go: one post, no reminder; a short event: no reminder at all
  assert.deepEqual(duePosts(ev, 70 * H), { post: 'open', mark: ['open', '24h'] });
  assert.deepEqual(duePosts({ opens: 0, closes: 20 * H, posted_open: 1 }, 1 * H), { post: null, mark: ['24h'] });
  const o = { id: 7, name: 'Round 2', rally: 'Wales', car: null, carClass: 'Rally2/R5', stages: [{}, {}], days: 1, lengthM: 9500,
    closes: Date.parse('2026-10-12T20:00:00Z'), season: { name: 'Spring' } };
  const msg = openMessage(o, { id: 'abcdefgh', name: '**Gravel** @everyone Club' }, 'https://acrdaily.com');
  assert.equal(msg.embeds[0].author.name, 'Gravel everyone Club');                   // no markdown, no mentions
  assert.equal(msg.embeds[0].url, 'https://acrdaily.com/e/7');
  assert.match(msg.embeds[0].description, /<t:1791835200:F>/);
  const rows = [{ steamId: 'a', name: 'Ann', country: 'pl', status: 'finished', rank: 1, totalMs: 455000, gapMs: 0 },
    { steamId: 'b', name: 'Ben', status: 'finished', rank: 2, totalMs: 460000, gapMs: 5000 }, { steamId: 'c', name: 'Cy', status: 'dsq' }];
  const res = resultsMessage(o, { id: 'abcdefgh', name: 'Club' }, '', rows, [[], [{ steamId: 'b', name: 'Ben', pos: 1 }]],
    { name: 'Spring', points: DEFAULT_SEASON.points, power: [5, 4, 3], drop: 0 }, [{ rank: 1, name: 'Ann', points: 25 }]);
  assert.match(res.embeds[0].description, /Ann\*\*  7:35\.000\n` 2` \*\*Ben\*\*  \+5\.000/);
  assert.deepEqual(res.embeds[0].fields.map((f) => f.name), ['Out', 'Power Stage', 'Spring after this round']);
  assert.equal(res.embeds[0].fields[1].value, '1. Ben (+5)');
});

test('Sweden (the game\'s 0.7) is a location events can be made in, with its stages', () => {
  const routes = [{ track: 'Sweden Vargåsvägen', stage_id: 'SwedenS1VargasenFullForward', length: 18651 },
    { track: 'Sweden Yxtjärnshöjden', stage_id: 'SwedenS3FredriksbergFullForward', length: 11968 }];
  const sw = catalog(routes).rallies.find((r) => r.name === 'Sweden');
  assert.ok(sw, 'Sweden is in the catalog');
  assert.equal(sw.surface, 'Snow');
  assert.equal(sw.stages.length, 2);
});

test('community tracks in events: their places after the game\'s, each stage with the COMMUNITY item it needs', (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: Date.UTC(2026, 11, 24, 12) });      // (before TOSSA_FROM: Tossa's demo)
  const routes = [{ track: 'Sweden Vargåsvägen', stage_id: 'SwedenS1VargasenFullForward', length: 18651 },
    { track: 'Portugal (Hattori Rally) Lousã', stage_id: 'AcrXsPtLousaFullForward', length: 6741 },
    { track: 'Thiérache S1', stage_id: 'AcrXsThi04FullForward', length: 6774 },
    { track: '[MOD] Germany Full', stage_id: 'WrcgDePanzerplatteFull', length: 2838 },   // (WRC Generations: test builds only)
    { track: 'Chile Full', stage_id: 'SandoChlBioFull', length: 8695 }];                 // (Sando's: off)
  const cat = catalog(routes);
  const names = cat.rallies.map((r) => r.name);
  assert.deepEqual(names.slice(0, 5), ['Alsace', 'Greece', 'Monte Carlo', 'Wales', 'Sweden']);
  assert.deepEqual(names.slice(5), ['Portugal', 'Thiérache']);
  const cb = cat.rallies.find((r) => r.name === 'Thiérache');
  assert.equal(cb.community, true);
  assert.equal(cb.surface, 'Tarmac');
  assert.equal(cb.stages[0].requires, 'oxmod-thierache-s1');
  assert.equal(cat.rallies.find((r) => r.name === 'Sweden').community, undefined);
  // an event on it: its stage says what it needs (the app asks for it before DRIVE)
  const b = { name: 'Thiérache Sprint', rally: 'Thiérache', carClass: CARS[0].cls, opens: Date.now() + 3600e3,
    closes: Date.now() + 7 * 86400e3, stages: [{ track: 'Thiérache S1', day: 1, weather: 'Clear', time: '10:00' }] };
  const c = checkEvent(b, cat);
  assert.ok(!c.error, c.error);
  const out = eventOut({ id: 1, ...c.value, stages: JSON.stringify(c.value.stages), rules: JSON.stringify(c.value.rules) }, routes, Date.now());
  assert.equal(out.stages[0].requires, 'oxmod-thierache-s1');
  assert.equal(out.stages[0].stageId, 'AcrXsThi04FullForward');
});

test('the overtake.gg stages in events too (14 Dec 2026), each place with the first app that sets its Rally Weekend up', (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: Date.UTC(2026, 11, 25, 4) });       // (from TOUQUET_FROM on: Neyte's pack of five, Tossa in full)
  // (the user: "add the community stages to the list/pool of tracks, to the csv league templates and everywhere else")
  const routes = [{ track: 'Wales Afon Bidno', stage_id: 'WelesS4HafrenSouthFullForward', length: 4793 },
    { track: 'Thiérache S1', stage_id: 'AcrXsThi04FullForward', length: 7634 },
    { track: 'Côte d\'Opale Frencq - Widehem', stage_id: 'FrencqWidehemV2Nord', length: 11154 },
    { track: 'Côte d’Opale (Rallye du Touquet) Camiers - Longvilliers', stage_id: 'CamiersLongvilliersSisteronNord', length: 12476 },
    { track: 'Rallye du Touquet Créquy - St-Michel-sous-Bois', stage_id: 'CrequyFullForward', length: 15100 },
    { track: 'JAnVi Stages Fafe', stage_id: 'FafeFull', length: 1500 }];
  const cat = catalog(routes);
  assert.deepEqual(cat.rallies.slice(5).map((r) => r.name), ['Côte d\'Opale', 'JAnVi Stages', 'Rallye du Touquet', 'Thiérache']);
  const by = Object.fromEntries(cat.rallies.map((r) => [r.name, r]));
  // (one of several stages in one download says which: 27 Dec 2026)
  assert.ok(by['Côte d\'Opale'].stages.filter((s) => s.requires === 'neyte-rallye-du-touquet').every((s) => s.from === 'Rallye du Touquet'));
  assert.ok(by['Côte d\'Opale'].stages.filter((s) => s.requires === 'seby31-crequy').every((s) => s.from === undefined));
  assert.deepEqual(by['Côte d\'Opale'].stages.map((s) => [s.name, s.requires, s.minApp]),
    [['Camiers - Longvilliers', 'neyte-rallye-du-touquet', '0.2.27'], ['Frencq - Widehem', 'neyte-rallye-du-touquet', '0.2.27']]);
  assert.equal(by['Rallye du Touquet'].stages[0].requires, 'seby31-crequy');
  assert.equal(by['JAnVi Stages'].stages[0].requires, 'janvi-demo');
  assert.deepEqual([by['Côte d\'Opale'].minApp, by['Thiérache'].minApp, by.Wales.minApp], ['0.2.27', COMMUNITY_EVENTS_APP, undefined]);
  // the first app each needs: the item's own (the old tracks keep 0.2.8), the newest of an event's
  assert.equal(eventAppOf(itemOfStage('AcrXsThi04FullForward')), '0.2.8');
  assert.equal(eventAppOf(itemOfStage('CrequyFullForward')), '0.2.16');
  assert.equal(COMMUNITY_EVENTS_NEWEST, '0.2.37');      // (Krzysztof Dej's Dobka - Partecznik; before it the drivers' own mods, src/mods.js: and SKNN's Olecko version 5: from 0.2.33)
  assert.equal(communityAppFor(['Wales Afon Bidno'], routes), null);
  assert.equal(communityAppFor(['Wales Afon Bidno', 'Thiérache S1'], routes), '0.2.8');
  assert.equal(communityAppFor(['Thiérache S1', 'JAnVi Stages Fafe'], routes), '0.2.16');
  assert.ok(olderApp('0.2.15', '0.2.16') && olderApp('0.2.15.3', '0.2.16') && !olderApp('0.2.16', '0.2.16') && !olderApp('0.2.16.1', '0.2.16'));
  // never the test builds' nor the ones taken off
  assert.equal(eventItemOf('WrcgDePanzerplatteFull'), null);
  assert.equal(eventItemOf('SandoChlBioFull'), null);
  assert.equal(eventItemOf('FrencqWidehemNord'), null, 'Neyte\'s single stages: his pack has their new versions');
  // an event mixing them with the game's: its places in the order driven
  const c = checkEvent({ name: 'Opal Coast Night', rally: 'Wales', carClass: CARS[0].cls, opens: Date.now() + 3600e3,
    closes: Date.now() + 7 * 86400e3, stages: [{ track: 'Wales Afon Bidno', day: 1, weather: 'Clear', time: '10:00' },
      { track: 'Côte d\'Opale Frencq - Widehem', day: 2, weather: 'Clear', time: '10:00' },
      { track: 'Rallye du Touquet Créquy - St-Michel-sous-Bois', day: 2, weather: 'LightRain', time: '12:00' }] }, cat);
  assert.ok(!c.error, c.error);
  assert.equal(c.value.rally, 'Wales · Côte d\'Opale · Rallye du Touquet');
  const out = eventOut({ id: 1, ...c.value, stages: JSON.stringify(c.value.stages), rules: JSON.stringify(c.value.rules) }, routes, Date.now());
  assert.deepEqual(out.stages.map((s) => s.requires || null), [null, 'neyte-rallye-du-touquet', 'seby31-crequy']);
});

test('Fafe, Ouninpohja and Laukaa in events (22 Dec 2026): the places by their country, the stages by their own names', () => {
  const T = [['World: Portugal Full', 'RSFafeFadeFullForward', 'Portugal', 'balti-fafe'],
    ['World: Portugal Short 1 Reverse', 'RSFafeFadeCut1Reverse', 'Portugal', 'balti-fafe'],
    ['World: Finland Half 1', 'RSOuninpohjaFadeHalf1Forward', 'Finland', 'balti-ouninpohja'],
    ['Finland Laukaa', 'RsgLaukaa01R2Forward', 'Finland', 'lari-laukaa']];
  const routes = T.map(([track, stage_id]) => ({ track, stage_id, length: 9000 }));
  const cat = catalog(routes);
  const by = Object.fromEntries(cat.rallies.filter((r) => r.community).map((r) => [r.name, r]));
  assert.deepEqual(Object.keys(by), ['Finland', 'Portugal']);
  for (const [track, id, rally, item] of T) {
    const s = by[rally].stages.find((x) => x.track === track);
    assert.deepEqual([s.stageId, s.requires, s.minApp, s.surface], [id, item, '0.2.26', 'Gravel']);
    assert.match(s.name, item === 'balti-fafe' ? /^Fafe/ : item === 'lari-laukaa' ? /^Laukaa/ : /^Ouninpohja/);
  }
  assert.equal(communityAppFor(T.map((t) => t[0]), routes), '0.2.26');
  const c = checkEvent({ name: 'Two Countries', rally: 'Finland', carClass: CARS[0].cls, opens: Date.now() + 3600e3,
    closes: Date.now() + 7 * 86400e3, stages: T.map((t, i) => ({ track: t[0], day: i + 1, weather: 'Clear', time: '10:00' })).slice(0, 3) }, cat);
  assert.ok(!c.error, c.error);
  assert.equal(c.value.rally, 'Portugal · Finland');
});

test('Goworów and Spalona in events (22 Dec 2026): under Poland, each with its surface, on a satellite map', () => {
  const T = [['Goworów Goworów', 'AcrXsVt99xc1ec94adFullForward', 'Goworów', 'acrp-goworow', 'Tarmac'],
    ['Goworów Gravel Goworów Gravel', 'AcrXsLf27xd53532deFullForward', 'Goworów Gravel', 'acrp-goworow-gravel', 'Gravel'],
    ['Goworów Snow Goworów Snow', 'AcrXsSx31x31acf99cFullForward', 'Goworów Snow', 'acrp-goworow-snow', 'Snow'],
    ['Spalona Spalona', 'AcrXsVp53xa7835a88FullForward', 'Spalona', 'acrp-spalona', 'Gravel'],
    ['Spalona 1983 Spalona 1983', 'AcrXsYf39x7e508d3aFullForward', 'Spalona 1983', 'acrp-spalona-1983', 'Tarmac']];
  const routes = T.map(([track, stage_id]) => ({ track, stage_id, length: 9000 }));
  const cat = catalog(routes), place = cat.rallies.filter((r) => r.community);
  assert.deepEqual(place.map((r) => [r.name, r.surface]), [['Poland', null]]);
  assert.deepEqual(place[0].stages.map((s) => [s.track, s.stageId, s.name, s.requires, s.surface, s.minApp]), T.map((t) => [...t, t[3].startsWith('acrp-goworow-') ? '0.2.27' : '0.2.26']));
  for (const [track, , name] of T) {
    assert.deepEqual(stageParts(track), { rally: 'Poland', stageName: name, surface: null });
    assert.ok(GEO_FITS[track].ok && GEO_FITS[track].medianM < 3);
  }
  const c = checkEvent({ name: 'Rajd', rally: 'Poland', carClass: CARS[0].cls, opens: Date.now() + 3600e3, closes: Date.now() + 7 * 86400e3,
    stages: T.map((t, i) => ({ track: t[0], day: Math.min(i + 1, 4), weather: 'Clear', time: i < 4 ? '10:00' : '14:00' })) }, cat);
  assert.ok(!c.error, c.error);
  assert.equal(c.value.rally, 'Poland');
});

test('a community location the game names in more words: its place and its stage', () => {
  assert.deepEqual(stageParts('Côte d\'Opale Frencq - Widehem'), { rally: 'Côte d\'Opale', stageName: 'Frencq - Widehem', surface: null });
  assert.deepEqual(stageParts('Côte d’Opale (Rallye du Touquet) Bernieulles - Rollez'),
    { rally: 'Côte d\'Opale', stageName: 'Bernieulles - Rollez', surface: null });
  assert.deepEqual(stageParts('Rallye du Touquet Créquy'), { rally: 'Rallye du Touquet', stageName: 'Créquy', surface: null });
  assert.deepEqual(stageParts('JAnVi Stages Ouninpohja'), { rally: 'JAnVi Stages', stageName: 'Ouninpohja', surface: null });
  assert.deepEqual(stageParts('Costa Brava Rally Tram Nord'), { rally: 'Costa Brava', stageName: 'Tram Nord', surface: null });
  assert.deepEqual(stageParts('Portugal (Hattori Rally) Lousã'), { rally: 'Portugal', stageName: 'Lousã', surface: null });
});

test('the gaps while the event runs: to the best time over the same stages, stage by stage, for who has driven only some', () => {
  // (a user, 26 Nov 2026: the gap was blank until everyone had finished.) Three stages; Ann finished all, Ben is on SS4... of
  // 3: Ben has driven two, Cas one, Dan retired after one (DNF), Eve has not started
  const entries = [entry('a', 'Ann', 'finished', 3), entry('b', 'Ben', 'running', 2), entry('c', 'Cas', 'running', 1),
    entry('d', 'Dan', 'dnf', 1, 'retired'), entry('e', 'Eve', 'running', 0)];
  const times = [time('a', 0, 100000), time('a', 1, 200000), time('a', 2, 150000),
    time('b', 0, 98000), time('b', 1, 205000),                               // Ben: faster on SS1, slower over two than Ann
    time('c', 0, 103500),
    time('d', 0, 99000)];
  const { rows } = eventStandings(E, entries, times, NOW);
  const by = Object.fromEntries(rows.map((r) => [r.name, r]));
  // Ann finished: her gap is to the winner (herself), as before; her cells say how far she was off the best after each stage
  assert.deepEqual([by.Ann.rank, by.Ann.gapMs, by.Ann.liveGapMs], [1, 0, undefined]);
  assert.deepEqual(by.Ann.stages.map((x) => x.cumGapMs), [2000, 0, 0]);                     // (Ben's 98 s start, then Ann's 300 s vs his 303 s)
  assert.deepEqual(by.Ben.stages.filter(Boolean).map((x) => x.cumGapMs), [0, 3000]);
  // not finished: the gap to the best over as many stages as they have driven, and how many that is
  assert.deepEqual([by.Ben.liveGapMs, by.Ben.liveGapAfter, by.Ben.gapMs], [3000, 2, undefined]);
  assert.deepEqual([by.Cas.liveGapMs, by.Cas.liveGapAfter], [5500, 1]);                     // 103.5 s against Ben's 98 s
  assert.deepEqual([by.Dan.liveGapMs, by.Dan.liveGapAfter, by.Dan.status], [1000, 1, 'dnf']);   // a DNF too, as far as it went
  assert.equal(by.Eve.liveGapMs, undefined, 'nothing driven: no gap');
  assert.equal(by.Eve.gapMs, undefined);
});

test('the live gaps skip a disqualified driver, a stage nobody has priced, and are hidden with the results', async () => {
  const entries = [entry('a', 'Ann', 'running', 1), { ...entry('b', 'Ben', 'running', 1), dsq: 'cut' }];
  const times = [time('a', 0, 100000), time('b', 0, 90000)];
  const { rows } = eventStandings(E, entries, times, NOW);
  assert.equal(rows.find((r) => r.name === 'Ann').liveGapMs, 0, 'the disqualified time is not the best');
  assert.equal(rows.find((r) => r.name === 'Ben').liveGapMs, undefined);
  const { maskRows } = await import('../src/hidden.js');
  const masked = maskRows(rows, null);
  assert.deepEqual(masked.map((r) => [r.liveGapMs, r.liveGapAfter, r.stages[0] && r.stages[0].cumGapMs]), [[null, null, null], [null, null, null]]);
  const mine = maskRows(rows, 'a').find((r) => r.steamId === 'a');
  assert.deepEqual([mine.liveGapMs, mine.stages[0].cumGapMs], [null, null], 'the results hidden: even the gaps of one\'s own');
});

test('the road at the start (issue #135): checked, sent with its wetness and snow, hidden with the weather, only where it is offered', () => {
  const st = ev().stages.map((s, k) => (k === 0 ? { ...s, road: 'Soaked' } : k === 1 ? { ...s, road: 'Snow' } : { ...s, road: '' }));
  const v = checkEvent(ev({ stages: st }), CAT, NOW, { roads: true }).value;
  assert.deepEqual(v.stages.map((s) => s.road), ['Soaked', 'Snow', undefined]);
  assert.match(checkEvent(ev({ stages: st }), CAT, NOW).error, /only a rally or a championship event/);
  for (const road of ['Muddy', 'toString']) assert.match(checkEvent(ev({ stages: [{ ...st[0], road }, ...st.slice(1)] }), CAT, NOW, { roads: true }).error, /unknown road/);
  const o = eventOut({ id: 41, league_id: 'x', name: 'R', rally: 'Wales', car: 'Hyundai i20 N Rally2', rules: '{}', stages: JSON.stringify(v.stages),
    opens: NOW, closes: NOW + H }, ROUTES, NOW);
  assert.deepEqual(o.stages[0].road, { id: 'Soaked', label: 'Soaked road', wet: 1, snow: 0 });
  assert.deepEqual([o.stages[1].road.wet, o.stages[1].road.snow, o.stages[2].road], [0, 1, undefined]);
  assert.equal(maskStage(o.stages[0], { weather: true }).road, null);
});
