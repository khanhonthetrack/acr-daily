// World Rally Series '27 (the user, 15 Dec 2026): ACR DAILY's own season championship for the World Rally Cars, run as
// ranked sessions (src/liverallies.js: register, start list, one car at a time) on a fixed calendar. docs/wrs.md.
//
//   - 4 seasons a year of 12 weeks, a week off between them; one event (a "round") a weekend
//   - each round driven in 6 sessions: Friday, Saturday and Sunday at 12:00 and 20:00 UTC, the same stages, weather and
//     time of day in all six; registration opens 30 minutes before each, as ranked's
//   - 6 stages: SS1-SS3, a service park, SS4-SS6 (places may differ: they change at the service park); a 2 minute break
//     after each stage, 5 minutes at the service park; a stage may come back as a 2nd pass
//   - the itinerary (stages, weather, time of day) out on the Friday at 00:00 UTC, 12 hours before the first session
//   - Peugeot 206 WRC and Citroen Xsara WRC, one table; Hardcore Mode, no ABS or traction control
//   - a stage not finished (retired, restarted, not driven) counts as 30:00; a start left unfinished still counts
//   - a driver's starts in one round: 1 or 2, their best total counts; 3 or more, the average of all of them
//   - points to the round's top 100 (100, 90, 82 ... 1); the season: each driver's best 8 rounds
//   - 50 credits for every finished start; a trophy for each round won; the champion's badge
//   - not counted for the daily rating
//
// Each session is a special event of liverallies (wrsSeries: key wrs<season><round 2 digits><slot a-f>, e.g. wrs101a),
// its rally a league event of the round's hidden holder (wrs<season>r<round>), drawn from the round's fixed stages
// (liverallies drawSession: s.fixed). The series' results are worked out here from those events' standings.

import { CARS } from './cars.js';
import { N_ } from './i18n.js';
import { menuName } from './stages.js';
import { SURFACE } from './conditions.js';

const MIN = 60000, HOUR = 3600000, DAY = 24 * HOUR, WEEK = 7 * DAY;

/** Where the series' pictures are (brand/wrs in the repository, served by GitHub: the Worker carries no pictures; WRS_ART
 *  in wrangler.toml for another place, a local copy while testing). */
export const wrsArt = (env) => String((env && env.WRS_ART) || 'https://raw.githubusercontent.com/khanhonthetrack/acr-daily/main/brand/wrs').replace(/\/$/, '');

export const WRS = {
  name: "World Rally Series '27",
  short: 'WRS',
  year: 2027,
  cars: ['Peugeot 206 WRC', 'Citroen Xsara WRC'],
  // the six sessions of a weekend, from the round's Friday 00:00 UTC
  slots: [
    { day: 0, hour: 12, label: 'Fri 12:00' }, { day: 0, hour: 20, label: 'Fri 20:00' },
    { day: 1, hour: 12, label: 'Sat 12:00' }, { day: 1, hour: 20, label: 'Sat 20:00' },
    { day: 2, hour: 12, label: 'Sun 12:00' }, { day: 2, hour: 20, label: 'Sun 20:00' },
  ],
  signupMs: 30 * MIN,
  listAheadMs: 4 * DAY,         // a round's card is on RANKED from its week's Monday 00:00 UTC, before its itinerary (the user, 15 Dec 2026)
  openMs: 150 * MIN,            // a session runs this long from its hour (6 stages, the queue, the breaks)
  breakMs: 2 * MIN,             // between stages
  serviceMs: 5 * MIN,           // at each service park (before SS4, before SS6)
  serviceAfter: 3,              // the short service park after this many stages (day 2 opens with it)
  // three days (the user, 15 Dec 2026): day 1 SS1-SS3; day 2 opens with a SHORT service park (the game's 30 min of
  // repair time), SS4-SS5; day 3 a LONG one (90 min), then SS6, the power stage: a rally of its own in the game, where a
  // driver who retired earlier comes back (rejoin)
  days: [0, 0, 0, 1, 1, 2],     // each stage's day (0 = day 1)
  zones: { 3: 'short', 5: 'long' },
  power: 5,                     // the power stage (its index): points to its top 20, 20 down to 1
  powerPoints: Array.from({ length: 20 }, (_, k) => 20 - k),
  rejoin: 5,                    // a driver who retired before it may start again here
  dnfMs: 30 * MIN,              // a stage not finished
  bestOf: 2,                    // up to this many starts: the best counts; more: the average of all
  countRounds: 8,               // the season: each driver's best this many rounds
  prize: 50,                    // credits for every finished start
  rounds: 12,
  weeks: 12,
  stages: 6,
  // the points of a round's places 1..100 (the user, 15 Dec 2026: "points are for top 100", the power stage's stay top 20):
  // 100, 90, 82, 76, 71, 67, 64, 61, 58, 55, then one less a place (11th 54 ... 50th 15), then one less every five places
  // (51st-55th 10 ... 96th-100th 1)
  points: [100, 90, 82, 76, 71, 67, 64, 61, 58, 55, ...Array.from({ length: 40 }, (_, k) => 54 - k),
    ...Array.from({ length: 50 }, (_, k) => 10 - Math.floor(k / 5))],
  rules: { hardcore: true, assists: 'off' },
  champion: 'badge:wrs-champion',
};

// The four seasons of the year: each 12 weekends, a week off after (52 weeks), on CAREER's Road to Pro weeks (the user,
// 15 Dec 2026: "Align the calendars"): its seasons start on Tuesday 5 January 2027, 13 weeks of Tuesday to Monday, week 13
// off; an event is that week's Friday to Sunday, so Season 1 starts on Friday 8 January 2027 and both have the same week
// off. Before it, season 0: the preseason, three weekends run the same way that count for nothing ("just for fun and
// practice"; "make one more preseason beforehand (so 3 in total)"). It scores points and has standings all the same (the user,
// 21 Dec 2026: "set up a preseason season of WRS consisting of 3 rallies ... So that we can practice showing standings"):
// scored, but no trophies or champion's badge (counts: false, wrsTick).
const S1 = Date.UTC(2027, 0, 8);                       // Friday 8 January 2027, 00:00 UTC (Road to Pro's week 1: Tue 5 Jan)
export const SEASONS = [
  { no: 0, from: Date.UTC(2026, 11, 18), weeks: 3, counts: false, scored: true, name: 'Preseason' },
  ...[1, 2, 3, 4].map((no) => ({ no, from: S1 + (no - 1) * 13 * WEEK, weeks: WRS.weeks, counts: true, scored: true, name: `Season ${no}` })),
];
/** A season by its number. */
export const seasonOf = (no) => SEASONS.find((x) => x.no === no) || null;

// Each event: its name, its places in driving order (tag: 'Wales · Greece', the game's names, src/conditions.js SURFACE),
// its colour on the pages (accent), a line about it. Its STAGES are not here: the repository is public and they stay
// secret until its itinerary is out (the user, 15 Dec 2026: "Keep the stages hidden"). They are in the D1 table
// wrs_itineraries (migration 0086), filled from a file kept off the repository (tools/wrs_itinerary.mjs), read by
// loadItineraries. The poster: brand/wrs/<round id>.jpg.
export const CALENDARS = {
  // the preseason (18-20 Dec, 25-27 Dec 2026, 1-3 Jan 2027): run as the rounds are, counted for nothing
  0: [
    // (the country changes at the middle service park; SS1 short, SS2 long, SS3 = SS1 again; SS6, the power stage, a
    // stage of its own. The user, 15 Dec 2026: "do two mixed events ... test the mixed countries setup, also ... SS1 and
    // SS3 are short and the same but SS2 is different and long"; "SS6 for the 2 preseason should be new")
    { name: 'Gravel Shakedown', tag: 'Wales · Greece', accent: '#4CC38A',
      about: N_('The first preseason event for the World Rally Cars, on gravel in two countries: in Wales a short stage before and after a long one, then Greece after the service park, ending with the power stage.') },
    { name: 'Christmas Snow Rally', tag: 'Sweden · Monte Carlo', accent: '#E8364F',
      about: N_('A Christmas event on snow in two countries: in the Swedish forest a short stage before and after a long one, then the Alpine cols after the service park, ending with the power stage.') },
    { name: 'New Year Rally', tag: 'Alsace', accent: '#5BC0EB',
      about: N_('The final preseason event, on tarmac in Alsace: narrow vineyard roads and the Vosges forest.') },
  ],
  // Season 1 (8 January to 28 March 2027): Monte Carlo opens it and Sweden is in February, as in the real season
  1: [
    { name: 'Col de Turini Rally', tag: 'Monte Carlo', accent: '#C9A227',
      about: N_('The season opens in the Alps above the Riviera, on dry tarmac with ice in the shade and snow on the col.') },
    { name: 'Hafren Forest Rally', tag: 'Wales', accent: '#2FA36B',
      about: N_('Mid-Wales in winter: narrow gravel roads through the forest, with rain and fog.') },
    { name: 'Hellas Rally', tag: 'Greece', accent: '#2E7BD6',
      about: N_('Rocky mountain gravel in Greece in dry weather, demanding for the tyres and the car.') },
    { name: 'Rallye des Vosges', tag: 'Alsace', accent: '#D1495B',
      about: N_('Vineyard lanes and Vosges forests in Alsace: twisty tarmac, damp in the morning.') },
    { name: 'Tarmac Masters', tag: 'Alsace · Monte Carlo', accent: '#8E5BD6',
      about: N_('Tarmac in two regions: Alsace in the afternoon, then the Alps in the evening after the service park.') },
    { name: 'Värmland Rally', tag: 'Sweden', accent: '#3FA7D6',
      about: N_('The main snow event of the season, with long, fast stages, snow banks and crests.') },
    { name: 'Gravel Classic', tag: 'Wales · Greece', accent: '#B5722F',
      about: N_('Wet forest stages in Wales in the morning, then dry and rocky roads in Greece after the service park.') },
    { name: 'Winter Classic', tag: 'Sweden · Monte Carlo', accent: '#5C7CFA',
      about: N_('Snow in two countries: the Swedish forest, then the Alpine cols after the service park.') },
    { name: 'Rally of the Gods', tag: 'Greece', accent: '#E0A100',
      about: N_('The second event in Greece, on roads driven in the opposite direction, with a storm later in the day.') },
    { name: 'Severn Twilight Rally', tag: 'Wales', accent: '#E86A2F',
      about: N_('Welsh forest stages at dusk, in rain and fog.') },
    { name: 'Northern Lights Rally', tag: 'Sweden', accent: '#2BC4A9',
      about: N_('The last snow event of the season, with the crests of Fredriksberg and the long straights of Vargåsen.') },
    { name: 'Grand Finale', tag: 'Monte Carlo · Wales', accent: '#F2C14E',
      about: N_('The final event of the season, on two surfaces: Alpine tarmac in the morning, then Welsh gravel after the service park.') },
  ],
};

/** The place a game stage id is in ('Wales' for a 'WelesS...' id). */
export function placeOfId(id) {
  const m = /^(Alsace|Greece|MonteCarlo|Weles|Sweden)/.exec(String(id || ''));
  return m ? { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' }[m[1]] : null;
}

const pad2 = (n) => String(n).padStart(2, '0');
/** A round's id in pages and keys: 's1r03' -> {season: 1, round: 3}. */
export const roundId = (season, round) => `s${season}r${pad2(round)}`;
/** The session key of a season's round's slot (0..5): wrs101a. */
export const sessionKey = (season, round, slot) => `wrs${season}${pad2(round)}${'abcdef'[slot]}`;
/** The hidden holder league of a round's sessions. */
export const holderOf = (season, round) => `wrs${season}r${pad2(round)}`;

/** The itineraries (the D1 table wrs_itineraries: season, round, stages = JSON [{id, weather, time}]): Map 'season:round'
 *  -> stages, kept a minute in this isolate. Never sent anywhere before a round's itinerary is out. A database without the
 *  table yet: none (the rounds show no stages, and a session can't be drawn). Any other error is thrown: a refusal taken for
 *  "none", and kept a minute, would have cancelled a session with its drivers waiting (1 Jan 2027). */
let itinCache = null;
export async function loadItineraries(env, now = Date.now()) {
  const db = env.DB.of || env.DB;                // (a measured request's: src/dbmeter.js)
  if (itinCache && itinCache.db === db && now - itinCache.at < 60000) return itinCache.map;
  let rows = [];
  try { rows = (await env.DB.prepare('SELECT season, round, stages FROM wrs_itineraries').all()).results || []; } catch (e) {
    if (!/no such table/i.test(String(e && e.message))) throw e;
  }
  const map = new Map();
  for (const r of rows) {
    try { map.set(`${r.season}:${r.round}`, JSON.parse(r.stages)); } catch { /* (a broken one: left out) */ }
  }
  itinCache = { db, at: now, map };
  return map;
}
/** (tests: the next loadItineraries reads the table again) */
export const forgetItineraries = () => { itinCache = null; };

/** A round: {season, no, name, tag, accent, about, places, stages (null without its itinerary: itin, loadItineraries),
 *  from (its Friday 00:00 UTC: the itinerary), sessions: [{slot, key, starts, label}], ends (its last session's close),
 *  surfaces, km (null without lengths or stages)}. */
export function roundOf(season, no, lengths = null, itin = null) {
  const s = SEASONS.find((x) => x.no === season);
  const cal = CALENDARS[season];
  if (!s || !cal || !(no >= 1 && no <= cal.length)) return null;
  const c = cal[no - 1];
  const from = s.from + (no - 1) * WEEK;
  const sessions = WRS.slots.map((x, k) => ({ slot: k, key: sessionKey(season, no, k), starts: from + x.day * DAY + x.hour * HOUR,
    label: `${x.label} UTC` }));
  const places = c.tag.split(' · ');
  const raw = itin ? itin.get(`${season}:${no}`) : null;
  const stages = Array.isArray(raw) && raw.length === WRS.stages ? raw.map((x, k) => ({ no: k + 1, id: x.id, name: menuName(x.id) || x.id,
    place: placeOfId(x.id), surface: SURFACE[placeOfId(x.id)] || null, weather: x.weather, time: x.time, day: WRS.days[k] + 1,
    service: !!WRS.zones[k], zone: WRS.zones[k] || null, power: k === WRS.power,
    again: raw.slice(0, k).some((y) => y.id === x.id), lengthM: lengths ? lengths.get(x.id) ?? null : null })) : null;
  const km = lengths && stages && stages.every((x) => x.lengthM) ? Math.round(stages.reduce((a, x) => a + x.lengthM, 0) / 100) / 10 : null;
  return { season, no, id: roundId(season, no), counts: !!s.counts, scored: !!s.scored, name: c.name, tag: c.tag, accent: c.accent, about: c.about, stages, from,
    sessions, ends: sessions[sessions.length - 1].starts + WRS.openMs, places,
    surfaces: [...new Set(places.map((p) => SURFACE[p]).filter(Boolean))], km };
}
/** A season's rounds (its calendar's; none when not out yet). */
export const roundsOf = (season, lengths = null, itin = null) => (CALENDARS[season] || []).map((_, k) => roundOf(season, k + 1, lengths, itin));
/** The season under way at `t` (or the next one), and its first and last weekends. */
export function seasonAt(t) {
  const s = SEASONS.find((x) => t < x.from + WEEK * x.weeks) || SEASONS[SEASONS.length - 1];
  return { ...s, to: s.from + (s.weeks - 1) * WEEK + 2 * DAY, calendar: !!CALENDARS[s.no] };
}
/** A session's round listed ahead of its weekend, its itinerary not out yet: when it will be (ms), else null. */
export const itineraryAt = (s, now) => { const from = s.listFrom + WRS.listAheadMs; return now < from ? from : null; };
/** The itinerary is out (from the round's Friday 00:00 UTC). */
export const revealed = (r, now) => now >= r.from;

/** A session key's series for liverallies (a special event's kind), or null. Its stages are not in it: withItinerary adds
 *  them when the session is drawn (liverallies publish). */
export function wrsSeries(key) {
  const m = /^wrs(\d)(\d\d)([a-f])$/.exec(String(key || ''));
  if (!m) return null;
  const r = roundOf(+m[1], +m[2]);
  if (!r) return null;
  const x = r.sessions['abcdef'.indexOf(m[3])];
  return {
    key: x.key, holder: holderOf(r.season, r.no), name: `${r.season ? WRS.name : `${WRS.name} Preseason`} · ${r.name}`,
    slot: x.label, special: true,
    wrs: { season: r.season, round: r.no, slot: x.slot, id: r.id, name: r.name, tag: r.tag, counts: r.season > 0 },
    about: r.about, cars: WRS.cars, carClasses: [...new Set(WRS.cars.map((n) => (CARS.find((c) => c.name === n) || {}).cls))],
    carClass: (CARS.find((c) => c.name === WRS.cars[0]) || {}).cls, rally: r.places.join(' · '), stages: WRS.stages,
    starts: x.starts, signupFrom: x.starts - WRS.signupMs, listFrom: r.from - WRS.listAheadMs, openMs: WRS.openMs, prize: WRS.prize,
  };
}
/** A session's series with its round's stages (s.fixed: liverallies drawSession), from the itineraries; null without one. */
export function withItinerary(s, itin) {
  const r = s && s.wrs ? roundOf(s.wrs.season, s.wrs.round, null, itin) : null;
  if (!r || !r.stages) return null;
  return { ...s, fixed: { stages: r.stages.map((y, k) => ({ id: y.id, weather: y.weather, time: y.time, day: y.day, service: y.service,
    ...(y.zone ? { zone: y.zone } : {}), ...(k === WRS.rejoin ? { leg: true } : {}), ...(y.power ? { power: true } : {}) })),
  breakMs: WRS.breakMs, breaks: Object.fromEntries(Object.keys(WRS.zones).map((k) => [k, WRS.serviceMs])), rules: WRS.rules,
  power: WRS.power, rejoin: WRS.rejoin } };
}/** The series of the holder `holder`'s session at `opens` (an event's league and opening), or null. */
export function wrsByHolder(holder, opens) {
  const m = /^wrs(\d)r(\d\d)$/.exec(String(holder || ''));
  const r = m && roundOf(+m[1], +m[2]);
  const x = r && r.sessions.find((y) => y.starts === opens);
  return x ? wrsSeries(x.key) : null;
}
/** The sessions listed at `now` (from their round's Monday, WRS.listAheadMs before its itinerary, to their close):
 *  RANKED's special events. The list never has the stages. */
export function wrsListed(now) {
  const out = [];
  for (const s of SEASONS) {
    for (const r of roundsOf(s.no)) {
      if (now < r.from - WRS.listAheadMs || now >= r.ends) continue;
      for (const x of r.sessions) if (now < x.starts + WRS.openMs) out.push(wrsSeries(x.key));
    }
  }
  return out;
}
/** The sessions whose prize may still be due at `now` (closed within the last day, or under way). */
export function wrsDue(now) {
  const out = [];
  for (const s of SEASONS) {
    for (const r of roundsOf(s.no)) {
      for (const x of r.sessions) if (now >= x.starts && now < x.starts + WRS.openMs + DAY) out.push(wrsSeries(x.key));
    }
  }
  return out;
}

// ------------------------------------------------------------------ results

/** One start's total as the series counts it, from its row in the session's standings (src/leaguesapi.js
 *  standingsOf): each stage finished its time (with its penalties), a stage cancelled by the stewards nothing, any other
 *  stage WRS.dnfMs; a DSQ every stage WRS.dnfMs. -> {totalMs, stages: [ms], finished} or null: not a start (registered
 *  and never started) or not over yet (still running). */
export function startTotal(row, n, dnfMs = WRS.dnfMs) {
  if (!row) return null;
  if (row.status === 'running') return null;
  if (row.status === 'dnf' && !(row.done > 0) && /^did not start/.test(row.reason || '')) return null;
  const counted = row.status === 'finished' ? n : row.status === 'dsq' ? 0 : Math.max(0, Math.min(n, row.done || 0));
  const stages = [];
  for (let k = 0; k < n; k++) {
    const c = (row.stages || [])[k];
    if (c && c.cancelled) stages.push(0);
    else if (k < counted && c && c.totalMs != null && !c.retired) stages.push(c.totalMs);
    else stages.push(dnfMs);                 // (a CUSTOM event's own, src/customgroups.js; the series' 30:00 otherwise)
  }
  // (the power stage's time, for its points: driven to the finish, not a stage counted as WRS.dnfMs)
  const pc = (row.stages || [])[WRS.power];
  const powerMs = row.status === 'finished' && n > WRS.power && pc && pc.totalMs != null && !pc.retired && !pc.cancelled ? pc.totalMs : null;
  return { totalMs: stages.reduce((a, x) => a + x, 0), stages, finished: row.status === 'finished', powerMs };
}

/** A WRS session's own standings counted as the series counts them (startTotal): a start that is over gets its total
 *  with each stage not finished at WRS.dnfMs, and every start over is ranked by it, a DNF's included (the user, 19 Dec
 *  2026: "for each DNF it should be 30 minutes"). Such a stage's cell gets totalMs and counted: true; the row keeps its
 *  status and reason (DNF, retired on SS3) and gets classified: true. Starts not over (still on a stage) and the ones
 *  who never started stay as they were, after the ranked. -> new rows. */
export function countedStandings(rows, n) {
  const ranked = [], rest = [];
  for (const r of rows || []) {
    const t = startTotal(r, n);
    if (!t) { rest.push(r); continue; }
    const stages = t.stages.map((ms, k) => {
      const c = (r.stages || [])[k] || null;
      if (c && (c.cancelled || (c.totalMs != null && c.totalMs === ms && !c.retired))) return c;
      return { ...(c || {}), totalMs: ms, counted: true, pos: null };
    });
    ranked.push(r.status === 'finished' ? { ...r, totalMs: r.totalMs ?? t.totalMs }
      : { ...r, stages, totalMs: t.totalMs, classified: true, counted: true });
  }
  ranked.sort((a, b) => a.totalMs - b.totalMs || (b.status === 'finished') - (a.status === 'finished'));
  let place = 0;
  ranked.forEach((r, i) => {
    if (i === 0 || r.totalMs !== ranked[i - 1].totalMs) place = i + 1;
    r.rank = place;
    r.gapMs = r.totalMs - ranked[0].totalMs;
  });
  return [...ranked, ...rest.map((r) => ({ ...r, rank: null }))];
}

/** A driver's score in a round from their starts' totals: up to WRS.bestOf the best, more the average (rounded to the
 *  ms). */
export function roundScore(totals) {
  if (!totals.length) return null;
  return totals.length <= WRS.bestOf ? Math.min(...totals) : Math.round(totals.reduce((a, x) => a + x, 0) / totals.length);
}

/** A round's classification: sessions = [{key, starts, label, rows (the session's standings rows) | null}].
 *  -> [{steamId, name, country, avatar, car, starts: [{key, label, totalMs, stages, finished}], scoreMs, best, average,
 *  place, points}], best first; equal scores share a place. */
export function classify(sessions, n = 6) {
  const by = new Map();
  for (const s of sessions) {
    for (const row of s.rows || []) {
      const t = startTotal(row, n);
      if (!t) continue;
      const d = by.get(row.steamId) || { steamId: row.steamId, name: row.name, country: row.country || null, avatar: row.avatar || null,
        team: row.team || null, car: row.car || null, starts: [] };
      d.starts.push({ key: s.key, label: s.label, starts: s.starts, eventId: s.eventId ?? null, ...t, car: row.car || null });
      by.set(row.steamId, d);
    }
  }
  const list = [...by.values()].map((d) => {
    const totals = d.starts.map((x) => x.totalMs);
    const scoreMs = roundScore(totals);
    return { ...d, scoreMs, average: totals.length > WRS.bestOf, finishedStarts: d.starts.filter((x) => x.finished).length };
  });
  list.sort((a, b) => a.scoreMs - b.scoreMs || b.finishedStarts - a.finishedStarts || String(a.name).localeCompare(String(b.name)));
  let place = 0;
  list.forEach((d, i) => {
    if (i === 0 || d.scoreMs !== list[i - 1].scoreMs) place = i + 1;
    d.place = place;
    d.eventPoints = WRS.points[place - 1] || 0;
  });
  // the power stage: each driver's best time on it that weekend (any start, a driver back after retiring too); its top 20
  // get 20 down to 1 (equal times share)
  const pw = list.map((d) => ({ d, ms: Math.min(...d.starts.map((x) => (x.powerMs == null ? Infinity : x.powerMs))) }))
    .filter((x) => Number.isFinite(x.ms)).sort((a, b) => a.ms - b.ms);
  let pp = 0;
  pw.forEach((x, i) => {
    if (i === 0 || x.ms !== pw[i - 1].ms) pp = i + 1;
    x.d.powerMs = x.ms;
    x.d.powerPlace = pp;
    x.d.powerPoints = WRS.powerPoints[pp - 1] || 0;
  });
  for (const d of list) {
    if (d.powerPoints == null) { d.powerPoints = 0; d.powerMs = null; d.powerPlace = null; }
    d.points = d.eventPoints + d.powerPoints;
  }
  return list;
}

/** The season's standings from its rounds' classifications ([{no, rows}]): each driver's points, best WRS.countRounds
 *  rounds counted; ties by most wins, then most 2nds, and so on, then all their points. -> [{steamId, name, country,
 *  points, all, rounds: {no: {place, points, dropped}}, wins, place}]. */
export function standings(rounds) {
  const by = new Map();
  for (const r of rounds) {
    for (const x of r.rows || []) {
      const d = by.get(x.steamId) || { steamId: x.steamId, name: x.name, country: x.country, avatar: x.avatar, team: x.team || null, rounds: {} };
      d.name = x.name || d.name;
      d.rounds[r.no] = { place: x.place, points: x.points };
      by.set(x.steamId, d);
    }
  }
  const list = [...by.values()].map((d) => {
    const got = Object.entries(d.rounds).map(([no, v]) => ({ no: +no, ...v })).sort((a, b) => b.points - a.points || a.no - b.no);
    got.forEach((v, i) => { d.rounds[v.no].dropped = i >= WRS.countRounds; });
    const places = Object.values(d.rounds).map((v) => v.place);
    return { ...d, points: got.slice(0, WRS.countRounds).reduce((a, v) => a + v.points, 0), all: got.reduce((a, v) => a + v.points, 0),
      wins: places.filter((p) => p === 1).length, placesSorted: places.slice().sort((a, b) => a - b) };
  });
  const cmpPlaces = (a, b) => {
    for (let k = 0; k < Math.max(a.length, b.length); k++) {
      const x = a[k] ?? Infinity, y = b[k] ?? Infinity;
      if (x !== y) return x - y;
    }
    return 0;
  };
  list.sort((a, b) => b.points - a.points || cmpPlaces(a.placesSorted, b.placesSorted) || b.all - a.all
    || String(a.name).localeCompare(String(b.name)));
  list.forEach((d, i) => {
    const p = list[i - 1];
    d.place = i && p.points === d.points && !cmpPlaces(p.placesSorted, d.placesSorted) && p.all === d.all ? p.place : i + 1;
  });
  for (const d of list) delete d.placesSorted;
  return list;
}
