// World Rally Series '27 art: the events (server/src/wrs.js: names, places, dates, colours) into data.js for art.html.
// Run from the repository's root: node tools/wrs_art/make_data.mjs. No stages: they stay secret until each event's
// itinerary is out (the posters' looks are art.html's own RECIPES).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const wrs = await import(pathToFileURL(path.join(here, '..', '..', 'server', 'src', 'wrs.js')).href);
const rounds = [];
for (const s of wrs.SEASONS.filter((x) => wrs.CALENDARS[x.no])) {
  for (const r of wrs.roundsOf(s.no)) {
    rounds.push({ id: r.id, season: s.no, counts: s.counts, no: r.no, name: r.name, accent: r.accent, from: r.from,
      places: r.places, surfaces: r.surfaces });
  }
}
const out = `// made by make_data.mjs: do not edit\nwindow.WRS_DATA = ${JSON.stringify({ rounds })};\n`;
fs.writeFileSync(path.join(here, 'data.js'), out);
console.log(rounds.length, 'rounds', (out.length / 1024).toFixed(1), 'KB');
