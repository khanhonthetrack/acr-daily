// What a request asks of the database, for one request in DB_METER (wrangler.toml; empty: none): one line in the log as it ends, read with
// `wrangler tail`: db {path, calls, asks (questions: a batch has several), ms (D1's own time), waited (ours, all calls added up), kb (the answers
// as JSON), refused, by: {region: questions answered there, "WEUR primary" the main database}, session: true when a copy was asked (src/replicas.js),
// top: [[the question's first words, kb, ms]]}. Cloudflare's own figures come half an hour late and know neither the page nor
// the size (1 Jan 2027: "D1 DB is overloaded", and two fixes made without them that were not enough). No ids, names or values in it.

const cut = (sql) => String(sql).replace(/\s+/g, ' ').trim().slice(0, 90);
const bare = (path) => path.replace(/\/(?=[^/]*\d)[^/]+/g, '/*').replace(/\/[A-Za-z0-9_-]{16,}/g, '/*').slice(0, 60);

/** env for this request: its DB measured, or env itself. -> {env, done()}: done once the answer is made. */
export function metered(env, path, rand = Math.random) {
  const every = Number(env.DB_METER) || 0;
  if (!(every >= 1) || rand() * every >= 1) return { env, done() {} };
  const m = { calls: 0, asks: 0, ms: 0, waited: 0, kb: 0, refused: 0, by: {} }, top = [];
  const note = (sql, r) => {
    const kb = JSON.stringify((r && r.results) ?? r ?? null).length / 1024, ms = (r && r.meta && r.meta.duration) || 0;
    const { served_by_region: region, served_by_primary: first } = (r && r.meta) || {};   // (none in wrangler dev, nor with raw())
    m.kb += kb; m.ms += ms; m.asks += 1;
    if (region) { const at = region + (first ? ' primary' : ''); m.by[at] = (m.by[at] || 0) + 1; }
    top.push([cut(sql), Math.round(kb), +ms.toFixed(1)]);
  };
  const timed = async (go, said) => {
    const at = Date.now();
    m.calls += 1;
    try { const r = await go(); said(r); return r; } catch (e) {
      if (/overloaded/.test(String(e))) m.refused += 1;
      throw e;
    } finally { m.waited += Date.now() - at; }
  };
  const real = new WeakMap();                          // (a statement of ours -> D1's own, for batch)
  const statement = (st, sql) => {
    const x = { sql, bind: (...a) => statement(st.bind(...a), sql) };
    for (const k of ['all', 'run', 'raw']) x[k] = (...a) => timed(() => st[k](...a), (r) => note(sql, r));
    // (all(), for its time: first() says none; the same answer, one column of it when asked for)
    x.first = async (col) => {
      const r = await timed(() => st.all(), (y) => note(sql, y)), row = r.results[0];
      return row === undefined ? null : col === undefined ? row : row[col];
    };
    real.set(x, { st, sql });
    return x;
  };
  const measured = (db) => ({ of: env.DB, prepare: (sql) => statement(db.prepare(sql), sql),
    batch: (list) => timed(() => db.batch(list.map((x) => real.get(x).st)), (rs) => rs.forEach((r, i) => note(real.get(list[i]).sql, r))),
    exec: (sql) => env.DB.exec(sql) });
  const DB = measured(env.DB);
  if (env.DB.withSession) DB.withSession = (from) => { m.session = true; return measured(env.DB.withSession(from)); };
  return { env: new Proxy(env, { get: (t, k) => (k === 'DB' ? DB : t[k]) }), done() {
    top.sort((a, b) => b[1] - a[1]);
    console.log('db ' + JSON.stringify({ path: bare(path), ...m, ms: +m.ms.toFixed(1), kb: Math.round(m.kb), top: top.slice(0, 4) }));
  } };
}

/** go(), and again a few times when D1 refused it as overloaded (it does for seconds at a time). Only for what may run twice. */
export async function whenBusy(go, { tries = 5, waitMs = 3000, sleep = (ms) => new Promise((r) => setTimeout(r, ms)) } = {}) {
  for (let n = 1; ; n++) {
    try { return await go(); } catch (e) {
      if (n >= tries || !/overloaded/.test(String(e))) throw e;
      await sleep(waitMs * n);
    }
  }
}

/** Several questions in one call: {name: its statement, or null for none} -> {name: its rows, [] for none}. (D1 refuses by the number of calls, and
 *  a batch is one: 1 Jan 2027.) None at all: no call. */
export async function askAll(env, asks) {
  const names = Object.keys(asks).filter((k) => asks[k]), out = Object.fromEntries(Object.keys(asks).map((k) => [k, []]));
  if (names.length) (await env.DB.batch(names.map((k) => asks[k]))).forEach((r, i) => { out[names[i]] = r.results; });
  return out;
}

// ---- a question D1 refused as overloaded, asked again for what a driver does (1 Jan 2027: one call in thirteen was refused, and a start, a finish
// or a sign-up asks several). Such a call never ran (Cloudflare: it fails before any SQL begins), so it may be asked again, a write too. Any
// other error (a timeout, a connection lost) may come after the write was done: never asked again.

/** What an app sends by itself every few seconds (positions, "I am open", a replay's commits): the next one is the second try. */
const TELLS = /^\/api\/(?:live|tt\/live|copilot\/live|events\/\d+\/live|presence|replays\/commit)$/;
export const tells = (method, path) => method === 'POST' && TELLS.test(path);

/** How long a request waits for a refused question: {tries: again so many times, budgetMs: this long in all}. What is only looked at is asked
 *  once (the looks are most of the load); the ranked ones once more with BUSY_GET_TRIES (wrangler.toml). The apps wait 10 s for a sign-up. */
export function patienceFor(env, method, path) {
  if (method === 'POST') return { tries: tells(method, path) ? 0 : 3, budgetMs: 4000 };
  const ranked = method === 'GET' && /^\/api\/(?:liverallies(?:\/.*)?|me\/events)$/.test(path);
  return { tries: ranked ? Number(env.BUSY_GET_TRIES) || 0 : 0, budgetMs: 1000 };
}

/** env for this request: each call of its DB refused as overloaded is asked again after about 0.7, 1.4 and 2.8 s (a refusal comes with others for
 *  half a second: no use before that), budgetMs of waiting in all, the refusals' own time with it (most come at once, but "queued for too long" is
 *  one too). No tries: env itself. Goes on top of metered's. */
export function patient(env, { tries = 0, waitMs = 700, budgetMs = 4000, sleep = (ms) => new Promise((r) => setTimeout(r, ms)), rand = Math.random, now = Date.now } = {}) {
  if (!(tries >= 1)) return env;
  let left = budgetMs;
  const again = async (go) => {
    for (let n = 1; ; n++) {
      const at = now();
      try { return await go(); } catch (e) {
        left -= now() - at;
        const ms = Math.min(left, Math.round(waitMs * 2 ** (n - 1) * (0.7 + 0.6 * rand())));
        if (n > tries || ms < waitMs / 2 || !/overloaded/.test(String(e))) throw e;
        left -= ms;
        await sleep(ms);
      }
    }
  };
  const real = new WeakMap();                          // (a statement of ours -> the one below, for batch)
  const statement = (st) => {
    const x = { bind: (...a) => statement(st.bind(...a)) };
    for (const k of ['first', 'all', 'run', 'raw']) x[k] = (...a) => again(() => st[k](...a));
    real.set(x, st);
    return x;
  };
  const DB = { of: env.DB.of || env.DB, prepare: (sql) => statement(env.DB.prepare(sql)),
    batch: (list) => again(() => env.DB.batch(list.map((x) => real.get(x) || x))), exec: (sql) => again(() => env.DB.exec(sql)) };
  return new Proxy(env, { get: (t, k) => (k === 'DB' ? DB : t[k]) });
}

// ---- the emergency switch: SHED (wrangler.toml), the addresses answered "busy" before anything asks the database
/** Never, listed or not: signing in, the ranked and custom sessions, a driver's own events. */
const KEPT = /^\/(?:auth|login|logout|q)(?:\/|$)|^\/api\/(?:me|liverallies|wrs|custom|events\/\d+)(?:\/|$)/;
/** ... and nothing an app or a page sends (a start, a finish, a sign-up), but for these, which start and end nothing. */
const MAY_MISS = /^\/api\/(?:presence|tt\/live|copilot\/live)$/;
export function shed(env, method, path) {
  if (!env.SHED || KEPT.test(path) || !(method === 'GET' || method === 'HEAD' || (method === 'POST' && MAY_MISS.test(path)))) return false;
  return String(env.SHED).split(',').map((x) => x.trim().replace(/\/+$/, '')).some((p) => p && (path === p || path.startsWith(p + '/')));
}
