// Which files a time on a mod was driven with (the user, 26 Dec 2026: "build the fingerprints first"; docs/mods.md "Which files a
// time was driven with"). A stage or a car of a mod is known by its id, so DRIVE takes any copy of it: an older version, one put in by
// hand, one somebody has changed. The app sends what was in the game with each time (client acr_daily/modprint.py: the names, sizes and
// CRC-32s of the containers that stage and that car are in), and it is kept here from the first run on: it can't be asked for later.
//
// It refuses nothing. Whoever runs an event is shown the drivers whose files differ from most others' (oddOnes, on the event's page):
// what an older version is worth is theirs to say. And it is no lock: an app can be changed to send anything.
//
// Which version some files are is known for a mod whose package has been read (learn): ACR Launcher's library, by its packages' own lists
// (src/poolmods.js), and the drivers' mods, by their senders' runs with the very file everyone gets (src/mods.js modRun). For any other
// the drivers' files are compared with each other's.

import { COMMUNITY } from './community.js';
import { modItem } from './modset.js';

const low = (s) => String(s == null ? '' : s).toLowerCase();
const parse = (s, or) => { try { return s ? JSON.parse(s) : or; } catch { return or; } };
const NAME_RE = /^[^\\/:*?"<>|\u0000-\u001f]{1,120}\.(pak|ucas|utoc)$/i, CRC_RE = /^[0-9a-f]{8}$/i, ITEM_RE = /^[a-z0-9][a-z0-9-]{0,90}$/i;
const MAX = { files: 40, run: 12, over: 8 };
const word = (s, n) => String(s == null ? '' : s).replace(/[\u0000-\u001f\u007f]/g, ' ').trim().slice(0, n);

/** [[name, size, crc]], as sent or read, put right: the mods' files alone, each once, by name; null when there are none. */
export function cleanFiles(list, max = MAX.run) {
  const out = new Map();
  for (const x of Array.isArray(list) ? list : []) {
    if (!Array.isArray(x) || !NAME_RE.test(x[0]) || !(Number.isSafeInteger(x[1]) && x[1] >= 0) || !CRC_RE.test(x[2])) continue;
    out.set(low(x[0]), [String(x[0]), x[1], low(x[2])]);
  }
  return out.size ? [...out.keys()].sort().slice(0, max).map((k) => out.get(k)) : null;
}
/** What a zip's list (zipremote.js zipEntries) says of the mods' files in it. */
export const packedFiles = (entries) => cleanFiles(entries.map((e) => [e.name.split('/').pop(), e.size, e.crc]), MAX.files);

async function setId(files) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(JSON.stringify(files.map(([n, s, c]) => [low(n), s, c]))));
  return [...new Uint8Array(h).slice(0, 10)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/** What an app sent with a time (modFiles: {stage: {item, version, made, files}, car: {...}, over: [names]}), kept with it. at: {kind: 'event' |
 *  'tt' | 'daily', id, stage, steamId}. After the time itself and never in its way: nothing is refused or lost for it. */
export async function keepRunFiles(env, at, sent, now) {
  if (!sent || typeof sent !== 'object') return;
  try {
    const over = (Array.isArray(sent.over) ? sent.over : []).map((x) => word(x, 120)).filter(Boolean).slice(0, MAX.over), stmts = [];
    for (const part of ['stage', 'car']) {
      const x = sent[part], files = x && typeof x === 'object' ? cleanFiles(x.files) : null;
      if (!files) continue;
      const id = await setId(files);
      stmts.push(env.DB.prepare('INSERT OR IGNORE INTO file_sets (id, files, created) VALUES (?, ?, ?)').bind(id, JSON.stringify(files), now),
        env.DB.prepare(`INSERT OR REPLACE INTO run_files (kind, id, stage, steam_id, part, item, files, version, made, over_by, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`)
          .bind(at.kind, at.id, at.stage || 0, at.steamId, part, ITEM_RE.test(x.item) ? x.item : null, id, word(x.version, 40) || null, x.made === true ? 1 : 0,
            over.length ? JSON.stringify(over) : null, now));
    }
    if (stmts.length) await env.DB.batch(stmts);
  } catch (e) {
    console.log(`run files not kept (${at.kind} ${at.id}): ${(e && e.message) || e}`);
  }
}

/** What a version of a mod holds, as just read (files: cleanFiles' or packedFiles'). more: from one of its stages' runs, put with what the
 *  others said. A database without the table yet: nothing. */
export async function learn(env, { item, sha256, version }, files, now, { more = false } = {}) {
  if (!files || !sha256) return;
  try {
    const had = more ? parse(((await env.DB.prepare('SELECT files FROM mod_files WHERE item = ? AND sha256 = ?').bind(item, sha256).first()) || {}).files, []) : [];
    const all = cleanFiles([...had, ...files], more ? 400 : MAX.files);
    await env.DB.prepare(`INSERT INTO mod_files (item, sha256, version, files, created) VALUES (?, ?, ?, ?, ?)
      ON CONFLICT (item, sha256) DO UPDATE SET version = excluded.version, files = excluded.files`).bind(item, sha256, version || null, JSON.stringify(all), now).run();
  } catch (e) {
    console.log(`files of ${item} not kept: ${(e && e.message) || e}`);
  }
}
/** The packages whose files are known: a set of '<item> <sha256>'. */
export async function learned(env) {
  try {
    return new Set((await env.DB.prepare('SELECT item, sha256 FROM mod_files').all()).results.map((r) => `${r.item} ${r.sha256}`));
  } catch (e) {
    if (/no such table/i.test(String(e && e.message))) return null;
    throw e;
  }
}

/** These files are of that version (its files): one of them at least, and none another than it has under the same name. */
function are(files, version) {
  const of = new Map(version.map(([n, s, c]) => [low(n), `${s} ${c}`]));
  let n = 0;
  for (const [name, size, crc] of files) {
    const x = of.get(low(name));
    if (x === undefined) continue;
    if (x !== `${size} ${crc}`) return false;
    n += 1;
  }
  return n > 0;
}

const itemName = (id) => (modItem(id) || COMMUNITY.flatMap((c) => c.items).find((it) => it.id === id) || {}).name || id || null;

/** The rows of run_files compared ([{stage, steam_id, name, part, item, files (its JSON), set, version, made, over_by}]) with the versions known
 *  (mod_files rows) and with each other -> {items: [{item, name, part, stages: [no], state, version, drivers}]: what most drove; odd: [{steamId,
 *  name, item, mod, part, stages: [no], state, version, most, by}]: who drove something else}. state: 'version' (a known one's files), 'changed' (put in
 *  as that version, and not its files any more), 'made' (built on the driver's PC), 'other' (no version known here; `version`: what the app that
 *  put them in calls it), 'over' (by: other mods in that game change the same files). */
export function oddOnes(rows, versions) {
  const byItem = new Map();
  for (const v of versions) byItem.set(v.item, [...(byItem.get(v.item) || []), { ...v, files: parse(v.files, []) }]);
  const seen = rows.map((r) => {
    const known = byItem.get(r.item) || [], files = parse(r.files, []);
    if (r.made) return { ...r, key: `made ${r.version || ''}`, state: 'made', at: 0 };
    const v = known.filter((x) => are(files, x.files)).sort((a, b) => b.created - a.created)[0];
    if (v) return { ...r, key: `is ${v.sha256}`, state: 'version', version: v.version, at: v.created };
    const said = known.some((x) => x.version && x.version === r.version);
    return { ...r, key: `set ${r.set}`, state: said ? 'changed' : 'other', at: 0 };
  });
  const groups = new Map(), items = new Map(), odd = new Map();
  for (const r of seen) { const k = `${r.stage} ${r.part} ${r.item}`; groups.set(k, [...(groups.get(k) || []), r]); }
  const put = (r, more) => {
    const k = JSON.stringify([r.steam_id, r.part, r.item, more]), x = odd.get(k) || { steamId: r.steam_id, name: r.name || 'Driver', item: r.item, mod: itemName(r.item), part: r.part, stages: [], ...more };
    if (!x.stages.includes(r.stage + 1)) x.stages.push(r.stage + 1);
    odd.set(k, x);
  };
  for (const all of groups.values()) {
    const by = new Map();
    for (const r of all) by.set(r.key, [...(by.get(r.key) || []), r]);
    const drivers = (g) => new Set(g.map((r) => r.steam_id)).size;
    // (what most drove; as many on two: a version known here, the newest)
    const most = [...by.values()].sort((a, b) => drivers(b) - drivers(a) || (b[0].state === 'version') - (a[0].state === 'version') || b[0].at - a[0].at)[0], m = most[0];
    const ik = JSON.stringify([m.part, m.item, m.state, m.version || null]), it = items.get(ik) ||
      { item: m.item, name: itemName(m.item), part: m.part, stages: [], state: m.state, version: m.version || null, drivers: 0 };
    it.stages.push(m.stage + 1);
    it.drivers = Math.max(it.drivers, drivers(most));
    items.set(ik, it);
    for (const r of all) {
      if (r.key !== m.key) put(r, { state: r.state, version: r.version || null, most: m.version || null });
      const over = parse(r.over_by, null);
      if (over && over.length) put(r, { state: 'over', version: r.version || null, by: over });
    }
  }
  const order = (x) => x.stages.sort((a, b) => a - b);
  return { items: [...items.values()].map((x) => (order(x), x)), odd: [...odd.values()].map((x) => (order(x), x)).sort((a, b) => a.name.localeCompare(b.name) || a.stages[0] - b.stages[0]) };
}

const FILES = `SELECT f.stage, f.steam_id, p.name, f.part, f.item, f.files AS "set", s.files, f.version, f.made, f.over_by
  FROM run_files f JOIN file_sets s ON s.id = f.files LEFT JOIN players p ON p.steam_id = f.steam_id`;
async function compared(env, rowsStmt, drivenStmt) {
  const [rows, driven] = await env.DB.batch([rowsStmt, drivenStmt]), items = [...new Set(rows.results.map((r) => r.item).filter(Boolean))];
  const versions = items.length ? (await env.DB.prepare('SELECT * FROM mod_files WHERE item IN (SELECT value FROM json_each(?))').bind(JSON.stringify(items)).all()).results : [];
  const told = new Set(rows.results.map((r) => `${r.steam_id} ${r.stage}`)), silent = new Map();
  for (const r of driven.results) {
    if (told.has(`${r.steam_id} ${r.stage}`)) continue;
    const x = silent.get(r.steam_id) || { steamId: r.steam_id, name: r.name || 'Driver', stages: [] };
    if (!x.stages.includes(r.stage + 1)) x.stages.push(r.stage + 1);
    silent.set(r.steam_id, x);
  }
  return { ...oddOnes(rows.results, versions), silent: [...silent.values()] };
}
/** An event's, for whoever runs it: oddOnes, and silent: [{steamId, name, stages}], the times on these stages (mods: their numbers, 0 = SS1) that
 *  came without (an app from before it, or the file couldn't be read). null: a database without the tables yet. */
export async function eventFiles(env, eventId, mods) {
  try {
    return await compared(env, env.DB.prepare(`${FILES} WHERE f.kind = 'event' AND f.id = ?`).bind(eventId),
      env.DB.prepare(`SELECT t.stage_no AS stage, t.steam_id, p.name FROM league_stage_times t LEFT JOIN players p ON p.steam_id = t.steam_id
        WHERE t.event_id = ? AND t.retired IS NULL AND t.stage_no IN (SELECT value FROM json_each(?)) ORDER BY t.steam_id, t.stage_no`).bind(eventId, JSON.stringify(mods)));
  } catch (e) {
    if (/no such table/i.test(String(e && e.message))) return null;
    throw e;
  }
}
/** GET /api/admin/modfiles?event=<id> | tt=<week>/<slot> | daily=<date>/<slot> (Bearer ADMIN_KEY): the same, for the admin. */
export async function adminFiles(env, url, { json, err }) {
  const q = (k) => String(url.searchParams.get(k) || ''), run = /^([a-z0-9-]{1,20})\/(\d{1,9})$/i.exec(q('tt') || q('daily'));
  if (/^\d+$/.test(q('event'))) {
    const id = +q('event');
    const { results } = await env.DB.prepare("SELECT DISTINCT stage FROM run_files WHERE kind = 'event' AND id = ?").bind(id).all();
    return json(await eventFiles(env, id, results.map((r) => r.stage)));
  }
  if (!run) return err('which? ?event=<id>, ?tt=<week>/<slot> or ?daily=<date>/<slot>');
  const [kind, table, day] = q('tt') ? ['tt', 'tt_runs', 'week'] : ['daily', 'runs', 'date'], runs = `SELECT id FROM ${table} WHERE ${day} = ?1 AND slot = ?2 AND status = 'finished'`;
  return json(await compared(env, env.DB.prepare(`${FILES} WHERE f.kind = '${kind}' AND f.id IN (${runs})`).bind(run[1], +run[2]),
    env.DB.prepare(`SELECT 0 AS stage, r.steam_id, p.name FROM ${table} r LEFT JOIN players p ON p.steam_id = r.steam_id WHERE r.id IN (${runs}) ORDER BY r.steam_id`).bind(run[1], +run[2])));
}
/** An event deleted (or every event of a league): before it, what is kept here of its times. */
export async function dropEventFiles(env, { eventId = null, leagueId = null }) {
  try {
    await env.DB.prepare(`DELETE FROM run_files WHERE kind = 'event' AND id ${eventId != null ? '= ?' : 'IN (SELECT id FROM league_events WHERE league_id = ?)'}`)
      .bind(eventId != null ? eventId : leagueId).run();
  } catch (e) {
    if (!/no such table/i.test(String(e && e.message))) throw e;
  }
}
