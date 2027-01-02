// An evening for the budgets (test/budgets.test.mjs) and the simulator (test/sim/evening.mjs): the site's own worker and settings (wrangler.toml [vars]) on the
// fake D1, with drivers signed in, today's dailies and the time trial driven, leagues, a week of ranked sessions behind it and some full ones at the hour; and
// around it what Cloudflare adds: its locations, each with copies of its own, and many instances of the Worker, each with its own memory.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { fakeD1, sid } from '../faked1.mjs';

export const SITE = 'https://acrdaily.com', MIN = 60000, HOUR = 60 * MIN;
/** Round 3 of the preseason, its second session: the evening it all began (58 drivers, 1 Jan 2027, 20:00 UTC). */
export const EVENING = Date.UTC(2027, 0, 1, 20, 0), SESSION = 'wrs003b', CAR = 'Peugeot 206 WRC';

/** [vars] as they are deployed. */
export const vars = () => Object.fromEntries([...readFileSync(new URL('../../wrangler.toml', import.meta.url), 'utf8').matchAll(/^([A-Z][A-Z0-9_]*) = "([^"]*)"/gm)].map((m) => [m[1], m[2]]));
export const token = (i) => createHash('sha256').update('driver ' + i).digest('hex');
const hash = (t) => createHash('sha256').update(t).digest('hex');

// ------------------------------------------------------------------ the time

const RealDate = Date;
let at = null;
class SimDate extends RealDate { constructor(...a) { if (a.length || at == null) super(...a); else super(at); } static now() { return at == null ? RealDate.now() : at; } }
/** The clock everybody reads from now on (ms); null: the real one again. */
export function setTime(ms) { at = ms; globalThis.Date = ms == null ? RealDate : SimDate; }

// ------------------------------------------------------------------ what Cloudflare adds

/** Cloudflare's copies, each location its own (`here`), each for its max-age. */
export function edgeCaches() {
  const all = new Map(), url = (k) => String(k && k.url ? k.url : k);
  const copies = { here: '', all, default: {
    match: async (k) => { const x = (all.get(copies.here) || new Map()).get(url(k)); return x && x.until > Date.now() ? new Response(x.body, { status: x.status, headers: x.headers }) : undefined; },
    put: async (k, r) => {
      const age = /(?:s-maxage|max-age)=(\d+)/.exec(r.headers.get('Cache-Control') || '');
      if (!all.has(copies.here)) all.set(copies.here, new Map());
      all.get(copies.here).set(url(k), { body: await r.arrayBuffer(), status: r.status, headers: [...r.headers], until: Date.now() + 1000 * (age ? +age[1] : 0) });
    },
    delete: async (k) => (all.get(copies.here) || new Map()).delete(url(k)) } };
  return copies;
}

/** The worker as an app or a page reaches it: ask(path, {who, body, colo, instance}) -> {status, data, calls, asks} (calls to D1, and statements in them; what goes
 *  on behind the answer counts too). src: the folder of another version's server/src. Each instance: its own memory of what it read (src/cache.js, by its
 *  database) and of the mods (src/modset.js). */
export async function site(world, { src = new URL('../../src/', import.meta.url).href } = {}) {
  const worker = (await import(src + 'index.js')).default, { setMods, clearMods, modsAt } = await import(src + 'modset.js');
  const copies = edgeCaches(), instances = new Map(), D = world.env.DB;
  globalThis.caches = copies;
  let m = { calls: 0, asks: 0, sql: [] };
  const wrap = (st) => ({ sql: st.sql, args: st.args, bind: (...a) => wrap(st.bind(...a)),
    ...Object.fromEntries(['first', 'all', 'run'].map((k) => [k, async () => { m.calls += 1; m.asks += 1; m.sql.push(st.sql); return st[k](); }])) });
  const database = () => ({ prepare: (sql) => wrap(D.prepare(sql)), batch: async (l) => { m.calls += 1; m.asks += l.length; m.sql.push(l.map((x) => x.sql).join('; ')); return D.batch(l); } });
  return async function ask(path, { who = null, body, method, colo = 'LHR', instance = 0, app = '0.3.2' } = {}) {
    const key = `${colo}/${instance}`;
    if (!instances.has(key)) instances.set(key, { env: { ...world.env, DB: database() }, mods: 0 });
    const me = instances.get(key), behind = [];
    copies.here = colo;
    if (Date.now() - me.mods < MIN) setMods(null, me.mods); else clearMods();       // (a minute old: read again. No mods in this world: no matter which)
    m = { calls: 0, asks: 0, sql: [] };
    const r = await worker.fetch(new Request(SITE + path, { method: method || (body ? 'POST' : 'GET'), redirect: 'manual', ...(body ? { body: JSON.stringify(body) } : {}),
      headers: { ...(app ? { 'User-Agent': `ACR-Daily/${app} public` } : {}), 'X-ACR-Legs': '1', ...(body ? { 'Content-Type': 'application/json' } : {}),
        ...(who ? { Authorization: 'Bearer ' + token(who) } : {}) } }), me.env, { waitUntil: (p) => behind.push(p) });
    const text = await r.text();
    while (behind.length) await Promise.allSettled(behind.splice(0));
    me.mods = modsAt();
    let data = null;
    try { data = JSON.parse(text); } catch { /* (a page, a picture) */ }
    return { status: r.status, data, calls: m.calls, asks: m.asks, sql: m.sql };
  };
}

// ------------------------------------------------------------------ the evening

/** -> {env, db, sessions: [{series, starts, drivers: [who..]}], run ids..}. apps: so many drivers signed in; sessions: full at the hour, `drivers` in each
 *  (the first the World Rally Series', the others CUSTOM events). src as above. */
export async function evening({ apps = 60, sessions = 1, drivers = 20, src = new URL('../../src/', import.meta.url).href } = {}) {
  const { MENU_NAMES } = await import(src + 'stages.js'), { weekOf } = await import(src + 'timetrial.js');
  const f = fakeD1({ ...vars(), DB_METER: '' }), { db } = f, now = EVENING, today = '2027-01-01', N = Math.max(apps, sessions * drivers);
  const many = (sql, rows) => { const st = db.prepare(sql); db.exec('BEGIN'); for (const r of rows) st.run(...r); db.exec('COMMIT'); };
  const each = (n, fn) => Array.from({ length: n }, (_x, i) => fn(i + 1));
  many('INSERT INTO players (steam_id, name, created, country) VALUES (?, ?, ?, ?)', each(N, (i) => [sid(i), 'Driver ' + i, now - 30 * 24 * HOUR, ['es', 'pl', 'fr', 'gb'][i % 4]]));
  many('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)', each(N, (i) => [hash(token(i)), sid(i)]));
  many('INSERT INTO ratings (steam_id, rating, races, peak, updated) VALUES (?, ?, 5, 1700, 0)', each(Math.round(N * 0.6), (i) => [sid(i), 1400 + (i * 37) % 400]));
  // the game's stages, all with a road
  const places = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
  const stages = Object.entries(MENU_NAMES).flatMap(([id, name]) => { const p = id.match(/^(Alsace|Greece|MonteCarlo|Weles|Sweden)/); return p ? [{ id, track: `${places[p[1]]} ${name}` }] : []; });
  many('INSERT OR IGNORE INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[[0,0],[100,100],[200,300]]\', 7000, 0, ?)', stages.map((s) => [s.track, s.id]));
  // today's dailies and the week's time trial, driven by most
  const RUN = `INSERT INTO runs (date, slot, steam_id, track, car, status, clock_ms, resets, total_ms, created, started_at, trace, splits) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, '[1,2,3]')`;
  const wales = stages.filter((s) => s.track.startsWith('Wales')), trace = JSON.stringify([[0, 0, 0, 0, 0, 0, 0], [1000, 5, 5, 60, 0, 1000, 300]]);
  for (const slot of [1, 2]) {
    db.prepare('INSERT INTO schedule (date, slot, track, car, weather, time) VALUES (?, ?, ?, ?, ?, ?)').run(today, slot, wales[slot].track, 'Skoda Fabia RS Rally2', 'Clear', '12:00');
    many(RUN, each(Math.round(N * 0.6), (i) => [today, slot, sid(i), wales[slot].track, 'Skoda Fabia RS Rally2', i % 9 ? 'finished' : 'dnf', 200000 + 97 * i, i % 9 ? 200000 + 97 * i : null, now - 5 * HOUR, now - 5 * HOUR - 300000,
      i === 5 ? null : trace]));                       // (5th on the board, and no trace: each app asked for it at each look, 1 Jan 2027)
  }
  const week = weekOf(now);
  for (const slot of [1, 2]) {
    many(`INSERT INTO tt_runs (week, slot, steam_id, track, car, status, clock_ms, resets, total_ms, started_at, created, trace) VALUES (?, ?, ?, ?, ?, 'finished', ?, 0, ?, ?, ?, ?)`,
      each(Math.round(N * 0.3), (i) => [week, slot, sid(i), wales[slot + 2].track, 'Skoda Fabia RS Rally2', 210000 + 91 * i, 210000 + 91 * i, now - 6 * HOUR, now - 6 * HOUR, trace]));
  }
  // leagues: 24, each with an event under way and one to come, every driver in two of them
  const list = JSON.stringify(wales.slice(0, 4).map((s, k) => ({ track: s.track, day: 1, service: !k, weather: 'Clear', time: `1${k}:00` })));
  many("INSERT INTO leagues (id, name, owner, public, code, created, kind) VALUES (?, ?, ?, 1, ?, 0, 'league')", each(24, (i) => [`league${String(i).padStart(2, '0')}`, 'League ' + i, sid(i), 'CODE' + i]));
  many("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES (?, ?, 0, 'member')", each(N, (i) => [0, 7].map((k) => [`league${String(1 + (i + k) % 24).padStart(2, '0')}`, sid(i)])).flat());
  many(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created) VALUES (?, ?, 'Wales', 'Skoda Fabia RS Rally2', '{}', ?, ?, ?, 0)`,
    each(24, (i) => [[-24, 24], [30, 60]].map(([a, b]) => [`league${String(i).padStart(2, '0')}`, `Round ${a > 0 ? 2 : 1}`, list, now + a * HOUR, now + b * HOUR])).flat());
  many("INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated) VALUES (?, ?, 'Skoda Fabia RS Rally2', 'finished', 4, ?, ?, ?)",
    each(Math.round(N * 0.3), (i) => [1 + 2 * ((i + 1) % 24), sid(i), 900000 + i, now - 9 * HOUR, now - 8 * HOUR]));
  // what else the app's list of events has: a season with a class lock, rallies that hide their stages, a 1V1 for every other driver, the career's round for
  // every third (with 2, 12 or 14, 24 ... all of it: RICH)
  many("INSERT INTO league_seasons (id, league_id, name, points, power, created, class_lock) VALUES (?, ?, 'Season', ?, '[]', 0, 1)", each(8, (i) => [i, `league${String(i).padStart(2, '0')}`, '{"table":[25,18,15],"finisher":1}']));
  db.exec("UPDATE league_events SET season_id = CAST(substr(league_id, 7) AS INTEGER) WHERE CAST(substr(league_id, 7) AS INTEGER) <= 8");
  const event = (league, name, only = null, hide = null) => Number(db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created, only_ids, hide)
    VALUES (?, ?, 'Wales', 'Skoda Fabia RS Rally2', '{}', ?, ?, ?, 0, ?, ?)`).run(league, name, list, now - HOUR, now + 30 * HOUR, only, hide).lastInsertRowid);
  const holder = (id, kind, owner) => db.prepare('INSERT INTO leagues (id, name, owner, public, code, created, kind) VALUES (?, ?, ?, 1, ?, 0, ?)').run(id, id, sid(owner), 'X' + id, kind);
  for (let i = 1; i <= 8; i++) { holder(`rally${i}00`, 'event', i); event(`rally${i}00`, 'Rally ' + i, null, i % 2 ? '{"weather":true,"times":true,"stages":true}' : null); }
  db.exec('BEGIN');
  for (let i = 2; i < N; i += 2) {
    const id = `h2h${String(i).padStart(5, '0')}`, two = [sid(i), sid(i - 1)];
    holder(id, 'h2h', i);
    event(id, '1V1', JSON.stringify(two));
    for (const x of two) db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES (?, ?, 0, 'member')").run(id, x);
  }
  db.exec('COMMIT');
  holder('career01', 'league', 1);
  db.prepare("INSERT INTO career_rounds (event_id, kind, season, tier, champ, no, created) VALUES (?, 'preseason', 0, 'rookie', 'rookie-m', 1, 0)").run(event('career01', 'New Year Warm-Up'));
  const inCareer = each(Math.floor(N / 3), (i) => sid(3 * i - 1));
  many("INSERT INTO career_drivers (steam_id, champ, started, updated) VALUES (?, 'rookie-m', 0, 0)", inCareer.map((x) => [x]));
  many("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES ('career01', ?, 0, 'member')", inCareer.map((x) => [x]));
  // a week of hourly sessions behind it, ten drivers in each, all of them done
  const { liveFrom, sessionsBetween } = await import(src + 'liverallies.js');
  for (const { series, starts } of sessionsBetween(now - 40 * HOUR, now - 3 * HOUR, liveFrom(f.env))) {
    const who = each(10, (i) => sid(1 + (i * 7 + Math.floor(starts / HOUR)) % N));
    const id = Number(db.prepare(`INSERT INTO league_events (league_id, name, rally, car, rules, stages, opens, closes, created, only_ids) VALUES (?, 'Ranked', 'Wales', NULL, ?, ?, ?, ?, 0, ?)`)
      .run('live' + series.key.slice(0, 4), JSON.stringify({ live: { series: series.key, starts } }), JSON.stringify(JSON.parse(list).slice(0, 3)), starts, starts + 105 * MIN, JSON.stringify([...new Set(who)])).lastInsertRowid);
    db.prepare('INSERT INTO live_sessions (series, starts, event_id, created) VALUES (?, ?, ?, ?)').run(series.key, starts, id, starts);
    many("INSERT OR IGNORE INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated) VALUES (?, ?, 'Skoda Fabia RS Rally2', 'finished', 3, ?, ?, ?)", who.map((w, k) => [id, w, 800000 + k, starts, starts + HOUR]));
  }
  // the sessions at the hour: their sign-ups (published by the first look after it, as ever)
  const ids = (p) => wales.filter((r) => r.id.startsWith(p)).map((r) => r.id), some = stages.filter((s) => /^(Wales|Monte Carlo|Alsace)/.test(s.track));
  db.prepare('INSERT INTO wrs_itineraries (season, round, stages, updated) VALUES (0, 3, ?, 0)').run(JSON.stringify((ids('').length >= 6 ? ids('') : some.map((s) => s.id)).slice(0, 6)
    .map((id, i) => ({ id, weather: 'Clear', time: `${9 + i}:00`.padStart(5, '0') }))));
  const full = each(sessions, (k) => ({ series: k === 1 ? SESSION : 'cu' + k, starts: now, drivers: each(drivers, (i) => (k - 1) * drivers + i) }));
  for (const [k, s] of full.entries()) {
    if (k) {
      db.prepare(`INSERT INTO custom_events (id, owner, name, spec, starts, signup_from, open_ms, first_ms, turn_ms, gap_ms, break_ms, max_drivers, code, created, updated)
        VALUES (?, ?, ?, ?, ?, ?, 9000000, 180000, 20000, 0, 120000, 200, ?, 0, 0)`).run(k + 1, sid(1), 'Custom ' + (k + 1), JSON.stringify({ rally: 'Wales', car: CAR, rules: {}, stages: JSON.parse(list) }), now, now - 24 * HOUR, 'C' + k);
    }
    many('INSERT INTO live_signups (series, starts, steam_id, car, at) VALUES (?, ?, ?, ?, ?)', s.drivers.map((w) => [s.series, s.starts, sid(w), CAR, now - 20 * MIN + w]));
  }
  return { ...f, today, week, sessions: full, runs: db.prepare('SELECT id FROM runs WHERE total_ms IS NOT NULL ORDER BY slot, total_ms').all().map((r) => r.id),
    ttRuns: db.prepare('SELECT id FROM tt_runs ORDER BY total_ms').all().map((r) => r.id) };
}
