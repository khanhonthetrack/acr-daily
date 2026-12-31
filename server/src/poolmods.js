// The stages and cars that are in the pool though ACR Daily doesn't install them (the user, 26 Dec 2026, on ACR Launcher,
// github.com/VictorLab75/AssettoCorsaRally-Launcher: "any tracks and cars there should be compatible with acr daily and
// automatically added to the pool"). docs/acr-launcher.md has the whole picture; this is the site's side of it.
//
// A stage is a stage whichever tool put it in the game: what an event needs of it is its id in the game, its name in the
// telemetry and its route, never its file. So the pool has two kinds of rows here (table pool_mods), beside the catalogue's own
// tracks (src/community.js) and the mods drivers share (src/mods.js):
//
//   acrlauncher  ACR Launcher's mod library: its list is public (catalog/mods.json) and read every hour (syncLibrary). A new
//                stage or car there is in the app's DOWNLOADS at the next look, marked as ACR Launcher's: that installs it,
//                updates it and takes it out, ACR Daily never downloads it. Its stages' and cars' ids are read from the
//                package's own index, a few hundred KB of it (packageIds).
//   found        anything else drivers have in their game: put in by hand, or their maker's supporters' only. The app tells the
//                site of a clean run on or in it (poolRun). That is a note for the admin and nothing more: nobody could get it, so it
//                is shown nowhere (the user, 27 Dec 2026, on a Ford Focus that was suddenly there: "they have to both UPLOAD IT and
//                then drive it. Whats the point of showing the mod if you cant download it?"). It is on the site once its maker
//                shares it (src/mods.js), or the admin lists it with a page where it can be got (gettable).
//
// Each stage is drivable online once it has a route: the first clean run on it, whoever's (src/index.js contributeRoute, as for
// the game's own new stages; one read from the files shows on its card, but its name there is a guess, so no event has it before
// that run: src/modset.js guessed); a car once a run has said its name in the telemetry. As every mod they are for community time
// trials and for what organizers make, never for the dailies, ranked, CAREER or the site's championships (src/leagues.js "The
// pool"): so nothing that ranks or pays ever needs a mod, bought or not.
//
// Members only (`access`: the user, 26 Dec 2026, "the issue of exclusive access for premium patreon members"): some makers give
// a stage to their supporters first, or only. ACR Daily has no way in: it never hosts, links to or unlocks such a file. Whoever
// has it in their game drives it online with the others who have it; everyone else sees what it is, whose, and its maker's page.
// The mark goes by itself when it comes to the public library.
//
//   POST /api/pool/run                {track, car, clockMs, points; stageId, pak, ids (the stages in that container); carId, carPak}
//                                     from the app -> {added, stage: {name, listed}, car: {name, listed}}
// Admin (Bearer ADMIN_KEY):
//   GET  /api/admin/poolmods          every row, with how many drivers have driven it
//   POST /api/admin/poolmods/sync     the library read now
//   POST /api/admin/poolmods/:ref     {action: list|hide|set|free, title, author, author_url, location, surface, access, stages:
//                                     [{stageId, name}], car: {telemetry}} (free: the sync's again)

import { CARS, carByName } from './cars.js';
import { COMMUNITY, GIVEN, given, itemOfCar, POOL_WORDS } from './community.js';
import { text } from './leagues.js';
import { modsChanged, OWN_STAGES, placeOf, sameRoad, SURFACES } from './mods.js';
import { liveMods, MOD_CLASS, modCar, modOfStage, MODS_APP, stageLike } from './modset.js';
import { routeInfo } from './validate.js';
import { badWord } from './wordfilter.js';
import { learn, learned, packedFiles } from './modprints.js';
import { launcherState, watchLauncher } from './launcherwatch.js';
import { zipEntries, zipFile } from './zipremote.js';

const REPO = 'VictorLab75/AssettoCorsaRally-Launcher';
export const LAUNCHER = { name: 'ACR Launcher', page: `https://github.com/${REPO}`, get: `https://github.com/${REPO}/releases/latest`,
  library: `https://raw.githubusercontent.com/${REPO}/main/catalog/mods.json` };
/** The library's own pictures and descriptions on our cards, as VictorLab75 has them, with their name. ACR Launcher's licence keeps both to
 *  itself: `shown` stands on their yes (docs/acr-launcher.md "What VictorLab75 said"). false: none is shown at once, and none is
 *  kept from the next reading on. */
export const THEIRS = { shown: true };
const MAX = { library: 2e6, mods: 500, stages: 60, runsPerDay: 60 };

const low = (s) => String(s == null ? '' : s).toLowerCase();
const parse = (s, or) => { try { return s ? JSON.parse(s) : or; } catch { return or; } };
const REF_RE = /^[a-z0-9][a-z0-9-]{1,79}$/, ID_RE = /^[A-Za-z][A-Za-z0-9_]{2,59}$/, PAK_RE = /^[A-Za-z0-9][A-Za-z0-9 ._()+-]{0,119}$/;
const https = (u) => { try { const x = new URL(String(u)); return x.protocol === 'https:' && !x.username && x.hostname.includes('.') ? x.href.slice(0, 300) : null; } catch { return null; } };
const place = (s) => text(s, 30).replace(/[·()<>]/g, '').trim();

const GIVEN_APP = '0.2.38';                              // (the first app that takes ours out for ACR Launcher's: `was`)
export const poolId = (ref) => `pool-${ref}`;
const COLS = ['ref', 'source', 'kind', 'title', 'author', 'author_url', 'version', 'sha256', 'location', 'surface', 'paks', 'stages', 'car', 'image', 'about', 'access', 'roads', 'held', 'status', 'looked', 'created', 'updated'];
const LISTS = { paks: [], stages: [], car: null, roads: null, held: [] };
const rowOf = (r) => ({ ...r, ...Object.fromEntries(Object.entries(LISTS).map(([k, or]) => [k, parse(r[k], or) || or])) });
const stored = (r) => COLS.map((k) => (k in LISTS ? (r[k] == null ? null : JSON.stringify(r[k])) : r[k] == null ? null : r[k]));
const putStmt = (env, r) => env.DB.prepare(`INSERT INTO pool_mods (${COLS.join(', ')}) VALUES (${COLS.map(() => '?').join(', ')})
  ON CONFLICT (ref) DO UPDATE SET ${COLS.slice(1).map((k) => `${k} = excluded.${k}`).join(', ')}`).bind(...stored(r));

/** Every row (a database without the table yet: none). */
export async function poolRows(env) {
  try {
    return (await env.DB.prepare('SELECT * FROM pool_mods ORDER BY created, ref').all()).results.map(rowOf);
  } catch (e) {
    if (/no such table/i.test(String(e && e.message))) return [];
    throw e;
  }
}

/** The mods' cars whose name in the game's telemetry is known, the waiting ones too: [{id, name, telemetry}]. A replay says that name
 *  alone, and WATCH needs the id (issue #244). Beside /api/cars, never in it: that one is the game's own cars, for every app and page. */
export async function modCarNames(env) {
  const out = new Map();
  for (const r of await poolRows(env)) if (ready(r.car) && r.status !== 'hidden' && !out.has(low(r.car.id)))
    out.set(low(r.car.id), { id: r.car.id, name: r.car.name || r.title, telemetry: r.car.telemetry });
  return [...out.values()];
}

// ------------------------------------------------------------------ as the catalogue and the events have them (src/modset.js)

/** A car events can have: its id and its name in a run are known. */
const ready = (car) => !!(car && car.id && car.telemetry);
/** The row, its car named for events the first time it can be in one. That name stays for good, whatever its card says later (events
 *  know their car by it), and is no other car's: not one of the game's own, not another mod's. */
function carNamed(r, rows) {
  if (r.kind !== 'car' || !ready(r.car) || r.car.name) return r;
  const own = (n) => CARS.some((c) => [c.name, c.id, c.telemetry, ...(c.aliases || [])].some((x) => low(x) === low(n)));
  const taken = (n) => own(n) || rows.some((x) => x.ref !== r.ref && x.car && low(x.car.name) === low(n)) || (modCar(n) && low(modCar(n).id) !== low(r.car.id));
  const name = [r.title, ...['mod', r.ref].map((x) => `${r.title.slice(0, 50)} (${x})`)].find((n) => !taken(n));
  return { ...r, car: { ...r.car, name: name || r.ref } };
}

/** Whether players can get it anywhere: from ACR Launcher's library, from our own DOWNLOADS (a car we install), or at its maker's page. */
const gettable = (r) => r.source === 'acrlauncher' || !!(r.car && itemOfCar(r.car.id)) || !!r.author_url;

/** A row -> the catalogue's item. install 'launcher': the app only looks whether it is in the game (its stages' ids, a car's
 *  files: carFiles), and opens ACR Launcher for it. library: it is in that one's list; else its maker's page is all there is. */
export function poolItem(r) {
  const id = poolId(r.ref), lib = r.source === 'acrlauncher', theirs = lib && THEIRS.shown, car = r.car, paks = r.paks;
  const was = [...GIVEN].filter(([, ref]) => lib && ref === r.ref).map(([own]) => own);        // (ours before: the app takes that one out first)
  const ours = car && itemOfCar(car.id);                  // (one the app installs from DOWNLOADS: DRIVE asks for that)
  return {
    id, kind: r.kind, name: r.title, subtitle: [lib && LAUNCHER.name, r.location, r.surface && r.surface.toLowerCase()].filter(Boolean).join(' · ') || null,
    description: POOL_WORDS[r.access === 'members' ? 'members' : lib ? 'library' : 'found'],
    author: r.author, location: r.location || null, surface: r.surface || null, stages: r.stages, image: (theirs && r.image) || null, group: id, added: r.created || null, updated: r.updated || null, minApp: was.length ? GIVEN_APP : MODS_APP,
    ...(was.length ? { was } : {}),
    ...(theirs && r.about ? { about: r.about } : {}), ...(theirs && (r.image || r.about) ? { credits: POOL_WORDS.theirs } : {}),
    install: 'launcher', library: lib, ...(r.access === 'members' ? { members: true } : {}), version: r.version || null,
    page: lib ? LAUNCHER.get : r.author_url || null, support: r.author_url ? { name: r.author, url: r.author_url } : null, paks,
    // (a car is found in the game by its id, whatever its file is called there: another version, another folder)
    ...(r.kind === 'car' ? { cls: MOD_CLASS, ...(car && car.id ? { carId: car.id } : {}), carFiles: paks.flatMap((p) => ['pak', 'ucas', 'utoc'].map((x) => `${p}.${x}`)),
      ...(car && car.telemetry ? {} : { asks: true }) } : {}),                          // (its name in a run isn't known yet: the app sends one)
    mod: { live: r.status === 'listed', ...(r.roads ? { roads: r.roads } : {}), place: r.kind === 'track' ? placeOf(r.location || place(r.title)) : null,
      car: r.kind === 'car' && ready(car) && car.name ? { name: car.name, id: car.id, cls: MOD_CLASS, telemetry: car.telemetry, group: 'Mods',
        aliases: [], requires: ours ? ours.id : id, minApp: MODS_APP, events: r.status === 'listed', ...(r.access === 'members' ? { members: true } : {}) } : null },
  };
}
/** The rows as items beside the drivers' own mods (their items): a stage or a car someone shares there, or the catalogue has, is
 *  that one, once; one drivers have found that is in ACR Launcher's library too is the library's. Those that were never listed are nobody's yet, and those nobody could get aren't shown. */
export function poolItems(rows, others = []) {
  const live = others.filter((it) => it.mod.live), has = new Set(live.flatMap((it) => it.stages.map((s) => low(s.stageId))));
  const cars = new Set(live.map((it) => it.mod.car && low(it.mod.car.id)).filter(Boolean)), out = new Map();
  const first = (r) => (r.status !== 'listed' ? 2 : r.source === 'acrlauncher' ? 0 : 1);
  for (const r of [...rows].sort((a, b) => first(a) - first(b))) {
    const stages = r.stages.filter((s) => !has.has(low(s.stageId)) && !OWN_STAGES.has(low(s.stageId))), id = r.car && r.car.id ? low(r.car.id) : null;
    if (r.status === 'waiting' || (r.status === 'listed' && !gettable(r)) || (r.stages.length && !stages.length)) continue;
    // (a car that is another entry's now is on no list, but events made in it still know it by its name here)
    const now = id && cars.has(id) ? 'gone' : r.status;
    if (now === 'gone' && id && !r.car.name) continue;
    out.set(r.ref, poolItem({ ...r, stages, status: now }));
    if (now !== 'listed') continue;
    stages.forEach((s) => has.add(low(s.stageId)));
    if (id) cars.add(id);
  }
  return rows.map((r) => out.get(r.ref)).filter(Boolean);
}

// ------------------------------------------------------------------ ACR Launcher's library

const surfaceOf = (words) => {
  const is = [['Gravel', /gravel|dirt/], ['Tarmac', /tarmac|asphalt/], ['Snow', /\bsnow|\bice\b/]].filter(([, re]) => re.test(low(words))).map(([s]) => s);
  return is.length > 1 ? 'Mixed' : is[0] || null;
};
/** Whether the library says an entry is not for everyone: a field of its own for it (it has none yet), or nothing to download but a
 *  page where makers have supporters. */
const membersOnly = (m) => (m.members === true || /member|patreon|supporter|premium|early/i.test([m.access, m.tier].filter((x) => typeof x === 'string').join(' ')) ||
  (!(m.download && https(m.download.url)) && /^https:\/\/(www\.)?(patreon|ko-fi|buymeacoffee)\.com\//i.test(String(m.page || m.author_url))) ? 'members' : null);

/** An entry's picture: a file of the library's own beside its list, where it stays (we keep no copy); any other address, null. */
const pictureOf = (image) => (/^images\/[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.(jpe?g|png|webp)$/i.test(String(image || '')) ? new URL(image, LAUNCHER.library).href : null);

/** An entry of the library's list -> a row's fields, or null: a livery, or not one we can read. */
export function libraryRow(m) {
  const kind = m && { stage: 'track', car: 'car' }[m.kind], ref = String((m && m.id) || '');
  if (!kind || !REF_RE.test(ref)) return null;
  const whole = text(m.name, 80), cut = kind === 'track' ? whole.indexOf(' - ') : -1;
  if (whole.length < 2 || badWord(whole)) return null;
  const said = `${whole} ${text(m.description, 400)}`, d = m.download || {}, sha = low(d.sha256);
  // ("ACRLauncher exclusive": theirs)
  const author = text(m.author, 60);
  return { ref, source: 'acrlauncher', kind, title: (cut > 0 ? whole.slice(cut + 3) : kind === 'car' ? whole.replace(/ - /g, ' ') : whole).slice(0, 60),
    author: !author || /^acr ?launcher/i.test(author) ? LAUNCHER.name : author, author_url: https(m.author_url), version: text(m.version, 40) || null,
    sha256: /^[0-9a-f]{64}$/.test(sha) ? sha : null, location: kind === 'track' ? place(cut > 0 ? whole.slice(0, cut) : whole) || null : null,
    surface: kind === 'track' ? surfaceOf(said) : null, paks: (Array.isArray(m.paks) ? m.paks : []).map(String).filter((p) => PAK_RE.test(p)).slice(0, 20),
    access: membersOnly(m),
    image: THEIRS.shown ? pictureOf(m.image) : null, about: THEIRS.shown && !badWord(text(m.description, 300)) ? text(m.description, 300) || null : null, url: https(d.url), size: Math.round(+d.size) || 0 };
}

/** The catalogue's own item an entry is the very file of, or has the same containers as, or null. */
export function ownItem(r) {
  const paks = new Set(r.paks.map(low));
  return COMMUNITY.flatMap((c) => c.items).filter((it) => !given(it)).find((it) => {
    const p = it.package || {}, files = (p.files || []).map((f) => low(f.name).replace(/\.[a-z]+$/, ''));
    return (r.sha256 && p.zip && low(p.zip.sha256) === r.sha256) || files.some((f) => paks.has(f));
  }) || null;
}

/** What a package's containers name in the game: {stages: [ids], cars: [ids]} (their pace notes' names; the car's own data table
 *  folder), read from their index alone; files: each one's size and checksum, as the package's list has them (src/modprints.js). */
export async function packageIds(url, size, opts = {}) {
  const all = await zipEntries(url, size, opts), list = all.filter((e) => /\.utoc$/i.test(e.name) && e.size < 64 << 20).slice(0, 12);
  if (!list.length) throw new Error('no containers in it');
  const stages = new Map(), cars = new Map();
  for (const e of list) {
    const s = new TextDecoder('latin1').decode(await zipFile(url, e, opts));
    for (const m of s.matchAll(/DT_Pacenote([A-Za-z0-9_]{3,60})/g)) if (ID_RE.test(m[1])) stages.set(low(m[1]), m[1]);
    // (a car's own blueprint is BC_<its id>, beside other BC_ ones of its parts: its folder's name, in the same container, says which)
    for (const id of new Set([...s.matchAll(/\bBC_([A-Za-z0-9]{3,60})\.uasset/g)].map((m) => m[1]))) {
      if (ID_RE.test(id) && new RegExp(`(^|[^A-Za-z0-9])${id}[^A-Za-z0-9]`).test(s.replaceAll(`BC_${id}.uasset`, ''))) cars.set(low(id), id);
    }
  }
  return { stages: [...stages.values()].slice(0, MAX.stages), cars: [...cars.values()], files: packedFiles(all) };
}

/** Names for stages nobody has named yet, from their ids: what they all start with off, their direction in words.
 *  (RallyMikolajkiCut1Reverse -> 'Mikolajki 1 Reverse') */
export function stageName(id) {
  const reverse = /reverse$/i.test(id);
  const s = id.replace(/(Full)?(Forward|Reverse)$/i, '').replace(/^(Rally|Rs|Stage)(?=[A-Z])/i, '').replace(/_/g, ' ').replace(/Cut(?=\d)/g, ' ')
    .replace(/([a-z])([A-Z0-9])/g, '$1 $2').replace(/(\d)([A-Z])/g, '$1 $2').replace(/\s+/g, ' ').trim();
  return ((s || id) + (reverse ? ' Reverse' : '')).slice(0, 60);
}
const named = (ids, had) => ids.map((id) => stageLike(had, id) || { stageId: id, name: stageName(id) });

/** An entry of the library (libraryRow) put on the row it has (or null) -> the row as it should be: what the admin set stays, and what a
 *  package's index said. ids: that, read just now. */
function merged(x, old, now, ids = null) {
  const { url, size, ...m } = x, held = old ? old.held : [], r = { ...(old || { stages: [], car: null, held: [], looked: null, created: now }), ...m };
  for (const k of held) if (k !== 'car' && k !== 'stages') r[k] = old[k];
  // (a place or a surface it says no more of: what was known stays)
  if (old) for (const k of ['surface', 'location']) if (!r[k]) r[k] = old[k];
  if (x.kind === 'car' && !r.car) r.car = { id: null, telemetry: null };
  r.status = old && old.status === 'hidden' ? 'hidden' : 'listed';
  // (another version of a stage: its road may be another one now, so drivers' runs are asked for again: newRoad)
  if (x.kind === 'track' && old && old.sha256 && x.sha256 && old.sha256 !== x.sha256) r.roads = { since: now, done: [] };
  if (ids) {
    if (x.kind === 'track' && ids.stages.length) r.stages = named(ids.stages.filter((id) => !OWN_STAGES.has(low(id))), r.stages);
    const id = ids.cars.find((c) => !CARS.some((o) => low(o.id) === low(c)));
    // (another id: another car, its name in the telemetry to be learned again)
    if (x.kind === 'car' && id) r.car = low(id) === low(r.car.id) ? { ...r.car, id } : { id, telemetry: null };
    r.looked = x.sha256;
  }
  return r;
}
/** The same mod, found in drivers' games before the library had it: what they said of a car goes with it (its events know it by its name),
 *  and one the admin hid stays hidden. */
function foundBefore(r, had) {
  const f = had.find((o) => o.source === 'found' && o.status !== 'gone' && o.kind === r.kind &&
    (r.kind === 'car' ? !!(r.car.id && o.car && low(o.car.id) === low(r.car.id)) : o.stages.length > 0 && o.stages.every((s) => stageLike(r.stages, s.stageId))));
  if (!f) return [r, null];
  const car = r.kind === 'car' && !r.car.telemetry && f.car.telemetry ? { ...r.car, telemetry: f.car.telemetry, ...(f.car.name ? { name: f.car.name } : {}) } : r.car;
  return [{ ...r, car, status: f.status === 'hidden' ? 'hidden' : r.status }, { ...f, status: 'gone' }];
}

/** The list's own version that is read here, and the kinds of mods known (docs/acr-launcher.md "When ACR Launcher changes"). */
const LIST_VERSION = 1, KINDS = ['stage', 'car', 'livery'], STATE = 'state:acrlauncher';

/** How the hourly reading goes, for the admin's page (the user, 26 Dec 2026: "What happens if the launcher updates?"): {ok: when it last worked,
 *  since: from when it hasn't, error, other: kinds of mods in the list that nothing here knows}. In the table of kept copies: losing it costs nothing (src/cache.js). */
export async function libraryState(env) {
  const r = await env.DB.prepare('SELECT body FROM cache WHERE key = ?').bind(STATE).first();
  return parse(r && r.body, {});
}
async function keepState(env, now, r) {
  const was = await libraryState(env), to = r.error ? { ok: was.ok || null, since: was.since || now, error: r.error, other: was.other || [] } : { ok: now, since: null, error: null, other: r.other || [], ...(r.newer ? { newer: r.newer } : {}) };
  await env.DB.prepare('INSERT INTO cache (key, body, expires) VALUES (?, ?, ?) ON CONFLICT (key) DO UPDATE SET body = excluded.body, expires = excluded.expires')
    .bind(STATE, JSON.stringify(to), now + 90 * 86400000).run();
}
/** The library read (readLibrary), and how that went kept. */
export async function syncLibrary(env, now = Date.now(), opts = {}) {
  const r = await readLibrary(env, now, opts).catch((e) => ({ error: `the library's list: ${(e && e.message) || e}` }));
  await keepState(env, now, r).catch((e) => console.error('ACR Launcher library state', e));
  return r;
}

/** The library read and the pool put right by it. Nothing is changed when its list can't be read or is empty, or is of a version not known here
 *  whose entries don't say what they did (what is in the pool stays). -> {listed, added, changed,
 *  gone, read, errors} (noFiles: the ones whose list of files couldn't be read) or {error}. One new package's index is read at a time (reads), 10 to 50 ms of work: more than the free plan's 10 ms,
 *  so a run may be cut short by it. That one is marked before ('tried <sha256>') and not read again until the admin asks (force); a
 *  driver's run on its stage or in its car says the same (poolRun). One that couldn't be got ('failed <sha256> <when>') waits its turn
 *  behind the others, so it never keeps them out. */
async function readLibrary(env, now, { get = fetch, reads = 1, force = false } = {}) {
  let list, version;
  try {
    const r = await get(LAUNCHER.library, { headers: { 'User-Agent': 'ACR-Daily' }, signal: AbortSignal.timeout(15000), cf: { cacheTtl: 300 } });
    if (!r.ok) return { error: `the library's list: ${r.status}` };
    const s = await r.text();
    if (s.length > MAX.library) return { error: "the library's list is too big" };
    ({ mods: list, version } = JSON.parse(s));
  } catch (e) {
    return { error: `the library's list: ${(e && e.message) || e}` };
  }
  const rows = (Array.isArray(list) ? list : []).slice(0, MAX.mods).map(libraryRow).filter((x, i, all) => x && all.findIndex((y) => y && y.ref === x.ref) === i);
  if (!rows.length) return { error: "the library's list has no stages or cars in it" };
  // (a list of another version goes on being read by itself while every stage and car in it still says all it did: only what is no longer
  // in it is left alone then)
  const newer = version !== undefined && version !== LIST_VERSION;
  if (newer && !(list.filter((m) => m && ['stage', 'car'].includes(m.kind)).every((m) => { const x = libraryRow(m); return x && x.url && x.sha256 && x.size && x.paks.length; }))) {
    return { error: `the library's list is of version ${text(version, 10)} and says things another way: only ${LIST_VERSION} is known here (poolmods.js)` };
  }
  const out = { listed: 0, added: [], changed: [], gone: [], read: [], errors: [] };
  const other = [...new Set(list.map((m) => text(m && m.kind, 30)).filter((k) => k && !KINDS.includes(k)))].slice(0, 10);
  if (other.length) out.other = other;
  if (newer) out.newer = text(version, 10);
  // the packages first: they take seconds, and the admin or a driver's run may change a row meanwhile, so the rows are read again after them
  const mine = (all, x) => all.find((r) => r.ref === x.ref && r.source === 'acrlauncher'), before = await poolRows(env), ids = new Map();
  const known = rows.filter((x) => !ownItem(x) && !(!mine(before, x) && before.some((r) => r.ref === x.ref)));       // (the catalogue's own: with an INSTALL of its own there)
  const failed = (x) => { const m = /^failed ([0-9a-f]{64}) (\d+)$/.exec((mine(before, x) || {}).looked || ''); return m && m[1] === x.sha256 ? +m[2] : 0; };
  const due = known.filter((x) => { const o = mine(before, x) || {}; return x.url && x.size && x.sha256 && o.status !== 'hidden' && o.looked !== x.sha256 && (force || o.looked !== `tried ${x.sha256}`); })
    .sort((a, b) => failed(a) - failed(b)).slice(0, reads);
  for (const x of due) {
    try {
      await putStmt(env, { ...merged(x, mine(before, x), now), looked: `tried ${x.sha256}`, updated: now }).run();
      ids.set(x.ref, await packageIds(x.url, x.size, { get }));
      out.read.push(x.ref);
    } catch (e) {
      ids.set(x.ref, null);
      out.errors.push(`${x.ref}: ${(e && e.message) || e}`);
    }
  }
  // (and what each version's files are, to tell the drivers' by: with its ids, or by a look at its list alone, a few KB;
  // another one each hour, so that one that can't be got never keeps the others out)
  const told = await learned(env), left = told ? known.filter((x) => x.url && x.size && x.sha256 && !told.has(`${poolId(x.ref)} ${x.sha256}`)) : [];
  const turn = Math.floor(now / 3600000) % Math.max(1, left.length), list1 = left.slice(turn).concat(left.slice(0, turn)).filter((x) => !ids.has(x.ref)).slice(0, reads);
  for (const x of left.filter((x) => ids.get(x.ref)).concat(list1)) {
    try {
      const got = (ids.get(x.ref) || {}).files || packedFiles(await zipEntries(x.url, x.size, { get }));
      await learn(env, { item: poolId(x.ref), sha256: x.sha256, version: x.version }, got, now);
    } catch { out.noFiles = [...(out.noFiles || []), x.ref]; }
  }
  const had = await poolRows(env), stmts = [], differs = (a, b, but) => COLS.some((k) => !but.includes(k) && JSON.stringify(a[k] ?? null) !== JSON.stringify(b[k] ?? null));
  for (const x of known) {
    const old = mine(had, x), was = mine(before, x);
    let r = merged(x, old, now, ids.get(x.ref)), gone = null;
    if (ids.has(x.ref) && !ids.get(x.ref)) r.looked = `failed ${x.sha256} ${now}`;
    if (!was || ids.get(x.ref)) [r, gone] = foundBefore(r, had);
    r = carNamed(r, had.filter((o) => o !== gone));
    if (gone) stmts.push(putStmt(env, { ...gone, updated: now }));
    if (r.status === 'listed') out.listed += 1;
    if (!old || differs(old, r, ['updated'])) stmts.push(putStmt(env, { ...r, updated: now }));
    if (!was) out.added.push(x.ref);
    else if (differs(was, r, ['updated', 'looked'])) out.changed.push(x.ref);
  }
  for (const r of newer ? [] : had) {                     // (off the library: off the pool; its events keep their names)
    if (r.source !== 'acrlauncher' || r.status !== 'listed' || rows.some((x) => x.ref === r.ref)) continue;
    stmts.push(env.DB.prepare("UPDATE pool_mods SET status = 'gone', updated = ? WHERE ref = ?").bind(now, r.ref));
    out.gone.push(r.ref);
  }
  if (stmts.length) await env.DB.batch(stmts);
  if (out.added.length || out.changed.length || out.gone.length) await modsChanged(env, now);
  return out;
}

// ------------------------------------------------------------------ what drivers have in their games

/** The stage of a pool item, as contributeRoute asks: its id as its card has it when it is one of these (listed), else null. (The
 *  names of a package's pace notes, which the ids are read from, may spell it another way than a driver's save: modset stageLike.) */
export function poolStageId(id) {
  const s = modOfStage(id, true);
  if (s) return s.item.install === 'launcher' ? s.stageId : null;
  for (const it of liveMods()) { const x = it.install === 'launcher' && stageLike(it.stages, id); if (x) return x.stageId; }
  return null;
}

/** How long after a new version drivers' runs are asked for, and how many of them must have driven the same new road. */
const ROAD_DAYS = 60, ROAD_DRIVERS = 2;
/** Is a stage's road asked of drivers again (its mod has had a new version)? The apps then send their first clean run on it, as on a stage
 *  whose route is only an estimate (src/index.js listRoutes). */
export function roadAsked(stageId, now = Date.now()) {
  const s = modOfStage(stageId, true), r = s && s.item.library && s.item.mod.roads;
  return !!r && now - r.since < ROAD_DAYS * 86400000 && !r.done.includes(low(s.stageId));
}
/** A clean run on such a stage (index.js contributeRoute): on the road the site has, nothing changes (an older version is still in many games,
 *  so one doesn't settle it). Off it, it is kept, and once ROAD_DRIVERS drivers have driven the same new one, that is the stage's road:
 *  by itself, where before an admin had to set it. follows: index.js followsRoute. -> {changed, drivers}, or null (no route yet). */
export async function newRoad(env, me, now, b, stageId, follows) {
  const id = low(stageId), route = await env.DB.prepare('SELECT track, points FROM routes WHERE lower(stage_id) = ?').bind(id).first();
  if (!route) return null;
  if (!follows(b.points, parse(route.points, [[0, 0]]))) return { changed: false, drivers: 0 };
  const row = (await poolRows(env)).find((r) => r.source === 'acrlauncher' && r.roads && r.stages.some((s) => low(s.stageId) === id));
  if (!row) return null;
  const pts = b.points.map((p) => [p[0], p[1]]), length = routeInfo(b.points).length, key = `road:${id}`;
  await stmtRun(env, { key, id: stageId, name: text(b.track, 60), pak: row.paks[0] || row.ref, ids: [], points: JSON.stringify(pts), length }, me, now).run();
  const { results } = await env.DB.prepare(`SELECT r.points FROM pool_runs r JOIN players p ON p.steam_id = r.steam_id
    WHERE r.key = ? AND r.steam_id <> ? AND r.created >= ? AND COALESCE(p.banned, 0) = 0`).bind(key, me.steam_id, row.roads.since).all();
  const drivers = 1 + results.filter((r) => { const o = parse(r.points, []); return o.length > 1 && !follows(pts, o) && !follows(o, pts); }).length;
  if (drivers < ROAD_DRIVERS) return { changed: false, drivers };
  await env.DB.batch([env.DB.prepare('UPDATE routes SET points = ?, length = ?, updated = ?, contributed_by = ? WHERE track = ?').bind(JSON.stringify(pts), length, now, me.steam_id, route.track),
    putStmt(env, { ...row, roads: { ...row.roads, done: [...row.roads.done, id] }, updated: now }), env.DB.prepare('DELETE FROM pool_runs WHERE key = ?').bind(key)]);
  await modsChanged(env, now);
  return { changed: true, drivers, track: route.track, length };
}

const slug = (pak) => 'x-' + (low(pak).replace(/_\d*_?p$|_p$/, '').replace(/^z+_|^pakchunk\d+[-_]?/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 70) || 'mod');
const freeRef = (rows, ref) => { let k = ref, n = 1; while (rows.some((r) => r.ref === k)) k = `${ref}-${++n}`; return k; };
const withPak = (r, pak) => (r.paks.some((p) => low(p) === low(pak)) ? r.paks : r.paks.concat(pak).slice(-20));
/** Two stored runs that say the same of a stage: its name in the telemetry and its road. */
const agree = (a, b) => a.name === b.name && sameRoad(parse(a.points, [[0, 0]]), parse(b.points, [[0, 0]]), a.length, b.length);
/** The run of a stage most drivers agree with, the latest of those (runs: in the order they came). */
function roadOf(runs) {
  const last = runs.slice(-15), n = (x) => last.filter((y) => y === x || agree(x, y)).length;
  return last.map((x) => [x, n(x)]).reduce((a, b) => (b[1] >= a[1] ? b : a))[0];
}
const titleOf = (pak) => stageName(pak.replace(/_\d*_?P$/, '').replace(/^z+_|^pakchunk\d+[-_]?/gi, '').replace(/[^A-Za-z0-9]+/g, '_')) || pak;
const stmtRun = (env, x, me, now) => env.DB.prepare(`INSERT INTO pool_runs (key, steam_id, id, name, pak, ids, points, length, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
  ON CONFLICT (key, steam_id) DO UPDATE SET id = excluded.id, name = excluded.name, pak = excluded.pak, ids = excluded.ids, points = excluded.points,
    length = excluded.length, created = excluded.created`).bind(x.key, me.steam_id, x.id, x.name, x.pak, JSON.stringify(x.ids), x.points || null, x.length || null, now);

/** A driver's clean run on a stage or in a car the site doesn't know all of (the app sends no others). */
export async function poolRun(req, env, me, now, { json, err, check }) {
  const b = await req.json().catch(() => null) || {};
  const track = String(b.track || '').trim(), bad = check({ ...b, track, stageId: null });
  if (bad) return err(`that run does not count: ${bad}`, 422);
  const day = await env.DB.prepare('SELECT COUNT(*) AS n FROM pool_runs WHERE steam_id = ? AND created > ?').bind(me.steam_id, now - 86400000).first();
  if (day.n >= MAX.runsPerDay) return json({ added: false, reason: 'enough for today' });
  const stage = await stageRun(env, me, now, b, track, await poolRows(env)), car = await carRun(env, me, now, b, await poolRows(env));
  if ((stage && stage.listed) || (car && car.listed)) await modsChanged(env, now);
  // (what isn't on the site isn't spoken of in the app either)
  return json({ added: !!(stage || car), ...(stage && stage.listed ? { stage } : {}), ...(car && car.listed ? { car } : {}) });
}

/** The run's stage, when it is in no list: -> {name, listed} or null (nothing to learn from it). */
async function stageRun(env, me, now, b, track, rows) {
  const id = ID_RE.test(b.stageId) ? b.stageId : null, pak = PAK_RE.test(b.pak) ? b.pak : null;
  if (!id || !pak || OWN_STAGES.has(low(id)) || modOfStage(id) || poolStageId(id)) return null;
  const ids = [...new Set([id, ...(Array.isArray(b.ids) ? b.ids : []).filter((x) => ID_RE.test(x) && !OWN_STAGES.has(low(x)) && !modOfStage(x))])].slice(0, MAX.stages);
  const info = routeInfo(b.points), x = { key: `stage:${low(id)}`, id, name: track, pak, ids, points: JSON.stringify(b.points.map((p) => [p[0], p[1]])), length: info.length };
  await stmtRun(env, x, me, now).run();
  const says = { name: track, listed: false };
  // its mod: one in the pool by its container, or found before under another version's name of it; else a new one
  const tracks = rows.filter((r) => r.kind === 'track'), row = tracks.find((r) => r.paks.some((p) => low(p) === low(pak))) || tracks.find((r) => r.source === 'found' && r.ref === slug(pak)) ||
    { ref: freeRef(rows, slug(pak)), source: 'found', kind: 'track', title: titleOf(pak), author: 'its maker', location: null, surface: null, paks: [], stages: [], car: null, held: [], status: 'waiting', created: now };
  if (row.status === 'hidden' || row.status === 'gone') return says;
  const taken = await env.DB.prepare('SELECT stage_id FROM routes WHERE track = ?').bind(track).first();
  // (only a stage of a mod that is in already joins by itself; not with a bad word in its name, or one another stage's route has)
  const listed = row.status === 'listed', enough = listed && gettable(row) && !me.banned && !taken && ![row.title, track, ...ids.map(stageName)].some(badWord);
  const stages = row.stages.concat((listed ? [id] : ids).filter((i) => !row.stages.some((s) => low(s.stageId) === low(i))).map((i) => ({ stageId: i, name: stageName(i) })));
  const to = { ...row, paks: withPak(row, pak), stages: enough || !listed ? stages.slice(0, MAX.stages) : row.stages, status: row.status, updated: now };
  await env.DB.batch([...(enough || !listed ? [putStmt(env, to)] : []), ...(enough ? [env.DB.prepare(`INSERT OR IGNORE INTO routes (track, points, length, updated, stage_id, contributed_by)
    SELECT ?1, ?2, ?3, ?4, ?5, ?6 WHERE NOT EXISTS (SELECT 1 FROM routes WHERE lower(stage_id) = lower(?5))`).bind(track, x.points, info.length, now, id, me.steam_id)] : [])]);
  return { ...says, listed: enough };
}

/** The run's car, when it is a mod whose name in the telemetry isn't known -> {name, listed} or null. */
async function carRun(env, me, now, b, rows) {
  const id = ID_RE.test(b.carId) ? b.carId : null, name = text(b.car, 80), pak = PAK_RE.test(b.carPak) ? b.carPak : null, is = (c) => !!(c && low(c.id) === low(id));
  if (!id || !name || !pak || CARS.some(is) || liveMods().some((it) => is(it.mod.car))) return null;
  // (a driver's mod that is up without a run of its sender's, src/mods.js: this run says what the game calls it, and it is in the pool)
  const own = b.carMod ? liveMods().find((it) => it.id === b.carMod && it.kind === 'car' && it.asks && it.install !== 'launcher') : null;
  const cars = rows.filter((r) => r.kind === 'car');
  const of = cars.find((r) => is(r.car)) || cars.find((r) => !(r.car && r.car.id) && (r.paks.some((p) => low(p) === low(pak)) || (r.source === 'found' && r.ref === slug(pak))));
  if (!own && of && (of.status === 'hidden' || (of.car && of.car.telemetry))) return null;
  await stmtRun(env, { key: `car:${low(id)}`, id, name, pak, ids: [] }, me, now).run();
  // (a mod made from one of the game's own cars may keep its name: that only when two drivers say so)
  const { n } = await env.DB.prepare(`SELECT COUNT(*) AS n FROM pool_runs r JOIN players p ON p.steam_id = r.steam_id
    WHERE r.key = ? AND r.name = ? AND COALESCE(p.banned, 0) = 0`).bind(`car:${low(id)}`, name).first();
  if (own) {
    if (carByName(name) && n < 2) return { name: own.name, listed: false };
    const r = await env.DB.prepare(`UPDATE mods SET car = ?, events = 1 WHERE id = ? AND kind = 'car' AND status = 'published'
      AND (car IS NULL OR json_extract(car, '$.id') IS NULL)`).bind(JSON.stringify({ id, telemetry: name }), own.mod.id).run();
    return { name: own.name, listed: !!r.meta.changes };
  }
  const row = of || { ref: freeRef(rows, slug(pak)), source: 'found', kind: 'car', title: titleOf(id), author: 'its maker', location: null, surface: null, paks: [], stages: [], car: null, held: [], status: 'waiting', created: now };
  if ((carByName(name) && n < 2) || badWord(row.title)) return { name, listed: false };
  const car = { ...(row.car || {}), id, telemetry: name };
  // (named for events once it is listed: until then the admin may still put its name right)
  const to = { ...row, paks: withPak(row, pak), car, updated: now };
  await putStmt(env, row.status === 'listed' ? carNamed(to, rows) : to).run();
  return { name, listed: row.status === 'listed' };
}

// ------------------------------------------------------------------ the admin's

export async function poolAdmin(req, env, path, now, { json, err }, opts = {}) {
  if (path === '/api/admin/poolmods' && req.method === 'GET') {
    const [rows, runs] = [await poolRows(env), (await env.DB.prepare('SELECT key, pak, id, name, COUNT(*) AS drivers FROM pool_runs GROUP BY key, name').all()).results];
    const ids = rows.flatMap((r) => r.stages.map((s) => s.stageId));
    const routes = (await env.DB.prepare('SELECT stage_id, track, length, contributed_by FROM routes WHERE lower(stage_id) IN (SELECT lower(value) FROM json_each(?))').bind(JSON.stringify(ids)).all()).results;
    return json({ library: await libraryState(env), launcher: await launcherState(env), mods: rows.map((r) => ({ ...r, item: poolId(r.ref),
      stages: r.stages.map((s) => { const x = routes.find((y) => low(y.stage_id) === low(s.stageId)); return { ...s, ...(x ? { track: x.track, lengthM: Math.round(x.length), driven: x.contributed_by !== 'game-files' } : {}) }; }),
      runs: runs.filter((x) => r.paks.some((p) => low(p) === low(x.pak))).map((x) => ({ id: x.id, name: x.name, drivers: x.drivers })) })) });
  }
  if (req.method !== 'POST') return err('not found', 404);
  if (path === '/api/admin/poolmods/sync') { await watchLauncher(env, now, opts); return json(await syncLibrary(env, now, { ...opts, force: true })); }
  const m = path.match(/^\/api\/admin\/poolmods\/([a-z0-9-]{2,80})$/), row = m && (await poolRows(env)).find((r) => r.ref === m[1]);
  if (!row) return err('no such mod', 404);
  const b = await req.json().catch(() => ({})) || {}, r = { ...row, held: [...row.held] };
  if (!['list', 'hide', 'set', 'free'].includes(b.action)) return err('status: the action is list, hide, set or free');
  const hold = (k, v) => { r[k] = v; if (!r.held.includes(k)) r.held.push(k); };
  if (b.title !== undefined) { const t = text(b.title, 60); if (t.length < 2) return err('status: a name of 2 to 60 characters'); hold('title', t); }
  if (b.author !== undefined) hold('author', text(b.author, 60) || 'its maker');
  if (b.author_url !== undefined) { const u = b.author_url ? https(b.author_url) : null; if (b.author_url && !u) return err('status: its page: an https:// address'); hold('author_url', u); }
  if (b.location !== undefined) hold('location', place(b.location) || null);
  if (b.surface !== undefined) { if (b.surface && !SURFACES.includes(b.surface)) return err(`status: the surface: ${SURFACES.join(', ')}`); hold('surface', b.surface || null); }
  if (b.access !== undefined) { if (![null, '', 'members'].includes(b.access)) return err('status: access: members, or empty'); hold('access', b.access || null); }
  if (Array.isArray(b.stages)) {                          // (names; which stages it has, its package says. A found one's: those left in the list)
    if (r.source === 'found' && b.stages.length) r.stages = r.stages.filter((s) => b.stages.some((x) => x && low(x.stageId) === low(s.stageId)));
    r.stages = r.stages.map((s) => { const to = b.stages.find((x) => x && low(x.stageId) === low(s.stageId)), n = to && text(to.name, 60); return n ? { ...s, name: n } : s; });
  }
  if (b.car && r.kind === 'car') {
    const c = { id: null, telemetry: null, ...(r.car || {}) };
    if (b.car.telemetry !== undefined) c.telemetry = text(b.car.telemetry, 80) || null;
    r.car = c;
  }
  if (b.action === 'free') r.held = [];
  if (b.action === 'hide') r.status = 'hidden';
  if (b.action === 'list') {
    if (r.kind === 'track' && !r.stages.length) return err('status: it has no stages yet', 409);
    if (r.kind === 'car' && !(r.car && r.car.id)) return err("status: its id in the game isn't known yet: a run in it says it", 409);
    if (!gettable(r)) return err('status: nobody could get it: say its page first, where it can be downloaded', 409);
    r.status = 'listed';
  }
  const stmts = [putStmt(env, { ...(r.status === 'listed' ? carNamed(r, await poolRows(env)) : r), updated: now })];
  if (r.status === 'listed') {
    // the stages someone has driven already have their road from it: the one most drivers agree on, a banned one's never
    const { results } = await env.DB.prepare(`SELECT r.id, r.name, r.points, r.length, r.steam_id FROM pool_runs r JOIN players p ON p.steam_id = r.steam_id
      WHERE r.points IS NOT NULL AND COALESCE(p.banned, 0) = 0 AND r.key IN (SELECT 'stage:' || lower(value) FROM json_each(?)) ORDER BY r.created`).bind(JSON.stringify(r.stages.map((s) => s.stageId))).all();
    for (const id of new Set(results.map((y) => low(y.id)))) {
      const x = roadOf(results.filter((y) => low(y.id) === id));
      stmts.push(env.DB.prepare(`INSERT OR IGNORE INTO routes (track, points, length, updated, stage_id, contributed_by)
        SELECT ?1, ?2, ?3, ?4, ?5, ?6 WHERE NOT EXISTS (SELECT 1 FROM routes WHERE lower(stage_id) = lower(?5))`).bind(x.name, x.points, x.length, now, x.id, x.steam_id));
    }
  }
  await env.DB.batch(stmts);
  await modsChanged(env, now);
  return json({ ref: r.ref, status: r.status, held: r.held });
}

/** The runs kept only to find what nobody listed: gone after a year (src/index.js scheduled). */
export const poolCleanup = (env, now) => env.DB.prepare('DELETE FROM pool_runs WHERE created < ?').bind(now - 366 * 86400000);
