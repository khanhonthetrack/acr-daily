// The World Rally Series' itineraries into SQL for the D1 table wrs_itineraries (migration 0086). The itineraries are
// secret until each event's Friday 00:00 UTC, so their file is kept OFF this repository (e.g. D:\ACR-Daily-private).
//
//   node tools/wrs_itinerary.mjs <itineraries.json> <out.sql>
//   npx wrangler d1 execute acr-daily --remote --file=<out.sql>      (from server/; --local --persist-to ... to test)
//
// itineraries.json: {rounds: [{season, round, name, stages: [{id, weather, time}] x 6}]}: each stage a game stage id
// (server/src/stages.js MENU_NAMES), a weather key (server/src/conditions.js WEATHER), 'HH:MM'; the event's places in
// the order of src/wrs.js CALENDARS (its tag: the stages SS1-SS3 in its first place, SS4-SS6 in its last).
// Write <out.sql> outside the repository too, and delete it after.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const src = (f) => pathToFileURL(path.join(here, '..', 'server', 'src', f)).href;
const { CALENDARS, placeOfId, WRS } = await import(src('wrs.js'));
const { MENU_NAMES } = await import(src('stages.js'));
const { WEATHER } = await import(src('conditions.js'));

const [file, out] = process.argv.slice(2);
if (!file || !out) { console.error('node tools/wrs_itinerary.mjs <itineraries.json> <out.sql>'); process.exit(2); }
if (path.resolve(out).startsWith(path.resolve(here, '..'))) { console.error('write the SQL outside the repository'); process.exit(2); }
const data = JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
const q = (s) => `'${String(s).replace(/'/g, "''")}'`;
const lines = [];
for (const r of data.rounds || []) {
  const c = (CALENDARS[r.season] || [])[r.round - 1];
  if (!c) throw new Error(`no event ${r.season}:${r.round} in src/wrs.js`);
  if (!Array.isArray(r.stages) || r.stages.length !== WRS.stages) throw new Error(`${c.name}: ${WRS.stages} stages`);
  const places = c.tag.split(' · ');
  r.stages.forEach((s, k) => {
    if (!MENU_NAMES[s.id]) throw new Error(`${c.name} SS${k + 1}: unknown stage ${s.id}`);
    if (!WEATHER[s.weather]) throw new Error(`${c.name} SS${k + 1}: unknown weather ${s.weather}`);
    if (!/^\d\d:\d\d$/.test(s.time)) throw new Error(`${c.name} SS${k + 1}: time HH:MM`);
    const want = places.length > 1 ? places[k < 3 ? 0 : places.length - 1] : places[0];
    if (placeOfId(s.id) !== want) throw new Error(`${c.name} SS${k + 1}: ${s.id} is not in ${want}`);
  });
  const stages = JSON.stringify(r.stages.map((s) => ({ id: s.id, weather: s.weather, time: s.time })));
  lines.push(`INSERT INTO wrs_itineraries (season, round, stages, updated) VALUES (${r.season}, ${r.round}, ${q(stages)}, ${Date.now()})
  ON CONFLICT (season, round) DO UPDATE SET stages = excluded.stages, updated = excluded.updated;`);
}
fs.writeFileSync(out, lines.join('\n') + '\n');
console.log(`${lines.length} itineraries -> ${out}`);
