// SETUPS (the user, 29 Nov 2026): car setups shared by the drivers, for a car and a stage (or any stage of a surface).
// The app reads the car's setup from the game (the game mod: PlayerCarSetupComponent's snapshot, the setup's ID and
// every setting as {path: value}, as the game itself carries it between a Rally Weekend's stages), and puts one back on
// the car when DRIVE sets up a daily or an event. A setup is also a file (.acrsetup, the same JSON), to send to someone.
//
// Public ones are listed (COMMUNITY › SETUPS in the game, /setups on the website); private ones are reached by their code
// only (/setups/<code>, the file), as a replay's.
//
//   GET  /api/setups?car=&track=&surface=&q=&sort=top|new&mine=1   -> {setups: [row...]}   (public ones; mine=1: mine)
//   GET  /api/setups/<code>                                          -> {setup: row + data}  (anyone with the code)
//   GET  /api/setups/<code>/file                                     -> the .acrsetup file (a download counted)
//   POST /api/setups   {car, track?, surface?, title, notes?, data, public}   (signed in) -> {code}
//   POST /api/setups/<code>/vote    {stars: 1..5 (0: taken back)}   (signed in) -> {votes, stars, rated}
//   POST /api/setups/<code>/edit    {title?, notes?, public?}       (its author)
//   POST /api/setups/<code>/delete                                  (its author, the admin)
import { average, WEIGHT_SQL } from './ratings.js';
import { badWord } from './wordfilter.js';

export const SETUPS = {
  maxSettings: 400,           // settings in one setup (the game's cars have ~60-120)
  maxBytes: 32000,            // its data, as JSON
  perDay: 20,                 // setups one driver shares a day
  perPage: 60,
  titleMax: 60, notesMax: 600,
};
const DAY = 86400000;
const SURFACES = ['Gravel', 'Tarmac', 'Snow'];
const ID_RE = /^[A-Za-z0-9_]{2,80}$/;          // a game car id (HyundaiI20NRally2), a stage id (GreeceS4LoutrakiFullForward)
const CODE_RE = /^[a-z0-9]{10}$/;

const rand = (n) => {
  const a = crypto.getRandomValues(new Uint8Array(n));
  return [...a].map((b) => 'abcdefghijkmnpqrstuvwxyz23456789'[b % 32]).join('');
};
const text = (s, max) => String(s == null ? '' : s).replace(/[\u0000-\u001f\u007f]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, max);
const notesText = (s, max) => String(s == null ? '' : s).replace(/\r\n?/g, '\n').replace(/[\u0000-\u0009\u000b-\u001f\u007f]+/g, ' ')
  .replace(/\n{3,}/g, '\n\n').trim().slice(0, max);

/** The game's setup as the app reads it ({id, by: {path: value}}) -> the same, cleaned, or null when it isn't one. */
export function cleanSetup(d) {
  if (!d || typeof d !== 'object' || !d.by || typeof d.by !== 'object' || Array.isArray(d.by)) return null;
  const by = {};
  let n = 0;
  for (const [k, v] of Object.entries(d.by)) {
    if (typeof k !== 'string' || !k || k.length > 160 || (typeof v !== 'string' && typeof v !== 'number')) return null;
    by[k] = String(v).slice(0, 80);
    if (++n > SETUPS.maxSettings) return null;
  }
  if (!n) return null;
  const out = { by };
  if (typeof d.id === 'string' && d.id && d.id.length <= 80) out.id = d.id;
  return JSON.stringify(out).length <= SETUPS.maxBytes ? out : null;
}

/** A row as the API gives it (data only when asked: the list leaves it out). */
function rowOut(r, me, withData) {
  const out = {
    code: r.code, car: r.car, track: r.track || null, surface: r.surface || null, title: r.title, notes: r.notes || '',
    public: !!r.public, votes: r.votes || 0, stars: average(r.votes, r.stars_sum), downloads: r.downloads || 0, created: r.created, updated: r.updated,
    author: { steamId: r.steam_id, name: r.name || null }, mine: !!(me && me.steam_id === r.steam_id),
    voted: r.voted ? true : undefined, rated: r.voted || undefined,       // (rated: my stars; voted: for an app before 0.2.33)
  };
  if (withData) out.data = JSON.parse(r.data);
  return out;
}

/** The .acrsetup file: the setup and what it is for, as the app reads it (client acr_daily/setups.py). */
export function setupFile(r) {
  return JSON.stringify({ format: 'acrsetup', v: 1, code: r.code, car: r.car, track: r.track || null, surface: r.surface || null,
    title: r.title, notes: r.notes || '', author: r.name || null, setup: JSON.parse(r.data) }, null, 1);
}

export async function setupsApi(req, env, path, url, me, now, { json, err, admin }) {
  if (path !== '/api/setups' && !path.startsWith('/api/setups/')) return null;
  const post = req.method === 'POST';
  const need = () => (me ? null : err('sign in with Steam first', 401));

  if (path === '/api/setups' && !post) {
    const q = url.searchParams;
    const where = [], binds = [];
    if (q.get('mine') === '1') {
      const no = need(); if (no) return no;
      where.push('s.steam_id = ?'); binds.push(me.steam_id);
    } else {
      where.push('s.public = 1');
    }
    const car = q.get('car'), track = q.get('track'), surface = q.get('surface');
    if (car) { if (!ID_RE.test(car)) return err('which car?'); where.push('s.car = ?'); binds.push(car); }
    // a stage: its own setups and the ones for any stage of its surface
    if (track) {
      if (!ID_RE.test(track)) return err('which stage?');
      if (surface && SURFACES.includes(surface)) { where.push('(s.track = ? OR (s.track IS NULL AND (s.surface = ? OR s.surface IS NULL)))'); binds.push(track, surface); }
      else { where.push('(s.track = ? OR s.track IS NULL)'); binds.push(track); }
    } else if (surface && SURFACES.includes(surface)) { where.push('(s.surface = ? OR s.surface IS NULL)'); binds.push(surface); }
    const words = text(q.get('q'), 40);
    if (words) { where.push('(s.title LIKE ? OR p.name LIKE ?)'); binds.push('%' + words + '%', '%' + words + '%'); }
    const order = q.get('sort') === 'new' ? 's.created DESC' : `${WEIGHT_SQL('s')} DESC, s.votes DESC, s.downloads DESC, s.created DESC`;
    const { results } = await env.DB.prepare(`SELECT s.code, s.steam_id, s.car, s.track, s.surface, s.title, s.notes, s.public,
        s.votes, s.stars_sum, s.downloads, s.created, s.updated, p.name, ${me ? '(SELECT v.stars FROM setup_votes v WHERE v.code = s.code AND v.steam_id = ?)' : 'NULL'} AS voted
        FROM setups s LEFT JOIN players p ON p.steam_id = s.steam_id WHERE ${where.join(' AND ')} ORDER BY ${order} LIMIT ?`)
      .bind(...(me ? [me.steam_id] : []), ...binds, SETUPS.perPage).all();
    return json({ setups: results.map((r) => rowOut(r, me, false)) });
  }

  if (path === '/api/setups' && post) {
    const no = need(); if (no) return no;
    if (me.banned) return err('this account is banned', 403);
    const b = await req.json().catch(() => ({}));
    const car = String(b.car || ''), track = b.track ? String(b.track) : null;
    if (!ID_RE.test(car)) return err('which car?');
    if (track && !ID_RE.test(track)) return err('which stage?');
    const surface = SURFACES.includes(b.surface) ? b.surface : null;
    const title = text(b.title, SETUPS.titleMax), notes = notesText(b.notes, SETUPS.notesMax);
    if (title.length < 2) return err('give it a name');
    if (badWord(title) || badWord(notes)) return err('please keep it clean', 422);
    const data = cleanSetup(b.data);
    if (!data) return err('not a setup from the game');
    const today = await env.DB.prepare('SELECT COUNT(*) AS n FROM setups WHERE steam_id = ? AND created > ?')
      .bind(me.steam_id, now - DAY).first();
    if (today && today.n >= SETUPS.perDay) return err(`${SETUPS.perDay} setups a day at most`, 429);
    const code = rand(10);
    await env.DB.prepare(`INSERT INTO setups (code, steam_id, car, track, surface, title, notes, data, public, votes, downloads,
        created, updated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?)`)
      .bind(code, me.steam_id, car, track, surface, title, notes, JSON.stringify(data), b.public ? 1 : 0, now, now).run();
    return json({ code });
  }

  const m = path.match(/^\/api\/setups\/([a-z0-9]{10})(?:\/(file|vote|edit|delete))?$/);
  if (!m || !CODE_RE.test(m[1])) return err('not found', 404);
  const code = m[1], action = m[2] || '';
  const row = await env.DB.prepare(`SELECT s.*, p.name, ${me ? '(SELECT v.stars FROM setup_votes v WHERE v.code = s.code AND v.steam_id = ?)' : 'NULL'} AS voted
      FROM setups s LEFT JOIN players p ON p.steam_id = s.steam_id WHERE s.code = ?`).bind(...(me ? [me.steam_id] : []), code).first();
  if (!row) return err('no such setup', 404);

  if (!action && !post) return json({ setup: rowOut(row, me, true) });
  if (action === 'file' && !post) {
    await env.DB.prepare('UPDATE setups SET downloads = downloads + 1 WHERE code = ?').bind(code).run();
    const name = (row.title.replace(/[^A-Za-z0-9 _-]+/g, '').trim().replace(/\s+/g, '-') || 'setup').slice(0, 40);
    return new Response(setupFile(row), { headers: { 'Content-Type': 'application/json; charset=utf-8',
      'Content-Disposition': `attachment; filename="${name}-${code}.acrsetup"`, 'Cache-Control': 'no-store' } });
  }
  if (!post) return err('not found', 404);
  const del = async () => {
    await env.DB.batch([env.DB.prepare('DELETE FROM setup_votes WHERE code = ?').bind(code),
      env.DB.prepare('DELETE FROM setups WHERE code = ?').bind(code)]);
    return json({ deleted: code });
  };
  if (action === 'delete' && admin) return del();       // the admin key, signed in or not
  const no = need(); if (no) return no;
  if (me.banned && action !== 'delete') return err('this account is banned', 403);
  if (action === 'vote') {
    const b = await req.json().catch(() => ({}));
    if (row.steam_id === me.steam_id) return err('not your own', 409);
    // (stars: 1 to 5, 0 takes them back; an app before 0.2.33 sends {up}: I like it, or no longer)
    const stars = b.stars === undefined ? (b.up !== false ? 5 : 0) : Number(b.stars);
    if (!Number.isInteger(stars) || stars < 0 || stars > 5) return err('stars: 1 to 5');
    const v = (await env.DB.batch([
      stars ? env.DB.prepare(`INSERT INTO setup_votes (code, steam_id, created, stars) VALUES (?, ?, ?, ?)
          ON CONFLICT (code, steam_id) DO UPDATE SET stars = excluded.stars, created = excluded.created`).bind(code, me.steam_id, now, stars)
        : env.DB.prepare('DELETE FROM setup_votes WHERE code = ? AND steam_id = ?').bind(code, me.steam_id),
      env.DB.prepare(`UPDATE setups SET votes = (SELECT COUNT(*) FROM setup_votes WHERE code = ?1),
        stars_sum = (SELECT COALESCE(SUM(stars), 0) FROM setup_votes WHERE code = ?1) WHERE code = ?1`).bind(code),
      env.DB.prepare('SELECT votes, stars_sum FROM setups WHERE code = ?').bind(code),
    ]))[2].results[0];
    return json({ votes: v.votes, stars: average(v.votes, v.stars_sum), rated: stars, voted: stars > 0 });
  }
  const mine = row.steam_id === me.steam_id;
  if (action === 'edit') {
    if (!mine) return err('not yours', 403);
    const b = await req.json().catch(() => ({}));
    const title = b.title == null ? row.title : text(b.title, SETUPS.titleMax);
    const notes = b.notes == null ? row.notes : notesText(b.notes, SETUPS.notesMax);
    if (title.length < 2) return err('give it a name');
    if (badWord(title) || badWord(notes || '')) return err('please keep it clean', 422);
    const pub = b.public == null ? row.public : (b.public ? 1 : 0);
    await env.DB.prepare('UPDATE setups SET title = ?, notes = ?, public = ?, updated = ? WHERE code = ?')
      .bind(title, notes, pub, now, code).run();
    return json({ ok: true });
  }
  if (action === 'delete') {
    if (!mine) return err('not yours', 403);
    return del();
  }
  return err('not found', 404);
}
