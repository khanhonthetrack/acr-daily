// The shared mods whose authors want their file kept here (the user, 26 Dec 2026: "ok build the fingerprints first, then the hosting choice").
// On the form (/mods/new) an author picks: "Upload to ACR Daily" (uploaded, and everyone installs it in one click with no link that can die) or
// "External link" (their link, as before). docs/mods.md "Where the file is".
//
// It is only ever the author's own choice, by uploading the file: nothing is copied here from a link, from ACR Launcher's library or from a
// driver's game, and a mod for its maker's supporters can't be hosted. The files are in an R2 bucket (binding MODS, wrangler.toml). Without
// one (hosting() false) the choice isn't on the form and nothing here answers.
//
// Up: a file is 0.1 to 6 GB and a request to a Worker 100 MB at most, so the browser sends it in parts (HOST.part), each one straight on to R2.
// A part that fails is sent again; an upload that was cut off goes on where it stopped when the same file is sent again (within HOST.openMs). The
// site doesn't read the file (hours of its CPU): its SHA-256 is the sender's browser's, and the app takes a download only if it is that. The
// sender installs it from here to drive it, before anyone else can: an upload that went wrong never gets further than them. What it reads is
// the zip's list, once it is all in: no programs in a file kept here (src/zipcheck.js).
//
// Down: /api/mods/file/<its id>/<name>, whole or from a byte on (the app goes on with a download that was cut off). The id is random and only
// said once the mod is up, so before that the file is its sender's and the admin's alone; one taken off isn't given out any more, at once.
//
// Gone: with its mod, or when a new version has taken its place, or the sender put it at a link after all (hostCleanup); also after HOST.offMs
// of a mod nobody can get (turned down, taken off, never driven).
//
//   POST /api/mods/upload               {the form's fields, file} -> {id, part (bytes), parts, have: [n]} or {id, done: true}
//   PUT  /api/mods/upload/:id/:n        part n (from 1), its bytes -> {part}
//   POST /api/mods/upload/:id/done      all of them in -> {id, done}
//   POST /api/mods/upload/:id/cancel    never mind
//   GET  /api/mods/file/:id/:name       the file
//   POST /api/mods/claim                {mod, name, email, text}: "this is my work, take it down", from anyone
// Admin: GET /api/admin/mods/claims, POST /api/admin/mods/claims/:id {action: done | delete}

import { isSteamId } from './accounts.js';
import { text } from './leagues.js';
import { para } from './reports.js';
import { lookable, refusedInside } from './zipcheck.js';

const MB = 1 << 20, DAY = 86400000;
export const HOST = {
  part: 48 * MB,             // (R2's own rules: 5 MB at least, all the same size but the last)
  fileMax: 6e9,              // one mod's file
  driverMax: 15e9,           // all of one driver's
  allMax: 200e9,             // everyone's together: about 3 dollars a month (R2: 0.015 a GB; downloads cost nothing). MODS_MAX_GB in wrangler.toml changes it
  openMax: 2,                // uploads a driver has under way at once
  openMs: 2 * DAY,           // one that was cut off is kept this long, to go on with
  spareMs: DAY,              // a whole one that no mod has (the form never sent, a new version in its place)
  offMs: 30 * DAY,           // the file of a mod that nobody can get
};
export const CLAIM = { name: [2, 80], text: [20, 2000], perIp: 3, perDay: 50, keepMs: 90 * DAY };
export const UPLOAD_RE = /^[0-9a-f]{32}$/;
/** For checkMod before there is an upload: "it will be hosted here". */
export const NOT_YET = '0'.repeat(32);

/** Whether files can be kept here (an R2 bucket bound). */
export const hosting = (env) => !!env.MODS;
const maxAll = (env) => (Number(env.MODS_MAX_GB) > 0 ? Number(env.MODS_MAX_GB) * 1e9 : HOST.allMax);
const keyOf = (id) => `mods/${id}`;
const rand = () => [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, '0')).join('');
const row = (env, id) => env.DB.prepare('SELECT * FROM mod_uploads WHERE id = ?').bind(id).first();
const plain = (name) => String(name).replace(/[^A-Za-z0-9._()+ -]+/g, '_').slice(-120) || 'mod.zip';
const gb = (n) => `${Math.round(n / 1e8) / 10} GB`;
/** Where the file is got: the site's own address, without its host. */
export const filePath = (id, name) => `/api/mods/file/${id}/${encodeURIComponent(plain(name))}`;
// (the ones a mod has, or its waiting version)
const USED = "SELECT upload FROM mods WHERE upload IS NOT NULL UNION SELECT json_extract(next, '$.upload') FROM mods WHERE next IS NOT NULL AND json_extract(next, '$.upload') IS NOT NULL";
const TAKEN = "SELECT COALESCE(SUM(size), 0) FROM mod_uploads WHERE status IN ('open', 'done')";

/** An upload begun, or gone on with (the same file of the same driver). file: {name, size, sha256}, looked at already (mods.js checkMod). */
export async function startUpload(env, me, file, now, { json, err }) {
  if (!hosting(env)) return err('uploads are currently disabled. Please use an external link', 409);
  if (!isSteamId(me.steam_id)) return err('a Steam account is required to upload files. Link one on your driver page or use an external link', 403);
  if (!lookable(file.name)) return err("only .zip and .tcacr files can be uploaded. Please use a .zip file or an external link", 415);
  if (file.size > HOST.fileMax) return err(`the maximum upload size is ${gb(HOST.fileMax)}. Please use an external link`, 413);
  const out = async (u) => ({ id: u.id, part: HOST.part, parts: Math.ceil(u.size / HOST.part),
    have: (await env.DB.prepare('SELECT part FROM mod_upload_parts WHERE upload = ? ORDER BY part').bind(u.id).all()).results.map((x) => x.part) });
  const had = await env.DB.prepare("SELECT * FROM mod_uploads WHERE steam_id = ? AND sha256 = ? AND size = ? AND status IN ('open', 'done') ORDER BY status LIMIT 1")
    .bind(me.steam_id, file.sha256, file.size).first();
  if (had && had.status === 'done') return json({ id: had.id, done: true });
  if (had && had.r2) return json(await out(had));
  const id = rand();
  // (the limits in the insert itself: two begun at once can't both slip under them)
  const r = await env.DB.prepare(`INSERT INTO mod_uploads (id, steam_id, name, size, sha256, r2, status, created, updated) SELECT ?1, ?2, ?3, ?4, ?5, NULL, 'open', ?6, ?6
    WHERE (${TAKEN}) + ?4 <= ?7 AND (${TAKEN} AND steam_id = ?2) + ?4 <= ?8 AND (SELECT COUNT(*) FROM mod_uploads WHERE steam_id = ?2 AND status = 'open') < ?9`)
    .bind(id, me.steam_id, file.name, file.size, file.sha256, now, maxAll(env), HOST.driverMax, HOST.openMax).run();
  if (!r.meta.changes) {
    const q = await env.DB.prepare(`SELECT (${TAKEN}) AS all_, (${TAKEN} AND steam_id = ?1) AS mine`).bind(me.steam_id).first();
    return q.all_ + file.size > maxAll(env) ? err("there is currently no storage space for uploads. Please use an external link", 507)
      : q.mine + file.size > HOST.driverMax ? err(`your storage limit is ${gb(HOST.driverMax)}. Please delete one of your mods or use an external link`, 413)
        : err('another upload is in progress. Please finish it first', 429);
  }
  try {
    const m = await env.MODS.createMultipartUpload(keyOf(id), { httpMetadata: { contentType: 'application/octet-stream' } });
    await env.DB.prepare('UPDATE mod_uploads SET r2 = ? WHERE id = ?').bind(m.uploadId, id).run();
  } catch (e) {
    await env.DB.prepare('DELETE FROM mod_uploads WHERE id = ?').bind(id).run();
    throw e;
  }
  return json(await out({ id, size: file.size }));
}

/** PUT a part; POST done, cancel. */
export async function uploadStep(req, env, me, id, step, now, { json, err }) {
  const u = await row(env, id);
  if (!u || u.steam_id !== me.steam_id || u.status === 'gone' || !hosting(env)) return err("the upload was not found. Please start it again", 404);
  const n = Math.ceil(u.size / HOST.part), put = /^\d+$/.test(step) && req.method === 'PUT', post = req.method === 'POST';
  if (step === 'done' && post && u.status === 'done') return json({ id, done: true });
  if (u.status !== 'open' || !u.r2) return err('that upload is finished', 409);
  if (step === 'cancel' && post) {
    await drop(env, u, now, false);
    return json({ id, cancelled: true });
  }
  const up = env.MODS.resumeMultipartUpload(keyOf(id), u.r2);
  if (put) {
    const k = +step;
    if (!(k >= 1 && k <= n)) return err('no such part', 400);
    const want = k < n ? HOST.part : u.size - (n - 1) * HOST.part;
    if (+(req.headers.get('Content-Length') || -1) !== want || !req.body) return err(`part ${k} is ${want} bytes`, 400);
    const p = await up.uploadPart(k, req.body);
    await env.DB.batch([env.DB.prepare('INSERT OR REPLACE INTO mod_upload_parts (upload, part, etag) VALUES (?, ?, ?)').bind(id, k, p.etag),
      env.DB.prepare('UPDATE mod_uploads SET updated = ? WHERE id = ?').bind(now, id)]);
    return json({ part: k });
  }
  if (step !== 'done' || !post) return err('not found', 404);
  const { results } = await env.DB.prepare('SELECT part, etag FROM mod_upload_parts WHERE upload = ? ORDER BY part').bind(id).all();
  if (results.length !== n) return err(`${n - results.length} of ${n} parts are missing: send it again`, 409);
  let whole;
  try {
    whole = await up.complete(results.map((x) => ({ partNumber: x.part, etag: x.etag })));
  } catch (e) {
    // (put together by a try before this one, whose word of it never reached the database: it is all there)
    whole = await env.MODS.head(keyOf(id));
    if (!whole) {
      await drop(env, u, now, false);
      return err(`the file could not be saved. Please send it again (${(e && e.message) || e})`, 409);
    }
  }
  if (whole.size !== u.size) {
    await drop(env, { ...u, status: 'done' }, now, false);
    return err('part of the file is missing. Please send it again', 409);
  }
  const no = await refusedInside(env.MODS, keyOf(id), u.name, u.size);
  if (no) {
    await drop(env, { ...u, status: 'done' }, now, false);
    return err(no.error, 422);
  }
  await env.DB.batch([env.DB.prepare("UPDATE mod_uploads SET status = 'done', r2 = NULL, updated = ? WHERE id = ?").bind(now, id),
    env.DB.prepare('DELETE FROM mod_upload_parts WHERE upload = ?').bind(id)]);
  return json({ id, done: true });
}

/** The file of a version sent with the form (v: checkMod's) -> why it can't be, or null. had: the upload that mod has already. */
export async function uploadRefused(env, me, v, had = null) {
  if (!v.upload) return null;
  const u = await row(env, v.upload);
  if (!u || u.steam_id !== me.steam_id || u.status === 'gone') return u && v.upload === had ? "the file was deleted because the mod hadn't been available for 30 days: upload it again" : "we can't find that file: upload it again";
  if (u.status !== 'done') return "the upload isn't finished yet";
  return u.sha256 !== v.sha256 || u.size !== v.file_size ? "that's not the file you uploaded: pick it again" : null;
}
/** Whether these uploads' files are still here: a set of the ones that are. */
export async function filesHere(env, ids) {
  const want = ids.filter(Boolean);
  if (!want.length) return new Set();
  return new Set((await env.DB.prepare("SELECT id FROM mod_uploads WHERE status = 'done' AND id IN (SELECT value FROM json_each(?))").bind(JSON.stringify(want)).all()).results.map((r) => r.id));
}

/** The file, for whoever has its address: of a mod that is up, being driven or with the admin. */
export async function hostedFile(req, env, id, { err }) {
  const u = hosting(env) ? await env.DB.prepare(`SELECT u.* FROM mod_uploads u WHERE u.id = ?1 AND u.status = 'done' AND EXISTS (SELECT 1 FROM mods m WHERE m.status IN ('testing', 'pending', 'published')
    AND (m.upload = ?1 OR json_extract(m.next, '$.upload') = ?1))`).bind(id).first() : null;
  const o = u && await env.MODS.get(keyOf(id), { range: req.headers });
  if (!o) return err('no such file', 404);
  const r = o.range || {}, from = r.suffix != null ? u.size - r.suffix : r.offset || 0, length = r.suffix != null ? r.suffix : r.length != null ? r.length : u.size - from;
  const part = !!req.headers.get('Range') && length < u.size;
  return new Response(o.body, { status: part ? 206 : 200, headers: { 'Content-Type': 'application/octet-stream', 'Content-Length': String(length), 'Accept-Ranges': 'bytes',
    ...(part ? { 'Content-Range': `bytes ${from}-${from + length - 1}/${u.size}` } : {}), 'Content-Disposition': `attachment; filename="${plain(u.name)}"`,
    'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': "sandbox; default-src 'none'", 'Cache-Control': 'no-store' } });
}

// ------------------------------------------------------------------ gone

/** An upload's file deleted. mark: its row stays, to say what became of it (a mod still has it). */
async function drop(env, u, now, mark = true) {
  if (env.MODS) {
    if (u.status === 'open' && u.r2) await env.MODS.resumeMultipartUpload(keyOf(u.id), u.r2).abort().catch(() => {});       // (R2 lets go of it by itself after a week)
    await env.MODS.delete(keyOf(u.id));                    // (an open one too: its parts may have been put together already)
  }
  await env.DB.batch([mark ? env.DB.prepare("UPDATE mod_uploads SET status = 'gone', r2 = NULL, updated = ? WHERE id = ?").bind(now, u.id) : env.DB.prepare('DELETE FROM mod_uploads WHERE id = ?').bind(u.id),
    env.DB.prepare('DELETE FROM mod_upload_parts WHERE upload = ?').bind(u.id)]);
}
/** The files of a mod that is deleted, unless another of its sender's mods has the same one. After the mod itself. */
export async function dropUploads(env, ids, now) {
  for (const id of new Set(ids.filter(Boolean))) {
    const u = await env.DB.prepare(`SELECT * FROM mod_uploads WHERE id = ? AND id NOT IN (${USED})`).bind(id).first();
    if (u) await drop(env, u, now, false);
  }
}
/** (once a day) What nobody has any more. At most `max` a day: each is a call or two. */
export async function hostCleanup(env, now, max = 15) {
  const { results } = await env.DB.prepare(`SELECT u.*, u.id IN (${USED}) AS used FROM mod_uploads u WHERE
    (u.status = 'open' AND u.updated < ?1) OR (u.status IN ('done', 'gone') AND u.updated < ?2 AND u.id NOT IN (${USED}))
    OR (u.status = 'done' AND EXISTS (SELECT 1 FROM mods m WHERE m.upload = u.id AND m.updated < ?3 AND m.status IN ('testing', 'rejected', 'hidden'))
      AND NOT EXISTS (SELECT 1 FROM mods m WHERE (m.upload = u.id AND (m.updated >= ?3 OR m.status NOT IN ('testing', 'rejected', 'hidden')))
        OR (m.next IS NOT NULL AND json_extract(m.next, '$.upload') = u.id)))
    ORDER BY u.updated LIMIT ?4`).bind(now - HOST.openMs, now - HOST.spareMs, now - HOST.offMs, max).all();
  for (const u of results) await drop(env, u, now, !!u.used);
  await env.DB.batch([env.DB.prepare('UPDATE mod_claims SET ip = NULL WHERE ip IS NOT NULL AND created < ?').bind(now - DAY),
    env.DB.prepare("DELETE FROM mod_claims WHERE status = 'done' AND updated < ?").bind(now - CLAIM.keepMs)]);
  return results.length;
}
/** What is kept, for the admin: {on, files, bytes, max}. */
export async function hosted(env) {
  const r = await env.DB.prepare("SELECT COUNT(*) AS files, COALESCE(SUM(size), 0) AS bytes FROM mod_uploads WHERE status IN ('open', 'done')").first();
  return { on: hosting(env), files: r.files, bytes: r.bytes, max: maxAll(env) };
}

// ------------------------------------------------------------------ "this is my work"

const range = (s, [a, b]) => s.length >= a && s.length <= b;
/** From anyone (a maker may have no account here), about any mod on the page. */
export async function claim(req, env, b, now, { json, err }) {
  const name = text(b.name, CLAIM.name[1] + 1), email = text(b.email, 255).toLowerCase(), body = para(b.text, CLAIM.text[1] + 1), mod = Math.round(+b.mod) || null;
  if (!range(name, CLAIM.name)) return err('tell us your name');
  if (!/^[^\s@<>()",;:\\]+@[^\s@<>()",;:\\]+\.[a-z0-9-]{2,}$/.test(email) || email.length > 254) return err('please enter an email address for our reply');
  if (!range(body, CLAIM.text)) return err("please describe your work and add a link to the original");
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(`claim|${env.ADMIN_KEY || 'dev'}|${req.headers.get('CF-Connecting-IP') || ''}`));
  const ip = [...new Uint8Array(h).slice(0, 12)].map((x) => x.toString(16).padStart(2, '0')).join('');
  const r = await env.DB.prepare(`INSERT INTO mod_claims (mod_id, name, email, body, ip, status, created, updated) SELECT ?1, ?2, ?3, ?4, ?5, 'new', ?6, ?6
    WHERE (SELECT COUNT(*) FROM mod_claims WHERE ip = ?5 AND created > ?7) < ?8 AND (SELECT COUNT(*) FROM mod_claims WHERE created > ?7) < ?9`)
    .bind(mod, name, email, body, ip, now, now - DAY, CLAIM.perIp, CLAIM.perDay).run();
  return r.meta.changes ? json({ received: true }) : err("the daily limit has been reached. Please try again tomorrow", 429);
}
export async function adminClaims(req, env, id, now, { json, err }) {
  if (id == null) {
    const { results } = await env.DB.prepare(`SELECT c.id, c.mod_id, c.name, c.email, c.body, c.status, c.created, m.title, m.status AS mod_status FROM mod_claims c LEFT JOIN mods m ON m.id = c.mod_id
      ORDER BY c.status = 'done', c.created DESC, c.id DESC LIMIT 100`).all();
    return json({ claims: results });
  }
  const { action } = await req.json().catch(() => ({})) || {};
  if (action !== 'done' && action !== 'delete') return err('the action is done or delete');
  const r = await (action === 'done' ? env.DB.prepare("UPDATE mod_claims SET status = 'done', updated = ? WHERE id = ?").bind(now, id)
    : env.DB.prepare('DELETE FROM mod_claims WHERE id = ?').bind(id)).run();
  return r.meta.changes ? json({ id, status: action }) : err('no such claim', 404);
}
