// The zip a maker starts from (/mods/submit; the user, 31 Dec 2026: "potentially with what you ideally want, maybe a zip template"): a folder with the
// place for the mod's files, a sheet (mod.json) that fills the form in by itself (src/modfile.js sheetIn), a read-me for the drivers, a licence that lets
// them drive it, and the list it is checked by. Made here as it is asked for: nothing to keep in step by hand. In English, as the game's tools are.

import { GAME_BUILD } from './mods.js';

const lines = (...l) => l.join('\r\n') + '\r\n';

const SHEET = {
  stage: { kind: 'stage', name: '<the stage, as drivers will know it>', version: '1.0', made_by: '<you>', country_or_region: '<Wales>', surface: '<Tarmac, Gravel, Snow or Mixed>',
    description: '<what is it like to drive? where is it?>', stages: [{ id: '<leave it: the form finds it>', name: '<one name for each stage in it>' }], game_build: '', page: '' },
  car: { kind: 'car', name: '<the car, with its year>', version: '1.0', made_by: '<you>', description: '<what is it, and which car is it built from?>', game_build: '', page: '' },
};
const STEPS = {
  stage: ['1. Rename the folder: the name of your stage and its version, like HafrenSouth-1.0.',
    '2. Put your .pak, .ucas and .utoc files into "files". The file with the stage list too, if your tool',
    '   makes one on its own (worldlaps: worldlaps_menu_999_P). ACR Builder stages need none.',
    '3. Fill in mod.json: put your words in place of everything in < >. It fills in the form for you.',
    '4. Add a screenshot from the game beside mod.json and call it cover.jpg.',
    '5. Write a few lines for the drivers in README.txt, and read LICENSE.txt.',
    '6. Go through CHECKLIST.txt.',
    '7. Delete this file and the note in "files". Zip the folder as a .zip (not .7z, not .rar).',
    '   Bigger than 2 GB? Use 7-Zip: the zip Windows makes can\'t be opened by most programs.',
    '8. Send it: https://acrdaily.com/mods/submit'],
};
STEPS.car = STEPS.stage.map((s) => s.replace('the name of your stage and its version, like HafrenSouth-1.0', 'the name of your car and its version, like Escort-1.0')
  .replace(' The file with the stage list too, if your tool', '')).filter((s) => !/makes one on its own/.test(s));
const LIST = {
  stage: ['MUST: it goes back to you without these', '', '[ ] One .zip with one mod in it. No second version to pick from, no installer, no program.',
    '[ ] The stage list is in it, so the game shows the stage.', '[ ] I installed this very zip in a game without my other copies of the stage.',
    '[ ] I drove every stage in it from start to finish, without a respawn, and went back to the menu.', '[ ] Nobody and nothing stands where a car has to go: no marshal at the start or the stop,',
    '    no bale or fence on the road.', '[ ] The pace notes are right, and go on to the finish.', '[ ] It has a name of its own, in the game too. Not "New stage" or "Nuova Speciale".',
    '[ ] It is my work, or I may share it, and README.txt says whose work is in it.', '', 'GOOD TO HAVE', '', '[ ] Under 2 GB.', '[ ] The same stage id as in the version before, and a higher version number.',
    '[ ] It works beside other mods (ACR Launcher, a second stage).', '[ ] Barriers or trees where a car would fall off the map.'],
  car: ['MUST: it goes back to you without these', '', '[ ] One .zip with one car in it. No second version to pick from, no installer, no program.', '[ ] It is a car of its own. It does not change one of the game\'s cars.',
    '[ ] I installed this very zip in a game without my other copies of the car.', '[ ] I drove it from start to finish on a stage, without a respawn, and went back to the menu.',
    '[ ] The view from inside works, and so do the sounds.', '[ ] It has a name of its own in the game.', '[ ] It is my work, or I may share it, and README.txt says whose work is in it.', '',
    'GOOD TO HAVE', '', '[ ] Under 1 GB.', '[ ] The same car id as in the version before, and a higher version number.', '[ ] At least one livery of its own.'],
};
const LICENCE = ['You may', '- download this mod, install it and drive it, in online events too;', '- show it in pictures, videos and streams.', '', 'ACR Daily may',
  '- keep this file and pass it on unchanged, until I delete it there;', '- test it before and after it is published, with tools that drive it and look at it by themselves, AI included.', '',
  'You may not', '- sell it, or put it behind a payment;', '- put a changed copy online without asking me.', '', 'It comes as it is, without a guarantee.', '', 'Made by: <you>, <year>', '',
  'With work by others (what it is, whose, under which licence):', '-'];

/** Its files: [[path, text]]. kind: 'stage' or 'car'. */
export function templateFiles(kind) {
  const top = kind === 'car' ? 'MyCar-1.0/' : 'MyStage-1.0/', sheet = { ...SHEET[kind], ...(GAME_BUILD !== '0' ? { game_build: '' } : {}) };
  return [
    [`${top}READ ME FIRST.txt`, lines('HOW TO USE THIS FOLDER', '', ...STEPS[kind])],
    [`${top}mod.json`, JSON.stringify(sheet, null, 2).replace(/\n/g, '\r\n') + '\r\n'],
    [`${top}README.txt`, lines(kind === 'car' ? '<THE CAR> 1.0, for Assetto Corsa Rally' : '<THE STAGE> 1.0, for Assetto Corsa Rally', 'Made by <you>', '', '<What it is, in two or three sentences.>', '',
      'INSTALL', 'Easiest: from DOWNLOADS in the ACR Daily app (https://acrdaily.com).', 'By hand: put the files from "files" into', '  Assetto Corsa Rally\\acr\\Content\\Paks\\~mods', '',
      'KNOWN PROBLEMS', '-', '', 'WHAT CHANGED', '1.0  First version.')],
    [`${top}LICENSE.txt`, lines(...LICENCE)],
    [`${top}CHECKLIST.txt`, lines(...LIST[kind])],
    [`${top}files/Your .pak, .ucas and .utoc files go here.txt`, lines('Delete this note once they are in.')],
  ];
}

const TABLE = Uint32Array.from({ length: 256 }, (_x, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
const crc32 = (b) => { let c = 0xffffffff; for (const x of b) c = TABLE[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
/** A plain zip (nothing squeezed) of [[path, text]]. */
export function zipOf(files) {
  const enc = new TextEncoder(), parts = [], list = [];
  let at = 0;
  const head = (sig, n, fill) => { const b = new Uint8Array(n), v = new DataView(b.buffer); v.setUint32(0, sig, true); fill(v); return b; };
  // (UTF-8 names; 1 January 2027, 00:00: the same bytes each time)
  const same = (v, o, name, data, crc) => { v.setUint16(o, 20, true); v.setUint16(o + 2, 0x800, true); v.setUint16(o + 8, 0x5e21, true); v.setUint32(o + 10, crc, true); v.setUint32(o + 14, data.length, true); v.setUint32(o + 18, data.length, true); v.setUint16(o + 22, name.length, true); };
  for (const [path, words] of files) {
    const name = enc.encode(path), data = enc.encode(words), crc = crc32(data);
    const local = head(0x04034b50, 30, (v) => same(v, 4, name, data, crc)), entry = head(0x02014b50, 46, (v) => { v.setUint16(4, 20, true); same(v, 6, name, data, crc); v.setUint32(42, at, true); });
    parts.push(local, name, data);
    list.push(entry, name);
    at += 30 + name.length + data.length;
  }
  const size = list.reduce((a, b) => a + b.length, 0);
  const end = head(0x06054b50, 22, (v) => { v.setUint16(8, files.length, true); v.setUint16(10, files.length, true); v.setUint32(12, size, true); v.setUint32(16, at, true); });
  const all = [...parts, ...list, end], out = new Uint8Array(at + size + 22);
  let o = 0;
  for (const b of all) { out.set(b, o); o += b.length; }
  return out;
}
/** GET /mods/template/stage.zip, /mods/template/car.zip -> the answer, or null. */
export function templateResponse(path) {
  const m = /^\/mods\/template\/(stage|car)\.zip$/.exec(path);
  return m && new Response(zipOf(templateFiles(m[1])), { headers: { 'Content-Type': 'application/zip', 'Content-Disposition': `attachment; filename="ACR-Daily-${m[1]}-template.zip"`, 'Cache-Control': 'public, max-age=3600', 'X-Content-Type-Options': 'nosniff' } });
}
