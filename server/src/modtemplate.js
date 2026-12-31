// The zip a maker starts from (/mods/submit; the user, 31 Dec 2026: "potentially with what you ideally want, maybe a zip template"): a folder with the
// place for the mod's files, a sheet (mod.json) that fills the form in by itself (src/modfile.js sheetIn), a read-me for the drivers, a licence that lets
// them drive it, and the list it is checked by. Made here as it is asked for: nothing to keep in step by hand. In English, as the game's tools are.

import { GAME_BUILD } from './mods.js';

const lines = (...l) => l.join('\r\n') + '\r\n';

const SHEET = {
  stage: { kind: 'stage', name: '<stage name>', version: '1.0', made_by: '<author>', country_or_region: '<Wales>', surface: '<Tarmac, Gravel, Snow or Mixed>',
    description: '<short description>', stages: [{ id: '<optional: read from the files>', name: '<name of each stage>' }], game_build: '', page: '' },
  car: { kind: 'car', name: '<car name and year>', version: '1.0', made_by: '<author>', description: '<short description, including the car it is based on>', game_build: '', page: '' },
};
const STEPS = {
  stage: ['1. Rename the folder to the name and version of the stage, for example HafrenSouth-1.0.',
    '2. Copy the .pak, .ucas and .utoc files into "files". Include the stage list if your tool saves it',
    '   as a separate file (for example worldlaps_menu_999_P). It is not required for ACR Builder stages.',
    '3. Complete mod.json: replace all text in < >. The submission form is filled in from this file.',
    '4. Add an in-game screenshot named cover.jpg next to mod.json.',
    '5. Complete README.txt and LICENSE.txt.',
    '6. Check every item in CHECKLIST.txt.',
    '7. Delete this file and the note in "files", then compress the folder as a .zip (not .7z or .rar).',
    '   For files over 2 GB use 7-Zip, because .zip files made by Windows often cannot be opened.',
    '8. Submit the file at https://acrdaily.com/mods/submit'],
};
STEPS.car = STEPS.stage.map((s) => s.replace('the name and version of the stage, for example HafrenSouth-1.0', 'the name and version of the car, for example Escort-1.0')
  .replace(' Include the stage list if your tool saves it', '')).filter((s) => !/as a separate file/.test(s));
const LIST = {
  stage: ['REQUIREMENTS', '', '[ ] One .zip file with one mod, without installers, other programs or alternative versions.',
    '[ ] The stage list is included, so that the stage appears in the game.', '[ ] This exact file was installed and tested without other copies of the mod.',
    '[ ] Every stage was driven from start to finish without a respawn, followed by a return to the menu.', '[ ] No marshals, spectators or objects block the road, including at the start and the stop',
    '    control.', '[ ] The pace notes are correct and cover the whole stage.', '[ ] The name is the same on the website and in the game, and is not a default name such as',
    '    "New stage" or "Nuova Speciale".', '[ ] I am the author or have the author\'s permission, and README.txt credits the work of others.', '', 'RECOMMENDATIONS', '', '[ ] File size under 2 GB.',
    '[ ] Same stage IDs as in the previous version, with a higher version number.', '[ ] Tested together with other mods.', '[ ] Barriers where a car could leave the map.'],
  car: ['REQUIREMENTS', '', '[ ] One .zip file with one car, without installers, other programs or alternative versions.', '[ ] The car is a new car and does not change the original cars of the game.',
    '[ ] This exact file was installed and tested without other copies of the mod.', '[ ] The car was driven from start to finish on a stage without a respawn, followed by a return to the menu.',
    '[ ] The interior view and the sounds work.', '[ ] The name is the same on the website and in the game.', '[ ] I am the author or have the author\'s permission, and README.txt credits the work of others.', '',
    'RECOMMENDATIONS', '', '[ ] File size under 1 GB.', '[ ] Same car ID as in the previous version, with a higher version number.', '[ ] At least one livery.'],
};
const LICENCE = ['LICENCE', '', 'Permission is granted to', '- download, install and use this mod, including in online events;', '- show it in pictures, videos and streams.', '', 'ACR Daily is permitted to',
  '- store this file and distribute it unchanged until the author deletes it from ACR Daily;', '- test the mod before and after publication, including with automated tools (AI).', '',
  'It is not permitted to', '- sell this mod or restrict access to it by payment;', '- publish modified versions without the author\'s permission.', '', 'The mod is provided as is, without warranty of any kind.', '',
  'Author: <author>, <year>', '', 'Third-party work (description, author, licence):', '-'];

/** Its files: [[path, text]]. kind: 'stage' or 'car'. */
export function templateFiles(kind) {
  const top = kind === 'car' ? 'MyCar-1.0/' : 'MyStage-1.0/', sheet = { ...SHEET[kind], ...(GAME_BUILD !== '0' ? { game_build: '' } : {}) };
  return [
    [`${top}INSTRUCTIONS.txt`, lines('INSTRUCTIONS', '', ...STEPS[kind])],
    [`${top}mod.json`, JSON.stringify(sheet, null, 2).replace(/\n/g, '\r\n') + '\r\n'],
    [`${top}README.txt`, lines(kind === 'car' ? '<THE CAR> 1.0, for Assetto Corsa Rally' : '<THE STAGE> 1.0, for Assetto Corsa Rally', 'Author: <author>', '', '<Short description.>', '',
      'INSTALLATION', 'With the ACR Daily app (https://acrdaily.com): DOWNLOADS.', 'Manually: copy the content of "files" to', '  Assetto Corsa Rally\\acr\\Content\\Paks\\~mods', '',
      'KNOWN ISSUES', '-', '', 'CHANGELOG', '1.0  First version.')],
    [`${top}LICENSE.txt`, lines(...LICENCE)],
    [`${top}CHECKLIST.txt`, lines(...LIST[kind])],
    [`${top}files/Copy the mod files here.txt`, lines('Copy the mod files here, then delete this note.')],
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
