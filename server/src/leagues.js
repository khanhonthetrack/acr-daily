// Leagues: groups of drivers running their own multi-stage events, as in the clubs of DiRT Rally / EA WRC. This file
// holds the rules and the standings (no database); the API is src/leaguesapi.js, the Discord posts src/leaguediscord.js.
//
// A league: a name, a description, a banner, public (anyone can join) or private (a driver asks to join, an
// application its owner or an admin accepts or declines; 0043). Every one is listed and can be opened. Members sign in
// with Steam. Roles: the owner (who made it: its settings, banner, Discord posts, who the admins are, deleting it),
// admins (events, seasons, applications, adding, removing and banning members, stewarding) and members.
// Codes (newCode): a rally's (a league of kind 'event') is the password of a private one; a championship's lets nobody
// in since 0043 (its old /join/<code> link opens its page).
// A season: a championship over some of the league's events: its points (a table from P1, then points for every other
// finisher), an optional Power Stage bonus (points for the fastest on each event's last stage) and each driver's worst
// rounds dropped. An event outside any season is a one-off.
// Divisions (2026-10-12): a league's staff can name some (e.g. PRO and AM) and put each driver in one; every event and
// championship then has standings within each division too. A league made before, or with none: no divisions.
// An event: a Rally Weekend in the game, so it follows the game's rules: one location; days, each opening with a
// service park; more service parks between stages if wanted; a start time and weather per stage; one car for everyone,
// a class, or several classes (each driver picks a car of one; each class has its own standings, and the championship
// too); the damage, wear, failure, respawn and penalty settings. The damage is carried from stage to stage and
// repaired in the service parks by the game itself. The app sets it up in the game's save (client rallyweekend.py).
// Hardcore Mode, the driving aids and the camera: DEFAULT_RULES and checkEvent below (docs/hardcore-and-assists.md).
// An entry: one per driver and event, the first start counts. The stages are driven in order, in one go or over
// several sessions (the game keeps the rally between them) until the event closes; each stage's time is the game's own
// (its stage time + its penalties), read from its save by the app. A retire, a restart, a stage started a second
// time, a stage driven without the app watching or not finishing before the event closes is a DNF.
// A shakedown (dg_uba1988 on Discord, 24 Dec 2026: practice in an event whose stages nobody knows): the first of an
// event's stages may be one (its `shakedown`). Driven before SS1 to get to know the car and set it up: its time counts for
// nobody, and retiring on it ends nothing, the driver goes on to SS1. SS1 opens with a service park and a fresh car.
// Stewards (the owner and admins) can add time penalties (on a stage or to the total; negative gives time back) and
// disqualify an entry, each with a reason everyone sees.

import { N_ } from './i18n.js';
import { anyCar, CARS, carByName } from './cars.js';
import { stageParts, SURFACE, ROADS, WEATHER } from './conditions.js';
import { menuName } from './stages.js';
import { isRemixed } from './remixstages.js';
import { checkPlace } from './realweather.js';
import { COMMUNITY, itemOfStage } from './community.js';
import { eventModCars, MOD_CLASS, modCar, modOfStage, MODS_APP } from './modset.js';

export const RALLIES = ['Alsace', 'Greece', 'Monte Carlo', 'Wales'];
/** The locations a rally or championship event can be made in: the four above (the ranked series' weekly rotation and the
 *  Grand tour achievement stay on those four) and the game's 0.7 Sweden (23 Nov 2026: its stages were not offered). */
export const EVENT_RALLIES = [...RALLIES, 'Sweden'];
// Community tracks in events (the user, 4 Dec 2026: "Yes, open them"): the stages of the COMMUNITY items every public app
// gets (src/community.js) whose Rally Weekend the app sets up (client rallyweekend.location_preset: an AcrXs location's
// own calendars, Albert Palahí's made on the PC). Not WRC Generations' (test builds only) nor Sando Rally's (Free
// Practice only). Listed after the game's own locations, each under the place the game names (stageParts: London,
// Portugal, Thiérache, Costa Brava); a driver without one installed is asked to INSTALL it first (client leagueui).
// The overtake.gg stages too (the user, 14 Dec 2026: "add the community stages to the list/pool of tracks, to the csv
// league templates and everywhere else"): Neyte's Côte d'Opale, Seby31's Créquy, JAnVi's demo, whose Rally Weekend the
// app's one stage list makes (client stagelist.OPEN), so only from that app on (the item's `eventsApp`: eventAppOf).
// Balti Racing's Fafe and Ouninpohja and Lari Hoppula's Laukaa too (22 Dec 2026), under Portugal and Finland; Marcin
// Steblej's Goworów and Spalona, under Poland (their calendars come with them: the stage builder's). generaljudas' four
// Contour stages, under Contour Stages, and vbrdjgreg's Macinaggio - Centuri, under Giraglia 2006 (25 Dec 2026).
// Krzysztof Dej's Dobka - Partecznik, under Poland (29 Dec 2026).
// And the drivers' own mods (src/mods.js, /mods), stages and cars in one pool (the user, 24 Dec 2026: "The pool of modded
// cars. Its only use for community time trials and the templates for organizers. Same do with tracks, they go to the pool
// once approved"): what an organizer picks by hand, in the event form or in its spreadsheet template (src/eventsheet.js),
// and the community time trials (src/timetrial.js setTtPrivate). A stage is under the place it was sent with; a car is an
// event's one car (everyone needs the same mod, so never one of a class's cars). Nothing the site draws or
// schedules by itself has one: siteCatalog (ranked, CAREER, official championships), rallyPool (cups' rounds), the dailies.
export const COMMUNITY_EVENT_GROUPS = ['acrdaily', 'lousa', 'oxmod', 'palahi', 'neyte', 'crequy', 'janvi', 'balti', 'laukaa', 'tcacr', 'sknn', 'albert', 'contour', 'pftrack', 'acrmg', 'dobka'];
/** The first app that asks for a community track before DRIVE on an event and knows all their Rally Weekends. */
export const COMMUNITY_EVENTS_APP = '0.2.8';
/** The COMMUNITY item an event's stage needs (stage id as the game spells it), or null: a stage of the game's own. */
export function eventItemOf(stageId) {
  const it = stageId ? itemOfStage(stageId) : null;
  if (it && it.mod) return modOfStage(stageId, true) ? it : null;
  return it && !it.off && !it.testOnly && COMMUNITY_EVENT_GROUPS.includes(it.group) ? it : null;
}
const verParts = (v) => String(v || '').split('.').map((x) => parseInt(x, 10) || 0);
/** Version a older than b ('0.2.8' < '0.2.15' < '0.2.15.1'). */
export function olderApp(a, b) {
  const x = verParts(a), y = verParts(b);
  for (let i = 0; i < Math.max(x.length, y.length); i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) < (y[i] || 0);
  return false;
}
/** The first app that can drive an event's stage on this COMMUNITY item: the newest of COMMUNITY_EVENTS_APP, the item's
 *  own minApp (the first app offered it) and its eventsApp (the first that sets its Rally Weekend up). */
export function eventAppOf(item) {
  return [item.minApp, item.eventsApp].filter(Boolean).reduce((a, v) => (olderApp(a, v) ? v : a), COMMUNITY_EVENTS_APP);
}
/** The newest app any COMMUNITY track in events needs: an app this new is never refused for one. */
export const COMMUNITY_EVENTS_NEWEST = COMMUNITY.flatMap((c) => c.items)
  // (whether one is `off` may change with the clock, which stands at 0 while a Worker starts: not looked at here)
  .filter((it) => it.kind === 'track' && !it.testOnly && COMMUNITY_EVENT_GROUPS.includes(it.group))
  .map(eventAppOf).concat(MODS_APP).reduce((a, v) => (olderApp(a, v) ? v : a), COMMUNITY_EVENTS_APP);
/** The first app that can drive an event on these tracks (routes: routesRows'), or null when none is a COMMUNITY one. */
export function communityAppFor(tracks, routes) {
  const want = new Set(tracks);
  let need = null;
  for (const r of routes) {
    const it = want.has(r.track) ? eventItemOf(r.stage_id) : null;
    if (it && (!need || olderApp(need, eventAppOf(it)))) need = eventAppOf(it);
  }
  return need;
}
export const LIMITS = {
  leaguesPerOwner: 5, members: 1000, eventsPerLeague: 300, seasonsPerLeague: 50,
  ralliesPerOwner: 3,                             // a driver's rallies open or coming at once (0033: every app lists the public ones)
  days: 4, stages: 16, stagesPerDay: 8,           // the game's own menus go up to 3 days: longer, the app drives it in
                                                  // legs (leaguesapi.js needsLegs, client leagues.py legs)
  name: 60, about: 600, reason: 200, windowDays: 62,   // an event is open at most this long
  graceMs: 30 * 60000,                            // a stage finished just before the close may arrive a bit after
  penaltyMs: 3600000,                             // a steward's time penalty: at most an hour either way
  // a multi-class event's classes: every class the game has (src/cars.js), so a new car's class can always be ticked
  // too; a league's divisions, each name's length
  classes: new Set(CARS.map((c) => c.cls)).size, divisions: 6, division: 20, ownClasses: 8, ownClass: 20,
  retireMinutes: 60,                              // a retirement rule's minutes on each stage missed (rules.retire)
  applyMessage: 200, reapplyDays: 7,              // an application's word to the admins; asking again after a decline
  ignoredPerEntry: 40, ignoredDetail: 2000,       // runs that didn't count kept per driver and event, what the app read (0061)
};
// An official league's owner (src/officialleagues.js): ACR Daily itself, no driver
export const OFFICIAL_OWNER = { id: 'acr-daily', name: 'ACR Daily' };
export const LEVELS = ['off', 'light', 'severe', 'realistic'];
export const PENALTIES = ['light', 'realistic'];
// the driving aids: each driver's choice, or none (ABS, traction control, starting handbrake assist). The app checks them
// in the game (its game mod reads them) on the start line, and any change during a stage is a DNF (client app.py
// settings_changed / _watch_run, 0.1.5.52 on)
export const ASSISTS = ['any', 'off'];
// camera view: each driver's choice, or cockpit only (the two interior views: dashboard / with wheel). Enforced by the
// game mod (CycleCamera hook + periodic guard) and verified by the app on the start line and during the stage.
export const CAMERAS = ['any', 'cockpit'];
/** What a stage missed before coming back after a retirement counts as (rules.superrally, its minutes): those minutes alone, or the
 *  slowest time on that stage and those minutes (issue #233; the user, 30 Dec 2026: "let organisers choose in the settings"). Left out:
 *  the minutes, as every event had it before; CAREER's rules (careerdata.js) and the World Rally Series (30:00, wrs.js) stay so. */
export const BACK_IN_AS = ['minutes', 'slowest'];
// hardcore: the game's Hardcore Mode (it locks damage, wear, failures and penalties at realistic: checkEvent too)
export const DEFAULT_RULES = { penalty: 'light', respawn: true, damage: true, damageIntensity: 'light', wear: 'light',
  failures: 'off', hardcore: false, assists: 'any' };
// Points tables a season can start from (the website offers them; any other list can be typed in)
export const POINTS_PRESETS = {
  wrc: { label: N_('WRC: 25-18-15-12-10-8-6-4-2-1, then 1 for every finisher'), table: [25, 18, 15, 12, 10, 8, 6, 4, 2, 1], finisher: 1 },
  top10: { label: N_('Top ten only: 25-18-15-12-10-8-6-4-2-1'), table: [25, 18, 15, 12, 10, 8, 6, 4, 2, 1], finisher: 0 },
};
export const POWER_PRESET = [5, 4, 3, 2, 1];      // the WRC's Power Stage bonus
export const DEFAULT_SEASON = { points: { table: POINTS_PRESETS.wrc.table, finisher: 1 }, power: [], drop: 0 };
const CODE_CHARS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';   // no 0/O, 1/I: codes are read out and typed
const ID_CHARS = 'abcdefghjkmnpqrstuvwxyz23456789';

function random(chars, n) {
  const a = crypto.getRandomValues(new Uint8Array(n));
  return [...a].map((x) => chars[x % chars.length]).join('');
}
export const newCode = () => random(CODE_CHARS, 8);
export const newLeagueId = () => random(ID_CHARS, 8);
/** 'k7q2-m9xp ' -> 'K7Q2M9XP', or null if it can't be a code. */
export function normCode(s) {
  const c = String(s || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
  return c.length === 8 && [...c].every((x) => CODE_CHARS.includes(x)) ? c : null;
}
export const showCode = (c) => `${c.slice(0, 4)}-${c.slice(4)}`;

// A hidden championship's view key (issue #107): what its embeds and the public API carry to show its page, standings
// and results to whoever reads them, as its code does, but nobody joins with it (joining takes the code: carrying the
// code, an embed put the invite on the organizer's own site, for anyone reading its page). An HMAC of its id and its
// code (a new code: a new key) under the server's secret, as the sign-in's and the relay's: the code can't be worked
// back from it. 20 hex characters.
export async function viewKey(env, l) {
  const utf8 = new TextEncoder();
  const key = await crypto.subtle.importKey('raw', utf8.encode(`league-view|${(env.ADMIN_KEY || 'dev').trim()}`),
    { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const sig = new Uint8Array(await crypto.subtle.sign('HMAC', key, utf8.encode(`${l.id}|${l.code}`)));
  return [...sig.slice(0, 10)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/** A reader who isn't a member may see a hidden league's page and events (a GET): its code or its view key asked
 *  (q: the request's URLSearchParams). */
export async function keyOpens(env, l, q) {
  if (!l || !l.code) return false;
  if (normCode(q.get('code')) === l.code) return true;
  const v = String(q.get('view') || '').trim().toLowerCase();
  return /^[0-9a-f]{20}$/.test(v) && v === await viewKey(env, l);
}

export const text = (v, max) => String(v == null ? '' : v).replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, max);

/** 1 when an event's first stage is its shakedown, else 0: stage k (0..) is SS k + 1 - shakedownOf(stages). */
export const shakedownOf = (stages) => (stages && stages[0] && stages[0].shakedown ? 1 : 0);
/** Stage k (0..) as drivers call it: 'SS1', or 'Shakedown'. */
export const ssName = (stages, k) => (shakedownOf(stages) && k === 0 ? 'Shakedown' : `SS${k + 1 - shakedownOf(stages)}`);

// ------------------------------------------------------------------ what an event can be made of

/** The same for what the site draws or schedules by itself (ranked, CAREER, the official championships): never a driver's
 *  mod, whatever place it was sent with ("The pool" at the top). */
export const siteCatalog = (routes, now = Date.now()) => ({ ...catalog(routes.filter((r) => !modOfStage(r.stage_id)), now), modCars: [] });

/** The stages a league event can use (the routes with the game's stage id), the cars and classes, the weathers.
 *  routes: [{track, stage_id, length}]. */
export function catalog(routes, now = Date.now()) {
  const byRally = new Map(EVENT_RALLIES.map((r) => [r, []]));
  const community = new Map();                     // place -> its community stages (COMMUNITY_EVENT_GROUPS)
  for (const r of routes) {
    const mod = modOfStage(r.stage_id);           // (a driver's: under the place it was sent with, known before its track is)
    if (mod && mod.guessed) continue;              // (nobody has driven it yet: its name in a run isn't sure, src/modset.js)
    const rally = mod ? mod.item.mod.place : stageParts(r.track).rally;
    const item = r.stage_id && !byRally.has(rally) && rally ? eventItemOf(r.stage_id) : null;
    if (item) {
      if (!community.has(rally)) community.set(rally, []);
      // (minApp: the first app that drives it in an event, eventAppOf)
      community.get(rally).push({ track: r.track, stageId: r.stage_id, name: menuName(r.stage_id) || stageParts(r.track).stageName,
        lengthM: Math.round(r.length || 0), surface: item.surface || null, requires: item.id, minApp: eventAppOf(item), ...(item.members ? { members: true } : {}),
        // (one of several in one download: which, or nobody finds Probark in DOWNLOADS; a player, 27 Dec 2026)
        ...((item.stages || []).length > 1 && item.name ? { from: item.name } : {}),
        // (when a new version takes its place: the form and the sheets warn, an event open at that moment changes stages)
        ...(item.changes > now ? { changes: item.changes } : {}) });
      continue;
    }
    if (!r.stage_id || r.remix || !byRally.has(rally)) continue;   // (never a remixed one: src/remixstages.js)
    byRally.get(rally).push({ track: r.track, stageId: r.stage_id,
      name: menuName(r.stage_id) || stageParts(r.track).stageName, lengthM: Math.round(r.length || 0) });
  }
  const classes = [];
  for (const c of CARS) if (!classes.some((k) => k.cls === c.cls)) classes.push({ cls: c.cls, group: c.group });
  return {
    rallies: EVENT_RALLIES.map((name) => ({ name, surface: SURFACE[name] || null,
      stages: byRally.get(name).sort((a, b) => a.name.localeCompare(b.name)) }))
      .concat([...community.keys()].sort((a, b) => a.localeCompare(b)).map((name) => {
        const stages = community.get(name).sort((a, b) => a.name.localeCompare(b.name));
        const surfaces = [...new Set(stages.map((s) => s.surface).filter(Boolean))];
        // (community: its stages need a COMMUNITY track installed, each stage's `requires`; minApp: the newest app any
        // of them needs in an event)
        const minApp = stages.map((s) => s.minApp).reduce((a, v) => (olderApp(a, v) ? v : a));
        return { name, surface: surfaces.length === 1 ? surfaces[0] : null, stages, community: true, minApp };
      })),
    cars: CARS.map((c) => ({ name: c.name, id: c.id, cls: c.cls, group: c.group })),
    // (apart: the drivers' mods an event may be all in, its one car; nothing draws from these, no class has them)
    modCars: eventModCars().map((c) => ({ name: c.name, id: c.id, cls: c.cls, group: c.group, requires: c.requires, minApp: c.minApp, ...(c.members ? { members: true } : {}) })),
    classes,
    weathers: Object.entries(WEATHER).map(([id, w]) => ({ id, label: w.label, game: w.game })),
    rules: { penalty: PENALTIES, levels: LEVELS, assists: ASSISTS, camera: CAMERAS, defaults: DEFAULT_RULES },
    points: { presets: POINTS_PRESETS, power: POWER_PRESET, defaults: DEFAULT_SEASON },
    limits: LIMITS,
  };
}

/** A league's settings from a form: -> {value: {name, about, public}} or {error}. */
export function checkLeague(b) {
  const name = text(b && b.name, LIMITS.name);
  if (name.length < 3) return { error: 'give the league a name (3 to 60 characters)' };
  // the description keeps its line breaks (at most one empty line in a row)
  const about = String(b.about == null ? '' : b.about).replace(/\r\n?/g, '\n').replace(/[\u0000-\u0009\u000b-\u001f\u007f]/g, ' ')
    .replace(/[ \t]+/g, ' ').replace(/ ?\n ?/g, '\n').replace(/\n{3,}/g, '\n\n').trim().slice(0, LIMITS.about);
  // hidden (0058): on no list, joined by its code only; always private
  const hidden = b.hidden === true || b.hidden === 1 ? 1 : 0;
  return { value: { name, about, public: hidden || b.public === false || b.public === 0 ? 0 : 1, hidden } };
}

const toMin = (t) => {
  const m = /^(\d{1,2}):(\d{2})$/.exec(String(t || ''));
  return m && +m[1] < 24 && +m[2] < 60 ? +m[1] * 60 + +m[2] : null;
};

/** An event's classes (a row of league_events): several for a multi-class event, one, or none (one car). */
export const eventClasses = (ev) => (ev.car_classes ? (Array.isArray(ev.car_classes) ? ev.car_classes : JSON.parse(ev.car_classes)) : ev.car_class ? [ev.car_class] : []);
/** An event's exact cars (#119: "RWD without the Audi"): [names] when its maker picked them, else null (every car of
 *  its class or classes). */
export const eventCars = (ev) => { const c = carsOf(ev); return c && !Array.isArray(c) ? Object.values(c).flat() : c; };
/** An event's cars as kept: a list of names, or its maker's own classes, {class: [names]} (the user, 27 Dec 2026: "Just allow it all"), or null. */
const carsOf = (ev) => (ev.cars ? (typeof ev.cars === 'string' ? JSON.parse(ev.cars) : ev.cars) : null);
/** An event's own classes, [{name, cars: [names]}] in their maker's order, or null: its classes are the game's. */
export const ownClasses = (ev) => { const c = carsOf(ev); return c && !Array.isArray(c) ? Object.entries(c).map(([name, cars]) => ({ name, cars })) : null; };
/** The class a car (by name) is in in this event: its maker's own, else the game's (a community car: Community); null when not known. */
export const classInEvent = (ev, name) => {
  const own = ownClasses(ev);
  return own ? (own.find((k) => k.cars.includes(name)) || {}).name || null : (anyCar(name) || {}).cls || null;
};
/** An event's cars as the form and checkEvent take them: {car} | {classes, byClass} | {cars, pickedCars, byClass} | {carClasses, byClass} | {carClass}. */
export function carsForm(ev) {
  const own = ownClasses(ev), cars = eventCars(ev), several = eventClasses(ev), byClass = !ev.one_table;
  return ev.car ? { car: ev.car } : own ? { classes: own, byClass } : cars ? { cars, pickedCars: cars, byClass }
    : several.length > 1 ? { carClasses: several, byClass } : { carClass: several[0] || null };
}
/** The classes its results are split by: its classes, unless its maker put everyone in one table (one_table). */
export const standingClasses = (ev) => (ev.one_table ? [] : eventClasses(ev));
/** May car c (cars.js) enter event ev? */
export const carFits = (ev, c) => !!c && (ev.car ? c.name === ev.car
  : eventCars(ev) ? eventCars(ev).includes(c.name) : eventClasses(ev).includes(c.cls));

/** A league's divisions as typed ("PRO, AM" or a list): [] for none. -> {value} or {error}. */
export function checkDivisions(v) {
  const list = (Array.isArray(v) ? v : String(v == null ? '' : v).split(',')).map((x) => text(x, 100)).filter(Boolean);
  if (list.length > LIMITS.divisions) return { error: `at most ${LIMITS.divisions} divisions` };
  if (list.some((x) => x.length > LIMITS.division)) return { error: `a division's name: ${LIMITS.division} characters at most` };
  if (new Set(list.map((x) => x.toLowerCase())).size < list.length) return { error: 'two divisions with the same name' };
  return { value: list };
}

/** An event from the builder: b = {name, rally, car | cars | classes ([{name, cars}]) | carClass | carClasses, byClass, rules, stages: [{track, day (1..), service, weather,
 *  time 'HH:MM'}], opens, closes (ms)}. cat: catalog(); maxStages: a CAREER rally's 20 (src/career.js). -> {value: row
 *  fields} or {error}. The stages must make a
 *  calendar the game takes: days in order from day 1, each day opening with a service park (set here), a later start
 *  time for each stage of a day. They may come from several locations (the user, 24 Nov 2026): the app gives the game
 *  each run of stages in one place as a Rally Weekend of its own, the car carried from one to the next (client
 *  leagues.legs / carried). b.rally: the location the builder starts from (any stage of any location is taken); the
 *  event's rally is its locations in the order driven, ' · ' between them (placesOf). */
export const PLACES_SEP = ' · ';
export const placesOf = (stages, cat) => [...new Set(stages.map((s) =>
  (cat.rallies.find((r) => r.stages.some((x) => x.track === s.track)) || {}).name).filter(Boolean))];
export function checkEvent(b, cat, now = Date.now(), opts = {}) {
  const { maxStages = LIMITS.stages, shakedown = false, roads = false } = opts;   // (this kind of event may open with one; may set the road at the start)
  if (!b || typeof b !== 'object') return { error: 'nothing sent' };
  const name = text(b.name, LIMITS.name);
  if (name.length < 3) return { error: 'give the event a name (3 to 60 characters)' };
  const list0 = Array.isArray(b.stages) ? b.stages : [];
  if (list0.some(isRemixed)) return { error: `${ssName(list0, list0.findIndex(isRemixed))}: remixed stages are no longer available: pick another stage` };
  const rally = cat.rallies.find((r) => r.name === b.rally) ||
    cat.rallies.find((r) => r.stages.some((x) => x.track === (list0[0] && list0[0].track)));
  if (!rally) return { error: 'pick a location' };
  let car = null, carClass = null, carClasses = null, cars = null;
  // (one of the game's, or of the community's that this catalog offers: the site's own draws have none, siteCatalog)
  const carIn = (n) => (cat.modCars || []).find((c) => c.name === n) || carByName(n);
  const several = Array.isArray(b.carClasses) ? [...new Set(b.carClasses.map(String))] : [];
  if (b.car) {
    const c = anyCar(b.car);
    if (!c) return { error: 'unknown car' };
    if (modCar(b.car) && !eventModCars().includes(c)) return { error: `${c.name} can't be driven in events now` };
    car = c.name;
  } else if (Array.isArray(b.classes) && b.classes.length) {   // its maker's own classes: any cars together, the community's too
    const own = {}, seen = new Set();
    if (b.classes.length < 2 || b.classes.length > LIMITS.ownClasses) return { error: `your own classes: 2 to ${LIMITS.ownClasses} of them` };
    for (const k of b.classes) {
      const name0 = text(k && k.name, 60).replace(/[|;:]/g, ' ').replace(/\s+/g, ' ').trim();
      if (!name0 || name0.length > LIMITS.ownClass) return { error: `each class needs a name of 1 to ${LIMITS.ownClass} characters` };
      if (Object.keys(own).some((n) => n.toLowerCase() === name0.toLowerCase())) return { error: `two classes are called ${name0}` };
      const list = [...new Set((Array.isArray(k.cars) ? k.cars : []).map(String))].map(carIn);
      if (!list.length) return { error: `pick at least one car for ${name0}` };
      if (list.some((c) => !c)) return { error: 'unknown car' };
      const twice = list.find((c) => seen.has(c.name));
      if (twice) return { error: `${twice.name} is in two classes` };
      list.forEach((c) => seen.add(c.name));
      own[name0] = list.map((c) => c.name);
    }
    cars = own; carClasses = Object.keys(own);
  } else if (Array.isArray(b.cars) && b.cars.length) {  // exact cars (#119): their classes follow from them
    const picked = [...new Set(b.cars.map(String))].map(carIn);
    if (picked.some((c) => !c)) return { error: 'unknown car' };
    if (picked.length === 1) return checkEvent({ ...b, cars: undefined, car: picked[0].name }, cat, now, opts);
    const names = new Set(picked.map((c) => c.name));
    cars = CARS.concat(cat.modCars || []).filter((c) => names.has(c.name)).map((c) => c.name);    // (in the catalog's order)
    const cls = cat.classes.map((x) => x.cls).concat(MOD_CLASS).filter((k) => picked.some((c) => c.cls === k));
    if (cls.length < new Set(picked.map((c) => c.cls)).size) return { error: 'unknown car class' };
    if (cls.length > 1) carClasses = cls; else carClass = cls[0];
  } else if (several.length > 1) {                     // several classes, each with its own standings (in the catalog's order)
    if (several.length > LIMITS.classes) return { error: `at most ${LIMITS.classes} car classes` };
    if (!several.every((k) => cat.classes.some((x) => x.cls === k))) return { error: 'unknown car class' };
    carClasses = cat.classes.map((x) => x.cls).filter((k) => several.includes(k));
  } else if (several.length === 1 && !b.carClass) {
    return checkEvent({ ...b, carClasses: undefined, carClass: several[0] }, cat, now, opts);
  } else if (b.carClass) {
    if (!cat.classes.some((k) => k.cls === b.carClass)) return { error: 'unknown car class' };
    carClass = b.carClass;
  } else return { error: 'pick a car or a car class' };
  const r = b.rules || {};
  const rules = {
    penalty: PENALTIES.includes(r.penalty) ? r.penalty : DEFAULT_RULES.penalty,
    respawn: r.respawn === undefined ? DEFAULT_RULES.respawn : !!r.respawn,
    damage: r.damage === undefined ? DEFAULT_RULES.damage : !!r.damage,
    damageIntensity: LEVELS.includes(r.damageIntensity) ? r.damageIntensity : DEFAULT_RULES.damageIntensity,
    wear: LEVELS.includes(r.wear) ? r.wear : DEFAULT_RULES.wear,
    failures: LEVELS.includes(r.failures) ? r.failures : DEFAULT_RULES.failures,
    hardcore: !!r.hardcore,
    assists: ASSISTS.includes(r.assists) ? r.assists : DEFAULT_RULES.assists,
  };
  // no driving aids = no ABS or traction control: the starting handbrake assist stays allowed (the user,
  // 4 Dec 2026, after Sander's 18 km run was thrown out for it; apps from 0.2.8 read startAssist)
  if (rules.assists === 'off') rules.startAssist = true;
  // live splits on its stages (the app's, as the dailies'): off unless the admins turn them on (the user, 28 Nov 2026).
  // They show the others' times, so the stage times are not hidden then (the hide below)
  if (r.splits === true || r.splits === 1 || r.splits === 'true') rules.splits = true;
  // each driver sees the results up to their own last stage only (hidden.js upTo; the user, 26 Dec 2026: "organisers can use it if
  // they want to"): off unless they turn it on. The times show then, stage by stage, so they are not hidden till the end; not with live splits
  else if (r.ownStages === true || r.ownStages === 1 || r.ownStages === 'true') rules.ownStages = true;

  // real-world weather (Ballaround, 3 Dec 2026): a place anywhere, its real weather on each stage's day and start time
  // (src/realweather.js, looked up before it opens; the stages' own weather until then). Edited: looked up again
  if (r.realWeather) {
    const place = checkPlace(r.realWeather);
    if (!place) return { error: 'pick the place for the real weather' };
    rules.realWeather = place;
  }

  if (r.camera === 'cockpit') rules.camera = 'cockpit';

  if (rules.damage && rules.damageIntensity === 'off') rules.damageIntensity = 'light';
  if (rules.hardcore) {          // what the game itself locks them at (and writes into its save) in Hardcore Mode
    Object.assign(rules, { damage: true, damageIntensity: 'realistic', wear: 'realistic', failures: 'realistic',
      penalty: 'realistic' });
  }
  // a retirement (DNF) keeps the driver in the event: each stage not driven counts as its slowest time + this many
  // minutes (eventStandings). Left out or 0: a DNF is out of the event, as before 0.1.5.
  const retire = Math.round(+r.retire);
  if (Number.isFinite(retire) && retire > 0) {
    if (retire > LIMITS.retireMinutes) return { error: `a retirement counts at most ${LIMITS.retireMinutes} minutes` };
    rules.retire = retire;
  }
  // a superrally (CAREER's, the user, 14 Dec 2026): a retirement may rejoin once, at the next Service Park or else at
  // the Power Stage; each stage it missed counts as this many minutes, and it is ranked with the finishers by its total
  // (eventStandings; leaguesapi.js 'superrally'). Left out or 0: none.
  const superrally = Math.round(+r.superrally);
  if (Number.isFinite(superrally) && superrally > 0) {
    if (superrally > LIMITS.retireMinutes) return { error: `a superrally's stage counts at most ${LIMITS.retireMinutes} minutes` };
    rules.superrally = superrally;
    if (r.superrallyAs === 'slowest') rules.superrallyAs = 'slowest';     // (BACK_IN_AS)
  }
  const list = Array.isArray(b.stages) ? b.stages : [];
  if (!list.length) return { error: 'add at least one stage' };
  if (list.length - shakedownOf(list) > maxStages) return { error: `at most ${maxStages} stages` };   // (the shakedown isn't one of them)
  // the shakedown: the first stage only, with a stage that counts after it, on a stage the rally doesn't use (it would
  // give that one away, and the app tells the two rallies in the game apart by their stages)
  const sd = list[0] && list[0].shakedown === true ? 1 : 0;
  if (list.some((s, k) => k && s && s.shakedown === true)) return { error: 'only the first stage can be the shakedown' };
  if (sd && !shakedown) return { error: 'only a rally or a championship event can have a shakedown' };
  if (sd && list.length < 2) return { error: 'add a stage after the shakedown' };
  // the shakedown as often as a driver likes until they start SS1 (issue #199; leaguesapi.js 'again'): only its last run is kept
  if (sd && r.shakedownAgain === true) rules.shakedownAgain = true;
  if (sd && list.some((s, k) => k && s && s.track === list[0].track)) return { error: 'the shakedown: pick a stage the rally doesn\'t use' };
  if (sd && list[1] && list[1].day !== 1) return { error: 'the shakedown is on day 1, before SS1' };
  const ss = (k) => ssName(list, k);
  const stages = [];
  for (const [k, s] of list.entries()) {
    const st = rally.stages.find((x) => x.track === (s && s.track)) ||
      cat.rallies.map((r) => r.stages.find((x) => x.track === (s && s.track))).find(Boolean);
    if (!st) return { error: `${ss(k)}: pick a stage of ${rally.name}` };
    const day = Number.isInteger(s.day) ? s.day : NaN;
    const prev = stages[k - 1];
    if (k === 0 ? day !== 1 : !(day === prev.day || day === prev.day + 1)) return { error: 'the days come in order, from day 1' };
    if (!WEATHER[s.weather]) return { error: `${ss(k)}: pick the weather` };
    // dynamic weather (testers, 29 Nov 2026): the weather it turns to during the stage, the game's own dynamic weather
    // from a seed the server gives (the same for every driver: eventOut), timed from each driver's own start (the mod)
    const turnsTo = s.turnsTo == null || s.turnsTo === '' || s.turnsTo === s.weather ? null : s.turnsTo;
    if (turnsTo && !WEATHER[turnsTo]) return { error: `${ss(k)}: unknown weather to turn to` };
    // the road as it starts (ROADS; issue #135), where the app's start is checked for it: a rally's and a championship's events
    const road = s.road == null || s.road === '' ? null : s.road;
    if (road && !Object.hasOwn(ROADS, road)) return { error: `${ss(k)}: unknown road at the start` };
    if (road && !roads) return { error: 'only a rally or a championship event can set the road at the start' };
    const min = toMin(s.time);
    if (min === null) return { error: `${ss(k)}: the start time is HH:MM` };
    const opening = k === sd;                          // (SS1 after a shakedown: a rally of its own, from a service park)
    if (prev && !opening && prev.day === day && min <= toMin(prev.time)) return { error: `${ss(k)} starts after ${ss(k - 1)} on the same day` };
    stages.push({ track: st.track, day, service: !prev || opening || prev.day !== day ? true : !!s.service, weather: s.weather,
      ...(turnsTo ? { turnsTo } : {}), ...(road ? { road } : {}),
      // (the World Rally Series' extras, src/wrs.js: the service park's kind (the game's Short 30 / Long 90 min), a stage
      // set up as a rally of its own (leg), the power stage)
      ...(['short', 'long'].includes(s.zone) ? { zone: s.zone } : {}), ...(s.leg === true || (sd && opening) ? { leg: true } : {}),
      ...(s.power === true ? { power: true } : {}), ...(sd && k === 0 ? { shakedown: true } : {}),
      time: `${String(Math.floor(min / 60)).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}` });
  }
  const days = stages[stages.length - 1].day;
  if (days > LIMITS.days) return { error: `at most ${LIMITS.days} days` };
  for (let d = 1; d <= days; d++) {
    // (the shakedown is a rally of its own in the game: not one of its day's)
    if (stages.filter((s) => s.day === d && !s.shakedown).length > LIMITS.stagesPerDay) return { error: `at most ${LIMITS.stagesPerDay} stages a day` };
  }
  const opens = Math.round(+b.opens), closes = Math.round(+b.closes);
  if (!Number.isFinite(opens) || !Number.isFinite(closes)) return { error: 'set when the event opens and closes' };
  if (closes <= opens) return { error: 'the event closes after it opens' };
  if (closes - opens > LIMITS.windowDays * 86400000) return { error: `an event is open for at most ${LIMITS.windowDays} days` };
  if (closes < now + 3600000) return { error: 'the event must stay open for at least another hour' };
  return { value: { name, rally: placesOf(stages, cat).join(PLACES_SEP), car, car_class: carClass, car_classes: carClasses,
    cars, one_table: carClasses && b.byClass === false ? 1 : 0, rules, stages, opens, closes, hide: checkHide(rules.splits || rules.ownStages ? { ...(b.hide || {}), times: false } : b.hide) } };
}

/** What of an event is kept from its drivers until it ends (src/hidden.js): b.hide = {weather, times, stages} (each
 *  true / false). Left out: everything hidden, the default for every event made from 2026-11 on. -> the same, or null
 *  when nothing is hidden. */
export function checkHide(v) {
  const h = v && typeof v === 'object' ? v : {};
  const out = { weather: h.weather === undefined ? true : !!h.weather, times: h.times === undefined ? true : !!h.times,
    stages: h.stages === undefined ? true : !!h.stages };
  return out.weather || out.times || out.stages ? out : null;
}

// ------------------------------------------------------------------ seasons

/** A list of whole points typed in ("25, 18, 15" or [25, 18, 15]) -> numbers, or null. */
function pointsList(v, max, maxLen) {
  const a = Array.isArray(v) ? v : String(v == null ? '' : v).split(/[\s,;]+/).filter(Boolean);
  if (a.length > maxLen) return null;
  const out = a.map(Number);
  return out.every((x) => Number.isInteger(x) && x >= 0 && x <= max) ? out : null;
}

/** A season from its form: b = {name, points: {table, finisher}, power, drop}. -> {value} or {error}. */
export function checkSeason(b) {
  if (!b || typeof b !== 'object') return { error: 'nothing sent' };
  const name = text(b.name, LIMITS.name);
  if (name.length < 3) return { error: 'give the season a name (3 to 60 characters)' };
  const p = b.points || {};
  const table = pointsList(p.table, 1000, 50);
  if (!table || !table.length) return { error: 'the points: whole numbers from P1 down, e.g. 25, 18, 15, 12 (50 at most)' };
  const finisher = p.finisher == null || p.finisher === '' ? 0 : Number(p.finisher);
  if (!Number.isInteger(finisher) || finisher < 0 || finisher > 100) return { error: 'the points for every other finisher: 0 to 100' };
  const power = pointsList(b.power == null ? [] : b.power, 100, 10);
  if (!power) return { error: 'the Power Stage bonus: up to 10 whole numbers from P1 down, e.g. 5, 4, 3, 2, 1' };
  while (power.length && !power[power.length - 1]) power.pop();
  const drop = b.drop == null || b.drop === '' ? 0 : Number(b.drop);
  if (!Number.isInteger(drop) || drop < 0 || drop > 10) return { error: 'worst rounds dropped: 0 to 10' };
  // a DNF kept in an event's results by its retirement rule (rules.retire: classified, seasonStandings): scores for its
  // place (true) or nothing (false), the season's choice (#162, 21 Dec 2026: "the season's rules say a DNF scores
  // nothing"). A season saved before it has none: scores, as it did.
  const retired = p.retired === true || p.retired === 'yes' || p.retired === 1 || p.retired === '1';
  return { value: { name, points: { table, finisher, retired }, power, drop } };
}

/** A season's rating limits in words (src/classlock.js), '' without any. */
const ratingWords = (min, max) => (min == null && max == null ? '' : ` For drivers with a daily rating of ${min == null ? `${max} or lower` : max == null ? `${min} or higher`
  : `${min} to ${max}`} when they start their first round.`);

/** How a season scores, in words (the website and the Discord posts). */
export function describeSeason(s) {
  const t = s.points.table;
  // (a long table going down by one a place after P10, CAREER's: in words, not 30 numbers)
  const tail = t.length > 11 && t.slice(11).every((x, i) => x === t[10 + i] - 1);
  let out = (tail ? `${t.slice(0, 10).join('-')} points for P1–P10, then ${t[10]} for P11 and one less a place to ${t[t.length - 1]} for P${t.length}`
    : `${t.join('-')} points for P1–P${t.length}`) + (s.points.finisher ? `, then ${s.points.finisher} for every finisher` : '');
  if (s.power && s.power.length) out += `; Power Stage (each event's last stage): ${s.power.join('-')} bonus points`;
  if (s.drop) out += `; each driver's ${s.drop === 1 ? 'worst round is' : `${s.drop} worst rounds are`} dropped${s.power && s.power.length ? ', Power Stage points included' : ''}`;
  return out + (s.points.retired === false ? '. A DNF or DSQ scores nothing.'
    : '. A DSQ scores nothing. A DNF scores nothing, unless an event\'s retirement rule keeps it in the results: then it scores for its place.')
    + (s.classLock ? ' Drivers keep the class of their first round for the whole season.' : '') + ratingWords(s.ratingMin, s.ratingMax);
}

// ------------------------------------------------------------------ penalties

/** A steward's time penalty: b = {steamId, seconds (negative gives time back), stage (1.., or empty for the total),
 *  reason}. -> {value: {ms, stage (0-based or null), reason}} or {error}. */
export function checkPenalty(b, nStages) {
  const ms = Math.round(Number(b && b.seconds) * 1000);
  if (!Number.isFinite(ms) || ms === 0 || Math.abs(ms) > LIMITS.penaltyMs) {
    return { error: 'a time penalty in seconds (negative gives time back), an hour at most' };
  }
  let stage = null;
  if (b.stage != null && b.stage !== '') {
    const s = Number(b.stage);
    if (!Number.isInteger(s) || s < 1 || s > nStages) return { error: 'pick a stage, or the total' };
    stage = s - 1;
  }
  const reason = text(b.reason, LIMITS.reason);
  if (reason.length < 3) return { error: 'give a reason: everyone sees it' };
  return { value: { ms, stage, reason } };
}

// ------------------------------------------------------------------ standings

export const eventStatus = (ev, now) => (now < ev.opens ? 'upcoming' : now < ev.closes ? 'open' : 'closed');

/** An entry as the boards show it: disqualified by the stewards = DSQ; running past the close (and its grace) = DNF. */
export function entryState(e, ev, now) {
  if (e.dsq) return { status: 'dsq', reason: e.dsq };
  if (e.status === 'running' && now > ev.closes + LIMITS.graceMs) return { status: 'dnf', reason: 'not finished in time' };
  return { status: e.status, reason: e.reason || '' };
}

const rankBy = (list, key, out) => list.forEach((x, i) => {
  x[out] = i && x[key] === list[i - 1][key] ? list[i - 1][out] : i + 1;
});

/** The `retired` mark of a stage missed under a superrally (league_stage_times.retired; leaguesapi.js superrally). */
export const SUPERRALLY = 'superrally';
/** The stage a retired entry may rejoin at under the event's superrally (rules.superrally): the next stage after the
 *  one it retired on that opens with a Service Park, else the last stage, the Power Stage (the rejoiner gets a Service
 *  Park there of its own: the user, 14 Dec 2026, "to let everyone have a go"); or null: none (no superrally, rejoined
 *  once already, not a DNF, a DSQ, the event closed, retired on the last stage). stages: the event's. */
export function superrallyAt(ev, rules, stages, entry, now) {
  if (!rules || !(rules.superrally > 0) || !entry || entry.status !== 'dnf' || entry.dsq || entry.superrally != null) return null;
  if (now >= ev.closes) return null;
  for (let k = entry.done + 1; k < stages.length; k++) if (stages[k] && stages[k].service) return k;
  return entry.done + 1 < stages.length ? stages.length - 1 : null;
}
/** An event's standings. ev: {stages, opens, closes}; entries: rows (+ name, country, avatar; dsq = the stewards'
 *  reason); times: rows of league_stage_times; penalties: rows of league_penalties (stage_no null = on the total).
 *  -> {rows: [{steamId, name, country, avatar, car, status, reason, done, totalMs, penaltyMs (the game's), stewardMs,
 *  rank, gapMs, stages: [{timeMs, penaltyMs, stewardMs, totalMs, pos, cumPos}]}], stages: per stage [{steamId, totalMs,
 *  pos}]}. A stage's total = the game's time + its penalties + the stewards' on that stage. Order: finished by total,
 *  then still running (most stages first), then DNFs (most stages first), then DSQs. A DSQ takes no position.
 *  ev.retireMs (the event's rules.retire, in ms): a stage retired (a time row with `retired`, its reason: driven without
 *  the app, leaguesapi missed) counts as the slowest total on that stage + retireMs (a cell {retired: true, reason,
 *  totalMs}), and a DNF stays classified (classified: true, a rank and a total, after everyone who finished) with each
 *  stage it did not drive counted the same. Finishers and classified DNFs rank by stages driven, then the total. Not
 *  while a stage to price has no time from anyone yet (totalMs null). The gaps while it runs: cumGapMs on a stage's cell,
 *  liveGapMs / liveGapAfter on a row not finished (below). ev.superMs (rules.superrally, in ms): a stage missed under a
 *  superrally (`retired` SUPERRALLY) counts as superMs flat, or as the slowest total on it + superMs (ev.superSlowest:
 *  rules.superrallyAs), whatever the retirement rule, and as driven: a superrally's finisher ranks among the finishers by total.
 *  With a shakedown (shakedownOf): also shakedown: its own results [{steamId, name, country, car, totalMs, pos}], each cell
 *  of it `place`, and a row `warming` while its driver has not started SS1. */
export function eventStandings(ev, entries, times, now = Date.now(), penalties = []) {
  const n = ev.stages.length;
  // a stage the stewards cancelled (leaguesapi stewardStage, issue #117): nobody's time, position or penalty on it
  // counts; a driver's cell there says so ({cancelled: true, totalMs: 0}), and it isn't one of the stages driven
  // the shakedown the same: its cell {shakedown: true, totalMs: 0, timeMs (what it was driven in; null: retired on it)}
  const sd = shakedownOf(ev.stages);
  const off = ev.stages.map((s) => !!(s && (s.cancelled || s.shakedown)));
  const offCell = (x, k) => (k < sd
    ? { shakedown: true, timeMs: x && !x.retired ? x.time_ms + x.penalty_ms : null, place: x ? places.get(x.steam_id) || null : null, penaltyMs: 0, stewardMs: 0, totalMs: 0, pos: null, cumPos: null, splits: null }
    : { cancelled: true, timeMs: null, penaltyMs: 0, stewardMs: 0, totalMs: 0, pos: null, cumPos: null, splits: null });
  // its own results (the user, 26 Dec 2026: "There are still results from it"): everyone who finished it by time, no part
  // of any total or point; also those who never started SS1 after it
  const shakedown = !sd ? null : times.filter((t) => t.stage_no === 0 && !t.retired).flatMap((t) => {
    const e = entries.find((x) => x.steam_id === t.steam_id);
    return e && !e.dsq ? [{ steamId: e.steam_id, name: e.name || 'Driver', country: e.country || null, car: e.car, totalMs: t.time_ms + t.penalty_ms }] : [];
  }).sort((a, b) => a.totalMs - b.totalMs);
  if (shakedown) rankBy(shakedown, 'totalMs', 'pos');
  const places = new Map((shakedown || []).map((x) => [x.steamId, x.pos]));
  const warming = (e) => e.status === 'running' && (e.done < sd || (e.done === sd && e.on_stage == null));   // (SS1 not started)
  // (the shakedown driven and SS1 never started: not a DNF of the rally once it is over, but no start)
  if (sd) entries = entries.filter((e) => e.dsq || !warming(e) || now <= ev.closes + LIMITS.graceMs);
  const byDriver = new Map(entries.map((e) => [e.steam_id, { e, t: new Array(n).fill(null), pen: new Array(n).fill(0), over: 0 }]));
  for (const t of times) {
    const d = byDriver.get(t.steam_id);
    if (d && t.stage_no >= 0 && t.stage_no < n) d.t[t.stage_no] = t;
  }
  for (const p of penalties) {
    const d = byDriver.get(p.steam_id);
    if (!d) continue;
    if (p.stage_no != null && p.stage_no >= 0 && p.stage_no < n) { if (!off[p.stage_no]) d.pen[p.stage_no] += p.ms; }
    else d.over += p.ms;
  }
  const driven = (x) => x && !x.retired;               // (a stage retired rather than driven: leaguesapi missed)
  // (a stage missed under a superrally counts as driven for the ranking: its driver ranks with the finishers by total)
  const counted = (x) => x && (!x.retired || x.retired === SUPERRALLY);
  const stageTotal = (d, k) => d.t[k].time_ms + d.t[k].penalty_ms + d.pen[k];
  // stage positions (each stage on its own); no DSQ among them
  const stages = [];
  for (let k = 0; k < n; k++) {
    const on = off[k] ? [] : [...byDriver.values()].filter((d) => driven(d.t[k]) && !d.e.dsq)
      .map((d) => ({ steamId: d.e.steam_id, name: d.e.name, totalMs: stageTotal(d, k) }));
    on.sort((a, b) => a.totalMs - b.totalMs);
    rankBy(on, 'totalMs', 'pos');
    stages.push(on);
  }
  // the retirement rule: a stage retired, or not driven by a DNF, counts as its slowest total + ev.retireMs (none while
  // nobody has a time on it)
  const worst = stages.map((on) => (on.length ? on[on.length - 1].totalMs : null));
  const slowest = worst.map((ms) => (ev.retireMs > 0 && ms != null ? ms + ev.retireMs : null));
  // a superrally's missed stage (a time row `retired` SUPERRALLY: leaguesapi superrally): ev.superMs flat (the user,
  // 14 Dec 2026: "dont do slowest, just put 30 minutes"), or by the organizer's choice the slowest time and those minutes, so missing a
  // stage is never faster than driving it (issue #233). Nobody's time on it yet: no price, as with the retirement rule; nobody's when
  // the event is over: the minutes alone
  const missedMs = (k) => (!ev.superSlowest ? ev.superMs || 0 : worst[k] != null ? worst[k] + (ev.superMs || 0)
    : now > ev.closes + LIMITS.graceMs ? ev.superMs || 0 : null);
  const standIn = (d, k, x) => {
    const base = x && x.retired === SUPERRALLY ? missedMs(k) : slowest[k];
    return { retired: true, reason: (x && x.retired) || null, ...(x && x.retired === SUPERRALLY ? { superrally: true } : {}), timeMs: null,
      penaltyMs: 0, stewardMs: d.pen[k], totalMs: base == null ? null : base + d.pen[k], pos: null, cumPos: null, splits: null };
  };
  // positions after each stage: the total so far, a missed stage at its price as in the result (lockekazumaru, 30 Dec 2026: 5
  // minutes for SS3 left out, "2nd" after SS4 and 17th in the end); none after one that has no price yet
  for (const d of byDriver.values()) {
    let sum = 0;
    for (let k = 0; k < n; k++) {
      const x = d.t[k];
      if (off[k] || !x) continue;
      const ms = driven(x) ? stageTotal(d, k) : standIn(d, k, x).totalMs;
      sum = sum == null || ms == null ? null : sum + ms;
      const on = driven(x) && stages[k].find((y) => y.steamId === d.e.steam_id);
      if (on) on.cumMs = sum;
    }
  }
  for (const on of stages) rankBy(on.filter((x) => x.cumMs != null).sort((a, b) => a.cumMs - b.cumMs), 'cumMs', 'cumPos');
  const rows = [...byDriver.values()].map((d) => {
    const { e, t } = d;
    const st = entryState(e, ev, now);
    const done = t.filter(Boolean).length;
    // the stewards' penalties on stages not driven (yet) count on the total
    const stewardMs = d.over + d.pen.reduce((a, x) => a + x, 0);
    const cells = t.map((x, k) => {
      if (off[k]) return x ? offCell(x, k) : null;
      if (!x) return null;
      if (x.retired) return standIn(d, k, x);
      const s = stages[k].find((y) => y.steamId === e.steam_id) || {};
      return { timeMs: x.time_ms, penaltyMs: x.penalty_ms, stewardMs: d.pen[k], totalMs: stageTotal(d, k),
        pos: s.pos || null, cumPos: s.cumPos || null, splits: x.splits ? JSON.parse(x.splits) : null,
        // (the app's own splits, at the route's fractions as the dailies': the live splits, rules.splits)
        ...(x.live_splits ? { liveSplits: JSON.parse(x.live_splits) } : {}) };
    });
    const unpriced = cells.some((x) => x && x.totalMs == null);   // a retired stage nobody has a time on yet
    const totalMs = unpriced ? null : cells.reduce((a, x, k) => a + (x ? x.totalMs : d.pen[k]), 0) + d.over;
    return {
      steamId: e.steam_id, name: e.name || 'Driver', country: e.country || null, avatar: e.avatar || null, car: e.car,
      cls: classInEvent(ev, e.car), division: e.division || null,
      status: st.status, reason: st.reason, done, driven: t.filter((x, k) => counted(x) && !off[k]).length, totalMs, stewardMs,
      penaltyMs: t.reduce((a, x, k) => a + (driven(x) && !off[k] ? x.penalty_ms : 0), 0), stages: cells,
      ...(cells.some((x) => x && x.retired) ? { retiredStages: cells.filter((x) => x && x.retired).length } : {}),
      ...(e.superrally != null ? { superrally: e.superrally } : {}),
      ...(sd && warming(e) ? { warming: true } : {}),   // (on the shakedown, or past it: SS1 not started)
    };
  });
  for (const r of rows) {                              // a DNF kept in: every stage it did not drive priced as retired
    if (ev.retireMs > 0 && r.status === 'dnf' && r.totalMs != null && r.stages.every((x, k) => x || off[k] || slowest[k] != null)) {
      const d = byDriver.get(r.steamId);
      r.stages = r.stages.map((x, k) => x || (off[k] ? offCell(null, k) : standIn(d, k, null)));
      r.totalMs = r.stages.reduce((a, x) => a + x.totalMs, 0) + d.over;
      r.classified = true;
    }
  }
  // finished (most stages driven first, then the total), then the classified retirements (the same), then the rest; a
  // finish with a retired stage nobody has a time on yet waits after them, unranked
  const ranked = (r) => (r.status === 'finished' || r.classified) && r.totalMs != null;
  const order = (r) => (ranked(r) ? (r.classified ? 1 : 0) : r.status === 'finished' ? 2 : { running: 3, dnf: 4, dsq: 5 }[r.status]);
  rows.sort((a, b) => order(a) - order(b) || b.driven - a.driven || (a.status === 'finished' || a.classified ? 0 : b.done - a.done)
    || (a.totalMs ?? Infinity) - (b.totalMs ?? Infinity) || a.name.localeCompare(b.name));
  const fin = rows.filter(ranked);
  fin.forEach((x, i) => {
    const p = fin[i - 1];
    x.rank = p && p.totalMs === x.totalMs && p.driven === x.driven && !!p.classified === !!x.classified ? p.rank : i + 1;
  });
  fin.forEach((r) => { r.gapMs = r.totalMs - fin[0].totalMs; });
  // several classes: each stage's places within each class too, on the stage (clsPos) and over the rally so far
  // (clsCumPos), for the end of a stage (issue #119, giogas_02: "class standings at each stage's end")
  if (standingClasses(ev).length > 1) {
    const clsOf = new Map(rows.map((r) => [r.steamId, r.cls || '']));
    stages.forEach((on, k) => {
      const byCls = new Map();
      for (const x of on) { const c = clsOf.get(x.steamId) || ''; byCls.set(c, [...(byCls.get(c) || []), x]); }
      for (const list of byCls.values()) {
        const st = [...list].sort((a, b) => a.totalMs - b.totalMs);
        rankBy(st, 'totalMs', 'clsPos');
        rankBy(list.filter((x) => x.cumMs != null).sort((a, b) => a.cumMs - b.cumMs), 'cumMs', 'clsCumPos');
      }
      for (const r of rows) {
        const cell = r.stages[k], x = on.find((y) => y.steamId === r.steamId);
        if (cell && x && !off[k] && !cell.retired) Object.assign(cell, { clsPos: x.clsPos, clsCumPos: x.clsCumPos || null });
      }
    });
  }
  // several classes (a multi-class event, a CUSTOM one too: the user, 4 Dec 2026): each class's own place and gap
  if (standingClasses(ev).length > 1) {
    const byCls = new Map();
    for (const r of fin) {
      const k = r.cls || '';
      const c = byCls.get(k) || [];
      const p = c[c.length - 1];
      r.clsRank = p && p.totalMs === r.totalMs && p.driven === r.driven && !!p.classified === !!r.classified ? p.clsRank : c.length + 1;
      r.clsGapMs = r.totalMs - (c[0] || r).totalMs;
      c.push(r);
      byCls.set(k, c);
    }
  }
  // while the event runs: the gap at the stages a driver has driven (a user, 26 Nov 2026: the gaps were only there once
  // everyone had finished). cumGapMs on each stage's cell: that driver's time over the stages so far against the best
  // time anyone had over the same stages (a driver who retired later counts as far as they went); liveGapMs on a row
  // not finished (running, or a DNF with stages driven): the same after its last stage, liveGapAfter: how many stages
  // that is. A finisher keeps gapMs (to the winner's total). Stewards' penalties on the whole count in the totals only.
  const cums = new Map();
  for (const r of rows) {
    if (r.status === 'dsq') continue;
    const c = [];
    let sum = 0;
    for (const x of r.stages) { if (!x || x.retired || x.totalMs == null) break; sum += x.totalMs; c.push(sum); }
    cums.set(r.steamId, c);
  }
  const best = Array.from({ length: n }, (_, k) => {
    let b = null;
    for (const c of cums.values()) if (c.length > k && (b === null || c[k] < b)) b = c[k];
    return b;
  });
  for (const r of rows) {
    const c = cums.get(r.steamId);
    if (!c || c.length <= sd) continue;
    c.forEach((v, k) => { if (k >= sd) r.stages[k].cumGapMs = v - best[k]; });
    if (r.gapMs === undefined) Object.assign(r, { liveGapMs: c[c.length - 1] - best[c.length - 1], liveGapAfter: c.length - sd });
  }
  return { rows, stages, ...(shakedown ? { shakedown } : {}) };
}

/** An event's standings again within each of its classes (a multi-class event: classes has 2 or more) and each of the
 *  league's divisions (entries' `division`): positions, stage positions and gaps among them only. ->
 *  [{kind: 'class' | 'division', name, rows, stages}], in the order given (the same for every event of a season). */
export function groupStandings(ev, entries, times, now, penalties, classes, divisions) {
  const groups = [...(classes.length > 1 ? classes.map((name) => ({ kind: 'class', name, of: (e) => classInEvent(ev, e.car) === name })) : []),
    ...divisions.map((name) => ({ kind: 'division', name, of: (e) => e.division === name }))];
  return groups.map((g) => ({ kind: g.kind, name: g.name, ...eventStandings(ev, entries.filter(g.of), times, now, penalties) }));
}

/** A season's championship. season: {points: {table, finisher}, power, drop}; events: the season's events in order,
 *  [{id, status, rows, stages}] (eventStandings() of each). Events not open yet count for nothing; those still open
 *  count as they stand. Points: the table from P1, then `finisher` for every other finisher; the Power Stage bonus for
 *  the fastest on each event's last stage (finishers only); a DNF or DSQ scores nothing, but a DNF classified under the
 *  event's retirement rule (eventStandings) scores for its position, unless the season says not (points.retired: false,
 *  #162: then its place is kept in the event's table, 0 points). With `drop`, each driver's
 *  worst rounds (one not entered = 0) don't count once more rounds than that have been run. Ties: more wins, then more
 *  events finished. -> [{steamId, name, country, rank, points, wins, finished, cells: {eventId: {pos, pts, power,
 *  dropped, dnf, dsq, running}}}] */
export function seasonStandings(season, events) {
  const run = events.filter((e) => e.status !== 'upcoming');
  const t = new Map();
  for (const ev of run) {
    // (an event may score its own table: CAREER's Season Finale, x1.5)
    const table = (ev.points || season.points).table, power = ev.power || season.power || [];
    const last = ev.stages[ev.stages.length - 1] || [];
    for (const r of ev.rows) {
      if (!t.has(r.steamId)) t.set(r.steamId, { steamId: r.steamId, name: r.name, country: r.country, points: 0, wins: 0, finished: 0, cells: {} });
      const p = t.get(r.steamId);
      if (r.status === 'finished' || (r.classified && season.points.retired !== false)) {
        const base = r.rank <= table.length ? table[r.rank - 1] : season.points.finisher;
        const ps = last.find((x) => x.steamId === r.steamId);
        const bonus = ps && ps.pos <= power.length ? power[ps.pos - 1] : 0;
        if (r.status === 'finished') p.finished++;
        if (r.rank === 1) p.wins++;
        p.cells[ev.id] = { pos: r.rank, pts: base + bonus, power: bonus, ...(r.classified ? { classified: true } : {}) };
      } else {
        p.cells[ev.id] = { pos: null, pts: 0, dnf: r.status === 'dnf', dsq: r.status === 'dsq', running: r.status === 'running' };
      }
    }
  }
  // (drop: the worst k; best: only the best n count, the rest dropped once more than n have run)
  const k = season.best ? Math.max(0, run.length - season.best) : (season.drop || 0);
  for (const p of t.values()) {
    const scores = run.map((ev) => ({ id: ev.id, pts: (p.cells[ev.id] || {}).pts || 0 }));
    const dropped = k > 0 && run.length > k ? [...scores].sort((a, b) => a.pts - b.pts).slice(0, k).map((s) => s.id) : [];
    for (const id of dropped) p.cells[id] = { ...(p.cells[id] || { pos: null, pts: 0, absent: true }), dropped: true };
    p.points = scores.filter((s) => !dropped.includes(s.id)).reduce((a, s) => a + s.pts, 0);
  }
  const out = [...t.values()].sort((a, b) => b.points - a.points || b.wins - a.wins || b.finished - a.finished || a.name.localeCompare(b.name));
  out.forEach((p, i) => {
    const q = out[i - 1];
    p.rank = q && q.points === p.points && q.wins === p.wins && q.finished === p.finished ? q.rank : i + 1;
  });
  return out;
}

// ------------------------------------------------------------------ banners

// The owner's picture across the top of the league's page: the website cuts it to 3:1 and makes it a 1200 x 400 JPEG
// before sending it. The server keeps what it is sent if it is a PNG, JPEG or WebP of that shape (never SVG or anything
// a browser could run) and serves it with its type from its bytes.
export const BANNER = { maxBytes: 250_000, minW: 600, maxW: 2400, maxH: 1200, minRatio: 2, maxRatio: 4.5 };

const u16be = (b, i) => (b[i] << 8) | b[i + 1];
const u16le = (b, i) => b[i] | (b[i + 1] << 8);
const u24le = (b, i) => b[i] | (b[i + 1] << 8) | (b[i + 2] << 16);
const ascii = (b, i, n) => String.fromCharCode(...b.subarray(i, i + n));

/** An image's type and size from its bytes: {type, w, h} for a PNG, JPEG or WebP, else null. */
export function sniffImage(b) {
  if (!(b instanceof Uint8Array) || b.length < 32) return null;
  if (b[0] === 0x89 && ascii(b, 1, 3) === 'PNG' && ascii(b, 12, 4) === 'IHDR') {
    const w = (b[16] << 24 >>> 0) + (b[17] << 16) + (b[18] << 8) + b[19];
    const h = (b[20] << 24 >>> 0) + (b[21] << 16) + (b[22] << 8) + b[23];
    return { type: 'image/png', w, h };
  }
  if (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) {        // JPEG: its size is in the frame header (SOFn)
    let i = 2;
    while (i + 9 < b.length) {
      if (b[i] !== 0xff) return null;
      const m = b[i + 1];
      if (m === 0xff) { i++; continue; }
      if (m === 0xd8 || m === 0x01 || (m >= 0xd0 && m <= 0xd7)) { i += 2; continue; }
      if (m >= 0xc0 && m <= 0xcf && m !== 0xc4 && m !== 0xc8 && m !== 0xcc) {
        return { type: 'image/jpeg', w: u16be(b, i + 7), h: u16be(b, i + 5) };
      }
      if (m === 0xd9 || m === 0xda) return null;               // the end, or the picture data, with no frame header
      i += 2 + u16be(b, i + 2);
    }
    return null;
  }
  if (ascii(b, 0, 4) === 'RIFF' && ascii(b, 8, 4) === 'WEBP') {
    const chunk = ascii(b, 12, 4);
    if (chunk === 'VP8X') return { type: 'image/webp', w: u24le(b, 24) + 1, h: u24le(b, 27) + 1 };
    if (chunk === 'VP8L' && b[20] === 0x2f) {
      const bits = (b[21] | (b[22] << 8) | (b[23] << 16) | (b[24] << 24)) >>> 0;
      return { type: 'image/webp', w: (bits & 0x3fff) + 1, h: ((bits >>> 14) & 0x3fff) + 1 };
    }
    if (chunk === 'VP8 ' && b[23] === 0x9d && b[24] === 0x01 && b[25] === 0x2a) {
      return { type: 'image/webp', w: u16le(b, 26) & 0x3fff, h: u16le(b, 28) & 0x3fff };
    }
  }
  return null;
}

/** A banner as sent: -> {value: {type, w, h}} or {error, status}. */
export function checkBanner(bytes) {
  if (bytes.length > BANNER.maxBytes) {
    return { status: 413, error: `the picture is ${Math.round(bytes.length / 1000)} KB: ${BANNER.maxBytes / 1000} KB at most` };
  }
  const img = sniffImage(bytes);
  if (!img) return { status: 415, error: 'a PNG, JPEG or WebP picture, please' };
  const r = img.w / img.h;
  if (img.w < BANNER.minW || img.w > BANNER.maxW || img.h > BANNER.maxH || !(r >= BANNER.minRatio && r <= BANNER.maxRatio)) {
    return { status: 422, error: `a wide picture, about 3:1 (it is ${img.w} x ${img.h})` };
  }
  return { value: img };
}

/** Where a league's banner is (its address changes with each new one, so browsers keep it for good), or null. */
export const bannerUrl = (id, version) => (version ? `/l/${id}/banner?v=${version}` : null);
