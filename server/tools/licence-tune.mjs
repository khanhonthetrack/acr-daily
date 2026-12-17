// Licence medal times against real runs (src/licences.js LC.gold / LC.tune): fits each driver's pace and each test's
// difficulty over every best time timed start to finish (lc_runs), and prints how far each test's model (stageMs) is
// off, a suggested LC.tune line, and where the medal factors put the field. 14 Dec 2026 (the user: "adjust the medals,
// you can see my performance in r1-r3"): LC.tune for R1-R4 came from this fit.
//
//   npx wrangler d1 execute acr-daily --remote --json --command "SELECT test, steam_id, total_ms FROM lc_runs" > runs.json
//   node tools/licence-tune.mjs runs.json [--min 3]
import fs from 'node:fs';
import { LICENCES, LC, medalTimes, medalOf, stageMs, testId } from '../src/licences.js';

const args = process.argv.slice(2);
const minN = +(args[args.indexOf('--min') + 1] || 3) || 3;
let text = fs.readFileSync(args[0], 'utf8');
text = text.slice(text.indexOf('['));                 // (wrangler's upload progress before the JSON)
const rows = JSON.parse(text)[0].results.filter((r) => r.total_ms > 0);
const tests = new Map();
for (const lic of LICENCES) for (const t of lic.tests) tests.set(testId(lic, t), t);

// log(time / stageMs-without-tune) = driver + test, fitted by alternating means (test effects average 0 over the
// tests with at least minN drivers)
const base = (t) => stageMs({ ...t, tune: 1 });
const obs = rows.filter((r) => tests.has(r.test)).map((r) => ({ d: r.steam_id, t: r.test, y: Math.log(r.total_ms / base(tests.get(r.test))) }));
const drv = new Map(), tst = new Map();
for (const o of obs) { drv.set(o.d, 0); tst.set(o.t, 0); }
const mean = (a) => a.reduce((s, x) => s + x, 0) / (a.length || 1);
for (let it = 0; it < 200; it++) {
  for (const d of drv.keys()) drv.set(d, mean(obs.filter((o) => o.d === d).map((o) => o.y - tst.get(o.t))));
  for (const t of tst.keys()) tst.set(t, mean(obs.filter((o) => o.t === t).map((o) => o.y - drv.get(o.d))));
  const firm = [...tst.keys()].filter((t) => obs.filter((o) => o.t === t).length >= minN);
  const c = mean(firm.map((t) => tst.get(t)));
  for (const t of tst.keys()) tst.set(t, tst.get(t) - c);
  for (const d of drv.keys()) drv.set(d, drv.get(d) + c);
}
const pace = [...drv.values()].map(Math.exp).sort((a, b) => a - b);
const q = (p) => pace[Math.min(pace.length - 1, Math.floor(p * pace.length))];
console.log(`${obs.length} best times, ${drv.size} drivers, ${tst.size} tests`);
console.log(`drivers' pace (time / stageMs): fastest ${q(0).toFixed(3)}, quarter ${q(0.25).toFixed(3)}, median ${q(0.5).toFixed(3)}`);
console.log(`medal factors now: gold ${LC.gold}, silver ${LC.silver}, bronze ${LC.bronze}`);
console.log('\ntest         n  effect  tune now  suggested   gold/silver/bronze/none');
for (const [id, t] of tests) {
  const n = obs.filter((o) => o.t === id).length;
  if (!n) continue;
  const e = tst.get(id);
  const shrunk = Math.exp(e * n / (n + 2));           // (few drivers: towards 1)
  const m = medalTimes(t);
  const c = { gold: 0, silver: 0, bronze: 0, null: 0 };
  for (const r of rows.filter((x) => x.test === id)) c[medalOf(m, r.total_ms)]++;
  console.log(`${id.padEnd(12)} ${String(n).padStart(2)}  ${(e >= 0 ? '+' : '') + e.toFixed(3)}   ${(t.tune || 1).toFixed(2)}     ` +
    `'${id}': ${shrunk.toFixed(2)},   ${c.gold}/${c.silver}/${c.bronze}/${c.null}`);
}
