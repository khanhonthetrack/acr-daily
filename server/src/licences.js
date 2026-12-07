// CAREER > LICENCES (the user, 7 Dec 2026: "Create a career page ... a page called licences. Create 5 licences: rookie,
// club, national, continental, world. Starting from rookie, create 15 stages and car combinations (from 5 countries
// each) focusing on particular aspect to learn, using acr remixer. Write the objectives down briefly. Add some text to
// explain learning objectives. Each challenge should have the leaderboard.")
//
// A licence is a ladder of short tests, each teaching one thing: a car, conditions and a short stage made for it. The
// stage is ACR Remixer's (github.com/vale981/acr-remixer, GPL-3.0-or-later, run on each driver's PC as REMIX's: client
// acr_daily/remix.py) from 0.4.5 on, a road WRITTEN AS PACENOTES ('100 R1 80 L1 tightens 80'): the real stage's start
// and finish (its surface, trees and road), the road between them drawn from the notes. The same notes and the same
// remixer version make the same stage on every PC, named after the notes (SGN<FNV-1a of the notes><stage>: cli.py
// _own_name), so a test is fixed by its level and its notes alone.
//
// Medals: each test has a gold average speed (km/h), the pace a quick driver keeps on its road (worked out from the
// notes: each corner's radius, the surface's grip, the car's top speed, then 3 % off); gold is the stage's length at
// that speed, silver gold + 10 %, bronze gold + 25 %. The stage's real length (its start and finish pieces are the real
// stage's) is known once the first app has made it (POST /route: its centre line and length, kept). A licence is
// earned with bronze or better on every one of its tests; the next one opens then. Club and on: tests to come.
//
// Drive a test as often as you like: each driver's best time is on its board (finished runs only). Rules: the daily's
// (src/weekend.js: light penalties, respawns allowed, aids free). Not rated, no credits.
//
// API:  GET  /api/licences             the licences, their tests (each a stage for the app: remix, car, conditions,
//                                      medals), my best and medal on each, which I have earned
//       GET  /api/licences/board?test= a test's board: each driver's best, with its medal
//       POST /api/licences/route       {test, route, lengthM}: the stage made on a PC (the first one's stays)
//       POST /api/licences/runs        my run ('lc:<test>'): finished, with the game's official result
// Pages: /career, /career/licences (src/licencespage.js).

import { carByName } from './cars.js';
import { SURFACE, describe } from './conditions.js';
import { validateRun } from './validate.js';
import { levelOf } from './hardcore.js';
import { WEEKEND_RULES } from './weekend.js';
import { N_ } from './i18n.js';
import { splitsOf } from './hardcore.js';

export const LC = {
  remixer: '0.4.5',              // the remixer the tests are made with (its pacenote roads: --pacenotes, from 0.4.5)
  silver: 1.10,                  // silver: gold's time this much longer; bronze too
  bronze: 1.25,
};
export const MEDALS = ['gold', 'silver', 'bronze'];

/** A test: n, level (the remixer's source stage), car, weather, time, notes (the road), gold (km/h), and its words:
 *  title, focus (the one thing it teaches), objective (what to do, briefly), learn (why, and how). */
const T = (n, level, car, weather, time, notes, gold, title, focus, objective, learn) =>
  ({ n, level, car, weather, time, notes, gold, title, focus, objective, learn });

const ROOKIE = [
  // Wales: gravel in the forest
  T(1, 'WalesS4HafrenSouth', 'Peugeot 208 Rally4', 'LightCloud', 'morning', '150 L4 150 R4 150 L3 150 R3 120', 101,
    N_('Brake before the corner'), N_('Braking in a straight line'),
    N_('Four corners after long straights. Do all your braking with the wheels straight, then turn in.'),
    N_('On gravel a car that brakes and turns at once runs wide. Brake hard while the car is straight, ease off the brake as you turn in, and the car goes where you point it. It feels slow and it is the quickest way through.')),
  T(2, 'WalesS4HafrenSouth', 'Peugeot 208 Rally4', 'HeavyCloud', 'midday', 'L5 R4 L4 long R5 L3 R4 opens L5 R4', 104,
    N_('Listen to your co-driver'), N_('Reading the pace notes'),
    N_('Flowing 3s, 4s and 5s, one after another. Drive it on the notes alone.'),
    N_('A 5 is fast, a 3 is slower, "long" turns further, "opens" gets wider. Listen to each call and set the speed for the corner before you see it. Turn the notes on full in the game; drive the road you hear, not the one you see.')),
  T(3, 'WalesS4HafrenSouth', 'Mini Cooper S 1275', 'Clear', 'afternoon', '100 R1 80 L1 100 R2 60 L1 tightens 80', 64,
    N_('Hairpins'), N_('Turning a slow corner'),
    N_('Three hairpins and a tight 2. Slow down early, turn the car round, and leave each one on the power.'),
    N_('A hairpin is won on the way out. Brake early and in a straight line, turn in late, and pull the handbrake for a moment if the car will not turn. Once it points down the road, power. Entering too fast costs more than it ever wins.')),
  // Greece: rough, rocky gravel in the heat
  T(4, 'GreeceS3Elatia', 'Lancia Fulvia Coupe HF', 'Clear', 'midday', 'R2 120 L2 120 R3 into L3 120 R2 120', 74,
    N_('Slow in, fast out'), N_('Exit speed'),
    N_('Slow corners with straights after them. Give up a little on the way in to be quick on the way out.'),
    N_('The straight after a corner is driven at the speed you leave it with. Brake a touch earlier, aim for a late apex, and get on the power before the apex. A front-wheel-drive car pulls itself out of a corner: let it.')),
  T(5, 'GreeceS3Elatia', 'Peugeot 208 Rally4', 'Clear', 'afternoon', 'crest L5 crest R5 80 crest L4 100 crest R4 60', 110,
    N_('Over the crest'), N_('Crests and jumps'),
    N_('Each corner ends on a crest. Land with the wheels straight and the car settled.'),
    N_('A car in the air cannot steer or brake. Finish the corner before the crest, keep the wheels straight and the power steady as you go over, and only turn again once the car has landed. Lift on the crest if the road turns right after it.')),
  T(6, 'GreeceS3Elatia', 'Skoda Fabia RS Rally2', 'LightCloud', 'morning', 'R4 tightens 100 L3 tightens 100 R5 tightens into L2 80', 82,
    N_('Corners that tighten'), N_('Tightening corners'),
    N_('Every corner gets tighter as you go round. Enter slower than it looks and keep some speed in hand.'),
    N_('"Tightens" means the end is slower than the start. Take the corner at the speed of its tightest part, stay wide on the way in so you can see round it, and keep the car balanced. Braking mid-corner on gravel spins a car.')),
  // Alsace: tarmac, vineyards and villages
  T(7, 'AlsaceS2Munster', 'Peugeot 208 Rally4', 'Clear', 'midday', '200 R3 200 L2 200 R3 150 L4', 106,
    N_('Braking points on tarmac'), N_('Late, hard braking'),
    N_('Long straights into medium corners. Brake later and harder than on gravel.'),
    N_('Tarmac grips far more than gravel: the car stops in half the distance. Pick a mark, brake hard and straight, release smoothly as you turn in. Move the mark a little later on each run until you run wide, then take it back one step.')),
  T(8, 'AlsaceS2Munster', 'Peugeot 208 Rally4', 'LightCloud', 'afternoon', 'L3 into R3 into L4 into R4 into L3 100 R2', 90,
    N_('Rhythm'), N_('Linked corners'),
    N_('Corners straight into each other ("into"). Place the car for the next corner, not this one.'),
    N_('"Into" means no straight in between: each corner sets you up for the next. Leave a left-hander on the right side of the road for the right-hander after it. Smooth hands keep the car flowing; a jerk in one corner spoils the next two.')),
  T(9, 'AlsaceS2Munster', 'Alpine A110 1800', 'Clear', 'morning', 'R2 opens 100 L3 opens 100 R2 opens L4 opens', 95,
    N_('Corners that open'), N_('Early power'),
    N_('Every corner opens out. Turn in, and be on the power early as the road straightens.'),
    N_('"Opens" means the exit is faster than the entry. Turn in tight, then let the car run wide as you add power. A rear-wheel-drive car pushes from behind: feed the power in gently, and lift a little if the rear steps out.')),
  // Sweden: snow and ice, the banks of snow
  T(10, 'SwedenS1Vargasen', 'Skoda Fabia RS Rally2', 'Clear', 'morning', 'L3 R3 L3 R4 L4 R3 L3', 77,
    N_('Weight transfer'), N_('Turning on snow'),
    N_('Medium corners one after another on snow. Use the car\'s weight to turn it.'),
    N_('On snow the tyres hardly grip: the car turns when its weight is on the front. Lift or brake gently before the corner to load the front, turn in, then power to hold the slide. A small flick the other way before a corner swings the car round.')),
  T(11, 'SwedenS1Vargasen', 'Skoda Fabia RS Rally2', 'LightCloud', 'midday', 'L5 R6 L5 long R6 L5 R5 L6', 125,
    N_('Commitment'), N_('Fast corners'),
    N_('Fast 5s and 6s. Keep your foot in and trust the car.'),
    N_('Fast corners are taken on small inputs: a little steering, a steady throttle. Lifting in a fast corner on snow unsettles the car more than staying on the power. Look far ahead; the banks of snow at the side will hold a car that slides a little.')),
  T(12, 'SwedenS1Vargasen', 'Skoda Fabia RS Rally2', 'LightSnow', 'afternoon', '250 R2 250 L2 200 R3', 85,
    N_('Stopping on snow'), N_('Braking distances'),
    N_('Long straights into slow corners on snow. Brake far earlier than you think.'),
    N_('On snow a car needs two or three times the distance it needs on tarmac to slow down. Brake early and firmly, never lock the wheels (the car will not turn with them locked), and arrive slow. Being early costs a second; being late costs the stage.')),
  // Monte Carlo: mountain tarmac
  T(13, 'MonteCarloS1Bollene', 'Mini Cooper S 1275', 'Clear', 'midday', 'R1 80 L1 80 R1 tightens 80 L2 80 R1', 66,
    N_('Mountain hairpins'), N_('Hairpins on tarmac'),
    N_('Hairpins on a mountain road. Tidy lines, no sliding: on tarmac a slide is slow.'),
    N_('Tarmac grips, so a hairpin is driven on the line: brake late and straight, turn in late, clip the inside at the apex, and use all of the road on the way out. Keep the handbrake for the tightest one only.')),
  T(14, 'MonteCarloS1Bollene', 'Peugeot 208 Rally4', 'LightRain', 'evening', 'L4 R3 L4 long R4 L3 R5', 100,
    N_('Rain at dusk'), N_('Trusting the notes'),
    N_('Wet tarmac as the light goes. You cannot see far: drive on what your co-driver says.'),
    N_('In the rain the grip is lower and changes on every patch of road; at dusk you see less of it. Brake earlier, turn more gently, and let the notes tell you what is coming. Smooth is fast when the road is wet.')),
  T(15, 'MonteCarloS1Bollene', 'Peugeot 208 Rally4', 'LightCloud', 'afternoon',
    'L4 R2 100 crest L5 R3 tightens into L3 R1 120 L4 opens R5 L2 80', 96,
    N_('Rookie final'), N_('Everything together'),
    N_('Hairpins, crests, corners that tighten and open, linked corners. Everything you learned, on one stage.'),
    N_('The final test of the Rookie licence: no new skill, all of them at once. Brake in a straight line, listen to the notes, land straight, be patient where the road tightens and early on the power where it opens.')),
];

export const LICENCES = [
  { id: 'rookie', name: N_('Rookie'), about: N_('Your first licence. Fifteen short stages in five countries, each one teaching one thing: braking, the notes, hairpins, crests, rhythm, snow, rain. Bronze or better on all fifteen earns the licence.'),
    prefix: 'R', tests: ROOKIE },
  { id: 'club', name: N_('Club'), about: N_('Club rallies: faster cars, longer stages, the first rear-wheel-drive tests.'), prefix: 'C', tests: [] },
  { id: 'national', name: N_('National'), about: N_('National championship pace: Rally2 cars and mixed conditions.'), prefix: 'N', tests: [] },
  { id: 'continental', name: N_('Continental'), about: N_('Continental rounds: the legends of Group B and the fastest roads.'), prefix: 'E', tests: [] },
  { id: 'world', name: N_('World'), about: N_('World class: the hardest roads, the worst weather, the fastest cars.'), prefix: 'W', tests: [] },
];

/** 'rookie-03' -> {licence, test}, else null. */
export function testOf(id) {
  const m = String(id || '').match(/^([a-z]+)-(\d{2})$/);
  if (!m) return null;
  const lic = LICENCES.find((l) => l.id === m[1]);
  const t = lic && lic.tests.find((x) => x.n === +m[2]);
  return t ? { licence: lic, test: t } : null;
}
export const testId = (lic, t) => `${lic.id}-${String(t.n).padStart(2, '0')}`;
export const isLcId = (cid) => /^lc:[a-z]+-\d{2}$/.test(String(cid || ''));

/** FNV-1a 32-bit of the text (UTF-8), upper-case hex: the remixer's _fnv_tag. */
export function fnvTag(text) {
  let h = 0x811c9dc5;
  for (const b of new TextEncoder().encode(text)) h = Math.imul(h ^ b, 0x01000193) >>> 0;
  return h.toString(16).toUpperCase().padStart(8, '0');
}

/** The test's stage as the remixer and the game name it (cli.py _own_name / display_name): its level, its forward
 *  variant (the stage id in the save), and the start of its name in the game's telemetry. */
export function stageNames(t) {
  const lv = levelOf(t.level);
  const short = String(t.level).replace(/^[A-Z][a-z]+(?:[A-Z][a-z]+)?S\d+/, '');
  const level = `SGN${fnvTag(t.notes.toLowerCase().split(/\s+/).filter(Boolean).join(' '))}${short}`;
  return { level, stageId: level + 'FullForward',
    trackPrefix: `${lv ? lv.rally : ''} ${lv ? lv.name : short} · from pacenotes`.slice(0, 32) };
}

/** Its medal times (ms) for a stage of `lengthM`: {gold, silver, bronze}, or null when its length isn't known. */
export function medalTimes(t, lengthM) {
  if (!lengthM) return null;
  const gold = Math.round(lengthM / (t.gold / 3.6) * 1000 / 100) * 100;
  return { gold, silver: Math.round(gold * LC.silver / 100) * 100, bronze: Math.round(gold * LC.bronze / 100) * 100 };
}
export const medalOf = (times, ms) => (!times || ms == null ? null : MEDALS.find((m) => ms <= times[m]) || null);

/** A test as the app drives it (the time trial's stage: hardcore.js stageOut) and the pages show it. */
export function testOut(lic, t, stage, mine) {
  const car = carByName(t.car), lv = levelOf(t.level) || {}, names = stageNames(t), id = testId(lic, t);
  const lengthM = stage ? stage.length_m : null;
  const medals = medalTimes(t, lengthM);
  return {
    id: `lc:${id}`, test: id, licence: lic.id, no: t.n, code: `${lic.prefix}${t.n}`, kind: 'licence',
    title: t.title, focus: t.focus, objective: t.objective, learn: t.learn, notes: t.notes,
    name: t.title, track: names.trackPrefix, trackPrefix: names.trackPrefix, rally: lv.rally || null, stageName: lv.name || t.level,
    surface: SURFACE[lv.rally] || 'Gravel', menuName: `${lic.prefix}${t.n} · ${t.title}`, stageId: names.stageId,
    remix: { level: t.level, notes: t.notes, version: LC.remixer, name: names.level, stageId: names.stageId },
    car: t.car, carId: car ? car.id : null, carClass: car ? car.cls : null,
    carAliases: car ? [car.telemetry, ...(car.aliases || [])].filter(Boolean) : [],
    ...describe(t.weather, t.time),
    mode: 'weekend', weekend: WEEKEND_RULES, penaltyMs: 0,
    lengthM, goldKmh: t.gold, medals,
    me: mine ? { bestMs: mine.total_ms, runs: mine.runs, medal: medalOf(medals, mine.total_ms) } : null,
  };
}

const stagesOf = async (env) => new Map(((await env.DB.prepare('SELECT test, length_m FROM lc_stages').all()).results || [])
  .map((r) => [r.test, r]));

async function overview(env, me) {
  const stages = await stagesOf(env);
  const mine = me ? new Map(((await env.DB.prepare('SELECT test, total_ms, runs FROM lc_runs WHERE steam_id = ?')
    .bind(me.steam_id).all()).results || []).map((r) => [r.test, r])) : new Map();
  const counts = new Map(((await env.DB.prepare('SELECT test, COUNT(*) AS n FROM lc_runs GROUP BY test').all()).results || [])
    .map((r) => [r.test, r.n]));
  let open = true;
  const licences = LICENCES.map((lic) => {
    const tests = lic.tests.map((t) => {
      const o = testOut(lic, t, stages.get(testId(lic, t)), mine.get(testId(lic, t)));
      o.drivers = counts.get(o.test) || 0;
      return o;
    });
    const passed = tests.filter((x) => x.me && x.me.medal).length;
    const golds = tests.filter((x) => x.me && x.me.medal === 'gold').length;
    const earned = tests.length > 0 && passed === tests.length;
    const out = { id: lic.id, name: lic.name, about: lic.about, open: open && tests.length > 0, comingSoon: !tests.length,
      earned, gold: earned && golds === tests.length, passed, golds, total: tests.length, tests };
    open = open && earned;
    return out;
  });
  return { licences, remixer: LC.remixer, signedIn: !!me, medals: { silver: LC.silver, bronze: LC.bronze } };
}

async function buildBoard(env, id) {
  const { licence: lic, test: t } = testOf(id);
  const stage = await env.DB.prepare('SELECT length_m FROM lc_stages WHERE test = ?').bind(id).first();
  const medals = medalTimes(t, stage ? stage.length_m : null);
  const { results } = await env.DB.prepare(`SELECT r.steam_id AS steamId, r.total_ms AS totalMs, r.clock_ms AS clockMs,
      r.resets, r.runs, r.at, r.splits, p.name, p.avatar, p.country, tm2.tag, tm2.color AS tagColor, tm2.tag_fmt AS tagFmt
    FROM lc_runs r JOIN players p ON p.steam_id = r.steam_id
      LEFT JOIN team_members tm ON tm.steam_id = r.steam_id LEFT JOIN teams tm2 ON tm2.id = tm.team_id
    WHERE r.test = ? AND p.banned = 0 ORDER BY r.total_ms, r.at`).bind(id).all();
  const lead = results[0];
  const entries = results.map((r, i) => ({
    steamId: r.steamId, name: r.name, avatar: r.avatar || null, country: r.country || null,
    ...(r.tag ? { look: { tag: { text: r.tag, color: r.tagColor, fmt: r.tagFmt || null } } } : {}),
    status: 'finished', rank: i + 1, totalMs: r.totalMs, clockMs: r.clockMs, resets: r.resets, runs: r.runs, at: r.at,
    gapMs: lead ? r.totalMs - lead.totalMs : null, medal: medalOf(medals, r.totalMs),
    splits: r.splits ? JSON.parse(r.splits) : null,
  }));
  return { test: id, code: `${lic.prefix}${t.n}`, title: t.title, medals, entries, drivers: entries.length, finished: entries.length };
}

/** My run: finished on the test's stage and car (the game's official result). Each driver's best stays. */
async function submit(req, env, me, now, deps) {
  const { json, err } = deps;
  let sub;
  try { sub = await req.json(); } catch { return err('bad json'); }
  const cid = String((sub && sub.challengeId) || '');
  const found = isLcId(cid) ? testOf(cid.slice(3)) : null;
  if (!found) return err('invalid run: not a licence test');
  const old = deps.tooOld(req, sub);
  if (old) return old;
  const { licence: lic, test: t } = found, id = testId(lic, t);
  const names = stageNames(t);
  const tr = String(sub.track || '');
  if (!(tr.length >= names.trackPrefix.length && tr.startsWith(names.trackPrefix)) || sub.car !== t.car) {
    return err('invalid: not this test\'s stage/car', 422);
  }
  const stage = await env.DB.prepare('SELECT length_m, route FROM lc_stages WHERE test = ?').bind(id).first();
  const v = validateRun(sub, { length: (stage ? stage.length_m : 400) * 0.8 }, 0, true);
  if (!v.ok) return err('invalid: ' + v.reason, 422);
  if (v.status !== 'finished') return json({ ok: true, status: v.status, counted: false });
  const had = await env.DB.prepare('SELECT total_ms FROM lc_runs WHERE test = ? AND steam_id = ?').bind(id, me.steam_id).first();
  const best = !had || v.totalMs < had.total_ms;
  const splits = best ? splitsOf(v.trace, stage ? stage.route : null, deps.splits) : null;
  await env.DB.prepare(`INSERT INTO lc_runs (test, steam_id, total_ms, clock_ms, resets, splits, app_version, at, runs)
      VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, 1)
      ON CONFLICT (test, steam_id) DO UPDATE SET runs = runs + 1,
        total_ms = CASE WHEN ?3 < total_ms THEN ?3 ELSE total_ms END,
        clock_ms = CASE WHEN ?3 < total_ms THEN ?4 ELSE clock_ms END,
        resets = CASE WHEN ?3 < total_ms THEN ?5 ELSE resets END,
        splits = CASE WHEN ?3 < total_ms THEN ?6 ELSE splits END,
        app_version = CASE WHEN ?3 < total_ms THEN ?7 ELSE app_version END,
        at = CASE WHEN ?3 < total_ms THEN ?8 ELSE at END`)
    .bind(id, me.steam_id, v.totalMs, v.clockMs ?? null, v.resets || 0, splits ? JSON.stringify(splits) : null,
      String(sub.appVersion || '').slice(0, 20), now).run();
  const b = await buildBoard(env, id);
  const mine = b.entries.find((e) => e.steamId === me.steam_id);
  return json({ ok: true, status: 'finished', counted: true, best, totalMs: v.totalMs, bestMs: mine ? mine.totalMs : v.totalMs,
    medal: medalOf(b.medals, v.totalMs), bestMedal: mine ? mine.medal : null, medals: b.medals,
    rank: mine ? mine.rank : null, drivers: b.drivers });
}

/** /api/licences...: a Response, or null when the path isn't one. deps: as the time trial's (index.js ttDeps). */
export async function licencesApi(req, env, path, url, me, sameOrigin, now, deps) {
  if (path !== '/api/licences' && !path.startsWith('/api/licences/')) return null;
  const { json, err } = deps;
  const post = req.method === 'POST';
  if (path === '/api/licences' && !post) return json(await overview(env, me));
  if (path === '/api/licences/board' && !post) {
    const id = url.searchParams.get('test');
    if (!testOf(id)) return err('no such test', 404);
    return json(await buildBoard(env, id));
  }
  if (!post) return err('not found', 404);
  if (!me) return err('sign in first', 401);
  if (!sameOrigin) return err('forbidden', 403);
  if (path === '/api/licences/route') {
    let b;
    try { b = await req.json(); } catch { return err('bad json'); }
    if (!testOf(b && b.test)) return err('no such test', 404);
    const pts = Array.isArray(b.route) ? b.route.filter((p) => Array.isArray(p) && p.length >= 2 && p.every(Number.isFinite)) : [];
    const len = Math.round(Number(b.lengthM));
    if (pts.length < 10 || pts.length > 5000 || !(len >= 300 && len <= 8000)) return err('bad route');
    await env.DB.prepare(`INSERT INTO lc_stages (test, remixer, length_m, route, by, at) VALUES (?, ?, ?, ?, ?, ?)
      ON CONFLICT (test) DO NOTHING`).bind(b.test, LC.remixer, len,
      JSON.stringify(pts.map((p) => [Math.round(p[0] * 10) / 10, Math.round(p[1] * 10) / 10])), me.steam_id, now).run();
    const s = await env.DB.prepare('SELECT length_m FROM lc_stages WHERE test = ?').bind(b.test).first();
    return json({ ok: true, lengthM: s.length_m });
  }
  if (path === '/api/licences/runs') return submit(req, env, me, now, deps);
  return err('not found', 404);
}
