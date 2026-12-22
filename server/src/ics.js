// What the iCalendar feeds share (RFC 5545): MY CALENDAR (src/calendar.js) and Road to Pro's (src/careercal.js).
// An event open for more than a day is an all-day one (issue #170, 22 Dec 2026): Google moves a long timed event to its
// all-day row by itself, Apple's Calendar draws it as a full column in every day. All-day dates have no time zone, so the
// days are the reader's: their browser's zone, kept when they open their calendar's page (calendar_feeds.tz, 0105), else
// their country's, else UTC; the exact hours go in the description.

import { goodZone } from './eventsheet.js';

export const DAY = 86400000;
export const stamp = (t) => new Date(t).toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '');
export const esc = (s) => String(s).replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n');

/** A content line folded at 75 octets (RFC 5545 3.1). */
export function fold(line) {
  const out = [];
  let cur = '', n = 0;
  for (const ch of line) {
    const b = new TextEncoder().encode(ch).length;
    if (n + b > 75) { out.push(cur); cur = ' '; n = 1; }
    cur += ch; n += b;
  }
  out.push(cur);
  return out.join('\r\n');
}

// a country's time zone (players.country); one of several: where most of its people live
const ZONES = { ar: 'America/Argentina/Buenos_Aires', at: 'Europe/Vienna', au: 'Australia/Sydney', be: 'Europe/Brussels', bg: 'Europe/Sofia',
  br: 'America/Sao_Paulo', ca: 'America/Toronto', ch: 'Europe/Zurich', cl: 'America/Santiago', cn: 'Asia/Shanghai', co: 'America/Bogota',
  cy: 'Asia/Nicosia', cz: 'Europe/Prague', de: 'Europe/Berlin', dk: 'Europe/Copenhagen', ee: 'Europe/Tallinn', es: 'Europe/Madrid',
  fi: 'Europe/Helsinki', fr: 'Europe/Paris', gb: 'Europe/London', gr: 'Europe/Athens', hk: 'Asia/Hong_Kong', hr: 'Europe/Zagreb',
  hu: 'Europe/Budapest', id: 'Asia/Jakarta', ie: 'Europe/Dublin', il: 'Asia/Jerusalem', in: 'Asia/Kolkata', is: 'Atlantic/Reykjavik',
  it: 'Europe/Rome', jp: 'Asia/Tokyo', ke: 'Africa/Nairobi', kr: 'Asia/Seoul', lt: 'Europe/Vilnius', lu: 'Europe/Luxembourg',
  lv: 'Europe/Riga', ma: 'Africa/Casablanca', mt: 'Europe/Malta', mx: 'America/Mexico_City', my: 'Asia/Kuala_Lumpur', nl: 'Europe/Amsterdam',
  no: 'Europe/Oslo', nz: 'Pacific/Auckland', pe: 'America/Lima', ph: 'Asia/Manila', pl: 'Europe/Warsaw', pt: 'Europe/Lisbon',
  ro: 'Europe/Bucharest', rs: 'Europe/Belgrade', ru: 'Europe/Moscow', se: 'Europe/Stockholm', sg: 'Asia/Singapore', si: 'Europe/Ljubljana',
  sk: 'Europe/Bratislava', th: 'Asia/Bangkok', tr: 'Europe/Istanbul', tw: 'Asia/Taipei', ua: 'Europe/Kyiv', us: 'America/New_York',
  uy: 'America/Montevideo', za: 'Africa/Johannesburg' };

/** The time zone a reader's days are in: the one their browser said, else their country's, else UTC. */
export function zoneOf(tz, country) {
  if (tz && String(tz).length <= 64 && goodZone(String(tz))) return String(tz);
  const z = ZONES[String(country || '').toLowerCase()];
  return z && goodZone(z) ? z : 'UTC';
}

/** The dates and hours of a feed in one time zone (its formatters made once: a feed has up to 400 events). */
export function calendarDays(tz = 'UTC') {
  const day = new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit' });
  const said = new Intl.DateTimeFormat('en-GB', { timeZone: tz, weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
  const date = (t) => {
    const p = Object.fromEntries(day.formatToParts(t).map((x) => [x.type, x.value]));
    return `${p.year}${p.month}${p.day}`;
  };
  // (a date's day after, by the calendar: a day of 23 or 25 hours, the clocks changed, is one day too)
  const next = (d) => stamp(Date.UTC(+d.slice(0, 4), +d.slice(4, 6) - 1, +d.slice(6, 8) + 1)).slice(0, 8);
  return {
    /** DTSTART and DTEND: a long event's first and last days (DTEND is the day after the last: it isn't in it). */
    when: (e, long) => (long
      ? [`DTSTART;VALUE=DATE:${date(e.start)}`, `DTEND;VALUE=DATE:${next(date(e.end - 1))}`]
      : [`DTSTART:${stamp(e.start)}`, `DTEND:${stamp(e.end)}`]),
    /** The exact hours, for a long event's description. */
    hours: (e) => `Opens: ${said.format(e.start)}\nCloses: ${said.format(e.end)}\n(${tz === 'UTC' ? 'UTC' : `${tz.replace(/_/g, ' ')} time`})`,
  };
}

/** A reminder at a moment of its own, or none once that has gone. (Not RELATED=END: Apple's Calendar reads it as before
 *  the start; and an all-day event's end is midnight.) */
export const alarmAt = (at, words, now) => (at > now
  ? ['BEGIN:VALARM', 'ACTION:DISPLAY', `DESCRIPTION:${esc(words)}`, `TRIGGER;VALUE=DATE-TIME:${stamp(at)}`, 'END:VALARM'] : []);