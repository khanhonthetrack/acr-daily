// ROAD TO PRO's calendar (the user, 14 Dec 2026: "calendar (make it downloadable and sync with gmail or microsoft
// outlook)"): an iCalendar feed of a driver's season and the next (its championship's rallies, the Finale, the side
// events and the Weekend Friendly's two sessions, the off-season, the sponsor pitch windows), with a reminder a day
// before a rally closes. GET /career/cal/<steam id>.ics follows the driver's championship (promoted or relegated, the
// feed changes with them); /career/cal.ics is everyone's (no side event's sponsor). Google Calendar and Outlook
// subscribe to the feed by its address (calendarLinks); the same file downloaded is a copy that never changes. No
// database for the dates: they are the rules' (careerdata.js); one query for the driver's championship.

import { CAREER, champOf, groupName, MARKET, offSeasonOf, rallyName, rallyWindow, ROTATIONS, seasonAt, seasonByIndex, sideCalendar,
  sideName, SIDES, stagesOfTier, tierIndex, tierOf } from './careerdata.js';

const DAY = 86400000;
const stamp = (t) => new Date(t).toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '');
const esc = (s) => String(s).replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n');
/** A content line folded at 75 octets (RFC 5545 3.1). */
function fold(line) {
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

/** The links an app or page shows to put the feed in a calendar. origin: the site's ('https://acrdaily.com'). */
export function calendarLinks(origin, sid = null) {
  const ics = `${origin}/career/cal${sid ? `/${sid}` : ''}.ics`;
  const webcal = ics.replace(/^https?:/, 'webcal:');
  return { ics, webcal, download: `${ics}?download=1`,
    google: `https://calendar.google.com/calendar/r?cid=${encodeURIComponent(webcal)}`,
    outlook: `https://outlook.live.com/calendar/0/addfromweb?url=${encodeURIComponent(ics)}&name=${encodeURIComponent('ACR Daily · Road to Pro')}`,
    office: `https://outlook.office.com/calendar/0/addfromweb?url=${encodeURIComponent(ics)}&name=${encodeURIComponent('ACR Daily · Road to Pro')}` };
}

/** The events of seasons k and k+1 for a championship (champ: a key, or null: everyone's): [{uid, start, end, title,
 *  about, alarm}] */
export function calendarEvents(k, champ, epoch = CAREER.epoch, site = 'https://acrdaily.com') {
  const c = champ ? champOf(champ) : null;
  const tier = c ? c.tier : null;
  const out = [];
  for (const i of [k, k + 1]) {
    if (i < 0) continue;
    const s = seasonByIndex(i, epoch);
    ROTATIONS[s.quarter].forEach((rally, j) => {
      const no = j + 1, w = rallyWindow(s, no), fin = no === CAREER.rallies;
      const stages = tier ? stagesOfTier(tier, fin) : null;
      out.push({ uid: `rally-${i}-${no}`, start: w.opens, end: w.closes, alarm: true,
        title: `${rallyName(no, rally)} · Road to Pro${c ? ` · ${c.name}` : ''}`,
        about: `${s.name}, ${fin ? 'the Season Finale (one week; prize money x2, points x1.5)' : `rally ${no} of ${CAREER.rallies} (open two weeks)`}`
          + `${stages ? `; ${stages} stages for the ${tierOf(tier).name} tier` : ''}. Hardcore Mode, no respawn. DRIVE it in ACR Daily: ${site}/career` });
    });
    for (const x of sideCalendar(s, tier ? tierIndex(tier) : null)) {
      if (x.kind === 'friendly') {
        for (const sl of x.slots) out.push({ uid: `friendly-${i}-${x.week}-${sl.key}`, start: sl.starts, end: sl.starts + 2 * 3600000,
          title: `${sideName(x, sl)} (live) · Road to Pro`, about: `${SIDES.friendly.about} Register for one of the two in ACR Daily.` });
        continue;
      }
      out.push({ uid: `side-${i}-${x.week}-${x.kind}`, start: x.opens, end: x.closes,
        title: `${tier || x.kind !== 'sponsor' ? sideName(x) : `Sponsor Day · ${x.rally}`} · Road to Pro`, about: `${SIDES[x.kind].about} Money, no points.` });
    }
    const mid = s.starts + (MARKET.midWeek - 1) * 7 * DAY;
    out.push({ uid: `pitch-${i}-1`, start: mid, end: mid + 7 * DAY, title: 'Sponsor pitch window · Road to Pro',
      about: 'Pitch to up to 3 brands for the seats still free in your group, for the rest of the season.' });
    const off = offSeasonOf(s);
    out.push({ uid: `off-${i}`, start: off.opens, end: off.closes, title: `Off-season · media day and sponsor pitches · Road to Pro`,
      about: `${s.name} is over: promotion and relegation are done. The ${seasonByIndex(i + 1, epoch).name} showroom batch, the media day's interview and the sponsor pitch window for next season.` });
  }
  return out.sort((a, b) => a.start - b.start);
}

/** The iCalendar text. */
export function icsOf(events, name, now) {
  const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//ACR Daily//Road to Pro//EN', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH',
    `X-WR-CALNAME:${esc(name)}`, 'X-WR-TIMEZONE:UTC', 'REFRESH-INTERVAL;VALUE=DURATION:PT6H', 'X-PUBLISHED-TTL:PT6H'];
  for (const e of events) {
    lines.push('BEGIN:VEVENT', `UID:${e.uid}@acrdaily.com`, `DTSTAMP:${stamp(now)}`, `DTSTART:${stamp(e.start)}`, `DTEND:${stamp(e.end)}`,
      `SUMMARY:${esc(e.title)}`, `DESCRIPTION:${esc(e.about)}`, 'TRANSP:TRANSPARENT');
    if (e.alarm) lines.push('BEGIN:VALARM', 'ACTION:DISPLAY', `DESCRIPTION:${esc(`${e.title} closes in a day`)}`, 'TRIGGER;RELATED=END:-P1D', 'END:VALARM');
    lines.push('END:VEVENT');
  }
  lines.push('END:VCALENDAR');
  return lines.map(fold).join('\r\n') + '\r\n';
}

/** GET /career/cal.ics and /career/cal/<steam id>.ics: the feed (a Response). */
export async function careerCalendar(env, path, url, now, epoch = CAREER.epoch) {
  const m = path.match(/^\/career\/cal(?:\/(\d{17}))?\.ics$/);
  if (!m) return null;
  let champ = null, who = null;
  if (m[1]) {
    const d = await env.DB.prepare('SELECT d.champ, d.grp, p.name FROM career_drivers d LEFT JOIN players p ON p.steam_id = d.steam_id WHERE d.steam_id = ?')
      .bind(m[1]).first();
    if (d) { champ = d.champ; who = `${d.name || 'Driver'} · ${champOf(d.champ).name} ${groupName(d.grp)}`; }
  }
  const s = seasonAt(Math.max(now, epoch), epoch);
  const body = icsOf(calendarEvents(s.index, champ, epoch, url.origin), `ACR Daily · Road to Pro${who ? ` · ${who}` : ''}`, now);
  return new Response(body, { headers: { 'Content-Type': 'text/calendar; charset=utf-8', 'Cache-Control': 'public, max-age=1800',
    ...(url.searchParams.has('download') ? { 'Content-Disposition': 'attachment; filename="road-to-pro.ics"' } : {}) } });
}
