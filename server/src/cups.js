// Cups: a knockout of 1V1s any driver can run. Its maker sets the size (4 to 128 drivers), the entry fee (credits; 0 =
// free), how the pot is shared (CUP.splits), what every match races (stages, car, rules: as a league event), when it
// starts and how long each round is open. Drivers join before the start (the fee is taken then; leaving before the
// start gives it back). At the start the entrants are seeded by their driver rating (src/rating.js; equal ratings in a
// random order) and the bracket is the smallest that holds them; a cup not full runs with byes for the top
// seeds; fewer than two: it is called off, fees back. Each round's matches open together, each for its two drivers
// only, driven from the app's CUPS tab (src/leaguesapi.js holders): the lower total goes through; one finisher goes
// through; nobody finishing, or a dead heat: the higher seed. The cron (socialTick in index.js) opens the next round
// once a round is over, and shares the pot when the final is: places 1, 2, then the losing semi-finalists (3).
// Whatever the size, a round is opened, decided and paid with the same few bulk statements (json_each): the free plan
// allows 50 database queries a cron run, and a 128-driver cup's first round is 64 matches.
// Official cups are ACR Daily's own, made by the site's admin (adminCup: POST /api/admin/cup): run by "ACR Daily", listed
// first, rounds of up to two weeks, a banner, and a prize of ACR Daily's credits added to the pot.
//
//   GET  /api/cups                       {open, running, finished, mine}
//   GET  /api/cups/official              the official cups open or under way, one taking entries first, then the newest (the home page's strip)
//   GET  /api/cups/<id>                  a cup: its settings, entrants, bracket
//   GET  /api/cups/<id>/live             its round's matches being driven right now (where each driver is), and the
//                                        round's stages for its live map (src/eventlive.js; none while it hides them)
//   POST /api/cups {name, about, size, fee, split, event, starts, roundHours}
//   POST /api/cups/<id>/join | leave | cancel (its maker, before the start)

import { stageParts } from './conditions.js';
import { N_ } from './i18n.js';
import { clash, giveManyWhenStmts, giveWhenStmts, potPayouts, takeWhenStmts } from './credits.js';
import { bannerUrl, checkBanner, LIMITS, newLeagueId, text } from './leagues.js';
import { checkMatchSpec, eventLive, holderRows, liveStages, makeHolder, maskLive, matchEventsStmt, rallyPool, storeBanner } from './leaguesapi.js';
import { liveTiming } from './glide.js';
import { cupMatchStmts, RATING, ratingOn } from './rating.js';
import { noticesStmt } from './social.js';
import { maskRows, maskStage, viewHide } from './hidden.js';
import { carByName } from './cars.js';
import { decideNations, groupNations, nationName, nationPayouts, nationResult, nationSeedRows, nationsOf, splitNations } from './nations.js';

/** A cup's hide flags while it is under way (src/hidden.js: every round races the same, so until it is over), or null. */
export const cupHide = (c) => {
  const h = c.status === 'finished' || c.status === 'cancelled' ? null : JSON.parse(c.spec).hide || null;
  return h && (h.weather || h.times || h.stages) ? h : null;
};
/** The statement showing a cup's matches' details again (it is over). */
const unhideStmt = (env, id) => env.DB.prepare('UPDATE league_events SET hide = NULL WHERE league_id = ? AND hide IS NOT NULL').bind(id);
// A cup whose rounds draw their own stages (spec.draw): a round over, its stage names and weather are shown to everyone,
// on the cup's page and its matches' (nothing a later round races: that one draws again); the times (the time of day and
// the results) stay hidden until the cup is over. A cup racing the same stages every round keeps it all until then.
/** Does a cup show round `round`'s stage names and weather (that round is over)? */
export const roundShown = (c, round) => !!JSON.parse(c.spec).draw && round < c.round;
/** What a viewer doesn't see of a round that is over (roundShown): v without the stage names and the weather. */
const shownView = (v) => v && { ...v, stages: false, weather: false };
/** The statement showing a finished round's stage names and weather on its matches (their events' hide flags). */
const roundRevealStmt = (env, cupId, round) => env.DB.prepare(`UPDATE league_events
  SET hide = json_set(hide, '$.stages', json('false'), '$.weather', json('false'))
  WHERE hide IS NOT NULL AND id IN (SELECT event_id FROM cup_matches WHERE cup_id = ? AND round = ? AND event_id IS NOT NULL)`).bind(cupId, round);
/** The statement showing a finished round's results (times, totals, positions) on its matches, in every cup: the round is
 *  over, nobody can hotlap it for the match (the time of day stays hidden: a later round may race the same stages). */
const roundResultsStmt = (env, cupId, round) => env.DB.prepare(`UPDATE league_events
  SET hide = json_set(hide, '$.results', json('false'))
  WHERE hide IS NOT NULL AND id IN (SELECT event_id FROM cup_matches WHERE cup_id = ? AND round = ? AND event_id IS NOT NULL)`).bind(cupId, round);

export const CUP = {
  sizes: [4, 8, 16, 32, 64, 128], maxFee: 1000, roundHours: [12, 24, 48, 72], perOwner: 3, startWithinDays: 30,
  splits: { all: { label: N_('Winner takes all'), shares: [100] }, two: { label: '70 / 30', shares: [70, 30] },
    four: { label: N_('60 / 30, 5 each to the losing semi-finalists'), shares: [60, 30, 5, 5] } },
};
const NATION_DRIVERS = 2000;                              // a nations cup's drivers at most (its size: countries)
const nth = (n) => n + (n % 100 >= 11 && n % 100 <= 13 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');

/** How the pot is shared: one of CUP.splits (b.split), or the maker's own (b.prizes: the % for 1st, 2nd, then for each
 *  of 3rd-4th, 5th-8th ... as deep as a bracket of `size` goes). A better place never gets less than a worse one (no
 *  reason to lose a match). -> {shares: the % by place, as places() orders them} or {error}. */
export function checkSplit(b, size) {
  if (!Array.isArray(b.prizes)) return CUP.splits[b.split] ? { shares: CUP.splits[b.split].shares } : { error: 'pick how the pot is shared' };
  const groups = b.prizes.map((p) => (p === '' || p == null ? 0 : Number(p)));
  while (groups.length && groups[groups.length - 1] === 0) groups.pop();
  if (!groups.length || groups.length > Math.log2(size) + 1 || !groups.every((p) => Number.isInteger(p) && p >= 0 && p <= 100)) {
    return { error: 'the prizes: whole percentages for the places the bracket has' };
  }
  if (groups.some((p, g) => g && p > groups[g - 1])) return { error: 'the prizes: a better place never gets less than a worse one' };
  const shares = groups.flatMap((p, g) => new Array(g < 2 ? 1 : 2 ** (g - 1)).fill(p));
  const total = shares.reduce((a, x) => a + x, 0);
  return total === 100 ? { shares } : { error: `the prizes add up to ${total}%: make it 100%` };
}

/** A split by place, for showing: [{places: '1st' | '3rd–4th', pct, each (true: that much to each of them)}]. */
export function prizeGroups(shares) {
  const out = [];
  for (let g = 0, i = 0; i < shares.length; g++) {
    const n = g < 2 ? 1 : 2 ** (g - 1);
    out.push({ places: n === 1 ? nth(i + 1) : `${nth(i + 1)}–${nth(i + n)}`, pct: shares[i], ...(n > 1 ? { each: true } : {}) });
    i += n;
  }
  return out;
}

// ACR Daily's own cups: who runs them, and what only they may have
export const OFFICIAL = { owner: 'acr-daily', name: 'ACR Daily', maxRoundHours: 14 * 24, maxPrize: 100000, startWithinDays: 60 };
const HOUSE = '';                                         // ACR Daily's share of a pot (its prize): never paid to anyone

// ------------------------------------------------------------------ a new draw of stages each round (spec.draw)

/** A stage's place on the map, from the game's id: {base: the stage, cut: 'Full' | 'Cut1'...} ("MonteCarloS1BolleneCut1
 *  Forward" -> MonteCarloS1Bollene, Cut1; Alsace calls its cuts Short1, Short2). Its reverse is the same road; a full
 *  stage holds its cuts. */
function roadOf(s) {
  // (Cu1: the game's own typo for Sweden's Fredriksberg Cut1 reverse, SwedenS3FredriksbergCu1Reverse: the same cut)
  const m = /^(.*?)(Full|Cut\d+|Cu\d+|Short\d+)(Forward|Reverse)$/.exec(s.stageId || '');
  return m ? { base: m[1], cut: m[2].replace(/^Cu(\d)/, 'Cut$1'), dir: m[3] } : { base: s.stageId || s.track, cut: 'Full', dir: null };
}
const sameRoad = (a, b) => { const x = roadOf(a), y = roadOf(b); return x.base === y.base && (x.cut === y.cut || x.cut === 'Full' || y.cut === 'Full'); };
/** The rule when a rally hasn't roads enough for every slot (draw twice): a road may come up again, but only the other way. */
const sameWay = (a, b) => a.track === b.track || (sameRoad(a, b) && roadOf(a).dir === roadOf(b).dir);
/** How many different roads a draw has. */
const roadsIn = (got) => got.filter((s, i) => !got.slice(0, i).some((p) => sameRoad(p, s))).length;
/** How many pairs of a draw's stages share a road (a full stage the other way of both its cuts: two). */
const overlaps = (got) => got.reduce((n, s, i) => n + got.slice(0, i).filter((p) => sameRoad(p, s)).length, 0);

/** A round's stages, drawn: each of the template's slots ([{day, service, weather, time}]) gets a stage of the rally (pool:
 *  [{track, stageId, lengthM}]), never two on the same road, the ones not in `used` (tracks driven in earlier rounds)
 *  first, the total `maxKm` at most when it can be. rand() -> [0, 1). -> [{track, day, service, weather, time}], or
 *  null when the rally hasn't enough roads. twice: then a road may come up twice, the other way (Munster's short cut
 *  forward and reverse: Alsace and Wales have three roads each), with as many different roads and as little of the same
 *  road twice as can be. */
export function drawStages(pool, template, used, maxKm = null, rand = Math.random, { twice = false } = {}) {
  const strict = draw(pool, template, used, maxKm, rand, sameRoad, () => 0, 1000 + template.length);
  return strict || !twice ? strict : draw(pool, template, used, maxKm, rand, sameWay, (got) => 100 * roadsIn(got) - 10 * overlaps(got), Infinity);
}

/** drawStages' draws: clash(a, b) two stages that can't both be in one; worth(draw) what else a draw scores; stop: a
 *  score nothing beats. */
function draw(pool, template, used, maxKm, rand, clash, worth, stop) {
  const mix = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rand() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  // many draws, the best kept: within maxKm first, then the most stages not driven yet (a draw that is both: at once).
  // Every other draw mixes the driven ones in: the stages not driven yet may all be full stages, which leave too few
  // roads when taken first (every full stage of Alsace's Munster left: two roads, never three)
  let picks = null, best = -1;
  for (let t = 0; t < 200; t++) {
    const got = [];
    const order = t % 2 ? mix(pool.slice()) : [...mix(pool.filter((p) => !used.has(p.track))), ...mix(pool.filter((p) => used.has(p.track)))];
    for (const s of order) {
      if (got.length < template.length && !got.some((p) => clash(p, s))) got.push(s);
    }
    if (got.length < template.length) continue;          // (this order ran out of roads: another may not)
    const fresh = got.filter((p) => !used.has(p.track)).length;
    const within = maxKm == null || got.reduce((a, p) => a + (p.lengthM || 0), 0) <= maxKm * 1000;
    const score = (within ? 1000 : 0) + worth(got) + fresh;
    if (score > best) { picks = got; best = score; }
    if (best >= stop) break;
  }
  return picks ? template.map((slot, k) => ({ track: picks[k].track, day: slot.day, service: slot.service, weather: slot.weather, time: slot.time })) : null;
}

/** How long a round is open, said: "7 days", "36 hours". */
export const roundLength = (h) => (h % 24 === 0 && h >= 48 ? `${h / 24} days` : `${h} hours`);

/** When round `round` closes: the cup's start plus that many round lengths, whenever it opened (the next round opens
 *  once the last is decided, a little after its close), so a weekly cup's rounds all close on the same weekday and
 *  hour. Opened with less than half a round left (the cron was down): a whole round from now. */
export function roundCloses(c, round, now) {
  const len = c.round_hours * 3600000, at = c.starts + round * len;
  return at - now >= len / 2 ? at : now + len;
}

// "Sun 1 Nov, 18:00 UTC", by hand (a Worker's first Intl call costs ~14 ms of CPU; the cron's runs start cold)
const WD = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const MO = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export const utcWhen = (ms) => {
  const d = new Date(ms), p = (n) => String(n).padStart(2, '0');
  return `${WD[d.getUTCDay()]} ${d.getUTCDate()} ${MO[d.getUTCMonth()]}, ${p(d.getUTCHours())}:${p(d.getUTCMinutes())} UTC`;
};

/** A cup's pot by who put in what: the entry fees, and ACR Daily's prize (HOUSE). -> Map for potPayouts. */
export const potOf = (entries, prize) => new Map([...entries.filter((e) => e.fee).map((e) => [e.steam_id, e.fee]),
  ...(prize ? [[HOUSE, prize]] : [])]);

// ------------------------------------------------------------------ the bracket

/** The bracket's size for n entrants: the smallest power of two from 2 that holds them. */
export const bracketSize = (n) => { let b = 2; while (b < n) b *= 2; return b; };

/** The seeds' places in a bracket of size b, slot pairs in order: 2 -> [1, 2], 4 -> [1, 4, 2, 3], 8 -> [1, 8, 4, 5, 2,
 *  7, 3, 6]. The top seeds meet as late as can be. */
export function seedOrder(b) {
  let o = [1, 2];
  while (o.length < b) o = o.flatMap((s) => [s, 2 * o.length + 1 - s]);
  return o;
}

/** Round 1: seeded (steam ids, [0] = the top seed) -> [{slot, a, b}] (a: the higher seed; b null: a bye). */
export function firstRound(seeded) {
  const order = seedOrder(bracketSize(seeded.length));
  const out = [];
  for (let k = 0; k < order.length / 2; k++) {
    const [x, y] = [order[2 * k], order[2 * k + 1]];
    out.push({ slot: k, a: seeded[x - 1] || null, b: seeded[y - 1] || null });
  }
  return out;
}

/** What a round is called, the last being the final: ... Round of 16, Quarter-final, Semi-final, Final. */
export function roundName(round, rounds) {
  return ['Final', 'Semi-final', 'Quarter-final'][rounds - round] || `Round of ${2 ** (rounds - round + 1)}`;
}

/** A match's winner from its standings rows (eventStandings). seedOf(steamId) -> seed (1 = top). -> {winner, note}. */
export function decideMatch(rows, a, b, seedOf) {
  if (!a || !b) return { winner: a || b, note: 'a bye' };
  const fin = rows.filter((r) => r.status === 'finished' && (r.steamId === a || r.steamId === b));
  const higher = seedOf(a) <= seedOf(b) ? a : b;
  if (!fin.length) return { winner: higher, note: 'nobody finished: the higher seed goes through' };
  if (fin.length === 2 && fin[0].totalMs === fin[1].totalMs) return { winner: higher, note: 'a dead heat: the higher seed goes through' };
  return { winner: fin[0].steamId, note: fin.length === 2 ? `by ${((fin[1].totalMs - fin[0].totalMs) / 1000).toFixed(3)} s` : 'the only finisher' };
}

/** The places once the final is decided. matches: [{round, a, b, winner}]; rounds: how many. -> [[steamId, place]]
 *  best first: the winner 1, the runner-up 2, the losing semi-finalists 3, the quarter-final losers 5 ... (the
 *  higher seed first among equals). */
export function places(matches, rounds, seedOf) {
  const out = [];
  for (let r = rounds; r >= 1; r--) {
    const lost = matches.filter((m) => m.round === r && m.a && m.b).map((m) => (m.winner === m.a ? m.b : m.a))
      .sort((x, y) => seedOf(x) - seedOf(y));
    if (r === rounds) {
      const f = matches.find((m) => m.round === r);
      if (f && f.winner) out.push([f.winner, 1]);
    }
    for (const sid of lost) out.push([sid, r === rounds ? 2 : 2 ** (rounds - r) + 1]);
  }
  return out;
}

// ------------------------------------------------------------------ the API

const cupOut = (c, entrants, v = viewHide(cupHide(c), {})) => {
  const spec = JSON.parse(c.spec), h = cupHide(c);
  const n = entrants != null ? entrants : c.entrants || 0, split = JSON.parse(c.split);
  return { id: c.id, name: c.name, about: c.about, official: !!c.official,
    owner: c.official ? { steamId: null, name: OFFICIAL.name } : { steamId: c.owner, name: c.owner_name || 'a driver' },
    // a nations cup: its size is the most countries (countriesMax), its drivers up to NATION_DRIVERS (size: what the apps'
    // CUPS list compares the drivers in it with, so a released app still offers JOIN), countryCount: the countries in it
    size: nationsOf(spec) ? NATION_DRIVERS : c.size,
    ...(nationsOf(spec) ? { countriesMax: c.size, countryCount: c.nation_count ?? null } : {}),
    fee: c.fee, prize: c.prize || 0, split, prizes: prizeGroups(split), starts: c.starts, roundHours: c.round_hours, status: c.status,
    round: c.round, entrants: n, pot: c.fee * n + (c.prize || 0), banner: bannerUrl(c.id, c.banner),
    // a cup in a new rally each round (draw.rallies): rally lists them (apps before 0.0.24 show it as it is)
    rally: spec.draw && spec.draw.rallies ? spec.draw.rallies.join(', ') : spec.rally, rallies: (spec.draw && spec.draw.rallies) || null,
    car: spec.car, carClass: spec.car_class, rules: spec.rules, seeding: spec.seeding || 'rating',
    // a nations cup (src/nations.js): countries meet, by their drivers' average time; cars: a new car each round
    nations: nationsOf(spec), cars: (spec.draw && spec.draw.cars) || null,
    // draw: a new draw of the rally's stages each round (the stages: its slots, no names), else the same every round
    draw: spec.draw ? { maxKm: spec.draw.maxKm || null, ...(spec.draw.rallies ? { rallies: spec.draw.rallies } : {}) } : null,
    stages: spec.stages.map((s) => maskStage({ name: spec.draw ? null : stageParts(s.track).stageName, day: s.day, weather: s.weather, time: s.time }, v)),
    // hidden until the cup is over (src/hidden.js): the flags; revealed: whether this viewer sees the set-up
    hidden: h ? { weather: !!h.weather, times: !!h.times, stages: !!h.stages } : null, revealed: !v || !(v.weather || v.time || v.stages),
    // the stage names and weather shown round by round, once each is over (roundShown), not only once the cup is
    byRound: !!(h && spec.draw && (h.stages || h.weather)) };
};
const stagesOut = (stages) => stages.map((s) => ({ name: stageParts(s.track).stageName, day: s.day, weather: s.weather, time: s.time }));

/** The order a round tries a cup's rallies in (spec.draw.rallies: a new one each round, in random order): the ones no
 *  round of the cup has raced yet first, shuffled, then the others, the last round's last; a cup of one rally: that one.
 *  raced: the rallies of the cup's rounds so far, in order. */
export function roundRallies(spec, raced, rand = Math.random) {
  const list = spec.draw && Array.isArray(spec.draw.rallies) && spec.draw.rallies.length ? spec.draw.rallies : [spec.rally];
  const mix = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rand() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  const last = raced[raced.length - 1];
  return [...mix(list.filter((r) => !raced.includes(r))), ...mix(list.filter((r) => raced.includes(r) && r !== last)),
    ...list.filter((r) => r === last)];
}

/** The stages a round of the cup races: drawn now when the cup draws them each round (spec.draw: none twice on the
 *  same road but where a rally hasn't the roads, the ones its earlier rounds didn't race first; with draw.rallies, in
 *  a rally of its own: roundRallies), else its own. -> the round's spec (its rally, its stages) */
async function roundSpec(env, c, spec) {
  if (!spec.draw) return spec;
  const { results } = await env.DB.prepare('SELECT rally, car, stages FROM league_events WHERE league_id = ? ORDER BY id').bind(c.id).all();
  const used = new Set(results.flatMap((e) => JSON.parse(e.stages).map((s) => s.track)));
  // draw.cars: a car of its own each round too (the ones not raced yet first, never the last round's again: roundCars)
  const car = Array.isArray(spec.draw.cars) && spec.draw.cars.length ? { car: roundCars(spec.draw.cars, results.map((e) => e.car))[0], car_class: null } : {};
  for (const rally of roundRallies(spec, results.map((e) => e.rally))) {
    const stages = drawStages(await rallyPool(env, rally), spec.stages, used, spec.draw.maxKm, Math.random, { twice: true });
    if (stages) return { ...spec, ...car, rally, stages };
  }
  return { ...spec, ...car };
}

/** The order a round tries a cup's cars in (draw.cars): as roundRallies, the ones not raced yet first, shuffled. */
export const roundCars = (cars, raced, rand = Math.random) => roundRallies({ draw: { rallies: cars } }, raced.filter(Boolean), rand);
const LIST = `SELECT c.*, p.name AS owner_name, h.banner, (SELECT COUNT(*) FROM cup_entries e WHERE e.cup_id = c.id) AS entrants,
  (SELECT COUNT(DISTINCT e.nation) FROM cup_entries e WHERE e.cup_id = c.id) AS nation_count
  FROM cups c LEFT JOIN players p ON p.steam_id = c.owner LEFT JOIN leagues h ON h.id = c.id`;

export async function cupsApi(req, env, path, me, sameOrigin, now, { json, err }) {
  if (!path.startsWith('/api/cups')) return null;
  const post = req.method === 'POST';
  if (path === '/api/cups/official' && !post) {           // the home page's strip: one look, official cups first
    // the one taking entries first (it can still be joined), then the newest: a cup under way for weeks gives way
    const { results } = await env.DB.prepare(`${LIST} WHERE c.official = 1 AND c.status IN ('open', 'running')
      ORDER BY c.status = 'open' DESC, c.starts DESC LIMIT 3`).all();
    // a nations cup: its countries, the most drivers first (the strip's flags)
    const nat = results.filter((c) => nationsOf(JSON.parse(c.spec))).map((c) => c.id);
    const { results: ns } = nat.length ? await env.DB.prepare(`SELECT cup_id, nation, COUNT(*) AS n FROM cup_entries
      WHERE cup_id IN (SELECT value FROM json_each(?)) AND nation IS NOT NULL GROUP BY cup_id, nation ORDER BY n DESC, nation`).bind(JSON.stringify(nat)).all() : { results: [] };
    return json({ cups: results.map((c) => ({ ...cupOut(c), ...(nat.includes(c.id)
      ? { countries: ns.filter((r) => r.cup_id === c.id).map((r) => ({ nation: r.nation, name: nationName(r.nation), drivers: r.n })) } : {}) })) });
  }
  if (path === '/api/cups' && !post) {                    // (ACR Daily's own first)
    const [op, ru, fi] = await env.DB.batch([
      env.DB.prepare(`${LIST} WHERE c.status = 'open' ORDER BY c.official DESC, c.starts LIMIT 100`),
      env.DB.prepare(`${LIST} WHERE c.status = 'running' ORDER BY c.official DESC, c.starts LIMIT 100`),
      env.DB.prepare(`${LIST} WHERE c.status = 'finished' ORDER BY c.settled DESC LIMIT 20`),
    ]);
    const mine = me ? (await env.DB.prepare(`SELECT cup_id FROM cup_entries WHERE steam_id = ?`).bind(me.steam_id).all()).results.map((r) => r.cup_id) : [];
    return json({ open: op.results.map((c) => cupOut(c)), running: ru.results.map((c) => cupOut(c)),
      finished: fi.results.map((c) => cupOut(c)), mine, credits: !!env.CREDITS_FROM,
      limits: { sizes: CUP.sizes, maxFee: CUP.maxFee, roundHours: CUP.roundHours, splits: CUP.splits } });
  }
  let m = path.match(/^\/api\/cups\/([a-z0-9]{8})\/live$/);
  if (m && !post) {                                       // its matches being driven right now (the cup page, every few seconds)
    const [ma, cu] = await env.DB.batch([
      env.DB.prepare(`SELECT m.event_id, m.winner, e.stages FROM cups c JOIN cup_matches m ON m.cup_id = c.id AND m.round = c.round
        JOIN league_events e ON e.id = m.event_id WHERE c.id = ? AND c.status = 'running' ORDER BY m.slot`).bind(m[1]),
      env.DB.prepare('SELECT name, spec, status, round FROM cups WHERE id = ?').bind(m[1])]);
    const c = cu.results[0], h = c ? cupHide(c) : null;
    const v = c && viewHide(h, {});                   // (the cup page's live strip and map: what everyone may see)
    // stages: the round's (every match of a round races the same: roundSpec), as its live map draws them; [] with no
    // round under way, null while the cup hides them (src/leaguesapi.js liveStages: who is on which stage then, without
    // the map; count: how many stages the round has)
    const ids = ma.results.filter((r) => !r.winner).map((r) => r.event_id);
    const all = ma.results.length ? JSON.parse(ma.results[0].stages) : [];
    return json({ now, name: c ? c.name : null, round: c ? c.round : null,
      hidden: h ? { weather: !!h.weather, times: !!h.times, stages: !!h.stages } : null,
      stages: ma.results.length ? liveStages(all, v) : (h && h.stages ? null : []), count: all.length,
      timing: liveTiming(env), drivers: maskLive(await eventLive(env, ids, now), v) });
  }
  m = path.match(/^\/api\/cups\/([a-z0-9]{8})$/);
  if (m && !post) {
    const c = await env.DB.prepare(`${LIST} WHERE c.id = ?`).bind(m[1]).first();
    if (!c) return err('no such cup', 404);
    const [en, ma, rs] = await env.DB.batch([
      env.DB.prepare(`SELECT e.*, p.name, p.avatar, p.country, r.rating FROM cup_entries e JOIN players p ON p.steam_id = e.steam_id
        LEFT JOIN ratings r ON r.steam_id = e.steam_id WHERE e.cup_id = ? ORDER BY COALESCE(e.seed, 999), r.rating DESC, e.joined`).bind(c.id),
      env.DB.prepare(`SELECT m.*, e.closes FROM cup_matches m LEFT JOIN league_events e ON e.id = m.event_id
        WHERE m.cup_id = ? ORDER BY m.round, m.slot`).bind(c.id),
      // the stages each round raced (a round's matches all race the same: one of its events tells)
      env.DB.prepare(`SELECT m.round, MIN(e.stages) AS stages, MIN(e.rally) AS rally FROM cup_matches m JOIN league_events e ON e.id = m.event_id
        WHERE m.cup_id = ? GROUP BY m.round ORDER BY m.round`).bind(c.id),
    ]);
    const who = new Map(en.results.map((e) => [e.steam_id, { steamId: e.steam_id, name: e.name, avatar: e.avatar || null,
      country: e.country || null, seed: e.seed, place: e.place, rating: e.rating == null ? null : Math.round(e.rating),
      ...(e.nation ? { nation: e.nation } : {}) }]));
    const nat = nationsOf(JSON.parse(c.spec));
    const rounds = ma.results.length ? Math.log2(2 * ma.results.filter((x) => x.round === 1).length) : 0;
    // hidden (src/hidden.js): its maker and the drivers who have revealed or started one of its matches see the set-up;
    // the totals stay hidden (but who went through) until it is over
    const h = cupHide(c);
    const knows = !!h && !!me && (c.owner === me.steam_id || !!await env.DB.prepare(`SELECT 1 AS x FROM league_events e WHERE e.league_id = ?1
      AND (EXISTS (SELECT 1 FROM league_entries x WHERE x.event_id = e.id AND x.steam_id = ?2)
        OR EXISTS (SELECT 1 FROM event_reveals r WHERE r.event_id = e.id AND r.steam_id = ?2)) LIMIT 1`).bind(c.id, me.steam_id).first());
    const v = viewHide(h, { knows });
    // each match's totals as they stand (the standings of its event), the whole cup in one look
    const rows0 = ma.results.length ? await holderRows(env, c.id, now) : new Map();
    // a round that is over shows its results (the next round is under way: nobody can hotlap it any more)
    const over = (x) => x.round < c.round;
    const rows = new Map([...rows0].map(([k, r]) => [k, v && v.results && !over(ma.results.find((x) => x.event_id === k) || {}) ? maskRows(r, me ? me.steam_id : null) : r]));
    const totals = new Map(ma.results.filter((x) => x.event_id).map((x) => [x.id, rows.get(x.event_id)]));
    const side0 = (sid, rows) => {
      if (!sid) return null;
      const r = (rows || []).find((y) => y.steamId === sid);
      return { ...who.get(sid), status: r ? r.status : null, totalMs: r && r.status === 'finished' ? r.totalMs : null, done: r ? r.done : 0 };
    };
    // a nations cup: a side is a country (steamId: its code, so the winner reads the same), its average and each of its
    // drivers; while the times are hidden, who has driven but no times (but the viewer's own)
    const driversOf = nat ? groupNations(en.results) : null, names = new Map(en.results.map((e) => [e.steam_id, e.name]));
    const nside = (n, x) => {
      if (!n) return null;
      const res = x.event_id ? nationResult(rows0.get(x.event_id) || [], x.a, x.b, driversOf, nat.plusS, names) : [];
      const t = res.find((y) => y.id === n), blind = !!(v && v.results) && !over(x), mine = (s) => !!me && s === me.steam_id;
      const ds = t ? t.drivers : (driversOf.get(n) || []).map((s) => ({ steamId: s, name: names.get(s), status: null, totalMs: null, done: 0 }));
      const seedOf = who.get((driversOf.get(n) || [])[0]);
      return { steamId: n, nation: n, name: nationName(n), country: n, seed: seedOf ? seedOf.seed : null,
        status: !t ? null : t.pending ? 'running' : t.out ? 'dnf' : 'finished', totalMs: t && !blind ? t.score : null,
        finishers: t ? t.finishers : 0, done: ds.filter((d) => d.status === 'finished' || d.status === 'dnf' || d.status === 'dsq').length,
        drivers: ds.map((d) => ({ steamId: d.steamId, name: d.name, country: (who.get(d.steamId) || {}).country || null,
          status: d.status === 'dns' ? null : d.status, totalMs: blind && !mine(d.steamId) ? null : d.totalMs, done: d.done })) };
    };
    const side = (sid, rows, x) => (nat ? nside(sid, x) : side0(sid, rows));
    // nations: the countries, each its drivers and how far it got (the page's table)
    const countries = nat ? [...driversOf].map(([n, ids]) => {
      const d0 = who.get(ids[0]) || {};
      return { nation: n, name: nationName(n), drivers: ids.length, seed: d0.seed || null, place: d0.place || null,
        rating: Math.round(ids.reduce((a, s) => a + ((who.get(s) || {}).rating ?? RATING.start), 0) / ids.length) };
    }).sort((a, b) => (a.seed || 999) - (b.seed || 999) || b.drivers - a.drivers || a.name.localeCompare(b.name)) : null;
    return json({ ...cupOut(c, undefined, v), entrants: [...who.values()], rounds, ...(countries ? { countries } : {}),
      roundStages: rs.results.map((x) => ({ round: x.round, name: roundName(x.round, rounds), rally: x.rally,
        stages: stagesOut(JSON.parse(x.stages)).map((s) => maskStage(s, roundShown(c, x.round) ? shownView(v) : v)) })),
      matches: ma.results.map((x) => ({ id: x.id, round: x.round, slot: x.slot, name: roundName(x.round, rounds), eventId: x.event_id,
        closes: x.closes || null, a: side(x.a, totals.get(x.id), x), b: side(x.b, totals.get(x.id), x), winner: x.winner, note: x.note })),
      me: me ? { signedIn: true, entered: who.has(me.steam_id), owner: c.owner === me.steam_id,
        // a nations cup: the country they joined for, else the flag they would join for now (none: they pick one first)
        ...(nat ? { nation: (who.get(me.steam_id) || {}).nation || null, country: me.country || null,
          countryName: me.country ? nationName(me.country) : null } : {}) } : { signedIn: false } });
  }
  if (!post) return err('not found', 404);
  if (!me) return err('sign in with Steam first', 401);
  if (!sameOrigin) return err('refused: not from this site', 403);
  if (me.banned) return err('this account is banned', 403);
  const b = await req.json().catch(() => ({})) || {};

  if (path === '/api/cups') {                             // a new cup
    const name = text(b.name, LIMITS.name);
    if (name.length < 3) return err('give the cup a name (3 to 60 characters)');
    const size = Number(b.size), fee = b.fee == null || b.fee === '' ? 0 : Number(b.fee), hours = Number(b.roundHours);
    if (!CUP.sizes.includes(size)) return err(`the size: ${CUP.sizes.join(', ')} drivers`);
    if (!Number.isInteger(fee) || fee < 0 || fee > CUP.maxFee) return err(`the entry fee: 0 to ${CUP.maxFee} credits`);
    if (fee && !env.CREDITS_FROM) return err('entry fees need credits, which are not on yet: make it free (0)', 409);
    if (!CUP.roundHours.includes(hours)) return err(`each round is open ${CUP.roundHours.join(', ')} hours`);
    const split = checkSplit(b, size);
    if (split.error) return err(split.error);
    const starts = Math.round(+b.starts);
    if (!(starts >= now + 3600000 && starts <= now + CUP.startWithinDays * 86400000)) {
      return err(`the cup starts from an hour to ${CUP.startWithinDays} days from now`);
    }
    const c = await checkMatchSpec(env, { ...(b.event || {}), name, opens: now, closes: now + 2 * 3600000 }, now);
    if (c.error) return err(c.error);
    const { opens, closes, ...spec } = c.value;
    const mine = await env.DB.prepare("SELECT COUNT(*) AS n FROM cups WHERE owner = ? AND status IN ('open', 'running')").bind(me.steam_id).first();
    if (mine.n >= CUP.perOwner) return err(`you run ${CUP.perOwner} cups already`, 409);
    for (let tries = 0; tries < 5; tries++) {
      const id = newLeagueId();
      const r = await env.DB.prepare(`INSERT OR IGNORE INTO cups (id, name, about, owner, size, fee, split, spec, starts, round_hours,
        status, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)`).bind(id, name, text(b.about, LIMITS.about), me.steam_id,
        size, fee, JSON.stringify(split.shares), JSON.stringify(spec), starts, hours, now).run();
      if (r.meta.changes) {
        await makeHolder(env, { id, kind: 'cup', name, owner: me.steam_id }, now);
        return json({ id });
      }
    }
    return err('try again', 503);
  }

  m = path.match(/^\/api\/cups\/([a-z0-9]{8})\/(join|leave|cancel)$/);
  if (!m) return err('not found', 404);
  const c = await env.DB.prepare('SELECT * FROM cups WHERE id = ?').bind(m[1]).first();
  if (!c) return err('no such cup', 404);
  if (c.status !== 'open' || now >= c.starts) return err('the cup has started: no more changes to who is in it', 409);
  const ref = `cup:${c.id}`;
  if (m[2] === 'join') {
    if (await env.DB.prepare('SELECT 1 AS x FROM cup_entries WHERE cup_id = ? AND steam_id = ?').bind(c.id, me.steam_id).first()) {
      return json({ entered: true, already: true });
    }
    // a nations cup: the driver joins for the country of their flag now, kept for the whole cup (src/nations.js); no
    // flag, no entry. Its size is the most countries, not drivers: any number of drivers a country
    const nat = nationsOf(JSON.parse(c.spec));
    const nation = nat ? (me.country || null) : null;
    if (nat && !nation) return err('pick your country\'s flag on your driver page first: you race for it in this cup', 409);
    if (nat && !(await env.DB.prepare('SELECT 1 AS x FROM cup_entries WHERE cup_id = ? AND nation = ? LIMIT 1').bind(c.id, nation).first())
      && (await env.DB.prepare('SELECT COUNT(DISTINCT nation) AS n FROM cup_entries WHERE cup_id = ?').bind(c.id).first()).n >= c.size) {
      return err(`the cup has its ${c.size} countries: only drivers of those can still join`, 409);
    }
    // the entry, its fee and the place among the holder's members together: only while there is room, the driver has
    // the credits and the cup is still open (the cron may have started it since it was read)
    const joined = 'EXISTS (SELECT 1 FROM cup_entries WHERE cup_id = ? AND steam_id = ? AND joined = ?)';
    await env.DB.batch([
      env.DB.prepare(`INSERT OR IGNORE INTO cup_entries (cup_id, steam_id, fee, joined, nation) SELECT ?1, ?2, ?3, ?4, ?6
        WHERE (SELECT COUNT(*) FROM cup_entries WHERE cup_id = ?1) < ?5
          AND (?3 = 0 OR (SELECT balance FROM credits WHERE steam_id = ?2) >= ?3)
          AND (SELECT status FROM cups WHERE id = ?1) = 'open'`).bind(c.id, me.steam_id, c.fee, now, nat ? NATION_DRIVERS : c.size, nation),
      ...(c.fee ? takeWhenStmts(env, me.steam_id, c.fee, 'cup-fee', ref, c.name, now, joined, [c.id, me.steam_id, now]) : []),
      env.DB.prepare(`INSERT OR IGNORE INTO league_members (league_id, steam_id, joined, role) SELECT ?, ?, ?, 'member' WHERE ${joined}`)
        .bind(c.id, me.steam_id, now, c.id, me.steam_id, now),
    ]);
    const e = await env.DB.prepare('SELECT 1 AS x FROM cup_entries WHERE cup_id = ? AND steam_id = ?').bind(c.id, me.steam_id).first();
    if (!e) {
      if ((await env.DB.prepare('SELECT status FROM cups WHERE id = ?').bind(c.id).first()).status !== 'open') {
        return err('the cup has started: no more changes to who is in it', 409);
      }
      const n = await env.DB.prepare('SELECT COUNT(*) AS n FROM cup_entries WHERE cup_id = ?').bind(c.id).first();
      return n.n >= (nat ? NATION_DRIVERS : c.size) ? err('the cup is full', 409) : err(`the entry fee is ${c.fee} credits: you have ${((await env.DB.prepare('SELECT balance FROM credits WHERE steam_id = ?').bind(me.steam_id).first()) || { balance: 0 }).balance}`, 402);
    }
    return json({ entered: true });
  }
  if (m[2] === 'leave') {
    const e = await env.DB.prepare('SELECT fee FROM cup_entries WHERE cup_id = ? AND steam_id = ?').bind(c.id, me.steam_id).first();
    if (!e) return err('you are not in this cup', 409);
    // the fee back and the entry gone together, only while the cup is still open (the cron may have started it)
    const open = "(SELECT status FROM cups WHERE id = ?) = 'open'";
    await env.DB.batch([
      ...(e.fee ? giveWhenStmts(env, me.steam_id, e.fee, 'cup-refund', ref, 'left before the start', now,
        `EXISTS (SELECT 1 FROM cup_entries WHERE cup_id = ? AND steam_id = ?) AND ${open}`, [c.id, me.steam_id, c.id]) : []),
      env.DB.prepare(`DELETE FROM cup_entries WHERE cup_id = ? AND steam_id = ? AND ${open}`).bind(c.id, me.steam_id, c.id),
      env.DB.prepare(`DELETE FROM league_members WHERE league_id = ? AND steam_id = ? AND ${open}`).bind(c.id, me.steam_id, c.id),
    ]);
    if (await env.DB.prepare('SELECT 1 AS x FROM cup_entries WHERE cup_id = ? AND steam_id = ?').bind(c.id, me.steam_id).first()) {
      return err('the cup has started: no more changes to who is in it', 409);
    }
    return json({ entered: false });
  }
  if (c.owner !== me.steam_id) return err('only the cup\'s maker calls it off', 403);
  return json(await callOff(env, c, now, `${c.name} was called off by its maker`));
}

/** ACR Daily's own cups, from the site's admin (POST /api/admin/cup; tools/admin.py cup): b = {name, about, size, fee,
 *  split, prize, event, starts, roundHours, banner (base64 PNG/JPEG/WebP, about 3:1)} makes one; with {id} it changes
 *  one not started yet (what is given: its fee only while nobody has joined); {id, cancel: true} calls it off.
 *  -> {id} / {cancelled} or {error, status} */
export async function adminCup(env, b, now) {
  const old = b.id ? await env.DB.prepare('SELECT * FROM cups WHERE id = ? AND official = 1').bind(String(b.id)).first() : null;
  if (b.id && !old) return { error: 'no official cup with that id', status: 404 };
  if (old && old.status !== 'open') return { error: `the cup is ${old.status}: it can't change now`, status: 409 };
  if (old && b.cancel) return callOff(env, old, now, `${old.name} was called off by ACR Daily`);
  const has = (k) => b[k] !== undefined && b[k] !== null;
  const was = (col, dflt) => (old ? old[col] : dflt);      // what isn't given: as it was (a new cup: the default)
  const name = has('name') ? text(b.name, LIMITS.name) : was('name', '');
  if (name.length < 3) return { error: 'the name: 3 to 60 characters' };
  const size = has('size') ? Number(b.size) : was('size'), fee = has('fee') ? Number(b.fee) : was('fee', 0);
  const prize = has('prize') ? Number(b.prize) : was('prize', 0), hours = has('roundHours') ? Number(b.roundHours) : was('round_hours');
  const starts = has('starts') ? Math.round(+b.starts) : was('starts');
  if (!CUP.sizes.includes(size)) return { error: `the size: ${CUP.sizes.join(', ')} drivers` };
  if (!Number.isInteger(fee) || fee < 0 || fee > CUP.maxFee) return { error: `the entry fee: 0 to ${CUP.maxFee} credits` };
  if ((fee || prize) && !env.CREDITS_FROM) return { error: 'fees and prizes need credits on', status: 409 };
  if (!Number.isInteger(prize) || prize < 0 || prize > OFFICIAL.maxPrize) return { error: `the prize: 0 to ${OFFICIAL.maxPrize} credits` };
  if (!Number.isInteger(hours) || hours < 1 || hours > OFFICIAL.maxRoundHours) return { error: `each round: 1 to ${OFFICIAL.maxRoundHours} hours` };
  if (!(starts > now && starts <= now + OFFICIAL.startWithinDays * 86400000)) return { error: `it starts within ${OFFICIAL.startWithinDays} days` };
  const chosen = has('split') || has('prizes') ? checkSplit(b, size) : { shares: old ? JSON.parse(old.split) : CUP.splits.all.shares };
  if (chosen.error) return { error: `${chosen.error} (or split: ${Object.keys(CUP.splits).join(', ')})` };
  const split = chosen.shares;
  let spec = old ? JSON.parse(old.spec) : null;
  // draw: {maxKm, rallies?} (or true): each round draws its own stages of the rally into the event's slots (their tracks may
  // be left out); rallies: [names], each round in another of them, in random order (roundRallies)
  const rallies = has('draw') && b.draw && Array.isArray(b.draw.rallies) && b.draw.rallies.length ? [...new Set(b.draw.rallies.map(String))] : null;
  // cars: [names], a car of its own each round as well (roundCars), the game's names (src/cars.js)
  const cars = has('draw') && b.draw && Array.isArray(b.draw.cars) && b.draw.cars.length ? [...new Set(b.draw.cars.map(String))] : null;
  if (cars) for (const x of cars) if (!carByName(x) || carByName(x).name !== x) return { error: `draw.cars: no car called "${x}" (the game's names, src/cars.js)` };
  const draw = has('draw') ? (b.draw ? { maxKm: Number(b.draw.maxKm) > 0 ? Number(b.draw.maxKm) : null, ...(rallies ? { rallies } : {}), ...(cars ? { cars } : {}) } : null)
    : spec && spec.draw || null;
  // nations: {min, plusS} (or true): countries meet, not drivers (src/nations.js); only before anyone has joined
  const nations = has('nations') ? (b.nations ? { min: Number(b.nations.min) >= 1 ? Math.floor(Number(b.nations.min)) : 2,
    plusS: Number(b.nations.plusS) >= 0 ? Math.floor(Number(b.nations.plusS)) : 60 } : null) : spec && spec.nations || null;
  if (old && !!nations !== !!(spec && spec.nations) && (await env.DB.prepare('SELECT COUNT(*) AS n FROM cup_entries WHERE cup_id = ?').bind(old.id).first()).n) {
    return { error: 'drivers have joined: it can\'t become (or stop being) a nations cup', status: 409 };
  }
  // seeding: 'rating' (the driver rating, as every cup) or 'random' (every order as likely: seedOrderOf)
  if (has('seeding') && !SEEDINGS.includes(b.seeding)) return { error: `seeding: ${SEEDINGS.join(' or ')}` };
  const seeding = has('seeding') ? b.seeding : spec && spec.seeding || 'rating';
  if (has('event') || (spec && has('draw'))) {
    const was = spec ? spec.hide || { weather: false, times: false, stages: false } : undefined;   // (a cup made before hidden events: nothing hidden)
    const ev = has('event') ? { ...b.event, hide: b.event && 'hide' in b.event ? b.event.hide : was }
      : { rally: spec.rally, car: spec.car, carClass: spec.car_class, rules: spec.rules, stages: spec.stages, hide: was };
    let stages = ev.stages;
    if (draw) {                                           // (a draw now, to check each rally has the stages for it)
      const slots = Array.isArray(ev.stages) ? ev.stages : [];
      const drawIn = async (r) => drawStages(await rallyPool(env, r), slots, new Set(), draw.maxKm, Math.random, { twice: true }) || [];
      for (const r of draw.rallies || []) if (!(await drawIn(r)).length) return { error: `${r} hasn't enough stages for ${slots.length} a round` };
      stages = await drawIn(ev.rally);                    // (the cup's own rally: what the event's check takes)
      if (!stages.length) return { error: `${ev.rally} hasn't enough stages for ${slots.length} a round` };
    }
    const c = await checkMatchSpec(env, { ...ev, stages, name, opens: now, closes: now + 2 * 3600000 }, now);
    if (c.error) return { error: c.error };
    const { opens, closes, ...rest } = c.value;
    spec = draw ? { ...rest, draw } : rest;
  }
  if (!spec) return { error: 'what every match races: event {rally, car | carClass, rules, stages}' };
  spec = { ...spec };                                     // (the seeding kept with what every match races)
  if (seeding === 'random') spec.seeding = 'random'; else delete spec.seeding;
  if (nations) spec.nations = nations; else delete spec.nations;
  if (spec.draw && draw && has('draw')) spec.draw = draw;  // (cars kept with the draw)
  let banner = null;
  if (has('banner')) {
    const bytes = Uint8Array.from(atob(String(b.banner)), (ch) => ch.charCodeAt(0));
    const c = checkBanner(bytes);
    if (c.error) return { error: `the banner: ${c.error}`, status: c.status };
    banner = { bytes, type: c.value.type };
  }
  let id = old && old.id;
  if (old) {
    if (fee !== old.fee && (await env.DB.prepare('SELECT COUNT(*) AS n FROM cup_entries WHERE cup_id = ?').bind(id).first()).n) {
      return { error: 'drivers have joined: the entry fee can\'t change', status: 409 };
    }
    await env.DB.batch([
      env.DB.prepare(`UPDATE cups SET name = ?, about = ?, size = ?, fee = ?, prize = ?, split = ?, spec = ?, starts = ?, round_hours = ?
        WHERE id = ? AND status = 'open'`).bind(name, has('about') ? text(b.about, LIMITS.about) : old.about, size, fee, prize,
        JSON.stringify(split), JSON.stringify(spec), starts, hours, id),
      env.DB.prepare('UPDATE leagues SET name = ? WHERE id = ?').bind(name, id),
    ]);
  } else {
    for (let tries = 0; tries < 5 && !id; tries++) {
      const nid = newLeagueId();
      const r = await env.DB.prepare(`INSERT OR IGNORE INTO cups (id, name, about, owner, size, fee, split, spec, starts, round_hours,
        status, created, official, prize) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, 1, ?)`).bind(nid, name, text(b.about, LIMITS.about),
        OFFICIAL.owner, size, fee, JSON.stringify(split), JSON.stringify(spec), starts, hours, now, prize).run();
      if (r.meta.changes) id = nid;
    }
    if (!id) return { error: 'try again', status: 503 };
    await makeHolder(env, { id, kind: 'cup', name, owner: OFFICIAL.owner }, now);
  }
  if (banner) await storeBanner(env, id, banner.bytes, banner.type, now);
  return { id };
}

/** A cup that won't run: every fee back, a notice to each entrant. en: its entries ({steam_id, fee}), when read already. */
async function callOff(env, c, now, why, en = null) {
  if (!en) en = (await env.DB.prepare('SELECT steam_id, fee FROM cup_entries WHERE cup_id = ?').bind(c.id).all()).results;
  const ref = `cup:${c.id}`;
  const off = ["EXISTS (SELECT 1 FROM cups WHERE id = ? AND status = 'cancelled' AND settled = ?)", [c.id, now]];
  await env.DB.batch([
    env.DB.prepare("UPDATE cups SET status = 'cancelled', settled = ? WHERE id = ? AND status = 'open'").bind(now, c.id),
    unhideStmt(env, c.id),
    ...giveManyWhenStmts(env, en.filter((e) => e.fee).map((e) => ({ to: e.steam_id, amount: e.fee })), 'cup-refund', ref, 'called off', now, ...off),
    noticesStmt(env, 'cup', en.map((e) => ({ to: e.steam_id, body: why + (e.fee ? ': your entry fee is back.' : '.') })), ref, now, ...off),
  ]);
  return { cancelled: true, refunded: en.filter((e) => e.fee).length };
}

// ------------------------------------------------------------------ the cron

/** A random whole number 0 <= n < m, every one as likely (crypto, with the uneven top of the 32-bit range thrown away:
 *  no modulo bias). */
const below = (m, rand32 = () => crypto.getRandomValues(new Uint32Array(1))[0]) => {
  const limit = 2 ** 32 - (2 ** 32 % m);
  for (;;) { const x = rand32(); if (x < limit) return x % m; }
};
/** a, in place, in a uniformly random order (Fisher-Yates). */
export const shuffle = (a, rand32) => {
  for (let i = a.length - 1; i > 0; i--) { const j = below(i + 1, rand32); [a[i], a[j]] = [a[j], a[i]]; }
  return a;
};

/** The seeds: by the driver rating (src/rating.js; someone not rated yet counts as RATING.start), equal ratings in a
 *  random order; a cup seeded at random (spec.seeding 'random': the MINI CHALLENGE, 21 Nov 2026), every order as likely,
 *  ratings left out (the byes then go to whoever the draw puts first). entries: [{steam_id, rating}] -> steam ids, the
 *  top seed first. */
export const seedOrderOf = (entries, seeding = 'rating') => (seeding === 'random' ? shuffle(entries.slice())
  : shuffle(entries.slice()).sort((a, b) => (b.rating == null ? RATING.start : b.rating) - (a.rating == null ? RATING.start : a.rating)))
  .map((e) => e.steam_id);
export const SEEDINGS = ['rating', 'random'];

// how many cups a cron run starts, and how many under way it moves on (each a few queries: the rest wait 5 minutes)
const PER_RUN = { start: 2, running: 2 };

/** The statements opening a round, for the batch with the cup's change to that round (`cond` with `binds`: it went in):
 *  its matches (byes decided at once), each other match an event for its two drivers open from `opensAt` racing `spec`
 *  (the round's: roundSpec), a notice to each driver. pairs: [{slot, a, b}]; names: Map steamId -> name. The same four
 *  statements for 2 drivers or 128. */
function roundStmts(env, c, spec, round, rounds, pairs, names, now, opensAt, cond, binds, teams = null) {
  if (teams) return nationRoundStmts(env, c, spec, round, rounds, pairs, names, now, opensAt, cond, binds, teams);
  const rn = roundName(round, rounds), ref = `cup:${c.id}`, name = (sid) => names.get(sid) || 'a driver';
  const games = pairs.filter((p) => p.a && p.b), byes = pairs.filter((p) => !(p.a && p.b) && (p.a || p.b));
  const drawn = spec.draw && !(spec.hide && spec.hide.stages) ? ` The stages${spec.draw.rallies ? ` (${spec.rally})` : ''}: ${spec.stages.map((s) => stageParts(s.track).stageName).join(', ')}.` : '';
  const bye = (p) => !(p.a && p.b), closes = roundCloses(c, round, now);
  return [
    env.DB.prepare(`INSERT OR IGNORE INTO cup_matches (cup_id, round, slot, a, b, winner, note)
      SELECT ?, ?, json_extract(j.value, '$.slot'), json_extract(j.value, '$.a'), json_extract(j.value, '$.b'),
        json_extract(j.value, '$.w'), json_extract(j.value, '$.note') FROM json_each(?) j WHERE ${cond}`)
      .bind(c.id, round, JSON.stringify(pairs.map((p) => ({ slot: p.slot, a: p.a, b: p.b, w: bye(p) ? p.a || p.b : null,
        note: bye(p) ? 'a bye' : null }))), ...binds),
    matchEventsStmt(env, c.id, spec, games.map((p) => ({ name: `${rn}: ${name(p.a)} vs ${name(p.b)}`, only: [p.a, p.b] })),
      opensAt, closes, now, cond, binds),
    // each match its event: two drivers meet once at most in a knockout, so the cup's event naming them is the one
    env.DB.prepare(`UPDATE cup_matches SET event_id = (SELECT e.id FROM league_events e WHERE e.league_id = cup_matches.cup_id
        AND e.only_ids = json_array(cup_matches.a, cup_matches.b))
      WHERE cup_id = ? AND round = ? AND event_id IS NULL AND a IS NOT NULL AND b IS NOT NULL`).bind(c.id, round),
    noticesStmt(env, 'cup', [
      ...byes.map((p) => ({ to: p.a || p.b, body: `${c.name}: a bye in ${rn.toLowerCase()}, you go through.` })),
      ...games.flatMap((p) => [[p.a, p.b], [p.b, p.a]].map(([x, y]) => ({ to: x,
        body: `${c.name}, ${rn.toLowerCase()}: you against ${name(y)}.${drawn} Drive it in the ACR Daily app, under CUPS, by ${utcWhen(closes)}.` }))),
    ], ref, now, cond, binds),
  ];
}

/** roundStmts for a nations cup: pairs of countries, each match an event every driver of both drives (teams: Map nation
 *  -> steam ids), a notice to each of them. */
function nationRoundStmts(env, c, spec, round, rounds, pairs, names, now, opensAt, cond, binds, teams) {
  const rn = roundName(round, rounds), ref = `cup:${c.id}`;
  const games = pairs.filter((p) => p.a && p.b), byes = pairs.filter((p) => !(p.a && p.b) && (p.a || p.b));
  const bye = (p) => !(p.a && p.b), closes = roundCloses(c, round, now);
  const only = (p) => [...(teams.get(p.a) || []), ...(teams.get(p.b) || [])];
  const drawn = spec.draw && !(spec.hide && spec.hide.stages) ? ` The stages${spec.draw.rallies ? ` (${spec.rally})` : ''}: ${spec.stages.map((s) => stageParts(s.track).stageName).join(', ')}.` : '';
  const car = spec.car ? ` This round's car: ${spec.car}.` : '';
  const n = (x) => (teams.get(x) || []).length;
  return [
    env.DB.prepare(`INSERT OR IGNORE INTO cup_matches (cup_id, round, slot, a, b, winner, note)
      SELECT ?, ?, json_extract(j.value, '$.slot'), json_extract(j.value, '$.a'), json_extract(j.value, '$.b'),
        json_extract(j.value, '$.w'), json_extract(j.value, '$.note') FROM json_each(?) j WHERE ${cond}`)
      .bind(c.id, round, JSON.stringify(pairs.map((p) => ({ slot: p.slot, a: p.a, b: p.b, w: bye(p) ? p.a || p.b : null,
        note: bye(p) ? 'a bye' : null }))), ...binds),
    matchEventsStmt(env, c.id, spec, games.map((p) => ({ name: `${rn}: ${nationName(p.a)} vs ${nationName(p.b)}`, only: only(p) })),
      opensAt, closes, now, cond, binds),
    // each match its event: the one naming exactly both countries' drivers (as matchEventsStmt wrote them)
    env.DB.prepare(`UPDATE cup_matches SET event_id = (SELECT e.id FROM league_events e, json_each(?1) j WHERE e.league_id = cup_matches.cup_id
        AND json_extract(j.value, '$.slot') = cup_matches.slot AND e.only_ids = json_extract(j.value, '$.only'))
      WHERE cup_id = ?2 AND round = ?3 AND event_id IS NULL AND a IS NOT NULL AND b IS NOT NULL`)
      .bind(JSON.stringify(games.map((p) => ({ slot: p.slot, only: JSON.stringify(only(p)) }))), c.id, round),
    noticesStmt(env, 'cup', [
      ...byes.flatMap((p) => (teams.get(p.a || p.b) || []).map((to) => ({ to, body: `${c.name}: ${nationName(p.a || p.b)} has a bye in ${rn.toLowerCase()} and goes through.` }))),
      ...games.flatMap((p) => [[p.a, p.b], [p.b, p.a]].flatMap(([x, y]) => (teams.get(x) || []).map((to) => ({ to,
        body: `${c.name}, ${rn.toLowerCase()}: ${nationName(x)} (${n(x)} drivers) against ${nationName(y)} (${n(y)}). The better average time goes through, and every driver of your country counts.${car}${drawn} Drive it in the ACR Daily app, under CUPS, by ${utcWhen(closes)}.` })))),
    ], ref, now, cond, binds),
  ];
}

/** The cron's part: cups due to start start (or are called off), finished rounds are decided and the next opened,
 *  a decided final shares the pot. opensAt: when the matches it opens open (the cron: now; a test running it as if
 *  later: the real time, so its drivers can start them). -> [{cup, did}] */
export async function cupsTick(env, now, opensAt = now) {
  const out = [];
  const { results: starting } = await env.DB.prepare("SELECT * FROM cups WHERE status = 'open' AND starts <= ? ORDER BY starts LIMIT ?")
    .bind(now, PER_RUN.start).all();
  for (const c of starting) {
    const { results: en } = await env.DB.prepare(`SELECT e.steam_id, e.fee, e.nation, p.name, r.rating FROM cup_entries e LEFT JOIN players p
      ON p.steam_id = e.steam_id LEFT JOIN ratings r ON r.steam_id = e.steam_id WHERE e.cup_id = ? ORDER BY e.joined`).bind(c.id).all();
    const nat = nationsOf(JSON.parse(c.spec));
    if (nat) {
      out.push({ cup: c.id, did: await startNations(env, c, en, nat, now, opensAt) });
      continue;
    }
    if (en.length < 2) {
      await callOff(env, c, now, `${c.name} did not start: fewer than two drivers joined`, en);
      out.push({ cup: c.id, did: 'called off' });
      continue;
    }
    // the start, the seeds and round 1 together (round_at: this run's mark, so only what it started goes in)
    const own = JSON.parse(c.spec);
    const seeded = seedOrderOf(en, own.seeding);
    const went = ['EXISTS (SELECT 1 FROM cups WHERE id = ? AND round = 1 AND round_at = ?)', [c.id, now]];
    const spec = await roundSpec(env, c, own);
    await env.DB.batch([
      env.DB.prepare("UPDATE cups SET status = 'running', round = 1, round_at = ? WHERE id = ? AND status = 'open'").bind(now, c.id),
      env.DB.prepare(`UPDATE cup_entries SET seed = (SELECT j.key + 1 FROM json_each(?) j WHERE j.value = cup_entries.steam_id)
        WHERE cup_id = ? AND ${went[0]}`).bind(JSON.stringify(seeded), c.id, ...went[1]),
      ...roundStmts(env, c, spec, 1, Math.log2(bracketSize(seeded.length)), firstRound(seeded), new Map(en.map((e) => [e.steam_id, e.name])),
        now, opensAt, ...went),
    ]);
    out.push({ cup: c.id, did: 'started' });
  }
  // only the cups with something to do: a match of their round closed (and its grace over) undecided, or the round all
  // decided (the next to open, or the pot to share)
  const { results: running } = await env.DB.prepare(`SELECT c.* FROM cups c WHERE c.status = 'running'
      AND EXISTS (SELECT 1 FROM cup_matches m WHERE m.cup_id = c.id AND m.round = c.round)
      AND (EXISTS (SELECT 1 FROM cup_matches m JOIN league_events e ON e.id = m.event_id WHERE m.cup_id = c.id AND m.round = c.round
             AND m.winner IS NULL AND e.closes + ? <= ?)
        OR NOT EXISTS (SELECT 1 FROM cup_matches m WHERE m.cup_id = c.id AND m.round = c.round AND m.winner IS NULL))
    ORDER BY c.starts LIMIT ?`).bind(LIMITS.graceMs, now, PER_RUN.running).all();
  for (const c of running) {
    const [{ results: ms }, { results: en }] = await env.DB.batch([
      env.DB.prepare('SELECT m.*, e.closes FROM cup_matches m LEFT JOIN league_events e ON e.id = m.event_id WHERE m.cup_id = ? ORDER BY m.round, m.slot')
        .bind(c.id),
      env.DB.prepare('SELECT e.steam_id, e.seed, e.fee, e.nation, p.name FROM cup_entries e LEFT JOIN players p ON p.steam_id = e.steam_id WHERE e.cup_id = ? ORDER BY e.joined')
        .bind(c.id),
    ]);
    const rounds = Math.log2(2 * ms.filter((x) => x.round === 1).length);
    // a nations cup: the bracket's sides are countries (their seed: their drivers'), its drivers by country
    const nat = nationsOf(JSON.parse(c.spec)), teams = nat ? groupNations(en) : null;
    const seeds = new Map(nat ? en.map((e) => [e.nation, e.seed]) : en.map((e) => [e.steam_id, e.seed])), names = new Map(en.map((e) => [e.steam_id, e.name]));
    const seedOf = (sid) => seeds.get(sid) || 999;
    const cur = ms.filter((x) => x.round === c.round);
    const due = cur.filter((y) => !y.winner && y.closes != null && now >= y.closes + LIMITS.graceMs);
    if (due.length) {                                     // the round's closed matches, all decided in one go
      const rows = await holderRows(env, c.id, now, due.map((x) => x.event_id));
      const ds = due.map((x) => ({ id: x.id, a: x.a, b: x.b, ...(nat ? decideNations(rows.get(x.event_id) || [], x.a, x.b, teams, seedOf, nat.plusS)
        : decideMatch(rows.get(x.event_id) || [], x.a, x.b, seedOf)) }));
      // the results, and (RATING_FROM) the drivers' ratings, together: a match is rated once (rating_done). (A nations
      // match isn't a 1V1: not rated)
      try {
        await env.DB.batch([
          env.DB.prepare(`UPDATE cup_matches SET
              winner = (SELECT json_extract(j.value, '$.winner') FROM json_each(?1) j WHERE json_extract(j.value, '$.id') = cup_matches.id),
              note = (SELECT json_extract(j.value, '$.note') FROM json_each(?1) j WHERE json_extract(j.value, '$.id') = cup_matches.id)
            WHERE id IN (SELECT json_extract(value, '$.id') FROM json_each(?1)) AND winner IS NULL`).bind(JSON.stringify(ds)),
          ...(!nat && ratingOn(env, new Date(now).toISOString().slice(0, 10)) ? await cupMatchStmts(env, ds, now) : []),
        ]);
      } catch (e) {
        if (!clash(e)) throw e;
        continue;                                         // (another run decided them: the next one goes on)
      }
      for (const d of ds) Object.assign(due.find((x) => x.id === d.id), { winner: d.winner, note: d.note });
    }
    if (!cur.length || cur.some((x) => !x.winner)) continue;
    if (c.round < rounds) {                               // the next round: the winners of slots 2k and 2k+1 meet
      const next = [];
      for (let k = 0; k < cur.length / 2; k++) {
        const [w1, w2] = [cur[2 * k].winner, cur[2 * k + 1].winner];
        next.push({ slot: k, a: seedOf(w1) <= seedOf(w2) ? w1 : w2, b: seedOf(w1) <= seedOf(w2) ? w2 : w1 });
      }
      const went = ['EXISTS (SELECT 1 FROM cups WHERE id = ? AND round = ? AND round_at = ?)', [c.id, c.round + 1, now]];
      const spec = await roundSpec(env, c, JSON.parse(c.spec));
      await env.DB.batch([
        env.DB.prepare('UPDATE cups SET round = ?, round_at = ? WHERE id = ? AND round = ?').bind(c.round + 1, now, c.id, c.round),
        ...roundStmts(env, c, spec, c.round + 1, rounds, next, names, now, opensAt, ...went, teams),
        // the round just over: its stage names and weather for everyone (a cup that draws each round's stages)
        ...(JSON.parse(c.spec).draw ? [roundRevealStmt(env, c.id, c.round)] : []),
        roundResultsStmt(env, c.id, c.round),             // ... and everyone's times, whatever the cup draws
      ]);
      out.push({ cup: c.id, did: `round ${c.round + 1}` });
      continue;
    }
    // the final is decided: places, the pot (the fees and ACR Daily's prize) by the split, notices
    const pl = places(ms, rounds, seedOf);
    const pay0 = potPayouts(potOf(en, c.prize), pl.map(([sid]) => sid), JSON.parse(c.split));
    pay0.delete(HOUSE);
    const ref = `cup:${c.id}`;
    const over = ["EXISTS (SELECT 1 FROM cups WHERE id = ? AND status = 'finished' AND settled = ?)", [c.id, now]];
    if (nat) {                                            // the countries' places, each one's share equally among its drivers
      const pay = nationPayouts(pay0, teams), placeOf = new Map(pl);
      try {
        await env.DB.batch([
          env.DB.prepare("UPDATE cups SET status = 'finished', settled = ? WHERE id = ? AND status = 'running'").bind(now, c.id),
          unhideStmt(env, c.id),
          env.DB.prepare(`UPDATE cup_entries SET place = (SELECT json_extract(j.value, '$[1]') FROM json_each(?1) j
              WHERE json_extract(j.value, '$[0]') = cup_entries.nation)
            WHERE cup_id = ?2 AND nation IN (SELECT json_extract(value, '$[0]') FROM json_each(?1))`).bind(JSON.stringify(pl), c.id),
          ...giveManyWhenStmts(env, [...pay].filter(([, amt]) => amt > 0).map(([to, amount]) => ({ to, amount })), 'cup-prize', ref, c.name, now, ...over),
          noticesStmt(env, 'cup', en.filter((e) => placeOf.has(e.nation)).map((e) => ({ to: e.steam_id,
            body: `${c.name} is over: ${nationName(pl[0][0])} won it. ${nationName(e.nation)} placed ${placeOf.get(e.nation)}` +
              (pay.get(e.steam_id) ? `: your share is ${pay.get(e.steam_id)} credits.` : '.') })), ref, now, ...over),
        ]);
      } catch (e) {
        if (!clash(e)) throw e;
      }
      out.push({ cup: c.id, did: 'finished', winner: pl[0] && pl[0][0] });
      continue;
    }
    const pay = pay0;
    try {
      await env.DB.batch([
        env.DB.prepare("UPDATE cups SET status = 'finished', settled = ? WHERE id = ? AND status = 'running'").bind(now, c.id),
        unhideStmt(env, c.id),
        env.DB.prepare(`UPDATE cup_entries SET place = (SELECT json_extract(j.value, '$[1]') FROM json_each(?1) j
            WHERE json_extract(j.value, '$[0]') = cup_entries.steam_id)
          WHERE cup_id = ?2 AND steam_id IN (SELECT json_extract(value, '$[0]') FROM json_each(?1))`).bind(JSON.stringify(pl), c.id),
        ...giveManyWhenStmts(env, [...pay].filter(([, amt]) => amt > 0).map(([to, amount]) => ({ to, amount })), 'cup-prize', ref, c.name, now, ...over),
        noticesStmt(env, 'cup', pl.map(([sid, place]) => ({ to: sid, body: `${c.name} is over: ${names.get(pl[0][0])} won it. You placed ${place}` +
          (pay.get(sid) ? `: ${pay.get(sid)} credits.` : '.') })), ref, now, ...over),
      ]);
    } catch (e) {
      if (!clash(e)) throw e;
    }
    out.push({ cup: c.id, did: 'finished', winner: pl[0] && pl[0][0] });
  }
  for (const r of await remindTick(env, now)) out.push(r);
  return out;
}

/** A nations cup's start (src/nations.js): the countries with drivers enough make the bracket, seeded by their drivers'
 *  average rating (or at random), the others' drivers out with their fee back; fewer than two countries: called off.
 *  en: its entries [{steam_id, fee, nation, name, rating}]. -> what it did */
async function startNations(env, c, en, nat, now, opensAt) {
  const { teams, out } = splitNations(en, nat.min);
  if (teams.size < 2) {
    await callOff(env, c, now, `${c.name} did not start: fewer than two countries had ${nat.min} drivers`, en);
    return 'called off';
  }
  const own = JSON.parse(c.spec), ref = `cup:${c.id}`;
  const seeded = seedOrderOf(nationSeedRows(teams, en), own.seeding);
  const went = ['EXISTS (SELECT 1 FROM cups WHERE id = ? AND round = 1 AND round_at = ?)', [c.id, now]];
  const spec = await roundSpec(env, c, own);
  const gone = JSON.stringify(out.map((e) => e.steam_id));
  await env.DB.batch([
    env.DB.prepare("UPDATE cups SET status = 'running', round = 1, round_at = ? WHERE id = ? AND status = 'open'").bind(now, c.id),
    // the drivers of a country short of drivers: their fee back, a notice, out of the cup
    ...giveManyWhenStmts(env, out.filter((e) => e.fee).map((e) => ({ to: e.steam_id, amount: e.fee })), 'cup-refund', ref,
      `fewer than ${nat.min} drivers of the country`, now, ...went),
    noticesStmt(env, 'cup', out.map((e) => ({ to: e.steam_id, body: `${c.name} started without ${nationName(e.nation)}: a country needs ${nat.min} drivers, and it had fewer.` +
      (e.fee ? ' Your entry fee is back.' : '') })), ref, now, ...went),
    env.DB.prepare(`DELETE FROM cup_entries WHERE cup_id = ? AND steam_id IN (SELECT value FROM json_each(?)) AND ${went[0]}`).bind(c.id, gone, ...went[1]),
    env.DB.prepare(`DELETE FROM league_members WHERE league_id = ? AND steam_id IN (SELECT value FROM json_each(?)) AND ${went[0]}`).bind(c.id, gone, ...went[1]),
    // every driver of a country: its seed
    env.DB.prepare(`UPDATE cup_entries SET seed = (SELECT j.key + 1 FROM json_each(?) j WHERE j.value = cup_entries.nation)
      WHERE cup_id = ? AND ${went[0]}`).bind(JSON.stringify(seeded), c.id, ...went[1]),
    ...roundStmts(env, c, spec, 1, Math.log2(bracketSize(seeded.length)), firstRound(seeded), new Map(en.map((e) => [e.steam_id, e.name])),
      now, opensAt, ...went, teams),
  ]);
  return 'started';
}

/** Before a round closes (a day before, or a quarter of a short round), a notice to each driver who hasn't finished
 *  their match yet: once a round (marks). -> [{cup, did}] */
async function remindTick(env, now) {
  const out = [];
  const { results: soon } = await env.DB.prepare(`SELECT c.id, c.name, c.round, c.spec, MAX(e.closes) AS closes,
      (SELECT COUNT(*) FROM cup_matches x WHERE x.cup_id = c.id AND x.round = 1) AS r1
    FROM cups c JOIN cup_matches m ON m.cup_id = c.id AND m.round = c.round JOIN league_events e ON e.id = m.event_id
    WHERE c.status = 'running' AND NOT EXISTS (SELECT 1 FROM marks k WHERE k.key = 'remind:cup:' || c.id || ':' || c.round)
    GROUP BY c.id HAVING MAX(e.closes) > ?1 AND MAX(e.closes) - ?1 <= MIN(MAX(c.round_hours) * 900000, 86400000)
    LIMIT 2`).bind(now).all();
  for (const c of soon) {
    const { results: ms } = await env.DB.prepare(`SELECT m.a, m.b, m.event_id, pa.name AS a_name, pb.name AS b_name,
        json_array_length(e.stages) AS n FROM cup_matches m JOIN league_events e ON e.id = m.event_id
        LEFT JOIN players pa ON pa.steam_id = m.a LEFT JOIN players pb ON pb.steam_id = m.b
      WHERE m.cup_id = ? AND m.round = ? AND m.winner IS NULL`).bind(c.id, c.round).all();
    const rows = await holderRows(env, c.id, now, ms.map((m) => m.event_id));
    const rn = roundName(c.round, Math.log2(2 * c.r1)).toLowerCase(), list = [];
    // a nations cup: each driver of both countries who hasn't finished yet
    const ne = nationsOf(JSON.parse(c.spec)) ? (await env.DB.prepare('SELECT steam_id, nation FROM cup_entries WHERE cup_id = ? AND nation IS NOT NULL ORDER BY joined')
      .bind(c.id).all()).results : [];
    const teams = groupNations(ne);
    for (const m of ne.length ? ms : []) {
      for (const [x, y] of [[m.a, m.b], [m.b, m.a]]) {
        for (const sid of teams.get(x) || []) {
          const r = (rows.get(m.event_id) || []).find((z) => z.steamId === sid);
          if (r && r.status !== 'running') continue;
          const left = r ? m.n - r.done : m.n;
          list.push({ to: sid, body: `${c.name}, ${rn}: ${r ? `${left} ${left === 1 ? 'stage' : 'stages'} still to drive` : 'you haven\'t driven yet'} for ${nationName(x)} against ${nationName(y)}. ` +
            `Every driver counts: one who doesn't finish counts as the slowest plus a minute. The round closes ${utcWhen(c.closes)}: drive it in the ACR Daily app, under CUPS.` });
        }
      }
    }
    for (const m of ne.length ? [] : ms) {
      for (const [x, y] of [[m.a, m.b_name], [m.b, m.a_name]]) {
        const r = (rows.get(m.event_id) || []).find((z) => z.steamId === x);
        if (r && r.status !== 'running') continue;       // finished (or out): nothing to remind of
        const left = r ? m.n - r.done : m.n;
        list.push({ to: x, body: `${c.name}, ${rn}: ${r ? `${left} ${left === 1 ? 'stage' : 'stages'} of your match against ${y || 'a driver'} still to drive`
          : `you haven't driven your match against ${y || 'a driver'} yet`}. The round closes ${utcWhen(c.closes)}: drive it in the ACR Daily app, under CUPS.` });
      }
    }
    const key = `remind:cup:${c.id}:${c.round}`, went = ['EXISTS (SELECT 1 FROM marks WHERE key = ? AND at = ?)', [key, now]];
    await env.DB.batch([
      env.DB.prepare('INSERT OR IGNORE INTO marks (key, at) VALUES (?, ?)').bind(key, now),
      noticesStmt(env, 'cup', list, `cup:${c.id}`, now, ...went),
    ]);
    out.push({ cup: c.id, did: `reminded ${list.length}` });
  }
  return out;
}

