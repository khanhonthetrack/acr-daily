// Ranked rallies (the app's MULTIPLAYER › RANKED; "live rallies" in the code; docs/ranked-and-custom.md): ACR Daily's own scheduled
// rallies, in the app only, as iRacing's official races, run as a real rally: one car starting at a time.
//
// Four series, each a car class (SERIES): a session every hour from LIVE_FROM, the series in turn, so each series every
// 4 hours. Each series races in one country a week (Monday 00:00 UTC to the next; the four in four countries),
// each session there on 3 stages drawn at its hour, with its weather and time of day: nobody can prepare them.
//
//   hour - 30 min   registration opens (the app: REGISTER, with the car of the class)
//   hour            registration closes; the rally is drawn and the start list published (the dailies' rating, best
//                   first; the drivers without one after, by registration): the drivers press DRIVE (the app sets the
//                   game up)
//   hour + 3 min    the first turn: the top-ranked driver has LIVE.turnMs (20 s) to start SS1
//
// Turns, not slots: one driver's turn at a time. A turn opens when the turn before it ends: at its driver's start, or
// at the end of their 20 s without one. Missed (no start in the turn): to the end of that stage's queue (ready again
// from the turn's end; out after LIVE.maxMoves moves: SS1 did not start, a later stage DNF); a turn the driver's own app was
// not told of (the database refused it) goes by the same, without counting: LIVE.awayMs. Started before the turn
// (on red): the run counts, with the seconds jumped (to when the turn would have opened) added to the stage, so it
// gains nothing. A start whose time is before the turn's end, on its way to the server when the queue moved on, is
// taken as in its turn. After a stage, a LIVE.breakMs (3 min) break, then the driver joins the next stage's queue:
// whoever is ready first, first. The app shows each driver's place in a window over the game (red lights while they
// wait, green with 20 s on their turn); a start counts as the ranked run when the app follows the session on that
// stage (no button to press).
//
// A session's rally is a league event of a hidden holder of kind 'live' (one a series), open to its entrants only
// (only_ids), as a cup match is: DRIVE, the judging, the official times, the DNFs and the standings are the leagues'
// (src/leaguesapi.js writes liveStart with each stage's start). RANK counts it with 6 or more signed up (src/rankpoints.js).
// Ghost cars: the app joins the live relay in a room of the session's own (live/relay.py), so only its drivers see each
// other. Nothing runs in the cron: a session is published by the first request after its hour, and the turns move on
// whenever the session is looked at (every entrant's app asks every 2 to 10 s, as near as its turn is).
//
//   GET  /api/liverallies                          the series, and their sessions from the one under way to 10 h on
//   GET  /api/liverallies/:series/:starts          a session: its registrations, then its rally, queues, standings,
//                                                  my next turn, whether the results are out
//   POST /api/liverallies/:series/:starts/signup {car}    register (or change the car), in the 30 minutes before the hour
//   POST /api/liverallies/:series/:starts/withdraw        before the hour
//   POST /api/liverallies/:series/:starts/queue {no, finishedAt}   stage `no` - 1 finished: in stage `no`'s queue after the break
//   POST /api/liverallies/:series/:starts/dnf {no, reason}  a stage of it driven outside it: my entry a DNF (outRun)
//   GET  /api/liverallies/:series/:starts/chat?after=id     the session's chat: the lines after id (none: the latest)
//   POST /api/liverallies/:series/:starts/chat {body}       write a line (its drivers only: chatApi)
//
// Every start on a session's stages counts (nobody prepares them): the leagues' DNFs (a restart, retiring, a stage
// started twice, settings changed once the rally runs, no official time from the game: the wrong mode) and, from the
// app, a run on one of its stages before the driver's run on it that belongs to no mode (practice: not this session's,
// not a counted daily's, not the time trial's): a DNF, before the entry is made too (outRun).

import { jsonText } from './nopicture.js';
import { N_ } from './i18n.js';
import { anyCar, CARS, carByName } from './cars.js';
import { modCar } from './modset.js';
import { TIMES } from './conditions.js';
import { cached, nearby } from './cache.js';
import { drawStages } from './cups.js';
import { whenBusy } from './dbmeter.js';
import { TEAM_COLS, withTeams } from './drivers.js';
import { classBar, ratingBar } from './classlock.js';
import { carsForm, catalog, checkEvent, classInEvent, DEFAULT_RULES, eventCars, siteCatalog, entryState, newCode, normCode, OFFICIAL_OWNER, RALLIES, text } from './leagues.js';
import { eventOut, eventsRows, eventsStandings, holderMemberStmt, matchRead, matchStmts, routesRows } from './leaguesapi.js';
import { drawWeather } from './officialleagues.js';
import { badWord } from './wordfilter.js';
import { clash, giveManyWhenStmts } from './credits.js';
import { rankRule } from './rankpoints.js';
import { awardStmt, itemOf } from './shop.js';
import { notesOf, notesToken } from './copilot.js';
import { countedStandings, itineraryAt, loadItineraries, withItinerary, WRS, wrsArt, wrsByHolder, wrsDue, wrsListed, wrsSeries } from './wrs.js';
import { worldPlaces } from './rating.js';

/** An event row's stage count (league_events.stages: JSON, or already parsed). */
function stagesOf(ev) {
  try {
    const v = typeof ev.stages === 'string' ? JSON.parse(ev.stages || '[]') : ev.stages;
    return Array.isArray(v) ? v.length : 0;
  } catch { return 0; }
}

const MIN = 60000, HOUR = 3600000, WEEK = 7 * 24 * HOUR;
const MONDAY = Date.UTC(1970, 0, 5);          // (a Monday: the weeks start on Mondays, 00:00 UTC, as the time trial's)

export const LIVE = {
  everyMs: HOUR,               // a session every hour, the four series in turn: each series every 4 hours
  signupMs: 30 * MIN,          // registration opens this long before the hour
  firstStartMs: 3 * MIN,       // the first turn this long after the hour (time to start the game and get ready; 5 min to 24 Nov 2026: the user, "5 is too long")
  turnMs: 20000,               // a driver's turn: this long to start (the app's green light)
  earlyMs: 2000,               // a start this much before its turn still counts as in it (the game's countdown, the clocks)
  // a start this much after its turn ended (missed: sent to the end, or out) still counts as in that turn. Without it a
  // start 4 s late was judged against the driver's next turn at the end of the queue, a "jump start" of 17 minutes
  // (Secret Santa 5 Dec 2026: Tommy, keseso_SO, HUGUIS487, oldtimer44, 4-7 s late; the user had the penalties taken off)
  lateMs: 10000,
  breakMs: 3 * MIN,            // between stages: a driver joins the next stage's queue this long after their finish
  maxMoves: 3,                 // a turn missed, sent to the end this many times, and missed again: out
  // a turn its driver's own app was not told of in its first half goes by without counting (1 Jan 2027: looks refused, and drivers
  // a DNF for turns no app had shown), unless they are away: their app silent for awayMs before it, or never heard of in this
  // queue. live_slots.told_at has when, from their own looks: once a turn, and every noteMs while they wait
  awayMs: 3 * MIN, noteMs: 30000,
  // after the first stage nobody is out sooner than this after their first missed turn: with hardly anyone left in the queue
  // three turns go by in a minute, and a game that hung needs longer to start again (#266, 1 Jan 2027). live_slots.missed_at
  graceMs: 5 * MIN,
  writes: 30,                  // the turns written at most this many statements a look (D1's free plan: 50 queries a request)
  openMs: 105 * MIN,           // the session closes this long after the hour (unfinished: DNF)
  stages: 3,
  maxKm: 30,                   // the three stages within this many km when the rally has them
  stageGapMin: 20,             // SS2 and SS3 start this much later in the day than the stage before (time stands still)
  aheadMs: 10 * HOUR,          // GET /api/liverallies lists the sessions starting within this
  recentMs: 7 * 24 * HOUR,     // ...and the ones over within this, with their results (recent: the app's RESULTS)
  // how often the app asks again (2: my turn near; far: 7 or more before me, or my break 2 min and more: 5 and 10 s for everybody were a tenth of
  // all the database was asked on 1 Jan 2027, the evening it refused one question in ten, #257)
  pollS: { turn: 2, wait: 5, far: 10, running: 20, signup: 30, idle: 60 },
  // the session's chat (chatApi): a line this long at most, one a driver every gapMs, maxLines a session (then full),
  // `page` lines an answer; the app asks for new ones every pollS (and every idle s once the session is over)
  chat: { maxLen: 200, gapMs: 2000, maxLines: 500, page: 100, pollS: 4,
    keepMs: 2 * HOUR },        // a session's chat erased this long after its hour (it closes 1:45 after: trimChat)
};

// Four series, modern and historic in turn, one an hour: Rally2 (2018-2022), the Rally4 Junior Cup (one make: Peugeot
// 208 Rally4), the 1970s Group 4 (H1: Stratos, 131 Abarth, Quattro Gr.4) and the 1960s heroes (H3: Mini Cooper S,
// Fulvia HF, Giulia GTA Junior). turn: its place in the hourly rotation (Rally2 and Group 4 Classics on the even hours
// from LIVE_FROM, as when they were two every 2 hours: their sessions stay where they were); shift: its country a week
// (RALLIES[(week + shift) % 4]: the four in four countries every week). logo: client/acr_daily/series/<key>.png
export const SERIES = [
  { key: 'rally2', holder: 'liverly2', name: 'Rally2', about: 'Modern Rally2 cars', carClass: 'Rally2/R5', turn: 0, shift: 0 },
  { key: 'junior', holder: 'livejunr', name: 'Rally4 Junior Cup', about: 'One make, one chance: the Peugeot 208 Rally4', carClass: 'Rally4', turn: 1, shift: 2 },
  { key: 'classic', holder: 'livegrp4', name: 'Group 4 Classics', about: 'The 1970s legends', carClass: 'H1', turn: 2, shift: 1 },
  { key: 'sixties', holder: 'livehist', name: 'Sixties Heroes', about: 'Minis, Fulvias and GTAs: the 1960s giant-killers', carClass: 'H3', turn: 3, shift: 3 },
];
// Special events: one-off ranked rallies run as a session (the same sign-up, start list, turns, DRIVE, judging and
// results), each at its own time and not on the hourly grid (the user, 25 Nov 2026: "a one-off SPECIAL EVENT with a
// special logo ... Skoda Saturday Challenge ... this Saturday 12:00 UK time ... Entry is free but any non-DNF gets 50
// coins ... people can sign up early, anytime ... 4 stages of Greece (everything else hidden)"). Each:
//   starts       its hour (ms, UTC)            signupFrom  registration open from then to the start (not 30 min only)
//   rally        its country, every stage there (drawn at the start, with the weather and the time of day: hidden)
//   stages       how many                      maxKm      their length together at most
//   car          the one car (its name)        openMs     how long it runs from its hour
//   prize        credits for every driver who finishes it (not a DNF or a DSQ), paid once its results are out
//   listFrom     shown (RANKED, the website's home page) from then; listed until it is over and in RESULTS after
// logo: client/acr_daily/series/<key>.png / <key>-logo.png and the website's /series/<key>.webp (src/seriesimages.js)
export const SPECIALS = [
  { key: 'skoda', holder: 'livesk28', name: 'Skoda Saturday Challenge', special: true,
    about: 'One car, four stages of Greece: drawn at the start, nobody prepares them',
    car: 'Skoda Fabia RS Rally2', carClass: 'Rally2/R5', rally: 'Greece', stages: 4, maxKm: 45,
    starts: Date.UTC(2026, 10, 28, 12, 0), signupFrom: Date.UTC(2026, 10, 25, 0, 0), listFrom: Date.UTC(2026, 10, 25, 0, 0),
    openMs: 150 * MIN, prize: 50 },
  // the Secret Santa Event (the user, 28 Nov 2026: "two special events (its the same, but there are 2 timeslots) for next
  // week saturday: 12:00 UTC and 20:00 UTC ... 4 stages of sweden, but car is random and hidden. (For both times its a
  // random different car)"; "Every finisher gets a free santa emoji to their inventory"; all 20 cars; both can be
  // entered). mystery: the car drawn at the start from every car (MYSTERY until then), never the sister session's;
  // award: a shop item every finisher gets for good (src/shop.js)
  ...[['santa12', 'livesn12', 12, 'santa20'], ['santa20', 'livesn20', 20, 'santa12']].map(([key, holder, h, sister]) => ({
    key, holder, name: 'Secret Santa Event', slot: `${h}:00 UTC`, special: true, mystery: true, sister, award: 'badge:santa',
    about: 'Four stages of Sweden in a secret car: nobody knows it until the start. Every finisher gets the 🎅 Santa badge.',
    carClass: 'Mystery', rally: 'Sweden', stages: 4, maxKm: 45,
    starts: Date.UTC(2026, 11, 5, h, 0), signupFrom: Date.UTC(2026, 10, 28, 0, 0), listFrom: Date.UTC(2026, 10, 28, 0, 0),
    openMs: 150 * MIN })),
];
/** A mystery car's name until the start (SPECIALS mystery), and the cars it is drawn from (every car not held back). */
export const MYSTERY = 'Mystery car';
export const mysteryPool = () => CARS.filter((c) => !c.held).map((c) => c.name);
/** A mystery session's car: any of the pool but `not` (the sister session's), every one as likely. */
export const drawCar = (not = null, rand = Math.random) => {
  const pool = mysteryPool().filter((c) => c !== not);
  return pool[Math.floor(rand() * pool.length)];
};
export const isSpecial = (s) => !!(s && s.special);
/** A CUSTOM event (src/customevents.js): a special event's kind of session, its settings its maker's. */
export const isCustom = (s) => !!(s && s.custom);
const ALL_SERIES = () => [...SERIES, ...SPECIALS];
// (a World Rally Series session, src/wrs.js: a special event's kind, made from its key: wrs101a)
export const seriesOf = (key) => ALL_SERIES().find((s) => s.key === key) || wrsSeries(key) || null;
/** Is it a World Rally Series session (src/wrs.js)? */
export const isWrs = (s) => !!(s && s.wrs);
/** A session's event in /api/me/events (src/leaguesapi.js): its series' key and its hour, for the app. */
export const liveSessionOf = (ev) => {
  const c = /^cust(\d+)$/.exec(String(ev.league_id || ''));          // (a CUSTOM event's holder: src/customevents.js)
  if (c) return { series: `cu${c[1]}`, sessionStarts: ev.opens, special: true, custom: true };
  const lr = liveRulesOf(ev);                                         // (a championship's live round: its rules say whose)
  if (lr && customKey(lr.series)) return { series: lr.series, sessionStarts: ev.opens, special: true, custom: true, championship: true };
  const s = ALL_SERIES().find((x) => x.holder === ev.league_id) || wrsByHolder(ev.league_id, ev.opens);
  return s ? { series: s.key, sessionStarts: ev.opens, ...(isSpecial(s) ? { special: true } : {}) } : {};
};

// ------------------------------------------------------------------ CUSTOM events (src/customevents.js: their API)

/** An event's live turns (rules.live: a CUSTOM event's session, drawSession), or null. */
export function liveRulesOf(ev) {
  try {
    const r = ev && ev.rules ? (typeof ev.rules === 'string' ? JSON.parse(ev.rules) : ev.rules) : null;
    return r && r.live && typeof r.live === 'object' ? r.live : null;
  } catch { return null; }
}
/** Is an event a live session's rally (one car at a time, turns)? kind: its league's. A ranked or CUSTOM session's is
 *  in a hidden holder of kind 'live'; a championship's live round is in the championship itself (customevents.js),
 *  told by its rules (rules.live.series). */
export const isLiveEvent = (ev, kind) => kind === 'live' || !!customKey((liveRulesOf(ev) || {}).series);

/** A CUSTOM event's row (custom_events) as a series: a special event's kind (its own time, sign-up and length), its
 *  stages its maker's (spec), its turns its own (timing). */
export function customSeries(r) {
  if (!r) return null;
  let spec = null;
  try { spec = JSON.parse(r.spec); } catch { return null; }
  if (!spec || !Array.isArray(spec.stages)) return null;
  const car = spec.car ? anyCar(spec.car) : null;
  // (several classes, each with its own results: the user, 4 Dec 2026, "multi stage, multi country, and multiclass")
  const several = !car && Array.isArray(spec.car_classes) && spec.car_classes.length > 1 ? spec.car_classes : null;
  // (a championship's live round, 0073: its rally made in the championship, counted in its season if it has one)
  const champ = r.league_id ? { leagueId: r.league_id, seasonId: r.season_id ?? null } : null;
  return { key: `cu${r.id}`, holder: champ ? champ.leagueId : `cust${r.id}`, champ, id: r.id, name: r.name, about: r.about || '',
    custom: true, special: true,
    owner: r.owner, starts: r.starts, signupFrom: r.signup_from, listFrom: r.created, openMs: r.open_ms,
    rally: spec.rally, stages: spec.stages.length, car: spec.car || null,
    carClass: car ? car.cls : spec.car_class || (several ? several[0] : null), carClasses: several,
    cars: car ? null : eventCars(spec), carSpec: spec.cars || null, spec, timing: { turnMs: r.turn_ms, gapMs: r.gap_ms, breakMs: r.break_ms, firstStartMs: r.first_ms },
    maxDrivers: r.max_drivers, public: !!r.public, code: r.code, crew: !!r.crew, logo: r.logo || null, cancelled: !!r.cancelled };
}
/** A series' classes: a CUSTOM event's several, else its one (a one-car series: that car's). */
export const classesOf = (s) => (s.carClasses && s.carClasses.length ? s.carClasses
  : s.car ? [(anyCar(s.car) || {}).cls].filter(Boolean) : s.carClass ? [s.carClass] : []);
/** The cars a series may be driven in: its one car, else every car of its classes. */
export const carsOfSeries = (s) => (s.car ? [modCar(s.car)].filter(Boolean).concat(CARS.filter((c) => c.name === s.car)).slice(0, 1)
  // (exact cars: the World Rally Series' two WRCs, and the ones a CUSTOM event's maker picked, each in its class there)
  : s.cars ? s.cars.map(anyCar).filter(Boolean).map((c) => ({ ...c, cls: classInEvent({ cars: s.carSpec }, c.name) || c.cls }))
    : CARS.filter((c) => classesOf(s).includes(c.cls)));
const pickWords = (s) => `pick a ${classesOf(s).join(' or ')} car`;
/** The car of a series someone names (or gives the game's id of), or null: not one of its cars. */
const carOfSeries = (s, name) => { const list = carsOfSeries(s), own = carByName(name); return list.find((c) => c.name === name || c.id === name) || (own && list.find((c) => c.name === own.name)) || null; };
export const customKey = (key) => { const m = /^cu(\d{1,9})$/.exec(String(key || '')); return m ? +m[1] : null; };
/** The CUSTOM event of a series' key ('cu<id>'), or null. */
export async function customOf(env, key) {
  const id = customKey(key);
  return id ? customSeries(await env.DB.prepare('SELECT * FROM custom_events WHERE id = ?').bind(id).first()) : null;
}
/** Its logo's address (it changes with each new one), or null. */
export const customLogoUrl = (s) => (s && s.logo ? `/c/${s.id}/logo?v=${s.logo}` : null);
/** Its rules as the app reads them (liverally.rules_of). */
const customRules = (s) => ({ signupMin: null, firstStartMin: s.timing.firstStartMs / MIN, turnS: s.timing.turnMs / 1000,
  earlyS: LIVE.earlyMs / 1000, breakS: s.timing.breakMs / 1000, gapS: s.timing.gapMs / 1000, maxMoves: LIVE.maxMoves,
  stages: s.stages });
/** What a session's view says of its CUSTOM event (its code: to its maker only). */
export const customOut = (s, sid) => ({ id: s.id, name: s.name, about: s.about, owner: s.owner, mine: !!sid && sid === s.owner,
  public: s.public, crew: s.crew, maxDrivers: s.maxDrivers, logo: customLogoUrl(s), cancelled: s.cancelled, page: `/c/${s.id}`,
  gapS: s.timing.gapMs / 1000, ...(sid && sid === s.owner ? { code: s.code } : {}) });
/** Whether a CUSTOM event's session is shown whole: a public one, else to its maker, its sign-ups (bySid: steam id ->
 *  live_signups row) and whoever has its code. */
export const privateSeen = (s, sid, bySid, code) => !!(s.public || (sid && (sid === s.owner || bySid.has(sid)))
  || (code && normCode(code) === s.code));
const NOTES_AFTER_MS = 2 * 3600000;    // a crew driver's notes link after the session has closed
/** A CUSTOM crew event driver's private notes link (/n/<token>, src/casual.js notesFor): the phone co-driver's page.
 *  -> null (unknown, or over), {wait: true, ...} before the session's stages are drawn, else {stage, car, notes,
 *  stages: [{no, name}], no (the stage shown, 1..), cur (the driver's stage now: the first not done)}. ss: a stage asked
 *  for (the page's SS buttons), else the driver's own. */
export async function crewNotesFor(env, token, now, ss = null) {
  const u = await env.DB.prepare('SELECT series, starts, steam_id, car FROM live_signups WHERE notes_token = ?').bind(token).first();
  if (!u) return null;
  const s = await customOf(env, u.series);
  if (!s || s.cancelled || now > timesOf(u.starts, s).closes + NOTES_AFTER_MS) return null;
  const row = await sessionRow(env, u.series, u.starts);
  const name = s.name || 'ACR DAILY';
  if (!row || !row.event_id) return { wait: true, title: name, car: u.car ? { name: u.car } : null };
  const ev = await env.DB.prepare('SELECT * FROM league_events WHERE id = ?').bind(row.event_id).first();
  if (!ev) return null;
  const o = eventOut(ev, await routesRows(env), now);
  const st = o.stages || [];
  if (!st.length) return null;
  const e = await env.DB.prepare('SELECT done FROM league_entries WHERE event_id = ? AND steam_id = ?').bind(ev.id, u.steam_id).first();
  const cur = Math.min(st.length, Math.max(1, ((e && e.done) || 0) + 1));
  const no = Number.isInteger(+ss) && +ss >= 1 && +ss <= st.length ? +ss : cur;
  const x = st[no - 1];
  return { title: name, stage: { stageName: x.name, menuName: x.name, rally: x.rally, track: x.track },
    car: u.car ? { name: u.car } : null, notes: (x.stageId && notesOf(x.stageId)) || [],
    stages: st.map((y) => ({ no: y.no, name: y.name })), no, cur };
}

/** A crew event driver's notes link, for its SIT IN: as copilot.js seatOf. The seat is open until the event starts, as
 *  its registration. */
export async function crewSeatOf(env, token, me, now) {
  const u = await env.DB.prepare(`SELECT u.*, p.name, c.name AS co_name, x.phone AS co_phone FROM live_signups u
    JOIN players p ON p.steam_id = u.steam_id LEFT JOIN players c ON c.steam_id = u.partner AND u.paired = 1
    LEFT JOIN live_signups x ON x.series = u.series AND x.starts = u.starts AND x.steam_id = u.partner AND u.paired = 1
    WHERE u.notes_token = ?`).bind(token).first();
  if (!u || (u.role || 'driver') !== 'driver') return null;
  const s = await customOf(env, u.series);
  if (!s || !s.crew) return null;
  const sid = me ? me.steam_id : null;
  const mine = !!(sid && u.paired && u.partner === sid && u.co_phone);
  const out = { kind: 'crew', s, row: u, driver: u.name, codriver: u.paired ? u.co_name || null : null, mine,
    open: !s.cancelled && now < u.starts, why: null };
  if (!out.open || mine) return out;
  if (sid && u.steam_id === sid) return { ...out, why: N_('this is your own link: someone else reads the notes for you') };
  if (u.paired) return { ...out, why: N_('this crew has a co-driver already') };
  if (sid) {
    const r = await env.DB.prepare('SELECT role, paired FROM live_signups WHERE series = ? AND starts = ? AND steam_id = ?').bind(s.key, u.starts, sid).first();
    if (r && (r.role || 'driver') === 'driver') return { ...out, why: N_('you are registered as a driver in this event') };
    if (r && r.paired) return { ...out, why: N_('you are in another crew of this event already') };
  }
  return out;
}

/** SIT IN (on) or leave the seat of a crew event's driver: registered as their co-driver and a crew at once (the event's
 *  own rules on who may register hold; the driver's link stands for its code). -> {ok} | {error, status} | null. */
export async function takeCrewSeat(env, token, me, on, now) {
  const c = await crewSeatOf(env, token, me, now);
  if (!c) return null;
  if (!c.open) return { error: 'registration closed at the start: you can still read the notes', status: 409 };
  const { s, row: u } = c, sid = me.steam_id;
  if (!on) {
    if (c.mine) await env.DB.batch(outOfCrew(env, s, u.starts, sid));
    return { ok: true };
  }
  if (c.mine) return { ok: true };
  if (c.why) return { error: c.why, status: 409 };
  const r = await customAction(env, s, u.starts, me, 'signup', { role: 'codriver', code: s.code }, now);
  if (r.error) return r;
  await env.DB.batch([
    ...pairStmts(env, s, u.starts, sid, u.steam_id),
    env.DB.prepare(`UPDATE live_signups SET phone = 1 WHERE series = ?1 AND starts = ?2 AND steam_id = ?3 AND paired = 1 AND partner = ?4`)
      .bind(s.key, u.starts, sid, u.steam_id),
    // (someone else was faster: not left registered on their own, with no game)
    env.DB.prepare(`DELETE FROM live_signups WHERE series = ?1 AND starts = ?2 AND steam_id = ?3 AND paired = 0`).bind(s.key, u.starts, sid)]);
  const after = await crewSeatOf(env, token, me, now);
  return after && after.mine ? { ok: true } : { error: 'this crew has a co-driver already', status: 409 };
}

/** A driver and a co-driver made one crew; anyone else who asked either of them is on their own again. Only when neither
 *  is in a crew. */
const pairStmts = (env, s, starts, a, b) => [
  env.DB.prepare(`UPDATE live_signups SET partner = NULL WHERE series = ?1 AND starts = ?2 AND paired = 0 AND partner IN (?3, ?4)
    AND steam_id NOT IN (?3, ?4)`).bind(s.key, starts, a, b),
  env.DB.prepare(`UPDATE live_signups SET partner = CASE steam_id WHEN ?3 THEN ?4 ELSE ?3 END, paired = 1
    WHERE series = ?1 AND starts = ?2 AND steam_id IN (?3, ?4)
      AND (SELECT COUNT(*) FROM live_signups WHERE series = ?1 AND starts = ?2 AND steam_id IN (?3, ?4) AND paired = 0) = 2`)
    .bind(s.key, starts, a, b)];
/** Out of the event: the sign-up gone, the partner (or the one asked) on their own again. */
const outOfCrew = (env, s, starts, sid) => [
  env.DB.prepare('DELETE FROM live_signups WHERE series = ? AND starts = ? AND steam_id = ?').bind(s.key, starts, sid),
  env.DB.prepare('UPDATE live_signups SET partner = NULL, paired = 0, signal = NULL WHERE series = ? AND starts = ? AND partner = ?')
    .bind(s.key, starts, sid)];

/** A crew event's sign-ups as one of them sees it: my role, my partner (asked or paired), who asked me, who is still
 *  looking (drivers, co-drivers), the crews, and my partner's link details (voice). */
function crewView(all, bySid, sid, person) {
  const mine = sid ? bySid.get(sid) : null;
  const look = (role) => all.filter((u) => (u.role || 'driver') === role && !u.paired)
    .map((u) => ({ ...person(u), asked: u.partner || null }));
  const partner = mine && mine.partner ? bySid.get(mine.partner) : null;
  return {
    role: mine ? mine.role || 'driver' : null, paired: !!(mine && mine.paired),
    // (phone: a co-driver on a phone, sat in from the notes page: no game, so no voice link)
    partner: partner && partner.phone ? { ...person(partner), phone: true } : person(partner),
    askedMe: mine && !mine.paired ? all.filter((u) => u.partner === sid && !u.paired && u.steam_id !== sid).map(person) : [],
    drivers: look('driver'), codrivers: look('codriver'),
    crews: all.filter((u) => (u.role || 'driver') === 'driver' && u.paired && bySid.get(u.partner))
      .map((u) => ({ driver: person(u), codriver: person(bySid.get(u.partner)), car: u.car })),
    signal: mine && mine.paired && partner ? partner.signal || null : null,
    // (a driver's private notes link: a co-driver on a phone, theirs or as well as the one in the game)
    ...(mine && (mine.role || 'driver') === 'driver' && mine.notes_token ? { notesUrl: '/n/' + mine.notes_token } : {}),
  };
}

/** A session's turns, as its event has them: a CUSTOM event's own (its rules.live: src/customevents.js), else LIVE's.
 *  {turnMs, earlyMs, gapMs (the next turn at least this long after the one before opened), breakMs, firstStartMs,
 *  maxMoves}. */
export function timingOf(ev) {
  let r = null;
  try { r = ev && ev.rules ? (typeof ev.rules === 'string' ? JSON.parse(ev.rules) : ev.rules).live : null; } catch { r = null; }
  const n = (v, d) => (Number.isFinite(+v) && +v >= 0 ? Math.round(+v) : d);
  // (breaks: a longer break before some stages, {stage index: ms}: the World Rally Series' service park before SS4)
  const breaks = {};
  if (r && r.breaks && typeof r.breaks === 'object') for (const [k, v] of Object.entries(r.breaks)) if (n(v, null) != null) breaks[+k] = n(v, 0);
  return { turnMs: n(r && r.turnMs, LIVE.turnMs) || LIVE.turnMs, earlyMs: LIVE.earlyMs, gapMs: n(r && r.gapMs, 0),
    breakMs: n(r && r.breakMs, LIVE.breakMs), breaks, firstStartMs: n(r && r.firstStartMs, LIVE.firstStartMs), maxMoves: LIVE.maxMoves };
}
/** The break before stage index `no` (1..: SS<no + 1>): its own (breaks), else the session's. */
export const breakBefore = (T, no) => (T.breaks && T.breaks[no] != null ? T.breaks[no] : T.breakMs);
/** The special events listed at `now` (from listFrom to their close), the World Rally Series' sessions among them. */
export const specialsAt = (now) => [...SPECIALS.filter((s) => now >= s.listFrom && now < timesOf(s.starts, s).closes), ...wrsListed(now)];

/** For the testers only, for now: the app's test builds (a four-part version, User-Agent "ACR-Daily/0.1.5.32 public"),
 *  never a release, the website or anyone else, until LIVE_PUBLIC (wrangler.toml) is "1". The app shows LIVE in its test
 *  builds only too (client/acr_daily/liverally.py ON). */
export const testersOnly = (env, req) => env.LIVE_PUBLIC !== '1'
  && !/^ACR-Daily\/\d+\.\d+\.\d+\.\d+ /.test((req && req.headers && req.headers.get('User-Agent')) || '');

/** When live rallies start (LIVE_FROM in wrangler.toml, YYYY-MM-DD), in ms; null: off. */
export function liveFrom(env) {
  const v = String(env.LIVE_FROM || '');
  const t = v ? Date.parse(v.includes('T') ? v : `${v}T00:00:00Z`) : NaN;   // (a day, or the first session's time)
  return Number.isFinite(t) ? t : null;
}

/** The series whose session is at `starts` (an exact hour from the anchor), or null. */
export function seriesAt(starts, anchor = 0) {
  if (!Number.isInteger(starts) || (starts - anchor) % LIVE.everyMs) return null;
  const k = Math.round((starts - anchor) / LIVE.everyMs);
  return SERIES.find((s) => s.turn === ((k % SERIES.length) + SERIES.length) % SERIES.length) || null;
}

/** The sessions starting in [from, to] on the grid from anchor (LIVE_FROM: the first session, Rally2's; every
 *  LIVE.everyMs from it, the series in turn): [{series, starts}], in time order. */
export function sessionsBetween(from, to, anchor = 0) {
  const out = [];
  for (let t = anchor + Math.ceil((from - anchor) / LIVE.everyMs) * LIVE.everyMs; t <= to; t += LIVE.everyMs) {
    out.push({ series: seriesAt(t, anchor), starts: t });
  }
  return out;
}

/** The country a series races in the week of `t` (a special event: its own). */
export const rallyOfWeek = (s, t) => (s.rally ? s.rally : RALLIES[(Math.floor((t - MONDAY) / WEEK) + s.shift) % RALLIES.length]);

/** A session's times (ms); s: its series (a special event's own sign-up and length). */
export const timesOf = (starts, s = null) => ({ signupOpens: isSpecial(s) ? Math.min(s.signupFrom, starts) : starts - LIVE.signupMs,
  starts, firstStart: starts + (isCustom(s) ? s.timing.firstStartMs : LIVE.firstStartMs), closes: starts + ((s && s.openMs) || LIVE.openMs) });

/** upcoming (sign-up not open yet) / signup / running / over. */
export function phaseOf(starts, now, s = null) {
  const t = timesOf(starts, s);
  return now < t.signupOpens ? 'upcoming' : now < starts ? 'signup' : now < t.closes ? 'running' : 'over';
}

const hhmmss = (ms) => new Date(ms).toISOString().slice(11, 19);
const hhmm = (min) => `${String(Math.floor(min / 60) % 24).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}`;

/** What ACR Daily's own sessions (the hourly series, the specials, the World Rally Series) ask on top of an event's rules: the
 *  game's Complete start, every driver driving up to the start line, no Quick one that puts the car on it (the user, 28 Dec
 *  2026). The app's game mod sets it for the session and puts the driver's own back (client leagues.aids_asked). A CUSTOM
 *  event's rules are its maker's. */
const OWN_RULES = { start: 'complete' };

/** A session's rally, drawn (the week's country; another one only if it hasn't the stages): its stages on as many
 *  roads as it has, one weather for the three, a time of day (the dailies' odds), a service park before SS1 only (the
 *  damage carries through), the class's cars. Any stage of the country, a daily's or the time trial's too: the app tells
 *  each run's mode apart (START SSn for ranked, START OFFICIAL RALLY for a daily). -> checkEvent's value, or null. */
export function drawSession(s, starts, routes, rand = Math.random, car = null) {
  // (a CUSTOM event may be on the community's stages and in its cars; what the site draws by itself never is)
  const cat = isCustom(s) ? catalog(routes) : siteCatalog(routes);
  if (isCustom(s)) {                                   // (a CUSTOM event: its maker's stages, nothing drawn)
    const sp = s.spec;
    const c = checkEvent({ name: s.name, rally: (sp.rally || '').split(' · ')[0],
      ...carsForm(sp), rules: sp.rules, stages: sp.stages, hide: sp.hide, opens: starts, closes: timesOf(starts, s).closes }, cat, starts);
    if (c.error) return null;
    // (its turns: settle, queueFor and liveStart read them from the event, timingOf)
    // (series: which session it is, so a championship's live round is told apart from its other events: isLiveEvent)
    c.value.rules = { ...c.value.rules, live: { turnMs: s.timing.turnMs, gapMs: s.timing.gapMs, breakMs: s.timing.breakMs,
      firstStartMs: s.timing.firstStartMs, series: s.key } };
    return c.value;
  }
  if (s.fixed) {                                       // (a World Rally Series session: its round's stages, nothing drawn)
    const f = s.fixed;
    const byId = new Map(cat.rallies.flatMap((r) => (r.stages || []).map((x) => [x.stageId, x.track])));
    const stages = f.stages.map((x) => ({ track: byId.get(x.id), day: x.day || 1, service: !!x.service, weather: x.weather, time: x.time,
      ...(x.zone ? { zone: x.zone } : {}), ...(x.leg ? { leg: true } : {}), ...(x.power ? { power: true } : {}) }));
    if (stages.some((x) => !x.track)) return null;
    const c = checkEvent({ name: s.name, rally: s.rally.split(' · ')[0], cars: s.cars, byClass: false, rules: f.rules, stages,
      opens: starts, closes: timesOf(starts, s).closes }, cat, starts);
    if (c.error) return null;
    // (rejoin: the stage a driver who retired may start again at (rejoinApi); power: the power stage)
    c.value.rules = { ...c.value.rules, ...OWN_RULES, live: { breakMs: f.breakMs, breaks: f.breaks, series: s.key },
      ...(f.rejoin != null ? { rejoin: f.rejoin } : {}), ...(f.power != null ? { power: f.power } : {}) };
    return c.value;
  }
  const home = rallyOfWeek(s, starts);
  const total = TIMES.reduce((a, x) => a + x.weight, 0);
  let r = rand() * total, tod = TIMES[TIMES.length - 1];
  for (const x of TIMES) { r -= x.weight; if (r < 0) { tod = x; break; } }
  const [h, m] = tod.hour.split(':').map(Number);
  const n = (isSpecial(s) && s.stages) || LIVE.stages;
  // (a special event: its own country only, its own number of stages and its one car)
  for (const rally of isSpecial(s) ? [home] : [home, ...RALLIES.filter((x) => x !== home)]) {
    const weather = drawWeather(rally, rand);
    const template = Array.from({ length: n }, (_, k) => ({ day: 1, service: k === 0, weather,
      time: hhmm(h * 60 + m + k * LIVE.stageGapMin) }));
    const pool = (cat.rallies.find((x) => x.name === rally) || { stages: [] }).stages
      .map((x) => ({ track: x.track, stageId: x.stageId, lengthM: x.lengthM }));
    const stages = drawStages(pool, template, new Set(), (isSpecial(s) && s.maxKm) || LIVE.maxKm, rand, { twice: true });
    if (!stages) continue;
    const name = isSpecial(s) ? `${s.name} · ${rally}${s.slot ? ` · ${s.slot}` : ''}` : `${s.name} · ${rally} · ${hhmm(new Date(starts).getUTCHours() * 60)} UTC`;
    // (a mystery car: the one drawn for it)
    const c = checkEvent({ name, rally, ...(car || s.car ? { car: car || s.car } : { carClass: s.carClass }), rules: DEFAULT_RULES, stages,
      opens: starts, closes: timesOf(starts, s).closes }, cat, starts);
    if (!c.error) return { ...c.value, rules: { ...c.value.rules, ...OWN_RULES } };
  }
  return null;
}

/** A sign-up that drives (u.: live_signups): every one but a CUSTOM crew event's co-drivers. */
export const DRIVER_ROW = "COALESCE(u.role, 'driver') = 'driver'";

const sessionRow = (env, key, starts) => env.DB.prepare('SELECT * FROM live_sessions WHERE series = ? AND starts = ?').bind(key, starts).first();

/** The series' holder (a hidden league of kind 'live', run by ACR Daily), made the first time. */
export const holderStmt = (env, s, now) => env.DB.prepare(`INSERT OR IGNORE INTO leagues (id, name, about, owner, public, code, created, kind, official)
  VALUES (?, ?, ?, ?, 0, ?, ?, 'live', 1)`).bind(s.holder, s.name, s.about, OFFICIAL_OWNER.id, newCode(), now);

/** In front of a sign-up's or a withdrawal's statements: all of them written, or none once the session is being published.
 *  The start list is read right after live_sessions has its row, so a sign-up of half a second before the hour that waited for
 *  the database was told "registered" and was not on it. (The insert finds nothing before that, and its own key after: clash.)
 *  ask(all of them): asks them, with what it likes after them (sessionView). -> what it gave, or false: closed. */
async function beforeStart(env, s, starts, stmts, ask = (all) => env.DB.batch(all)) {
  const shut = env.DB.prepare(`INSERT INTO live_sessions (series, starts, event_id, created)
    SELECT series, starts, event_id, created FROM live_sessions WHERE series = ? AND starts = ?`).bind(s.key, starts);
  try { return await ask([shut, ...stmts]); } catch (e) {
    if (clash(e) && /live_sessions/.test(String(e && e.message))) return false;
    throw e;
  }
}

const CLAIM_MS = 30000;        // a claim on a session's publishing is taken over after this long
const READY_MS = 2 * MIN;      // published late (the database refusing): the first turn this long after it at least, to load the game
/** Publish a session at (or after) its hour, once: its rally drawn, its event made for the drivers signed up, SS1's start
 *  list. The first request after the hour does it (a claim on live_sessions: another one meanwhile sees it under way;
 *  one stalled for CLAIM_MS is taken over). -> its event id (0: nobody signed up, or no itinerary), or null: under way, or
 *  not drawn yet. Refused by the database: thrown, and the next look tries again at once. */
export async function publish(env, s, starts, now, rand = Math.random) {
  if (isCustom(s) && s.cancelled) return 0;           // (a CUSTOM event called off: never run)
  // what it is drawn from, read before the claim: refused here, nobody waits for a claim
  // (a World Rally Series session: its round's stages, from the itineraries kept off the repository: src/wrs.js)
  const drawn = isWrs(s) && !s.fixed ? withItinerary(s, await loadItineraries(env, now)) : s;
  const routes = await routesRows(env);
  // (a CUSTOM event on a mod's stage or in its car: a Worker whose first look at the mods was refused goes on without any,
  // mods.js freshMods, and there would be nothing to draw. Read again, or thrown. Imported here: mods.js needs this file too)
  if (isCustom(s) && !drawSession(s, starts, routes)) await (await import('./mods.js')).loadMods(env, now);
  const claim = await env.DB.prepare(`INSERT INTO live_sessions (series, starts, event_id, created) VALUES (?, ?, NULL, ?)
    ON CONFLICT(series, starts) DO UPDATE SET created = excluded.created
      WHERE live_sessions.event_id IS NULL AND live_sessions.created < ?`).bind(s.key, starts, now, now - CLAIM_MS).run();
  if (!claim.meta.changes) return ((await sessionRow(env, s.key, starts)) || {}).event_id ?? null;
  try { return await publishClaimed(env, s, starts, now, rand, drawn, routes); } catch (e) {
    // (the claim given back: every driver's app would wait for it otherwise, 30 s of the three minutes before the first turn)
    await whenBusy(() => env.DB.prepare(`UPDATE live_sessions SET created = 0 WHERE series = ? AND starts = ? AND event_id IS NULL AND created = ?`)
      .bind(s.key, starts, now).run(), { tries: 2, waitMs: 700 }).catch((x) => console.error('ranked: claim kept', s.key, starts, x));
    throw e;
  }
}

/** (publish) Its claim is ours: the start list, the rally drawn, the event made. */
async function publishClaimed(env, s, starts, now, rand, drawn, routes) {
  const done = (id) => env.DB.prepare('UPDATE live_sessions SET event_id = ? WHERE series = ? AND starts = ?').bind(id, s.key, starts).run();
  // the start list: the dailies' rating, best first (as a real rally's seeds), the drivers without one after (by sign-up)
  const { results: ups } = await env.DB.prepare(`SELECT u.steam_id, u.car FROM live_signups u JOIN players p ON p.steam_id = u.steam_id
      LEFT JOIN ratings r ON r.steam_id = u.steam_id
    WHERE u.series = ? AND u.starts = ? AND COALESCE(p.banned, 0) = 0 AND ${DRIVER_ROW}
    ORDER BY r.rating IS NULL, r.rating DESC, u.at, u.steam_id`).bind(s.key, starts).all();
  // (a CUSTOM crew event: every driver starts, with a co-driver or alone (4 Dec 2026, the user: "allow people to drive
  // alone"); the co-drivers ride with their drivers, on the list beside them, never as entrants of their own)
  // a mystery car: drawn now, never the sister session's (if it has drawn one)
  let car = null;
  if (s.mystery && ups.length) {
    const sis = s.sister ? await env.DB.prepare(`SELECT e.car FROM live_sessions ls JOIN league_events e ON e.id = ls.event_id
      WHERE ls.series = ? AND ls.event_id > 0`).bind(s.sister).first() : null;
    car = drawCar(sis && sis.car, rand);
  }
  if (ups.length && !drawn) console.error('wrs: no itinerary for', s.key, '(table wrs_itineraries)');
  const spec = ups.length && drawn ? drawSession(drawn, starts, routes, rand, car) : null;
  // (drivers, and nothing drawn for them: never "nobody came", which is for good. Tried again once this claim is old)
  if (!spec && ups.length && drawn) {
    console.error('ranked: nothing drawn for', s.key, starts, `(${ups.length} signed up, ${routes.length} routes)`);
    return null;
  }
  if (!spec) {
    await done(0);
    return 0;
  }
  const only = ups.map((u) => u.steam_id);
  // all or nothing, in one batch (a D1 batch is one transaction): the event (once: a publish taken over after a stall
  // finds it made), SS1's start list and the session's event, so a publish cut short leaves nothing half made
  const evId = `(SELECT id FROM league_events WHERE league_id = ?1 AND opens = ?2 AND only_ids IS NOT NULL ORDER BY id LIMIT 1)`;
  await env.DB.batch([
    ...(s.champ ? [] : [holderStmt(env, s, now)]),     // (a championship's live round: in the championship itself)
    ...only.map((sid) => holderMemberStmt(env, s.holder, sid, now)),
    // (exact cars in one table: the World Rally Series' two WRCs, cars + one_table)
    env.DB.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car, car_class, rules, stages, opens, closes,
        created, only_ids, hide, car_classes, cars, one_table)
      SELECT ?1, ?13, ?3, ?4, ?5, ?6, ?7, ?8, ?2, ?9, ?10, ?11, NULL, ?12, ?14, ?15
      WHERE NOT EXISTS (SELECT 1 FROM league_events WHERE league_id = ?1 AND opens = ?2 AND only_ids IS NOT NULL)`)
      .bind(s.holder, starts, text(spec.name, 60), spec.rally, spec.car, spec.car_class, JSON.stringify(spec.rules),
        JSON.stringify(spec.stages), timesOf(starts, s).closes, now, JSON.stringify(only),
        spec.car_classes ? JSON.stringify(spec.car_classes) : null, s.champ ? s.champ.seasonId : null,
        spec.cars ? JSON.stringify(spec.cars) : null, spec.one_table ? 1 : 0),
    env.DB.prepare(`INSERT OR IGNORE INTO live_slots (event_id, stage_no, steam_id, slot_at, created)
      SELECT ${evId}, 0, j.value, ?3, ?4 FROM json_each(?5) j ORDER BY j.key`)     // (in the start list's order: the turns')
      .bind(s.holder, starts, Math.max(starts + LIVE.firstStartMs, now + READY_MS), now, JSON.stringify(only)),
    env.DB.prepare(`UPDATE live_sessions SET event_id = ${evId} WHERE series = ?3 AND starts = ?2 AND event_id IS NULL`)
      .bind(s.holder, starts, s.key),
    // (a mystery car: everyone's sign-up gets it, the car their DRIVE and the lists show from now on)
    ...(s.mystery ? [env.DB.prepare(`UPDATE live_signups SET car = (SELECT car FROM league_events WHERE league_id = ?1 AND opens = ?2 AND only_ids IS NOT NULL ORDER BY id LIMIT 1)
      WHERE series = ?3 AND starts = ?2`).bind(s.holder, starts, s.key)] : []),
  ]);
  return ((await sessionRow(env, s.key, starts)) || {}).event_id ?? null;
}

/** When the turn a queue row had ended (null: none ended yet): a missed turn's (or the turn it was taken out in) at
 *  its moved_at; a started row whose turn came: its start, or its turn's opening when it started before it (on red). */
function endsOf(r, earlyMs = LIVE.earlyMs) {
  let t = r.moved_at ?? null;
  if (r.turn_at != null && r.started != null) {
    const e = r.started >= r.turn_at - earlyMs ? Math.max(r.turn_at, r.started) : r.turn_at;
    t = t == null ? e : Math.max(t, e);
  }
  return t;
}

/** One stage's queue at `now`, as its turns go (pure; see the top). rows: [{steam_id, rid (made in this order), slot_at
 *  (ready from), turn_at, started, moved, moved_at, prev_at, out, penalty_ms, told_at, entry (its league entry's status or null)}];
 *  first: when the stage's first turn opens (SS1: the hour + 5 min; null for a later stage: each driver's when ready);
 *  stage: 0.. A turn opens when the turn before it ended (endsOf) and its driver is ready (slot_at), to the first in the
 *  queue (slot_at, rid); it ends at its driver's start or LIVE.turnMs on. A row is on its turn while its turn_at is set
 *  and it has not started (one at a time).
 *  A turn that opened and ended since the last look (nobody got an answer for 80 s, 1 Jan 2027: four turns gone in one look,
 *  and its driver a DNF for turns no app was shown) goes by as any other, so a start made in it is judged as ever, but it
 *  takes nobody out: two of a driver's turns missed at most come from those (two: then liveStart knows it may have been any).
 *  One its driver's app was not told of in time, though heard of shortly before it (told_at, LIVE.awayMs), goes by too and is
 *  none of their missed ones: back in the queue from its end, `moved` as it was. After the first stage one missed within
 *  LIVE.graceMs of their first missed one (missed_at) takes nobody out either. No told_at (an app that never asks, a database
 *  without the column): every turn counts.
 *  -> {rows, each with state ('turn', 'waiting', 'break' (not ready yet), 'started', its out), turnAt, deadline, estAt
 *  (the latest its turn should open), ahead (turns before it); ops: what changed, in order, for settle: {op: 'retire',
 *  row, at} (an entry over: out of the queue; at: its turn ended then), {op: 'turn', row, at} (its turn opened),
 *  {op: 'miss', row, turnAt, from, at, moved} (missed: to the end, ready again from the turn's end), {op: 'out', row, out,
 *  turnAt, at} (missed too often), {op: 'jump', row, ms} (started on red: the seconds jumped)}. */
export function turnsOf(input, first, now, stage = 0, opt = null) {
  // (a CUSTOM event's own turns, timingOf: its turn's length, and a gap between two turns' openings, as a real rally's
  // start interval; LIVE's otherwise, no gap)
  const T = opt || { turnMs: LIVE.turnMs, earlyMs: LIVE.earlyMs, gapMs: 0, maxMoves: LIVE.maxMoves };
  const turnMs = T.turnMs, gapMs = T.gapMs || 0;
  const rows = input.map((r) => ({ ...r, turn_at: r.turn_at ?? null, moved_at: r.moved_at ?? null,
    moved: r.moved || 0, penalty_ms: r.penalty_ms || 0, state: null, turnAt: null, deadline: null, estAt: null, ahead: 0 }));
  const ops = [];
  const byQueue = (a, b) => a.slot_at - b.slot_at || a.rid - b.rid;
  const onTurn = () => rows.find((r) => r.turn_at != null && r.started == null && !r.out);
  const lastEnd = () => rows.reduce((t, r) => Math.max(t, endsOf(r, T.earlyMs) ?? -Infinity), first == null ? -Infinity : first);
  // (the last turn's opening: a turn missed has none left, its end (moved_at) less a turn instead)
  const lastOpen = () => (gapMs ? rows.reduce((t, r) => Math.max(t, r.turn_at ?? (r.moved_at != null ? r.moved_at - turnMs
    : -Infinity)), -Infinity) : -Infinity);
  for (const r of rows) {                              // an entry over before this stage (a DNF before it, a DSQ)
    if (!r.out && r.started == null && r.entry && r.entry !== 'running') {
      const at = r.turn_at != null ? now : null;
      Object.assign(r, { out: 'retired', moved_at: at ?? r.moved_at });
      ops.push({ op: 'retire', row: r, at });
    }
  }
  let shown = onTurn();                                // (the turn an earlier look opened)
  for (let n = 0; n < 5000; n++) {
    const cur = onTurn();
    if (cur) {
      const deadline = cur.turn_at + turnMs;
      if (now < deadline) break;                       // its turn
      const unseen = cur !== shown && !T.over;         // (opened and ended since the last look; over: nobody's turn any more)
      const untold = !T.over && cur.told_at != null && cur.told_at >= cur.turn_at - LIVE.awayMs
        && !(cur.told_at >= cur.turn_at && cur.told_at <= cur.turn_at + turnMs / 2);
      shown = null;
      if (cur.missed_at != null && cur.missed_at < cur.created) cur.missed_at = null;   // (from before they came back in: rejoin)
      const grace = !!stage && !T.over && cur.missed_at != null && deadline < cur.missed_at + LIVE.graceMs;
      if (cur.moved >= T.maxMoves && !unseen && !untold && !grace) {   // missed once too often: out
        const out = stage ? 'dnf' : 'dns';
        ops.push({ op: 'out', row: cur, out, turnAt: cur.turn_at, at: deadline });
        Object.assign(cur, { out, prev_at: cur.slot_at, moved_at: deadline });
      } else {                                         // missed: to the end, ready again from its turn's end
        const moved = untold || cur.moved >= (unseen ? 2 : T.maxMoves) ? cur.moved : cur.moved + 1;
        if (cur.missed_at === null && !untold) cur.missed_at = deadline;
        ops.push({ op: 'miss', row: cur, turnAt: cur.turn_at, from: cur.slot_at, at: deadline, moved });
        Object.assign(cur, { prev_at: cur.slot_at, slot_at: deadline, moved, moved_at: deadline, turn_at: null });
      }
      continue;
    }
    const head = rows.filter((r) => r.turn_at == null && !r.out).sort(byQueue)[0];
    if (!head) break;
    const open = Math.max(lastEnd(), head.slot_at, lastOpen() + gapMs);
    if (now < open) break;                             // (the next turn not open yet: a break)
    head.turn_at = open;                               // (one already started: its turn goes by at once)
    // (told "waiting" since then, by a look before the start that ended the last turn came in: not told of this one)
    if (head.told_at >= open) head.told_at = open - 1;
    ops.push({ op: 'turn', row: head, at: open });
  }
  for (const r of rows) {                              // the starts before their turns, now they came
    if (r.turn_at != null && r.started != null && r.started < r.turn_at - T.earlyMs && !r.penalty_ms) {
      // (exact to the millisecond, not rounded up to the second: the user, 5 Dec 2026, "Jump starts should also be exact")
      r.penalty_ms = Math.max(1, Math.round(r.turn_at - r.started));
      ops.push({ op: 'jump', row: r, ms: r.penalty_ms });
    } else if (r.turn_at != null && r.started != null && r.started > r.turn_at + turnMs && !r.penalty_ms) {
      // a start after its turn ended, still counted in it (LIVE.lateMs, liveStart): the seconds late added (the user,
      // 5 Dec 2026: "10 seconds grace but they are added the late penalty still"), exact to the millisecond, not
      // rounded ("Exact, 3.7, not rounded")
      r.penalty_ms = Math.max(1, Math.round(r.started - r.turn_at - turnMs));
      ops.push({ op: 'jump', late: true, row: r, ms: r.penalty_ms });
    }
  }
  // the view: the turn, then the queue (each at the latest a turn would take: a turn's length each, a started one none;
  // a gap between openings at least)
  const cur = onTurn();
  let est = lastEnd(), ahead = 0, prev = lastOpen();
  if (cur) {
    Object.assign(cur, { state: 'turn', turnAt: cur.turn_at, deadline: cur.turn_at + turnMs, estAt: cur.turn_at });
    est = cur.deadline;
    prev = cur.turn_at;
    ahead = 1;
  }
  for (const r of rows.filter((x) => x.turn_at == null && !x.out && x.started == null).sort(byQueue)) {
    const at = Math.max(est, r.slot_at, prev + gapMs);
    Object.assign(r, { state: now < r.slot_at ? 'break' : 'waiting', estAt: at, ahead });
    if (!ahead) Object.assign(r, { turnAt: at, deadline: at + turnMs });
    est = at + turnMs;
    prev = at;
    ahead += 1;
  }
  for (const r of rows) if (!r.state) Object.assign(r, { state: r.out || 'started', turnAt: r.turn_at });
  rows.sort((a, b) => (a.turn_at ?? Infinity) - (b.turn_at ?? Infinity) || byQueue(a, b));
  return { rows, ops };
}

/** The turns of an event's stages moved on (turnsOf), and what writes it, for one batch, each change guarded to the row as it was
 *  (two looks at the same moment write it once; a start that came in between is not moved): turns opened, the ones who
 *  missed theirs to the end of the queue or out (a later stage's entry then a DNF), a jump start's seconds on that stage
 *  (a league_penalties row by ACR Daily), the entries over taken out. At most LIVE.writes statements a look (the rest the
 *  next look: the turns come out the same from what was written). all: the event's queue rows (sessionView).
 *  -> {turns: [per stage: turnsOf's rows] for the view, stmts}. */
export function settle(env, ev, all, now) {
  const n = JSON.parse(ev.stages).length;
  const out = [], stmts = [];
  let full = now > ev.closes;                          // (over: nothing moves any more)
  const T = { ...timingOf(ev), over: full };
  for (let no = 0; no < n; no++) {
    const q = turnsOf(all.filter((r) => r.stage_no === no), no === 0 ? ev.opens + T.firstStartMs : null,
      Math.min(now, ev.closes), no, T);
    out.push(q.rows);
    const key = (r) => [ev.id, no, r.steam_id];
    // (a turn opened and missed in this same look: written as the miss alone)
    const ops = q.ops.filter((o, i) => !(o.op === 'turn' && q.ops.slice(i + 1).some((x) => x.row === o.row && x.turnAt === o.at)));
    for (const o of ops) {
      if (full) break;
      const add = [];
      if (o.op === 'turn') {
        add.push(env.DB.prepare(`UPDATE live_slots SET turn_at = ?1${o.row.told_at === undefined ? '' : ', told_at = MIN(told_at, ?1 - 1)'}
          WHERE event_id = ?2 AND stage_no = ?3 AND steam_id = ?4 AND turn_at IS NULL AND out IS NULL AND slot_at = ?5`)
          .bind(o.at, ...key(o.row), o.row.slot_at));
      } else if (o.op === 'miss') {
        add.push(env.DB.prepare(`UPDATE live_slots SET slot_at = ?1, moved = ?7, moved_at = ?1, prev_at = ?2, turn_at = NULL${o.row.missed_at == null ? '' : ', missed_at = CASE WHEN missed_at >= created THEN missed_at ELSE ?8 END'}
          WHERE event_id = ?3 AND stage_no = ?4 AND steam_id = ?5 AND started IS NULL AND out IS NULL AND slot_at = ?2
            AND COALESCE(turn_at, ?6) = ?6`).bind(o.at, o.from, ...key(o.row), o.turnAt, o.moved,
            ...(o.row.missed_at == null ? [] : [o.row.missed_at])));
      } else if (o.op === 'out') {
        add.push(env.DB.prepare(`UPDATE live_slots SET out = ?1, moved_at = ?2, prev_at = slot_at, turn_at = ?3 WHERE event_id = ?4
          AND stage_no = ?5 AND steam_id = ?6 AND started IS NULL AND out IS NULL AND COALESCE(turn_at, ?3) = ?3`)
          .bind(o.out, o.at, o.turnAt, ...key(o.row)));
        if (no) {
          // ("again" for one back for this stage already: rejoin is once)
          add.push(env.DB.prepare(`UPDATE league_entries SET status = 'dnf', updated = ?2,
              reason = CASE WHEN reason LIKE 'back for SS%' OR reason LIKE ?5 THEN ?1 || ' again' ELSE ?1 END
            WHERE event_id = ?3 AND steam_id = ?4 AND status = 'running' AND on_stage IS NOT ?6`)   // (on that stage: started, whatever its row says)
            .bind(`did not start SS${no + 1}`, now, ev.id, o.row.steam_id, MISSED_ONCE + '%', no));
        }
      } else if (o.op === 'retire') {
        add.push(env.DB.prepare(`UPDATE live_slots SET out = 'retired', moved_at = COALESCE(?, moved_at), prev_at = slot_at
          WHERE event_id = ? AND stage_no = ? AND steam_id = ? AND started IS NULL AND out IS NULL`).bind(o.at, ...key(o.row)));
      } else if (o.op === 'jump') {
        add.push(env.DB.prepare(`UPDATE live_slots SET penalty_ms = ? WHERE event_id = ? AND stage_no = ? AND steam_id = ?
          AND penalty_ms = 0`).bind(o.ms, ...key(o.row)));
        add.push(env.DB.prepare(`INSERT INTO league_penalties (event_id, steam_id, stage_no, ms, reason, by, created)
          SELECT ?1, ?2, ?3, ?4, ?5, ?6, ?7 WHERE NOT EXISTS (SELECT 1 FROM league_penalties WHERE event_id = ?1 AND steam_id = ?2
            AND stage_no = ?3 AND by = ?6)`).bind(ev.id, o.row.steam_id, no, o.ms,
          o.late ? `late start: SS${no + 1} started ${(o.ms / 1000).toFixed(3)} s after the turn ended`
            : `jump start: SS${no + 1} started ${(o.ms / 1000).toFixed(3)} s before the turn`, OFFICIAL_OWNER.id, now));
      }
      if (stmts.length + add.length > LIVE.writes) { full = true; break; }
      stmts.push(...add);
    }
  }
  return { turns: out, stmts };
}

/** A driver's own look at a session, and their app gets this answer with the same batch: kept on the row of their next turn (told_at:
 *  turnsOf), the first answer of a turn and every LIVE.noteMs while they wait. turns: settle's. -> statements: one, or none. */
function toldStmts(env, ev, turns, steamId, now) {
  const no = turns.findIndex((rows) => rows.some((r) => r.steam_id === steamId && ['turn', 'waiting', 'break'].includes(r.state)));
  const r = no < 0 || now >= ev.closes ? null : turns[no].find((x) => x.steam_id === steamId);
  if (!r || r.told_at === undefined || (r.state === 'turn' ? r.told_at >= r.turn_at : r.told_at > now - LIVE.noteMs)) return [];
  // (turn_at as this answer has it: another look may have opened their turn since the rows were read, and this one says "waiting")
  return [env.DB.prepare('UPDATE live_slots SET told_at = ? WHERE event_id = ? AND stage_no = ? AND steam_id = ? AND started IS NULL AND turn_at IS ?')
    .bind(now, ev.id, no, steamId, r.turn_at)];
}

/** When a stage's start was, in server time: the app's (its PC clock set by the server's, b.serverAt) when it is
 *  plausible (from the event's opening to now: a start sent late, from the app's queue, keeps its time), else now. */
function startTime(b, ev, now) {
  const at = Math.round(+b.serverAt);
  return Number.isFinite(at) && at >= ev.opens && at <= now + 5000 ? Math.min(at, now) : now;
}

const TOLD_MS = 30000;         // a place in a queue younger than this: its driver may not know of it yet (and nobody is at the next start so soon)
/** A ranked session's stage started (src/leaguesapi.js, after the leagues' own checks: SS1's start, a later stage's
 *  begin): its time kept on its queue row (the turns judge it: settle, turnsOf; a start on red gets the seconds jumped
 *  once the turn it jumped is known). A later stage with no queue row (an app that didn't queue): one made, started, in its
 *  own turn: nobody had told its driver when (59 false jump starts on 1 Jan 2027). ->
 *  {slot: {startedAt} for the app, stmts}: written in ONE batch with the entry's own start, and again when the app sends the
 *  same start once more (a start kept is never changed). They were two calls: the database refused the second while it was
 *  overloaded, the app's next try was told "running", and seven drivers on the stage were made a DNF, "did not start SS2"
 *  (1 Jan 2027, #258). */
export function liveStart(env, ev, steamId, no, b, now) {
  const at = startTime(b, ev, now), T = timingOf(ev);
  return { slot: { startedAt: at }, stmts: [
    env.DB.prepare(`INSERT OR IGNORE INTO live_slots (event_id, stage_no, steam_id, slot_at, created) VALUES (?, ?, ?, ?, ?)`)
      .bind(ev.id, no, steamId, at, now),
    // (made before the queue moved it on, still on its way to the server, or up to LIVE.lateMs after: in the turn it
    // missed, back in the queue if that took it out. Whatever turn it has been given since; and older than the last of several
    // turns gone by: in its own, which of them isn't kept. 37 such starts a minute late were jump starts of 56 s, 1 Jan 2027.
    // (several: two missed, or a place before the last one later than a first place is, ?9 and ?10: turnsOf's that didn't count)
    // A later stage's made before its place in the queue was, or hardly after: that place came with the result of the stage
    // before, minutes late, and nobody had told its driver of a break; 3 minutes of penalty else)
    env.DB.prepare(`UPDATE live_slots SET started = ?1,
        turn_at = CASE WHEN stage_no > 0 AND ?1 < created + ?8 THEN ?1
          WHEN moved_at IS NULL OR ?1 >= moved_at + ?6 OR ?1 >= turn_at - ?7 THEN turn_at
          WHEN (moved >= 2 OR prev_at > MAX(?9, created + ?10)) AND ?1 < moved_at - ?2 - ?7 THEN ?1 ELSE moved_at - ?2 END,
        out = CASE WHEN out IN ('dns', 'dnf') AND moved_at IS NOT NULL AND ?1 < moved_at + ?6 THEN NULL ELSE out END
      WHERE event_id = ?3 AND stage_no = ?4 AND steam_id = ?5 AND started IS NULL`)
      .bind(at, T.turnMs, ev.id, no, steamId, LIVE.lateMs, LIVE.earlyMs, TOLD_MS,
        no ? 0 : ev.opens + Math.max(LIVE.firstStartMs, T.firstStartMs), no ? breakBefore(T, no) : READY_MS),
  ] };
}

/** A later stage's start (src/leaguesapi.js begin) for an entry the queue made a DNF (settle: SS(no) not started after
 *  the last move): when this start was made before that, still on its way to the server then, the DNF is undone and the
 *  start goes on as any other. -> true when undone. */
export async function liveRevived(env, ev, entry, no, b, now) {
  if (!Number.isInteger(no) || no < 1 || entry.done !== no || (entry.reason || '').replace(/ again$/, '') !== `did not start SS${no + 1}`) return false;
  const slot = await env.DB.prepare('SELECT * FROM live_slots WHERE event_id = ? AND stage_no = ? AND steam_id = ?')
    .bind(ev.id, no, entry.steam_id).first();
  if (!slot || slot.out !== 'dnf' || slot.moved_at == null || startTime(b, ev, now) >= slot.moved_at + LIVE.lateMs) return false;
  const r = await env.DB.prepare(`UPDATE league_entries SET status = 'running', reason = NULL, updated = ? WHERE event_id = ?
    AND steam_id = ? AND status = 'dnf' AND reason = ?`).bind(now, ev.id, entry.steam_id, entry.reason).run();
  return r.meta.changes > 0;
}

/** A stage's result (src/leaguesapi.js 'stage') for an entry the queue made a DNF meanwhile, "did not start SS3" with SS2's result still
 *  on its way (the app's POST /queue had got through, the result was refused time and again, 1 Jan 2027): the DNF undone and
 *  the driver in that queue again, ready the break after now, for the batch with the result. -> its statements, or null: not that. */
export function liveBack(env, ev, entry, no, now) {
  const why = entry.status === 'dnf' && entry.done === no && entry.on_stage === no && /^did not start SS(\d+)/.exec(entry.reason || '');
  const next = why ? why[1] - 1 : 0;
  if (next <= no) return null;
  return [
    env.DB.prepare(`UPDATE league_entries SET status = 'running', reason = NULL WHERE event_id = ? AND steam_id = ? AND status = 'dnf'
      AND reason = ?`).bind(ev.id, entry.steam_id, entry.reason),
    env.DB.prepare(`UPDATE live_slots SET slot_at = ?, created = ?, moved = 0, moved_at = NULL, prev_at = NULL, turn_at = NULL, out = NULL
      WHERE event_id = ? AND stage_no = ? AND steam_id = ? AND started IS NULL AND out = 'dnf'`)
      .bind(now + breakBefore(timingOf(ev), next), now, ev.id, next, entry.steam_id),
  ];
}

/** A stage of the session driven outside it (the app saw it: before the driver's start, in another mode, or with the
 *  session's settings changed in the game): the entry a DNF, made if not started yet (with the car signed up with), and
 *  out of every queue. Once: an entry already over stays as it is. Not for "before its start" on the stage the entry is
 *  on: its start is here (reports #772 and #773, 25 Dec 2026: the app closed by itself during SS6, the driver practised it
 *  after, and apps up to 0.2.31 sent that). -> {status, reason}. */
export async function outRun(env, s, starts, ev, steamId, no, reason, now) {
  const entry = await env.DB.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').bind(ev.id, steamId).first();
  if (entry && entry.status !== 'running') return { status: entry.status, reason: entry.reason || '' };
  const why = text(reason, 120) || `SS${no + 1} driven outside the rally`;
  if (entry && entry.on_stage === no && /before its start$/.test(why)) return { status: 'running' };
  const up = await env.DB.prepare('SELECT car FROM live_signups WHERE series = ? AND starts = ? AND steam_id = ?')
    .bind(s.key, starts, steamId).first();
  const car = (entry && entry.car) || (up && up.car) || s.car || (carsOfSeries(s)[0] || {}).name;
  await env.DB.batch([
    env.DB.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, reason, done, on_stage, total_ms, started, updated)
        VALUES (?, ?, ?, 'dnf', ?, 0, NULL, 0, ?, ?)
      ON CONFLICT(event_id, steam_id) DO UPDATE SET status = 'dnf', reason = excluded.reason, updated = excluded.updated
        WHERE league_entries.status = 'running'`).bind(ev.id, steamId, car, why, now, now),
    // (out of the queues; on its turn: the turn ends now)
    env.DB.prepare(`UPDATE live_slots SET out = 'dnf', moved_at = CASE WHEN turn_at IS NOT NULL THEN ? ELSE moved_at END,
      prev_at = slot_at WHERE event_id = ? AND steam_id = ? AND started IS NULL AND out IS NULL`).bind(now, ev.id, steamId),
  ]);
  return { status: 'dnf', reason: why };
}

/** The reason of an entry back for the rejoin stage after missing its start there (rejoin). Not "back for SS6": the app
 *  gives those a repaired car (its leagues.py REJOIN), and this driver's goes on as it crossed the last finish line. */
const MISSED_ONCE = 'missed the start once: ';
/** Every stage before the rejoin stage driven, and out for missing the start of that one, the first time: the session may
 *  still be open for an hour and more (a driver the game put back on SS5 after its finish, 27 Dec 2026, #101). */
const missedStart = (e, at) => e.done === at && e.reason === `did not start SS${at + 1}`;

/** The stage (index) my retired entry may come back for now (rejoin), or null. */
export function rejoinOf(ev, e, now) {
  let rules = null;
  try { rules = JSON.parse(ev.rules || '{}'); } catch { rules = null; }
  const at = rules && Number.isInteger(rules.rejoin) ? rules.rejoin : null;
  if (at == null || !e || now >= ev.closes || e.status !== 'dnf' || e.dsq || (e.done >= at && !missedStart(e, at))) return null;
  return !(e.done > 0) && /^did not start/.test(e.reason || '') ? null : at;
}

/** A driver who retired comes back for the event's rejoin stage (rules.rejoin: the World Rally Series' SS6, the power
 *  stage, after the long service park; the user, 15 Dec 2026: "Whoever retires can still take part in the ss 6 ... and
 *  can repair the car"). Their entry runs again from that stage: each stage they did not finish before it gets a time of
 *  WRS.dnfMs (so the session's own standings count it as the series does), and they join its queue after the service
 *  park's break. Once: a driver who retires again stays out. Not for a DSQ, nor one who never started. One who only missed the
 *  start of that stage (missedStart) joins its queue once more, their car as it was. -> {ok} or {error, status}. */
export async function rejoin(env, ev, steamId, now) {
  const rules = JSON.parse(ev.rules || '{}') || {};
  const at = Number.isInteger(rules.rejoin) ? rules.rejoin : null;
  if (at == null) return { error: 'this event has no rejoin', status: 404 };
  if (now >= ev.closes) return { error: 'the session is over', status: 410 };
  const e = await env.DB.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').bind(ev.id, steamId).first();
  if (!e) return { error: 'not started', status: 409 };
  if (e.dsq || e.status === 'dsq') return { error: 'disqualified', status: 403 };
  if (e.status !== 'dnf') return { error: `this entry is ${e.status}`, status: 409 };
  if (!(e.done > 0) && /^did not start/.test(e.reason || '')) return { error: 'you never started this rally', status: 409 };
  const late = missedStart(e, at);
  if (e.done >= at && !late) return { error: `already past SS${at + 1}`, status: 409 };
  const missed = Array.from({ length: at - e.done }, (_, k) => e.done + k);
  await env.DB.batch([
    ...missed.map((no) => env.DB.prepare(`INSERT OR IGNORE INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created)
      VALUES (?, ?, ?, ?, 0, ?)`).bind(ev.id, steamId, no, WRS.dnfMs, now)),
    env.DB.prepare(`UPDATE league_entries SET status = 'running', done = ?, on_stage = NULL, stage_at = NULL,
        reason = ?, total_ms = (SELECT COALESCE(SUM(time_ms + penalty_ms), 0) FROM league_stage_times WHERE event_id = ? AND steam_id = ?),
        updated = ? WHERE event_id = ? AND steam_id = ? AND status = 'dnf'`)
      .bind(at, text(late ? MISSED_ONCE + `SS${at + 1}` : `back for SS${at + 1} after: ${e.reason || 'retired'}`, 120), ev.id, steamId, now, ev.id, steamId),
    env.DB.prepare(`INSERT OR IGNORE INTO live_slots (event_id, stage_no, steam_id, slot_at, created) VALUES (?, ?, ?, ?, ?)`)
      .bind(ev.id, at, steamId, now + breakBefore(timingOf(ev), at), now),
    // (their row of that queue, when they were out of it: a place in it again)
    env.DB.prepare(`UPDATE live_slots SET slot_at = ?, created = ?, moved = 0, moved_at = NULL, prev_at = NULL, turn_at = NULL, out = NULL
      WHERE event_id = ? AND stage_no = ? AND steam_id = ? AND started IS NULL AND out IS NOT NULL`)
      .bind(now + breakBefore(timingOf(ev), at), now, ev.id, at, steamId),
  ]);
  return { ok: true };
}

/** A driver who registered and never started is a DNF (the user, 26 Nov 2026: "if someone signed up but didn't drive at
 *  all, should also be DNF"): the entry made, with no stage, once the session is closed, or sooner when they missed
 *  their turn too often (out: did not start; a start already on its way when that happened is given two minutes).
 *  Nobody has an entry until they start, so the results had nobody in them: "1 driver" and an empty page. Idempotent.
 *  ids: the sessions' events. */
export async function dnsEntries(env, ids, now) {
  if (ids.length) await dnsStmt(env, ids, now).run();
}
const dnsStmt = (env, ids, now) => env.DB.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, reason, done, on_stage, total_ms, started, updated)
    SELECT e.id, j.value, COALESCE(u.car, e.car, ''), 'dnf', 'did not start', 0, NULL, 0, ?1, ?1
    FROM league_events e JOIN json_each(e.only_ids) j JOIN live_sessions ls ON ls.event_id = e.id
      LEFT JOIN live_signups u ON u.series = ls.series AND u.starts = ls.starts AND u.steam_id = j.value
    WHERE e.id IN (SELECT value FROM json_each(?2)) AND NOT EXISTS (SELECT 1 FROM league_entries le WHERE le.event_id = e.id AND le.steam_id = j.value)
      AND (e.closes <= ?1 OR EXISTS (SELECT 1 FROM live_slots sl WHERE sl.event_id = e.id AND sl.steam_id = j.value AND sl.stage_no = 0
        AND sl.out = 'dns' AND sl.moved_at IS NOT NULL AND sl.moved_at < ?1 - 120000))
    ON CONFLICT (event_id, steam_id) DO NOTHING`).bind(now, JSON.stringify(ids));
/** Does a session's event lack such an entry now? turns: settle' (out in this same look: now). Asked of D1 in every look, it was 46,000
 *  writes of nothing in two hours (1 Jan 2027). */
const dnsDue = (ev, turns, now) => (turns[0] || []).some((r) => !r.entry
  && (ev.closes <= now || (r.out === 'dns' && r.moved_at != null && r.moved_at < now - 120000)));

/** SS1's start refused (src/leaguesapi.js, before the entry is made): the driver missed their start too often and is out
 *  of the session (did not start), unless this start was made before they were taken out (on its way to the server
 *  then). -> why, or null (it may start). */
export async function liveRefused(env, ev, steamId, b, now) {
  const slot = await env.DB.prepare('SELECT * FROM live_slots WHERE event_id = ? AND stage_no = 0 AND steam_id = ?')
    .bind(ev.id, steamId).first();
  if (!slot || slot.out !== 'dns' || (slot.moved_at != null && startTime(b, ev, now) < slot.moved_at + LIVE.lateMs)) return null;
  return `did not start: missed the turn ${slot.moved + 1} times`;
}

/** (src/leaguesapi.js 'stage', in the batch with the time) The finisher in stage `no`'s queue: apps to 0.3.2 give their own
 *  POST /queue up for good after one 500, and 111 starts had no place and no countdown (1 Jan 2027). Ready the break after
 *  now, not after the start + the stage's time: the game may have been paused. The app's own word makes it exact: queueFor. */
export const queueStmt = (env, ev, steamId, no, now) => env.DB.prepare(`INSERT OR IGNORE INTO live_slots (event_id, stage_no, steam_id, slot_at, created)
  VALUES (?, ?, ?, ?, ?)`).bind(ev.id, no, steamId, now + breakBefore(timingOf(ev), no), now);

/** A driver who finished the stage before (`no` >= 1) in stage `no`'s queue, ready LIVE.breakMs after the finish (then
 *  their turn comes as the queue goes: whoever is ready first, first). Once: asked again, the same. Their place made with the
 *  stage's time (queueStmt) is a little late: brought forward to the break after the finish, while they have not been on turn.
 *  -> the queue row, or {error, status}. */
export async function queueFor(env, ev, steamId, no, finishedAt, now) {
  const n = JSON.parse(ev.stages).length;
  if (!(Number.isInteger(no) && no >= 1 && no < n)) return { error: 'which stage?', status: 400 };
  // (refused for good, 410: the app stops asking; 409: not yet, it asks again shortly)
  if (now >= ev.closes) return { error: 'the session is over', status: 410 };
  const entry = await env.DB.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').bind(ev.id, steamId).first();
  if (!entry) return { error: 'not started', status: 409 };
  if (entry.status !== 'running' && !(entry.status === 'finished' && entry.done >= no)) return { error: `this entry is ${entry.status}`, status: 410 };
  if (!(entry.done >= no || entry.on_stage === no - 1)) return { error: `SS${no} not driven yet`, status: 409 };
  const fin = Number.isFinite(+finishedAt) ? Math.max(now - 2 * MIN, Math.min(now, Math.round(+finishedAt))) : now;
  const at = fin + breakBefore(timingOf(ev), no);
  const r = await env.DB.batch([
    env.DB.prepare(`INSERT OR IGNORE INTO live_slots (event_id, stage_no, steam_id, slot_at, created) VALUES (?, ?, ?, ?, ?)`)
      .bind(ev.id, no, steamId, at, now),
    // (a finish told within two minutes; never into the past: too early would cost them the turn)
    ...(+finishedAt >= now - 2 * MIN ? [env.DB.prepare(`UPDATE live_slots SET slot_at = ?4 WHERE event_id = ?1 AND stage_no = ?2 AND steam_id = ?3
      AND slot_at > ?4 AND turn_at IS NULL AND moved = 0 AND started IS NULL AND out IS NULL`).bind(ev.id, no, steamId, Math.max(now, at))] : []),
    env.DB.prepare('SELECT * FROM live_slots WHERE event_id = ? AND stage_no = ? AND steam_id = ?').bind(ev.id, no, steamId),
  ]);
  return r[r.length - 1].results[0];
}

// ------------------------------------------------------------------ what the app gets

// (a mystery car: one "car" to register with, MYSTERY, until its session draws the real one)
const seriesOut = (s, now) => ({ key: s.key, name: s.name, about: s.about, carClass: s.carClass,
  ...(s.carClasses ? { carClasses: s.carClasses } : {}),
  cars: s.mystery ? [{ name: MYSTERY, id: 'mystery' }] : carsOfSeries(s).map((c) => ({ name: c.name, id: c.id, cls: c.cls })),
  rally: rallyOfWeek(s, now), nextRally: rallyOfWeek(s, now + WEEK), everyHours: LIVE.everyMs * SERIES.length / HOUR,
  ...(isSpecial(s) ? { special: true, starts: s.starts, stages: s.stages, prize: s.prize || 0, free: true,
    ...(s.slot ? { slot: s.slot } : {}), ...(s.mystery ? { mystery: true } : {}), ...(s.award ? { award: awardOut(s.award) } : {}) } : {}),
  ...(isCustom(s) ? { custom: true, id: s.id, crew: s.crew, maxDrivers: s.maxDrivers, public: s.public, logo: customLogoUrl(s),
    owner: s.owner, cancelled: s.cancelled, free: true } : {}),
  // (a World Rally Series session: its round, and the art the app and the pages show for every session of the series)
  ...(isWrs(s) ? { wrs: { ...s.wrs, page: `/wrs/${s.wrs.id}`, art: `${wrsArt()}/${s.wrs.id}.jpg`, rules: WRS_RULES,
    // (listed ahead of its weekend: when its itinerary comes out; the home page's strip waits for it)
    ...(itineraryAt(s, now) ? { itineraryAt: itineraryAt(s, now) } : {}) }, logoKey: 'wrs' } : {}) });
/** The World Rally Series' rules as the app and the pages say them. */
const WRS_RULES = { hardcore: true, assists: 'off', breakS: WRS.breakMs / 1000, serviceS: WRS.serviceMs / 1000,
  serviceAfter: WRS.serviceAfter, dnfMin: WRS.dnfMs / MIN, bestOf: WRS.bestOf, countRounds: WRS.countRounds };
/** An award as the pages show it: {id, name, badge}. */
const awardOut = (id) => { const it = itemOf(id); return it ? { id, name: it.name, badge: it.badge || null } : { id, name: id, badge: null }; };

/** A special event's award (SPECIALS award: a shop item) to every driver who finished it, once its results are out:
 *  once (a mark), only drivers who finished (not a DNF or a DSQ). -> how many got it. */
export async function giveAward(env, s, ev, now) {
  if (!isSpecial(s) || !s.award || !ev || !ev.id) return 0;
  const key = `award:${s.key}:${ev.id}`;
  if (await env.DB.prepare('SELECT 1 AS x FROM marks WHERE key = ?').bind(key).first()) return 0;
  const { results: fin } = await env.DB.prepare(`SELECT steam_id FROM league_entries WHERE event_id = ? AND status = 'finished'`).bind(ev.id).all();
  const went = ['EXISTS (SELECT 1 FROM marks WHERE key = ? AND at = ?)', [key, now]];
  const r = await env.DB.batch([
    env.DB.prepare('INSERT OR IGNORE INTO marks (key, at) VALUES (?, ?)').bind(key, now),
    awardStmt(env, s.award, fin.map((x) => x.steam_id), now, ...went),
  ]);
  return r[1].meta.changes || 0;
}

/** A special event's prize (SPECIALS: s.prize credits to every driver who finished it), paid once its results are out:
 *  one batch, guarded by the ledger (a second look pays nothing), only while credits are on. -> how many were paid. */
export async function payPrize(env, s, ev, now) {
  if (!isSpecial(s) || !s.prize || !ev || !ev.id) return 0;
  if (!env.CREDITS_FROM || new Date(now).toISOString().slice(0, 10) < env.CREDITS_FROM) return 0;
  const ref = `special:${s.key}:${ev.id}`;
  const done = await env.DB.prepare("SELECT 1 AS x FROM credit_ledger WHERE kind = 'special-prize' AND ref = ? LIMIT 1").bind(ref).first();
  if (done) return 0;
  const { results: fin } = await env.DB.prepare(`SELECT steam_id FROM league_entries WHERE event_id = ? AND status = 'finished'`)
    .bind(ev.id).all();
  if (!fin.length) return 0;
  const cond = "NOT EXISTS (SELECT 1 FROM credit_ledger WHERE kind = 'special-prize' AND ref = ?)";
  try {
    const r = await env.DB.batch(giveManyWhenStmts(env, fin.map((x) => ({ to: x.steam_id, amount: s.prize })), 'special-prize',
      ref, s.name, now, cond, [ref]));
    return r[1].meta.changes || 0;
  } catch (e) {
    if (clash(e)) return 0;
    throw e;
  }
}

/** A special event's session as RANKED's card shows it (GET /api/liverallies `specials`): when, sign-ups, mine, its
 *  event once out, and whether its results are. */
function specialOut(s, now, c, p, mine, doneEarly) {
  let phase = phaseOf(s.starts, now, s);
  if (phase === 'running' && p && (p.event_id === 0 || doneEarly.has(p.event_id))) phase = 'over';
  return { ...seriesOut(s, now), series: s.key, ...timesOf(s.starts, s), phase, signups: (c && c.n) || 0,
    signedUp: !!(c && c.mine), eventId: (p && p.event_id) || null, entry: mine || null };
}

const slotOut = (r) => (r ? { no: r.stage_no, state: r.state || null, at: r.turnAt ?? r.estAt ?? r.slot_at, readyAt: r.slot_at,
  turnAt: r.turnAt ?? null, deadline: r.deadline ?? null, estAt: r.estAt ?? null, ahead: r.ahead ?? 0, moved: r.moved,
  started: r.started, penaltyMs: r.penalty_ms, out: r.out } : null);

// The list is asked for by every open app once a minute and by the website, 15 calls to the database a look, and on 1 Jan 2027 it failed 49 times
// in 69 (#257): what is the same for everybody is built once in LIST_S seconds, and each driver's own part is one question.
const LIST_S = 20;
const LIST_KEPT_S = 120;       // ...and its last copy, up to this old, goes on while the database refuses the next
const PAST_S = 600;            // the results of a driver's own sessions from before everybody's last RECENT_N: kept this long
const PAST = 'SELECT s.series, s.starts, s.event_id FROM live_sessions s JOIN league_events e ON e.id = s.event_id WHERE s.event_id > 0 AND s.starts >= ?1 AND s.starts < ?2';
const sessionKey = (series, starts) => `${series}:${starts}`;

/** Something to do beside an answer (publishing, paying, a DNF written): refused, it is in the log and a later look does it; the answer goes on. */
const beside = (what, go) => go().catch((e) => { console.error('ranked list:', what, e); return null; });
/** May a look publish it: nobody has begun to, or whoever did is not coming back (as in sessionView). */
const unpublished = (r, now) => !r || (r.event_id == null && !(r.created >= now - CLAIM_MS));

/** The sessions the list is about at `now`: the hourly ones from the one under way to LIVE.aheadMs on, and the special events listed (signed up for
 *  days ahead: SPECIALS); since: how far back its results go. */
function sessionsNow(env, now) {
  const from = Math.max(now - LIVE.openMs, liveFrom(env)), to = now + LIVE.aheadMs, specials = specialsAt(now);
  return { from, to, since: Math.max(now - LIVE.recentMs, liveFrom(env)), specials,
    list: [...sessionsBetween(from, to, liveFrom(env)), ...specials.map((s) => ({ series: s, starts: s.starts }))] };
}

/** The list's part that is the same for everybody: {sessions: [[series, starts, signed up, event id or null]] (those with either), done: [event ids
 *  under way with every driver done], past: pastOut's, watch: [{series, session}]}. Kept (sharedList), so nothing in it is anybody's own, nor a
 *  CUSTOM event's code. A session past its hour with sign-ups is published here. */
async function listForAll(env, now, rand) {
  const { from, to, since, specials, list } = sessionsNow(env, now);
  const due = [...SPECIALS, ...wrsDue(now)].filter((s) => (s.prize || s.award) && now >= s.starts && now < timesOf(s.starts, s).closes + 24 * HOUR);
  const HERE = '((starts >= ?1 AND starts <= ?2) OR series IN (SELECT value FROM json_each(?3)))';
  const here = [from, to, JSON.stringify(specials.map((s) => s.key))];
  const [counts, rows, last, watch, prizes] = (await env.DB.batch([
    env.DB.prepare(`SELECT series, starts, SUM(${DRIVER_ROW}) AS n FROM live_signups u WHERE ${HERE} GROUP BY series, starts`).bind(...here),
    // (left_n: its drivers not done yet; absent: has it drivers who never started and are not down as a DNF yet, as dnsEntries has it)
    env.DB.prepare(`SELECT s.*, json_array_length(e.only_ids) AS n,
        (SELECT COUNT(*) FROM json_each(e.only_ids) j
          WHERE NOT EXISTS (SELECT 1 FROM league_entries le WHERE le.event_id = e.id AND le.steam_id = j.value
                              AND le.status IN ('finished', 'dnf', 'dsq')
                              -- (a retired driver who may still come back for the rejoin stage: not done yet)
                              AND NOT (le.status = 'dnf' AND le.dsq IS NULL AND json_extract(e.rules, '$.rejoin') IS NOT NULL
                                AND (le.done < json_extract(e.rules, '$.rejoin') OR (le.done = json_extract(e.rules, '$.rejoin')
                                  AND le.reason = 'did not start SS' || (le.done + 1))) AND NOT (le.done = 0 AND le.reason LIKE 'did not start%')))
            AND NOT EXISTS (SELECT 1 FROM live_slots ls WHERE ls.event_id = e.id AND ls.steam_id = j.value
                              AND ls.stage_no = 0 AND ls.out IS NOT NULL)) AS left_n,
        EXISTS (SELECT 1 FROM json_each(e.only_ids) j
          WHERE NOT EXISTS (SELECT 1 FROM league_entries le WHERE le.event_id = e.id AND le.steam_id = j.value)
            AND (e.closes <= ?4 OR EXISTS (SELECT 1 FROM live_slots sl WHERE sl.event_id = e.id AND sl.steam_id = j.value AND sl.stage_no = 0
              AND sl.out = 'dns' AND sl.moved_at < ?4 - 120000))) AS absent
      FROM live_sessions s LEFT JOIN league_events e ON e.id = s.event_id WHERE ${HERE}`).bind(...here, now),
    env.DB.prepare(`${PAST} ORDER BY s.starts DESC LIMIT ${RECENT_N}`).bind(since, from),
    watchCustomsStmt(env, now),
    env.DB.prepare(`SELECT series, starts, event_id,
        EXISTS (SELECT 1 FROM credit_ledger WHERE kind = 'special-prize' AND ref = 'special:' || series || ':' || event_id) AS paid,
        EXISTS (SELECT 1 FROM marks WHERE key = 'award:' || series || ':' || event_id) AS given
      FROM live_sessions WHERE event_id > 0 AND series IN (SELECT value FROM json_each(?))`).bind(JSON.stringify(due.map((s) => s.key))),
  ])).map((r) => r.results);
  const count = new Map(counts.map((c) => [sessionKey(c.series, c.starts), c.n]));
  const pub = new Map(rows.map((r) => [sessionKey(r.series, r.starts), r]));
  for (const { series: s, starts } of list) {          // (an hour gone by with sign-ups and nobody asked yet)
    const k = sessionKey(s.key, starts);
    if (now < starts || now >= timesOf(starts, s).closes || !count.has(k) || !unpublished(pub.get(k), now)) continue;
    pub.set(k, { event_id: await beside(`${k} not published yet`, () => publish(env, s, starts, now, rand)) });
  }
  // a session under way whose drivers are all done (finished, DNF, DSQ, or out before their first start: the session's
  // own resultsOut) is over, not under way to its close 1:45 after the hour: its results go to RESULTS at once (the
  // user, 24 Nov 2026: one driver, a DNS at 17:34, "UNDER WAY · closes in 30:56" at 18:44)
  const over = rows.filter((r) => r.n > 0 && r.left_n === 0), done = new Set(over.map((r) => r.event_id));
  // (the ones who never started: DNFs. An insert on every look once, 46,000 in two hours, nearly always of nobody)
  const absent = rows.filter((r) => r.absent).map((r) => r.event_id);
  if (absent.length) await beside('no DNF written', () => dnsEntries(env, absent, now));
  // the special events' prizes and awards, paid once the results are out (their drivers all done, or the session over)
  for (const s of due) {
    const p = prizes.find((r) => r.series === s.key && r.starts === s.starts);
    if (!p || !(now >= timesOf(s.starts, s).closes || done.has(p.event_id))) continue;
    if (s.prize && !p.paid) await beside(`${s.key} not paid yet`, () => payPrize(env, s, { id: p.event_id }, now));
    if (s.award && !p.given) await beside(`${s.key} not given yet`, () => giveAward(env, s, { id: p.event_id }, now));
  }
  return { done: [...done],
    sessions: list.map(({ series: s, starts }) => [s.key, starts, count.get(sessionKey(s.key, starts)) || 0, (pub.get(sessionKey(s.key, starts)) || {}).event_id ?? null])
      .filter((x) => x[2] || x[3] != null),
    // the last RECENT_N sessions over that had drivers, and the ones under way with every driver done
    past: await pastOut(env, [...new Map([...over, ...last].map((r) => [r.event_id, r])).values()], now),
    watch: watchCustoms(watch).map((c) => ({ series: seriesOut(c.s, now), session: c.session })) };
}
const sharedList = (env, now, rand) => (typeof caches !== 'undefined' && caches.default
  ? cached(env, 'ranked-list', LIST_S * 1000, () => listForAll(env, now, rand), LIST_S, LIST_KEPT_S) : listForAll(env, now, rand));

/** Sessions over ([{series, starts, event_id}]) with their standings in one look: [{series, starts, eventId, only: [its drivers], winner, rows:
 *  {steam id: [rank, status, total ms]}}]: for everybody's list, each finds themselves in it. */
async function pastOut(env, sessions, now) {
  const table = await eventsStandings(env, sessions.map((r) => r.event_id), now);
  const only = new Map([...table].map(([id, x]) => [id, JSON.parse(x.ev.only_ids || '[]')]));
  // (the ones who never started: DNFs, written as the session is seen closed the first time, and the standings with them)
  const absent = [...table].filter(([id, x]) => x.ev.closes <= now && only.get(id).some((d) => !x.rows.some((r) => r.steamId === d))).map(([id]) => id);
  if (absent.length) {
    await beside('no DNF written', () => dnsEntries(env, absent, now));
    for (const [id, x] of await eventsStandings(env, absent, now)) table.set(id, x);
  }
  return withTeams(env, sessions.filter((r) => seriesOf(r.series) && table.has(r.event_id)).map((r) => {
    const { ev, rows: all } = table.get(r.event_id), rows = isWrs(seriesOf(r.series)) ? countedStandings(all, stagesOf(ev)) : all;
    const won = rows.find((x) => x.rank === 1);
    return { series: r.series, starts: r.starts, eventId: r.event_id, only: only.get(r.event_id),
      winner: won ? { steamId: won.steamId, name: won.name, country: won.country || null, totalMs: won.totalMs } : null,
      rows: Object.fromEntries(rows.map((x) => [x.steamId, [x.rank || null, x.status, x.totalMs ?? null]])) };
  }));
}

/** The list's part that is one driver's own, asked at every look: {ups: key -> my sign-up with its session's event and my entry, past: my sessions
 *  over, customs: myCustoms'}. The app follows a session from when the list gives its event id, and REGISTER goes by signedUp. Refused, it throws
 *  ("busy"): never "not signed up" to a driver who is. */
async function listForMe(env, sid, { list, since, from }, now) {
  const [ups, past, customs] = (await env.DB.batch([
    env.DB.prepare(`SELECT u.series, u.starts, u.car, ${DRIVER_ROW} AS drives, ls.event_id, ls.created, le.status, le.done, le.reason, le.dsq
      FROM json_each(?1) k CROSS JOIN live_signups u ON u.series = json_extract(k.value, '$[0]') AND u.starts = json_extract(k.value, '$[1]') AND u.steam_id = ?2
        LEFT JOIN live_sessions ls ON ls.series = u.series AND ls.starts = u.starts
        LEFT JOIN league_entries le ON le.event_id = ls.event_id AND le.steam_id = u.steam_id`)
      .bind(JSON.stringify(list.map((x) => [x.series.key, x.starts])), sid),
    // (mine of the week besides everybody's last: MY RESULTS whole, however many others drove since)
    env.DB.prepare(`${PAST}
        AND EXISTS (SELECT 1 FROM live_signups u WHERE u.series = s.series AND u.starts = s.starts AND u.steam_id = ?3)
        AND EXISTS (SELECT 1 FROM json_each(e.only_ids) WHERE value = ?3) ORDER BY s.starts DESC LIMIT ${RECENT_N}`).bind(since, from, sid),
    myCustomsStmt(env, sid, now),
  ])).map((r) => r.results);
  return { ups: new Map(ups.map((r) => [sessionKey(r.series, r.starts), r])), past: past.filter((r) => seriesOf(r.series)), customs: myCustoms(customs, now) };
}

/** GET /api/liverallies: the series and their sessions, from the one under way to LIVE.aheadMs on, with how many
 *  signed up and whether I did; the ones over in the last LIVE.recentMs with drivers (recent: their results). Put together at every look from
 *  everybody's part (listForAll: others' sign-ups and results up to 40 s old) and mine, with the phases and the times of now. */
async function overview(env, me, now, rand) {
  const at = sessionsNow(env, now), { from, specials, list } = at;
  const sid = me ? me.steam_id : '';
  // (both waited for, one of them refused or not: what an answered request still asks is cut off, and a publish begun for everybody's part left its
  // claim behind, 30 s of every driver's three minutes before the first turn)
  const [all, my] = (await Promise.allSettled([sharedList(env, now, rand), sid ? listForMe(env, sid, at, now) : { ups: new Map(), past: [], customs: [] }]))
    .map((x) => { if (x.status === 'rejected') throw x.reason; return x.value; });
  const shared = new Map(all.sessions.map(([series, starts, n, id]) => [sessionKey(series, starts), { n, id }]));
  const done = new Set(all.done);
  // (I'm driving: under way, whatever everybody's part says: a DNF of mine taken back since, or SS1 started just before I was out of its queue, the
  // others all done. The app would stop following it)
  for (const u of my.ups.values()) if (u.status === 'running' && !u.dsq) done.delete(u.event_id);
  // each session as it is for me: {n (signed up), event_id, up (my sign-up)}
  const known = new Map();
  for (const { series: s, starts } of list) {
    const k = sessionKey(s.key, starts), x = shared.get(k) || { n: 0, id: null }, up = my.ups.get(k) || null;
    if (up && up.event_id == null) up.event_id = x.id;
    // (mine, past its hour and not out: everybody's part may be from before it)
    if (up && up.event_id == null && now >= starts && now < timesOf(starts, s).closes && unpublished(up, now)) {
      up.event_id = await beside(`${k} not published yet`, () => publish(env, s, starts, now, rand));
    }
    known.set(k, { n: Math.max(x.n, up && up.drives ? 1 : 0), event_id: up ? up.event_id : x.id, up });
  }
  // (a session past its hour that nobody registered for is over then, not under way: left out, so a series shows its
  // next one and the list starts at the sessions to come; one with drivers stays under way until they are all done)
  const sessions = list.map(({ series: s, starts }) => {
    const c = known.get(sessionKey(s.key, starts)), e = c.event_id && c.up && c.up.status ? c.up : null;
    let phase = phaseOf(starts, now, s);
    if (phase === 'running' && (c.event_id === 0 || (!c.n && !c.event_id))) phase = 'empty';
    if (phase === 'running' && done.has(c.event_id)) phase = 'empty';      // (in RESULTS, below)
    return { series: s.key, starts, ...timesOf(starts, s), phase, rally: rallyOfWeek(s, starts), signups: c.n,
      signedUp: !!(c.up && c.up.drives), car: (c.up && c.up.car) || null, eventId: c.event_id || null,
      entry: e ? { status: e.status, done: e.done,
        // (retired, may come back for the World Rally Series' SS6: the app keeps following the session, rejoin)
        ...(isWrs(s) && e.status === 'dnf' && !e.dsq && (e.done < WRS.rejoin || missedStart(e, WRS.rejoin)) && !(!(e.done > 0) && /^did not start/.test(e.reason || '')) && now < timesOf(starts, s).closes
          ? { rejoin: WRS.rejoin + 1 } : {}) } : null, ...(isSpecial(s) ? { special: true } : {}) };
  }).filter((x) => x.phase !== 'empty');
  // the special events: their own card on RANKED (and the website's), from their listing to their results
  const specialCards = specials.map((s) => {
    const c = known.get(sessionKey(s.key, s.starts)), e = c.event_id && c.up && c.up.status ? c.up : null;
    return specialOut(s, now, { n: c.n, mine: !!(c.up && c.up.drives) }, c, e ? { status: e.status, done: e.done } : null, done);
  });
  // the sessions over in the last LIVE.recentMs that had drivers: their results (newest first, whether I drove), each
  // with its winner and where I came (the RESULTS list): everybody's, and mine from before them (the same for as long as they are the same; refused:
  // without them this once, REGISTER matters more)
  const had = new Set(all.past.map((r) => r.eventId)), more = my.past.filter((r) => !had.has(r.event_id));
  const mine = (more.length && await beside('no older results', () => nearby(`ranked-past:${more.map((r) => r.event_id)}`, PAST_S,
    () => pastOut(env, more, now), { lastGood: 6 * PAST_S }))) || [];
  const recent = [...all.past, ...mine].filter((r) => r.starts < from || done.has(r.eventId)).sort((a, b) => b.starts - a.starts).map((r) => {
    const s = seriesOf(r.series), me = r.rows[sid] || null;
    return { series: s.key, starts: r.starts, rally: rallyOfWeek(s, r.starts), eventId: r.eventId, drivers: r.only.length,
      mine: !!sid && r.only.includes(sid), winner: r.winner, me: me ? { rank: me[0], status: me[1], totalMs: me[2] } : null,
      ...(isSpecial(s) ? { special: true, name: s.name } : {}) };
  });
  // the series in the order of their next session (the app's series rows, top to bottom by time): the one under way
  // if I'm in it, else the next to register for (one under way without me after them)
  const nextAt = (k) => {
    const ss = sessions.filter((x) => x.series === k);
    const n = ss.find((x) => x.phase === 'running' && x.signedUp) || ss.find((x) => x.phase === 'signup' || x.phase === 'upcoming')
      || ss.find((x) => x.phase === 'running');
    return n ? n.starts : Infinity;
  };
  // (a special event listed first: an app before special events shows it as a series, with REGISTER)
  const series = [...specials.map((s) => seriesOut(s, now)),
    ...SERIES.map((s) => seriesOut(s, now)).sort((a, b) => nextAt(a.key) - nextAt(b.key))];
  // the CUSTOM events I'm in, to come or under way (the app follows them as it follows my ranked session: CUSTOM's page
  // lists them all, /api/custom); a co-driver's too, never signed up as a driver
  for (const c of my.customs) {
    series.push(seriesOut(c.s, now));
    sessions.push(c.session);
  }
  // the public CUSTOM events under way that I'm not in: WATCH LIVE's, for RANKED TV (the user, 6 Dec 2026: "build an
  // option for a tv mode also for each custom event"); a private one is watched from CUSTOM, by its code
  const listed = new Set(sessions.map((x) => sessionKey(x.series, x.starts)));
  for (const c of all.watch) {
    if (listed.has(sessionKey(c.session.series, c.session.starts)) || now >= c.session.closes) continue;
    series.push(c.series);
    sessions.push(c.session);
  }
  return { now, on: true, series, sessions, specials: specialCards, recent, live: LIVE_RULES, pollS: LIVE.pollS.idle };
}

/** The CUSTOM events a driver is in (a driver or a co-driver), not cancelled, to come or under way: [{s (its series),
 *  session (as overview lists one)}], from myCustomsStmt's rows. */
const myCustomsStmt = (env, sid, now) => env.DB.prepare(`SELECT c.*, ls.event_id, m.role AS my_role, m.car AS my_car,
      (SELECT COUNT(*) FROM live_signups u WHERE u.series = m.series AND u.starts = m.starts AND ${DRIVER_ROW}) AS n,
      (SELECT status FROM league_entries le WHERE le.event_id = ls.event_id AND le.steam_id = m.steam_id) AS e_status,
      (SELECT done FROM league_entries le WHERE le.event_id = ls.event_id AND le.steam_id = m.steam_id) AS e_done
    FROM live_signups m JOIN custom_events c ON m.series = 'cu' || c.id AND m.starts = c.starts
      LEFT JOIN live_sessions ls ON ls.series = m.series AND ls.starts = m.starts
    WHERE m.steam_id = ? AND c.cancelled = 0 AND c.starts + c.open_ms > ? ORDER BY c.starts LIMIT 20`).bind(sid, now);
function myCustoms(rows, now) {
  return rows.map((r) => {
    const s = customSeries(r);
    if (!s) return null;
    const driver = (r.my_role || 'driver') === 'driver';
    return { s, session: { series: s.key, starts: s.starts, ...timesOf(s.starts, s), phase: phaseOf(s.starts, now, s),
      rally: s.rally, signups: r.n || 0, signedUp: driver, car: driver ? r.my_car || null : null, eventId: r.event_id || null,
      entry: r.e_status ? { status: r.e_status, done: r.e_done } : null, special: true, custom: true,
      ...(driver ? {} : { codriver: true }) } };
  }).filter(Boolean);
}

/** The public CUSTOM events under way with a driver still to finish (or to start), not called off: [{s, session (as
 *  overview lists one, signed up: no)}], at most WATCH_CUSTOMS_N, from watchCustomsStmt's rows. */
const WATCH_CUSTOMS_N = 10;
const watchCustomsStmt = (env, now) => env.DB.prepare(`SELECT c.*, ls.event_id,
      (SELECT COUNT(*) FROM live_signups u WHERE u.series = ls.series AND u.starts = ls.starts AND ${DRIVER_ROW}) AS n
    FROM custom_events c JOIN live_sessions ls ON ls.series = 'cu' || c.id AND ls.starts = c.starts
    WHERE c.public = 1 AND c.cancelled = 0 AND c.starts <= ?1 AND c.starts + c.open_ms > ?1 AND ls.event_id > 0
      AND EXISTS (SELECT 1 FROM league_events e, json_each(e.only_ids) j WHERE e.id = ls.event_id
        AND NOT EXISTS (SELECT 1 FROM league_entries le WHERE le.event_id = e.id AND le.steam_id = j.value
                          AND le.status IN ('finished', 'dnf', 'dsq'))
        AND NOT EXISTS (SELECT 1 FROM live_slots sl WHERE sl.event_id = e.id AND sl.steam_id = j.value
                          AND sl.stage_no = 0 AND sl.out IS NOT NULL))
    ORDER BY c.starts LIMIT ${WATCH_CUSTOMS_N}`).bind(now);
function watchCustoms(rows) {
  return rows.map((r) => {
    const s = customSeries(r);
    return s ? { s, session: { series: s.key, starts: s.starts, ...timesOf(s.starts, s), phase: 'running', rally: s.rally,
      signups: r.n || 0, signedUp: false, car: null, eventId: r.event_id, entry: null, special: true, custom: true } } : null;
  }).filter(Boolean);
}

const RECENT_N = 20;           // the RESULTS list: the last this many sessions over, and as many of mine besides

/** A driver's ranked rallies (their driver page, src/drivers.js): the last n sessions over they drove in, newest
 *  first, each {series, seriesName, starts, rally, eventId, drivers, rank, status, totalMs} (rank null: a DNF / not
 *  placed). The user, 24 Nov 2026: "make sure that on driver page the driver can see the ranked races they
 *  participated". */
export function driverRankedStmt(env, sid, now = Date.now(), n = 15) {
  // (its sessions: one statement, in the driver page's batch; their standings looked up only when there are some)
  return env.DB.prepare(`SELECT s.series, s.starts, s.event_id, e.only_ids FROM live_sessions s
      JOIN league_events e ON e.id = s.event_id WHERE s.event_id > 0 AND s.starts >= ? AND s.starts < ?
      AND EXISTS (SELECT 1 FROM json_each(e.only_ids) WHERE value = ?) ORDER BY s.starts DESC LIMIT ?`)
    .bind(liveFrom(env), now - LIVE.openMs + 1, sid, n);
}

export async function driverRanked(env, sid, rows, now = Date.now()) {
  if (!rows || !rows.length) return [];
  const table = await eventsRows(env, rows.map((r) => r.event_id), now);
  return rows.map((r) => {
    const s = seriesOf(r.series);
    if (!s) return null;
    const me = (table.get(r.event_id) || []).find((x) => x.steamId === sid) || null;
    return { series: s.key, seriesName: s.name, starts: r.starts, rally: rallyOfWeek(s, r.starts), eventId: r.event_id,
      drivers: JSON.parse(r.only_ids || '[]').length, rank: me ? me.rank || null : null, status: me ? me.status : null,
      totalMs: me ? me.totalMs ?? null : null };
  }).filter(Boolean);
}

/** What the app says about the rules (and works out the countdowns with). */
const LIVE_RULES = { signupMin: LIVE.signupMs / MIN, firstStartMin: LIVE.firstStartMs / MIN, turnS: LIVE.turnMs / 1000,
  earlyS: LIVE.earlyMs / 1000, breakS: LIVE.breakMs / 1000, maxMoves: LIVE.maxMoves, stages: LIVE.stages };

/** What a look at a session asks first, all at once: its row, its sign-ups (a CUSTOM crew event: the co-drivers too), their teams' tags, and
 *  its event with every queue row (not before its last minute: there is none yet; an answer that waited for the database past the hour may
 *  find them). pre: statements that go before (a sign-up: written and answered, or neither). */
async function firstLook(env, s, starts, now, pre = []) {
  const of = (sql) => env.DB.prepare(sql).bind(s.key, starts);
  const got = await env.DB.batch([...pre,
    of('SELECT * FROM live_sessions WHERE series = ? AND starts = ?'),
    of(`SELECT u.steam_id, u.car, u.at, u.role, u.partner, u.paired, u.signal, u.notes_token, u.phone,
        p.name, p.country, p.avatar, r.rating
      FROM live_signups u JOIN players p ON p.steam_id = u.steam_id LEFT JOIN ratings r ON r.steam_id = u.steam_id
      WHERE u.series = ? AND u.starts = ? ORDER BY r.rating IS NULL, r.rating DESC, u.at, u.steam_id`),
    of(`SELECT m.steam_id, ${TEAM_COLS} FROM live_signups u JOIN team_members m ON m.steam_id = u.steam_id JOIN teams t ON t.id = m.team_id
      WHERE u.series = ? AND u.starts = ?`),
    ...(now < starts - MIN ? [] : [
      of('SELECT e.* FROM live_sessions l JOIN league_events e ON e.id = l.event_id WHERE l.series = ? AND l.starts = ?'),
      of(`SELECT s.rowid AS rid, s.*, e.status AS entry FROM live_sessions l JOIN live_slots s ON s.event_id = l.event_id
          LEFT JOIN league_entries e ON e.event_id = s.event_id AND e.steam_id = s.steam_id
        WHERE l.series = ? AND l.starts = ? ORDER BY s.stage_no, s.slot_at, s.rowid`)]),
  ]);
  const [row, everyone, tags, ev, slots] = got.slice(pre.length).map((r) => r.results);
  return { row: row[0] || null, everyone, tags, ev: (ev && ev[0]) || null, slots: slots || [] };
}

/** One session: before its hour its sign-ups; from then its rally (as /api/me/events gives an event: the app drives it
 *  through the leagues' DRIVE), each stage's queue (start list on SS1), the standings and my next slot. In two questions to the database, each a
 *  batch: firstLook, and what it writes with the standings read after it. They were twelve, a fifth of all it was asked on 1 Jan 2027, and
 *  half the looks failed on one of them. */
async function sessionView(env, s, starts, me, now, rand, code = null, pre = []) {
  const t = timesOf(starts, s);
  let look = await firstLook(env, s, starts, now, pre);
  // (being published by someone else: not tried here too, 58 drivers asking all of it every 2 s were a storm of their own at the
  // hour. Refused: this look says it is being published, the next one tries again)
  if (now >= starts && now < t.closes && (!look.row || (look.row.event_id == null && look.row.created < now - CLAIM_MS))) {
    const id = await publish(env, s, starts, now, rand).catch((e) => (console.error('ranked: not published yet', s.key, starts, e), null));
    if (id != null) look = await firstLook(env, s, starts, now);
  }
  const { row, everyone, tags, ev } = look;
  const sid = me ? me.steam_id : null;
  const phase = phaseOf(starts, now, s);
  const out = { now, series: seriesOut(s, starts), starts, ...t, phase, rally: rallyOfWeek(s, starts),
    live: isCustom(s) ? customRules(s) : isWrs(s) ? { ...LIVE_RULES, stages: s.stages, breakS: WRS.breakMs / 1000,
      serviceS: WRS.serviceMs / 1000, serviceAfter: WRS.serviceAfter }
      : isSpecial(s) ? { ...LIVE_RULES, stages: s.stages || LIVE.stages } : LIVE_RULES,
    ...(isSpecial(s) ? { special: true } : {}), ...(isCustom(s) ? { custom: customOut(s, sid) } : {}) };
  // (a CUSTOM crew event: every sign-up, the co-drivers too, and who rides with whom; my part in it, out.crew)
  const person = (u) => (u ? { steamId: u.steam_id, name: u.name, country: u.country || null, avatar: u.avatar || null } : null);
  const bySid = new Map(everyone.map((u) => [u.steam_id, u]));
  const codriverOf = (u) => (u && u.paired && u.partner ? person(bySid.get(u.partner)) : null);
  // (a private CUSTOM event: seen whole by its maker, its sign-ups and whoever has its code (to watch it: RANKED TV, the
  // user, 6 Dec 2026: "if is private then to watch they should need a password"); anyone else: its name, a lock)
  // (a private championship's live round: its members see it too)
  const member = isCustom(s) && s.champ && !s.public && sid && !(await champBars(env, s.champ.leagueId, sid));
  if (isCustom(s) && !member && !privateSeen(s, sid, bySid, code)) {
    return Object.assign(out, { locked: true, entrants: [], queues: [], standings: [], me: { signedIn: !!me, signedUp: false },
      pollS: LIVE.pollS.idle });
  }
  if (isCustom(s) && s.crew) out.crew = crewView(everyone, bySid, sid, person, s);
  if (!row || row.event_id == null) {                  // sign-up (or being published, or an hour gone by with nobody)
    // the registered as the start list will have them: the rating, best first (the world ranking's place beside it, as
    // src/rating.js worldPlaces counts it), the drivers without one after, by registration
    const ups = everyone.filter((u) => (u.role || 'driver') === 'driver');
    const mine = ups.find((u) => u.steam_id === sid);
    // (the world ranking refused: without the places. The sign-up it may be answering is written)
    const place = ups.some((u) => u.rating != null) ? await worldPlaces(env).catch(() => () => null) : () => null;
    Object.assign(out, { publishing: now >= starts && now < t.closes, rankRule: rankRule(env, s.key, starts, ups.map((u) => u.steam_id)),
      entrants: ups.map((u) => ({ ...person(u), car: u.car,
        rating: u.rating == null ? null : Math.round(u.rating), rank: place(u.rating),
        ...(s.crew ? { codriver: codriverOf(u) } : {}) })),
      me: { signedIn: !!me, signedUp: !!mine, car: mine ? mine.car : null },
      pollS: phase === 'signup' || now >= starts ? LIVE.pollS.signup : LIVE.pollS.idle });
    if (out.publishing) out.pollS = now < starts + 5 * MIN ? 5 : LIVE.pollS.signup;   // (minutes of it: nothing to draw from, a mod taken down)
    return withTeams(env, out, tags);
  }
  if (row.event_id === 0) {                            // nobody signed up
    return Object.assign(out, { phase: phase === 'running' ? 'empty' : phase, entrants: [], queues: [], standings: [],
      me: { signedIn: !!me, signedUp: false }, pollS: LIVE.pollS.idle });
  }
  const only = JSON.parse(ev.only_ids || '[]');
  const { turns, stmts } = settle(env, ev, look.slots, now);
  const gone = only.filter((id) => !bySid.has(id));    // (on the start list, their sign-up taken out since: their names asked for)
  const first = [...stmts, ...toldStmts(env, ev, turns, sid, now), ...(dnsDue(ev, turns, now) ? [dnsStmt(env, [ev.id], now)] : []), ...(gone.length
    ? [env.DB.prepare('SELECT steam_id, name, country, avatar FROM players WHERE steam_id IN (SELECT value FROM json_each(?))').bind(JSON.stringify(gone))] : [])];
  const routes = await routesRows(env);                // (before the writes: nothing after them can fail this look)
  const got = await env.DB.batch([...first, ...matchStmts(env, ev.id)]);
  const { rows, entries } = matchRead(ev, got.slice(first.length), now);
  // (WRS: a stage not finished counts as 30:00 here too, every start over ranked by it, as the series counts it)
  const standings = isWrs(s) ? countedStandings(rows, stagesOf(ev)) : rows;
  const mineEntry = entries.find((e) => e.steam_id === sid) || null;
  const names = new Map(gone.length ? got[first.length - 1].results.map((p) => [p.steam_id, p]) : []);
  const who = new Map(only.map((id) => [id, bySid.get(id) || names.get(id)]));
  const byDriver = new Map(standings.map((r) => [r.steamId, r]));
  // each stage's queue as its turns go: the turns gone by (finished: their time; on stage; DNF), the driver whose turn
  // it is, the waiting (each with the latest its turn should open), the ones on their break, the out
  const queues = turns.map((rows, no) => rows.map((x) => {
    const st = byDriver.get(x.steam_id), p = who.get(x.steam_id) || {};
    const done = st && st.stages && st.stages[no] && st.stages[no].totalMs != null ? st.stages[no] : null;
    const state = x.state === 'started' ? (done ? 'done' : st && st.status === 'dnf' && (st.done || 0) <= no ? 'dnf' : 'driving')
      : x.state;
    return { steamId: x.steam_id, name: p.name || 'Driver', country: p.country || null, avatar: p.avatar || null,
      car: (st && st.car) || p.car || null, at: x.started ?? x.turnAt ?? x.estAt ?? x.slot_at, readyAt: x.slot_at,
      turnAt: x.turnAt, deadline: x.deadline, estAt: x.estAt, ahead: x.ahead, moved: x.moved, started: x.started,
      penaltyMs: x.penalty_ms, state, timeMs: done ? done.totalMs : null };
  }));
  const slots = turns.flatMap((rows, no) => rows.map((x) => ({ ...x, stage_no: no })));
  const o = eventOut(ev, routes, now);
  o.kind = 'live';
  o.league = s.name;
  o.series = s.key;
  o.sessionStarts = starts;
  o.drivers = only.length;
  o.entry = mineEntry ? { car: mineEntry.car, ...entryState(mineEntry, ev, now), done: mineEntry.done, totalMs: mineEntry.total_ms,
    started: mineEntry.started, onStage: mineEntry.on_stage ?? null } : null;
  // my next turn: my earliest queue row not started and still in the queue
  const next = sid ? slots.find((x) => x.steam_id === sid && ['turn', 'waiting', 'break'].includes(x.state)) || null : null;
  const myCar = sid ? (who.get(sid) || {}).car || (mineEntry && mineEntry.car) || null : null;
  // the results are out once every driver is done (finished, DNF, DSQ, or out before starting) or the session is over
  // (a retired driver who may come back for the rejoin stage is not done yet: rejoinOf)
  const rejoinable = (id) => { const r = byDriver.get(id); return !!r && r.status === 'dnf' && rejoinOf(ev, { status: 'dnf', done: r.done || 0, reason: r.reason, dsq: null }, now) != null; };
  const doneOf = (id) => (['finished', 'dnf', 'dsq'].includes((byDriver.get(id) || {}).status) && !rejoinable(id)) ||
    slots.some((x) => x.steam_id === id && x.stage_no === 0 && x.out);
  const resultsOut = phase === 'over' || (only.length > 0 && only.every(doneOf));
  const near = next && (next.state === 'turn' || (next.state === 'waiting' && next.ahead <= 3) || next.estAt - now < MIN);
  Object.assign(out, { eventId: ev.id, event: o, entrants: only.length, queues, standings, resultsOut, rankRule: rankRule(env, s.key, starts, only),
    me: { signedIn: !!me, signedUp: only.includes(sid), car: myCar, next: slotOut(next),
      // (out of a stage's queue, unless a stage is still to come: back for the rejoin stage, in game 15 Dec 2026, the
      // app kept saying OUT after BACK FOR SS6 as the SS4 queue's row still said so)
      out: sid && !next ? slotOut(slots.find((x) => x.steam_id === sid && x.out && x.out !== 'retired')) : null,
      ...(rejoinOf(ev, mineEntry, now) != null ? { rejoin: rejoinOf(ev, mineEntry, now) + 1,
        ...(missedStart(mineEntry, rejoinOf(ev, mineEntry, now)) ? { missed: true } : {}) } : {}) },
    pollS: phase !== 'running' || !only.includes(sid) ? LIVE.pollS.signup : near ? LIVE.pollS.turn
      : next ? (next.ahead > 6 || next.slot_at - now > 2 * MIN ? LIVE.pollS.far : LIVE.pollS.wait) : LIVE.pollS.running });
  if (phase === 'over' || resultsOut) out.pollS = LIVE.pollS.idle;
  if (isCustom(s) && s.crew) {                         // (each crew's co-driver beside its driver)
    for (const r of standings) r.codriver = codriverOf(bySid.get(r.steamId));
    for (const q of queues) for (const x of q) x.codriver = codriverOf(bySid.get(x.steamId));
    const c = out.crew;
    if (c && c.role === 'codriver' && c.paired && phase === 'running' && !resultsOut) {
      // (my driver's next stage, for CO-DRIVE: their place in its queue as mine; the notes of every stage)
      const dnext = slots.find((x) => x.steam_id === c.partner.steamId && ['turn', 'waiting', 'break'].includes(x.state)) || null;
      c.driverNext = slotOut(dnext);
      const de = byDriver.get(c.partner.steamId);
      c.driverEntry = de ? { status: de.status, done: de.done ?? null } : null;
      c.stages = (o.stages || []).map((st) => ({ no: st.no, notes: notesOf(st.stageId) || [] }));
      out.pollS = dnext && (dnext.state === 'turn' || dnext.ahead <= 3) ? LIVE.pollS.turn : LIVE.pollS.wait;
    }
  }
  if (isSpecial(s)) {
    o.special = true;
    if (s.prize) out.prize = { each: s.prize, paid: resultsOut ? (await payPrize(env, s, ev, now), true) : false };
    if (s.award) out.award = { ...awardOut(s.award), given: resultsOut ? (await giveAward(env, s, ev, now), true) : false };
  }
  return withTeams(env, out, gone.length ? null : tags);
}

// ------------------------------------------------------------------ the API

const json = (data, status = 200) => new Response(jsonText(data), {
  status, headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store' } });
const err = (msg, status = 400) => json({ error: msg }, status);
async function readBody(req) {
  try { const b = await req.json(); return b && typeof b === 'object' ? b : {}; } catch { return {}; }
}

/** A session's driver: signed up to it (live_signups: a sign-up stays once the start list is out, so this holds from
 *  registration to the end, before the rally is published too). The chat's readers and writers. */
export async function isEntrant(env, s, starts, steamId) {
  return !!(await env.DB.prepare('SELECT 1 AS x FROM live_signups WHERE series = ? AND starts = ? AND steam_id = ?')
    .bind(s.key, starts, steamId).first());
}

/** The chats of sessions over (their hour LIVE.chat.keepMs ago): erased (the user, 22 Nov 2026: "the chat can get
 *  erased after the ranked session is finished"). The cron, once an hour. -> how many lines went. */
export async function trimChat(env, now = Date.now()) {
  const r = await env.DB.prepare('DELETE FROM live_chat WHERE starts < ?').bind(now - LIVE.chat.keepMs).run();
  return r.meta.changes || 0;
}

const chatLine = (r) => ({ id: r.id, steamId: r.steam_id, name: r.name, body: r.body, at: r.created });

/** The session's chat, its drivers' only (the app's chat window, which they can hide): GET the lines after ?after=id,
 *  oldest first (no after: the latest), LIVE.chat.page at most; POST {body} a line. One line a driver every
 *  LIVE.chat.gapMs, LIVE.chat.maxLines a session; written until the session closes, read after it too. */
async function chatApi(req, env, s, starts, me, post, now) {
  if (!me) return err('sign in first', 401);
  if (me.banned) return err('banned', 403);
  if (!(await isEntrant(env, s, starts, me.steam_id))) return err('not in this session', 403);
  const C = LIVE.chat, closes = timesOf(starts, s).closes;
  if (!post) {
    const after = Math.floor(+new URL(req.url).searchParams.get('after'));
    const { results } = after > 0
      ? await env.DB.prepare(`SELECT id, steam_id, name, body, created FROM live_chat WHERE series = ? AND starts = ? AND id > ?
          ORDER BY id LIMIT ?`).bind(s.key, starts, after, C.page).all()
      : await env.DB.prepare(`SELECT id, steam_id, name, body, created FROM live_chat WHERE series = ? AND starts = ?
          ORDER BY id DESC LIMIT ?`).bind(s.key, starts, C.page).all();
    if (!(after > 0)) results.reverse();
    return json({ messages: results.map(chatLine), pollS: now < closes ? C.pollS : LIVE.pollS.idle });
  }
  if (now >= closes) return err('the session is over', 409);
  const b = await readBody(req);
  const body = text(typeof b.body === 'string' ? b.body : '', C.maxLen + 1);
  if (!body) return err('write something');
  if (body.length > C.maxLen) return err(`a line is ${C.maxLen} characters at most`);
  if (badWord(body)) return err('the message contains offensive language. Please rephrase it');   // (src/wordfilter.js)
  const name = me.name || 'Driver';
  // the gap and the session's limit checked in the insert itself, so two lines sent at once can't both pass
  const r = await env.DB.prepare(`INSERT INTO live_chat (series, starts, steam_id, name, body, created)
      SELECT ?1, ?2, ?3, ?4, ?5, ?6
      WHERE NOT EXISTS (SELECT 1 FROM live_chat WHERE series = ?1 AND starts = ?2 AND steam_id = ?3 AND created > ?7)
        AND (SELECT COUNT(*) FROM live_chat WHERE series = ?1 AND starts = ?2) < ?8`)
    .bind(s.key, starts, me.steam_id, name, body, now, now - C.gapMs, C.maxLines).run();
  if (!r.meta.changes) {
    const n = await env.DB.prepare('SELECT COUNT(*) AS n FROM live_chat WHERE series = ? AND starts = ?').bind(s.key, starts).first();
    return n && n.n >= C.maxLines ? err(`the chat is full (${C.maxLines} lines)`, 409) : err('too fast', 429);
  }
  return json({ message: chatLine({ id: r.meta.last_row_id, steam_id: me.steam_id, name, body, created: now }) });
}

/** A CUSTOM event's own steps (liveApi): sign-up (its code when private, its size, a crew event's role), a crew event's
 *  pairing (ask, answer, unpair) and the crew's link details (signal). -> {done: true (the session's view) | an answer},
 *  {error, status}. A crew: a driver and a co-driver, either asks the other, the other answers; asked back, they are one
 *  at once. A driver without a co-driver starts alone (publish): their notes from someone on a phone (their QR), or none. */
/** Why a driver can't register for a championship's live round (null: they can): banned from it, or not a member of
 *  a private one (its members join by its code or their application being taken, as for its other events). */
export async function champBars(env, leagueId, sid) {
  const [l, m, ban] = await env.DB.batch([
    env.DB.prepare('SELECT public, owner FROM leagues WHERE id = ?').bind(leagueId),
    env.DB.prepare('SELECT role FROM league_members WHERE league_id = ? AND steam_id = ?').bind(leagueId, sid),
    env.DB.prepare('SELECT 1 AS x FROM league_bans WHERE league_id = ? AND steam_id = ?').bind(leagueId, sid)]);
  const lg = l.results[0];
  if (!lg) return 'that championship is gone';
  if (ban.results[0]) return 'the championship has banned you';
  if (!lg.public && lg.owner !== sid && !m.results[0]) return 'a private championship: join it first';
  return null;
}

async function customAction(env, s, starts, me, action, b, now) {
  const sid = me.steam_id;
  const t = timesOf(starts, s);
  const rowOf = (id) => env.DB.prepare('SELECT * FROM live_signups WHERE series = ? AND starts = ? AND steam_id = ?')
    .bind(s.key, starts, id).first();
  const row = await rowOf(sid);
  if (action === 'signal') {                           // (my link details, for my partner: their app's crew.py)
    if (!row || !row.paired) return { error: 'not in a crew', status: 403 };
    const sig = b && b.signal && typeof b.signal === 'object' ? JSON.stringify(b.signal) : null;
    if (sig && sig.length > 4000) return { error: 'too long', status: 413 };
    await env.DB.prepare('UPDATE live_signups SET signal = ? WHERE series = ? AND starts = ? AND steam_id = ?')
      .bind(sig, s.key, starts, sid).run();
    return { done: { ok: true } };
  }
  if (s.cancelled) return { error: 'this event was called off', status: 410 };
  if (now >= starts) return { error: 'registration closed at the start', status: 409 };
  const freeOf = (ids) => env.DB.prepare(`UPDATE live_signups SET partner = NULL, paired = 0, signal = NULL WHERE series = ? AND starts = ?
    AND (steam_id IN (SELECT value FROM json_each(?)) OR partner IN (SELECT value FROM json_each(?)))`)
    .bind(s.key, starts, JSON.stringify(ids), JSON.stringify(ids));
  if (action === 'signup') {
    if (now < t.signupOpens) return { error: `registration opens on ${new Date(t.signupOpens).toISOString().slice(0, 16).replace('T', ' ')} UTC`, status: 409 };
    // (a private one: its code, unless it is mine or I'm in already)
    // (a championship's live round: its championship's members, not a code: champBars below)
    if (!s.public && !s.champ && !row && sid !== s.owner && normCode(b.code) !== s.code) return { error: 'a private event: its code, please', status: 403 };
    if (s.champ && !row) {                             // (a championship's live round: as driving its other events)
      const why = await champBars(env, s.champ.leagueId, sid);
      if (why) return { error: why, status: 403 };
    }
    const role = s.crew && b.role === 'codriver' ? 'codriver' : 'driver';
    const was = row ? row.role || 'driver' : null;
    if (role === 'driver' && was !== 'driver') {      // (its size: drivers, a crew event's crews)
      const n = await env.DB.prepare(`SELECT COUNT(*) AS n FROM live_signups u WHERE series = ? AND starts = ? AND ${DRIVER_ROW}`)
        .bind(s.key, starts).first();
      if (n.n >= s.maxDrivers) return { error: `it is full: ${s.maxDrivers} ${s.crew ? 'crews' : 'drivers'}`, status: 409 };
    }
    const stmts = was && was !== role ? [freeOf([sid])] : [];   // (another role now: no crew left)
    let car = '';
    if (role === 'driver') {
      const c = s.car ? anyCar(s.car) : carOfSeries(s, b.car);
      if (!c) return { error: s.car ? 'unknown car' : pickWords(s), status: 422 };
      car = c.name;
      const why = s.champ && await classBar(env, { ...s.spec, season_id: s.champ.seasonId }, sid, car);   // (the season's class lock)
      if (why) return { error: why.error, status: 409 };
      const rated = s.champ && was !== 'driver' && await ratingBar(env, s.champ.seasonId, sid);          // (its rating limits: as they sign up)
      if (rated) return { error: rated.error, status: 409 };
      // (a championship's live round: its driver a member of the championship, as by driving one of its events)
      stmts.push(...(s.champ ? [] : [holderStmt(env, s, now)]), holderMemberStmt(env, s.holder, sid, now));
    }
    // (a crew event's driver: their private notes link, for a co-driver on a phone: crewView's notesUrl, the app's QR)
    stmts.push(env.DB.prepare(`INSERT INTO live_signups (series, starts, steam_id, car, at, role, notes_token) VALUES (?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT(series, starts, steam_id) DO UPDATE SET car = excluded.car, role = excluded.role, phone = 0,
        notes_token = COALESCE(live_signups.notes_token, excluded.notes_token)`)
      .bind(s.key, starts, sid, car, now, s.crew ? role : null, s.crew && role === 'driver' ? notesToken() : null));
    // (in already, and another car or role too late: as they were)
    if (!await beforeStart(env, s, starts, stmts) && !row) return { error: 'registration closed at the start', status: 409 };
    return { done: true };
  }
  if (!s.crew) return { error: 'not a crew event', status: 404 };
  if (!row) return { error: 'register first', status: 409 };
  if (action === 'unpair') {
    // (a co-driver on a phone goes with the crew: they have no game to look for another driver in)
    await env.DB.batch([env.DB.prepare(`DELETE FROM live_signups WHERE series = ? AND starts = ? AND partner = ? AND paired = 1 AND phone = 1`)
      .bind(s.key, starts, sid), freeOf([sid])]);
    return { done: true };
  }
  const other = b && typeof b.steamId === 'string' ? await rowOf(b.steamId) : null;
  if (!other || other.steam_id === sid) return { error: 'no such driver in this event', status: 404 };
  const pair = () => env.DB.batch(pairStmts(env, s, starts, sid, other.steam_id));
  if (action === 'ask') {
    if ((other.role || 'driver') === (row.role || 'driver')) {
      return { error: (row.role || 'driver') === 'driver' ? 'ask a co-driver' : 'ask a driver', status: 409 };
    }
    if (row.paired || other.paired) return { error: 'already in a crew', status: 409 };
    if (other.partner === sid) await pair();          // (they asked me already: a crew now)
    else {
      await env.DB.prepare('UPDATE live_signups SET partner = ? WHERE series = ? AND starts = ? AND steam_id = ? AND paired = 0')
        .bind(other.steam_id, s.key, starts, sid).run();
    }
    return { done: true };
  }
  if (action === 'answer') {
    if (other.partner !== sid || other.paired) return { error: 'they did not ask you', status: 409 };
    if (b.accept) {
      if (row.paired) return { error: 'already in a crew', status: 409 };
      await pair();
    } else {
      await env.DB.prepare('UPDATE live_signups SET partner = NULL WHERE series = ? AND starts = ? AND steam_id = ? AND paired = 0')
        .bind(s.key, starts, other.steam_id).run();
    }
    return { done: true };
  }
  return { error: 'not found', status: 404 };
}

/** /api/liverallies... (see the top; /api/live is the dailies' live positions). me: the signed-in player row or null.
 *  -> a Response, or null (not ours). */
export async function liveApi(req, env, path, me, now = Date.now(), rand = Math.random) {
  if (path !== '/api/liverallies' && !path.startsWith('/api/liverallies/')) return null;
  const post = req.method === 'POST';
  const from = liveFrom(env);
  if (testersOnly(env, req)) return path === '/api/liverallies' && !post ? json({ now, on: false, series: [], sessions: [] })
    : err('not found', 404);                          // (as if there were none: nothing said to anyone else)
  if (from === null || now < from - LIVE.aheadMs) return json({ now, on: false, series: [], sessions: [] });
  if (path === '/api/liverallies') return post ? err('not found', 404) : json(await overview(env, me, now, rand));
  const m = path.match(/^\/api\/liverallies\/([a-z0-9]+)\/(\d{13})(?:\/([a-z]+))?$/);
  // (a CUSTOM event's key: its own row, src/customevents.js)
  const s = m && (seriesOf(m[1]) || await customOf(env, m[1]));
  const starts = m ? +m[2] : NaN;
  // (a special event: at its own time only; a series: on the hourly grid)
  if (!s || (isSpecial(s) ? starts !== s.starts : (seriesAt(starts, from) !== s || starts < from))) return err('no such session', 404);
  const action = m[3] || '';
  if (action === 'chat') return chatApi(req, env, s, starts, me, post, now);
  if (!post) {
    return action ? err('not found', 404)
      : json(await sessionView(env, s, starts, me, now, rand, new URL(req.url).searchParams.get('code')));
  }
  if (!me) return err('sign in first', 401);
  if (me.banned) return err('banned', 403);
  const b = await readBody(req);
  const t = timesOf(starts, s);
  if (isCustom(s) && ['signup', 'ask', 'answer', 'unpair', 'signal'].includes(action)) {
    const r = await customAction(env, s, starts, me, action, b, now);
    if (r.error) return err(r.error, r.status || 400);
    if (r.done) return json(r.done === true ? await sessionView(env, s, starts, me, now, rand) : r.done);
  }
  // (a sign-up or a withdrawal and the session as it is then, its answer: one batch, both or neither. On 1 Jan 2027 six errors in ten
  // came to a driver who was registered)
  const ask = (pre) => sessionView(env, s, starts, me, now, rand, null, pre);
  if (action === 'signup') {
    if (now < t.signupOpens) {
      return err(isSpecial(s) ? `registration opens on ${new Date(t.signupOpens).toISOString().slice(0, 10)}`
        : `sign-up opens at ${hhmmss(t.signupOpens).slice(0, 5)} UTC, 30 minutes before the start`, 409);
    }
    // (the hour gone by, and in already: an app that had no answer to its sign-up sends it again)
    if (now >= starts) {
      return await isEntrant(env, s, starts, me.steam_id) ? json(await sessionView(env, s, starts, me, now, rand)) : err('sign-up closed at the start', 409);
    }
    // (a special event's one car: given or not, it is the car; a mystery car: MYSTERY until the start draws it; a
    // series: one of its class)
    const car = s.mystery ? { name: MYSTERY, cls: s.carClass } : s.car ? anyCar(s.car) : carOfSeries(s, b.car);
    if (!car) return err(pickWords(s), 422);
    const open = await beforeStart(env, s, starts, [
      env.DB.prepare(`INSERT INTO live_signups (series, starts, steam_id, car, at) VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(series, starts, steam_id) DO UPDATE SET car = excluded.car`).bind(s.key, starts, me.steam_id, car.name, now),
      holderStmt(env, s, now),
      holderMemberStmt(env, s.holder, me.steam_id, now),
    ], ask);
    if (open) return json(open);
    // (in already, and another car too late: the one they registered with stays)
    if (!(await isEntrant(env, s, starts, me.steam_id))) return err('sign-up closed at the start', 409);
    return json(await sessionView(env, s, starts, me, now, rand));
  }
  if (action === 'withdraw') {
    if (now >= starts) return err('the start list has been published, so you can no longer withdraw', 409);
    const open = await beforeStart(env, s, starts, [
      // (a crew event: a driver's co-driver on a phone goes with them; anyone else they were with is on their own again)
      env.DB.prepare('DELETE FROM live_signups WHERE series = ? AND starts = ? AND partner = ? AND paired = 1 AND phone = 1')
        .bind(s.key, starts, me.steam_id), ...outOfCrew(env, s, starts, me.steam_id)], ask);
    return open ? json(open) : err('the start list has been published, so you can no longer withdraw', 409);
  }
  if (action === 'queue' || action === 'dnf' || action === 'rejoin') {
    const row = await sessionRow(env, s.key, starts);
    const ev = row && row.event_id ? await env.DB.prepare('SELECT * FROM league_events WHERE id = ?').bind(row.event_id).first() : null;
    if (!ev || !JSON.parse(ev.only_ids || '[]').includes(me.steam_id)) return err('not in this session', 403);
    if (action === 'rejoin') {                         // (back for the power stage after retiring: rejoin)
      const r = await rejoin(env, ev, me.steam_id, now);
      if (r.error) return err(r.error, r.status);
      return json(await sessionView(env, s, starts, me, now, rand));
    }
    if (action === 'dnf') {
      const no = Math.round(+b.no);
      if (!(no >= 0 && no < JSON.parse(ev.stages).length)) return err('which stage?');
      return json(await outRun(env, s, starts, ev, me.steam_id, no, b.reason, now));
    }
    const q = await queueFor(env, ev, me.steam_id, Math.round(+b.no), b.finishedAt, now);
    if (q.error) return err(text(q.error, 120), q.status);
    return json({ now, slot: slotOut(q) });
  }
  return err('not found', 404);
}
