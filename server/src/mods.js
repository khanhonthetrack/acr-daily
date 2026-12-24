// Mods (the /mods page, src/modspage.js; the app's DOWNLOADS, client acr_daily/drivermods.py): the stages, cars and other
// mods for the game that drivers send in themselves. How one goes, end to end (docs/mods.md):
//
//   1. A driver signed in with Steam fills in the form on /mods: what it is, its link, a preview, and the file itself,
//      which their browser only reads (its size, its SHA-256, the stages inside): it is NEVER uploaded. The site hosts
//      no mod: the file stays where its author put it.
//   2. The admin looks at it (the /admin page's Mods tab, tools/admin.py mods) and publishes it or says why not. The
//      sender is told in their inbox. A new version goes the same way: the one that is up stays up until then.
//   3. Published, it is on /mods and in the app's DOWNLOADS (GET /api/community lists it as an item, mod-<id>). INSTALL
//      gets the file from the author's link (or opens its page) and takes it only if it is, byte for byte, the file the
//      admin approved. Drivers rate it (stars and a few words) and report a dead link, a changed file, a mod that breaks.
//   4. Online: a stage mod can be driven in events, rallies and time trials once its route is known: the first clean run
//      on it by anyone with the app gives it (src/index.js contributeRoute). Events list it under its place, and DRIVE
//      offers to install it first (`requires`), as with the other community tracks. A car mod the admin has cleared
//      can be an event's one car. Never in the dailies' pool: not everyone has it.
//
//   GET  /api/mods?kind=                    the published ones (+ my stars when signed in)
//   GET  /api/mods/mine                     my own, all of them, and where each stands
//   GET  /api/mods/:id/shot?v=              its preview (published; any for the admin)
//   GET  /api/mods/:id/go[?direct=1]        -> its link (direct: the file itself), a download counted
//   GET  /api/mods/:id/reviews              what drivers wrote with their stars
//   POST /api/mods                          a new one -> {id} (pending)
//   POST /api/mods/:id                      my own one changed: waits for the admin, the one that is up stays
//   POST /api/mods/:id/vote                 {stars: 1..5, text} (0: my rating taken back) -> {votes, stars, mine}
//   POST /api/mods/:id/flag                 {reason: link|changed|broken|stolen} (once a driver, until the admin has looked)
//   POST /api/mods/:id/delete               my own one, gone
// Admin (Bearer ADMIN_KEY):
//   GET  /api/admin/mods?status=pending|published|rejected|hidden|removed|flagged|all
//   POST /api/admin/mods/:id                {action: publish|reject|hide|clear|delete|set|unreview, note, ...what set changes}
//
// What a driver writes is shown as text (never as markup), and a link is an https address only.

import { CARS } from './cars.js';
import { MENU_NAMES } from './stages.js';
import { COMMUNITY, COMMUNITY_STAGE_IDS } from './community.js';
import { EVENT_RALLIES, text } from './leagues.js';
import { para, sniff } from './reports.js';
import { noticeStmt } from './social.js';
import { bytesOf } from './drivers.js';
import { badWord } from './wordfilter.js';
import { cached, dropCached } from './cache.js';
import { dataUrlBytes, directUrl, hostOf, HOSTS as LIVERY_HOSTS } from './liveries.js';
import { modsAt, MODS_APP, setMods } from './modset.js';

export const MOD = {
  perDay: 5,                 // new mods a driver can send in 24 hours
  allPerDay: 100,            // everyone's together
  waiting: 5,                // a driver's mods waiting for the admin at once
  maxShotBytes: 1000000,     // the preview as stored (the page squeezes it to a JPEG at most 1600 px wide first)
  title: [2, 60], author: [2, 60], location: [2, 30], stageName: [2, 60], description: 2000, link: 500, review: 500,
  stages: 24,                // one mod's stages (each direction and short version is one)
  maxFileBytes: 20e9,
};
export const KINDS = ['track', 'car', 'other'];
export const SURFACES = ['Tarmac', 'Gravel', 'Snow', 'Mixed'];
// pending: waiting for the admin; published: on the page and in the app; rejected: turned down (the note says why); hidden:
// taken off by the admin; removed: taken back by its sender after it was up (its words and link are gone, its stages' names
// stay for the results driven on them)
export const STATUSES = ['pending', 'published', 'rejected', 'hidden', 'removed'];
/** Why a driver reports one: the link is dead, the file isn't the approved one, it breaks the game, it is someone else's. */
export const REASONS = ['link', 'changed', 'broken', 'stolen'];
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
const STAGE_RE = /^[A-Za-z][A-Za-z0-9_]{2,59}$/;
const VERSION_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$/;        // (names the download's file on the PC: client community.manifest)
const OWN_STAGES = new Set(Object.keys(MENU_NAMES).concat(COMMUNITY_STAGE_IDS).map((s) => s.toLowerCase()));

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
  if (!kind) return { error: 'pick what it is: a stage, a car or something else' };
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
  const link = String(b.link == null ? '' : b.link).trim();
  if (!link) return { error: 'the link: where your mod can be downloaded' };
  if (link.length > MOD.link) return { error: `the link: ${MOD.link} characters at most` };
  let u;
  try {
    u = new URL(link);
  } catch {
    return { error: 'the link is not a web address' };
  }
  if (u.protocol !== 'https:' || u.username || u.password || !u.hostname.includes('.')) return { error: 'the link: an https:// address' };
  const f = b.file && typeof b.file === 'object' ? b.file : {};
  const name = text(f.name, 160), size = Math.round(+f.size), sha256 = String(f.sha256 || '').toLowerCase();
  if (!name || !(size > 0) || !/^[0-9a-f]{64}$/.test(sha256)) return { error: 'pick the file people download from your link: your browser reads its checksum, it is not uploaded' };
  if (!FILE_RE.test(name)) return { error: 'the file: a .zip, .7z or .rar with the mod in it, or a .tcacr stage' };
  if (size > MOD.maxFileBytes) return { error: 'that file is too big' };
  const v = { kind, title, author, version, build: build || null, location: null, surface: null, description: description || null, link,
    file_name: name, file_size: size, sha256, stages: null, car: null };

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
    v.stages = list;
  }
  if (kind === 'car' && b.car && (b.car.id || b.car.telemetry || b.car.cls)) {
    const car = { id: text(b.car.id, 61), telemetry: text(b.car.telemetry, 80), cls: text(b.car.cls, 20) };
    if (!/^[A-Za-z][A-Za-z0-9_]{1,59}$/.test(car.id)) return { error: 'the car\'s id: letters and numbers, as in the game\'s list of cars' };
    if (CARS.some((c) => c.id.toLowerCase() === car.id.toLowerCase())) return { error: 'that id is a car of the game\'s own' };
    if (!CARS.some((c) => c.cls === car.cls)) return { error: 'pick the car\'s class' };
    if (!car.telemetry) car.telemetry = car.id;
    v.car = car;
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

const FIELDS = ['kind', 'title', 'author', 'version', 'build', 'location', 'surface', 'description', 'link', 'file_name', 'file_size', 'sha256', 'stages', 'car'];
const COLS = `m.id, m.steam_id, ${FIELDS.map((f) => 'm.' + f).join(', ')}, m.events, m.status, m.note, m.next, m.clicks, m.votes, m.stars_sum, m.flags,
  m.shot_v, m.created, m.updated, m.published, p.name AS sender`;
/** A row's or a waiting version's fields, its lists read. */
const fieldsOf = (r) => ({ ...Object.fromEntries(FIELDS.map((f) => [f, r[f] == null ? null : r[f]])), stages: parse(r.stages, []) || [], car: parse(r.car) });

/** A row as the page and the app see it. routed: the ids (lower case) of the stages that have a route. */
export function modOut(r, origin = '', mine = null, routed = null) {
  const f = fieldsOf(r), host = f.link ? hostOf(f.link) : '';
  const stages = f.stages.map((s) => ({ ...s, ...(routed ? { rally: routed.has(s.stageId.toLowerCase()) } : {}) }));
  return { id: r.id, item: itemId(r.id), kind: f.kind, title: f.title, author: f.author, version: f.version, build: f.build, location: f.location, place: placeOf(f.location),
    surface: f.surface, description: f.description || '', link: f.link || '', host, hostName: HOSTS[host] || host,
    file: { name: f.file_name, size: f.file_size, sha256: f.sha256 }, stages, car: f.car,
    // (can be driven in online events now: a stage once it has a route, a car once the admin has cleared it)
    rally: f.kind === 'track' ? stages.some((s) => s.rally) : !!(f.car && r.events),
    by: { steamId: r.steam_id, name: r.sender || null }, direct: !!(f.link && fileUrl(f.link)),
    shot: r.shot_v ? `${origin}/api/mods/${r.id}/shot?v=${r.shot_v}` : null, go: f.link ? `${origin}/api/mods/${r.id}/go` : null,
    clicks: r.clicks, votes: r.votes, stars: avg(r), mine: (mine && mine.stars) || 0, mineText: (mine && mine.body) || '',
    published: r.published, updated: r.updated, created: r.created };
}

/** A row -> the catalogue's item (src/community.js catalog), for the app's DOWNLOADS and for events (src/modset.js). */
export function itemOf(r) {
  const f = fieldsOf(r), id = itemId(r.id), host = hostOf(f.link || ''), live = r.status === 'published';
  const url = f.link && fileUrl(f.link);
  return {
    id, kind: f.kind, name: f.title, subtitle: [f.author, f.location, f.surface && f.surface.toLowerCase()].filter(Boolean).join(' · '),
    description: f.description || '', author: f.author, location: f.location, surface: f.surface, stages: f.stages,
    image: r.shot_v ? `/api/mods/${r.id}/shot?v=${r.shot_v}` : null, group: id, minApp: MODS_APP,
    // (its author's own page: where it is from, and where the browser gets it)
    support: f.link ? { name: HOSTS[host] || host, url: f.link } : null, page: f.link,
    package: { version: f.version, ...(f.build ? { acrBuild: f.build } : {}), mod: true, files: [],
      zip: { name: f.file_name, size: f.file_size, sha256: f.sha256, page: f.link, ...(url ? { url: `/api/mods/${r.id}/go?direct=1` } : {}) } },
    mod: { id: r.id, live, place: placeOf(f.location), by: r.steam_id, sender: r.sender || null, stars: avg(r), votes: r.votes, published: r.published,
      car: f.kind === 'car' && f.car ? { name: f.title, id: f.car.id, cls: f.car.cls, telemetry: f.car.telemetry, group: 'Mods', aliases: [],
        requires: id, minApp: MODS_APP, events: !!r.events } : null },
  };
}

// ------------------------------------------------------------------ the set the rest of the server reads (src/modset.js)

const KEY = 'mods', KEEP_MS = 5 * 60000, FRESH_MS = 60000;
/** Every mod that was ever published as the catalogue's items, and the tracks of the ones with a route. */
async function buildMods(env) {
  const { results } = await env.DB.prepare(`SELECT ${COLS} FROM mods m LEFT JOIN players p ON p.steam_id = m.steam_id
    WHERE m.published IS NOT NULL ORDER BY m.id LIMIT 2000`).all();
  const items = results.map(itemOf);
  const ids = items.flatMap((it) => it.stages.map((s) => s.stageId));
  const tracks = ids.length ? (await env.DB.prepare('SELECT r.track, r.stage_id FROM json_each(?) j JOIN routes r ON r.stage_id = j.value')
    .bind(JSON.stringify(ids)).all()).results.map((r) => [r.track, r.stage_id]) : [];
  return { items, tracks };
}
/** The set read again now (a mod published, a stage's route in). */
export async function loadMods(env, now = Date.now()) {
  setMods(await cached(env, KEY, KEEP_MS, () => buildMods(env)), now);
}
export async function modsChanged(env, now = Date.now()) {
  await dropCached(env, [KEY]);
  await loadMods(env, now);
}
/** A stage's id on its mod's card put right: as the game itself has it, from the save of a driver who drove it. */
export async function stageIdFixed(env, id, from, to) {
  const r = await env.DB.prepare('SELECT stages FROM mods WHERE id = ?').bind(id).first();
  const stages = (parse(r && r.stages, []) || []).map((s) => (s.stageId === from ? { ...s, stageId: to } : s));
  if (stages.length) await env.DB.prepare('UPDATE mods SET stages = ? WHERE id = ?').bind(JSON.stringify(stages), id).run();
}
let going = null;
/** At the start of every request (src/index.js): the set is there, a minute old at most. The first request of a Worker waits
 *  for it; later ones read it again behind the answer (one kept row). A database without the tables yet: no mods. */
export async function freshMods(env, ctx = null, now = Date.now()) {
  const at = modsAt();
  if (at && now - at < FRESH_MS) return;
  going = going || loadMods(env, now).catch((e) => {
    if (!/no such table/i.test(String(e && e.message))) console.error('mods', e);
    if (!modsAt()) setMods(null, now);
  }).finally(() => { going = null; });
  if (at && ctx && ctx.waitUntil) ctx.waitUntil(going);
  else await going;
}

// ------------------------------------------------------------------ the API

/** Why these fields can't go up now: another mod on the page has the same file, stage or car. */
async function taken(env, v, id = 0) {
  const { results } = await env.DB.prepare(`SELECT id, title, sha256, stages, car, kind FROM mods WHERE id <> ? AND status = 'published'`).bind(id).all();
  const ids = new Set((v.stages || []).map((s) => s.stageId.toLowerCase()));
  for (const r of results) {
    if (r.sha256 === v.sha256) return { error: `that file is on the page already: ${r.title}` };
    const s = (parse(r.stages, []) || []).find((x) => ids.has(x.stageId.toLowerCase()));
    if (s) return { error: `${s.stageId} is a stage of ${r.title} already` };
    const c = r.kind === 'car' && v.kind === 'car';
    if (c && r.title.toLowerCase() === v.title.toLowerCase()) return { error: `there is a car called ${r.title} already` };
    if (c && v.car && ((parse(r.car) || {}).id || '').toLowerCase() === v.car.id.toLowerCase()) return { error: `${v.car.id} is the car of ${r.title} already` };
  }
  return {};
}
const stored = (v) => FIELDS.map((f) => (f === 'stages' || f === 'car' ? (v[f] ? JSON.stringify(v[f]) : null) : v[f]));
const shotStmt = (env, id, waiting, s, now) => env.DB.prepare(`INSERT INTO mod_shots (mod_id, waiting, type, data, created) VALUES (?, ?, ?, ?, ?)
  ON CONFLICT (mod_id, waiting) DO UPDATE SET type = excluded.type, data = excluded.data, created = excluded.created`).bind(id, waiting, s.type, s.bytes.buffer, now);
const goneStmts = (env, id, tables) => tables.map((t) => env.DB.prepare(`DELETE FROM ${t} WHERE mod_id = ?`).bind(id));

export async function modsApi(req, env, path, url, me, sameOrigin, now, { json, err, admin }) {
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
    const [list, votes, routes] = await env.DB.batch([
      env.DB.prepare(`SELECT ${COLS} FROM mods m LEFT JOIN players p ON p.steam_id = m.steam_id
        WHERE m.status = 'published' AND (?1 IS NULL OR m.kind = ?1) ORDER BY m.published DESC LIMIT 2000`).bind(KINDS.includes(kind) ? kind : null),
      env.DB.prepare('SELECT mod_id, stars, body FROM mod_votes WHERE steam_id = ?').bind(me ? me.steam_id : ''),
      env.DB.prepare(`SELECT r.stage_id FROM mods m, json_each(m.stages) j JOIN routes r ON r.stage_id = json_extract(j.value, '$.stageId')
        WHERE m.status = 'published' AND m.stages IS NOT NULL`),
    ]);
    const mine = new Map(votes.results.map((v) => [v.mod_id, v]));
    const routed = new Set(routes.results.map((r) => String(r.stage_id).toLowerCase()));
    return json({ mods: list.results.map((r) => modOut(r, origin, mine.get(r.id), routed)), signedIn: !!me, build: GAME_BUILD });
  }

  const sm = path.match(/^\/api\/mods\/(\d+)\/shot$/);
  if (sm && !post) return shotResponse(env, +sm[1], { err });

  const gm = path.match(/^\/api\/mods\/(\d+)\/go$/);
  if (gm && !post) {
    const r = await env.DB.prepare("SELECT id, link FROM mods WHERE id = ? AND status = 'published'").bind(+gm[1]).first();
    if (!r || !r.link) return err('no such mod', 404);
    const to = url.searchParams.get('direct') === '1' ? fileUrl(r.link) : r.link;
    if (!to) return err('its link is a page, not the file: open it in the browser', 409);
    await env.DB.prepare('UPDATE mods SET clicks = clicks + 1 WHERE id = ?').bind(r.id).run();
    return new Response(null, { status: 302, headers: { Location: to, 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer' } });
  }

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
    // (edit: what the form starts from: the version waiting when there is one)
    return json({ mods: results.map((r) => { const n = parse(r.next); return { ...modOut(r, origin), status: r.status, note: r.note || '',
      waiting: n ? n.version : null, edit: n || fieldsOf(r) }; }) });
  }

  const em = path.match(/^\/api\/mods\/(\d+)$/);
  if ((path === '/api/mods' || em) && post) {
    const no = need();
    if (no) return no;
    if (+(req.headers.get('Content-Length') || 0) > MOD.maxShotBytes * 1.4 + 40000) return err('the preview is too big', 413);
    const b = await req.json().catch(() => null) || {};
    if (!em && b.rights !== true) return err('only your own mods, or ones you may share: tick the box', 422);
    const c = checkMod(b);
    if (c.error) return err(c.error);
    const v = c.value, id = em ? +em[1] : 0;
    const row = em ? await env.DB.prepare('SELECT id, steam_id, status, sha256, version, kind, title, car, published FROM mods WHERE id = ?').bind(id).first() : null;
    if (em && (!row || row.steam_id !== me.steam_id || row.status === 'removed')) return err('no such mod of yours', 404);
    if (row && row.published) {                          // (events and results know it as what it is)
      if (v.kind !== row.kind) return err('it stays what it is, a stage or a car: share the other one as a new mod', 422);
      if (row.car && v.title !== row.title) return err('a car keeps its name: online events know it by it', 422);
    }
    const clash = await taken(env, v, id);
    if (clash.error) return err(clash.error, 409);
    let shot = null;
    if (!em || b.shot) {                                 // (a change may keep the preview it has)
      shot = checkShot(b.shot);
      if (shot.error) return err(shot.error, shot.status);
    }
    if (em) {
      // (the app tells versions apart by their number alone: another file under the same one would never reach anyone)
      if (row.sha256 !== v.sha256 && row.version === v.version && row.status !== 'pending') return err('a new file needs a new version number', 422);
      const up = row.status === 'published';
      await env.DB.batch([
        up ? env.DB.prepare('UPDATE mods SET next = ?, note = NULL, updated = ? WHERE id = ?').bind(JSON.stringify(v), now, id)
          : env.DB.prepare(`UPDATE mods SET ${FIELDS.map((f) => `${f} = ?`).join(', ')}, status = 'pending', note = NULL, next = NULL, updated = ?
              ${shot ? ', shot_v = ?' : ''} WHERE id = ?`).bind(...stored(v), now, ...(shot ? [shotVersion(shot.bytes)] : []), id),
        ...(shot ? [shotStmt(env, id, up ? 1 : 0, shot, now)] : []),
      ]);
      if (!up) await modsChanged(env, now);              // (one taken off, sent again: off the names' list too until it is up)
      return json({ id, status: up ? 'published' : 'pending', waiting: true });
    }
    const day = now - 86400000;
    // the limits in the insert itself: two sent at once can't both slip under them
    const r = await env.DB.prepare(`INSERT INTO mods (steam_id, ${FIELDS.join(', ')}, status, shot_v, created, updated)
      SELECT ?1, ${FIELDS.map((_f, i) => '?' + (i + 2)).join(', ')}, 'pending', ?${FIELDS.length + 2}, ?${FIELDS.length + 3}, ?${FIELDS.length + 3}
      WHERE (SELECT COUNT(*) FROM mods WHERE steam_id = ?1 AND created > ?${FIELDS.length + 4}) < ${MOD.perDay}
        AND (SELECT COUNT(*) FROM mods WHERE steam_id = ?1 AND status = 'pending') < ${MOD.waiting}
        AND (SELECT COUNT(*) FROM mods WHERE created > ?${FIELDS.length + 4}) < ${MOD.allPerDay}`)
      .bind(me.steam_id, ...stored(v), shotVersion(shot.bytes), now, day).run();
    if (!r.meta.changes) return err(`${MOD.perDay} mods a day and ${MOD.waiting} waiting at most: come back once the admin has looked`, 429);
    const made = r.meta.last_row_id;
    try {
      await shotStmt(env, made, 0, shot, now).run();
    } catch (e) {
      await env.DB.prepare('DELETE FROM mods WHERE id = ?').bind(made).run();
      throw e;
    }
    return json({ id: made, status: 'pending' });
  }

  const am = path.match(/^\/api\/mods\/(\d+)\/(vote|flag|delete)$/);
  if (am && post) {
    const no = need();
    if (no) return no;
    const id = +am[1];
    const row = await env.DB.prepare('SELECT id, steam_id, status, published FROM mods WHERE id = ?').bind(id).first();
    if (am[2] === 'delete') {
      if (!row || row.steam_id !== me.steam_id || row.status === 'removed') return err('no such mod of yours', 404);
      await removeMod(env, row, now);
      return json({ deleted: true });
    }
    if (!row || row.status !== 'published') return err('no such mod', 404);
    const b = await req.json().catch(() => ({})) || {};
    if (am[2] === 'flag') {
      const reason = REASONS.includes(b.reason) ? b.reason : 'link';
      const f = await env.DB.prepare('INSERT OR IGNORE INTO mod_flags (mod_id, steam_id, reason, created) VALUES (?, ?, ?, ?)').bind(id, me.steam_id, reason, now).run();
      if (f.meta.changes) await env.DB.prepare('UPDATE mods SET flags = flags + 1 WHERE id = ?').bind(id).run();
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
    row.published ? env.DB.prepare(`UPDATE mods SET status = 'removed', description = NULL, link = NULL, note = NULL, next = NULL, shot_v = NULL,
        events = 0, votes = 0, stars_sum = 0, flags = 0, updated = ? WHERE id = ?`).bind(now, row.id)
      : env.DB.prepare('DELETE FROM mods WHERE id = ?').bind(row.id),
    ...goneStmts(env, row.id, ['mod_shots', 'mod_votes', 'mod_flags'])]);
  if (row.published) await modsChanged(env, now);
}

/** A mod's preview: published ones for everyone (kept by browsers: its address has its version), any for the admin. */
async function shotResponse(env, id, { err, any = false, waiting = 0 }) {
  const r = await env.DB.prepare(`SELECT s.type, s.data, m.status FROM mod_shots s JOIN mods m ON m.id = s.mod_id
    WHERE s.mod_id = ? AND s.waiting = ?`).bind(id, waiting).first();
  if (!r || (!any && r.status !== 'published')) return err('no such mod', 404);
  return new Response(bytesOf(r.data), { headers: { 'Content-Type': r.type, 'X-Content-Type-Options': 'nosniff',
    'Cache-Control': any ? 'no-store' : 'public, max-age=31536000, immutable', 'Access-Control-Allow-Origin': '*' } });
}

async function adminMods(req, env, path, url, now, { json, err }) {
  const post = req.method === 'POST';
  if (path === '/api/admin/mods' && !post) {
    const which = url.searchParams.get('status') || 'pending';
    const where = which === 'all' ? '1' : which === 'flagged' ? "m.flags > 0 AND m.status = 'published'"
      : which === 'pending' ? "(m.status = 'pending' OR m.next IS NOT NULL)" : STATUSES.includes(which) ? 'm.status = ?1' : null;
    if (!where) return err('status: pending, published, rejected, hidden, removed, flagged or all');
    const { results } = await env.DB.prepare(`SELECT ${COLS} FROM mods m LEFT JOIN players p ON p.steam_id = m.steam_id
      WHERE ${where} ORDER BY m.updated ${which === 'pending' ? 'ASC' : 'DESC'} LIMIT 200`).bind(...(where.includes('?1') ? [which] : [])).all();
    const [flags, routes] = await env.DB.batch([
      env.DB.prepare('SELECT mod_id, reason, COUNT(*) AS n FROM mod_flags GROUP BY mod_id, reason'),
      env.DB.prepare(`SELECT r.stage_id FROM json_each(?) j JOIN routes r ON r.stage_id = j.value`)
        .bind(JSON.stringify(results.flatMap((r) => (parse(r.stages, []) || []).map((s) => s.stageId)))),
    ]);
    const routed = new Set(routes.results.map((r) => String(r.stage_id).toLowerCase()));
    return json({ build: GAME_BUILD, mods: results.map((r) => { const n = parse(r.next); return { ...modOut(r, url.origin, null, routed),
      status: r.status, note: r.note || '', events: !!r.events, flags: r.flags,
      reasons: Object.fromEntries(flags.results.filter((f) => f.mod_id === r.id).map((f) => [f.reason, f.n])),
      shot: `/api/admin/mods/${r.id}/shot`,
      // (the version waiting: what changes, field by field)
      next: n && { ...n, direct: !!fileUrl(n.link), shot: `/api/admin/mods/${r.id}/shot?waiting=1` } }; }) });
  }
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
    await env.DB.batch([env.DB.prepare('UPDATE mods SET next = NULL, note = ? WHERE id = ?').bind(note, id),
      env.DB.prepare('DELETE FROM mod_shots WHERE mod_id = ? AND waiting = 1').bind(id), tell(`${next.version} was not published: ${row.version} stays`)]);
    return json({ id, status: 'published', told: true });
  }
  const to = { publish: 'published', reject: 'rejected', hide: 'hidden', clear: row.status, set: row.status }[action];
  if (!to) return err('status: the action is publish, reject, hide, clear, set, unreview or delete');

  // what goes up: the version waiting, or the one there; `set`'s (or publish's) own changes over it
  const base = { ...fieldsOf(row), ...(action === 'publish' && next ? next : {}) };
  const own = ['title', 'author', 'version', 'build', 'location', 'surface', 'description', 'link', 'stages', 'car'].filter((k) => b[k] !== undefined);
  let v = base;
  if (own.length || action === 'publish') {
    const c = checkMod({ ...base, ...Object.fromEntries(own.map((k) => [k, b[k]])), file: { name: base.file_name, size: base.file_size, sha256: base.sha256 } });
    if (c.error) return err(c.error);
    v = c.value;
    const clash = to === 'published' && await taken(env, v, id);
    if (clash && clash.error) return err(clash.error, 409);
    if (row.car && v.title !== row.title) return err('status: a car keeps its name, its events know it by it', 422);
  }
  // (a car in events: the admin's word, given back when its file changes)
  const events = v.kind === 'car' && v.car ? (b.events !== undefined ? !!b.events : !!row.events && v.sha256 === row.sha256) : false;
  if (b.events && !events) return err('status: only a car with its id, class and telemetry name can be cleared for events', 422);
  const newShot = action === 'publish' && next && await env.DB.prepare('SELECT created FROM mod_shots WHERE mod_id = ? AND waiting = 1').bind(id).first();
  const clean = action === 'clear' || action === 'publish';
  const updated = action === 'publish' && next && to === row.status;
  const told = updated || (to !== row.status && !!SAID[to]);
  await env.DB.batch([
    env.DB.prepare(`UPDATE mods SET ${FIELDS.map((f) => `${f} = ?`).join(', ')}, events = ?, status = ?, note = CASE WHEN ? THEN ? ELSE note END,
      next = ${action === 'publish' ? 'NULL' : 'next'}, updated = ?, published = COALESCE(published, CASE WHEN ? = 'published' THEN ? END),
      flags = CASE WHEN ? THEN 0 ELSE flags END, shot_v = COALESCE(?, shot_v) WHERE id = ?`)
      .bind(...stored(v), events ? 1 : 0, to, b.note !== undefined || action === 'publish' ? 1 : 0, note, action === 'clear' ? row.updated : now, to, now,
        clean ? 1 : 0, newShot ? newShot.created.toString(36) : null, id),
    ...(clean ? goneStmts(env, id, ['mod_flags']) : []),
    ...(newShot ? [env.DB.prepare('DELETE FROM mod_shots WHERE mod_id = ? AND waiting = 0').bind(id),
      env.DB.prepare('UPDATE mod_shots SET waiting = 0 WHERE mod_id = ?').bind(id)] : []),
    ...(told ? [tell(updated ? `${v.version} is published` : SAID[to])] : []),
  ]);
  await modsChanged(env, now);
  return json({ id, status: to, told, events });
}
