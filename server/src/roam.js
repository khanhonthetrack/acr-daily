// FREE ROAM in SAPPORO TEINE RALLY SCHOOL (the app's roam.py; the user, 17 Dec 2026: "timed stage challenges, which go
// on some leaderboard for fun"): each activity's board, every driver's best on it. No credits, nothing else hangs on it.
//   GET  /api/roam          {boards: {id: [{rank, steamId, name, value, car, at}] (TOP)}, mine: {id: value}}
//   POST /api/roam/score    {board, value, car}: kept when better than the driver's best (signed in)
// A board's kind: 'kmh' (a speed trap: the higher), 'pts' (a drift zone: the higher), 'ms' (a timed run: the lower),
// 'ms_hi' (airtime: the higher). Values out of what the school's roads allow are refused (BOARDS' lo / hi).

export const BOARDS = {
  'trap-connector': { kind: 'kmh', lo: 20, hi: 320 },
  'trap-tarmac': { kind: 'kmh', lo: 20, hi: 320 },
  'trap-gravel': { kind: 'kmh', lo: 20, hi: 320 },
  'trap-snow': { kind: 'kmh', lo: 20, hi: 320 },
  'drift-tarmac': { kind: 'pts', lo: 1, hi: 200000 },
  'drift-gravel': { kind: 'pts', lo: 1, hi: 200000 },
  'drift-snow': { kind: 'pts', lo: 1, hi: 200000 },
  // (the roads' lengths at 250 km/h are the shortest times allowed: 3965 m, 2472 m, 2939 m, 2000 m)
  climb: { kind: 'ms', lo: 57000, hi: 3600000 },
  'lap-tarmac': { kind: 'ms', lo: 35000, hi: 3600000 },
  'lap-gravel': { kind: 'ms', lo: 42000, hi: 3600000 },
  'lap-snow': { kind: 'ms', lo: 28000, hi: 3600000 },
  airtime: { kind: 'ms_hi', lo: 500, hi: 15000 },
};
export const TOP = 10;

const lower = (b) => BOARDS[b].kind === 'ms';

export async function roamApi(req, env, path, me, sameOrigin, now, deps) {
  if (path !== '/api/roam' && !path.startsWith('/api/roam/')) return null;
  const { json, err } = deps;
  if (path === '/api/roam' && req.method === 'GET') return json(await boards(env, me));
  if (path === '/api/roam/score' && req.method === 'POST') {
    if (!me) return err('sign in first', 401);
    if (!sameOrigin) return err('forbidden', 403);
    let b;
    try { b = await req.json(); } catch { return err('bad json'); }
    const id = b && typeof b.board === 'string' ? b.board : '';
    const def = BOARDS[id];
    if (!def) return err('no such board', 404);
    const v = Math.round(Number(b.value));
    if (!Number.isFinite(v) || v < def.lo || v > def.hi) return err('not a value this board takes');
    const car = typeof b.car === 'string' ? b.car.slice(0, 48) : '';
    const better = lower(id) ? 'excluded.value < roam_scores.value' : 'excluded.value > roam_scores.value';
    const r = await env.DB.prepare(`INSERT INTO roam_scores (board, steam_id, value, car, at) VALUES (?, ?, ?, ?, ?)
      ON CONFLICT (board, steam_id) DO UPDATE SET value = excluded.value, car = excluded.car, at = excluded.at
      WHERE ${better}`).bind(id, me.steam_id, v, car, now).run();
    return json({ ok: true, best: (r.meta && r.meta.changes) > 0 });
  }
  return err('not found', 404);
}

/** Every board's TOP, in one query, and my own bests. */
export async function boards(env, me) {
  const rows = (await env.DB.prepare(`SELECT r.board, r.steam_id, r.value, r.car, r.at, p.name FROM roam_scores r
    JOIN players p ON p.steam_id = r.steam_id WHERE p.banned = 0`).all()).results || [];
  const out = {};
  const mine = {};
  for (const id of Object.keys(BOARDS)) out[id] = [];
  for (const r of rows) {
    if (!out[r.board]) continue;
    out[r.board].push(r);
    if (me && r.steam_id === me.steam_id) mine[r.board] = r.value;
  }
  for (const id of Object.keys(out)) {
    out[id] = out[id].sort((a, b) => (lower(id) ? a.value - b.value : b.value - a.value) || a.at - b.at).slice(0, TOP)
      .map((r, i) => ({ rank: i + 1, steamId: r.steam_id, name: r.name, value: r.value, car: r.car || '', at: r.at }));
  }
  return { boards: out, mine };
}
