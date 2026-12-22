// MY CALENDAR (the user, 14 Dec 2026: "implement the calendar ... in your profile and give options for synching your
// calendar in gmail or microsoft outlook and other ways for each events you enter (like online rallies, events, cups
// etc). Like a personal calendar directly synced"): every event a driver is in, as an iCalendar feed (RFC 5545) at a
// private address. Google Calendar, Outlook, Apple Calendar, Thunderbird... subscribe to it and fetch it again by
// themselves, so it keeps itself up to date; the same file downloaded is a copy that doesn't.
//
// In it, from a week ago to a year ahead (CAL):
//   - the events of my championships and rallies (I'm a member; banned: none), my 1V1s, cup and team matches (only_ids:
//     their drivers), and anything I started (league_entries): each from its opening to its close
//   - my cups' and team cups' rounds still to come while I am (my team is) still in: each round's window from the cup's
//     start and its round length, as cups.js roundCloses has them, named as the cup names its rounds (roundName)
//   - the live rallies I registered for (live_signups: ranked sessions, special events, CUSTOM events), from their hour
//     to their close; once a session's rally is made it is that event, under the same UID (a calendar moves it in place)
// Never more than the driver sees anyway: what an event races (its location, its car or class), never its stages.
//
//   GET  /api/me/calendar            my next events (the profile's list) and my feed's links (the feed made on the first
//                                    ask)
//                                    (?tz=: the browser's time zone, kept for the feed's all-day events: src/ics.js)
//   POST /api/me/calendar/reset      a new address: the old one stops working (shared by mistake)
//   GET  /cal/<token>.ics            the feed: no sign-in, the token is its key (?download=1: as a file to keep)
// Table: calendar_feeds (0083; tz: 0105).

import { bracketSize, roundName } from './cups.js';
import { alarmAt, calendarDays, esc, fold, stamp, zoneOf } from './ics.js';
import { LIVE, isLiveEvent, liveSessionOf, seriesOf } from './liverallies.js';

const MIN = 60000, HOUR = 3600000, DAY = 86400000;
export const CAL = { pastMs: 7 * DAY, aheadMs: 366 * DAY, max: 400, listMax: 60, cacheS: 900 };
const TOKEN_RE = /^[A-Za-z0-9_-]{32}$/;
// what each kind is, in the feed's own words (the pages translate their own: the event's `kind`)
const KIND_WORDS = { league: 'Championship round', event: 'Rally', h2h: '1V1', cup: 'Cup match', th2h: 'Team 1V1',
  tcup: 'Team cup match', live: 'Live rally', custom: 'CUSTOM event', cupround: 'Cup round', tcupround: 'Team cup round' };
const LEAGUE_KINDS = new Set(['league', 'event', 'h2h', 'cup', 'th2h', 'tcup']);

/** A new feed token: 24 random bytes, base64url (32 characters). */
export function newToken() {
  const b = new Uint8Array(24);
  crypto.getRandomValues(b);
  return btoa(String.fromCharCode(...b)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

/** The links a page shows to put the feed in a calendar. origin: the site's ('https://acrdaily.com'). */
export function calendarLinks(origin, token, name = 'ACR Daily') {
  const ics = `${origin}/cal/${token}.ics`;
  const webcal = ics.replace(/^https?:/, 'webcal:');
  const n = encodeURIComponent(name);
  // (Google takes the webcal:// address as it is in cid: a subscription it fetches again by itself, never an import; the
  // token is base64url, so nothing in it needs escaping)
  return { ics, webcal, download: `${ics}?download=1`,
    google: `https://calendar.google.com/calendar/r?cid=${webcal}`,
    outlook: `https://outlook.live.com/calendar/0/addfromweb?url=${encodeURIComponent(ics)}&name=${n}`,
    office: `https://outlook.office.com/calendar/0/addfromweb?url=${encodeURIComponent(ics)}&name=${n}` };
}

const ids = (s) => { try { const a = JSON.parse(s || 'null'); return Array.isArray(a) ? a : []; } catch { return []; } };
const carOf = (ev) => ev.car || (ids(ev.car_classes).length ? ids(ev.car_classes).join(' / ') : ev.car_class) || '';
const MINE = { finished: 'You finished it.', dnf: 'You retired from it (DNF).', running: 'You have started it.' };
/** The rounds a cup is drawn into: from its first round's matches once drawn, else from who has entered so far. */
const roundsOf = (c) => Math.max(1, Math.round(Math.log2(c.r1 ? c.r1 * 2 : bracketSize(Math.max(2, c.n || 0)))));

/** My events, from CAL.pastMs ago to CAL.aheadMs ahead, soonest first: [{uid, kind, title, start, end, url, about,
 *  where, car, mine, alarm}] (alarm: 'live' half an hour before the start, else before the close). */
export async function calendarEvents(env, sid, now, site) {
  const from = now - CAL.pastMs, to = now + CAL.aheadMs;
  const [evq, cq, tq, lq] = await env.DB.batch([
    env.DB.prepare(`SELECT e.id, e.league_id, e.name, e.rally, e.car, e.car_class, e.car_classes, e.opens, e.closes, e.only_ids,
        e.rules, l.name AS league_name, l.kind AS league_kind,
        (SELECT x.status FROM league_entries x WHERE x.event_id = e.id AND x.steam_id = ?1) AS mine
      FROM league_events e JOIN leagues l ON l.id = e.league_id
      WHERE e.closes > ?2 AND e.opens < ?3 AND (EXISTS (SELECT 1 FROM json_each(e.only_ids) WHERE value = ?1)
        OR (e.only_ids IS NULL AND EXISTS (SELECT 1 FROM league_members m WHERE m.league_id = e.league_id AND m.steam_id = ?1)
          AND NOT EXISTS (SELECT 1 FROM league_bans b WHERE b.league_id = e.league_id AND b.steam_id = ?1))
        OR EXISTS (SELECT 1 FROM league_entries x WHERE x.event_id = e.id AND x.steam_id = ?1))
      ORDER BY e.opens LIMIT ?4`).bind(sid, from, to, CAL.max),
    // (a nations cup's bracket is of countries: my side is the country I joined for)
    env.DB.prepare(`SELECT c.id, c.name, c.starts, c.round_hours, c.status, c.round,
        (SELECT COUNT(DISTINCT COALESCE(x.nation, x.steam_id)) FROM cup_entries x WHERE x.cup_id = c.id) AS n,
        (SELECT COUNT(*) FROM cup_matches m WHERE m.cup_id = c.id AND m.round = 1) AS r1,
        EXISTS (SELECT 1 FROM cup_matches m WHERE m.cup_id = c.id AND COALESCE(ce.nation, ?1) IN (m.a, m.b)
          AND m.winner IS NOT NULL AND m.winner <> COALESCE(ce.nation, ?1)) AS out
      FROM cups c JOIN cup_entries ce ON ce.cup_id = c.id AND ce.steam_id = ?1 WHERE c.status IN ('open', 'running')`).bind(sid),
    env.DB.prepare(`SELECT c.id, c.name, c.starts, c.round_hours, c.status, c.round,
        (SELECT COUNT(*) FROM team_cup_entries x WHERE x.cup_id = c.id) AS n,
        (SELECT COUNT(*) FROM team_cup_matches m WHERE m.cup_id = c.id AND m.round = 1) AS r1,
        EXISTS (SELECT 1 FROM team_cup_matches m WHERE m.cup_id = c.id AND r.team_id IN (m.a, m.b)
          AND m.winner IS NOT NULL AND m.winner <> r.team_id) AS out
      FROM team_cups c JOIN team_cup_roster r ON r.cup_id = c.id AND r.steam_id = ?1 WHERE c.status IN ('open', 'running')`).bind(sid),
    env.DB.prepare(`SELECT u.series, u.starts, u.role, c.id AS cid, c.name AS cname, c.open_ms, c.cancelled
      FROM live_signups u LEFT JOIN custom_events c ON u.series = 'cu' || c.id
      WHERE u.steam_id = ?1 AND u.starts > ?2 AND u.starts < ?3 ORDER BY u.starts LIMIT ?4`).bind(sid, from - DAY, to, CAL.max),
  ]);
  // a 1V1's or a cup match's other driver, by their name now
  const other = (ev) => {
    const o = ids(ev.only_ids);
    return o.length === 2 && (ev.league_kind === 'h2h' || ev.league_kind === 'cup') ? o.find((x) => x !== sid) || null : null;
  };
  const others = [...new Set(evq.results.map(other).filter(Boolean))];
  const names = new Map(others.length ? (await env.DB.prepare('SELECT steam_id, name FROM players WHERE steam_id IN (SELECT value FROM json_each(?))')
    .bind(JSON.stringify(others)).all()).results.map((p) => [p.steam_id, p.name]) : []);

  const out = new Map();
  const put = (e) => { if (!out.has(e.uid) && e.end > from && e.start < to) out.set(e.uid, e); };
  for (const ev of evq.results) {
    const live = isLiveEvent(ev, ev.league_kind);
    const ls = live ? liveSessionOf(ev) : null;
    const kind = live ? (ls.custom ? 'custom' : 'live') : LEAGUE_KINDS.has(ev.league_kind) ? ev.league_kind : 'league';
    const vs = other(ev);
    let title = ev.name;
    if (vs) title = `${ev.name} · vs ${names.get(vs) || 'a driver'}`;
    else if (kind === 'league' && ev.league_name && ev.league_name !== ev.name) title = `${ev.name} · ${ev.league_name}`;
    put({ uid: live && ls.series ? `live-${ls.series}-${ls.sessionStarts}` : `ev-${ev.id}`, kind, title, start: ev.opens, end: ev.closes,
      url: `${site}/e/${ev.id}`, where: ev.rally || '', car: carOf(ev), mine: ev.mine || null, alarm: live ? 'live' : 'close' });
  }
  const rounds = (c, team) => {
    if (c.out) return;
    const len = c.round_hours * HOUR, R = roundsOf(c);
    for (let k = c.status === 'open' ? 1 : c.round + 1; k <= R; k++) {
      put({ uid: `${team ? 'tcup' : 'cup'}-${c.id}-${k}`, kind: team ? 'tcupround' : 'cupround',
        title: `${c.name} · ${roundName(k, R)}`, start: c.starts + (k - 1) * len, end: c.starts + k * len,
        url: `${site}/${team ? 'tcup' : 'cup'}/${c.id}`, where: '', car: '', mine: null, alarm: 'close',
        about: k === 1 && c.status === 'open' ? 'Sign-ups close and round 1 opens: the matches are drawn then.'
          : `If ${team ? 'your team goes' : 'you go'} through: the match is drawn as the round before ends.` });
    }
  };
  for (const c of cq.results) rounds(c, false);
  for (const c of tq.results) rounds(c, true);
  for (const u of lq.results) {
    let name, len, url;
    if (u.cid != null) {
      if (u.cancelled) continue;
      name = u.cname; len = u.open_ms; url = `${site}/c/${u.cid}`;
    } else {
      const s = seriesOf(u.series);
      if (!s) continue;
      name = s.special ? s.name : `${s.name} · live rally`; len = s.openMs || LIVE.openMs; url = `${site}/ranked`;
    }
    put({ uid: `live-${u.series}-${u.starts}`, kind: u.cid != null ? 'custom' : 'live', title: name + (u.role === 'codriver' ? ' (co-driver)' : ''),
      start: u.starts, end: u.starts + (len || LIVE.openMs), url, where: '', car: '', mine: null, alarm: 'live',
      about: 'You registered for it. Be in the game a few minutes before the hour: the start list goes in turns.' });
  }
  return [...out.values()].sort((a, b) => a.start - b.start || a.end - b.end).slice(0, CAL.max);
}

// ------------------------------------------------------------------ the iCalendar text
/** An event's description: what it is, where, in what, its hours (a long one's), how far I got, where to drive it. */
export function aboutOf(e, hours = '') {
  return [KIND_WORDS[e.kind] || 'Event', e.where ? `Location: ${e.where}` : '', e.car ? `Car: ${e.car}` : '', hours, e.about || '',
    e.mine ? MINE[e.mine] || '' : '', `Drive it in ACR Daily. Details: ${e.url}`].filter(Boolean).join('\n');
}

/** The feed's text. tz: the reader's time zone (ics.js zoneOf), for the days of the events open for more than one. */
export function icsOf(events, name, now, tz = 'UTC') {
  const days = calendarDays(tz);
  const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//ACR Daily//My calendar//EN', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH',
    `X-WR-CALNAME:${esc(name)}`, `X-WR-CALDESC:${esc('Every ACR Daily event you are in: championships, rallies, 1V1s, cups and live rallies.')}`,
    'X-WR-TIMEZONE:UTC', 'REFRESH-INTERVAL;VALUE=DURATION:PT1H', 'X-PUBLISHED-TTL:PT1H'];
  for (const e of events) {
    const long = e.end - e.start > DAY && e.alarm !== 'live';      // (a live one keeps its hour, however long it stays open)
    lines.push('BEGIN:VEVENT', `UID:${e.uid}@acrdaily.com`, `DTSTAMP:${stamp(now)}`, ...days.when(e, long),
      `SUMMARY:${esc(e.title)}`, `DESCRIPTION:${esc(aboutOf(e, long ? days.hours(e) : ''))}`, `URL:${e.url}`, `CATEGORIES:${esc(KIND_WORDS[e.kind] || 'Event')}`,
      ...(e.where ? [`LOCATION:${esc(e.where)}`] : []), `TRANSP:${e.alarm === 'live' ? 'OPAQUE' : 'TRANSPARENT'}`);
    if (e.alarm === 'live') lines.push('BEGIN:VALARM', 'ACTION:DISPLAY', `DESCRIPTION:${esc(`${e.title} starts in 30 minutes`)}`, 'TRIGGER:-PT30M', 'END:VALARM');
    else lines.push(...alarmAt(e.end - (long ? DAY : HOUR), `${e.title} closes in ${long ? 'a day' : 'an hour'}`, now));
    lines.push('END:VEVENT');
  }
  lines.push('END:VCALENDAR');
  return lines.map(fold).join('\r\n') + '\r\n';
}

// ------------------------------------------------------------------ the routes
async function feedToken(env, sid, now) {
  const f = await env.DB.prepare('SELECT token FROM calendar_feeds WHERE steam_id = ?').bind(sid).first();
  if (f) return f.token;
  await env.DB.prepare('INSERT OR IGNORE INTO calendar_feeds (steam_id, token, created) VALUES (?, ?, ?)').bind(sid, newToken(), now).run();
  return (await env.DB.prepare('SELECT token FROM calendar_feeds WHERE steam_id = ?').bind(sid).first()).token;
}

/** -> a Response, or null when the path isn't the calendar's. me: the signed-in player (or null); sameOrigin: false for a
 *  signed-in browser request from another site (refused for the reset). */
export async function calendarApi(req, env, path, url, me, sameOrigin, now, { json, err }) {
  const site = env.SITE_URL || url.origin;
  const fm = path.match(/^\/cal\/([^/]+)\.ics$/);
  if (fm) {
    if (req.method !== 'GET' && req.method !== 'HEAD') return err('not found', 404);
    const f = TOKEN_RE.test(fm[1]) && await env.DB.prepare(`SELECT f.steam_id, p.name, p.country FROM calendar_feeds f
      LEFT JOIN players p ON p.steam_id = f.steam_id WHERE f.token = ?`).bind(fm[1]).first();
    if (!f) {
      return new Response('This calendar link was replaced, or never was one. Your ACR Daily profile has your link now.\n',
        { status: 404, headers: { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' } });
    }
    // (asked on its own: a feed still answers on a database without the column yet, 0105)
    const z = await env.DB.prepare('SELECT tz FROM calendar_feeds WHERE steam_id = ?').bind(f.steam_id).first().catch(() => null);
    const body = icsOf(await calendarEvents(env, f.steam_id, now, site), `ACR Daily · ${f.name || 'Driver'}`, now, zoneOf(z && z.tz, f.country));
    return new Response(req.method === 'HEAD' ? null : body, { headers: { 'Content-Type': 'text/calendar; charset=utf-8',
      'Cache-Control': `private, max-age=${CAL.cacheS}`, 'X-Robots-Tag': 'noindex',
      ...(url.searchParams.has('download') ? { 'Content-Disposition': 'attachment; filename="acr-daily.ics"' } : {}) } });
  }
  if (path !== '/api/me/calendar' && path !== '/api/me/calendar/reset') return null;
  if (!me) return err('sign in with Steam first', 401);
  if (me.banned) return err('this account is banned', 403);
  if (path === '/api/me/calendar/reset') {
    if (req.method !== 'POST') return err('not found', 404);
    if (!sameOrigin) return err('refused: not from this site', 403);
    const token = newToken();
    await env.DB.prepare(`INSERT INTO calendar_feeds (steam_id, token, created) VALUES (?1, ?2, ?3)
      ON CONFLICT (steam_id) DO UPDATE SET token = excluded.token, created = excluded.created`).bind(me.steam_id, token, now).run();
    return json({ ok: true, feed: calendarLinks(site, token) });
  }
  if (req.method !== 'GET') return err('not found', 404);
  const token = await feedToken(env, me.steam_id, now);
  const tz = url.searchParams.get('tz');
  if (tz && zoneOf(tz) === tz) {
    await env.DB.prepare('UPDATE calendar_feeds SET tz = ?1 WHERE steam_id = ?2 AND tz IS NOT ?1').bind(tz, me.steam_id).run().catch(() => null);
  }
  const events = (await calendarEvents(env, me.steam_id, now, site)).filter((e) => e.end > now).slice(0, CAL.listMax)
    .map(({ alarm, ...e }) => ({ ...e, url: e.url.startsWith(site) ? e.url.slice(site.length) : e.url }));
  return json({ now, feed: calendarLinks(site, token), events });
}
