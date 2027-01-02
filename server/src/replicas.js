// D1's read replicas: copies of the database in other regions, which answer questions the main one (the primary) then needn't. One D1 database
// answers about 220 calls a second before it refuses some (1 Jan 2027, "D1 DB is overloaded"); this is what adds room, everything else only asks
// less. Off: REPLICA_SHARE (wrangler.toml) is "0", and then nothing here does anything. How to switch it on and off: docs/read-replicas.md.
//
// A copy is a little behind, mostly well under a second, and nothing says how much. So only what is looked at and may be a few seconds old is asked
// of it (LOOKS), and always of the primary:
//  - everything that isn't a GET, signing in, ranked and custom sessions, a driver's own events, credits, lobbies, messages;
//  - who the asker is (index.js playerFrom), and everything for whoever did something in the last half minute (acted): they see it done;
//  - what is built to be kept for everybody (cache.js cached): a board made from an old copy would stay for its 5 minutes, a closed day's 30 days;
//  - an answer that came out as "not found" or as an error (index.js fetch): the copy may not have it yet. Not one the copy refused as
//    overloaded: that would send the crowd to the primary, where the sessions are.

const LOOKS = [
  'leaderboard', 'stats', 'ranking', 'tt', 'tt/board', 'copilot/(?:board|ranking)', 'licences/board', 'career/(?:standings|quotes)',   // the boards
  'live', 'tt/live', 'copilot/live', 'events/\\d+/live', 'route',                                    // the live maps, and the road they are drawn on
  'runs/\\d+(?:/trace)?', 'tt/runs/\\d+/trace',
  'community', 'mod-cars', 'mods(?:/\\d+/(?:shot|reviews))?', 'liveries(?:/\\d+/shot)?',
  'drivers/\\d{17}',
];
const MAY = new RegExp(`^(?:/api/(?:${LOOKS.join('|')})|/d/\\d{17})$`);
/** May this be answered from a copy? (A hotseat driver's request, X-ACR-Seat: never.) */
export const mayBeOld = (req, path) => req.method === 'GET' && MAY.test(path) && !req.headers.has('X-ACR-Seat');
const shareOf = (env) => Number(env.REPLICA_SHARE) || 0;

// who did something just now: a mark in Cloudflare's copies where they are, as their own row's (index.js meCopy)
const ACTED_S = 30;
const near = () => (typeof caches !== 'undefined' && caches.default ? caches.default : null);
const actedCopy = (hash) => `https://acrdaily.com/_kept/acted/${hash}`;
/** The driver of this sign-in (its hash) has just done something: the primary answers them for ACTED_S. */
export const acted = async (env, hash) => shareOf(env) > 0 && near() && near()
  .put(actedCopy(hash), new Response('1', { headers: { 'Cache-Control': `max-age=${ACTED_S}` } })).catch((e) => console.error('acted', e));

/** env for this request: its DB asking a copy, for REPLICA_SHARE in 100 of what may be a little old; else env itself. On top of metered's and
 *  patient's. who(): the hash of the asker's sign-in, or null. */
export async function replicated(env, req, path, who, rand = Math.random) {
  if (!(rand() * 100 < shareOf(env)) || !mayBeOld(req, path) || !env.DB.withSession) return env;
  const hash = near() && await who(), did = hash && await near().match(actedCopy(hash)).catch(() => null);
  if (did) { await did.text(); return env; }             // (read: an open one holds one of the request's six connections)
  const DB = copyOf(env.DB);
  return new Proxy(env, { get: (t, k) => (k === 'DB' ? DB : t[k]) });
}

/** A database that asks a copy until toPrimary(), and has all the code asks of a D1 database. A session (D1's word) goes to whichever copy is near,
 *  passes a write on to the primary, and from then on answers with that write in it. Each statement is made for both, so one prepared before
 *  toPrimary() runs after it too. primary: the database as it was, for the one question that is never asked of a copy. */
function copyOf(db) {
  const session = db.withSession('first-unconstrained'), real = new WeakMap();
  let moved = false;
  const of = (x) => { const both = real.get(x); return both ? both[+moved] : x; };
  const statement = (...both) => {
    const x = { bind: (...a) => statement(...both.map((st) => st.bind(...a))) };
    for (const k of ['first', 'all', 'run', 'raw']) x[k] = (...a) => both[+moved][k](...a);
    real.set(x, both);
    return x;
  };
  return { of: db.of || db, primary: db, toPrimary() { const was = moved; moved = true; return !was; },
    prepare: (sql) => statement(session.prepare(sql), db.prepare(sql)),
    batch: (list) => (moved ? db : session).batch(list.map(of)),
    exec: (sql) => db.exec(sql) };                       // (a session has none)
}

/** From here on this request asks the primary. -> true when it asked a copy until now (so asking again may say something else). */
export const toPrimary = (env) => !!env.DB.toPrimary && env.DB.toPrimary();
/** What ask() finds, or, where a copy has nothing, what the primary has (and it stays there). For what is kept for others: "none" would be kept too. */
export const found = async (env, ask) => await ask() || (toPrimary(env) ? ask() : null);
