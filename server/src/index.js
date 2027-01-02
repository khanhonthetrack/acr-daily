// ACR Daily server: Cloudflare Worker + D1 (+ R2 for the run traces, src/traces.js).
//
// Two dailies a day (slot 1 and 2): each its own stage, a random car, its own board.
// Public:  GET  /                         website (both dailies, live map, boards, past days)
//          GET  /api/challenges/today     today's two challenges (stage, car, route)
//          GET  /api/challenge?date=&slot= one daily (slot 1 by default; /api/challenge/today too)
//          GET  /api/leaderboard?date=&slot= best valid run per driver
//          GET  /api/live?date=&slot=     drivers on the stage right now (slot=all: both dailies; POST: the app's position, 2 s)
//          POST /api/live/ticket          (signed in) a ticket for the live ghost car relay (src/livetickets.js)
//          GET  /api/cars                 every car the random pick chooses from
//          GET  /api/runs/:id/trace       a finished run's trace (the app uses #1's for the live gap)
//          GET  /api/version              newest app version + download link
//          GET  /discord                  -> the Discord invite (the server widget's, else DISCORD_URL)
//          POST /discord/interactions     Discord's calls for /event and its buttons (signed; src/discordrsvp.js), /results and /results-channel
//                                         (src/discordteams.js)
//          GET  /discord/bot              -> Discord's page that adds the bot to a server
//          GET  /brand/acr-daily-icon-512.png  the logo as a PNG (the Discord bot's avatar)
//          GET  /brand/no-picture.png, /brand/no-flag.png  the "?" of a driver without a picture, without a flag
// Auth:    /auth/email/..., /auth/methods, /login's page: signing in by email (src/emaillogin.js)
//          GET  /auth/steam/start?state=&port=&challenge=  -> Steam sign-in; /auth/steam/callback -> back to the app on
//          127.0.0.1:port with a one-time code; POST /auth/exchange {state, code, verifier} -> the app's token
//          POST /auth/logout
//          GET  /login?next=/leagues       website sign-in (Steam) -> a session cookie; POST /logout
//          POST /auth/qr/start {h}, /auth/qr/poll {d}; GET /q/<code>, POST /auth/qr/approve {code}: the app signed in
//          from a phone, by a QR code (src/qrlogin.js)
// Leagues: GET  /leagues, /l/:id, /l/:id/new, /e/:id, /e/:id/edit, /join/:code (pages: a private rally's invite; a
//          championship's old code -> its page); /l/:id/banner (its picture);
//          /api/leagues..., /api/seasons..., /api/events..., /api/me/events, /api/catalog (src/leaguesapi.js)
// Player:  POST /api/runs                 submit a run (Bearer token from sign-in)
// Admin:   (Bearer ADMIN_KEY) POST /api/admin/route | /api/admin/pool | /api/admin/schedule | /api/admin/schedule-ahead |
//          /api/admin/cup (official cups) | /api/admin/tcup (official team cups) | /api/admin/league (official leagues) |
//          /api/admin/runs/:id/reject | /api/admin/runs/:id/fix | /api/admin/runs/:id/clear | /api/admin/discord |
//          /api/admin/ban | /api/admin/organizer | /api/admin/rally-delete | /api/admin/move-traces | /api/admin/league-banner | /api/admin/driver |
//          /api/admin/team-delete | /api/admin/message, GET /api/admin/state | /api/admin/review | /api/admin/drivers?q=;
//          /api/admin/reports... (bug reports, src/reports.js: ADMIN_KEY, or REPORTS_KEY as X-Reports-Key);
//          /api/admin/liveries... (liveries to publish, src/liveries.js);
//          the page /admin (src/adminpage.js) uses them with the key typed in
// Drivers: /d/<steamId> (src/drivers.js, driverpages.js), /ranking, /teams, /t/<id>; results and the rating: src/rating.js
// Calendar: GET /api/me/calendar, POST /api/me/calendar/reset, GET /cal/<token>.ics: every event I'm in as a feed that
//          Google Calendar, Outlook and Apple Calendar subscribe to (src/calendar.js)
// Time trial: /tt (src/timetrialpage.js), /api/tt... (src/timetrial.js): two stages a week, each driver's best time counts
// Mods: /mods (src/modspage.js), /api/mods... (src/mods.js): stages, cars and other mods the drivers send in, a link each;
//          published by the admin (/api/admin/mods...), then in /api/community too, and their stages in events
// Liveries: /liveries (src/liverypage.js), /api/liveries... (src/liveries.js): the drivers' liveries, published by the admin
// Live rallies: /api/liverallies... (src/liverallies.js, the app only): ranked, a session every hour, four series in turn,
//          sign-up, start list, a queue per stage; special events and CUSTOM events run the same way
// Discord: a webhook bot keeps a live board and posts each day's results + report (src/discord.js; cron every 5 minutes)
// Runs, live positions and routes only come from apps >= MIN_APP_VERSION (wrangler.toml); older ones get 426.
// Boards and the stage stats are built once and kept for a while (src/cache.js), not built per request.

import { routesDue } from './routesnext.js';
import { IMAGES } from './communityimages.js';
import { steamLoginUrl, steamProfile, verifySteam } from './steam.js';
import { badRoad, MAX_AVG_KMH, PENALTY_MS, routeInfo, TRACK_RE, validateRun } from './validate.js';
import { reinstatedTime } from './apptime.js';
import { sections, tempProfile, timesAt } from './realism.js';
import { sitePage } from './site.js';
import { inLang, langTag, localized, pickLang, t as tr } from './i18n.js';
import { viewerPage } from './viewer.js';
import { liveKey, liveTicket } from './livetickets.js';
import { LIVE_COPY_S, liveTiming } from './glide.js';
import { statsPage } from './statspage.js';
import { dailyStats, toFinish, runProfile } from './stats.js';
import { guidePage } from './guidepage.js';
import { ADMIN_CSP, adminPage } from './adminpage.js';
import { labMapPage } from './labmap.js';
import { discordInvite, downloadUrl, latestVersion, releasePage, releaseSha256, siteDownloadUrl } from './release.js';
import { ICON_PNG } from './brandpng.js';
import { jsonText, NO_FLAG, NO_PICTURE, pictureSite } from './nopicture.js';
import { NO_FLAG_PNG, NO_PICTURE_PNG } from './nopicturepng.js';
import { CARS, POOL_CARS, carByName } from './cars.js';
import { countryCode } from './countries.js';
import { describe, pickConditions, stageParts, TIMES, WEATHER } from './conditions.js';
import { MENU_NAMES, menuName } from './stages.js';
import { catalog, COMMUNITY_STAGE_IDS, itemOfStage } from './community.js';
import { remixersOut } from './remixers.js';
import { cached, dropCached, dropExpired, dropNearby, nearby } from './cache.js';
import { packAssists, unpackAssists } from './assists.js';
import { metered, patienceFor, patient, shed, tells, whenBusy } from './dbmeter.js';
import { acted, found, replicated, toPrimary } from './replicas.js';
import { getTrace, keptTrace, packTrace, putTrace, traceText, trimTraces } from './traces.js';
import { boardMessage, dayMessage, teamsMessage, webhook } from './discord.js';
import { eventsApi, removeEvents, syncEvents } from './discordevents.js';
import { botChannel, faqApi, syncFaq } from './discordfaq.js';
import { publishPosted } from './discordpublish.js';
import { QUEUED, RSVP_TABLES, handleInteraction, postQueued, rsvpApi, syncCommands, verifySignature } from './discordrsvp.js';
import { TEAM_COMMANDS, TEAM_TABLES, addBotUrl, handleTeamCommand, postTeamResults, teamStore } from './discordteams.js';
import { changelogFor, CHANNEL as CHANGELOG_CHANNEL, syncChangelogs } from './changelog.js';
import { changelogPage } from './changelogpage.js';
import { FAVICON, logoSvg } from './logo.js';
import { officialDay, WEEKEND_RULES } from './weekend.js';
import { normCode } from './leagues.js';
import { adminDeleteRally, bannerResponse, eventPosition, leagueDiscordTick, leaguesApi, removeBanner, replayStageTime } from './leaguesapi.js';
import { adminAccept, adminRecheck, adminReplays, replaysApi, stageNames } from './replays.js';
import { replayPage } from './replaypage.js';
import { setupsApi } from './setups.js';
import { setupPage, setupsPage } from './setupspage.js';
import { publicApi } from './publicapi.js';
import { siteHookTick } from './sitehooks.js';
import { EMBED_HEADERS, embedKind, embedPage } from './embeds.js';
import { developersPage } from './developerspage.js';
import { donatePage } from './donatepage.js';
import { onlinePage } from './onlinepage.js';
import { playerStats } from './playerstats.js';
import { broadcastPage, BROADCAST_HEADERS } from './broadcast.js';
import { dailiesOverlayPage } from './dailiesoverlay.js';
import { betsAdmin, betsControl, betsCron, betsTick, betsView, keyOk as betsKeyOk } from './streambets.js';
import { BETS_HEADERS, betsCardPage, betsControlPage } from './streambetspage.js';
import { rankedPage, specialPage } from './rankedpage.js';
import { SPECIALS } from './liverallies.js';
import { twitchStatus } from './twitch.js';
import { adminTwitch, alertsCleanupStmt, connectStart, eventSubHook, linkStart, recentAlerts, setSounds, testAlert,
  twitchCallback, unlink as unlinkTwitch } from './twitchsubs.js';
import { alertsPage } from './twitchalerts.js';
import { startingSoonPage } from './startingsoon.js';
import { syncStream } from './twitchdiscord.js';
import { alarmTick, answered } from './loadalarm.js';
import { adminSupporterAdd, adminSupporterRemove, adminSupporters, bmcWebhook, currentSupporters } from './supporters.js';
import { SERIES_IMAGES } from './seriesimages.js';
import { balanceOf, creditsApi, creditsOn, CREDITS, payFinish, settleDay, settleDays, takeBackFinish, WAGER, wagerGate } from './credits.js';
import { creditsPage } from './creditspage.js';
import { LOOK_COLS, lookJoin, lookOfRow, shopApi, unlooked } from './shop.js';
import { socialApi, trimMessages } from './social.js';
import { reportsApi, trimReports } from './reports.js';
import { boardComments, commentsApi, voiceCleanup } from './comments.js';
import { testBuild, voidStart } from './voids.js';
import { syncModscloud } from './liveryimport.js';
import { commentsAt } from './commentboard.js';
import { reportPage } from './reportpage.js';
import { liveriesApi } from './liveries.js';
import { rateApi, ratings } from './ratings.js';
import { freshMods, modsApi, modsChanged, openStage, ownDownloads } from './mods.js';
import { adminFiles, keepRunFiles } from './modprints.js';
import { hostCleanup } from './modhost.js';
import { modCarNames, newRoad, poolAdmin, poolCleanup, poolRun, poolStageId, roadAsked, syncLibrary } from './poolmods.js';
import { watchLauncher } from './launcherwatch.js';
import { modsPage } from './modspage.js';
import { modSendPage } from './modsendpage.js';
import { modCallPage } from './modcallpage.js';
import { templateResponse } from './modtemplate.js';
import { modOfStage, ownModStage } from './modset.js';
import { liveriesPage } from './liverypage.js';
import { h2hApi, h2hTick } from './h2h.js';
import { liveApi, trimChat } from './liverallies.js';
import { wrsApi, wrsTick } from './wrsapi.js';
import { adminOnline, countOnline, countSteam, presenceApi, presenceCleanup } from './presence.js';
import { wrsPage, wrsRoundPage } from './wrspage.js';
import { customApi, customEditPage, customGroupHookTick, customListPage, customPage, logoResponse } from './customevents.js';
import { th2hApi, th2hTick } from './teamh2h.js';
import { adminTeamCup, tcupsApi, tcupsTick } from './teamcups.js';
import { adminCup, cupsApi, cupsTick } from './cups.js';
import { adminLeague } from './officialleagues.js';
import { cupDiscordTick, teamCupDiscordTick } from './cupdiscord.js';
import { achievementsTick, checkAchievements } from './achievements.js';
import { realWeatherTick } from './realweather.js';
import { cupPage, cupsPage, h2hPage, inboxPage } from './socialpages.js';
import { teamCupPage, teamCupsPage, teamH2hPage } from './teampages.js';
import { adminDeleteTeam, adminResetDriver, avatarResponse, driversApi, withTeams } from './drivers.js';
import { driverPage, rankingPage, teamPage, teamsPage } from './driverpages.js';
import { calendarApi } from './calendar.js';
import { rateLate, resultsTick } from './rating.js';
import { rankTick } from './rankpoints.js';
import { isPrivateWeek, privateListed, rejectTtRun, setTtPrivate, setTtSlot, ttApi, ttPosition, ttTick } from './timetrial.js';
import { timeTrialPage } from './timetrialpage.js';
import { copilotApi, copilotTick } from './copilot.js';
import { licencesApi } from './licences.js';
import { roamApi } from './roam.js';
import { qrApi, qrPage, readCode } from './qrlogin.js';
import { emailApi, emailLinkPage, linkOf, privacyPage, signInPage } from './emaillogin.js';
import { isEmailId, linkSteam } from './accounts.js';
import { mailOn } from './mail.js';
import { actingFor, cleanCode, partyApi, partyTick, seatGate } from './party.js';
import { partyPage } from './partypage.js';
import { careerAlone, careerApi, careerDue, careerTick } from './career.js';
import { licencesPage } from './licencespage.js';
import { careerPage, careerSoonPage } from './careerpage.js';
import { careerCalendar } from './careercal.js';
import { LICENCE_SHOTS } from './licenceshots.js';
import { CAREER_ART } from './careerart.js';
import { casualApi, casualPage, casualTick } from './casual.js';

/** 1V1s and cups (the cron, every 5 minutes): challenges expire, matches open and are settled, rounds move on.
 *  opensAt: when the cup matches it opens open (cupsTick). */
const socialTick = async (env, now, opensAt = now) => ({ h2h: await h2hTick(env, now), cups: await cupsTick(env, now, opensAt),
  teamH2h: await th2hTick(env, now), teamCups: await tcupsTick(env, now, opensAt) });
import { eventEditPage, eventPage, joinPage, leaguePage, leaguesPage, notFoundPage, rallyNewPage } from './leaguepages.js';
import { describe as describePage, lookup } from './pagemeta.js';

const DAILIES = 2;                           // challenges per day
const MAX_BODY = 2_000_000;
const SPLITS = [0.25, 0.5, 0.75];          // split points, as fractions of the route (the finish is the 4th)
const MAX_RUNS_PER_DAY = 300;
const LATE_SUBMIT_MS = 30 * 60 * 1000;   // a run finished just before midnight may arrive a bit after

const timing = liveTiming;   // (src/glide.js)

/** What the time trial (src/timetrial.js) takes from here: the dailies' pool and hash, the app's timing and splits,
 *  the app-version check, the app's version (the private stages' min_app) and the run's start time. */
const ttDeps = (env) => ({ json, err, pool: () => dailyPool(env), hash: hashStr, timing: timing(env), splits: SPLITS,
  // (the version gate from MIN_APP_FROM on, as the dailies': a time trial run is the day it comes in)
  tooOld: (req, body) => tooOld(env, req, body, dayOf(Date.now())), appVersion: appVersionOf, olderThan, startedMs });

const json = (data, status = 200, extra = {}) =>
  new Response(jsonText(data), {
    status,
    headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store', ...extra },
  });
const err = (msg, status = 400) => json({ error: msg }, status);
/** The database refuses questions. (Never "invalid" or "too late" in it, in any language: the apps drop a waiting run on those words.) */
const busy = (status = 503, retryS = 2) => json({ error: 'The server is busy. Please try again in a moment.' }, status, { 'Retry-After': String(retryS) });
// every page: never inside another site's frame (a click there would be a click here), no guessing of content types, no
// <base> or plugins from injected markup, and only this site's name (not the page) sent to the sites it links to
const PAGE_HEADERS = { 'Content-Type': 'text/html; charset=utf-8', 'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY',
  'Content-Security-Policy': "frame-ancestors 'none'; base-uri 'self'; object-src 'none'", 'Referrer-Policy': 'strict-origin-when-cross-origin' };
const html = (body, status = 200) => new Response(body, { status, headers: PAGE_HEADERS });

const dayOf = (ms) => new Date(ms).toISOString().slice(0, 10);
const dayStart = (date) => Date.parse(date + 'T00:00:00Z');
const dayNumber = (date) => Math.floor(dayStart(date) / 86400000);

async function sha256(text) {
  const b = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, '0')).join('');
}
function randomToken() {
  const b = new Uint8Array(32);
  crypto.getRandomValues(b);
  return [...b].map((x) => x.toString(16).padStart(2, '0')).join('');
}
function hashStr(s) {   // small stable hash for the daily picks (FNV-1a + a final mix, so neighbouring dates differ)
  let h = 2166136261;
  for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0;
  h ^= h >>> 16; h = Math.imul(h, 0x85ebca6b) >>> 0;
  h ^= h >>> 13; h = Math.imul(h, 0xc2b2ae35) >>> 0;
  h ^= h >>> 16;
  return h >>> 0;
}

// ------------------------------------------------------------------ challenge

/** The dailies' pool as pickFor takes it: {byTrack: Map track -> its fixed cars (none: a random car), tracks: in the
 *  order the days rotate through them}. A community stage (src/community.js) is never drawn: not everyone has it
 *  installed; the admin puts it in a week's time trial by hand (setTtSlot). */
export async function dailyPool(env) {
  const { results } = await env.DB.prepare(
    'SELECT p.track, p.car, r.stage_id FROM pool p JOIN routes r ON r.track = p.track WHERE p.enabled = 1').all();
  const byTrack = new Map();
  for (const r of results) {
    if (r.stage_id && itemOfStage(r.stage_id)) continue;
    if (!byTrack.has(r.track)) byTrack.set(r.track, []);
    if (r.car !== '*') byTrack.get(r.track).push(r.car);
  }
  return { byTrack, tracks: spreadByCountry([...byTrack.keys()]) };
}

/** Is this track a community stage: a driver's mod's (src/modset.js) or one of our own catalogue's (src/community.js)? Never a daily, by hand
 *  either (the user, 27 Dec 2026): not everyone has it. */
const modTrackAsked = async (env, track) => {
  const r = await env.DB.prepare('SELECT stage_id FROM routes WHERE track = ?').bind(String(track)).first();
  return !!r && !!(modOfStage(r.stage_id) || itemOfStage(r.stage_id));
};

// The days rotate through the stages in this order. Each country's stages are spread evenly through it (a country with
// a third of the stages comes every third one), not in hash order, where Sweden's 16 of 58 could come day after day.
// The user, 22 Dec 2026, of the dailies: "I see so many repetitions" -> "spread cars and countries out".
const countryOf = (track) => String(track).split(' ')[0];
export function spreadByCountry(tracks) {
  const by = new Map();
  for (const t of tracks) { const c = countryOf(t); if (!by.has(c)) by.set(c, []); by.get(c).push(t); }
  const at = [];
  for (const [c, list] of by) {
    list.sort((a, b) => hashStr(a) - hashStr(b));
    const off = (hashStr('country|' + c) % 1000) / 1000;
    list.forEach((t, i) => at.push({ t, p: (i + off) / list.length }));
  }
  return at.sort((a, b) => a.p - b.p || hashStr(a.t) - hashStr(b.t)).map((x) => x.t);
}

// The cars in turn: every car once, in a shuffled order, before any comes back; the next round's first few are never the
// last round's last few (so no car twice within two days across rounds). n: the slot's number counted from day 0.
const CAR_GAP = 4;
function carRound(round, cars) {
  const raw = [...cars].sort((a, b) => hashStr(`cars|${round}|${a.name}`) - hashStr(`cars|${round}|${b.name}`));
  if (cars.length < 3 * CAR_GAP || round <= 0) return raw;
  // (only the first 2*CAR_GAP places move, so the last round's tail is its raw order's)
  const tail = new Set([...cars].sort((a, b) => hashStr(`cars|${round - 1}|${a.name}`) - hashStr(`cars|${round - 1}|${b.name}`))
    .slice(-CAR_GAP).map((c) => c.name));
  const head = raw.slice(0, 2 * CAR_GAP), rest = raw.slice(2 * CAR_GAP);
  const fresh = head.filter((c) => !tail.has(c.name)), stale = head.filter((c) => tail.has(c.name));
  return [...fresh.slice(0, CAR_GAP), ...stale, ...fresh.slice(CAR_GAP), ...rest];
}
export function carInTurn(n, cars = POOL_CARS) {
  const round = Math.floor(n / cars.length);
  return carRound(round, cars)[n - round * cars.length];
}

/** The day's two picks: two different stages from the pool, each with a random (or fixed) car.
 *  Slots already fixed for the day (schedule rows) are kept, and the others avoid their stages and cars. */
async function pickDay(env, date) {
  const fixedRows = (await env.DB.prepare('SELECT slot, track, car, weather, time FROM schedule WHERE date = ?')
    .bind(date).all()).results;
  return pickFor(await dailyPool(env), date, fixedRows);
}

/** pickDay without the database: pool from dailyPool, fixedRows the day's schedule rows. */
function pickFor({ byTrack, tracks }, date, fixedRows) {
  const d = dayNumber(date), picks = [];
  for (let slot = 1; slot <= DAILIES; slot++) {
    const done = fixedRows.find((r) => r.slot === slot);
    if (done) { picks.push(done); continue; }
    // rotate through the stages, skipping any already used today
    const used = new Set(fixedRows.map((r) => r.track).concat(picks.map((p) => p.track)));
    let track = null;
    for (let k = 0; k < tracks.length && !track; k++) {
      const t = tracks[(d * DAILIES + slot - 1 + k) % tracks.length];
      if (!used.has(t)) track = t;
    }
    if (!track) break;                    // fewer stages than dailies: no repeats on the same day
    const fixed = byTrack.get(track);
    let car;
    if (fixed.length) car = fixed[hashStr(date + slot) % fixed.length];
    else {
      // the cars in turn (carInTurn; the held cars: never, cars.js), two different ones a day
      let n = d * DAILIES + slot - 1;
      car = carInTurn(n).name;
      for (let k = 1; picks.some((p) => p.car === car) && k < POOL_CARS.length; k++) car = carInTurn(n + k).name;
    }
    const cond = pickConditions(track, hashStr(date + '|w|' + slot), hashStr(date + '|t|' + slot));
    picks.push({ slot, track, car, weather: cond.weather, time: cond.time });
  }
  return picks;
}

const SCHEDULE_AHEAD = 30;   // the coming days whose dailies are fixed ahead of time (scheduleAhead; the user, 2026-10-23)

/** The schedule rows from today to SCHEDULE_AHEAD days ahead, by date. */
async function aheadRows(env, now) {
  const { results } = await env.DB.prepare(`SELECT s.date, s.slot, s.track, s.car, s.weather, s.time, s.set_by, p.name AS set_by_name
    FROM schedule s LEFT JOIN players p ON p.steam_id = s.set_by WHERE s.date BETWEEN ? AND ? ORDER BY s.date, s.slot`)
    .bind(dayOf(now), dayOf(now + SCHEDULE_AHEAD * 86400000)).all();
  const byDate = new Map();
  for (const r of results) byDate.set(r.date, [...(byDate.get(r.date) || []), r]);
  return byDate;
}

/** Fix the coming days' dailies now (schedule rows), so a new day never waits for its picks, and see that the pool
 *  still has stages for them (a shortfall is logged). The cron, once an hour; three queries however many days are
 *  missing (the free plan's 50 a run). A day fixed this way keeps its picks when the pool changes: the admin's
 *  schedule-ahead re-picks. -> [{date, picks}] */
export async function scheduleAhead(env, now) {
  const have = await aheadRows(env, now), todo = [];
  for (let i = 0; i <= SCHEDULE_AHEAD; i++) {
    const date = dayOf(now + i * 86400000);
    if ((have.get(date) || []).length < DAILIES) todo.push(date);
  }
  if (!todo.length) return [];
  const pool = await dailyPool(env), out = [], rows = [];
  for (const date of todo) {
    const picks = pickFor(pool, date, have.get(date) || []).filter((p) => p.weather !== undefined);
    if (picks.length < DAILIES) console.error('schedule', date, `${picks.length} of ${DAILIES} dailies: too few stages in the pool`);
    for (const p of picks) rows.push({ date, slot: p.slot, track: p.track, car: p.car, weather: p.weather, time: p.time });
    out.push({ date, picks: picks.map((p) => `SS${p.slot}: ${p.track} / ${p.car}`) });
  }
  if (rows.length) {
    await env.DB.prepare(`INSERT OR IGNORE INTO schedule (date, slot, track, car, weather, time)
      SELECT json_extract(value, '$.date'), json_extract(value, '$.slot'), json_extract(value, '$.track'), json_extract(value, '$.car'),
        json_extract(value, '$.weather'), json_extract(value, '$.time') FROM json_each(?)`).bind(JSON.stringify(rows)).run();
  }
  return out;
}

/** row: its schedule row with its road (challengesFor's), when it is read already. */
async function challengeFor(env, date, slot = 1, row = null) {
  // only real days from the first one on: a day before it had no dailies, and a past day's picks are kept (written)
  // when it is first asked for, so a made-up or ancient date must not write anything
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(date)) || date < FIRST_DAY || dayOf(Date.parse(date + 'T00:00:00Z') || 0) !== date) return null;
  // (set_by: a daily bought in the shop, src/shop.js DAILY_SET: its driver is named with it)
  const q = `SELECT s.track, s.car, s.weather, s.time, s.set_by, p.name AS set_by_name FROM schedule s
    LEFT JOIN players p ON p.steam_id = s.set_by WHERE s.date = ? AND s.slot = ?`;
  let pick = row || await env.DB.prepare(q).bind(date, slot).first();
  if (!pick) {
    const picks = await pickDay(env, date);
    pick = picks.find((p) => p.slot === slot);
    if (!pick) return null;
    // once a day has started its challenges are fixed, so changing the pool never swaps a running day
    if (date <= dayOf(Date.now())) {
      await env.DB.batch(picks.filter((p) => p.weather !== undefined).map((p) => env.DB.prepare(
        'INSERT OR IGNORE INTO schedule (date, slot, track, car, weather, time) VALUES (?, ?, ?, ?, ?, ?)')
        .bind(date, p.slot, p.track, p.car, p.weather, p.time)));
      pick = await env.DB.prepare(q).bind(date, slot).first();
    }
  }
  const route = row ? (row.road ? row : null) : await env.DB.prepare('SELECT points, length, stage_id FROM routes WHERE track = ?').bind(pick.track).first();
  const start = dayStart(date);
  const car = carByName(pick.car);
  const parts = stageParts(pick.track);
  const official = officialDay(env, date);
  return {
    id: `${date}/${slot}`,
    date,
    slot,
    track: pick.track,                                 // the game's telemetry name (the app matches runs on it)
    ...parts,                                          // rally, stageName (short: "La Bollène"), surface
    menuName: (route && menuName(route.stage_id)) || parts.stageName,   // "La Bollène-Vésubie - Peïra Cava"
    stageId: route ? route.stage_id || null : null,   // the game's id, for the app's "Drive daily" set-up
    // a community stage (src/community.js): the item the app must have installed to drive it
    ...(route && itemOfStage(route.stage_id) ? { requires: itemOfStage(route.stage_id).id } : {}),
    car: pick.car,
    carId: car ? car.id : null,
    carClass: car ? car.cls : null,
    carAliases: car ? [car.telemetry, ...(car.aliases || [])].filter(Boolean) : [],   // the name the game reports first
    ...describe(pick.weather, pick.time),     // conditions: weather, weatherLabel, time, timeLabel
    ...(pick.set_by ? { setBy: { steamId: pick.set_by, name: pick.set_by_name || 'a driver' } } : {}),
    mode: official ? 'weekend' : 'single',     // the game mode the app sets up (weekend: the game's own result counts)
    ...(official ? { weekend: WEEKEND_RULES } : {}),
    penaltyMs: official ? 0 : PENALTY_MS,      // per reset the app counts
    // the wager daily (credits on, src/credits.js): driven with a stake, placed before the first run on it
    ...(creditsOn(env, date) && slot === WAGER.slot ? { wager: { stake: WAGER.stake } } : {}),
    // the free daily's finish (payFinish): shown on its cards
    ...(creditsOn(env, date) && slot !== WAGER.slot ? { reward: CREDITS.finish } : {}),
    splits: SPLITS,
    timing: timing(env),
    startsAt: start,
    endsAt: start + 86400000,
    lengthM: route ? Math.round(route.length) : null,
    route: route ? JSON.parse(route.points) : null,
  };
}

async function challengesFor(env, date) {
  const out = [];
  const { results } = await env.DB.prepare(`SELECT s.slot, s.track, s.car, s.weather, s.time, s.set_by, p.name AS set_by_name, r.track AS road, r.points, r.length, r.stage_id
    FROM schedule s LEFT JOIN players p ON p.steam_id = s.set_by LEFT JOIN routes r ON r.track = s.track WHERE s.date = ?`).bind(date).all();
  for (let slot = 1; slot <= DAILIES; slot++) {
    const c = await challengeFor(env, date, slot, results.find((r) => r.slot === slot));   // (not picked yet: it picks them)
    if (c) out.push(c);
  }
  return out;
}

/** "2026-10-05/2" -> {date, slot}; a bare date (apps before 0.4) means daily 1. */
function parseChallengeId(id) {
  const m = String(id || '').match(/^(\d{4}-\d{2}-\d{2})(?:\/([12]))?$/);
  return m ? { date: m[1], slot: m[2] ? +m[2] : 1 } : null;
}

const ATTEMPT_MATCH_MS = 120000;     // the counted run must have started within 2 min of the first attempt
const ABANDONED_MS = 60 * 60000;     // started and no result after an hour = DNF
const START_SAME_MS = 2000;          // a run that says it started this close to the first start is that start's run

/** Each driver's counted run for a daily: the run of their first start (attempts), else the FIRST one to reach the
 *  server. Not simply the one the app says started first: that time is the app's word (startedAt, up to 6 h back), so a
 *  better run sent later could claim to be the first. But the first start itself was recorded from the live feed while
 *  that run was under way (its startedAt, before anyone knew how it would end), so a run whose startedAt is that one
 *  (to START_SAME_MS) is that run, whenever it arrives: a finished Rally Weekend run waits for the game's official result
 *  (up to 30 min, app.py OFFICIAL_WAIT_S) and reaches the server after the practice runs driven meanwhile (12 Nov 2026:
 *  a P3 shown as an abandoned start). While it is on its way (a later run in, none of that start), no DNF before
 *  ABANDONED_MS. The app sends its runs in the order driven (queued ones before a new one, from 0.0.21).
 *  -> {counted: Map steamId -> {run|null, dnf: reason|null}, runCount: every run of the daily, practice too} */
export async function countedRuns(env, date, slot, now = Date.now()) {
  const { results: runs } = await env.DB.prepare(
    `SELECT id, steam_id, status, started_at, created FROM runs WHERE date = ? AND slot = ?
      ORDER BY created ASC, id ASC`).bind(date, slot).all();
  const { results: atts } = await env.DB.prepare('SELECT steam_id, started FROM attempts WHERE date = ? AND slot = ?')
    .bind(date, slot).all();
  const firstStart = new Map(atts.map((a) => [a.steam_id, a.started]));
  const byPlayer = new Map();
  for (const r of runs) {
    if (!byPlayer.has(r.steam_id)) byPlayer.set(r.steam_id, []);
    byPlayer.get(r.steam_id).push(r);
  }
  const out = new Map();
  for (const sid of new Set([...byPlayer.keys(), ...firstStart.keys()])) {
    const list = byPlayer.get(sid) || [];
    const a = firstStart.get(sid);
    // the run of the first start, however late it came (the first one in, of two claiming it)
    const own = a == null ? null : list.find((r) => r.started_at != null && Math.abs(r.started_at - a) <= START_SAME_MS);
    if (own) { out.set(sid, { run: own, dnf: null }); continue; }
    const first = list[0];
    const firstAt = first ? first.started_at || first.created : null;
    // the first run counts, unless there was an earlier start that never produced a result
    if (first && (a == null || a >= firstAt - ATTEMPT_MATCH_MS)) { out.set(sid, { run: first, dnf: null }); continue; }
    // that earlier start: DNF once an hour has passed (until then: still on stage, or its run on its way)
    if (now - a > ABANDONED_MS) out.set(sid, { run: null, dnf: 'abandoned' });
  }
  return { counted: out, runCount: runs.length };
}

/** A run sent without a start time the server can use (startedAt missing, or the PC's clock hours off: startedMs then
 *  gives the time it arrived) can't be matched to its driver's first start, so a finish sent minutes after that start
 *  was left off the board for an hour and then shown as a DNF (DAWID SZPOT 2013, four finishes 13-20 Dec 2026). The
 *  server's own record of the start (attempts) stands in when the run can be that start's: the start came no later than
 *  the run's stage clock allows (to ATTEMPT_MATCH_MS), no longer before it than a Rally Weekend's official result takes
 *  (LATE_RESULT_MS), and no run of that start is in yet. -> that start (ms), or null. */
const LATE_RESULT_MS = 40 * 60000;   // app.py OFFICIAL_WAIT_S (30 min) and slack
export async function attemptStart(env, steamId, date, slot, clockMs, now) {
  const a = await env.DB.prepare('SELECT started FROM attempts WHERE steam_id = ? AND date = ? AND slot = ?')
    .bind(steamId, date, slot).first();
  if (!a) return null;
  const began = now - Math.max(0, clockMs | 0);
  if (a.started > began + ATTEMPT_MATCH_MS || a.started < began - LATE_RESULT_MS) return null;
  const taken = await env.DB.prepare(`SELECT 1 AS x FROM runs WHERE steam_id = ? AND date = ? AND slot = ?
      AND started_at BETWEEN ? AND ?`).bind(steamId, date, slot, a.started - START_SAME_MS, a.started + START_SAME_MS).first();
  return taken ? null : a.started;
}

/** Is run `id` (a row with date, slot, steam_id) its driver's counted run on the free daily, with credits on? (Its
 *  finish bonus: src/credits.js.) */
async function freeDailyCounted(env, run, id) {
  const slot = run.slot || 1;
  if (slot === WAGER.slot || !creditsOn(env, run.date)) return false;
  const mine = (await countedRuns(env, run.date, slot)).counted.get(run.steam_id);
  return !!(mine && mine.run && mine.run.id === id);
}

// ------------------------------------------------------------------ kept copies (src/cache.js)
// A new run, a first start, a report or an admin action drops the copies it changes, so a copy only has to expire for
// what changes by itself: a start that never finishes becomes a DNF after an hour, a driver's name or flag. While a
// day can still change, a board is kept 5 minutes and the stage stats 10; a closed day's copies 30 days.

const FIRST_DAY = '2026-09-28';   // the first day ACR Daily had
const FRESH_MS = 26 * 3600000;   // late runs arrive until 00:30, abandoned starts settle by 01:00
const keepFor = (date, ms) => (Date.now() - dayStart(date) < FRESH_MS ? ms : 30 * 86400000);
const boardKey = (date, slot) => `board:${date}/${slot}`;
const statsKey = (date, slot) => `stats:${date}/${slot}`;
/** Only days ACR Daily had are kept: any other date asked for is built (empty) each time, never stored. */
const keep = (env, date, key, ms, build) =>
  (date >= FIRST_DAY && date <= dayOf(Date.now()) ? cached(env, key, ms, build) : build());

/** A daily's board: best valid run per driver (buildLeaderboard), from the kept copy when there is one. */
const leaderboard = (env, date, slot = 1) =>
  keep(env, date, boardKey(date, slot), keepFor(date, 5 * 60000), () => buildLeaderboard(env, date, slot));
/** A daily's stage statistics (null: no stage). */
const statsCached = (env, date, slot) =>
  keep(env, date, statsKey(date, slot), keepFor(date, 10 * 60000), () => stageStats(env, date, slot));
/** A driver's name, picture or team changed: the last week's kept boards are built again (older ones in their time). */
const dropRecentBoards = (env) => dropBoards(env, Array.from({ length: 7 * DAILIES }, (_, i) =>
  boardKey(dayOf(Date.now() - Math.floor(i / DAILIES) * 86400000), (i % DAILIES) + 1)));
/** A daily's runs changed: its board is built again on the next request (its stats in their time; withStats: now). */
const dropDaily = (env, date, slot, withStats = false) =>
  dropBoards(env, [boardKey(date, slot)], withStats ? [statsKey(date, slot)] : []);
/** Boards (keys) and other copies forgotten: in the database, then where this driver is (/api/leaderboard's, BOARD_S). */
const BOARD_S = 15;
async function dropBoards(env, keys, more = []) {
  const r = await dropCached(env, [...keys, ...more]);
  await dropNearby(keys);
  return r;
}

/** D1 takes 100 bound variables a query at most (a daily with 100+ drivers made its board a 500, 23 Nov 2026):
 *  a list for an IN (...) goes in parts. */
const chunks = (list, size = 90) => Array.from({ length: Math.ceil(list.length / size) }, (_, i) => list.slice(i * size, (i + 1) * size));

async function buildLeaderboard(env, date, slot = 1) {
  const { counted, runCount } = await countedRuns(env, date, slot);
  const ids = [...counted.values()].filter((c) => c.run).map((c) => c.run.id);
  // (each driver's look from the shop, src/shop.js: their colour, badge, frame)
  const rows = [];
  for (const part of chunks(ids)) {
    rows.push(...(await env.DB.prepare(
      `SELECT r.id AS runId, r.steam_id AS steamId, p.name, p.avatar, p.country, r.status, r.reason, r.total_ms AS totalMs,
              r.clock_ms AS clockMs, r.resets, r.created, r.splits, r.flags, r.assists, ${LOOK_COLS}
         FROM runs r JOIN players p ON p.steam_id = r.steam_id ${lookJoin('r.steam_id')}
        WHERE r.id IN (${part.map(() => '?').join(',')}) AND p.banned = 0`).bind(...part).all()).results);
  }
  const looked = (r) => { const l = lookOfRow(r); return l ? { look: l } : {}; };
  const finished = rows.filter((r) => r.status === 'finished').sort((a, b) => a.totalMs - b.totalMs || a.created - b.created);
  const entries = [];
  for (const r of finished) {
    const { splits, reason, flags, assists, ...e } = unlooked(r);
    // (an app time, src/apptime.js, is not shown: only the admin sees it, in the review's flags)
    entries.push({ ...e, rank: entries.length + 1, splits: splits ? JSON.parse(splits) : null,
      assists: unpackAssists(assists), ...looked(r) });
  }
  const leader = entries[0] ? entries[0].totalMs : null;
  for (const e of entries) e.gapMs = e.totalMs - leader;
  // DNF / invalid first runs, and starts that never finished, at the bottom (no rank)
  for (const r of rows.filter((x) => x.status !== 'finished' && x.status !== 'rejected')) {
    entries.push({ runId: r.runId, steamId: r.steamId, name: r.name, avatar: r.avatar, country: r.country,
      status: 'dnf', reason: r.reason, rank: null, totalMs: null, gapMs: null, resets: r.resets, splits: null,
      assists: unpackAssists(r.assists), ...looked(r) });
  }
  const abandoned = [...counted.entries()].filter(([, c]) => c.dnf).map(([sid]) => sid);
  if (abandoned.length) {
    const ps = [];
    for (const part of chunks(abandoned)) {
      ps.push(...(await env.DB.prepare(
        `SELECT p.steam_id, p.name, p.avatar, p.country, ${LOOK_COLS} FROM players p ${lookJoin('p.steam_id')}
          WHERE p.banned = 0 AND p.steam_id IN (${part.map(() => '?').join(',')})`).bind(...part).all()).results);
    }
    for (const p of ps) {
      entries.push({ runId: null, steamId: p.steam_id, name: p.name, avatar: p.avatar, country: p.country,
        status: 'dnf', reason: 'did not finish', rank: null, totalMs: null, gapMs: null, resets: 0, splits: null, ...looked(p) });
    }
  }
  // the drivers' comments on the daily (src/comments.js), with their time or DNF
  const said = entries.length ? await boardComments(env, `${date}/${slot}`) : new Map();
  for (const e of entries) if (said.has(e.steamId)) e.comment = said.get(e.steamId);
  const stats = { attempts: runCount, drivers: entries.length,
    dnfs: entries.filter((e) => e.status === 'dnf').length };   // DNFs on the board (first runs only)
  // (commentsAt: when the comments are shown to everyone; until then the website shows a driver their own)
  return { date, slot, entries, stats, commentsAt: commentsAt(`${date}/${slot}`) };
}


// ------------------------------------------------------------------ stats page

async function stageStats(env, date, slot) {
  const ch = await challengeFor(env, date, slot);
  if (!ch || !ch.route) return null;
  const board = await leaderboard(env, date, slot);
  const ids = board.entries.filter((e) => e.status === 'finished').slice(0, 200).map((e) => e.runId);
  const runs = [];
  for (let i = 0; i < ids.length; i += 50) {   // D1 limits bound parameters per query
    const part = ids.slice(i, i + 50);
    // each run's profile (src/stats.js runProfile, stored when it arrived); only runs from before have to be read
    // from their trace, which costs far more CPU
    const { results } = await env.DB.prepare(
      `SELECT r.id, r.total_ms, r.clock_ms, r.resets, r.profile, CASE WHEN r.profile IS NULL THEN r.trace END AS trace,
              r.sections, r.jumps, p.name, p.country
         FROM runs r JOIN players p ON p.steam_id = r.steam_id WHERE r.id IN (${part.map(() => '?').join(',')})`).bind(...part).all();
    const traces = await Promise.all(results.map((r) => (r.profile ? null : getTrace(env, r))));
    results.forEach((r, i) => {
      runs.push({ runId: r.id, name: r.name, country: r.country, totalMs: r.total_ms, clockMs: r.clock_ms, resets: r.resets,
        profile: r.profile ? JSON.parse(r.profile) : null, trace: traces[i] || [],
        sections: r.sections ? JSON.parse(r.sections) : null, jumps: r.jumps ? JSON.parse(r.jumps) : null });
    });
  }
  return { challenge: ch, ...dailyStats(ch.route, runs, board.entries) };
}

// ------------------------------------------------------------------ Discord bot (src/discord.js)

/** Each daily's heading for Discord, without loading its route: stage (menu name), car, conditions. */
async function dailyHeads(env, date) {
  const out = [];
  for (let slot = 1; slot <= DAILIES; slot++) {
    let s = await env.DB.prepare(`SELECT s.track, s.car, s.weather, s.time, s.set_by, p.name AS set_by_name FROM schedule s
      LEFT JOIN players p ON p.steam_id = s.set_by WHERE s.date = ? AND s.slot = ?`).bind(date, slot).first();
    if (!s) {   // the day's picks are stored by the first request for them
      const ch = await challengeFor(env, date, slot);
      if (!ch) continue;
      s = { track: ch.track, car: ch.car, weather: ch.weather, time: ch.time };
    }
    const r = await env.DB.prepare('SELECT stage_id, length FROM routes WHERE track = ?').bind(s.track).first();
    const parts = stageParts(s.track);
    out.push({ slot, track: s.track, car: s.car, menuName: (r && menuName(r.stage_id)) || parts.stageName,
      rally: parts.rally, surface: parts.surface, lengthM: r ? Math.round(r.length) : null,
      ...describe(s.weather, s.time), ...(s.set_by ? { setBy: { steamId: s.set_by, name: s.set_by_name || 'a driver' } } : {}) });
  }
  return out;
}

const discordGet = (env, key) => env.DB.prepare('SELECT message_id AS id, hash, date, updated FROM discord WHERE key = ?').bind(key).first();
const discordSet = (env, key, id, hash, date) => env.DB.prepare(
  'INSERT OR REPLACE INTO discord (key, message_id, hash, date, updated) VALUES (?, ?, ?, ?, ?)').bind(key, id, hash, date, Date.now()).run();

// the day before is wrapped up at 01:05 UTC: by then late runs (30 min) and abandoned starts (1 h) are settled
const WRAP_AFTER_MS = 65 * 60000;

/** One run of the bot (every 5 minutes): the day before's wrap-up once it is settled, then today's live board (edited in place,
 *  re-posted below anything new). -> what it did, for the logs and the admin endpoint. */
async function discordTick(env, now = Date.now(), force = false) {
  const hook = webhook(env.DISCORD_WEBHOOK_URL, fetch, env.DEV_LOGIN === '1');
  if (!hook) return { skipped: 'DISCORD_WEBHOOK_URL is not set (or not a Discord webhook URL)' };
  const site = (env.SITE_URL || '').replace(/\/+$/, '');
  const today = dayOf(now), yday = dayOf(now - 86400000);
  const board = await discordGet(env, 'board');
  let moveBoard = !board || !board.id || board.date !== today;
  const did = {};
  if (now - dayStart(today) > WRAP_AFTER_MS && !await discordGet(env, 'day:' + yday)) {
    const stages = [];
    for (const head of await dailyHeads(env, yday)) {
      stages.push({ slot: head.slot, head, board: (await leaderboard(env, yday, head.slot)).entries });
    }
    let id = null;
    if (stages.some((s) => s.board.length)) {
      const r = await hook.post(dayMessage({ date: yday, stages, site }));
      if (!r.ok) return { error: `posting the ${yday} results: Discord answered ${r.status}` };
      id = r.id;
      moveBoard = true;
      did.wrapped = yday;
    }
    await discordSet(env, 'day:' + yday, id, null, yday);
  }
  const stages = [];
  for (const head of await dailyHeads(env, today)) {
    stages.push({ slot: head.slot, head, board: (await leaderboard(env, today, head.slot)).entries,
      live: (await getLive(env, today, head.slot)).drivers });
  }
  const msg = boardMessage({ date: today, stages, site });
  const hash = await sha256(JSON.stringify(msg));
  if (!moveBoard && board.hash === hash && !force) return { ...did, board: 'unchanged' };   // force: re-send (a deleted board is re-posted)
  if (!moveBoard) {
    const r = await hook.edit(board.id, msg);
    if (r.ok) {
      await discordSet(env, 'board', board.id, hash, today);
      return { ...did, board: 'edited' };
    }
    if (r.status !== 404) return { ...did, error: `editing the live board: Discord answered ${r.status}` };
  } else if (board && board.id) {
    await hook.remove(board.id);   // the live board moves below what was just posted
  }
  const r = await hook.post(msg);
  if (!r.ok || !r.id) return { ...did, error: `posting the live board: Discord answered ${r.status}` };
  await discordSet(env, 'board', r.id, hash, today);
  return { ...did, board: 'posted' };
}

/** What discordTick posted in #live-timing, published by the bot for the servers that follow the channel (src/discordpublish.js). Off until
 *  DISCORD_BOT_TOKEN is set. */
async function discordPublish(env, now = Date.now()) {
  const hook = webhook(env.DISCORD_WEBHOOK_URL, fetch, env.DEV_LOGIN === '1'), api = faqApi(botToken(env), env.DISCORD_GUILD_ID);
  if (!hook || !api) return {};
  const today = dayOf(now), yday = dayOf(now - 86400000);
  return publishPosted({ hook, api, now, keys: ['day:' + yday, 'board'],
    store: { get: (key) => discordGet(env, key), set: (key, id, hash) => discordSet(env, key, id, hash, today) } });
}

/** The bot's token as pasted into the secret: a stray newline / space or a "Bot " in front would otherwise read as
 *  "not set" (the APIs check its shape) and turn the whole bot off without a word. */
const botToken = (env) => String(env.DISCORD_BOT_TOKEN || '').trim().replace(/^Bot\s+/i, '');

/** The Discord server Events for the two dailies (src/discordevents.js): only with DISCORD_DAILY_EVENTS = "1"; off,
 *  the ones still up are deleted (src/discordevents.js removeEvents). Off until DISCORD_BOT_TOKEN is set. */
async function discordEvents(env, now = Date.now()) {
  const api = eventsApi(botToken(env), env.DISCORD_GUILD_ID);
  if (!api) return { skipped: 'DISCORD_BOT_TOKEN (or DISCORD_GUILD_ID) is not set' };
  const store = { get: (key) => discordGet(env, key), set: (key, id, state, date) => discordSet(env, key, id, state, date) };
  if (env.DISCORD_DAILY_EVENTS !== '1') {
    return removeEvents({ api, now, store, slots: Array.from({ length: DAILIES }, (_, i) => i + 1) });
  }
  return syncEvents({ api, now, site: (env.SITE_URL || '').replace(/\/+$/, ''), image: 'data:image/png;base64,' + ICON_PNG,
    heads: (date) => dailyHeads(env, date), slots: Array.from({ length: DAILIES }, (_, i) => i + 1),
    store: { get: (key) => discordGet(env, key), set: (key, id, state, date) => discordSet(env, key, id, state, date) } });
}

/** The FAQ message in #faq (src/discordfaq.js), as the bot; off until DISCORD_BOT_TOKEN is set. */
async function discordFaq(env) {
  const api = faqApi(botToken(env), env.DISCORD_GUILD_ID);
  if (!api) return { skipped: 'DISCORD_BOT_TOKEN (or DISCORD_GUILD_ID) is not set' };
  return syncFaq({ api, site: (env.SITE_URL || '').replace(/\/+$/, ''), hashOf: sha256,
    store: { get: (key) => discordGet(env, key), set: (key, id, hash) => discordSet(env, key, id, hash, dayOf(Date.now())) } });
}

/** /event set up on Discord (src/discordrsvp.js): tables, Public Key, the command, the Interactions Endpoint URL; once.
 *  Off until DISCORD_BOT_TOKEN is set. */
async function discordCommands(env) {
  const api = rsvpApi(botToken(env), env.DISCORD_GUILD_ID);
  if (!api) return { skipped: 'DISCORD_BOT_TOKEN (or DISCORD_GUILD_ID) is not set' };
  const site = (env.SITE_URL || '').replace(/\/+$/, '');
  return syncCommands({ api, hashOf: sha256, endpoint: /^https:\/\//.test(site) ? site + '/discord/interactions' : '',
    ensure: () => env.DB.batch([...RSVP_TABLES, ...TEAM_TABLES].map((sql) => env.DB.prepare(sql))), global: TEAM_COMMANDS,
    store: { get: (key) => discordGet(env, key), set: (key, id, hash) => discordSet(env, key, id, hash, dayOf(Date.now())) } });
}

/** Event cards queued in discord_events (channel_id 'queued'), posted by the bot (src/discordrsvp.js postQueued). One
 *  small read a run while nothing waits (the table only has the cards; the cron runs every 5 minutes). */
async function discordQueued(env, now = Date.now()) {
  const rsvp = rsvpApi(botToken(env), env.DISCORD_GUILD_ID), chat = faqApi(botToken(env), env.DISCORD_GUILD_ID);
  if (!rsvp || !chat) return {};
  let queued;
  try {
    queued = (await env.DB.prepare("SELECT * FROM discord_events WHERE channel_id = ? OR channel_id LIKE ?")
      .bind(QUEUED, QUEUED + ':%').all()).results;
  } catch { return {}; }                        // (no table yet: made with /event's set-up)
  if (!queued.length) return {};
  const store = rsvpStore(env);
  return postQueued({ now, site: (env.SITE_URL || '').replace(/\/+$/, ''),
    api: { channels: chat.channels, post: chat.post, createScheduled: rsvp.createScheduled },
    store: { queued: async () => queued, setScheduled: store.setScheduled,
      posted: (id, ch) => env.DB.prepare('UPDATE discord_events SET channel_id = ? WHERE id = ?').bind(ch, id).run() } });
}

/** A day's two dailies for Discord, each with its timing sheet: the copy everybody gets, so a command costs the database next to nothing. */
async function dailySheets(env, date) {
  const heads = await nearby(`heads:${date}`, 300, () => dailyHeads(env, date));
  return Promise.all(heads.map(async (head) => ({ slot: head.slot, head,
    board: (await nearby(boardKey(date, head.slot), BOARD_S, () => leaderboard(env, date, head.slot), { lastGood: 600 })).entries })));
}
/** The last day whose results are final. */
const settledDay = (now) => dayOf(now - 86400000 * (now - dayStart(dayOf(now)) > WRAP_AFTER_MS ? 1 : 2));

/** The channels that follow some teams (/results-channel, src/discordteams.js): the last settled day's results, once each. */
async function discordTeams(env, now = Date.now()) {
  const api = faqApi(botToken(env), env.DISCORD_GUILD_ID);
  if (!api) return {};
  const day = settledDay(now);
  try {
    return await postTeamResults({ api, store: teamStore(env), day, now, site: (env.SITE_URL || '').replace(/\/+$/, ''), stages: () => dailySheets(env, day) });
  } catch (e) {
    if (/no such table/.test(String(e && e.message))) return {};   // (made with the commands' set-up)
    throw e;
  }
}

/** The event cards' data (discord_events, discord_rsvps: migration 0037). */
function rsvpStore(env) {
  return {
    create: async (ev) => (await env.DB.prepare(`INSERT INTO discord_events (guild_id, channel_id, title, description, location,
      starts, ends, created_by, created_by_name, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(ev.guild_id, ev.channel_id,
      ev.title, ev.description, ev.location, ev.starts, ev.ends, ev.created_by, ev.created_by_name, ev.created).run()).meta.last_row_id,
    get: (id) => env.DB.prepare('SELECT * FROM discord_events WHERE id = ?').bind(id).first(),
    setScheduled: (id, sid) => env.DB.prepare('UPDATE discord_events SET scheduled_id = ? WHERE id = ?').bind(sid, id).run(),
    answer: (id, userId, name, answer, now) => (answer
      ? env.DB.prepare(`INSERT INTO discord_rsvps (event_id, user_id, name, answer, updated) VALUES (?, ?, ?, ?, ?)
          ON CONFLICT (event_id, user_id) DO UPDATE SET name = excluded.name, answer = excluded.answer, updated = excluded.updated`)
        .bind(id, userId, name, answer, now).run()
      : env.DB.prepare('DELETE FROM discord_rsvps WHERE event_id = ? AND user_id = ?').bind(id, userId).run()),
    rsvps: async (id) => (await env.DB.prepare('SELECT user_id, answer FROM discord_rsvps WHERE event_id = ? ORDER BY updated, user_id')
      .bind(id).all()).results,
  };
}

/** POST /discord/interactions: /event, its form and the cards' buttons (src/discordrsvp.js). Only Discord's signed calls. */
async function discordInteraction(req, env, ctx) {
  const body = await req.text();
  // the application's Public Key: the secret if set, else the one the bot read from Discord (src/discordrsvp.js syncCommands)
  const key = (env.DISCORD_PUBLIC_KEY || '').trim() || ((await discordGet(env, 'app')) || {}).hash;
  const ok = await verifySignature(key, req.headers.get('X-Signature-Ed25519'),
    req.headers.get('X-Signature-Timestamp'), body);
  if (!ok) return new Response('invalid request signature', { status: 401 });
  let it;
  try { it = JSON.parse(body); } catch { return new Response('bad json', { status: 400 }); }
  const now = Date.now(), api = rsvpApi(botToken(env), env.DISCORD_GUILD_ID), site = (env.SITE_URL || '').replace(/\/+$/, '');
  const days = { today: dayOf(now), yesterday: dayOf(now - 86400000) }, settled = settledDay(now);
  const { response, after } = await handleTeamCommand(it, { store: teamStore(env), now, days, settled,
    edit: (appId, token, msg) => (api ? api.editOriginal(appId, token, msg) : { ok: false, status: 0 }),
    results: async (date, teams) => teamsMessage({ date, stages: await dailySheets(env, date), site, teams, final: date <= settled }).message }) ||
    await handleInteraction(it, { store: rsvpStore(env), now, api, site });
  if (after) ctx.waitUntil(after().then((r) => { if (r && /^not/.test(String(r.scheduled || r.card || r))) console.error('discord event', r); })
    .catch((e) => console.error('discord event', e)));
  return new Response(JSON.stringify(response), { headers: { 'Content-Type': 'application/json' } });
}

/** #stream on Discord: ACR Daily live on Twitch, posted once per stream (src/twitchdiscord.js). */
async function discordStream(env, now = Date.now()) {
  const status = await twitchStatus(env);
  return syncStream({ status, api: faqApi(botToken(env), env.DISCORD_GUILD_ID), now,
    channelName: env.TWITCH_DISCORD_CHANNEL || 'stream', ping: env.TWITCH_DISCORD_PING || '',
    store: { get: (key) => discordGet(env, key), set: (key, id, hash, note) => discordSet(env, key, id, hash, note) } });
}

/** #changelog on Discord: each version out (LATEST_VERSION and older) posted once, oldest first, by the FAQ's bot
 *  (src/changelog.js). */
async function discordChangelog(env) {
  const api = faqApi(botToken(env), env.DISCORD_GUILD_ID);
  if (!api) return { skipped: 'DISCORD_BOT_TOKEN (or DISCORD_GUILD_ID) is not set' };
  return syncChangelogs({ api, latest: latestVersion(env), site: (env.SITE_URL || '').replace(/\/+$/, ''), hashOf: sha256,
    channel: (a) => botChannel(a, CHANGELOG_CHANNEL, "What's new in each version of the app. Posted by the bot."),
    // (a refusal's words kept in the row's date column: readable in the database, the logs aren't kept)
    store: { get: (key) => discordGet(env, key), set: (key, id, hash, note) => discordSet(env, key, id, hash, note || dayOf(Date.now())) } });
}

// ------------------------------------------------------------------ live positions

// a driver disappears from the map 30 s after their last update (15 until 1 Jan 2027: two positions the database refused, and a car on the stage
// was gone from the map and from WATCH)
const LIVE_STALE_MS = 30000;
const LIVE_KEEP_DONE_MS = 60000;  // a finish / DNF stays on the map for a minute
const LIVE_SET = `ON CONFLICT (steam_id, date, slot) DO UPDATE SET x = excluded.x, z = excluded.z, progress = excluded.progress,
  total_ms = excluded.total_ms, resets = excluded.resets, state = excluded.state, updated = excluded.updated`;
/** What the app sends of its car on the stage, as `live` keeps it: [x, z, progress, total_ms, resets]. */
function carAt(b) {
  const n = (v) => (typeof v === 'number' && Number.isFinite(v) ? v : 0);
  return [n(b.x), n(b.z), Math.max(0, Math.min(1, n(b.progress))), Math.round(n(b.totalMs)), n(b.resets) | 0];
}

/** The app's token as `sessions` keeps it, for a position told to the database in one question (postLiveQuick, ttPosition, eventPosition). null: none,
 *  the website's cookie, a party's seat: the ways below know them. */
const appSession = async (req) => (bearerToken(req) && !req.headers.has('X-ACR-Seat') ? sha256(bearerToken(req)) : null);

/** A position on a daily already under way, in one question instead of 6 or 7: the row goes in only if postLive has nothing else to do (their start
 *  is in, their flag known) and nothing to refuse (it is that start's run, none before it, the stake in when it started). -> the answer, or null:
 *  not taken here, and postLive does as ever. */
async function postLiveQuick(req, env) {
  const token = await appSession(req), b = token && await req.clone().json().catch(() => null);
  const c = b && parseChallengeId(b.challengeId), now = Date.now(), clock = b ? Number(b.totalMs) : NaN;
  if (!c || c.date !== dayOf(now) || !(Number(b.startedAt) > 0) || !(clock >= 0 && clock < 4 * 3600000)) return null;
  if (tooOld(env, req, null, c.date) || wagerTooOld(env, req, null, c.date, c.slot)) return null;
  const staked = c.slot === WAGER.slot && creditsOn(env, c.date) ? 1 : 0;
  const r = await env.DB.prepare(`INSERT INTO live (steam_id, date, slot, x, z, progress, total_ms, resets, state, updated)
      SELECT a.steam_id, a.date, a.slot, ?10, ?11, ?12, ?13, ?14, ?15, ?4
      FROM sessions s JOIN players p ON p.steam_id = s.steam_id JOIN attempts a ON a.steam_id = s.steam_id AND a.date = ?2 AND a.slot = ?3
      WHERE s.token_hash = ?1 AND ABS(a.started - ?5) <= ?6 AND (?7 IS NULL OR p.country_set IS NOT NULL OR p.country = ?7)
        AND NOT EXISTS (SELECT 1 FROM runs r WHERE r.steam_id = a.steam_id AND r.date = a.date AND r.slot = a.slot AND COALESCE(r.started_at, r.created) < ?5 - ?6)
        AND (?8 = 0 OR EXISTS (SELECT 1 FROM wagers w WHERE w.date = a.date AND w.slot = a.slot AND w.steam_id = a.steam_id AND w.created <= ?4 - ?9))
      ${LIVE_SET}`)
    .bind(token, c.date, c.slot, now, startedMs(b.startedAt, now), START_SAME_MS, (b.country && countryCode(b.country)) || null, staked, clock,
      ...carAt(b), ['live', 'finished', 'dnf'].includes(b.state) ? b.state : 'live').run();
  if (!r.meta.changes) return null;
  return json(b.others ? { ok: true, drivers: (await liveNow(env, c.date, c.slot)).drivers } : { ok: true });
}

async function postLive(req, env) {
  const quick = await postLiveQuick(req, env);
  if (quick) return quick;
  const player = await playerFrom(req, env);
  if (!player) return err('sign in with Steam first', 401);
  const b = await req.json().catch(() => null);
  const c = b && parseChallengeId(b.challengeId);
  if (!c || c.date !== dayOf(Date.now())) return err('bad challenge');
  // an old app's start would be recorded as the daily's first attempt, and its run then refused
  const old = tooOld(env, req, null, c.date) || wagerTooOld(env, req, null, c.date, c.slot);
  if (old) return old;
  // the wager daily: only a driver who staked, on a run started after the stake (src/credits.js). When the run started:
  // by the server's clock, now less the stage clock the app sends (its PC's clock may be off: a driver's an hour behind
  // made every run of his "start before his stake", 21 Nov 2026, report #523), else the app's startedAt as before
  const now0 = Date.now(), clock = Number(b.totalMs);
  const seenStart = Number.isFinite(clock) && clock >= 0 && clock < 4 * 3600000 ? now0 - clock : startedMs(b.startedAt, now0);
  const gate = await wagerGate(env, player.steam_id, c.date, c.slot, seenStart);
  if (gate) return err(gate.error, gate.status);
  const state = ['live', 'finished', 'dnf'].includes(b.state) ? b.state : 'live';
  if (state === 'live') {   // the first start of this daily: the run that started then is the one that counts
    const ins = await env.DB.prepare('INSERT OR IGNORE INTO attempts (steam_id, date, slot, started) VALUES (?, ?, ?, ?)')
      .bind(player.steam_id, c.date, c.slot, startedMs(b.startedAt, Date.now())).run();
    if (ins.meta.changes) await dropCached(env, [boardKey(c.date, c.slot)]);   // a start that never ends is a DNF on it
  }
  if (b.country && !player.seat) await setCountry(env, player.steam_id, b.country);   // (a seat: the game's profile is the host's)
  // only the run that counts is on the stage for the others (the map, the stream overlay, WATCH): a run after the
  // first start (practice: the daily driven again, after a finish or a DNF) is not shown (the user, 29 Nov 2026: "I
  // only want to see people on stage who are doing a VALID daily")
  if (!(await countingRun(env, player.steam_id, c.date, c.slot, b.startedAt))) {
    await env.DB.prepare(`DELETE FROM live WHERE steam_id = ? AND date = ? AND slot = ? AND state = 'live'`)
      .bind(player.steam_id, c.date, c.slot).run();
    return json(b.others ? { ok: true, practice: true, drivers: (await liveNow(env, c.date, c.slot)).drivers }
      : { ok: true, practice: true });
  }
  await env.DB.prepare(
    `INSERT INTO live (steam_id, date, slot, x, z, progress, total_ms, resets, state, updated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ${LIVE_SET}`)
    .bind(player.steam_id, c.date, c.slot, ...carAt(b), state, Date.now()).run();
  // an app showing the others on its displays gets them with its own position: one request, not two
  return json(b.others ? { ok: true, drivers: (await liveNow(env, c.date, c.slot)).drivers } : { ok: true });
}

/** Is the run the app reports (its startedAt) the driver's counting one on this daily: the run of their first start
 *  (attempts, to START_SAME_MS: the same app clock both times), with no run of theirs in before it? An app that sends
 *  no startedAt can't be told: taken, as before. */
export async function countingRun(env, steamId, date, slot, startedAt) {
  if (startedAt == null || !Number.isFinite(Number(startedAt)) || Number(startedAt) <= 0) return true;
  const start = startedMs(startedAt, Date.now());
  const a = await env.DB.prepare('SELECT started FROM attempts WHERE steam_id = ? AND date = ? AND slot = ?')
    .bind(steamId, date, slot).first();
  if (a && Math.abs(a.started - start) > START_SAME_MS) return false;
  const before = await env.DB.prepare(`SELECT 1 AS x FROM runs WHERE steam_id = ? AND date = ? AND slot = ?
      AND COALESCE(started_at, created) < ? LIMIT 1`).bind(steamId, date, slot, start - START_SAME_MS).first();
  return !before;
}

/** Who is on a daily's stage right now; slot null = both dailies in one go (the website), each driver with their slot. */
async function getLive(env, date, slot = null) {
  const now = Date.now();
  const bySlot = slot == null ? [] : [slot];
  const { results } = await env.DB.prepare(
    `SELECT l.steam_id AS steamId, l.slot, p.name, p.country, p.avatar, l.x, l.z, l.progress, l.total_ms AS totalMs, l.resets,
            l.state, l.updated, ${LOOK_COLS}
       FROM live l JOIN players p ON p.steam_id = l.steam_id ${lookJoin('l.steam_id')}
      WHERE l.date = ?${bySlot.length ? ' AND l.slot = ?' : ' AND l.slot < 90'} AND p.banned = 0
        AND ((l.state = 'live' AND l.updated > ?) OR (l.state != 'live' AND l.updated > ?))
      ORDER BY l.progress DESC`).bind(date, ...bySlot, now - LIVE_STALE_MS, now - LIVE_KEEP_DONE_MS).all();
  // (each driver's look from the shop: their colour on the map, their frame and badge; their team's tag)
  const drivers = results.map((r) => {
    const look = lookOfRow(r), d = unlooked(r);
    return look ? { ...d, look } : d;
  });
  return { date, slot, now, drivers };
}
/** getLive for whoever asks: the same for everybody, so one answer for LIVE_COPY_S (cache.js nearby), its `now` always this moment's. A date that
 *  is none (it comes from the address) keeps no copy. */
const liveNow = async (env, date, slot = null) => ({ ...await (/^\d{4}-\d{2}-\d{2}$/.test(date)
  ? nearby(`live:${date}/${slot ?? 'all'}`, LIVE_COPY_S, () => getLive(env, date, slot)) : getLive(env, date, slot)), now: Date.now() });

// ------------------------------------------------------------------ app versions
// The board only takes runs judged the same way: from MIN_APP_VERSION of the app on (for dailies from MIN_APP_FROM on,
// so a day already under way keeps the apps it started with). Older apps get 426 and their UPDATE bar.
// Public builds (0.0.1 on) say "public" in their User-Agent ("ACR-Daily/0.0.1 public"). The test builds before them
// were numbered 0.1.0 to 0.15.1, above the public ones, so they are told apart by that and refused like old apps.

const verParts = (v) => String(v || '').split('.').map((x) => parseInt(x, 10) || 0);

/** '0.14.1' < '0.14.2' < '0.15' (missing parts count as 0). */
export function olderThan(v, min) {
  const a = verParts(v), b = verParts(min);
  for (let i = 0; i < Math.max(a.length, b.length); i++) {
    if ((a[i] || 0) !== (b[i] || 0)) return (a[i] || 0) < (b[i] || 0);
  }
  return false;
}

/** The app's version: the one in the run, else its User-Agent ("ACR-Daily/0.0.1 public"); null if neither. */
export function appVersionOf(req, body) {
  if (body && typeof body.appVersion === 'string' && /^\d+(\.\d+)*$/.test(body.appVersion)) return body.appVersion;
  const m = (req.headers.get('User-Agent') || '').match(/ACR-Daily\/(\d+(?:\.\d+)*)/);
  return m ? m[1] : null;
}

/** A public build of the app (0.0.1 on), not one of the test builds before it. */
export const publicBuild = (req) => /^ACR-Daily\/[\d.]+ public\b/.test(req.headers.get('User-Agent') || '');

/** The oldest app taken for a daily's date (null: anything else, the newest rule), and from which day: {min, from}, min null
 *  when none. A day before MIN_APP_FROM keeps the rule before it (MIN_APP_BEFORE from MIN_APP_BEFORE_FROM on), so a new
 *  minimum set for tomorrow doesn't lift today's. */
export function minApp(env, date) {
  if (!date || !env.MIN_APP_FROM || date >= env.MIN_APP_FROM) return { min: env.MIN_APP_VERSION || null, from: env.MIN_APP_FROM || null };
  const from = env.MIN_APP_BEFORE_FROM || null;
  return env.MIN_APP_BEFORE && (!from || date >= from) ? { min: env.MIN_APP_BEFORE, from } : { min: null, from: null };
}

/** The 426 answer for an app too old to send this (date = the daily's, null = anything else), or null if it may. */
/** The second sentence of an API message: translated on its own (tools/i18n/extract.py lists it as one). */
const apiTail = (s) => s;

export function tooOld(env, req, body, date) {
  const { min } = minApp(env, date);
  if (!min) return null;
  const v = appVersionOf(req, body);
  // "invalid" makes the test builds up to 0.14.1 drop the run from their retry queue (it would never be taken)
  if (!publicBuild(req)) {
    return err(`invalid run: this ACR Daily (${v || 'unknown version'}) is a test build from before the public release. ` +
      apiTail(`Download the app at ${(env.SITE_URL || '').replace(/^https?:\/\//, '') || 'the website'}.`), 426);
  }
  if (v && !olderThan(v, min)) return null;
  return err(`invalid run: ACR Daily ${v || '(unknown version)'} is too old for the leaderboard. ` +
    apiTail(`Update to ${min} or newer (UPDATE button in the app, or the website).`), 426);
}

/** The wager daily (credits on): only apps from CREDITS_MIN_APP on stake at DRIVE and know it needs one; older ones
 *  get 426 (and their UPDATE bar) for it. -> the answer, or null if it may. */
export function wagerTooOld(env, req, body, date, slot) {
  const min = env.CREDITS_MIN_APP;
  if (!min || slot !== WAGER.slot || !creditsOn(env, date)) return null;
  const v = appVersionOf(req, body);
  if (v && !olderThan(v, min)) return null;
  return err(`invalid run: ACR Daily ${v || '(unknown version)'} can't drive the wager daily (SS${WAGER.slot}). ` +
    apiTail(`Update to ${min} or newer (UPDATE button in the app, or the website).`), 426);
}

// ------------------------------------------------------------------ auth

const SESSION_COOKIE = 'acr_session';
const cookieToken = (req) => ((req.headers.get('Cookie') || '').match(/(?:^|;\s*)acr_session=([0-9a-f]{64})(?:;|$)/) || [])[1] || null;
const bearerToken = (req) => ((req.headers.get('Authorization') || '').match(/^Bearer\s+([0-9a-f]{64})$/) || [])[1] || null;

/** The signed-in player: the app's Bearer token, or the website's session cookie (src/leaguepages.js pages). */
async function playerFrom(req, env) {
  const seat = actingFor(req);                         // (a hotseat party's: the host's app, for this driver: src/party.js)
  if (seat) return seat;
  const token = bearerToken(req) || cookieToken(req);
  if (!token) return null;
  const hash = await sha256(token), cache = mayKeepMe(req) ? nearCopies() : null;
  const hit = cache && await cache.match(meCopy(hash)).catch(() => null);
  if (hit) return hit.json();
  const me = await (env.DB.primary || env.DB).prepare(   // (never a read replica: one without a sign-in of just now would say 401. src/replicas.js)
    'SELECT p.* FROM sessions s JOIN players p ON p.steam_id = s.steam_id WHERE s.token_hash = ?')
    .bind(hash).first();
  // (nobody found is never kept: an app told 401 forgets its sign-in)
  if (me && cache) {
    await cache.put(meCopy(hash), new Response(JSON.stringify(me), { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'max-age=30' } }))
      .catch((e) => console.error('player copy', e));
  }
  return me;
}

// The signed-in driver's own row, 30 s in Cloudflare's copies where they are (1 Jan 2027: one question in eight was this one). Only for what is looked
// at in the API and the replays' commits; whatever is done reads the database, and once it is answered the copy goes, so a new name or picture
// shows at once (not with a position every 5 s: a driver on a stage would never have one). A ban, or a sign-out on another device: 30 s late at most.
const nearCopies = () => (typeof caches !== 'undefined' && caches.default ? caches.default : null);
const meCopy = (hash) => `https://acrdaily.com/_kept/player/${hash}`;
function mayKeepMe(req) {
  const path = new URL(req.url).pathname;
  return !req.headers.has('X-ACR-Seat') && (req.method === 'GET' ? path.startsWith('/api/') : req.method === 'POST' && path === '/api/replays/commit');
}
const forgetMe = async (hash) => nearCopies() && nearCopies().delete(meCopy(hash)).catch(() => false);

/** A request signed in with the website's cookie must come from this site's own pages (Origin), so another site can't
 *  act for a signed-in visitor. The app's Bearer token is never sent by a browser on its own. */
const sameSite = (req, url) => !!bearerToken(req) || !req.headers.get('Origin') || req.headers.get('Origin') === url.origin;

/** A website sign-in's way back: a path on this site only. */
const safeNext = (s) => (typeof s === 'string' && /^\/[\w\-/.?=&%]*$/.test(s) && !s.startsWith('//') ? s : '/rallies');
const sessionCookie = (token, url) => `${SESSION_COOKIE}=${token}; Path=/; HttpOnly; SameSite=Lax; Max-Age=31536000` +
  (url.protocol === 'https:' ? '; Secure' : '');

/** A driver's look changed (the shop, a Twitch sub): today's timing sheets cached are dropped. */
const looksChanged = (env) => () => dropCached(env, Array.from({ length: DAILIES }, (_, i) => boardKey(dayOf(Date.now()), i + 1)));

/** CAREER is on (CAREER_FROM in wrangler.toml, the first day; empty = off: no championships made, no API). */
const careerOn = (env, t) => !!env.CAREER_FROM && t >= Date.parse(env.CAREER_FROM);

function isAdmin(req, env) {
  const key = (env.ADMIN_KEY || '').trim();   // a pasted secret often carries a stray newline
  return key.length >= 24 && req.headers.get('Authorization') === `Bearer ${key}`;
}

/** The bug reports' own key (REPORTS_KEY, header X-Reports-Key): /api/admin/reports and nothing else, for whoever reads
 *  the reports (the daily agent) without the rest of the admin's powers. */
function isReportsKey(req, env) {
  const key = (env.REPORTS_KEY || '').trim();
  return key.length >= 24 && req.headers.get('X-Reports-Key') === key;
}

// ---- sign-in tickets. What a sign-in needs until Steam has answered (its state; the app's port and challenge, or the
// website's page to go back to) travels in the address Steam sends the browser back to, signed and good for ten
// minutes, instead of a row: opening a sign-in writes nothing, so nobody can fill the database by opening it over and
// over. The first row is written once Steam has confirmed the sign-in, and it keeps the same answer from being used twice.
const TICKET_MS = 600000;
const utf8 = new TextEncoder();
const b64url = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
async function ticketSig(env, payload) {
  const key = await crypto.subtle.importKey('raw', utf8.encode(`sign-in|${env.ADMIN_KEY || 'dev'}`), { name: 'HMAC', hash: 'SHA-256' },
    false, ['sign']);
  return b64url(new Uint8Array(await crypto.subtle.sign('HMAC', key, utf8.encode(payload))));
}

/** t: {s: the sign-in's state, p + c: the app's port and challenge | n: the website's page} -> the ticket. */
export async function signInTicket(env, t, now = Date.now()) {
  const payload = b64url(utf8.encode(JSON.stringify({ ...t, e: now + TICKET_MS })));
  return `${payload}.${await ticketSig(env, payload)}`;
}

/** A ticket back from Steam -> what it carries, or null (not ours, changed, or over ten minutes old). */
export async function readTicket(env, ticket, now = Date.now()) {
  const [payload, sig, extra] = String(ticket || '').split('.');
  if (!payload || !sig || extra !== undefined || sig !== await ticketSig(env, payload)) return null;
  try {
    const t = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(payload.replace(/-/g, '+').replace(/_/g, '/')), (ch) => ch.charCodeAt(0))));
    return t && typeof t.s === 'string' && (t.n || t.p) && Number(t.e) > now ? t : null;
  } catch {
    return null;
  }
}

/** Steam (or the dev stand-in) has confirmed a sign-in: its row, once only. -> false if this one was used already. */
async function firstAnswer(env, t) {
  await env.DB.prepare('DELETE FROM logins WHERE created < ?').bind(Date.now() - TICKET_MS).run();
  const r = await env.DB.prepare('INSERT OR IGNORE INTO logins (state, created, port, challenge) VALUES (?, ?, ?, ?)')
    .bind(t.s, Date.now(), t.p || null, t.c || null).run();
  return r.meta.changes > 0;
}

/** The driver signed in: their player row (Steam's name and picture) and a new session. -> {steamId, name, avatar, token} */
async function completeLogin(env, steamId, devName) {
  const prof = devName ? { name: devName, avatar: null } : await steamProfile(steamId, env);
  const now = Date.now();
  // Steam's name and picture, kept; the ones shown stay the driver's own when they set them (src/drivers.js)
  const p = await env.DB.prepare(
    `INSERT INTO players (steam_id, name, avatar, created, steam_name, steam_avatar) VALUES (?1, ?2, ?3, ?4, ?2, ?3)
     ON CONFLICT (steam_id) DO UPDATE SET steam_name = excluded.steam_name, steam_avatar = excluded.steam_avatar,
       name = COALESCE(players.custom_name, excluded.name),
       avatar = CASE WHEN players.avatar_set IS NOT NULL THEN players.avatar ELSE excluded.avatar END
     RETURNING name, avatar`).bind(steamId, prof.name, prof.avatar, now).first();
  const shown = { name: (p && p.name) || prof.name, avatar: p ? p.avatar : prof.avatar };
  const token = randomToken();
  await env.DB.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, ?)').bind(await sha256(token), steamId, now).run();
  return { ...shown, steamId, token };
}

/** LINK STEAM's way back (the ticket has the email account, l): that account becomes the Steam one just proved. Only for
 *  the browser still signed in to it: a link started by someone else and finished here moves nothing. -> why not, or null. */
async function linkTicket(req, env, t, steamId) {
  if (!t.l) return null;
  const me = await playerFrom(req, env);
  if (!me || me.steam_id !== t.l) return 'Sign in to your email account first, then link Steam from your driver page.';
  const there = await env.DB.prepare('SELECT banned FROM players WHERE steam_id = ?').bind(steamId).first();
  if (me.banned || (there && there.banned)) return 'This account is banned.';
  await linkSteam(env, t.l, steamId, await steamProfile(steamId, env), Date.now());
  await looksChanged(env)();                           // (today's timing sheets have the old id in them)
  const on = await env.DB.prepare('SELECT token_hash FROM sessions WHERE steam_id = ?').bind(steamId).all().catch(() => ({ results: [] }));
  await Promise.all(on.results.map((x) => forgetMe(x.token_hash)));   // (and so have the copies of whoever is signed in to it: the app)
  return null;
}

/** A sign-in started on the website: the session goes into a cookie, and back to the page. */
function webSignedIn(token, next, url) {
  return new Response(null, { status: 302, headers: { Location: safeNext(next), 'Set-Cookie': sessionCookie(token, url) } });
}

/** The app's sign-in done: the token waits in its row for the app, and the browser goes back to the app on this PC with
 *  a one-time code (only its hash kept). */
async function appSignedIn(env, state, port, prof) {
  const code = randomToken();
  await env.DB.prepare('UPDATE logins SET token = ?, steam_id = ?, name = ?, code = ? WHERE state = ?')
    .bind(prof.token, prof.steamId, prof.name, await sha256(code), state).run();
  return new Response(null, { status: 302, headers: { Location: `http://127.0.0.1:${port}/signed-in?state=${encodeURIComponent(state)}&code=${code}`,
    'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer' } });
}

// a page of one message (the sign-in's): title and text in English, said in L ({0}...: args, HTML)
const page = (L, title, text, ...args) => html(inLang(L, () => `<!doctype html><html lang="${langTag()}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ACR Daily</title><link rel="icon" href="${FAVICON}"><style>.brandmark{display:block;height:96px;width:auto;margin:12px auto 4px}</style>
<body style="background:#0A0A0C;color:#FFFFFF;font:18px system-ui;display:grid;place-items:center;height:100vh;margin:0">
<div style="text-align:center;padding:16px;border-top:4px solid #E30613">${logoSvg()}<h1 style="margin:16px 0 8px">${tr(title, ...args)}</h1><p style="color:#D8D8DE">${tr(text, ...args)}</p></div>`));

const escapeHtml = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// ------------------------------------------------------------------ handlers

const SAME_RUN_MS = 2 * 3600000;
/** The rows that are this very run, as a WHERE. An app sends a run again when its first answer was an error or never came: it is stored once, and
 *  the steps its first time never got to are done then (1 Jan 2027, the database refusing: 134 rows too many, the counted run without its trace
 *  and its 50 credits). The same start, clock and time; no start time it could use (unsure): the same clock and time within SAME_RUN_MS, or the
 *  start the app said (startedAt, null: none) when its first time could still use it (startedMs: 6 h; the app opened again in the evening).
 *  (the slot, and + before what isn't the driver's own: for the index runs_driver_day, not every driver's DNFs of the day) -> {sql, args} */
const sameRun = ({ steamId, date, slot, status, clockMs, totalMs, startedAt, unsure }, now) => ({
  sql: `steam_id = ? AND date = ? AND slot = ? AND +status = ? AND +total_ms IS ? AND clock_ms IS ? AND ${
    unsure ? '(started_at = ? OR (clock_ms > 0 AND created > ?))' : 'started_at = ?'}`,
  args: [steamId, date, slot, status, totalMs, clockMs, startedAt, ...(unsure ? [now - SAME_RUN_MS] : [])] });

async function submitRun(req, env) {
  const player = await playerFrom(req, env);
  if (!player) return err('sign in with Steam first', 401);
  if (player.banned) return err('this account is banned', 403);
  const len = +(req.headers.get('Content-Length') || 0);
  if (len > MAX_BODY) return err('run too big', 413);
  let sub;
  try { sub = await req.json(); } catch { return err('bad json'); }
  const now = Date.now();
  const cid = parseChallengeId(sub.challengeId);
  if (!cid) return err('missing challenge');
  const { date, slot } = cid;
  const today = dayOf(now);
  if (date !== today && !(date === dayOf(now - LATE_SUBMIT_MS) && now - dayStart(today) < LATE_SUBMIT_MS)) {
    return err('too late: that challenge is over', 409);
  }
  const old = tooOld(env, req, sub, date) || wagerTooOld(env, req, sub, date, slot);
  if (old) return old;
  // the wager daily: only a staked run the server saw on stage (its live start, after the stake: src/credits.js), so
  // a run driven offline can't be sent afterwards, picked for its time
  if (slot === WAGER.slot && creditsOn(env, date)) {
    const started = startedMs(sub.startedAt, now);
    // staked, and seen on stage after the stake: its live start (attempts) passed that check by the server's own clock
    // (postLive), so the PC's startedAt is matched against it alone, never against the server's time (a PC clock off
    // by more than the slack lost every staked run, report #523)
    const gate = await wagerGate(env, player.steam_id, date, slot, null);
    if (gate) return err(gate.error, gate.status);
    const a = await env.DB.prepare('SELECT started FROM attempts WHERE steam_id = ? AND date = ? AND slot = ?')
      .bind(player.steam_id, date, slot).first();
    if (!a || started < a.started - ATTEMPT_MATCH_MS) {
      return err('invalid run: the server did not see this run on stage (the wager daily takes runs that were live on ' +
        'the map: was ACR Daily offline?)', 409);
    }
  }
  const ch = await challengeFor(env, date, slot);
  if (!ch || !ch.route) return err('no challenge for that day', 409);
  if (sub.track !== ch.track || sub.car !== ch.car) return err('invalid: not the challenge stage/car', 422);
  // a test build's committed run without the game's official time: it doesn't count, and its start is forgotten so the
  // next run can (src/voids.js), however many there are. Public builds are refused it: their rules as before.
  if (sub.status === 'void') {
    if (ch.mode !== 'weekend') return err("invalid run: only Rally Weekend dailies take runs that don't count", 422);
    const v = await voidStart(env, { steamId: player.steam_id, date, slot, startedAt: startedMs(sub.startedAt, now),
      clockMs: sub.clockMs, reason: sub.reason, version: appVersionOf(req, sub), now });
    if (v.error) return err(v.error, v.code);
    await dropCached(env, [boardKey(date, slot)]);
    return json({ ok: true, status: 'void', counted: false, forgot: v.forgot });
  }
  const count = await env.DB.prepare('SELECT COUNT(*) AS n FROM runs WHERE steam_id = ? AND date = ?')
    .bind(player.steam_id, date).first();

  const v = validateRun(sub, routeInfo(ch.route), ch.penaltyMs, ch.mode === 'weekend');
  const status = v.ok ? v.status : 'invalid';
  const reason = v.reason;
  let secs = null, splits = null, temps = null;
  const flags = [...(v.flags || [])];
  if (status === 'finished') {   // for the split standings and the stats page (no checks)
    splits = timesAt(v.trace, { points: ch.route }, SPLITS, ch.penaltyMs);
    secs = sections(v.trace, { points: ch.route });
    temps = tempProfile(v.trace, { points: ch.route });
  }
  const clockMs = v.ok ? v.clockMs : sub.clockMs | 0, totalMs = v.ok ? v.totalMs : null;
  let startedAt = startedMs(sub.startedAt, now);
  const said = startedMs(sub.startedAt, now, Infinity);
  const same = sameRun({ steamId: player.steam_id, date, slot, status, clockMs, totalMs, startedAt: said === now ? null : said, unsure: startedAt === now }, now);
  // (of several the oldest: the one countedRuns counts)
  const before = () => env.DB.prepare(`SELECT id, profile IS NOT NULL AS kept FROM runs WHERE ${same.sql} ORDER BY created, id LIMIT 1`)
    .bind(...same.args).first();
  if (count.n >= MAX_RUNS_PER_DAY && !(await before())) return err('too many runs today', 429);
  if (startedAt === now) {   // (no start time it could use: the server's record of the start, when it is this run's)
    startedAt = (await attemptStart(env, player.steam_id, date, slot, v.ok ? v.clockMs : sub.clockMs, now)) ?? now;
  }
  const res = await env.DB.prepare(
    `INSERT INTO runs (date, slot, steam_id, track, car, status, reason, clock_ms, resets, total_ms, flags, app_version, created,
                       started_at, sections, checks, splits, temps, jumps, assists)
     SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM runs WHERE ${same.sql})`)
    .bind(date, slot, player.steam_id, ch.track, ch.car, status, reason, clockMs,
      v.ok ? v.resets : sub.resets | 0, totalMs, JSON.stringify(flags),
      String(sub.appVersion || '').slice(0, 20), now, startedAt,
      secs ? JSON.stringify(secs) : null, v.checks ? JSON.stringify(v.checks) : null,
      splits ? JSON.stringify(splits) : null, temps ? JSON.stringify(temps) : null,
      status === 'finished' ? JSON.stringify(cleanJumps(sub.jumps, v.clockMs, routeInfo(ch.route).length)) : null,
      packAssists(sub.assists),   // (ABS / TC / cockpit as the app read them: src/assists.js)
      ...same.args)
    .run();
  // (nothing written: it is in already. Every step from here on may run twice, what the driver is owed first)
  const had = res.meta.changes ? null : await before();
  const id = res.meta.changes ? res.meta.last_row_id : had.id;
  await dropDaily(env, date, slot);     // a first run goes on the board; any run changes its run count
  const mine = (await countedRuns(env, date, slot)).counted.get(player.steam_id);
  const counted = !!(mine && mine.run && mine.run.id === id);
  // the app's time for a result the game lost (src/apptime.js): taken as it is, marked
  const appTime = v.ok && v.appTime ? { counted } : null;
  // only a counted run keeps its trace and its profile for the stats page: practice runs are on no board, and the
  // database has 500 MB on the free plan (a trace is ~100 KB)
  if (counted && status === 'finished' && !(had && had.kept)) {
    await storeTrace(env, id, JSON.stringify(v.trace), { profile: JSON.stringify(runProfile(v.trace, ch.route)) });
  }
  // the free daily finished (credits on): its bonus now
  const bonus = counted && status === 'finished' && slot !== WAGER.slot && creditsOn(env, date)
    ? await payFinish(env, player.steam_id, date, slot, now) : 0;
  if (status === 'finished') await keepRunFiles(env, { kind: 'daily', id, steamId: player.steam_id }, sub.modFiles, now);   // (a community track's: which files it was)
  if (!player.seat) await setCountry(env, player.steam_id, sub.country);
  if (!v.ok) return err('invalid: ' + v.reason + (counted ? '' : ' (practice run)'), 422);
  let rank = null;
  if (counted && status === 'finished') {
    try {
      const me = (await leaderboard(env, date, slot)).entries.find((e) => e.runId === id);
      rank = me ? me.rank : null;
    } catch (e) {
      console.error('rank of run', id, e);             // (the run is in: no error for the one thing it can do without)
    }
  }
  return json({ ok: true, id, status, totalMs: status === 'finished' ? v.totalMs : null, rank, counted,
    ...(status !== 'finished' && reason ? { reason } : {}),   // (a DNF's, for the app to say: src/apptime.js)
    ...(bonus ? { credits: bonus } : {}), ...(appTime ? { appTime } : {}) });
}

/** Keep a run's trace (JSON text): in R2 when there is a bucket, else (or if R2 fails) gzipped in its row
 *  (src/traces.js). profile: its stats profile, stored with it. fromRow: the row held the trace before (an older run,
 *  move-traces, fix-run): that copy is replaced. -> true when the trace went to R2. */
async function storeTrace(env, id, text, { profile, fromRow = false } = {}) {
  let inRow = null;
  if (env.TRACES) {
    try {
      await putTrace(env, id, text);
    } catch (e) {
      console.error('trace to R2', id, e);
      inRow = await packTrace(text);
    }
  } else inRow = await packTrace(text);
  if (inRow != null || fromRow || profile !== undefined) {
    const sets = ['trace = ?'], args = [inRow];
    if (profile !== undefined) { sets.push('profile = ?'); args.push(profile); }
    await env.DB.prepare(`UPDATE runs SET ${sets.join(', ')} WHERE id = ?`).bind(...args, id).run();
  }
  return inRow == null;
}

/** A run's jumps, kept only when plausible: [[clockMs, airtimeMs, routeM, kmh], ...] (null when none sent). */
function cleanJumps(j, clockMs, lengthM) {
  if (!Array.isArray(j)) return null;
  const out = [];
  for (const x of j.slice(0, 300)) {
    if (!Array.isArray(x) || x.length < 4 || !x.every((v) => Number.isFinite(v))) continue;
    const [t, dur, m, kmh] = x;
    if (dur < 150 || dur > 3000 || t < 0 || t > clockMs || m < 0 || m > lengthM + 50 || kmh < 0 || kmh > 300) continue;
    out.push([Math.round(t), Math.round(dur), Math.round(m), Math.round(kmh * 10) / 10]);
  }
  return out;
}

/** The app sends time.time() seconds; older apps nothing (then the arrival time stands in, as for one further than `within` from it). */
function startedMs(v, now, within = 6 * 3600000) {
  const n = Number(v);
  if (!Number.isFinite(n) || n <= 0) return now;
  const ms = n < 1e11 ? Math.round(n * 1000) : Math.round(n);
  return Math.abs(ms - now) < within ? ms : now;
}

/** The country the app read from the in-game driver profile: the driver's flag until they pick one on their page. */
async function setCountry(env, steamId, name) {
  const code = countryCode(name);
  if (code) await env.DB.prepare('UPDATE players SET country = ? WHERE steam_id = ? AND country_set IS NULL AND (country IS NULL OR country != ?)')
    .bind(code, steamId, code).run();
}

async function runDetail(env, id) {
  const r = await env.DB.prepare(
    `SELECT r.*, p.name, p.avatar, p.country
       FROM runs r JOIN players p ON p.steam_id = r.steam_id WHERE r.id = ? AND r.status IN ('finished', 'rejected')`)
    .bind(id).first();
  if (!r) return null;
  const board = await leaderboard(env, r.date, r.slot || 1);
  const me = board.entries.find((e) => e.runId === r.id);
  // compare with the day's #1 (or #2 when this run is #1)
  const other = board.entries.find((e) => e.status === 'finished' && e.runId !== r.id && e.steamId !== r.steam_id);
  let compare = null;
  if (other) {
    const o = await env.DB.prepare('SELECT id, trace, sections, clock_ms FROM runs WHERE id = ?').bind(other.runId).first();
    compare = { id: other.runId, name: other.name, rank: other.rank, totalMs: other.totalMs, resets: other.resets,
      trace: (await getTrace(env, o)) || [], sections: o.sections ? toFinish(JSON.parse(o.sections), o.clock_ms) : null };
  }
  const ch = await challengeFor(env, r.date, r.slot || 1);
  return {
    id: r.id, date: r.date, slot: r.slot || 1, name: r.name, country: r.country, avatar: r.avatar, steamId: r.steam_id, track: r.track,
    menuName: ch ? ch.menuName : null, car: r.car,
    status: r.status, reason: r.reason, clockMs: r.clock_ms, resets: r.resets, totalMs: r.total_ms,
    rank: me ? me.rank : null,
    checks: r.checks ? JSON.parse(r.checks) : null, sections: r.sections ? toFinish(JSON.parse(r.sections), r.clock_ms) : null,
    trace: (await getTrace(env, r)) || [], route: ch ? ch.route : null, penaltyMs: ch ? ch.penaltyMs : PENALTY_MS,
    official: !!(ch && ch.mode === 'weekend'), compare,
  };
}

/** A report on a run, by a signed-in driver who has finished a daily themselves, one each: a note for the admin (the
 *  admin page lists them), which changes nothing about the run by itself. */
async function reportRun(req, env, url, id) {
  const me = await playerFrom(req, env);
  if (!me) return err('sign in with Steam to report a run', 401);
  if (me.banned) return err('this account is banned', 403);
  if (!sameSite(req, url)) return err('refused: not from this site', 403);
  const run = await env.DB.prepare("SELECT id, date, slot, steam_id FROM runs WHERE id = ? AND status = 'finished'").bind(id).first();
  if (!run) return err('not found', 404);
  if (run.steam_id === me.steam_id) return err('that is your own run', 409);
  if (!await env.DB.prepare("SELECT 1 AS x FROM runs WHERE steam_id = ? AND status = 'finished' LIMIT 1").bind(me.steam_id).first()) {
    return err('finish a daily first: reports are for drivers', 403);
  }
  const body = await req.json().catch(() => ({}));
  await env.DB.prepare('INSERT OR IGNORE INTO reports (run_id, who, reason, created) VALUES (?, ?, ?, ?)')
    .bind(id, me.steam_id, String(body.reason || '').slice(0, 300), Date.now()).run();
  const c = await env.DB.prepare('SELECT COUNT(*) AS n FROM reports WHERE run_id = ?').bind(id).first();
  return json({ ok: true, reports: c.n });
}

// ------------------------------------------------------------------ routes from players
// The app records every clean run (no resets) of a stage. A route taken from the game's files gives way to the first
// one that passes these checks and follows its road (followsRoute). A stage with no route at all takes one only if it
// is one of the game's own stages (stages.js) and waits off the pool until the admin turns it on: nobody adds stages
// or reroutes one by sending made-up points.

async function listRoutes(env) {
  const { results } = await env.DB.prepare('SELECT track, stage_id AS stageId, length, contributed_by FROM routes ORDER BY track').all();
  // estimated = taken from the game's files, or a mod's with a new version (its road may have changed: poolmods.js newRoad); the app still
  // sends its first clean run of those stages
  return results.map(({ contributed_by, ...r }) => ({ ...r, length: Math.round(r.length), estimated: contributed_by === 'game-files' || roadAsked(r.stageId) }));
}

/** Checks on a contributed route; returns an error message or null. */
export function checkContribution(b) {
  if (!b || typeof b.track !== 'string' || !TRACK_RE.test(b.track.trim())) return 'bad stage name';
  // (as short or as long as it is: "remove the limitation of between 1.5 and 30 km", the user, 24 Dec 2026. A point every 5 m:
  // under 10 there is no road to follow, and one of 60000, 300 km, is as much as a row of the database holds)
  const bad = badRoad(b.points);
  if (bad) return bad;
  const len = b.points.reduce((n, p, i) => (i ? n + Math.hypot(p[0] - b.points[i - 1][0], p[1] - b.points[i - 1][1]) : 0), 0);
  const clock = Number(b.clockMs);
  if (!Number.isFinite(clock) || clock <= 0) return 'missing stage time';
  const kmh = len / 1000 / (clock / 3600000);
  if (kmh < 25 || kmh > MAX_AVG_KMH) return 'average speed not plausible';
  if (b.stageId != null && !/^[A-Za-z0-9_]{3,60}$/.test(b.stageId)) return 'bad stage id';
  return null;
}

/** The route already stored for the stage a contribution was driven on, whatever name the game reported: the same
 *  start line and finish (variants share a start or a finish, never both) and about the same length. The game's
 *  stage id only breaks a tie: it comes from the save, which can still hold the set-up of another stage. */
export function sameStage(b, routes) {
  const pts = b.points, len = routeInfo(pts).length;
  const near = (p, q, m) => Math.hypot(p[0] - q[0], p[1] - q[1]) <= m;
  const hits = routes.filter((r) => {
    const rp = JSON.parse(r.points);
    if (rp.length < 2) return false;                     // (one stored without its road: it threw, and nobody's new stage came in, 31 Dec 2026)
    return near(pts[0], rp[0], 60) && near(pts[pts.length - 1], rp[rp.length - 1], 400) && Math.abs(r.length - len) <= 0.15 * r.length;
  });
  return hits.find((r) => b.stageId && r.stage_id === b.stageId) || hits[0] || null;
}

// A driven route replacing one from the game's files keeps to its road: every point this close to it. The app's
// checkpoints are 40 m wide; real clean runs keep within ~11 m of the game's routes (runs with crashes went 47 m off,
// but the app only sends clean runs; measured on the live runs 2026-10-12). (Not exported: the Worker's main module
// may export only functions and handlers.)
const FOLLOW_M = 30;
// the game's stage ids and the community stages' (src/community.js: driven like the game's own, never pooled on their own)
const GAME_STAGE_IDS = new Map(Object.keys(MENU_NAMES).concat(COMMUNITY_STAGE_IDS).map((id) => [id.toLowerCase(), id]));   // (the save's case varies)

const segDist = (p, a, b) => {
  const dx = b[0] - a[0], dz = b[1] - a[1], l2 = dx * dx + dz * dz;
  const t = l2 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / l2)) : 0;
  return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz);
};

/** Does a driven route (pts) follow the road of a route taken from the game's files (est: start line to stop control,
 *  so a bit longer)? The same start, an end near its end, about its length, and every point within FOLLOW_M of it.
 *  Points are looked for along the road from where the last one was (a few segments ahead), the whole road only when
 *  that misses, and only a few times. -> null, or why not. */
export function followsRoute(pts, est) {
  const near = (p, q, m) => Math.hypot(p[0] - q[0], p[1] - q[1]) <= m;
  if (est.length < 2) return 'no road is stored for it';
  if (!near(pts[0], est[0], 60)) return 'it starts elsewhere';
  if (!near(pts[pts.length - 1], est[est.length - 1], 400)) return 'it ends elsewhere';
  const len = routeInfo(pts).length, estLen = routeInfo(est).length;
  if (Math.abs(len - estLen) > 0.15 * estLen) return 'not the same length';
  let at = 1, lost = 0;
  for (const p of pts) {
    let best = Infinity, bi = at;
    for (let i = Math.max(1, at - 5); i < Math.min(est.length, at + 40); i++) {
      const d = segDist(p, est[i - 1], est[i]);
      if (d < best) { best = d; bi = i; }
    }
    if (best > FOLLOW_M) {                                // off the road, or the search lost its place: the whole road
      if (++lost > 20) return 'it leaves the road';
      for (let i = 1; i < est.length; i++) {
        const d = segDist(p, est[i - 1], est[i]);
        if (d < best) { best = d; bi = i; }
      }
      if (best > FOLLOW_M) return `${Math.round(best)} m off the road`;
    }
    at = bi;
  }
  return null;
}

async function contributeRoute(req, env) {
  const player = await playerFrom(req, env);
  if (!player) return err('sign in with Steam first', 401);
  if (player.banned) return err('this account is banned', 403);
  const old = tooOld(env, req, null, null);     // older apps miss small resets: their line could include one
  if (old) return old;
  const b = await req.json().catch(() => null);
  const bad = checkContribution(b);
  if (bad) return err('route refused: ' + bad, 422);
  let track = b.track.trim();
  const info = routeInfo(b.points);
  // a stage whose telemetry name was only guessed (route from the game's files) is reported under another name:
  // the run still goes to that stage, under the name the dailies already use
  // (without their roads, 4.5 MB in all: most contributions are for a stage that has its route. A road is read below where it is compared)
  const { results: all } = await env.DB.prepare('SELECT track, length, stage_id, contributed_by FROM routes ORDER BY rowid').all();
  // the stage's id as the game spells it: its own or a community track's. (A driver's mod's stage that its
  // sender didn't drive before it went up has it from whoever drives it first: src/mods.js openStage.)
  // Those of ACR Launcher's library and the pool's others nobody here installs have it from whoever drives them first: src/poolmods.js.)
  const outside = poolStageId(b.stageId), known = GAME_STAGE_IDS.get(String(b.stageId || '').toLowerCase()) || outside;
  const own = known ? null : ownModStage(b.stageId), stageId = known || (own && b.stageId);
  let fromFiles = null;
  if (own) {
    // (one read from its files gives way to the first driven one, below)
    fromFiles = all.find((r) => String(r.stage_id || '').toLowerCase() === stageId.toLowerCase()) || null;
    if (fromFiles && fromFiles.contributed_by !== 'game-files') return json({ ok: true, added: false, reason: 'this stage already has a route' });
    if (all.some((r) => r.track === track && r !== fromFiles)) return err(`route refused: another stage is called ${track} in the game`, 422);
  }
  if (outside && roadAsked(outside)) {
    const r = await newRoad(env, player, Date.now(), b, outside, followsRoute);
    if (r && r.changed) return json({ ok: true, added: true, replaced: 'the road before its new version', track: r.track, length: Math.round(r.length), pool: 'mods' });
    if (r) return json({ ok: true, added: false, reason: r.drivers ? 'a new road: another driver has to drive it too' : 'this stage already has a route' });
  }
  const said = track;
  let stored = fromFiles || all.find((r) => r.track === track);
  if (!stored && !own) {
    // (about as long as this one, as sameStage asks)
    // (each road's two ends, all sameStage looks at: whole roads were an answer of a megabyte, 1 Jan 2027)
    const { results: alike } = await env.DB.prepare(`SELECT track, json_array_length(points) AS n, json_extract(points, '$[0]') AS a,
        json_extract(points, '$[#-1]') AS z, length, stage_id, contributed_by FROM routes
      WHERE ABS(length - ?1) <= 0.15 * length ORDER BY rowid`).bind(info.length).all();
    stored = sameStage(b, alike.map(({ n, a, z, ...r }) => ({ ...r, points: n >= 2 ? `[${a},${z}]` : '[]' })));
    if (stored) { track = stored.track; delete stored.points; }   // (the whole road: read below, if asked for)
  }
  if (stored) {
    if (stored.contributed_by !== 'game-files') return json({ ok: true, added: false, reason: 'this stage already has a route' });
    // a route taken from the game's files (start line to stop control) gives way to the first driven one, which ends
    // exactly where the stage clock stops, if it keeps to the same road
    const road = stored.points || (await env.DB.prepare('SELECT points FROM routes WHERE track = ?').bind(stored.track).first()).points;
    const off = followsRoute(b.points, JSON.parse(road));
    if (off) return err(`route refused: not the road of ${track} (${off})`, 422);
    // (an outside mod's name was read from its files: what the game calls it in a run is its name from now on)
    if (own || (outside && String(stored.stage_id || '').toLowerCase() === outside.toLowerCase())) track = said;
    const up = await env.DB.prepare(
      `UPDATE routes SET points = ?, length = ?, updated = ?, contributed_by = ?, stage_id = COALESCE(stage_id, ?), track = ?
        WHERE track = ? AND contributed_by = 'game-files'`)
      .bind(JSON.stringify(b.points), info.length, Date.now(), player.steam_id, stageId, track,
        stored.track).run();
    if (up.meta.changes && (outside || own)) await modsChanged(env);
    if (up.meta.changes) return json({ ok: true, added: true, replaced: 'estimated route', track, length: Math.round(info.length), ...(outside || own ? { pool: 'mods' } : {}) });
    return json({ ok: true, added: false, reason: 'this stage already has a route' });
  }
  // a stage with no route: one of the game's own (its id from the save) that has none yet; off the pool until the admin
  // turns it on
  if (!stageId) return err('route refused: not a stage of the game', 422);
  if (all.some((r) => String(r.stage_id || '').toLowerCase() === stageId.toLowerCase())) {
    return err('route refused: that stage has a route already', 422);
  }
  const res = await env.DB.prepare(
    `INSERT OR IGNORE INTO routes (track, points, length, updated, stage_id, contributed_by) VALUES (?, ?, ?, ?, ?, ?)`)
    .bind(track, JSON.stringify(b.points), info.length, Date.now(), stageId, player.steam_id).run();
  if (!res.meta.changes) return json({ ok: true, added: false, reason: 'this stage already has a route' });
  if (outside || own) {                                 // (in the mods' pool at once; never in the dailies')
    await (own ? openStage(env, own, stageId) : modsChanged(env));
    return json({ ok: true, added: true, track, length: Math.round(info.length), pool: 'mods' });
  }
  await env.DB.prepare("INSERT OR IGNORE INTO pool (track, car, enabled) VALUES (?, '*', 0)").bind(track).run();
  return json({ ok: true, added: true, track, length: Math.round(info.length), checked: false });
}

/** A finished run with its resets corrected (e.g. ones an older app missed). body: {resets, at?, dryRun?}
 *  at = the stage clock (ms) of each reset: the trace's reset count and the split times then include them
 *  too; without it only the total changes. Section times are stage clock only, so they stay. */
export function fixedRun(run, route, body) {
  const resets = Number(body.resets);
  if (!Number.isInteger(resets) || resets < 0 || resets > 99) return { error: 'resets: a whole number from 0 to 99' };
  const at = body.at == null ? null : body.at;
  if (at != null && (!Array.isArray(at) || at.length !== resets || !at.every((t) => Number.isFinite(t) && t >= 0 && t <= run.clock_ms))) {
    return { error: 'at: the stage clock (ms) of each reset, one per reset, within the run' };
  }
  const out = { resets, total_ms: run.clock_ms + resets * PENALTY_MS };
  if (at) {
    const trace = JSON.parse(run.trace || '[]'), when = [...at].sort((a, b) => a - b);
    for (const s of trace) s[4] = when.filter((t) => t <= s[0]).length;
    out.trace = JSON.stringify(trace);
    if (route) out.splits = JSON.stringify(timesAt(trace, { points: route }, SPLITS, PENALTY_MS));
  }
  return out;
}

async function fixRun(env, id, body) {
  const run = await env.DB.prepare("SELECT id, date, slot, clock_ms, resets, total_ms, splits, trace FROM runs WHERE id = ? AND status = 'finished'")
    .bind(id).first();
  if (!run) return err('no finished run with that id', 404);
  const ch = await challengeFor(env, run.date, run.slot || 1);
  if (ch && ch.mode === 'weekend') return err('this daily counts the game\'s own result: its resets add no time', 409);
  const inRow = !!run.trace;
  if (body.at != null) {   // only reset times change the trace
    run.trace = await traceText(env, run);
    if (!run.trace) return err('this run has no trace (practice runs, and after 14 days all but the top 3, keep none): '
      + 'give the number of resets without their times', 409);
  }
  const f = fixedRun(run, ch ? ch.route : null, body);
  if (f.error) return err(f.error);
  const before = { resets: run.resets, totalMs: run.total_ms, splits: run.splits ? JSON.parse(run.splits) : null };
  const after = { resets: f.resets, totalMs: f.total_ms, splits: f.splits ? JSON.parse(f.splits) : before.splits };
  if (!body.dryRun) {
    const cols = ['resets', 'total_ms', 'splits'].filter((k) => f[k] !== undefined);
    await env.DB.prepare(`UPDATE runs SET ${cols.map((k) => k + ' = ?').join(', ')} WHERE id = ?`)
      .bind(...cols.map((k) => f[k]), id).run();
    if (f.trace !== undefined) await storeTrace(env, id, f.trace, { fromRow: inRow });
    await dropDaily(env, run.date, run.slot || 1, true);
  }
  // its place on the day's board with the new total (null for a practice run, which is not on the board)
  const b = await leaderboard(env, run.date, run.slot || 1);
  const counted = b.entries.some((e) => e.runId === id);
  const rank = counted ? 1 + b.entries.filter((e) => e.status === 'finished' && e.runId !== id && e.totalMs < f.total_ms).length : null;
  return json({ ok: true, id, dryRun: !!body.dryRun, before, after, rank });
}

/** A DNF whose result the game lost ("the game closed before saving...", "no official result...", "restarted from the
 *  game's results screen...") on the board after all, the admin's call case by case: the app's stage clock + the
 *  game's penalty when known (body.penaltyMs), else the respawn estimate, flagged (src/apptime.js); the free daily's
 *  finish bonus if it is the driver's counted run. */
async function reinstateRun(env, id, body = {}) {
  // (and since REPLAYS, src/replays.js takesBack: left from the results unsaved, the game frozen at the line)
  const lost = await env.DB.prepare(`SELECT clock_ms, resets FROM runs WHERE id = ? AND status = 'dnf' AND clock_ms > 0
      AND (reason LIKE 'the game closed%' OR reason LIKE 'no official result%'
        OR reason LIKE 'restarted from the game''s results screen%' OR reason LIKE 'left from the results screen%'
        OR reason LIKE 'lost the game%' OR reason LIKE 'stopped (clock frozen away from the finish)%')`).bind(id).first();
  if (!lost) return err('no DNF with that id whose result the game lost', 404);
  const t = reinstatedTime(lost.clock_ms, lost.resets || 0, body.penaltyMs);    // (with the penalty off its pictures)
  if (t.error) return err(t.error);
  const run = await env.DB.prepare(`UPDATE runs SET status = 'finished', reason = '', total_ms = ?, flags = ?
      WHERE id = ? AND status = 'dnf' RETURNING date, slot, steam_id, total_ms`)
    .bind(t.totalMs, JSON.stringify([t.note]), id).first();
  if (!run) return err('no DNF with that id whose result the game lost', 404);
  await dropDaily(env, run.date, run.slot || 1, true);
  const bonus = await freeDailyCounted(env, run, id) ? await payFinish(env, run.steam_id, run.date, run.slot || 1, Date.now()) : 0;
  const me = (await leaderboard(env, run.date, run.slot || 1)).entries.find((e) => e.runId === id);
  // its daily rated already: rated now, as if it had been there (the run is back on the board either way)
  const late = me ? await rateLate(env, id, Date.now()).catch((e) => { console.error('rated late', id, e); return null; }) : null;
  return json({ ok: true, id, totalMs: run.total_ms, rank: me ? me.rank : null, credits: bonus,
    ...(late && !late.skipped ? { rating: late.more } : {}) });
}

/** What src/replays.js needs from here: the daily's reinstate (as the admin's), an event stage's time (as a steward's),
 *  a stage's road. */
function replayDeps(req, env, url) {
  return { json, err, admin: isAdmin(req, env), site: url.origin,
    reinstate: (id, penaltyMs) => reinstateRun(env, id, penaltyMs === undefined ? {} : { penaltyMs }),
    stageTime: (eventId, sid, no, timeMs, penaltyMs, reason, now, damage) => replayStageTime(env, eventId, sid, no, timeMs, penaltyMs, reason, now, damage),
    route: async (track) => {
      const r = track && await env.DB.prepare('SELECT points FROM routes WHERE track = ?').bind(track).first();
      try { return r ? JSON.parse(r.points) : null; } catch { return null; }
    } };
}

// admin calls that change nothing the kept boards and stats are built from, or drop just their day's copies
const KEEPS_CACHE = /^\/api\/admin\/(supporters(\/.+\/remove)?|discord|move-traces|league-banner|credits-settle|message|tt-tick|credits-give|runs\/\d+\/(reject|fix|clear|reinstate|reviewed)|tt\/runs\/\d+\/reject)$/;

async function admin(req, env, path) {
  if (!isAdmin(req, env)) return err('not allowed', 403);
  const res = await adminCall(req, env, path);
  // a route, the schedule, a ban... can show on any of them: all built again on the next request
  if (req.method === 'POST' && res.ok && !KEEPS_CACHE.test(path)) await dropCached(env);
  return res;
}

async function adminCall(req, env, path) {
  const body = req.method === 'POST' ? await req.json().catch(() => ({})) : {};
  if (path === '/api/admin/move-traces') {
    // traces kept in rows: to R2 when there is a bucket, else gzipped where they are (older runs hold plain JSON);
    // a few runs per call (admin.py move-traces calls until none are left)
    const where = env.TRACES ? 'trace IS NOT NULL' : "trace IS NOT NULL AND trace NOT LIKE 'gz:%'";
    const { results } = await env.DB.prepare(`SELECT id, trace FROM runs WHERE ${where} LIMIT ?`)
      .bind(Math.min(Math.max(Number(body.limit) || 20, 1), 40)).all();
    let moved = 0;
    for (const r of results) {
      const toR2 = await storeTrace(env, r.id, await traceText(env, r), { fromRow: true });
      if (toR2 || !env.TRACES) moved++;
    }
    const left = await env.DB.prepare(`SELECT COUNT(*) AS n FROM runs WHERE ${where}`).first();
    return json({ ok: true, moved, left: left.n, to: env.TRACES ? 'R2' : 'the database, gzipped' });
  }
  if (path === '/api/admin/route') {
    const pts = body.points;
    if (!body.track || !Array.isArray(pts) || pts.length < 20) return err('need track and points');
    const info = routeInfo(pts);
    const sid = body.stageId && /^[A-Za-z0-9]{6,60}$/.test(body.stageId) ? body.stageId : null;
    // source 'game-files': a route taken from the game's own data (the first driven clean run replaces it)
    const source = body.source === 'game-files' ? 'game-files' : null;
    await env.DB.prepare(
      `INSERT INTO routes (track, points, length, updated, stage_id, contributed_by) VALUES (?, ?, ?, ?, ?, ?)
       ON CONFLICT (track) DO UPDATE SET points = excluded.points, length = excluded.length, updated = excluded.updated,
         stage_id = COALESCE(excluded.stage_id, routes.stage_id), contributed_by = excluded.contributed_by`)
      .bind(body.track, JSON.stringify(pts), info.length, Date.now(), sid, source).run();
    return json({ ok: true, track: body.track, length: Math.round(info.length), checkpoints: info.checkpoints.length });
  }
  if (path === '/api/admin/stage-id') {
    if (!body.track || !/^[A-Za-z0-9]{6,60}$/.test(body.stageId || '')) return err('need track and stageId (e.g. AlsaceS4SaverneFullForward)');
    const r = await env.DB.prepare('UPDATE routes SET stage_id = ? WHERE track = ?').bind(body.stageId, body.track).run();
    return r.meta.changes ? json({ ok: true }) : err('no route for that track', 404);
  }
  if (path === '/api/admin/pool') {
    if (!body.track) return err('need track');
    const car = body.car || '*';   // '*' = a random car each time
    if (car !== '*' && !carByName(car)) return err('unknown car (see /api/cars)');
    if (await modTrackAsked(env, body.track)) return err("status: a community stage: never in the dailies, not everyone has it");
    await env.DB.prepare(
      `INSERT INTO pool (track, car, enabled) VALUES (?, ?, ?)
       ON CONFLICT (track, car) DO UPDATE SET enabled = excluded.enabled`)
      .bind(body.track, car, body.enabled === false ? 0 : 1).run();
    return json({ ok: true });
  }
  if (path === '/api/admin/tt-schedule') {      // a week's time trial stage fixed ahead (src/timetrial.js setTtSlot)
    const r = await setTtSlot(env, body, hashStr);
    return r.error ? err(r.error) : json(r);
  }
  if (path === '/api/admin/tt-private') {       // a private time trial page, new or changed (src/timetrial.js setTtPrivate)
    const r = await setTtPrivate(env, body, hashStr);
    return r.error ? err(r.error) : json(r);
  }
  if (path === '/api/admin/schedule') {
    const slot = +(body.slot || 1);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(body.date || '') || ![1, 2].includes(slot)) return err('need date and slot 1 or 2');
    if (body.remove) await env.DB.prepare('DELETE FROM schedule WHERE date = ? AND slot = ?').bind(body.date, slot).run();
    else {
      if (!body.track || !body.car) return err('need track and car');
      const car = carByName(body.car);
      if (!car) return err('unknown car (see /api/cars)');
      if (await modTrackAsked(env, body.track)) return err("status: a community stage: never in the dailies, not everyone has it");
      if (body.weather && !WEATHER[body.weather]) return err('weather: ' + Object.keys(WEATHER).join(', '));
      if (body.time && !TIMES.some((t) => t.id === body.time)) return err('time: ' + TIMES.map((t) => t.id).join(', '));
      const auto = pickConditions(body.track, hashStr(body.date + '|w|' + slot), hashStr(body.date + '|t|' + slot));
      // (a daily bought in the shop keeps its driver's name: set_by stays)
      await env.DB.prepare(`INSERT INTO schedule (date, slot, track, car, weather, time) VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(date, slot) DO UPDATE SET track = excluded.track, car = excluded.car, weather = excluded.weather, time = excluded.time`)
        .bind(body.date, slot, body.track, car.name, body.weather || auto.weather, body.time || auto.time).run();
    }
    await dropNearby(['challenges:' + body.date]);
    return json({ ok: true });
  }
  if (path === '/api/admin/discord') {   // run the Discord bot's tick now (the cron runs it every 5 minutes anyway)
    const at = Number(body.now);          // tests: as if it were that time (ms)
    const when = Number.isFinite(at) && at > 0 ? at : Date.now();
    return json({ ...await discordTick(env, when, body.force === true), published: await discordPublish(env, when), events: await discordEvents(env, when),
      faq: await discordFaq(env), commands: await discordCommands(env), queued: await discordQueued(env, when), teams: await discordTeams(env, when), changelog: await discordChangelog(env), stream: await discordStream(env, when), cups: await cupDiscordTick(env, when),
      teamCups: await teamCupDiscordTick(env, when) });
  }
  // the admin panel's DNF review (src/adminpage.js, the user 24 Nov 2026: "I can see the DNF and dictate if I can remove
  // the time or not"): the dailies' DNFs with a stage clock (the game lost the result: reinstate or keep), the times the
  // app stood in with (keep or take off), the championships' DNFs (a look: their event and the driver's report)
  if (path === '/api/admin/replays' && req.method === 'GET') return json({ replays: await adminReplays(env, Date.now()) });
  // how many were online (src/presence.js): the Online tab's chart
  if (path === '/api/admin/online' && req.method === 'GET') return json(await adminOnline(env, new URL(req.url).searchParams.get('days'), Date.now()));
  // the supporters' list by hand (src/supporters.js: the ones before Buy Me a Coffee's webhook was set up)
  if (path === '/api/admin/supporters' && req.method === 'GET') return json(await adminSupporters(env));
  if (path === '/api/admin/supporters' && req.method === 'POST') {
    const r = await adminSupporterAdd(env, body);
    return r.error ? err(r.error) : json(r);
  }
  // Twitch (src/twitchsubs.js): what is set up, and the channel's sign-in (subscribers read, EventSub set up)
  if (path === '/api/admin/twitch' && req.method === 'GET') return json(await adminTwitch(env, new URL(req.url).origin));
  // the stream's Twitch Predictions (src/streambets.js): the card's and the control page's addresses, with their key
  if (path === '/api/admin/bets' && req.method === 'GET') return json(await betsAdmin(env, env.SITE_URL || new URL(req.url).origin));
  if (path === '/api/admin/twitch/connect' && req.method === 'POST') {
    const r = await connectStart(env, new URL(req.url).origin);
    return r.error ? err(r.error, 409) : json(r);
  }
  if (path === '/api/admin/twitch/sounds' && req.method === 'POST') {
    const r = await setSounds(env, body);
    return r.error ? err(r.error, 409) : json(r);
  }
  if (path === '/api/admin/twitch/test' && req.method === 'POST') {
    const r = await testAlert(env, body);
    return r.error ? err(r.error) : json(r);
  }
  const rs = path.match(/^\/api\/admin\/supporters\/(.{1,80})\/remove$/);
  if (rs && req.method === 'POST') {
    const r = await adminSupporterRemove(env, decodeURIComponent(rs[1]));
    return r.error ? err(r.error, 404) : json(r);
  }
  // (replays left in review as "no road known": checked again by the stage's own road, #101; {dry: true} first)
  if (path === '/api/admin/replays/recheck' && req.method === 'POST') return adminRecheck(env, body, Date.now(), replayDeps(req, env, new URL(req.url)));
  const ra = path.match(/^\/api\/admin\/replays\/([a-z0-9]{10})\/accept$/);   // (one in review: its DNF taken back)
  if (ra && req.method === 'POST') return adminAccept(env, ra[1], body, Date.now(), replayDeps(req, env, new URL(req.url)));
  if (path === '/api/admin/dnfs' && req.method === 'GET') {
    const days = Math.min(Math.max(Number(new URL(req.url).searchParams.get('days')) || 14, 1), 60);
    const since = dayOf(Date.now() - days * 86400000), sinceMs = Date.now() - days * 86400000;
    const [lost, app, ev] = await env.DB.batch([
      env.DB.prepare(`SELECT r.id, r.date, r.slot, r.steam_id AS steamId, p.name, r.track, r.car, r.reason, r.clock_ms AS clockMs,
          r.resets, r.created, r.flags FROM runs r JOIN players p ON p.steam_id = r.steam_id
        WHERE r.date >= ? AND r.status = 'dnf' AND r.clock_ms > 0 ORDER BY r.created DESC LIMIT 150`).bind(since),
      env.DB.prepare(`SELECT r.id, r.date, r.slot, r.steam_id AS steamId, p.name, r.track, r.car, r.total_ms AS totalMs,
          r.clock_ms AS clockMs, r.resets, r.created, r.flags FROM runs r JOIN players p ON p.steam_id = r.steam_id
        WHERE r.date >= ? AND r.status = 'finished' AND (r.flags LIKE '%app time:%' OR r.flags LIKE '%reinstated by the admin%')
        ORDER BY r.created DESC LIMIT 150`).bind(since),
      env.DB.prepare(`SELECT e.event_id AS eventId, ev.name AS event, e.steam_id AS steamId, p.name, e.reason, e.done, e.updated
          FROM league_entries e JOIN league_events ev ON ev.id = e.event_id JOIN players p ON p.steam_id = e.steam_id
        WHERE e.status = 'dnf' AND e.updated >= ? ORDER BY e.updated DESC LIMIT 150`).bind(sinceMs),
    ]);
    const flags = (r) => { try { return JSON.parse(r.flags || '[]'); } catch { return []; } };
    const LOST = /^(the game closed|no official result|restarted from the game's results screen|left from the results screen|lost the game|stopped \(clock frozen away from the finish\))/;
    return json({ days,
      lost: lost.results.filter((r) => !flags(r).includes('reviewed: kept as a DNF'))
        .map((r) => ({ ...r, flags: undefined, canReinstate: LOST.test(r.reason || '') })),
      appTime: app.results.filter((r) => !flags(r).includes('reviewed: kept')).map((r) => ({ ...r, flags: flags(r) })),
      events: ev.results });
  }
  let m = path.match(/^\/api\/admin\/runs\/(\d+)\/reviewed$/);
  if (m) {   // a DNF or an app-time result looked at and left as it is: off the review list (a mark in its flags)
    const r = await env.DB.prepare('SELECT status, flags FROM runs WHERE id = ?').bind(+m[1]).first();
    if (!r) return err('no run with that id', 404);
    let f = [];
    try { f = JSON.parse(r.flags || '[]'); } catch { f = []; }
    const mark = r.status === 'dnf' ? 'reviewed: kept as a DNF' : 'reviewed: kept';
    if (!f.includes(mark)) f.push(mark);
    await env.DB.prepare('UPDATE runs SET flags = ? WHERE id = ?').bind(JSON.stringify(f), +m[1]).run();
    return json({ ok: true });
  }
  m = path.match(/^\/api\/admin\/runs\/(\d+)\/fix$/);
  if (m) return fixRun(env, +m[1], body);
  m = path.match(/^\/api\/admin\/runs\/(\d+)\/reinstate$/);
  if (m) return reinstateRun(env, +m[1], body);
  m = path.match(/^\/api\/admin\/runs\/(\d+)\/reject$/);
  if (m) {
    const run = await env.DB.prepare("UPDATE runs SET status = 'rejected', reason = ? WHERE id = ? RETURNING date, slot, steam_id")
      .bind(String(body.reason || 'rejected by admin'), +m[1]).first();
    if (run) {
      await dropDaily(env, run.date, run.slot || 1, true);
      // the free daily's counted run: its finish bonus (credits) goes back
      if (await freeDailyCounted(env, run, +m[1])) await takeBackFinish(env, run.steam_id, run.date, run.slot || 1, Date.now());
    }
    return json({ ok: true });
  }
  m = path.match(/^\/api\/admin\/tt\/runs\/(\d+)\/reject$/);
  if (m) {   // a time trial run off its board (src/timetrial.js): the driver's next best counts
    return await rejectTtRun(env, +m[1], body.reason) ? json({ ok: true }) : err('no time trial run with that id', 404);
  }
  if (path === '/api/admin/tt-tick' && env.DEV_LOGIN === '1') {   // a local test server: the cron's time trial step
    return json(await ttTick(env, Number(body.now) || Date.now(), ttDeps(env)));
  }
  m = path.match(/^\/api\/admin\/runs\/(\d+)\/clear$/);
  if (m) {   // a reported run looked at and fine: its reports (and any old warnings) go off the admin page
    const run = await env.DB.prepare("UPDATE runs SET flags = '[]' WHERE id = ? RETURNING id").bind(+m[1]).first();
    if (!run) return err('no run with that id', 404);
    await env.DB.prepare('DELETE FROM reports WHERE run_id = ?').bind(+m[1]).run();
    return json({ ok: true });
  }
  if (path === '/api/admin/ban') {
    await env.DB.prepare('UPDATE players SET banned = ? WHERE steam_id = ?').bind(body.banned === false ? 0 : 1, String(body.steamId)).run();
    return json({ ok: true });
  }
  if (path === '/api/admin/organizer') {                 // a Community organizer (makes championships), or {on: false}: no more
    const r = await env.DB.prepare('UPDATE players SET organizer = ? WHERE steam_id = ? RETURNING steam_id, name')
      .bind(body.on === false ? null : Date.now(), String(body.steamId || '')).first();
    if (!r) return err('no such driver', 404);
    return json({ ok: true, name: r.name, organizer: body.on !== false });
  }
  if (path === '/api/admin/credits-settle' && env.DEV_LOGIN === '1') {   // a local test server: settle a daily's credits now
    const date = String(body.date || dayOf(Date.now())), slot = +body.slot || WAGER.slot;
    return json(await settleDay(env, date, slot, Date.now(), (d, s) => buildLeaderboard(env, d, s)) || { done: true });
  }
  if (path === '/api/admin/credits-give' && env.DEV_LOGIN === '1') {   // a local test server: credits for a test driver
    await env.DB.prepare(`INSERT INTO credits (steam_id, balance, streak, last_day) VALUES (?1, ?2, 0, NULL)
      ON CONFLICT(steam_id) DO UPDATE SET balance = balance + ?2`).bind(String(body.steamId || ''), Math.trunc(Number(body.amount) || 0)).run();
    return json({ ok: true });
  }
  if (path === '/api/admin/social-tick' && env.DEV_LOGIN === '1') {   // a local test server: the cron's h2h / cups step
    // ({now}: as if it were that time, ms; the matches it opens open now, so the test's drivers can start them)
    return json(await socialTick(env, Number(body.now) || Date.now(), Date.now()));
  }
  if (path === '/api/admin/results-tick' && env.DEV_LOGIN === '1') {   // a local test server: the cron's results / rating step
    return json(await resultsTick(env, Number(body.now) || Date.now(), (d, s) => leaderboard(env, d, s),
      { first: String(body.first || FIRST_DAY), perRun: +body.perRun || 2 }));
  }
  if (path === '/api/admin/driver') {                    // a driver's own name and / or picture back to Steam's
    const p = await env.DB.prepare('SELECT steam_id FROM players WHERE steam_id = ?').bind(String(body.steamId || '')).first();
    if (!p) return err('no such driver', 404);
    await adminResetDriver(env, p.steam_id, { name: body.name !== false, avatar: body.avatar !== false });
    await dropRecentBoards(env);
    return json({ ok: true });
  }
  if (path === '/api/admin/team-delete') {               // close a team (an offensive name or tag)
    await adminDeleteTeam(env, String(body.team || ''));
    await dropRecentBoards(env);
    return json({ ok: true });
  }
  if (path === '/api/admin/rally-delete') {             // take a rally down (an offensive name or words: src/leaguesapi.js)
    const r = await adminDeleteRally(env, body.event);
    return r.error ? err(r.error, 404) : json(r);
  }
  if (path === '/api/admin/league-banner') {             // take down a league's banner (its owner can set a new one)
    const l = await env.DB.prepare('SELECT id FROM leagues WHERE id = ?').bind(String(body.league || '')).first();
    if (!l) return err('no such league', 404);
    await removeBanner(env, l.id);
    return json({ ok: true });
  }
  if (path === '/api/admin/cup') {              // ACR Daily's own cups: make one, change or call off one (src/cups.js)
    const r = await adminCup(env, body, Date.now());
    return r.error ? err(r.error, r.status || 400) : json(r);
  }
  if (path === '/api/admin/tcup') {             // ACR Daily's own team cups: make one, change or call off one (src/teamcups.js)
    const r = await adminTeamCup(env, body, Date.now());
    return r.error ? err(r.error, r.status || 400) : json(r);
  }
  if (path === '/api/admin/league') {           // ACR Daily's own leagues: make one, change one, add its rounds (src/officialleagues.js)
    const r = await adminLeague(env, body, Date.now());
    return r.error ? err(r.error, r.status || 400) : json(r);
  }
  if (path === '/api/admin/schedule-ahead') {   // fix the coming SCHEDULE_AHEAD days' dailies now; {repick: true}: pick
    const today = dayOf(Date.now());            // the days not started yet again from the pool as it is (admin-set ones
    // too; a daily bought in the shop stays: src/shop.js DAILY_SET)
    if (body.repick) await env.DB.prepare('DELETE FROM schedule WHERE date > ? AND set_by IS NULL').bind(today).run();
    return json({ ok: true, days: SCHEDULE_AHEAD + 1, fixed: await scheduleAhead(env, Date.now()) });
  }
  if (path === '/api/admin/review') {   // the admin page (/admin): what waits for a look
    const since = dayOf(Date.now() - 30 * 86400000);
    const [runs, msgs, banned, teams] = await env.DB.batch([
      // the last 30 days' finished runs with warnings or reports
      env.DB.prepare(`SELECT r.id, r.date, r.slot, r.steam_id, p.name, r.track, r.car, r.total_ms, r.flags, r.created,
          (SELECT json_group_array(json_object('reason', rp.reason, 'at', rp.created)) FROM reports rp WHERE rp.run_id = r.id) AS reports
        FROM runs r LEFT JOIN players p ON p.steam_id = r.steam_id
        WHERE r.date >= ? AND r.status = 'finished' AND (r.flags != '[]' OR EXISTS (SELECT 1 FROM reports rp WHERE rp.run_id = r.id))
        ORDER BY r.id DESC LIMIT 100`).bind(since),
      env.DB.prepare(`SELECT mr.message_id, mr.reason, mr.created, mr.by, pb.name AS by_name, m.body, m.created AS sent,
          m.from_id, pf.name AS from_name, pf.banned AS from_banned, m.to_id, pt.name AS to_name
        FROM message_reports mr LEFT JOIN messages m ON m.id = mr.message_id LEFT JOIN players pb ON pb.steam_id = mr.by
          LEFT JOIN players pf ON pf.steam_id = m.from_id LEFT JOIN players pt ON pt.steam_id = m.to_id
        ORDER BY mr.created DESC LIMIT 100`),
      env.DB.prepare('SELECT steam_id, name, steam_name FROM players WHERE banned = 1 ORDER BY name LIMIT 200'),
      env.DB.prepare(`SELECT t.id, t.name, t.tag, t.color, t.captain, pc.name AS captain_name, t.created,
          (SELECT COUNT(*) FROM team_members tm WHERE tm.team_id = t.id) AS members
        FROM teams t LEFT JOIN players pc ON pc.steam_id = t.captain ORDER BY t.created DESC LIMIT 300`),
    ]);
    return json({
      runs: runs.results.map((r) => ({ id: r.id, date: r.date, slot: r.slot || 1, steamId: r.steam_id, name: r.name, track: r.track,
        car: r.car, totalMs: r.total_ms, flags: JSON.parse(r.flags || '[]'), reports: JSON.parse(r.reports || '[]'), created: r.created })),
      messages: msgs.results.map((m) => ({ id: m.message_id, reason: m.reason, reported: m.created, body: m.body, sent: m.sent,
        gone: m.body == null, by: { steamId: m.by, name: m.by_name }, from: { steamId: m.from_id, name: m.from_name, banned: !!m.from_banned },
        to: { steamId: m.to_id, name: m.to_name } })),
      banned: banned.results.map((p) => ({ steamId: p.steam_id, name: p.name, steamName: p.steam_name })),
      teams: teams.results.map((t) => ({ id: t.id, name: t.name, tag: t.tag, color: t.color, members: t.members, created: t.created,
        captain: { steamId: t.captain, name: t.captain_name } })),
    });
  }
  if (path === '/api/admin/drivers') {   // the admin page: drivers by name (shown or Steam's) or Steam id
    const q = (new URL(req.url).searchParams.get('q') || '').trim().slice(0, 40);
    if (q.length < 2) return err('at least 2 characters');
    const like = '%' + q.replace(/[\\%_]/g, (c) => '\\' + c) + '%';
    const { results } = await env.DB.prepare(`SELECT p.steam_id, p.name, p.steam_name, p.custom_name, p.avatar, p.avatar_set, p.banned,
        p.country, p.created, p.organizer, t.id AS team_id, t.tag AS team_tag, t.name AS team_name
      FROM players p LEFT JOIN team_members tm ON tm.steam_id = p.steam_id LEFT JOIN teams t ON t.id = tm.team_id
      WHERE p.steam_id = ?1 OR p.name LIKE ?2 ESCAPE '\\' OR p.steam_name LIKE ?2 ESCAPE '\\' ORDER BY p.name LIMIT 50`).bind(q, like).all();
    return json({ drivers: results.map((p) => ({ steamId: p.steam_id, name: p.name, steamName: p.steam_name, customName: p.custom_name,
      avatar: p.avatar, ownAvatar: !!p.avatar_set, banned: !!p.banned, country: p.country, since: p.created, organizer: !!p.organizer,
      team: p.team_id ? { id: p.team_id, tag: p.team_tag, name: p.team_name } : null })) });
  }
  if (path === '/api/admin/achievements') {   // check every driver's achievements, 40 at a time: {after: the last steam id}
    const { results } = await env.DB.prepare('SELECT steam_id FROM players WHERE banned = 0 AND steam_id > ? ORDER BY steam_id LIMIT 40')
      .bind(String(body.after || '')).all();
    const ids = results.map((r) => r.steam_id), now = Date.now();
    await checkAchievements(env, ids, now, ids.length ? [env.DB.prepare('UPDATE players SET ach_at = ? WHERE steam_id IN (SELECT value FROM json_each(?))')
      .bind(now, JSON.stringify(ids))] : []);
    return json({ ok: true, checked: ids.length, next: ids.length === 40 ? ids[ids.length - 1] : null });
  }
  if (path === '/api/admin/achievements-tick' && env.DEV_LOGIN === '1') {   // a local test server: the cron's achievements step
    return json(await achievementsTick(env, Number(body.now) || Date.now()));
  }
  if (path === '/api/admin/message') {   // a reported message: {id, action: dismiss (the report goes) | delete (the message too)}
    const id = Number(body.id);
    if (!Number.isInteger(id) || !['dismiss', 'delete'].includes(body.action)) return err('need id and action dismiss or delete');
    await env.DB.batch([
      env.DB.prepare('DELETE FROM message_reports WHERE message_id = ?').bind(id),
      ...(body.action === 'delete' ? [env.DB.prepare('DELETE FROM messages WHERE id = ?').bind(id)] : []),
    ]);
    return json({ ok: true });
  }
  if (path === '/api/admin/state') {
    const routes = (await env.DB.prepare('SELECT track, length, updated, stage_id FROM routes ORDER BY track').all()).results;
    const pool = (await env.DB.prepare('SELECT * FROM pool ORDER BY track, car').all()).results;
    // the coming days as fixed (scheduleAhead), or as they would be picked now: in two queries, however many days
    const now = Date.now(), have = await aheadRows(env, now), dpool = await dailyPool(env), next = [];
    for (let i = 0; i <= SCHEDULE_AHEAD; i++) {
      const d = dayOf(now + i * 86400000), rows = have.get(d) || [];
      for (const c of rows.length >= DAILIES ? rows : pickFor(dpool, d, rows)) {
        const cond = describe(c.weather, c.time);
        next.push({ date: d, slot: c.slot, track: c.track, car: c.car, weather: cond.weatherLabel, time: cond.timeLabel,
          ...(c.set_by ? { setBy: c.set_by_name || c.set_by } : {}) });
      }
    }
    const flagged = (await env.DB.prepare(
      `SELECT r.id, r.date, r.steam_id, r.total_ms, r.flags, COUNT(rp.run_id) AS reports
         FROM runs r LEFT JOIN reports rp ON rp.run_id = r.id
        WHERE r.status = 'finished'
        GROUP BY r.id HAVING r.flags != '[]' OR COUNT(rp.run_id) > 0
        ORDER BY r.id DESC LIMIT 50`).all()).results;
    return json({ routes, pool, next, flagged });
  }
  return err('not found', 404);
}

/** What is answered when it failed. Refused by the database to the end (src/dbmeter.js patient): "busy"; a driver's place in the next stage's queue:
 *  409, as the apps up to 0.3.2 ask again for five minutes after one, and never after a 5xx. */
function failed(e, req, path) {
  if (/overloaded/.test(String(e))) return busy(req.method === 'POST' && /^\/api\/liverallies\/[^/]+\/\d{13}\/queue$/.test(path) ? 409 : 503);
  console.error(e);
  return err('server error', 500);
}

/** Every request (fetch), in the language L it wants (src/i18n.js): pages made in it, API messages said in it. */
async function route(req, env, ctx, L) {
  const url = new URL(req.url);
  const path = url.pathname.replace(/\/+$/, '') || '/';
  pictureSite(env.SITE_URL || url.origin);
  // a page of one thing (an event, a championship, a cup, a driver, a team): its row read first (src/pagemeta.js), so
  // one that doesn't exist answers 404 with a page saying so, and a shared link shows its name and a line on it
  const thingPage = async (kind, id, make) => {
    const row = await lookup(env, kind, id);
    if (row === null) return html(inLang(L, () => notFoundPage(env, kind)), 404);
    return html(inLang(L, () => make(describePage(kind, row))));
  };
  try {
    if (req.method === 'OPTIONS') {
      return new Response(null, { headers: { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST' } });
    }
    // a hotseat party's host driving for someone who joined it (X-ACR-Seat): that driver's request from here on, or refused
    if (req.headers.has('X-ACR-Seat')) {
      const no = await seatGate(req, env, path, await playerFrom(req, env), Date.now());
      if (no) return err(no.error, no.status);
    }
    // the public API (src/publicapi.js): the site's own endpoints asked as an anonymous visitor (a request of its own: no
    // cookie, no token), reshaped and kept at the edge
    if (path === '/api/v1' || path.startsWith('/api/v1/')) {
      return publicApi(req, env, ctx, url, path, (p) => route(new Request(url.origin + p), env, ctx, L));
    }
    // embeds (src/embeds.js): pages any site may frame; the developers' page (src/developerspage.js)
    const ek = req.method === 'GET' && path.startsWith('/embed/') && embedKind(path);
    if (ek) {
      return new Response(inLang(L, () => embedPage(ek.kind, ek.id, url.searchParams, env.SITE_URL || url.origin)),
        { headers: EMBED_HEADERS });
    }
    // broadcast overlays (src/broadcast.js): TV graphics for a stream's browser source
    const bm = req.method === 'GET' && path.match(/^\/broadcast\/(daily|tt|event)\/(\d+)$/);
    if (bm && (bm[1] === 'event' || ['1', '2'].includes(bm[2]))) {
      return new Response(inLang(L, () => broadcastPage(bm[1], bm[2], url.searchParams, env.SITE_URL || url.origin)),
        { headers: BROADCAST_HEADERS });
    }
    // ...ACR DAILY: Dailies, the frame for a stream of the dailies: the 21:9 game on top, both boards and the commentary
    // under it (src/dailiesoverlay.js)
    if (req.method === 'GET' && path === '/broadcast/dailies') {
      return new Response(inLang(L, () => dailiesOverlayPage(url.searchParams, env.SITE_URL || url.origin)), { headers: BROADCAST_HEADERS });
    }
    // ...the Twitch alerts layer, over any scene (src/twitchalerts.js), and the Starting soon / Be right back / Ending
    // scenes (src/startingsoon.js)
    if (req.method === 'GET' && path === '/broadcast/alerts') {
      return new Response(inLang(L, () => alertsPage(url.searchParams)), { headers: BROADCAST_HEADERS });
    }
    // ...the stream's Twitch Predictions: the card and its control page (src/streambetspage.js, src/streambets.js)
    if (req.method === 'GET' && path === '/broadcast/bets') return new Response(betsCardPage(url.searchParams), { headers: BETS_HEADERS });
    if (req.method === 'GET' && path === '/broadcast/bets/control') return new Response(betsControlPage(url.searchParams), { headers: BETS_HEADERS });
    if (path === '/api/broadcast/bets' && req.method === 'GET') {
      // with the key: the bets moved on first (at most every few seconds); without it, only what the card shows
      const q = url.searchParams;
      if (await betsKeyOk(env, q.get('key'))) {
        const slot = +q.get('camslot');
        await betsTick(env, { call: (p) => route(new Request(url.origin + p), env, ctx, L),
          cam: q.get('cam') ? { name: q.get('cam'), slot: slot === 1 || slot === 2 ? slot : null } : null });
      }
      return new Response(JSON.stringify(await betsView(env)), { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
    }
    if (path === '/api/broadcast/bets/admin' && req.method === 'GET') {
      if (!(await betsKeyOk(env, url.searchParams.get('key')))) return err('wrong key', 403);
      return new Response(JSON.stringify(await betsAdmin(env, env.SITE_URL || url.origin)), { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
    }
    if (path === '/api/broadcast/bets/control' && req.method === 'POST') {
      const b = await req.json().catch(() => null);
      if (!b || !(await betsKeyOk(env, b.key))) return err('wrong key', 403);
      const r = await betsControl(env, b);
      return r.error ? err(r.error, 409) : json(r);
    }
    if (req.method === 'GET' && path === '/broadcast/soon') {
      return new Response(inLang(L, () => startingSoonPage(url.searchParams, env.SITE_URL || url.origin)), { headers: BROADCAST_HEADERS });
    }
    // ...a ranked session (one, or a series' / a special event's session under way or next: /broadcast/ranked/skoda),
    // and a championship's event open now (/broadcast/championship/<id>)
    const brm = req.method === 'GET' && path.match(/^\/broadcast\/ranked\/([a-z0-9]+)(?:\/(\d{13}))?$/);
    if (brm) {
      return new Response(inLang(L, () => broadcastPage('ranked', brm[1] + (brm[2] ? '/' + brm[2] : ''), url.searchParams,
        env.SITE_URL || url.origin)), { headers: BROADCAST_HEADERS });
    }
    const bcm = req.method === 'GET' && path.match(/^\/broadcast\/championship\/([a-z0-9]{8})$/);
    if (bcm) {
      return new Response(inLang(L, () => broadcastPage('championship', bcm[1], url.searchParams, env.SITE_URL || url.origin)),
        { headers: BROADCAST_HEADERS });
    }
    if (path === '/developers' && req.method === 'GET') return html(inLang(L, () => developersPage(env)));
    if (path === '/ranked' && req.method === 'GET') return html(inLang(L, () => rankedPage(env)));   // (src/rankedpage.js)
    // World Rally Series '27 (src/wrspage.js): the series and a round's page; a session's /ranked/<key> goes to its round
    if (path === '/wrs' && req.method === 'GET') return html(inLang(L, () => wrsPage(env, url.searchParams.get('season'))));
    const wrm = req.method === 'GET' && path.match(/^\/wrs\/s(\d)r(\d\d)$/);
    if (wrm) { const p = inLang(L, () => wrsRoundPage(env, +wrm[1], +wrm[2])); if (p) return html(p); }
    const wrk = req.method === 'GET' && path.match(/^\/ranked\/wrs(\d)(\d\d)[a-f]$/);
    if (wrk) return Response.redirect(new URL(`/wrs/s${wrk[1]}r${wrk[2]}`, url).toString(), 302);
    const spm = req.method === 'GET' && path.match(/^\/ranked\/([a-z0-9]+)$/);     // a special event's own page
    if (spm && SPECIALS.some((s) => s.key === spm[1])) return html(inLang(L, () => specialPage(env, spm[1])));
    // (any series or special event with its images in src/seriesimages.js: santa12, santa20 too)
    const sim = req.method === 'GET' && path.match(/^\/series\/([a-z0-9]+)(-logo|-banner)?\.webp$/);
    // (a World Rally Series round's session, wrs003a...: the series' own)
    const simk = sim && sim[1].replace(/^wrs\d{3}[a-f]$/, 'wrs') + (sim[2] || '');
    if (simk && SERIES_IMAGES[simk]) {                 // the ranked series' tiles and logos (src/seriesimages.js)
      return new Response(Uint8Array.from(atob(SERIES_IMAGES[simk]), (c) => c.charCodeAt(0)),
        { headers: { 'Content-Type': 'image/webp', 'Cache-Control': 'public, max-age=604800' } });
    }
    if (path === '/' && req.method === 'GET') return html(inLang(L, () => sitePage(env)));
    if (path === '/discord/interactions' && req.method === 'POST') return discordInteraction(req, env, ctx);
    if (path === '/discord/bot' && req.method === 'GET') {
      const add = addBotUrl((await discordGet(env, 'app') || {}).id);
      return Response.redirect(add || url.origin + '/discord', 302);
    }

    const qDate = url.searchParams.get('date') || dayOf(Date.now());
    const qSlot = +(url.searchParams.get('slot') || 1);
    if (path === '/api/challenges/today' || path === '/api/challenges') {
      const date = path.endsWith('today') ? dayOf(Date.now()) : qDate;
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return err('bad date');
      if (date > dayOf(Date.now())) return err('no peeking', 403);
      // (the same for everybody, with two whole roads in it: a minute's copy, the last good one while the database refuses)
      return json({ date, challenges: await nearby('challenges:' + date, 60, () => challengesFor(env, date), { lastGood: 3600 }) });
    }
    if (path === '/api/challenge/today' || path === '/api/challenge') {   // one daily (default daily 1)
      const date = path.endsWith('today') ? dayOf(Date.now()) : qDate;
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || ![1, 2].includes(qSlot)) return err('bad date or slot');
      if (date > dayOf(Date.now())) return err('no peeking', 403);
      const ch = await challengeFor(env, date, qSlot);
      return ch ? json(ch) : err('no challenge yet', 404);
    }
    if (path === '/api/leaderboard') {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(qDate) || ![1, 2].includes(qSlot)) return err('bad date or slot');
      return json(await nearby(boardKey(qDate, qSlot), BOARD_S, () => leaderboard(env, qDate, qSlot), { lastGood: 600 }));
    }
    if (path === '/api/live/ticket' && req.method === 'POST') {   // the live relay's ticket (src/livetickets.js)
      const me = await playerFrom(req, env);
      if (!me) return err('sign in with Steam first', 401);
      if (me.banned) return err('this account is banned', 403);
      return json(await liveTicket(env, me));
    }
    // Buy Me a Coffee's webhook and the current supporters (src/supporters.js): the app's thank-you bar
    if (path === '/api/bmc/webhook' && req.method === 'POST') return bmcWebhook(req, env);
    if (path === '/api/supporters' && req.method === 'GET') {
      return new Response(JSON.stringify(await currentSupporters(env)), { headers: { 'Content-Type': 'application/json',
        'Cache-Control': 'public, max-age=300', 'Access-Control-Allow-Origin': '*' } });
    }
    // Twitch subs and the overlay's alerts (src/twitchsubs.js)
    if (path === '/api/twitch/eventsub' && req.method === 'POST') return eventSubHook(req, env, { lookChanged: looksChanged(env) });
    if ((path === '/api/broadcast/twitch' || path === '/api/twitch/alerts') && req.method === 'GET') {   // (the overlays')
      return new Response(JSON.stringify(await recentAlerts(env, url.searchParams.get('since'))), { headers: {
        'Content-Type': 'application/json', 'Cache-Control': 'no-store', 'Access-Control-Allow-Origin': '*' } });
    }
    if (path === '/api/me/twitch/unlink' && req.method === 'POST') {
      const me = await playerFrom(req, env);
      if (!me) return err('sign in with Steam first', 401);
      if (!sameSite(req, url)) return err('refused: not from this site', 403);
      return json(await unlinkTwitch(env, me, looksChanged(env)));
    }
    if (path === '/auth/twitch/link') {
      const r = await linkStart(env, url.origin, await playerFrom(req, env));
      if (r.error) return page(L, 'Twitch', '{0}', escapeHtml(r.error));
      return Response.redirect(r.login ? `${url.origin}${r.login}` : r.url, 302);
    }
    if (path === '/auth/twitch/callback') {
      const r = await twitchCallback(env, url, await playerFrom(req, env), { lookChanged: looksChanged(env) });
      if (r.redirect) return Response.redirect(`${url.origin}${r.redirect}`, 302);
      return page(L, r.title, '{0}', escapeHtml(r.error));
    }
    if (path === '/api/twitch' && req.method === 'GET') {   // ACR Daily live on Twitch now (src/twitch.js): the strip
      return new Response(JSON.stringify(await twitchStatus(env)), { headers: { 'Content-Type': 'application/json',
        'Cache-Control': 'public, max-age=30', 'Access-Control-Allow-Origin': '*' } });
    }
    if (path === '/api/live') {
      if (req.method === 'POST') return await postLive(req, env);   // (await: its errors are for the catch below)
      if (url.searchParams.get('slot') === 'all') return json(await liveNow(env, qDate, null));
      if (![1, 2].includes(qSlot)) return err('bad slot');
      return json(await liveNow(env, qDate, qSlot));
    }
    if (path === '/api/cars') return json(CARS);
    if (path === '/api/mod-cars') return json(await cached(env, 'mod-cars', 10 * 60e3, () => modCarNames(env)));
    // the app's COMMUNITY page (src/community.js): other tools' stages only to an app that installs them (minApp)
    if (path === '/api/community') {
      const app = appVersionOf(req);
      // (signed in: the mods I sent that aren't up yet, for me alone: I drive them first, src/mods.js)
      const me = bearerToken(req) ? await playerFrom(req, env) : null, own = me ? await ownDownloads(env, me) : { mine: [], votes: [] };
      return json({ ...catalog(env.SITE_URL || '', { test: testBuild(app), app, mine: own.mine }), ratings: await ratings(env, me, own.votes) });
    }
    if (path === '/api/stats') {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(qDate) || ![1, 2].includes(qSlot) || qDate > dayOf(Date.now())) return err('bad date or slot');
      const st = await statsCached(env, qDate, qSlot);
      return st ? json(st) : err('no stage', 404);
    }
    // the weekly results are gone (the wager daily counts only for those who staked): old links land on today's stages
    if (path === '/api/week') return err('the weekly results are no more', 410);
    if (path === '/week') return Response.redirect(url.origin + '/', 301);
    if (path === '/guide') return html(inLang(L, () => guidePage(env)));
    if (path === '/admin') {   // the moderation page: it holds nothing itself (the admin key is asked for), no one else's script
      return new Response(adminPage(), { headers: { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': ADMIN_CSP,
        'X-Robots-Tag': 'noindex', 'Cache-Control': 'no-store', 'X-Frame-Options': 'DENY' } });
    }
    if (path === '/discord') {   // every Discord link (website, app) comes here, so the invite can change any time
      const invite = await discordInvite(env);
      return invite ? Response.redirect(invite, 302) : page(L, 'Discord', 'The ACR Daily Discord opens soon.');
    }
    if (path === '/brand/acr-daily-icon-512.png') {   // the logo as a PNG (the Discord bot's avatar)
      return new Response(Uint8Array.from(atob(ICON_PNG), (c) => c.charCodeAt(0)),
        { headers: { 'Content-Type': 'image/png', 'Cache-Control': 'public, max-age=86400' } });
    }
    if (path === NO_PICTURE || path === NO_FLAG) {   // the "?" of a driver without a picture, or a flag (src/nopicture.js)
      return new Response(Uint8Array.from(atob(path === NO_FLAG ? NO_FLAG_PNG : NO_PICTURE_PNG), (c) => c.charCodeAt(0)),
        { headers: { 'Content-Type': 'image/png', 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'public, max-age=86400' } });
    }
    const cm = path.match(/^\/community\/([a-z0-9-]+)\.webp$/);   // a community's picture (the home page's spotlight)
    if (cm && Object.hasOwn(IMAGES, cm[1])) {
      return new Response(Uint8Array.from(atob(IMAGES[cm[1]]), (c) => c.charCodeAt(0)),
        { headers: { 'Content-Type': 'image/webp', 'Cache-Control': 'public, max-age=604800' } });
    }
    const sm = path.match(/^\/stage\/(\d{4}-\d{2}-\d{2})\/([12])$/);
    if (sm) return html(inLang(L, () => statsPage(sm[1], +sm[2], env)));
    if (path === '/api/routes' && req.method === 'GET') return json(await listRoutes(env));
    if (path === '/api/stagenames' && req.method === 'GET') {   // the game's names for each stage, in every language
      return json({ names: await stageNames(env) }, 200, { 'Cache-Control': 'public, max-age=3600' });
    }
    if (path === '/api/route' && req.method === 'GET') {   // one stage's route (the lab map's stage picker)
      // (or by the game's stage id: the name a replay or the app has is the game's, in the player's language)
      const sid = url.searchParams.get('stageId') || '';
      const r = await env.DB.prepare('SELECT track, points FROM routes WHERE track = ?').bind(url.searchParams.get('track') || '').first() ||
        (sid ? await env.DB.prepare('SELECT track, points FROM routes WHERE lower(stage_id) = lower(?)').bind(sid).first() : null);
      return r ? json({ track: r.track, route: JSON.parse(r.points) }) : err('not found', 404);
    }
    if (path === '/lab/map') return html(inLang(L, () => labMapPage()));   // EXPERIMENTAL: the stages on satellite imagery
    if (path === '/api/routes/contribute' && req.method === 'POST') return contributeRoute(req, env);
    // a clean run on a stage or in a car the site doesn't know all of: ACR Launcher's, or put in by hand (src/poolmods.js)
    if (path === '/api/pool/run' && req.method === 'POST') {
      const p = await playerFrom(req, env);
      if (!p) return err('sign in with Steam first', 401);
      if (p.banned) return err('this account is banned', 403);
      return tooOld(env, req, null, null) || poolRun(req, env, p, Date.now(), { json, err, check: checkContribution });
    }
    if (path === '/api/admin/modfiles') return isAdmin(req, env) ? adminFiles(env, url, { json, err }) : err('not allowed', 403);   // (src/modprints.js)
    if (path.startsWith('/api/admin/poolmods')) return isAdmin(req, env) ? poolAdmin(req, env, path, Date.now(), { json, err }) : err('not allowed', 403);
    let rm = path.match(/^\/api\/runs\/(\d+)$/);
    if (rm) {
      const d = await runDetail(env, +rm[1]);
      return d ? json(d) : err('not found', 404);
    }
    rm = path.match(/^\/api\/runs\/(\d+)\/report$/);
    if (rm && req.method === 'POST') return reportRun(req, env, url, +rm[1]);
    rm = path.match(/^\/run\/(\d+)$/);
    if (rm) return html(inLang(L, () => viewerPage(+rm[1])));
    let m = path.match(/^\/api\/runs\/(\d+)\/trace$/);
    if (m) {
      const r = await nearby(`run:${+m[1]}`, 60, () => found(env, () =>
        env.DB.prepare("SELECT id, track, car, total_ms, resets FROM runs WHERE id = ? AND status = 'finished'").bind(+m[1]).first()), { lastGood: 600 });
      const trace = r && await keptTrace(env, 'runs', r);
      return trace ? json({ id: r.id, track: r.track, car: r.car, totalMs: r.total_ms, trace }) : err('not found', 404);
    }
    const cv = path.match(/^\/api\/changelog\/(\d+\.\d+\.\d+(?:\.\d+)?)$/);   // (0.1.5.1: a test build's)
    if (cv) {   // the app's WHAT'S NEW screen (src/changelog.js); ?since=<the version it saw last>: the ones skipped too
      const since = url.searchParams.get('since');
      const e = inLang(L, () => changelogFor(cv[1], latestVersion(env), since && /^\d+(\.\d+){0,3}$/.test(since) ? since : null));
      return e ? json(e) : err('no changelog for that version', 404);
    }
    // the ACR Remixer builds an app fetches by itself, without an update of its own (src/remixers.js)
    if (path === '/api/remixers') return json(remixersOut());
    // LIVE NOW: how many apps are open (each open app calls every 2 minutes; src/presence.js)
    if (path === '/api/online' && req.method === 'GET') {                      // ... and over time (COMMUNITY's Stats)
      return json(await adminOnline(env, url.searchParams.get('days'), Date.now(), (key, ms, build) => cached(env, key, ms, build)));
    }
    // ACR Daily in numbers: players, countries, stages (src/playerstats.js): worked out once an hour
    if (path === '/api/numbers' && req.method === 'GET') return json(await cached(env, 'numbers', 3600000, () => playerStats(env, Date.now())));
    if (path === '/api/presence') return presenceApi(req, env, Date.now(), { json, err });
    if (path === '/api/version') {
      // url / sha256: the apps' UPDATE (the one-file exe); download / downloadSha256: the website's (the installer's zip)
      const site = siteDownloadUrl(env);
      const [sha256, siteSha] = await Promise.all([releaseSha256(env, ctx),
        site === downloadUrl(env) ? null : releaseSha256(env, ctx, site)]);
      // min / minFrom: the oldest app the server takes from that day (MIN_APP_VERSION / MIN_APP_FROM): an app below it
      // updates itself at once (client app.check_update). Today's rule; none today: the one to come
      const today = minApp(env, dayOf(Date.now()));
      const rule = today.min ? today : minApp(env, null);
      return json({ latest: latestVersion(env), url: downloadUrl(env), sha256, download: site,
                    downloadSha256: site === downloadUrl(env) ? sha256 : siteSha, release: releasePage(env),
                    min: rule.min, minFrom: rule.from });
    }
    // old links to the download on this server go to the current GitHub release
    if ((path === '/download/ACR-Daily.exe' || path === '/download/ACR-Daily.exe.sha256') && /^https:/.test(downloadUrl(env))) {
      return Response.redirect(downloadUrl(env) + (path.endsWith('.sha256') ? '.sha256' : ''), 302);
    }
    if (path === '/api/runs' && req.method === 'POST') return await submitRun(req, env);   // (await: its errors are for the catch below)
    if (path.startsWith('/api/reports') || path.startsWith('/api/admin/reports')) {   // bug reports (src/reports.js)
      const res = await reportsApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(),
        { json, err, admin: isAdmin(req, env) || isReportsKey(req, env) });
      if (res) return res;
    }
    if (path.startsWith('/api/comments') || path.startsWith('/api/admin/comments')) {   // drivers' comments (src/comments.js)
      const res = await commentsApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(),
        { json, err, admin: isAdmin(req, env), dropDaily: (date, slot) => dropDaily(env, date, slot) });
      if (res) return res;
    }
    if (path === '/api/mods' || path.startsWith('/api/mods/') || path.startsWith('/api/admin/mods')) {   // src/mods.js
      const res = await modsApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(), { json, err, admin: isAdmin(req, env), check: checkContribution });
      if (res) return res;
    }
    if (path === '/api/rate') return rateApi(req, env, await playerFrom(req, env), sameSite(req, url) || !!bearerToken(req), Date.now(), { json, err });   // stars (src/ratings.js)
    if (path === '/api/liveries' || path.startsWith('/api/liveries/') || path.startsWith('/api/admin/liveries')) {   // src/liveries.js
      const res = await liveriesApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(),
        { json, err, admin: isAdmin(req, env) });
      if (res) return res;
    }
    if (path.startsWith('/career/shot/') || path.startsWith('/career/art/')) {
      // an in-game shot of a country's stages (src/licenceshots.js), a sponsor's, team's or championship's logo
      // (src/careerart.js: tools/career_art)
      const [pics, k] = path.startsWith('/career/shot/') ? [LICENCE_SHOTS, path.slice(13)] : [CAREER_ART, path.slice(12)];
      const key = k.replace(/\.webp$/, '');
      if (!Object.hasOwn(pics, key)) return new Response('not found', { status: 404 });
      return new Response(Uint8Array.from(atob(pics[key]), (c) => c.charCodeAt(0)),
        { headers: { 'Content-Type': 'image/webp', 'Cache-Control': 'public, max-age=604800' } });
    }
    if (path === '/career/cal.ics' || path.startsWith('/career/cal/')) {   // ROAD TO PRO's calendar feed (src/careercal.js)
      if (!careerOn(env, Date.now())) return new Response('not found', { status: 404 });
      const r = await careerCalendar(env, path, url, Date.now(), Number(env.CAREER_EPOCH) || undefined);
      if (r) return r;
    }
    if (path === '/career/licences') return Response.redirect(new URL('/licences' + url.search, url).toString(), 301);
    if (path === '/career' || path === '/licences') {   // CAREER (src/careerpage.js: COMING SOON while it is closed) and
      // LICENCES (src/licencespage.js, a page of its own since 11 Dec 2026: a beta) (under the
      // menu's CAREER since 22 Dec 2026; still kept out of search engines, as when they were hidden, the user 7 Dec 2026)
      const t0 = Date.now();
      const r = html(inLang(L, () => (path === '/licences' ? licencesPage(env)
        : careerOn(env, t0) ? careerPage(env, t0, true) : careerSoonPage(env))));
      r.headers.set('X-Robots-Tag', 'noindex, nofollow');
      return r;
    }
    if (path === '/remixer') return Response.redirect(new URL('/', url).toString(), 302);   // (a page until 22 Dec 2026)
    if (path === '/stats') return html(inLang(L, () => onlinePage(env)));     // how many are online (src/onlinepage.js)
    if (path === '/donate') return html(inLang(L, () => donatePage(env)));   // support ACR Daily (src/donatepage.js)
    if (path === '/mods') return html(inLang(L, () => modsPage(env)));   // the drivers' mods (src/modspage.js)
    if (path === '/mods/submit') return html(inLang(L, () => modCallPage(env, Date.now())));   // what a mod needs, the rounds, the template (src/modcallpage.js)
    if (path.startsWith('/mods/template/')) { const z = templateResponse(path); if (z) return z; }
    if (path === '/mods/new') return html(inLang(L, () => modSendPage(env)));   // sharing one, step by step (src/modsendpage.js)
    if (path === '/liveries') return html(inLang(L, () => liveriesPage(env)));   // the drivers' liveries (src/liverypage.js)
    if (path.startsWith('/api/replays')) {             // REPLAYS: proofs of a run, shared runs (src/replays.js)
      // (the website's share button posts with its cookie: from this site's own pages only; the app signs in by token)
      if (req.method === 'POST' && !sameSite(req, url) && !(req.headers.get('Authorization') || '').startsWith('Bearer ')) return err('not from this site', 403);
      const res = await replaysApi(req, env, path, url, await playerFrom(req, env), Date.now(), replayDeps(req, env, url));
      if (res) return res;
    }
    if (path === '/api/setups' || path.startsWith('/api/setups/')) {   // SETUPS: car setups shared (src/setups.js)
      if (req.method === 'POST' && !sameSite(req, url) && !(req.headers.get('Authorization') || '').startsWith('Bearer ')) return err('not from this site', 403);
      const res = await setupsApi(req, env, path, url, await playerFrom(req, env), Date.now(), { json, err, admin: isAdmin(req, env) });
      if (res) return res;
    }
    if (path === '/setups') return html(inLang(L, () => setupsPage()));                  // the setups, listed (src/setupspage.js)
    const setm = path.match(/^\/setups\/([a-z0-9]{10})$/);
    if (setm) return html(inLang(L, () => setupPage(setm[1])));                          // one setup: its settings, the file
    const rpm = path.match(/^\/r\/([a-z0-9]{10})$/);   // a replay's page: the run on the stage's map (src/replaypage.js)
    if (rpm) {        // (a public one's driver, stage and time in the page's meta: its link shows them where it is posted)
      const meta = await env.DB.prepare(`SELECT f.track, f.car, f.fin_ms, f.penalty_ms, f.status, f.public, p.name FROM replay_files f
          LEFT JOIN players p ON p.steam_id = f.steam_id WHERE f.code = ?`).bind(rpm[1]).first();
      const pub = meta && meta.public ? meta : null;
      return new Response(inLang(L, () => replayPage(rpm[1], pub)), { headers: { ...PAGE_HEADERS,
        ...(pub ? {} : { 'X-Robots-Tag': 'noindex, nofollow', 'Cache-Control': 'no-store' }) } });
    }
    if (path.startsWith('/api/admin/')) return admin(req, env, path);

    // ---- leagues (pages; their data comes from /api/leagues..., /api/events..., src/leagues.js)
    if (path === '/rallies') return html(inLang(L, () => leaguesPage(env)));   // (Rallies: championships and rallies)
    // (its old address: the nav said Rallies and went to /leagues, a UI review, Nov 2026; links and bookmarks go on)
    if (path === '/leagues') return Response.redirect(url.origin + '/rallies' + url.search, 301);
    if (path === '/rallies/new') return html(inLang(L, () => rallyNewPage(env)));                      // a rally: anyone's (0033)
    // ---- CUSTOM events (src/customevents.js, 0068): anyone's ranked-style session
    if (path === '/custom' && req.method === 'GET') return html(inLang(L, () => customListPage(env)));
    if (path === '/custom/new' && req.method === 'GET') return html(inLang(L, () => customEditPage(env)));
    const cum = req.method === 'GET' && path.match(/^\/c\/(\d{1,9})(\/edit|\/logo)?$/);
    if (cum && cum[2] === '/logo') return logoResponse(env, +cum[1], url.searchParams.get('v'));
    if (cum) return html(inLang(L, () => (cum[2] ? customEditPage(env, +cum[1]) : customPage(env, +cum[1]))));
    let lm = path.match(/^\/l\/([a-z0-9]{8})$/);
    if (lm) return thingPage('league', lm[1], (meta) => leaguePage(lm[1], env, meta));
    lm = path.match(/^\/l\/([a-z0-9]{8})\/banner$/);
    if (lm && req.method === 'GET') return bannerResponse(env, lm[1], url.searchParams.get('v'));
    lm = path.match(/^\/l\/([a-z0-9]{8})\/new$/);
    if (lm) return html(inLang(L, () => eventEditPage({ leagueId: lm[1] }, env)));
    lm = path.match(/^\/e\/(\d+)$/);
    if (lm) return thingPage('event', +lm[1], (meta) => eventPage(+lm[1], env, meta));
    lm = path.match(/^\/e\/(\d+)\/edit$/);
    if (lm) return html(inLang(L, () => eventEditPage({ eventId: +lm[1] }, env)));
    lm = path.match(/^\/join\/([A-Za-z0-9-]{8,9})$/);
    if (lm) {           // a private rally's invite (its code); a championship's old one opens its page (0043: asked to join)
      const code = normCode(lm[1]) || '';
      // (a hidden championship's, 0058: its invite page, where its code lets the driver in)
      const champ = code && await env.DB.prepare("SELECT id FROM leagues WHERE code = ? AND kind = 'league' AND unlisted = 0").bind(code).first();
      if (champ) return Response.redirect(url.origin + '/l/' + champ.id, 302);
      return html(inLang(L, () => joinPage(code, env)));
    }
    if (path === '/tt' || path === '/time-trial') return html(inLang(L, () => timeTrialPage(env)));
    lm = path.match(/^\/tt\/p\/([a-z0-9]{1,40})$/);   // a private time trial: its own page, not indexed, its link never sent on
    if (lm && isPrivateWeek('p-' + lm[1])) {           // (a listed one is public: an ordinary page, the main one points to it)
      const page = inLang(L, () => timeTrialPage(env, { week: 'p-' + lm[1] }));
      if (await privateListed(env, 'p-' + lm[1])) return html(page);
      return new Response(page, { headers: { ...PAGE_HEADERS,
        'X-Robots-Tag': 'noindex, nofollow', 'Referrer-Policy': 'no-referrer', 'Cache-Control': 'no-store' } });
    }
    if (path === '/live') return Response.redirect(url.origin + '/', 302);   // (the LIVE page is gone: the stage maps show who drives)
    if (path === '/api/tt' || path.startsWith('/api/tt/')) {   // the weekly time trial (src/timetrial.js)
      const quick = path === '/api/tt/live' && req.method === 'POST' && await ttPosition(req, env, await appSession(req), Date.now(), ttDeps(env));
      if (quick) return quick;
      const res = await ttApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(), ttDeps(env));
      if (res) return res;
    }
    if (path === '/api/roam' || path.startsWith('/api/roam/')) {   // the school's FREE ROAM boards (src/roam.js)
      const res = await roamApi(req, env, path, await playerFrom(req, env), sameSite(req, url), Date.now(), { json, err });
      if (res) return res;
    }
    if (path === '/api/licences' || path.startsWith('/api/licences/')) {   // CAREER > LICENCES (src/licences.js)
      const res = await licencesApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(), ttDeps(env));
      if (res) return res;
    }
    if (path === '/api/career' || path.startsWith('/api/career/')) {   // CAREER: seasons, money, garage, deals (src/career.js)
      if (!careerOn(env, Date.now())) return err('CAREER is not open yet', 404);
      const res = await careerApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(), { json, err, admin: isAdmin(req, env) });
      if (res) return res;
    }
    // REMIX, the daily on a remixed stage, ended on 15 Dec 2026 and is gone; apps up to 0.2.25 still ask whether it is on
    if (path === '/api/hardcore') return json({ on: false });
    if (path === '/api/copilot' || path.startsWith('/api/copilot/')) {   // COPILOT: the daily for two (src/copilot.js)
      const res = await copilotApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(), ttDeps(env));
      if (res) return res;
    }
    if (path === '/api/party' || path.startsWith('/api/party/')) {   // PARTY: hotseat (src/party.js)
      const res = await partyApi(req, env, path, await playerFrom(req, env), sameSite(req, url), Date.now(), ttDeps(env));
      if (res) return res;
    }
    lm = path.match(/^\/p\/([A-Za-z0-9-]{8,9})$/);
    if (lm && req.method === 'GET') {
      const code = cleanCode(lm[1]), there = code && await env.DB.prepare('SELECT 1 AS x FROM parties WHERE code = ?').bind(code).first();
      const res = html(inLang(L, () => partyPage(env, there ? code : null)), there ? 200 : 404);
      res.headers.set('X-Robots-Tag', 'noindex, nofollow');
      return res;
    }
    if (path === '/api/casual' || path.startsWith('/api/casual/') || path.startsWith('/api/n/')) {   // CASUAL: lobbies of up to 4 (src/casual.js)
      const res = await casualApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(), ttDeps(env));
      if (res) return res;
    }
    lm = path.match(/^\/n\/([A-Za-z0-9_-]{12})$/);   // CASUAL's pacenotes page for someone without the game: its token is the key, never indexed
    if (lm) {
      const pg = await casualPage(env, lm[1], Date.now(), L, url.searchParams.get('ss'), await playerFrom(req, env));   // (the app's QR asks for its language: ?lang=; ?ss=: a crew event's stage)
      return new Response(pg.body, { status: pg.status, headers: { ...PAGE_HEADERS, 'X-Robots-Tag': 'noindex, nofollow',
        'Referrer-Policy': 'no-referrer', 'Cache-Control': 'no-store' } });
    }
    if (path === '/credits') return html(inLang(L, () => creditsPage(env)));
    if (path === '/report') return html(inLang(L, () => reportPage(env)));   // a bug report (src/reportpage.js)
    if (path === '/changelog') return html(inLang(L, () => changelogPage(env)));   // what's new in each app version (src/changelog.js)
    if (path === '/shop') return Response.redirect(url.origin + '/credits#shop', 302);   // (the shop is on /credits)
    // ---- messages, 1V1s (head-to-heads) and cups (src/social.js, h2h.js, cups.js; their pages: src/socialpages.js)
    if (path === '/inbox') return html(inLang(L, () => inboxPage(env)));
    if (path === '/1v1') return html(inLang(L, () => h2hPage(env)));
    if (path === '/h2h') return Response.redirect(`${url.origin}/1v1${url.search}`, 301);
    if (path === '/cups') return html(inLang(L, () => cupsPage(env)));
    lm = path.match(/^\/cup\/([a-z0-9]{8})$/);
    if (lm) {                                          // (a team cup's: its own page; the app links a match's cup here)
      if (await env.DB.prepare('SELECT 1 AS x FROM team_cups WHERE id = ?').bind(lm[1]).first()) return Response.redirect(`${url.origin}/tcup/${lm[1]}`, 302);
      return thingPage('cup', lm[1], (meta) => cupPage(lm[1], env, meta));
    }
    // ---- team 1V1s and team cups (src/teamh2h.js, teamcups.js; their pages: src/teampages.js)
    if (path === '/team1v1') return html(inLang(L, () => teamH2hPage(env)));
    if (path === '/tcups') return html(inLang(L, () => teamCupsPage(env)));
    lm = path.match(/^\/tcup\/([a-z0-9]{8})$/);
    if (lm) return html(inLang(L, () => teamCupPage(lm[1], env)));
    // ---- drivers: their pages, names, pictures, teams; the world ranking (src/drivers.js, driverpages.js, rating.js)
    lm = path.match(/^\/d\/(\d{17})$/);
    if (lm) return thingPage('driver', lm[1], (meta) => driverPage(lm[1], env, meta));
    if (path === '/ranking') return html(inLang(L, () => rankingPage(env)));
    if (path === '/teams') return html(inLang(L, () => teamsPage(env)));
    lm = path.match(/^\/t\/([a-z0-9]{8})$/);
    if (lm) return thingPage('team', lm[1], (meta) => teamPage(lm[1], env, meta));
    lm = path.match(/^\/avatar\/(\d{17})$/);
    if (lm && req.method === 'GET') return avatarResponse(env, lm[1], url.searchParams.get('v'));
    if (path === '/me') {                              // my own page (signing in first)
      const me = await playerFrom(req, env);
      return Response.redirect(url.origin + (me ? '/d/' + me.steam_id : '/login?next=/me'), 302);
    }
    if (path === '/calendar') {                        // my calendar: on my own page (src/calendar.js)
      const me = await playerFrom(req, env);
      return Response.redirect(url.origin + (me ? `/d/${me.steam_id}#calendar` : '/login?next=/calendar'), 302);
    }
    if (path.startsWith('/api/drivers/') || path === '/api/ranking' || path.startsWith('/api/teams') || path === '/api/me/name' ||
        path === '/api/me/avatar' || path === '/api/me/country' || path === '/api/countries') {
      const res = await driversApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(),
        { json, err, site: url.origin, namesChanged: () => dropRecentBoards(env) });
      if (res) return res;
    }
    // ---- my calendar: every event I'm in, as a feed calendar apps subscribe to (src/calendar.js); the feed itself
    // needs no sign-in (its token is its key)
    if (path === '/api/me/calendar' || path === '/api/me/calendar/reset' || path.startsWith('/cal/')) {
      const res = await calendarApi(req, env, path, url, path.startsWith('/cal/') ? null : await playerFrom(req, env), sameSite(req, url),
        Date.now(), { json, err });
      if (res) return res;
    }
    if (path === '/api/players' || path.startsWith('/api/inbox') || path.startsWith('/api/h2h') || path.startsWith('/api/cups') ||
        path.startsWith('/api/th2h') || path.startsWith('/api/tcups')) {
      // (every driver in their answers with their team's tag: src/drivers.js withTeams)
      const teamsJson = async (data, status, extra) => json(await withTeams(env, data), status, extra);
      const me = await playerFrom(req, env), same = sameSite(req, url), now = Date.now(), helpers = { json: teamsJson, err };
      const res = await socialApi(req, env, path, url, me, same, now, helpers) || await h2hApi(req, env, path, me, same, now, helpers)
        || await cupsApi(req, env, path, me, same, now, helpers) || await th2hApi(req, env, path, me, same, now, helpers)
        || await tcupsApi(req, env, path, me, same, now, helpers);
      if (res) return res;
    }
    if (path.startsWith('/api/shop')) {                // the shop (credits): looks, src/shop.js
      const res = await shopApi(req, env, path, await playerFrom(req, env), sameSite(req, url), Date.now(),
        { json, err, balanceOf, lookChanged: looksChanged(env) });
      if (res) return res;
    }
    if (path.startsWith('/api/credits')) {             // credits (a prototype: CREDITS_FROM), src/credits.js
      // has the driver started that daily already (a first start, or a run)?
      const countedStart = async (date, slot, sid) => !!await env.DB.prepare(`SELECT 1 AS x FROM attempts WHERE steam_id = ?1
        AND date = ?2 AND slot = ?3 UNION SELECT 1 FROM runs WHERE steam_id = ?1 AND date = ?2 AND slot = ?3 LIMIT 1`).bind(sid, date, slot).first();
      const res = await creditsApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(), { json, err, countedStart });
      if (res) return res;
    }
    if (path === '/api/liverallies' || path.startsWith('/api/liverallies/')) {   // live rallies, in the app (src/liverallies.js)
      // (the website registers for a special event with its cookie: from this site's own pages only)
      if (req.method === 'POST' && !sameSite(req, url)) return err('not from this site', 403);
      const res = await liveApi(req, env, path, await playerFrom(req, env));
      if (res) return res;
    }
    if (path === '/api/wrs' || path.startsWith('/api/wrs/')) {   // World Rally Series '27 (src/wrsapi.js)
      const res = await wrsApi(req, env, path, await playerFrom(req, env));
      if (res) return res;
    }
    if (path === '/api/custom' || path.startsWith('/api/custom/')) {   // CUSTOM events (src/customevents.js)
      const res = await customApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url));
      if (res) return res;
    }
    const evLive = req.method === 'POST' && path.match(/^\/api\/events\/(\d+)\/live$/);   // (a car's position: one question, when nothing is unusual)
    const quick = evLive && await eventPosition(req, env, +evLive[1], await appSession(req), Date.now());
    if (quick) return quick;
    if (path.startsWith('/api/leagues') || path.startsWith('/api/events') || path.startsWith('/api/seasons') || path === '/api/rallies' ||
        path === '/api/catalog' || path === '/api/me' || path === '/api/me/events' || path === '/api/places') {
      const res = await leaguesApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url));
      if (res) return res;
    }
    // ---- by email (src/emaillogin.js): /login asks which, /login/steam is Steam's; off, /login is Steam's as ever
    if (path === '/privacy') return html(inLang(L, () => privacyPage(env)));
    if (path === '/auth/methods' || path.startsWith('/auth/email/')) {
      lm = path.match(/^\/auth\/email\/([0-9a-f]{64})$/);
      if (lm && req.method === 'GET') {
        const who = await linkOf(env, lm[1]);
        const res = html(inLang(L, () => emailLinkPage(env, lm[1], who)));
        res.headers.set('Referrer-Policy', 'same-origin');      // (the link is a key: never in another site's log)
        res.headers.set('Cache-Control', 'no-store');
        return res;
      }
      const res = await emailApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(),
        { json, err, safeNext, say: (fn) => inLang(L, fn), cookie: (token) => (token ? sessionCookie(token, url) : `${SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0`) });
      if (res) return res;
    }
    if (path === '/auth/link/steam') {                 // LINK STEAM: an email account to its driver's Steam account
      const me = await playerFrom(req, env);
      if (!me || !isEmailId(me.steam_id)) return Response.redirect(url.origin + '/me', 302);
      const ticket = await signInTicket(env, { s: randomToken().slice(0, 40), n: '/me', l: me.steam_id });
      if (env.DEV_LOGIN === '1' && url.searchParams.get('dev')) {
        return Response.redirect(`${url.origin}/auth/dev?t=${ticket}&steamId=${encodeURIComponent(url.searchParams.get('dev'))}` +
          `&name=${encodeURIComponent(url.searchParams.get('name') || 'Dev Driver')}`, 302);
      }
      return Response.redirect(steamLoginUrl(url.origin, ticket), 302);
    }
    if (path === '/login' && mailOn(env) && !url.searchParams.get('dev')) {
      return html(inLang(L, () => signInPage(env, safeNext(url.searchParams.get('next')))));
    }
    if (path === '/login' || path === '/login/steam') {  // the website's Steam sign-in, back to `next` afterwards
      const ticket = await signInTicket(env, { s: randomToken().slice(0, 40), n: safeNext(url.searchParams.get('next')) });
      if (env.DEV_LOGIN === '1' && url.searchParams.get('dev')) {   // local testing: no Steam
        return Response.redirect(`${url.origin}/auth/dev?t=${ticket}&steamId=${encodeURIComponent(url.searchParams.get('dev'))}` +
          `&name=${encodeURIComponent(url.searchParams.get('name') || 'Dev Driver')}`, 302);
      }
      return Response.redirect(steamLoginUrl(url.origin, ticket), 302);
    }
    // ---- signing in the PC with a phone (src/qrlogin.js): the page the app's QR opens, and its API
    lm = path.match(/^\/q\/([\w-]{64})$/);
    if (lm && req.method === 'GET') {
      const me = await playerFrom(req, env), c = await readCode(env, lm[1]);
      return html(inLang(L, () => qrPage(env, lm[1], c, me)));
    }
    if (path.startsWith('/auth/qr/')) {
      const res = await qrApi(req, env, path, url, await playerFrom(req, env), sameSite(req, url), Date.now(), { json, err });
      if (res) return res;
    }
    if (path === '/logout' && req.method === 'POST') {
      const t = cookieToken(req);
      if (t) await env.DB.prepare('DELETE FROM sessions WHERE token_hash = ?').bind(await sha256(t)).run();
      return new Response(null, { status: 303, headers: { Location: safeNext(url.searchParams.get('next')),
        'Set-Cookie': `${SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0` } });
    }

    // ---- Steam sign-in. The app's (from 0.0.20) comes back to the app on its own PC (RFC 8252 loopback): the app
    // listens on 127.0.0.1:port and opens /auth/steam/start?state&port&challenge (challenge = sha256 of a verifier only
    // it knows); after Steam the browser is sent to the app with a one-time code, which the app swaps for its token
    // at /auth/exchange with the verifier. Whoever has the sign-in link gets nothing (the code goes to the PC that
    // signs in). The website's (/login) goes back to its page with the cookie. Until Steam has answered, nothing is
    // written: the sign-in's details travel in a signed ticket (signInTicket).
    if (path === '/auth/steam/start') {
      const state = url.searchParams.get('state') || '';
      if (!/^[\w-]{16,64}$/.test(state)) return err('bad state');
      const port = Number(url.searchParams.get('port')), challenge = url.searchParams.get('challenge') || '';
      if (!(Number.isInteger(port) && port >= 1024 && port <= 65535) || !/^[0-9a-f]{64}$/.test(challenge)) {
        return page(L, 'Update ACR Daily', 'This version of the app can no longer sign in. Get the new one from {0}, then sign in from it.',
          '<a href="/" style="color:#FF4655">acrdaily.com</a>');
      }
      return Response.redirect(steamLoginUrl(url.origin, await signInTicket(env, { s: state, p: port, c: challenge })), 302);
    }
    if (path === '/auth/steam/callback') {
      const ticket = url.searchParams.get('t') || '';
      const t = await readTicket(env, ticket);
      if (!t) return page(L, 'Sign-in expired', 'Start again from the ACR Daily app or the website.');
      const v = await verifySteam(url);
      // the address Steam signed is this very one: the ticket read is the one this sign-in started with
      let signed = null;
      try { signed = new URL(url.searchParams.get('openid.return_to') || ''); } catch { /* none */ }
      if (v.steamId && !(signed && signed.origin === url.origin && signed.pathname === '/auth/steam/callback' &&
          signed.searchParams.get('t') === ticket)) {
        v.steamId = null;
        v.error = 'bad';
      }
      if (!v.steamId) {
        console.error('steam sign-in:', v.error);
        // the same sign-in again, while its ticket lasts: the app keeps waiting for it, the website goes back to the
        // same page afterwards
        const again = `<a href="${escapeHtml(steamLoginUrl(url.origin, ticket))}" style="color:#FF4655">${inLang(L, () => tr('Try again'))}</a>`;
        if (v.error === 'cancelled') return page(L, 'Sign-in cancelled', 'You have not been signed in. {0}', again);
        if (v.error.startsWith('steam')) {
          return page(L, 'Steam did not answer', 'Steam rejected the verification ({1}). Please try again in a minute or two. {0}',
            again, escapeHtml(v.error));
        }
        return page(L, 'Steam sign-in failed', 'Steam did not confirm this sign-in. {0}', again);
      }
      if (!await firstAnswer(env, t)) return page(L, 'Sign-in expired', 'Start again from the ACR Daily app or the website.');
      const linked = await linkTicket(req, env, t, v.steamId);
      if (linked) return page(L, 'Steam sign-in failed', linked);
      const prof = await completeLogin(env, v.steamId);
      return t.n ? webSignedIn(prof.token, t.n, url) : appSignedIn(env, t.s, t.p, prof);
    }
    if (path === '/auth/exchange' && req.method === 'POST') {   // the app: its one-time code + verifier -> its token
      const b = await req.json().catch(() => null) || {};
      const state = String(b.state || '');
      const row = await env.DB.prepare('SELECT * FROM logins WHERE state = ? AND token IS NOT NULL AND code IS NOT NULL').bind(state).first();
      if (!row || row.code !== await sha256(String(b.code || '')) || row.challenge !== await sha256(String(b.verifier || ''))) {
        return err('sign-in not found or expired: sign in again', 404);
      }
      // the token handed over once; the row stays (until it is old) so Steam's answer can't sign in a second time
      await env.DB.prepare('UPDATE logins SET token = NULL, code = NULL WHERE state = ?').bind(state).run();
      return json({ token: row.token, steamId: row.steam_id, name: row.name });
    }
    if (path === '/auth/dev' && env.DEV_LOGIN === '1') {   // local testing only (wrangler dev): Steam's part, stood in for
      const steamId = url.searchParams.get('steamId') || '76561190000000001', name = url.searchParams.get('name') || 'Dev Driver';
      if (url.searchParams.get('t')) {                     // a sign-in started as a real one (app or website)
        const t = await readTicket(env, url.searchParams.get('t'));
        if (!t || !await firstAnswer(env, t)) return page(L, 'Sign-in expired', 'dev login');
        const linked = await linkTicket(req, env, t, steamId);
        if (linked) return page(L, 'Steam sign-in failed', linked);
        const prof = await completeLogin(env, steamId, name);
        return t.n ? webSignedIn(prof.token, t.n, url) : appSignedIn(env, t.s, t.p, prof);
      }
      // the tests' plain dev logins, picked up with /auth/poll
      const state = url.searchParams.get('state') || '';
      await env.DB.prepare('INSERT OR IGNORE INTO logins (state, created) VALUES (?, ?)').bind(state, Date.now()).run();
      const prof = await completeLogin(env, steamId, name);
      await env.DB.prepare('UPDATE logins SET token = ?, steam_id = ?, name = ? WHERE state = ? AND port IS NULL')
        .bind(prof.token, prof.steamId, prof.name, state).run();
      return page(L, 'Signed in as {0}', 'dev login', escapeHtml(prof.name));
    }
    // the tests' dev logins only (the app's old way: whoever had the state got the token)
    if (path === '/auth/poll' && env.DEV_LOGIN === '1') {
      const state = url.searchParams.get('state') || '';
      const row = await env.DB.prepare('SELECT * FROM logins WHERE state = ? AND token IS NOT NULL AND port IS NULL').bind(state).first();
      if (!row) return json({ waiting: true });
      await env.DB.prepare('DELETE FROM logins WHERE state = ?').bind(state).run();
      return json({ token: row.token, steamId: row.steam_id, name: row.name });
    }
    if (path === '/auth/logout' && req.method === 'POST') {
      const m2 = (req.headers.get('Authorization') || '').match(/^Bearer\s+([0-9a-f]{64})$/);
      if (m2) await env.DB.prepare('DELETE FROM sessions WHERE token_hash = ?').bind(await sha256(m2[1])).run();
      return json({ ok: true });
    }
    // an address that is no page: a page saying so, with the way back (the API's, and anything but a GET: JSON, as before)
    if ((req.method === 'GET' || req.method === 'HEAD') && !/^\/(api|auth)(\/|$)/.test(path)) {
      return html(inLang(L, () => notFoundPage(env, 'page')), 404);
    }
    return err('not found', 404);
  } catch (e) {
    return failed(e, req, path);
  }
}

/** For the live relay's Worker alone (live/cloudflare/wrangler.toml, its SITE binding): this entry has no address on the internet.
 *  GET /key: the key it checks the apps' tickets with; GET /stagenames: as /api/stagenames. */
export const liveInternal = {
  async fetch(req, env) {
    const { pathname } = new URL(req.url);
    if (pathname === '/key') return new Response([...await liveKey(env)].map((b) => b.toString(16).padStart(2, '0')).join(''));
    if (pathname === '/stagenames') return json({ names: await stageNames(env) });
    return err('not found', 404);
  },
};

export default {
  async fetch(req, env, ctx) {
    const L = pickLang(req);   // the language: ?lang=, the cookie, the browser's (src/i18n.js)
    const path = new URL(req.url).pathname.replace(/\/+$/, '') || '/';
    if (shed(env, req.method, path)) return localized(busy(503, 30), L, req);   // (SHED, wrangler.toml: before anything asks the database)
    const meter = metered(env, `${req.method} ${new URL(req.url).pathname}`);   // (what it asks of the database, for a few: src/dbmeter.js)
    let status = 500;                                    // (nothing answered: an error of ours)
    try {
      await freshMods(meter.env, ctx);   // the drivers' mods, known to what follows as the catalogue's own are (src/modset.js)
      const who = async () => { const t = bearerToken(req) || cookieToken(req); return t && sha256(t); };
      const asked = await replicated(patient(meter.env, patienceFor(env, req.method, path)), req, path, who);   // (REPLICA_SHARE, wrangler.toml)
      const answer = () => route(req, asked, ctx, L)
        .catch((e) => failed(e, req, path));             // (what route gives back without waiting for it, a run, a position, presence: past its own catch)
      let res = await answer();
      if (res.status >= 400 && res.status !== 503 && toPrimary(asked)) res = await answer();   // (a read replica may not have it yet: the primary says)
      const token = req.method === 'POST' && !tells(req.method, path) && await who();
      if (token) { await forgetMe(token); await acted(env, token); }   // (something done, a sign-out too: who they are is read again. After it, as the app asks all the time)
      const out = await localized(res, L, req);
      status = out.status;
      return out;
    } finally { meter.done(); answered(env, ctx, status); }   // (how many failed: src/loadalarm.js)
  },

  // cron (wrangler.toml [triggers]): every 5 minutes, the Discord bot, and live positions not updated for 2 minutes go
  // (the live map only shows the last minute: the table holds just who is on a stage, so reading it stays cheap);
  // every 10 minutes the Discord FAQ, once an hour the kept copies past their time, once a day (03:20 UTC) the old
  // traces (trimTraces)
  async scheduled(event, env, ctx) {
    const t = event.scheduledTime, at = new Date(t);
    ctx.waitUntil(countOnline(env, t).run().catch((e) => console.error('online count', e)));   // (every run: the admin's Online)
    ctx.waitUntil(countSteam(env, t).catch((e) => console.error('steam count', e)));
    // too many requests failed: the staff's channel (src/loadalarm.js, ALARM_CHANNEL)
    ctx.waitUntil(alarmTick(env, t, faqApi(botToken(env), env.DISCORD_GUILD_ID)).then((r) => { if (r.wrong) console.error('load alarm', r.wrong); })
      .catch((e) => console.error('load alarm', e)));
    await freshMods(env, ctx);
    // (the career's opening and its weeks' turns: a run of its own, the rest with the next one)
    if (careerOn(env, t) && careerAlone(env, t)) {
      ctx.waitUntil(careerTick(env, t).catch((e) => console.error('career', e)));
      return;
    }
    ctx.waitUntil(env.DB.batch([env.DB.prepare('DELETE FROM live WHERE updated < ?').bind(t - 2 * 60000),
      env.DB.prepare('DELETE FROM event_live WHERE updated < ?').bind(t - 2 * 60000),   // (the league events' too: one query)
      env.DB.prepare('DELETE FROM tt_live WHERE updated < ?').bind(t - 2 * 60000)])     // (and the time trial's)
      .catch((e) => console.error('live cleanup', e)));
    // stages whose new version comes at a set time: their roads (src/routesnext.js)
    ctx.waitUntil(routesDue(env, t).catch((e) => console.error('routes due', e)));
    // the post-race interview's voice messages: deleted as soon as their daily is over (src/comments.js voiceCleanup;
    // its own query: before 0060 the table isn't there, and that mustn't stop the live cleanup above)
    ctx.waitUntil(voiceCleanup(env, t).run().catch((e) => console.error('voice cleanup', e)));
    if (at.getUTCMinutes() === 30) {
      ctx.waitUntil(dropExpired(env, t).catch((e) => console.error('cache cleanup', e)));
      ctx.waitUntil(alertsCleanupStmt(env, t).run().catch((e) => console.error('twitch alerts cleanup', e)));   // (a day's kept)
      ctx.waitUntil(presenceCleanup(env, t).run().catch((e) => console.error('presence cleanup', e)));   // (closed apps' rows)
    }
    if (at.getUTCHours() === 3 && at.getUTCMinutes() === 25) ctx.waitUntil(poolCleanup(env, t).run().catch((e) => console.error('pool runs cleanup', e)));
    // the shared mods' files kept here that no mod has any more (src/modhost.js)
    if (at.getUTCHours() === 3 && at.getUTCMinutes() === 35) ctx.waitUntil(hostCleanup(env, t).catch((e) => console.error('mod files cleanup', e)));
    if (at.getUTCHours() === 3 && at.getUTCMinutes() === 20) ctx.waitUntil(trimTraces(env, t).catch((e) => console.error('trace trim', e)));
    // ModsCloud's newest liveries, with their authors' credits (src/liveryimport.js): once an hour
    if (at.getUTCMinutes() === 45) {
      ctx.waitUntil(syncModscloud(env, t).then((r) => { if (r.error) console.error('modscloud liveries', r.error); })
        .catch((e) => console.error('modscloud liveries', e)));
    }
    // ACR Launcher itself: its newest version, and whether what we count on in it is as it was (src/launcherwatch.js), twice a day
    if (at.getUTCHours() % 12 === 4 && at.getUTCMinutes() === 40) ctx.waitUntil(watchLauncher(env, t).catch((e) => console.error('ACR Launcher watch', e)));
    // ACR Launcher's library: what is new in it joins the pool (src/poolmods.js), once an hour
    if (at.getUTCMinutes() === 50) {
      ctx.waitUntil(syncLibrary(env, t).then((r) => { if (r.error || r.errors.length) console.error('ACR Launcher library', r.error || r.errors.join(' / ')); })
        .catch((e) => console.error('ACR Launcher library', e)));
    }
    // (published whether or not the day's messages could be made this time: on 1 Jan 2027 the busy database stopped it run after run)
    ctx.waitUntil(discordTick(env, event.scheduledTime).then((r) => { if (r.error) console.error('discord', r.error); }, (e) => console.error('discord', e))
      .then(() => whenBusy(() => discordPublish(env, t)))
      .then((r) => { for (const [k, v] of Object.entries(r)) if (v !== 'published') console.error('discord publish', k, v); })
      .catch((e) => console.error('discord publish', e)));
    // the channels that follow some teams get the settled day (src/discordteams.js)
    ctx.waitUntil(whenBusy(() => discordTeams(env, t)).then((r) => {
      for (const [k, v] of Object.entries(r)) if (/^error/.test(v)) console.error('discord teams', k, v);
    }).catch((e) => console.error('discord teams', e)));
    // event cards queued by the admin (src/discordrsvp.js postQueued)
    ctx.waitUntil(discordQueued(env, t).then((r) => {
      for (const [k, v] of Object.entries(r)) if (v !== 'posted') console.error('discord event card', k, v);
    }).catch((e) => console.error('discord event card', e)));
    ctx.waitUntil(discordEvents(env, event.scheduledTime).then((r) => {
      for (const [k, v] of Object.entries(r)) if (/^(error|refused)/.test(String(v))) console.error('discord events', k, v);
    }).catch((e) => console.error('discord events', e)));
    // #stream: ACR Daily gone live on Twitch (src/twitchdiscord.js; Twitch's answer cached a minute)
    ctx.waitUntil(discordStream(env, t).then((r) => { if (r && r.error) console.error('discord stream', r.error); })
      .catch((e) => console.error('discord stream', e)));
    // the FAQ changes only with a deploy: looked at every 10 minutes, not every run
    if (at.getUTCMinutes() % 10 === 5) {
      ctx.waitUntil(discordFaq(env).then((r) => { if (r && r.error) console.error('discord faq', r.error); })
        .catch((e) => console.error('discord faq', e)));
      // the /event command (src/discordrsvp.js): registered once, and again when its definition changes (a deploy)
      ctx.waitUntil(discordCommands(env).then((r) => { if (r && r.error) console.error('discord commands', r.error); })
        .catch((e) => console.error('discord commands', e)));
      // #changelog: a new LATEST_VERSION (a deploy) posted once (src/changelog.js)
      ctx.waitUntil(discordChangelog(env).then((r) => { if (r && r.error) console.error('discord changelog', r.error); })
        .catch((e) => console.error('discord changelog', e)));
      // ACR Daily's own cups: sign-ups, rounds, results (src/cupdiscord.js), with the FAQ's runs: a few minutes late is fine
      ctx.waitUntil(cupDiscordTick(env, t).then((r) => { if (r.error) console.error('discord cups', r.error); })
        .catch((e) => console.error('discord cups', e)));
      // and its own team cups (the same channel)
      ctx.waitUntil(teamCupDiscordTick(env, t).then((r) => { if (r.error) console.error('discord team cups', r.error); })
        .catch((e) => console.error('discord team cups', e)));
      // the time trial: this week's stages fixed, a finished week's prizes paid (src/timetrial.js)
      ctx.waitUntil(ttTick(env, t, ttDeps(env)).catch((e) => console.error('time trial', e)));
      // COPILOT: today's stage picked, lobbies left open closed, starts that never sent a run made DNFs (src/copilot.js)
      ctx.waitUntil(copilotTick(env, t, ttDeps(env)).catch((e) => console.error('copilot', e)));
      // CASUAL: stale lobbies closed (src/casual.js)
      ctx.waitUntil(casualTick(env, t).catch((e) => console.error('casual', e)));
      ctx.waitUntil(partyTick(env, t).catch((e) => console.error('party', e)));   // (hotseat parties past their time: src/party.js)
      // achievements: the drivers who did something since their last check (src/achievements.js)
      ctx.waitUntil(achievementsTick(env, t).catch((e) => console.error('achievements', e)));
      // events with real-world weather: looked up a few hours before they open (src/realweather.js)
      ctx.waitUntil(realWeatherTick(env, t).catch((e) => console.error('real weather', e)));
    }
    // CAREER (CAREER_FROM): the season's rounds made, closed rounds settled, a season ended, a week's jobs (src/career.js);
    // every 10 minutes, every 5 in the hour it opens
    if (careerOn(env, t) && careerDue(env, t)) ctx.waitUntil(careerTick(env, t).catch((e) => console.error('career', e)));
    // the leagues' own Discord channels: an event opened, 24 hours left, its results (src/leaguesapi.js)
    ctx.waitUntil(leagueDiscordTick(env, t).catch((e) => console.error('league discord', e)));
    // and their own websites: each closed event's results as JSON (src/sitehooks.js), read from the public API
    {
      const site = env.SITE_URL || 'https://acrdaily.com', L = pickLang(new Request(site));
      ctx.waitUntil(siteHookTick(env, t, (p) => route(new Request(site + p), env, ctx, L))
        .catch((e) => console.error('site webhooks', e)));
      // (a CUSTOM event in several sessions: its results added up, once its last session is over: #168)
      ctx.waitUntil(customGroupHookTick(env, t).catch((e) => console.error('custom group webhooks', e)));
      // the stream's Twitch Predictions (src/streambets.js): a bet left running when the stream stopped, settled
      // (one query when there is none)
      ctx.waitUntil(env.DB.prepare(`SELECT 1 AS x FROM stream_bets WHERE status IN ('open', 'locked') LIMIT 1`).first()
        .then((r) => r && betsCron(env, (p) => route(new Request(site + p), env, ctx, L), t))
        .catch((e) => console.error('stream bets', e)));
    }
    // credits (CREDITS_FROM): a finished day's wager daily
    ctx.waitUntil(settleDays(env, t, (d, s) => buildLeaderboard(env, d, s)).catch((e) => console.error('credits', e)));
    // 1V1s and cups (every run: a few minutes late is fine); old messages once a day
    ctx.waitUntil(socialTick(env, t).catch((e) => console.error('1v1 / cups', e)));
    // each finished daily's results kept for the driver pages, rated from RATING_FROM (src/rating.js): every 10 minutes
    // (not with the FAQ's runs), a few dailies a run
    if (at.getUTCMinutes() % 10 === 0) {
      ctx.waitUntil(resultsTick(env, t, (d, s) => leaderboard(env, d, s), { first: FIRST_DAY, slots: DAILIES })
        .catch((e) => console.error('results / rating', e)));
    }
    // RANK (src/rankpoints.js): the ranked and WRS sessions over and settled, a few a run; between the dailies' runs
    if (at.getUTCMinutes() % 10 === 5) ctx.waitUntil(rankTick(env, t).catch((e) => console.error('rank', e)));
    if (at.getUTCHours() === 3 && at.getUTCMinutes() === 25) ctx.waitUntil(trimMessages(env, t).catch((e) => console.error('messages trim', e)));
    if (at.getUTCHours() === 3 && at.getUTCMinutes() === 30) ctx.waitUntil(trimReports(env, t).catch((e) => console.error('reports trim', e)));
    // the coming SCHEDULE_AHEAD days' dailies fixed ahead of time (a new day never waits for its picks): once an hour
    if (at.getUTCMinutes() === 45) ctx.waitUntil(scheduleAhead(env, t).catch((e) => console.error('schedule ahead', e)));
    // the ranked sessions' chats, erased once a session is over (src/liverallies.js trimChat): once an hour
    if (at.getUTCMinutes() === 55) ctx.waitUntil(trimChat(env, t).catch((e) => console.error('ranked chat trim', e)));
    // the World Rally Series' podiums and champions once a round or a season is over (src/wrsapi.js): every 30 minutes
    if (at.getUTCMinutes() % 30 === 20) ctx.waitUntil(wrsTick(env, t).catch((e) => console.error('wrs awards', e)));
  },
};
