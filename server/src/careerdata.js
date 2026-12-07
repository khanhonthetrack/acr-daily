// CAREER's rules and numbers (docs/career.md), no database: the year (4 seasons of 13 weeks), the ladder (5 tiers, each
// with a Modern and a Historic championship), a round's format, the money (what comes in, what goes out), the cars'
// prices and condition, sponsors, teams, jobs, reputation, promotion and relegation. src/career.js uses them with the
// database; the app gets the numbers it shows from GET /api/career.

import { CARS, carByName } from './cars.js';
import { RALLY_WEATHER } from './conditions.js';

const DAY = 86400000;
export const CAREER = {
  epoch: Date.UTC(2026, 11, 7),       // Monday 7 December 2026, 00:00 UTC: Winter 2027 starts (env CAREER_EPOCH)
  weeks: 13, seasonDays: 91,
  startMoney: 35000,
  minRounds: 4,                       // rounds started in a season to be classified for promotion / relegation
  up: 0.2, down: 0.15,                // the top 20 % go up, the bottom 15 % down
  count: 9,                           // each driver's best 9 of the 13 rounds count
  claimWeeks: 4,                      // a promotion waiting for its licence: taken at once in a season's first 4 weeks
  points: { table: [25, 18, 15, 12, 10, 8, 6, 4, 2, 1], finisher: 1 }, power: [3, 2, 1],
};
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

// ------------------------------------------------------------------ the ladder

const RULES = (penalty, damageIntensity, wear, failures) => ({ penalty, respawn: true, damage: true, damageIntensity, wear,
  failures, hardcore: false, assists: 'any' });
// format: a round's stages, days (the game's days: the stages split as evenly as can be, day 1 the longest) and most km;
// finale: the Season Finale's (round 13). A service park opens each day, and at midday on a day of 4 stages or more.
export const TIERS = [
  { id: 'rookie', name: 'Rookie', m: 1, licence: null, rules: RULES('light', 'light', 'light', 'off'),
    format: { stages: 3, days: 1, maxKm: 22 }, finale: { stages: 4, days: 1, maxKm: 30 } },
  { id: 'club', name: 'Club', m: 2, licence: 'club', rules: RULES('light', 'severe', 'light', 'off'),
    format: { stages: 4, days: 1, maxKm: 32 }, finale: { stages: 5, days: 1, maxKm: 42 } },
  { id: 'national', name: 'National', m: 4, licence: 'national', rules: RULES('realistic', 'severe', 'light', 'off'),
    format: { stages: 5, days: 1, maxKm: 45 }, finale: { stages: 6, days: 2, maxKm: 60 } },
  { id: 'continental', name: 'Continental', m: 8, licence: 'continental', rules: RULES('realistic', 'realistic', 'severe', 'light'),
    format: { stages: 6, days: 2, maxKm: 62 }, finale: { stages: 7, days: 2, maxKm: 82 } },
  { id: 'world', name: 'World', m: 16, licence: 'world', rules: RULES('realistic', 'realistic', 'realistic', 'light'),
    format: { stages: 8, days: 2, maxKm: 90 }, finale: { stages: 9, days: 2, maxKm: 115 } },
];
export const tierOf = (id) => TIERS.find((t) => t.id === id) || null;
export const tierIndex = (id) => TIERS.findIndex((t) => t.id === id);

export const CHAMPS = [
  { key: 'rookie-m', tier: 'rookie', side: 'modern', name: 'Junior Rally Cup', classes: ['Rally4'] },
  { key: 'rookie-h', tier: 'rookie', side: 'historic', name: 'Historic Trophy', classes: ['H3'] },
  { key: 'club-m', tier: 'club', side: 'modern', name: 'Kit Car Cup', classes: ['K11'] },
  { key: 'club-h', tier: 'club', side: 'historic', name: 'Classic Club Series', classes: ['H2'] },
  { key: 'national-m', tier: 'national', side: 'modern', name: 'National Rally2', classes: ['Rally2/R5'] },
  { key: 'national-h', tier: 'national', side: 'historic', name: 'National Historic', classes: ['H1'] },
  { key: 'continental-m', tier: 'continental', side: 'modern', name: 'Group A Masters', classes: ['A8 EVO2', 'A8 EVO3'] },
  { key: 'continental-h', tier: 'continental', side: 'historic', name: 'Group B Trophy', classes: ['B2', 'B1'] },
  { key: 'world-m', tier: 'world', side: 'modern', name: 'World Rally Series', classes: ['WR EVO1', 'WR EVO2'] },
  { key: 'world-h', tier: 'world', side: 'historic', name: 'Group S Legends', classes: ['S'] },
];
export const champOf = (key) => CHAMPS.find((c) => c.key === key) || null;
export const champsOfTier = (tier) => CHAMPS.filter((c) => c.tier === tier);
/** The other championship of the same side one tier up or down (a promotion keeps a driver Modern or Historic). */
export function champMoved(key, dir) {
  const c = champOf(key);
  const t = TIERS[tierIndex(c.tier) + dir];
  return t ? CHAMPS.find((x) => x.tier === t.id && x.side === c.side).key : null;
}
export const carsOfChamp = (key) => { const c = champOf(key); return c ? CARS.filter((x) => c.classes.includes(x.cls)) : []; };
export const carFitsChamp = (carId, key) => carsOfChamp(key).some((c) => c.id === carId);
/** The championships a car is raced in (a used car's market, a team's makes). */
export const champsOfCar = (carId) => CHAMPS.filter((c) => carFitsChamp(carId, c.key)).map((c) => c.key);

// ------------------------------------------------------------------ the calendar

// Each season's rallies, round 1 to 13 (the Finale last): the real calendar's seasons (Sweden in the snow only in Winter)
// (the Finale where the whole of a World round fits: Monte Carlo has the roads for 9 stages, Greece for 8, Alsace and
// Wales for 6)
export const ROTATIONS = [
  ['Monte Carlo', 'Sweden', 'Wales', 'Alsace', 'Sweden', 'Monte Carlo', 'Greece', 'Sweden', 'Wales', 'Monte Carlo', 'Alsace', 'Sweden', 'Monte Carlo'],
  ['Alsace', 'Greece', 'Wales', 'Monte Carlo', 'Greece', 'Alsace', 'Wales', 'Greece', 'Alsace', 'Wales', 'Greece', 'Alsace', 'Monte Carlo'],
  ['Greece', 'Alsace', 'Wales', 'Greece', 'Monte Carlo', 'Alsace', 'Greece', 'Wales', 'Alsace', 'Greece', 'Monte Carlo', 'Wales', 'Greece'],
  ['Wales', 'Alsace', 'Greece', 'Monte Carlo', 'Wales', 'Alsace', 'Greece', 'Wales', 'Monte Carlo', 'Alsace', 'Greece', 'Wales', 'Monte Carlo'],
];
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
/** A tier's round format ({stages, days, maxKm}; round 13: the Finale's). */
export const formatOf = (tierId, finale = false) => { const t = tierOf(tierId); return finale ? t.finale : t.format; };
/** The slots a round tries, longest first: a rally with few roads (Alsace and Wales have two each) can't always host the
 *  whole format, so one stage fewer each time (3 at least; km in step). -> [{slots, maxKm}] */
export function slotTries(tierId, finale = false) {
  const f = formatOf(tierId, finale), out = [];
  for (let n = f.stages; n >= Math.min(3, f.stages); n--) {
    out.push({ slots: slotsOf(n, Math.min(f.days, Math.floor(n / 3) || 1)), maxKm: Math.round(f.maxKm * n / f.stages) });
  }
  return out;
}

// ------------------------------------------------------------------ money

export const ECON = {
  entry: 500, finaleEntry: 1.5, startMoney: 400, purse: 6000, finalePurse: 2,
  split: [25, 18, 15, 12, 10, 8, 6, 4, 2],           // % of the purse, P1 to P9
  fieldBase: 0.4, fieldPer: 0.06,                    // a purse × (0.4 + 0.06 a finisher), at most × 1
  recovery: 300,                                      // a DNF
  serviceMin: 50, serviceMaxMin: 60,                  // a minute of the game's mechanics; a park's most
  garagePoint: 8,                                     // a point of a part's life, × its weight
  overdraft: 4000, interest: 0.04,                    // money below zero down to −4,000 × M; 4 % a week of it
  seasonPrizes: [10000, 6000, 4000, 2500, 1500], promotion: 10000,
  licence: 4000, licenceGold: 150,
  usedShare: 0.6, rentShare: 0.06, saleShare: 0.8,
};
export const CREWS = {
  privateer: { fee: 0, service: 1, garage: 1 },
  semipro: { fee: 250, service: 0.75, garage: 0.85 },
  works: { fee: 600, service: 0.5, garage: 0.7 },
};
export const INSURANCE = { premium: 200, share: 0.75, excess: 150 };
export const PART_WEIGHT = { engine: 3, gearbox: 2, turbo: 2, radiator: 1 };
export const partWeight = (part) => {
  const p = String(part).toLowerCase();
  const k = Object.keys(PART_WEIGHT).find((x) => p.includes(x));
  return k ? PART_WEIGHT[k] : 1;
};

export const PRICES = {
  MiniCooperS1275: 14000, AlfaRomeoGTA1300: 16000, LanciaFulviaHF: 18000, Peugeot208Rally4: 26000,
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
/** A round's purse: the tier's, the Finale's double, less for a small field. */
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
const lifeAvg = (cond) => {
  const v = Object.values(cond || {}).filter((x) => typeof x === 'number');
  return v.length ? v.reduce((a, x) => a + Math.max(0, Math.min(100, x)), 0) / v.length : 100;
};
/** What a car sells for: never above 80 % of what was paid; less for a worn car (its parts' life) and an old one. */
export function saleValue(car) {
  if (!car || car.source === 'rent' || car.source === 'works') return 0;
  const worn = 0.6 + 0.4 * lifeAvg(car.condition) / 100;
  const age = Math.max(0.5, 1 - 0.015 * (car.rounds || 0));
  return Math.round((car.paid || 0) * ECON.saleShare * worn * age / 10) * 10;
}
export const usedPrice = (carId) => Math.round((PRICES[carId] || 0) * ECON.usedShare / 100) * 100;
export const rentPrice = (carId) => Math.round((PRICES[carId] || 0) * ECON.rentShare / 10) * 10;
/** A used car's condition: engine and gearbox 70 to 90 % (rand -> [0, 1)). */
export const usedCondition = (rand = Math.random) => ({ Engine: Math.round(70 + 20 * rand()), GearBox: Math.round(70 + 20 * rand()) });

// ------------------------------------------------------------------ sponsors

// obj: what each round pays for (objectiveUnits); goal: the season's (goalMet); retainer, bonus, goalBonus: € × M;
// tier: the lowest tier they look at; rep: the reputation they want
export const SPONSORS = [
  { key: 'kestrel', name: 'Kestrel Fuels', color: '#E4572E', obj: 'top5', goal: { kind: 'champ', n: 3 }, retainer: 300, bonus: 500, goalBonus: 4000, tier: 0, rep: 0 },
  { key: 'halden', name: 'Halden Insurance', color: '#2E86AB', obj: 'clean80', goal: { kind: 'noDnf', n: 8 }, retainer: 250, bonus: 600, goalBonus: 3000, tier: 0, rep: 0 },
  { key: 'nordlys', name: 'Nordlys Tyres', color: '#3BB273', obj: 'loose3', goal: { kind: 'count', n: 3 }, retainer: 200, bonus: 900, goalBonus: 4000, tier: 0, rep: 10 },
  { key: 'bramble', name: 'Bramble Coffee', color: '#8C5E3C', obj: 'finish', goal: { kind: 'count', n: 10 }, retainer: 350, bonus: 250, goalBonus: 2500, tier: 0, rep: 0 },
  { key: 'ferrovia', name: 'Ferrovia Logistics', color: '#F2A541', obj: 'stageWins', goal: { kind: 'count', n: 10 }, retainer: 250, bonus: 400, goalBonus: 5000, tier: 1, rep: 20 },
  { key: 'copperline', name: 'Copperline Telecom', color: '#C46D3B', obj: 'better', goal: { kind: 'lastSeason' }, retainer: 300, bonus: 700, goalBonus: 3000, tier: 0, rep: 0 },
  { key: 'atlas', name: 'Atlas Brakes', color: '#6C757D', obj: 'noPenalty', goal: { kind: 'count', n: 6 }, retainer: 250, bonus: 400, goalBonus: 2000, tier: 0, rep: 0 },
  { key: 'vireo', name: 'Vireo Energy', color: '#9BC53D', obj: 'power3', goal: { kind: 'count', n: 4 }, retainer: 250, bonus: 800, goalBonus: 3000, tier: 1, rep: 15 },
  { key: 'marlow', name: 'Marlow Watches', color: '#B8A44C', obj: 'within5', goal: { kind: 'count', n: 5 }, retainer: 300, bonus: 900, goalBonus: 4000, tier: 2, rep: 40 },
  { key: 'granite', name: 'Granite Bank', color: '#4A4E69', obj: 'none', goal: { kind: 'champ', n: 3 }, retainer: 700, bonus: 0, goalBonus: 8000, tier: 2, rep: 60 },
  { key: 'pinewood', name: 'Pinewood Outdoor', color: '#2D6A4F', obj: 'gravel5', goal: { kind: 'count', n: 4 }, retainer: 250, bonus: 700, goalBonus: 3000, tier: 0, rep: 5 },
  { key: 'riviera', name: 'Riviera Motors', color: '#D62246', obj: 'tarmac5', goal: { kind: 'count', n: 4 }, retainer: 250, bonus: 700, goalBonus: 3000, tier: 0, rep: 5 },
  { key: 'northwind', name: 'Northwind Air', color: '#5FA8D3', obj: 'rival', goal: { kind: 'count', n: 5 }, retainer: 250, bonus: 800, goalBonus: 3500, tier: 1, rep: 15 },
];
export const OBJECTIVES = {
  top5: 'Finish in the top 5', clean80: 'Finish with no part under 80 %', loose3: 'Top 3 on snow or gravel',
  finish: 'Finish the rally', stageWins: 'Win stages (each, 3 at most)', better: 'Beat your last result',
  noPenalty: 'Finish without a penalty', power3: 'Top 3 on the Power Stage', within5: 'Finish within 5 % of the winner',
  none: 'Just race: a big retainer', gravel5: 'Top 5 on gravel', tarmac5: 'Top 5 on tarmac',
  rival: 'Beat your rival (the driver just above you as the round opened)',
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

/** The sponsors offering a driver a contract this season (block 0: weeks 1-6, 1: from week 7): 3 of those whose tier
 *  and reputation they reach, but the ones in `skip` (signed or declined). */
export function sponsorOffers(sid, seasonIndex, tierId, rep, block = 0, skip = []) {
  const ti = tierIndex(tierId);
  const can = SPONSORS.filter((s) => s.tier <= ti && s.rep <= rep && !skip.includes(s.key));
  return shuffle(can, seeded(`${sid}:${seasonIndex}:${block}`)).slice(0, 3).map((s) => s.key);
}
/** A sponsor's terms for a tier: {retainer, bonus, goalBonus} in €. */
export const sponsorTerms = (s, tierId) => ({ retainer: s.retainer * M(tierId), bonus: s.bonus * M(tierId), goalBonus: s.goalBonus * M(tierId) });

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
  supported: { budget: 15000, salary: 0, podium: 1000, challenge: 0, target: 0.5, leftover: 0, rep: (ti) => 20 + 15 * ti },
  works: { budget: 25000, salary: 800, podium: 0, challenge: 700, target: 3, leftover: 0.25, rep: (ti) => 60 + 30 * ti },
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
  { key: 'sanctioned', name: 'Finish a sanctioned event', pay: 500 },
];
/** This week's three jobs for a tier (the same for everyone in it). */
export const jobsFor = (week, tierId) => shuffle(JOBS, seeded(`jobs:${week}:${tierId}`)).slice(0, 3)
  .map((j) => ({ key: j.key, name: j.name, pay: j.pay * M(tierId) }));

// ------------------------------------------------------------------ reputation

export const REP = { start: 2, finish: 3, podium: 5, win: 5, stageWin: 1, stageWinsMax: 3, dnf: -3, objective: 1,
  promoted: 25, champion: 20, relegated: -15, targetMet: 10, targetMissed: -10 };
export const REP_LEVELS = [[0, 'Unknown'], [25, 'Promising'], [75, 'Respected'], [150, 'Star'], [300, 'Legend']];
export const repLevel = (rep) => [...REP_LEVELS].reverse().find(([n]) => rep >= n)[1];
/** A round's reputation from its facts. */
export function roundRep(f) {
  if (!f) return 0;
  if (!f.finished) return REP.start + (f.dnf ? REP.dnf : 0);
  return REP.start + REP.finish + (f.pos != null && f.pos <= 3 ? REP.podium : 0) + (f.pos === 1 ? REP.win : 0)
    + Math.min(REP.stageWinsMax, f.stageWins || 0) * REP.stageWin;
}

// ------------------------------------------------------------------ promotion and relegation

/** A championship's season, ended: rows [{steamId, rank, rounds (started)}] in standings order; tierId. -> {classified
 *  (the drivers with CAREER.minRounds or more, in order), up: [steamIds], down: [steamIds]}. */
export function promotionOf(rows, tierId) {
  const ti = tierIndex(tierId);
  const classified = rows.filter((r) => r.rounds >= CAREER.minRounds);
  const n = classified.length;
  const up = ti < TIERS.length - 1 && n ? classified.slice(0, Math.max(1, Math.ceil(CAREER.up * n))).map((r) => r.steamId) : [];
  const nDown = ti > 0 ? Math.floor(CAREER.down * n) : 0;
  const down = nDown ? classified.slice(n - nDown).map((r) => r.steamId).filter((s) => !up.includes(s)) : [];
  return { classified, up, down };
}
