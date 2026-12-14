// CAREER's rules and numbers (docs/career.md), no database: the year (4 seasons of 13 weeks, five rallies each), the
// ladder (5 tiers, one championship each, like the world championship's classes on one event: every tier drives the
// same rally, the lower ones fewer of its stages; a pyramid of groups of 30), the money (what comes in, what goes
// out), the cars (the dealer's numbered production runs, prices, condition, the auction house's guide prices),
// sponsors, teams, jobs, reputation, promotion and relegation. src/career.js uses them with the database; the app gets
// the numbers it shows from GET /api/career.
//
// The user, 7 Dec 2026: "in the season there should be 5 main rallies (with points) ... Rookies it's 8 stages variant,
// club 12, national 16, continental 18 and world 20. So technically, everyone drives but some drive more, there are
// different cars. Imagine we want to make a realistic type career of WRC1, WRC2, WRC3" (the names stay our own).

import { CARS, carByName } from './cars.js';
import { RALLY_WEATHER } from './conditions.js';

const DAY = 86400000;
// ROAD TO PRO (the user, 14 Dec 2026): "Make it 12 weeks a season (last week is a special week event to get money as
// usual, and the delegation/relegation happens)"; then "It's 1-12 and 13 is free. So 1-2, 4-5, 7-8, 10-11 and 12. Only
// performance from best 4 out of 5 events is counted"; "Season starts from first tuesday of 2027". A season is 13 weeks:
// twelve of racing and the off-season (week 13: no event, the next season's showroom batch, its media day and sponsor
// pitches). 4 x 13 weeks = 364 days, so every season starts on a Tuesday.
export const CAREER = {
  epoch: Date.UTC(2027, 0, 5),        // Tuesday 5 January 2027, 00:00 UTC: Winter 2027 starts (env CAREER_EPOCH)
  weeks: 13, seasonDays: 91,
  racingWeeks: 12, offWeek: 13,       // week 13: the off-season
  rallies: 5,                         // a season's championship rallies (the last: the Season Finale)
  rallyWeeks: [1, 4, 7, 10, 12],      // the week each opens (on its Tuesday): weeks 3, 6 and 9 are the side events'
  rallyDays: [14, 14, 14, 14, 7],     // how long each is open: the Finale only its week
  startMoney: 25000,                  // a new Mini (14,000) and about four rallies' running costs (docs/career.md)
  // rallies started in a season to be classified: none, everyone in a group is (the user, 14 Dec 2026: "whoever is not
  // active in the group gets 0. Remove requirement on attending 1 event")
  minRounds: 0,
  best: 4,                            // the best 4 of the 5 count
  claimWeeks: 4,                      // (a promotion that waited for its licence before licences were dropped: taken in a season's first 4 weeks)
  // the world championship's: the top ten score, the Power Stage (each tier's last stage) 5-4-3-2-1
  points: { table: [25, 18, 15, 12, 10, 8, 6, 4, 2, 1], finisher: 0 }, power: [5, 4, 3, 2, 1],
  // the Season Finale: one day (about half a tier's stages), its entry x1.5, its prize money x2, its points x1.5
  finale: { entry: 1.5, purse: 2, points: 1.5 },
};
/** The Finale's points: the table and the Power Stage's x1.5, rounded (38-27-23-18-15-12-9-6-3-2; 8-6-5-3-2). */
export const FINALE_POINTS = { table: CAREER.points.table.map((x) => Math.round(x * CAREER.finale.points)), finisher: 0 };
export const FINALE_POWER = CAREER.power.map((x) => Math.round(x * CAREER.finale.points));
export const isFinale = (no) => no === CAREER.rallies;
export const QUARTERS = ['Winter', 'Spring', 'Summer', 'Autumn'];

/** The season `index` (0 = Winter 2027): {index, quarter (0-3), year, name, starts, ends}. */
export function seasonByIndex(index, epoch = CAREER.epoch) {
  const starts = epoch + index * CAREER.seasonDays * DAY;
  return { index, quarter: ((index % 4) + 4) % 4, year: 2027 + Math.floor(index / 4), name: `${QUARTERS[((index % 4) + 4) % 4]} ${2027 + Math.floor(index / 4)}`,
    starts, ends: starts + CAREER.seasonDays * DAY };
}
/** The season at time t, with its week (1-13) and the week's start and end. */
export function seasonAt(t, epoch = CAREER.epoch) {
  const index = Math.floor((t - epoch) / (CAREER.seasonDays * DAY));
  const s = seasonByIndex(index, epoch);
  const week = Math.min(CAREER.weeks, Math.floor((t - s.starts) / (7 * DAY)) + 1);
  return { ...s, week, weekStarts: s.starts + (week - 1) * 7 * DAY, weekEnds: s.starts + week * 7 * DAY };
}
/** A week's index since the epoch (the jobs' key). */
export const weekIndex = (t, epoch = CAREER.epoch) => Math.floor((t - epoch) / (7 * DAY));
/** A season's rally `no` (1-5): when it opens and closes (the Finale before the off-season). */
export function rallyWindow(s, no) {
  const opens = s.starts + (CAREER.rallyWeeks[no - 1] - 1) * 7 * DAY;
  return { opens, closes: Math.min(s.starts + CAREER.racingWeeks * 7 * DAY, opens + CAREER.rallyDays[no - 1] * DAY) };
}
/** The off-season of season s: week 13, from the Finale's close to the next season. */
export const offSeasonOf = (s) => ({ opens: s.starts + (CAREER.offWeek - 1) * 7 * DAY, closes: s.ends });
/** Is time t in season s's off-season? */
export const inOffSeason = (s, t) => t >= offSeasonOf(s).opens && t < s.ends;
/** The season deals are made for at time t: in the off-season, the next one (its sponsors, teams and showroom batch). */
export const dealSeason = (s, t) => (inOffSeason(s, t) ? s.index + 1 : s.index);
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
// an order drawn for the season; one of them has the weekend friendly too: a live session (one car at a time, as a
// championship's live round: src/customevents.js) on its Saturday and again on its Sunday, a driver in one of the two.
// Every one is a career event: the career car, Hardcore Mode with no respawn, its damage in and out, a DNF's truck paid;
// none counts in the standings (no season), none costs an entry, crew or premium. pay: € × the tier's M.
export const SIDES = {
  test: { name: 'Test Day', stages: 3, where: 'next',
    about: 'A team\'s test programme on the next rally\'s roads: paid by the stage you finish, and more for bringing the car back in one piece.',
    pay: { stage: 350, clean: 600 }, rep: 3 },
  fanshow: { name: 'Fan Show', stages: 2, where: 'last', maxKm: 14,
    about: 'Two short stages in front of the crowds: an appearance fee that grows with your reputation, and the fans\' prize for the three fastest career drivers.',
    pay: { appearance: 400, perRep: 10, appearanceMax: 1500, crowd: [1200, 700, 400] }, rep: 4 },
  sponsor: { name: 'Sponsor Day', stages: 3, where: 'any',
    about: 'A sponsor\'s guest day: finish it for its fee, and your next pitch to that sponsor gets 15 points more.',
    pay: { appearance: 500 }, rep: 3 },
  friendly: { name: 'Weekend Friendly', stages: 4, where: 'next', live: true,
    about: 'A live friendly, one car at a time, on Saturday and again on Sunday: register for one of the two. Prize money for the career drivers, no points.',
    pay: { startMoney: 400, purse: 4000, split: [40, 25, 15, 10, 6, 4] }, rep: 4,
    // (its two slots: the day from the week's start (0: its Tuesday), hour UTC; registration from the week's start)
    slots: [{ key: 'sat', name: 'Saturday', day: 4, hour: 18 }, { key: 'sun', name: 'Sunday', day: 5, hour: 14 }],
    timing: { firstMin: 3, turnS: 30, gapS: 30, breakMin: 3, maxDrivers: 40 } },
};
export const SIDE_KINDS = ['test', 'fanshow', 'sponsor'];
export const OFF_WEEKS = [3, 6, 9];
export const SIDE_DNF_REP = -2;
/** A season's side events (the same on every look): [{kind, week, opens, closes, rally, sponsor (a Sponsor Day's key),
 *  slots (the friendly's: [{key, name, starts}])}] in calendar order. tierIndex: a Sponsor Day's sponsor is one who
 *  looks at that tier (null: drawn from all, the season's plan). */
export function sideCalendar(s, ti = null) {
  const rand = seeded(`sides:${s.index}`);
  const order = shuffle(SIDE_KINDS, rand);
  const friendlyWeek = OFF_WEEKS[Math.floor(rand() * OFF_WEEKS.length)];
  const rot = ROTATIONS[s.quarter];
  const out = [];
  OFF_WEEKS.forEach((week, i) => {
    const kind = order[i % order.length];
    const opens = s.starts + (week - 1) * 7 * DAY, closes = Math.min(s.ends, opens + 7 * DAY);
    const next = CAREER.rallyWeeks.findIndex((w) => w > week), last = next < 0 ? rot.length - 1 : next - 1;
    const where = (k) => (SIDES[k].where === 'next' ? rot[next < 0 ? 0 : next] : SIDES[k].where === 'last' ? rot[Math.max(0, last)]
      : rot[fnv(`sides:${s.index}:${week}:${k}`) % rot.length]);
    const pick = shuffle(SPONSORS.filter((x) => ti == null || x.tier <= ti), seeded(`sides:${s.index}:${week}:sponsor`))[0];
    out.push({ kind, week, opens, closes, rally: where(kind), ...(kind === 'sponsor' ? { sponsor: pick.key } : {}) });
    if (week === friendlyWeek) {
      out.push({ kind: 'friendly', week, opens, closes, rally: where('friendly'),
        slots: SIDES.friendly.slots.map((x) => ({ key: x.key, name: x.name, starts: opens + x.day * DAY + x.hour * 3600000 })) });
    }
  });
  return out;
}
/** A side event's name: "Test Day · Wales", "Kestrel Fuels Day · Greece", "Weekend Friendly · Sweden · Saturday". */
export const sideName = (x, slot = null) => [x.kind === 'sponsor' && sponsorOf(x.sponsor) ? `${sponsorOf(x.sponsor).name} Day` : SIDES[x.kind].name,
  x.rally, ...(slot ? [slot.name] : [])].join(' · ');
/** What a side event pays a driver (€, before the tier's M is applied by sidePay's caller: here with it). f: {finished,
 *  stagesDone, minLife, pos (among the career finishers), finishers, rep}. -> [{kind, amount, note}] */
export function sidePay(kind, tierId, f, purse = null) {
  const m = M(tierId), p = SIDES[kind].pay, out = [];
  if (kind === 'test') {
    if (f.stagesDone) out.push({ kind: 'side', amount: p.stage * m * f.stagesDone, note: `Test Day, ${f.stagesDone} stage${f.stagesDone === 1 ? '' : 's'}` });
    if (f.finished && (f.minLife == null || f.minLife >= 80)) out.push({ kind: 'side', amount: p.clean * m, note: 'Test Day, the car in one piece' });
  } else if (kind === 'fanshow' && f.finished) {
    out.push({ kind: 'side', amount: Math.min(p.appearanceMax, p.appearance + p.perRep * Math.max(0, f.rep || 0)) * m, note: 'Fan Show appearance' });
    if (f.pos && f.pos <= p.crowd.length) out.push({ kind: 'prize', amount: p.crowd[f.pos - 1] * m, note: `Fan Show P${f.pos}` });
  } else if (kind === 'sponsor' && f.finished) {
    out.push({ kind: 'side', amount: p.appearance * m, note: 'Sponsor Day' });
  } else if (kind === 'friendly' && f.finished) {
    out.push({ kind: 'startmoney', amount: p.startMoney * m, note: 'Weekend Friendly' });
    const share = f.pos && f.pos <= p.split.length ? p.split[f.pos - 1] : 0;
    if (share) out.push({ kind: 'prize', amount: Math.round((purse ?? p.purse * m) * share / 100), note: `Weekend Friendly P${f.pos}` });
  }
  return out.filter((x) => x.amount > 0);
}
/** A side event's reputation: its own for finishing, a little less for a DNF. */
export const sideRep = (kind, f) => (f.finished ? SIDES[kind].rep + (f.pos === 1 && kind !== 'test' ? 2 : 0) : f.started ? SIDE_DNF_REP : 0);

// ------------------------------------------------------------------ the ladder

// Hardcore Mode everywhere, no respawn (the user, 7 Dec 2026: "for career mode throughout its hardcore mode and no
// respawns"): the game locks damage, wear, failures and penalties at Realistic (docs/hardcore-and-assists.md); a car that
// can't go on is retired (a DNF). The same for every tier: the tiers differ by their share of the route.
// superrally: a retirement may rejoin once, at the next Service Park or else at the Power Stage (a park of its own
// there), each stage missed counted as these minutes (the user, 14 Dec 2026; leagues.js eventStandings, superrallyAt)
export const CAREER_RULES = { penalty: 'realistic', respawn: false, damage: true, damageIntensity: 'realistic', wear: 'realistic',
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
// have 1 class ... And have historic events instead"): each tier's historic class (HISTORIC) is raced in its off-week
// side events (src/careersides.js), in a historic car of the driver's own (bought, won or rented).
export const CHAMPS = [
  { key: 'rookie-m', tier: 'rookie', name: 'Junior Rally Cup', classes: ['Rally4'] },
  { key: 'club-m', tier: 'club', name: 'Kit Car Cup', classes: ['K11'] },
  { key: 'national-m', tier: 'national', name: 'National Rally2', classes: ['Rally2/R5'] },
  { key: 'continental-m', tier: 'continental', name: 'Group A Masters', classes: ['A8 EVO2', 'A8 EVO3'] },
  { key: 'world-m', tier: 'world', name: 'World Rally Series', classes: ['WR EVO1', 'WR EVO2'] },
];
/** Each tier's historic class, for its off-week side events (no championship, no points). */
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
  entry: 1200, finaleEntry: CAREER.finale.entry, startMoney: 1000, purse: 15000, finalePurse: CAREER.finale.purse,
  split: [25, 18, 15, 12, 10, 8, 6, 4, 2],           // % of the purse, P1 to P9
  fieldBase: 0.4, fieldPer: 0.06,                    // a purse × (0.4 + 0.06 a finisher), at most × 1
  recovery: 500,                                      // a DNF
  serviceMin: 50, serviceMaxMin: 60,                  // a minute of the game's mechanics; a park's most
  garagePoint: 8,                                     // a point of a part's life, × its weight
  overdraft: 6000, interest: 0.04,                    // money below zero down to -6,000 × M; 4 % a week of it
  seasonPrizes: [15000, 9000, 6000, 4000, 2500], promotion: 10000,
  licence: 4000, goldLicence: 3000,                    // a licence earned (a medal on all its tests); gold on all of them
  // each licence test's medal, once (the user, 14 Dec 2026: "every test passed (with a medal) gets some kind of money"):
  // what each medal is worth in all; a better one later pays the difference. x the licence's tier's M
  licenceMedals: { bronze: 150, silver: 300, gold: 550 },
  rentShare: 0.1,                                     // a rented car: its price × this, each rally started
  // a historic car borrowed for the off weeks: dearer (the user, 14 Dec 2026: "you can borrow a car (expensive) or you
  // can use your own (encourages to buy more cars)"): a Rookie's Mini €2,800 an event, about what the event pays
  historicRentShare: 0.2,
};
export const CREWS = {
  privateer: { fee: 0, service: 1, garage: 1 },
  semipro: { fee: 500, service: 0.75, garage: 0.85 },
  works: { fee: 1200, service: 0.5, garage: 0.7 },
};
export const INSURANCE = { premium: 450, share: 0.75, excess: 150 };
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
export const MAKES = {
  MiniCooperS1275: 'Mini', AlfaRomeoGTA1300: 'Alfa Romeo', LanciaFulviaHF: 'Lancia', Peugeot208Rally4: 'Peugeot',
  Fiat124Abarth: 'Fiat', AlpineA110: 'Alpine', Peugeot306IIMaxiKitCar: 'Peugeot', Fiat131Abarth: 'Fiat',
  LanciaStratosHF: 'Lancia', AudiQuattroGr4: 'Audi', VWPoloGTIR5: 'Volkswagen', HyundaiI20NRally2: 'Hyundai',
  SkodaFabiaRSRally2: 'Škoda', LanciaDeltaIntegraleEvo: 'Lancia', SubaruImprezaS3: 'Subaru', LanciaRally037Evo2: 'Lancia',
  LanciaDeltaS4: 'Lancia', Peugeot206: 'Peugeot', CitroenXsaraWRC: 'Citroën', LanciaDeltaS4Evo2: 'Lancia',
};
export const makeOf = (car) => { const c = carByName(car) || CARS.find((x) => x.id === car); return c ? MAKES[c.id] || null : null; };

const M = (tierId) => (tierOf(tierId) || TIERS[0]).m;
export const entryFee = (tierId, finale = false) => Math.round(ECON.entry * M(tierId) * (finale ? ECON.finaleEntry : 1));
export const serviceRate = (tierId, crew = 'privateer') => Math.round(ECON.serviceMin * M(tierId) * (CREWS[crew] || CREWS.privateer).service);
export const overdraftOf = (tierId) => ECON.overdraft * M(tierId);
export const crewFee = (tierId, crew) => (CREWS[crew] || CREWS.privateer).fee * M(tierId);
export const premiumOf = (tierId) => INSURANCE.premium * M(tierId);
/** A rally's purse: the tier's, the Finale's half as much again, less for a small field. */
export function purseOf(tierId, finishers, finale = false) {
  const f = Math.min(1, ECON.fieldBase + ECON.fieldPer * Math.max(0, finishers));
  return Math.round(ECON.purse * M(tierId) * (finale ? ECON.finalePurse : 1) * f);
}
export const prizeOf = (pos, purse) => (pos >= 1 && pos <= ECON.split.length ? Math.round(purse * ECON.split[pos - 1] / 100) : 0);

/** A garage bill: parts (names, or null: every part not new) of a car's condition ({part: life 0-100}) put back to new.
 *  -> {lines: [{part, life, cost}], gross (the work), crew (the crew's discount), insurer (what the insurance pays),
 *  total (the driver's)} */
export function repairQuote(condition, parts, tierId, crew = 'privateer', insured = false) {
  const lines = Object.entries(condition || {})
    .filter(([p, life]) => typeof life === 'number' && life < 99.95 && (!parts || parts.includes(p)))
    .map(([part, life]) => ({ part, life: Math.round(life * 10) / 10,
      cost: Math.round((100 - Math.max(0, life)) * partWeight(part) * ECON.garagePoint * M(tierId)) }));
  const gross = lines.reduce((a, l) => a + l.cost, 0);
  const afterCrew = Math.round(gross * (CREWS[crew] || CREWS.privateer).garage);
  const excess = INSURANCE.excess * M(tierId);
  const insurer = insured && afterCrew > excess ? Math.round((afterCrew - excess) * INSURANCE.share) : 0;
  return { lines, gross, crew: gross - afterCrew, insurer, total: afterCrew - insurer };
}
// ------------------------------------------------------------------ cars: the dealer and the auction house

// The user, 7 Dec 2026: "you can buy new cars at a saloon/dealer (some limited number produced) but used cars can be
// bought/sold at an auction house ... with potential auction price. When you sell/buy, it keeps the state of conditions,
// so could be broken heavily." A model's production run: a new batch each season, numbered (chassis 1 to the run),
// smaller the higher the car races (its lowest tier).
export const PRODUCTION = { rookie: 40, club: 30, national: 20, continental: 12, world: 8 };
/** The lowest tier a car races in (its championship's or historic class's), or null. */
export const carTier = (carId) => {
  const ks = ALL_CLASSES.filter((c) => carsOfChamp(c.key).some((x) => x.id === carId)).map((c) => tierIndex(c.tier));
  return ks.length ? TIERS[Math.min(...ks)].id : null;
};
/** A model's run in a season (how many the dealer gets). */
export const runOf = (carId) => PRODUCTION[carTier(carId)] || 0;
/** A car's rent each event started: 10 % of its price, a historic car (the off weeks' classes) 20 %. */
export const rentPrice = (carId) => Math.round((PRICES[carId] || 0)
  * (HISTORIC.some((h) => carsOfChamp(h.key).some((x) => x.id === carId)) ? ECON.historicRentShare : ECON.rentShare) / 10) * 10;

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
  const bill = repairQuote(car.condition || {}, null, carTier(car.car) || 'rookie').gross;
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
export const HOUSE_STORIES = { barn: 'a barn find', writeoff: 'an insurance write-off', works: 'ex-works', privateer: 'a retired privateer\'s' };

// ------------------------------------------------------------------ sponsors

// obj: what each rally pays for (objectiveUnits); goal: the season's five rallies' (goalMet); retainer, bonus, goalBonus: € × M;
// tier: the lowest tier they look at; rep: the reputation they want
export const SPONSORS = [
  { key: 'kestrel', name: 'Kestrel Fuels', color: '#E4572E', obj: 'top5', goal: { kind: 'champ', n: 3 }, retainer: 750, bonus: 1250, goalBonus: 4000, tier: 0, rep: 0 },
  { key: 'halden', name: 'Halden Insurance', color: '#2E86AB', obj: 'clean80', goal: { kind: 'noDnf', n: 4 }, retainer: 625, bonus: 1500, goalBonus: 3000, tier: 0, rep: 0 },
  { key: 'nordlys', name: 'Nordlys Tyres', color: '#3BB273', obj: 'loose3', goal: { kind: 'count', n: 2 }, retainer: 500, bonus: 2250, goalBonus: 4000, tier: 0, rep: 10 },
  { key: 'bramble', name: 'Bramble Coffee', color: '#8C5E3C', obj: 'finish', goal: { kind: 'count', n: 5 }, retainer: 875, bonus: 625, goalBonus: 2500, tier: 0, rep: 0 },
  { key: 'ferrovia', name: 'Ferrovia Logistics', color: '#F2A541', obj: 'stageWins', goal: { kind: 'count', n: 8 }, retainer: 625, bonus: 1000, goalBonus: 5000, tier: 1, rep: 20 },
  { key: 'copperline', name: 'Copperline Telecom', color: '#C46D3B', obj: 'better', goal: { kind: 'lastSeason' }, retainer: 750, bonus: 1750, goalBonus: 3000, tier: 0, rep: 0 },
  { key: 'atlas', name: 'Atlas Brakes', color: '#6C757D', obj: 'noPenalty', goal: { kind: 'count', n: 4 }, retainer: 625, bonus: 1000, goalBonus: 2000, tier: 0, rep: 0 },
  { key: 'vireo', name: 'Vireo Energy', color: '#9BC53D', obj: 'power3', goal: { kind: 'count', n: 3 }, retainer: 625, bonus: 2000, goalBonus: 3000, tier: 1, rep: 15 },
  { key: 'marlow', name: 'Marlow Watches', color: '#B8A44C', obj: 'within5', goal: { kind: 'count', n: 3 }, retainer: 750, bonus: 2250, goalBonus: 4000, tier: 2, rep: 40 },
  { key: 'granite', name: 'Granite Bank', color: '#4A4E69', obj: 'none', goal: { kind: 'champ', n: 3 }, retainer: 1750, bonus: 0, goalBonus: 8000, tier: 2, rep: 60 },
  { key: 'pinewood', name: 'Pinewood Outdoor', color: '#2D6A4F', obj: 'gravel5', goal: { kind: 'count', n: 2 }, retainer: 625, bonus: 1750, goalBonus: 3000, tier: 0, rep: 5 },
  { key: 'riviera', name: 'Riviera Motors', color: '#D62246', obj: 'tarmac5', goal: { kind: 'count', n: 2 }, retainer: 625, bonus: 1750, goalBonus: 3000, tier: 0, rep: 5 },
  { key: 'northwind', name: 'Northwind Air', color: '#5FA8D3', obj: 'rival', goal: { kind: 'count', n: 3 }, retainer: 625, bonus: 2000, goalBonus: 3500, tier: 1, rep: 15 },
];
// the image trait each brand looks for (interviews: src/careerpress.js)
const WANTS = { kestrel: 'showman', copperline: 'showman', riviera: 'showman', northwind: 'showman', halden: 'professional',
  atlas: 'professional', ferrovia: 'professional', marlow: 'professional', granite: 'professional', bramble: 'fans',
  nordlys: 'fans', pinewood: 'fans', vireo: 'fans' };
for (const s of SPONSORS) s.wants = WANTS[s.key];
export const OBJECTIVES = {
  top5: 'Finish in the top 5', clean80: 'Finish with no part under 80 %', loose3: 'Top 3 on snow or gravel',
  finish: 'Finish the rally', stageWins: 'Win stages (each, 3 at most)', better: 'Beat your last result',
  noPenalty: 'Finish without a penalty', power3: 'Top 3 on the Power Stage', within5: 'Finish within 5 % of the winner',
  none: 'Just race: a big retainer', gravel5: 'Top 5 on gravel', tarmac5: 'Top 5 on tarmac',
  rival: 'Beat your rival (the driver just above you as the rally opened)',
  podium: 'A podium', stageWin: 'Win a stage', beatMake: 'Beat the best car of another make',
};
export const SLOTS = { rookie: 1, club: 2, national: 2, continental: 3, world: 3 };
export const sponsorOf = (key) => SPONSORS.find((s) => s.key === key) || null;

/** How many times a round's facts met an objective (0 or 1; stage wins up to 3). f = {finished, dnf, pos, finishers,
 *  stageWins, powerPos, penaltyMs, minLife, gapPct, surface, prevPos, rivalBeaten, makeBeaten}. */
export function objectiveUnits(obj, f) {
  if (!f || !f.finished) return 0;
  const top = (n) => (f.pos != null && f.pos <= n ? 1 : 0);
  switch (obj) {
    case 'top5': return top(5);
    case 'clean80': return f.minLife == null || f.minLife >= 80 ? 1 : 0;
    case 'loose3': return f.surface === 'Gravel' || f.surface === 'Snow' ? top(3) : 0;
    case 'finish': return 1;
    case 'stageWins': return Math.min(3, f.stageWins || 0);
    case 'better': return f.prevPos != null && f.pos != null && f.pos < f.prevPos ? 1 : 0;
    case 'noPenalty': return f.penaltyMs ? 0 : 1;
    case 'power3': return f.powerPos != null && f.powerPos <= 3 ? 1 : 0;
    case 'within5': return f.gapPct != null && f.gapPct <= 5 ? 1 : 0;
    case 'gravel5': return f.surface === 'Gravel' ? top(5) : 0;
    case 'tarmac5': return f.surface === 'Tarmac' ? top(5) : 0;
    case 'rival': return f.rivalBeaten ? 1 : 0;
    case 'podium': return top(3);
    case 'stageWin': return f.stageWins ? 1 : 0;
    case 'beatMake': return f.makeBeaten ? 1 : 0;
    default: return 0;
  }
}
/** A sponsor's season goal met? s: {final (the championship position, or null), finishers (rounds finished), dnfs,
 *  rounds (started), units (the objective's count over the season), lastSeason (last season's position, or null)}. */
export function goalMet(goal, s) {
  if (!goal) return false;
  if (goal.kind === 'champ') return s.final != null && s.final <= goal.n;
  if (goal.kind === 'noDnf') return s.rounds >= goal.n && !s.dnfs;
  if (goal.kind === 'count') return (s.units || 0) >= goal.n;
  if (goal.kind === 'lastSeason') return s.final != null && s.lastSeason != null && s.final < s.lastSeason;
  return false;
}

// a small deterministic random (the offers and jobs of a driver, a season, a week: the same on every look)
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

/** A sponsor's terms for a tier: {retainer, bonus, goalBonus} in €; the retainer x0.8 to x1.2 by the image's fit (0-100,
 *  null: x1). */
export function sponsorTerms(s, tierId, fit = null) {
  const f = fit == null ? 1 : MARKET.payLow + (MARKET.payHigh - MARKET.payLow) * Math.max(0, Math.min(100, fit)) / 100;
  return { retainer: Math.round(s.retainer * M(tierId) * f / 5) * 5, bonus: s.bonus * M(tierId), goalBonus: s.goalBonus * M(tierId) };
}

// The sponsor market (the user, 14 Dec 2026: "Design how you attract sponsors. Is everyone given a sponsor? Do you have to
// fight for it with other drivers online?", then their pick: a backer for everyone, the brands' seats fought for). Every
// driver has a backer (no slot, no objective). The brands have a few seats in each championship group; in a pitch
// window drivers pitch to up to 3 of them, in their order; at the close each brand takes the best pitches for its free
// seats (results, reputation, the image it wants), as a stable match (src/careermarket.js). Two windows a season: the
// off-season (week 13, for the whole next season) and week 6 (the seats still free, for the rest of the season).
export const BACKER = { retainer: 300 };              // € x M each championship rally started
export const MARKET = {
  seats: { rookie: 2, club: 3, national: 3, continental: 4, world: 4 },   // each brand's seats in a group
  pitches: 3,                                        // brands a driver pitches to in a window
  weights: { results: 0.4, rep: 0.3, fit: 0.3 },     // a pitch's score (0-100)
  sponsorDay: 15,                                    // a Sponsor Day finished this season: its host's pitch +15
  midWeek: 6,                                        // the mid-season window's week (closes as week 7 starts)
  payLow: 0.8, payHigh: 1.2,                         // the retainer by the image's fit
  dropMisses: 3, dropFit: 30,                        // a warning, then the contract ends: its objective missed 3 rallies running, or its trait under 30
};
/** The pitch window open at t: {season (the contracts'), win (0: pre-season, 1: mid-season), opens, closes} or null. The
 *  first season's pre-season window is open from the career's start (epoch - 13 weeks) to its first day. */
export function pitchWindow(t, epoch = CAREER.epoch) {
  if (t < epoch) return { season: 0, win: 0, opens: epoch - CAREER.seasonDays * DAY, closes: epoch };
  const s = seasonAt(t, epoch);
  const off = offSeasonOf(s);
  if (t >= off.opens && t < off.closes) return { season: s.index + 1, win: 0, opens: off.opens, closes: off.closes };
  const mo = s.starts + (MARKET.midWeek - 1) * 7 * DAY;
  if (t >= mo && t < mo + 7 * DAY) return { season: s.index, win: 1, opens: mo, closes: mo + 7 * DAY };
  return null;
}
/** The next pitch window after t (for the calendar and the app's "opens in"). */
export function nextPitchWindow(t, epoch = CAREER.epoch) {
  for (let d = 0; d < 120; d++) { const w = pitchWindow(t + d * DAY, epoch); if (w) return w; }
  return null;
}
/** A pitch's score (0-100): results (100 the top of a group, 0 its last; 50 with none), reputation (to 100), the image's
 *  fit; a Sponsor Day's bonus. */
export function pitchScore({ pos = null, field = 0, rep = 0, fit = 50, sponsorDay = false }) {
  const results = pos != null && field > 1 ? 100 * (1 - (pos - 1) / (field - 1)) : pos != null ? 100 : 50;
  const w = MARKET.weights;
  return Math.round(w.results * results + w.rep * Math.min(100, Math.max(0, rep)) + w.fit * fit + (sponsorDay ? MARKET.sponsorDay : 0));
}
/** Seats a brand has in a group. */
export const seatsOf = (tierId) => MARKET.seats[tierId] || 2;
/** The brands a tier's drivers may pitch to (their tier's and below), reputation aside. */
export const brandsOfTier = (tierId) => SPONSORS.filter((s) => s.tier <= tierIndex(tierId));
/** The stable match of a group's pitches: pitches [{sid, brand, pref (1 first), score}], seats Map brand -> free seats,
 *  slots Map sid -> free sponsor slots. Drivers ask in their order; each brand keeps its best pitches for its seats,
 *  turning the rest away (they ask their next); repeated for a driver's further slots. -> [{sid, brand, score}] */
export function matchPitches(pitches, seats, slots) {
  const won = [];
  const left = new Map([...seats]);
  let todo = pitches.filter((p) => (slots.get(p.sid) || 0) > 0);
  const slotsLeft = new Map([...slots]);
  for (let round = 0; round < 3 && todo.length; round++) {
    const prefs = new Map();
    for (const p of [...todo].sort((a, b) => a.pref - b.pref)) {
      if (!prefs.has(p.sid)) prefs.set(p.sid, []);
      prefs.get(p.sid).push(p);
    }
    const next = new Map([...prefs.keys()].map((s) => [s, 0]));
    const held = new Map();                          // brand -> [pitch]
    let free = [...prefs.keys()];
    while (free.length) {
      const sid = free.shift();
      const list = prefs.get(sid), i = next.get(sid);
      if (i >= list.length) continue;
      next.set(sid, i + 1);
      const p = list[i], cap = left.get(p.brand) || 0;
      if (!cap) { free.push(sid); continue; }
      const h = [...(held.get(p.brand) || []), p].sort((a, b) => b.score - a.score || a.pref - b.pref || (a.sid < b.sid ? -1 : 1));
      held.set(p.brand, h.slice(0, cap));
      for (const out of h.slice(cap)) free.push(out.sid);
    }
    const got = [...held.values()].flat();
    for (const p of got) {
      won.push({ sid: p.sid, brand: p.brand, score: p.score });
      left.set(p.brand, (left.get(p.brand) || 0) - 1);
      slotsLeft.set(p.sid, (slotsLeft.get(p.sid) || 0) - 1);
    }
    const gotKey = new Set(got.map((p) => `${p.sid}:${p.brand}`));
    todo = todo.filter((p) => !gotKey.has(`${p.sid}:${p.brand}`) && (slotsLeft.get(p.sid) || 0) > 0
      && !won.some((w) => w.sid === p.sid && w.brand === p.brand));
    if (!got.length) break;
  }
  return won;
}

// ------------------------------------------------------------------ image and interviews

// The user, 14 Dec 2026: "design that how you answer in interviews (multiple choice questions) affect the sponsors,
// similar as in F1"; then: after each championship rally and a pre-season media day, the answers public quotes. Three
// traits, 0-100, from 50; each answer moves one or two (src/careerpress.js QUESTIONS); a week drifts each back toward 50 by 1.
export const TRAITS = ['showman', 'professional', 'fans'];
export const TRAIT_NAMES = { showman: 'Showman', professional: 'Professional', fans: 'Fan favourite' };
export const IMAGE = { start: 50, min: 0, max: 100, drift: 1, noComment: { fans: -2 } };
/** A driver's image from their row: {showman, professional, fans}. */
export const imageOf = (d) => Object.fromEntries(TRAITS.map((k) => [k, d && typeof d[k] === 'number' ? d[k] : IMAGE.start]));
/** A brand's fit with an image (the trait it wants). */
export const fitOf = (sponsor, image) => (sponsor && sponsor.wants ? image[sponsor.wants] : IMAGE.start);
/** An image moved by an answer's effects ({trait: +n}), each trait kept 0-100. */
export const moveImage = (image, fx) => Object.fromEntries(TRAITS.map((k) => [k, Math.max(IMAGE.min, Math.min(IMAGE.max, image[k] + (fx && fx[k] || 0)))]));

// ------------------------------------------------------------------ groups

// The pyramid (the user, 14 Dec 2026, for ~300 drivers: groups of 30, "regroup groups to 1,2,4,8, and rookies. But last
// 10 people get downgrades"): World 1 group, Continental 2, National 4, Club 8, Rookie everyone else. Each tier's drivers
// are dealt into its groups at each season's start by driver rating (the strongest to each group in turn, back and
// forth), so a tier's groups are as strong as each other; a driver joining mid-season goes into Rookie's smallest. Every
// group drives the same rallies on the same roads; points, prize money, promotion and sponsor seats are a group's.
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
  rookie: { groups: null, up: 80, down: 0 },
};
export const placesOf = (tierId) => (PYRAMID[tierId].groups ? PYRAMID[tierId].groups * GROUPS.max : Infinity);
/** How many groups a tier of n drivers is dealt into: groups of 30, at most the tier's (Rookie: as many as it takes). */
export const groupsFor = (n, tierId = 'rookie') => {
  const k = Math.max(1, Math.ceil(n / GROUPS.max));
  return PYRAMID[tierId] && PYRAMID[tierId].groups ? Math.min(PYRAMID[tierId].groups, k) : k;
};
/** A tier's up or down shared out between its g groups: [per group] (the remainder to the first). */
export const shareOf = (total, g) => Array.from({ length: g }, (_, i) => Math.floor(total / g) + (i < total % g ? 1 : 0));
/** The money a career starts with in a tier (the cheapest championship car of the tier and €11,000 x M to run it;
 *  Rookie the plain start: the 208 and four rallies): a driver seeded higher as the career opens gets the difference. */
export const START_MONEY = { rookie: 25000, club: 74000, national: 139000, continental: 238000, world: 556000 };
export const groupName = (g) => String.fromCharCode(64 + Math.max(1, g || 1));   // 1 -> A
/** sids strongest first -> Map sid -> group (1..n), dealt back and forth. */
export function dealGroups(sids, n = groupsFor(sids.length)) {
  const out = new Map();
  sids.forEach((sid, i) => {
    const lap = Math.floor(i / n), k = i % n;
    out.set(sid, (lap % 2 ? n - 1 - k : k) + 1);
  });
  return out;
}

// ------------------------------------------------------------------ teams

export const TEAMS = [
  { key: 'arden', name: 'Arden Rally Team', make: 'Peugeot', color: '#1D3557' },
  { key: 'bohemia', name: 'Bohemia Motorsport', make: 'Škoda', color: '#2A9D8F' },
  { key: 'hanseatic', name: 'Hanseatic Racing', make: 'Volkswagen', color: '#264653' },
  { key: 'hanriver', name: 'Han River Motorsport', make: 'Hyundai', color: '#457B9D' },
  { key: 'chevron', name: 'Chevron Rally', make: 'Citroën', color: '#E63946' },
  { key: 'mayfair', name: 'Mayfair Minis', make: 'Mini', color: '#2B2D42' },
  { key: 'torino', name: 'Torino Corse', make: 'Lancia', color: '#0B3954' },
  { key: 'mirafiori', name: 'Mirafiori Rally Club', make: 'Fiat', color: '#C1121F' },
  { key: 'danube', name: 'Danube Rally Team', make: 'Audi', color: '#6D6875' },
  { key: 'pleiades', name: 'Pleiades Motorsport', make: 'Subaru', color: '#1E40AF' },
  { key: 'dieppe', name: 'Dieppe Classic', make: 'Alpine', color: '#0077B6' },
  { key: 'portello', name: 'Portello Historic', make: 'Alfa Romeo', color: '#9D0208' },
];
export const teamOf = (key) => TEAMS.find((t) => t.key === key) || null;
export const TEAM_TERMS = {
  supported: { budget: 20000, salary: 0, podium: 2500, challenge: 0, target: 0.5, leftover: 0, rep: (ti) => 20 + 15 * ti },
  works: { budget: 35000, salary: 2000, podium: 0, challenge: 1750, target: 3, leftover: 0.25, rep: (ti) => 60 + 30 * ti },
};
/** A team's contract terms for a tier: {type, budget, salary, podium, challenge, target, leftover} in € (target: a share
 *  of the field (< 1) or a position). */
export function teamTerms(type, tierId) {
  const t = TEAM_TERMS[type];
  return { type, budget: t.budget * M(tierId), salary: t.salary * M(tierId), podium: t.podium * M(tierId),
    challenge: t.challenge * M(tierId), target: t.target, leftover: t.leftover };
}
/** Did a season meet a team's target? final: the championship position; field: the classified drivers. */
export const targetMet = (target, final, field) => final != null && (target < 1 ? final <= Math.max(1, Math.ceil(target * field)) : final <= target);
/** The teams offering a driver a contract in a championship: those with cars in it; Works wants more reputation and a
 *  good last season (top 3 or promoted), Supported less (or last season's top 30 %). last: {pos, field, promoted}. */
export function teamOffers(sid, seasonIndex, champKey, rep, last = null, skip = []) {
  const c = champOf(champKey);
  if (!c) return [];
  const ti = tierIndex(c.tier);
  const makes = [...new Set(carsOfChamp(champKey).map((x) => MAKES[x.id]))];
  const teams = TEAMS.filter((t) => makes.includes(t.make) && !skip.includes(t.key));
  const good = last && last.pos != null && (last.promoted || last.pos <= 3);
  const fair = last && last.pos != null && last.field && last.pos <= Math.ceil(0.3 * last.field);
  const types = [];
  if (rep >= TEAM_TERMS.works.rep(ti) && good) types.push('works');
  if (rep >= TEAM_TERMS.supported.rep(ti) || fair) types.push('supported');
  if (!types.length) return [];
  const rand = seeded(`${sid}:${seasonIndex}:teams`);
  return shuffle(teams, rand).slice(0, 2).map((t, i) => ({ key: t.key, type: types[Math.min(i, types.length - 1)] }));
}
/** A works team's challenge for a round (the same on every look). */
export const challengeOf = (contractId, eventId) => ['podium', 'stageWin', 'beatMake'][fnv(`${contractId}:${eventId}`) % 3];

// ------------------------------------------------------------------ jobs

// what: the activity the server checks (src/career.js jobsDone); pay: € × M
export const JOBS = [
  { key: 'daily3', name: 'Finish 3 dailies this week', pay: 250 },
  { key: 'dailyTop', name: 'Finish a daily in the top half', pay: 350 },
  { key: 'tt', name: 'Set a time in this week\'s time trial', pay: 300 },
  { key: 'licGold', name: 'Earn a licence gold', pay: 400 },
  { key: 'remix', name: 'Finish a REMIX', pay: 250 },
  { key: 'codriver', name: 'Finish a CODRIVER run', pay: 300 },
  { key: 'press', name: 'Answer the press', pay: 250 },
];
/** This week's three jobs for a tier (the same for everyone in it). */
export const jobsFor = (week, tierId) => shuffle(JOBS, seeded(`jobs:${week}:${tierId}`)).slice(0, 3)
  .map((j) => ({ key: j.key, name: j.name, pay: j.pay * M(tierId) }));

// ------------------------------------------------------------------ reputation

export const REP = { start: 4, finish: 6, podium: 10, win: 10, stageWin: 1, stageWinsMax: 6, dnf: -6, objective: 2,
  promoted: 25, champion: 20, relegated: -15, targetMet: 10, targetMissed: -10 };
export const REP_LEVELS = [[0, 'Unknown'], [25, 'Promising'], [75, 'Respected'], [150, 'Star'], [300, 'Legend']];
export const repLevel = (rep) => [...REP_LEVELS].reverse().find(([n]) => rep >= n)[1];
/** A rally's reputation from its facts. */
export function roundRep(f) {
  if (!f) return 0;
  if (!f.finished) return REP.start + (f.dnf ? REP.dnf : 0);
  return REP.start + REP.finish + (f.pos != null && f.pos <= 3 ? REP.podium : 0) + (f.pos === 1 ? REP.win : 0)
    + Math.min(REP.stageWinsMax, f.stageWins || 0) * REP.stageWin;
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
