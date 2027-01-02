// CAREER's rules and numbers (docs/career.md), no database: the year (4 seasons of 13 weeks, five rallies each), the
// ladder (5 tiers, one championship each, like the world championship's classes on one event: every tier drives the
// same rally, the lower ones fewer of its stages; a pyramid of groups of 30), the money (what comes in, what goes
// out), the cars (the dealer's numbered production runs, prices, condition, the auction house's guide prices), the
// sponsor (one a season: a target and a rival each rally), promotion and relegation. src/career.js uses them with the
// database; the app gets the numbers it shows from GET /api/career.
//
// The user, 15 Dec 2026, on the players' feedback: "Lets cut on management and focus more on rally. I like rivals (beat
// this rival) and target (set by sponsors btw)"; "i like the thing about damage carrying over"; "i liked paying money for
// repairs". So: no entry fee (the sponsor's), no crew, insurance, overdraft, pitches, image, teams, jobs or
// reputation; repairs are the driver's one bill, and nobody goes below zero.
//
// The user, 7 Dec 2026: "in the season there should be 5 main rallies (with points) ... Rookies it's 8 stages variant,
// club 12, national 16, continental 18 and world 20. So technically, everyone drives but some drive more, there are
// different cars. Imagine we want to make a realistic type career of WRC1, WRC2, WRC3" (the names stay our own).

import { CARS, carByName } from './cars.js';
import { RALLY_WEATHER } from './conditions.js';
import { N_ } from './i18n.js';

const DAY = 86400000;
// ROAD TO PRO (the user, 14 Dec 2026): "Make it 12 weeks a season (last week is a special week event to get money as
// usual, and the delegation/relegation happens)"; then "It's 1-12 and 13 is free. So 1-2, 4-5, 7-8, 10-11 and 12. Only
// performance from best 4 out of 5 events is counted"; "Season starts from first tuesday of 2027". A season is 13 weeks:
// twelve of racing and the off-season (week 13: no event, the next season's showroom batch, its media day and sponsor
// offers). 4 x 13 weeks = 364 days, so every season starts on a Tuesday.
export const CAREER = {
  epoch: Date.UTC(2027, 0, 5),        // Tuesday 5 January 2027, 00:00 UTC: Season 1 and its Rally 1 start (env CAREER_EPOCH)
  // The career opens before its first season starts (the user, 22 Dec 2026: "Set up already to run automatically from
  // january 1st 01:00 UTC"; 23 Dec: "seeding can already allocate on 1st of jan, so you get money etc according to the
  // seeding", the season itself from the 5th): from then the drivers are in their tiers with their start money, and the
  // shops and sponsors are open; no rally until the epoch. An hour after the Warm-Up closes: its last results are in and
  // paid first.
  opens: Date.UTC(2027, 0, 1, 1),
  weeks: 13, seasonDays: 91,
  racingWeeks: 12, offWeek: 13,       // week 13: the off-season
  rallies: 5,                         // a season's championship rallies (the last: the Season Finale)
  rallyWeeks: [1, 4, 7, 10, 12],      // the week each opens (on its Tuesday): weeks 3, 6 and 9 are the side events'
  rallyDays: [14, 14, 14, 14, 7],     // how long each is open: the Finale only its week
  startMoney: 25000,                  // a new car (14,000 to 20,000) and money for its repairs (docs/career.md)
  // rallies started in a season to be classified: none, everyone in a group is (the user, 14 Dec 2026: "whoever is not
  // active in the group gets 0. Remove requirement on attending 1 event")
  minRounds: 0,
  best: 4,                            // the best 4 of the 5 count
  // every finisher of a full group (30) scores, so every place is worth a fight (players' feedback, 15 Dec 2026: only the
  // top ten of 30 did): 60 for the win, 22 for P10, then one less a place, 1 for P30; a DNF 0. The Power Stage (each
  // tier's last stage): its ten fastest finishers, 10 to 1
  points: { table: [60, 50, 43, 38, 34, 31, 28, 26, 24, 22, ...Array.from({ length: 20 }, (_, i) => 20 - i)], finisher: 1 },
  power: [10, 9, 8, 7, 6, 5, 4, 3, 2, 1],
  // the Season Finale: one day (about half a tier's stages), its prize money x2, its points x1.5
  finale: { purse: 2, points: 1.5 },
};
// Rookie is one big group, hundreds of drivers in every rally (the user, 1 Jan 2027: "all rookies are in one group lets go. Adjust points so
// its nice"): 500 for the win, 400 for P11, then one less a place to 1 for P410, and 1 for every finisher after it; the Power Stage 50 to 5
export const ROOKIE_POINTS = { table: [500, 480, 460, 445, 435, 428, 422, 416, 410, 405, ...Array.from({ length: 400 }, (_, i) => 400 - i)], finisher: 1 };
export const ROOKIE_POWER = [50, 45, 40, 35, 30, 25, 20, 15, 10, 5];
/** A tier's points: {points: {table, finisher}, power}. */
export const pointsOfTier = (tierId) => (tierId === 'rookie' ? { points: ROOKIE_POINTS, power: ROOKIE_POWER } : { points: CAREER.points, power: CAREER.power });
/** The same at the Season Finale: x1.5, rounded. */
export const finaleOf = ({ points, power }) => ({ points: { ...points, table: points.table.map((x) => Math.round(x * CAREER.finale.points)) },
  power: power.map((x) => Math.round(x * CAREER.finale.points)) });
/** The Finale's points: the table and the Power Stage's x1.5, rounded (90-75-65-57-51-47-42-39-36-33, 30 for P11 to 2 for P30; 15-14-12-11-9-8-6-5-3-2). */
export const FINALE_POINTS = { table: CAREER.points.table.map((x) => Math.round(x * CAREER.finale.points)), finisher: 1 };
export const FINALE_POWER = CAREER.power.map((x) => Math.round(x * CAREER.finale.points));
export const isFinale = (no) => no === CAREER.rallies;
export const QUARTERS = ['Winter', 'Spring', 'Summer', 'Autumn'];

/** When the career opens: its tiers, money and shops; its first rally opens at the epoch. (An epoch of its own, env CAREER_EPOCH: at it.) */
export const opensAt = (epoch = CAREER.epoch) => (epoch === CAREER.epoch ? CAREER.opens : epoch);
/** The season `index` (0 = Winter 2027): {index, quarter (0-3), year, name, starts, opens, ends}. starts: its first
 *  Tuesday (the weeks and the rallies count from it); opens: when its drivers are dealt (the same, but for the first:
 *  opensAt). */
export function seasonByIndex(index, epoch = CAREER.epoch) {
  const starts = epoch + index * CAREER.seasonDays * DAY;
  return { index, quarter: ((index % 4) + 4) % 4, year: 2027 + Math.floor(index / 4), name: `${QUARTERS[((index % 4) + 4) % 4]} ${2027 + Math.floor(index / 4)}`,
    starts, opens: index === 0 ? opensAt(epoch) : starts, ends: starts + CAREER.seasonDays * DAY };
}
/** The season at time t, with its week (1-13) and the week's start and end. */
export function seasonAt(t, epoch = CAREER.epoch) {
  const early = t >= opensAt(epoch) && t < epoch;         // (the first season, open before its first Tuesday: its week 1)
  const index = early ? 0 : Math.floor((t - epoch) / (CAREER.seasonDays * DAY));
  const s = seasonByIndex(index, epoch);
  const week = early ? 1 : Math.min(CAREER.weeks, Math.floor((t - s.starts) / (7 * DAY)) + 1);
  return { ...s, week, weekStarts: week === 1 ? s.opens : s.starts + (week - 1) * 7 * DAY, weekEnds: s.starts + week * 7 * DAY };
}
/** A week's index since the epoch (the auction house's weekly lots); the days the career is open before it: week 0. */
export const weekIndex = (t, epoch = CAREER.epoch) => (t >= opensAt(epoch) && t < epoch ? 0 : Math.floor((t - epoch) / (7 * DAY)));
/** A season's rally `no` (1-5): when it opens (on its Tuesday) and closes (the Finale before the off-season). */
export function rallyWindow(s, no) {
  const opens = s.starts + (CAREER.rallyWeeks[no - 1] - 1) * 7 * DAY;
  return { opens, closes: Math.min(s.starts + CAREER.racingWeeks * 7 * DAY, opens + CAREER.rallyDays[no - 1] * DAY) };
}
/** The off-season of season s: week 13, from the Finale's close to the next season. */
export const offSeasonOf = (s) => ({ opens: s.starts + (CAREER.offWeek - 1) * 7 * DAY, closes: s.ends });
/** Is time t in season s's off-season? */
export const inOffSeason = (s, t) => t >= offSeasonOf(s).opens && t < s.ends;
/** The season deals are made for at time t: in the off-season, the next one (its sponsor and showroom batch); before the
 *  first season, the first. */
export const dealSeason = (s, t) => Math.max(0, inOffSeason(s, t) ? s.index + 1 : s.index);
/** The rally open at time t in season s (its no), or null (an off-week). */
export const rallyAt = (s, t) => {
  for (let no = 1; no <= CAREER.rallies; no++) { const w = rallyWindow(s, no); if (t >= w.opens && t < w.closes) return no; }
  return null;
};

// ------------------------------------------------------------------ side events

// The off weeks' side events (the user, 7 Dec 2026: "add some events in the calendar. Random test day. Or fan show (both
// can be single player). Or some sponsor event to get sponsors. Or a friendy custom multiplayer which 2 timeslots on
// satutday and sunday (but can only take part once ...). But they are not included in the championship standings but u
// get money"). Each off week (3, 6 and 9: no rally open) has one of the three single-player events, open all week, in
// an order drawn for the season; one of them has Weekend Warriors too: open from its Friday to its Sunday, single player
// as the others (it was a live Weekend Friendly at two set times until 15 Dec 2026).
// Every one is a career event: a historic car drawn for it (sideCars), Hardcore Mode with manual respawn on, its damage in and out, a DNF's truck paid;
// none counts in the standings (no season). pay: € × the tier's M.
// Each across countries, as the World Rally Series' Gravel Shakedown (the user, 21 Dec 2026: "i expected events similar to
// gravel shakedown, where you could have rallies with 4 stages, 2 here, 2 there, more experimental"; then, asked, all four
// and the three twists approved). legs: the countries in order, each its stages; a Service Park before each leg (park:
// false, none: the stages back to back). surface: a leg's country of that surface; shake: short, long, the short again.
export const SIDES = {
  test: { name: N_('Surface Test'), stages: 4, legs: [{ n: 2, surface: 'tarmac' }, { n: 2, surface: 'gravel' }],
    about: N_('Two stages on tarmac, a Service Park, then two on gravel. Paid for each stage you finish, with a bonus if the car comes back with little damage.'),
    pay: { stage: 350, clean: 600 } },
  fanshow: { name: N_('Night Show'), stages: 2, maxKm: 8, night: true, legs: [{ n: 1 }, { n: 1, park: false }],
    about: N_('Two short stages at night, one in each of two countries, back to back. A fee for taking part, and a prize for the three fastest drivers.'),
    pay: { appearance: 1100, crowd: [1200, 700, 400] } },
  sponsor: { name: N_('Sponsor Tour'), stages: 3, legs: [{ n: 1 }, { n: 1, park: false }, { n: 1, park: false }],
    about: N_('A road trip: one stage in each of three countries, with no Service Park on the way. Paid to finish, more if the car arrives with no part under 50 %.'),
    pay: { appearance: 1600, clean: 500, cleanLife: 50 } },
  // (the user, 15 Dec 2026: "Remove weekend friendly synced event. Just a weekend 2-3 day event": no live session, no
  // times to keep; days: open from that day of its week (0: its Tuesday) to that one, Friday 00:00 to Monday 00:00 UTC)
  weekend: { name: N_('Weekend Double'), stages: 4, days: [3, 6], legs: [{ n: 3, shake: true }, { n: 1, power: true }],
    about: N_('Open Friday to Sunday. In one country a short stage twice around a long one, then a Power Stage in another. Prize money for the fastest, and a bonus for the three fastest on the Power Stage.'),
    pay: { startMoney: 400, purse: 4000, split: [40, 25, 15, 10, 6, 4], power: [300, 200, 100] } },
};
// the countries by surface (a Surface Test's legs)
export const SURFACES = { tarmac: ['Monte Carlo', 'Alsace'], gravel: ['Wales', 'Greece'] };
// The twists, one a season on one of its side events (not the Night Show): its first leg's stages instead of the usual,
// in the same country.
export const TWISTS = {
  reverse: { name: N_('Reverse Run'), about: N_('The same road driven both ways.') },
  gamble: { name: N_('Weather Gamble'), about: N_('The same stage twice: dry, then turning wet on the way.') },
  dusk: { name: N_('Dawn to Dusk'), about: N_('The same stage at 07:00, 13:00 and 19:00.') },
};
/** A side event's legs as driven: its twist's first leg in place of the usual one. -> [{n, ...}] */
export const sideLegs = (x) => SIDES[x.kind].legs.map((l, i) => (i === 0 && x.twist ? { ...l, n: x.twist === 'dusk' ? 3 : 2, shake: false, twist: x.twist } : l));
/** How many stages a side event has. */
export const sideStageCount = (x) => sideLegs(x).reduce((a, l) => a + l.n, 0);
export const SIDE_KINDS = ['test', 'fanshow', 'sponsor'];
export const OFF_WEEKS = [3, 6, 9];
/** A season's side events (the same on every look): [{kind, week, opens, closes, places ([country...], a leg each),
 *  rally (the places, ' · ' between), twist (one event a season: TWISTS' key), sponsor (a Sponsor Tour's key)}] in
 *  calendar order; car (that tier's historic car for it: sideCars), cars (tier -> car). tierIndex: a Sponsor Tour's
 *  sponsor is one who looks at that tier (null: drawn from all, the season's plan). */
export function sideCalendar(s, ti = null) {
  const rand = seeded(`sides:${s.index}`);
  const order = shuffle(SIDE_KINDS, rand);
  const weekendWeek = OFF_WEEKS[Math.floor(rand() * OFF_WEEKS.length)];
  const rot = ROTATIONS[s.quarter];
  const out = [];
  OFF_WEEKS.forEach((week, i) => {
    const kind = order[i % order.length];
    const opens = s.starts + (week - 1) * 7 * DAY, closes = Math.min(s.ends, opens + 7 * DAY);
    const pick = shuffle(SPONSORS.filter((x) => ti == null || x.tier <= ti), seeded(`sides:${s.index}:${week}:sponsor`))[0];
    out.push({ kind, week, opens, closes, ...(kind === 'sponsor' ? { sponsor: pick.key } : {}) });
    if (week === weekendWeek) {
      const [d0, d1] = SIDES.weekend.days;
      out.push({ kind: 'weekend', week, opens: opens + d0 * DAY, closes: Math.min(s.ends, opens + d1 * DAY) });
    }
  });
  // the places (the user, 21 Dec 2026: "why 3 times sweden? Maybe try different countries, mix it up"; then each event
  // across countries): an event's legs each in another country; where it can be, none the country of the championship
  // rally just before or after it; across the season, each country as little as it can be (the least used first, in an
  // order drawn for the season, the same on every look). A Surface Test's legs: a tarmac country, then a gravel one.
  const order2 = shuffle(rot, seeded(`sides:${s.index}:places`));
  const used = new Map(rot.map((c) => [c, 0]));
  const nearOf = (week) => {
    const next = CAREER.rallyWeeks.findIndex((w) => w > week), last = next < 0 ? rot.length - 1 : next - 1;
    return new Set([rot[next < 0 ? rot.length - 1 : next], rot[Math.max(0, last)]]);
  };
  for (const x of out) {
    const near = nearOf(x.week), mine = [];
    for (const leg of SIDES[x.kind].legs) {
      const pool = order2.filter((c) => !mine.includes(c) && (!leg.surface || SURFACES[leg.surface].includes(c)));
      // (a neighbour's country weighs as one and a half uses: kept away from it, but never so far that a country sits
      // out the season; Winter 2036, weighed as ten, had no Sweden and no Wales at all)
      const score = (c) => (near.has(c) ? 1.5 : 0) + used.get(c);
      const c = [...pool].sort((a, b) => score(a) - score(b) || order2.indexOf(a) - order2.indexOf(b))[0];
      mine.push(c);
      used.set(c, used.get(c) + 1);
    }
    x.places = mine;
    x.rally = mine.join(' · ');
  }
  // the twist: one event a season (not the Night Show), drawn with it
  const tw = seeded(`sides:${s.index}:twist`);
  const can = out.filter((x) => x.kind !== 'fanshow');
  const on = can[Math.floor(tw() * can.length)];
  if (on) on.twist = Object.keys(TWISTS)[Math.floor(tw() * Object.keys(TWISTS).length)];
  // the car (each tier's own draw)
  const tiers = ti == null ? TIERS : [TIERS[ti]];
  const drawn = Object.fromEntries(tiers.map((t) => [t.id, sideCars(s, t.id, out.length)]));
  out.forEach((x, i) => { x.cars = Object.fromEntries(tiers.map((t) => [t.id, drawn[t.id][i]])); if (ti != null) x.car = x.cars[TIERS[ti].id]; });
  return out;
}
/** Each side event's historic car, drawn (the user, 22 Dec 2026: "For off week events, it should be different historic cars
 *  randomly - dont make it all the same. Its boring"): any historic car of the game, whatever the tier. A tier goes through
 *  all of them in an order of its own before one comes again, and never the same twice in a season. The same on every
 *  look. -> [car id...], in sideCalendar's order. */
export function sideCars(s, tierId, n) {
  const pool = HISTORIC.flatMap((h) => carsOfChamp(h.key)).map((c) => c.id);
  const deck = (k) => shuffle(pool, seeded(`sidecars:${tierId}:${k}`));
  const at = Math.max(0, s.index) * (OFF_WEEKS.length + 1), out = [];
  for (let i = 0; i < n; i++) {
    const k = Math.floor((at + i) / pool.length), j = (at + i) % pool.length;
    let car = deck(k)[j];
    if (out.includes(car)) car = [...deck(k)].reverse().find((c) => !out.includes(c));   // (two decks meeting in one season)
    out.push(car);
  }
  return out;
}
/** A side event's name: "Surface Test · Alsace · Wales", "Kestrel Fuels Tour · Sweden · Alsace · Greece". */
export const sideName = (x, slot = null) => [x.kind === 'sponsor' && sponsorOf(x.sponsor) ? `${sponsorOf(x.sponsor).name} Tour` : SIDES[x.kind].name,
  x.rally, ...(slot ? [slot.name] : [])].join(' · ');
/** What a side event pays a driver (€, before the tier's M is applied by sidePay's caller: here with it). f: {finished,
 *  stagesDone, minLife, pos (among the career finishers), finishers}. -> [{kind, amount, note}] */
export function sidePay(kind, tierId, f, purse = null) {
  const m = M(tierId), p = SIDES[kind].pay, out = [];
  const n = SIDES[kind].name;
  if (kind === 'test') {
    if (f.stagesDone) out.push({ kind: 'side', amount: p.stage * m * f.stagesDone, note: `${n}, ${f.stagesDone} stage${f.stagesDone === 1 ? '' : 's'}` });
    if (f.finished && (f.minLife == null || f.minLife >= 80)) out.push({ kind: 'side', amount: p.clean * m, note: `${n}, the car in one piece` });
  } else if (kind === 'fanshow' && f.finished) {
    out.push({ kind: 'side', amount: p.appearance * m, note: `${n} appearance` });
    if (f.pos && f.pos <= p.crowd.length) out.push({ kind: 'prize', amount: p.crowd[f.pos - 1] * m, note: `${n} P${f.pos}` });
  } else if (kind === 'sponsor' && f.finished) {
    out.push({ kind: 'side', amount: p.appearance * m, note: n });
    // (the sponsor's car back in one piece: no part under 50 % at the end of the trip)
    if (f.minLife == null || f.minLife >= p.cleanLife) out.push({ kind: 'side', amount: p.clean * m, note: `${n}, the car in one piece` });
  } else if (kind === 'weekend' && f.finished) {
    out.push({ kind: 'side', amount: p.startMoney * m, note: n });
    const share = f.pos && f.pos <= p.split.length ? p.split[f.pos - 1] : 0;
    if (share) out.push({ kind: 'prize', amount: Math.round((purse ?? p.purse * m) * share / 100), note: `${n} P${f.pos}` });
    // (the Power Stage, the last stage: its three fastest)
    if (f.powerPos && f.powerPos <= p.power.length) out.push({ kind: 'power', amount: p.power[f.powerPos - 1] * m, note: `${n}, Power Stage P${f.powerPos}` });
  }
  return out.filter((x) => x.amount > 0);
}

// ------------------------------------------------------------------ the preseason

// THE PRESEASON (the user, 21 Dec 2026: "prepare a preseason ... Its basiclally a practice for career ... Basically i
// slowly open career mode"): one rally before the first season, a field of every career driver (no tiers yet: the
// seeding is on the first season's start). 8 stages over three days, a country a day (PRESEASON.days), a Service Park
// before each day, the last stage its Power Stage, one superrally (CAREER_RULES). Everyone drives the
// same car, lent for it ("only loaned until the end of the event. Its not given"), its repairs and truck free. It pays:
// the finish, the top 100 of the rally and the top 20 of the Power Stage, each a step of €100 a place (P1 €10,000 to
// P100 €100; P1 €2,000 to P20 €100). Open until 1 January 2027, 00:00 UTC (the user: "extend it to 01.01.2027 UTC").
export const PRESEASON = {
  key: 'preseason:2027',
  name: 'New Year Warm-Up',
  // a day a country (the user, 21 Dec 2026, after a first plan of 16: "Do 8 only. Day 1: sweden (4) 30min servixepark /
  // Day 2: alsace (3) 90min service paek / Day 3: grece (1) power stage, longest one"; then "Do 60mins service park
  // after day 1 actually. Hardcore mode on": CAREER_RULES; then, asked: "60 then 90": after Sweden 60 minutes, after
  // Alsace, before the Power Stage, 90). zone: the Service Park before the day, the game's own kinds (client
  // rallyweekend.ZONES: Short 30, Long 90 minutes; null: the game's Default, 60): the repairs are free, so the app leaves
  // the park's time as it is. Before day 1 (a new car; the game makes one each day): the short one. longest: the
  // country's longest road.
  // roads: set by hand, not drawn (the user: "one sweden should be (ss1 and ss3) the same, but different conditions. So
  // like A to B, then B to C (through A) then A to B type thing", then "the same with Alsace"; picked from two layouts):
  // a road driven twice in other weather and light, the stage between on the same roads. By the game's stage id (the
  // names differ: "Alsace Sommet" on the live routes, "Sommet de Munster" in the game's menu)
  days: [
    { rally: 'Sweden', stages: 4, zone: 'short', roads: [
      { stageId: 'SwedenS1VargasenCut3Forward', weather: 'Clear', time: '09:30' },        // Vargåsvägen South
      { stageId: 'SwedenS1VargasenCut2Reverse', weather: 'LightCloud', time: '11:00' },   // Ransbysätter West
      { stageId: 'SwedenS1VargasenCut3Forward', weather: 'LightSnow', time: '14:00' },    // Vargåsvägen South again
      { stageId: 'SwedenS3FredriksbergCut2Forward', weather: 'HeavyCloud', time: '15:30' }] },   // Yxtjärnshöjden East
    { rally: 'Alsace', stages: 3, zone: null, roads: [
      { stageId: 'AlsaceS2MunsterShort2Forward', weather: 'Clear', time: '09:00' },       // Sommet
      { stageId: 'AlsaceS2MunsterFullReverse', weather: 'HeavyCloud', time: '12:30' },    // Descente
      { stageId: 'AlsaceS2MunsterShort2Forward', weather: 'HeavyRain', time: '18:00' }] },   // Sommet again
    { rally: 'Greece', stages: 1, zone: 'long', longest: true, roads: [
      { stageId: 'GreeceS3ElatiaFullReverse', weather: 'Clear', time: '14:00' }] },       // Zeli - Elatia, the longest
  ],
  car: 'Peugeot208Rally4',
  // (the user, 21 Dec 2026: "open from tomorrow 00:00 utc", then "Switch the rally to today actually": open on its day)
  opens: Date.UTC(2026, 11, 21),
  closes: Date.UTC(2027, 0, 1),
  pay: { finish: 5000, top: { first: 10000, places: 100, step: 100 }, power: { first: 2000, places: 20, step: 100 } },
  about: 'Eight stages over three days before Season 1: Sweden, Alsace, then the Power Stage in Greece. Everyone drives a Peugeot 208 Rally4 lent for it, repairs free.',
};
PRESEASON.rallies = PRESEASON.days.map((d) => d.rally);
export const PRESEASON_STAGES = PRESEASON.days.reduce((a, d) => a + d.stages, 0);
/** The preseason's prize for place `pos` of a table {first, places, step}: €first for P1, a step less a place. */
const ladderPay = (pos, t) => (pos >= 1 && pos <= t.places ? t.first - (pos - 1) * t.step : 0);
/** What the preseason pays a driver. f: {finished, pos (in the rally), powerPos (on its last stage)}. -> [{kind, amount, note}] */
export function preseasonPay(f) {
  if (!f.finished) return [];
  const p = PRESEASON.pay;
  return [{ kind: 'finish', amount: p.finish, note: `${PRESEASON.name}, finished` },
    { kind: 'prize', amount: ladderPay(f.pos, p.top), note: `${PRESEASON.name} P${f.pos}` },
    { kind: 'power', amount: ladderPay(f.powerPos, p.power), note: `Power Stage P${f.powerPos}` }].filter((x) => x.amount > 0);
}
/** Is the preseason still to come or open at time t? */
export const preseasonOpen = (t) => t < PRESEASON.closes;
// ------------------------------------------------------------------ the ladder

// Hardcore Mode everywhere, manual respawn on (the user, 2 Jan 2027: "change manual respawn to on", before Season 1; no
// respawns until then, the preseason's rally: careerpreseason.js): the game locks damage, wear, failures and penalties at Realistic (docs/hardcore-and-assists.md); a car that
// can't go on is retired (a DNF). The same for every tier: the tiers differ by their share of the route.
// superrally: a retirement may rejoin once, at the next Service Park or else at the Power Stage (a park of its own
// there), each stage missed counted as these minutes (the user, 14 Dec 2026; leagues.js eventStandings, superrallyAt)
export const CAREER_RULES = { penalty: 'realistic', respawn: true, damage: true, damageIntensity: 'realistic', wear: 'realistic',
  failures: 'realistic', hardcore: true, assists: 'any', superrally: 30 };
// stages: how much of the rally's route a tier drives (from SS1: Rookie day 1, Club and day 2's morning loop, National
// days 1 and 2, Continental and day 3's first loop, World all of it); licence: the tier's licence, whose medals pay
// the career (none is needed: the user, 14 Dec 2026, "doing licence as mandatory is a bit tough")
export const TIERS = [
  { id: 'rookie', name: 'Rookie', m: 1, licence: 'rookie', stages: 8, finaleStages: 4, rules: CAREER_RULES },
  { id: 'club', name: 'Club', m: 2, licence: 'club', stages: 12, finaleStages: 6, rules: CAREER_RULES },
  { id: 'national', name: 'National', m: 4, licence: 'national', stages: 16, finaleStages: 8, rules: CAREER_RULES },
  { id: 'continental', name: 'Continental', m: 8, licence: 'continental', stages: 18, finaleStages: 8, rules: CAREER_RULES },
  { id: 'world', name: 'World', m: 16, licence: 'world', stages: 20, finaleStages: 8, rules: CAREER_RULES },
];
export const tierOf = (id) => TIERS.find((t) => t.id === id) || null;
export const tierIndex = (id) => TIERS.findIndex((t) => t.id === id);

// One championship a tier, modern cars (the user, 14 Dec 2026: "I think the 2 classes thing is complicated. Why not just
// have 1 class ... And have historic events instead"): the historic cars are raced in the off weeks' side events
// (src/careersides.js), one drawn for each event (sideCars), the driver's own (bought, won) or borrowed for it.
export const CHAMPS = [
  { key: 'rookie-m', tier: 'rookie', name: 'Junior Rally Cup', classes: ['Rally4'] },
  { key: 'club-m', tier: 'club', name: 'Kit Car Cup', classes: ['K11'] },
  { key: 'national-m', tier: 'national', name: 'National Rally2', classes: ['Rally2/R5'] },
  { key: 'continental-m', tier: 'continental', name: 'Group A Masters', classes: ['A8 EVO2', 'A8 EVO3'] },
  { key: 'world-m', tier: 'world', name: 'World Rally Series', classes: ['WR EVO1', 'WR EVO2'] },
];
/** The historic classes, a tier each: what they cost, their runs and repairs, whose packs and auctions have them (no
 *  championship, no points; the side events draw from all of them: sideCars). */
export const HISTORIC = [
  { key: 'rookie-h', tier: 'rookie', name: 'Historic H3', classes: ['H3'] },
  { key: 'club-h', tier: 'club', name: 'Historic H2', classes: ['H2'] },
  { key: 'national-h', tier: 'national', name: 'Historic H1', classes: ['H1'] },
  { key: 'continental-h', tier: 'continental', name: 'Group B', classes: ['B2', 'B1'] },
  { key: 'world-h', tier: 'world', name: 'Group S', classes: ['S'] },
];
const ALL_CLASSES = [...CHAMPS, ...HISTORIC];
export const champOf = (key) => CHAMPS.find((c) => c.key === key) || null;
export const champsOfTier = (tier) => CHAMPS.filter((c) => c.tier === tier);
export const historicOf = (tier) => HISTORIC.find((c) => c.tier === tier) || null;
/** The championship one tier up or down, or null. */
export function champMoved(key, dir) {
  const c = champOf(key);
  const t = c && TIERS[tierIndex(c.tier) + dir];
  return t ? champsOfTier(t.id)[0].key : null;
}
export const carsOfChamp = (key) => { const c = champOf(key) || HISTORIC.find((x) => x.key === key); return c ? CARS.filter((x) => c.classes.includes(x.cls)) : []; };
/** A tier's cars, its championship's and its historic class's. */
export const carsOfTier = (tier) => ALL_CLASSES.filter((c) => c.tier === tier).flatMap((c) => carsOfChamp(c.key));
export const carFitsChamp = (carId, key) => carsOfChamp(key).some((c) => c.id === carId);
/** The championships a car is raced in (a used car's market, a team's makes). */
export const champsOfCar = (carId) => CHAMPS.filter((c) => carFitsChamp(carId, c.key)).map((c) => c.key);

// ------------------------------------------------------------------ the calendar

// Each season's five rallies in order (the last the Season Finale): every country the game has, once a season, the
// order changing with the season (Winter opens in Monte Carlo and Sweden, as the real calendar does)
export const ROTATIONS = [
  ['Monte Carlo', 'Sweden', 'Wales', 'Alsace', 'Greece'],
  ['Alsace', 'Greece', 'Sweden', 'Wales', 'Monte Carlo'],
  ['Greece', 'Wales', 'Sweden', 'Alsace', 'Monte Carlo'],
  ['Wales', 'Alsace', 'Greece', 'Sweden', 'Monte Carlo'],
];
export const rallyName = (no, rally) => (no === CAREER.rallies ? `Season Finale · ${rally}` : `Rally ${no} · ${rally}`);
const SNOW = ['LightSnow', 'HeavySnow', 'Blizzard'];
/** A stage's weather for a season's rally: the rally's own odds (conditions.js), no snow outside Winter but in Sweden. */
export function careerWeather(rally, quarter, rand = Math.random) {
  const odds = Object.entries(RALLY_WEATHER[rally] || RALLY_WEATHER.Alsace)
    .filter(([w]) => quarter === 0 || rally === 'Sweden' || !SNOW.includes(w));
  let r = rand() * odds.reduce((a, [, x]) => a + x, 0);
  for (const [w, x] of odds) { r -= x; if (r < 0) return w; }
  return odds[odds.length - 1][0];
}
/** A round's stage slots ([{day, service, time}], drawStages' template): n stages over `days` days (day 1 the longest),
 *  the first at 08:30, 55 minutes apart, a service park each morning and at midday (30 minutes more) on a day of 4 or
 *  more. */
export function slotsOf(n, days = 1) {
  const out = [];
  for (let d = 0; d < days; d++) {
    const k = Math.floor(n / days) + (d < n % days ? 1 : 0);
    let mins = 8 * 60 + 30;
    for (let i = 0; i < k; i++) {
      const midday = k >= 4 && i === Math.floor(k / 2);
      if (i) mins += 55 + (midday ? 30 : 0);
      out.push({ day: d + 1, service: i === 0 || midday, time: `${String(Math.floor(mins / 60)).padStart(2, '0')}:${String(mins % 60).padStart(2, '0')}` });
    }
  }
  return out;
}
// A rally's route (the World tier's whole of it): three days, each a loop of stages driven twice, morning and afternoon,
// a service park before each loop: day 1 and day 2 four stages a loop (8 a day), day 3 two (4), 20 stages in all from
// 10 roads. A rally with fewer roads (Wales: 8 ways through its forests) drives a few of them a third time.
export const ROUTE_LOOPS = [4, 4, 2];
/** The route's 20 slots: [{day, loop (0-2), pass (1, 2), at (the stage's place in its loop), service, time}]. */
export function routeSlots() {
  return ROUTE_LOOPS.flatMap((n, d) => slotsOf(2 * n, 1).map((x, k) => ({ ...x, day: d + 1, loop: d, pass: k < n ? 1 : 2, at: k % n })));
}
/** The route from `k` different stages (drawn, k <= 10): each loop's places [[stage index]...]: the first stages fill the
 *  loops in order; places left over take earlier loops' stages (a third run), never two of one loop the same. */
export function routeLoops(k) {
  const loops = [];
  let next = 0;
  const reuse = [];
  for (const n of ROUTE_LOOPS) {
    const loop = [];
    for (let i = 0; i < n; i++) {
      if (next < k) loop.push(next++);
      else {
        const pick = reuse.find((x) => !loop.includes(x)) ?? loops.flat().find((x) => !loop.includes(x));
        loop.push(pick);
        reuse.splice(reuse.indexOf(pick), 1);
        reuse.push(pick);
      }
    }
    loops.push(loop);
    if (!reuse.length) reuse.push(...loops.flat().filter((x, i, a) => a.indexOf(x) === i));
  }
  return loops;
}
/** A tier's stages of the route (from SS1); of the Finale's, with inale. */
export const stagesOfTier = (tierId, finale = false) => (tierOf(tierId) || TIERS[0])[finale ? 'finaleStages' : 'stages'];
// The Season Finale's route (the user, 14 Dec 2026: the last week a special event): one day, a loop of 4 roads driven
// twice, a Service Park before each pass (8 stages: an event's most in a day); each tier drives SS1 to its finaleStages
// (Rookie the first loop, Club 6, National and up all 8).
export const FINALE_LOOP = 4;
/** The Finale's 8 slots: [{day: 1, loop: 0, pass, at, service, time}]. */
export function finaleSlots() {
  return slotsOf(2 * FINALE_LOOP, 1).map((x, k) => ({ ...x, day: 1, loop: 0, pass: k < FINALE_LOOP ? 1 : 2, at: k % FINALE_LOOP }));
}

// ------------------------------------------------------------------ money

// (a rally: the tier's share of a 20-stage route, a few hundred km at World; the numbers × M, the tier's)
export const ECON = {
  finish: 1000,                                       // a rally finished: the sponsor's
  purse: 15000, finalePurse: CAREER.finale.purse,
  // % of the purse, P1 to P15: half a full group is paid (the user, 17 Dec 2026: "Balance the money"; it was the top nine,
  // so the midfield lived on the sponsor alone)
  split: [20, 14, 11, 9, 8, 7, 6, 5, 4, 4, 3, 3, 2, 2, 2],
  podium: [2000, 1000, 500],                          // ... and on top for the first three of a field of more than a group (prizePlace)
  fieldBase: 0.4, fieldPer: 0.04,                    // a purse × (0.4 + 0.04 a finisher), at most × 1 (15 finishers)
  recovery: 500,                                      // a DNF
  serviceMin: 50, serviceMaxMin: 60,                  // a minute of the game's mechanics; a park's most
  garagePoint: 8,                                     // a point of a part's life, × its weight
  // what share of the full price (x M) a tier pays for repairs and the truck: half in Rookie, rising a little a tier. Full
  // price from Club up made two crashes a season cost more than the midfield earns (17 Dec 2026)
  repairShare: { rookie: 0.5, club: 0.55, national: 0.6, continental: 0.65, world: 0.7 },
  patch: 40,                                          // the free patch-up: the life a part starts a rally with at least
                                                      // when its driver can't pay for it
  seasonPrizes: [15000, 9000, 6000, 4000, 2500], promotion: 10000,
  licence: 4000, goldLicence: 3000,                    // a licence earned (a medal on all its tests); gold on all of them
  // each licence test's medal, once (the user, 14 Dec 2026: "every test passed (with a medal) gets some kind of money"):
  // what each medal is worth in all; a better one later pays the difference. Medals won before the career started pay too
  // (the user, 17 Dec 2026: "Medals won before should also count!! To encourage using licence mode"). x licenceM, the
  // licence's own steps and not the tier's M: at x16 the World licence in gold paid a Rookie 244,000
  licenceMedals: { bronze: 150, silver: 300, gold: 550 },
  licenceM: { rookie: 1, club: 1.5, national: 2, continental: 2.5, world: 3 },
  // a historic car borrowed for the off weeks: dearer (the user, 14 Dec 2026: "you can borrow a car (expensive) or you
  // can use your own (encourages to buy more cars)"): a Rookie's Mini €1,400 an event, most of what the event pays (it was
  // 20 %, more than any of them pays: 17 Dec 2026)
  historicRentShare: 0.1,
  rentMax: 1400,                                      // x M: the most a borrowed car costs an event
};
/** A repair's parts in words ('Gearbox, Front lights'; more than four: 'all 18 parts'), from the game's own names. */
export const partName = (p) => (p === 'GearBox' ? 'Gearbox' : String(p).replace(/(?<=[a-z])(?=[A-Z])/g, ' ').replace(/(?<=.)([A-Z])/g, (c) => c.toLowerCase()));
export const partWords = (lines) => (lines.length > 4 ? `${lines.length} parts` : lines.map((l) => partName(l.part)).join(', '));
export const PART_WEIGHT = { engine: 3, gearbox: 2, turbo: 2, radiator: 1 };
export const partWeight = (part) => {
  const p = String(part).toLowerCase();
  const k = Object.keys(PART_WEIGHT).find((x) => p.includes(x));
  return k ? PART_WEIGHT[k] : 1;
};

export const PRICES = {
  // (the 208 Rally4, Modern Rookie's only car: 20,000, so a Modern start keeps 5,000 of the 25,000; it was 26,000)
  MiniCooperS1275: 14000, AlfaRomeoGTA1300: 16000, LanciaFulviaHF: 18000, Peugeot208Rally4: 20000,
  Fiat124Abarth: 34000, AlpineA110: 38000, Peugeot306IIMaxiKitCar: 52000,
  Fiat131Abarth: 62000, LanciaStratosHF: 78000, AudiQuattroGr4: 84000,
  VWPoloGTIR5: 95000, HyundaiI20NRally2: 110000, SkodaFabiaRSRally2: 115000,
  LanciaDeltaIntegraleEvo: 150000, SubaruImprezaS3: 160000, LanciaRally037Evo2: 220000, LanciaDeltaS4: 260000,
  Peugeot206: 380000, CitroenXsaraWRC: 440000, LanciaDeltaS4Evo2: 520000,
};
/** A car's rating, 1 to 99 (the number on its card: the user, 17 Dec 2026, cards as EA SPORTS FC's): what the car is, from its
 *  price (a new Mini 62, a 208 65, a Xsara WRC 94, a Delta S4 Evo2 95), less a quarter of the life its parts have lost. */
export function carRating(carId, condition = {}) {
  const p = PRICES[carId];
  if (!p) return 0;
  const lives = ['Engine', 'GearBox', 'Radiator'].map((k) => (typeof (condition || {})[k] === 'number' ? condition[k] : 100));
  const lost = 100 - lives.reduce((a, x) => a + x, 0) / lives.length;
  return Math.max(1, Math.min(99, Math.round(62 + 33 * Math.log(p / 14000) / Math.log(520000 / 14000) - lost / 4)));
}
export const MAKES = {
  MiniCooperS1275: 'Mini', AlfaRomeoGTA1300: 'Alfa Romeo', LanciaFulviaHF: 'Lancia', Peugeot208Rally4: 'Peugeot',
  Fiat124Abarth: 'Fiat', AlpineA110: 'Alpine', Peugeot306IIMaxiKitCar: 'Peugeot', Fiat131Abarth: 'Fiat',
  LanciaStratosHF: 'Lancia', AudiQuattroGr4: 'Audi', VWPoloGTIR5: 'Volkswagen', HyundaiI20NRally2: 'Hyundai',
  SkodaFabiaRSRally2: 'Škoda', LanciaDeltaIntegraleEvo: 'Lancia', SubaruImprezaS3: 'Subaru', LanciaRally037Evo2: 'Lancia',
  LanciaDeltaS4: 'Lancia', Peugeot206: 'Peugeot', CitroenXsaraWRC: 'Citroën', LanciaDeltaS4Evo2: 'Lancia',
};
export const makeOf = (car) => { const c = carByName(car) || CARS.find((x) => x.id === car); return c ? MAKES[c.id] || null : null; };

const M = (tierId) => (tierOf(tierId) || TIERS[0]).m;
/** What repairs and the truck cost a tier: its M, the tier's share of it (ECON.repairShare). */
export const repairM = (tierId) => M(tierId) * (ECON.repairShare[tierId] || ECON.repairShare.rookie);
export const serviceRate = (tierId) => Math.round(ECON.serviceMin * repairM(tierId));
export const recoveryOf = (tierId) => Math.round(ECON.recovery * repairM(tierId));
export const finishPay = (tierId) => ECON.finish * M(tierId);
/** A rally's purse: the tier's, the Finale's double, less for a small field. */
export function purseOf(tierId, finishers, finale = false) {
  const f = Math.min(1, ECON.fieldBase + ECON.fieldPer * Math.max(0, finishers));
  return Math.round(ECON.purse * M(tierId) * (finale ? ECON.finalePurse : 1) * f);
}
/** A licence's medals' multiplier (ECON.licenceM). */
export const licenceM = (licId) => ECON.licenceM[licId] || 1;
/** The place a prize goes by: in a field of more than a group (Rookie's), the place out of 30 that stands for it, so the best half of any
 *  field is paid, and the money a driver can win stays what it was in a group: P1 to P6 of 180 each earn a group's first prize. */
export const prizePlace = (pos, field) => (field > GROUPS.max ? Math.ceil(pos * GROUPS.max / field) : pos);
/** A rally's prize money for a place. field: its finishers (left out: a group's). */
export function prizeOf(pos, purse, field = 0) {
  const p = prizePlace(pos, field);
  return pos >= 1 && p <= ECON.split.length ? Math.round(purse * ECON.split[p - 1] / 100) + (field > GROUPS.max ? ECON.podium[pos - 1] || 0 : 0) : 0;
}

/** A garage bill: parts (names, or null: every part not new) of a car's condition ({part: life 0-100}) put back to new.
 *  tierId: the car's own tier (carTier), so a cheap tier's price never mends a dearer car. -> {lines: [{part, life, cost}],
 *  total} */
export function repairQuote(condition, parts, tierId) {
  const lines = Object.entries(condition || {})
    .filter(([p, life]) => typeof life === 'number' && life < 99.95 && (!parts || parts.includes(p)))
    .map(([part, life]) => ({ part, life: Math.round(life * 10) / 10,
      cost: Math.round((100 - Math.max(0, life)) * partWeight(part) * ECON.garagePoint * repairM(tierId)) }));
  return { lines, total: lines.reduce((a, l) => a + l.cost, 0) };
}
/** The free patch-up (nobody is kept out of a rally by a bill): the parts under ECON.patch, when the driver can't pay to
 *  mend them, brought up to it as a rally starts. priced: the bill as the driver pays it (their garage cards:
 *  careerperks.js). -> the condition then, or null (none needed). */
export function patchUp(condition, money, tierId, priced = (x) => x) {
  const low = Object.keys(condition || {}).filter((p) => typeof condition[p] === 'number' && condition[p] < ECON.patch);
  if (!low.length || money >= priced(repairQuote(condition, low, tierId).total)) return null;
  return { ...condition, ...Object.fromEntries(low.map((p) => [p, ECON.patch])) };
}
// ------------------------------------------------------------------ cars: the dealer and the auction house

// The user, 7 Dec 2026: "you can buy new cars at a saloon/dealer (some limited number produced) but used cars can be
// bought/sold at an auction house ... with potential auction price. When you sell/buy, it keeps the state of conditions,
// so could be broken heavily." A model's production run: a new batch each season, numbered (chassis 1 to the run).
// PRODUCTION: a championship's cars, by its tier (the user, 22 Dec 2026: "so people can comfortably buy", "for national do
// 50 of those cars each, for continental do 40, for world 20"). Rookie and Club race one model each: enough for them all
// (about 660 and 240 drivers, of 1,113 in the daily ranking). HISTORIC_PRODUCTION: the historic cars, by their price's
// tier; the off weeks' cars can be borrowed as well, so fewer do.
export const PRODUCTION = { rookie: 1000, club: 300, national: 50, continental: 40, world: 20 };
export const HISTORIC_PRODUCTION = { rookie: 200, club: 100, national: 50, continental: 30, world: 15 };
/** The lowest tier a car races in (its championship's or historic class's), or null. */
export const carTier = (carId) => {
  const ks = ALL_CLASSES.filter((c) => carsOfChamp(c.key).some((x) => x.id === carId)).map((c) => tierIndex(c.tier));
  return ks.length ? TIERS[Math.min(...ks)].id : null;
};
/** A model's run in a season (how many the dealer gets). */
export const runOf = (carId) => (CHAMPS.some((c) => carsOfChamp(c.key).some((x) => x.id === carId)) ? PRODUCTION : HISTORIC_PRODUCTION)[carTier(carId)] || 0;
/** What a historic car borrowed for an off week's event costs a tier's driver: ECON.historicRentShare of its price, at
 *  most ECON.rentMax x M (any car may be drawn: a Rookie in a Group S car pays a Rookie's price). tierId none: no most. */
export const rentPrice = (carId, tierId = null) => {
  const full = Math.round((PRICES[carId] || 0) * ECON.historicRentShare / 10) * 10;
  return tierId ? Math.min(full, ECON.rentMax * M(tierId)) : full;
};
/** The tier whose prices a car's repairs have: its own; a borrowed one's never above its driver's (drawn for them). */
export const repairTier = (car, tierId) => {
  const own = carTier(car.car);
  return car.source === 'rent' && tierIndex(tierId) >= 0 && tierIndex(tierId) < tierIndex(own) ? tierId : own;
};

export const AUCTION = {
  hours: [24, 48, 72],              // how long a lot is open
  snipeMs: 5 * 60000,               // a bid in the last 5 minutes: 5 minutes more
  commission: 0.05,                 // the house's, of the hammer price, paid by the seller
  houseShare: 0.6,                  // the house buys a car at once for 60 % of its guide price
  estimate: [0.85, 1.1],            // the estimate: the guide price × these
  opens: 0.5,                       // bids open at half the estimate's low end
  reserveMax: 2,                    // a seller's reserve: up to twice the estimate's high end
  listings: 3,                      // a driver's lots open at once
  lots: 3,                          // the house's lots each week, a tier (the only AI seller: no AI bidders)
};
const r100 = (x) => Math.max(0, Math.round(x / 100) * 100);
/** What a car is worth on the market: its new price, less its age (8 % off the dealer's lot, 2.5 % a rally, 40 % of
 *  new at least) and the garage bill to put it back to new; more for its story (a rally win 6 %, a podium 2 %, an
 *  ex-works car 15 %; 1.5× at most). A wreck is still worth its parts: 10 % of new. car: {car, condition, rounds,
 *  origin}; story: {wins, podiums}. */
export function guidePrice(car, story = {}) {
  const price = PRICES[car.car] || 0;
  if (!price) return 0;
  const age = Math.max(0.4, 0.92 - 0.025 * (car.rounds || 0));
  const bill = repairQuote(car.condition || {}, null, carTier(car.car) || 'rookie').total;
  const fame = Math.min(1.5, 1 + 0.06 * (story.wins || 0) + 0.02 * (story.podiums || 0) + (car.origin === 'works' ? 0.15 : 0));
  return r100(Math.max(price * 0.1, price * age - bill) * fame);
}
/** A lot's estimate and where its bids open: {lo, hi, start}. */
export function estimateOf(guide) {
  const lo = r100(guide * AUCTION.estimate[0]), hi = Math.max(lo + 100, r100(guide * AUCTION.estimate[1]));
  return { lo, hi, start: Math.max(100, r100(lo * AUCTION.opens)) };
}
/** The least a bid may raise the top one by. */
export const increment = (top) => (top < 10000 ? 250 : top < 50000 ? 500 : top < 200000 ? 1000 : 2500);
/** The house's lots of a week for a tier (the same if drawn again): [{car, condition, km, rounds, origin, batchBack
 *  (seasons old), hours}]. Some are wrecks; some ex-works. */
export function houseLots(wk, tierId) {
  const rand = seeded(`lots:${wk}:${tierId}`);
  const pool = [...new Set(carsOfTier(tierId).map((x) => x.id))];
  const out = [];
  for (let i = 0; i < AUCTION.lots && pool.length; i++) {
    const car = pool[Math.floor(rand() * pool.length)];
    const wreck = rand() < 0.3, works = rand() < 0.2;
    const life = (lo, hi) => Math.round(lo + (hi - lo) * rand());
    // (the parts the game was seen to use: docs/replays.md, licences.js broken)
    const condition = wreck
      ? { Engine: life(5, 45), GearBox: life(15, 60), Radiator: life(10, 70) }
      : { Engine: life(60, 97), GearBox: life(65, 98), Radiator: life(80, 100) };
    // (who the house had it from, its story on the lot: HOUSE_STORIES)
    const persona = works ? 'works' : wreck ? (rand() < 0.5 ? 'barn' : 'writeoff') : 'privateer';
    out.push({ car, condition, km: life(150, 2500), rounds: life(2, 14), origin: works ? 'works' : 'house', batchBack: 1 + Math.floor(rand() * 3),
      hours: AUCTION.hours[1 + Math.floor(rand() * 2)], persona });
  }
  return out;
}

/** The house's lots' stories (the only AI seller, the user, 14 Dec 2026: "some AI offers + human-made offers"). */
export const HOUSE_STORIES = { barn: 'barn find', writeoff: 'write-off', works: 'ex-works', privateer: 'private car' };

// ------------------------------------------------------------------ the store's packs

// The user, 17 Dec 2026: "introducing a notion of a store where players can buy packs. Bronze, silver or gold (with money
// euro). Each pack may contain some form of (broken potentially) random car, some repair discounts, some other discount,
// some better contract, you name it. Its for fun". Career euros only (never bought with real money, nor ACR Daily's
// credits), the odds shown on every pack. No limit on them, and no car needed first: a pack may be how a driver without the
// money for a car gets one (the user, 17 Dec 2026: "Why limit? One may not have enough money to buy a car. Or lets put much
// more money on packs, make them much more expensive"). The same for every tier, price, cards and odds (the user, 22 Dec
// 2026: "Opening packs shouldnt depend on what class you are in!"); on average a pack gives back less than it costs (test/careerpacks.test.mjs), so it is a gamble and never a way to make money.
// car: the chance that one of the cards is a car (gold: not always, the user, 22 Dec 2026); odds: the other cards' grades; sure: one card of this grade at least.
export const PACKS = [
  { key: 'bronze', name: 'Bronze', price: 5000, cards: 2, car: 0.15, odds: { common: 80, rare: 18, epic: 2 }, sure: null },
  { key: 'silver', name: 'Silver', price: 12000, cards: 3, car: 0.5, odds: { common: 54, rare: 40, epic: 6 }, sure: 'rare' },
  { key: 'gold', name: 'Gold', price: 25000, cards: 5, car: 0.75, odds: { common: 30, rare: 52, epic: 18 }, sure: null },
];
export const GRADES = ['common', 'rare', 'epic'];
// The cards. left: € it can save in all (garage, dealer), free minutes (service), or how many times it works (truck,
// borrow, contract); pct: how much it takes off, or adds. Each is used by itself, at the next bill or rally it is for.
export const CARDS = {
  common: [
    { kind: 'cash', amount: 1000 },
    { kind: 'garage', pct: 25, left: 800 },
    { kind: 'service', left: 30 },
    { kind: 'truck', left: 2 },
    { kind: 'dealer', pct: 5, left: 1500 },
    { kind: 'contract', pct: 25, left: 2 },
  ],
  rare: [
    { kind: 'cash', amount: 2500 },
    { kind: 'garage', pct: 50, left: 2000 },
    { kind: 'service', left: 60 },
    { kind: 'borrow', left: 2 },
    { kind: 'dealer', pct: 10, left: 4000 },
    { kind: 'contract', pct: 50, left: 2 },
  ],
  epic: [
    { kind: 'cash', amount: 7000 },
    { kind: 'garage', pct: 100, left: 4000 },
    { kind: 'dealer', pct: 20, left: 8000 },
    { kind: 'contract', pct: 100, left: 3 },
  ],
};
/** What one use of a card is worth at most, in €, whatever the driver's tier: a Service Park minute, a truck, a borrowed
 *  car's event, the sponsor's pay a contract's % is of. Rookie's own prices, so there each is all of it; without a most, a
 *  World driver (x 16) got a pack's price back three times over in trucks and sponsor money. */
export const CARD_WORTH = { service: serviceRate('rookie'), truck: recoveryOf('rookie'), borrow: ECON.rentMax,
  contract: ((p) => p.finish + p.target + p.rival)({ finish: finishPay('rookie'), target: 1000, rival: 750 }) };   // (the Fair offer's)
/** What a card (of the rules, a pack or a hand; service in minutes) can save or pay in all: {save, each}, or {} (cash, garage, dealer say it). */
export const worthOfCard = (c) => (!CARD_WORTH[c.kind] ? {} : ((each) => ({ each, save: Math.round(each * c.left) }))(
  c.kind === 'contract' ? Math.round(CARD_WORTH.contract * c.pct / 100) : CARD_WORTH[c.kind]));
// A pack's car: any car of the game (the user, 17 Dec 2026: "Cars from packs should either be used or new. Historic or
// modern. Random"): its tier by weights (Rookie to World, the same for every driver: a World car is 1 in 500), modern or historic evenly, then new or used: worn, a wreck, in good shape or ex-works.
export const PACK_CARS = {
  tier: [75, 20, 4, 0.8, 0.2],
  state: { new: 35, works: 4, good: 11, worn: 25, wreck: 25 },
  rounds: [4, 24],                                    // (a used one's rallies)
};

// ------------------------------------------------------------------ the sponsor

// One sponsor a season (the user, 15 Dec 2026: "I like rivals (beat this rival) and target (set by sponsors btw)"). A
// driver picks one of three offers for the season (the Fair one signs whoever starts a rally without picking). It pays
// the entries and the car's way to the rally, money for each finish, and a bonus for each of its two goals of a rally:
// the target (a place or better) and the rival (finish ahead of them). A goal missed costs nothing but its bonus.
// tier: the lowest tier a brand looks at.
export const SPONSORS = [
  { key: 'kestrel', name: 'Kestrel Fuels', color: '#E4572E', tier: 0 },
  { key: 'halden', name: 'Halden Insurance', color: '#2E86AB', tier: 0 },
  { key: 'nordlys', name: 'Nordlys Tyres', color: '#3BB273', tier: 0 },
  { key: 'bramble', name: 'Bramble Coffee', color: '#8C5E3C', tier: 0 },
  { key: 'ferrovia', name: 'Ferrovia Logistics', color: '#F2A541', tier: 1 },
  { key: 'copperline', name: 'Copperline Telecom', color: '#C46D3B', tier: 0 },
  { key: 'atlas', name: 'Atlas Brakes', color: '#6C757D', tier: 0 },
  { key: 'vireo', name: 'Vireo Energy', color: '#9BC53D', tier: 1 },
  { key: 'marlow', name: 'Marlow Watches', color: '#B8A44C', tier: 2 },
  { key: 'granite', name: 'Granite Bank', color: '#4A4E69', tier: 2 },
  { key: 'pinewood', name: 'Pinewood Outdoor', color: '#2D6A4F', tier: 0 },
  { key: 'riviera', name: 'Riviera Motors', color: '#D62246', tier: 0 },
  { key: 'northwind', name: 'Northwind Air', color: '#5FA8D3', tier: 1 },
];
export const sponsorOf = (key) => SPONSORS.find((s) => s.key === key) || null;
/** The brands a tier's drivers hear from (their tier's and below). */
export const brandsOfTier = (tierId) => SPONSORS.filter((s) => s.tier <= tierIndex(tierId));
// shift: the target against the place the driver's pace says, as a share of the field (+: easier); min: the best place it
// ever asks for; bonus: € × M when it is met
export const OFFERS = [
  { key: 'safe', name: 'Safe', shift: 0.15, min: 3, bonus: 500 },
  { key: 'fair', name: 'Fair', shift: 0, min: 2, bonus: 1000 },
  { key: 'bold', name: 'Bold', shift: -0.15, min: 1, bonus: 2000 },
];
/** What interview answers do to the sponsor's pay at the next rally, in % (src/careerpress.js): a bold one or a call-out, a
 *  careful one, and the most they can come to either way. */
export const PRESS = { bold: 20, careful: 5, max: 60 };
export const offerOf = (key) => OFFERS.find((o) => o.key === key) || OFFERS[1];
export const RIVAL_BONUS = 750;                       // € × M: the rival beaten
/** The target an offer sets: a place, from the one expected (1..field). */
export function targetOf(offerKey, expected, field) {
  const o = offerOf(offerKey), f = Math.max(1, field);
  const step = Math.sign(o.shift) * Math.max(1, Math.round(Math.abs(o.shift) * f));
  return Math.max(o.min, Math.min(f, expected + (o.shift ? step : 0)));
}
/** What an offer pays a tier: {finish, target, rival} in €. */
export const offerPay = (offerKey, tierId) => ({ finish: finishPay(tierId), target: offerOf(offerKey).bonus * M(tierId), rival: RIVAL_BONUS * M(tierId) });
/** A driver's three offers for a season (the same on every look): [{key (the brand's), name, color, offer}], Safe first. */
export function sponsorOffers(sid, seasonIndex, tierId) {
  return shuffle(brandsOfTier(tierId), seeded(`${sid}:${seasonIndex}:sponsors`)).slice(0, OFFERS.length)
    .map((s, i) => ({ key: s.key, name: s.name, color: s.color, offer: OFFERS[i].key }));
}
/** The place a driver's pace says in a field of `field`: their place by rating in the group of n (ties share it), and
 *  each of the season's results so far (shares of their fields, 0-1; a DNF left out), averaged. -> 1..field */
export function expectedPlace(ratings, mine, shares, field) {
  const better = ratings.filter((r) => r > mine).length, same = Math.max(1, ratings.filter((r) => r === mine).length);
  const all = [(better + (same + 1) / 2) / Math.max(1, ratings.length), ...shares];
  const share = all.reduce((a, x) => a + x, 0) / all.length;
  return Math.max(1, Math.min(Math.max(1, field), Math.round(share * field)));
}
/** A group's rivals: drivers strongest first [sid] -> Map sid -> their rival: pairs of neighbours, each the other's (an
 *  odd one out gets the driver just above). */
export function pairRivals(sids) {
  const out = new Map();
  for (let i = 0; i + 1 < sids.length; i += 2) { out.set(sids[i], sids[i + 1]); out.set(sids[i + 1], sids[i]); }
  if (sids.length % 2 && sids.length > 1) out.set(sids[sids.length - 1], sids[sids.length - 2]);
  return out;
}

// a small deterministic random (a driver's offers, a season's side events, a week's lots: the same on every look)
export function fnv(str) {
  let h = 0x811c9dc5;
  for (const ch of String(str)) { h ^= ch.codePointAt(0); h = Math.imul(h, 0x01000193) >>> 0; }
  return h >>> 0;
}
export function seeded(seed) {
  let a = typeof seed === 'number' ? seed >>> 0 : fnv(seed);
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const shuffle = (a, rand) => { const x = [...a]; for (let i = x.length - 1; i > 0; i--) { const j = Math.floor(rand() * (i + 1)); [x[i], x[j]] = [x[j], x[i]]; } return x; };

// ------------------------------------------------------------------ groups

// The pyramid (the user, 14 Dec 2026, for ~300 drivers: groups of 30, "regroup groups to 1,2,4,8, and rookies. But last
// 10 people get downgrades"): World 1 group, Continental 2, National 4, Club 8, Rookie everyone else. Each tier's drivers
// are dealt into its groups at each season's start by driver rating (the strongest to each group in turn, back and
// forth), so a tier's groups are as strong as each other; a driver joining mid-season goes into Rookie's smallest. Every
// group drives the same rallies on the same roads; points, prize money, promotion, targets and rivals are a group's.
//   up / down: how many of the tier go up / down at a season's end, shared out between its groups: every group's top 5
//   up and bottom 10 down (World none up; Rookie's top 80 of the tier up). With these the pyramid stays full: a group
//   of 30 loses 15 and gets 15 back, 5 from the group above (its 10 down shared between two) and 10 from the two below.
//   Everyone in a group is in its standings, a season not driven at 0 points (the user: "whoever is not active in the
//   group gets 0 ... Even if they dont take part at all, they will get degraded").
//   placesOf: the tier's places (Rookie: no end); empty ones are filled from the best of the tier below (career.js vacancyStmts).
export const GROUPS = { max: 30 };
export const PYRAMID = {
  world: { groups: 1, up: 0, down: 10 },
  continental: { groups: 2, up: 10, down: 20 },
  national: { groups: 4, up: 20, down: 40 },
  club: { groups: 8, up: 40, down: 80 },
  rookie: { groups: null, one: true, up: 80, down: 0 },             // (one: all of them together, however many; the user, 1 Jan 2027)
};
export const placesOf = (tierId) => (PYRAMID[tierId].groups ? PYRAMID[tierId].groups * GROUPS.max : Infinity);
/** How many groups a tier of n drivers is dealt into: groups of 30, at most the tier's (Rookie: as many as it takes). */
export const groupsFor = (n, tierId = 'rookie') => {
  if (PYRAMID[tierId] && PYRAMID[tierId].one) return 1;
  const k = Math.max(1, Math.ceil(n / GROUPS.max));
  return PYRAMID[tierId] && PYRAMID[tierId].groups ? Math.min(PYRAMID[tierId].groups, k) : k;
};
/** A tier's up or down shared out between its g groups: [per group] (the remainder to the first). */
export const shareOf = (total, g) => Array.from({ length: g }, (_, i) => Math.floor(total / g) + (i < total % g ? 1 : 0));
/** The money a career starts with in a tier (the cheapest championship car of the tier and €11,000 x M to run it;
 *  Rookie the plain start: the 208 and four rallies): a driver seeded higher as the career opens gets the difference. */
export const START_MONEY = { rookie: 25000, club: 74000, national: 139000, continental: 238000, world: 556000 };
/** A group's letter: 1 -> A, 26 -> Z, 27 -> AA (Rookie has as many groups as it takes). */
export const groupName = (g) => {
  let n = Math.max(1, g || 1), out = '';
  while (n > 0) { out = String.fromCharCode(65 + (n - 1) % 26) + out; n = Math.floor((n - 1) / 26); }
  return out;
};
/** sids strongest first -> Map sid -> group (1..n), dealt back and forth. */
export function dealGroups(sids, n = groupsFor(sids.length)) {
  const out = new Map();
  sids.forEach((sid, i) => {
    const lap = Math.floor(i / n), k = i % n;
    out.set(sid, (lap % 2 ? n - 1 - k : k) + 1);
  });
  return out;
}

// ------------------------------------------------------------------ promotion and relegation

/** A championship's season, ended: rows [{steamId, rank, rounds (started)}] in standings order; tierId. -> {classified
 *  (the drivers with CAREER.minRounds or more, in order), up: [steamIds], down: [steamIds]}. */
export function promotionOf(rows, tierId, nUp = null, nDown = null) {
  const ti = tierIndex(tierId);
  const classified = rows.filter((r) => r.rounds >= CAREER.minRounds);
  const n = classified.length;
  const u = ti < TIERS.length - 1 ? (nUp == null ? PYRAMID[tierId].up : nUp) : 0;
  const dn = ti > 0 ? Math.min(nDown == null ? PYRAMID[tierId].down : nDown, Math.max(0, n - u)) : 0;
  const up = classified.slice(0, u).map((r) => r.steamId);
  const down = dn ? classified.slice(n - dn).map((r) => r.steamId).filter((x) => !up.includes(x)) : [];
  return { classified, up, down };
}
