// What a request asks of the database, for one request in DB_METER (wrangler.toml; empty: none): one line in the log as it ends, read with
// `wrangler tail`: db {path, calls, asks (questions: a batch has several), ms (D1's own time), waited (ours, all calls added up), kb (the answers
// as JSON), refused, top: [[the question's first words, kb, ms]]}. Cloudflare's own figures come half an hour late and know neither the page nor
// the size (1 Jan 2027: "D1 DB is overloaded", and two fixes made without them that were not enough). No ids, names or values in it.

const cut = (sql) => String(sql).replace(/\s+/g, ' ').trim().slice(0, 90);
const bare = (path) => path.replace(/\/(?=[^/]*\d)[^/]+/g, '/*').replace(/\/[A-Za-z0-9_-]{16,}/g, '/*').slice(0, 60);

/** env for this request: its DB measured, or env itself. -> {env, done()}: done once the answer is made. */
export function metered(env, path, rand = Math.random) {
  const every = Number(env.DB_METER) || 0;
  if (!(every >= 1) || rand() * every >= 1) return { env, done() {} };
  const m = { calls: 0, asks: 0, ms: 0, waited: 0, kb: 0, refused: 0 }, top = [];
  const note = (sql, r) => {
    const kb = JSON.stringify((r && r.results) ?? r ?? null).length / 1024, ms = (r && r.meta && r.meta.duration) || 0;
    m.kb += kb; m.ms += ms; m.asks += 1;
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
  const DB = { of: env.DB, prepare: (sql) => statement(env.DB.prepare(sql), sql),
    batch: (list) => timed(() => env.DB.batch(list.map((x) => real.get(x).st)), (rs) => rs.forEach((r, i) => note(real.get(list[i]).sql, r))),
    exec: (sql) => env.DB.exec(sql) };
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
