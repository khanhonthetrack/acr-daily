// The drivers' mods, and ACR Launcher's and the others in the pool that the app doesn't install itself (src/poolmods.js), as the
// rest of the server looks them up (src/mods.js fills this in; no imports, so anything may ask):
// which mod a stage, a car or a track is of. The catalogue's own items (src/community.js) are written in the code; the
// mods are in the database, and what asks about them is not (itemOfStage, menuName, stageParts, carByName's callers: plain
// functions, called in the middle of others). So each request starts by making sure the set kept here is fresh enough
// (mods.js freshMods), and everything after it reads it as it reads the code.
//
// A mod that was ever published stays in the set: once hidden or taken back it is on no list and in no new event, but the
// events driven on its stages keep their stages' names.

/** The first app that installs a driver's mod, asks for one before DRIVE and gives its stages their Rally Weekend. */
export const MODS_APP = '0.2.33';
/** The set's copy (mods.js loadMods, src/cache.js). */
export const MODS_KEY = 'mods2';

const none = { items: [], stages: new Map(), cars: new Map(), tracks: new Map(), at: 0 };
let SET = none, refused = false;

const low = (s) => String(s == null ? '' : s).toLowerCase();

/** data: {items: [the catalogue's items (mods.js itemOf), each with mod: {live, car...}], tracks: [[track, stage id, guessed]]}. guessed: its
 *  name in the telemetry and its road were read from its files, nobody has driven it yet: in no event before that (the run may say another name). */
export function setMods(data, at = Date.now()) {
  const items = (data && data.items) || [];
  const stages = new Map(), cars = new Map(), tracks = new Map();
  // (the ones taken off first: a live mod with the same stage wins)
  for (const it of [...items].sort((a, b) => a.mod.live - b.mod.live)) {
    for (const s of it.stages || []) stages.set(low(s.stageId), { item: it, stageId: s.stageId, name: s.name });
    if (it.mod.car) cars.set(low(it.mod.car.name), { item: it, car: it.mod.car });
  }
  for (const [track, id, guessed] of (data && data.tracks) || []) {
    const s = stages.get(low(id));
    if (s && guessed) s.guessed = true;
    if (s) tracks.set(track, { item: s.item.id, rally: s.item.mod.place, stageName: s.name, surface: s.item.surface || null, earth: (s.item.mod.earth || {})[low(id)] || null });
  }
  SET = { items, stages, cars, tracks, at };
  refused = false;
}
export const clearMods = () => { SET = none; refused = false; };
export const modsAt = () => SET.at;
/** The database refused to say which mods there are, and no set is here from before: what is worked out now may miss them (a mod's stage without its
 *  name, a board without its car), so it is answered and never kept for others (src/cache.js). Until the next setMods. */
export const modsRefused = () => { refused = !SET.at; };
export const modsUnknown = () => refused;

/** A mod by the catalogue's id for it, on offer or not any more, or null. */
export const modItem = (id) => (id ? SET.items.find((it) => it.id === id) : null) || null;
/** The mods on offer now, as the catalogue lists them. */
export const liveMods = () => SET.items.filter((it) => it.mod.live);
/** A stage's mod: {item, stageId (as the game spells it), name, guessed}, or null. live: only one on offer now. */
export function modOfStage(stageId, live = false) {
  const s = stageId ? SET.stages.get(low(stageId)) : null;
  return s && (!live || s.item.mod.live) ? s : null;
}
/** Of these stages ([{stageId, ...}]) the one with this id, as a driver's save has it, though a mod's card may spell it another
 *  way: the form reads them from the names of its pace notes, and packages say Forward where the game's list says FullForward
 *  (client community._stage_keys). A card's id with no direction at all is the stage it begins (the Cévennes' pace notes are
 *  named AcrbLaCadiereSumene, the stage AcrbLaCadiereSumeneFullForward: 27 Dec 2026). Or null. */
export function stageLike(stages, stageId) {
  const key = (s) => low(s).replace('fullforward', 'forward').replace('fullreverse', 'reverse');
  if (!stageId) return null;
  return stages.find((s) => low(s.stageId) === low(stageId)) || stages.find((s) => key(s.stageId) === key(stageId))
    || stages.find((s) => low(s.stageId) === low(stageId).replace(/(full)?(forward|reverse)$/, '')) || null;
}
/** The stage of a driver's own mod on offer now (not the pool's that others keep: poolmods.js poolStageId) that a run was on, however its
 *  card spells it: {item, stageId (as its card has it)}, or null. */
export function ownModStage(stageId) {
  for (const it of liveMods()) { const s = it.install !== 'launcher' && it.kind === 'track' && stageLike(it.stages || [], stageId); if (s) return { item: it, stageId: s.stageId }; }
  return null;
}
/** A track's name in the telemetry -> {rally, stageName, surface, earth} when it is a mod's stage with a route, or null. */
export const modTrack = (track) => SET.tracks.get(track) || null;
/** The mod's id in the catalogue whose stage that track is, or null. */
export const itemOfTrack = (track) => (SET.tracks.get(track) || {}).item || null;
/** {track: [lat, lon, rotDeg, scale]} of the mods' stages their senders have placed on Earth (src/modmap.js, src/earth.js). */
export const modEarths = () => Object.fromEntries([...SET.tracks].filter(([, x]) => x.earth).map(([track, x]) => [track, x.earth]));
/** The one class of every community car, whoever's (the user, 27 Dec 2026: "What if we put all community cars in one class?"): a mod is as fast
 *  as its maker made it, so none is put with the game's own cars. An event has one of them for everybody, so the class never sets who races whom. */
export const MOD_CLASS = 'Community';
/** A mod's car by its exact name: {name, id, cls, telemetry, group, requires (its item), minApp, events}, or null. */
export const modCar = (name) => (SET.cars.get(low(name)) || {}).car || null;
/** The pool's cars, for community time trials and the events organizers make: on offer now (so driven by their senders), not
 *  taken out by the admin. */
export const eventModCars = () => liveMods().map((it) => it.mod.car).filter((c) => c && c.events);
/** One of the pool's cars by its name, or null. */
export const poolCar = (name) => { const c = modCar(name); return c && eventModCars().includes(c) ? c : null; };
