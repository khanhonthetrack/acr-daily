// Remixed stages in anything an organizer makes (the user, 2 Dec 2026: "include stage remixer in events and championships
// and cups 1v1 and others. Organizers e.g. could just put a seed/random number and thats it"): a stage ACR Remixer makes
// on each driver's PC, named by three numbers: the game's stage it is cut from, a
// seed (any 6 digits, or one drawn) and a length. It becomes a route of its own (routes.remix, migration 0063): its
// track one of ACR DAILY's ('Greece Elatia · remix 418302 · 6.0 km'), its stage id the remixer's
// (SG418302L6000ElatiaFullForward), no points (each app makes the route with the stage). From then on every event,
// cup, 1V1, rally or time trial takes it as any other stage; the app makes it before DRIVE (client remix.py).
//
// A stage in a form is one of the game's ({track}) or a remixed one: {remix: {level, seed?, length?}} (seed left out,
// 'random' or 0: drawn; length left out: the middle of what the level allows), or the track 'remix:<level>:<seed>:<m>'
// (a sheet's cell, the public API). resolveStages() makes them routes before checkEvent sees them.
//
// REMIX, the hardcore daily on a new remixed stage every day, ran from 2 to 15 Dec 2026 (the user: "just remove acr remixer
// daily. let people have it": the stages stay for events). Its days and runs are kept (hc_days, hc_runs): the stages they
// had are still scored and listed on /remixer (src/stagevotes.js).
//
// API: GET  /api/remix                 the levels it can cut (each with the lengths it takes) and the remixer's version
//      POST /api/remix {level, seed?, length?}   (signed in) -> the stage: {track, stageId, name, lengthM, rally, remix}

// The stages the remixer cuts up, every one checked in the game. min / max: the length asked for, m (the remixer uses
// each piece at most once, and makes the stage up to ~10 % longer than asked). Checked 2 Dec 2026: Elatia asked 6000
// (6.7 km) and Hafren South asked 4500 (4.8 km) load; Elatia asked 8600 (9.5 km) hung the game on its loading screen
// (as the remixer's notes say long stages may). Checked 3 Dec 2026, each asked 5000 with seed 20261203, built, loaded
// in the game (33-40 s) and toured: Munster 5.6 km, Saverne 5.2, Loutraki 5.5, Bollene 5.5, Vargasen 4.5,
// Fredriksberg 5.0, Hafren North 4.6, Elatia 5.4, Hafren South 5.6. Bollene's joins had steps of up to 1.5 m in the
// remixer's own drive check: an organizer picks and previews it.
// Monte Carlo Sisteron is not here: remixer 0.4.3 fails to build it ("mesh layout not understood").
export const REMIX_LEVELS = [
  { level: 'WalesS4HafrenSouth', rally: 'Wales', name: 'Hafren South', min: 3500, max: 5000 },
  { level: 'GreeceS3Elatia', rally: 'Greece', name: 'Elatia', min: 4500, max: 6000 },
  { level: 'WalesS3HafrenNorth', rally: 'Wales', name: 'Hafren North', min: 3500, max: 5000 },
  { level: 'GreeceS4Loutraki', rally: 'Greece', name: 'Loutraki', min: 3500, max: 5000 },
  { level: 'AlsaceS2Munster', rally: 'Alsace', name: 'Munster', min: 3500, max: 5000 },
  { level: 'AlsaceS4Saverne', rally: 'Alsace', name: 'Saverne', min: 3500, max: 5000 },
  { level: 'SwedenS1Vargasen', rally: 'Sweden', name: 'Vargasen', min: 3500, max: 5000 },
  { level: 'SwedenS3Fredriksberg', rally: 'Sweden', name: 'Fredriksberg', min: 3500, max: 5000 },
  { level: 'MonteCarloS1Bollene', rally: 'Monte Carlo', name: 'Bollene', min: 3500, max: 5000 },
];
export const levelOf = (level) => REMIX_LEVELS.find((l) => l.level === level) || null;

/** ACR Remixer's version new remixed stages are made with: HC_REMIXER in wrangler.toml, else this one. */
const REMIXER = '0.4.3', REMIXER_RE = /^\d+\.\d+\.\d+(-[a-z0-9.]+)?$/;
export const remixerOf = (env) => (env && REMIXER_RE.test(String(env.HC_REMIXER || '')) ? env.HC_REMIXER : REMIXER);

/** A remixed stage, as the remixer and the game name it (cli.py _own_name, _pretty): the level of its own
 *  ('SG418302L6000Elatia', the game's level and track row), its forward variant (the stage id in the save), and the
 *  start of its name in the game's telemetry (the location, then the remixer's menu name; the game keeps 32 characters
 *  of it, so the stage's length in km after it may be cut: only the start is checked). */
export function stageNames(p) {
  const lv = levelOf(p.level);
  const short = String(p.level).replace(/^[A-Z][a-z]+(?:[A-Z][a-z]+)?S\d+/, '');
  const level = `SG${p.seed}L${p.length | 0}${short}`;
  const prefix = `${lv ? lv.rally : ''} ${lv ? lv.name : short} · seed ${p.seed}`.slice(0, 32);
  return { level, stageId: level + 'FullForward', trackPrefix: prefix };
}


export const REMIX_PREFIX = 'remix:';

const randomSeed = (rand = Math.random) => 100000 + Math.floor(rand() * 900000);

/** {level, seed, length} from a form, checked: -> {value: {level, seed, length}} or {error}. Seed: 6 digits (the
 *  game's telemetry keeps 32 characters of a stage's name), drawn when left out; length: in 100 m steps, within what the
 *  level allows (longer stages hung the game's loading screen, REMIX_LEVELS). */
export function checkRemix(spec, rand = Math.random) {
  const s = spec && typeof spec === 'object' ? spec : {};
  const lv = levelOf(String(s.level || ''));
  if (!lv) return { error: `remix: pick a stage to cut up (${REMIX_LEVELS.map((l) => l.level).join(', ')})` };
  let seed = s.seed == null || s.seed === '' || s.seed === 'random' || +s.seed === 0 ? randomSeed(rand) : Number(s.seed);
  if (!Number.isInteger(seed) || seed < 1 || seed > 999999) return { error: 'remix: a seed is a number from 1 to 999999' };
  if (seed < 100000) seed += 100000 * Math.ceil((100000 - seed) / 100000);   // (always 6 digits: 42 -> 100042)
  let length = s.length == null || s.length === '' ? Math.round((lv.min + lv.max) / 200) * 100 : Math.round(Number(s.length) / 100) * 100;
  if (!Number.isFinite(length)) return { error: 'remix: the length in metres' };
  length = Math.max(lv.min, Math.min(lv.max, length));
  return { value: { level: lv.level, seed, length } };
}

/** A remixed stage's track (ACR DAILY's name for it: unique for its three numbers). */
export const remixTrack = (p) => {
  const lv = levelOf(p.level);
  return `${lv.rally} ${lv.name} · remix ${p.seed} · ${(p.length / 1000).toFixed(1)} km`;
};

/** 'remix:GreeceS3Elatia:418302:6000' (or without seed / length) -> a spec, else null. */
export function parseRemixTrack(t) {
  const m = String(t || '').match(/^remix:([A-Za-z0-9]+)(?::(\w*))?(?::(\d*))?$/);
  return m ? { level: m[1], seed: m[2] || null, length: m[3] || null } : null;
}

/** The stage as the catalogs list one (leagues.js catalog): {track, stageId, name, lengthM, rally, remix}. */
export function remixOut(p, version) {
  const lv = levelOf(p.level);
  return { track: remixTrack(p), stageId: stageNames(p).stageId, name: `${lv.name} · remix ${p.seed}`, lengthM: p.length,
    rally: lv.rally, remix: { level: p.level, seed: p.seed, length: p.length, version } };
}

/** The remixed stage made a route (once: the same three numbers are the same route). -> remixOut, or {error}. */
export async function ensureRemix(env, spec, now = Date.now(), rand = Math.random) {
  const c = checkRemix(spec, rand);
  if (c.error) return c;
  const version = remixerOf(env);
  const out = remixOut(c.value, version);
  await env.DB.prepare(`INSERT OR IGNORE INTO routes (track, points, length, updated, stage_id, remix) VALUES (?, '[]', ?, ?, ?, ?)`)
    .bind(out.track, c.value.length, now, out.stageId, JSON.stringify(out.remix)).run();
  // (made before with another remixer version: that one's, so every driver makes the same stage)
  const row = await env.DB.prepare('SELECT remix FROM routes WHERE track = ?').bind(out.track).first();
  try { if (row && row.remix) out.remix = JSON.parse(row.remix); } catch { /* (kept as made now) */ }
  return out;
}

/** A form's stages with every remixed one ({remix: {...}} or 'remix:...') a route, its track in its place. -> {value:
 *  stages} or {error}. */
export async function resolveStages(env, stages, now = Date.now(), rand = Math.random) {
  if (!Array.isArray(stages)) return { value: stages };
  const out = [];
  for (const [k, s] of stages.entries()) {
    const spec = s && typeof s === 'object' && s.remix && typeof s.remix === 'object' ? s.remix
      : s && typeof s.track === 'string' ? parseRemixTrack(s.track) : null;
    if (!spec) { out.push(s); continue; }
    const r = await ensureRemix(env, spec, now, rand);
    if (r.error) return { error: `SS${k + 1}: ${r.error}` };
    const { remix: _r, ...rest } = s;
    out.push({ ...rest, track: r.track });
  }
  return { value: out };
}

/** A body with stages (an event, a 1V1, a cup's round): its remixed stages made routes. -> {value: body} or {error}. */
export async function resolveBody(env, b, now = Date.now(), rand = Math.random) {
  if (!b || typeof b !== 'object' || !Array.isArray(b.stages)) return { value: b };
  const r = await resolveStages(env, b.stages, now, rand);
  return r.error ? r : { value: { ...b, stages: r.value } };
}

/** /api/remix: a Response, or null. */
export async function remixApi(req, env, path, me, now, deps) {
  if (path !== '/api/remix') return null;
  const { json, err } = deps;
  if (req.method !== 'POST') {
    return json({ version: remixerOf(env), credit: 'ACR Remixer by hiro98 (vale981) and contributors: github.com/vale981/acr-remixer',
      levels: REMIX_LEVELS.map((l) => ({ level: l.level, rally: l.rally, name: l.name, min: l.min, max: l.max })) });
  }
  if (!me) return err('sign in first', 401);
  let b;
  try { b = await req.json(); } catch { return err('bad json'); }
  const r = await ensureRemix(env, b, now);
  return r.error ? err(r.error) : json(r);
}
