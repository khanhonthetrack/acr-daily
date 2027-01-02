// Mods (the /mods page, src/modspage.js; the app's DOWNLOADS, client acr_daily/drivermods.py): the stages and cars that
// drivers send in themselves; nothing else ("Only allow cars and stages", the user, 24 Dec 2026): not a mod that changes
// one of the game's own cars or stages either. How one goes, end to end (docs/mods.md):
//
//   1. A driver signed in with Steam fills in the form on /mods: what it is, its link, a preview, and the file itself,
//      which their browser reads (its size, its SHA-256, the stages inside). Where the file is, is their choice: at a link
//      of theirs, or uploaded and kept here (src/modhost.js).
//   2. It goes to the admin at once: nobody has to drive it first ("no need to have a run", then "also do for cars for consistency", the
//      user, 28 Dec 2026; until then all of this step was asked). Its first clean run, its sender's before it is up or anybody's after, opens it for
//      events (5), a car too: that run says its id and its name in the game (src/poolmods.js carRun). A new file for one that is
//      open already goes to the admin at once too ("allow updates without the maker's run", the user, 31 Dec 2026): its road or its id may be
//      another, so it goes up with its sender's run, its road read from its files (`roads`) or the admin's word that it is the same (`same`).
//      How its sender drives it: EVERY stage of it once, cleanly to the finish (24 stages: 24 runs),
//      a car once on any stage ("The stages have to be run at least once by the submitter", the user, 24 Dec 2026). It is
//      in their own DOWNLOADS and nobody else's (testItems), from their own link, and the app sends each run (`run`): so
//      its link gives that file, the game loads it, and each stage's id, name in the game and route are the game's own.
//      A car's id and name come from its run too: that run is what puts it in the pool ("driving
//      once with the car, to put it in the pool", the user, 24 Dec 2026). Another file later: all of them again.
//      Since 31 Dec 2026 there is a page before the form (/mods/submit, src/modcallpage.js): what a mod needs, a template of the zip, and the weekly
//      rounds of the check (src/modrounds.js). Its maker ticks a list (ANSWERS), and only a .zip or .tcacr is taken: both can be looked into.
//   3. All driven, the admin looks at it (the /admin page's Mods tab, tools/admin.py mods) and publishes it or says why
//      not. The sender is told in their inbox. A new version goes the same way: the one that is up stays up until then.
//   4. Published, it is on /mods and in the app's DOWNLOADS (GET /api/community lists it as an item, mod-<id>). INSTALL
//      gets the file from the author's link (or opens its page) and takes it only if it is, byte for byte, the file the
//      admin approved. Drivers rate it (stars and a few words) and report a dead link, a changed file, a mod that breaks.
//   5. Online: a stage's first clean run is its route (its sender's, or anybody's once it is up: src/index.js contributeRoute), so it can
//      be driven in events, rallies and time trials from then on, and is in every template. Events list it under its place, and DRIVE offers to install it first (`requires`), as with the
//      other community tracks. Both are in the pool from then on (a car in the class its sender gave it): for community time
//      trials and for what organizers make, never for what the site draws by itself (src/leagues.js "The pool").
//      The admin can take one out again (`set` events). Never in the dailies: not everyone has it.
//
//   GET  /api/mods?kind=                    the published ones (+ my stars when signed in)
//   GET  /api/mods/mine                     my own, all of them, and where each stands
//   GET  /api/mods/:id/shot?v=              its preview (published; any for the admin)
//   GET  /api/mods/:id/go[?direct=1]        -> its link (direct: the file itself), a download counted
//   GET  /api/mods/:id/reviews              what drivers wrote with their stars
//   POST /api/mods                          a new one -> {id, status, drive: {total, done, left: [names]}} (testing)
//   POST /api/mods/:id                      my own one changed: driven again if its file is another one, then the admin;
//                                           the one that is up stays
//   POST /api/mods/:id/run                  {sha256, stageId, carId, track, car, clockMs, points} from the app: my clean run
//                                           on it -> {added, stage, total, done, left, ready, again}
//   POST /api/mods/:id/vote                 {stars: 1..5, text} (0: my rating taken back) -> {votes, stars, mine}
//   POST /api/mods/:id/flag                 {reason: link|changed|broken|stolen|hit|road|notes, text} (once a driver, until the admin has looked)
//   ... /api/mods/upload, /api/mods/file, /api/mods/claim: src/modhost.js
//   POST /api/mods/:id/delete               my own one, gone
// Admin (Bearer ADMIN_KEY):
//   GET  /api/admin/mods?status=pending|testing|published|rejected|hidden|removed|flagged|all
//   POST /api/admin/mods/:id                {action: publish|reject|redrive (stageId, or all)|hide|clear|delete|set|unreview, note,
//                                            ...what set changes, roads: [{stageId, track, points}] read from its files
//                                            (tools/gamefiles), same: true: an update's roads, or its car's id, are the old ones}
//
// What a driver writes is shown as text (never as markup), and a link is an https address only.

import { CARS } from './cars.js';
import { MENU_NAMES } from './stages.js';
import { catalog, COMMUNITY, COMMUNITY_STAGE_IDS, PHOTOS_URL, stageGiven } from './community.js';
import { EVENT_RALLIES, eventItemOf, text } from './leagues.js';
import { para, sniff } from './reports.js';
import { noticeStmt } from './social.js';
import { bytesOf } from './drivers.js';
import { badWord } from './wordfilter.js';
import { cached, dropCached, dropNearby } from './cache.js';
import { dataUrlBytes, directUrl, hostOf, HOSTS as LIVERY_HOSTS } from './liveries.js';
import { stageParts } from './conditions.js';
import { t } from './i18n.js';
import { checkEarth, thinLine } from './modmap.js';
import { asNew, ENTRY_APP, needsNewApp, tidy, twinOf, verdict } from './modcheck.js';
import { badRoad, routeInfo, TRACK_RE } from './validate.js';
import { itemOfTrack, MOD_CLASS, modCar, modOfStage, modsAt, MODS_APP, MODS_KEY, modsRefused, setMods, stageLike } from './modset.js';
import { cleanFiles, learn } from './modprints.js';
import { adminClaims, claim, dropUploads, filePath, filesHere, hosted, hostedFile, NOT_YET, startUpload, UPLOAD_RE, uploadRefused, uploadStep } from './modhost.js';
import { poolItems, poolRows } from './poolmods.js';
import { missing, ratings, votesStmt } from './ratings.js';
import { roundOf } from './modrounds.js';

export const MOD = {
  perDay: 5,                 // new mods a driver can send in 24 hours
  allPerDay: 100,            // everyone's together
  waiting: 5,                // a driver's mods not up yet at once, being driven or with the admin
  maxShotBytes: 1000000,     // the preview as stored (the page squeezes it to a JPEG at most 1600 px wide first)
  title: [2, 60], author: [2, 60], location: [2, 30], stageName: [2, 60], description: 2000, link: 500, review: 500,
  stages: 24,                // one mod's stages (each direction and short version is one)
  maxFileBytes: 20e9,
};
export const KINDS = ['track', 'car'];
export const SURFACES = ['Tarmac', 'Gravel', 'Snow', 'Mixed'];
// testing: its sender still has runs to do; pending: all done, waiting for the admin; published: on the page and in the app; rejected: turned down (the note says why); hidden:
// taken off by the admin; removed: taken back by its sender after it was up (its words and link are gone, its stages' names
// stay for the results driven on them)
export const STATUSES = ['testing', 'pending', 'published', 'rejected', 'hidden', 'removed'];
/** Why a driver reports one: the link is dead, the file isn't the approved one, it breaks the game, it is someone else's; and what spoils a stage
 *  (issue #242): somebody or something you can't avoid hitting, something left on the road, pace notes that are wrong or stop. */
export const REASONS = ['link', 'changed', 'broken', 'stolen', 'hit', 'road', 'notes'];
/** SPOILS of them take the "Checked" mark away once ENOUGH drivers say the same, and its maker is told. */
const SPOILS = ['broken', 'hit', 'road', 'notes'], ENOUGH = 2;
const SPOILT = { broken: 'crashes or breaks the game', hit: 'has somebody or something in the way that can\'t be avoided', road: 'has something left on the road', notes: 'has wrong or missing pace notes' };
/** What its maker says of it before it is sent (/mods/new's last step, words there: src/modsendpage.js): all of these for its kind. */
export const ANSWERS = { track: ['driven', 'clear', 'notes', 'alone'], car: ['driven', 'alone'] };
export const HOSTS = { ...LIVERY_HOSTS, 'patreon.com': 'Patreon', 'nexusmods.com': 'Nexus Mods', 'ko-fi.com': 'Ko-fi',
  'onedrive.live.com': 'OneDrive', '1drv.ms': 'OneDrive', 'gofile.io': 'Gofile', 'pixeldrain.com': 'Pixeldrain' };
// (sites whose addresses may end in the file's name but show a page, never the file)
const PAGE_HOSTS = ['mediafire.com', 'mega.nz', 'overtake.gg', 'patreon.com', 'nexusmods.com', 'gofile.io', 'modscloud.net'];
/** The game's build the catalogue's packages are made for now: the form's default. */
export const GAME_BUILD = COMMUNITY.flatMap((c) => c.items).map((it) => it.package && it.package.acrBuild).filter(Boolean)
  .reduce((a, b) => (+b > +a ? b : a), '0');
const SAID = { published: 'is published: it is on the mods page and in the app', rejected: 'was not published',
  hidden: 'was taken off the mods page' };

export const FILE_RE = /\.(zip|7z|rar|tcacr)$/i;
/** What can be looked into before anybody drives it: all that is taken since 31 Dec 2026 (a .rar and a .7z came without their stage list, unseen). */
export const OPEN_RE = /\.(zip|tcacr)$/i;
const STAGE_RE = /^[A-Za-z][A-Za-z0-9_]{2,59}$/;
const CAR_RE = /^[A-Za-z][A-Za-z0-9_]{1,59}$/;
const ownCar = (id) => CARS.find((c) => c.id.toLowerCase() === String(id || '').toLowerCase()) || null;
const VERSION_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$/;        // (names the download's file on the PC: client community.manifest)
const OURS = new Set(Object.keys(MENU_NAMES).concat(COMMUNITY_STAGE_IDS).map((s) => s.toLowerCase()));
/** The game's stages and the catalogue's own (in lower case), but one that is ACR Launcher's by now. */
export const OWN_STAGES = { has: (id) => OURS.has(id) && !stageGiven(id) };

/** The address of the file itself, for the app to download with no web page in the way, or null (a page: the browser). */
export function fileUrl(link) {
  let u;
  try {
    u = new URL(link);
  } catch {
    return null;
  }
  if (u.protocol !== 'https:' || PAGE_HOSTS.includes(hostOf(link))) return null;
  return directUrl(link) || (FILE_RE.test(u.pathname) && !/(^|\.)(dropbox|google|github)\.com$/.test(u.hostname) ? u.href : null);
}

const range = (s, [a, b]) => s.length >= a && s.length <= b;

/** A mod's fields from the form -> {value} or {error}. */
export function checkMod(b) {
  b = b && typeof b === 'object' ? b : {};
  const kind = KINDS.includes(b.kind) ? b.kind : null;
  if (!kind) return { error: 'please select stage or car' };
  const title = text(b.title, MOD.title[1] + 1), author = text(b.author, MOD.author[1] + 1);
  if (!range(title, MOD.title)) return { error: `a name of ${MOD.title[0]} to ${MOD.title[1]} characters` };
  if (!range(author, MOD.author)) return { error: `the author: ${MOD.author[0]} to ${MOD.author[1]} characters` };
  const version = text(b.version, 60);
  if (!VERSION_RE.test(version)) return { error: 'the version: letters, numbers, dots and dashes, as 1.0' };
  const build = text(b.build, 20);
  if (build && !/^\d{6,12}$/.test(build)) return { error: 'the game\'s build: its number on Steam, or empty' };
  const description = para(b.description, MOD.description + 1);
  if (description.length > MOD.description) return { error: `the description: ${MOD.description} characters at most` };
  if ([title, author, description].some((s) => badWord(s))) return { error: 'please keep it clean' };
  const link = String(b.link == null ? '' : b.link).trim(), upload = UPLOAD_RE.test(b.upload) ? b.upload : null;     // (kept here: the link is its page, if it has one)
  if (!link && !upload) return { error: 'the link: where your mod can be downloaded' };
  if (link.length > MOD.link) return { error: `the link: ${MOD.link} characters at most` };
  let u;
  try {
    u = link ? new URL(link) : null;
  } catch {
    return { error: 'the link is not a web address' };
  }
  if (u && (u.protocol !== 'https:' || u.username || u.password || !u.hostname.includes('.'))) return { error: 'the link: an https:// address' };
  const f = b.file && typeof b.file === 'object' ? b.file : {};
  const name = text(f.name, 160), size = Math.round(+f.size), sha256 = String(f.sha256 || '').toLowerCase();
  if (!name || !(size > 0) || !/^[0-9a-f]{64}$/.test(sha256)) return { error: "please select a file" };
  if (!FILE_RE.test(name)) return { error: 'the file: a .zip, .7z or .rar with the mod in it, or a .tcacr stage' };
  if (size > MOD.maxFileBytes) return { error: 'that file is too big' };
  const v = { kind, title, author, version, build: build || null, location: null, surface: null, description: description || null, link: link || null, upload,
    file_name: name, file_size: size, sha256, stages: null, car: null, access: b.access === 'members' ? 'members' : null,
    answers: Array.isArray(b.answers) ? ANSWERS[kind].filter((a) => b.answers.includes(a)) : null };
  // (for its maker's supporters: the site gives everyone the page where they get it, and never the file's own address)
  if (v.access && upload) return { error: "a supporters-only mod can't be uploaded here: link the page where they get it" };
  if (v.access && fileUrl(link)) return { error: 'for supporters only: the link of the page where they get it (Patreon, Ko-fi...), not of the file itself' };

  if (kind === 'track') {
    v.location = text(b.location, MOD.location[1] + 1);
    // (events join their places with ' · ', and the game's own names have no brackets)
    if (!range(v.location, MOD.location) || /[·()<>]/.test(v.location)) return { error: `the place: ${MOD.location[0]} to ${MOD.location[1]} letters, a country or a region` };
    if (!SURFACES.includes(b.surface)) return { error: 'pick the surface' };
    v.surface = b.surface;
    const list = (Array.isArray(b.stages) ? b.stages : []).slice(0, MOD.stages + 1)
      .map((s) => ({ stageId: text(s && s.stageId, 80), name: text(s && s.name, MOD.stageName[1] + 1) })).filter((s) => s.stageId || s.name);
    if (!list.length) return { error: 'its stages: at least one, with its id in the game and its name' };
    if (list.length > MOD.stages) return { error: `at most ${MOD.stages} stages in one mod` };
    for (const s of list) {
      if (!STAGE_RE.test(s.stageId)) return { error: `a stage's id: letters and numbers, as in the game's files (${s.stageId || 'one is empty'})` };
      if (!range(s.name, MOD.stageName)) return { error: `a stage's name: ${MOD.stageName[0]} to ${MOD.stageName[1]} characters` };
      if (badWord(s.name)) return { error: 'please keep it clean' };
      if (OWN_STAGES.has(s.stageId.toLowerCase())) return { error: `${s.stageId} is a stage of the game or of a track ACR Daily has already` };
    }
    if (new Set(list.map((s) => s.stageId.toLowerCase())).size < list.length) return { error: 'two stages with the same id' };
    v.stages = tidy(list, b.entry);                      // (entry: whether the game would list them, src/modcheck.js)
  }
  if (kind === 'car') {                                  // (its id and its name in the telemetry: from its sender's run)
    const c = b.car && typeof b.car === 'object' ? b.car : {};
    const car = { id: text(c.id, 61) || null, telemetry: text(c.telemetry, 80) || null };
    if (car.id && !CAR_RE.test(car.id)) return { error: 'the car\'s id: letters and numbers, as in the game\'s list of cars' };
    if (car.id && ownCar(car.id)) return { error: 'that id is a car of the game\'s own' };
    v.car = { ...car, telemetry: car.id ? car.telemetry || car.id : null };
  }
  if (kind === 'car' && CARS.some((c) => [c.name, c.id, c.telemetry, ...(c.aliases || [])].some((n) => String(n).toLowerCase() === title.toLowerCase()))) {
    return { error: 'the game has a car of that name: say in yours what is different' };
  }
  return { value: v };
}

const shotVersion = (bytes) => {      // a short tag of the preview, so its address can be kept by browsers for good
  let h = 2166136261;
  for (let i = 0; i < bytes.length; i += 7) h = Math.imul(h ^ bytes[i], 16777619) >>> 0;
  return ((h ^ bytes.length) >>> 0).toString(36);
};
/** The form's preview -> {bytes, type} or {error, status}. */
function checkShot(data) {
  const bytes = dataUrlBytes(data);
  if (!bytes || !bytes.length) return { error: 'add the preview picture (a screenshot of it in the game)', status: 400 };
  if (bytes.length > MOD.maxShotBytes) return { error: `the preview: ${(MOD.maxShotBytes / 1e6).toFixed(1)} MB at most`, status: 413 };
  const type = sniff(bytes);
  if (!type || !type.startsWith('image/')) return { error: 'the preview: a JPEG, PNG or WebP picture', status: 415 };
  return { bytes, type };
}

const parse = (s, or = null) => {
  if (!s) return or;
  try { return JSON.parse(s); } catch { return or; }
};
const avg = (r) => (r.votes ? Math.round((r.stars_sum / r.votes) * 10) / 10 : 0);
export const itemId = (id) => `mod-${id}`;

/** The place events list its stages under: its own, or beside the game's own places, never mixed with their stages. */
export const placeOf = (location) => (EVENT_RALLIES.some((r) => r.toLowerCase() === String(location || '').toLowerCase()) ? `${location} (mods)` : location || null);

const FIELDS = ['kind', 'title', 'author', 'version', 'build', 'location', 'surface', 'description', 'link', 'file_name', 'file_size', 'sha256', 'stages', 'car', 'access', 'upload', 'answers'];
const COLS = `m.id, m.steam_id, ${FIELDS.map((f) => 'm.' + f).join(', ')}, m.events, m.earth, m.status, m.note, m.next, m.next_ready, m.clicks, m.votes, m.stars_sum, m.flags,
  m.shot_v, m.created, m.updated, m.published, p.name AS sender,
  (SELECT COUNT(*) FROM mod_flags f WHERE f.mod_id = m.id AND f.reason IN (${SPOILS.map((s) => `'${s}'`).join(', ')}) GROUP BY f.reason ORDER BY 1 DESC LIMIT 1) AS spoilt`;
const low = (s) => String(s == null ? '' : s).toLowerCase();
/** Where its stages are on Earth: {stage id in small letters: [lat, lon, rotDeg, scale]} (src/modmap.js). */
const placed = (r) => parse(r.earth, {}) || {};
/** A row's or a waiting version's fields, its lists read. */
const fieldsOf = (r) => ({ ...Object.fromEntries(FIELDS.map((f) => [f, r[f] == null ? null : r[f]])), stages: parse(r.stages, []) || [], car: parse(r.car), answers: parse(r.answers) });

/** A row as the page and the app see it. roads: its sender's runs with that file ([{stage, length, line}]): each stage's length
 *  and its line, thinned, for the page's cards; earth: where it is (src/modmap.js), once its sender has placed it. */
export function modOut(r, origin = '', mine = null, roads = null) {
  const f = fieldsOf(r), host = f.link ? hostOf(f.link) : '';
  return { id: r.id, item: itemId(r.id), kind: f.kind, title: f.title, author: f.author, version: f.version, build: f.build, location: f.location, place: placeOf(f.location),
    surface: f.surface, description: f.description || '', members: f.access === 'members', link: f.link || '', host, hostName: f.upload ? 'ACR Daily' : HOSTS[host] || host, hosted: !!f.upload,
    file: { name: f.file_name, size: f.file_size, sha256: f.sha256 }, stages: roads ? f.stages.map((s) => { const x = roads.find((y) => low(y.stage) === low(s.stageId)), at = placed(r)[low(s.stageId)];
      return { ...s, ...(x ? { track: x.track, lengthM: Math.round(x.length), line: parse(x.line, []) } : {}), ...(at ? { earth: at } : {}) }; }) : f.stages, car: f.car,
    // (in the pool now, for community time trials and organizers' events: a stage once it is up and somebody has driven it; a car unless the admin has taken it out)
    rally: r.status === 'published' && (f.kind === 'track' ? !roads || roads.length > 0 : !!r.events),
    // (issue #242: a mark, not a ban. Somebody has driven all of it cleanly to the finish, and no two drivers say the same is wrong with it)
    checked: r.status === 'published' && !(r.spoilt >= ENOUGH) && (f.kind === 'track' ? !!roads && f.stages.length > 0 && f.stages.every((s) => roads.some((y) => low(y.stage) === low(s.stageId) && y.by !== 'game-files')) : !!(f.car && f.car.id)),
    by: { steamId: r.steam_id, name: r.sender || null }, direct: !!(f.upload || (f.link && fileUrl(f.link))),
    shot: r.shot_v ? `${origin}/api/mods/${r.id}/shot?v=${r.shot_v}` : null, go: f.link || f.upload ? `${origin}/api/mods/${r.id}/go` : null,
    clicks: r.clicks, votes: r.votes, stars: avg(r), mine: (mine && mine.stars) || 0, mineText: (mine && mine.body) || '',
    published: r.published, updated: r.updated, created: r.created };
}

/** A row -> the catalogue's item (src/community.js catalog), for the app's DOWNLOADS and for events (src/modset.js). */
export function itemOf(r, f = fieldsOf(r)) {
  const id = itemId(r.id), host = hostOf(f.link || ''), live = r.status === 'published';
  const url = f.upload || (f.link && fileUrl(f.link));
  return {
    id, kind: f.kind, name: f.title, subtitle: [f.author, f.location, f.surface && f.surface.toLowerCase()].filter(Boolean).join(' · '),
    description: f.description || '', author: f.author, location: f.location, surface: f.surface, stages: f.stages,
    // (when it came to the site and when it last changed, for DOWNLOADS' order; one with a version waiting: that one isn't up yet)
    added: r.published || null, updated: (r.next ? r.published : r.updated) || null,
    image: r.shot_v ? `/api/mods/${r.id}/shot?v=${r.shot_v}` : null, group: id, minApp: needsNewApp(f.stages) ? ENTRY_APP : MODS_APP, ...(f.access === 'members' ? { members: true } : {}),
    // (its author's own page: where it is from, and where the browser gets it, unless the file is kept here)
    support: f.link ? { name: HOSTS[host] || host, url: f.link } : null, page: f.link,
    package: { version: f.version, ...(f.build ? { acrBuild: f.build } : {}), mod: true, files: [],
      zip: { name: f.file_name, size: f.file_size, sha256: f.sha256, ...(f.upload ? {} : { page: f.link }), ...(url ? { url: `/api/mods/${r.id}/go?direct=1` } : {}) } },
    // (up, and nobody has said yet what the game calls it: the app tells of a run in it, src/poolmods.js carRun)
    ...(live && f.kind === 'car' && !(f.car && f.car.id) ? { asks: true } : {}),
    mod: { id: r.id, live, place: placeOf(f.location), ...(r.earth ? { earth: placed(r) } : {}), by: r.steam_id, sender: r.sender || null, stars: avg(r), votes: r.votes, published: r.published,
      car: f.kind === 'car' && f.car && f.car.id ? { name: f.title, id: f.car.id, cls: MOD_CLASS, telemetry: f.car.telemetry, group: 'Mods', aliases: [],
        requires: id, minApp: MODS_APP, events: !!r.events, ...(f.access === 'members' ? { members: true } : {}) } : null },
  };
}

// ------------------------------------------------------------------ the set the rest of the server reads (src/modset.js)

const ITEM_CATS = ['tracks', 'cars'], KEY = MODS_KEY, SHELF_KEY = 'modshelf2', ROADS_KEY = 'modroads', KEEP_MS = 5 * 60000, FRESH_MS = 60000, AGAIN_MS = 10000;
/** Every mod that was ever published as the catalogue's items, the pool's that the app doesn't install after them (src/poolmods.js:
 *  ACR Launcher's library...), and the tracks of the ones with a route. */
async function buildMods(env) {
  const { results } = await env.DB.prepare(`SELECT ${COLS} FROM mods m LEFT JOIN players p ON p.steam_id = m.steam_id
    WHERE m.published IS NOT NULL ORDER BY m.id LIMIT 2000`).all();
  const own = results.map((r) => itemOf(r)), items = own.concat(poolItems(await poolRows(env), own));
  const ids = items.flatMap((it) => it.stages.map((s) => s.stageId));
  const tracks = ids.length ? (await env.DB.prepare('SELECT r.track, r.stage_id, r.contributed_by FROM json_each(?) j JOIN routes r ON r.stage_id = j.value')
    .bind(JSON.stringify(ids)).all()).results.map((r) => [r.track, r.stage_id, ...(r.contributed_by === 'game-files' ? [true] : [])]) : [];
  // (what the game calls them, once driven: the app's own entry for a stage whose package brings none says the same, client stageentry.py)
  const known = new Map(tracks.filter((x) => !x[2]).map(([track, id]) => [low(id), track]));
  for (const it of own) it.stages = it.stages.map((s) => (known.has(low(s.stageId)) ? { ...s, track: known.get(low(s.stageId)) } : s));
  // ("Checked", as modOut says it on the site)
  own.forEach((it, i) => { it.mod.checked = it.mod.live && !(results[i].spoilt >= ENOUGH) && (it.kind === 'track' ? it.stages.length > 0 && it.stages.every((s) => known.has(low(s.stageId))) : !!it.mod.car); });
  return { items, tracks };
}
/** Every road of the mods that are up, thinned, for the page's cards: their senders' runs, and the stages somebody else opened once they were up. The
 *  same for everybody, and it reads whole roads: kept (modsChanged lets go of it). Worked out anew for each visitor it was one of the heaviest
 *  things the database did (85 ms, 800 times an hour, 31 Dec 2026), and more with every mod. */
async function modRoads(env) {
  const [driven, opened] = await env.DB.batch([
    env.DB.prepare(`SELECT x.mod_id, x.stage, x.track, x.length, x.line FROM mod_runs x JOIN mods m ON m.id = x.mod_id AND m.sha256 = x.sha256
      WHERE m.status = 'published' AND x.line IS NOT NULL`),
    env.DB.prepare(`SELECT m.id AS mod_id, r.stage_id AS stage, r.track, r.length, r.points, r.contributed_by AS by FROM mods m, json_each(m.stages) s
        JOIN routes r ON lower(r.stage_id) = lower(json_extract(s.value, '$.stageId'))
      WHERE m.status = 'published' AND m.kind = 'track'
        AND NOT EXISTS (SELECT 1 FROM mod_runs x WHERE x.mod_id = m.id AND x.sha256 = m.sha256 AND lower(x.stage) = lower(r.stage_id))`),
  ]);
  return [...driven.results, ...opened.results.map(({ points, by, ...x }) => ({ ...x, line: JSON.stringify(thinLine(parse(points, []))), ...(by === 'game-files' ? { by } : {}) }))];
}
/** The stages and cars the site has had all along (src/community.js: Neyte's, Oxmod's, ACR DAILY London...), as the /mods page
 *  shows them after the drivers' own: with the lengths and thinned lines of the ones whose route is in. In no language. */
const SHELF_PHOTOS = ['london', 'thierache', 'chemin-erables'];   // (the app's own pictures of them in the game; the others' photos are of real rallies)
async function buildShelf(env) {
  const items = catalog('', { app: '99' }).categories.filter((c) => ITEM_CATS.includes(c.id)).flatMap((c) => c.items).filter((it) => !it.mod)
    // (one car in two versions, with a camera and without: once)
    .filter((it, i, all) => it.kind !== 'car' || !it.image || !all.slice(0, i).some((x) => x.kind === 'car' && x.image === it.image));
  const ids = items.flatMap((it) => (it.stages || []).map((s) => s.stageId));
  const { results } = await env.DB.prepare('SELECT track, stage_id, length, points FROM routes WHERE stage_id IN (SELECT value FROM json_each(?))').bind(JSON.stringify(ids)).all();
  return items.map((it) => ({ id: it.id, kind: it.kind, title: it.name, author: it.author, location: it.location || null, surface: it.surface || null, description: it.description || '', ...(it.install === 'launcher' && it.credits ? { about: it.about || '', credit: it.credits } : {}),
    link: (it.support && it.support.url) || null, hostName: (it.support && it.support.name) || null,
    // (the pool's that the app doesn't install, src/poolmods.js: ACR Launcher's, or their maker's page is all there is)
    ...(it.install === 'launcher' ? { elsewhere: it.library ? 'launcher' : 'maker', get: it.page } : {}), ...(it.members ? { members: true } : {}),
    shot: SHELF_PHOTOS.includes(it.photo) ? `${PHOTOS_URL}/${it.photo}.jpg` : it.image && it.image.startsWith('https:') && it.photo !== 'portugal' ? it.image : null,
    stages: (it.stages || []).map((s) => { const r = results.find((x) => low(x.stage_id) === low(s.stageId));
      return { stageId: s.stageId, name: s.name, ...(r ? { track: r.track, lengthM: Math.round(r.length), line: thinLine(parse(r.points, [])), place: eventItemOf(s.stageId) && !(modOfStage(s.stageId) || {}).guessed ? stageParts(r.track).rally : null } : {}) }; }) }));
}
/** The set read again now (a mod published, a stage's route in). */
export async function loadMods(env, now = Date.now()) {
  setMods(await cached(env, KEY, KEEP_MS, () => buildMods(env), 60, 3600), now);
}
export async function modsChanged(env, now = Date.now()) {
  await dropCached(env, [KEY, SHELF_KEY, ROADS_KEY]);
  await dropNearby(['routes-rows']);                   // (a stage of theirs opened: on the events' list of stages too, leaguesapi.js routesRows)
  await loadMods(env, now);
}
let began = -Infinity;                                 // (when a request last set out to read it again: a time, see below)
/** At the start of every request (src/index.js): the set is there, a minute old at most. While a Worker has none, each request waits for a read of its
 *  own; later ones read it again behind the answer, one every AGAIN_MS at most. (Never another request's promise: that one's answer given, the Worker
 *  lets go of its reads, and whoever still waited got a 500, "can never settle": 1 Jan 2027.)
 *  A database without the tables yet: no mods. One that refuses questions: the set there is stays, and where there is none the mods are unknown, not
 *  none (modset.js modsUnknown): the next request asks again. */
export async function freshMods(env, ctx = null, now = Date.now()) {
  const at = modsAt();
  if (at && now - at < FRESH_MS) return;
  const read = () => loadMods(env, now).catch((e) => {
    const why = String(e && e.message);
    if (!/no such table/i.test(why)) console.error('mods', e);
    if (modsAt()) return;
    if (/D1 DB|internal error|network connection|transient/i.test(why)) modsRefused();   // (busy, cut off, restarted; a fault of ours stays "no mods")
    else setMods(null, now);
  });
  if (!at || !ctx || !ctx.waitUntil) { await read(); return; }
  if (now - began < AGAIN_MS) return;
  began = now;
  ctx.waitUntil(read());
}

// ------------------------------------------------------------------ its sender's own runs, before the admin's turn

/** The runs done with these mods' files: {mod id: [{sha256, stage, track, car, car_id, length, clock_ms, created}]}. */
async function runsOf(env, ids) {
  const [{ results }, { results: open }, { results: known }] = await env.DB.batch([
    env.DB.prepare(`SELECT mod_id, sha256, stage, track, car, car_id, line, length, clock_ms, created FROM mod_runs
      WHERE mod_id IN (SELECT value FROM json_each(?)) ORDER BY created`).bind(JSON.stringify(ids)),
    // (of the ones that were up: the stages that are open, their road known ('': a car, its id known), and their file; toDrive)
    env.DB.prepare(`SELECT m.id, m.sha256, lower(r.stage_id) AS stage FROM mods m, json_each(m.stages) s
        JOIN routes r ON lower(r.stage_id) = lower(json_extract(s.value, '$.stageId'))
      WHERE m.id IN (SELECT value FROM json_each(?)) AND m.kind = 'track' AND m.published IS NOT NULL`).bind(JSON.stringify(ids)),
    env.DB.prepare(`SELECT id, sha256, '' AS stage FROM mods WHERE id IN (SELECT value FROM json_each(?))
      AND kind = 'car' AND published IS NOT NULL AND json_extract(car, '$.id') IS NOT NULL`).bind(JSON.stringify(ids)),
  ]);
  const out = {};
  for (const x of results) (out[x.mod_id] = out[x.mod_id] || []).push(x);
  for (const x of [...open, ...known]) {
    const l = out[x.id] = out[x.id] || [];
    l.open = l.open || { sha256: x.sha256, stages: new Set() };
    l.open.stages.add(x.stage);
  }
  return out;
}
/** The ones that count for a version (its fields): with its very file; a stage mod's on a stage, a car's with none ('': any). */
const runsWith = (v, runs = []) => runs.filter((x) => x.sha256 === v.sha256 && (v.kind === 'track') === !!x.stage);
/** What its sender has driven of a version, and what not yet (left). ready: it can go up as it is; another file for stages, or a car,
 *  that are open already (runs.open) needs those driven with it, or the admin's `roads` or `same`.
 *  -> {total, done, left: [names], ready}. */
export function toDrive(v, runs) {
  const mine = runsWith(v, runs);
  const left = v.kind === 'track' ? (v.stages || []).filter((s) => !mine.some((x) => low(x.stage) === low(s.stageId))).map((s) => s.name)
    : mine.length && v.car && v.car.id ? [] : [v.title];
  const total = v.kind === 'track' ? (v.stages || []).length : 1;
  const open = runs && runs.open && runs.open.sha256 !== v.sha256 ? runs.open.stages : null;
  const must = !open ? 0 : v.kind !== 'track' ? left.length : (v.stages || []).filter((s) => left.includes(s.name) && open.has(low(s.stageId))).length;
  return { total, done: total - left.length, left, ready: !must };
}
/** A version sent again with a file that was driven already: its stages' ids and the car's as the runs have them. car: the one
 *  events know it by, of a mod that was up (kept until its new file's run, which must give the same). */
function asDriven(v, runs, car = null) {
  const mine = runsWith(v, runs);
  if (v.kind === 'track') {
    for (const x of mine) { const s = stageLike(v.stages, x.stage); if (s) s.stageId = x.stage; }
  } else {
    const x = mine[mine.length - 1];
    v.car = { id: x ? x.car_id : (car && car.id) || null, telemetry: x ? x.car : (car && car.telemetry) || null };
  }
  return v;
}

const testStmt = (env, me) => env.DB.prepare(`SELECT ${COLS} FROM mods m LEFT JOIN players p ON p.steam_id = m.steam_id
  WHERE m.steam_id = ? AND (m.status IN ('testing', 'pending') OR (m.next IS NOT NULL AND m.status <> 'removed')) ORDER BY m.id`).bind(me.steam_id);
/** A driver's own part of GET /api/community, in one question (DOWNLOADS open asks every 30 s): {mine: testItems, votes: their stars' rows}. */
export async function ownDownloads(env, me) {
  const [sent, votes] = (await env.DB.batch([testStmt(env, me), votesStmt(env, me)]).catch(async (e) => {
    if (!missing(e)) throw e;                            // (a database without the stars' tables yet: as ratings)
    return [await testStmt(env, me).all(), { results: [] }];
  })).map((r) => r.results);
  return { mine: await testItems(env, sent), votes };
}
/** The mods a driver has sent that aren't up yet, or have a version that isn't (testStmt's rows): the catalogue's items (itemOf) for their own
 *  app and nobody else's, to install from their own link and drive. mod.test: what is left to drive (toDrive), and `ready`
 *  once it is with the admin. In place of the version that is up, until the admin has decided. */
async function testItems(env, results) {
  if (!results.length) return [];
  const runs = await runsOf(env, results.map((r) => r.id));
  return results.map((r) => {
    const v = parse(r.next) || fieldsOf(r), it = itemOf(r, v), url = v.upload ? filePath(v.upload, v.file_name) : fileUrl(v.link);
    const { url: _go, ...zip } = it.package.zip;         // (the file or its link itself: /go is for the ones that are up, and counted)
    return { ...it, image: r.status === 'published' ? it.image : null, package: { ...it.package, zip: { ...zip, ...(url ? { url } : {}) } },
      mod: { ...it.mod, test: { ...toDrive(v, runs[r.id]), ...(r.next ? { ready: !!r.next_ready } : {}) } } };
  });
}

const near = (p, q, m) => Math.hypot(p[0] - q[0], p[1] - q[1]) <= m;
/** Two runs on one road: the same start and finish, about the same length. */
export const sameRoad = (a, b, la, lb) => near(a[0], b[0], 60) && near(a[a.length - 1], b[b.length - 1], 400) && Math.abs(la - lb) <= 0.15 * la;

/** The sender's own clean run on their mod, from their app: which stage and car it was is what the game's save says. */
async function modRun(req, env, id, me, now, { json, err, check }) {
  const b = await req.json().catch(() => null) || {};
  const row = await env.DB.prepare(`SELECT ${COLS} FROM mods m LEFT JOIN players p ON p.steam_id = m.steam_id WHERE m.id = ?`).bind(id).first();
  if (!row || row.steam_id !== me.steam_id || row.status === 'removed') return err('no such mod of yours', 404);
  const f = fieldsOf(row), next = parse(row.next), sha = low(b.sha256);
  const v = [next, f].find((x) => x && x.sha256 === sha);
  if (!v) return err('that run was with another file than the one you sent: install it again from DOWNLOADS', 409);
  let runs = (await runsOf(env, [id]))[id] || [];
  const was = toDrive(v, runs);
  if (!was.left.length || (v === f && !['testing', 'pending'].includes(row.status))) return json({ added: false, ...was });      // (nothing more to drive)
  const track = String(b.track || '').trim(), carId = CAR_RE.test(b.carId) ? b.carId : null, telemetry = text(b.car, 80);
  const bad = check({ ...b, track, stageId: null });
  if (bad === 'bad stage name') return err(`events can't list a stage called that in the game: ${track.slice(0, 60) || '?'}. 3 to 60 letters, numbers and plain signs`, 422);
  if (bad) return err(`that run does not count: ${bad}`, 422);
  const info = routeInfo(b.points);
  let stage = '', name = v.title, again = null;

  if (v.kind === 'track') {
    stage = STAGE_RE.test(b.stageId) ? b.stageId : '';
    if (!stage) return err('the game has not said which stage that was: drive it once more', 422);
    // (a mod of one stage: that one, whatever id its card has. The app sends a run only when the stage is in this mod's own files;
    // a .rar's id is typed in, and a .tcacr's is made from its content, so nobody can know it: 27 Dec 2026)
    const s = stageLike(v.stages, stage) || (v.stages.length === 1 && !OWN_STAGES.has(low(stage)) ? v.stages[0] : null);
    if (!s) return err(`the game calls that stage ${stage}: your mod has none with that id. Put it right on the mods page`, 422);
    name = s.name;
    // events and the app know a stage by its name in the telemetry: one name a stage, and always the same one
    const { results: routes } = await env.DB.prepare('SELECT track, stage_id FROM routes WHERE track = ?1 OR stage_id = ?2 COLLATE NOCASE').bind(track, stage).all();
    if (routes.some((x) => x.track === track && low(x.stage_id) !== low(stage))) return err(`another stage has that name in the game: ${track}`, 422);
    const had = routes.find((x) => x.track !== track);
    if (had) return err(`online rallies know that stage as ${had.track}: in a new version too, it needs the same name in the game`, 422);
    // two of its own with one name: a save that still had the stage before in it, if the road is the same (that one again);
    // else the game does call two of them the same
    const twin = await env.DB.prepare('SELECT stage, points, length FROM mod_runs WHERE mod_id = ? AND sha256 = ? AND track = ? AND lower(stage) <> ?')
      .bind(id, sha, track, low(stage)).first();
    const other = twin && stageLike(v.stages, twin.stage);
    if (other && !sameRoad(parse(twin.points), b.points, twin.length, info.length)) {
      return err(`the game calls two of its stages ${track}: each needs a name of its own (the first 32 letters count)`, 422);
    }
    if (twin) {
      await env.DB.prepare('DELETE FROM mod_runs WHERE mod_id = ? AND sha256 = ? AND stage = ?').bind(id, sha, twin.stage).run();
      again = other ? other.name : null;
    }
    s.stageId = stage;                                    // (as the game itself spells it: what DRIVE writes into the others' saves)
  } else {
    if (!carId || !telemetry) return err('the game has not said which car that was: drive it once more', 422);
    if (ownCar(carId)) return err(`that is the game's own ${ownCar(carId).name}: only new cars can be shared, not changes to the game's`, 422);
    if (row.published && f.car && f.car.id && low(f.car.id) !== low(carId)) return err(`online rallies know your car as ${f.car.id}: in a new version too, it needs the same id`, 422);
    v.car = { id: carId, telemetry };
    const clash = await taken(env, v, id);
    if (clash.error) return err(clash.error, 409);
  }

  await env.DB.batch([
    env.DB.prepare('DELETE FROM mod_runs WHERE mod_id = ? AND sha256 = ? AND lower(stage) = ?').bind(id, sha, low(stage)),
    env.DB.prepare('INSERT INTO mod_runs (mod_id, sha256, stage, track, car, car_id, points, line, length, clock_ms, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)')
      .bind(id, sha, stage, track, telemetry, carId, ...(v.kind === 'track' ? [JSON.stringify(b.points.map((p) => [p[0], p[1]])), JSON.stringify(thinLine(b.points))] : [null, null]), info.length, Math.round(b.clockMs), now),
  ]);
  // (what this very file is in the game: other drivers' times are compared with it, src/modprints.js. One built on each PC: nothing to compare)
  const mine = (b.modFiles || {})[v.kind === 'car' ? 'car' : 'stage'] || {};
  if (!mine.made) await learn(env, { item: itemId(id), sha256: sha, version: v.version }, cleanFiles(mine.files), now, { more: true });
  runs = (await runsOf(env, [id]))[id] || [];
  const is = toDrive(v, runs);
  await (v === f ? env.DB.prepare("UPDATE mods SET stages = ?, car = ?, status = ?, updated = ? WHERE id = ? AND status IN ('testing', 'pending') AND sha256 = ?")
    .bind(v.stages && v.kind === 'track' ? JSON.stringify(v.stages) : null, v.car ? JSON.stringify(v.car) : null, is.ready ? 'pending' : 'testing', now, id, sha)
    : env.DB.prepare("UPDATE mods SET next = ?, next_ready = CASE WHEN ? THEN 1 ELSE next_ready END, updated = ? WHERE id = ? AND json_extract(next, '$.sha256') = ?").bind(JSON.stringify(v), is.ready ? 1 : 0, now, id, sha)).run();
  if (row.published) await modsChanged(env, now);
  // (ready, to the app: nothing left to drive. It says "all of it is driven" then, whether the admin has it already or not)
  return json({ added: true, stage: name, again, ...is, ready: !is.left.length });
}

/** The routes of a mod's stages as it goes up: its sender's runs with that file; a new file's in place of the old one's. A stage not
 *  driven yet gets none: the first clean run on it does that (openStage). given: roads the admin has from its files, for what isn't driven.
 *  -> {stmts} or {error}. Never in the dailies' pool. */
async function routeStmts(env, id, v, me, now, given = []) {
  if (v.kind !== 'track') return { stmts: [] };
  const { results: driven } = await env.DB.prepare('SELECT stage, track, points, length FROM mod_runs WHERE mod_id = ? AND sha256 = ?').bind(id, v.sha256).all();
  const runs = [...driven, ...given.filter((x) => !driven.some((y) => low(y.stage) === low(x.stage)))];
  const { results: routes } = await env.DB.prepare(`SELECT track, stage_id FROM routes WHERE lower(stage_id) IN (SELECT lower(value) FROM json_each(?1))
    OR track IN (SELECT value FROM json_each(?2))`).bind(JSON.stringify(v.stages.map((s) => s.stageId)), JSON.stringify(runs.map((x) => x.track))).all();
  const stmts = [];
  for (const s of v.stages) {
    const x = runs.find((y) => low(y.stage) === low(s.stageId)), had = routes.find((y) => low(y.stage_id) === low(s.stageId));
    if (!x) continue;
    const other = routes.find((y) => y.track === x.track && low(y.stage_id) !== low(s.stageId));
    if (!had && !x.track) return { error: `status: track: what the game calls ${s.name} in the telemetry, with its road` };
    if (!had && other) return { error: `status: another stage is called ${x.track} in the game (${other.stage_id || 'one with no id'}): events could not tell them apart` };
    stmts.push(had ? env.DB.prepare('UPDATE routes SET points = ?1, length = ?2, updated = ?3, contributed_by = ?4, stage_id = ?5 WHERE track = ?6 AND points <> ?1')
      .bind(x.points, x.length, now, x.files ? 'game-files' : me, s.stageId, had.track)
      : env.DB.prepare('INSERT INTO routes (track, points, length, updated, stage_id, contributed_by) VALUES (?, ?, ?, ?, ?, ?)').bind(x.track, x.points, x.length, now, s.stageId, x.files ? 'game-files' : me));
  }
  return { stmts };
}

/** The roads an admin gives with a mod ([{stageId, track, points}], read from its files), as routeStmts takes them, or {error}. */
function roadsGiven(list, v) {
  if (list === undefined) return [];
  if (!Array.isArray(list) || v.kind !== 'track') return { error: 'status: roads: a list of {stageId, track, points}, for a stage mod' };
  const out = [];
  for (const r of list) {
    const s = r && stageLike(v.stages || [], String(r.stageId || '')), track = r && r.track ? String(r.track).trim() : null;
    if (!s) return { error: `status: roads: it has no stage ${String((r && r.stageId) || '?').slice(0, 60)}` };
    if (track && !TRACK_RE.test(track)) return { error: `status: roads: ${s.name}: not a name events can list: ${track.slice(0, 60)}` };
    const bad = badRoad(r.points);
    if (bad) return { error: `status: roads: ${s.name}: ${bad}` };
    out.push({ sha256: v.sha256, stage: s.stageId, track, points: JSON.stringify(r.points.map((p) => [p[0], p[1]])), length: routeInfo(r.points).length, files: true });
  }
  return out;
}

/** A stage of a driver's mod that is up gets its route from a clean run of anybody's (src/index.js contributeRoute): its card says the
 *  stage as the game does from then on. own: modset.js ownModStage. */
export async function openStage(env, own, stageId, now = Date.now()) {
  if (own.stageId !== stageId) {
    const row = await env.DB.prepare('SELECT id, stages FROM mods WHERE id = ?').bind(own.item.mod.id).first();
    const stages = row ? parse(row.stages, []) || [] : [];
    if (stages.some((s) => s.stageId === own.stageId) && !stages.some((s) => low(s.stageId) === low(stageId) && s.stageId !== own.stageId)) {
      await env.DB.prepare('UPDATE mods SET stages = ? WHERE id = ? AND stages = ?')
        .bind(JSON.stringify(stages.map((s) => (s.stageId === own.stageId ? { ...s, stageId } : s))), row.id, row.stages).run();
    }
  }
  await modsChanged(env, now);
}

// ------------------------------------------------------------------ the API

/** Why these fields can't go up now: another mod on the page has the same file, stage or car. */
async function taken(env, v, id = 0) {
  const { results } = await env.DB.prepare(`SELECT id, title, sha256, stages, car, kind FROM mods WHERE id <> ? AND status = 'published'`).bind(id).all();
  const ids = new Set((v.stages || []).map((s) => s.stageId.toLowerCase()));
  // (a car of the pool's that somebody else made, src/poolmods.js: events know theirs by its name)
  const pool = v.kind === 'car' && modCar(v.title);
  if (pool && String(pool.requires).startsWith('pool-') && low(pool.id) !== low(v.car && v.car.id)) return { error: `there is a car called ${v.title} already` };
  for (const r of results) {
    if (r.sha256 === v.sha256) return { error: `that file is on the page already: ${r.title}` };
    const s = (parse(r.stages, []) || []).find((x) => ids.has(x.stageId.toLowerCase()));
    if (s) return { error: `${s.stageId} is a stage of ${r.title} already` };
    const c = r.kind === 'car' && v.kind === 'car';
    if (c && r.title.toLowerCase() === v.title.toLowerCase()) return { error: `there is a car called ${r.title} already` };
    if (c && v.car && v.car.id && ((parse(r.car) || {}).id || '').toLowerCase() === v.car.id.toLowerCase()) return { error: `${v.car.id} is the car of ${r.title} already` };
  }
  return {};
}
const stored = (v) => FIELDS.map((f) => (['stages', 'car', 'answers'].includes(f) ? (v[f] ? JSON.stringify(v[f]) : null) : v[f] === undefined ? null : v[f]));
const shotStmt = (env, id, waiting, s, now) => env.DB.prepare(`INSERT INTO mod_shots (mod_id, waiting, type, data, created) VALUES (?, ?, ?, ?, ?)
  ON CONFLICT (mod_id, waiting) DO UPDATE SET type = excluded.type, data = excluded.data, created = excluded.created`).bind(id, waiting, s.type, s.bytes.buffer, now);
const goneStmts = (env, id, tables) => tables.map((t) => env.DB.prepare(`DELETE FROM ${t} WHERE mod_id = ?`).bind(id));

export async function modsApi(req, env, path, url, me, sameOrigin, now, { json, err, admin, check }) {
  if (path.startsWith('/api/admin/mods')) {
    if (!admin) return err('not allowed', 403);
    return adminMods(req, env, path, url, now, { json, err });
  }
  if (path !== '/api/mods' && !path.startsWith('/api/mods/')) return null;
  const post = req.method === 'POST', origin = url.origin;
  const need = () => (!me ? err('sign in with Steam first', 401) : me.banned ? err('this account is banned', 403)
    : !sameOrigin ? err('not allowed', 403) : null);

  if (path === '/api/mods' && !post) {
    const kind = url.searchParams.get('kind');
    const [list, votes] = await env.DB.batch([
      env.DB.prepare(`SELECT ${COLS} FROM mods m LEFT JOIN players p ON p.steam_id = m.steam_id
        WHERE m.status = 'published' AND (?1 IS NULL OR m.kind = ?1) ORDER BY m.published DESC LIMIT 2000`).bind(KINDS.includes(kind) ? kind : null),
      env.DB.prepare('SELECT mod_id, stars, body FROM mod_votes WHERE steam_id = ?').bind(me ? me.steam_id : ''),
    ]);
    const lines = await cached(env, ROADS_KEY, 600000, () => modRoads(env), 60);
    const roadsOf = new Map();
    for (const x of lines) (roadsOf.get(x.mod_id) || roadsOf.set(x.mod_id, []).get(x.mod_id)).push(x);
    const mine = new Map(votes.results.map((v) => [v.mod_id, v])), rated = await ratings(env, me);
    return json({ mods: list.results.map((r) => modOut(r, origin, mine.get(r.id), roadsOf.get(r.id) || [])), signedIn: !!me, build: GAME_BUILD,
      // (their stars aren't kept with the rest of them: src/ratings.js)
      shelf: (await cached(env, SHELF_KEY, 3600000, () => buildShelf(env), 300)).map((it) => ({ ...it, votes: 0, stars: 0, mine: 0, ...rated[it.id], description: [it.about, it.description && t(it.description)].filter(Boolean).join(' '), ...(it.credit ? { credit: t(it.credit) } : {}) })) });
  }

  const sm = path.match(/^\/api\/mods\/(\d+)\/shot$/);
  if (sm && !post) return shotResponse(env, +sm[1], { err, me, url });

  const gm = path.match(/^\/api\/mods\/(\d+)\/go$/);
  if (gm && !post) {
    const r = await env.DB.prepare("SELECT id, link, upload, file_name FROM mods WHERE id = ? AND status = 'published'").bind(+gm[1]).first();
    if (!r || !(r.link || r.upload)) return err('no such mod', 404);
    const to = r.upload ? origin + filePath(r.upload, r.file_name) : url.searchParams.get('direct') === '1' ? fileUrl(r.link) : r.link;
    if (!to) return err('its link is a page, not the file: open it in the browser', 409);
    await env.DB.prepare('UPDATE mods SET clicks = clicks + 1 WHERE id = ?').bind(r.id).run();
    return new Response(null, { status: 302, headers: { Location: to, 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer' } });
  }

  // a file kept here (src/modhost.js)
  const fm = path.match(/^\/api\/mods\/file\/([0-9a-f]{32})(?:\/[^/]*)?$/);
  if (fm && req.method === 'GET') return hostedFile(req, env, fm[1], { err });
  if (path === '/api/mods/upload' && post) {               // (the form looked at first: nobody uploads 4 GB to be told that the name is too short)
    const no = need();
    if (no) return no;
    const b = await req.json().catch(() => null) || {}, c = checkMod({ ...b, upload: NOT_YET, car: null });
    if (c.error) return err(c.error);
    if (b.rights !== true) return err('please confirm that you are allowed to share this mod', 422);
    const clash = await taken(env, c.value, Math.round(+b.mod) || 0);
    if (clash.error) return err(clash.error, 409);
    return startUpload(env, me, { name: c.value.file_name, size: c.value.file_size, sha256: c.value.sha256 }, now, { json, err });
  }
  const um = path.match(/^\/api\/mods\/upload\/([0-9a-f]{32})\/([a-z]+|\d+)$/);
  if (um) return need() || uploadStep(req, env, me, um[1], um[2], now, { json, err });
  if (path === '/api/mods/claim' && post) return sameOrigin ? claim(req, env, await req.json().catch(() => null) || {}, now, { json, err }) : err('not allowed', 403);

  const vm = path.match(/^\/api\/mods\/(\d+)\/reviews$/);
  if (vm && !post) {
    const { results } = await env.DB.prepare(`SELECT v.steam_id, v.stars, v.body, v.created, p.name FROM mod_votes v
      JOIN mods m ON m.id = v.mod_id AND m.status = 'published' JOIN players p ON p.steam_id = v.steam_id
      WHERE v.mod_id = ? AND v.body IS NOT NULL AND COALESCE(p.banned, 0) = 0 ORDER BY v.created DESC LIMIT 100`).bind(+vm[1]).all();
    return json({ reviews: results.map((r) => ({ by: { steamId: r.steam_id, name: r.name }, stars: r.stars, text: r.body, at: r.created })) });
  }

  if (path === '/api/mods/mine' && !post) {
    if (!me) return err('sign in with Steam first', 401);
    const { results } = await env.DB.prepare(`SELECT ${COLS} FROM mods m LEFT JOIN players p ON p.steam_id = m.steam_id
      WHERE m.steam_id = ? AND m.status <> 'removed' ORDER BY m.id DESC LIMIT 100`).bind(me.steam_id).all();
    const runs = await runsOf(env, results.map((r) => r.id)), here = await filesHere(env, results.flatMap((r) => [r.upload, (parse(r.next) || {}).upload]));
    const events = await eventsOn(env, results, now);
    // (edit: what the form starts from: the version waiting when there is one; drive: what is left to drive of it; events: how many that are open or
    // coming need it; lost: its file isn't kept here any more)
    return json({ mods: results.map((r) => { const n = parse(r.next), v = n || fieldsOf(r); return { ...modOut(r, origin), status: r.status, note: r.note || '',
      waiting: n ? n.version : null, ...(r.status === 'pending' || n ? { round: roundOf(r.updated, env) } : {}), edit: v, drive: toDrive(v, runs[r.id]), asked: !!n && !r.next_ready, events: events.get(r.id) || 0, ...(v.upload && !here.has(v.upload) ? { lost: true } : {}),
      // (its stages: the line of each one driven, where it is on Earth once they have placed it: src/modmap.js)
      road: v.kind === 'track' ? v.stages.map((s) => { const x = runsWith(v, runs[r.id]).find((y) => low(y.stage) === low(s.stageId)), at = placed(r)[low(s.stageId)];
        return { name: s.name, ...(x ? { lengthM: Math.round(x.length), line: parse(x.line, []) } : {}), ...(at ? { earth: at } : {}) }; }) : null }; }) });
  }

  const rm = path.match(/^\/api\/mods\/(\d+)\/run$/);
  if (rm && post) return need() || modRun(req, env, +rm[1], me, now, { json, err, check });

  // where its stages are on Earth, said by its sender once they have driven them (src/modmap.js)
  const pm = path.match(/^\/api\/mods\/(\d+)\/map$/);
  if (pm) {
    const no = post ? need() : !me && err('sign in with Steam first', 401);
    if (no) return no;
    const row = await env.DB.prepare(`SELECT ${COLS} FROM mods m LEFT JOIN players p ON p.steam_id = m.steam_id WHERE m.id = ?`).bind(+pm[1]).first();
    if (!row || row.steam_id !== me.steam_id || row.status === 'removed') return err('no such mod of yours', 404);
    const v = parse(row.next) || fieldsOf(row), at = placed(row);
    if (v.kind !== 'track') return err('only a stage has a place on the map', 422);
    if (!post) {
      const { results } = await env.DB.prepare('SELECT stage, points FROM mod_runs WHERE mod_id = ? AND sha256 = ? AND points IS NOT NULL').bind(row.id, v.sha256).all();
      return json({ id: row.id, title: v.title, location: v.location, stages: v.stages.map((s) => ({ s, x: results.find((y) => low(y.stage) === low(s.stageId)) })).filter((y) => y.x)
        .map(({ s, x }) => ({ stageId: s.stageId, name: s.name, points: thinLine(parse(x.points, []), 160), earth: at[low(s.stageId)] || null })) });
    }
    const b = await req.json().catch(() => null) || {};
    for (const [id, to] of Object.entries(b.stages && typeof b.stages === 'object' ? b.stages : {})) {
      if (!v.stages.some((s) => low(s.stageId) === low(id))) return err(`your mod has no stage ${id.slice(0, 60)}`, 422);
      const ok = to === null ? null : checkEarth(to);
      if (to !== null && !ok) return err('the location is not valid. Please set it on the map again', 422);
      if (ok) at[low(id)] = ok; else delete at[low(id)];
    }
    await env.DB.prepare('UPDATE mods SET earth = ? WHERE id = ?').bind(Object.keys(at).length ? JSON.stringify(at) : null, row.id).run();
    if (row.published) await modsChanged(env, now);
    return json({ id: row.id, placed: v.stages.filter((s) => at[low(s.stageId)]).length, total: v.stages.length });
  }

  const em = path.match(/^\/api\/mods\/(\d+)$/);
  if ((path === '/api/mods' || em) && post) {
    const no = need();
    if (no) return no;
    if (+(req.headers.get('Content-Length') || 0) > MOD.maxShotBytes * 1.4 + 40000) return err('the preview is too big', 413);
    const b = await req.json().catch(() => null) || {};
    if (!em && b.rights !== true) return err('please confirm that you are allowed to share this mod', 422);
    const c = checkMod({ ...b, car: null });      // (what the game calls a car: its run says, never the form)
    if (c.error) return err(c.error);
    const v = c.value, id = em ? +em[1] : 0;
    const row = em ? await env.DB.prepare('SELECT id, steam_id, status, sha256, version, kind, title, car, published, upload, next, answers FROM mods WHERE id = ?').bind(id).first() : null;
    if (em && (!row || row.steam_id !== me.steam_id || row.status === 'removed')) return err('no such mod of yours', 404);
    if (row && row.published) {                          // (events and results know it as what it is)
      if (v.kind !== row.kind) return err('it stays what it is, a stage or a car: share the other one as a new mod', 422);
      if (row.kind === 'car' && v.title !== row.title) return err('a car keeps its name: online events know it by it', 422);
    }
    const same = !!row && [row.sha256, (parse(row.next) || {}).sha256].includes(v.sha256);      // (its words changed, the file as it was)
    if (!same && !OPEN_RE.test(v.file_name)) return err('.7z and .rar files are not accepted, please submit a .zip file', 422);
    if (!same && v.file_size < 1000) return err("the file contains no game files", 422);      // (an empty zip is 22 bytes: one came, 31 Dec 2026)
    if (!same && b.entry === 'none') return err('the stage list is missing, so the stage would not appear in the game', 422);
    if (!same && v.answers && v.answers.length < ANSWERS[v.kind].length) return err('please confirm every item on the checklist', 422);
    if (same && !v.answers) v.answers = parse(row.answers);
    const clash = await taken(env, v, id);
    if (clash.error) return err(clash.error, 409);
    const no2 = await uploadRefused(env, me, v, row && ((parse(row.next) || {}).upload || row.upload));
    if (no2) return err(no2, 409);
    let shot = null;
    if (!em || b.shot) {                                 // (a change may keep the preview it has)
      shot = checkShot(b.shot);
      if (shot.error) return err(shot.error, shot.status);
    }
    if (em) {
      // (the app tells versions apart by their number alone: another file under the same one would never reach anyone)
      if (row.sha256 !== v.sha256 && row.version === v.version && row.published) return err('a new file needs a new version number', 422);
      const up = row.status === 'published', runs = (await runsOf(env, [id]))[id] || [];
      if (v.kind === 'track' && !b.entry) {                // (its words changed, the file not looked at again: what was known of it stays)
        const was = [parse(row.next), fieldsOf(row)].find((x) => x && x.sha256 === v.sha256), e = was && (was.stages || []).map((s) => s.entry).find(Boolean);
        if (e) v.stages = tidy(v.stages, e);
      }
      const drive = toDrive(asDriven(v, runs, row.published ? parse(row.car) : null), runs), status = drive.ready ? 'pending' : 'testing';
      await env.DB.batch([
        up ? env.DB.prepare('UPDATE mods SET next = ?, next_ready = 1, note = NULL, updated = ? WHERE id = ?').bind(JSON.stringify(v), now, id)
          : env.DB.prepare(`UPDATE mods SET ${FIELDS.map((f) => `${f} = ?`).join(', ')}, status = ?, note = NULL, next = NULL, next_ready = 0, updated = ?
              ${shot ? ', shot_v = ?' : ''} WHERE id = ?`).bind(...stored(v), status, now, ...(shot ? [shotVersion(shot.bytes)] : []), id),
        // (the runs with another file than these no longer count)
        env.DB.prepare('DELETE FROM mod_runs WHERE mod_id = ? AND sha256 NOT IN (?, ?)').bind(id, v.sha256, up ? row.sha256 : v.sha256),
        ...(shot ? [shotStmt(env, id, up ? 1 : 0, shot, now)] : []),
      ]);
      if (!up) await modsChanged(env, now);              // (one taken off, sent again: off the names' list too until it is up)
      return json({ id, status: up ? 'published' : status, waiting: true, round: roundOf(now, env), drive: up ? { ...drive, ready: true } : drive });
    }
    const day = now - 86400000, drive = toDrive(v, []), status = drive.ready ? 'pending' : 'testing';
    // the limits in the insert itself: two sent at once can't both slip under them
    const r = await env.DB.prepare(`INSERT INTO mods (steam_id, ${FIELDS.join(', ')}, status, shot_v, created, updated)
      SELECT ?1, ${FIELDS.map((_f, i) => '?' + (i + 2)).join(', ')}, '${status}', ?${FIELDS.length + 2}, ?${FIELDS.length + 3}, ?${FIELDS.length + 3}
      WHERE (SELECT COUNT(*) FROM mods WHERE steam_id = ?1 AND created > ?${FIELDS.length + 4}) < ${MOD.perDay}
        AND (SELECT COUNT(*) FROM mods WHERE steam_id = ?1 AND status IN ('testing', 'pending')) < ${MOD.waiting}
        AND (SELECT COUNT(*) FROM mods WHERE created > ?${FIELDS.length + 4}) < ${MOD.allPerDay}`)
      .bind(me.steam_id, ...stored(v), shotVersion(shot.bytes), now, day).run();
    if (!r.meta.changes) return err(`limit reached: ${MOD.perDay} new mods a day and ${MOD.waiting} unpublished mods. Please complete or delete an existing submission`, 429);
    const made = r.meta.last_row_id;
    try {
      await shotStmt(env, made, 0, shot, now).run();
    } catch (e) {
      await env.DB.prepare('DELETE FROM mods WHERE id = ?').bind(made).run();
      throw e;
    }
    return json({ id: made, status, drive, round: roundOf(now, env) });
  }

  const am = path.match(/^\/api\/mods\/(\d+)\/(vote|flag|delete)$/);
  if (am && post) {
    const no = need();
    if (no) return no;
    const id = +am[1];
    const row = await env.DB.prepare('SELECT id, steam_id, title, status, published, upload, next FROM mods WHERE id = ?').bind(id).first();
    if (am[2] === 'delete') {
      if (!row || row.steam_id !== me.steam_id || row.status === 'removed') return err('no such mod of yours', 404);
      await removeMod(env, row, now);
      return json({ deleted: true });
    }
    if (!row || row.status !== 'published') return err('no such mod', 404);
    const b = await req.json().catch(() => ({})) || {};
    if (am[2] === 'flag') {
      const reason = REASONS.includes(b.reason) ? b.reason : 'link', note = para(b.text, MOD.review) || null;
      if (reason === 'stolen' && !(note && note.length >= 10)) return err('please name the author and add a link to the original work', 422);
      const f = await env.DB.prepare('INSERT OR IGNORE INTO mod_flags (mod_id, steam_id, reason, note, created) VALUES (?, ?, ?, ?, ?)').bind(id, me.steam_id, reason, note, now).run();
      if (f.meta.changes) await env.DB.prepare('UPDATE mods SET flags = flags + 1 WHERE id = ?').bind(id).run();
      if (f.meta.changes && SPOILS.includes(reason)) {
        const n = (await env.DB.prepare('SELECT COUNT(*) AS n FROM mod_flags WHERE mod_id = ? AND reason = ?').bind(id, reason).first()).n;
        if (n === ENOUGH) {
          await noticeStmt(env, row.steam_id, 'mod', `Your mod ${row.title}: ${n} drivers say it ${SPOILT[reason]}. Put it right and send the new version.`, `mod:${id}`, now).run();
          await modsChanged(env, now);
        }
      }
      return json({ flagged: true });
    }
    const stars = Number(b.stars);
    if (!Number.isInteger(stars) || stars < 0 || stars > 5) return err('stars: 1 to 5');
    if (row.steam_id === me.steam_id) return err('not on your own mod', 403);
    // (no text sent: the app's stars, or a change of mind: the words written before stay)
    const words = b.text === undefined ? undefined : para(b.text, MOD.review + 1);
    if (words && words.length > MOD.review) return err(`your words: ${MOD.review} characters at most`);
    if (words && badWord(words)) return err('please keep it clean', 422);
    const got = (await env.DB.batch([
      stars ? env.DB.prepare(`INSERT INTO mod_votes (mod_id, steam_id, stars, body, created) VALUES (?1, ?2, ?3, ?4, ?5)
          ON CONFLICT (mod_id, steam_id) DO UPDATE SET stars = excluded.stars, body = CASE WHEN ?6 THEN excluded.body ELSE body END, created = excluded.created`)
        .bind(id, me.steam_id, stars, words || null, now, words === undefined ? 0 : 1)
        : env.DB.prepare('DELETE FROM mod_votes WHERE mod_id = ? AND steam_id = ?').bind(id, me.steam_id),
      ...countStmts(env, id),
    ]))[2].results[0];
    await dropNearby(['stars']);                       // (src/ratings.js)
    return json({ votes: got.votes, stars: avg(got), mine: stars });
  }
  return err('not found', 404);
}

/** A mod's stars counted again from its votes, and read back. */
const countStmts = (env, id) => [
  env.DB.prepare(`UPDATE mods SET votes = (SELECT COUNT(*) FROM mod_votes WHERE mod_id = ?1),
    stars_sum = (SELECT COALESCE(SUM(stars), 0) FROM mod_votes WHERE mod_id = ?1) WHERE id = ?1`).bind(id),
  env.DB.prepare('SELECT votes, stars_sum FROM mods WHERE id = ?').bind(id),
];

/** A mod gone for good. One that was up keeps a bare row (its stages' names, for the events driven on them), nothing else. */
async function removeMod(env, row, now) {
  await env.DB.batch([
    row.published ? env.DB.prepare(`UPDATE mods SET status = 'removed', description = NULL, link = NULL, upload = NULL, note = NULL, next = NULL, next_ready = 0, shot_v = NULL,
        events = 0, votes = 0, stars_sum = 0, flags = 0, updated = ? WHERE id = ?`).bind(now, row.id)
      : env.DB.prepare('DELETE FROM mods WHERE id = ?').bind(row.id),
    ...goneStmts(env, row.id, ['mod_shots', 'mod_votes', 'mod_flags', 'mod_runs'])]);
  await dropUploads(env, [row.upload, (parse(row.next) || {}).upload], now);      // (kept here: gone too, at once)
  if (row.published) await modsChanged(env, now);
}

/** How many events that are open or still to come need each of these mods (rows): {id: n}. */
async function eventsOn(env, rows, now) {
  const out = new Map(), up = rows.filter((r) => r.published);
  if (!up.length) return out;
  const { results } = await env.DB.prepare('SELECT car, stages FROM league_events WHERE closes > ?').bind(now).all();
  const evs = results.map((e) => ({ car: low(e.car), tracks: new Set((parse(e.stages, []) || []).map((s) => itemOfTrack(s.track))) }));
  for (const r of up) out.set(r.id, evs.filter((e) => e.tracks.has(itemId(r.id)) || (r.kind === 'car' && e.car === low(r.title))).length);
  return out;
}

/** A mod's preview: published ones for everyone (kept by browsers: its address has its version), any for the admin and its sender. */
async function shotResponse(env, id, { err, any = false, waiting = 0, me = null, url = null }) {
  // (published ones out of Cloudflare's own cache: 7,900 an hour came out of the database, up to 1 MB each, 31 Dec 2026. By its whole address, so
  // a new picture has a new one; for an hour, so one that was taken off goes from there too)
  const v = url && !any && url.searchParams.get('v'), cache = v && typeof caches !== 'undefined' ? caches.default : null, key = cache && `${url.origin}/api/mods/${id}/shot?v=${encodeURIComponent(v)}`;
  const head = (type, keep) => ({ 'Content-Type': type, 'X-Content-Type-Options': 'nosniff', 'Cache-Control': keep, 'Access-Control-Allow-Origin': '*' }), LONG = 'public, max-age=31536000, immutable';
  const hit = cache && await cache.match(key).catch(() => null);
  if (hit) return new Response(hit.body, { headers: head(hit.headers.get('Content-Type'), LONG) });
  const r = await env.DB.prepare(`SELECT s.type, s.data, m.status, m.steam_id FROM mod_shots s JOIN mods m ON m.id = s.mod_id
    WHERE s.mod_id = ? AND s.waiting = ?`).bind(id, waiting).first();
  const up = !!r && r.status === 'published';
  if (!r || !(up || any || (me && me.steam_id === r.steam_id))) return err('no such mod', 404);
  const bytes = bytesOf(r.data);
  if (cache && up) await cache.put(key, new Response(bytes, { headers: head(r.type, 'public, max-age=3600') })).catch(() => {});
  return new Response(bytes, { headers: head(r.type, any || !up ? 'no-store' : LONG) });
}

async function adminMods(req, env, path, url, now, { json, err }) {
  const post = req.method === 'POST';
  if (path === '/api/admin/mods' && !post) {
    const which = url.searchParams.get('status') || 'pending';
    const where = which === 'all' ? '1' : which === 'flagged' ? "m.flags > 0 AND m.status = 'published'"
      : which === 'pending' ? "(m.status = 'pending' OR (m.next_ready = 1 AND m.status <> 'removed'))"
        // (their senders still have runs to do on them: nothing to look at yet)
        : which === 'testing' ? "(m.status = 'testing' OR (m.next IS NOT NULL AND m.next_ready = 0))" : STATUSES.includes(which) ? 'm.status = ?1' : null;
    if (!where) return err('status: pending, testing, published, rejected, hidden, removed, flagged or all');
    const { results } = await env.DB.prepare(`SELECT ${COLS} FROM mods m LEFT JOIN players p ON p.steam_id = m.steam_id
      WHERE ${where} ORDER BY m.updated ${which === 'pending' ? 'ASC' : 'DESC'} LIMIT 200`).bind(...(where.includes('?1') ? [which] : [])).all();
    const flags = await env.DB.prepare('SELECT mod_id, reason, COUNT(*) AS n FROM mod_flags GROUP BY mod_id, reason').all();
    const said = await env.DB.prepare(`SELECT f.mod_id, f.reason, f.note, f.steam_id, p.name FROM mod_flags f LEFT JOIN players p ON p.steam_id = f.steam_id WHERE f.note IS NOT NULL ORDER BY f.created DESC LIMIT 200`).all();
    const known = catalog('', { app: '99' }).categories.filter((c) => ITEM_CATS.includes(c.id)).flatMap((c) => c.items);
    const twin = (r, v) => twinOf(v.title, known.filter((it) => it.id !== itemId(r.id)).map((it) => it.name));
    const runs = await runsOf(env, results.map((r) => r.id)), file = (x) => (x.upload ? filePath(x.upload, x.file_name) : null);
    return json({ build: GAME_BUILD, storage: await hosted(env), mods: results.map((r) => { const n = parse(r.next), v = n || fieldsOf(r); return { ...modOut(r, url.origin),
      status: r.status, note: r.note || '', events: !!r.events, flags: r.flags,
      reasons: Object.fromEntries(flags.results.filter((f) => f.mod_id === r.id).map((f) => [f.reason, f.n])), fileAt: file(r),
      said: said.results.filter((f) => f.mod_id === r.id).map((f) => ({ reason: f.reason, text: f.note, by: { steamId: f.steam_id, name: f.name } })),
      shot: `/api/admin/mods/${r.id}/shot`,
      answers: v.answers || null, round: roundOf(r.updated, env),
      // (its sender's runs with the version to look at: the waiting one when there is one)
      drive: toDrive(v, runs[r.id]), check: verdict(v, toDrive(v, runs[r.id]), twin(r, v)), runs: runsWith(v, runs[r.id]).map((x) => ({ stageId: x.stage || null, name: ((v.stages || []).find((s) => low(s.stageId) === low(x.stage)) || {}).name || null,
        track: x.track, car: x.car, carId: x.car_id, length: Math.round(x.length), clockMs: x.clock_ms, at: x.created })),
      // (the version waiting: what changes, field by field)
      next: n && { ...n, direct: !!(n.upload || fileUrl(n.link)), fileAt: file(n), shot: `/api/admin/mods/${r.id}/shot?waiting=1` } }; }) });
  }
  const cm = path.match(/^\/api\/admin\/mods\/claims(?:\/(\d+))?$/);         // ("this is my work": src/modhost.js)
  if (cm && !!cm[1] === post) return adminClaims(req, env, cm[1] ? +cm[1] : null, now, { json, err });
  const sm = path.match(/^\/api\/admin\/mods\/(\d+)\/shot$/);
  if (sm && !post) return shotResponse(env, +sm[1], { err, any: true, waiting: url.searchParams.get('waiting') === '1' ? 1 : 0 });
  const um = path.match(/^\/api\/admin\/mods\/(\d+)$/);
  if (!um || !post) return err('not found', 404);
  const id = +um[1], b = await req.json().catch(() => ({})) || {};
  const row = await env.DB.prepare(`SELECT ${COLS} FROM mods m LEFT JOIN players p ON p.steam_id = m.steam_id WHERE m.id = ?`).bind(id).first();
  if (!row) return err('no such mod', 404);
  const action = b.action, note = b.note === undefined ? null : para(b.note, 500) || null;
  const tell = (words) => noticeStmt(env, row.steam_id, 'mod', `Your mod ${row.title} ${words}` + (note ? `: ${note}` : '.'), `mod:${id}`, now);

  if (action === 'delete') {
    await removeMod(env, row, now);
    return json({ id, deleted: true });
  }
  if (action === 'unreview') {                            // a driver's words taken down (their stars stay)
    await env.DB.prepare('UPDATE mod_votes SET body = NULL WHERE mod_id = ? AND steam_id = ?').bind(id, String(b.steamId || '')).run();
    return json({ id, status: row.status });
  }
  if (row.status === 'removed') return err('status: its sender took it back', 409);
  const next = parse(row.next);

  if (action === 'reject' && row.status === 'published') {
    // (of one that is up: its new version is turned down, the one that is up stays; to take that off: hide)
    if (!next) return err('status: it has no new version waiting: hide takes it off', 409);
    await env.DB.batch([env.DB.prepare('UPDATE mods SET next = NULL, next_ready = 0, note = ? WHERE id = ?').bind(note, id),
      env.DB.prepare('DELETE FROM mod_shots WHERE mod_id = ? AND waiting = 1').bind(id), tell(`${next.version} was not published: ${row.version} stays`)]);
    return json({ id, status: 'published', told: true });
  }
  if (action === 'redrive') {                             // one stage's run asked for again (stageId), or all of them: not right as it is
    const v = next || (['testing', 'pending'].includes(row.status) ? fieldsOf(row) : null), s = v && b.stageId && stageLike(v.stages || [], String(b.stageId));
    if (!v || (b.stageId && !s)) return err('status: it has no such run to do again', 409);
    await env.DB.batch([
      env.DB.prepare('DELETE FROM mod_runs WHERE mod_id = ?1 AND sha256 = ?2 AND (?3 IS NULL OR lower(stage) = ?3)').bind(id, v.sha256, s ? low(s.stageId) : null),
      env.DB.prepare(`UPDATE mods SET ${next ? 'next_ready = 0' : "status = 'testing'"}, note = ?, updated = ? WHERE id = ?`).bind(note, now, id),
      tell(s ? `needs one more clean run on ${s.name}` : 'needs its clean runs again')]);
    return json({ id, status: next ? row.status : 'testing', told: true });
  }
  let to = { publish: 'published', reject: 'rejected', hide: 'hidden', clear: row.status, set: row.status }[action];
  if (!to) return err('status: the action is publish, reject, redrive, hide, clear, set, unreview or delete');

  // what goes up: the version waiting, or the one there; `set`'s (or publish's) own changes over it
  const base = { ...fieldsOf(row), ...(action === 'publish' && next ? next : {}) };
  const own = ['title', 'author', 'version', 'build', 'location', 'surface', 'description', 'link', 'stages', 'car', 'access'].filter((k) => b[k] !== undefined);
  let v = base;
  if (own.length || action === 'publish') {
    const c = checkMod({ ...base, ...Object.fromEntries(own.map((k) => [k, b[k]])), file: { name: base.file_name, size: base.file_size, sha256: base.sha256 } });
    if (c.error) return err(c.error);
    v = c.value;
    const clash = to === 'published' && await taken(env, v, id);
    if (clash && clash.error) return err(clash.error, 409);
    if (row.kind === 'car' && row.published && v.title !== row.title) return err('status: a car keeps its name, its events know it by it', 422);
  }
  // (somebody drove the car while a new version waited: what the game calls it stays)
  if (v.kind === 'car' && !v.car.id && (parse(row.car) || {}).id) v.car = parse(row.car);
  if (v.kind === 'track' && to === 'published' && !row.published) v.stages = asNew(v.stages);
  // another file for what is open already: its sender has driven it (toDrive), or its road is known otherwise: from its files (roads), or the
  // same as before by the admin's word, who tried it (same; a car: its id)
  const given = roadsGiven(b.roads, v);
  if (given.error) return err(given.error, 422);
  const had = (await runsOf(env, [id]))[id] || [], drive = toDrive(v, Object.assign([...had, ...given], { open: had.open }));
  if (b.same === true) drive.ready = true;
  if (action === 'set' && ['testing', 'pending'].includes(to)) to = drive.ready ? 'pending' : 'testing';     // (a stage taken off its list, or added)
  if (to === 'published' && v.upload && !(await filesHere(env, [v.upload])).has(v.upload)) return err('status: its file is not here any more: its sender has to upload it again', 409);
  if (to === 'published' && !drive.ready) return err(`status: its sender still has to drive ${drive.left.length} of ${drive.total} (${drive.left.slice(0, 3).join(', ')}${drive.left.length > 3 ? '...' : ''}), or give their roads from its files (roads), or say that nothing moved (same)`, 409);
  const roads = to === 'published' ? await routeStmts(env, id, v, row.steam_id, now, given) : { stmts: [] };
  if (roads.error) return err(roads.error, 409);
  // a car goes into the pool as it goes up: its sender has driven it. The admin's word otherwise
  // (events: false) stays, with a new version too
  const events = v.kind === 'car' && !!v.car.id && (b.events !== undefined ? !!b.events : row.published ? !!row.events : to === 'published');
  if (b.events && !events) return err('status: only a car, once its sender has driven it, can be in the pool', 422);
  const newShot = action === 'publish' && next && await env.DB.prepare('SELECT created FROM mod_shots WHERE mod_id = ? AND waiting = 1').bind(id).first();
  const clean = action === 'clear' || action === 'publish';
  const updated = action === 'publish' && next && to === row.status;
  const told = updated || (to !== row.status && !!SAID[to]);
  await env.DB.batch([
    env.DB.prepare(`UPDATE mods SET ${FIELDS.map((f) => `${f} = ?`).join(', ')}, events = ?, status = ?, note = CASE WHEN ? THEN ? ELSE note END,
      ${action === 'publish' ? 'next = NULL, next_ready = 0,' : ''} updated = ?, published = COALESCE(published, CASE WHEN ? = 'published' THEN ? END),
      flags = CASE WHEN ? THEN 0 ELSE flags END, shot_v = COALESCE(?, shot_v) WHERE id = ?`)
      .bind(...stored(v), events ? 1 : 0, to, b.note !== undefined || action === 'publish' ? 1 : 0, note, action === 'clear' ? row.updated : now, to, now,
        clean ? 1 : 0, newShot ? newShot.created.toString(36) : null, id),
    ...roads.stmts,
    ...(action === 'publish' ? [env.DB.prepare('DELETE FROM mod_runs WHERE mod_id = ? AND sha256 <> ?').bind(id, v.sha256)] : []),
    ...(clean ? goneStmts(env, id, ['mod_flags']) : []),
    ...(newShot ? [env.DB.prepare('DELETE FROM mod_shots WHERE mod_id = ? AND waiting = 0').bind(id),
      env.DB.prepare('UPDATE mod_shots SET waiting = 0 WHERE mod_id = ?').bind(id)] : []),
    ...(told ? [tell(updated ? `${v.version} is published` : SAID[to])] : []),
  ]);
  await modsChanged(env, now);
  return json({ id, status: to, told, events });
}
