// Event sheets: events built in a spreadsheet instead of the builder form. One ROW IS ONE STAGE; the settings of the
// event (its name, car, dates, rules) are written on its first row and left empty on the rows below. A new event name
// starts the next event, so a whole season of rounds is one file. For leagues, rallies, cups and custom events alike (a
// cup's one event has no name, dates or season; a custom event's first row also carries its session: when it starts,
// its timing, who can register, crews).
//
//   templateCsv / templateXlsx   the file to start from; the Excel one has drop-down lists (the stages, the cars, the
//                                classes, the weathers, every setting), a Guide sheet and the lists as sheets
//   readUpload(bytes)            a .xlsx or a .csv (any delimiter: , ; tab; UTF-8, UTF-16 or Windows-1252) -> rows of text
//   importEvents(rows, cat, {mode, tz, now, seasons})
//                                the rows -> {events, errors, warnings}. Every problem comes with the spreadsheet row
//                                and the column it is in and says what is wrong and what is allowed (or "did you mean"),
//                                so the sheet can be fixed in one go. Nothing is saved here; an event is the same as
//                                the builder sends (src/leagues.js checkEvent has the last word on every one).
//
// The row numbers are the spreadsheet's own (the header is row 1) so "row 7" is row 7 in Excel.

import { carByName } from './cars.js';
import { MODS_APP } from './modset.js';
import { checkEvent, eventCars, ownClasses, COMMUNITY_EVENTS_APP, LEVELS, LIMITS, PENALTIES, ASSISTS, CAMERAS, BACK_IN_AS, shakedownOf, text } from './leagues.js';
import { xlsxRead, xlsxWrite, STYLE } from './xlsx.js';
import { checkCustom, CUSTOM } from './customrules.js';
import { checkPlace } from './realweather.js';
import { ROADS } from './conditions.js';

export const SHEET = { maxBytes: 1_000_000, maxRows: 2000, maxEvents: 50, maxErrors: 60, validatedRows: 1000 };
export const MODES = ['league', 'rally', 'cup', 'custom'];
const YES = ['yes', 'y', 'true', '1', 'on', 'x', 'tak', 'ja', 'oui', 'si'];
const NO = ['no', 'n', 'false', '0', 'off', 'nie', 'nein', 'non'];

// ------------------------------------------------------------------ the columns

// key; head: the header the template has; modes: where it is used; need: the sheet can't do without it (the cup's
// Event: no); list: the drop-down's name (src below); help: the Guide sheet and the cell's tooltip; def: what an empty
// cell means.
export const COLUMNS = [
  { key: 'event', head: 'Event', modes: MODES, need: true, width: 28, aliases: ['eventname', 'name', 'round', 'roundname'],
    help: 'The name of the event, 3 to 60 characters. Write it on the first row of the event and leave it empty on the rows below; the next name starts the next event.' },
  { key: 'opens', head: 'Opens', modes: ['league', 'rally'], width: 18, text: true, aliases: ['open', 'opensat', 'opening', 'from'],
    help: 'When drivers can start the event: 2026-12-05 18:00 (year-month-day hour:minute, 24 hours, in your own time zone; add Z or +01:00 for another one).',
    def: 'when the event before it closes (the first event: the next full hour)' },
  { key: 'closes', head: 'Closes', modes: ['league', 'rally'], width: 18, text: true, aliases: ['close', 'closesat', 'closing', 'to', 'until'],
    help: 'When the event ends, in the same form as Opens. At most 62 days after it opens.', def: '7 days after it opens' },
  { key: 'season', head: 'Season', modes: ['league'], width: 16, aliases: ['championship'],
    help: 'The season (championship) the event counts for: its name as on the championship page, "new" for a new season, or "none" for a one-off event.',
    def: "the league's latest season (a new one if it has none)" },
  // a CUSTOM event's session (src/customrules.js checkCustom): when it starts, who can register, its timing
  { key: 'starts', head: 'Starts', modes: ['custom'], width: 18, text: true, aliases: ['startsat', 'sessionstart', 'eventstart'],
    help: 'When the event starts: registration closes, the start list and the stages come out. 2026-12-05 20:00 (year-month-day hour:minute, 24 hours, in your own time zone; add Z or +01:00 for another one). 10 minutes to 60 days from now.',
    def: 'the next quarter hour, an hour from now' },
  { key: 'signup', head: 'Registration opens', modes: ['custom'], width: 18, text: true, aliases: ['registration', 'signupopens', 'signups', 'registrationopens'],
    help: 'When drivers can register, in the same form as Starts.', def: 'now' },
  { key: 'max_drivers', head: 'Most drivers', modes: ['custom'], width: 9, number: CUSTOM.drivers, aliases: ['maxdrivers', 'drivers', 'maxcrews', 'mostcrews', 'size'],
    help: `How many drivers (crews) can register, ${CUSTOM.drivers[0]} to ${CUSTOM.drivers[1]}.`, def: String(CUSTOM.driversDefault) },
  { key: 'gap', head: 'Interval (s)', modes: ['custom'], width: 9, number: CUSTOM.gapS, aliases: ['interval', 'gaps', 'intervals', 'startinterval'],
    help: `The next car can start this many seconds after the one before, at the soonest (${CUSTOM.gapS[0]} to ${CUSTOM.gapS[1]}).`, def: String(CUSTOM.gapDefault) },
  { key: 'turn', head: 'Turn (s)', modes: ['custom'], width: 9, number: CUSTOM.turnS, aliases: ['turns', 'timetostart', 'turntime'],
    help: `A driver has this many seconds to start on their turn (${CUSTOM.turnS[0]} to ${CUSTOM.turnS[1]}); missed: to the end of the queue, out after three.`, def: String(CUSTOM.turnDefault) },
  { key: 'break', head: 'Break (min)', modes: ['custom'], width: 9, number: CUSTOM.breakMin, aliases: ['breakmin', 'breaks', 'pause'],
    help: `Minutes between stages (${CUSTOM.breakMin[0]} to ${CUSTOM.breakMin[1]}).`, def: String(CUSTOM.breakDefault) },
  { key: 'first', head: 'Car 1 starts (min)', modes: ['custom'], width: 9, number: CUSTOM.firstMin, aliases: ['car1', 'car1starts', 'firststart', 'firstcar'],
    help: `Car 1 starts this many minutes after the start (${CUSTOM.firstMin[0]} to ${CUSTOM.firstMin[1]}).`, def: String(CUSTOM.firstDefault) },
  { key: 'runs', head: 'Runs for (min)', modes: ['custom'], width: 9, number: [0, CUSTOM.openMin[1]], aliases: ['runsfor', 'length', 'duration', 'openmin'],
    help: `How long it runs, in minutes: ${CUSTOM.openMin[0]} to ${CUSTOM.openMin[1]}. Then whoever has not finished is DNF. 0: worked out from the stages.`, def: '0 (worked out from the stages)' },
  { key: 'public', head: 'Public', modes: ['custom'], width: 9, list: 'yesno', aliases: ['ispublic', 'listed'],
    help: "yes: in everyone's app and on the website. no: private, drivers register with its code or invite link.", def: 'yes' },
  { key: 'crew', head: 'Crews', modes: ['custom'], width: 9, list: 'yesno', aliases: ['crews', 'codriver', 'codrivers', 'pairs'],
    help: 'yes: a driver and a co-driver sign up as a pair (a driver without one drives alone). no: solo drivers.', def: 'no' },
  { key: 'about', head: 'About', modes: ['custom'], width: 30, text: true, aliases: ['description', 'info'],
    help: 'A few words about the event, shown on its page (600 characters at most).', def: 'none' },
  { key: 'car', head: 'Car', modes: MODES, width: 30, list: 'cars', warn: true, aliases: ['cars'],
    help: 'One car for everyone. Several to choose from: write them with a semicolon, e.g. Lancia Stratos; Fiat 131 (a cup takes one). Your own classes: a name, a colon and its cars, with | between classes, e.g. Pro: Lancia Stratos; Fiat 131 | Am: Mini Cooper S. Fill Car or Class, not both.' },
  { key: 'class', head: 'Class', modes: MODES, width: 16, list: 'classes', warn: true, aliases: ['carclass', 'classes', 'carclasses'],
    help: 'A class: each driver picks a car of it. Several classes (each with its own results): write them with a comma, e.g. Rally2/R5, Rally4. A cup takes one.' },
  { key: 'day', head: 'Day', modes: MODES, width: 6, number: [1, LIMITS.days], aliases: [],
    help: `The day of the stage, 1 to ${LIMITS.days}, counting up one at a time. Empty: the same day as the row above (the first stage: day 1). Every day opens with a service park.`, def: 'the day of the row above' },
  { key: 'stage', head: 'Stage', modes: MODES, need: true, width: 38, list: 'stages', aliases: ['ss', 'stagename'],
    help: 'The stage, from the drop-down: Location: Stage name. The stages of several locations can follow each other in one event.' },
  { key: 'time', head: 'Time', modes: MODES, need: true, width: 8, text: true, aliases: ['starttime', 'start', 'stagetime'],
    help: 'The time of day the stage starts at in the game, 24 hours: 09:30. Within a day, each stage starts later than the one before.' },
  { key: 'weather', head: 'Weather', modes: MODES, width: 14, list: 'weathers', aliases: [],
    help: 'The weather of the stage.', def: 'Clear' },
  { key: 'turns_to', head: 'Turns to', modes: MODES, width: 14, list: 'weathers', aliases: ['turnsto', 'changesto', 'weatherturnsto', 'dynamicweather'],
    help: 'Changing weather: the weather turns to this during the stage, the same for every driver.', def: 'it stays as it is' },
  { key: 'service', head: 'Service park', modes: MODES, width: 9, list: 'yesno', aliases: ['servicepark', 'servicebefore', 'serviceparkbefore'],
    help: 'yes: a service park before this stage (the damage is repaired there). Each day starts with one. shakedown: only on the first stage of a rally or a championship event, practice before SS1.', def: 'no' },
  { key: 'damage', head: 'Damage', modes: MODES, width: 11, list: 'levels', values: ['off', ...LEVELS.slice(1)], aliases: [],
    help: 'off, light, severe or realistic. The damage is carried from stage to stage.', def: 'light' },
  { key: 'wear', head: 'Wear', modes: MODES, width: 11, list: 'levels', values: LEVELS, aliases: [],
    help: 'Tyre and mechanical wear: off, light, severe or realistic.', def: 'light' },
  { key: 'failures', head: 'Failures', modes: MODES, width: 11, list: 'levels', values: LEVELS, aliases: ['mechanicalfailures', 'failure'],
    help: 'Mechanical failures: off, light, severe or realistic.', def: 'off' },
  { key: 'penalty', head: 'Penalties', modes: MODES, width: 11, list: 'penalties', values: PENALTIES, aliases: ['penalty'],
    help: 'The penalties for cuts, respawns, jump starts: light or realistic.', def: 'light' },
  { key: 'respawn', head: 'Manual respawn', modes: MODES, width: 10, list: 'onoff', aliases: ['respawn'],
    help: 'on: a driver can respawn by hand. off: a stuck driver retires.', def: 'on' },
  { key: 'assists', head: 'Driving aids', modes: MODES, width: 10, list: 'assists', values: ASSISTS, aliases: ['assists', 'aids', 'drivingassists'],
    help: "any: each driver's choice. off: no ABS or traction control (starting handbrake assist allowed).", def: 'any' },
  { key: 'camera', head: 'Camera', modes: MODES, width: 10, list: 'camera', values: CAMERAS, aliases: ['cam', 'view', 'cameraview', 'cockpit'],
    help: "any: each driver's choice. cockpit: locked to interior cockpit views only.", def: 'any' },
  { key: 'hardcore', head: 'Hardcore', modes: MODES, width: 9, list: 'yesno', aliases: ['hardcoremode'],
    help: "yes: the game's Hardcore Mode, which locks damage, wear, failures and penalties at realistic.", def: 'no' },
  { key: 'retire', head: 'Retire (min)', modes: MODES, width: 9, number: [0, LIMITS.retireMinutes], aliases: ['retiremin', 'retiremins', 'retireminutes', 'retirement', 'dnf'],
    help: `A retirement keeps the driver in: the slowest time + this many minutes for each stage missed (0 to ${LIMITS.retireMinutes}). 0: a retirement is out of the event.`, def: '0' },
  { key: 'back_in', head: 'Back in (min)', modes: MODES, width: 9, number: [0, LIMITS.retireMinutes], aliases: ['backin', 'rejoin', 'superrally', 'backinafteraretirement'],
    help: `A driver who retires may come back once, at the next service park: each stage missed counts as this many minutes (0 to ${LIMITS.retireMinutes}). 0: no coming back.`, def: '0' },
  { key: 'back_in_as', head: 'Back in counts', modes: MODES, width: 11, list: 'backinas', values: BACK_IN_AS, aliases: ['backincounts', 'backinas', 'rejoincounts', 'missedstage'],
    help: 'With "Back in (min)". minutes: a stage missed counts as those minutes alone. slowest: as the slowest time on that stage plus those minutes.', def: 'minutes' },
  { key: 'by_class', head: 'Results by class', modes: ['league', 'rally', 'custom'], width: 9, list: 'yesno', aliases: ['resultssplitbyclass', 'splitbyclass', 'byclass'],
    help: 'With several classes. yes: each class has its own places, as well as the overall ones. no: one table for everyone.', def: 'yes' },
  { key: 'splits', head: 'Live splits', modes: MODES, width: 9, list: 'yesno', aliases: ['splits', 'livesplit'],
    help: 'yes: each driver sees where they stand at every split. The stage times are then not hidden.', def: 'no' },
  { key: 'own_stages', head: 'Results to own stage', modes: ['league', 'rally'], width: 12, list: 'yesno', aliases: ['ownstages', 'resultstoownstage', 'resultsuptoownstage'],
    help: "yes: while driving, each driver sees the results only up to the last stage they finished. The stage times are then not hidden until the end. Not together with live splits.", def: 'no' },
  { key: 'real_weather', head: 'Real weather', modes: ['league', 'rally', 'custom'], width: 24, text: true, aliases: ['realweather', 'realworldweather', 'weatherof', 'place'],
    help: 'The real weather of a place: a town or city anywhere ("Rome", "Rome, Italy") or its coordinates ("Rome (41.89, 12.48)"). Each stage gets its real weather on its day (day 1 is the day the event opens), at its start time, looked up 3 hours before it opens; until then each stage keeps its own Weather. It replaces Turns to as well.',
    def: 'the Weather of each stage' },
  { key: 'hide_stages', head: 'Hide stages', modes: MODES, width: 9, list: 'yesno', aliases: ['hidestages', 'stageshidden'],
    help: 'yes: the stage names, lengths and maps are kept from the drivers until the event ends (each sees them when pressing DRIVE).', def: 'yes' },
  { key: 'hide_weather', head: 'Hide weather', modes: MODES, width: 9, list: 'yesno', aliases: ['hideweather', 'weatherhidden'],
    help: 'yes: the weather is kept from the drivers until the event ends.', def: 'yes (a custom event: no)' },
  { key: 'hide_times', head: 'Hide times', modes: MODES, width: 9, list: 'yesno', aliases: ['hidetimes', 'timeshidden'],
    help: "yes: the stage start times and the drivers' results are kept until the event ends.", def: 'yes (a custom event: no)' },
  // (last: the columns before it stay where people have them)
  { key: 'road', head: 'Road', modes: ['league', 'rally'], width: 22, text: true, aliases: ['roadatthestart', 'startingroad', 'trackcondition'],
    help: `The road as the stage starts: ${Object.values(ROADS).map((r) => r.label).join(', ')}. It needs ACR Daily 0.2.35.`, def: 'as the weather' },
];
const colsOf = (mode) => COLUMNS.filter((c) => c.modes.includes(mode) && !(mode === 'cup' && c.key === 'event'));
const byKey = Object.fromEntries(COLUMNS.map((c) => [c.key, c]));

// ------------------------------------------------------------------ small helpers

/** A value compared loosely: no case, accents, spaces or punctuation ("Wales · Afon Bidno" = "wales: afon  bidno"). */
export const norm = (s) => String(s == null ? '' : s).normalize('NFD').toLowerCase().replace(/[^a-z0-9]/g, '');
const clean = (s) => String(s == null ? '' : s).replace(/[   ]/g, ' ').replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim();
const shown = (s) => { const v = clean(s); return v.length > 60 ? v.slice(0, 57) + '...' : v; };
const q = (s) => `"${shown(s)}"`;
const p2 = (n) => String(n).padStart(2, '0');
const list = (a) => a.map((x) => `"${x}"`).join(', ');

function lcs(a, b) {
  let prev = new Array(b.length + 1).fill(0);
  for (let i = 1; i <= a.length; i++) {
    const row = new Array(b.length + 1).fill(0);
    for (let j = 1; j <= b.length; j++) row[j] = a[i - 1] === b[j - 1] ? prev[j - 1] + 1 : Math.max(prev[j], row[j - 1]);
    prev = row;
  }
  return prev[b.length];
}
function similarity(a, b) {
  if (!a || !b) return 0;
  if (a === b) return 1;
  let r = (2 * lcs(a, b)) / (a.length + b.length);
  if (Math.min(a.length, b.length) >= 4 && (a.includes(b) || b.includes(a))) r = Math.max(r, 0.75);
  return r;
}
/** The labels closest to what was typed: items [{label, keys: [normalised forms]}] -> up to n labels. When one is
 *  clearly the one meant, only it (and what is as near). */
function suggest(value, items, n = 3, min = 0.6) {
  const v = norm(value);
  if (!v) return [];
  const scored = items.map((it) => ({ label: it.label, s: Math.max(...it.keys.map((k) => similarity(v, k))) }))
    .filter((x) => x.s >= min).sort((a, b) => b.s - a.s);
  if (!scored.length) return [];
  return scored.filter((x) => x.s >= scored[0].s - 0.1).slice(0, n).map((x) => x.label);
}
const didYouMean = (alts) => (alts.length ? ` Did you mean ${alts.map((a) => `"${a}"`).join(' or ')}?` : '');
const mojibake = (s) => /�|Ã[\u0080-¿]|Ã©|Â/.test(s);
const encodingHint = (s) => (mojibake(s) ? ' The accents look damaged: save the file as "CSV UTF-8" (or send the .xlsx), or pick the value from the template\'s drop-down.' : '');

// ------------------------------------------------------------------ reading a file

/** Bytes of a .csv/.txt -> text. UTF-8 (with or without BOM), UTF-16 (Excel's "Unicode Text"), else Windows-1252 (what a
 *  Western Excel's plain "CSV" is). -> {text, encoding} */
export function decodeText(bytes) {
  if (bytes[0] === 0xff && bytes[1] === 0xfe) return { text: new TextDecoder('utf-16le').decode(bytes.subarray(2)), encoding: 'UTF-16' };
  if (bytes[0] === 0xfe && bytes[1] === 0xff) return { text: new TextDecoder('utf-16be').decode(bytes.subarray(2)), encoding: 'UTF-16' };
  try { return { text: new TextDecoder('utf-8', { fatal: true }).decode(bytes), encoding: 'UTF-8' }; } catch { /* (not UTF-8) */ }
  return { text: new TextDecoder('windows-1252').decode(bytes), encoding: 'Windows-1252' };
}

/** CSV text -> rows of cells. The delimiter is found from the first line (a comma; or the semicolon a European Excel
 *  saves; or a tab), quotes work as in RFC 4180, a line the file starts with as "sep=;" is Excel's own hint. */
export function parseCsv(input) {
  let s = String(input).replace(/^﻿/, '');
  let d = null;
  const hint = /^sep=(.)\r?\n/i.exec(s);
  if (hint) { d = hint[1]; s = s.slice(hint[0].length); }
  if (!d) {
    const n = { ',': 0, ';': 0, '\t': 0 };
    let inQ = false;
    for (const ch of s) {
      if (ch === '"') inQ = !inQ;
      else if (!inQ && (ch === '\n' || ch === '\r')) { if (n[','] + n[';'] + n['\t']) break; }
      else if (!inQ && ch in n) n[ch]++;
    }
    d = n[';'] > n[','] && n[';'] >= n['\t'] ? ';' : n['\t'] > n[','] ? '\t' : ',';
  }
  const rows = [];
  let row = [], f = '', inQ = false, any = false;
  const end = () => { row.push(f); f = ''; };
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (inQ) {
      if (ch === '"') { if (s[i + 1] === '"') { f += '"'; i++; } else inQ = false; } else f += ch;
    } else if (ch === '"' && f === '') { inQ = true; any = true; }
    else if (ch === d) { end(); any = true; }
    else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && s[i + 1] === '\n') i++;
      end(); rows.push(row); row = []; any = false;
      if (rows.length > SHEET.maxRows + 50) break;
    } else { f += ch; any = true; }
  }
  if (any || f !== '' || row.length) { end(); rows.push(row); }
  return rows;
}

/** An uploaded file -> {rows, format, encoding?, notes: []}; throws an Error with what is wrong with the file itself. */
export async function readUpload(bytes) {
  if (!bytes || !bytes.length) throw new Error('the file is empty');
  if (bytes.length > SHEET.maxBytes) throw new Error(`the file is too big (${Math.round(bytes.length / 1000)} kB; at most ${SHEET.maxBytes / 1000} kB)`);
  if (bytes[0] === 0x50 && bytes[1] === 0x4b) {
    let r;
    try { r = await xlsxRead(bytes, 'Events'); } catch (e) {
      throw new Error(`this is not a readable Excel file (.xlsx): ${e.message}. Save it again as .xlsx or as CSV.`);
    }
    const notes = r.sheets.length > 1 && r.sheet.toLowerCase() !== 'events'
      ? [`Read the sheet "${r.sheet}" (a sheet called "Events" is what the template has).`] : [];
    return { rows: r.rows, format: 'xlsx', notes };
  }
  if (bytes[0] === 0xd0 && bytes[1] === 0xcf && bytes[2] === 0x11 && bytes[3] === 0xe0) {
    throw new Error('this is an old Excel file (.xls): save it as .xlsx or as CSV and send that');
  }
  const { text: t, encoding } = decodeText(bytes);
  const notes = encoding === 'Windows-1252' ? ['The file is not UTF-8: read as Windows-1252. If an accented letter shows wrong, save it as "CSV UTF-8".'] : [];
  return { rows: parseCsv(t), format: 'csv', encoding, notes };
}

// ------------------------------------------------------------------ dates

function zoneOffset(ts, tz) {
  const f = new Intl.DateTimeFormat('en-US', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric',
    hour: 'numeric', minute: 'numeric', second: 'numeric' });
  const g = Object.fromEntries(f.formatToParts(new Date(ts)).map((x) => [x.type, +x.value]));
  return Date.UTC(g.year, g.month - 1, g.day, g.hour, g.minute, g.second) - Math.floor(ts / 1000) * 1000;
}
/** A wall-clock time in a time zone -> the instant (ms). */
export function zonedToUtc(y, mo, d, h, mi, tz) {
  let t = Date.UTC(y, mo - 1, d, h, mi);
  for (let i = 0; i < 2; i++) t = Date.UTC(y, mo - 1, d, h, mi) - zoneOffset(t, tz);
  return t;
}
export const goodZone = (tz) => { try { new Intl.DateTimeFormat('en', { timeZone: tz }); return !!tz; } catch { return false; } };

/** "2026-12-05 18:00", "5.12.2026 18:00", "2026-12-05T18:00Z", "2026-12-05 18:00 +01:00" -> ms, or {error}. */
export function parseWhen(v, tz = 'UTC') {
  const s = clean(v);
  let m = /^(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ]+(\d{1,2})[:.](\d{2})(?::\d{2}(?:\.\d+)?)?)?\s*(Z|[+-]\d{2}(?::?\d{2})?)?$/i.exec(s);
  let y, mo, d, h, mi, off;
  if (m) { [y, mo, d, h, mi, off] = [+m[1], +m[2], +m[3], m[4], m[5], m[6]]; }
  else if ((m = /^(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s+(\d{1,2})[:.](\d{2})(?::\d{2})?)?$/.exec(s))) {
    [d, mo, y, h, mi, off] = [+m[1], +m[2], +m[3], m[4], m[5], undefined];
  } else if (/^\d{1,2}\/\d{1,2}\/\d{2,4}/.test(s)) {
    return { error: `${q(s)} could be day/month or month/day. Write it as year-month-day: 2026-12-05 18:00.` };
  } else return { error: `${q(s)} is not a date and time. Write it as year-month-day hour:minute: 2026-12-05 18:00.` };
  if (h === undefined || h === null) return { error: `${q(s)} has no time. Add the hour and minute: ${s} 18:00.` };
  h = +h; mi = +mi;
  const t = Date.UTC(y, mo - 1, d, h, mi);
  const c = new Date(t);
  if (mo < 1 || mo > 12 || d < 1 || h > 23 || mi > 59 || c.getUTCMonth() !== mo - 1 || c.getUTCDate() !== d) {
    return { error: `${q(s)} is not a real date and time (year-month-day hour:minute, e.g. 2026-12-05 18:00).` };
  }
  if (off) {
    if (/^z$/i.test(off)) return { ms: t };
    const sign = off[0] === '-' ? -1 : 1, digits = off.slice(1).replace(':', '');
    return { ms: t - sign * ((+digits.slice(0, 2)) * 60 + (+digits.slice(2, 4) || 0)) * 60000 };
  }
  return { ms: zonedToUtc(y, mo, d, h, mi, tz) };
}
/** "9:30", "09:30", "9.30", "09:30:00", "9:30 pm" -> minutes since midnight, or null. */
export function parseTime(v) {
  const s = clean(v);
  let m = /^(\d{1,2})[:.h](\d{2})(?::\d{2}(?:\.\d+)?)?$/i.exec(s);
  if (m) return +m[1] < 24 && +m[2] < 60 ? +m[1] * 60 + +m[2] : null;
  m = /^(\d{1,2})(?::(\d{2}))?\s*(am|pm)$/i.exec(s);
  if (m && +m[1] >= 1 && +m[1] <= 12 && (m[2] === undefined || +m[2] < 60)) return ((+m[1] % 12) + (/pm/i.test(m[3]) ? 12 : 0)) * 60 + (+m[2] || 0);
  return null;
}
const hhmm = (min) => `${p2(Math.floor(min / 60))}:${p2(min % 60)}`;
const fmtUtc = (ms) => { const d = new Date(ms); return `${d.getUTCFullYear()}-${p2(d.getUTCMonth() + 1)}-${p2(d.getUTCDate())} ${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}`; };

// ------------------------------------------------------------------ importing

/** What the sheet's words mean in the catalog (src/leagues.js catalog()): the stage, car, class and weather names. */
function lookups(cat) {
  const stages = [];
  for (const r of cat.rallies) for (const st of r.stages) {
    const label = `${r.name}: ${st.name}`;
    stages.push({ label, st, rally: r.name, keys: [norm(label), norm(st.name), norm(st.track), norm(st.stageId)] });
  }
  return { stages, weathers: cat.weathers.map((w) => ({ label: w.label, id: w.id, keys: [norm(w.label), norm(w.id)] })) };
}
export const stageLabels = (cat) => lookups(cat).stages.map((x) => x.label);

function boolOf(v) { const n = norm(v); return YES.includes(n) ? true : NO.includes(n) ? false : null; }

// A CSV has no drop-downs and no second sheet: what can be written in it is listed in columns of its own, right of the event's (the user, 26 Dec
// 2026: a mod that is approved or in DOWNLOADS "automatically gets included in the template csv etc"). Read back, they are passed over
const LISTS = ['List: stages', 'List: cars', 'List: classes', 'List: weather'];
const isList = (h) => LISTS.some((x) => norm(x) === norm(h));
const listCells = (cat) => [stageLabels(cat), cat.cars.concat(cat.modCars || []).map((c) => c.name), cat.classes.map((c) => c.cls), cat.weathers.map((w) => w.label)];

/** The column a header cell is (by its head, an alias or its key), or undefined. */
const columnOf = (h) => { const n = norm(h); return n ? COLUMNS.find((x) => norm(x.head) === n || x.aliases.includes(n) || norm(x.key) === n) : undefined; };

/** A Real weather cell written as coordinates: "Rome (41.89, 12.48)", "41.89, 12.48" -> a place (checkPlace), or null. */
export function placeCell(v) {
  const s = clean(v);
  const m = /^(?:(.*?)\s*\(\s*)?(-?\d{1,2}(?:[.,]\d+)?)\s*[,;\s]\s*(-?\d{1,3}(?:[.,]\d+)?)\s*\)?$/.exec(s);
  if (!m) return null;
  const lat = +m[2].replace(',', '.'), lon = +m[3].replace(',', '.');
  return checkPlace({ name: m[1] || `${lat}, ${lon}`, lat, lon });
}

/** The Real weather cells of a sheet that name a place (not coordinates): what the import looks up first (each one's
 *  first match, src/realweather.js findPlaces) and passes to importEvents as `places`. -> [text], each once. */
export function placeNames(rows) {
  const hi = rows.findIndex((r) => r.some((c) => clean(c)));
  if (hi < 0) return [];
  const j = rows[hi].findIndex((h) => { const c = columnOf(h); return c && c.key === 'real_weather'; });
  if (j < 0) return [];
  const out = new Map();
  for (const r of rows.slice(hi + 1)) {
    const v = clean((r || [])[j]);
    if (v && !placeCell(v) && !out.has(norm(v))) out.set(norm(v), v);
  }
  return [...out.values()];
}

/**
 * rows (a sheet's cells as text) -> {events, errors, warnings}. mode: 'league' | 'rally' | 'cup' | 'custom'. tz: the
 * time zone the dates are in (IANA name). seasons: a league's seasons [{id, name}] to resolve the Season column against
 * (null: the names stay as written). places: Map(norm(Real weather cell) -> place or null) for the cells placeNames
 * gave (looked up by the caller). An event: {name, rows: [first, last], season, body, summary, custom}: body is what
 * POST /api/leagues/:id/events, /api/rallies and a cup's `event` take (a custom event's `event`); custom: a custom
 * event's session settings as its form has them (POST /api/custom); summary is for the preview.
 */
export function importEvents(rows, cat, { mode = 'league', tz = 'UTC', now = Date.now(), seasons = null, places = null, rand = Math.random } = {}) {
  const errors = [], warnings = [], events = [];
  const col = new Map();                                   // key -> its column index
  const order = new Map();                                 // (an error's place in its row: the sheet's own column order)
  const fail = (row, key, message, o = {}) => { const e = { row, column: key ? (byKey[key] ? byKey[key].head : key) : null, message, ...o }; order.set(e, col.has(key) ? col.get(key) : -1); errors.push(e); };
  const warn = (message, row = null) => warnings.push({ row, message });
  if (!MODES.includes(mode)) mode = 'league';
  const L = lookups(cat);

  // the header: the first row with anything in it
  const hi = rows.findIndex((r) => r.some((c) => clean(c)));
  if (hi < 0) { fail(null, null, 'The file is empty: it needs the header row of the template and a row for each stage.'); return { events, errors, warnings }; }
  const known = [], aside = new Set();                     // (aside: a CSV's lists)
  for (const [j, h] of rows[hi].entries()) {
    if (!norm(h)) continue;
    if (isList(h)) { aside.add(j); continue; }
    const c = columnOf(h);
    if (!c) { known.push(h); continue; }
    if (col.has(c.key)) fail(hi + 1, c.key, `The column "${c.head}" is there twice (columns ${colLetter(col.get(c.key))} and ${colLetter(j)}). Keep one.`);
    else col.set(c.key, j);
    if (!c.modes.includes(mode)) col.set('~' + c.key, j);       // (in the file, but not used here)
  }
  for (const h of known) {
    const alts = suggest(h, COLUMNS.map((c) => ({ label: c.head, keys: [norm(c.head), ...c.aliases] })), 1, 0.7);
    warn(`The column "${shown(h)}" is not one of the template's, so it is ignored.${alts.length ? ` (Did you mean "${alts[0]}"?)` : ''}`, hi + 1);
  }
  const need = mode === 'cup' ? ['stage', 'time'] : ['event', 'stage', 'time'];
  for (const k of need) if (!col.has(k)) fail(hi + 1, null, `The column "${byKey[k].head}" is missing from the header row. Use the template's header, or add a column called "${byKey[k].head}".`);
  if (!col.has('car') && !col.has('class')) fail(hi + 1, null, 'The columns "Car" and "Class" are both missing from the header row: the cars of the event are written there.');
  if (errors.length) return { events, errors, warnings };

  // the rows: each non-empty one is a stage; an event is the rows from its name to the next name
  const recs = [];
  for (let i = hi + 1; i < rows.length; i++) {
    const cells = rows[i] || [];
    if (!cells.some((c, j) => clean(c) && !aside.has(j))) continue;
    recs.push({ row: i + 1, v: (k) => (col.has(k) && !col.has('~' + k) ? clean(cells[col.get(k)]) : '') ,
      raw: (k) => (col.has(k) ? clean(cells[col.get(k)]) : '') });
  }
  if (rows.length - hi - 1 > SHEET.maxRows) { fail(null, null, `The file has more than ${SHEET.maxRows} rows: split it into several files.`); return { events, errors, warnings }; }
  if (!recs.length) { fail(null, null, 'There is a header row but no stages below it: every row under the header is one stage of an event.'); return { events, errors, warnings }; }
  // (a column of the template of another kind of event: told once, if anything is written in it)
  const why = { cup: 'for a cup (it sets its own rounds and has no season)', rally: 'for a rally (it is no championship\'s)',
    custom: 'for a custom event (it runs from its Starts time and is no championship\'s)', league: 'for a league\'s events' };
  for (const c of COLUMNS) {
    if (!col.has('~' + c.key)) continue;
    const r = recs.find((x) => x.raw(c.key));
    if (r) warn(`The "${c.head}" column is not used ${['season', 'opens', 'closes'].includes(c.key) ? why[mode] : `for ${WHAT[mode]}`}: ignored.`, r.row);
  }

  const groups = [];
  const seen = new Map();
  let cur = null;
  for (const r of recs) {
    const name = col.has('event') ? r.v('event') : '';
    if (name && (!cur || norm(name) !== norm(cur.name))) {
      if (seen.has(norm(name))) {
        fail(r.row, 'event', `"${shown(name)}" is the name of the event at row ${seen.get(norm(name))} too. The rows of an event must follow each other: give this event another name, or move its rows up under the first.`);
        cur = { name, rows: [], first: r.row };                   // (read on, so its own mistakes show too)
      } else {
        cur = { name, rows: [], first: r.row };
        seen.set(norm(name), r.row);
      }
      groups.push(cur);
    } else if (!cur) {
      if (mode === 'cup' || !col.has('event')) { cur = { name: '', rows: [], first: r.row }; groups.push(cur); }
      else { fail(r.row, 'event', 'This row has no event name, and no event has begun above it. Write the name of the event on its first row.'); continue; }
    }
    cur.rows.push(r);
  }
  if (groups.length > SHEET.maxEvents) fail(groups[SHEET.maxEvents].first, 'event', `At most ${SHEET.maxEvents} events in one file: this is event number ${SHEET.maxEvents + 1}. Split the file.`);

  let prevClose = null;
  for (const g of groups.slice(0, SHEET.maxEvents)) {
    const ev = buildEvent(g);
    if (ev) { events.push(ev); if (ev.body.closes) prevClose = ev.body.closes; }
    // (a stage whose new version comes while the event is open: src/leagues.js catalog `changes`)
    const all = ev ? cat.rallies.flatMap((r) => r.stages).filter((s) => s.changes && ev.body.stages.some((x) => x.track === s.track)) : [];
    for (const at of new Set(all.map((s) => s.changes))) {
      if ((ev.body.closes && ev.body.closes <= at) || (ev.body.opens && ev.body.opens >= at)) continue;
      warn(`${g.name ? `Event "${g.name}": ` : ''}${all.filter((s) => s.changes === at).map((s) => s.name).join(', ')}: a new version comes on ${new Date(at).toISOString().slice(0, 16).replace('T', ' ')} UTC. Close the event before then, or open it after: one open at that moment changes stages halfway.`, g.first);
    }
    // (a mod its maker gives to supporters only: src/poolmods.js)
    const own = !ev ? [] : cat.rallies.flatMap((r) => r.stages).filter((s) => s.members && ev.body.stages.some((x) => x.track === s.track))
      .concat((cat.modCars || []).filter((c) => c.members && c.name === ev.body.car)).map((x) => x.name);
    if (own.length) warn(`${g.name ? `Event "${g.name}": ` : ''}${own.join(', ')}: only its maker's supporters can get it. Nobody else can drive this event.`, g.first);
  }
  // (the problems in the order of the sheet: the rows, then those of the whole file)
  errors.sort((a, b) => (a.row == null ? -1 : b.row == null ? 1 : a.row - b.row || order.get(a) - order.get(b)));
  return { events, errors, warnings };

  function buildEvent(g) {
    const e0 = errors.length;
    const label = g.name || 'the event';
    const first = g.rows[0].row;
    const bad = (row, key, message, o = {}) => fail(row, key, message, { event: g.name || null, ...o });
    // an event-level setting: written on the first row, empty or the same below (read once: a clash is told once)
    const memo = new Map();
    const setting = (key) => {
      if (memo.has(key)) return memo.get(key);
      let val = '', at = null;
      for (const r of g.rows) {
        const v = r.v(key);
        if (!v) continue;
        if (!val) { val = v; at = r.row; }
        else if (norm(v) !== norm(val)) {
          bad(r.row, key, `${q(v)} is not the same as ${q(val)} in row ${at}, a row of ${g.name ? `the event "${g.name}"` : 'the same event'}. "${byKey[key].head}" is one setting for the whole event: write it on its first row and leave it empty below, or repeat the same value.`, { value: shown(v) });
        }
      }
      const out = { val, at: at || first };
      memo.set(key, out);
      return out;
    };
    if (g.name && g.name.length > LIMITS.name) bad(first, 'event', `The event name has ${g.name.length} characters: ${LIMITS.name} at most.`, { value: shown(g.name) });
    else if (mode !== 'cup' && text(g.name, LIMITS.name).length < 3) bad(first, 'event', 'The event name needs 3 to 60 characters.', { value: shown(g.name) });

    // the car
    const carC = setting('car'), clsC = setting('class');
    let car = null, cars = null, own = null, carClass = null, carClasses = null;
    if (carC.val && clsC.val) {
      const later = carC.at > clsC.at ? 'car' : 'class';
      bad(later === 'car' ? carC.at : clsC.at, later, `Car (${q(carC.val)}, row ${carC.at}) and Class (${q(clsC.val)}, row ${clsC.at}) are both filled for this event. Fill Car when everyone drives one car, or Class when each driver picks a car of it, and leave the other empty.`);
    }
    else if (!carC.val && !clsC.val) bad(first, 'car', 'No car for this event: fill "Car" (everyone drives it) or "Class" (each driver picks a car of it) on its first row.');
    else if (carC.val) {
      const all = cat.cars.concat(cat.modCars || []);       // (a driver's mod from the pool: by its own name)
      const names = all.map((c) => ({ label: c.name, keys: [norm(c.name)] }));
      // (its maker's own classes, "Pro: car; car | Am: car": each part's class goes with it)
      const groups = carC.val.includes('|') ? carC.val.split('|').map((g) => { const at = g.indexOf(':'); return { name: at < 0 ? '' : clean(g.slice(0, at)), cars: [], said: g.slice(at + 1) }; }) : null;
      const picked = [], parts = (groups || [{ said: carC.val, cars: null }]).flatMap((g) => g.said.split(';').map(clean).filter(Boolean).map((p) => [p, g]));
      for (const [part, group] of parts) {
        const found = all.find((c) => norm(c.name) === norm(part)) || (() => { const c = carByName(part); return c && cat.cars.find((x) => x.name === c.name); })();
        if (found) { if (!picked.includes(found)) picked.push(found); if (group.cars) group.cars.push(found.name); }
        else bad(carC.at, 'car', `${q(part)} is not a car in the game.${didYouMean(suggest(part, names))}${encodingHint(part)} Pick it from the drop-down, or see the Lists sheet.`, { value: shown(part) });
      }
      if (!parts.length) bad(carC.at, 'car', 'The car is empty.');
      else if (picked.length > 1 && mode === 'cup') bad(carC.at, 'car', `A cup's matches take one car or one class: this has ${picked.length} cars.`);
      else if (groups) own = groups.map((g) => ({ name: g.name, cars: g.cars }));
      else if (picked.length > 1) cars = picked.map((c) => c.name);
      else if (picked.length) car = picked[0].name;
    } else {
      const picks = [];
      let ok = true;
      for (const part of clsC.val.split(/[,;+|]/).map(clean).filter(Boolean)) {
        const exact = cat.classes.filter((k) => norm(k.cls) === norm(part));
        const prefix = exact.length ? exact : cat.classes.filter((k) => norm(k.cls.split('/')[0]) === norm(part));
        if (prefix.length === 1) { if (!picks.includes(prefix[0].cls)) picks.push(prefix[0].cls); continue; }
        ok = false;
        bad(clsC.at, 'class', `${q(part)} is not a car class.${didYouMean(suggest(part, cat.classes.map((k) => ({ label: k.cls, keys: [norm(k.cls)] }))))} The classes: ${list(cat.classes.map((k) => k.cls))}.`, { value: shown(part) });
      }
      if (ok && !picks.length) bad(clsC.at, 'class', 'The class is empty.');
      else if (ok && picks.length > 1 && mode === 'cup') bad(clsC.at, 'class', `A cup's matches take one car or one class: this has ${picks.length} (${picks.join(', ')}).`);
      else if (ok) { if (picks.length > 1) carClasses = picks; else carClass = picks[0]; }
    }

    // the rules: what is left empty is the builder's default
    const rules = {};
    const level = (key, rk, opts) => {
      const s = setting(key);
      if (!s.val) return;
      const n = norm(s.val), hit = opts.find((o) => norm(o) === n)
        || (key === 'assists' && ['on', 'yes', 'all'].includes(n) ? 'any' : null)
        || (key === 'camera' && ['cockpitonly', 'interior', 'incar'].includes(n) ? 'cockpit' : null)
        || (key === 'back_in_as' && ['min', 'flat', 'fixed'].includes(n) ? 'minutes' : null)
        || (key === 'back_in_as' && ['slowesttime', 'slow'].includes(n) ? 'slowest' : null)
        || (key === 'camera' && ['free', 'all'].includes(n) ? 'any' : null)
        || (n === 'none' && opts.includes('off') ? 'off' : null);
      if (!hit) bad(s.at, key, `${q(s.val)} is not allowed for "${byKey[key].head}". Use ${list(opts)}.`, { value: shown(s.val) });
      else if (key === 'damage') { rules.damage = hit !== 'off'; if (hit !== 'off') rules.damageIntensity = hit; }
      else rules[rk] = hit;
    };
    level('damage', 'damage', byKey.damage.values);
    level('wear', 'wear', LEVELS);
    level('failures', 'failures', LEVELS);
    level('penalty', 'penalty', PENALTIES);
    level('assists', 'assists', ASSISTS);
    level('camera', 'camera', CAMERAS);
    level('back_in_as', 'superrallyAs', BACK_IN_AS);
    const flag = (key) => {
      const s = setting(key);
      if (!s.val) return undefined;
      const b = boolOf(s.val);
      if (b === null) bad(s.at, key, `${q(s.val)} is not yes or no${key === 'respawn' ? ' (on or off)' : ''}.`, { value: shown(s.val) });
      return b === null ? undefined : b;
    };
    const rs = flag('respawn'); if (rs !== undefined) rules.respawn = rs;
    const hc = flag('hardcore'); if (hc !== undefined) rules.hardcore = hc;
    if (rules.hardcore && ['damage', 'wear', 'failures', 'penalty'].some((k) => setting(k).val)) {
      warn(`Event "${g.name}": Hardcore Mode locks damage, wear, failures and penalties at realistic, so what is written in those cells is not used.`, first);
    }
    const rt = setting('retire');
    if (rt.val) {
      if (!/^\d+(\.0+)?$/.test(rt.val) || +rt.val > LIMITS.retireMinutes) bad(rt.at, 'retire', `${q(rt.val)} is not allowed for "Retire (min)": a whole number of minutes from 0 to ${LIMITS.retireMinutes}.`, { value: shown(rt.val) });
      else if (+rt.val > 0) rules.retire = Math.round(+rt.val);
    }
    const bi = setting('back_in');
    if (bi.val) {
      if (!/^\d+(\.0+)?$/.test(bi.val) || +bi.val > LIMITS.retireMinutes) bad(bi.at, 'back_in', `${q(bi.val)} is not allowed for "Back in (min)": a whole number of minutes from 0 to ${LIMITS.retireMinutes}.`, { value: shown(bi.val) });
      else if (+bi.val > 0) rules.superrally = Math.round(+bi.val);
    }
    const byClass = flag('by_class');
    let hide;
    for (const [key, k] of [['hide_stages', 'stages'], ['hide_weather', 'weather'], ['hide_times', 'times']]) {
      const b = flag(key);
      if (b !== undefined) (hide = hide || {})[k] = b;
    }
    // (a custom event is driven live: its weather and times shown unless said otherwise, as its form has it)
    if (mode === 'custom') hide = { weather: false, times: false, stages: true, ...(hide || {}) };
    if (flag('splits')) {                    // (live splits show the others' times: the times are not hidden then, checkEvent)
      rules.splits = true;
      if (hide && hide.times) warn(`Event "${label}": live splits show the stage times, so they are not hidden ("Hide times" is read as no).`, setting('hide_times').at);
    } else if (flag('own_stages')) {         // (the times show stage by stage: not hidden till the end, checkEvent)
      rules.ownStages = true;
      if (hide && hide.times) warn(`Event "${label}": the results show up to each driver's own stage, so they are not hidden until the end ("Hide times" is read as no).`, setting('hide_times').at);
    }
    const rw = setting('real_weather');
    if (rw.val) {
      const known = places && places.has(norm(rw.val)) ? places.get(norm(rw.val)) : undefined;
      const place = placeCell(rw.val) || known;
      if (place) rules.realWeather = { name: place.label || place.name, lat: place.lat, lon: place.lon };
      else bad(rw.at, 'real_weather', known === null || places
        ? `No place found called ${q(rw.val)}. Write a town or city ("Rome", "Rome, Italy"), or its coordinates: "Rome (41.89, 12.48)".`
        : `${q(rw.val)} can't be looked up here: write the place with its coordinates, e.g. "Rome (41.89, 12.48)".`, { value: shown(rw.val) });
    }

    // the stages, one a row: every cell of a row is read, so one pass over the sheet shows all that is wrong
    const stages = [], where = [];
    let prev = null, prevRow = null, skip = false;
    for (const r of g.rows) {
      let ok = true;
      const rowBad = (key, message, value) => { ok = false; bad(r.row, key, message, value === undefined ? {} : { value: shown(value) }); };
      // the stage
      const sv = r.v('stage');
      let hit = null;
      if (!sv) rowBad('stage', 'This row has no stage. Every row of an event is one stage: the first row carries the settings of the event and its first stage. Delete the row if it is not one.');
      else if (/\bremix/i.test(sv)) rowBad('stage', `${q(sv)}: remixed stages are no longer available: pick another stage.`, sv);
      else {
        const nv = norm(sv);
        let hits = L.stages.filter((x) => x.keys[0] === nv);
        if (!hits.length) hits = L.stages.filter((x) => x.keys.includes(nv));
        if (hits.length > 1) rowBad('stage', `${q(sv)} is the name of stages in several locations: ${list(hits.map((h) => h.label))}. Write the location in front: "Location: Stage".`, sv);
        else if (!hits.length) rowBad('stage', `${q(sv)} is not a stage the game has.${didYouMean(suggest(sv, L.stages))}${encodingHint(sv)} Pick it from the drop-down; the Lists sheet has all of them.`, sv);
        else hit = hits[0];
      }
      // the day (empty: the day of the stage above)
      let day = prev ? prev.day : 1, dayOk = true;
      const dv = r.v('day');
      if (dv) {
        if (!/^\d+(\.0+)?$/.test(dv)) { rowBad('day', `${q(dv)} is not a day number. Use 1, 2, 3...`, dv); dayOk = false; }
        else day = Math.round(+dv);
      }
      if (dayOk) {
        if (!prev && day !== 1) { rowBad('day', `The first stage of an event is on day 1, not day ${day}.`, dv); dayOk = false; }
        else if (prev && day < prev.day) { rowBad('day', `Day ${day} comes after day ${prev.day} (row ${prevRow}). The days go up, never back: the stages are driven in the order of the rows.`, dv); dayOk = false; }
        else if (prev && day > prev.day + 1) { rowBad('day', `Day ${day} follows day ${prev.day} (row ${prevRow}): the days count up one at a time, so day ${prev.day + 1} is next.`, dv); dayOk = false; }
        else if (day > LIMITS.days) { rowBad('day', `At most ${LIMITS.days} days in an event.`, dv); dayOk = false; }
      }
      // the time
      const tv = r.v('time');
      const min = tv ? parseTime(tv) : null;
      if (min === null) rowBad('time', tv ? `${q(tv)} is not a time of day. Write it as hour:minute in 24 hours, e.g. 09:30 or 14:00.` : 'The start time is empty. Write it as hour:minute in 24 hours, e.g. 09:30.', tv);
      else if (dayOk && prev && prev.day === day && min <= prev.min) {
        rowBad('time', `This stage starts at ${hhmm(min)}, which is not after ${hhmm(prev.min)} (row ${prevRow}), the stage before it on day ${day}. Within a day the stages start in time order: change a time, or move the stage to the next day.`, tv);
      }
      // the weather
      let weather = 'Clear';
      const wv = r.v('weather');
      if (wv) {
        const w = L.weathers.find((x) => x.keys.includes(norm(wv)));
        if (!w) rowBad('weather', `${q(wv)} is not a weather.${didYouMean(suggest(wv, L.weathers))} The weathers: ${list(cat.weathers.map((x) => x.label))}.`, wv);
        else weather = w.id;
      }
      // changing weather: what it turns to during the stage (the same as its weather: it stays)
      let turnsTo = null;
      const tw = r.v('turns_to');
      if (tw && !['stays', 'none', 'no', 'same'].includes(norm(tw))) {
        const w = L.weathers.find((x) => x.keys.includes(norm(tw)));
        if (!w) rowBad('turns_to', `${q(tw)} is not a weather.${didYouMean(suggest(tw, L.weathers))} The weathers: ${list(cat.weathers.map((x) => x.label))}. Leave it empty when the weather stays.`, tw);
        else if (w.id !== weather) turnsTo = w.id;
      }
      // the road at the start (ROADS): by its label, or its first word ("soaked")
      let road = null;
      const rv = r.v('road');
      if (rv) {
        road = (Object.entries(ROADS).find(([id, x]) => [norm(id), norm(x.label), norm(x.label.replace(/ road$/, ''))].includes(norm(rv))) || [])[0] || null;
        if (!road) rowBad('road', `${q(rv)} is not a road. The roads: ${list(Object.values(ROADS).map((x) => x.label))}. Leave it empty for the weather's own.`, rv);
      }
      let service = false;
      const sv2 = r.v('service');
      // (the event's first stage, "shakedown": driven before SS1, its time counts for nobody: leagues.js shakedownOf)
      let sd = false;
      if (norm(sv2) === 'shakedown') {
        if (mode !== 'league' && mode !== 'rally') rowBad('service', 'Only a rally or a championship event can have a shakedown.', sv2);
        else if (r !== g.rows[0]) rowBad('service', 'Only the first stage of an event can be its shakedown.', sv2);
        else sd = true;
      } else if (sv2) {
        const b = boolOf(sv2);
        if (b === null) rowBad('service', `${q(sv2)} is not yes or no.`, sv2); else service = b;
      }
      // (a stage with a good day and time still counts for the order of those after it)
      // (after a shakedown any time goes: SS1 is set up as a rally of its own)
      if (dayOk && min !== null && !(prev && prev.day === day && min <= prev.min)) { prev = { day, min: sd ? -1 : min }; prevRow = r.row; }
      if (!ok) { skip = true; continue; }
      const most = mode === 'custom' ? Math.min(CUSTOM.stages, LIMITS.stages) : LIMITS.stages;
      if (stages.length >= most) { bad(r.row, 'stage', `At most ${most} stages in ${mode === 'custom' ? 'a custom event' : 'an event'}: this is stage number ${stages.length + 1}.${mode === 'custom' ? '' : ' Split the event in two.'}`); skip = true; break; }
      if (stages.filter((x) => x.day === day).length >= LIMITS.stagesPerDay) { bad(r.row, 'stage', `At most ${LIMITS.stagesPerDay} stages on a day: day ${day} is full. Put this stage on day ${day + 1}.`); skip = true; continue; }
      stages.push({ track: hit.st.track, day, service, weather, ...(sd ? { shakedown: true } : {}), ...(turnsTo ? { turnsTo } : {}), ...(road ? { road } : {}), time: hhmm(min) });
      where.push({ row: r.row, rally: hit.rally, len: hit.st.lengthM });
    }

    // when it opens and closes
    let opens = null, closes = null, custom = null;
    if (mode === 'custom') {                 // (a custom event: its session, src/customrules.js; it opens when it starts)
      const when = (key) => {
        const s = setting(key);
        if (!s.val) return null;
        const p = parseWhen(s.val, tz);
        if (p.error) { bad(s.at, key, p.error, { value: shown(s.val) }); return undefined; }
        return p.ms;
      };
      const num = (key) => {
        const s = setting(key), [lo, hi] = byKey[key].number;
        if (!s.val) return null;
        if (!/^\d+(\.0+)?$/.test(s.val) || +s.val < lo || +s.val > hi) { bad(s.at, key, `${q(s.val)} is not allowed for "${byKey[key].head}": a whole number from ${lo} to ${hi}.`, { value: shown(s.val) }); return undefined; }
        return Math.round(+s.val);
      };
      const st = when('starts'), su = when('signup');
      const f = { starts: st === null ? Math.ceil((now + 3600000) / 900000) * 900000 : st, signupFrom: su === null ? now : su,
        maxDrivers: num('max_drivers'), gapS: num('gap'), turnS: num('turn'), breakMin: num('break'), firstMin: num('first'), openMin: num('runs') };
      if (f.openMin && f.openMin < CUSTOM.openMin[0]) { bad(setting('runs').at, 'runs', `${f.openMin} minutes is too short for "Runs for (min)": ${CUSTOM.openMin[0]} to ${CUSTOM.openMin[1]}, or 0 to have it worked out from the stages.`, { value: String(f.openMin) }); f.openMin = undefined; }
      const pub = flag('public'), crew = flag('crew');
      const about = setting('about').val;
      if (Object.values(f).every((x) => x !== undefined)) {
        const d = { maxDrivers: CUSTOM.driversDefault, gapS: CUSTOM.gapDefault, turnS: CUSTOM.turnDefault, breakMin: CUSTOM.breakDefault, firstMin: CUSTOM.firstDefault, openMin: 0 };
        for (const k of Object.keys(d)) if (f[k] === null) f[k] = d[k];
        Object.assign(f, { public: pub !== false, crew: crew === true, about });
        const c = checkCustom({ ...f, name: g.name }, now);
        if (c.error) bad(setting('starts').at, /start/.test(c.error) ? 'starts' : /registration/.test(c.error) ? 'signup' : 'event', `${c.error[0].toUpperCase()}${c.error.slice(1)}.`, { value: shown(setting('starts').val) });
        else { custom = f; opens = c.value.starts; closes = c.value.starts + (c.value.openMs || CUSTOM.openMin[1] * 60000); }
      }
    } else if (mode !== 'cup') {
      const o = setting('opens'), c = setting('closes');
      if (o.val) { const p = parseWhen(o.val, tz); if (p.error) bad(o.at, 'opens', p.error, { value: shown(o.val) }); else opens = p.ms; }
      else opens = mode === 'league' && prevClose ? prevClose : Math.ceil(now / 3600000) * 3600000;
      if (c.val) { const p = parseWhen(c.val, tz); if (p.error) bad(c.at, 'closes', p.error, { value: shown(c.val) }); else closes = p.ms; }
      else if (opens !== null) closes = opens + 7 * 86400000;
      if (opens !== null && closes !== null) {
        if (closes <= opens) bad(c.val ? c.at : first, 'closes', `The event closes before it opens: Closes (${c.val || 'the default'}) must be later than Opens (${o.val || 'the default'}).`, { value: shown(c.val) });
        else if (closes - opens > LIMITS.windowDays * 86400000) bad(c.val ? c.at : first, 'closes', `The event would be open ${Math.ceil((closes - opens) / 86400000)} days: at most ${LIMITS.windowDays}.`, { value: shown(c.val) });
        else if (closes < now + 3600000) bad(c.val ? c.at : first, 'closes', 'The event closes in the past, or within the hour: it must stay open for at least another hour.', { value: shown(c.val) });
      }
    }
    let seasonId, seasonName = '';
    if (mode === 'league') {
      const s = setting('season');
      seasonName = s.val;
      if (seasons) {
        const n = norm(s.val);
        if (!s.val) seasonId = seasons.length ? seasons[seasons.length - 1].id : 'new';
        else if (['none', 'oneoff', 'no', 'nochampionship'].includes(n)) seasonId = null;
        else if (n === 'new') seasonId = 'new';
        else {
          const hit = seasons.find((x) => norm(x.name) === n);
          if (hit) seasonId = hit.id;
          else bad(s.at, 'season', `This league has no season called ${q(s.val)}.${didYouMean(suggest(s.val, seasons.map((x) => ({ label: x.name, keys: [norm(x.name)] }))))} ${seasons.length ? `Its seasons: ${list(seasons.map((x) => x.name))}.` : 'It has no season yet.'} Write "new" for a new season or "none" for a one-off event.`, { value: shown(s.val) });
        }
      }
    }

    if (errors.length > e0 || skip || !stages.length) {
      if (!stages.length && errors.length === e0) bad(first, 'stage', 'This event has no stages.');
      return null;
    }
    // the last word: the builder's own checks (what the rows can't see)
    const input = { name: g.name || 'Cup match', rally: where[0].rally, ...(car ? { car } : own ? { classes: own } : cars ? { cars } : carClass ? { carClass } : { carClasses }), ...(byClass === undefined ? {} : { byClass }), rules, stages, hide,
      opens: mode === 'cup' ? now : opens, closes: mode === 'cup' ? now + 2 * 3600000 : closes };
    const sdn = shakedownOf(stages);
    const c = checkEvent(input, cat, now, { shakedown: mode === 'league' || mode === 'rally', roads: mode === 'league' || mode === 'rally' });
    if (c.error) {
      const m = /^SS(\d+):/.exec(c.error), at = m ? where[+m[1] - 1 + sdn] : null;
      bad(at ? at.row : first, null, c.error);
      return null;
    }
    const v = c.value;
    const locs = [...new Set(where.map((w) => w.rally))];
    const body = { name: g.name || '', rally: where[0].rally, ...(v.car ? { car: v.car } : v.car_classes ? { carClasses: v.car_classes } : { carClass: v.car_class }),
      // (cars: what the event is made from; pickedCars: the same, as the form reads an event)
      ...(ownClasses(v) ? { classes: ownClasses(v) } : v.cars ? { cars: v.cars, pickedCars: v.cars } : {}), ...(v.car ? {} : { byClass: !v.one_table }),
      rules: v.rules, stages: v.stages, hide: v.hide || { weather: false, times: false, stages: false },
      hideSet: v.hide || { weather: false, times: false, stages: false } };
    if (mode === 'league' || mode === 'rally') { body.opens = v.opens; body.closes = v.closes; }
    return { name: g.name, rows: [first, g.rows[g.rows.length - 1].row], season: mode === 'league' ? (seasons ? seasonId : seasonName) : undefined,
      seasonName: mode === 'league' ? seasonName : undefined, body, ...(custom ? { custom } : {}),
      summary: { stages: v.stages.length - sdn, days: v.stages[v.stages.length - 1].day, km: Math.round(where.slice(sdn).reduce((a, w) => a + (w.len || 0), 0) / 100) / 10,
        places: locs, car: v.car || (v.cars ? eventCars(v).join(', ') : null), classes: v.car_classes || (v.car_class ? [v.car_class] : []),
        ...(mode === 'cup' ? {} : mode === 'custom' ? { opens: v.opens, closes: custom.openMin ? v.closes : null } : { opens: v.opens, closes: v.closes }) } };
  }
}
const colLetter = (i) => { let s = ''; for (i++; i > 0; i = Math.floor((i - 1) / 26)) s = String.fromCharCode(65 + ((i - 1) % 26)) + s; return s; };

/** The errors the way they are listed: no more than SHEET.maxErrors, and how many were left out. */
export function capErrors(errors) {
  return { errors: errors.slice(0, SHEET.maxErrors), more: Math.max(0, errors.length - SHEET.maxErrors) };
}

// ------------------------------------------------------------------ the template

/** The locations the examples are made in: the game's own (a COMMUNITY track's, `community`, needs installing first), any
 *  with stages if there are none of those. */
const examplePlaces = (cat) => {
  const all = cat.rallies.filter((r) => r.stages.length), own = all.filter((r) => !r.community);
  return own.length ? own : all;
};
/** The examples the template starts with, made of the catalog's own stages so they always import: [[row object]] (one
 *  array a event; a row object is by column key). */
function exampleEvents(cat, now) {
  const withStages = examplePlaces(cat);
  if (!withStages.length) return [];
  const first = withStages.find((r) => r.name === 'Wales') || withStages[0];
  const second = withStages.find((r) => r !== first) || first;
  const stage = (r, i) => `${r.name}: ${r.stages[i % r.stages.length].name}`;
  const d0 = new Date(now); d0.setUTCHours(18, 0, 0, 0);
  const at = (days) => fmtUtc(d0.getTime() + days * 86400000);
  const car = (cat.cars.find((c) => c.cls === 'Rally2/R5') || cat.cars[0]).name;
  const cls = (cat.classes.find((c) => c.cls === 'Rally2/R5') || cat.classes[0]).cls;
  const wx = (label) => (cat.weathers.some((w) => w.label === label) ? label : cat.weathers[0].label);
  const make = (head, rally, plan) => plan.map(([day, i, time, weather, service, turnsTo], n) =>
    ({ ...(n === 0 ? head : {}), day: String(day), stage: stage(rally, i), time, weather: wx(weather), service, ...(turnsTo ? { turns_to: wx(turnsTo) } : {}) }));
  return [
    make({ event: `Round 1: ${first.name}`, opens: at(3), closes: at(10), class: cls }, first,
      [[1, 0, '09:00', 'Clear', ''], [1, 1, '11:30', 'Light clouds', '', 'Light rain'], [1, 2, '14:00', 'Clear', 'yes'], [2, 3, '09:00', 'Light rain', ''], [2, 4, '12:00', 'Light fog', '']]),
    make({ event: `Round 2: ${second.name}`, closes: at(17), car, damage: 'severe', wear: 'light', failures: 'light', retire: '10', hide_weather: 'no' }, second,
      [[1, 0, '10:00', 'Clear', ''], [1, 1, '13:00', 'Clear', ''], [2, 2, '10:00', 'Light clouds', '']]),
  ];
}

/** A custom event's example (src/customevents.js): an evening session, stages from two countries, one car. */
function exampleCustom(cat, now) {
  const withStages = examplePlaces(cat);
  if (!withStages.length) return [];
  const first = withStages.find((r) => r.name === 'Wales') || withStages[0];
  const second = withStages.find((r) => r !== first) || first;
  const d0 = new Date(now); d0.setUTCHours(20, 0, 0, 0);
  const car = (cat.cars.find((c) => c.cls === 'Rally2/R5') || cat.cars[0]).name;
  const wx = (label) => (cat.weathers.some((w) => w.label === label) ? label : cat.weathers[0].label);
  const head = { event: 'Friday Night Rally', starts: fmtUtc(d0.getTime() + 2 * 86400000), signup: '', max_drivers: String(CUSTOM.driversDefault),
    gap: String(CUSTOM.gapDefault), turn: String(CUSTOM.turnDefault), break: String(CUSTOM.breakDefault), first: String(CUSTOM.firstDefault), runs: '0',
    public: 'yes', crew: 'no', about: 'Three stages, two countries. Be on time!', car, hide_stages: 'yes', hide_weather: 'no', hide_times: 'no', splits: 'yes' };
  const rows = [[first, 0, '20:00', 'Clear'], [first, 1, '20:30', 'Light clouds', 'Light rain'], [second, 0, '21:00', 'Clear']];
  return [rows.map(([r, i, time, weather, turnsTo], n) => ({ ...(n === 0 ? head : {}), day: '1', stage: `${r.name}: ${r.stages[i % r.stages.length].name}`,
    time, weather: wx(weather), ...(turnsTo ? { turns_to: wx(turnsTo) } : {}) }))];
}

/** The template's table for a mode: {cols, head: [..], rows: [[..]]}. A league's has two events, a rally's and a cup's one. */
export function templateTable(cat, mode = 'league', now = Date.now(), given = null) {
  if (!MODES.includes(mode)) mode = 'league';
  const cols = colsOf(mode);
  const events = given || (mode === 'custom' ? exampleCustom(cat, now) : exampleEvents(cat, now).slice(0, mode === 'league' ? 2 : 1));
  return { cols, head: cols.map((c) => c.head), rows: events.flat().map((r) => cols.map((c) => r[c.key] || '')) };
}

const csvLine = (cells, d) => cells.map((c) => { const s = String(c == null ? '' : c); return s.includes(d) || /["\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; }).join(d);
/** The CSV template, with the lists of what it takes on its right: UTF-8 with the BOM Excel wants, CRLF lines. sep: ',' or ';' (a European Excel's list separator). */
export function templateCsv(cat, mode = 'league', { sep = ',', now = Date.now(), events = null } = {}) {
  const t = templateTable(cat, mode, now, events);
  const d = sep === ';' ? ';' : ',';
  const lists = listCells(cat), blank = t.head.map(() => ''), n = Math.max(t.rows.length, ...lists.map((l) => l.length));
  const body = Array.from({ length: n }, (_, i) => [...(t.rows[i] || blank), '', ...lists.map((l) => l[i] || '')]);
  return '﻿' + [[...t.head, '', ...LISTS], ...body].map((r) => csvLine(r, d)).join('\r\n') + '\r\n';
}

const WHAT = { league: 'a league', rally: 'a rally', cup: "a cup's matches", custom: 'a custom event' };
const WHERE = { league: "the league's NEW EVENT page", rally: 'the NEW RALLY page', cup: "the cup's creation form (CUPS page)", custom: 'the NEW CUSTOM EVENT page (MULTIPLAYER > Custom events)' };
const lines = (s, width) => Math.max(1, Math.ceil(String(s).length / width));

/** The Excel template: the Events sheet (header, an example, a drop-down and a tip on every cell that takes a set of
 *  values), a Guide and the Lists (stages with their lengths, cars, classes, weathers). */
export function templateXlsx(cat, mode = 'league', { now = Date.now(), events: given = null } = {}) {
  if (!MODES.includes(mode)) mode = 'league';
  const t = templateTable(cat, mode, now, given);
  const L = lookups(cat);
  const stageList = L.stages.map((x) => ({ label: x.label, rally: x.rally, len: x.st.lengthM }));
  // (the pool's cars, drivers' mods, after the game's own: the user, 24 Dec 2026, "the templates for organizers")
  const mods = cat.modCars || [], cars = cat.cars.concat(mods), classes = cat.classes, weathers = cat.weathers;
  const last = SHEET.validatedRows + 1;
  const range = (k) => { const l = colLetter(t.cols.findIndex((c) => c.key === k)); return `${l}2:${l}${last}`; };
  const inline = (a) => `"${a.join(',')}"`;
  const SRC = { stages: `Lists!$A$2:$A$${stageList.length + 1}`, cars: `Lists!$F$2:$F$${cars.length + 1}`,
    classes: `Lists!$J$2:$J$${classes.length + 1}`, weathers: `Lists!$N$2:$N$${weathers.length + 1}`,
    yesno: inline(['yes', 'no']), onoff: inline(['on', 'off']), penalties: inline(PENALTIES), assists: inline(ASSISTS), camera: inline(CAMERAS), backinas: inline(BACK_IN_AS) };
  const validations = t.cols.map((c) => {
    const v = { sqref: range(c.key), title: c.head, prompt: c.help + (c.def ? ` Empty: ${c.def}.` : '') };
    if (c.list) {
      // (a rally or a championship event may open with a shakedown)
      const values = c.key === 'service' && (mode === 'league' || mode === 'rally') ? ['yes', 'no', 'shakedown'] : c.values || (c.list === 'yesno' ? ['yes', 'no'] : c.list === 'onoff' ? ['on', 'off'] : null);
      Object.assign(v, { type: 'list', f1: c.list === 'levels' ? inline(c.values) : values && c.key === 'service' ? inline(values) : SRC[c.list], warn: !!c.warn, errorTitle: c.head,
        error: c.key === 'car' ? 'Not in the list. Several cars can be typed, with a semicolon between them; the import checks them.'
          : c.warn ? 'Not in the list. A class can be typed (several with commas); the import checks it.'
          : values ? `Pick one of: ${values.join(', ')}.` : `Pick it from the list (the Lists sheet has them all).` });
    } else if (c.number) {
      Object.assign(v, { type: 'whole', op: 'between', f1: String(c.number[0]), f2: String(c.number[1]), errorTitle: c.head, error: `A whole number from ${c.number[0]} to ${c.number[1]}.` });
    }
    return v;
  });
  const events = {
    name: 'Events', freeze: { rows: 1 }, heights: { 0: 32 }, validations,
    cols: t.cols.map((c) => ({ width: c.width, style: c.number ? 0 : STYLE.text })),
    rows: [t.cols.map((c) => ({ v: c.head, s: c.need || c.key === 'car' || c.key === 'class' ? STYLE.headRequired : STYLE.headOptional })),
      ...t.rows.map((r) => r.map((v, j) => (t.cols[j].number ? (v === '' ? '' : { v: +v }) : { v, s: STYLE.text })))],
  };

  // the guide
  const W = 112;
  const g = [], merges = [], heights = {};
  const para = (v, s = STYLE.wrap) => { heights[g.length] = 15 * lines(v, W) + 3; merges.push(`A${g.length + 1}:B${g.length + 1}`); g.push([{ v, s }]); };
  g.push([{ v: `ACR Daily: events for ${WHAT[mode]}, in a spreadsheet`, s: STYLE.title }]);
  g.push([]);
  g.push([{ v: 'How it works', s: STYLE.bold }]);
  para(`1. On the Events sheet every ROW IS ONE STAGE. ${mode === 'cup' ? 'The first row carries the settings of the match (car or class, rules); leave them empty on the rows below.'
    : mode === 'custom' ? 'The first row carries the settings of the event (its name, when it starts, how the session runs, car or class, rules); leave them empty on the rows below. One file is one event.'
    : 'The first row of an event carries its settings (its name, dates, car or class, rules); leave them empty on the rows below. A new name in the Event column starts the next event, so a whole season fits in one file.'}`);
  para('2. Pick the stage, car, class, weather and each setting from the drop-down of its cell; select a cell to read what it takes. Red headers must be filled, grey ones are optional and have a default.');
  para(given ? '3. This file is a copy of an existing event, made with the same template. Change what you like (the dates first: an event must still be open for an hour or more) and import it as a new event; add more events below if you want.'
    : '3. Replace the example (or delete its rows) with your own. The example works as it is: import it to see what it makes.');
  para(`4. Save it and import it on ${WHERE[mode]}. The .xlsx works as it is; a CSV works too (File > Save As > "CSV UTF-8", with the Events sheet open). Every problem is listed with its row and column, and nothing is saved until you press the button.`);
  g.push([]);
  g.push([{ v: 'The columns', s: STYLE.bold }]);
  g.push([{ v: 'Column', s: STYLE.headList }, { v: 'What it takes', s: STYLE.headList }]);
  for (const c of t.cols) {
    const must = c.need ? 'Always filled. ' : c.key === 'car' || c.key === 'class' ? 'Fill Car or Class. ' : '';
    const body = `${must}${c.help}${c.def ? ` Empty: ${c.def}.` : ''}`;
    heights[g.length] = 15 * lines(body, 100) + 3;
    g.push([{ v: c.head, s: STYLE.bold }, { v: body, s: STYLE.wrap }]);
  }
  g.push([]);
  g.push([{ v: 'Good to know', s: STYLE.bold }]);
  para(mode === 'custom' ? `Limits: ${Math.min(CUSTOM.stages, LIMITS.stages)} stages and ${LIMITS.stagesPerDay} stages a day; ${CUSTOM.drivers[0]} to ${CUSTOM.drivers[1]} drivers; it starts 10 minutes to ${CUSTOM.aheadDays} days from now; ${CUSTOM.perOwner} of your events to come at once.`
    : `Limits: ${LIMITS.stages} stages, ${LIMITS.days} days and ${LIMITS.stagesPerDay} stages a day for an event${mode === 'cup' ? '.' : `; open at most ${LIMITS.windowDays} days${mode === 'league' ? `; ${SHEET.maxEvents} events in a file` : ''}.`}`);
  para('The stages of an event may come from several locations. Each day opens with a service park; put "yes" in Service park to have one more before a stage.');
  // (the community tracks in the lists, 14 Dec 2026: the user, "add the community stages ... to the csv league templates")
  const comm = cat.rallies.filter((r) => r.community && r.stages.length);
  if (comm.length) {
    const newer = comm.filter((r) => r.minApp && r.minApp !== COMMUNITY_EVENTS_APP);
    const byApp = [...new Set(newer.map((r) => r.minApp))].map((v) => `${newer.filter((r) => r.minApp === v).map((r) => r.name).join(', ')}: ACR Daily ${v} or newer.`);
    para(`Community tracks (${comm.map((r) => r.name).join(', ')}) are not in the game itself: each driver installs them from the app's DOWNLOADS page, and DRIVE offers it.${byApp.length ? ' ' + byApp.join(' ') : ''}`);
  }
  if (mods.length) para(`Cars made by drivers (${mods.map((c) => c.name).join(', ')}) are at the end of the Car list, group Mods. They are not in the game itself: each driver installs the car from the app's DOWNLOADS page, and DRIVE offers it (ACR Daily ${MODS_APP} or newer). Put one under Car, alone or with others; the drivers of a Class never have them.`);
  para('Weather: Weather is how a stage starts; Turns to (if filled) is what it changes to during the stage, the same for every driver.' + (mode === 'cup' ? '' : ' Real weather (a place) gives every stage the real weather of that place instead.'));
  if (mode === 'cup') para("A cup has one event: every row under the header is a stage of it. Its dates and season are not used: the cup sets its rounds.");
  else if (mode === 'rally') para('A rally is one event. The Season column is not used.');
  else if (mode === 'custom') {
    para('A custom event is one session driven live: at Starts the start list comes out and the cars go one at a time (Car 1 starts, Interval, Turn), with a Break between stages. Whoever has not finished when it ends is DNF.');
    para('The import fills the form: add a logo there if you like, then create the event. Crews: a co-driver reads the notes in the car, in the app or on a phone.');
  }
  else {
    para('An empty Opens means "when the event above closes": give the first event its date and the rounds follow each other. An empty Closes means 7 days after it opens.');
    para('Season: leave it empty for the latest season of the league, write a season\'s name, "new" for a new season or "none" for a one-off event.');
  }
  if (mode !== 'cup') para('Dates are read in the time zone of the browser that imports the file. Add Z (or +01:00) after the time to say another one.');
  para('The game changed, or a stage is missing from the lists? Download the template again: its lists come from the website.');
  const guide = { name: 'Guide', noGrid: true, cols: [{ width: 24 }, { width: 100 }], rows: g, merges, heights };

  // the lists
  const n = Math.max(stageList.length, cars.length, classes.length, weathers.length);
  const H = (v) => ({ v, s: STYLE.headList });
  const lrows = [[H('Stage (as in the drop-down)'), H('Location'), H('Length (km)'), H('Surface'), '', H('Car'), H('Class'), H('Group'), '', H('Class'), H('Group'), H('Cars of the class'), '', H('Weather')]];
  const surface = new Map(cat.rallies.map((r) => [r.name, r.surface || '']));
  for (let i = 0; i < n; i++) {
    const s = stageList[i], car = cars[i], k = classes[i], w = weathers[i];
    lrows.push([s ? s.label : '', s ? s.rally : '', s ? Math.round(s.len / 100) / 10 : '', s ? surface.get(s.rally) : '', '',
      car ? car.name : '', car ? car.cls : '', car ? car.group : '', '', k ? k.cls : '', k ? k.group : '',
      k ? cat.cars.filter((c) => c.cls === k.cls).map((c) => c.name).join(', ') : '', '', w ? w.label : '']);
  }
  const lists = { name: 'Lists', freeze: { rows: 1 }, rows: lrows,
    cols: [42, 14, 11, 10, 3, 34, 11, 12, 3, 11, 12, 60, 3, 16].map((width) => ({ width })) };
  return xlsxWrite([events, guide, lists]);
}

// ------------------------------------------------------------------ an event as a sheet

const fmtZoned = (ms, tz) => {
  const f = new Intl.DateTimeFormat('en-GB', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
  const g = Object.fromEntries(f.formatToParts(new Date(ms)).map((x) => [x.type, x.value]));
  return `${g.year}-${g.month}-${g.day} ${g.hour}:${g.minute}`;
};
const yn = (b) => (b ? 'yes' : 'no');
const json = (v) => (typeof v === 'string' ? JSON.parse(v) : v);

/** Events as stored (rows of league_events) -> what templateXlsx / templateCsv take as `events`: one array of rows by
 *  column key for each event, in the form the importer reads back (the same event, said in the template's words).
 *  tz: the dates in this time zone (as the importer will read them); none: UTC, marked Z. The season is left empty
 *  (the league the copy goes to has its own); a stage the catalog doesn't know is written as its track name. */
export function exportEvents(evs, cat, { tz = null } = {}) {
  const label = new Map(lookups(cat).stages.map((x) => [x.st.track, x.label]));
  const weather = new Map(cat.weathers.map((w) => [w.id, w.label]));
  const when = (ms) => (tz && goodZone(tz) ? fmtZoned(ms, tz) : `${fmtUtc(ms)}Z`);
  return evs.map((ev) => {
    const rules = ev.rules ? json(ev.rules) : {};
    const classes = ev.car_classes ? json(ev.car_classes) : ev.car_class ? [ev.car_class] : [];
    const hide = ev.hide ? json(ev.hide) : null;
    const head = { event: ev.name, opens: when(ev.opens), closes: when(ev.closes), car: ev.car || (ownClasses(ev) ? ownClasses(ev).map((k) => `${k.name}: ${k.cars.join('; ')}`).join(' | ') : (eventCars(ev) || []).join('; ')), class: ev.cars ? '' : classes.join(', '),
      respawn: rules.respawn === false ? 'off' : 'on', assists: rules.assists || 'any', camera: rules.camera === 'cockpit' ? 'cockpit' : 'any', hardcore: yn(rules.hardcore),
      retire: rules.retire ? String(rules.retire) : '', back_in: rules.superrally ? String(rules.superrally) : '', ...(rules.superrallyAs === 'slowest' ? { back_in_as: 'slowest' } : {}), ...(ev.one_table ? { by_class: 'no' } : {}), hide_stages: yn(hide && hide.stages), hide_weather: yn(hide && hide.weather), hide_times: yn(hide && hide.times),
      splits: yn(rules.splits), own_stages: yn(rules.ownStages), real_weather: rules.realWeather && rules.realWeather.name ? `${rules.realWeather.name} (${rules.realWeather.lat}, ${rules.realWeather.lon})` : '' };
    if (!rules.hardcore) {                                  // (Hardcore Mode locks these: leaving them empty says so)
      Object.assign(head, { damage: rules.damage === false ? 'off' : rules.damageIntensity || 'light', wear: rules.wear || 'light',
        failures: rules.failures || 'off', penalty: rules.penalty || 'light' });
    }
    return json(ev.stages).map((s, i, all) => ({ ...(i === 0 ? head : {}), day: String(s.day), stage: label.get(s.track) || s.track,
      time: s.time, weather: weather.get(s.weather) || s.weather, ...(s.turnsTo ? { turns_to: weather.get(s.turnsTo) || s.turnsTo } : {}), ...(s.road && ROADS[s.road] ? { road: ROADS[s.road].label } : {}),
      service: s.shakedown ? 'shakedown' : s.service && i > shakedownOf(all) && all[i - 1].day === s.day ? 'yes' : '' }));
  });
}
