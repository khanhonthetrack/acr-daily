// The leagues' API (the rules and standings: src/leagues.js). The website signs in with a session cookie, the app with
// its Bearer token. Who may do what: every championship is listed and can be opened, public or private; anyone signed
// in joins a public one, and asks to join a private one (an application, with a short word to its admins: 0043),
// which its owner or an admin accepts or declines (the driver is told in their inbox); they can also add a driver
// straight away. Members drive its events; admins (and the owner) run events and seasons, the applications, the
// members (add, remove, ban, divisions) and the stewarding (time penalties, disqualifications); only the owner changes
// the league's settings, banner and Discord posts, makes or unmakes admins, and deletes it. Invite codes let nobody into
// a championship any more: a code is a private rally's password (every rally is listed, a private one with a lock).
//
//   GET  /api/catalog                         what an event can be made of
//   GET  /api/events/template.xlsx | .csv    the event sheet to start from (?for=league|rally|cup|custom, ?sep=; for a CSV
//                                             a European Excel opens): src/eventsheet.js
//   GET  /api/events/:id/sheet.xlsx | .csv   an event as a sheet in the same template (to copy and change); the
//   GET  /api/leagues/:id/sheet.xlsx | .csv  championship's events (up to 50, the latest); ?for=, ?tz= (the dates in it).
//                                             Not an event whose set-up is hidden from the asker (src/hidden.js)
//   POST /api/events/import?for=&tz=&league=  an uploaded .xlsx or .csv (the body is the file) checked, not saved:
//                                             {events, errors: [{row, column, message}], warnings}
//   GET  /api/me                              who is signed in on the website
//   GET  /api/me/events                       the app: events of my leagues, open or coming, with my entry and
//                                             their league's banner (leagueBanner); every public rally; an app that
//                                             says so (X-ACR-Locked: 1) the private ones too, `locked` until it has
//                                             their code
//   GET  /api/leagues                         every championship (public: the public ones, as apps before 0043 list
//                                             them to JOIN; private: the others) and rally, mine, my applications, the
//                                             applications to the ones I run; whether I am a Community organizer
//   POST /api/leagues                         a new championship (a league): Community organizers only
//   POST /api/rallies                         a new rally (anyone signed in): one event, public or private
//   POST /api/leagues/join {code}             a private rally's code (a championship's old code: its page says how)
//   GET  /api/leagues/code?code=              the invite page: which rally a code opens (a championship's: its id)
//   GET  /api/leagues/:id                     a league: members, events, seasons and their standings; my application;
//                                             for its staff, the applications
//   POST /api/leagues/:id/<action>            join (a public one), apply {message} (a private one), withdraw, leave,
//                                             accept / decline {steamId} (an application), add {steamId}, edit,
//                                             banner, discord, remove, unban, role, delete, events (a new event),
//                                             importevents {events} (several at once, all or none),
//                                             seasons (a new season), divisions {divisions: [names]},
//                                             division {steamId, division: a name | null}; teams, teamadd, teamedit,
//                                             teamdelete, teamset (its teams: src/leagueteams.js)
//   POST /api/seasons/:id/edit | delete       a season's settings (teamChamp: its team championship)
//   POST /api/seasons/:id/teampenalty         a team's points penalty (src/leagueteams.js)
//   GET  /api/events/:id                      an event: itinerary, standings, the stewards' decisions (a private
//                                             rally without its code: `locked`, what it races, no results)
//   GET  /api/events/:id/live                 who is on its stages right now, and its stages for its live map
//                                             (src/eventlive.js; none while it hides them)
//   POST /api/events/:id/<action>             join {code} (a private rally); edit, delete, penalty, dsq (staff);
//                                             reveal (a hidden event's set-up, on DRIVE: src/hidden.js), start, begin,
//                                             stage, missed, dnf, ignored (a run it judged "doesn't count": why,
//                                             0061) (the app); nominate, entryteam (its teams:
//                                             src/leagueteams.js)
// GET /l/:id/banner (the picture) and the cron's leagueDiscordTick are called from src/index.js.

import { jsonText } from './nopicture.js';
import { anyCar, CARS, carByName } from './cars.js';
import { cached, dropCached, nearby } from './cache.js';
import { modCar, modOfStage, MODS_APP } from './modset.js';
import { dropEventFiles, eventFiles, keepRunFiles } from './modprints.js';
import { stageParts, SURFACE, ROADS, WEATHER } from './conditions.js';
import { webhook } from './discord.js';
import { BANNER, bannerUrl, catalog, checkBanner, checkDivisions, checkEvent, checkLeague, checkPenalty, checkSeason,
  DEFAULT_SEASON, describeSeason, entryState, shakedownOf, ssName, superrallyAt, SUPERRALLY, carFits, classInEvent, eventCars, eventClasses, ownClasses, eventStandings, standingClasses, eventStatus, groupStandings, LIMITS, newCode,
  newLeagueId, normCode, OFFICIAL_OWNER, seasonStandings, showCode, text, COMMUNITY_EVENTS_NEWEST, communityAppFor,
  eventItemOf, keyOpens, viewKey } from './leagues.js';
import { duePosts, openMessage, reminderMessage, resultsMessage, testMessage } from './leaguediscord.js';
import { hookView, siteHookSetting } from './sitehooks.js';
import { capErrors, exportEvents, goodZone, importEvents, MODES, norm as sheetNorm, placeNames, readUpload, SHEET, templateCsv, templateXlsx } from './eventsheet.js';
import { menuName } from './stages.js';
import { impossiblyFast } from './validate.js';
import { LOOK_COLS, lookJoin, lookOfRow } from './shop.js';
import { balanceOf, creditsOn } from './credits.js';
import { askAll, whenBusy } from './dbmeter.js';
import { withTeams } from './drivers.js';
import { apiMessage, pickLang } from './i18n.js';
import { activeHide, hideOf, maskEvent, maskRows, placesUpTo, upTo, viewerOf, viewersIn, viewerStmt, viewHide } from './hidden.js';
import { COMMENT_MODES, commentMode, eventComments } from './comments.js';
import { liveTiming } from './glide.js';
import { isLiveEvent, liveBack, liveRefused, liveRevived, liveSessionOf, liveStart, queueStmt } from './liverallies.js';
import { lineupNames, lineupsOf, matchOut, TEAM_KINDS, teamMatchInfo } from './teammatch.js';
import { describeScoring } from './teamscore.js';
import { countryName } from './countries.js';
import { champOf, entryTeamStmts, eventTeamAction, eventTeams, leagueTeamAction, leagueTeamData, seasonChampField, seasonTeamPenalty,
  seasonTeams, tagRows, teamOfEntries } from './leagueteams.js';
import { noticesStmt, noticeStmt } from './social.js';
import { badWord } from './wordfilter.js';
import { applyRealWeather, findPlaces } from './realweather.js';
import { budgetAsks, budgetForApp, budgetIn, budgetOf, chargeRepairs, entryFeeStmt, eventBudget, PAID_SQL, refusal, seasonBudgetAdjust, seasonBudgetField,
  seasonBudgetOut, teamBalance, teamIdOf } from './teambudget.js';
import { barredBudget, classBar, classesBar, classLocks, narrowCars, ratingBar, ratingField, rulesIn, rulesStmt, seasonDriver, seasonRules, staffView } from './classlock.js';
import { careerAsks, careerDnf, careerForEvents, careerIn, careerRepairs, careerShakedown, careerStage, careerStart, careerSuperrally, careerWreck } from './careerhooks.js';

const json = (data, status = 200) => new Response(jsonText(data), {
  status, headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store' } });
const err = (msg, status = 400) => json({ error: msg }, status);
const verParts = (v) => String(v || '').split('.').map((x) => parseInt(x, 10) || 0);
function older(v, min) {
  const a = verParts(v), b = verParts(min);
  for (let i = 0; i < Math.max(a.length, b.length); i++) if ((a[i] || 0) !== (b[i] || 0)) return (a[i] || 0) < (b[i] || 0);
  return false;
}
/** The app's version (User-Agent "ACR-Daily/0.0.5 public"), or null for a browser. */
const appVersion = (req) => ((req.headers.get('User-Agent') || '').match(/^ACR-Daily\/([\d.]+)/) || [])[1] || null;
// An event over 3 days (the most the game's own menus put in one Rally Weekend; nobody has driven a 4th day in it) is
// driven in legs of whole days, each its own Rally Weekend: only by an app that says it can (X-ACR-Legs: 1,
// client/acr_daily/leagues.py legs). An older one would set the whole rally up. Stages are not limited: 9 drivers
// finished RALLY MONTECARLO 2026's 14 in one Rally Weekend.
export const LEG = { days: 3 };
export const needsLegs = (stages) => Math.max(...stages.map((s) => s.day || 1)) > LEG.days;
const canLegs = (req) => req.headers.get('X-ACR-Legs') === '1';
const hookOf = (env, url, fetchFn = fetch) => webhook(url, fetchFn, env.DEV_LOGIN === '1');   // (a local stand-in in tests)

// Rallies (0033): a rally is one event anyone signed in makes, held by a league row of kind 'event' (as a 1V1's or a
// cup's matches are held), so DRIVE, the timing and the standings are the leagues'. Public: every app lists it and a
// driver joins it by starting it; private: listed too, with a lock (0043): what it races shows, its results and DRIVE
// need its code (its password: the invite link /join/<code>, or typed in). Its maker stewards it. A championship (a
// league, kind 'league') is made by Community organizers only (players.organizer, given by the admin).
const RALLY = 'event';
const DAY = 86400000;
/** May someone see a league's events at all (a private rally without its code: only what it races, `locked`)? */
// (a ranked session's holder, kind 'live', is not public but its rallies' results are everyone's: the /ranked page
// links each to /e/<id>, which said "No such event" to all but its drivers, 24 Nov 2026)
const canSee = (l, role) => !!(l.public || role || l.kind === 'league' || l.kind === 'live');
// The car's damage after a stage, as the app read it at the finish line (the game mod: each part's life points, 0-100):
// -> the JSON kept on the entry ({no, parts}: only parts below 100, at most 40), or null when there is none to keep
const DAMAGE_PART = /^[A-Za-z][A-Za-z0-9_]{1,39}$/;
export function carDamage(d, no) {
  if (!d || typeof d !== 'object' || Array.isArray(d) || !(no >= 0 && no < 100)) return null;
  const parts = {};
  for (const [k, v] of Object.entries(d).slice(0, 40)) {
    const lp = +v;
    if (DAMAGE_PART.test(k) && Number.isFinite(lp) && lp >= 0 && lp < 100) parts[k] = Math.round(lp * 10) / 10;
  }
  return JSON.stringify({ no, parts });
}
// The whole car at the finish line (the game mod's copy, gzip + base64 from the app, ~4 KB): kept on the entry with its
// stage, one per entry (0053). -> the JSON kept, or null when there is none (or it isn't one)
const CAR_STATE_MAX = 64000;
export function carState(z, no) {
  if (typeof z !== 'string' || !z || z.length > CAR_STATE_MAX || !/^[A-Za-z0-9+/]+={0,2}$/.test(z)) return null;
  if (!(no >= 0 && no < 100)) return null;
  return JSON.stringify({ no, z });
}
const safeJson = (s) => { try { return JSON.parse(s); } catch { return null; } };
const lockedRally = (l, role) => l.kind === RALLY && !l.public && !role;
// apps that list private rallies with a lock and ask for their code (client api.py sends it from 0.1.6): older ones
// list only the public ones, as before
const knowsLocks = (req) => req.headers.get('X-ACR-Locked') === '1';
const LIVE_KIND = 'live';                         // a live rally's session (src/liverallies.js): its holder's kind
const STEWARDED = new Set(['league', RALLY]);      // with stewards: a championship's owner and admins, a rally's maker
const RALLIES_APP = '0.1.5.1';                     // the first app that lists rallies as such (older ones: as a league's event;
                                                   // 0.1.5.1: the test build of 0.1.6)
const RALLY_SQL = `SELECT e.id, e.name, e.rally, e.car, e.car_class, e.car_classes, e.stages, e.opens, e.closes, e.hide,
    l.id AS holder, l.about, l.public, l.owner, p.name AS owner_name,
    (SELECT COUNT(*) FROM league_entries x WHERE x.event_id = e.id) AS drivers
  FROM league_events e JOIN leagues l ON l.id = e.league_id LEFT JOIN players p ON p.steam_id = l.owner`;
/** A rally in a list (the Rallies page): what it races, who made it, how many have driven it. */
function rallyListItem(r, now) {
  const classes = eventClasses(r);                 // (a hidden rally keeps its stages' names, never their number)
  return { id: r.id, holder: r.holder, name: r.name, about: r.about, public: !!r.public, owner: r.owner_name || 'Driver',
    rally: r.rally, car: r.car, carClass: classes.length > 1 ? classes.join(' or ') : r.car_class,
    stages: JSON.parse(r.stages).filter((s) => !s.shakedown).length, opens: r.opens, closes: r.closes,
    status: eventStatus(r, now), drivers: r.drivers };
}

async function readBody(req) {
  try { return await req.json(); } catch { return null; }
}

async function routesOf(env, seconds) {
  // (the copy never older than a CUSTOM event is made ahead, customrules.js leadMin: its stages are in it by its start)
  try {
    // (refused and no copy here: asked once more. It is in every look at a ranked session)
    return await nearby('routes-rows', seconds, async () => (await whenBusy(() => env.DB.prepare('SELECT track, stage_id, length, remix FROM routes WHERE stage_id IS NOT NULL').all(),
      { tries: 2, waitMs: 500 })).results, { lastGood: 600 });
  } catch (e) {
    // (a database without routes.remix yet, migration 0063: the routes as before, none remixed; never the leagues' pages
    // down for a server deployed before its migration. For that alone: with the database just busy, 1 Jan 2027, the
    // remixed stages were in the list as if they weren't. And no copy of it)
    if (!/no such column/i.test(String(e && e.message))) throw e;
  }
  const { results } = await env.DB.prepare('SELECT track, stage_id, length FROM routes WHERE stage_id IS NOT NULL').all();
  return results;
}
/** Every stage there is, for what shows events: the same for everybody, 5 minutes old at most (src/cache.js nearby). */
export const routesRows = (env) => routesOf(env, 300);
/** The same as it is now, where events are made or read from a sheet, and for the form's list of stages; the others' copy from then on. */
export const routesFresh = (env) => routesOf(env, 0);

/** The game's dynamic weather seed for an event's stage k: the same for every driver (the game makes its whole weather
 *  sequence from it as the stage loads: probed 29 Nov 2026, the same seed gave the same 50 keyframes twice). */
export const weatherSeed = (eventId, k) => 1 + ((Math.imul((+eventId || 0) + 7, 2654435761) ^ Math.imul(k + 1, 40503)) >>> 0) % 2147483000;

/** An event row -> what the website and the app get: its stages with names, lengths, the game's ids and weathers. */
export function eventOut(ev, routes, now) {
  const stages = JSON.parse(ev.stages);
  const rt = new Map(routes.map((r) => [r.track, r]));
  const car = ev.car ? anyCar(ev.car) : null, classes = eventClasses(ev);
  // (its class's or classes', or the exact ones picked: #119, the community's among them)
  const cars = car ? [car] : eventCars(ev) ? eventCars(ev).map(anyCar).filter(Boolean) : CARS.filter((c) => carFits(ev, c));
  const out = stages.map((s, k) => {
    const r = rt.get(s.track) || {};
    const [hh, mm] = s.time.split(':').map(Number);
    const w = WEATHER[s.weather] || {};
    const mod = modOfStage(r.stage_id), p = mod ? { rally: mod.item.mod.place, stageName: mod.name, surface: mod.item.surface } : stageParts(s.track);
    const item = eventItemOf(r.stage_id);           // (a COMMUNITY track's stage: the app asks for it before DRIVE)
    return { no: k + 1, day: s.day, service: s.service, track: s.track, stageId: r.stage_id || null,
      // (the World Rally Series, src/wrs.js: its service park's kind, a stage driven as a rally of its own (leg: retired
      // drivers rejoin there), the power stage)
      ...(s.zone ? { zone: s.zone } : {}), ...(s.leg ? { leg: true } : {}), ...(s.power ? { power: true } : {}),
      // (the shakedown: driven before SS1, its time counts for nobody; stage no is SS no - 1 in its event)
      ...(s.shakedown ? { shakedown: true } : {}),
      name: (r.stage_id && menuName(r.stage_id)) || p.stageName, lengthM: Math.round(r.length || 0),
      // (its own location: an event may take its stages from several, checkEvent)
      rally: p.rally || null, surface: p.surface || (item && item.surface) || null,
      ...(item ? { requires: item.id } : {}),
      // (cancelled by the stewards, issue #117: counts for nobody; its reason)
      ...(s.cancelled ? { cancelled: { reason: s.cancelled.reason || '', at: s.cancelled.at || null } } : {}),
      weather: s.weather, weatherLabel: w.label || s.weather, weatherGame: w.game || null, time: s.time, startSeconds: hh * 3600 + mm * 60,
      ...(s.turnsTo && WEATHER[s.turnsTo] ? { turnsTo: s.turnsTo, turnsToLabel: WEATHER[s.turnsTo].label, turnsToGame: WEATHER[s.turnsTo].game,
        weatherSeed: weatherSeed(ev.id, k) } : {}),
      // (the road as the stage starts, set by its organizer: the game's own wetness and snow level, 0 to 1)
      ...(s.road && ROADS[s.road] ? { road: { id: s.road, ...ROADS[s.road] } } : {}) };
  });
  // (one surface for the event only when its stages share one: several places, each stage has its own)
  const surfaces = [...new Set(out.map((s) => s.surface).filter(Boolean))];
  return {
    id: ev.id, leagueId: ev.league_id, seasonId: ev.season_id || null, name: ev.name, rally: ev.rally,
    surface: SURFACE[ev.rally] || (surfaces.length === 1 ? surfaces[0] : null),
    // several classes: carClass reads "Rally2/R5 or Rally4" (what an app before 0.0.17 shows), carClasses lists them
    car: ev.car, carClass: classes.length > 1 ? classes.join(' or ') : ev.car_class, carClasses: classes.length > 1 ? classes : undefined,
    // (#119: the cars its maker picked, by name, and whether its results are split by class: not when one table)
    pickedCars: eventCars(ev) || undefined, ownClasses: ownClasses(ev) || undefined, byClass: classes.length > 1 ? !ev.one_table : undefined,
    // (requires: a driver's mod, src/mods.js: the app asks for it before DRIVE)
    cars: cars.map((c) => ({ name: c.name, id: c.id, cls: (!car && classInEvent(ev, c.name)) || c.cls, telemetry: c.telemetry, aliases: [c.telemetry, ...(c.aliases || [])].filter(Boolean),
      ...(c.requires ? { requires: c.requires } : {}) })),
    rules: JSON.parse(ev.rules), stages: out, days: stages.length ? stages[stages.length - 1].day : 0,
    lengthM: out.reduce((a, s) => a + (s.shakedown ? 0 : s.lengthM), 0), opens: ev.opens, closes: ev.closes, status: eventStatus(ev, now),
  };
}

const leagueRow = (env, id) => env.DB.prepare('SELECT * FROM leagues WHERE id = ?').bind(id).first();
/** A rally's event (its holder holds that one): -> its id, or null. */
const rallyEventId = async (env, holder) => ((await env.DB.prepare('SELECT id FROM league_events WHERE league_id = ? ORDER BY id LIMIT 1')
  .bind(holder).first()) || {}).id || null;
const seasonOut = (s) => ({ id: s.id, name: s.name, points: JSON.parse(s.points), power: JSON.parse(s.power), drop: s.drop_worst,
  budget: budgetOf(s), classLock: !!s.class_lock, ratingMin: s.rating_min ?? null, ratingMax: s.rating_max ?? null });

/** Someone's place in a league: 'owner', 'admin', 'member' or null. */
async function roleIn(env, l, me) {
  if (!me) return null;
  if (me.steam_id === l.owner) return 'owner';
  const m = await env.DB.prepare('SELECT role FROM league_members WHERE league_id = ? AND steam_id = ?').bind(l.id, me.steam_id).first();
  return m ? (m.role === 'admin' ? 'admin' : 'member') : null;
}
const isStaff = (role) => role === 'owner' || role === 'admin';

// An entry without its car (damage, car_state: 2.5 KB each, only the driver's own next stage needs them): with them, a look at RANKED's results
// was a 1 MB answer, thousands of times an hour, and D1 refuses questions for that (1 Jan 2027).
const ENTRY = ['event_id', 'steam_id', 'car', 'status', 'reason', 'done', 'on_stage', 'total_ms', 'started', 'updated', 'app_version', 'dsq', 'dsq_by', 'dsq_at',
  'stage_at', 'team_id', 'superrally'];
const ENTRY_COLS = ENTRY.map((c) => `e.${c}`).join(', ');

/** The entries (ENTRY: without their cars), stage times and penalties of one event, or of every event of a league: Map eventId -> {entries,
 *  times, penalties}. Three queries, whatever the number of events. */
async function resultsOf(env, which) { return readResults(await env.DB.batch(resultStmts(env, which))); }
function resultStmts(env, { leagueId = null, eventId = null, eventIds = null }) {
  const one = eventId != null, some = Array.isArray(eventIds);
  const where = (col) => (one ? `${col} = ?` : some ? `${col} IN (SELECT value FROM json_each(?))`
    : `${col} IN (SELECT id FROM league_events WHERE league_id = ?)`);
  const key = one ? eventId : some ? JSON.stringify(eventIds) : leagueId;
  return [
    env.DB.prepare(`SELECT ${ENTRY_COLS}, p.name, p.country, p.avatar, s.name AS dsq_by_name, m.division FROM league_entries e
      LEFT JOIN players p ON p.steam_id = e.steam_id LEFT JOIN players s ON s.steam_id = e.dsq_by
      LEFT JOIN league_events v ON v.id = e.event_id LEFT JOIN league_members m ON m.league_id = v.league_id AND m.steam_id = e.steam_id
      WHERE ${where('e.event_id')}`).bind(key),
    env.DB.prepare(`SELECT * FROM league_stage_times WHERE ${where('event_id')}`).bind(key),
    env.DB.prepare(`SELECT x.*, s.name AS by_name, d.name AS driver_name FROM league_penalties x
      LEFT JOIN players s ON s.steam_id = x.by LEFT JOIN players d ON d.steam_id = x.steam_id WHERE ${where('x.event_id')}
      ORDER BY x.created`).bind(key),
  ];
}
function readResults([en, ti, pe]) {
  const out = new Map();
  const of = (id) => { if (!out.has(id)) out.set(id, { entries: [], times: [], penalties: [] }); return out.get(id); };
  for (const r of en.results) of(r.event_id).entries.push(r);
  for (const r of ti.results) of(r.event_id).times.push(r);
  for (const r of pe.results) of(r.event_id).penalties.push(r);
  return out;
}
const EMPTY = { entries: [], times: [], penalties: [] };
// (car_class / car_classes: a multi-class event's places in each class, leagues.js eventClasses; left out, no class
// places were ever given: the app's class column said – for everyone)
const evSpec = (ev) => ({ stages: JSON.parse(ev.stages), opens: ev.opens, closes: ev.closes, car_class: ev.car_class, car_classes: ev.car_classes,
  cars: ev.cars || null, one_table: ev.one_table || 0,
  retireMs: ((JSON.parse(ev.rules || '{}') || {}).retire || 0) * 60000,
  superMs: ((JSON.parse(ev.rules || '{}') || {}).superrally || 0) * 60000,
  superSlowest: (JSON.parse(ev.rules || '{}') || {}).superrallyAs === 'slowest' });
const standingsOf = (ev, res, now) => eventStandings(evSpec(ev), res.entries, res.times, now, res.penalties);
/** A retired entry's superrally, if it may (leagues.js superrallyAt): {at (the stage, 0-based), minutes (each stage
 *  missed counts as these), slowest (true: as the slowest time on it and these), park (a Service Park of its own there: the Power Stage, no park of the event's)}, or null. */
function superOffer(ev, entry, now) {
  if (isLiveEvent(ev, ev.league_kind)) return null;      // (live, on a timed queue: none)
  const rules = JSON.parse(ev.rules || '{}') || {};
  const at = superrallyAt(ev, rules, JSON.parse(ev.stages), { ...entry, status: entryState(entry, ev, now).status }, now);
  const stages = JSON.parse(ev.stages);
  return at == null ? null : { at, minutes: rules.superrally, ...(rules.superrallyAs === 'slowest' ? { slowest: true } : {}), park: !(stages[at] && stages[at].service) };
}
const divisionsOf = (l) => (l.kind === 'league' && l.divisions ? JSON.parse(l.divisions) : []);
/** An event's standings within each of its classes and the league's divisions (leagues.js groupStandings). */
const groupsOf = (ev, res, now, classes, divisions) => groupStandings(evSpec(ev), res.entries, res.times, now, res.penalties, classes, divisions);

/** The stewards' decisions on an event, as everyone sees them. */
function decisions(res, nStages, entryDecisions = []) {
  const out = res.penalties.map((p) => ({ id: p.id, kind: 'time', steamId: p.steam_id, driver: p.driver_name || 'Driver',
    stage: p.stage_no != null && p.stage_no < nStages ? p.stage_no + 1 : null, ms: p.ms, reason: p.reason, by: p.by_name || 'a steward', at: p.created }));
  for (const e of res.entries) {
    if (e.dsq) out.push({ id: null, kind: 'dsq', steamId: e.steam_id, driver: e.name || 'Driver', stage: null, ms: 0, reason: e.dsq, by: e.dsq_by_name || 'a steward', at: e.dsq_at });
  }
  // (a DNF taken back, an entry retired, a stage's time set: stewardEntry)
  for (const d of entryDecisions) {
    if (d.op === 'announce') continue;                  // (a message to the drivers: theirs, not a decision)
    if (d.op === 'cancel' || d.op === 'uncancel') {     // (a stage cancelled for everyone, or counted again: stewardStage)
      out.push({ id: null, kind: d.op, steamId: null, driver: null, stage: d.stage_no != null && d.stage_no < nStages ? d.stage_no + 1 : null,
        ms: 0, reason: d.reason, by: d.by_name || 'a steward', at: d.created });
      continue;
    }
    out.push({ id: null, kind: d.op === 'reinstate' ? 'reinstate' : d.op === 'retire' ? 'retire' : d.op === 'replay' ? 'replay' : 'settime', steamId: d.steam_id,
      driver: d.driver_name || 'Driver', stage: d.stage_no != null && d.stage_no < nStages ? d.stage_no + 1 : null,
      ms: d.op === 'time' ? (d.ms || 0) + (d.penalty_ms || 0) : 0, penaltyMs: d.op === 'time' ? d.penalty_ms || 0 : undefined,
      // (a time set by the driver's replay, src/replays.js: the replay check's, not a steward's)
      reason: d.reason, by: d.by === 'replay' ? 'replay check' : d.by_name || 'a steward', at: d.created });
  }
  return out.sort((a, b) => (a.at || 0) - (b.at || 0));
}

const listSql = (more = '') => `SELECT l.id, l.name, l.about, l.public, l.owner, l.banner, l.official, p.name AS owner_name,
    (SELECT COUNT(*) FROM league_members m WHERE m.league_id = l.id) AS members,
    (SELECT COUNT(*) FROM league_events e WHERE e.league_id = l.id) AS events,
    (SELECT COUNT(*) FROM league_events e WHERE e.league_id = l.id AND e.opens <= ?1 AND e.closes > ?1) AS open_events,
    (SELECT MIN(e.opens) FROM league_events e WHERE e.league_id = l.id AND e.opens > ?1) AS next_opens${more}
  FROM leagues l LEFT JOIN players p ON p.steam_id = l.owner`;
/** Every championship with its numbers (hidden ones too) and every rally open or coming: what the lists show everybody, two minutes old at most.
 *  Each look counted members and events anew for all of them: a fifth of all the rows the database read (1 Jan 2027). Who changes one sees it at once
 *  (LISTED, leaguesApi). */
const LISTS = 'league-lists';
const leagueLists = (env, now) => cached(env, LISTS, 120000, async () => {
  const [ch, ra] = await env.DB.batch([
    env.DB.prepare(`${listSql(', l.unlisted')} WHERE l.kind = 'league' ORDER BY l.official DESC, members DESC, l.created DESC LIMIT 400`).bind(now),
    env.DB.prepare(`${RALLY_SQL} WHERE l.kind = '${RALLY}' AND l.unlisted = 0 AND e.closes > ?1
      AND COALESCE(p.banned, 0) = 0 ORDER BY e.closes LIMIT 200`).bind(now)]);
  return { leagues: ch.results, rallies: ra.results };
});
/** How many drivers have started each event open or coming: {event id: n}. */
const startersOf = (env, now) => cached(env, 'event-starters', 60000, async () => Object.fromEntries((await env.DB.prepare(`SELECT e.id, COUNT(*) AS n
  FROM league_events e JOIN league_entries x ON x.event_id = e.id WHERE e.closes > ? AND e.opens < ? GROUP BY e.id`)
  .bind(now - 86400000, now + 14 * 86400000).all()).results.map((r) => [r.id, r.n])), 30);
const LISTED = /^\/api\/(leagues|rallies|seasons)(\/|$)|^\/api\/events\/[^/]+(\/(edit|delete|cancel|reopen))?$/;
const leagueListItem = (r) => ({ id: r.id, name: r.name, about: r.about, public: !!r.public, official: !!r.official,
  owner: r.official ? OFFICIAL_OWNER.name : r.owner_name,
  banner: bannerUrl(r.id, r.banner), members: r.members, events: r.events, openEvents: r.open_events, nextOpens: r.next_opens });

/** Why a driver can't be in a league now (banned from it, or it is full): an error Response, or null. */
async function joinRefused(env, leagueId, steamId) {
  const ban = await env.DB.prepare('SELECT reason FROM league_bans WHERE league_id = ? AND steam_id = ?').bind(leagueId, steamId).first();
  if (ban) return err('you can\'t join this league' + (ban.reason ? ` (${ban.reason})` : ''), 403);
  const n = await env.DB.prepare('SELECT COUNT(*) AS n FROM league_members WHERE league_id = ?').bind(leagueId).first();
  if (n.n >= LIMITS.members) return err(`this league is full (${LIMITS.members} drivers)`, 409);
  return null;
}
const memberStmt = (env, leagueId, steamId, now) => env.DB.prepare(
  'INSERT OR IGNORE INTO league_members (league_id, steam_id, joined, role) VALUES (?, ?, ?, \'member\')').bind(leagueId, steamId, now);
// (an application of theirs goes once they are in)
const unapplyStmt = (env, leagueId, steamId) => env.DB.prepare('DELETE FROM league_applications WHERE league_id = ? AND steam_id = ?')
  .bind(leagueId, steamId);

async function addMember(env, leagueId, steamId, now) {
  const no = await joinRefused(env, leagueId, steamId);
  if (no) return no;
  await env.DB.batch([memberStmt(env, leagueId, steamId, now), unapplyStmt(env, leagueId, steamId)]);
  return json({ id: leagueId, joined: true });
}

// ------------------------------------------------------------------ applications (a private championship, 0043)

/** Who answers a championship's applications: its owner (a driver: not an official one's) and its admins. */
async function staffOf(env, l) {
  const { results } = await env.DB.prepare("SELECT steam_id FROM league_members WHERE league_id = ? AND role = 'admin'").bind(l.id).all();
  return [...new Set([...(/^\d{17}$/.test(l.owner) ? [l.owner] : []), ...results.map((r) => r.steam_id)])];
}

/** A driver asks to join a private championship (b.message: a short word to its admins), who are told in their inbox.
 *  Asked already: the word changes, nobody is told again; declined: again only LIMITS.reapplyDays after. */
async function applyTo(env, l, me, b, now) {
  const no = await joinRefused(env, l.id, me.steam_id);
  if (no) return no;
  const message = text(b.message, LIMITS.applyMessage);
  const was = await env.DB.prepare('SELECT status, decided FROM league_applications WHERE league_id = ? AND steam_id = ?')
    .bind(l.id, me.steam_id).first();
  if (was && was.status === 'pending') {
    await env.DB.prepare('UPDATE league_applications SET message = ? WHERE league_id = ? AND steam_id = ?').bind(message, l.id, me.steam_id).run();
    return json({ applied: true });
  }
  const again = was ? (was.decided || 0) + LIMITS.reapplyDays * DAY : 0;
  if (was && now < again) return err(`declined: you can ask again from ${new Date(again).toISOString().slice(0, 10)}`, 409);
  const staff = (await staffOf(env, l)).filter((sid) => sid !== me.steam_id);
  const said = `${me.name || 'A driver'} asks to join ${l.name}` + (message ? `: "${message}"` : '.') +
    ' Accept or decline on its page, or in the app under RALLIES.';
  await env.DB.batch([
    env.DB.prepare(`INSERT OR REPLACE INTO league_applications (league_id, steam_id, message, status, created, decided, by)
      VALUES (?, ?, ?, 'pending', ?, NULL, NULL)`).bind(l.id, me.steam_id, message, now),
    ...(staff.length ? [noticesStmt(env, 'apply', staff.map((to) => ({ to, body: said })), `league:${l.id}`, now)] : []),
  ]);
  return json({ applied: true });
}

/** The owner or an admin answers an application: accepted, the driver is in; either way they are told. */
async function answerApplication(env, l, me, sid, accept, now) {
  const a = await env.DB.prepare("SELECT * FROM league_applications WHERE league_id = ? AND steam_id = ? AND status = 'pending'")
    .bind(l.id, sid).first();
  if (!a) return err('no such application', 404);
  if (!accept) {
    await env.DB.batch([
      env.DB.prepare("UPDATE league_applications SET status = 'declined', decided = ?, by = ? WHERE league_id = ? AND steam_id = ?")
        .bind(now, me.steam_id, l.id, sid),
      noticeStmt(env, sid, 'league', `Your request to join ${l.name} was declined.`, `league:${l.id}`, now)]);
    return json({ declined: true });
  }
  const no = await joinRefused(env, l.id, sid);
  if (no) return no;
  await env.DB.batch([memberStmt(env, l.id, sid, now), unapplyStmt(env, l.id, sid),
    noticeStmt(env, sid, 'league', `You are in ${l.name}: its rounds are in the app, under RALLIES.`, `league:${l.id}`, now)]);
  return json({ accepted: true });
}

/** The owner or an admin puts a driver in straight away (they are told). */
async function addDriver(env, l, me, sid, now) {
  const p = /^\d{17}$/.test(sid) && await env.DB.prepare('SELECT steam_id, banned FROM players WHERE steam_id = ?').bind(sid).first();
  if (!p || p.banned) return err('no such driver', 404);
  if (sid === l.owner || await env.DB.prepare('SELECT 1 AS x FROM league_members WHERE league_id = ? AND steam_id = ?').bind(l.id, sid).first()) {
    return err('already in this championship', 409);
  }
  if (await env.DB.prepare('SELECT 1 AS x FROM league_bans WHERE league_id = ? AND steam_id = ?').bind(l.id, sid).first()) {
    return err('banned from this championship: unban them first', 409);
  }
  const no = await joinRefused(env, l.id, sid);
  if (no) return no;
  await env.DB.batch([memberStmt(env, l.id, sid, now), unapplyStmt(env, l.id, sid),
    noticeStmt(env, sid, 'league', `${me.name || 'An admin'} added you to ${l.name}: its rounds are in the app, under RALLIES.`,
      `league:${l.id}`, now)]);
  return json({ added: true });
}

/** A season for a new or edited event: null (a one-off), 'new' (made now: "Season N", the default points) or the
 *  id of one of the league's seasons. -> {id} or {error}. */
async function seasonFor(env, l, sid, now) {
  if (sid == null || sid === '') return { id: null };
  if (sid === 'new') {
    const n = await env.DB.prepare('SELECT COUNT(*) AS n FROM league_seasons WHERE league_id = ?').bind(l.id).first();
    if (n.n >= LIMITS.seasonsPerLeague) return { error: `at most ${LIMITS.seasonsPerLeague} seasons in a league` };
    const r = await env.DB.prepare(`INSERT INTO league_seasons (league_id, name, points, power, drop_worst, created)
      VALUES (?, ?, ?, ?, ?, ?)`).bind(l.id, `Season ${n.n + 1}`, JSON.stringify(DEFAULT_SEASON.points),
      JSON.stringify(DEFAULT_SEASON.power), DEFAULT_SEASON.drop, now).run();
    return { id: r.meta.last_row_id };
  }
  const s = await env.DB.prepare('SELECT id FROM league_seasons WHERE id = ? AND league_id = ?').bind(Math.round(+sid), l.id).first();
  return s ? { id: s.id } : { error: 'no such season in this league' };
}

// ------------------------------------------------------------------ banners

/** GET /l/:id/banner: the picture. Kept by browsers for good when asked for with its current version. */
export async function bannerResponse(env, id, version) {
  const r = await env.DB.prepare('SELECT type, data, updated FROM league_banners WHERE league_id = ?').bind(id).first();
  if (!r) return new Response('no banner', { status: 404, headers: { 'Cache-Control': 'no-store' } });
  const d = r.data;
  const bytes = d instanceof ArrayBuffer ? new Uint8Array(d)
    : ArrayBuffer.isView(d) ? new Uint8Array(d.buffer, d.byteOffset, d.byteLength) : Uint8Array.from(d);
  return new Response(bytes, { headers: {
    'Content-Type': r.type, 'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': "default-src 'none'",
    'Cache-Control': String(r.updated) === version ? 'public, max-age=31536000, immutable' : 'public, max-age=60' } });
}

async function setBanner(env, l, req, now) {
  const type = (req.headers.get('Content-Type') || '').split(';')[0].trim().toLowerCase();
  if (type === 'application/json') {                    // {remove: true}
    const b = await readBody(req) || {};
    if (!b.remove) return err('send a picture, or {"remove": true}');
    await removeBanner(env, l.id);
    return json({ banner: null });
  }
  if (+(req.headers.get('Content-Length') || 0) > BANNER.maxBytes) return err(`${BANNER.maxBytes / 1000} KB at most`, 413);
  const bytes = new Uint8Array(await req.arrayBuffer());
  const c = checkBanner(bytes);
  if (c.error) return err(c.error, c.status);
  await storeBanner(env, l.id, bytes, c.value.type, now);
  return json({ banner: bannerUrl(l.id, now) });
}

/** Keep a league's banner (checked already: checkBanner): its picture and the league's mark of it (also a cup's, whose
 *  holder league has the cup's id). */
export async function storeBanner(env, id, bytes, type, now) {
  await env.DB.batch([
    env.DB.prepare('INSERT OR REPLACE INTO league_banners (league_id, type, data, updated) VALUES (?, ?, ?, ?)')
      .bind(id, type, bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), now),
    env.DB.prepare('UPDATE leagues SET banner = ? WHERE id = ?').bind(now, id)]);
}

/** (the site's admin: POST /api/admin/rally-delete) A rally taken down (an offensive name or words): its event, its
 *  entries and times, and its holder. -> {deleted} or {error}. */
export async function adminDeleteRally(env, eventId) {
  const ev = await env.DB.prepare(`SELECT e.id, e.league_id FROM league_events e JOIN leagues l ON l.id = e.league_id
    WHERE e.id = ? AND l.kind = '${RALLY}'`).bind(Math.round(+eventId) || 0).first();
  if (!ev) return { error: 'no rally with that event id' };
  await dropEventFiles(env, { eventId: ev.id });
  await env.DB.batch([env.DB.prepare('DELETE FROM league_stage_times WHERE event_id = ?').bind(ev.id),
    env.DB.prepare('DELETE FROM league_entries WHERE event_id = ?').bind(ev.id),
    env.DB.prepare('DELETE FROM league_penalties WHERE event_id = ?').bind(ev.id),
    env.DB.prepare('DELETE FROM league_events WHERE id = ?').bind(ev.id),
    env.DB.prepare('DELETE FROM league_members WHERE league_id = ?').bind(ev.league_id),
    env.DB.prepare('DELETE FROM league_bans WHERE league_id = ?').bind(ev.league_id),
    env.DB.prepare('DELETE FROM leagues WHERE id = ?').bind(ev.league_id)]);
  return { deleted: ev.id };
}

/** Take a league's banner down (its owner, or an admin of the site: POST /api/admin/league-banner). */
export async function removeBanner(env, id) {
  await env.DB.batch([env.DB.prepare('DELETE FROM league_banners WHERE league_id = ?').bind(id),
    env.DB.prepare('UPDATE leagues SET banner = NULL WHERE id = ?').bind(id)]);
}

// ------------------------------------------------------------------ the routes

/** -> a Response, or null when the path is not one of the leagues'. me: the signed-in player (or null); sameOrigin:
 *  false for a signed-in browser request from another site (refused for anything that changes data). */
export async function leaguesApi(req, env, path, ...rest) {
  const r = await route(req, env, path, ...rest);
  if (r && r.ok && req.method === 'POST' && LISTED.test(path)) await dropCached(env, [LISTS]).catch((e) => console.error('lists', e));
  return r;
}
async function route(req, env, path, url, me, sameOrigin = true, now = Date.now(), fetchFn = fetch) {
  if (!path.startsWith('/api/leagues') && !path.startsWith('/api/events') && !path.startsWith('/api/seasons') && path !== '/api/rallies' &&
      path !== '/api/catalog' && path !== '/api/me' && path !== '/api/me/events' && path !== '/api/places') return null;
  const post = req.method === 'POST';
  const site = env.SITE_URL || url.origin;
  const need = () => (!me ? err('sign in with Steam first', 401) : me.banned ? err('this account is banned', 403)
    : post && !sameOrigin ? err('refused: not from this site', 403) : null);

  // (roads: the road at a stage's start, for the form once the app people have can set it: roadMinApp)
  if (path === '/api/catalog') {
    return json({ ...catalog(await routesFresh(env)), roads: older(env.LATEST_VERSION || '0', roadMinApp(env)) ? [] : Object.entries(ROADS).map(([id, r]) => ({ id, label: r.label })) });
  }
  // events in a spreadsheet (src/eventsheet.js): the template, its lists the catalog's own, and an uploaded file checked
  if ((path === '/api/events/template.xlsx' || path === '/api/events/template.csv') && !post) {
    const want = url.searchParams.get('for');
    const mode = MODES.includes(want) ? want : 'league';
    const cat = catalog(await routesFresh(env));
    const xlsx = path.endsWith('.xlsx');
    return new Response(xlsx ? templateXlsx(cat, mode, { now }) : templateCsv(cat, mode, { now, sep: url.searchParams.get('sep') === ';' ? ';' : ',' }), {
      headers: { 'Content-Type': xlsx ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' : 'text/csv; charset=utf-8',
        'Content-Disposition': `attachment; filename="acr-daily-${mode === 'cup' ? 'cup-match' : mode}-events.${xlsx ? 'xlsx' : 'csv'}"`, 'Cache-Control': 'no-store' } });
  }
  // an event, or a championship's events, as a sheet in the template's form (src/eventsheet.js exportEvents): to copy and
  // slightly change. Never what the event hides from the asker: the page shows no more than the file does
  const sheetOf = async (evs, l, label) => {
    const want = url.searchParams.get('for');
    const mode = MODES.includes(want) ? want : 'league';
    const tz = goodZone(url.searchParams.get('tz')) ? url.searchParams.get('tz') : null;
    const cat = catalog(await routesFresh(env));
    const rows = exportEvents(evs, cat, { tz });
    const xlsx = url.pathname.endsWith('.xlsx');
    const slug = text(label, 40).toLowerCase().normalize('NFD').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'events';
    return new Response(xlsx ? templateXlsx(cat, mode, { now, events: rows }) : templateCsv(cat, mode, { now, events: rows, sep: url.searchParams.get('sep') === ';' ? ';' : ',' }), {
      headers: { 'Content-Type': xlsx ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' : 'text/csv; charset=utf-8',
        'Content-Disposition': `attachment; filename="acr-daily-${slug}.${xlsx ? 'xlsx' : 'csv'}"`, 'Cache-Control': 'no-store',
        'X-Events': String(evs.length) } });
  };
  const shown = async (evs, l) => {                      // the events whose set-up this asker sees whole
    const hid = evs.filter((ev) => activeHide(ev, l.kind, now));
    const who = hid.length && me ? await viewerOf(env, me.steam_id, hid.map((ev) => ev.id)) : { knows: new Set(), staff: new Set() };
    return evs.filter((ev) => {
      const v = viewHide(activeHide(ev, l.kind, now), { knows: who.knows.has(ev.id), staff: who.staff.has(ev.id) });
      return !v || !(v.stages || v.weather || v.time);
    });
  };
  let sm = path.match(/^\/api\/events\/(\d+)\/sheet\.(?:xlsx|csv)$/);
  if (sm && !post) {
    const ev = await env.DB.prepare('SELECT * FROM league_events WHERE id = ?').bind(+sm[1]).first();
    if (!ev) return err('no such event', 404);
    const l = await leagueRow(env, ev.league_id);
    if (!canSee(l, await roleIn(env, l, me))) return err('no such event', 404);
    if (!(await shown([ev], l)).length) return err("this event's set-up is hidden until it ends: it can't be downloaded yet", 403);
    return sheetOf([ev], l, ev.name);
  }
  sm = path.match(/^\/api\/leagues\/([a-z0-9]{8})\/sheet\.(?:xlsx|csv)$/);
  if (sm && !post) {
    const l = await leagueRow(env, sm[1]);
    if (!l || l.kind !== 'league') return err('no such league', 404);
    const { results } = await env.DB.prepare('SELECT * FROM league_events WHERE league_id = ? ORDER BY opens DESC, id DESC LIMIT 300').bind(l.id).all();
    const evs = (await shown(results, l)).slice(0, SHEET.maxEvents).reverse();
    if (!evs.length) return err(results.length ? "this championship's events hide their set-up until they end: none can be downloaded yet" : 'this championship has no events yet', 404);
    return sheetOf(evs, l, l.name);
  }
  if (path === '/api/events/import' && post) {
    const no = need(); if (no) return no;
    const want = url.searchParams.get('for');
    const mode = MODES.includes(want) ? want : 'league';
    const tz = goodZone(url.searchParams.get('tz')) ? url.searchParams.get('tz') : 'UTC';
    let seasons = null, room = null;
    if (mode === 'league' && url.searchParams.get('league')) {             // (the league's seasons: the Season column is read against them)
      const l = await leagueRow(env, url.searchParams.get('league'));
      if (!l || l.kind !== 'league') return err('no such league', 404);
      if (!isStaff(await roleIn(env, l, me))) return err("only the championship's owner and admins can make events", 403);
      seasons = (await env.DB.prepare('SELECT id, name FROM league_seasons WHERE league_id = ? ORDER BY id').bind(l.id).all()).results;
      room = LIMITS.eventsPerLeague - (await env.DB.prepare('SELECT COUNT(*) AS n FROM league_events WHERE league_id = ?').bind(l.id).first()).n;
    }
    const bytes = new Uint8Array(await req.arrayBuffer());
    const fileProblem = (message) => json({ ok: false, mode, events: [], errors: [{ row: null, column: null, message }], more: 0, warnings: [] });
    let sheet;
    try { sheet = await readUpload(bytes); } catch (e) { return fileProblem(e.message); }
    // (its Real weather places: each name's first match, looked up here; a few at most)
    const places = new Map();
    for (const name of placeNames(sheet.rows).slice(0, 8)) {
      try { const hit = (await findPlaces(name))[0]; places.set(sheetNorm(name), hit ? { name: hit.label, lat: hit.lat, lon: hit.lon } : null); }
      catch { /* (not found: told as such, with the coordinates' form) */ }
    }
    const r = importEvents(sheet.rows, catalog(await routesFresh(env)), { mode, tz, now, seasons, places });
    if (room !== null && r.events.length > room) {
      r.errors.push({ row: null, column: null, message: `This league has room for ${Math.max(0, room)} more events (at most ${LIMITS.eventsPerLeague}): the file has ${r.events.length}.` });
    }
    const { errors, more } = capErrors(r.errors);
    return json({ ok: !r.errors.length, mode, tz, format: sheet.format, events: r.events, errors, more,
      warnings: [...sheet.notes.map((message) => ({ row: null, message })), ...r.warnings],
      seasons: seasons ? seasons.map((x) => ({ id: x.id, name: x.name })) : null });
  }
  if (path === '/api/me') {
    if (!me) return json({ signedIn: false });
    // credits on: the balance for the header, and whether today's bonus is still to claim (the page claims it: src/bonus.js)
    const today = new Date(now).toISOString().slice(0, 10);
    const b = creditsOn(env, today) ? await balanceOf(env, me.steam_id) : null;
    // (my team's tag: the results' "My team" filter, src/stars.js, issue #115)
    const tm = await env.DB.prepare('SELECT t.tag FROM team_members m JOIN teams t ON t.id = m.team_id WHERE m.steam_id = ?')
      .bind(me.steam_id).first().catch(() => null);
    return json({ signedIn: true, steamId: me.steam_id, name: me.name, avatar: me.avatar, organizer: !!me.organizer,
      ...(tm ? { team: { tag: tm.tag } } : {}),
      ...(b ? { credits: { balance: b.balance, claimable: b.lastDay !== today } } : {}) });
  }

  if (path === '/api/leagues' && !post) {
    // every championship, the public ones (the list apps before 0043 offer to JOIN) apart from the private ones (asked
    // to join: 0043); every rally open or coming, public or private (a private one with a lock: its code lets a driver
    // in), soonest to close first (a banned maker's: listed to nobody)
    // (a hidden one, unlisted: on no list but its members' own, below: 0058)
    const all = await leagueLists(env, now);
    const champs = all.leagues.filter((r) => !r.unlisted).map(leagueListItem);
    let mine = [], myRallies = [], myApps = [], toAnswer = [];
    if (me) {
      // mine: my championships (my role in each; the applications waiting in the ones I run) and the rallies I made or
      // am in (a week after they close); my applications; the ones waiting for my answer
      const [mi, mr, ma, ta] = await env.DB.batch([
        env.DB.prepare(`SELECT l.id, l.name, l.about, l.public, l.owner, l.banner, l.official, p.name AS owner_name, m.role AS my_role FROM league_members m
          JOIN leagues l ON l.id = m.league_id LEFT JOIN players p ON p.steam_id = l.owner WHERE m.steam_id = ? AND l.kind = 'league' ORDER BY l.created DESC`).bind(me.steam_id),
        env.DB.prepare(`${RALLY_SQL} JOIN league_members m ON m.league_id = l.id AND m.steam_id = ?2
          WHERE l.kind = '${RALLY}' AND e.closes > ?1 - 7 * 86400000 ORDER BY e.closes`).bind(now, me.steam_id),
        env.DB.prepare('SELECT league_id, status, created, decided FROM league_applications WHERE steam_id = ?').bind(me.steam_id),
        env.DB.prepare(`SELECT a.league_id, l.name AS league_name, a.steam_id, p.name, p.country, p.avatar, a.message, a.created
          FROM league_applications a JOIN leagues l ON l.id = a.league_id LEFT JOIN players p ON p.steam_id = a.steam_id
          WHERE a.status = 'pending' AND l.kind = 'league' AND (l.owner = ?1 OR EXISTS (SELECT 1 FROM league_members m
            WHERE m.league_id = a.league_id AND m.steam_id = ?1 AND m.role = 'admin'))
          ORDER BY a.created LIMIT 200`).bind(me.steam_id)]);
      toAnswer = ta.results.map((a) => ({ leagueId: a.league_id, league: a.league_name, steamId: a.steam_id, name: a.name || 'Driver',
        country: a.country || null, avatar: a.avatar || null, message: a.message || '', at: a.created }));
      const numbers = new Map(all.leagues.map((r) => [r.id, r]));
      mine = mi.results.map((x) => {
        const { members = 1, events = 0, open_events = 0, next_opens = null } = numbers.get(x.id) || {};
        const r = { ...x, members, events, open_events, next_opens };
        const role = r.owner === me.steam_id ? 'owner' : r.my_role === 'admin' ? 'admin' : 'member';
        return { ...leagueListItem(r), role, ...(isStaff(role) ? { applications: toAnswer.filter((a) => a.leagueId === r.id).length } : {}) };
      });
      myRallies = mr.results;
      myApps = ma.results.map((a) => ({ id: a.league_id, status: a.status, at: a.created,
        again: a.status === 'declined' ? (a.decided || 0) + LIMITS.reapplyDays * DAY : null }));
    }
    return json({ public: champs.filter((x) => x.public), private: champs.filter((x) => !x.public), mine,
      rallies: all.rallies.filter((r) => r.closes > now).map((r) => rallyListItem(r, now)), myRallies: myRallies.map((r) => rallyListItem(r, now)),
      applied: myApps, applications: me ? toAnswer : [], organizer: !!(me && me.organizer) });
  }
  if (path === '/api/leagues' && post) {                 // a championship: Community organizers only (the admin's rank)
    const no = need(); if (no) return no;
    if (!me.organizer) return err('championships are created by Community organizers. Please ask on Discord. Anyone can create a rally', 403);
    const c = checkLeague(await readBody(req) || {});
    if (c.error) return err(c.error);
    const owned = await env.DB.prepare("SELECT COUNT(*) AS n FROM leagues WHERE owner = ? AND kind = 'league'").bind(me.steam_id).first();
    if (owned.n >= LIMITS.leaguesPerOwner) return err(`you run ${LIMITS.leaguesPerOwner} leagues already`, 409);
    for (let tries = 0; tries < 5; tries++) {
      const id = newLeagueId();          // (its code, the column's: it lets nobody in, 0043)
      const r = await env.DB.prepare(`INSERT OR IGNORE INTO leagues (id, name, about, owner, public, code, created, unlisted)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)`).bind(id, c.value.name, c.value.about, me.steam_id, c.value.public, newCode(), now, c.value.hidden).run();
      if (r.meta.changes) {
        await env.DB.prepare('INSERT INTO league_members (league_id, steam_id, joined, role) VALUES (?, ?, ?, \'member\')')
          .bind(id, me.steam_id, now).run();
        return json({ id });
      }
    }
    return err('try again', 503);
  }
  if (path === '/api/places' && !post) {                 // the event form's real-weather place search (src/realweather.js)
    const no = need(); if (no) return no;
    try { return json({ places: await findPlaces(url.searchParams.get('q')) }); } catch { return err('the place search is not answering: try again', 503); }
  }
  if (path === '/api/rallies' && post) {                 // a new rally: anyone signed in (ralliesPerOwner open or coming at once)
    const no = need(); if (no) return no;
    const b = await readBody(req) || {};
    const c = await checkForm(env, b, now, { shakedown: true, roads: true });
    if (c.error) return err(c.error);
    const mineOpen = await env.DB.prepare(`SELECT COUNT(*) AS n FROM leagues l JOIN league_events e ON e.league_id = l.id
      WHERE l.owner = ? AND l.kind = '${RALLY}' AND e.closes > ?`).bind(me.steam_id, now).first();
    if (mineOpen.n >= LIMITS.ralliesPerOwner) return err(`you have ${LIMITS.ralliesPerOwner} rallies open or coming already`, 409);
    const v = c.value;
    const hidden = b.hidden === true || b.hidden === 1;     // (0058: on no list, its code the only way in; private)
    const holder = await makeHolder(env, { kind: RALLY, name: v.name, owner: me.steam_id, members: [me.steam_id],
      pub: b.public !== false && !hidden, about: text(b.about, LIMITS.about), unlisted: hidden }, now);
    const r = await env.DB.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car, car_class, car_classes, rules,
      stages, opens, closes, created, hide, cars, one_table) VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(holder, v.name, v.rally, v.car, v.car_class,
      v.car_classes ? JSON.stringify(v.car_classes) : null, JSON.stringify(v.rules), JSON.stringify(v.stages), v.opens, v.closes, now,
      v.hide ? JSON.stringify(v.hide) : null, v.cars ? JSON.stringify(v.cars) : null, v.one_table || 0).run();
    return json({ id: r.meta.last_row_id, holder });
  }
  if (path === '/api/leagues/join' && post) {          // a private rally's code (a public one: joined by driving it)
    const no = need(); if (no) return no;
    const b = await readBody(req) || {};
    const code = normCode(b.code);
    const l = code && await env.DB.prepare(`SELECT id, kind, unlisted FROM leagues WHERE code = ? AND kind IN ('league', '${RALLY}')`).bind(code).first();
    if (!l) return err('no rally with that code', 404);
    // a championship's old code lets nobody in (0043): its page, where a driver joins a public one or asks to join; a
    // hidden one's (0058) is the only way in
    if (l.kind !== RALLY && !l.unlisted) return json({ error: 'championships take no codes: join or ask to join on its page', id: l.id, kind: l.kind }, 410);
    const r = await addMember(env, l.id, me.steam_id, now);
    if (!r.ok) return r;
    return json({ id: l.id, joined: true, kind: l.kind,
      eventId: l.kind === RALLY ? await rallyEventId(env, l.id) : undefined });   // (a rally's page is its event's)
  }
  if (path === '/api/leagues/code' && !post) {           // the invite page: which rally a code opens (a championship's:
    const code = normCode(url.searchParams.get('code')); // its page, src/index.js sends the link there)
    const l = code && await env.DB.prepare(`SELECT l.id, l.name, l.about, l.public, l.banner, l.official, l.kind, l.unlisted,
      (SELECT COUNT(*) FROM league_members m WHERE m.league_id = l.id) AS members FROM leagues l WHERE l.code = ? AND l.kind IN ('league', '${RALLY}')`)
      .bind(code).first();
    if (!l) return err('this invite link no longer works: ask for a new one', 404);
    const member = !!me && !!await env.DB.prepare('SELECT 1 AS x FROM league_members WHERE league_id = ? AND steam_id = ?')
      .bind(l.id, me.steam_id).first();
    return json({ id: l.id, name: l.name, about: l.about, public: !!l.public, official: !!l.official, banner: bannerUrl(l.id, l.banner),
      members: l.members, member, kind: l.kind, hidden: !!l.unlisted, eventId: l.kind === RALLY ? await rallyEventId(env, l.id) : undefined });
  }

  let m = path.match(/^\/api\/leagues\/([a-z0-9]{8})(?:\/([a-z]+))?$/);
  if (m) {
    const l = await leagueRow(env, m[1]);
    if (!l || l.kind !== 'league') return err('no such league', 404);   // (a head-to-head's or a cup's holder: theirs)
    const role = await roleIn(env, l, me);
    // a hidden one (0058): no such league to whoever isn't in it, unless they bring its code (its invite) or its view key
    // (its embeds', #107: reads only)
    if (!post && l.unlisted && !role && !(await keyOpens(env, l, url.searchParams))) return err('no such league', 404);
    const action = m[2] || '';
    if (!action && !post) return leagueOut(env, l, role, me, url, now);
    if (!post) return err('not found', 404);
    const no = need(); if (no) return no;
    return leagueAction(env, l, role, me, action, req, now, site, fetchFn);
  }

  m = path.match(/^\/api\/seasons\/(\d+)\/(edit|delete|teampenalty|budget|driver)$/);
  if (m && post) {
    const no = need(); if (no) return no;
    const s = await env.DB.prepare('SELECT * FROM league_seasons WHERE id = ?').bind(+m[1]).first();
    if (!s) return err('no such season', 404);
    const sl = await leagueRow(env, s.league_id);
    if (!isStaff(await roleIn(env, sl, me))) return err('only the league\'s owner and admins can do that', 403);
    if (m[2] === 'delete') {                              // its events become one-offs; their results stay
      await env.DB.batch([env.DB.prepare('UPDATE league_events SET season_id = NULL WHERE season_id = ?').bind(s.id),
        env.DB.prepare('DELETE FROM league_team_penalties WHERE season_id = ?').bind(s.id),
        env.DB.prepare('DELETE FROM league_budget WHERE season_id = ?').bind(s.id),
        env.DB.prepare('DELETE FROM league_season_drivers WHERE season_id = ?').bind(s.id),
        env.DB.prepare('DELETE FROM league_seasons WHERE id = ?').bind(s.id)]);
      return json({ deleted: true });
    }
    const b = await readBody(req) || {};
    if (m[2] === 'teampenalty') return seasonTeamPenalty(env, s, me, b, now, { json, err });
    if (m[2] === 'budget') return seasonBudgetAdjust(env, s, me, b, now, { json, err });   // (a grant or a fine: src/teambudget.js)
    if (m[2] === 'driver') return seasonDriver(env, s, me, b, now, { json, err });         // (let in, or put in a class: src/classlock.js)
    const c = checkSeason(b);
    if (c.error) return err(c.error);
    const tc = seasonChampField(b);
    if (tc.error) return err(tc.error);
    const bc = seasonBudgetField(b);
    if (bc.error) return err(bc.error);
    const rl = ratingField(b);                            // (issue #137: src/classlock.js)
    if (rl.error) return err(rl.error);
    if (!bc.keep && bc.value && !(sl && sl.teams)) return err('a team budget needs teams: turn the league\'s teams on first', 409);
    const classLock = 'classLock' in b ? (b.classLock ? 1 : 0) : s.class_lock || 0;   // (issue #190: src/classlock.js)
    if (classLock && !s.class_lock) {
      const why = await classesBar(env, s.id, [], { lock: true });
      if (why) return err(why.error, 409);
    }
    // (its budget: set or changed any time, the ledger kept; taken off once credits were spent, the ledger stays too)
    await env.DB.prepare('UPDATE league_seasons SET name = ?, points = ?, power = ?, drop_worst = ?, team_champ = ?, budget = ?, class_lock = ?, rating_min = ?, rating_max = ? WHERE id = ?')
      .bind(c.value.name, JSON.stringify(c.value.points), JSON.stringify(c.value.power), c.value.drop, tc.keep ? s.team_champ : tc.value,
        bc.keep ? s.budget : bc.value, classLock, rl.keep ? s.rating_min : rl.min, rl.keep ? s.rating_max : rl.max, s.id).run();
    return json({ ok: true });
  }

  if (path === '/api/me/events') {                       // the app: events of my leagues, open or coming, with my entry
    const no = need(); if (no) return no;              // (and my head-to-heads' and cup matches: only the ones I drive)
    // ...and every public rally, for everyone (0033: a driver joins one by starting it), but whom its maker turned away;
    // to an app that says it can (X-ACR-Locked), the private rallies too: locked until it sends their code (0043)
    const { results: evs } = await env.DB.prepare(`SELECT e.*, l.name AS league_name, l.kind AS league_kind, l.banner AS league_banner, l.teams AS league_teams,
        l.public AS league_public, l.comments AS league_comments, p.name AS owner_name,
        EXISTS (SELECT 1 FROM league_members m WHERE m.league_id = e.league_id AND m.steam_id = ?1) AS member,
        (SELECT budget FROM league_seasons WHERE id = e.season_id) AS season_budget, EXISTS (SELECT 1 FROM career_rounds WHERE event_id = e.id) AS career
      FROM league_events e JOIN leagues l ON l.id = e.league_id LEFT JOIN players p ON p.steam_id = l.owner
      WHERE e.closes > ?2 AND e.opens < ?3 AND (e.only_ids IS NULL OR EXISTS (SELECT 1 FROM json_each(e.only_ids) WHERE value = ?1))
        AND (EXISTS (SELECT 1 FROM league_members m WHERE m.league_id = e.league_id AND m.steam_id = ?1)
          OR (l.kind = '${RALLY}' AND (l.public = 1 OR ?4 = 1) AND l.unlisted = 0 AND COALESCE(p.banned, 0) = 0
            AND NOT EXISTS (SELECT 1 FROM league_bans b WHERE b.league_id = l.id AND b.steam_id = ?1)))
      ORDER BY e.closes`).bind(me.steam_id, now - 86400000, now + 14 * 86400000, knowsLocks(req) ? 1 : 0).all();
    // (how many have started each: counted once for everybody's list, a minute old at most)
    const [routes, starters] = await Promise.all([routesRows(env), evs.length ? startersOf(env, now) : {}]);
    // All else these events need is asked in one go, each question only when one of them needs it (1 Jan 2027: one after the other they were 12 calls a look,
    // every 5 minutes from every open app)
    const idsOf = (of) => JSON.stringify(evs.filter(of).map((ev) => ev.id)), asks = {};
    // (the whole car only of the entries that can still need it: carState below)
    asks.mine = evs.length && env.DB.prepare(`SELECT ${ENTRY_COLS}, e.damage, CASE WHEN e.status IN ('running', 'dnf') THEN e.car_state END AS car_state
      FROM league_entries e WHERE e.steam_id = ? AND e.event_id IN
      (SELECT value FROM json_each(?))`).bind(me.steam_id, idsOf(() => true));
    // a match's other driver, by their name now (the app says "VS <name>")
    // (a live rally's session names all its drivers: no "VS" for it)
    const other = (ev) => (ev.only_ids && !isLiveEvent(ev, ev.league_kind) ? JSON.parse(ev.only_ids).find((sid) => sid !== me.steam_id) || null : null);
    const others = [...new Set(evs.map(other).filter(Boolean))];
    // (with their team's tag, as drivers.js withTeams gives it: no other driver is named in this answer)
    asks.others = others.length && env.DB.prepare(`SELECT j.value AS steam_id, p.name, t.id AS team, t.tag, t.color, t.tag_fmt FROM json_each(?) j LEFT JOIN players p ON p.steam_id = j.value
      LEFT JOIN team_members m ON m.steam_id = j.value LEFT JOIN teams t ON t.id = m.team_id`).bind(JSON.stringify(others));
    // nations cups' matches (more than two drivers in a cup's match): my country and the other (one query)
    const nations = (ev) => ev.league_kind === 'cup' && ev.only_ids && JSON.parse(ev.only_ids).length > 2;
    asks.nations = evs.some(nations) && env.DB.prepare(`SELECT m.event_id, m.a, m.b, ce.nation FROM cup_matches m
        JOIN cup_entries ce ON ce.cup_id = m.cup_id AND ce.steam_id = ?2
      WHERE m.event_id IN (SELECT value FROM json_each(?1)) AND ce.nation IS NOT NULL`).bind(idsOf(nations), me.steam_id);
    // hidden events (src/hidden.js): their set-up comes once the driver presses DRIVE (reveal) or has started them; an app
    // too old to ask for it doesn't list them
    const hid = evs.filter((ev) => activeHide(ev, ev.league_kind, now)).map((ev) => ev.id);
    asks.who = hid.length && viewerStmt(env, me.steam_id, hid);
    const oldApp = !appVersion(req) || older(appVersion(req), hiddenMinApp(env));
    const oldRallies = !appVersion(req) || older(appVersion(req), RALLIES_APP);
    // team matches (src/teammatch.js): my team and the other in each
    const teamMatch = (ev) => TEAM_KINDS.includes(ev.league_kind);
    asks.sides = evs.some(teamMatch) && env.DB.prepare(`SELECT DISTINCT l.event_id, l.team_id, t.name, t.tag, t.color,
        EXISTS (SELECT 1 FROM team_lineups x WHERE x.event_id = l.event_id AND x.team_id = l.team_id AND x.steam_id = ?2) AS mine
      FROM team_lineups l LEFT JOIN teams t ON t.id = l.team_id WHERE l.event_id IN (SELECT value FROM json_each(?1))`).bind(idsOf(teamMatch), me.steam_id);
    // seasons with a team budget (src/teambudget.js): my team's credits, the entry fee, the repair minutes they buy
    const inSeason = evs.filter((ev) => ev.season_id && ev.league_kind === 'league'), sids = [...new Set(inSeason.map((ev) => ev.season_id))];
    const budgeted = new Map(inSeason.filter((ev) => ev.season_budget).map((ev) => [ev.season_id, { season: { id: ev.season_id }, budget: budgetOf({ budget: ev.season_budget }) }]));
    Object.assign(asks, budgetAsks(env, me.steam_id, inSeason.filter((ev) => budgeted.has(ev.season_id))));
    asks.rules = sids.length && rulesStmt(env, me.steam_id, sids);   // (seasons with a class lock: my class there; those whose rating limits keep me out)
    // CAREER's rounds and side events (src/careerhooks.js): the money to spend, the career car and its damage
    const career = evs.filter((ev) => ev.career);
    if (career.length) Object.assign(asks, careerAsks(env, me.steam_id, career.map((ev) => ev.id)));

    // (a server deployed before its migrations, 0127 and 0134: the app's list of events must not be down for it)
    const got = await askAll(env, asks).catch((e) => { if (asks.rules && /no such (column|table)/.test(String(e && e.message))) return askAll(env, { ...asks, rules: null }); throw e; });
    const mine = got.mine, who = viewersIn(got.who), { locks, bars } = rulesIn(got.rules), out = [];
    const names = new Map(got.others.map((p) => [p.steam_id, p])), nationSides = new Map(), sides = new Map();
    const nationName = (code) => countryName(code) || String(code || '').toUpperCase();
    for (const r of got.nations) {
      nationSides.set(r.event_id, { mine: nationName(r.nation), other: nationName(r.nation === r.a ? r.b : r.a),
        mineCode: r.nation, otherCode: r.nation === r.a ? r.b : r.a });
    }
    for (const r of got.sides) {
      if (!sides.has(r.event_id)) sides.set(r.event_id, {});
      sides.get(r.event_id)[r.mine ? 'mine' : 'other'] = { id: r.team_id, name: r.name || 'a team', tag: r.tag || null, color: r.color || null };
    }
    const careerOf = career.length ? careerIn(got, me.steam_id, career, mine) : new Map();
    for (const ev of evs) {
      const entry = mine.find((x) => x.event_id === ev.id);
      const h = activeHide(ev, ev.league_kind, now);
      if (h && oldApp) continue;
      // (too long for an app without legs: not listed, unless its entry is over)
      if (!canLegs(req) && needsLegs(JSON.parse(ev.stages)) && !(entry && entry.status !== 'running')) continue;
      const o = maskEvent(eventOut(ev, routes, now), h, viewHide(h, { knows: who.knows.has(ev.id), staff: who.staff.has(ev.id) }));
      o.league = ev.league_name;
      o.kind = ev.league_kind;                           // league / event (a rally) / h2h / cup / live (a live rally's session)
      // (a championship's live round: a live session for the app, its turns followed as a CUSTOM event's, the
      // championship named on it)
      if (isLiveEvent(ev, ev.league_kind)) { o.kind = LIVE_KIND; Object.assign(o, liveSessionOf(ev)); }
      o.drivers = starters[ev.id] || 0;                            // how many have started it (the app's list)
      o.commentsMode = commentMode({ comments: ev.league_comments });   // (who reads a stage's comment once it closes)
      if (ev.league_kind === RALLY) {                    // a rally: who made it; an app before 0.1.6 lists it as a league's
        o.organizer = ev.owner_name || 'Driver';
        o.public = !!ev.league_public;
        if (!ev.league_public && !ev.member) o.locked = true;   // (private, its code not given yet: 0043)
        if (oldRallies) { o.kind = 'league'; o.league = o.organizer; }
      }
      o.leagueBanner = bannerUrl(ev.league_id, ev.league_banner);   // its league's banner, or its cup's (the app's card)
      if (TEAM_KINDS.includes(ev.league_kind)) {         // a team match: in the app's 1V1 or CUPS tab, against the other team
        const sd = sides.get(ev.id) || {};
        o.kind = ev.league_kind === 'th2h' ? 'h2h' : 'cup';
        o.teamMatch = { kind: ev.league_kind, mine: sd.mine || null, other: sd.other || null };
        o.opponent = sd.other ? { steamId: null, name: sd.other.tag ? `[${sd.other.tag}] ${sd.other.name}` : sd.other.name } : null;
      } else if (nationSides.has(ev.id)) {               // a nations cup's match (src/nations.js): against the other country
        const ns = nationSides.get(ev.id);
        o.opponent = { steamId: null, name: ns.other };
        o.nationMatch = ns;
      } else if (other(ev)) {
        const p = names.get(other(ev)) || {};
        o.opponent = { steamId: other(ev), name: p.name || null, ...(p.team ? { team: { tag: p.tag, color: p.color, ...(p.tag_fmt ? { tagFmt: p.tag_fmt } : {}) } } : {}) };
      }
      o.entry = entry ? { car: entry.car, ...entryState(entry, ev, now), done: entry.done, totalMs: entry.total_ms, started: entry.started,
        damage: entry.damage ? safeJson(entry.damage) : null,
        // (the whole car, only while it can still be needed: the entry running, or out and its stewards able to take it back)
        carState: entry.car_state && (entry.status === 'running' || entry.status === 'dnf') ? safeJson(entry.car_state) : null,
        // (a superrally: the stage it rejoined at; or, a retirement that may, where and for how much: the app's SUPERRALLY)
        ...(entry.superrally != null ? { superrally: entry.superrally } : {}),
        // (a stage begun and not finished: started again it is a DNF, so the app asks before DRIVE, issue #202)
        ...(entry.status === 'running' && entry.on_stage != null ? { onStage: entry.on_stage } : {}),
        ...(superOffer(ev, entry, now) ? { superrallyOffer: superOffer(ev, entry, now) } : {}) } : null;
      if (!entry) narrowCars(o, locks.get(ev.season_id));
      if (budgeted.has(ev.season_id)) o.budget = budgetIn(got, ev, entry || null, budgeted.get(ev.season_id));
      // (not a live round's: they registered in range, and a rating that moved since doesn't keep them out)
      if (!entry && bars.has(ev.season_id) && !isLiveEvent(ev, ev.league_kind)) o.budget = barredBudget(o.budget, apiMessage(pickLang(req), bars.get(ev.season_id).error));
      if (careerOf.has(ev.id)) {
        Object.assign(o, careerOf.get(ev.id));
        // (the shakedown behind them, SS1 not started: in the career car as it is now, whichever they had on the shakedown)
        if (o.entry && o.career.car && shakedownOf(JSON.parse(ev.stages)) && !o.budget.paid) o.entry.car = o.career.car;
      }
      out.push(o);
    }
    return json({ now, events: out });
  }

  // WATCH (the app 0.2: everyone on a stage now): the drivers on the stages of rallies, championships, 1V1s and cups
  // right now, each with its stage's set-up (to take the game there) -- only where the asker may look: a private
  // rally only to its members, and a stage a hidden event keeps from them not at all (the user, 22 Nov 2026: "if stage
  // is hidden in a league for you, and someone is currently driving it, then you don't see. But if you can see the
  // stages (you already finished it, or you're an admin) then you can")
  if (path === '/api/events/live' && !post) {
    const { results: rows } = await env.DB.prepare(`SELECT DISTINCT event_id FROM event_live WHERE state = 'live' AND updated > ?`)
      .bind(now - EVENT_LIVE.staleMs).all();
    const ids = rows.map((r) => r.event_id);
    if (!ids.length) return json({ now, drivers: [] });
    const { results: evs } = await env.DB.prepare(`SELECT e.*, l.kind AS league_kind, l.public AS league_public, l.owner AS league_owner,
        l.name AS league_name, l.unlisted AS league_unlisted, (SELECT role FROM league_members m WHERE m.league_id = l.id AND m.steam_id = ?2) AS my_role,
        c.public AS cu_public, c.owner AS cu_owner
      FROM league_events e JOIN leagues l ON l.id = e.league_id LEFT JOIN custom_events c ON l.id = 'cust' || c.id
      WHERE e.id IN (SELECT value FROM json_each(?1))`)
      .bind(JSON.stringify(ids), me ? me.steam_id : '').all();
    const hid = evs.filter((ev) => activeHide(ev, ev.league_kind, now)).map((ev) => ev.id);
    const who = me && hid.length ? await viewerOf(env, me.steam_id, hid) : { knows: new Set(), staff: new Set() };
    const routes = await routesRows(env);
    const seen = new Map(), kept = new Map();
    for (const ev of evs) {
      const role = me && me.steam_id === ev.league_owner ? 'owner' : ev.my_role || null;
      if (!canSee({ public: ev.league_public, kind: ev.league_kind }, role)) continue;          // (a private rally)
      if (ev.only_ids && !role && !(me && JSON.parse(ev.only_ids).includes(me.steam_id)) && ev.league_kind === RALLY) continue;
      // (a private CUSTOM event: its drivers and its maker only; anyone else watches it from CUSTOM, by its code)
      if (ev.cu_public === 0 && !(me && (me.steam_id === ev.cu_owner || JSON.parse(ev.only_ids || '[]').includes(me.steam_id)))) continue;
      const h = activeHide(ev, ev.league_kind, now);
      const v = viewHide(h, { knows: who.knows.has(ev.id), staff: who.staff.has(ev.id) });
      // (its stages kept from this driver: nobody on it shown, only that somebody is. Without a word WATCH looked broken: #240)
      if (v && v.stages) { if (!ev.league_unlisted || role) kept.set(ev.id, { eventId: ev.id, kind: ev.league_kind, event: ev.name, league: ev.league_name, drivers: 0 }); continue; }
      seen.set(ev.id, { ev, v, out: maskEvent(eventOut(ev, routes, now), h, v) });
    }
    const drivers = [];
    for (const d of await eventLive(env, [...seen.keys(), ...kept.keys()], now)) {
      const s = seen.get(d.eventId), k = kept.get(d.eventId);
      if (k && d.state === 'live' && !(me && d.steamId === me.steam_id)) k.drivers++;
      if (!s || d.state !== 'live') continue;
      // (event_live keeps the stage from 0; WATCH's list has it from 1, as SSn: SS2's drivers were listed, and
      // watched, as SS1's and on SS1's set-up until 25 Nov 2026)
      const stage = s.out.stages[d.stageNo || 0];
      if (!stage || !stage.track) continue;
      drivers.push({ kind: s.ev.league_kind, eventId: d.eventId, event: s.ev.name, league: s.ev.league_name,
        stageNo: (d.stageNo || 0) + 1, ss: ssName(s.out.stages, d.stageNo || 0), stage, car: s.out.car || null, cars: s.out.cars, rules: s.out.rules, rally: stage.rally || s.out.rally,
        steamId: d.steamId, name: d.name, country: d.country, look: d.look, progress: d.progress,
        totalMs: s.v && s.v.results ? null : d.totalMs });
    }
    return json({ now, drivers, hidden: [...kept.values()].filter((k) => k.drivers) });
  }

  m = path.match(/^\/api\/events\/(\d+)(?:\/([a-z]+))?$/);
  if (m) {
    const ev = await env.DB.prepare('SELECT * FROM league_events WHERE id = ?').bind(+m[1]).first();
    if (!ev) return err('no such event', 404);
    const l = await leagueRow(env, ev.league_id);
    const role = await roleIn(env, l, me);
    const action = m[2] || '';
    // ?code=: a private rally's invite code shows its results to whoever has it, as it lets a driver in (the public API
    // and its embeds: src/publicapi.js; its maker puts its results on their own page)
    const codeOk = !post && l.kind === RALLY && !l.public && !!l.code && normCode(url.searchParams.get('code')) === l.code;
    // a hidden rally's or championship's event (0058): no such event to whoever isn't in it and has no code or view key
    // (#107; a POST: its own checks, the code in a join's body, a member's for the rest)
    if (!post && l.unlisted && !role && !(await keyOpens(env, l, url.searchParams))) return err('no such event', 404);
    if (!action && !post) return eventView(env, ev, l, role, me, now, codeOk);
    if (action === 'live' && !post) {                    // who is on its stages right now (a cup match followed live)
      if (!canSee(l, role) && !codeOk) return err('no such event', 404);   // (a private rally: with its code)
      const h = activeHide(ev, l.kind, now);
      const who = h && me ? await viewerOf(env, me.steam_id, [ev.id]) : null;
      const v = viewHide(h, { knows: !!who && who.knows.has(ev.id), staff: !!who && who.staff.has(ev.id) });
      // stages: what its live map draws (the event page's, a championship's page, the satellite map's), none while
      // it hides them from this viewer (who then sees who is on which stage, without the map: count, its number of
      // stages); privateMap: they see a map the others don't (the league's staff, a driver who pressed DRIVE);
      // timing: how often to ask again
      // (a driver in the middle of it: no times from the stages still before them, upToOf)
      const mine = me && await env.DB.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').bind(ev.id, me.steam_id).first();
      const seen = upToOf(ev, l, role, mine, now);
      const all = JSON.parse(ev.stages), stages = liveStages(all, v);
      return json(await withTeams(env, { now, eventId: ev.id, hidden: h ? maskEvent({ stages: [] }, h, v).hidden : null,
        stages, count: all.length, ...(shakedownOf(all) ? { shakedown: true } : {}), privateMap: !!(h && h.stages && stages), timing: liveTiming(env),
        drivers: maskLive(await eventLive(env, [ev.id], now), v).map((d) => (seen == null || d.stageNo < seen ? d : { ...d, totalMs: null, timesHidden: true })) }));
    }
    if (!post) return err('not found', 404);
    const no = need(); if (no) return no;
    return eventAction(env, ev, l, role, me, action, req, now, site, fetchFn);
  }
  return null;
}

// ------------------------------------------------------------------ a league

async function leagueOut(env, l, role, me, url, now) {
  // every championship can be opened, public or private (0043: a private one is asked to join, its page says how)
  const staff = isStaff(role);
  const [mem, evs, sea, bans, apps, lrs] = await env.DB.batch([
    env.DB.prepare(`SELECT m.steam_id, m.joined, m.role, m.division, m.team_invite, p.name, p.country, p.avatar FROM league_members m
      LEFT JOIN players p ON p.steam_id = m.steam_id WHERE m.league_id = ? ORDER BY m.joined`).bind(l.id),
    env.DB.prepare('SELECT * FROM league_events WHERE league_id = ? ORDER BY opens, id').bind(l.id),
    env.DB.prepare('SELECT * FROM league_seasons WHERE league_id = ? ORDER BY created, id').bind(l.id),
    env.DB.prepare(`SELECT b.steam_id, b.reason, b.created, p.name FROM league_bans b LEFT JOIN players p ON p.steam_id = b.steam_id
      WHERE b.league_id = ? ORDER BY b.created DESC`).bind(l.id),
    // its applications: the waiting ones for its staff, the viewer's own
    env.DB.prepare(`SELECT a.steam_id, a.message, a.status, a.created, a.decided, p.name, p.country, p.avatar FROM league_applications a
      LEFT JOIN players p ON p.steam_id = a.steam_id WHERE a.league_id = ? AND (a.status = 'pending' OR a.steam_id = ?) ORDER BY a.created`)
      .bind(l.id, me ? me.steam_id : ''),
    // its live rounds still to run (src/customevents.js: registration, then one car at a time; once under way, its
    // rally is one of the events above)
    env.DB.prepare(`SELECT c.id, c.name, c.starts, c.signup_from, c.season_id, c.max_drivers, c.crew,
        (SELECT COUNT(*) FROM live_signups u WHERE u.series = 'cu' || c.id AND u.starts = c.starts AND COALESCE(u.role, 'driver') = 'driver') AS n
      FROM custom_events c LEFT JOIN live_sessions ls ON ls.series = 'cu' || c.id AND ls.starts = c.starts
      WHERE c.league_id = ? AND c.cancelled = 0 AND c.starts + c.open_ms > ? AND ls.event_id IS NULL ORDER BY c.starts`).bind(l.id, now),
  ]);
  const mineApp = me && apps.results.find((a) => a.steam_id === me.steam_id);
  const myBan = me && bans.results.find((x) => x.steam_id === me.steam_id);
  const routes = await routesRows(env);
  const res = await resultsOf(env, { leagueId: l.id });
  const divisions = divisionsOf(l);
  const td = await leagueTeamData(env, l, now);          // its teams (src/leagueteams.js), or null
  const events = evs.results.map((ev) => {
    const st = standingsOf(ev, res.get(ev.id) || EMPTY, now);
    const o = eventOut(ev, routes, now);
    const win = st.rows.find((r) => r.rank === 1);
    // a hidden event (src/hidden.js): its length and, its results hidden, its place in the championship wait for its end
    const h = activeHide(ev, l.kind, now), v = viewHide(h, { staff });
    maskEvent(o, h, v);
    // (a live round: its session, src/customevents.js: its page /c/<id>)
    const lv = isLiveEvent(ev, l.kind) ? liveSessionOf(ev) : null;
    return { id: ev.id, name: ev.name, seasonId: ev.season_id || null, rally: ev.rally, car: ev.car, carClass: o.carClass, carClasses: o.carClasses, byClass: o.byClass, pickedCars: o.pickedCars,
      ...(lv && lv.series ? { live: { series: lv.series, page: `/c/${lv.series.slice(2)}` } } : {}),
      stages: o.stages.length - shakedownOf(o.stages), days: o.days, lengthM: o.lengthM, opens: ev.opens, closes: ev.closes, status: o.status, hidden: o.hidden,
      // (its winner only once its results show: a hidden event's leader named while it ran was a spoiler, 21 Nov 2026)
      entries: st.rows.length, finished: st.rows.filter((r) => r.status === 'finished').length, winner: win && !(v && v.results) ? win.name : null,
      _st: st, _ev: ev, _blind: !!(v && v.results) };
  });
  const seasons = sea.results.map((s) => {
    const so = seasonOut(s);
    const mine = events.filter((e) => e.seasonId === s.id);
    so.about = describeSeason(so);
    so.events = mine.map((e) => e.id);
    const counted = (e) => (e._blind ? 'upcoming' : e.status);   // (a hidden event's results count once it is over)
    so.standings = seasonStandings(so, mine.map((e) => ({ id: e.id, status: counted(e), rows: e._st.rows, stages: e._st.stages })));
    // the championship within each class of its multi-class events and each division: [{kind, name, standings}]
    const classes = [...new Set(mine.flatMap((e) => (e.byClass === false ? [] : e.carClasses || [])))];
    const per = mine.map((e) => groupsOf(e._ev, res.get(e.id) || EMPTY, now, classes, divisions));
    so.groups = (per[0] || groupStandings({ stages: [] }, [], [], now, [], classes, divisions)).map((g, k) => ({ kind: g.kind, name: g.name,
      standings: seasonStandings(so, mine.map((e, i) => ({ id: e.id, status: counted(e), rows: per[i][k].rows, stages: per[i][k].stages }))) }));
    // its team championship (src/leagueteams.js, teamscore.js)
    Object.assign(so, seasonTeams(td, s, mine.map((e) => ({ id: e.id, status: counted(e), rows: e._st.rows, stages: e._st.stages,
      entries: (res.get(e.id) || EMPTY).entries })), so.standings));
    if (td) {
      tagRows(td, so.standings);
      for (const g of so.groups) tagRows(td, g.standings);
    }
    return so;
  });
  // each season's team budget (src/teambudget.js): every team's credits now and the ledger
  const evNames = new Map(evs.results.map((ev) => [ev.id, ev.name]));
  for (const so of seasons) {
    const s = sea.results.find((x) => x.id === so.id);
    so.budget = budgetOf(s) ? await seasonBudgetOut(env, s, td ? td.teams : [], evNames) : null;
  }
  // each driver's class and rating in the seasons that fix one, for who may change it (src/classlock.js)
  const sv = staff ? await staffView(env, l.id, sea.results) : new Map();
  for (const so of seasons) if (sv.has(so.id)) so.staff = sv.get(so.id);
  for (const e of events) { delete e._st; delete e._ev; delete e._blind; }
  const ownerName = (mem.results.find((x) => x.steam_id === l.owner) || {}).name || null;
  return json(await withTeams(env, {
    id: l.id, name: l.name, about: l.about, public: !!l.public, official: !!l.official, career: !!l.career, created: l.created, banner: bannerUrl(l.id, l.banner),
    // hidden (0058): on no list; its staff get its invite (the code, the link /join/<code>), the only way in
    hidden: !!l.unlisted, code: staff && l.unlisted ? showCode(l.code) : undefined,
    // its view key (#107): what its embeds carry, so its invite isn't on the organizer's site
    view: staff && l.unlisted ? await viewKey(env, l) : undefined,
    // an official league (src/officialleagues.js): ACR Daily's own, run by no driver
    owner: l.official ? { steamId: null, name: OFFICIAL_OWNER.name } : { steamId: l.owner, name: ownerName },
    discord: role === 'owner' ? (l.discord ? { set: true, hint: l.discord.slice(-4) } : { set: false }) : undefined,
    siteHook: role === 'owner' ? hookView(l) : undefined,     // its website's webhook (src/sitehooks.js)
    comments: commentMode(l),                                  // who reads its drivers' comments once an event closes
    // the drivers asking to join, for its owner and admins to accept or decline (0043)
    applications: staff ? apps.results.filter((a) => a.status === 'pending').map((a) => ({ steamId: a.steam_id, name: a.name || 'Driver',
      country: a.country || null, avatar: a.avatar || null, message: a.message || '', at: a.created })) : undefined,
    members: tagRows(td, mem.results.map((x) => ({ steamId: x.steam_id, name: x.name || 'Driver', country: x.country, avatar: x.avatar,
      joined: x.joined, role: x.steam_id === l.owner ? 'owner' : x.role === 'admin' ? 'admin' : 'member', division: x.division || null,
      teamId: td ? td.teamNow.get(x.steam_id) || null : null, teamInvite: td && td.settings.source === 'league' ? x.team_invite || null : null }))),
    divisions,
    // its teams: the settings, each team (its drivers now), and the ones I run (src/leagueteams.js)
    teams: td ? { ...td.settings, list: td.teams.map(({ runners, ...t }) => t),
      runs: me ? td.teams.filter((t) => t.runners.includes(me.steam_id)).map((t) => t.id) : [] } : null,
    bans: staff ? bans.results.map((x) => ({ steamId: x.steam_id, name: x.name || 'Driver', reason: x.reason, at: x.created })) : undefined,
    events, seasons,
    // its live rounds still to come (one car at a time; src/customevents.js): sign up on each one's page
    liveRounds: lrs.results.map((r) => ({ id: r.id, name: r.name, starts: r.starts, signupFrom: r.signup_from, seasonId: r.season_id || null,
      drivers: r.n || 0, maxDrivers: r.max_drivers, crew: !!r.crew, page: `/c/${r.id}` })),
    // application: mine (pending, or declined: `again` is when I can ask again); banned: kept out of it (its reason)
    me: { signedIn: !!me, member: !!role, owner: role === 'owner', role, staff,
      application: !role && mineApp ? { status: mineApp.status, message: mineApp.message || '', at: mineApp.created,
        again: mineApp.status === 'declined' ? (mineApp.decided || 0) + LIMITS.reapplyDays * DAY : null } : null,
      banned: !role && myBan ? { reason: myBan.reason || '' } : null },
  }));
}

async function leagueAction(env, l, role, me, action, req, now, site, fetchFn) {
  const owner = role === 'owner', staff = isStaff(role);
  if (action === 'banner') return owner ? setBanner(env, l, req, now) : err('only the league\'s owner can do that', 403);
  const b = await readBody(req) || {};
  if (action === 'join' || action === 'apply') {          // a public one: in now; a private one: asked (0043)
    if (role) return json({ id: l.id, joined: true });
    if (l.public) return addMember(env, l.id, me.steam_id, now);
    if (action === 'join') return err('this championship is private: ask to join it on its page', 403);
    return applyTo(env, l, me, b, now);
  }
  if (action === 'withdraw') {                            // my application taken back
    const r = await env.DB.prepare("DELETE FROM league_applications WHERE league_id = ? AND steam_id = ? AND status = 'pending'")
      .bind(l.id, me.steam_id).run();
    return r.meta.changes ? json({ withdrawn: true }) : err('no such application', 404);
  }
  if (action === 'leave') {
    if (owner) return err('the owner can\'t leave their league (delete it instead)', 409);
    // (ROAD TO PRO's: a career's membership comes and goes with the career, src/career.js. Left here, its rallies were on no list of the
    // driver's and, private and unlisted, it let nobody back in: three drivers by the seeding on 1 Jan 2027, put back by 0130)
    if (l.career) return err('a career championship can\'t be left: you drive in it as long as your career runs', 409);
    await env.DB.prepare('DELETE FROM league_members WHERE league_id = ? AND steam_id = ?').bind(l.id, me.steam_id).run();
    return json({ left: true });
  }
  // its teams (src/leagueteams.js: each action says who may)
  const ta = await leagueTeamAction(env, l, role, me, action, b, now, { json, err, staff });
  if (ta) return ta;
  if (!staff) return err('only the league\'s owner and admins can do that', 403);

  // the applications (a private championship: 0043): accepted (in) or declined, the driver told; or a driver put in
  if (action === 'accept' || action === 'decline') return answerApplication(env, l, me, String(b.steamId || ''), action === 'accept', now);
  if (action === 'add') return addDriver(env, l, me, String(b.steamId || ''), now);
  if (action === 'remove') {                              // take a member out, and with ban: true keep them out
    const sid = String(b.steamId || '');
    if (sid === l.owner) return err('the owner can\'t be removed', 409);
    if (sid === me.steam_id) return err('you cannot remove yourself. Please leave the league instead', 409);
    const target = await env.DB.prepare('SELECT role FROM league_members WHERE league_id = ? AND steam_id = ?').bind(l.id, sid).first();
    if (target && target.role === 'admin' && !owner) return err('only the owner can remove an admin', 403);
    const reason = text(b.reason, LIMITS.reason);
    const stmts = [env.DB.prepare('DELETE FROM league_members WHERE league_id = ? AND steam_id = ?').bind(l.id, sid),
      // their events under way end there (their results so far stay)
      env.DB.prepare(`UPDATE league_entries SET status = 'dnf', reason = 'removed from the league', updated = ? WHERE steam_id = ?
        AND status = 'running' AND event_id IN (SELECT id FROM league_events WHERE league_id = ?)`).bind(now, sid, l.id)];
    if (b.ban) {
      stmts.push(env.DB.prepare('INSERT OR REPLACE INTO league_bans (league_id, steam_id, reason, by, created) VALUES (?, ?, ?, ?, ?)')
        .bind(l.id, sid, reason, me.steam_id, now), unapplyStmt(env, l.id, sid));
    }
    await env.DB.batch(stmts);
    return json({ removed: true, banned: !!b.ban });
  }
  if (action === 'unban') {
    await env.DB.prepare('DELETE FROM league_bans WHERE league_id = ? AND steam_id = ?').bind(l.id, String(b.steamId || '')).run();
    return json({ unbanned: true });
  }
  if (action === 'divisions') {                           // the league's divisions (e.g. PRO, AM); none: []
    const c = checkDivisions(b.divisions);
    if (c.error) return err(c.error);
    await env.DB.batch([
      env.DB.prepare('UPDATE leagues SET divisions = ? WHERE id = ?').bind(c.value.length ? JSON.stringify(c.value) : null, l.id),
      // a driver in a division no longer there: in none
      env.DB.prepare(`UPDATE league_members SET division = NULL WHERE league_id = ? AND division IS NOT NULL
        AND division NOT IN (SELECT value FROM json_each(?))`).bind(l.id, JSON.stringify(c.value)),
    ]);
    return json({ divisions: c.value });
  }
  if (action === 'division') {                            // a driver's division, or none (null)
    const d = b.division == null || b.division === '' ? null : String(b.division);
    if (d !== null && !divisionsOf(l).includes(d)) return err('not one of the league\'s divisions');
    const r = await env.DB.prepare('UPDATE league_members SET division = ? WHERE league_id = ? AND steam_id = ?')
      .bind(d, l.id, String(b.steamId || '')).run();
    return r.meta.changes ? json({ division: d }) : err('not a member of this league', 404);
  }
  if (action === 'seasons') {                             // a new season
    const n = await env.DB.prepare('SELECT COUNT(*) AS n FROM league_seasons WHERE league_id = ?').bind(l.id).first();
    if (n.n >= LIMITS.seasonsPerLeague) return err(`at most ${LIMITS.seasonsPerLeague} seasons in a league`, 409);
    const c = checkSeason(b);
    if (c.error) return err(c.error);
    const tc = seasonChampField(b);
    if (tc.error) return err(tc.error);
    const bc = seasonBudgetField(b);
    if (bc.error) return err(bc.error);
    if (!bc.keep && bc.value && !l.teams) return err('a team budget needs teams: turn the league\'s teams on first', 409);
    const rl = ratingField(b);
    if (rl.error) return err(rl.error);
    const r = await env.DB.prepare(`INSERT INTO league_seasons (league_id, name, points, power, drop_worst, created, team_champ, budget, class_lock, rating_min, rating_max)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(l.id, c.value.name, JSON.stringify(c.value.points), JSON.stringify(c.value.power),
      c.value.drop, now, tc.keep ? null : tc.value, bc.keep ? null : bc.value, b.classLock ? 1 : 0, rl.keep ? null : rl.min, rl.keep ? null : rl.max).run();
    return json({ id: r.meta.last_row_id });
  }
  if (action === 'events') {                              // a new event
    const n = await env.DB.prepare('SELECT COUNT(*) AS n FROM league_events WHERE league_id = ?').bind(l.id).first();
    if (n.n >= LIMITS.eventsPerLeague) return err(`at most ${LIMITS.eventsPerLeague} events in a league`, 409);
    const c = await checkForm(env, b, now, { shakedown: true, roads: true });
    if (c.error) return err(c.error);
    const se = await seasonFor(env, l, b.seasonId, now);
    if (se.error) return err(se.error);
    const v = c.value;
    const odd = await classesBar(env, se.id, [v]);
    if (odd) return err(odd.error, 409);
    const r = await env.DB.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car, car_class, car_classes, rules,
      stages, opens, closes, created, hide, cars, one_table) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(l.id, se.id, v.name, v.rally, v.car, v.car_class,
      v.car_classes ? JSON.stringify(v.car_classes) : null, JSON.stringify(v.rules), JSON.stringify(v.stages), v.opens, v.closes, now,
      v.hide ? JSON.stringify(v.hide) : null, v.cars ? JSON.stringify(v.cars) : null, v.one_table || 0).run();
    return json({ id: r.meta.last_row_id, seasonId: se.id });
  }
  if (action === 'importevents') {                        // several new events from a sheet (src/eventsheet.js): all or none
    const list = Array.isArray(b.events) ? b.events : [];
    if (!list.length) return err('no events to make');
    if (list.length > SHEET.maxEvents) return err(`at most ${SHEET.maxEvents} events at a time`);
    const n = await env.DB.prepare('SELECT COUNT(*) AS n FROM league_events WHERE league_id = ?').bind(l.id).first();
    if (n.n + list.length > LIMITS.eventsPerLeague) return err(`at most ${LIMITS.eventsPerLeague} events in a league: it has ${n.n}`, 409);
    const cat = catalog(await routesFresh(env));
    const checked = [];
    for (const [k, x] of list.entries()) {
      const c = checkEvent(x, cat, now, { shakedown: true, roads: true });
      if (c.error) return err(`${text(x && x.name, LIMITS.name) || `event ${k + 1}`}: ${c.error}`);
      checked.push({ v: c.value, key: x.seasonId == null || x.seasonId === '' ? '' : String(x.seasonId) });
    }
    // the seasons: the league's own ones first, a new one (once, shared by the events that ask for it) last
    const season = new Map();
    for (const key of [...new Set(checked.map((c) => c.key))].sort((a, b2) => (a === 'new') - (b2 === 'new'))) {
      const se = await seasonFor(env, l, key === '' ? null : key, now);
      if (se.error) return err(se.error);
      const odd = await classesBar(env, se.id, checked.filter((c) => c.key === key).map((c) => c.v));
      if (odd) return err(odd.error, 409);
      season.set(key, se.id);
    }
    const out = await env.DB.batch(checked.map((c) => env.DB.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car, car_class,
      car_classes, rules, stages, opens, closes, created, hide, cars, one_table) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(l.id, season.get(c.key), c.v.name,
      c.v.rally, c.v.car, c.v.car_class, c.v.car_classes ? JSON.stringify(c.v.car_classes) : null, JSON.stringify(c.v.rules),
      JSON.stringify(c.v.stages), c.v.opens, c.v.closes, now, c.v.hide ? JSON.stringify(c.v.hide) : null,
      c.v.cars ? JSON.stringify(c.v.cars) : null, c.v.one_table || 0)));
    return json({ ids: out.map((r) => r.meta.last_row_id), count: out.length });
  }
  if (!owner) return err('only the league\'s owner can do that', 403);

  if (action === 'edit') {
    const c = checkLeague({ ...b, name: b.name == null ? l.name : b.name, hidden: b.hidden == null ? !!l.unlisted : b.hidden });
    if (c.error) return err(c.error);
    // (hidden, 0058: private whatever public says; shown again: as public says, or private)
    const pub = c.value.hidden ? 0 : b.public == null ? (l.unlisted ? 0 : l.public) : c.value.public;
    await env.DB.prepare('UPDATE leagues SET name = ?, about = ?, public = ?, unlisted = ? WHERE id = ?')
      .bind(c.value.name, b.about == null ? l.about : c.value.about, pub, c.value.hidden, l.id).run();
    return json({ ok: true });
  }
  if (action === 'role') {                                // make an admin, or a member again
    const sid = String(b.steamId || '');
    if (!['admin', 'member'].includes(b.role)) return err('the role is admin or member');
    if (sid === l.owner) return err('the owner is the owner', 409);
    const r = await env.DB.prepare('UPDATE league_members SET role = ? WHERE league_id = ? AND steam_id = ?').bind(b.role, l.id, sid).run();
    return r.meta.changes ? json({ role: b.role }) : err('not a member of this league', 404);
  }
  if (action === 'discord') return discordSetting(env, l, b, now, site, fetchFn);   // the league's own Discord posts
  if (action === 'comments') return commentsSetting(env, l, b);   // who reads the drivers' comments (src/comments.js)
  if (action === 'sitehook') {                          // its results sent to its own website (src/sitehooks.js)
    const [status, body] = await siteHookSetting(env, l, b, now, site, fetchFn);
    return json(body, status);
  }
  if (action === 'delete') {
    if (b.confirm !== l.name) return err('type the league\'s name to delete it');
    const inLeague = 'event_id IN (SELECT id FROM league_events WHERE league_id = ?)';
    await dropEventFiles(env, { leagueId: l.id });
    await env.DB.batch([
      env.DB.prepare(`DELETE FROM league_stage_times WHERE ${inLeague}`).bind(l.id),
      env.DB.prepare(`DELETE FROM league_entries WHERE ${inLeague}`).bind(l.id),
      env.DB.prepare(`DELETE FROM league_penalties WHERE ${inLeague}`).bind(l.id),
      env.DB.prepare(`DELETE FROM league_nominations WHERE ${inLeague}`).bind(l.id),
      env.DB.prepare('DELETE FROM league_team_penalties WHERE season_id IN (SELECT id FROM league_seasons WHERE league_id = ?)').bind(l.id),
      env.DB.prepare('DELETE FROM league_season_drivers WHERE season_id IN (SELECT id FROM league_seasons WHERE league_id = ?)').bind(l.id),
      env.DB.prepare('DELETE FROM league_teams WHERE league_id = ?').bind(l.id),
      env.DB.prepare('DELETE FROM league_events WHERE league_id = ?').bind(l.id),
      env.DB.prepare('DELETE FROM league_seasons WHERE league_id = ?').bind(l.id),
      env.DB.prepare('DELETE FROM league_members WHERE league_id = ?').bind(l.id),
      env.DB.prepare('DELETE FROM league_bans WHERE league_id = ?').bind(l.id),
      env.DB.prepare('DELETE FROM league_applications WHERE league_id = ?').bind(l.id),
      env.DB.prepare('DELETE FROM league_banners WHERE league_id = ?').bind(l.id),
      env.DB.prepare('DELETE FROM leagues WHERE id = ?').bind(l.id),
    ]);
    return json({ deleted: true });
  }
  return err('not found', 404);
}

// ------------------------------------------------------------------ an event

/** A CUSTOM crew event's session's crews (src/liverallies.js: live_signups paired, a driver and their co-driver) for its
 *  event: Map(driver's Steam id -> {steamId, name, country, avatar}), or null when the event is not one. */
export async function crewsOfEvent(env, eventId) {
  const s = await env.DB.prepare(`SELECT ls.series, ls.starts FROM live_sessions ls JOIN custom_events c ON 'cu' || c.id = ls.series
    WHERE ls.event_id = ? AND c.crew = 1`).bind(eventId).first();
  if (!s) return null;
  const { results } = await env.DB.prepare(`SELECT u.steam_id AS driver, p.steam_id, p.name, p.country, p.avatar
    FROM live_signups u JOIN players p ON p.steam_id = u.partner
    WHERE u.series = ? AND u.starts = ? AND u.paired = 1 AND COALESCE(u.role, 'driver') = 'driver'`).bind(s.series, s.starts).all();
  return new Map(results.map((x) => [x.driver, { steamId: x.steam_id, name: x.name, country: x.country || null, avatar: x.avatar || null }]));
}

/** How many stages of an event a driver in the middle of it sees the results of: those they have done (hidden.js upTo), or null: all.
 *  A championship's or a rally's whose organizer turned it on (rules.ownStages), and every rally of CAREER's (the user,
 *  26 Dec 2026; the New Year Warm-Up's too since its results are linked on /career, 27 Dec 2026); not a live one's (its drivers follow each
 *  other), nor for its staff, who steward it. entry: the driver's, or null. */
function upToOf(ev, l, role, entry, now) {
  if (!entry || !STEWARDED.has(l.kind) || isStaff(role) || isLiveEvent(ev, l.kind)) return null;
  if (!l.career && !(JSON.parse(ev.rules || '{}') || {}).ownStages) return null;
  return entryState(entry, ev, now).status === 'running' ? entry.done : null;
}

async function eventView(env, ev, l, role, me, now, codeOk = false) {
  // a private rally without its code: what it races (it is listed, with a lock), not its results (0043); codeOk: its code
  // came with the request (?code=: what the public API takes), its results show (nothing else of a member's)
  const locked = lockedRally(l, role) && !codeOk;
  if (!canSee(l, role) && !locked && !codeOk) return err('no such event', 404);
  const o = eventOut(ev, await routesRows(env), now);
  const all = (await resultsOf(env, { eventId: ev.id })).get(ev.id) || EMPTY;
  const seen = upToOf(ev, l, role, me && all.entries.find((e) => e.steam_id === me.steam_id), now), res = seen == null ? all : upTo(all, seen);
  const st = standingsOf(ev, res, now);
  if (seen != null) { st.rows = placesUpTo(st.rows, seen); o.upTo = seen; }   // (the page says so)
  const season = ev.season_id && await env.DB.prepare('SELECT * FROM league_seasons WHERE id = ?').bind(ev.season_id).first();
  // kind: league (a championship), event (a rally: its maker stewards it), or h2h / cup (a 1V1's or a cup's match: its
  // page is /1v1 or /cup/<id>, no stewards)
  o.league = { id: l.id, name: l.name, public: !!l.public, banner: bannerUrl(l.id, l.banner), kind: l.kind, hidden: !!l.unlisted };
  if (l.kind === RALLY) {                                // a rally: who made it, its words, and for its maker its invite link
    const owner = await env.DB.prepare('SELECT name FROM players WHERE steam_id = ?').bind(l.owner).first();
    Object.assign(o.league, { owner: (owner || {}).name || 'Driver', ownerId: l.owner, about: l.about,
      code: role === 'owner' ? showCode(l.code) : undefined,
      // (its maker: its Discord posts, as a championship's owner sees them)
      discord: me && me.steam_id === l.owner ? (l.discord ? { set: true, hint: l.discord.slice(-4) } : { set: false }) : undefined,
      siteHook: me && me.steam_id === l.owner ? hookView(l) : undefined });
  }
  if (ev.only_ids) o.only = JSON.parse(ev.only_ids);
  o.season = season ? { id: season.id, name: season.name, ...seasonOut(season), about: describeSeason(seasonOut(season)) } : null;
  o.standings = st.rows;
  o.stageResults = st.stages;
  if (st.shakedown) o.shakedownResults = st.shakedown;   // (its own results: in no total: leagues.js eventStandings)
  // the standings within each class (a multi-class event) and each of the league's divisions
  const divisions = divisionsOf(l);
  o.groups = groupsOf(ev, res, now, standingClasses(ev), divisions).map((g) => ({ kind: g.kind, name: g.name, standings: seen == null ? g.rows : placesUpTo(g.rows, seen) }));
  // a CUSTOM crew event's: each driver's co-driver beside them (the user, 4 Dec 2026: "the codriver should also be listed
  // in the list and in results ... this is a team competition"); a driver alone: codriver null
  const crews = await crewsOfEvent(env, ev.id);
  if (crews) {
    o.crew = true;
    for (const r of [...o.standings, ...o.groups.flatMap((g) => g.standings)]) r.codriver = crews.get(r.steamId) || null;
  }
  const { results: entryDecisions } = await env.DB.prepare(`SELECT d.*, s.name AS by_name, p.name AS driver_name
      FROM league_decisions d LEFT JOIN players s ON s.steam_id = d.by LEFT JOIN players p ON p.steam_id = d.steam_id
     WHERE d.event_id = ? ORDER BY d.created`).bind(ev.id).all();
  o.decisions = decisions(res, o.stages.length, seen == null ? entryDecisions
    : entryDecisions.filter((d) => d.stage_no == null || d.stage_no < seen || d.op === 'cancel' || d.op === 'uncancel'));
  const td = l.kind === 'league' ? await leagueTeamData(env, l, now) : null;
  const mine = me && st.rows.find((r) => r.steamId === me.steam_id);
  // (its season's class lock: the class a driver not in this round yet is locked to)
  if (me && season && !mine) {
    const sr = await seasonRules(env, me.steam_id, [season.id]);
    o.classLock = (sr.locks.get(season.id) || {}).cls;
    o.ratingBar = (sr.bars.has(season.id) && !isLiveEvent(ev, l.kind)) || undefined;       // (its rating limits keep them out)
  }
  // a hidden event (src/hidden.js): its set-up and the results kept from whoever may not see them yet
  const h = activeHide(ev, l.kind, now);
  const who = h && me ? await viewerOf(env, me.steam_id, [ev.id]) : null;
  const v = viewHide(h, { knows: !!who && who.knows.has(ev.id), staff: !!who && who.staff.has(ev.id) });
  maskEvent(o, h, v);
  // when what it hides shows (the page says so: nothing told the drivers when, a UI review, Nov 2026): once it has
  // closed and its grace for late results is over; a cup's match when the cup is over (no time known: null)
  if (h) o.revealsAt = l.kind === 'cup' || l.kind === 'tcup' ? null : ev.closes + LIMITS.graceMs;   // (a team cup's too)
  // its teams: who drove for which, nominations and (a season with a team championship) the team points on it
  if (td) {
    const champ = champOf(season);
    let cells = new Map();
    if (champ && (champ.method === 'drivers' || champ.method === 'season')) {    // (the drivers' championship points on it)
      const so = seasonOut(season);
      const sd = seasonStandings(so, [{ id: ev.id, status: eventStatus(ev, now), rows: st.rows, stages: st.stages }]);
      cells = new Map(sd.map((d) => [d.steamId, d.cells[ev.id] || {}]));
    }
    o.teams = eventTeams(td, ev, season, st.rows, res.entries, cells, me ? me.steam_id : null, isStaff(role), !!(v && v.results), now);
    const teamOf = teamOfEntries(td, res.entries);
    o.teams.entryTeams = Object.fromEntries([...teamOf].filter(([, t]) => t != null));
    tagRows(td, o.standings, teamOf);
    for (const g of o.groups) tagRows(td, g.standings, teamOf);
  }
  // a team match (a team 1V1's, a team cup's: src/teammatch.js): its two teams, their lineups and result as it stands
  if (TEAM_KINDS.includes(l.kind)) {
    const info = await teamMatchInfo(env, ev, l.kind);
    if (info) {
      const lineup = (await lineupsOf(env, [ev.id])).get(ev.id) || new Map();
      o.match = { scoring: info.scoring, about: describeScoring(info.scoring), page: info.page,
        teams: matchOut(st.rows, [info.a, info.b], lineup, info.scoring, !!(v && v.results), await lineupNames(env, lineup)) };
    }
  }
  if (v && v.results) {
    const sid = me ? me.steam_id : null;
    o.standings = maskRows(o.standings, sid);
    o.stageResults = [];
    if (o.shakedownResults) o.shakedownResults = [];
    o.groups = o.groups.map((g) => ({ ...g, standings: maskRows(g.standings, sid) }));
  }
  const holder = !STEWARDED.has(l.kind);               // (a 1V1's or a cup's: no owner or stewards on its page)
  const division = divisions.length && role ? ((await env.DB.prepare('SELECT division FROM league_members WHERE league_id = ? AND steam_id = ?')
    .bind(l.id, me.steam_id).first()) || {}).division || null : null;
  // the drivers' comments on its stages (src/comments.js): all of them for whoever runs it (a championship's owner and
  // admins, a rally's or a cup's maker), else the viewer's own
  const readsAll = !!me && ((l.kind === 'league' && isStaff(role)) || ((l.kind === 'cup' || l.kind === RALLY) && me.steam_id === l.owner));
  // (and, once it has closed, those open to everyone: its driver's choice or its organizer's, #119)
  o.commentsMode = commentMode(l);
  o.comments = await eventComments(env, ev.id, readsAll, me ? me.steam_id : null, o.commentsMode, now >= ev.closes);
  // a season with a team budget (src/teambudget.js): my team's credits for it (the entry fee, the repair minutes)
  if (me && role && budgetOf(season)) {
    const ent = await env.DB.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').bind(ev.id, me.steam_id).first();
    o.budget = await budgetForApp(env, l, ev, ent, me.steam_id, { season, budget: budgetOf(season) });
  }
  if (me) {                                                // a CAREER event's (src/careerhooks.js)
    const ent = await env.DB.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').bind(ev.id, me.steam_id).first();
    const c = (await careerForEvents(env, me.steam_id, [ev], ent ? [ent] : [], now)).get(ev.id);
    if (c) Object.assign(o, c);
  }
  o.me = { signedIn: !!me, member: !!role && (!o.only || o.only.includes(me.steam_id)), owner: role === 'owner' && !holder, role,
    staff: isStaff(role) && !holder, entry: mine || null, division, readsComments: readsAll };
  // a mod's stages or car: who drove other files than most (src/modprints.js), for whoever runs it and judges what that is worth
  if (o.me.staff && !(v && v.results)) {
    const mods = o.stages.map((s, k) => (s.requires || (o.car && o.cars.some((c) => c.requires)) ? k : -1)).filter((k) => k >= 0);
    const f = mods.length ? await eventFiles(env, ev.id, mods) : null;
    if (f) o.modFiles = f;
  }
  // what it was set to hide, for those who can change it or copy it (its edit and copy forms start from it: a copy
  // came up with all three ticked whatever the event hid, and hid a rally whose maker wanted it all shown; Timo,
  // 21 Nov 2026). Its hidden note goes once it has closed; this stays.
  if (o.me.staff || (l.kind === RALLY && me && me.steam_id === l.owner)) {
    const hs = hideOf(ev) || {};
    o.hideSet = { weather: !!hs.weather, times: !!hs.times, stages: !!hs.stages };
  }
  if (locked) {                                          // (its code first: POST /api/events/<id>/join)
    Object.assign(o, { locked: true, drivers: st.rows.length, standings: [], stageResults: [], shakedownResults: undefined, decisions: [], comments: [] });
    o.groups = o.groups.map((g) => ({ ...g, standings: [] }));
  }
  return json(await withTeams(env, o));
}

/** A steward's decision on an entry (the championship's owner and admins, the rally's maker; 24 Nov 2026): body
 *  {steamId, op, reason, stage (1-based), timeMs, penaltyMs}.
 *    reinstate  a DNF taken back: the entry runs again, on from the stage after its last counted one (the app goes on
 *               there, with the car as it finished that one: the entry's damage, client leagues.recover)
 *    retire     the entry ended by the stewards: DNF, the reason shown
 *    time       a stage's time set: the stage after the last counted one (a finish the game lost: the entry moves on,
 *               a DNF on it taken back), or one already counted (corrected; the total follows)
 *  Each is kept in league_decisions and shown with the event's decisions. */
async function stewardEntry(env, ev, b, me, nStages, now) {
  if (b.op === 'cancel' || b.op === 'uncancel') return stewardStage(env, ev, b, me, nStages, now);
  const sid = String(b.steamId || '');
  const entry = await env.DB.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').bind(ev.id, sid).first();
  if (!entry) return err('that driver has not started this event', 404);
  const reason = text(b.reason, LIMITS.reason);
  if (reason.length < 3) return err('give a reason: everyone sees it');
  const log = (op, stage = null, ms = null, pen = null) => env.DB.prepare(`INSERT INTO league_decisions (event_id, steam_id, op,
    stage_no, ms, penalty_ms, reason, by, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(ev.id, sid, op, stage, ms, pen, reason, me.steam_id, now);
  const op = String(b.op || ''), stages = JSON.parse(ev.stages), sd = shakedownOf(stages);
  if (op === 'reinstate') {
    if (entry.status !== 'dnf') return err('that entry is not a DNF', 409);
    const done = nextStage(stages, entry.done), status = statusAt(stages, done);
    await env.DB.batch([...skipStmts(env, ev, sid, entry.done, stages, now),
      env.DB.prepare(`UPDATE league_entries SET status = ?, done = ?, reason = NULL, on_stage = NULL, updated = ?
        WHERE event_id = ? AND steam_id = ?`).bind(status, done, now, ev.id, sid), log('reinstate', entry.done < nStages ? entry.done : null)]);
    return json({ status, done });
  }
  if (op === 'retire') {
    if (entry.status !== 'running') return err(`this entry is ${entry.status}`, 409);
    await env.DB.batch([env.DB.prepare(`UPDATE league_entries SET status = 'dnf', reason = ?, on_stage = NULL, updated = ?
      WHERE event_id = ? AND steam_id = ?`).bind(`retired by the stewards: ${reason}`, now, ev.id, sid), log('retire', entry.done)]);
    return json({ status: 'dnf' });
  }
  if (op === 'time') {
    const no = Math.round(+b.stage) - 1;
    const timeMs = Math.round(+b.timeMs), penMs = Math.round(+b.penaltyMs || 0);
    if (!(no >= 0 && no < nStages)) return err('which stage?');
    if (!(timeMs > 0 && timeMs < 4 * 3600000) || !(penMs >= 0 && penMs < 3600000)) return err('give the stage\'s time (and its penalty in seconds)');
    if (no < sd) return err('the shakedown does not count, so its time cannot be set');
    const had = await env.DB.prepare('SELECT 1 AS x FROM league_stage_times WHERE event_id = ? AND steam_id = ? AND stage_no = ?')
      .bind(ev.id, sid, no).first();
    const total = `(SELECT COALESCE(SUM(time_ms + penalty_ms), 0) FROM league_stage_times WHERE event_id = ?1 AND steam_id = ?2 AND stage_no >= ${sd})`;
    if (had) {                                           // a counted one corrected: the total follows
      await env.DB.batch([
        env.DB.prepare(`UPDATE league_stage_times SET time_ms = ?, penalty_ms = ?, retired = NULL WHERE event_id = ? AND steam_id = ? AND stage_no = ?`)
          .bind(timeMs, penMs, ev.id, sid, no),
        env.DB.prepare(`UPDATE league_entries SET total_ms = ${total}, updated = ?3 WHERE event_id = ?1 AND steam_id = ?2`).bind(ev.id, sid, now),
        log('time', no, timeMs, penMs)]);
      return json({ corrected: true, done: entry.done, status: entry.status });
    }
    if (no !== entry.done) return err(`times go in order: ${ssName(JSON.parse(ev.stages), entry.done)} is this driver's next`, 409);
    if (entry.dsq) return err('disqualified: reinstate the entry first', 409);
    const done = nextStage(stages, entry.done + 1), status = statusAt(stages, done);
    await env.DB.batch([
      env.DB.prepare(`INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created) VALUES (?, ?, ?, ?, ?, ?)`)
        .bind(ev.id, sid, no, timeMs, penMs, now),
      ...skipStmts(env, ev, sid, entry.done + 1, stages, now),
      env.DB.prepare(`UPDATE league_entries SET done = ?3, status = ?4, reason = NULL, on_stage = NULL, total_ms = ${total}, updated = ?5
        WHERE event_id = ?1 AND steam_id = ?2`).bind(ev.id, sid, done, status, now),
      log('time', no, timeMs, penMs)]);
    return json({ done, status });
  }
  if (op === 'replay') {                                // a stage's replay asked of the driver (src/replays.js): their app sends it
    const no = Math.round(+b.stage) - 1;
    if (!(no >= 0 && no < nStages)) return err('which stage?');
    if (no > entry.done) return err(`${ssName(JSON.parse(ev.stages), no)} not driven yet`, 409);
    const open = await env.DB.prepare(`SELECT 1 AS x FROM replay_requests WHERE event_id = ? AND steam_id = ? AND stage_no = ? AND state = 'open'`)
      .bind(ev.id, sid, no).first();
    if (open) return err('already asked: waiting for the driver\'s app', 409);
    const sent = await env.DB.prepare(`SELECT code FROM replay_files WHERE steam_id = ? AND ref = ? ORDER BY created LIMIT 1`)
      .bind(sid, `event:${ev.id}:${no}`).first();
    if (sent) return json({ sent: true, code: sent.code });      // (already here: no need to ask)
    await env.DB.batch([
      env.DB.prepare(`INSERT INTO replay_requests (event_id, stage_no, steam_id, by, reason, created) VALUES (?, ?, ?, ?, ?, ?)`)
        .bind(ev.id, no, sid, me.steam_id, reason, now),
      noticeStmt(env, sid, 'replay', `The stewards of ${ev.name} asked for your ${ssName(JSON.parse(ev.stages), no)} replay (${reason}). ACR DAILY sends it when it runs.`,
        `event:${ev.id}`, now),
      log('replay', no)]);
    return json({ asked: true });
  }
  return err('what should the stewards do? reinstate, retire, time, replay, cancel or uncancel', 400);
}

/** A stage cancelled by the stewards, or counted again (issue #117, lockekazumaru on Discord: the LockeFactory CUP's
 *  last REMIX stage broke and every driver got a DNF). body {op: 'cancel' | 'uncancel', stage (1-based), reason}.
 *    cancel    the stage counts for nobody (leagues.js eventStandings: no times, positions or penalties on it); kept on
 *              the event's stage ({cancelled: {reason, by, at}}). Every entry out on it (a DNF there, not a DSQ) goes on:
 *              a stand-in time row (0 ms, `retired` 'cancelled') and the next stage, or finished on the last. A DNF sent
 *              on it later does the same (the 'dnf' action). Whoever has only cancelled stages left is finished (#126).
 *    uncancel  it counts again; the stand-ins become retired stages (priced by the event's retirement rule, or none),
 *              and whoever was finished without coming to it is back in, with it to drive.
 *  Logged in league_decisions (steam_id '', the stage) and shown with the event's decisions. -> {ok, moved} */
async function stewardStage(env, ev, b, me, nStages, now) {
  const no = Math.round(+b.stage) - 1;
  if (!(no >= 0 && no < nStages)) return err('which stage?');
  const reason = text(b.reason, LIMITS.reason);
  if (reason.length < 3) return err('give a reason: everyone sees it');
  const stages = JSON.parse(ev.stages);
  const cancel = b.op === 'cancel', ss = ssName(stages, no);
  if (stages[no].shakedown) return err('the shakedown is already excluded from the results');
  if (!!stages[no].cancelled === cancel) return err(cancel ? `${ss} is already cancelled` : `${ss} is not cancelled`, 409);
  if (cancel) stages[no].cancelled = { reason, by: me.steam_id, at: now };
  else delete stages[no].cancelled;
  const log = env.DB.prepare(`INSERT INTO league_decisions (event_id, steam_id, op, stage_no, reason, by, created) VALUES (?, '', ?, ?, ?, ?, ?)`)
    .bind(ev.id, b.op, no, reason, me.steam_id, now);
  const put = env.DB.prepare('UPDATE league_events SET stages = ? WHERE id = ?').bind(JSON.stringify(stages), ev.id);
  if (!cancel) {
    const skipped = '(SELECT steam_id FROM league_stage_times WHERE event_id = ?1 AND stage_no = ?2 AND retired = ?3)';
    await env.DB.batch([put, log, env.DB.prepare(`UPDATE league_stage_times SET retired = ? WHERE event_id = ? AND stage_no = ? AND retired = ?`)
      .bind(`${ss} was cancelled, then counted again`, ev.id, no, CANCELLED),
    env.DB.prepare(`UPDATE league_entries SET done = ?2, status = CASE status WHEN 'finished' THEN 'running' ELSE status END, updated = ?4
      WHERE event_id = ?1 AND steam_id IN ${skipped}`).bind(ev.id, no, NOT_NEEDED, now),
    env.DB.prepare(`DELETE FROM league_stage_times WHERE event_id = ?1 AND stage_no >= ?2 AND retired = ?3 AND steam_id IN ${skipped}`)
      .bind(ev.id, no, NOT_NEEDED)]);
    return json({ ok: true, moved: 0 });
  }
  const out = (await env.DB.prepare(`SELECT steam_id FROM league_entries WHERE event_id = ? AND status = 'dnf' AND done = ? AND dsq IS NULL`)
    .bind(ev.id, no).all()).results;
  // whoever has only cancelled stages left now: finished (issue #126)
  const last = stages.findIndex((_, k) => nextStage(stages, k) === stages.length);
  const over = last < 0 ? [] : (await env.DB.prepare(`SELECT steam_id, done FROM league_entries WHERE event_id = ? AND status = 'running'
    AND done >= ? AND done < ? AND dsq IS NULL`).bind(ev.id, last, nStages).all()).results;
  await env.DB.batch([put, log, ...out.flatMap((e) => moveOnStmts(env, ev, e.steam_id, no, stages, now)),
    ...over.flatMap((e) => [...skipStmts(env, ev, e.steam_id, e.done, stages, now),
      env.DB.prepare(`UPDATE league_entries SET done = ?, status = 'finished', on_stage = NULL, updated = ? WHERE event_id = ? AND steam_id = ?`)
        .bind(nStages, now, ev.id, e.steam_id)])]);
  return json({ ok: true, moved: out.length + over.length });
}

const CANCELLED = 'cancelled';                       // (league_stage_times.retired: a stand-in on a cancelled stage)
const NOT_NEEDED = 'cancelled, not driven';          // (the same, on a stage the entry never came to: nothing was left to drive)
/** Where an entry with `done` stages done goes on: that stage, or the event's end when every stage left is cancelled
 *  (issue #126: they count for nobody, so nobody has to drive them). A cancelled stage with one to drive after it is
 *  still the entry's next: the game's rally can't skip it. (A shakedown before nothing but cancelled stages: the same.) */
export const nextStage = (stages, done) => (stages.slice(done).every((s) => s && (s.cancelled || s.shakedown)) ? stages.length : done);
const statusAt = (stages, done) => (done >= stages.length ? 'finished' : 'running');
/** The stand-ins of an entry finished by nextStage: its stages from `done` on. */
const skipStmts = (env, ev, sid, done, stages, now) => Array.from({ length: nextStage(stages, done) - done }, (_, i) =>
  env.DB.prepare(`INSERT OR IGNORE INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created, retired)
    VALUES (?, ?, ?, 0, 0, ?, ?)`).bind(ev.id, sid, done + i, now, NOT_NEEDED));
/** An entry past a stage `no` that counts for nobody (cancelled, or the shakedown: why): its stand-in row, the next stage (or finished). */
const moveOnStmts = (env, ev, sid, no, stages, now, why = CANCELLED) => {
  const done = nextStage(stages, no + 1);
  return [
    env.DB.prepare(`INSERT OR IGNORE INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created, retired)
      VALUES (?, ?, ?, 0, 0, ?, ?)`).bind(ev.id, sid, no, now, why),
    ...skipStmts(env, ev, sid, no + 1, stages, now),
    env.DB.prepare(`UPDATE league_entries SET done = ?, status = ?, reason = NULL, on_stage = NULL, updated = ?
      WHERE event_id = ? AND steam_id = ?`).bind(done, statusAt(stages, done), now, ev.id, sid)];
};
const movedOn = (stages, no) => { const done = nextStage(stages, no + 1); return { done, status: statusAt(stages, done), cancelled: true }; };

/** An entry whose shakedown ended without a finish (retired, or driven without the app): on to SS1. */
async function shakedownOver(env, ev, sid, stages, now) {
  await env.DB.batch(moveOnStmts(env, ev, sid, 0, stages, now, 'shakedown'));
  const { done, status } = movedOn(stages, 0);
  return json({ done, status, shakedown: true });
}

/** A stage's time from the driver's replay (src/replays.js: a clean one, the DNF on that stage taken back): as the
 *  stewards' "time", logged as the replay check's. -> {ok, done, status} or {error}. */
export async function replayStageTime(env, eventId, steamId, no, timeMs, penaltyMs, reason, now = Date.now(), damage = null) {
  const ev = await env.DB.prepare('SELECT * FROM league_events WHERE id = ?').bind(eventId).first();
  if (!ev) return { error: 'no such event' };
  const res = await stewardEntry(env, ev, { steamId, op: 'time', stage: no + 1, timeMs, penaltyMs, reason },
    { steam_id: 'replay' }, JSON.parse(ev.stages).length, now);
  const out = await res.json().catch(() => ({}));
  if (!res.ok) return { error: out.error || 'not set' };
  // the car as it crossed that finish line (the replay's, read there by the app), else the one the DNF carried: the
  // rally goes on from the next stage with it (client leagues.recover; a leg in a new place: drive.lua)
  const dmg = carDamage(damage, no);
  if (dmg) await env.DB.prepare('UPDATE league_entries SET damage = ? WHERE event_id = ? AND steam_id = ?').bind(dmg, eventId, steamId).run();
  return { ok: true, ...out };
}

/** A league's (or a rally's holder's) own Discord posts: {webhook} sets a channel's webhook, {test} sends a test
 *  message, {remove} stops them. */
async function discordSetting(env, l, b, now, site, fetchFn) {
  if (b.remove) {
    await env.DB.prepare('UPDATE leagues SET discord = NULL WHERE id = ?').bind(l.id).run();
    return json({ discord: { set: false } });
  }
  if (b.test) {
    const hook = l.discord && hookOf(env, l.discord, fetchFn);
    if (!hook) return err('no Discord webhook set', 409);
    const r = await hook.post(testMessage(l, site, l.kind === RALLY));
    return r.ok ? json({ sent: true }) : err(`Discord answered ${r.status || 'nothing'}: check the webhook (Channel settings › Integrations)`, 502);
  }
  const hookUrl = String(b.webhook || '').trim();
  if (!hookOf(env, hookUrl, fetchFn)) return err('paste the webhook\'s address: https://discord.com/api/webhooks/…');
  // events already over aren't announced: the posts start from now on
  await env.DB.batch([env.DB.prepare('UPDATE leagues SET discord = ? WHERE id = ?').bind(hookUrl, l.id),
    env.DB.prepare(`UPDATE league_events SET posted_open = COALESCE(posted_open, ?1), posted_24h = COALESCE(posted_24h, ?1),
      posted_results = COALESCE(posted_results, ?1) WHERE league_id = ?2 AND closes + ?3 <= ?1`).bind(now, l.id, LIMITS.graceMs)]);
  return json({ discord: { set: true, hint: hookUrl.slice(-4) } });
}

/** Who reads the drivers' stage comments once an event has closed: {mode: 'driver' | 'open' | 'private'}. */
async function commentsSetting(env, l, b) {
  if (!COMMENT_MODES.includes(b.mode)) return err(`mode: ${COMMENT_MODES.join(', ')}`);
  await env.DB.prepare('UPDATE leagues SET comments = ? WHERE id = ?').bind(b.mode, l.id).run();
  return json({ comments: b.mode });
}

/** One message from an event's organizers to its drivers (issue #132): who gets it, as SQL. 'all': the championship's members and whoever
 *  started; 'waiting': of those, who hasn't started; 'running': started, not finished. */
const ANNOUNCE = { maxLen: 240, everyMs: 3600000, groups: {
  all: 'SELECT steam_id FROM league_members WHERE league_id = ?1 UNION SELECT steam_id FROM league_entries WHERE event_id = ?2',
  waiting: 'SELECT steam_id FROM league_members WHERE league_id = ?1 EXCEPT SELECT steam_id FROM league_entries WHERE event_id = ?2',
  running: "SELECT steam_id FROM league_entries WHERE ?1 = ?1 AND event_id = ?2 AND status = 'running'" } };
/** (never the sender, nor somebody who blocks them) */
const announceTo = (g) => `FROM (${ANNOUNCE.groups[g]}) g JOIN players p ON p.steam_id = g.steam_id AND p.banned = 0 WHERE g.steam_id != ?3
  AND NOT EXISTS (SELECT 1 FROM blocks b WHERE b.steam_id = g.steam_id AND b.blocked = ?3)`;

/** {} -> {counts, wait}: how many each group is, and when the next may be sent; {to, body} -> {sent}. A notice in each one's inbox, with
 *  who it is from; one an hour an event, kept in league_decisions (op 'announce', not on the event's page). */
async function announce(env, ev, l, b, me, now) {
  const last = await env.DB.prepare("SELECT MAX(created) AS at FROM league_decisions WHERE event_id = ? AND op = 'announce'").bind(ev.id).first();
  const wait = Math.max(0, ((last && last.at) || 0) + ANNOUNCE.everyMs - now);
  if (b.to == null) {
    const n = await env.DB.batch(Object.keys(ANNOUNCE.groups).map((g) => env.DB.prepare(`SELECT COUNT(*) AS n ${announceTo(g)}`).bind(l.id, ev.id, me.steam_id)));
    return json({ counts: Object.fromEntries(Object.keys(ANNOUNCE.groups).map((g, i) => [g, n[i].results[0].n])), wait, maxLen: ANNOUNCE.maxLen });
  }
  if (!Object.hasOwn(ANNOUNCE.groups, b.to)) return err('pick who it is for');
  const body = text(b.body, ANNOUNCE.maxLen + 1);
  if (!body) return err('write something');
  if (body.length > ANNOUNCE.maxLen) return err(`${ANNOUNCE.maxLen} characters at most`);
  if (badWord(body)) return err('please keep it clean');
  if (wait) return err(`one message an hour for an event: again in ${Math.ceil(wait / 60000)} min`, 429);
  const words = text(`${me.name} · ${ev.name}: ${body}`, 400);
  const [sent] = await env.DB.batch([
    env.DB.prepare(`INSERT INTO messages (to_id, from_id, kind, body, ref, created) SELECT g.steam_id, NULL, 'event', ?4, ?5, ?6 ${announceTo(b.to)}`)
      .bind(l.id, ev.id, me.steam_id, words, `event:${ev.id}`, now),
    env.DB.prepare("INSERT INTO league_decisions (event_id, steam_id, op, reason, by, created) VALUES (?, '', 'announce', ?, ?, ?)")
      .bind(ev.id, `${b.to}: ${body}`, me.steam_id, now),
  ]);
  return json({ sent: sent.meta.changes });
}

async function eventAction(env, ev, l, role, me, action, req, now, site, fetchFn = fetch) {
  const staff = isStaff(role);
  const b = await readBody(req) || {};
  const evStages = JSON.parse(ev.stages), nStages = evStages.length;
  const sd = shakedownOf(evStages), ss = (k) => ssName(evStages, k);
  // a rally's own Discord posts (testers, 29 Nov 2026: "posts the standings at the end of a rally, like the
  // championships'"): its maker pastes a channel's webhook, kept on its holder as a league's; leagueDiscordTick posts
  // its opening, the day before it closes and its results, as for a championship's events
  if (action === 'discord') {
    if (l.kind !== RALLY || l.owner !== me.steam_id) return err('only the rally\'s maker can do that', 403);
    return discordSetting(env, l, b, now, site, fetchFn);
  }
  if (action === 'comments') {                          // who reads its drivers' comments, once it has closed
    if (l.kind !== RALLY || l.owner !== me.steam_id) return err('only the rally\'s maker can do that', 403);
    return commentsSetting(env, l, b);
  }
  if (action === 'sitehook') {                          // a rally's results sent to its maker's website
    if (l.kind !== RALLY || l.owner !== me.steam_id) return err('only the rally\'s maker can do that', 403);
    const [status, body] = await siteHookSetting(env, l, b, now, site, fetchFn);
    return json(body, status);
  }
  // a head-to-head's or a cup's match: no stewards (its maker is one of its drivers); only its two drivers drive it
  if (!STEWARDED.has(l.kind) && ['edit', 'delete', 'penalty', 'dsq', 'steward', 'announce'].includes(action)) return err('a match has no stewards', 403);
  if (ev.only_ids && !JSON.parse(ev.only_ids).includes(me.steam_id)) {
    if (TEAM_KINDS.includes(l.kind)) return err('only the drivers in its teams\' lineups drive this match', 403);
    return err('this match is for its two drivers', 403);
  }
  const ta = await eventTeamAction(env, ev, l, me, action, b, now, { json, err, staff });   // its teams (src/leagueteams.js)
  if (ta) return ta;
  if (['edit', 'delete', 'penalty', 'dsq', 'steward', 'announce'].includes(action) && !staff) return err('only the league\'s owner and admins can do that', 403);
  if (action === 'announce') return announce(env, ev, l, b, me, now);
  if (action === 'steward') return stewardEntry(env, ev, b, me, nStages, now);
  if (action === 'delete') {
    await dropEventFiles(env, { eventId: ev.id });
    await env.DB.batch([env.DB.prepare('DELETE FROM league_stage_times WHERE event_id = ?').bind(ev.id),
      env.DB.prepare('DELETE FROM league_entries WHERE event_id = ?').bind(ev.id),
      env.DB.prepare('DELETE FROM league_penalties WHERE event_id = ?').bind(ev.id),
      env.DB.prepare('DELETE FROM league_nominations WHERE event_id = ?').bind(ev.id),
      env.DB.prepare('DELETE FROM league_budget WHERE event_id = ?').bind(ev.id),   // (its entries and repairs paid back)
      env.DB.prepare('DELETE FROM league_events WHERE id = ?').bind(ev.id),
      ...(l.kind === RALLY ? [env.DB.prepare('DELETE FROM league_members WHERE league_id = ?').bind(l.id),   // (a rally: its holder too)
        env.DB.prepare('DELETE FROM league_bans WHERE league_id = ?').bind(l.id),
        env.DB.prepare('DELETE FROM leagues WHERE id = ?').bind(l.id)] : [])]);
    return json({ deleted: true });
  }
  if (action === 'edit') {
    // a rally: no season; its words and who can join on its holder, whose name follows the event's (its invite page)
    // (written once the edit has passed its checks: a refused one changes nothing)
    const rallySync = async () => {
      if (l.kind !== RALLY) return;
      const hidden = b.hidden == null ? !!l.unlisted : !!b.hidden;     // (0058: hidden is private too)
      const pub = hidden ? 0 : b.public == null ? l.public : (b.public ? 1 : 0);
      await env.DB.prepare('UPDATE leagues SET name = (SELECT name FROM league_events WHERE id = ?), about = ?, public = ?, unlisted = ? WHERE id = ?')
        .bind(ev.id, b.about == null ? l.about : text(b.about, LIMITS.about), pub, hidden ? 1 : 0, l.id).run();
    };
    if (l.kind === RALLY) delete b.seasonId;
    let seasonId = ev.season_id;
    if ('seasonId' in b) {                               // the season can change at any time (the standings follow)
      const se = await seasonFor(env, l, b.seasonId, now);
      if (se.error) return err(se.error);
      seasonId = se.id;
    }
    const started = await env.DB.prepare('SELECT COUNT(*) AS n FROM league_entries WHERE event_id = ?').bind(ev.id).first();
    if (started.n) {                                     // once someone has started: only the name, the season and a later close
      const name = text(b.name == null ? ev.name : b.name, LIMITS.name);
      const closes = b.closes == null ? ev.closes : Math.round(+b.closes);
      if (name.length < 3) return err('give the event a name (3 to 60 characters)');
      if (!(closes >= ev.closes) || closes - ev.opens > LIMITS.windowDays * 86400000) {
        return err('drivers have started it: only its name and season can change, and it can only close later');
      }
      const odd = seasonId === ev.season_id ? null : await classesBar(env, seasonId, [ev], { except: ev.id });
      if (odd) return err(odd.error, 409);
      // ... and what it hides may be shown now (never more hidden: some have driven it knowing less was), so a
      // maker who hid it by mistake can show it (Timo, 21 Nov 2026)
      let hide = hideOf(ev);
      if ('hide' in b && b.hide && typeof b.hide === 'object' && hide) {
        const keep = {};
        for (const k of ['weather', 'times', 'stages']) keep[k] = !!hide[k] && b.hide[k] !== false;
        hide = keep.weather || keep.times || keep.stages ? keep : null;
      }
      await env.DB.prepare('UPDATE league_events SET name = ?, closes = ?, season_id = ?, hide = ? WHERE id = ?')
        .bind(name, closes, seasonId, hide ? JSON.stringify(hide) : null, ev.id).run();
      await rallySync();
      return json({ ok: true, limited: true });
    }
    const c = await checkForm(env, b, now, { shakedown: true, roads: true });
    if (c.error) return err(c.error);
    const v = c.value;
    const odd = await classesBar(env, seasonId, [v], { except: ev.id });
    if (odd) return err(odd.error, 409);
    const hide = 'hide' in b ? v.hide : hideOf(ev);     // (left out of the form: as it was)
    await env.DB.prepare(`UPDATE league_events SET name = ?, rally = ?, car = ?, car_class = ?, car_classes = ?, rules = ?, stages = ?,
      opens = ?, closes = ?, season_id = ?, hide = ?, cars = ?, one_table = ? WHERE id = ?`).bind(v.name, v.rally, v.car, v.car_class, v.car_classes ? JSON.stringify(v.car_classes) : null,
      JSON.stringify(v.rules), JSON.stringify(v.stages), v.opens, v.closes, seasonId, hide ? JSON.stringify(hide) : null,
      v.cars ? JSON.stringify(v.cars) : null, v.one_table || 0, ev.id).run();
    await rallySync();
    return json({ ok: true });
  }
  if (action === 'penalty') {                             // a steward's time penalty, or {remove: id} to take one back
    if (b.remove != null) {
      const r = await env.DB.prepare('DELETE FROM league_penalties WHERE id = ? AND event_id = ?').bind(Math.round(+b.remove), ev.id).run();
      return r.meta.changes ? json({ removed: true }) : err('no such penalty', 404);
    }
    const entry = await env.DB.prepare('SELECT 1 AS x FROM league_entries WHERE event_id = ? AND steam_id = ?').bind(ev.id, String(b.steamId || '')).first();
    if (!entry) return err('that driver has not started this event', 404);
    const c = checkPenalty(b, nStages);
    if (c.error) return err(c.error);
    if (c.value.stage != null && c.value.stage < sd) return err('the shakedown does not count, so penalties are not possible');
    const r = await env.DB.prepare(`INSERT INTO league_penalties (event_id, steam_id, stage_no, ms, reason, by, created)
      VALUES (?, ?, ?, ?, ?, ?, ?)`).bind(ev.id, String(b.steamId), c.value.stage, c.value.ms, c.value.reason, me.steam_id, now).run();
    return json({ id: r.meta.last_row_id });
  }
  if (action === 'dsq') {                                 // disqualify an entry, or {remove: true} to reinstate it
    const sid = String(b.steamId || '');
    const reason = b.remove ? null : text(b.reason, LIMITS.reason);
    if (!b.remove && reason.length < 3) return err('give a reason: everyone sees it');
    const r = await env.DB.prepare('UPDATE league_entries SET dsq = ?, dsq_by = ?, dsq_at = ? WHERE event_id = ? AND steam_id = ?')
      .bind(reason, b.remove ? null : me.steam_id, b.remove ? null : now, ev.id, sid).run();
    return r.meta.changes ? json({ dsq: reason }) : err('that driver has not started this event', 404);
  }

  if (action === 'join') {                                // a private rally's code (its password, 0043): its driver is in
    if (l.kind !== RALLY) return err('not found', 404);
    if (role || l.public) return json({ joined: true, eventId: ev.id });   // (a public one: joined by driving it)
    if (normCode(b.code) !== l.code) return err('wrong code', 403);
    const r = await addMember(env, l.id, me.steam_id, now);
    return r.ok ? json({ joined: true, eventId: ev.id }) : r;
  }
  const publicRally = !role && l.kind === RALLY && !!l.public;   // (every app lists it: joined by driving it)
  if (lockedRally(l, role)) return err('enter the rally\'s code first', 403);
  if (!role && !publicRally) return err('join the league first', 403);

  // the app: a driver's run through the event
  const v = appVersion(req);
  const min = env.LEAGUES_MIN_APP || '0.0.5';
  if (!v || older(v, min)) return err(`leagues need ACR Daily ${min} or newer`, 426);
  if (publicRally) {
    // a public rally is joined by starting it, from an app that may: nothing else makes anyone a member (a hidden one's
    // set-up, DRIVE's 'reveal', is given before it); a call that fails after this joins nobody
    // (joined at the entry's INSERT below, once the start has passed every check: a refused one joins nobody)
    if (action !== 'start' && action !== 'reveal' && action !== 'ignored') return err('join the league first', 403);
  }
  if (action === 'ignored') return ignoredRun(env, ev, me.steam_id, b, v, nStages, now);
  const entry = await env.DB.prepare('SELECT * FROM league_entries WHERE event_id = ? AND steam_id = ?').bind(ev.id, me.steam_id).first();
  if ((action === 'start' || action === 'begin' || action === 'reveal') && !canLegs(req) && needsLegs(JSON.parse(ev.stages))) {
    return err(`this rally has more days than the game takes at once (${LEG.days}): it is driven in legs, which needs a newer ACR Daily`, 426);
  }
  // a stage on a COMMUNITY track (leagues.js COMMUNITY_EVENT_GROUPS): an app that asks for it first and sets its Rally
  // Weekend up (an older one would hand the game a stage it may not have). Each track's own first app (eventAppOf: the
  // overtake.gg ones need the app whose stage list gives them a Rally Weekend, 14 Dec 2026), the newest of the rally's.
  // (an app as new as every track's needs: not looked up)
  if ((action === 'start' || action === 'begin' || action === 'reveal') && older(v, COMMUNITY_EVENTS_NEWEST)) {
    const need = communityAppFor(JSON.parse(ev.stages).map((s) => s.track), await routesRows(env));
    if (need && older(v, need)) return err(`this rally has stages on COMMUNITY tracks: it needs ACR Daily ${need} or newer`, 426);
    if ((ev.car ? [ev.car] : eventCars(ev) || []).some(modCar) && older(v, MODS_APP)) return err(`this rally is in a car mod: it needs ACR Daily ${MODS_APP} or newer`, 426);
  }
  const hide = activeHide(ev, l.kind, now);
  if (hide && older(v, hiddenMinApp(env))) return err(`this event's details are hidden: it needs ACR Daily ${hiddenMinApp(env)} or newer`, 426);
  const evRules = JSON.parse(ev.rules || '{}') || {};
  if (evRules.camera === 'cockpit' && (action === 'start' || action === 'begin' || action === 'stage' || action === 'reveal')) {
    // (an older app can't check the camera, and its stages would be refused at the finish: kept out at the start)
    if (older(v, cockpitMinApp(env))) {
      return err(`this event requires cockpit camera: it needs ACR Daily ${cockpitMinApp(env)} or newer`, 426);
    }
  }
  // a shakedown before SS1 (leagues.js shakedownOf): an app that knows it is one (an older one would end the rally on it)
  if (sd && (action === 'start' || action === 'begin' || action === 'reveal' || action === 'skip') && older(v, shakedownMinApp(env))) {
    return err(`this event has a shakedown: it needs ACR Daily ${shakedownMinApp(env)} or newer`, 426);
  }
  // the road at a stage's start (conditions.js ROADS): an older app would set up, and check for, the weather's own
  if ((action === 'start' || action === 'begin' || action === 'reveal' || action === 'skip') && older(v, roadMinApp(env)) && JSON.parse(ev.stages).some((s) => s.road)) {
    return err(`this event sets the road at the start: it needs ACR Daily ${roadMinApp(env)} or newer`, 426);
  }
  if (action === 'reveal') {                              // DRIVE on a hidden event: its set-up, to set the rally up (src/hidden.js)
    if (now < ev.opens) return err('the event is not open yet', 409);
    if (now >= ev.closes && !entry) return err('the event is closed', 409);
    await env.DB.prepare('INSERT OR IGNORE INTO event_reveals (event_id, steam_id, at) VALUES (?, ?, ?)').bind(ev.id, me.steam_id, now).run();
    const o = maskEvent(eventOut(ev, await routesRows(env), now), hide, null);
    o.kind = l.kind;
    return json(entry ? o : narrowCars(o, (await classLocks(env, me.steam_id, [ev.season_id])).get(ev.season_id)));
  }
  // Each stage's first start counts, as a daily's: a stage started a second time without finishing it (the app
  // closed during it, then the stage driven again) ends the entry. The app (from 0.0.28) sends when the start was
  // (b.at, ms): that same start sent again (a retry after the server had it; two copies of the app open) is no second
  // start. Without it (an older app) every repeat is one.
  const at = Number.isFinite(+b.at) && +b.at > 0 ? Math.round(+b.at) : null;
  const same = (e) => at !== null && e.stage_at === at;
  // (a ranked rally, src/liverallies.js: the start on the driver's queue row too, its turn judges it. A championship's live round as well: isLiveEvent)
  const queued = (no) => (isLiveEvent(ev, l.kind) ? liveStart(env, ev, me.steam_id, no, b, now) : null);
  // the same start sent again: what the first try left out is written now (its answer, or a part of it, was lost)
  const sameAgain = async (no, more = {}) => {
    const q = queued(no);
    if (q) await env.DB.batch(q.stmts);
    return json({ ...more, status: 'running', ...(q ? { slot: q.slot } : {}) });
  };
  const again = async (no) => {
    // (the shakedown again, after a crash of the game or the app: practice, it may be started again)
    if (no < sd) {
      await env.DB.prepare('UPDATE league_entries SET stage_at = ?, updated = ? WHERE event_id = ? AND steam_id = ?')
        .bind(at, now, ev.id, me.steam_id).run();
      return json({ started: true, car: entry.car, status: 'running' });
    }
    const reason = `${ss(no)} started again`;
    await env.DB.prepare('UPDATE league_entries SET status = \'dnf\', reason = ?, updated = ? WHERE event_id = ? AND steam_id = ?')
      .bind(reason, now, ev.id, me.steam_id).run();
    return json({ status: 'dnf', reason });
  };
  if (action === 'start') {                               // SS1 started: the entry
    if (now < ev.opens) return err('the event is not open yet', 409);
    if (now >= ev.closes) return err('the event is closed', 409);
    if (entry && entry.dsq) return json({ status: 'dsq', reason: entry.dsq });
    if (entry && entry.status === 'running' && entry.done === 0 && entry.on_stage === 0) {
      return same(entry) ? sameAgain(0, { started: true, car: entry.car }) : again(0);
    }
    // (a live rally: "did not start" written while this start, made in time, was on its way: that entry gives way to it)
    const inTime = entry && isLiveEvent(ev, l.kind) && entry.status === 'dnf' && entry.reason === 'did not start' && entry.done === 0
      && !(await liveRefused(env, ev, me.steam_id, b, now));
    if (entry && !inTime) return json({ error: 'already started: the first start counts', entry: { status: entry.status, done: entry.done } }, 409);
    const car = anyCar(ev.car && modCar(ev.car) ? ev.car : b.car) || CARS.find((c) => c.id === b.car);
    if (!carFits(ev, car)) return err('not a car of this event', 422);
    const other = await classBar(env, ev, me.steam_id, car.name);   // (the season's class lock; no entry made: the app says why, as for a team budget)
    if (other) return json({ status: 'dnf', reason: other.error, budget: true });
    // (its rating limits. Not a live round's: looked at as the driver signed up, and a rating that moved since doesn't keep them out)
    const rated = isLiveEvent(ev, l.kind) ? null : await ratingBar(env, ev.season_id, me.steam_id);
    if (rated) return json({ status: 'dnf', reason: apiMessage(pickLang(req), rated.error), budget: true });
    if (isLiveEvent(ev, l.kind)) {                      // a live rally: out of it for missing SS1's start too often
      const why = await liveRefused(env, ev, me.steam_id, b, now);
      if (why) return json({ status: 'dnf', reason: why });
    }
    if (publicRally) {                                   // a public rally: its driver joins it now, the start in order
      const r = await addMember(env, l.id, me.steam_id, now);
      if (!r.ok) return r;
    }
    // a CAREER round or side event (src/careerhooks.js): the entry, crew, insurance and rent
    // paid from the driver's money (a team's budget first), or no start (no entry made: budget, as a team's).
    // On a shakedown only the checks: it is free, the career's own start is SS1's ('begin' below)
    const cs = await (sd ? careerShakedown : careerStart)(env, ev, me.steam_id, car, now);
    if (cs && cs.refuse) return json({ status: 'dnf', reason: cs.refuse, budget: true });
    // a season with a team budget (src/teambudget.js): the car's entry paid from its team's credits, or no start (no
    // entry made: the driver may start again once the team has the credits, a grant from the staff)
    const eb = await eventBudget(env, ev, l);
    let fee = [], paid = '';
    if (eb) {
      const teamId = await teamIdOf(env, l, me.steam_id);
      const why = refusal(teamId, teamId != null ? await teamBalance(env, eb.season, eb.budget, teamId) : 0, eb.budget);
      if (why) return json({ status: 'dnf', reason: why, budget: true });
      fee = [entryFeeStmt(env, eb.season, eb.budget, teamId, ev, me.steam_id, now)];
      paid = ` WHERE ${PAID_SQL}`;
    }
    // the entry, and the team its driver drives it for (a league with teams: src/leagueteams.js)
    const q = queued(0);
    await env.DB.batch([...fee, ...(inTime ? [env.DB.prepare(`DELETE FROM league_entries WHERE event_id = ? AND steam_id = ? AND status = 'dnf'
      AND reason = 'did not start' AND done = 0`).bind(ev.id, me.steam_id)] : []),
      env.DB.prepare(`INSERT OR IGNORE INTO league_entries (event_id, steam_id, car, status, done, on_stage, total_ms, started, updated,
      app_version, stage_at) SELECT ?, ?, ?, 'running', 0, 0, 0, ?, ?, ?, ?${paid}`).bind(ev.id, me.steam_id, car.name, now, now, v, at,
        ...(paid ? [ev.id, me.steam_id] : [])),
      ...entryTeamStmts(env, l, ev.id, me.steam_id, now), ...(q && !eb ? q.stmts : [])]);
    if (eb) {                                            // (the last credits taken by a team-mate starting at the same moment)
      const made = await env.DB.prepare('SELECT 1 AS x FROM league_entries WHERE event_id = ? AND steam_id = ?').bind(ev.id, me.steam_id).first();
      if (!made) return json({ status: 'dnf', reason: 'your team can\'t pay another car\'s entry', budget: true });
      if (q) await env.DB.batch(q.stmts);                // (only once the entry is paid and made)
    }
    return json({ started: true, car: car.name, status: 'running', ...(q ? { slot: q.slot } : {}) });
  }
  // the shakedown skipped (the user, 26 Dec 2026: "you can skip or take part and retire"): on to SS1, whether it was
  // started or not. Not in a live rally: its drivers go one at a time, in turn
  if (action === 'skip') {
    if (!sd) return err('this event has no shakedown', 409);
    if (isLiveEvent(ev, l.kind)) return err('a live rally\'s shakedown can\'t be skipped', 409);
    if (now < ev.opens) return err('the event is not open yet', 409);
    if (now >= ev.closes) return err('the event is closed', 409);
    if (entry) {
      if (entry.dsq || entry.status !== 'running') return err(`this entry is ${entry.dsq ? 'disqualified' : entry.status}`, 409);
      return entry.done >= sd ? json({ done: entry.done, status: entry.status, shakedown: true }) : shakedownOver(env, ev, me.steam_id, evStages, now);
    }
    const car = anyCar(ev.car && modCar(ev.car) ? ev.car : b.car) || CARS.find((c) => c.id === b.car);
    if (!carFits(ev, car)) return err('not a car of this event', 422);
    const other = await classBar(env, ev, me.steam_id, car.name);
    const barred = other || await ratingBar(env, ev.season_id, me.steam_id);
    if (barred) return err(barred.error, 409);
    if (publicRally) {
      const r = await addMember(env, l.id, me.steam_id, now);
      if (!r.ok) return r;
    }
    const cs = await careerShakedown(env, ev, me.steam_id, car, now);
    if (cs && cs.refuse) return err(cs.refuse, 409);
    // (a team budget's entry is paid as the entry is made: its shakedown is driven, or retired from, not skipped before it)
    if (await eventBudget(env, ev, l)) return err('start the shakedown first: your team pays the entry then. You can retire on it', 409);
    await env.DB.batch([env.DB.prepare(`INSERT OR IGNORE INTO league_entries (event_id, steam_id, car, status, done, on_stage, total_ms, started, updated,
      app_version) VALUES (?, ?, ?, 'running', 0, NULL, 0, ?, ?, ?)`).bind(ev.id, me.steam_id, car.name, now, now, v),
      ...entryTeamStmts(env, l, ev.id, me.steam_id, now), ...moveOnStmts(env, ev, me.steam_id, 0, evStages, now, 'shakedown')]);
    const { done, status } = movedOn(evStages, 0);
    return json({ done, status, shakedown: true, car: car.name });
  }
  // the shakedown driven again, before SS1 is started (rules.shakedownAgain, issue #199): the entry back before it, its last run gone.
  // It counted for nothing, so nothing else changes. Not in a live rally: its drivers go in turn
  if (action === 'again') {
    if (!sd || isLiveEvent(ev, l.kind) || evRules.shakedownAgain !== true) return err('this event\'s shakedown is driven once', 409);
    if (now >= ev.closes) return err('the event is closed', 409);
    if (!entry) return err('not started', 409);
    if (entry.dsq || entry.status !== 'running') return err(`this entry is ${entry.dsq ? 'disqualified' : entry.status}`, 409);
    if (entry.done < sd) return json({ done: entry.done, status: 'running', shakedown: true });   // (sent twice, or not driven yet)
    // (one batch, and only while SS1 isn't started: a start arriving at the same moment wins)
    const [up] = await env.DB.batch([
      env.DB.prepare(`UPDATE league_entries SET done = 0, on_stage = NULL, stage_at = NULL, updated = ? WHERE event_id = ? AND steam_id = ?
        AND status = 'running' AND done = ? AND on_stage IS NULL`).bind(now, ev.id, me.steam_id, sd),
      env.DB.prepare(`DELETE FROM league_stage_times WHERE event_id = ?1 AND steam_id = ?2 AND stage_no < ?3
        AND EXISTS (SELECT 1 FROM league_entries WHERE event_id = ?1 AND steam_id = ?2 AND done = 0)`).bind(ev.id, me.steam_id, sd)]);
    if (!up.meta.changes) return err('SS1 is started: the shakedown is over', 409);
    return json({ done: 0, status: 'running', shakedown: true });
  }
  if (!entry) return err('not started', 409);
  if (action === 'live') {                                // where the driver is on the stage, every few seconds (followed live)
    const no2 = Math.round(+b.no), state = ['live', 'finished', 'dnf'].includes(b.state) ? b.state : 'live';
    if (!(no2 >= 0 && no2 < nStages)) return err('which stage?');
    if (entry.dsq || now > ev.closes + LIMITS.graceMs) return json({ shown: false });
    await env.DB.prepare(`INSERT INTO event_live (event_id, steam_id, stage_no, x, z, progress, total_ms, state, updated)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ${EVENT_LIVE_SET}`).bind(ev.id, me.steam_id, no2, ...carAt(b), state, now).run();
    if (b.wreck) await careerWreck(env, ev, me.steam_id, b.wreck);   // (a career car on the stage: its worst so far)
    return json({ shown: true });
  }
  if (entry.dsq && action !== 'dnf') return action === 'begin' ? json({ status: 'dsq', reason: entry.dsq })
    : err(`disqualified by the stewards: ${entry.dsq}`, 409);
  if (action === 'begin') {                               // a later stage started (or SS1 again)
    const no2 = Math.round(+b.no);
    // a live rally: a stage started in time whose start reached the server only after it had taken the driver out of
    // its queue (the DNF undone, src/liverallies.js)
    if (isLiveEvent(ev, l.kind) && entry.status === 'dnf' && await liveRevived(env, ev, entry, no2, b, now)) entry.status = 'running';
    if (entry.status !== 'running') return json({ status: entry.status, reason: entry.reason || '' });
    if (no2 !== entry.done) return err(`expected ${ss(entry.done)}`, 409);
    if (entry.on_stage === no2) return same(entry) ? sameAgain(no2) : again(no2);
    // SS1 after a shakedown: the rally starts here. A CAREER round's own start (its car, the free patch-up, its goals:
    // src/careerhooks.js), in the career car as it is now, or no start (the entry stays before SS1)
    if (sd && no2 === sd) {
      // (when it was started: a start sent late counts. Never later than now: a PC a day ahead had SS1 refused in an open
      // rally, and every stage after it, 27 Dec 2026)
      if (Math.min(at ?? now, now) >= ev.closes) return err('the event is closed', 409);
      const car = carByName(b.car) || carByName(entry.car);
      const cs = await careerStart(env, ev, me.steam_id, car, now);
      if (cs && cs.refuse) return json({ status: 'dnf', reason: cs.refuse, budget: true });
      if (cs && car.name !== entry.car) await env.DB.prepare('UPDATE league_entries SET car = ? WHERE event_id = ? AND steam_id = ?').bind(car.name, ev.id, me.steam_id).run();
    }
    const q = queued(no2);
    await env.DB.batch([env.DB.prepare('UPDATE league_entries SET on_stage = ?, stage_at = ?, updated = ? WHERE event_id = ? AND steam_id = ?')
      .bind(no2, at, now, ev.id, me.steam_id), ...(q ? q.stmts : [])]);
    return json({ status: 'running', ...(q ? { slot: q.slot } : {}) });
  }
  if (action === 'stage') {
    const no2 = Math.round(+b.no);
    const timeMs = Math.round(+b.timeMs), penMs = Math.round(+b.penaltyMs);
    // (on the last stage when the stewards cancelled it: finished already, its time is not needed, issue #126)
    if (entry.status === 'finished' && (JSON.parse(ev.stages)[no2] || {}).cancelled) return json({ done: entry.done, status: 'finished', cancelled: true });
    // the very same result sent again (the first answer was lost): answered as the first time, nothing counted twice. Another
    // time for that stage is refused below, as ever
    if (no2 < entry.done) {
      const was = await env.DB.prepare('SELECT time_ms, penalty_ms, retired FROM league_stage_times WHERE event_id = ? AND steam_id = ? AND stage_no = ?')
        .bind(ev.id, me.steam_id, no2).first();
      if (was && !was.retired && was.time_ms === timeMs && was.penalty_ms === penMs) {
        await keepRunFiles(env, { kind: 'event', id: ev.id, stage: no2, steamId: me.steam_id }, b.modFiles, now);
        const all = JSON.parse(ev.stages), next = nextStage(all, no2 + 1);
        return json({ done: next, status: statusAt(all, next) });
      }
    }
    // (a live rally: out for not starting the next stage while this result was on its way: src/liverallies.js)
    const back = isLiveEvent(ev, l.kind) ? liveBack(env, ev, entry, no2, now) : null;
    if (entry.status !== 'running' && !back) return err(`this entry is ${entry.status}`, 409);
    if (now > ev.closes + LIMITS.graceMs) return err('the event is closed', 409);
    if (no2 !== entry.done) return err(`expected ${ss(entry.done)}`, 409);
    // its start first (SS1: the entry's start; later ones: begin), as the app sends them: each stage's first start counts
    if (entry.on_stage !== no2) return err(`${ss(no2)} not started: its start comes first`, 409);
    if (evRules.camera === 'cockpit' && b.cameraChecked !== true && no2 >= sd) {
      return err('cockpit camera verification required: keep the ACR Daily mod running and drive in cockpit view', 422);
    }
    if (!(timeMs > 0 && timeMs < 4 * 3600000) || !(penMs >= 0 && penMs < 3600000)) return err('no official result from the game');
    const stages = JSON.parse(ev.stages), st = stages[no2];
    const route = st && await env.DB.prepare('SELECT length FROM routes WHERE track = ?').bind(st.track).first();
    if (route && impossiblyFast(timeMs, route.length)) return err('invalid: impossibly fast for the stage\'s length', 422);
    const splits = Array.isArray(b.splitsMs) ? b.splitsMs.slice(0, 10).map((x) => Math.round(+x)).filter(Number.isFinite) : null;
    // (the app's own splits, at the route's fractions: the others' live splits on this stage, rules.splits; each one
    // under the stage's time, in order)
    const live0 = Array.isArray(b.liveSplitsMs) ? b.liveSplitsMs.slice(0, 10).map((x) => Math.round(+x)) : [];
    const live = live0.length && live0.every((x, i) => Number.isFinite(x) && x > 0 && x <= timeMs + penMs && (!i || x >= live0[i - 1]))
      ? live0 : null;
    const done = nextStage(stages, entry.done + 1);      // (only cancelled stages left: finished, issue #126)
    const status = statusAt(stages, done);
    // (the shakedown is a warm-up: its car's damage is never kept, SS1 starts with a fresh one)
    const dmg = no2 < sd ? null : carDamage(b.damage, no2);     // (the car at the finish line: the next stage after a crash)
    const whole = no2 < sd ? null : carState(b.carState, no2);  // (all of it, the mod's copy: kept too, replacing the last)
    const career = await careerStage(env, ev, me.steam_id, dmg, route ? route.length : 0, status === 'finished', now);   // (a career car: its damage and km kept)
    await env.DB.batch([
      ...(back || []),
      env.DB.prepare(`INSERT INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, splits, live_splits, started, created)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(ev.id, me.steam_id, no2, timeMs, penMs, splits ? JSON.stringify(splits) : null,
        live ? JSON.stringify(live) : null, Number.isFinite(+b.startedAt) ? Math.round(+b.startedAt) : null, now),
      ...skipStmts(env, ev, me.steam_id, entry.done + 1, stages, now),
      env.DB.prepare(`UPDATE league_entries SET done = ?, on_stage = NULL, total_ms = total_ms + ?, status = ?, updated = ?, app_version = ?,
        damage = ?, car_state = ? WHERE event_id = ? AND steam_id = ?`)
        .bind(done, no2 < sd ? 0 : timeMs + penMs, status, now, v, dmg, whole,   // (the shakedown's: in no total)
          ev.id, me.steam_id),
      // (a ranked rally: in the next stage's queue with it, whether the app's own POST /queue gets through or not)
      ...(status === 'running' && now < ev.closes && isLiveEvent(ev, l.kind) ? [queueStmt(env, ev, me.steam_id, done, now)] : []),
      ...career,
    ]);
    await keepRunFiles(env, { kind: 'event', id: ev.id, stage: no2, steamId: me.steam_id }, b.modFiles, now);   // (a mod's stage or car: which files they were)
    return json({ done, status });
  }
  // the repairs at a service park, paid from the entry's team (a season with a team budget: src/teambudget.js)
  if (action === 'repairs') {
    if (Math.round(+b.no) < sd) return json({ charged: 0, budget: null });   // (the shakedown's park: free)
    const cr = await careerRepairs(env, ev, entry, b, nStages, now);   // (a career event: the driver's money, src/careerhooks.js)
    if (cr) return cr.error ? err(cr.error) : json(cr);
    return chargeRepairs(env, ev, l, entry, b, nStages, now, { json, err });
  }
  // a stage the game's rally shows driven while the app was not watching (from app 0.1.5): with the event's retirement
  // rule it counts as retired (its slowest time + the rule's minutes) and the entry goes on; without it, a DNF
  if (action === 'missed') {
    const no2 = Math.round(+b.no);
    if (entry.status !== 'running') return json({ status: entry.status, reason: entry.reason || '' });
    if (no2 !== entry.done) return err(`expected ${ss(entry.done)}`, 409);
    const reason = text(b.reason, 120) || `${ss(no2)} driven without ACR Daily watching`;
    const stages = JSON.parse(ev.stages);
    if (no2 < sd) return shakedownOver(env, ev, me.steam_id, stages, now);
    if ((stages[no2] || {}).cancelled) {                    // (a stage the stewards cancelled: counts for nobody, #117)
      await env.DB.batch(moveOnStmts(env, ev, me.steam_id, no2, stages, now));
      return json(movedOn(stages, no2));
    }
    if (!evSpec(ev).retireMs) {
      await env.DB.prepare('UPDATE league_entries SET status = \'dnf\', reason = ?, updated = ? WHERE event_id = ? AND steam_id = ?')
        .bind(reason, now, ev.id, me.steam_id).run();
      return json({ status: 'dnf', reason });
    }
    const done = nextStage(stages, entry.done + 1);
    const status = statusAt(stages, done);
    await env.DB.batch([
      env.DB.prepare(`INSERT OR IGNORE INTO league_stage_times (event_id, steam_id, stage_no, time_ms, penalty_ms, created, retired)
        VALUES (?, ?, ?, 0, 0, ?, ?)`).bind(ev.id, me.steam_id, no2, now, reason),
      ...skipStmts(env, ev, me.steam_id, entry.done + 1, stages, now),
      env.DB.prepare(`UPDATE league_entries SET done = ?, on_stage = NULL, status = ?, updated = ?, app_version = ?
        WHERE event_id = ? AND steam_id = ?`).bind(done, status, now, v, ev.id, me.steam_id),
    ]);
    return json({ done, status, retired: true });
  }
  // a superrally (the event's rules.superrally: CAREER's): a retirement back in the rally at the next Service Park, or
  // else at the Power Stage (with a park of its own there: the app's leagues.calendar), once. The stages missed (the one
  // retired on and those up to it) each count as the rule's minutes (eventStandings: SUPERRALLY); the entry runs again
  // from that stage, the car as the retirement left it (its damage on at the park, where the repairs are paid: the
  // app's leagues.recover, entry.damage {no, parts})
  if (action === 'superrally') {
    const at = isLiveEvent(ev, l.kind) ? null : superrallyAt(ev, evRules, JSON.parse(ev.stages), { ...entry, status: entryState(entry, ev, now).status }, now);
    if (at == null) {
      return err(!(evRules.superrally > 0) ? 'this event has no superrally' : entry.superrally != null ? 'one superrally a rally: used'
        : entry.status !== 'dnf' ? `this entry is ${entry.status}` : 'no Service Park left to rejoin at', 409);
    }
    const cs = await careerSuperrally(env, ev, me.steam_id, at, now);
    const parts = cs ? cs.parts : ((safeJson(entry.damage) || {}).parts || {});
    // (one batch: the entry back in only from its DNF, once; the stages missed and the news only with it)
    const rows = await env.DB.batch([
      env.DB.prepare(`UPDATE league_entries SET status = 'running', reason = NULL, done = ?, on_stage = NULL, superrally = ?,
        damage = ?, car_state = NULL, updated = ? WHERE event_id = ? AND steam_id = ? AND status = 'dnf' AND superrally IS NULL AND done = ?`)
        .bind(at, at, JSON.stringify({ no: at - 1, parts }), now, ev.id, me.steam_id, entry.done),
      ...Array.from({ length: at - entry.done }, (_, i) => env.DB.prepare(`INSERT OR IGNORE INTO league_stage_times (event_id, steam_id,
        stage_no, time_ms, penalty_ms, created, retired) SELECT ?1, ?2, ?3, 0, 0, ?4, ?5 WHERE EXISTS (SELECT 1 FROM league_entries
        WHERE event_id = ?1 AND steam_id = ?2 AND superrally = ?6 AND updated = ?4)`).bind(ev.id, me.steam_id, entry.done + i, now, SUPERRALLY, at)),
    ]);
    if (!rows[0].meta.changes) return err('one superrally a rally: used', 409);
    if (cs && cs.stmts.length) await env.DB.batch(cs.stmts);
    return json({ status: 'running', done: at, superrally: at, damage: { no: at - 1, parts } });
  }
  if (action === 'dnf') {
    if (entry.status !== 'running') return json({ status: entry.status });
    // (retired on the shakedown: the rally hasn't begun, the driver goes on to SS1; sent twice: once is enough)
    if (entry.done < sd) return shakedownOver(env, ev, me.steam_id, JSON.parse(ev.stages), now);
    if (Math.round(+b.no) < sd) return json({ done: entry.done, status: entry.status, shakedown: true });
    // (on a stage the stewards cancelled, issue #117: no DNF, the entry goes on to the next stage)
    const sts = JSON.parse(ev.stages);
    if (sts[entry.done] && sts[entry.done].cancelled && Math.round(+b.no) === entry.done) {
      await env.DB.batch(moveOnStmts(env, ev, me.steam_id, entry.done, sts, now));
      return json(movedOn(sts, entry.done));
    }
    // (a stage behind the entry whose time the stewards set: their word stands. The app looks once more, at its next start, for
    // the result the game lost and sent the same DNF again 47 minutes after it was put right; event 959, 29 Dec 2026. Without
    // their time such a DNF counts: "SS2 restarted after its finish")
    const dno = Math.round(+b.no);
    if (dno < entry.done && await env.DB.prepare(`SELECT 1 AS x FROM league_decisions WHERE event_id = ? AND steam_id = ?
      AND op = 'time' AND stage_no = ? LIMIT 1`).bind(ev.id, me.steam_id, dno).first()) return json({ status: entry.status, done: entry.done });
    // (a run from before the stewards took a DNF back, sent once more by its app: `ago`, the seconds since that run started, by
    // the app's own clock. The driver drives the stage again, so it looks like the new run's; issue #229)
    const ago = typeof b.ago === 'number' && b.ago >= 0 ? b.ago : null;
    if (ago != null && await env.DB.prepare(`SELECT 1 AS x FROM league_decisions WHERE event_id = ? AND steam_id = ?
      AND op = 'reinstate' AND created > ? LIMIT 1`).bind(ev.id, me.steam_id, now - ago * 1000).first()) {
      return json({ status: entry.status, done: entry.done });
    }
    const reason = text(b.reason, 120) || 'retired';
    // (the car as it finished the stage, when the app read it there: kept for a DNF the stewards take back)
    const dmg = carDamage(b.damage, Math.round(+b.no));
    const whole = carState(b.carState, Math.round(+b.no));
    await env.DB.prepare(`UPDATE league_entries SET status = 'dnf', reason = ?, updated = ?, damage = COALESCE(?, damage),
      car_state = COALESCE(?, car_state) WHERE event_id = ? AND steam_id = ?`).bind(reason, now, dmg, whole, ev.id, me.steam_id).run();
    await careerDnf(env, ev, me.steam_id, dmg, now, b.wreck);   // (a career car: its damage kept, the recovery paid)
    return json({ status: 'dnf', reason });
  }
  return err('not found', 404);
}

export const IGNORED_CODES = ['here', 'leg', 'rally', 'aids', 'settings'];

/** A stage the app judged "doesn't count" (client leagueui.py _league_report_ignored): kept with why and what the app
 *  read (event_ignored, 0061), so a driver's "my drives don't count" can be answered. Nothing in the event changes.
 *  body: {no, code (IGNORED_CODES), reason, detail: {...}}. At most LIMITS.ignoredPerEntry per driver and event. */
async function ignoredRun(env, ev, sid, b, v, nStages, now) {
  const no = Math.round(+b.no);
  const code = String(b.code || '');
  if (!IGNORED_CODES.includes(code)) return json({ error: 'which reason?' }, 400);
  let detail = null;
  if (b.detail && typeof b.detail === 'object') {
    detail = JSON.stringify(b.detail);
    if (detail.length > LIMITS.ignoredDetail) detail = JSON.stringify({ cut: detail.slice(0, LIMITS.ignoredDetail - 20) });
  }
  const n = await env.DB.prepare('SELECT COUNT(*) AS n FROM event_ignored WHERE event_id = ? AND steam_id = ?').bind(ev.id, sid).first();
  if ((n && n.n) >= LIMITS.ignoredPerEntry) return json({ kept: false });
  await env.DB.prepare(`INSERT INTO event_ignored (event_id, steam_id, stage_no, code, reason, detail, app_version, created)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)`).bind(ev.id, sid, no >= 0 && no < nStages ? no : null, code, text(b.reason, LIMITS.reason) || null,
    detail, v, now).run();
  return json({ kept: true });
}

// ------------------------------------------------------------------ holders: head-to-heads and cups (src/h2h.js, cups.js)
// A head-to-head's or a cup's matches are events of a hidden league of its own (kind h2h / cup): never listed, no
// stewards, its drivers its members, each match open to its two drivers only. So DRIVE, the stages, the timing and
// the standings are the leagues', in the website and the app.

/** A new holder: -> its id (`id` when given: a cup's own). A rally's (kind 'event'): public or private (its invite
 *  code), with its about. */
export async function makeHolder(env, { id = null, kind, name, owner, members = [], pub = true, about = '', unlisted = false }, now) {
  for (let tries = 0; tries < 5; tries++) {
    const hid = id || newLeagueId();
    const r = await env.DB.prepare(`INSERT OR IGNORE INTO leagues (id, name, about, owner, public, code, created, kind, unlisted)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(hid, text(name, LIMITS.name), about, owner, pub ? 1 : 0, newCode(), now, kind,
      unlisted ? 1 : 0).run();
    if (r.meta.changes) {
      if (members.length) await env.DB.batch(members.map((sid) => holderMemberStmt(env, hid, sid, now)));
      return hid;
    }
    if (id) break;
  }
  throw new Error('could not make a holder');
}

/** The statement making a driver a member of a holder (they can drive its matches that name them). */
export const holderMemberStmt = (env, holder, steamId, now) => env.DB.prepare(
  "INSERT OR IGNORE INTO league_members (league_id, steam_id, joined, role) VALUES (?, ?, ?, 'member')").bind(holder, steamId, now);

/** A match: an event of a holder only `only` (the two drivers' steam ids) drive. spec: checkEvent's value (its
 *  stages, car, rules). -> the event's id. */
export async function makeMatchEvent(env, holder, spec, name, only, opens, closes, now) {
  const r = await env.DB.prepare(`INSERT INTO league_events (league_id, season_id, name, rally, car, car_class, rules, stages,
    opens, closes, created, only_ids, hide) VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(holder, text(name, LIMITS.name),
    spec.rally, spec.car, spec.car_class, JSON.stringify(spec.rules), JSON.stringify(spec.stages), opens, closes, now,
    JSON.stringify(only), spec.hide ? JSON.stringify(spec.hide) : null).run();
  return r.meta.last_row_id;
}

/** Many matches of a holder at once (a cup's round), one statement for all, when `cond` (SQL with plain ? binds) holds:
 *  matches [{name, only}] (only: the two drivers' steam ids). A match is made once: its drivers have no event of this
 *  holder yet (two drivers meet once at most in a cup). */
export const matchEventsStmt = (env, holder, spec, matches, opens, closes, now, cond, binds) => env.DB.prepare(
  `INSERT INTO league_events (league_id, season_id, name, rally, car, car_class, rules, stages, opens, closes, created, hide, only_ids)
   SELECT ?, NULL, json_extract(j.value, '$.name'), ?, ?, ?, ?, ?, ?, ?, ?, ?, json_extract(j.value, '$.only') FROM json_each(?) j
   WHERE ${cond} AND NOT EXISTS (SELECT 1 FROM league_events e WHERE e.league_id = ? AND e.only_ids = json_extract(j.value, '$.only'))`)
  .bind(holder, spec.rally, spec.car, spec.car_class, JSON.stringify(spec.rules), JSON.stringify(spec.stages), opens, closes, now,
    spec.hide ? JSON.stringify(spec.hide) : null,
    JSON.stringify(matches.map((m) => ({ name: text(m.name, LIMITS.name), only: JSON.stringify(m.only) }))), ...binds, holder);

/** A match's standings rows (eventStandings: finished by total, then running, DNF, DSQ), as they stand now. */
export async function matchRows(env, eventId, now) {
  const ev = await env.DB.prepare('SELECT * FROM league_events WHERE id = ?').bind(eventId).first();
  if (!ev) return [];
  return standingsOf(ev, (await resultsOf(env, { eventId })).get(eventId) || EMPTY, now).rows;
}

/** matchRows in two halves, for a look with a batch of its own (a ranked session's, src/liverallies.js): what it asks, and what its
 *  answers say: -> {rows, entries (the event's, as ENTRY has them)}. */
export const matchStmts = (env, eventId) => resultStmts(env, { eventId });
export function matchRead(ev, answers, now) {
  const res = readResults(answers).get(ev.id) || EMPTY;
  return { rows: standingsOf(ev, res, now).rows, entries: res.entries };
}

/** matchRows for these events in one look (RANKED's results list: who won each, where I came): -> Map eventId -> rows. */
export async function eventsRows(env, ids, now) {
  if (!ids.length) return new Map();
  const [{ results: evs }, res] = await Promise.all([
    env.DB.prepare('SELECT * FROM league_events WHERE id IN (SELECT value FROM json_each(?))').bind(JSON.stringify(ids)).all(),
    resultsOf(env, { eventIds: ids }),
  ]);
  return new Map(evs.map((ev) => [ev.id, standingsOf(ev, res.get(ev.id) || EMPTY, now).rows]));
}

/** Events' standings in one look (CAREER's settlement, src/career.js): -> Map eventId -> {ev, rows, stages} (eventStandings). */
export async function eventsStandings(env, ids, now) {
  if (!ids.length) return new Map();
  const [{ results: evs }, res] = await Promise.all([
    env.DB.prepare('SELECT * FROM league_events WHERE id IN (SELECT value FROM json_each(?))').bind(JSON.stringify(ids)).all(),
    resultsOf(env, { eventIds: ids }),
  ]);
  return new Map(evs.map((ev) => [ev.id, { ev, ...standingsOf(ev, res.get(ev.id) || EMPTY, now) }]));
}

/** matchRows for a holder's matches in one look (a cup's whole bracket): -> Map eventId -> rows; ids: only these. */
export async function holderRows(env, holder, now, ids = null) {
  const want = ids && new Set(ids);
  const [{ results: evs }, res] = await Promise.all([
    env.DB.prepare('SELECT * FROM league_events WHERE league_id = ?').bind(holder).all(),
    resultsOf(env, { leagueId: holder }),
  ]);
  return new Map(evs.filter((ev) => !want || want.has(ev.id)).map((ev) => [ev.id, standingsOf(ev, res.get(ev.id) || EMPTY, now).rows]));
}

// a driver on an event's stage drops off 30 s after their last position (as the dailies', index.js); a finish or a DNF stays a minute
export const EVENT_LIVE = { staleMs: 30000, keepDoneMs: 60000 };
const EVENT_LIVE_SET = `ON CONFLICT(event_id, steam_id) DO UPDATE SET stage_no = excluded.stage_no, x = excluded.x, z = excluded.z,
  progress = excluded.progress, total_ms = excluded.total_ms, state = excluded.state, updated = excluded.updated`;
/** What the app sends of its car on the stage, as event_live keeps it: [x, z, progress, total_ms]. */
function carAt(b) {
  const n1 = (x) => (Number.isFinite(+x) && x !== null && x !== '' ? Math.round(+x * 10) / 10 : null);
  return [n1(b.x), n1(b.z), Math.max(0, Math.min(1, +b.progress || 0)),
    Number.isFinite(+b.totalMs) && b.totalMs !== null ? Math.round(+b.totalMs) : null];
}

/** The app's position on an event's stage (POST /api/events/:id/live) in one question to the database: the row goes in only if all that eventAction
 *  checks for it holds. Every car on a stage sends one every 5 s, and at 6 to 8 questions each they were a tenth of all the database was asked on
 *  1 Jan 2027, when it refused them. Called before the driver is looked up (index.js). token: the app's, as `sessions` keeps it, or null.
 *  -> {shown: true}, or null: not taken here, and eventAction does as ever: its refusals, a wreck (CAREER), an old app. */
export async function eventPosition(req, env, eventId, token, now) {
  const v = appVersion(req);
  if (!token || !v || ['0.3.0', env.LEAGUES_MIN_APP || '0', hiddenMinApp(env)].some((min) => older(v, min))) return null;
  const b = await readBody(req.clone()) || {}, no = Math.round(+b.no);
  if (!(no >= 0) || b.wreck) return null;
  const r = await env.DB.prepare(`INSERT INTO event_live (event_id, steam_id, stage_no, x, z, progress, total_ms, state, updated)
      SELECT e.event_id, e.steam_id, ?3, ?4, ?5, ?6, ?7, ?8, ?9
      FROM sessions s JOIN players p ON p.steam_id = s.steam_id
        JOIN league_entries e ON e.event_id = ?2 AND e.steam_id = s.steam_id JOIN league_events ev ON ev.id = e.event_id
      WHERE s.token_hash = ?1 AND p.banned = 0 AND e.dsq IS NULL AND ?9 <= ev.closes + ?10 AND ?3 < json_array_length(ev.stages)
        AND (ev.only_ids IS NULL OR EXISTS (SELECT 1 FROM json_each(ev.only_ids) WHERE value = e.steam_id))
        AND (EXISTS (SELECT 1 FROM league_members m WHERE m.league_id = ev.league_id AND m.steam_id = e.steam_id)
          OR EXISTS (SELECT 1 FROM leagues l WHERE l.id = ev.league_id AND l.owner = e.steam_id))
      ${EVENT_LIVE_SET}`)
    .bind(token, eventId, no, ...carAt(b), ['live', 'finished', 'dnf'].includes(b.state) ? b.state : 'live', now, LIMITS.graceMs).run();
  return r.meta.changes ? json({ shown: true }) : null;
}

/** Who is on these events' stages right now: [{eventId, steamId, name, country, avatar, look, stageNo, x, z, progress,
 *  totalMs, state, updated}] (one query). */
export async function eventLive(env, ids, now) {
  if (!ids.length) return [];
  const { results } = await env.DB.prepare(`SELECT el.*, p.name, p.country, p.avatar, ${LOOK_COLS} FROM event_live el
      JOIN players p ON p.steam_id = el.steam_id ${lookJoin('el.steam_id')}
    WHERE el.event_id IN (SELECT value FROM json_each(?)) AND (el.updated > ? OR (el.state != 'live' AND el.updated > ?))
    ORDER BY el.event_id, el.stage_no DESC, el.progress DESC`)
    .bind(JSON.stringify(ids), now - EVENT_LIVE.staleMs, now - EVENT_LIVE.keepDoneMs).all();
  return results.map((r) => ({ eventId: r.event_id, steamId: r.steam_id, name: r.name, country: r.country || null, avatar: r.avatar || null,
    look: lookOfRow(r), stageNo: r.stage_no, x: r.x, z: r.z, progress: r.progress, totalMs: r.total_ms, state: r.state, updated: r.updated }));
}

/** eventLive's rows without what v (hidden.js viewHide) keeps: where they are on the stage (it would show the stage),
 *  their times. */
export function maskLive(rows, v) {
  if (!v) return rows;
  return rows.map((d) => ({ ...d, ...(v.stages ? { x: null, z: null } : {}), ...(v.results ? { totalMs: null, timesHidden: true } : {}) }));
}

/** An event's stages as its live map draws them (the route of each, the drivers on it; never the weather or the time
 *  of day, so a map is drawn whatever else it hides): [{no, track, name, rally}], or null while it hides its stages from
 *  this viewer (v: viewHide's for them, null when they see everything: the map would show them the stages). */
export function liveStages(stages, v) {
  if (v && v.stages) return null;
  return stages.map((s, k) => { const p = stageParts(s.track); return { no: k + 1, track: s.track, name: p.stageName, rally: p.rally, ...(s.shakedown ? { shakedown: true } : {}) }; });
}

/** The first app that asks for a hidden event's set-up on DRIVE (HIDDEN_MIN_APP in wrangler.toml). */
const hiddenMinApp = (env) => env.HIDDEN_MIN_APP || '0.0.25';
/** The first app that checks a cockpit-only event's camera (rules.camera, PR #102: COCKPIT_MIN_APP in wrangler.toml). */
const cockpitMinApp = (env) => env.COCKPIT_MIN_APP || '0.2.13';
/** The first app that knows a shakedown (a stage's `shakedown`: SHAKEDOWN_MIN_APP in wrangler.toml). */
const shakedownMinApp = (env) => env.SHAKEDOWN_MIN_APP || '0.2.33';
/** The first app that sets the road at a stage's start (a stage's `road`: ROAD_MIN_APP in wrangler.toml): 0.2.35, and its test builds. */
const roadMinApp = (env) => env.ROAD_MIN_APP || '0.2.34.1';

/** A rally's stages a cup's rounds are drawn from (the routes with the game's stage id): [{track, stageId, lengthM}]. Never a
 *  driver's mod: those are only where someone picked them (leagues.js, "The pool"). */
export async function rallyPool(env, rally) {
  return (await routesRows(env)).filter((r) => stageParts(r.track).rally === rally && !r.remix && !modOfStage(r.stage_id))   // (never a remixed one either)
    .map((r) => ({ track: r.track, stageId: r.stage_id, lengthM: Math.round(r.length || 0) }));
}

/** checkEvent on a form, against the catalog as it is now; its real weather looked up when it opens soon. */
export async function checkForm(env, b, now, opts = {}) {
  const c = checkEvent(b, catalog(await routesFresh(env)), now, opts);
  // (a real-weather event opening within a few hours: its weather looked up now; later ones by the cron, realweather.js)
  if (c.value && c.value.rules.realWeather) await applyRealWeather(c.value, now);
  return c;
}

/** An event as checkEvent makes it from a form, for a head-to-head or a cup (its window set later for a cup). */
export async function checkMatchSpec(env, b, now) {
  return checkForm(env, { ...b, carClasses: undefined, classes: undefined, cars: undefined }, now);   // (a match: one car or one class)
}

// ------------------------------------------------------------------ the leagues' Discord posts (cron, every 5 minutes)

/** Post what is due on the leagues' own Discord channels (leaguediscord.js duePosts): a few events a minute. A webhook
 *  Discord no longer knows (deleted in the channel) is forgotten; Discord busy or not reachable: the next minute again.
 *  -> [{event, post, status}] */
export async function leagueDiscordTick(env, now = Date.now(), fetchFn = fetch) {
  const { results: evs } = await env.DB.prepare(`SELECT e.*, l.name AS league_name, l.kind AS league_kind, l.discord AS hook, l.teams AS league_teams FROM league_events e
    JOIN leagues l ON l.id = e.league_id WHERE l.discord IS NOT NULL AND (
      (e.posted_open IS NULL AND e.opens <= ?1) OR (e.posted_24h IS NULL AND e.closes - 86400000 <= ?1) OR
      (e.posted_results IS NULL AND e.closes + ?2 <= ?1)) ORDER BY e.closes LIMIT 10`).bind(now, LIMITS.graceMs).all();
  const out = [];
  let routes = null;
  for (const ev of evs) {
    const due = duePosts(ev, now);
    let done = true;
    if (due.post) {
      const hook = hookOf(env, ev.hook, fetchFn);
      if (hook) {
        routes = routes || await routesRows(env);
        const lg = { id: ev.league_id, name: ev.league_name, rally: ev.league_kind === RALLY, event: ev.id };
        // a hidden event (src/hidden.js): the channel is everyone's, so it is told only what everyone may see
        const h = activeHide(ev, 'league', now), v = viewHide(h, {});
        const o = maskEvent(eventOut(ev, routes, now), h, v);
        const season = ev.season_id && await env.DB.prepare('SELECT * FROM league_seasons WHERE id = ?').bind(ev.season_id).first();
        o.season = season ? seasonOut(season) : null;
        let msg;
        if (due.post === 'open') msg = openMessage(o, lg, env.SITE_URL);
        else {
          const res = await resultsOf(env, due.post === 'results' && season ? { leagueId: ev.league_id } : { eventId: ev.id });
          const st = standingsOf(ev, res.get(ev.id) || EMPTY, now);
          if (due.post === '24h') msg = reminderMessage(o, lg, env.SITE_URL, v && v.results ? maskRows(st.rows, null) : st.rows);
          else {
            let table = null, teamTable = null;
            if (season) {
              const { results: sevs } = await env.DB.prepare('SELECT * FROM league_events WHERE season_id = ? ORDER BY opens, id').bind(season.id).all();
              const per = sevs.map((x) => {
                const s2 = standingsOf(x, res.get(x.id) || EMPTY, now);
                return { id: x.id, status: eventStatus(x, now), rows: s2.rows, stages: s2.stages, entries: (res.get(x.id) || EMPTY).entries };
              });
              table = seasonStandings(o.season, per);
              // its team championship (src/leagueteams.js)
              if (season.team_champ && ev.league_teams) {
                const td = await leagueTeamData(env, { id: ev.league_id, kind: 'league', teams: ev.league_teams }, now);
                teamTable = seasonTeams(td, season, per, table).teamStandings;
                tagRows(td, st.rows);
                tagRows(td, table);
              }
            }
            await withTeams(env, { rows: st.rows, stages: st.stages, table });   // (their tags, in place)
            msg = resultsMessage(o, lg, env.SITE_URL, st.rows, st.stages, o.season, table, teamTable);
          }
        }
        const r = await hook.post(msg);
        out.push({ event: ev.id, post: due.post, status: r.status });
        if (r.status === 401 || r.status === 404) {
          await env.DB.prepare('UPDATE leagues SET discord = NULL WHERE id = ?').bind(ev.league_id).run();
        } else if (!r.ok) done = false;
      }
    }
    if (done && due.mark.length) {
      const cols = due.mark.map((k) => ({ open: 'posted_open', '24h': 'posted_24h', results: 'posted_results' })[k]);
      await env.DB.prepare(`UPDATE league_events SET ${cols.map((c) => `${c} = ?1`).join(', ')} WHERE id = ?2`).bind(now, ev.id).run();
    }
  }
  return out;
}
