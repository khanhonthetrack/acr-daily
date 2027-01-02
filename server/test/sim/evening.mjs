// A full evening against the fake D1: so many apps and ranked sessions, each asking as often as the real ones do, and how many calls and statements a second that is
// for the database, by route. Not run by npm test. From server/:
//
//   node test/sim/evening.mjs                                          450 apps, one session of 58 drivers, half an hour after its start (1 Jan 2027, 20:30 UTC)
//   node test/sim/evening.mjs --apps 900 --sessions 3 --drivers 100    before a big weekend
//   node test/sim/evening.mjs --vars "LIVE_SEND_S=10 SHED=/api/career" what a setting of wrangler.toml would give, before it is deployed
//   node test/sim/evening.mjs --src /tmp/old/server/src/               another version's worker, the same evening (git -C .. archive <commit> server | tar -x -C /tmp/old)
//   ... --from 30 (minutes after the hour) --minutes 3 (looked at) --stage 300 (seconds a stage takes) --top 30 (routes printed) --seed 1
//
// It takes a minute or two. How good it is: with the worker of before that evening's first changes (23fa9498) it asks for 390 calls a second; 330 to 360 were
// served then, and 8 % more refused (docs/database-load.md).
//
// How often: the timers are the app's own (client/acr_daily, the constants named below) and, for a ranked session, what the server says (pollS). What has no timer
// (a page opened, a ghost fetched, a run sent) and how many have a page open is from the 2,414 requests of 1 Jan 2027, 20:42 UTC, with 445 apps open.
// The database here refuses nothing and is never slow: what comes out is what is asked for, not what a busy D1 would still serve.
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';
import { EVENING, evening, setTime, site } from './world.mjs';

const { values: o } = parseArgs({ options: Object.fromEntries(Object.entries({ apps: '450', sessions: '1', drivers: '58', from: '30', minutes: '3', stage: '300', top: '30', seed: '1', src: '', vars: '' })
  .map(([k, d]) => [k, { type: 'string', default: d }])) });
const [APPS, SESSIONS, DRIVERS, FROM, MINUTES, STAGE, TOP] = ['apps', 'sessions', 'drivers', 'from', 'minutes', 'stage', 'top'].map((k) => Number(o[k]));
const src = o.src ? pathToFileURL(o.src.replace(/\/*$/, '/')).href : undefined;
let seed = Number(o.seed);
const rand = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
const pick = (l) => l[Math.floor(rand() * l.length)];

// Where the requests come in (1 Jan 2027, 20:00-20:50 UTC), 68 locations; about 900 instances of the Worker, as they are spread
const COLOS = [['MAD', 28.5], ['WAW', 9.8], ['MRS', 8.8], ['CDG', 7.5], ['VIE', 5], ['LHR', 4.9], ...Array.from({ length: 62 }, (_x, i) => ['C' + i, 0.57])];
const INSTANCES = 900, ALL = COLOS.reduce((a, [, p]) => a + p, 0);
const colo = () => { let x = rand() * ALL; for (const [c, p] of COLOS) if ((x -= p) <= 0) return c; return 'MAD'; };
const inOne = new Map(COLOS.map(([c, p]) => [c, Math.max(1, Math.round(INSTANCES * p / ALL))]));

setTime(EVENING);
const w = await evening({ apps: APPS, sessions: SESSIONS, drivers: DRIVERS, src });
Object.assign(w.env, Object.fromEntries(o.vars.split(/\s+/).filter(Boolean).map((x) => x.split(/=(.*)/s).slice(0, 2))));
const ask = await site(w, { src });
const apps = Array.from({ length: Math.max(APPS, SESSIONS * DRIVERS) }, (_x, i) => ({ who: i + 1, colo: colo() }));

// ------------------------------------------------------------------ the clock: what is to do in each second

const todo = new Map();
let sec = 0;                                           // (since the hour)
const START = FROM * 60, END = START + MINUTES * 60, WARM = START - 90;   // all the apps from WARM on (the copies filled), counted from START
const then = (s, fn) => { const t = Math.max(sec + 1, Math.round(s)); if (t < END) (todo.get(t) || todo.set(t, []).get(t)).push(fn); };
const every = (s, fn, first = WARM + rand() * s) => then(first, async function go() { then(sec + (typeof s === 'function' ? s() : s), go); await fn(); });

const seen = new Map();
const bare = (p) => p.split('?')[0].replace(/\/(?=[^/]*\d)[^/]+/g, '/*');
async function call(app, path, body = null) {
  const r = await ask(path, { who: app.out ? null : app.who, body, colo: app.colo, instance: Math.floor(rand() * inOne.get(app.colo)), app: app.page ? null : '0.3.2' });
  if (sec >= START) {
    const k = `${body ? 'POST' : 'GET'} ${bare(path)}`, x = seen.get(k) || seen.set(k, { n: 0, calls: 0, asks: 0, bad: 0 }).get(k);
    x.n += 1; x.calls += r.calls; x.asks += r.asks; x.bad += r.status >= 400 && !(r.status === 404 && /trace|shot/.test(path)) ? 1 : 0;
    if (r.status >= 400) x.why = `${r.status} ${(r.data && r.data.error) || ''}`;
  }
  return r;
}

// ------------------------------------------------------------------ a driver in a ranked session

const S = (s) => `/api/liverallies/${s.series}/${s.starts}`;
let onStage = 0;
function driver(app, s) {
  let busy = false, rid = 0;
  const look = async () => {
    const quiet = sec < WARM;                          // (nobody counts yet: only the looks that matter)
    const { data: v } = await call(app, S(s));
    const next = v && v.me && v.me.next, now = EVENING + sec * 1000;
    if (next && next.state === 'turn' && !busy) await drive(v, next.no);
    then(sec + (quiet && !busy ? Math.max(5, next && next.estAt > now ? Math.min(60, (next.estAt - now) / 1000) : 20) : (v && v.pollS) || 15), look);
  };
  const drive = async (v, no) => {
    busy = true;
    const at = EVENING + sec * 1000, ev = `/api/events/${v.eventId}`;
    const r = await call(app, `${ev}/${no ? 'begin' : 'start'}`, { no, car: v.me.car, at, serverAt: at });
    if (r.status >= 400) { busy = false; return; }
    onStage += 1;
    const ends = sec + STAGE * (0.8 + 0.4 * rand()), took = Math.round((ends - sec) * 1000);
    if (ends > WARM) {
      const b = await call(app, '/api/replays/begin', { kind: 'event', ref: `event:${v.eventId}:${no}`, track: v.event.stages[no].track, car: v.me.car, clockMs: 0, key: 'ab'.repeat(32) });
      let n = 0;
      rid = b.data && b.data.rid;
      const on = (s2, fn) => every(s2, async () => { if (sec < ends) await fn(); }, Math.max(sec + 1 + rand() * s2, WARM));
      on(+w.env.LIVE_SEND_S, () => call(app, `${ev}/live`, { no, x: sec, z: 5, progress: 0.5, totalMs: 1000 * sec, state: 'live' }));          // (wrangler.toml)
      on(10, () => call(app, '/api/replays/commit', { rid, n: ++n, count: n * 100, hash: 'cd'.repeat(32), clockMs: n * 10000 }));   // replays.py COMMIT_S
    }
    then(ends, async () => {
      onStage -= 1;
      busy = false;
      const now = EVENING + sec * 1000;
      if (rand() < 0.02) { await call(app, `${S(s)}/dnf`, { no, reason: 'retired' }); return; }
      await call(app, `${ev}/stage`, { no, timeMs: took, penaltyMs: 0 });
      if (no + 1 < v.event.stages.length) await call(app, `${S(s)}/queue`, { no: no + 1, finishedAt: now });
    });
  };
  then(1 + rand() * 10, look);
}

// ------------------------------------------------------------------ an app that is open

const q = (p) => p.replace('{run}', () => w.runs[Math.floor(rand() * 12)]).replace('{tt}', () => w.ttRuns[Math.floor(rand() * 40)]).replace('{ev}', () => 1 + Math.floor(rand() * 48)).replace('{d}', '2027-01-01').replace('{w}', w.week);
/** What is asked now and then, by nobody's clock (a second, all 445 apps together): over and above the timers below. */
const SOMETIMES = [['/api/runs/{run}/trace', 4.2], ['/api/tt/runs/{tt}/trace', 3.1], ['/api/mods/1/shot', 2.4], ['/api/tt/board?week={w}&slot=1', 2], ['/api/copilot', 0.9], ['/api/challenges/today', 0.8], ['/api/tt', 0.8],
  ['/api/me/events', 0.7], ['/api/leagues', 0.7], ['/api/licences', 0.7], ['/api/supporters', 0.7], ['/api/remixers', 0.6], ['/api/events/{ev}', 0.6], ['/api/casual', 0.6], ['/api/version', 0.5],
  ['/api/events/live', 0.5], ['/api/liveries', 0.5], ['/api/me', 0.4], ['/api/copilot/board', 0.4], ['/api/routes', 0.35], ['/api/roam', 0.3], ['/api/career', 0.3], ['/api/drivers/76561198000000001', 0.3], ['/api/custom', 0.25]];
const PAGES = [['/api/events/{ev}/live', 1.4], ['/api/live?date={d}&slot=1', 1.1]];   // (browsers, not signed in)
for (const app of apps.slice(0, APPS)) {
  const game = rand() < 0.77, mine = app.who <= SESSIONS * DRIVERS, id = { id: String(app.who).padStart(32, '0') };
  const timer = (s, path, body) => every(s, () => call(app, q(path), body));
  timer(120, '/api/presence', id);                                                                            // presence.js EVERY_S
  for (const slot of [1, 2]) every(+w.env[game ? 'BOARD_S' : 'BOARD_IDLE_S'], async () => {                                            // (wrangler.toml)
    await call(app, `/api/leaderboard?slot=${slot}`);
    if (slot === 1) await call(app, `/api/runs/${w.runs[4]}/trace`);                                          // (one of the six best has no trace: asked for again at each look)
  });
  every(300, async () => { await call(app, '/api/me/events'); await call(app, '/api/leagues'); });            // leagueui.py LEAGUES_EVERY_MIN
  timer(300, '/api/inbox/unread');                                                                            // inboxui.py INBOX_EVERY_MIN
  timer(600, '/api/challenges/today');                                                                        // app.py CHALLENGE_EVERY_MIN
  timer(600, '/api/credits');                                                                                 // app.py CREDITS_EVERY_MIN
  timer(600, '/api/replays/wanted');                                                                          // replayui.py POLL_S
  timer(900, `/api/drivers/76561198000000001`);                                                               // tabsui.py DRIVER_EVERY_MIN
  timer(1800, '/api/tt');                                                                                     // ttui.py TT_EVERY_MIN
  const open = mine || rand() < 0.08;                                                                         // RANKED on screen
  timer(open ? 60 : 300, '/api/liverallies');                                                                 // liverallyui.py INFO_EVERY_S, app.py LR_EVERY_MIN
  if (open && !mine) for (const s of w.sessions) timer(15, S(s));                                             // ig_ranked.py WATCH_POLL_S
  if (mine && rand() < 0.11) timer(4, S(w.sessions[Math.floor((app.who - 1) / DRIVERS)]) + '/chat?after=0');  // its chat (LIVE.chat.pollS)
  if (rand() < 0.36) timer(30, '/api/community');                                                             // DOWNLOADS on screen (communityui.py look_mods)
  if (rand() < 0.04) for (const slot of [1, 2]) timer(8, `/api/live?date={d}&slot=${slot}`);                  // ig_daily.py LIVE_EVERY_S
  if (rand() < 0.067) for (const slot of [1, 2]) timer(8, `/api/tt/live?week={w}&slot=${slot}`);
  if (!mine && rand() < 0.03) timer(+w.env.LIVE_SEND_S, '/api/tt/live', { challengeId: `tt:${w.week}/1`, x: 1, z: 1, progress: 0.5, totalMs: 1000, state: 'live' });   // (on a time trial or daily stage)
}
const some = APPS / 445;
for (const [list, page] of [[SOMETIMES, false], [PAGES, true]]) {
  for (const [path, perS] of list) every(() => Math.max(1, -Math.log(1 - rand()) / (perS * some)), () => { const a = pick(apps); return call(page ? { ...a, out: true, page } : a, q(path)); }, WARM + rand() / perS);
}
for (const s of w.sessions) for (const who of s.drivers) driver(apps[who - 1], s);

// ------------------------------------------------------------------ run it

const began = performance.now();
let driving = 0;
for (; sec < END; sec++) {
  const list = todo.get(sec);
  todo.delete(sec);
  if (sec >= START) driving += onStage;
  for (const [i, fn] of (list || []).entries()) { setTime(EVENING + sec * 1000 + Math.min(999, i)); await fn(); }
}
setTime(null);

const S_ = MINUTES * 60, all = { n: 0, calls: 0, asks: 0, bad: 0 }, f = (x, d = 1) => x.toFixed(d).padStart(7);
for (const x of seen.values()) for (const k of Object.keys(all)) all[k] += x[k];
console.log(`${APPS} apps, ${SESSIONS} session(s) of ${DRIVERS} drivers, ${FROM} to ${FROM + MINUTES} minutes after the start (${Math.round(driving / S_)} on a stage); ${((performance.now() - began) / 1000).toFixed(0)} s to work out\n`);
console.log('  req/s  calls/s   stmt/s  calls each  route');
const row = (name, x) => console.log(`${f(x.n / S_)}  ${f(x.calls / S_)}  ${f(x.asks / S_)}     ${f(x.calls / x.n)}  ${name}${x.why && x.bad / x.n > 0.05 ? `   (!) ${Math.round(100 * x.bad / x.n)} % refused: ${x.why}` : ''}`);
for (const [k, x] of [...seen].sort((a, b) => b[1].calls - a[1].calls).slice(0, TOP)) row(k, x);
row('ALL', all);
console.log(`\nThe database begins to refuse at about 220 calls a second and serves about 340 at most (docs/database-load.md): ${Math.round(100 * all.calls / S_ / 220)} % of where it begins.`);
process.exit(0);
